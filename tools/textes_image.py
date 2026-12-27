#!/usr/bin/env python3
"""Dessine les textes de l'histoire (US-034) : assets/texte1.png et texte2.png (avant et après la scène du
vizir), texte3.png (victoire), 320x240 à palette (0 fond, 1 texte, 2 filets).

Les écrans d'origine ne sont pas dans les sources publiées : texte et disposition viennent de
captures du jeu sur Apple II. Les images sont versionnées : les polices ne servent qu'ici."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from scenes_build import TEXT_PALETTES

ROOT = Path(__file__).resolve().parent.parent
FONTS = [ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", n) for n in range(18, 11, -1)]
INITIAL = "/usr/share/fonts/opentype/urw-base35/P052-Bold.otf"
LEFT, RIGHT = 16, 308
# lettrine, son retrait, lignes qu'elle décale, première ligne de base, interligne, lignes
TEXTS = (
    ("I", 52, 2, 58, 23, ("n the Sultan's absence", "the Grand Vizier JAFFAR", "rules with the iron fist of", "tyranny.  Only one obstacle",
                          "remains between Jaffar and", "the throne: the Sultan's", "beautiful young daughter. . . .")),
    ("m", 88, 2, 58, 23, ("arry Jaffar . . . or die", "within the hour.  All", "the Princess's hopes now", "rest on the brave youth she",
                          "loves.  Little does she know", "that he is already a prisoner", "in Jaffar's dungeons. . . .")),
    ("t", 56, 3, 48, 23, ("he tyrant Jaffar lies dead, his", "power shattered.  Through-", "out the land the people of",
                          "Persia hail their Princess... and the", "brave youth who saved her from the", "forces of darkness.  No longer a",
                          "stranger, he shall from this day forth", "be known as... PRINCE OF PERSIA.")),
)


def draw(n):
    initial, indent, pushed, top, step, lines = TEXTS[n - 1]
    x = [indent if k < pushed else LEFT for k in range(len(lines))]
    font = next(f for f in FONTS if all(a + f.getlength(t) <= RIGHT for a, t in zip(x, lines)))
    image = Image.new("P", (320, 240))
    image.putpalette([v for c in TEXT_PALETTES[n] for v in c])
    d = ImageDraw.Draw(image)
    d.fontmode = "1"
    for k, line in enumerate(lines):
        d.text((x[k], top + step * k), line, font=font, fill=1, anchor="ls")
    foot = top + step * (pushed - 1)
    if initial == "I":                            # un pilier, avec une pointe en haut à gauche
        d.rectangle((26, foot - 36, 41, foot), fill=1)
        d.polygon(((20, foot - 36), (28, foot - 36), (28, foot - 30)), fill=1)
    else:
        d.text((LEFT, foot), initial, font=ImageFont.truetype(INITIAL, 84 if initial == "t" else 64), fill=1, anchor="ls")
    for y in (12, 13, 226, 227):
        d.line((LEFT, y, RIGHT, y), fill=2)
    return image


if __name__ == "__main__":
    for n in (1, 2, 3):
        draw(n).save(ROOT / f"assets/texte{n}.png")
