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

import requests

from core.common import E, load_secrets_json

load_secrets_json()
# Own Telegram bot, so this job never steals button taps from the 7 AM devotional job.
if not E.get("TELEGRAM_BOT_TOKEN_SCIENCE"):
    sys.exit("Missing secret: TELEGRAM_BOT_TOKEN_SCIENCE")
E["TELEGRAM_BOT_TOKEN"] = E["TELEGRAM_BOT_TOKEN_SCIENCE"]

from core import instagram, media, telegram
from core.llm import ask_json
from science import agent_tools, facebook, look

STATE = "science/state.json"
HASHTAGS = "#sciencefacts #sciencequiz #quiztime #didyouknow #sciencewhyy"  # Instagram allows 5
SERIES = "ScienceWhy"
THEMES = ["Human body", "Space", "Food and kitchen", "Animals and nature",
          "Everyday technology", "Myth or fact", "Weird everyday mysteries"]  # Mon..Sun
TEACHERS = ["en-IN-PrabhatNeural", "en-IN-NeerjaExpressiveNeural"]  # male, female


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
wow (one related surprising fact, max 20 words),
emoji (one emoji that pictures the topic, without giving away the answer).
Write the explanation and wow the way a warm, experienced school teacher would say them aloud.""")
    q["theme"] = theme
    return q


def segment(bg, layer, out, say=None, secs=1.0):
    """Slowly zooming background with still text on top; lasts as long as its narration, or `secs`."""
    voice = media.speak(say, out + ".mp3") if say else None
    if voice:
        secs = max(secs, media.seconds(voice) + 0.5)
        audio = ["-i", voice]
    else:
        audio = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    frames = int(secs * 30) + 1
    motion = (f"[0:v]scale=2160:3840,zoompan=z='1+0.02*on/{frames}':x='iw/2-(iw/zoom/2)':"
              f"y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30[b];[b][1:v]overlay,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", bg, "-i", layer, *audio,
                    "-filter_complex", motion, "-map", "[v]", "-map", "2:a", "-af", "aresample=44100,apad",
                    "-t", f"{secs:.2f}", "-c:v", "libx264", "-r", "30",
                    "-c:a", "aac", "-ar", "44100", "-ac", "2", out], check=True)


def reel(screens, handle, q, ep):
    """screens: list of (view, narration, seconds)."""
    os.makedirs("out/science", exist_ok=True)
    bg = "out/science/bg.jpg"
    look.background(bg)
    parts = []
    for i, (view, say, secs) in enumerate(screens):
        layer, mp4 = f"out/science/{i}.png", f"out/science/{i}.mp4"
        look.overlay(layer, view, handle)
        segment(bg, layer, mp4, say, secs)
        parts.append(f"file '{i}.mp4'")
    with open("out/science/list.txt", "w") as fh:
        fh.write("\n".join(parts))
    out = "out/science/reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                    "out/science/list.txt", "-c", "copy", "-movflags", "+faststart", out], check=True)
    return out


def build(slot, q, ep, handle, names=()):
    E["VOICE"] = TEACHERS[ep % 2]  # female on odd episodes, male on even; same voice for question and answer
    opts = q["options"]
    letter = "ABC"[q["correct"]]
    icon = q.get("emoji") or "\U0001F914"
    tags = HASHTAGS
    badge = f"Question #{ep}"
    if slot == "evening":
        ask = {"badge": badge, "title": q["question"], "options": opts}
        screens = [({"badge": badge, "icon": icon, "kicker": "Can you guess?", "title": q["question"]},
                    "Here is today's question. " + q["question"], 2.5),
                   (ask, f"Is it A, {opts[0]}. B, {opts[1]}. Or C, {opts[2]}?", 4)]
        screens += [({**ask, "count": n}, None, 1.0) for n in "321"]
        screens.append(({"badge": badge, "icon": "\U0001F4AC", "title": "What do you think?",
                         "body": "Comment A, B or C. Answer tomorrow at 8 AM."},
                        "What do you think? Write your answer in the comments. We will discuss it tomorrow at eight.", 3))
        caption = (f"Science quiz: {q['question']} ({SERIES} #{ep})\n\n" + "\n".join(f"{l}) {o}" for l, o in zip("ABC", opts))
                   + "\n\nWhat do you think? Comment A, B or C before you search. "
                   "Correct answers may be named in tomorrow's post at 8 AM."
                   "\nSend this to a friend who would guess wrong!")
    else:
        screens = [({"badge": badge, "icon": icon, "kicker": "What did you guess?", "title": q["question"]},
                    "Good morning! Yesterday I asked you: " + q["question"], 2.5),
                   ({"badge": badge, "kicker": "The answer is " + letter, "title": q["question"],
                     "options": opts, "correct": q["correct"]},
                    f"The correct answer is {letter}. {opts[q['correct']]}.", 3),
                   ({"badge": badge, "icon": icon, "kicker": "Here is why", "body": q["explanation"]},
                    "Let us understand why. " + q["explanation"], 5),
                   ({"badge": badge, "icon": "\U0001F4A1", "kicker": "Bonus fact", "body": q["wow"]},
                    "And here is something more. " + q["wow"], 3),
                   ({"badge": badge, "icon": "\U0001F319", "title": "Next question tonight, 8 PM"},
                    "Keep wondering. Your next question comes tonight at eight.", 2)]
        caption = (f"Science quiz answer: {q['question']} ({SERIES} #{ep})\n\n{letter}) {opts[q['correct']]}\n\n{q['explanation']}\n\n"
                   "Did you get it right? Tell us your score this week. Next question tonight, 8 PM."
                   "\nSend this to a friend who guessed wrong!")
    if names:  # only ever set for the morning post
        screens.insert(-1, ({"badge": badge, "icon": "\U0001F3C6", "kicker": "Got it right", "names": names},
                            "Well done to everyone on screen. You got it right!", 4))
        caption += "\n\nWell done: " + " ".join("@" + n for n in names)
    return reel(screens, handle, q, ep), f"{caption}\n\n{tags}"


def approve(token, deadline):
    offset = None
    while time.time() < deadline:
        try:
            offset, taps = telegram.poll(offset)
        except requests.RequestException as e:  # a dropped connection must not end the run
            print(f"WARNING: Telegram check failed ({type(e).__name__}), retrying")
            time.sleep(10)
            continue
        for decision, name, tok in taps:
            if name == "science" and tok == token:
                return decision == "yes"
    return False


def account():
    """Only ever the ScienceWhy account. There is deliberately no fallback to the main account."""
    if not (E.get("IG_USER_ID_SCIENCE") and E.get("IG_ACCESS_TOKEN_SCIENCE")):
        msg = "Nothing posted: add the secrets IG_USER_ID_SCIENCE and IG_ACCESS_TOKEN_SCIENCE for @science.whyy."
        telegram.say(msg)
        sys.exit(msg)
    return E.get("HANDLE_SCIENCE") or "@science.whyy", E["IG_USER_ID_SCIENCE"], E["IG_ACCESS_TOKEN_SCIENCE"]


def publish_at(now, hour, path, caption, user, access):
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0).timestamp()
    time.sleep(max(0, target - time.time()))  # early: hold until the slot
    url = instagram.upload(path, "reel")
    post_id = instagram.publish("reel", url, caption, user, access)
    page, key = E.get("FB_PAGE_ID_SCIENCE"), E.get("FB_PAGE_ACCESS_TOKEN_SCIENCE")
    if page and key:  # a Facebook problem must not undo or block the Instagram post
        try:
            print("Facebook video", facebook.publish_reel(url, caption, page, key))
        except Exception as e:
            print(f"::warning::Facebook post failed ({type(e).__name__}). Instagram was posted.")
    return post_id


def evening(now, s):
    """The only step that uses Telegram: one approval covers tonight's question and tomorrow's answer."""
    if s["pending"]:
        return telegram.say("Skipping: the last answer is not posted yet. Run the workflow with slot = morning.")
    for _ in range(3):  # drop questions that fail the fact check
        q = new_quiz(now, s["used"])
        passed, note = agent_tools.fact_check(q)
        if passed is not False:
            break
        s["used"].append(q["question"])
    else:
        return telegram.say("Three questions failed the fact check, so nothing was drafted. Run the workflow again.")
    handle, user, access = account()
    answer, _ = build("morning", q, s["episode"], handle)
    preview = "out/science/answer-preview.mp4"
    os.replace(answer, preview)  # building the question reuses the same file name
    question, caption = build("evening", q, s["episode"], handle)

    token = str(int(time.time()))
    telegram.say(f"Fact check: {'PASSED' if passed else 'NOT DONE'}. {note}\nCheck the facts. One tap on Post approves BOTH reels (8 PM and 8 AM) for {handle}. Correct commenters are added overnight.\n\n"
                 f"{q['question']}\nAnswer: {q['options'][q['correct']]}\n{q['explanation']}\nBonus: {q['wow']}")
    telegram.send_document(preview, "Tomorrow 8 AM: the answer reel")
    telegram.send_draft("reel", question, caption, "see message above", "science", token)
    if not approve(token, max(now.replace(hour=20, minute=0).timestamp(), time.time()) + 2 * 3600):
        return telegram.say("Not approved, so neither reel will be posted.")
    post_id = publish_at(now, 20, question, caption, user, access)
    q["media_id"] = post_id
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
    names = []
    if E.get("COMMENTS_ENABLED") == "1" and q.get("media_id"):
        try:
            names = agent_tools.winners(q, q["media_id"], access, handle)
        except Exception as e:  # the answer still posts without names
            print(f"WARNING: could not pick winners: {type(e).__name__}: {e if isinstance(e, RuntimeError) else ''}")
    print("Winners:", names)
    path, caption = build("morning", q, s["episode"], handle, names)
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
