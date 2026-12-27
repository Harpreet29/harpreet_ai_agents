"""Screen design for the science Reels: the ScienceWhy artwork with a text layer on top."""
import os

from PIL import Image, ImageDraw, ImageOps

from core import media

W, H = 1080, 1920
WHITE, GOLD, GREEN, INK = (255, 255, 255), (255, 193, 40), (52, 199, 123), (24, 36, 92)
BLUE, PURPLE = (86, 150, 230), (112, 70, 170)
TEMPLATE = os.path.join(os.path.dirname(__file__), "background.jpg")


def background(path):
    ImageOps.fit(Image.open(TEMPLATE).convert("RGB"), (W, H), Image.LANCZOS).save(path, quality=93)


def emoji(char, size):
    try:
        f = media.font("NotoColorEmoji.ttf", 109)
        im = Image.new("RGBA", (180, 160))
        ImageDraw.Draw(im).text((90, 80), char, font=f, embedded_color=True, anchor="mm")
        im = im.crop(im.getbbox())
        return ImageOps.contain(im, (size, size), Image.LANCZOS)
    except Exception:
        return None


def overlay(path, v, handle):
    """v keys (all optional): badge, icon, kicker, title, options, correct, body, count, names."""
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    bold = lambda s: media.font("NotoSans-Bold.ttf", s)
    plain = lambda s: media.font("NotoSans-Regular.ttf", s)

    def lay(scale):  # list of (height, painter)
        items = []

        def text(t, f, size, colour, panel=False):
            lines = media.wrap(d, t, f, W - 220)
            step = int(size * 1.35)
            h = step * len(lines) + (70 if panel else 0)

            def paint(y):
                if panel:
                    d.rounded_rectangle((70, y, W - 70, y + h), 44, fill=(255, 255, 255, 244), outline=BLUE, width=5)
                    y += 30
                for line in lines:
                    d.text((W / 2, y), line, font=f, fill=colour, anchor="ma",
                           stroke_width=0 if panel else 6, stroke_fill=WHITE)
                    y += step
            items.append((h, paint))

        if v.get("icon"):
            size = int(230 * scale)
            pic = emoji(v["icon"], int(size * 0.68))

            def paint(y, size=size, pic=pic):
                d.ellipse((W / 2 - size / 2, y, W / 2 + size / 2, y + size), fill=(255, 255, 255, 235),
                          outline=GOLD, width=8)
                if pic:
                    img.alpha_composite(pic, (int(W / 2 - pic.width / 2), int(y + size / 2 - pic.height / 2)))
                else:
                    d.text((W / 2, y + size / 2), "?", font=bold(int(size * 0.6)), fill=INK, anchor="mm")
            items.append((size, paint))
        if v.get("kicker"):
            text(v["kicker"], bold(int(50 * scale)), int(50 * scale), PURPLE)
        if v.get("title"):
            text(v["title"], bold(int(72 * scale)), int(72 * scale), INK, panel=True)
        for i, o in enumerate(v.get("options", [])):
            f = bold(int(46 * scale))
            lines = media.wrap(d, o, f, W - 340)
            step = int(62 * scale)
            h = max(int(120 * scale), step * len(lines) + 44)

            def paint(y, i=i, lines=lines, f=f, h=h, step=step):
                right = v.get("correct") == i
                faded = v.get("correct") is not None and not right
                d.rounded_rectangle((80, y, W - 80, y + h), 40,
                                    fill=(*GREEN, 255) if right else (255, 255, 255, 190 if faded else 250),
                                    outline=BLUE, width=4)
                d.ellipse((104, y + h / 2 - 40, 184, y + h / 2 + 40), fill=INK)
                d.text((144, y + h / 2), "ABC"[i], font=bold(46), fill=GOLD, anchor="mm")
                ty = y + h / 2 - step * (len(lines) - 1) / 2
                for line in lines:
                    d.text((214, ty), line, font=f, fill=(130, 136, 160) if faded else INK, anchor="lm")
                    ty += step
            items.append((h, paint))
        if v.get("body"):
            text(v["body"], plain(int(52 * scale)), int(52 * scale), INK, panel=True)
        if v.get("names"):
            for n in v["names"]:
                text("@" + n, bold(int(48 * scale)), int(48 * scale), INK)
        if v.get("count"):
            def paint(y):
                d.ellipse((W / 2 - 85, y, W / 2 + 85, y + 170), fill=(*GOLD, 255))
                d.text((W / 2, y + 85), v["count"], font=bold(104), fill=INK, anchor="mm")
            items.append((170, paint))
        return items

    top, bottom, gap, scale = 460, 1600, 34, 1.0  # keep clear of Instagram's own buttons and caption
    items = lay(scale)
    while sum(h for h, _ in items) + gap * (len(items) - 1) > bottom - top and scale > 0.6:
        scale -= 0.06
        items = lay(scale)
    if v.get("badge"):
        f = bold(40)
        half = d.textlength(v["badge"], font=f) / 2 + 40
        d.rounded_rectangle((W / 2 - half, 362, W / 2 + half, 434), 36, fill=(*GOLD, 255))
        d.text((W / 2, 398), v["badge"], font=f, fill=INK, anchor="mm")
    y = top + max(0, (bottom - top - sum(h for h, _ in items) - gap * (len(items) - 1)) // 2)
    for h, paint in items:
        paint(y)
        y += h + gap
    d.text((W / 2, 1650), handle, font=plain(36), fill=INK, anchor="mm", stroke_width=4, stroke_fill=WHITE)
    img.save(path)
