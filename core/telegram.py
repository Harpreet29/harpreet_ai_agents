"""Telegram approval. One bot, one chat; every draft's buttons carry the account name."""
import json
import time

import requests

from .common import E, ok

TG = f"https://api.telegram.org/bot{E.get('TELEGRAM_BOT_TOKEN', '')}"
CHAT = str(E.get("TELEGRAM_CHAT_ID", ""))


def latest_offset():
    r = ok(requests.get(f"{TG}/getUpdates", params={"offset": -1}, timeout=30))
    return r["result"][-1]["update_id"] + 1 if r["result"] else None


def send_draft(kind, path, caption, source, account, token):
    """Send a draft with Post/Skip buttons. `token` identifies this run, so taps on
    buttons from an older message can never publish today's draft."""
    kb = {"inline_keyboard": [[{"text": "✅ Post", "callback_data": f"yes|{account}|{token}"},
                               {"text": "❌ Skip", "callback_data": f"no|{account}|{token}"}]]}
    method, field = ("sendVideo", "video") if kind == "reel" else ("sendPhoto", "photo")
    head = f"📌 {account}\n\n"
    tail = f"\n\n⚠️ Verify the shloka/source before approving: {source}"
    text = head + caption[: 1000 - len(head) - len(tail)] + tail
    with open(path, "rb") as fh:
        ok(requests.post(f"{TG}/{method}", data={"chat_id": CHAT, "caption": text,
                         "reply_markup": json.dumps(kb)}, files={field: fh}, timeout=300))


def poll(offset):
    """Wait up to 30s for button taps. Returns (new_offset, [(decision, account, token), ...])."""
    r = ok(requests.get(f"{TG}/getUpdates", params={
        "timeout": 30, "offset": offset, "allowed_updates": json.dumps(["callback_query"])}, timeout=45))
    taps = []
    for u in r["result"]:
        offset = u["update_id"] + 1
        cb = u.get("callback_query")
        if not cb or str(cb["message"]["chat"]["id"]) != CHAT:
            continue
        requests.post(f"{TG}/answerCallbackQuery", data={"callback_query_id": cb["id"]}, timeout=30)
        parts = cb["data"].split("|")
        if len(parts) == 3:
            taps.append(tuple(parts))
    return offset, taps


def say(text):
    requests.post(f"{TG}/sendMessage", data={"chat_id": CHAT, "text": text}, timeout=30)


def send_document(path, caption=""):
    """Attach a file (docx, pdf, md...) to the chat."""
    with open(path, "rb") as fh:
        ok(requests.post(f"{TG}/sendDocument", data={"chat_id": CHAT, "caption": caption[:1000]},
                         files={"document": fh}, timeout=300))
