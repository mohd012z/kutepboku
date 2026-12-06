import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from bot_router import handle_update
from session_manager import SessionManager


class RouterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = TemporaryDirectory()
        self.store = SessionManager(Path(self.temp.name) / "sessions.db")
        self.auth = patch.dict(os.environ, {"TELEGRAM_ALLOWED_USER_IDS": "12345"})
        self.auth.start()

    async def asyncTearDown(self):
        self.auth.stop()
        self.temp.cleanup()

    def message(self, text, user_id=12345):
        update = MagicMock()
        update.effective_user.id = user_id
        update.callback_query = None
        update.message.text = text
        update.message.reply_text = AsyncMock()
        return update

    def callback(self, data, user_id=12345):
        update = MagicMock()
        update.effective_user.id = user_id
        update.message = None
        update.callback_query.data = data
        update.callback_query.answer = AsyncMock()
        update.callback_query.edit_message_text = AsyncMock()
        return update

    async def test_start_persists(self):
        update = self.message("/start")
        await handle_update(update, MagicMock(), store=self.store)
        self.assertEqual(self.store.get_session(12345)[0], "WAITING_FOR_QUERY")
        update.message.reply_text.assert_awaited_once()

    async def test_query_to_selection(self):
        self.store.set_session(12345, "WAITING_FOR_QUERY", {})
        async def provider(query):
            return [{"id": "book_1", "title": "Verified test fixture"}]
        update = self.message("Python Architecture")
        await handle_update(update, MagicMock(), store=self.store, search_provider=provider)
        state, data = self.store.get_session(12345)
        self.assertEqual(state, "SELECTING_BOOK")
        self.assertEqual(data["search_query"], "Python Architecture")
        self.assertEqual(len(data["results"]), 1)
        update.message.reply_text.assert_awaited_once()

    async def test_selection_callback(self):
        self.store.set_session(12345, "SELECTING_BOOK", {
            "results": [{"id": "book_1", "title": "Test book"}],
            "search_token": "abcdef123456", "current_page": 0})
        update = self.callback("sr:b:abcdef123456:book_1")
        await handle_update(update, MagicMock(), store=self.store)
        state, data = self.store.get_session(12345)
        self.assertEqual(state, "CHOOSE_DELIVERY")
        self.assertEqual(data["selected_book"]["id"], "book_1")
        update.callback_query.edit_message_text.assert_awaited_once()

    async def test_stale_callback_rejected(self):
        self.store.set_session(12345, "SELECTING_BOOK", {
            "results": [{"id": "book_1", "title": "Test"}],
            "search_token": "abcdef123456", "current_page": 0})
        update = self.callback("sr:b:000000000000:book_1")
        await handle_update(update, MagicMock(), store=self.store)
        self.assertEqual(self.store.get_session(12345)[0], "SELECTING_BOOK")
        update.callback_query.edit_message_text.assert_not_awaited()

    async def test_unauthorized_user_denied(self):
        update = self.message("/start", user_id=999)
        await handle_update(update, MagicMock(), store=self.store)
        self.assertEqual(self.store.get_session(999)[0], "IDLE")
        update.message.reply_text.assert_not_awaited()

    async def test_cancel_clears_session(self):
        self.store.set_session(12345, "SELECTING_BOOK", {"results": []})
        await handle_update(self.message("/cancel"), MagicMock(), store=self.store)
        self.assertEqual(self.store.get_session(12345), ("IDLE", {}))


if __name__ == "__main__":
    unittest.main()


class MenuTests(RouterTests):
    async def test_start_shows_main_menu(self):
        update = self.message("/start")
        await handle_update(update, MagicMock(), store=self.store)
        kwargs = update.message.reply_text.call_args.kwargs
        callbacks = [b["callback_data"] for row in kwargs["reply_markup"]["inline_keyboard"] for b in row]
        self.assertIn("ui:search", callbacks)

    async def test_find_ebooks_button_starts_search(self):
        update = self.callback("ui:search")
        await handle_update(update, MagicMock(), store=self.store)
        self.assertEqual(self.store.get_session(12345)[0], "WAITING_FOR_QUERY")
        update.callback_query.edit_message_text.assert_awaited_once()

    async def test_home_button_returns_menu(self):
        update = self.callback("ui:home")
        await handle_update(update, MagicMock(), store=self.store)
        kwargs = update.callback_query.edit_message_text.call_args.kwargs
        self.assertIn("reply_markup", kwargs)

    async def test_unbuilt_menu_option_says_unavailable(self):
        update = self.callback("ui:settings")
        await handle_update(update, MagicMock(), store=self.store)
        update.callback_query.answer.assert_awaited_once()
        self.assertTrue(update.callback_query.answer.call_args.kwargs.get("show_alert"))
