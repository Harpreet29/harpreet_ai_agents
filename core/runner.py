"""Runs every agent in agents/: draft all -> one Telegram approval round -> publish approved ones.

Why one round instead of one agent after another: all drafts reach Telegram at once, so you can
approve them in any order, and a single poller reads the button taps (two pollers on one bot
would steal each other's taps).
"""
import datetime as dt
import importlib
import json
import os
import sys
import time
from zoneinfo import ZoneInfo

from . import instagram, telegram
from .common import E, SHARED_SECRETS, load_secrets_json, secret_name
from .media import build_media

WAIT_MIN = int(E.get("WAIT_MINUTES", "180"))
AGENTS_DIR = "agents"


class Account:
    """One Instagram account = one folder in agents/ with an agent.py."""

    def __init__(self, name, module):
        self.name, self.mod = name, module
        self.suffix = getattr(module, "SECRETS", name.upper())
        self.dir = f"{AGENTS_DIR}/{name}"
        self.history_path = f"{self.dir}/history.json"

    def sec(self, key, required=True):
        n = secret_name(self.suffix, key)
        v = E.get(n, "")
        if required and not v:
            raise RuntimeError(f"Missing secret: {n}")
        return v

    @property
    def handle(self):
        return self.sec("HANDLE", required=False) or "@yourhandle"

    def history(self):
        try:
            return json.load(open(self.history_path))
        except Exception:
            return []

    def save_history(self, now, topic, source):
        hist = self.history()
        hist.append({"date": f"{now:%Y-%m-%d}", "topic": topic, "source": source})
        json.dump(hist, open(self.history_path, "w"), ensure_ascii=False, indent=1)


def discover():
    """Every folder in agents/ that has an agent.py (folders starting with _ are ignored).
    Set ONLY_AGENTS=shiv,krishna to run a subset."""
    only = {x.strip() for x in E.get("ONLY_AGENTS", "").split(",") if x.strip()}
    out = []
    for name in sorted(os.listdir(AGENTS_DIR)):
        if name.startswith(("_", ".")) or not os.path.exists(f"{AGENTS_DIR}/{name}/agent.py"):
            continue
        if only and name not in only:
            continue
        out.append(Account(name, importlib.import_module(f"{AGENTS_DIR}.{name}.agent")))
    return out


def draft(acct, now, token):
    """Phase 1 for one account: generate, render, send to Telegram. Returns what publish needs."""
    print(f"[{acct.name}] drafting")
    acct.sec("IG_USER_ID"), acct.sec("IG_ACCESS_TOKEN")  # fail early if the account isn't set up
    kind = "reel" if now.weekday() in acct.mod.REEL_DAYS else "image"
    topic = acct.mod.topic(now)
    recent = [h["source"] for h in acct.history()[-30:] if h.get("source")]
    c = acct.mod.generate(now, recent)
    media = build_media(c, kind, f"out/{acct.name}", acct.handle, getattr(acct.mod, "STYLE", None),
                        acct.dir, now.timetuple().tm_yday)
    tags = " ".join(h if h.startswith("#") else "#" + h for h in (x.replace(" ", "") for x in c["hashtags"][:5]))
    caption = f"{c['caption']}\n\n{tags}"
    telegram.send_draft(kind, media, caption, c.get("source", ""), acct.name, token)
    return {"acct": acct, "kind": kind, "media": media, "caption": caption,
            "topic": topic, "source": c.get("source", "")}


def finish(item, now):
    """Phase 2 for one approved draft: upload, publish, record history."""
    a = item["acct"]
    post_id = instagram.publish(item["kind"], instagram.upload(item["media"], item["kind"]), item["caption"],
                                a.sec("IG_USER_ID"), a.sec("IG_ACCESS_TOKEN"))
    a.save_history(now, item["topic"], item["source"])
    telegram.say(f"✅ {a.name}: posted to Instagram (id {post_id})")


def main():
    load_secrets_json()
    for k in SHARED_SECRETS:
        if not E.get(k):
            sys.exit(f"Missing secret: {k}")
    now = dt.datetime.now(ZoneInfo(E.get("TZ_NAME", "Asia/Kolkata")))
    token = str(int(time.time()))
    accounts = discover()
    if not accounts:
        sys.exit("No agents found in agents/")

    offset = telegram.latest_offset()  # taken before any draft is sent
    pending, failed = {}, []
    for a in accounts:
        try:
            pending[a.name] = draft(a, now, token)
        except Exception as e:  # one broken account must not stop the others
            failed.append(a.name)
            print(f"[{a.name}] FAILED: {e}", file=sys.stderr)
            telegram.say(f"❌ {a.name}: could not prepare today's post.\n{str(e)[:300]}")

    deadline = time.time() + WAIT_MIN * 60
    while pending and time.time() < deadline:
        offset, taps = telegram.poll(offset)
        for decision, name, tok in taps:
            if tok != token or name not in pending:
                continue  # a button from an older message, or already handled
            item = pending.pop(name)
            if decision != "yes":
                telegram.say(f"Skipped today's post for {name}.")
                continue
            try:
                finish(item, now)
            except Exception as e:
                failed.append(name)
                print(f"[{name}] PUBLISH FAILED: {e}", file=sys.stderr)
                telegram.say(f"❌ {name}: posting failed.\n{str(e)[:300]}")
    for name in pending:
        telegram.say(f"⏰ No reply for {name}, so today's post was skipped.")
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")
