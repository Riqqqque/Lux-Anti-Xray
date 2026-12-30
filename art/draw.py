"""Render Lux's original artwork. Set CALCITE_FONTS to Calcite's site/src/app/fonts."""
import os
from pathlib import Path
from random import Random
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
BLUE, INK, SLATE, LIT = "#1838d0", "#091964", "#0e2697", "#365be5"
GOLD, CREAM, ICE = "#ffd35c", "#fff9ea", "#85eaff"


def lens(d, x, y, scale):
    def point(u, v):
        return x + scale * u, y + scale * v

    def tile(u, v, size, color):
        a, b = point(u, v)
        d.rectangle((a, b, a + size * scale - 1, b + size * scale - 1), color)
    for i in range(7, 17):
        tile(i - 1, i - 1, 4, CREAM)
    for a in range(-11, 12):
        for b in range(-11, 12):
            r = a*a + b*b
            if r <= 117:
                tile(a, b, 1, CREAM if r >= 65 else INK)
    for a, b in [(-4, -4), (1, -4), (-4, 1)]:
        tile(a, b, 4, GOLD)
        tile(a, b, 1, CREAM)


def cover():
    rng = Random(41)
    scene = Image.new("RGB", (240, 135), BLUE)
    d = ImageDraw.Draw(scene)
    for x in range(0, 240, 8):
        top = rng.choice([67, 71, 75, 79])
        for y in range(top, 136, 8):
            color = rng.choice([SLATE, INK, SLATE])
            d.rectangle((x, y, x+7, y+7), color)
            d.line((x, y, x+7, y), LIT if y == top else BLUE)
            for _ in range(5):
                a, b = x+rng.randrange(7), y+rng.randrange(1, 8)
                d.line((a, b, a+1, b), rng.choice([BLUE, INK]))
    for x, y in ((16, 91), (84, 119), (137, 84), (217, 110), (105, 106)):
        for dx, dy in ((0, 0), (4, 4), (-4, 4)):
            d.rectangle((x+dx, y+dy, x+dx+2, y+dy+2), ICE)
    route = [(0, 115), (48, 115), (48, 89), (92, 89), (92, 101), (125, 101), (125, 119), (166, 119), (166, 88), (188, 88)]
    for a, b in zip(route, route[1:]):
        d.line((a, b), INK, 11)
        d.line((a, b), GOLD, 2)
    for x, y in route[1:]:
        d.rectangle((x-2, y-2, x+2, y+2), CREAM)
        d.point((x, y), INK)
    lens(d, 191, 85, 2)
    out = scene.resize((1920, 1080), Image.Resampling.NEAREST)
    fonts = Path(os.environ["CALCITE_FONTS"])
    title = ImageFont.truetype(str(fonts / "BricolageGrotesque-ExtraBold.ttf"), 193)
    sub = ImageFont.truetype(str(fonts / "BricolageGrotesque-Regular.woff"), 70)
    pen = ImageDraw.Draw(out)
    pen.text((96, 273), "Lux", font=title, anchor="ls", fill=GOLD)
    pen.text((96 + title.getlength("Lux "), 273), "Anti-X-ray", font=title, anchor="ls", fill=CREAM)
    pen.text((104, 392), "Follow the trail behind a mining alert.", font=sub, anchor="ls", fill=CREAM)
    return out


if __name__ == "__main__":
    icon = Image.new("RGB", (32, 32), BLUE)
    lens(ImageDraw.Draw(icon), 12, 12, 1)
    icon = icon.resize((512, 512), Image.Resampling.NEAREST)
    scene = cover()
    scene.save(ROOT / "cover.png", optimize=True)
    icon.save(ROOT / "icon.png", optimize=True)
    proof = Image.new("RGB", (600, 248), CREAM)
    proof.paste(scene.resize((416, 234), Image.Resampling.LANCZOS), (7, 7))
    for size, at in [(144, (440, 7)), (48, (440, 173)), (24, (510, 173))]:
        proof.paste(icon.resize((size, size), Image.Resampling.LANCZOS), at)
    proof.save(ROOT / "store-preview.png")
