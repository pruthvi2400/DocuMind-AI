import re
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints

from app.config import settings
from app.routes.documents import upload_document
from app.services.comparison import comparison
from app.services.library import Document, Library, library
from app.services.pdf_service import DocumentError
from app.services.rag import Reply, Turn, compact_history, make_prompt, respond
from app.services.retrieval import retrieve
from app.services.structure import (
    intent, project_question, read_structure, section_answer, section_request,
)

router = APIRouter(tags=["Workspace"])


class Question(BaseModel):
    document_id: str = Field(pattern="^[a-f0-9]{64}$")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    history: list[Turn] = Field(default_factory=list, max_length=3)
    mode: Literal["local", "gemini"] = "local"


@router.get("/library")
def documents():
    return {"documents": library().documents(), "cloud": bool(settings.GEMINI_API_KEY)}


@router.post("/library")
def index_document(file: UploadFile) -> Document:
    parsed = upload_document(file)
    try:
        return library().add(parsed.filename, [p.text for p in parsed.pages])
    except DocumentError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.delete("/library/{key}", status_code=204)
def forget_document(key: str):
    library().remove(key)


def direct_answer(db: Library, key: str, question: str) -> Reply | None:
    """Preserve reliable, explicit document lookups without overriding open questions."""
    result = comparison(db, key, question)
    if result:
        return result
    # An ordinal is a reading-order reference, not a cosine similarity query.
    if re.search(r"\b(stack|tech|technologies|name|title)\b", question, re.I):
        project = project_question(db, key, question)
        if project and project.sources:
            return project
    section = section_request(question)
    if section:
        result = section_answer(section, db.passages(key))
        if result and result.sources:
            return result
    kind = intent(question)
    if kind:
        result = read_structure(db, key, kind)
        if result.sources and "couldn't" not in result.answer:
            return result
    return None


@router.post("/chat")
def chat(request: Question) -> Reply:
    if request.mode == "gemini" and not settings.GEMINI_API_KEY:
        raise HTTPException(400, "Gemini is not configured.")
    if any(turn.document_id != request.document_id for turn in request.history):
        raise HTTPException(422, "Chat history must belong to the selected document.")
    recent = compact_history(request.history)
    db = library()
    try:
        if request.mode == "local":
            direct = direct_answer(db, request.document_id, request.question)
            if direct:
                direct.strategy = "Document structure"
                return direct
        # Leave room for the system prompt, chat template and generation.
        base = make_prompt(request.question, [], recent)
        budget = max(800, 6800 - len(base.encode()))
        hint = ""
        if recent:
            hint = recent[-1]["question"] + " " + recent[-1]["answer"]
        context = retrieve(db, request.document_id, request.question, hint, budget)
    except KeyError as exc:
        raise HTTPException(404, "Document not found.") from exc
    result = respond(request.question, context.sources, request.mode, recent)
    result.strategy = context.strategy
    return result
