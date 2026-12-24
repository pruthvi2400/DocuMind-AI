import unittest

from app.services.library import Source
from app.services.structure import section_answer, section_request


class SectionTests(unittest.TestCase):
    def test_credentials(self):
        for q in ("what certificate does he have", "List her certificates",
                  "What certifications are on my CV?", "his credentials"):
            self.assertEqual(section_request(q), "certifications")
        passages = [
            Source(page=1, text="Projects\nUniversity app\nCertifications & Achievements\n"
                                "◦ Example Certified Developer\n◦ Hackathon finalist"),
            Source(page=2, text="◦ Virtual Experience Program\n◦ Statistics Certificate\n"
                                "Education\nCollege Certificate"),
        ]
        result = section_answer("certifications", passages)
        self.assertEqual(result.answer, "• Example Certified Developer\n• Statistics Certificate")
        self.assertEqual([s.page for s in result.sources], [1, 2])

    def test_standalone_heading(self):
        result = section_answer("certifications", [
            Source(page=3, text="Certificates:\n- AWS Cloud Practitioner\nSkills\nLinux"),
        ])
        self.assertEqual(result.answer, "AWS Cloud Practitioner")

    def test_scope(self):
        for q in ("Which skills are needed for Python?", "How do I get a certificate?",
                  "Does he have an Azure certificate?", "When did he finish his education?"):
            self.assertIsNone(section_request(q))
        self.assertFalse(section_answer("certifications", [
            Source(page=1, text="Certifications and Awards\n- Hackathon finalist"),
        ]).sources)

    def test_related_sections(self):
        passages = [Source(page=1, text="Technical Skills\nSQL\nEducation\nMSc")]
        for q, expected in [("List my skills", "SQL"), ("What is his education?", "MSc")]:
            self.assertEqual(section_answer(section_request(q), passages).answer, expected)
