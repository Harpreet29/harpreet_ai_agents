"""But Why? science series.

evening (8 PM IST): quiz question with options A/B/C. The answer is written now and saved in state.json.
morning (8 AM IST): reveals that saved answer.
Usage: python -m science.post evening|morning
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

from core.common import E, load_secrets_json

load_secrets_json()
# Own Telegram bot, so this job never steals button taps from the 7 AM devotional job.
if not E.get("TELEGRAM_BOT_TOKEN_SCIENCE"):
    sys.exit("Missing secret: TELEGRAM_BOT_TOKEN_SCIENCE")
E["TELEGRAM_BOT_TOKEN"] = E["TELEGRAM_BOT_TOKEN_SCIENCE"]

from PIL import Image, ImageDraw

from core import instagram, media, telegram
from core.llm import ask_json

STATE = "science/state.json"
SERIES = "But Why?"
THEMES = ["Human body", "Space", "Food and kitchen", "Animals and nature",
          "Everyday technology", "Myth or fact", "Weird everyday mysteries"]  # Mon..Sun
W, H = 1080, 1920


def load():
    with open(STATE, encoding="utf-8") as fh:
        return json.load(fh)


def save(s):
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(s, fh, ensure_ascii=False, indent=1)


def new_quiz(now, used):
    theme = THEMES[(now + dt.timedelta(days=1)).weekday()]
    q = ask_json(f"""Write a science "why" quiz for a short Instagram Reel in simple English.
Theme: {theme}. Do not repeat or rephrase any of these: {used[-200:]}
Pick a surprising everyday question with a well-established scientific answer. No disputed or medical-advice topics.
Return ONLY JSON with keys:
question (max 10 words), options (list of 3, each max 6 words, one correct, wrong ones tempting),
correct (0, 1 or 2), explanation (max 55 words, spoken style, starts with the reason),
wow (one related surprising fact, max 20 words), hashtags (list of 5).""")
    q["theme"] = theme
    return q


def card(path, blocks, handle):
    """blocks: list of (text, size, colour, bold), centred on a dark gradient."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(18 - 10 * t), int(30 - 18 * t), int(84 - 50 * t)))
    laid = []
    for text, size, col, bold in blocks:
        f = media.font(f"NotoSans-{'Bold' if bold else 'Regular'}.ttf", size)
        laid.append((media.wrap(d, text, f, W - 180), f, size, col))
    y = (H - sum(len(l) * int(s * 1.4) + 60 for l, _, s, _ in laid)) // 2
    for lines, f, size, col in laid:
        for line in lines:
            d.text((W / 2, y), line, font=f, fill=col, anchor="ma")
            y += int(size * 1.4)
        y += 60
    d.text((W / 2, H - 160), handle, font=media.font("NotoSans-Regular.ttf", 38), fill=(255, 200, 90), anchor="ms")
    img.save(path, quality=95)


def segment(img, out, say=None, secs=1.0):
    """One still screen; lasts as long as its narration, or `secs` if silent."""
    voice = media.speak(say, out + ".mp3") if say else None
    if voice:
        secs = max(secs, media.seconds(voice) + 0.5)
        audio = ["-i", voice]
    else:
        audio = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-i", img, *audio,
                    "-af", "aresample=44100,apad", "-t", f"{secs:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-r", "30", "-c:a", "aac", "-ar", "44100", "-ac", "2", out], check=True)


def reel(screens, handle):
    """screens: list of (blocks, narration, seconds)."""
    os.makedirs("out/science", exist_ok=True)
    parts = []
    for i, (blocks, say, secs) in enumerate(screens):
        img, mp4 = f"out/science/{i}.jpg", f"out/science/{i}.mp4"
        card(img, blocks, handle)
        segment(img, mp4, say, secs)
        parts.append(f"file '{i}.mp4'")
    with open("out/science/list.txt", "w") as fh:
        fh.write("\n".join(parts))
    out = "out/science/reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                    "out/science/list.txt", "-c", "copy", "-movflags", "+faststart", out], check=True)
    return out


GOLD, WHITE, GREEN = (255, 200, 90), (255, 255, 255), (110, 230, 140)


def build(slot, q, ep, handle):
    opts = [f"{l})  {o}" for l, o in zip("ABC", q["options"])]
    right = opts[q["correct"]]
    title = (f"{SERIES} #{ep}", 56, GOLD, True)
    question = (q["question"], 82, WHITE, True)
    listed = [(o, 56, WHITE, False) for o in opts]
    tags = " ".join("#" + h.lstrip("#").replace(" ", "") for h in q["hashtags"][:5])
    if slot == "evening":
        screens = [([title, question], q["question"], 2.5),
                   ([question, *listed], "Is it A, " + q["options"][0] + ". B, " + q["options"][1]
                    + ". Or C, " + q["options"][2] + "?", 4)]
        screens += [([question, *listed, (n, 150, GOLD, True)], None, 1.0) for n in "321"]
        screens.append(([("Comment A, B or C", 80, GOLD, True), ("Answer tomorrow at 8 AM", 56, WHITE, False)],
                        "Comment your answer. I will reveal it tomorrow at eight.", 3))
        caption = (f"{SERIES} #{ep}: {q['question']}\n\n" + "\n".join(opts)
                   + "\n\nYour guess before you search! Comment A, B or C. Answer tomorrow, 8 AM.")
    else:
        screens = [([title, question, ("What did you guess?", 56, GOLD, False)],
                    "Yesterday I asked: " + q["question"], 2.5),
                   ([("The answer is", 56, WHITE, False), (right, 78, GREEN, True)],
                    "The answer is " + "ABC"[q["correct"]] + ". " + q["options"][q["correct"]], 2),
                   ([("But why?", 72, GOLD, True), (q["explanation"], 56, WHITE, False)], q["explanation"], 5),
                   ([("Bonus", 72, GOLD, True), (q["wow"], 60, WHITE, False)], q["wow"], 3),
                   ([("Next question tonight, 8 PM", 72, GOLD, True)], "Next question tonight at eight.", 2)]
        caption = (f"{SERIES} #{ep} answer: {right}\n\n{q['explanation']}\n\n"
                   "Did you get it right? Tell us your score this week. Next question tonight, 8 PM.")
    return reel(screens, handle), f"{caption}\n\n{tags}"


def approve(token, deadline):
    offset = None
    while time.time() < deadline:
        offset, taps = telegram.poll(offset)
        for decision, name, tok in taps:
            if name == "science" and tok == token:
                return decision == "yes"
    return False


def account():
    """Science account if its secrets exist, otherwise the main account."""
    suffix = "_SCIENCE" if E.get("IG_USER_ID_SCIENCE") else ""
    return E.get("HANDLE" + suffix) or "@yourhandle", E["IG_USER_ID" + suffix], E["IG_ACCESS_TOKEN" + suffix]


def publish_at(now, hour, path, caption, user, access):
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0).timestamp()
    time.sleep(max(0, target - time.time()))  # early: hold until the slot
    return instagram.publish("reel", instagram.upload(path, "reel"), caption, user, access)


def evening(now, s):
    """The only step that uses Telegram: one approval covers tonight's question and tomorrow's answer."""
    if s["pending"]:
        return telegram.say("Skipping: the last answer is not posted yet. Run the workflow with slot = morning.")
    q = new_quiz(now, s["used"])
    handle, user, access = account()
    answer, _ = build("morning", q, s["episode"], handle)
    preview = "out/science/answer-preview.mp4"
    os.replace(answer, preview)  # building the question reuses the same file name
    question, caption = build("evening", q, s["episode"], handle)

    token = str(int(time.time()))
    telegram.say(f"Check the facts. One tap on Post approves BOTH reels (8 PM and 8 AM) for {handle}.\n\n"
                 f"{q['question']}\nAnswer: {q['options'][q['correct']]}\n{q['explanation']}\nBonus: {q['wow']}")
    telegram.send_document(preview, "Tomorrow 8 AM: the answer reel")
    telegram.send_draft("reel", question, caption, "see message above", "science", token)
    if not approve(token, max(now.replace(hour=20, minute=0).timestamp(), time.time()) + 2 * 3600):
        return telegram.say("Not approved, so neither reel will be posted.")
    post_id = publish_at(now, 20, question, caption, user, access)
    s["pending"] = q  # already approved; the morning run posts its answer
    s["used"].append(q["question"])
    s["done"]["evening"] = f"{now:%Y-%m-%d}"
    save(s)
    telegram.say(f"Question posted (id {post_id}). The answer will post by itself at 8 AM.")


def morning(now, s):
    """No Telegram here. A failure shows up as a failed run in GitHub Actions."""
    q = s["pending"]
    if not q:
        return print("Nothing approved for this morning")
    handle, user, access = account()
    path, caption = build("morning", q, s["episode"], handle)
    print("Posted", publish_at(now, 8, path, caption, user, access))
    s["pending"] = None
    s["episode"] += 1
    s["done"]["morning"] = f"{now:%Y-%m-%d}"
    save(s)


def main(slot):
    now = dt.datetime.now(ZoneInfo("Asia/Kolkata"))
    s = load()
    if s["done"].get(slot) == f"{now:%Y-%m-%d}":
        return print("Already posted this slot today")
    {"evening": evening, "morning": morning}[slot](now, s)


if __name__ == "__main__":
    main(sys.argv[1])
