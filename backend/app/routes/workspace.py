from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints

from app.config import settings
from app.routes.documents import upload_document
from app.services.library import Document, library
from app.services.pdf_service import DocumentError
from app.services.rag import Reply, respond

router = APIRouter(tags=["Workspace"])


class Question(BaseModel):
    document_id: str = Field(pattern="^[a-f0-9]{64}$")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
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


@router.post("/chat")
def chat(request: Question) -> Reply:
    if request.mode == "gemini" and not settings.GEMINI_API_KEY:
        raise HTTPException(400, "Gemini is not configured.")
    try:
        hits = library().search(request.document_id, request.question)
    except KeyError as exc:
        raise HTTPException(404, "Document not found.") from exc
    return respond(request.question, hits, request.mode)
