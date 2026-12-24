from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.pdf_service import DocumentError, extract_pages

router = APIRouter(prefix="/documents", tags=["Documents"])
MAX_BYTES = 10 * 1024 * 1024


class PageText(BaseModel):
    page_number: int
    text: str


class DocumentText(BaseModel):
    filename: str
    page_count: int
    pages: list[PageText]


@router.post("/upload")
def upload_document(file: UploadFile) -> DocumentText:
    """Extract text from a PDF up to 10 MiB without saving the document."""
    filename = (file.filename or "").replace("\\", "/").split("/")[-1]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(415, "Upload a .pdf file.")
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(413, "PDF exceeds the 10 MiB limit.")

    header = file.file.read(5)
    if not header:
        raise HTTPException(400, "The uploaded PDF is empty.")
    if header != b"%PDF-":
        raise HTTPException(415, "Missing PDF file signature.")
    file.file.seek(0)

    try:
        texts = extract_pages(file.file)
    except DocumentError as exc:
        raise HTTPException(422, str(exc)) from exc

    return DocumentText(
        filename=filename,
        page_count=len(texts),
        pages=[
            PageText(page_number=number, text=text)
            for number, text in enumerate(texts, start=1)
        ],
    )
