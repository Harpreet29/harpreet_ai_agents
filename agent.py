#!/usr/bin/env python3
"""Daily Hindi devotional post agent.
Flow: write content (Claude) -> render card/Reel -> Telegram approval -> post to Instagram.
"""
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import requests
from anthropic import Anthropic
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont, ImageOps

E = os.environ
HANDLE = E.get("HANDLE", "@yourhandle")
MODEL = E.get("CLAUDE_MODEL", "claude-sonnet-5-5")
GRAPH = f"https://graph.facebook.com/{E.get('GRAPH_VERSION', 'v23.0')}"
TG = f"https://api.telegram.org/bot{E.get('TELEGRAM_BOT_TOKEN', '')}"
CHAT = str(E.get("TELEGRAM_CHAT_ID", ""))
WAIT_MIN = int(E.get("WAIT_MINUTES", "180"))
OUT = "out"

# Weekday (Mon=0) -> deity. Edit freely.
DEITIES = ["Shiv ji", "Hanuman ji", "Krishna ji", "Vishnu ji", "Lakshmi Maa", "Shiv ji", "Krishna ji"]
REEL_DAYS = {0, 1, 2, 3, 4, 5, 6}  # every day is a Reel (remove days to make them single-image posts)


IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
AUDIO_EXT = (".mp3", ".m4a", ".wav", ".aac")


def pick(folder, exts, day):
    """Rotate through the files in a folder, one per day (None if the folder is empty)."""
    files = sorted(f for f in glob.glob(f"{folder}/*") if f.lower().endswith(exts))
    return files[day % len(files)] if files else None


def ok(r):
    if not r.ok:
        sys.exit(f"{r.url.split('?')[0]} -> {r.status_code}: {r.text[:500]}")
    return r.json()


# ---------- 1. Content ----------
def generate(deity, now, recent):
    prompt = f"""Create today's Hindi devotional Instagram post about {deity}. Date: {now:%A, %d %B %Y}.
Rules:
- Use a well-known verse or mantra you are fully sure of (Bhagavad Gita, Ramcharitmanas, Shiv Purana, Hanuman Chalisa, etc.) and give its exact source. If you are not sure of the exact wording, leave "shloka" empty and give only a short teaching with the general source.
- Do not reuse these recent sources: {recent}
- Write in shuddh, Sanskrit-rooted Hindi in a calm Vedic, shastric tone, like a learned pandit or kathavachak speaking (words like कल्याण, भक्ति, शांति, धर्म, कृपा). Avoid English and Urdu words. Use short sentences, with । for natural pauses. Warm and reverent. No miracle or superstition claims, no politics, no comparing religions.
Return ONLY JSON with keys: heading, shloka, source, meaning, voiceover, caption, hashtags.
heading: max 6 words. shloka: max 2 lines. meaning: max 35 words. voiceover: 45-70 words, starts with the shloka recited slowly, then the meaning, in a calm, measured tone. caption: max 60 words, ends with a blessing or question. hashtags: list of exactly 5, mix of Hindi and English."""
    msg = Anthropic().messages.create(
        model=MODEL, max_tokens=4000, messages=[{"role": "user", "content": prompt}]
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


# ---------- 2. Media ----------
def font(name, size):
    hits = glob.glob(f"/usr/share/fonts/**/{name}", recursive=True)
    if not hits:
        sys.exit(f"Font {name} not found (install fonts-noto-core)")
    return ImageFont.truetype(hits[0], size)


def wrap(d, text, f, width):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= width:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


def render_card(c, w, h, path, bg=None):
    if bg:  # your own photo, cropped to fit and darkened so the text stays readable
        photo = ImageOps.fit(ImageOps.exif_transpose(Image.open(bg)).convert("RGB"), (w, h), Image.LANCZOS)
        img = Image.blend(photo, Image.new("RGB", (w, h), (0, 0, 0)), float(E.get("OVERLAY", "0.55")))
        d = ImageDraw.Draw(img)
    else:
        img = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(img)
        top, bot = (122, 28, 28), (28, 10, 20)
        for y in range(h):
            t = y / h
            d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    gold, cream = (255, 200, 90), (255, 245, 225)
    m = 90
    y = int(h * 0.08)
    d.text((w / 2, y), "ॐ", font=font("NotoSansDevanagari-Bold.ttf", 140), fill=gold, anchor="ma")
    y += 230
    blocks = [
        (c.get("heading"), 70, "Bold", gold),
        (c.get("shloka"), 56, "Bold", cream),
        (c.get("meaning"), 44, "Regular", cream),
        ("— " + c["source"] if c.get("source") else "", 36, "Regular", gold),
    ]
    for text, size, wt, col in blocks:
        if not text:
            continue
        f = font(f"NotoSansDevanagari-{wt}.ttf", size)
        for line in wrap(d, text, f, w - 2 * m):
            d.text((w / 2, y), line, font=f, fill=col, anchor="ma")
            y += int(size * 1.55)
        y += 45
    d.text((w / 2, h - 110), HANDLE, font=font("NotoSans-Regular.ttf", 38), fill=gold, anchor="ms")
    img.save(path, quality=95)


def speak(text, path):
    """Calm, deep Hindi voice (Microsoft neural voice via edge-tts); falls back to gTTS if it fails."""
    try:
        import asyncio
        import edge_tts
        voice = E.get("TTS_VOICE", "hi-IN-MadhurNeural")  # or hi-IN-SwaraNeural (female)
        asyncio.run(edge_tts.Communicate(text, voice, rate=E.get("TTS_RATE", "-12%"),
                                         pitch=E.get("TTS_PITCH", "-4Hz")).save(path))
        if os.path.getsize(path) < 1000:
            raise RuntimeError("empty audio")
    except Exception as e:
        print(f"edge-tts failed ({e}); falling back to gTTS")
        gTTS(text, lang="hi").save(path)


def make_reel(card, voice_text, out, music=None):
    voice = f"{OUT}/voice.mp3"
    speak(voice_text, voice)
    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", card, "-i", voice]
    if music:  # your audio from the music/ folder, kept under the voice
        vol = E.get("MUSIC_VOLUME", "0.2")
        cmd += ["-stream_loop", "-1", "-i", music, "-filter_complex",
                f"[2:a]volume={vol}[m];[1:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + r.stderr[-800:])


# ---------- 3. Telegram approval ----------
def tg_latest_offset():
    r = ok(requests.get(f"{TG}/getUpdates", params={"offset": -1}, timeout=30))
    return r["result"][-1]["update_id"] + 1 if r["result"] else None


def tg_ask(kind, path, caption, source):
    kb = {"inline_keyboard": [[{"text": "✅ Post", "callback_data": "yes"},
                               {"text": "❌ Skip", "callback_data": "no"}]]}
    method, field = ("sendVideo", "video") if kind == "reel" else ("sendPhoto", "photo")
    text = f"{caption}\n\n⚠️ Verify the shloka/source before approving: {source}"
    with open(path, "rb") as fh:
        ok(requests.post(f"{TG}/{method}", data={"chat_id": CHAT, "caption": text[:1000],
                         "reply_markup": json.dumps(kb)}, files={field: fh}, timeout=300))


def tg_wait(offset):
    deadline = time.time() + WAIT_MIN * 60
    while time.time() < deadline:
        r = ok(requests.get(f"{TG}/getUpdates", params={
            "timeout": 30, "offset": offset, "allowed_updates": json.dumps(["callback_query"])}, timeout=45))
        for u in r["result"]:
            offset = u["update_id"] + 1
            cb = u.get("callback_query")
            if cb and str(cb["message"]["chat"]["id"]) == CHAT:
                requests.post(f"{TG}/answerCallbackQuery", data={"callback_query_id": cb["id"]}, timeout=30)
                return cb["data"] == "yes"
    return None


def tg_say(text):
    requests.post(f"{TG}/sendMessage", data={"chat_id": CHAT, "text": text}, timeout=30)


# ---------- 4. Publish ----------
def upload(path, kind):
    res = "video" if kind == "reel" else "image"
    with open(path, "rb") as fh:
        r = requests.post(f"https://api.cloudinary.com/v1_1/{E['CLOUDINARY_CLOUD_NAME']}/{res}/upload",
                          data={"upload_preset": E["CLOUDINARY_UPLOAD_PRESET"]}, files={"file": fh}, timeout=600)
    return ok(r)["secure_url"]


def publish(kind, url, caption):
    tok, ig = E["IG_ACCESS_TOKEN"], E["IG_USER_ID"]
    p = {"caption": caption, "access_token": tok}
    p.update({"media_type": "REELS", "video_url": url} if kind == "reel" else {"image_url": url})
    cid = ok(requests.post(f"{GRAPH}/{ig}/media", data=p, timeout=60))["id"]
    for _ in range(40):  # wait for Instagram to finish processing
        s = ok(requests.get(f"{GRAPH}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=30))
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            sys.exit("Instagram could not process the media")
        time.sleep(15)
    return ok(requests.post(f"{GRAPH}/{ig}/media_publish",
                            data={"creation_id": cid, "access_token": tok}, timeout=60))["id"]


# ---------- main ----------
def main():
    for k in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "IG_USER_ID",
              "IG_ACCESS_TOKEN", "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_UPLOAD_PRESET"):
        if not E.get(k):
            sys.exit(f"Missing secret: {k}")
    now = dt.datetime.now(ZoneInfo(E.get("TZ_NAME", "Asia/Kolkata")))
    wd = now.weekday()
    kind = "reel" if wd in REEL_DAYS else "image"
    try:
        hist = json.load(open("history.json"))
    except Exception:
        hist = []

    c = generate(DEITIES[wd], now, [h["source"] for h in hist[-30:] if h.get("source")])
    os.makedirs(OUT, exist_ok=True)
    card = f"{OUT}/card.jpg"
    day = now.timetuple().tm_yday
    bg = pick("backgrounds", IMG_EXT, day)
    music = pick("music", AUDIO_EXT, day) if kind == "reel" else None
    print(f"Post type: {kind} | background: {bg} | music: {music}")
    render_card(c, 1080, 1920 if kind == "reel" else 1350, card, bg)
    media = card
    if kind == "reel":
        media = f"{OUT}/reel.mp4"
        make_reel(card, c["voiceover"], media, music)

    tags = " ".join(h if h.startswith("#") else "#" + h for h in (x.replace(" ", "") for x in c["hashtags"][:5]))
    caption = f"{c['caption']}\n\n{tags}"

    offset = tg_latest_offset()
    tg_ask(kind, media, caption, c.get("source", ""))
    decision = tg_wait(offset)
    if decision is None:
        tg_say("⏰ No reply, so today's post was skipped.")
        return
    if not decision:
        tg_say("Skipped today's post.")
        return
    post_id = publish(kind, upload(media, kind), caption)
    tg_say(f"✅ Posted to Instagram (id {post_id})")
    hist.append({"date": f"{now:%Y-%m-%d}", "deity": DEITIES[wd], "source": c.get("source", "")})
    json.dump(hist, open("history.json", "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
