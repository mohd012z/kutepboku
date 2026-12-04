"""Register the standalone MSASoup webhook using existing secret storage."""
import json
import os
import re
import urllib.request
import urllib.error

TARGET = "https://msasoup-telegram.ifxhelper.workers.dev/telegram"

def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Missing or invalid bot token")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret):
        raise SystemExit("Missing or invalid matching Worker webhook secret")
    def call(method, payload=None):
        try:
            req = urllib.request.Request(
                "https://api.telegram.org/bot" + token + "/" + method,
                data=json.dumps(payload or {}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.load(response)
            if not data.get("ok"):
                raise SystemExit(method + " rejected")
            return data["result"]
        except urllib.error.HTTPError as exc:
            raise SystemExit(method + " HTTP " + str(exc.code)) from None
        except (OSError, ValueError):
            raise SystemExit(method + " request failed") from None
    if call("getMe").get("username", "").lower() != "mysoupsearchbot":
        raise SystemExit("Bot identity mismatch")
    before = call("getWebhookInfo")
    if before.get("url") not in ("", TARGET):
        raise SystemExit("Unexpected existing webhook; review before replacing")
    if os.environ.get("REGISTER_WEBHOOK") != "true":
        print("Read-only check; target already registered:", before.get("url") == TARGET)
        return
    if call("setWebhook", {"url": TARGET, "secret_token": secret,
                           "allowed_updates": ["message", "callback_query"],
                           "drop_pending_updates": False, "max_connections": 1}) is not True:
        raise SystemExit("Registration rejected")
    after = call("getWebhookInfo")
    if after.get("url") != TARGET:
        raise SystemExit("Webhook verification failed")
    print("Webhook registered and URL verified; pending updates:", after.get("pending_update_count"))
    print("Live command response still requires verification")

if __name__ == "__main__":
    main()
