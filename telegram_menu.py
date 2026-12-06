"""Main Telegram menu. Subject categories run ebook search; unbuilt items say so.

Callback data is index-based (ui:cat:<n>, ui:na:<n>) so it stays well under Telegram's 64-byte limit.
"""

SUBJECTS = [
    ("🤖 Machine Learning", "machine learning"),
    ("🧠 Artificial Intelligence", "artificial intelligence"),
    ("💻 Computer Science", "computer science"),
    ("📐 Mathematics", "mathematics"),
    ("⚛️ Physics", "physics"),
    ("🧪 Chemistry", "chemistry"),
    ("🧬 Biology", "biology"),
    ("📜 Philosophy", "philosophy"),
    ("🏛️ History", "history"),
    ("📈 Economics", "economics"),
    ("🧩 Psychology", "psychology"),
    ("🩺 Medicine", "medicine"),
]

# Shown in the menu but not built yet. Hacking, reverse engineering, scam downloads,
# user-check tools, and unverifiable third-party links are intentionally excluded.
UNBUILT = [
    "✨ Find ALL (ebooks + apps)",
    "🔬 Research any subject",
    "❓ Ask me anything",
    "🏷️ MQL5 EAs/Indicators",
    "🛠️ Automation Tools",
    "📣 AI Marketing",
    "🪞 Web & App Cloning",
    "📱 Termux",
    "💱 Forex (info+tools+books)",
    "🪄 Prompt Forge",
    "🧠 Agent (level & learning)",
    "🎓 Learning & School",
    "⚙️ Delivery Settings",
]


def main_menu():
    rows = []
    rows.append([{"text": "🔎 Find eBooks", "callback_data": "ui:search"}])
    rows.append([{"text": "📚 My Library", "callback_data": "ui:library"}])
    for i in range(0, len(SUBJECTS), 2):
        row = [{"text": label, "callback_data": "ui:cat:%d" % idx}
               for idx, (label, _) in enumerate(SUBJECTS[i:i + 2], start=i)]
        rows.append(row)
    for idx, label in enumerate(UNBUILT):
        rows.append([{"text": label, "callback_data": "ui:na:%d" % idx}])
    return {"text": "📚 msasoup · eBook Assistant\nPick a category or tap Find eBooks.",
            "reply_markup": {"inline_keyboard": rows}}


def subject_query(index):
    """Return the search topic for a category index, or None if out of range."""
    if type(index) is not int or not 0 <= index < len(SUBJECTS):
        return None
    return SUBJECTS[index][1]
