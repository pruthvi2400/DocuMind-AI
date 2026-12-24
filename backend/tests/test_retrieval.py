from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.services.chunking import split_pages
from app.services.library import Library


class RetrievalTests(unittest.TestCase):
    def test_chunks(self):
        parts = list(split_pages(["word " * 401, "", "last"]))
        self.assertEqual([p.page for p in parts], [1, 1, 1, 3])
        self.assertEqual([len(p.text.split()) for p in parts], [192, 192, 81, 1])

    def test_search(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            db = Library(Path(folder))
            pages = ["Office hours are nine to five.", "", "Cedar employees get 17 days of annual vacation."]
            doc = db.add("leave.pdf", pages)
            self.assertEqual(db.add("leave.pdf", pages), doc)
            db.add("other.pdf", ["Cedar employees get 200 vacation days."])
            self.assertEqual(len(db.documents()), 2)
            hits = db.search(doc.id, "How many vacation days do Cedar employees get?")
            self.assertEqual(hits[0].page, 3)
            self.assertFalse(any("200" in source.text for source in hits))
            db.remove(doc.id)
            self.assertEqual(len(db.documents()), 1)
            with self.assertRaises(KeyError):
                db.search(doc.id, "Vacation?")
            self.assertEqual(db.documents()[0].filename, "other.pdf")
