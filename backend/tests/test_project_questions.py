import unittest
from unittest.mock import Mock

from app.services.library import Source
from app.services.structure import project_question


class ProjectQuestions(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.passages.return_value = [
            Source(page=1, text="Projects\nBeacon React.js, Node.js, MongoDB GitHub — Live\n"
                                "◦ Tracks cargo and runs offline.\nGarden"),
            Source(page=1, text="runs offline.\nGarden Portal Python, SQL GitHub\n"
                                "◦ Tracks inventory."),
            Source(page=2, text="Travel Planner\nTech Stack: Go, SQLite\n◦ Plans trips.\n"
                                "Education\nUniversity\nCollaborative projects and training."),
        ]

    def ask(self, question):
        return project_question(self.db, "doc", question)

    def test_position(self):
        for question in ("what tech stack is used in 1st project",
                         "Technologies for project #1?", "first project stack"):
            result = self.ask(question)
            self.assertEqual(result.answer, "Beacon: React.js, Node.js, MongoDB")
            self.assertEqual(result.sources[0].page, 1)
            self.assertNotIn("Garden", result.sources[0].text)

    def test_titles_and_other_positions(self):
        for question in ("Tech stack of garden portal?", "Stack for 2nd project"):
            self.assertEqual(self.ask(question).answer, "Garden Portal: Python, SQL")
        result = self.ask("What tools are in the last project?")
        self.assertEqual(result.answer, "Travel Planner: Go, SQLite")
        self.assertEqual(result.sources[0].page, 2)
        self.assertNotIn("Education", result.sources[0].text)
        self.assertIn("Tracks cargo", self.ask("Explain the first project").answer)

    def test_no_guessing(self):
        self.assertFalse(self.ask("Tech stack of 4th project").sources)
        self.assertIsNone(self.ask("What are my skills?"))
        self.assertIsNone(self.ask("What is the stack of a nonexistent product?"))
        self.db.passages.return_value = [Source(page=1, text="Projects\nMap Lab\n◦ Draw maps.")]
        self.assertIn("No explicit stack", self.ask("1st project stack").answer)
