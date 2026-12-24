import unittest
from unittest.mock import Mock

from app.services.library import Document, Source
from app.services.structure import header_name, intent, read_structure


class StructureTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.doc = Document(id="test", filename="sample.pdf", page_count=2, chunks=2, created="")
        self.db.opening.return_value = (self.doc, [
            Source(page=1, text="Ada Li\ncontact@example.org\nIntroduction\nText"),
            Source(page=2, text="Technical Skills\nPython\nEducation\nBSc"),
        ])

    def test_short_name_and_typo(self):
        for q in ("what the name of the person whos resume it is",
                  "Whose resume is this?", "What is my name?", "Who is the candidate?"):
            self.assertEqual(intent(q), "identity")
            result = read_structure(self.db, "test", intent(q))
            self.assertIn("Ada Li", result.answer)
            self.assertEqual(result.sources[0].text, "Ada Li")

    def test_overview(self):
        q = "what are you able to see"
        self.assertEqual(intent(q), "overview")
        result = read_structure(self.db, "test", intent(q))
        self.assertIn("Education", result.answer)
        self.assertEqual([s.page for s in result.sources], [1, 2])
        self.assertNotIn("@", result.answer)

    def test_regular_queries(self):
        for q in ("What is the company name?", "What are my skills?",
                  "Who is the candidate's manager?", "What is the price of bitcoin?"):
            self.assertIsNone(intent(q))

    def test_no_guessing(self):
        self.assertIsNone(header_name("Software Engineer\nEducation"))
        self.db.opening.return_value = (self.doc, [Source(page=1, text="Quick Guide\nOverview")])
        result = read_structure(self.db, "test", "identity")
        self.assertNotIn("Quick Guide", result.answer)
    def test_name_in_resume(self):
        for q in ("whats the name in resume", "What's the name in this CV?",
                  "What is the name on the résumé?"):
            self.assertEqual(intent(q), "identity")
            self.assertIn("Ada Li", read_structure(self.db, "test", intent(q)).answer)
        self.assertIsNone(header_name("Example University"))
        self.assertIsNone(intent("What is the university name in my resume?"))

    def test_projects_across_chunks(self):
        self.db.opening.return_value = (self.doc, [
            Source(page=1, text="Projects\nOrchid React.js, Node.js GitHub\n◦ Developed an app.\nCity Portal"),
            Source(page=1, text="an app.\nCity Portal Python, SQL GitHub\n◦ Built a dashboard."),
            Source(page=2, text="Map Lab\n• Built a map.\nEducation\nExample University\n"
                                 "◦ Collaborative projects and technical learning activities."),
        ])
        for q in ("name projects in resume", "List my projects", "What are the project names?",
                  "What projects have I completed?"):
            self.assertEqual(intent(q), "projects")
            result = read_structure(self.db, "test", intent(q))
            self.assertEqual(result.answer.splitlines()[1:], ["1. Orchid", "2. City Portal", "3. Map Lab"])
            self.assertEqual([s.page for s in result.sources], [1, 2])
            self.assertNotIn("University", result.sources[1].text)
        self.assertIsNone(intent("Which projects use Python?"))

    def test_no_projects_section(self):
        result = read_structure(self.db, "test", "projects")
        self.assertFalse(result.sources)
