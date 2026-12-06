import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import telegram_delivery
from telegram_delivery import vetted_downloader, send_to_own_chat


BOOK = {"id": "a" * 16, "title": "Book", "author": "A", "source_url":
        "https://archive.org/download/x/book.pdf", "rights_verified": True, "distribution_allowed": True}


def _resp(status=200, body=b"%PDF-1.4 data", location=None):
    r = MagicMock()
    r.status_code = status
    r.headers = {"Location": location} if location else {}
    r.iter_content.return_value = [body]
    return r


class DownloaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.dest = str(Path(self.tmp.name) / "doc")
        self.public = patch.object(telegram_delivery, "_public_address", return_value=True)
        self.public.start()

    def tearDown(self):
        self.public.stop()
        self.tmp.cleanup()

    def test_rejects_non_archive_host(self):
        with self.assertRaises(PermissionError):
            vetted_downloader("https://example.com/a.pdf", self.dest, 1000, client=MagicMock())

    def test_rejects_http(self):
        with self.assertRaises(PermissionError):
            vetted_downloader("http://archive.org/download/x/a.pdf", self.dest, 1000, client=MagicMock())

    def test_rejects_private_address(self):
        self.public.stop()
        with patch.object(telegram_delivery, "_public_address", return_value=False):
            with self.assertRaises(PermissionError):
                vetted_downloader(BOOK["source_url"], self.dest, 1000, client=MagicMock())
        self.public.start()

    def test_rejects_redirect_off_host(self):
        client = MagicMock()
        client.get.return_value = _resp(302, location="https://evil.example/a.pdf")
        with self.assertRaises(PermissionError):
            vetted_downloader(BOOK["source_url"], self.dest, 1000, client=client)

    def test_enforces_size_cap(self):
        client = MagicMock()
        client.get.return_value = _resp(200, body=b"x" * 2000)
        with self.assertRaises(ValueError):
            vetted_downloader(BOOK["source_url"], self.dest, 100, client=client)

    def test_downloads_within_policy(self):
        client = MagicMock()
        client.get.return_value = _resp(200, body=b"%PDF-1.4 ok")
        vetted_downloader(BOOK["source_url"], self.dest, 1000, client=client)
        self.assertEqual(Path(self.dest).read_bytes(), b"%PDF-1.4 ok")


class SendTests(unittest.TestCase):
    def test_send_requires_confirmation(self):
        with self.assertRaises(PermissionError):
            send_to_own_chat(BOOK, 12345, sender_confirmed=False, downloader=MagicMock(), client=MagicMock())

    def test_send_requires_rights(self):
        with self.assertRaises(PermissionError):
            send_to_own_chat(dict(BOOK, rights_verified=False), 12345, sender_confirmed=True,
                             downloader=MagicMock(), client=MagicMock())

    def test_send_uses_telegram_send_document(self):
        def fake_download(url, dest, max_bytes):
            Path(dest).write_bytes(b"%PDF-1.4 ok")
        client = MagicMock()
        client.post.return_value.json.return_value = {"ok": True, "result": {"message_id": 7}}
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "123:abc"}):
            result = send_to_own_chat(BOOK, 12345, sender_confirmed=True,
                                      downloader=fake_download, client=client)
        self.assertEqual(result["status"], "ACCEPTED")
        self.assertIn("/sendDocument", client.post.call_args.args[0])


import asyncio
import tempfile
from unittest.mock import AsyncMock
from bot_router import handle_update
from session_manager import SessionManager


class DeliveryRouteTests(unittest.TestCase):
    def _run(self, data, store):
        update = MagicMock()
        update.effective_user.id = 12345
        update.message = None
        update.callback_query.data = data
        update.callback_query.answer = AsyncMock()
        update.callback_query.edit_message_text = AsyncMock()
        with patch.dict(os.environ, {"TELEGRAM_ALLOWED_USER_IDS": "12345"}):
            asyncio.run(handle_update(update, MagicMock(), store=store))
        return update

    def test_send_without_selected_book_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            store = SessionManager(Path(d) / "s.db")
            update = self._run("dl:ok", store)
            self.assertTrue(update.callback_query.answer.call_args.kwargs.get("show_alert"))
            update.callback_query.edit_message_text.assert_not_awaited()

    def test_ask_then_confirm_with_selected_book(self):
        with tempfile.TemporaryDirectory() as d:
            store = SessionManager(Path(d) / "s.db")
            store.set_session(12345, "SELECTING_BOOK", {"selected_book": BOOK})
            self._run("dl:ask", store)
            with patch("bot_router.send_to_own_chat", return_value={"status": "ACCEPTED"}) as send:
                update = self._run("dl:ok", store)
            send.assert_called_once()
            self.assertIn("Sent", update.callback_query.edit_message_text.call_args.args[0])
