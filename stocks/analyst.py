#!/usr/bin/env python3
"""Stock analyst: reads skills/stock-analysis/SKILL.md, analyses the watchlist, sends the result to Telegram.

Run from the repo root:  python -m stocks.analyst
"""
# Load the repo secrets BEFORE importing core.telegram (it reads the bot token at import time).
from core.common import load_secrets_json

load_secrets_json()

import datetime as dt
import os
import sys
from zoneinfo import ZoneInfo

import yfinance as yf
from anthropic import Anthropic

from core import telegram
from core.common import E, MODEL

SKILL = "skills/stock-analysis/SKILL.md"
WATCHLIST = "stocks/watchlist.txt"
FOOTER = "\n\nAutomated analysis from price data only. Not financial advice; verify before acting."


def tickers():
    return [t.strip() for t in open(WATCHLIST, encoding="utf-8")
            if t.strip() and not t.strip().startswith("#")]


def rsi(close, n=14):
    d = close.diff()
    gain = d.clip(lower=0).rolling(n).mean()
    loss = (-d.clip(upper=0)).rolling(n).mean()
    rs = gain / loss
    return float((100 - 100 / (1 + rs)).iloc[-1])


def summarize(symbol):
    """One line of computed numbers for a ticker."""
    h = yf.Ticker(symbol).history(period="1y")
    h = h.dropna(subset=["Close"])
    if len(h) < 60:
        raise RuntimeError("not enough price history")
    c, v = h["Close"], h["Volume"]
    last = float(c.iloc[-1])
    chg = lambda n: (last / float(c.iloc[-1 - n]) - 1) * 100
    ma20, ma50 = float(c.rolling(20).mean().iloc[-1]), float(c.rolling(50).mean().iloc[-1])
    hi, lo = float(c.max()), float(c.min())
    vol = float(v.iloc[-1]) / float(v.rolling(20).mean().iloc[-1]) if float(v.rolling(20).mean().iloc[-1]) else float("nan")
    return (f"{symbol}: last close {last:.2f} ({h.index[-1]:%d %b}); change 1d {chg(1):+.1f}%, 5d {chg(5):+.1f}%, "
            f"1m {chg(21):+.1f}%, 3m {chg(63):+.1f}%; vs 20DMA {(last / ma20 - 1) * 100:+.1f}%, "
            f"vs 50DMA {(last / ma50 - 1) * 100:+.1f}%; RSI14 {rsi(c):.0f}; "
            f"{(last / hi - 1) * 100:.1f}% from 52w high, {(last / lo - 1) * 100:+.1f}% above 52w low; "
            f"volume {vol:.1f}x its 20d average")


def send(text):
    """Telegram messages max out at 4096 characters, so split on line breaks."""
    while text:
        if len(text) <= 4000:
            telegram.say(text)
            return
        cut = text.rfind("\n", 0, 4000)
        cut = cut if cut > 0 else 4000
        telegram.say(text[:cut])
        text = text[cut:].lstrip("\n")


def main():
    for k in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        if not E.get(k):
            sys.exit(f"Missing secret: {k}")
    now = dt.datetime.now(ZoneInfo(E.get("TZ_NAME", "Asia/Kolkata")))
    lines, failed = [], []
    for t in tickers():
        try:
            lines.append(summarize(t))
        except Exception as e:  # one bad ticker must not stop the briefing
            failed.append(t)
            lines.append(f"{t}: data unavailable ({str(e)[:80]})")
            print(f"[{t}] {e}", file=sys.stderr)
    if len(failed) == len(lines):
        telegram.say("❌ Stock briefing: could not fetch data for any ticker.")
        sys.exit("No data")

    try:
        msg = Anthropic().messages.create(
            model=MODEL, max_tokens=2500, system=open(SKILL, encoding="utf-8").read(),
            messages=[{"role": "user", "content": f"Date: {now:%A, %d %B %Y}\n\nWatchlist data:\n" + "\n".join(lines)}])
    except Exception as e:
        telegram.say(f"❌ Stock briefing failed: {str(e)[:300]}")
        raise
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    send(text + FOOTER)
    if failed:
        sys.exit(f"Sent, but no data for: {', '.join(failed)}")


if __name__ == "__main__":
    main()
