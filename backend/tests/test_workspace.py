import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.main import app
from app.services.library import Library
from test_documents import make_pdf


class WorkspaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_roundtrip(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            index = Library(Path(folder))
            with patch("app.routes.workspace.library", return_value=index), patch(
                "app.services.rag.local_model.generate", side_effect=OSError
            ):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test"
                ) as client:
                    pdf = make_pdf("The library opens at noon.", "",
                                   "ChromaDB stores text and vectors in a local database.")
                    upload = await client.post("/library", files={"file": ("readme.pdf", pdf)})
                    self.assertEqual(upload.status_code, 200)
                    key = upload.json()["id"]
                    query = {"document_id": key, "question": "Where are text and vectors stored?"}
                    reply = await client.post("/chat", json=query)
                    self.assertEqual(reply.status_code, 200)
                    self.assertEqual(reply.json()["engine"], "Source excerpt")
                    self.assertIn("ChromaDB", reply.json()["answer"])
                    self.assertEqual(reply.json()["sources"][0]["page"], 3)
                    self.assertEqual((await client.delete("/library/" + key)).status_code, 204)
                    self.assertEqual((await client.post("/chat", json=query)).status_code, 404)
                    query["question"] = " "
                    self.assertEqual((await client.post("/chat", json=query)).status_code, 422)
