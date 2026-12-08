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


def make_reel(card, out, music=None):
    """Still card + a song from the account's music/ folder (no voiceover)."""
    dur = int(E.get("REEL_SECONDS") or "15")
    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", card]
    if music:
        cmd += ["-ss", (E.get("MUSIC_START") or "0"), "-stream_loop", "-1", "-i", music,
                "-af", f"volume={E.get('MUSIC_VOLUME') or '1.0'},afade=t=in:d=1,afade=t=out:st={dur - 2}:d=2"]
    else:  # no song found: silent audio track so the Reel is still valid
        print("WARNING: no audio in music/ folder, making a silent Reel")
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-map", "0:v", "-map", "1:a", "-t", str(dur),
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
    make_reel(card, reel, music)
    return reel
