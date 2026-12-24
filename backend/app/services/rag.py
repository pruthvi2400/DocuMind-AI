import json
import logging
import re
from typing import Literal

from pydantic import BaseModel

from app.services.chunking import encoder
from app.services.library import Source
from app.services.models import gemini, local_model

log = logging.getLogger(__name__)


class Reply(BaseModel):
    answer: str
    engine: str
    sources: list[Source]
    notice: str = ""


def normalize(text: str) -> str:
    return " ".join(text.split())


def best_excerpt(question: str, hits: list[Source]) -> Reply:
    """Pick a verbatim sentence only if locally similar, never synthesize a fact."""
    candidates = []
    for hit in hits:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", hit.text):
            if 15 <= len(sentence.strip()) <= 650:
                candidates.append((sentence.strip(), hit))
    if candidates:
        candidates = candidates[:36]
        # MiniLM returns unit vectors, so the dot product is cosine similarity.
        query, *vectors = encoder()([question] + [text for text, _ in candidates])
        scores = [float(query @ v) for v in vectors]
        index = scores.index(max(scores))
        if scores[index] >= 0.45:
            sentence, source = candidates[index]
            return Reply(answer=sentence, engine="Source excerpt", sources=[source])
    return Reply(answer="I couldn't verify an answer. Check the closest passages below.",
                 engine="Source search", sources=hits)


def respond(question: str, hits: list[Source], mode: Literal["local", "gemini"]) -> Reply:
    # A conservative starting heuristic, not a probability of correctness.
    hits = [h for h in hits if h.score is not None and h.score >= 0.27][:3]
    if not hits:
        return Reply(answer="I couldn't find a relevant passage in this PDF.",
                     engine="Search", sources=[])

    prompt = json.dumps({
        "evidence": [{"id": i, "text": h.text} for i, h in enumerate(hits, 1)],
        "question": question,
    }, ensure_ascii=False)
    notice = ""
    if mode == "gemini":
        try:
            data = json.loads(gemini(prompt))
            answer = data["answer"].strip()
            ids = list(dict.fromkeys(data["citations"]))
            if answer.upper().startswith("UNKNOWN"):
                return Reply(answer="The retrieved text doesn't answer that question.",
                             engine="Gemini", sources=[])
            if answer and ids and all(type(i) is int and 1 <= i <= len(hits) for i in ids):
                return Reply(answer=answer, engine="Gemini", sources=[hits[i-1] for i in ids])
        except Exception as exc:
            log.warning("Cloud generation failed (%s)", type(exc).__name__)
        notice = "Gemini was unavailable or returned invalid citations. Used local mode. "

    try:
        output = normalize(local_model.generate(prompt)).strip('"')
        if output.upper().startswith("UNKNOWN"):
            return best_excerpt(question, hits).model_copy(update={"notice": notice})
        for h in hits:
            if len(output) >= 12 and output in normalize(h.text):
                return Reply(answer=output, engine="Qwen · text match",
                             sources=[h], notice=notice)
        notice += "Qwen's answer could not be verified."
    except Exception as exc:
        log.warning("Local generation failed (%s)", type(exc).__name__)
        notice += "Local generation unavailable."
    return best_excerpt(question, hits).model_copy(update={"notice": notice})
