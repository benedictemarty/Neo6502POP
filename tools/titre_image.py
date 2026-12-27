#!/usr/bin/env python3
"""Dessine l'image de l'écran titre (US-095) : assets/titre.png, 320x240, 16 couleurs.

Image originale, dessinée par ce programme : palais persan la nuit, lune, titre doré. Le prince
n'y est pas : il vient des images d'origine et court devant ce décor (titre_build.py, titre.asm).
Les lignes 150 à 239 restent sombres : le menu s'y affiche.

Usage : tools/titre_image.py [--font FICHIER.ttf]   (l'image produite est versionnée)
"""
import argparse
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/titre.png"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
W, H, K = 320, 240, 4                     # dessin agrandi K fois, puis réduit
HORIZON = 150
# 0 noir ; 1 à 6 ciel ; 7 et 8 palais ; 9 à 11 lune ; 12 à 14 or ; 15 blanc
PALETTE = [(0, 0, 0), (10, 10, 38), (22, 20, 66), (44, 30, 98), (82, 44, 122), (134, 62, 128),
           (196, 96, 112), (16, 12, 34), (40, 30, 68), (150, 140, 150), (214, 204, 176),
           (248, 240, 206), (120, 62, 20), (214, 140, 36), (255, 214, 92), (255, 255, 255)]
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def sky(px):
    """Dégradé tramé du bleu nuit au rose de l'horizon, et étoiles."""
    for y in range(HORIZON):
        level = 1 + 5 * (y / (HORIZON - 1)) ** 1.5
        base, frac = int(level), level - int(level)
        for x in range(W):
            px[x, y] = min(6, base + (frac * 16 > BAYER[y % 4][x % 4] + 0.5))
    rnd = random.Random(1989)
    for _ in range(90):
        x, y = rnd.randrange(W), int(rnd.random() ** 1.4 * 105)
        px[x, y] = rnd.choice((9, 10, 15))


def moon(img):
    cx, cy, r = 62, 92, 29
    px = img.load()
    for y in range(cy - r - 9, cy + r + 10):
        for x in range(cx - r - 9, cx + r + 10):
            d = math.hypot(x - cx, y - cy)
            t = BAYER[y % 4][x % 4] / 16
            if d <= r:
                shade = 0.95 - 0.55 * max(0, (x - cx) + (y - cy)) / (1.4 * r)
                for mx, my, mr in ((-10, -12, 9), (8, -4, 6), (-4, 12, 11), (16, 14, 5), (-20, 4, 4)):
                    if math.hypot(x - cx - mx, y - cy - my) < mr:
                        shade -= 0.3
                px[x, y] = 11 if shade > 0.55 + t * 0.35 else 10 if shade > 0.15 + t * 0.3 else 9
            elif d < r + 9 and 0 <= y < HORIZON and (r + 9 - d) / 14 > t:
                px[x, y] = min(6, px[x, y] + 1) if px[x, y] < 7 else px[x, y]


def dome(d, cx, base, r, color, spire=14):
    """Coupole en bulbe avec sa flèche."""
    pts = []
    for i in range(61):
        t = i / 60
        width = r * (math.sin(math.pi * (0.32 + 0.68 * t)) ** 0.8) * (1.08 if t < 0.5 else 1)
        pts.append((width, base - t * r * 1.75))
    left = [((cx - w) * K, y * K) for w, y in pts]
    right = [((cx + w) * K, y * K) for w, y in reversed(pts)]
    d.polygon(left + right, fill=color)
    top = base - r * 1.75
    d.rectangle([(cx - 0.5) * K, (top - spire) * K, (cx + 0.5) * K, (top + 3) * K], fill=color)
    d.ellipse([(cx - 1.8) * K, (top - spire * 0.55) * K, (cx + 1.8) * K, (top - spire * 0.55 + 3.6) * K], fill=color)


def box(d, x0, y0, x1, y1, color):
    d.rectangle([x0 * K, y0 * K, x1 * K - 1, y1 * K - 1], fill=color)


def minaret(d, cx, base, top, w, color):
    box(d, cx - w / 2, top, cx + w / 2, base, color)
    for y in (top, top + (base - top) * 0.38):
        box(d, cx - w / 2 - 2.5, y, cx + w / 2 + 2.5, y + 3, color)
    box(d, cx - w / 2 + 0.5, top - 7, cx + w / 2 - 0.5, top, color)
    dome(d, cx, top - 6, w * 0.62, color, 8)


def battlements(d, x0, x1, y, color):
    for x in range(int(x0), int(x1), 7):
        box(d, x, y - 4, x + 4, y, color)


def arch(d, cx, base, w, h, color):
    """Fenêtre en arc brisé."""
    r = w / 2
    pts = [((cx - r) * K, base * K), ((cx - r) * K, (base - h * 0.55) * K), ((cx - r * 0.6) * K, (base - h * 0.82) * K),
           (cx * K, (base - h) * K), ((cx + r * 0.6) * K, (base - h * 0.82) * K),
           ((cx + r) * K, (base - h * 0.55) * K), ((cx + r) * K, base * K)]
    d.polygon(pts, fill=color)


def layer(img, color, draw):
    mask = Image.new("L", (W * K, H * K), 0)
    draw(ImageDraw.Draw(mask))
    img.paste(color, mask=mask.resize((W, H), Image.BOX).point(lambda v: 255 * (v > 127)))


def palace(img):
    def far(d):
        box(d, 0, 132, 118, HORIZON, 255)
        battlements(d, 0, 118, 132, 255)
        for cx, r in ((22, 11), (62, 15), (98, 9)):
            box(d, cx - r - 2, 124, cx + r + 2, 134, 255)
            dome(d, cx, 125, r, 255, 9)
        minaret(d, 42, HORIZON, 104, 5, 255)
        minaret(d, 84, HORIZON, 98, 5, 255)

    def near(d):
        box(d, 150, 126, 320, HORIZON, 255)
        battlements(d, 150, 320, 126, 255)
        box(d, 196, 112, 276, 130, 255)
        dome(d, 236, 113, 19, 255, 10)
        for cx in (206, 266):
            dome(d, cx, 113, 8, 255, 7)
        minaret(d, 170, HORIZON, 84, 7, 255)
        minaret(d, 302, HORIZON, 76, 7, 255)

    layer(img, 8, far)
    layer(img, 7, near)

    def windows(d):
        for cx, b, w, h in ((236, 128, 8, 13), (222, 128, 5, 9), (250, 128, 5, 9), (170, 100, 2, 5),
                            (302, 94, 2, 5), (186, 142, 5, 9), (286, 142, 5, 9), (206, 144, 5, 9),
                            (266, 144, 5, 9), (62, 146, 4, 8), (22, 146, 3, 6), (100, 146, 3, 6)):
            arch(d, cx, b, w, h, 255)
    layer(img, 13, windows)
    layer(img, 14, lambda d: [arch(d, cx, b, w, h, 255) for cx, b, w, h in ((236, 128, 4, 9), (206, 144, 2, 6),
                                                                          (266, 144, 2, 6))])


def ground(img):
    """Terrasse : rebord éclairé, puis panneau sombre du menu, encadré d'or."""
    d = ImageDraw.Draw(img)
    d.rectangle([0, HORIZON, W, H], fill=1)
    d.rectangle([0, HORIZON - 2, W, HORIZON], fill=8)
    d.line([0, HORIZON - 3, W, HORIZON - 3], fill=5)
    d.rectangle([4, 154, W - 5, H - 4], outline=12)
    d.rectangle([6, 156, W - 7, H - 6], outline=13, fill=0)
    for x, y in ((5, 155), (W - 6, 155), (5, H - 5), (W - 6, H - 5)):
        d.polygon([(x - 4, y), (x, y - 4), (x + 4, y), (x, y + 4)], fill=14, outline=12)


def text_mask(text, font, center, y, spread=0):
    mask = Image.new("L", (W * K, H * K), 0)
    d = ImageDraw.Draw(mask)
    widths = [d.textlength(c, font=font) + spread * K for c in text]
    x = center * K - (sum(widths) - spread * K) / 2
    for c, w in zip(text, widths):
        d.text((x, y * K), c, font=font, fill=255, anchor="ls")
        x += w
    return mask.resize((W, H), Image.BOX).point(lambda v: 255 * (v > 110))


def title(img, path):
    big, small = ImageFont.truetype(path, 45 * K), ImageFont.truetype(path, 34 * K)
    little = ImageFont.truetype(path, 13 * K)
    masks = [text_mask("P", big, 53, 41), text_mask("RINCE", small, 143, 41, 2), text_mask("OF", little, 233, 41, 2),
             text_mask("P", big, 136, 81), text_mask("ERSIA", small, 224, 81, 2)]
    full = masks[0]
    for m in masks[1:]:
        full = ImageChops.lighter(full, m)
    border = full.filter(ImageFilter.MaxFilter(3))
    img.paste(0, mask=ImageChops.offset(border, 2, 2))
    img.paste(12, mask=border)
    px, mk = img.load(), full.load()
    for y in range(H):
        for x in range(W):
            if mk[x, y]:
                line = ((y - 7) % 40) / 36                  # reflet sur chaque ligne du titre
                t = BAYER[y % 4][x % 4] / 16
                light = 1.25 - 1.5 * abs(line - 0.35)
                edge = y and not mk[x, y - 1]
                px[x, y] = 15 if edge else 14 if light > 0.35 + t * 0.6 else 13


def draw(font=FONT):
    img = Image.new("P", (W, H), 0)
    img.putpalette([v for c in PALETTE for v in c])
    sky(img.load())
    moon(img)
    palace(img)
    ground(img)
    title(img, font)
    return img


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--font", default=FONT)
    OUT.parent.mkdir(exist_ok=True)
    draw(ap.parse_args().font).save(OUT, optimize=True)
    print(OUT)
