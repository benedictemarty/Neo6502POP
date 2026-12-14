"""Modes d'opacité du moteur hires d'origine et leur traduction pour le blitter Neo6502.

Référence Apple (HIRES.S, OPACITY) : 0 AND, 1 ORA, 2 STA, 3 XOR spécial, 4 masque.
Voir docs/adr/ADR-003-modes-opacite.md.

Le modèle travaille sur des lignes de pixels 0/1 (le bit de palette ne joue pas :
la couleur est choisie au rendu). `image` = liste de lignes (liste de 0/1),
écran = liste de lignes, `x` = colonne de l'image à l'écran.
"""
import re

from . import UPSTREAM_SRC

AND, ORA, STA, EOR, MASK = range(5)
NAMES = {AND: "and", ORA: "ora", STA: "sta", EOR: "eor", MASK: "mask"}

# Images dessinées en mode AND (FRAMEADV addamask/adda/domaskb, GAMEBG blank/pmaski)
# (table, image) ; les deux décors (DUN/PAL) et les deux jeux de cinématique (A/B).
AND_IMAGES = {
    ("IMG.BGTAB1.DUN", 3), ("IMG.BGTAB1.DUN", 4),
    ("IMG.BGTAB1.PAL", 3), ("IMG.BGTAB1.PAL", 4),     # maska = 3, maskb = 4 (BGDATA.S)
    ("IMG.BGTAB2.DUN", 12), ("IMG.BGTAB2.PAL", 12),   # blank = $8C (GAMEBG.S:100)
    ("IMG.BGTAB1.DUN", 13), ("IMG.BGTAB1.PAL", 13),   # gatecmask (drawgatec, FRAMEADV.S)
    ("IMG.BGTAB1.DUN", 17), ("IMG.BGTAB1.PAL", 17),   # CUmask = $11 (masque du rebord, escalade)
    ("IMG.BGTAB1.DUN", 109), ("IMG.BGTAB1.PAL", 109), # doormask $6D (drawexitb, FRAMEADV.S)
    ("IMG.CHTAB6.A", 44), ("IMG.CHTAB6.A", 34),       # pmaski = $2C, $22 (GAMEBG.S:134)
    ("IMG.CHTAB6.B", 44), ("IMG.CHTAB6.B", 34),
}
# Tables dessinées en XOR (ombre du prince : DrawEored, GAMEBG.S) = images du prince
EOR_TABLES = {"IMG.CHTAB1", "IMG.CHTAB2", "IMG.CHTAB3", "IMG.CHTAB5"}


def masktab():
    """MASKTAB de HRTABLES.S (128 octets, index = octet image sans bit 7)."""
    text = (UPSTREAM_SRC / "Source/HRTABLES.S").read_text(encoding="latin-1")
    start = text.index("MASKTAB HEX")
    values = []
    for line in text[start:].splitlines():
        m = re.match(r"^(?:MASKTAB)?\s+HEX\s+([0-9A-Fa-f,]+)", line)
        if m:
            values += [int(v, 16) for v in m.group(1).split(",")]
        elif values and line.strip() and not line.startswith("*"):
            break
        if len(values) >= 128:
            break
    return values[:128]


# ---------------------------------------------------------------------------
# Référence Apple
# ---------------------------------------------------------------------------

def shift_right(row):
    return [0] + row[:-1]


def apple_draw(screen, image, x, mode, masks=None):
    """Applique un mode d'origine (pixels, pas d'octets : OFFSET est déjà dans x)."""
    out = [r[:] for r in screen]
    for y, row in enumerate(image):
        line = out[y]
        if mode == MASK:
            masks = masks or masktab()
            halo = [0] * len(row)
            for b in range(0, len(row), 7):          # octet par octet (7 pixels)
                byte = sum(bit << k for k, bit in enumerate(row[b:b + 7]))
                clear = ~masks[byte] & 0x7F
                for k in range(7):
                    if b + k < len(row) and clear >> k & 1:
                        halo[b + k] = 1
        for px, bit in enumerate(row):
            sx = x + px
            if not 0 <= sx < len(line):
                continue
            if mode == AND:
                line[sx] &= bit
            elif mode == ORA:
                line[sx] |= bit
            elif mode == STA:
                line[sx] = bit
            elif mode == MASK:
                line[sx] = (line[sx] & (0 if halo[px] else 1)) | bit
        if mode == EOR:
            shifted = shift_right(row + [0])         # déborde d'un pixel à droite
            ext = row + [0]
            for px in range(len(ext)):
                sx = x + px
                if 0 <= sx < len(line):
                    line[sx] = (line[sx] | ext[px]) ^ shifted[px]
    return out


# ---------------------------------------------------------------------------
# Traduction Neo6502 : suite d'opérations « solidmasked » du blitter 12,3
# ---------------------------------------------------------------------------

def variant_bitmap(image, variant):
    """Bitmap précalculé d'une variante : normal, inversé (AND) ou contour (XOR)."""
    if variant == "normal":
        return image
    if variant == "inverted":
        return [[1 - b for b in row] for row in image]
    if variant == "eor":
        return [[a ^ b for a, b in zip(row + [0], shift_right(row + [0]))] for row in image]
    raise ValueError(variant)


def neo_ops(mode):
    """Opérations à émettre : (variante, décalage x, valeur écrite)."""
    if mode == ORA:
        return [("normal", 0, 1)]
    if mode == STA:
        return [("ones", 0, 0), ("normal", 0, 1)]     # rectangle noir, puis l'image
    if mode == AND:
        return [("inverted", 0, 0)]                   # noir là où l'image vaut 0
    if mode == MASK:
        # LayMask (liste mid) : halo noir puis image. FASTMASK (liste fore) s'arrête au
        # halo : l'image y est une entrée ORA séparée (maddfore). Voir docs/HAL.md.
        return [("normal", -1, 0), ("normal", 1, 0), ("normal", 0, 1)]
    if mode == EOR:
        return [("normal", 0, 0), ("eor", 0, 1)]
    raise ValueError(mode)


def neo_draw(screen, image, x, mode):
    """Simule le blitter : là où le bitmap vaut 1, écrit la valeur (solidmasked)."""
    out = [r[:] for r in screen]
    for variant, dx, value in neo_ops(mode):
        if variant == "ones":
            bitmap = [[1] * len(row) for row in image]
        else:
            bitmap = variant_bitmap(image, variant)
        for y, row in enumerate(bitmap):
            for px, bit in enumerate(row):
                sx = x + dx + px
                if bit and 0 <= sx < len(out[y]):
                    out[y][sx] = value
    return out


def blit_count(mode):
    return len(neo_ops(mode))
