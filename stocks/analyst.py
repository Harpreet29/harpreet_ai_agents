#!/usr/bin/env python3
"""Stock analyst agent. Run from the repo root.

  python -m stocks.analyst briefing
      Daily technical briefing on stocks/watchlist.txt, sent to Telegram as a message.

  python -m stocks.analyst research --company "Name" --ticker NAME.NS --skill deep-dive [--peers A.NS,B.NS] [--no-web]
      Long report using one of the skills in skills/ (deep-dive, growth-triggers, forensic-audit, forecast-model).
      Sends a short summary as a message and the full report as a Word file.

Every option can also come from an environment variable (COMPANY, TICKER, SKILL, PEERS, WEB_SEARCH),
which is how the GitHub workflow passes them.
"""
# Load the repo secrets BEFORE importing core.telegram (it reads the bot token at import time).
from core.common import load_secrets_json

load_secrets_json()

import argparse
import base64
import datetime as dt
import glob
import os
import re
import sys
from zoneinfo import ZoneInfo

from anthropic import Anthropic, APIStatusError

from core import telegram
from core.common import E, MODEL
from stocks import data

WATCHLIST = "stocks/watchlist.txt"
FOOTER = "\n\nAutomated analysis from public data. Not financial advice; verify before acting."
RESEARCH_SKILLS = ("deep-dive", "growth-triggers", "forensic-audit", "forecast-model")
MAX_OUTPUT_TOKENS = int(E.get("MAX_OUTPUT_TOKENS", "20000"))
MAX_PDFS, MAX_PDF_BYTES = 5, 24 * 1024 * 1024

RUN_RULES = """This is an automated, unattended run. Nobody can answer questions, upload files or confirm anything.
- Never ask the user questions and never ask for documents, confirmations or preferences. If something is missing, state the assumption you are making, or write "Not available", and carry on.
- Use only the data given in the user message, any attached documents, and (if you have a web search tool) what you find with it. Never invent figures, quotes, filings or events. Say where each important number comes from, and mark anything you could not verify.
- Do not describe your process or your searching. Output only the finished deliverable.
- Do not give buy / sell / hold recommendations or target prices. Illustrative scenario valuations are fine only where the skill asks for them.
- Today's date: {date}.

"""


def now_ist():
    return dt.datetime.now(ZoneInfo(E.get("TZ_NAME", "Asia/Kolkata")))


def read_skill(name, **fill):
    text = open(f"skills/{name}/SKILL.md", encoding="utf-8").read()
    for k, v in fill.items():
        text = text.replace("{" + k + "}", v)
    return text


def system_prompt(skill_name, **fill):
    return RUN_RULES.format(date=f"{now_ist():%A, %d %B %Y}") + read_skill(skill_name, **fill)


def text_of(msg):
    return "".join(b.text for b in msg.content if b.type == "text")


def send_long(text):
    """Telegram messages max out at 4096 characters, so split on line breaks."""
    while text:
        if len(text) <= 4000:
            telegram.say(text)
            return
        cut = text.rfind("\n", 0, 4000)
        cut = cut if cut > 0 else 4000
        telegram.say(text[:cut])
        text = text[cut:].lstrip("\n")


# ----------------------------------------------------------------------------- daily briefing
def briefing():
    watch = [t.strip() for t in open(WATCHLIST, encoding="utf-8") if t.strip() and not t.strip().startswith("#")]
    lines, failed = [], []
    for t in watch:
        try:
            lines.append(data.indicators(t))
        except Exception as e:  # one bad ticker must not stop the briefing
            failed.append(t)
            lines.append(f"{t}: data unavailable ({str(e)[:80]})")
            print(f"[{t}] {e}", file=sys.stderr)
    if not lines or len(failed) == len(lines):
        telegram.say("❌ Stock briefing: could not fetch data for any ticker.")
        sys.exit("No data")
    try:
        msg = Anthropic().messages.create(
            model=MODEL, max_tokens=2500, system=system_prompt("daily-briefing"),
            messages=[{"role": "user", "content": f"Date: {now_ist():%A, %d %B %Y}\n\nWatchlist data:\n" + "\n".join(lines)}])
    except Exception as e:
        telegram.say(f"❌ Stock briefing failed: {str(e)[:300]}")
        raise
    send_long(text_of(msg).strip() + FOOTER)
    if failed:
        sys.exit(f"Sent, but no data for: {', '.join(failed)}")


# ----------------------------------------------------------------------------- research
def load_documents(ticker):
    """PDFs and text files you put in research/<TICKER>/ (e.g. concall transcripts, annual reports)."""
    blocks, notes, size = [], [], 0
    folders = [f"research/{ticker}", f"research/{ticker.split('.')[0]}"]
    files = sorted({f for d in folders for f in glob.glob(f"{d}/*")})
    pdfs = 0
    for f in files:
        name = os.path.basename(f)
        low = f.lower()
        if low.endswith(".pdf"):
            n = os.path.getsize(f)
            if pdfs >= MAX_PDFS or size + n > MAX_PDF_BYTES:
                notes.append(f"Skipped (size limit): {name}")
                continue
            blocks.append({"type": "document", "title": name,
                           "source": {"type": "base64", "media_type": "application/pdf",
                                      "data": base64.b64encode(open(f, "rb").read()).decode()}})
            pdfs, size = pdfs + 1, size + n
        elif low.endswith((".txt", ".md")):
            body = open(f, encoding="utf-8", errors="ignore").read()[:60000]
            blocks.append({"type": "text", "text": f"Attached document {name}:\n{body}"})
    return blocks, notes


def generate(system, content, web):
    """Stream a long answer. Handles very long outputs (max_tokens) and long web searches (pause_turn)
    by continuing until the model is done. Returns (text, web_used)."""
    client = Anthropic()
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 15}] if web else None
    messages = [{"role": "user", "content": content}]
    parts = []
    for _ in range(8):
        kw = dict(model=MODEL, max_tokens=MAX_OUTPUT_TOKENS, system=system, messages=messages)
        if tools:
            kw["tools"] = tools
        try:
            with client.messages.stream(**kw) as s:
                msg = s.get_final_message()
        except APIStatusError as e:
            if tools and not parts and e.status_code == 400:  # web search not enabled for this key: go without
                print(f"Web search unavailable ({str(e)[:200]}), continuing without it.")
                tools, web = None, False
                continue
            raise
        chunk = text_of(msg)
        parts.append(chunk)
        if msg.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": msg.content})
        elif msg.stop_reason == "max_tokens":
            piece = [{"type": "text", "text": chunk or "..."}]
            if messages[-1]["role"] == "assistant":  # a paused search turn is already the last message: extend it
                prev = messages[-1]["content"]
                messages[-1] = {"role": "assistant", "content": (prev if isinstance(prev, list) else [{"type": "text", "text": prev}]) + piece}
            else:
                messages.append({"role": "assistant", "content": piece})
            messages.append({"role": "user", "content": "Continue exactly where you stopped. Do not repeat anything."})
        else:
            break
    return "".join(parts).strip(), web


def summarize(report):
    msg = Anthropic().messages.create(
        model=MODEL, max_tokens=700,
        system="You write short plain-text Telegram summaries of research reports. No markdown, no asterisks, no recommendation to buy or sell.",
        messages=[{"role": "user", "content":
                   "Summarize this report in under 1400 characters: the headline conclusion, the top 3 findings or triggers, "
                   "the top 3 risks or red flags, and the key things to monitor.\n\n" + report[:120000]}])
    return text_of(msg).strip()


def research(a):
    from stocks import report  # imports matplotlib; only needed here

    company, ticker, skill = a.company.strip(), a.ticker.strip().upper(), a.skill
    if not company or not re.fullmatch(r"[A-Z0-9.^&_-]{1,30}", ticker):
        sys.exit("Need --company and a valid --ticker (letters, digits, . ^ & _ -)")
    if skill not in RESEARCH_SKILLS:
        sys.exit(f"--skill must be one of: {', '.join(RESEARCH_SKILLS)}")
    peers = [p.strip().upper() for p in a.peers.split(",") if re.fullmatch(r"[A-Za-z0-9.^&_-]{1,30}", p.strip())]
    web = a.web
    print(f"Research: {company} ({ticker}) | skill {skill} | peers {peers} | web search {web}")

    telegram.say(f"⏳ Started {skill} for {company}. A long report can take 10 to 25 minutes.")
    try:
        pack = data.data_pack(ticker, peers)
        docs, notes = load_documents(ticker)
        user_text = (f"Company: {company}\nTicker: {ticker}\nDate: {now_ist():%d %B %Y}\n\n"
                     f"DATA PACK (Yahoo Finance; check it against other sources where you can):\n{pack}\n"
                     + ("\n".join(notes) + "\n" if notes else "")
                     + (f"\n{len(docs)} document(s) are attached." if docs else "\nNo documents are attached."))
        text, web_used = generate(system_prompt(skill, COMPANY=company, TICKER=ticker), docs + [{"type": "text", "text": user_text}], web)
        text, events = report.extract_events(text)

        out = f"out/research/{ticker}"
        os.makedirs(out, exist_ok=True)
        chart = None
        if skill == "deep-dive":
            try:
                report.price_chart(data.price_history(ticker), f"{company} - 5-year price", events, f"{out}/chart.png")
                chart = f"{out}/chart.png"
            except Exception as e:
                print("chart failed:", e)
        path = report.to_docx(text, f"{company} - {skill.replace('-', ' ')}", out, chart)
        note = "" if web_used or not web else "\n(Web search was unavailable, so this uses the data pack and attached documents only.)"
        send_long(summarize(text) + note + FOOTER)
        telegram.send_document(path, f"{company} - {skill}")
    except Exception as e:
        telegram.say(f"❌ Research on {company} failed: {str(e)[:300]}")
        raise


def main():
    for k in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        if not E.get(k):
            sys.exit(f"Missing secret: {k}")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("briefing")
    r = sub.add_parser("research")
    r.add_argument("--company", default=E.get("COMPANY", ""))
    r.add_argument("--ticker", default=E.get("TICKER", ""))
    r.add_argument("--skill", default=E.get("SKILL", "deep-dive"))
    r.add_argument("--peers", default=E.get("PEERS", ""))
    r.add_argument("--no-web", dest="web", action="store_false", default=E.get("WEB_SEARCH", "true").lower() != "false")
    a = p.parse_args()
    briefing() if a.mode == "briefing" else research(a)


if __name__ == "__main__":
    main()
