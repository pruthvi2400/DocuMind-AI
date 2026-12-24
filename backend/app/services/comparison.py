"""Cross-passage questions that require comparison rather than nearest neighbours."""
import re
from collections import Counter

from app.services.library import Library, Source
from app.services.rag import Reply, normalize
from app.services.structure import BULLET, HEADING, ordered_lines, parse_projects

LANGUAGES = set(
    "python javascript typescript java c c++ c# go rust sql ruby php kotlin "
    "scala swift dart lua r matlab perl julia bash powershell haskell elixir".split()
)
ALIASES = {
    "nodejs": "node.js", "reactjs": "react.js", "expressjs": "express.js",
    "react": "react.js", "node": "node.js", "express": "express.js",
    "js": "javascript", "ts": "typescript", "golang": "go",
}


def evidence(lines: list[Source]) -> list[Source]:
    grouped: dict[int, list[str]] = {}
    for line in lines:
        page = grouped.setdefault(line.page, [])
        if line.text not in page:
            page.append(line.text)
    return [Source(page=p, text="\n".join(rows)) for p, rows in grouped.items()]


def institution(passages: list[Source], college: bool) -> Reply | None:
    active = False
    schools = []
    for page, line in ordered_lines(passages):
        heading = line.rstrip(":")
        if HEADING.fullmatch(heading):
            active = heading.casefold().endswith("education")
        elif active and re.search(r"\b(?:college|university|institute|polytechnic)\b", line, re.I):
            schools.append(Source(page=page, text=line))
    if not schools:
        return None

    specific = [s for s in schools if re.search(
        r"\b(?:college|institute|polytechnic)\b" if college else r"\buniversity\b",
        s.text, re.I
    )]
    records = specific or schools
    names = [re.split(r"\s+[-–—|]\s+", BULLET.sub("", s.text), 1)[0] for s in records]
    answer = "The Education section lists " + ", ".join(dict.fromkeys(names)) + "."
    if not specific:
        requested = "college" if college else "university"
        answer += f" I couldn't find a separate {requested} name in that section."
    return Reply(answer=answer, engine="PDF education", sources=evidence(records))


def most_listed(passages: list[Source], languages: bool) -> Reply | None:
    projects = parse_projects(passages)
    if not projects:
        return None
    names = {}
    counts: Counter[str] = Counter()
    citations = []
    for project in projects:
        citations.append(project.header)
        if project.stack_source:
            citations.append(project.stack_source)
        seen = set()
        for term in re.split(r"[,;|]|\s+[+/]\s+", project.stack):
            label = term.strip()
            key = label.casefold()
            key = ALIASES.get(key, key)
            if not key or key in seen or (languages and key not in LANGUAGES):
                continue
            seen.add(key)
            names.setdefault(key, label)
            counts[key] += 1

    total = len(projects)
    if counts:
        high = max(counts.values())
        winners = [names[key] for key, count in counts.items() if count == high]
        category = ("programming language" if languages else "technology") if len(winners) == 1 else (
            "programming languages" if languages else "technologies"
        )
        answer = (f"Most frequently listed {category}: {', '.join(winners)} "
                  f"({high} of {total} project stacks).")
    else:
        answer = "I couldn't identify explicit matches in the project stacks."
    if languages:
        answer += (" This counts explicit language mentions only. Frameworks don't "
                   "establish which language was used most in the code.")
    missing = sum(not p.stack for p in projects)
    if missing:
        answer += f" Projects without a readable stack: {missing}."
    return Reply(answer=answer, engine="Project counts", sources=evidence(citations))


def comparison(db: Library, key: str, question: str) -> Reply | None:
    q = normalize(re.sub(r"[^\w\s]", " ", question.casefold()))
    school_words = set(
        "what which is s whats the name of college university does he she they "
        "his her my their attend study in go to did at from a this resume cv "
        "student candidate please tell me mentioned listed on".split()
    )
    if set(q.split()) <= school_words and re.search(r"\b(?:college|university)\b", q):
        return institution(db.passages(key), "college" in q)

    if not re.search(r"\b(?:most(?:l|ly)?|frequent(?:ly)?|common(?:ly)?|predominant|"
                     r"mainly|primarily|often)\b", q):
        return None
    if re.search(r"\b(?:spoken|speak|natural language|human languages?|country)\b", q):
        return None
    languages = bool(re.search(r"\b(?:languages?|langs?)\b", q))
    tech = re.search(r"\b(?:tech|technology|technologies|stack)\b", q)
    if (languages or tech) and not re.search(r"\b(?:first|second|third|\d+(?:st|nd|rd|th)) project\b", q):
        return most_listed(db.passages(key), languages)
    return None
