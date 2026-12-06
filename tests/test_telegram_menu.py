import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, MagicMock, patch

from bot_router import handle_update
from session_manager import SessionManager
from telegram_menu import main_menu, subject_query, SUBJECTS, UNBUILT


def _labels(menu):
    return [b["text"] for row in menu["reply_markup"]["inline_keyboard"] for b in row]


class MainMenuContentTests(unittest.TestCase):
    def test_subjects_and_unbuilt_items_present(self):
        labels = _labels(main_menu())
        for label, _ in SUBJECTS:
            self.assertIn(label, labels)
        for label in UNBUILT:
            self.assertIn(label, labels)

    def test_excluded_items_absent(self):
        text = " ".join(_labels(main_menu())).lower()
        for banned in ("hacking", "pen-test", "reverse engineering", "download site", "user check", "jio"):
            self.assertNotIn(banned, text)

    def test_subject_query_bounds(self):
        self.assertEqual(subject_query(0), "machine learning")
        self.assertIsNone(subject_query(99))
        self.assertIsNone(subject_query("0"))


class MainMenuRouteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.store = SessionManager(Path(self.temp.name) / "sessions.db")
        self.auth = patch.dict(os.environ, {"TELEGRAM_ALLOWED_USER_IDS": "12345"})
        self.auth.start()

    async def asyncTearDown(self):
        self.auth.stop()
        self.temp.cleanup()

    def callback(self, data):
        update = MagicMock()
        update.effective_user.id = 12345
        update.message = None
        update.callback_query.data = data
        update.callback_query.answer = AsyncMock()
        update.callback_query.edit_message_text = AsyncMock()
        return update

    async def test_category_runs_search_and_shows_results(self):
        seen = []
        async def provider(topic):
            seen.append(topic)
            return [{"id": "book_1", "title": "Intro to ML"}]
        update = self.callback("ui:cat:0")
        await handle_update(update, MagicMock(), store=self.store, search_provider=provider)
        self.assertEqual(seen, ["machine learning"])
        self.assertEqual(self.store.get_session(12345)[0], "SELECTING_BOOK")
        update.callback_query.edit_message_text.assert_awaited_once()

    async def test_category_with_no_results_says_so(self):
        async def provider(topic):
            return []
        update = self.callback("ui:cat:1")
        await handle_update(update, MagicMock(), store=self.store, search_provider=provider)
        self.assertIn("No verified books", update.callback_query.edit_message_text.call_args.args[0])

    async def test_unbuilt_item_says_not_available(self):
        update = self.callback("ui:na:0")
        await handle_update(update, MagicMock(), store=self.store, search_provider=AsyncMock())
        self.assertTrue(update.callback_query.answer.call_args.kwargs.get("show_alert"))

    async def test_bad_category_index_rejected(self):
        update = self.callback("ui:cat:999")
        await handle_update(update, MagicMock(), store=self.store, search_provider=AsyncMock())
        self.assertTrue(update.callback_query.answer.call_args.kwargs.get("show_alert"))


class LibraryTests(unittest.TestCase):
    def test_my_library_is_a_real_button(self):
        self.assertIn("ui:library", [b["callback_data"] for row in main_menu()["reply_markup"]["inline_keyboard"] for b in row])
        self.assertNotIn("📚 My Library", UNBUILT)
