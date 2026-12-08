#!/usr/bin/env python3
"""Turn every photo in agents/<AGENT>/backgrounds/ into a looping animated Story (MP4 + GIF) in stories/.

Effects: slow zoom and drift, soft pulsing golden glow, rising sparks, optional Hindi text and handle.
Optional text per photo: put a file with the same name and .txt next to it (line 1 = big text, line 2 = small text).
Settings (environment variables): AGENT (account folder inside agents/, default shiv), HANDLE (optional), SECONDS (default 6), TEXT1, TEXT2 (used when a photo has no .txt).
"""
import glob
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

E = os.environ
HANDLE = E.get("HANDLE") or ""
SECONDS = float(E.get("SECONDS") or "6")
DEFAULT_T1, DEFAULT_T2 = E.get("TEXT1") or "", E.get("TEXT2") or ""
W, H, FPS = 720, 1280, 30          # rendered at 720x1280, exported at 1080x1920
CW, CH = 1080, 1920                # working canvas for the photo (crisper zooming)
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
AGENT = E.get("AGENT") or "shiv"
OUT = "stories"
GOLD = np.array([255.0, 200.0, 90.0])


def font(name, size):
    hits = glob.glob(f"/usr/share/fonts/**/{name}", recursive=True)
    if not hits:
        sys.exit(f"Font {name} not found (install fonts-noto-core)")
    return ImageFont.truetype(hits[0], size)


def canvas(path):
    """Tall photos fill the whole Story; wide ones sit on a blurred, darkened copy of themselves."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    cover = ImageOps.fit(img, (CW, CH), Image.LANCZOS)
    if img.width / img.height < 0.7:
        return cover
    back = Image.blend(cover.filter(ImageFilter.GaussianBlur(40)), Image.new("RGB", (CW, CH)), 0.5)
    fg = ImageOps.contain(img, (int(CW * 0.94), CH), Image.LANCZOS)
    back.paste(fg, ((CW - fg.width) // 2, (CH - fg.height) // 2 - int(CH * 0.04)))
    return back


def text_layer(t1, t2):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def put(text, name, size, y, color):
        f = font(name, size)
        while d.textlength(text, font=f) > W * 0.9 and size > 24:   # shrink long lines to fit
            size -= 4
            f = font(name, size)
        d.text((W / 2, H * y), text, font=f, fill=color, anchor="mm")

    if t1:
        put(t1, "NotoSansDevanagari-Bold.ttf", 70, 0.80, (255, 200, 90, 255))
    if t2:
        put(t2, "NotoSansDevanagari-Regular.ttf", 52, 0.865, (255, 245, 225, 255))
    if HANDLE:
        put(HANDLE, "NotoSans-Regular.ttf", 30, 0.95, (255, 200, 90, 255))
    a = np.array(im).astype(float)
    return a[..., :3], a[..., 3:] / 255.0


def render(path, base, t1, t2):
    big = canvas(path)
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(np.hypot((xx - W / 2) / (W * 0.62), (yy - H * 0.40) / (H * 0.36)) ** 2) * 1.6)
    v = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
    vig = 1 - 0.3 * np.clip(v - 0.4, 0, 1.6) / 1.6
    has_text = bool(t1 or t2 or HANDLE)
    shade = 1 - (0.6 if has_text else 0) * np.clip((yy - H * 0.62) / (H * 0.38), 0, 1) ** 1.5
    dark = (vig * shade)[..., None]
    t_rgb, t_a = text_layer(t1, t2)

    rnd = random.Random(7)
    parts = [dict(x=rnd.uniform(30, W - 30), y0=rnd.uniform(0, H), k=rnd.choice([1, 1, 1, 2]),
                  amp=rnd.uniform(10, 40), m=rnd.choice([1, 2]), ph=rnd.uniform(0, 6.28),
                  r=rnd.uniform(2, 5), tw=rnd.choice([2, 3, 4]), tph=rnd.uniform(0, 6.28)) for _ in range(60)]

    n = int(FPS * SECONDS)
    mp4 = f"{base}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=1080:1920:flags=lanczos",
                           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", mp4],
                          stdin=subprocess.PIPE)
    for i in range(n):
        u = i / n                                        # everything is periodic in u, so the loop is seamless
        s = 1.0 + 0.08 * (1 - math.cos(2 * math.pi * u)) / 2
        ww, wh = CW / s, CH / s
        cx = CW / 2 + (CW - ww) / 2 * 0.8 * math.sin(2 * math.pi * u)
        cy = CH / 2 + (CH - wh) / 2 * 0.8 * math.cos(2 * math.pi * u)
        frame = big.resize((W, H), Image.BICUBIC, box=(cx - ww / 2, cy - wh / 2, cx + ww / 2, cy + wh / 2))
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * u)
        f = np.asarray(frame, dtype=float) * dark + GOLD * glow[..., None] * (0.10 + 0.16 * pulse)
        pl = Image.new("RGB", (W, H))
        pd = ImageDraw.Draw(pl)
        for p in parts:
            y = (p["y0"] - p["k"] * H * u) % H
            x = p["x"] + p["amp"] * math.sin(2 * math.pi * p["m"] * u + p["ph"])
            a = math.sin(math.pi * y / H) ** 0.8 * (0.55 + 0.45 * math.sin(2 * math.pi * p["tw"] * u + p["tph"]))
            pd.ellipse((x - p["r"], y - p["r"], x + p["r"], y + p["r"]),
                       fill=tuple(int(c * max(a, 0)) for c in GOLD))
        f = f + np.array(pl.filter(ImageFilter.GaussianBlur(1.6))).astype(float) * 1.2
        f = f * (1 - t_a) + t_rgb * t_a
        ff.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed while writing " + mp4)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf",
                    "fps=15,scale=405:720:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];"
                    "[b][p]paletteuse=dither=bayer", f"{base}.gif"], check=True)


def main():
    folder = f"agents/{AGENT}/backgrounds"
    files = sorted(f for f in glob.glob(f"{folder}/**/*", recursive=True) if f.lower().endswith(IMG_EXT))
    if not files:
        sys.exit(f"No photos found in {folder}/")
    os.makedirs(OUT, exist_ok=True)
    for n, path in enumerate(files, 1):
        stem = os.path.splitext(os.path.basename(path))[0]
        t1, t2 = DEFAULT_T1, DEFAULT_T2
        side = os.path.splitext(path)[0] + ".txt"
        if os.path.exists(side):
            lines = [l.strip() for l in open(side, encoding="utf-8").read().splitlines() if l.strip()]
            t1, t2 = (lines + ["", ""])[:2]
        print(f"[{n}/{len(files)}] {path}", flush=True)
        render(path, f"{OUT}/{stem}", t1, t2)
    print(f"Done: {len(files)} Story clip(s) in {OUT}/")


if __name__ == "__main__":
    main()
