"""Read-only automation skill registry; no external execution."""
import shutil
import importlib.util
import os

MODULES = ("hermes", "cloudflare", "radare2", "rea", "ghidra", "nmap",
           "trace", "mseepee", "sqlite", "kalilinux", "pytorch")

def capabilities():
    result = dict.fromkeys(MODULES, "adapter pending")
    result["sqlite"] = "local library available"
    for name, binary in (("radare2", "radare2"), ("ghidra", "analyzeHeadless"),
                         ("nmap", "nmap"), ("trace", "strace")):
        if shutil.which(binary):
            result[name] = "binary detected; execution adapter pending"
    if importlib.util.find_spec("torch") is not None:
        result["pytorch"] = "library detected; execution adapter pending"
    return result

def report():
    return "MSASoup automation V6 — capability discovery only\n" + "\n".join(
        f"{name}: {status}" for name, status in capabilities().items())

async def automation_command(update, context):
    admin = os.getenv("ADMIN_CHAT_ID", "").strip()
    if not admin.isdecimal() or not update.effective_user or str(update.effective_user.id) != admin:
        return
    if not update.effective_chat or update.effective_chat.type != "private":
        return
    if update.effective_message:
        await update.effective_message.reply_text(report())
