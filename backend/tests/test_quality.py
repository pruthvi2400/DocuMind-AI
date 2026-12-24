import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.main import app
from app.services.library import Library, Source
from app.services.rag import respond, validate
from app.services.retrieval import cost, retrieve


class RetrievalQuality(unittest.TestCase):
    def test_hybrid_finds_rare_identifier_and_excludes_other_docs(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            db = Library(Path(folder))
            pages = ["A schedule for maintenance and repairs. " * 13 for _ in range(23)]
            doc = db.add("manual.pdf", pages + ["AX-907 gasket replacement every 22 days."])
            db.add("other.pdf", ["AX-907 manual: AX-907 replacement after 99 days"])
            result = retrieve(db, doc.id, "AX-907 maintenance schedule?", "", 3700)
            self.assertEqual(result.strategy, "Hybrid search")
            self.assertEqual(result.sources[0].page, 24)
            self.assertLessEqual(sum(map(cost, result.sources)), 3700)
            self.assertNotIn("99 days", str(result.sources))

    def test_paraphrase_and_invalid_sources(self):
        src = [Source(page=5, text="A night shift lasts 8 hours.")]
        reply = validate('{"answer":"The shift is 8 hours long.","citations":[1]}', src, "test")
        self.assertEqual(reply.sources[0].page, 5)
        for raw in ('{"answer":"The shift lasts 12 hours.","citations":[1]}',
                    '{"answer":"The shift lasts 8 hours.","citations":[2]}',
                    '{"answer":"The shift lasts 8 hours.","citations":[true]}',
                    '{"answer":"Missing IDs","citations":[]}'):
            with self.assertRaises(ValueError):
                validate(raw, src, "test")

    @patch("app.services.rag.local_model.generate")
    @patch("app.services.rag.gemini")
    def test_cloud_first_and_invalid_key_fallback(self, cloud, local):
        src = [Source(page=1, text="Blue gulls nest in June.")]
        cloud.return_value = '{"answer":"June","citations":[1]}'
        self.assertEqual(respond("When?", src, "gemini").engine, "Gemini")
        local.assert_not_called()
        cloud.side_effect = ValueError("API_KEY_INVALID")
        local.return_value = '{"answer":"In June","citations":[1]}'
        reply = respond("When?", src, "gemini")
        self.assertIn("rejected", reply.notice)
        self.assertIn("this answer only", reply.notice)
        self.assertEqual(reply.answer, "In June")


class ChatMemory(unittest.IsolatedAsyncioTestCase):
    async def test_history_and_full_document(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            db = Library(Path(folder))
            doc = db.add("survey.pdf", ["Mina led the survey.", "", "The trial lasted 5 days."])
            with patch("app.routes.workspace.library", return_value=db), patch(
                "app.services.rag.local_model.generate",
                return_value='{"answer":"Mina led it.","citations":[1]}'
            ) as generate, patch("app.services.rag.gemini") as cloud:
                turn = {"document_id": doc.id, "question": "What is the topic?",
                        "answer": "The survey."}
                body = {"document_id": doc.id, "question": "Who led it?", "history": [turn]}
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test"
                ) as client:
                    result = (await client.post("/chat", json=body)).json()
                    self.assertEqual(result["strategy"], "Full PDF")
                    self.assertEqual(result["answer"], "Mina led it.")
                    prompt = json.loads(generate.call_args.args[0])
                    self.assertEqual([row["page"] for row in prompt["evidence"]], [1, 3])
                    self.assertIn("The survey.", str(prompt["previous_turns_for_reference_only"]))
                    turn["document_id"] = "1" * 64
                    self.assertEqual((await client.post("/chat", json=body)).status_code, 422)
                    cloud.assert_not_called()
