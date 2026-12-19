#!/usr/bin/env python3
"""Réduction des images pour l'écran de l'Oric (US-084). Deux formats de zone de jeu, tous deux à la forme de
l'original sur un écran 4:3 (pixel de l'Oric 1,2 fois plus large que celui de l'Apple II) :
  A : 180 x 150 pixels (facteurs 0,643 en largeur, 0,781 en hauteur) ; blocs de décor de 18 pixels = 3 octets
  B : 144 x 120 pixels (facteurs 0,514 en largeur, 0,625 en hauteur) ; blocs de 14,4 pixels
L'original fait 280 x 192. Usage : python3 oric/reduction.py [SORTIE.png]"""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parent / "tools")]
from images import pixels  # noqa: E402
from popdata import imgtab  # noqa: E402

ORIGINE = (280, 192)
FORMATS = {"A": (180, 150), "B": (144, 120)}


def facteurs(fmt):
    w, h = FORMATS[fmt]
    return w / ORIGINE[0], h / ORIGINE[1]


def forme(w, h):
    """Rapport largeur / hauteur de la zone une fois affichée sur un écran 4:3 (pixel Oric : 4/240 sur 3/200)."""
    return (w * 4 / 240) / (h * 3 / 200)


def reduire(img, fmt):
    """Lignes de pixels 0/1 de l'image réduite : moyenne par zone, puis seuil à 50 %."""
    sx, sy = facteurs(fmt)
    lignes = pixels(img)
    w0, h0 = len(lignes[0]), len(lignes)
    w1, h1 = max(1, round(w0 * sx)), max(1, round(h0 * sy))
    sortie = []
    for y in range(h1):
        y0, y1 = y * h0 / h1, (y + 1) * h0 / h1
        ligne = []
        for x in range(w1):
            x0, x1 = x * w0 / w1, (x + 1) * w0 / w1
            total = surface = 0.0
            for j in range(int(y0), min(h0, int(y1) + 1)):
                hj = min(y1, j + 1) - max(y0, j)
                for i in range(int(x0), min(w0, int(x1) + 1)):
                    a = hj * (min(x1, i + 1) - max(x0, i))
                    if a > 0:
                        surface += a
                        total += a * lignes[j][i]
            ligne.append(1 if total * 2 >= surface else 0)
        sortie.append(ligne)
    return sortie


def octets(w_px, h):
    return (w_px + 5) // 6 * h


def taille_table(nom, fmt=None):
    """Octets d'une table au format Oric, à l'échelle de l'original (fmt None) ou réduite."""
    total = 0
    for img in imgtab.load(nom):
        if fmt is None:
            total += octets(img.width * 7, img.height)
        else:
            sx, sy = facteurs(fmt)
            total += octets(max(1, round(img.width * 7 * sx)), max(1, round(img.height * sy)))
    return total


def total_niveau(niveau, fmt=None):
    """Octets d'images (prince, épée, décor, ennemi) d'un niveau, au format Oric, sans décalage."""
    sys.path.insert(0, str(ICI.parent / "tools"))
    import roomtest_build as r
    bg, ch = r.SETS[r.LEVEL_SET[niveau]]
    noms = ["IMG.CHTAB1", "IMG.CHTAB2", "IMG.CHTAB3", "IMG.CHTAB5", f"IMG.BGTAB1.{bg}", f"IMG.BGTAB2.{bg}", r.CHSETS[ch]]
    return sum(taille_table(n, fmt) for n in noms)


def densite(lignes):
    return sum(map(sum, lignes)) / (len(lignes) * len(lignes[0]))


def png(chemin, zoom=4):
    from PIL import Image
    img = imgtab.load("IMG.CHTAB1")[39]
    vues = [pixels(img)] + [reduire(img, f) for f in FORMATS]
    L = sum(len(v[0]) for v in vues) + 10 * len(vues)
    H = max(len(v) for v in vues) + 10
    im = Image.new("L", (L, H), 80)
    x = 5
    for v in vues:
        for y, l in enumerate(v):
            for i, on in enumerate(l):
                im.putpixel((x + i, 5 + y), 255 if on else 0)
        x += len(v[0]) + 10
    im.resize((im.width * zoom, im.height * zoom), Image.NEAREST).save(chemin)


def main():
    for f, (w, h) in FORMATS.items():
        sx, sy = facteurs(f)
        print(f"format {f} : {w}x{h}, facteurs {sx:.3f} x {sy:.3f}, forme {forme(w, h):.3f}  (l'original : 4/3)")
    print(f"{'table':14} {'origine':>8} {'A':>7} {'B':>7}")
    for nom in ("IMG.CHTAB1", "IMG.CHTAB2", "IMG.CHTAB3", "IMG.CHTAB5", "IMG.CHTAB4.GD", "IMG.BGTAB1.DUN", "IMG.BGTAB2.DUN",
                "IMG.BGTAB1.PAL", "IMG.BGTAB2.PAL"):
        print(f"{nom:14} {taille_table(nom):8} {taille_table(nom, 'A'):7} {taille_table(nom, 'B'):7}")
    if len(sys.argv) > 1:
        png(sys.argv[1])


if __name__ == "__main__":
    main()
