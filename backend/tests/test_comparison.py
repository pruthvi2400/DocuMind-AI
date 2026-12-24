import unittest
from unittest.mock import Mock

from app.services.comparison import comparison
from app.services.library import Source


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.passages.return_value = [
            Source(page=1, text="Projects\nPine Node.js, SQL, SQL GitHub\n◦ Data tool."),
            Source(page=2, text="Fir NodeJS, SQL GitHub\n◦ Web app.\n"
                               "Cedar Python, Go GitHub\n◦ Other.\nEducation\n"
                               "Example University – Computing"),
        ]

    def ask(self, q):
        return comparison(self.db, "key", q)

    def test_language_count_once_per_project(self):
        result = self.ask("what language is used  mostly")
        self.assertIn("SQL (2 of 3", result.answer)
        self.assertNotIn("JavaScript", result.answer)
        self.assertEqual([s.page for s in result.sources], [1, 2])

    def test_ties_and_aliases(self):
        result = self.ask("what tech is mostl used here")
        self.assertIn("Node.js, SQL (2 of 3", result.answer)

    def test_college_distinct_from_university(self):
        result = self.ask("whats the name of the college")
        self.assertIn("Example University", result.answer)
        self.assertIn("separate college", result.answer)
        self.assertEqual(result.sources[0].page, 2)
        self.db.passages.return_value.append(Source(page=3, text="Lake College"))
        self.assertIn("Lake College", self.ask("Which college?").answer)
        self.assertIn("Example University", self.ask("Which university?").answer)

    def test_scope(self):
        for q in ("What grade did he get in college?", "What tech stack is used in 1st project",
                  "Most common spoken language?", "What is my name?"):
            self.assertIsNone(self.ask(q))

    def test_no_inferred_language(self):
        self.db.passages.return_value = [
            Source(page=1, text="Projects\nExample React.js, Node.js GitHub\n◦ App.")
        ]
        result = self.ask("Which programming language is used most?")
        self.assertIn("couldn't identify", result.answer)
        self.assertNotIn("JavaScript", result.answer)
