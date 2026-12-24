"""Grounded generation shared by the local and cloud models."""
import json
import logging
import re
from typing import Literal

from pydantic import BaseModel, Field

from app.services.chunking import encoder
from app.services.library import Source
from app.services.models import gemini, local_model

log = logging.getLogger(__name__)


class Reply(BaseModel):
    answer: str
    engine: str
    sources: list[Source]
    notice: str = ""
    strategy: str = ""


class Turn(BaseModel):
    document_id: str = Field(pattern="^[a-f0-9]{64}$")
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=800)


def normalize(text: str) -> str:
    return " ".join(text.split())


def compact_history(turns: list[Turn]) -> list[dict[str, str]]:
    """Keep recent references within a small, bounded prompt budget."""
    recent = []
    for turn in reversed(turns):
        pair = {"question": turn.question[:160], "answer": turn.answer[:320]}
        if len(json.dumps([pair, *recent], ensure_ascii=False).encode()) > 1250:
            break
        recent.insert(0, pair)
    return recent


def make_prompt(question: str, hits: list[Source], recent: list[dict]) -> str:
    return json.dumps({
        "evidence": [{"id": i, "page": h.page, "text": h.text} for i, h in enumerate(hits, 1)],
        "previous_turns_for_reference_only": recent,
        "question": (f"Follow-up about this previous answer: {recent[-1]['answer'][:180]}\n"
                     f"Use PDF evidence to answer only this follow-up: {question}"
                     if recent else question),
    }, ensure_ascii=False)


def fallback(question: str, hits: list[Source], notice: str = "") -> Reply:
    """Display relevant source text explicitly as an excerpt, not model output."""
    candidates = []
    for hit in hits:
        for line in re.split(r"(?<=[.!?])\s+|\n+", hit.text):
            if 10 <= len(line.strip()) <= 650:
                candidates.append((line.strip(), hit))
    if candidates:
        candidates = candidates[:64]
        query, *vectors = encoder()([question] + [text for text, _ in candidates])
        scores = [float(query @ v) for v in vectors]
        index = scores.index(max(scores))
        if scores[index] >= 0.45:
            sentence, source = candidates[index]
            return Reply(answer=sentence, engine="Source excerpt", sources=[source], notice=notice)
    return Reply(answer="I couldn't verify an answer. Check the matching passages below.",
                 engine="Source search", sources=hits[:3], notice=notice)


def validate(raw: str, hits: list[Source], engine: str) -> Reply:
    """Require source IDs and evidence of support, while allowing paraphrases."""
    data = json.loads(raw)
    answer = data["answer"].strip()
    ids = data["citations"]
    if not isinstance(ids, list) or not answer:
        raise ValueError("Invalid response")
    if answer.upper().strip(" .") == "UNKNOWN":
        return Reply(answer="I couldn't find enough evidence in this PDF to answer that.",
                     engine=engine, sources=[])
    if not ids or any(type(i) is not int or i < 1 or i > len(hits) for i in ids):
        raise ValueError("Missing or invalid evidence IDs")
    sources = [hits[i-1] for i in dict.fromkeys(ids)]
    evidence = normalize(" ".join(s.text for s in sources)).casefold()
    # Reject unexpected numeric claims. Counting and comparisons use the
    # deterministic path when a structured calculation is available.
    numbers = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?!\w)")
    if not set(numbers.findall(answer)) <= set(numbers.findall(evidence)):
        raise ValueError("Unsupported number")
    words = set(re.findall(r"\w{3,}", answer.casefold())) - {
        "the", "and", "with", "this", "for", "that", "from", "are", "was",
        "document", "pdf", "has", "not", "listed", "they", "their",
    }
    if words and not words.intersection(re.findall(r"\w+", evidence)):
        raise ValueError("No content words in common with cited evidence")
    return Reply(answer=answer, engine=engine, sources=sources)


def cloud_error(exc: Exception) -> str:
    if "API_KEY_INVALID" in str(exc) or "API key not valid" in str(exc):
        return "Gemini rejected the API key. Check backend/.env and restart."
    if getattr(exc, "code", None) == 429:
        return "Gemini's request limit was reached."
    return "Gemini was unavailable or its answer failed citation checks."


def respond(question: str, hits: list[Source], mode: Literal["local", "gemini"],
            recent: list[dict] | None = None) -> Reply:
    if not hits:
        return Reply(answer="There is no readable text in this PDF.", engine="Search", sources=[])
    prompt = make_prompt(question, hits, recent or [])
    notice = ""
    if mode == "gemini":
        try:
            return validate(gemini(prompt), hits, "Gemini")
        except Exception as exc:
            log.warning("Cloud response failed (%s)", type(exc).__name__)
            notice = cloud_error(exc) + " Used local processing for this answer only. "
    try:
        raw = local_model.generate(prompt)
        result = validate(raw, hits, local_model.name)
        result.notice = notice.strip()
        return result
    except Exception as exc:
        log.warning("Local response failed (%s)", type(exc).__name__)
        notice += "Local model unavailable or its answer failed evidence checks."
        return fallback(question, hits, notice)
