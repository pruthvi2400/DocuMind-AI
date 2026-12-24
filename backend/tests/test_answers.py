import unittest
from unittest.mock import patch

from app.services.library import Source
from app.services.rag import respond


class AnswerTests(unittest.TestCase):
    sources = [Source(page=4, text="The cap is 17 days.", score=0.83)]

    @patch("app.services.rag.gemini")
    @patch("app.services.rag.local_model.generate")
    def test_local_only(self, generate, cloud):
        generate.return_value = '{"answer":"The cap is 17 days.","citations":[1]}'
        reply = respond("What is the cap?", self.sources, "local")
        self.assertEqual(reply.sources[0].page, 4)
        self.assertEqual(reply.answer, "The cap is 17 days.")
        cloud.assert_not_called()
        generate.return_value = '{"answer":"The cap is 70 days.","citations":[1]}'
        reply = respond("Cap?", self.sources, "local")
        self.assertNotIn("70", reply.answer)
        self.assertTrue(reply.engine.startswith("Source"))

    @patch("app.services.rag.local_model.generate", side_effect=OSError)
    @patch("app.services.rag.gemini")
    def test_cloud(self, cloud, generate):
        cloud.return_value = '{"answer":"17 days","citations":[1]}'
        self.assertEqual(respond("Cap?", self.sources, "gemini").engine, "Gemini")
        cloud.return_value = '{"answer":"17 days","citations":[0]}'
        self.assertTrue(respond("Cap?", self.sources, "gemini").engine.startswith("Source"))
        cloud.side_effect = TimeoutError
        self.assertIn("Gemini", respond("Cap?", self.sources, "gemini").notice)

    def test_no_match(self):
        self.assertFalse(respond("Why?", [], "local").sources)
