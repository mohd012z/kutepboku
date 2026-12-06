"""Async Telegram update router with injected, verified search results."""
import asyncio
import os
import secrets

from library_store import LibraryStore
from telegram_delivery import send_to_own_chat
from telegram_menu import main_menu, subject_query
from session_manager import SessionManager
from search_pagination import build_search_keyboard, new_search_session, process_search_callback

db = None


def session_store():
    global db
    if db is None:
        db = SessionManager(os.getenv("BOT_DB_PATH", "bot_sessions.db"))
    return db


async def handle_update(update, context, *, search_provider=None, store=None):
    store = store or session_store()
    user = getattr(update, "effective_user", None)
    if user is None:
        return
    user_id = user.id
    allowed = {int(value.strip()) for value in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split(",")
               if value.strip().isdigit()}
    if user_id not in allowed:
        callback = getattr(update, "callback_query", None)
        if callback is not None:
            await callback.answer("Not authorized", show_alert=True)
        return
    callback = getattr(update, "callback_query", None)
    if callback is not None and str(callback.data or "").startswith("dl:") and str(callback.data) != "dl:save":
        await handle_delivery_callback(callback, user_id, store)
        return
    if callback is not None and str(callback.data or "") == "dl:save":
        await handle_save_callback(callback, user_id, store)
        return
    if callback is not None and str(callback.data or "").startswith("ui:"):
        await handle_menu_callback(callback, user_id, store, search_provider)
        return
    if callback is not None:
        result = process_search_callback(
            user_id, callback.data, load_session=store.get_session,
            save_session=store.set_session, clear_session=store.clear_session)
        await callback.answer("" if result["ok"] else result["error"],
                              show_alert=not result["ok"])
        if not result["ok"]:
            return
        if result["action"] == "page":
            await callback.edit_message_text(
                "Choose an eBook", reply_markup=result["keyboard"])
        elif result["action"] == "selected":
            await callback.edit_message_text(
                "Selected: " + str(result["book"]["title"]) + "\nChoose delivery.",
                reply_markup={"inline_keyboard": [
                    [{"text": "✈️ Send to Telegram", "callback_data": "dl:ask"}],
                    [{"text": "⭐ Save to Library", "callback_data": "dl:save"}],
                    [{"text": "🔙 Back to results", "callback_data": "ui:home"}]]})
        elif result["action"] == "cancel":
            await callback.edit_message_text("Search cancelled.")
        return
    message = getattr(update, "message", None)
    if message is None or not isinstance(getattr(message, "text", None), str):
        return
    text = message.text.strip()
    if text == "/cancel":
        store.clear_session(user_id)
        await message.reply_text("Cancelled.")
        return
    if text == "/start":
        store.set_session(user_id, "WAITING_FOR_QUERY", {})
        home = main_menu()
        await message.reply_text(home["text"], reply_markup=home["reply_markup"])
        return
    state, _ = store.get_session(user_id)
    if state != "WAITING_FOR_QUERY" or not text:
        await message.reply_text("Send /start to begin a search.")
        return
    if search_provider is None:
        await message.reply_text("Search is not configured yet.")
        return
    results = await search_provider(text)
    if not isinstance(results, list) or not results:
        await message.reply_text("No verified books found.")
        return
    token = secrets.token_hex(6)
    data = new_search_session(text, results, token)
    store.set_session(user_id, "SELECTING_BOOK", data)
    await message.reply_text(
        "Choose an eBook", reply_markup=build_search_keyboard(results, 0, token))


MENU_UNAVAILABLE = "This option is not available yet."


async def handle_menu_callback(callback, user_id, store, search_provider=None):
    """Route main-menu buttons (ui:*). Unbuilt options say so instead of doing nothing."""
    action = str(callback.data)
    if action == "ui:search":
        store.set_session(user_id, "WAITING_FOR_QUERY", {})
        await callback.answer("")
        await callback.edit_message_text("Send an eBook search topic.")
    elif action == "ui:library":
        books = session_library().list(user_id)
        if not books:
            text = "Your library is empty. Save a book after selecting it."
        else:
            text = "📚 My Library\n" + "\n".join(
                "• " + b["title"] + " — " + b["author"] for b in books)
        await callback.answer("")
        await callback.edit_message_text(text, reply_markup={"inline_keyboard": [
            [{"text": "🔙 Home", "callback_data": "ui:home"}]]})
    elif action == "ui:home":
        home = main_menu()
        await callback.answer("")
        await callback.edit_message_text(home["text"], reply_markup=home["reply_markup"])
    elif action.startswith("ui:cat:"):
        topic = subject_query(_index(action, "ui:cat:"))
        if topic is None or search_provider is None:
            await callback.answer(MENU_UNAVAILABLE, show_alert=True)
            return
        await callback.answer("Searching…")
        results = await search_provider(topic)
        if not isinstance(results, list) or not results:
            await callback.edit_message_text("No verified books found for " + topic + ".")
            return
        token = secrets.token_hex(6)
        store.set_session(user_id, "SELECTING_BOOK", new_search_session(topic, results, token))
        await callback.edit_message_text("Choose an eBook",
                                         reply_markup=build_search_keyboard(results, 0, token))
    else:
        await callback.answer(MENU_UNAVAILABLE, show_alert=True)


def _index(action, prefix):
    raw = action[len(prefix):]
    return int(raw) if raw.isdigit() else None


async def handle_delivery_callback(callback, user_id, store):
    """Two-step send to the user's own Telegram chat: ask, then confirm."""
    action = str(callback.data)
    state, data = store.get_session(user_id)
    book = data.get("selected_book") if isinstance(data, dict) else None
    if state != "SELECTING_BOOK" or not isinstance(book, dict):
        await callback.answer("Select a book first.", show_alert=True)
        return
    if action == "dl:ask":
        await callback.answer("")
        await callback.edit_message_text(
            "Send \"" + str(book.get("title", ""))[:120] + "\" to your Telegram chat?",
            reply_markup={"inline_keyboard": [
                [{"text": "✅ Confirm send", "callback_data": "dl:ok"}],
                [{"text": "🔙 Cancel", "callback_data": "ui:home"}]]})
        return
    if action != "dl:ok":
        await callback.answer(MENU_UNAVAILABLE, show_alert=True)
        return
    await callback.answer("Sending…")
    try:
        result = await asyncio.to_thread(send_to_own_chat, book, user_id, sender_confirmed=True)
        await callback.edit_message_text("✅ Sent to your Telegram chat." if result.get("status") == "ACCEPTED"
                                         else "Send status: " + str(result.get("status")))
    except (PermissionError, ValueError, RuntimeError, OSError):
        await callback.edit_message_text("Could not send this book. Try another one.")
    store.clear_session(user_id)


_library = None


def session_library():
    global _library
    if _library is None:
        _library = LibraryStore()
    return _library


async def handle_save_callback(callback, user_id, store):
    state, data = store.get_session(user_id)
    book = data.get("selected_book") if isinstance(data, dict) else None
    if state != "SELECTING_BOOK" or not isinstance(book, dict):
        await callback.answer("Select a book first.", show_alert=True)
        return
    try:
        session_library().add(user_id, book)
    except ValueError:
        await callback.answer("This book cannot be saved.", show_alert=True)
        return
    await callback.answer("Saved to My Library.")
