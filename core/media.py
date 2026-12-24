"""Turn generated content into a card image or a Reel."""
import glob
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .common import E

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
AUDIO_EXT = (".mp3", ".m4a", ".wav", ".aac")

# An agent can override any of these with a STYLE dict in its agent.py.
DEFAULT_STYLE = {
    "glyph": "ॐ",                      # symbol at the top of the card ("" for none)
    "font": "NotoSansDevanagari",      # NotoSans for English-only accounts
    "gold": (255, 200, 90),
    "cream": (255, 245, 225),
    "bg_top": (122, 28, 28),           # gradient used when there is no background photo
    "bg_bottom": (28, 10, 20),
}


def pick(folder, exts, day):
    """Rotate through the files in a folder, one per day (None if empty or missing)."""
    files = sorted(f for f in glob.glob(f"{folder}/*") if f.lower().endswith(exts))
    return files[day % len(files)] if files else None


def font(name, size):
    hits = glob.glob(f"/usr/share/fonts/**/{name}", recursive=True)
    if not hits:
        raise RuntimeError(f"Font {name} not found (install fonts-noto-core)")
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


def render_card(c, w, h, path, handle, style=None, bg=None):
    s = {**DEFAULT_STYLE, **(style or {})}
    gold, cream = s["gold"], s["cream"]
    if bg:  # your own photo, cropped to fit and darkened so the text stays readable
        photo = ImageOps.fit(ImageOps.exif_transpose(Image.open(bg)).convert("RGB"), (w, h), Image.LANCZOS)
        img = Image.blend(photo, Image.new("RGB", (w, h), (0, 0, 0)), float(E.get("OVERLAY") or "0.55"))
        d = ImageDraw.Draw(img)
    else:
        img = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(img)
        top, bot = s["bg_top"], s["bg_bottom"]
        for y in range(h):
            t = y / h
            d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    m = 90
    y = int(h * 0.08)
    if s["glyph"]:
        d.text((w / 2, y), s["glyph"], font=font(f"{s['font']}-Bold.ttf", 140), fill=gold, anchor="ma")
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
        f = font(f"{s['font']}-{wt}.ttf", size)
        for line in wrap(d, text, f, w - 2 * m):
            d.text((w / 2, y), line, font=f, fill=col, anchor="ma")
            y += int(size * 1.55)
        y += 45
    d.text((w / 2, h - 110), handle, font=font("NotoSans-Regular.ttf", 38), fill=gold, anchor="ms")
    img.save(path, quality=95)


def elevenlabs(text, out):
    """Narrate with ElevenLabs. Returns out, or None if it fails."""
    import requests
    voice = E.get("ELEVENLABS_VOICE_ID") or "SmpN7GDUWZlw5JBHA73U"
    try:
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                          headers={"xi-api-key": E["ELEVENLABS_API_KEY"]},
                          json={"text": text, "model_id": E.get("ELEVENLABS_MODEL") or "eleven_multilingual_v2"},
                          timeout=120)
    except requests.RequestException as e:
        print(f"WARNING: ElevenLabs failed: {e}")
        return None
    if not r.ok:
        print(f"WARNING: ElevenLabs failed ({r.status_code}): {r.text[:300]}")
        return None
    with open(out, "wb") as fh:
        fh.write(r.content)
    return out


def speak(text, out):
    """Calm, mature Hindi male voice. Returns out, or None if it fails."""
    if E.get("ELEVENLABS_API_KEY") and elevenlabs(text, out):
        return out
    r = subprocess.run(["edge-tts", "--voice", E.get("VOICE") or "hi-IN-MadhurNeural",
                        f"--pitch={E.get('VOICE_PITCH') or '-10Hz'}", f"--rate={E.get('VOICE_RATE') or '-6%'}", f"--volume={E.get('VOICE_SOFTNESS') or '-8%'}",
                        "--text", text, "--write-media", out], capture_output=True, text=True, timeout=120)
    if r.returncode or not os.path.getsize(out):
        print("WARNING: voice failed, using music only:\n" + r.stderr[-300:])
        return None
    return out


def seconds(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout)


def make_reel(card, out, music=None, hook=None, voices=None):
    """Still card + a song from the account's music/ folder (no voiceover)."""
    dur = int(E.get("REEL_SECONDS") or "15")
    hs = float(E.get("HOOK_SECONDS") or "3")
    if voices:  # each screen lasts as long as its narration
        hs = round(seconds(voices[0]) + 0.7, 2)
        dur = round(hs + seconds(voices[1]) + 1.5, 2)
    cmd = ["ffmpeg", "-y"]
    if hook:  # question alone first, then the full card with the answer
        cmd += ["-loop", "1", "-framerate", "30", "-t", str(hs), "-i", hook,
                "-loop", "1", "-framerate", "30", "-t", str(dur - hs), "-i", card]
    else:
        cmd += ["-loop", "1", "-i", card]
    a = 2 if hook else 1  # index of the audio input
    if music:
        cmd += ["-ss", (E.get("MUSIC_START") or "0"), "-stream_loop", "-1", "-i", music,
                "-af", f"volume={E.get('MUSIC_VOLUME') or '1.0'},afade=t=in:d=1,afade=t=out:st={dur - 2}:d=2"]
    else:  # no song found: silent audio track so the Reel is still valid
        print("WARNING: no audio in music/ folder, making a silent Reel")
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    if hook:
        cmd += ["-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]"]
    amap = f"{a}:a"
    if voices:  # soft music under the voice
        af = cmd.index("-af") if "-af" in cmd else None
        bed = cmd.pop(af + 1) if af else "anull"
        if af:
            cmd.pop(af)
        cmd += ["-i", voices[0], "-i", voices[1]]
        echo = E.get("VOICE_ECHO") or ("anull" if E.get("ELEVENLABS_API_KEY") else "bass=g=2,treble=g=-3,aecho=0.8:0.85:60:0.15")
        mix = (f"[{a}:a]{bed},volume={E.get('BED_VOLUME') or '0.15'}[m];"
               f"[{a + 1}:a]{echo},adelay=200:all=1[q];[{a + 2}:a]{echo},adelay={int((hs + 0.3) * 1000)}:all=1[r];"
               "[m][q][r]amix=inputs=3:duration=first:normalize=0[au]")
        i = cmd.index("-filter_complex") + 1
        cmd[i] += ";" + mix
        amap = "[au]"
    cmd += ["-map", "[v]" if hook else "0:v", "-map", amap, "-t", str(dur),
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg failed:\n" + r.stderr[-800:])


def build_media(content, kind, workdir, handle, style, assets, day):
    """Render the card (and Reel on Reel days). Returns the path of the file to post."""
    os.makedirs(workdir, exist_ok=True)
    card = f"{workdir}/card.jpg"
    bg = pick(f"{assets}/backgrounds", IMG_EXT, day)
    music = pick(f"{assets}/music", AUDIO_EXT, day) if kind == "reel" else None
    print(f"  post type: {kind} | background: {bg} | music: {music}")
    render_card(content, 1080, 1920 if kind == "reel" else 1350, card, handle, style, bg)
    if kind != "reel":
        return card
    reel = f"{workdir}/reel.mp4"
    hook = None
    if content.get("heading"):
        hook = f"{workdir}/hook.jpg"
        render_card({"heading": content["heading"]}, 1080, 1920, hook, handle, style, bg)
    voices = None
    if hook and content.get("meaning"):
        q = speak(content["heading"], f"{workdir}/q.mp3")
        r = q and speak(content["meaning"], f"{workdir}/a.mp3")
        voices = [q, r] if r else None
    make_reel(card, reel, music, hook, voices)
    return reel
