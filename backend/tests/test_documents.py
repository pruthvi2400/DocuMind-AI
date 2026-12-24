import unittest
from io import BytesIO

import httpx
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.main import app
from app.routes.documents import MAX_BYTES


def make_pdf(*texts: str, encrypted: bool = False) -> bytes:
    writer = PdfWriter()
    for text in texts:
        page = writer.add_blank_page(width=300, height=300)
        if not text:
            continue
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypted:
        writer.encrypt("test")
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class UploadTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def upload(self, data: bytes, name: str = "test.pdf"):
        return await self.client.post(
            "/documents/upload", files={"file": (name, data, "application/pdf")}
        )

    async def test_page_numbers(self):
        response = await self.upload(make_pdf("First", "", "Last"), "notes.PDF")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "filename": "notes.PDF",
            "page_count": 3,
            "pages": [
                {"page_number": 1, "text": "First"},
                {"page_number": 2, "text": ""},
                {"page_number": 3, "text": "Last"},
            ],
        })

    async def test_invalid_uploads(self):
        for name, data, status in [
            ("empty.pdf", b"", 400),
            ("notes.txt", make_pdf("Test"), 415),
            ("fake.pdf", b"plain text", 415),
            ("broken.pdf", b"%PDF-1.4\ninvalid", 422),
            ("blank.pdf", make_pdf(""), 422),
            ("locked.pdf", make_pdf("Test", encrypted=True), 422),
            ("large.pdf", b"x" * (MAX_BYTES + 1), 413),
        ]:
            with self.subTest(name=name):
                response = await self.upload(data, name)
                self.assertEqual(response.status_code, status)
                self.assertTrue(response.json()["detail"])

    async def test_missing_file(self):
        response = await self.client.post("/documents/upload")
        self.assertEqual(response.status_code, 422)

    async def test_existing_routes(self):
        for path in ("/", "/health"):
            self.assertEqual((await self.client.get(path)).status_code, 200)
