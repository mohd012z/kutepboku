import tempfile
import unittest
from pathlib import Path
from library_store import LibraryStore

BOOK = {"id": "a" * 16, "title": "Book", "author": "A", "source_url": "https://archive.org/download/x/b.pdf"}


class LibraryStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = LibraryStore(Path(self.tmp.name) / "lib.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_list_per_user(self):
        self.store.add(1, BOOK)
        self.assertEqual([b["id"] for b in self.store.list(1)], [BOOK["id"]])
        self.assertEqual(self.store.list(2), [])

    def test_duplicate_is_ignored(self):
        self.store.add(1, BOOK)
        self.store.add(1, BOOK)
        self.assertEqual(len(self.store.list(1)), 1)

    def test_rejects_bad_book(self):
        with self.assertRaises(ValueError):
            self.store.add(1, dict(BOOK, id="../etc"))
        with self.assertRaises(ValueError):
            self.store.add(1, dict(BOOK, source_url="http://archive.org/x"))
