"""Per-user saved-book library (SQLite). Stores references only; never sends or downloads."""
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

BOOK_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class LibraryStore:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("LIBRARY_DB_PATH", "bot_library.db"))
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS library (
                user_id INTEGER NOT NULL, book_id TEXT NOT NULL, title TEXT NOT NULL,
                author TEXT NOT NULL, source_url TEXT NOT NULL,
                PRIMARY KEY (user_id, book_id))""")

    def add(self, user_id, book):
        if type(user_id) is not int or not isinstance(book, dict):
            raise ValueError("Invalid library entry")
        book_id = str(book.get("id", ""))
        url = str(book.get("source_url", ""))
        parsed = urlparse(url)
        if not BOOK_ID.fullmatch(book_id) or parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Invalid book")
        title = str(book.get("title") or "Untitled")[:180]
        author = str(book.get("author") or "Unknown")[:120]
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT OR IGNORE INTO library VALUES (?, ?, ?, ?, ?)",
                       (user_id, book_id, title, author, url))

    def list(self, user_id, limit=20):
        with sqlite3.connect(self.path) as db:
            rows = db.execute("SELECT book_id, title, author, source_url FROM library "
                              "WHERE user_id = ? ORDER BY rowid DESC LIMIT ?", (user_id, int(limit))).fetchall()
        return [{"id": r[0], "title": r[1], "author": r[2], "source_url": r[3]} for r in rows]
