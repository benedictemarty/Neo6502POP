#!/usr/bin/env python3
"""Réduction des images pour l'écran de l'Oric (US-084). Deux formats de zone de jeu, tous deux à la forme de
l'original sur un écran 4:3 (pixel de l'Oric 1,2 fois plus large que celui de l'Apple II) :
  A : 180 x 150 pixels (facteurs 0,643 en largeur, 0,781 en hauteur) ; blocs de décor de 18 pixels = 3 octets
  B : 144 x 120 pixels (facteurs 0,514 en largeur, 0,625 en hauteur) ; blocs de 14,4 pixels
  C : 240 x 200 pixels, tout l'écran hires (facteurs 0,857 en largeur, 1,042 en hauteur) ; blocs de 24 pixels = 4 octets
L'original fait 280 x 192. Usage : python3 oric/reduction.py [SORTIE.png] ; python3 oric/reduction.py planche SORTIE.png"""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parent / "tools")]
from images import pixels  # noqa: E402
from popdata import imgtab  # noqa: E402

ORIGINE = (280, 192)
FORMATS = {"A": (180, 150), "B": (144, 120), "C": (240, 200)}


def facteurs(fmt):
    w, h = FORMATS[fmt]
    return w / ORIGINE[0], h / ORIGINE[1]


def forme(w, h):
    """Rapport largeur / hauteur de la zone une fois affichée sur un écran 4:3 (pixel Oric : 4/240 sur 3/200)."""
    return (w * 4 / 240) / (h * 3 / 200)


def couverture(img, fmt):
    """Matrice (hauteur x largeur réduites) de la part de pixels allumés de chaque zone de l'original, de 0 à 1."""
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
            ligne.append(total / surface)
        sortie.append(ligne)
    return sortie


def reduire(img, fmt, methode="seuil"):
    """Lignes de pixels 0/1 de l'image réduite.
    « seuil » : moyenne par zone puis seuil à 50 % (personnages : contours nets).
    « diffusion » : même moyenne, puis diffusion d'erreur de Floyd-Steinberg qui conserve la quantité de pixels allumés
    (décors, dont les ombres sont des trames de points isolés que le seuil efface)."""
    cov = couverture(img, fmt)
    if methode == "seuil":
        return [[1 if v >= 0.5 else 0 for v in l] for l in cov]
    h, w = len(cov), len(cov[0])
    sortie = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            v = cov[y][x]
            on = 1 if v >= 0.5 else 0
            sortie[y][x] = on
            e = v - on
            for dx, dy, k in ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1)):
                if 0 <= x + dx < w and y + dy < h:
                    cov[y + dy][x + dx] += e * k / 16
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


def planche(chemin, echantillons=None):
    """Planche de comparaison : chaque image à l'origine, au format A et au format B, à la même taille PHYSIQUE
    relative à sa zone de jeu (zone de 4 unités de large pour 3 de haut sur un écran 4:3)."""
    from PIL import Image, ImageDraw
    echantillons = echantillons or [
        ("IMG.CHTAB1", 1), ("IMG.CHTAB1", 39), ("IMG.CHTAB1", 20), ("IMG.CHTAB4.GD", 1), ("IMG.CHTAB4.GD", 12),
        ("IMG.BGTAB1.DUN", 1), ("IMG.BGTAB1.DUN", 8), ("IMG.BGTAB1.DUN", 30), ("IMG.BGTAB2.DUN", 2), ("IMG.BGTAB2.DUN", 6)]
    L = 1120                              # largeur physique de la zone de jeu, en pixels de la planche
    pas = {"0": (L / ORIGINE[0], L * 0.75 / ORIGINE[1])}
    for f, (w, h) in FORMATS.items():
        pas[f] = (L / w, L * 0.75 / h)
    cellules, haut = [], 0
    for nom, n in echantillons:
        img = imgtab.load(nom)[n - 1]
        m = "diffusion" if nom.startswith("IMG.BGTAB") else "seuil"
        vues = {"0": pixels(img), **{f: reduire(img, f, m) for f in FORMATS}}
        rendus = {}
        for k, lignes in vues.items():
            im = Image.new("L", (len(lignes[0]), len(lignes)))
            im.putdata([255 if on else 0 for l in lignes for on in l])
            rendus[k] = im.resize((round(len(lignes[0]) * pas[k][0]), round(len(lignes) * pas[k][1])), Image.NEAREST)
        cellules.append((f"{nom} n°{n}", rendus))
        haut += max(r.height for r in rendus.values()) + 22
    colw = max(max(r[k].width for _, r in cellules) for k in "0" + "".join(FORMATS)) + 20
    feuille = Image.new("L", (4 * colw + 20, haut + 30), 60)
    d = ImageDraw.Draw(feuille)
    for i, t in enumerate(("origine 280x192", "format A 180x150", "format B 144x120", "format C 240x200")):
        d.text((10 + i * colw, 6), t, fill=255)
    y = 24
    for titre, rendus in cellules:
        d.text((10, y), titre, fill=180)
        y += 12
        for i, k in enumerate("0" + "".join(FORMATS)):
            feuille.paste(rendus[k], (10 + i * colw, y))
        y += max(r.height for r in rendus.values()) + 10
    feuille.save(chemin)


def main():
    for f, (w, h) in FORMATS.items():
        sx, sy = facteurs(f)
        print(f"format {f} : {w}x{h}, facteurs {sx:.3f} x {sy:.3f}, forme {forme(w, h):.3f}  (l'original : 4/3)")
    print(f"{'table':14} {'origine':>8} {'A':>7} {'B':>7} {'C':>7}")
    for nom in ("IMG.CHTAB1", "IMG.CHTAB2", "IMG.CHTAB3", "IMG.CHTAB5", "IMG.CHTAB4.GD", "IMG.BGTAB1.DUN", "IMG.BGTAB2.DUN",
                "IMG.BGTAB1.PAL", "IMG.BGTAB2.PAL"):
        print(f"{nom:14} {taille_table(nom):8} {taille_table(nom, 'A'):7} {taille_table(nom, 'B'):7} {taille_table(nom, 'C'):7}")
    if len(sys.argv) > 2 and sys.argv[1] == "planche":
        planche(sys.argv[2])
    elif len(sys.argv) > 1:
        png(sys.argv[1])


if __name__ == "__main__":
    main()
