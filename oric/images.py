#!/usr/bin/env python3
"""Convertit une image du prince (IMG.CHTAB1) au format hires de l'Oric : 6 pixels par octet, bit 5 à gauche,
bit 6 à 1. Sortie : prince.bin = largeur en octets, hauteur, puis les lignes de haut en bas."""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent / "tools")]
from popdata import imgtab  # noqa: E402


def pixels(img):
    """Lignes de pixels 0/1, de gauche à droite, haut en bas."""
    return [[1 if on else 0 for on, _ in img.bits(y)] for y in range(img.height)]


def vers_oric(img):
    return vers_oric_lignes(pixels(img))


def vers_oric_lignes(lignes):
    """Comme vers_oric, pour des lignes de pixels déjà calculées (image réduite, par exemple)."""
    largeur_px = len(lignes[0])
    w = (largeur_px + 5) // 6
    sortie = bytearray([w, len(lignes)])
    for l in lignes:
        l = l + [0] * (w * 6 - len(l))
        for c in range(w):
            sortie.append(0x40 | sum(l[c * 6 + p] << (5 - p) for p in range(6)))
    return bytes(sortie)


def decale(img, s, masque=False):
    """Image décalée de s pixels vers la droite, (w+1) octets par ligne (w = largeur de vers_oric), bit 6 à 1.
    Avec masque=True : octets de masque (1 = on garde le fond), pour un dessin ET puis OU."""
    lignes = pixels(img)
    w = (len(lignes[0]) + 5) // 6
    sortie = bytearray()
    for l in lignes:
        l = [0] * s + l
        l = l + [0] * ((w + 1) * 6 - len(l))
        for c in range(w + 1):
            v = sum(l[c * 6 + p] << (5 - p) for p in range(6))
            sortie.append(0x40 | ((~v & 0x3F) if masque else v))
    return bytes(sortie)


if __name__ == "__main__":
    img = imgtab.load("IMG.CHTAB1")[39]
    (ICI / "prince.bin").write_bytes(vers_oric(img))
    (ICI / "prince6.bin").write_bytes(b"".join(decale(img, k) for k in range(6)))
    (ICI / "masque6.bin").write_bytes(b"".join(decale(img, k, True) for k in range(6)))
    print(f"image {img.index} : {img.width * 7}x{img.height} px, {len(vers_oric(img))} octets au format Oric")
