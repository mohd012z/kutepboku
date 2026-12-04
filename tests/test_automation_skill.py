import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from automation_skill import MODULES, capabilities, automation_command

class AutomationTests(unittest.IsolatedAsyncioTestCase):
    def test_registry(self):
        self.assertEqual(len(set(MODULES)), 11)
        self.assertEqual(set(capabilities()), set(MODULES))

    async def test_denied(self):
        msg = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(effective_user=SimpleNamespace(id=2),
            effective_chat=SimpleNamespace(type="private"), effective_message=msg)
        with patch.dict("os.environ", {"ADMIN_CHAT_ID": "1"}):
            await automation_command(update, None)
        msg.reply_text.assert_not_awaited()

    async def test_admin(self):
        msg = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(effective_user=SimpleNamespace(id=1),
            effective_chat=SimpleNamespace(type="private"), effective_message=msg)
        with patch.dict("os.environ", {"ADMIN_CHAT_ID": "1"}):
            await automation_command(update, None)
        msg.reply_text.assert_awaited_once()
