"""Answer document-level questions from layout, independent of vector similarity."""
import re
from dataclasses import dataclass, field
from typing import Literal

from app.services.library import Library, Source
from app.services.rag import Reply, normalize

Intent = Literal["identity", "overview", "projects"]

HEADING = re.compile(
    r"(?:(?:professional|technical|work|relevant|core|academic|personal|key|career|"
    r"selected|soft|employment|additional|executive) )?"
    r"(?:introduction|education|experience|skills|projects|certificates?|certifications?|credentials?|"
    r"achievements|qualifications|languages|internships|profile|summary|"
    r"objective|awards|interests|extracurricular activit(?:y|ies)|coursework|publications|training|employment history|"
    r"background|abstract|contents|conclusions?|results|references|methods)"
    r"(?: (?:&|and) (?:achievements|awards|honors|training|certificates?|certifications?|skills|projects))?",
    re.I,
)
NAME_LINE = re.compile(r"[^\W\d_][^\d_\s]*(?: [^\W\d_][^\d_\s]*){1,4}")
RESUME = re.compile(r"\b(?:resume|résumé|curriculum vitae|cv)\b", re.I)


def intent(question: str) -> Intent | None:
    q = normalize(re.sub(r"[^\w\s]", " ", question.casefold()))
    if re.fullmatch(
        r"(?:please )?(?:what (?:can you|are you able to|do you) see"
        r"(?: (?:in|on|from) (?:this |the |my )?(?:pdf|document|file|resume|cv))?"
        r"|what (?:is |s )?(?:this|the|my) (?:pdf|document|file|resume|cv)(?: about)?"
        r"|what (?:is |s )(?:in|inside) (?:this|the|my) (?:pdf|document|file|resume|cv)"
        r"|(?:show|give) (?:me )?(?:a |an )?(?:document )?overview"
        r"|(?:list|show) (?:the )?sections|overview)", q
    ):
        return "overview"
    # In "name my projects", name is a verb. Leave specific project
    # questions (e.g. which project uses Python?) to semantic retrieval.
    if re.search(r"\bprojects?\b", q):
        if (re.search(r"\b(?:projects|project names?)\b", q)
                and re.search(r"\b(?:name|names|list|what|which|show|give|tell)\b", q)
                and not re.search(
                    r"\b(?:use[sd]?|using|technologies|stack|how|when|where|"
                    r"explain|details|describe|about|best|most|role|links?)\b", q
                )):
            return "projects"
        return None
    if re.fullmatch(
        r"(?:please )?(?:what(?: is| s|s)? |tell me |show me |give me )?"
        r"(?:the |my )?(?:full )?name (?:mentioned |written |listed |given )?"
        r"(?:in|on|from|at the top of) (?:the |this |my |his |her )?"
        r"(?:resume|résumé|cv|pdf|document)", q
    ):
        return "identity"
    if re.fullmatch(
        r"(?:(?:whose|whos|who s) (?:resume|résumé|cv) (?:is this|is it)"
        r"|who (?:is|s) (?:the )?(?:candidate|applicant|person|owner)"
        r"(?: (?:of|in|on) (?:this |the )?(?:resume|cv|pdf))?"
        r"|who owns (?:this|the) (?:resume|cv))", q
    ):
        return "identity"
    if re.search(r"\bname\b", q) and re.search(
        r"\b(?:candidate|person|applicant|my|full name|owner|whose|whos)\b", q
    ) and not re.search(r"\b(?:company|college|university|school|project|file|employer|manager)\b", q):
        return "identity"
    return None


def header_name(first: str) -> str | None:
    lines = [normalize(line) for line in first.splitlines() if line.strip()]
    for line in lines[:3]:
        if RESUME.fullmatch(line) or line.casefold() in {"name", "name:"}:
            continue
        line = re.sub(r"^(?:full |candidate )?name\s*:\s*", "", line, flags=re.I)
        if len(line) <= 75 and NAME_LINE.fullmatch(line) and not HEADING.fullmatch(line):
            if re.search(r"\b(?:engineer|developer|manager|designer|analyst|resume|vitae|curriculum|profile|student|university|college|institute|school)\b", line, re.I):
                return None
            if (all(c.isalpha() or c in " .-'’" for c in line)
                    and all(part[0].isupper() for part in line.split())):
                return line
        break
    return None


# Project titles often precede a list of bullets, with technologies and
# repository links on the same line. Retain the original line for citations.
BULLET = re.compile(r"^(?:[•◦▪●‣*–-]|\d+[.)])\s*")
STACK = re.compile(
    r"\s+(?:[|–—]|-\s|(?:tech stack|technologies|github|live demo)\b|"
    r"(?:react(?:\.?js)?|node\.?js|express\.?js|next\.?js|python|java|"
    r"javascript|typescript|django|fastapi|flask|angular|flutter|"
    r"mongodb|spring boot|html|sql|pytorch|tensorflow)(?=,|\s+[/+|]))",
    re.I,
)


def ordered_lines(passages: list[Source]) -> list[tuple[int, str]]:
    """Join overlapping text before reading lines, keeping page boundaries."""
    pages: dict[int, str] = {}
    for hit in passages:
        previous = pages.get(hit.page, "")
        if not previous:
            pages[hit.page] = hit.text
            continue
        # Chunk boundaries may cut through the middle of a word or heading.
        for length in range(min(len(previous), len(hit.text)), 7, -1):
            if previous.endswith(hit.text[:length]):
                pages[hit.page] += hit.text[length:]
                break
        else:
            pages[hit.page] += "\n" + hit.text
    return [(page, normalize(line)) for page, text in pages.items()
            for line in text.splitlines() if line.strip()]


# Broad requests can be answered from a heading even if the embedding
# of a short question is far from that of the whole passage.
SECTION_TERMS = {
    "certifications": re.compile(r"\b(?:certificates?|certifications?|certs?|credentials?)\b"),
    "skills": re.compile(r"\b(?:technical )?skills?\b"),
    "education": re.compile(r"\b(?:education(?:al background)?|academic background)\b"),
}
LIST_WORDS = set("""
    a all an and any are can candidate candidates could did do does earned
    from give got has have he her here his i in is it list listed me mentioned
    my name names of on person please received resume résumé s she show tell
    the their them they this to what which who you cv pdf document applicant
    completed hold holds obtained about
""".split())


def section_request(question: str) -> str | None:
    words = normalize(re.sub(r"[^\w\s]", " ", question.casefold()))
    for section, pattern in SECTION_TERMS.items():
        if pattern.search(words) and set(pattern.sub(" ", words).split()) <= LIST_WORDS:
            return section
    return None


def section_answer(section: str, passages: list[Source]) -> Reply | None:
    pattern = SECTION_TERMS[section]
    active = mixed = found = False
    rows: dict[int, list[str]] = {}
    seen = set()
    for page, line in ordered_lines(passages):
        heading = line.rstrip(":").casefold()
        if HEADING.fullmatch(heading):
            active = bool(pattern.search(heading))
            found = found or active
            mixed = bool(re.search(r"\b(?:achievements|awards|honors|training)\b", heading))
            continue
        if not active:
            continue
        item = BULLET.sub("", line).strip()
        if not item or item.casefold() in seen:
            continue
        # A placement or internship under a combined heading isn't proof
        # of a credential. Only use entries explicitly labeled as such.
        if section == "certifications" and mixed and not re.search(
            r"\b(?:certificate|certification|certified|credential)\b", item, re.I
        ):
            continue
        rows.setdefault(page, []).append(item)
        seen.add(item.casefold())
        if len(seen) >= 20:
            break
    if found and not rows and section == "certifications":
        return Reply(answer="I couldn't confirm a certificate in that section.",
                     engine="PDF certifications", sources=[])
    if not rows:
        return None
    sources = [Source(page=p, text="\n".join(lines)) for p, lines in rows.items()]
    items = [line for lines in rows.values() for line in lines]
    answer = "\n".join(f"• {line}" for line in items)
    if len(items) == 1:
        answer = items[0]
    return Reply(answer=answer, engine=f"PDF {section}", sources=sources)


@dataclass
class Project:
    title: str
    header: Source
    stack: str = ""
    stack_source: Source | None = None
    details: list[Source] = field(default_factory=list)


STACK_LABEL = re.compile(
    r"^(?:tech(?:nology)? stack|stack|technologies(?: used)?|tools used)\s*[:–-]\s*", re.I
)
LINKS = re.compile(r"(?:^|\s)(?:github|demo|live(?: demo)?|https?://)\b.*", re.I)
STACK_QUESTION = re.compile(
    r"\b(?:stack|technologies|technology|tech|frameworks?|tools|built with)\b", re.I
)
ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
POSITION = re.compile(
    r"\b(?:(\d{1,4})(?:st|nd|rd|th)?\s+project|project\s*(?:number\s*|#\s*)?(\d{1,4})"
    r"|(" + "|".join(ORDINALS) + r"|last)\s+project)\b", re.I
)


def parse_projects(passages: list[Source]) -> list[Project]:
    """Build the list and detail views from the same document-ordered records."""
    lines = ordered_lines(passages)
    projects: list[Project] = []
    current = None
    active = False
    for i, (page, line) in enumerate(lines):
        heading = line.rstrip(":")
        if HEADING.fullmatch(heading):
            active = heading.casefold().endswith("projects")
            current = None
            continue
        if not active:
            continue
        source = Source(page=page, text=line)
        clean = BULLET.sub("", line)
        if STACK_LABEL.match(clean):
            if current:
                current.stack = STACK_LABEL.sub("", clean)
                current.stack_source = source
            continue

        following = lines[i + 1][1] if i + 1 < len(lines) else ""
        boundary = STACK.search(clean)
        title = clean[:boundary.start() if boundary else None].strip(" :-|")
        title_like = (
            title and len(title) <= 100 and not title.endswith((".", "!", "?"))
            and (boundary or BULLET.match(following) or STACK_LABEL.match(following))
            and not (BULLET.match(line) and (not boundary or clean.endswith(".")))
        )
        if title_like:
            current = Project(title=title, header=source)
            projects.append(current)
            if boundary:
                tail = clean[boundary.start():].strip(" |–—-")
                tail = LINKS.sub("", tail).strip(" |–—-")
                if STACK_LABEL.match(tail) or "," in tail or "+" in tail:
                    current.stack = STACK_LABEL.sub("", tail)
                    current.stack_source = source
        elif current:
            current.details.append(source)
    return projects


def project_list(passages: list[Source]) -> Reply:
    projects = parse_projects(passages)
    if not projects:
        return Reply(answer="I couldn't reliably identify project titles in the Projects section.",
                     engine="PDF projects", sources=[])
    citations: dict[int, list[str]] = {}
    for project in projects:
        citations.setdefault(project.header.page, []).append(project.header.text)
    return Reply(
        answer="Projects listed in the PDF:\n" + "\n".join(
            f"{i}. {p.title}" for i, p in enumerate(projects, 1)
        ),
        engine="PDF projects",
        sources=[Source(page=p, text="\n".join(rows)) for p, rows in citations.items()],
    )


def project_question(db: Library, key: str, question: str) -> Reply | None:
    q = normalize(question.casefold())
    positions = list(POSITION.finditer(q))
    wants_stack = STACK_QUESTION.search(q)
    if not positions and not wants_stack and not re.search(r"\bproject\b", q):
        return None

    projects = parse_projects(db.passages(key))
    if not projects:
        return None
    selected = set()
    for match in positions:
        before, after, word = match.groups()
        if word:
            number = len(projects) if word == "last" else ORDINALS.index(word) + 1
        else:
            number = int(before or after)
        if not 1 <= number <= len(projects):
            return Reply(answer=f"I found {len(projects)} projects, but no project #{number}.",
                         engine="PDF projects", sources=[])
        selected.add(number - 1)

    for i, project in enumerate(projects):
        title = re.escape(project.title.casefold())
        if re.search(r"(?<!\w)" + title + r"(?!\w)", q):
            selected.add(i)
    if not selected:
        if wants_stack and re.search(r"\b(?:all|each|every)\b.*\bprojects?\b", q):
            selected.update(range(len(projects)))
        else:
            return None

    answers = []
    citations: dict[int, list[str]] = {}
    for index in sorted(selected):
        project = projects[index]
        sources = [project.header]
        if wants_stack:
            answers.append(f"{project.title}: {project.stack or 'No explicit stack found.'}")
            if project.stack_source and project.stack_source != project.header:
                sources.append(project.stack_source)
        elif re.search(r"\b(?:name|title)\b", q):
            answers.append(project.title)
        else:
            sources.extend(project.details)
            answers.append("\n".join(s.text for s in sources))
        for source in sources:
            citations.setdefault(source.page, []).append(source.text)

    return Reply(
        answer="\n\n".join(answers), engine="PDF projects",
        sources=[Source(page=p, text="\n".join(rows)) for p, rows in citations.items()],
    )



def read_structure(db: Library, key: str, kind: Intent) -> Reply:
    doc, passages = db.opening(key)
    if kind == "projects":
        return project_list(passages)
    headings: dict[str, Source] = {}
    for passage in passages:
        for line in passage.text.splitlines():
            label = normalize(line).rstrip(":")
            if HEADING.fullmatch(label):
                headings.setdefault(label, Source(page=passage.page, text=label))

    first = passages[0]
    sections = " ".join(headings).lower()
    has_contact = "@" in first.text[:400] or "linkedin" in first.text[:400].lower()
    looks_like_resume = bool(
        (RESUME.search(doc.filename.replace("_", " ")) or has_contact)
        and re.search(r"education|skills|experience|internships|certifications", sections)
    )
    name = header_name(first.text) if looks_like_resume else None
    if kind == "identity":
        if name:
            return Reply(answer=f"The name on the résumé is {name}.", engine="PDF header",
                         sources=[Source(page=first.page, text=name)])
        return Reply(answer="I couldn't reliably identify the person's name in the header.",
                     engine="PDF header", sources=[first])

    title = f"a résumé for {name}" if name else "the document"
    pages = "page" if doc.page_count == 1 else "pages"
    answer = f"I can read {title} ({doc.page_count} {pages})."
    evidence = [Source(page=first.page, text=name)] if name else []
    if headings:
        answer += " Sections I found: " + ", ".join(headings) + "."
        evidence.extend(headings.values())
    else:
        answer += "\n\nOpening text: " + first.text[:350]
        evidence.append(first)
    # Combine matching lines per page so the UI has one citation per page.
    grouped: dict[int, list[str]] = {}
    for source in evidence:
        grouped.setdefault(source.page, []).append(source.text)
    return Reply(answer=answer, engine="PDF overview", sources=[
        Source(page=page, text="\n".join(lines)) for page, lines in grouped.items()
    ])
