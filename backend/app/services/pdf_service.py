"""Extract text without losing the PDF's original page positions."""

from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class DocumentError(ValueError):
    """A document problem that can be explained to the uploader."""


def extract_pages(stream: BinaryIO) -> list[str]:
    try:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise DocumentError("Password-protected PDFs are unsupported.")
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except DocumentError:
        raise
    except (PyPdfError, ValueError, TypeError, KeyError, IndexError, OSError) as exc:
        raise DocumentError("Cannot read this PDF. Check for corruption.") from exc

    if not any(pages):
        raise DocumentError("No text found. Scanned PDFs may require OCR.")
    return pages
