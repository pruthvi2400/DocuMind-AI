"""Size-aware retrieval over the selected PDF only."""
from collections import Counter
from dataclasses import dataclass
import json
import math
import re

from app.services.library import Library, Source
from app.services.structure import ordered_lines

STOP = set(
    "a an and are as at be by can do does for from has have he her his here how i in "
    "is it me my of on or please she show tell that the their them they this to us "
    "was what when where which who why with you your document pdf".split()
)


def terms(text: str) -> list[str]:
    return [w for w in re.findall(r"[\w]+(?:[.+#/-][\w+#]+)*", text.casefold())
            if w not in STOP]


def bm25(query: str, docs: list[Counter]) -> list[float]:
    """Weight rarer terms more heavily and normalize for passage length."""
    n = len(docs)
    avg = max(1, sum(sum(d.values()) for d in docs) / n)
    weights = {}
    for word in set(terms(query)):
        df = sum(word in d for d in docs)
        weights[word] = math.log(1 + (n - df + 0.5) / (df + 0.5))
    scores = []
    for d in docs:
        length = 1.2 * (0.25 + 0.75 * sum(d.values()) / avg)
        scores.append(sum(w * 2.2 * d[t] / (d[t] + length) for t, w in weights.items()))
    return scores


def rank(question: str, passages: list[Source], history: str = "") -> list[Source]:
    """Fuse dense and lexical candidates, then penalize repeated content."""
    bags = [Counter(terms(p.text)) for p in passages]
    keyword = bm25(question, bags)
    previous = bm25(history, bags) if history else [0.0] * len(bags)
    dense = [max(0, p.score or 0) for p in passages]
    pool = set()
    for scores in (dense, keyword, previous):
        pool.update(sorted(range(len(bags)), key=scores.__getitem__, reverse=True)[:24])
    peak = max(keyword) or 1
    prior = max(previous) or 1
    relevance = {
        i: 0.56 * dense[i] + 0.36 * keyword[i] / peak + 0.08 * previous[i] / prior
        for i in pool
    }
    results = []
    while relevance and len(results) < 8:
        best = max(relevance, key=lambda i: (relevance[i], -i))
        results.append(passages[best])
        del relevance[best]
        for i in relevance:
            overlap = len(bags[i].keys() & bags[best].keys())
            union = len(bags[i].keys() | bags[best].keys())
            relevance[i] -= 0.25 * overlap / max(union, 1)
    return results


@dataclass
class Context:
    sources: list[Source]
    strategy: str


def cost(source: Source) -> int:
    # Conservative upper bound for byte-level tokenizers, including JSON framing.
    return len(json.dumps(source.text, ensure_ascii=False).encode()) + 48


def retrieve(db: Library, key: str, question: str, history: str, budget: int) -> Context:
    passages = db.passages(key)
    # Remove chunk overlap only when we can plausibly fit the entire PDF.
    if sum(len(p.text) for p in passages) <= budget * 2:
        pages: dict[int, list[str]] = {}
        for page, line in ordered_lines(passages):
            pages.setdefault(page, []).append(line)
        full = [Source(page=page, text="\n".join(lines)) for page, lines in pages.items()]
        if full and sum(map(cost, full)) <= budget:
            return Context(full, "Full PDF")

    # Chroma returns dense scores for this document. All chunks stay eligible
    # for BM25 even if their embedding has a low cosine similarity.
    query = question + ("\n" + history[:250] if history else "")
    candidates = db.search(key, query, limit=len(passages))
    selected = []
    for source in rank(question, candidates, history):
        if cost(source) > budget:
            if selected or budget < 160:
                continue
            text = source.text
            while text and cost(source) > budget:
                text = text[:int(len(text) * 0.85)]
                source = source.model_copy(update={"text": text})
        if source.text:
            selected.append(source)
            budget -= cost(source)
    return Context(selected, "Hybrid search")
