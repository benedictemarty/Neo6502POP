"""Décodage des tables d'images hires (IMG.CHTAB*, IMG.BGTAB*).

Format (HIRES.S, DRAZ.S) :
  octet 0         : nombre d'images n
  octets 1..2n    : pointeurs 16 bits little-endian, base $6000
  image           : largeur (octets), hauteur (lignes), puis largeur*hauteur octets
                    lignes stockées de BAS en HAUT, 7 px/octet (bit0 = gauche),
                    bit 7 = palette (0 : violet/vert, 1 : bleu/orange).
"""
from dataclasses import dataclass

TABLE_BASE = 0x6000

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
# Couleurs hires approximatives : (pixel pair, pixel impair) selon le bit de palette
ARTIFACT = {
    0: ((255, 68, 253), (20, 245, 60)),    # violet, vert
    1: ((20, 207, 253), (255, 106, 60)),   # bleu, orange
}


@dataclass
class HiresImage:
    index: int                 # 1..n (numérotation du jeu)
    width: int                 # en octets
    height: int
    data: bytes                # lignes de haut en bas (déjà retournées)

    @property
    def pixel_width(self):
        return self.width * 7

    def row(self, y):
        return self.data[y * self.width:(y + 1) * self.width]

    def bits(self, y):
        """Liste (pixel_allumé, bit_palette) pour la ligne y, de gauche à droite."""
        out = []
        for byte in self.row(y):
            pal = byte >> 7
            out.extend(((byte >> b) & 1, pal) for b in range(7))
        return out


def parse(data: bytes):
    n = data[0]
    images = []
    for i in range(n):
        ptr = data[1 + 2 * i] | data[2 + 2 * i] << 8
        off = ptr - TABLE_BASE
        if not 0 < off < len(data) - 1:
            raise ValueError(f"image {i + 1} : pointeur ${ptr:04X} hors fichier")
        w, h = data[off], data[off + 1]
        raw = data[off + 2: off + 2 + w * h]
        if len(raw) != w * h:
            raise ValueError(f"image {i + 1} tronquée")
        rows = [raw[r * w:(r + 1) * w] for r in range(h)]
        images.append(HiresImage(i + 1, w, h, b"".join(reversed(rows))))
    return images


def load(name: str):
    from . import IMAGES_DIR
    return parse((IMAGES_DIR / name).read_bytes())


def render_mono(img: HiresImage):
    """Matrice de pixels RGB, 1 bit par pixel (blanc/noir), 7*largeur px."""
    return [[WHITE if on else BLACK for on, _ in img.bits(y)] for y in range(img.height)]


def render_color(img: HiresImage, x0: int = 0):
    """Approximation des couleurs d'artefact NTSC.

    Deux pixels voisins allumés donnent du blanc ; un pixel isolé prend la
    couleur de sa colonne (parité de x0 + x) et du bit de palette de son octet.
    x0 = colonne écran de l'image : la couleur dépend du placement.
    """
    out = []
    for y in range(img.height):
        bits = img.bits(y)
        line = []
        for x, (on, pal) in enumerate(bits):
            if not on:
                line.append(BLACK)
                continue
            left = x > 0 and bits[x - 1][0]
            right = x + 1 < len(bits) and bits[x + 1][0]
            if left or right:
                line.append(WHITE)
            else:
                line.append(ARTIFACT[pal][(x0 + x) & 1])
        out.append(line)
    return out


def to_pil(pixels):
    from PIL import Image
    h = len(pixels)
    w = len(pixels[0]) if h else 0
    im = Image.new("RGB", (max(w, 1), max(h, 1)))
    im.putdata([p for row in pixels for p in row] or [BLACK])
    return im


def contact_sheet(images, color=False, columns=8, scale=2, pad=4):
    """Planche de toutes les images avec leur numéro."""
    from PIL import Image, ImageDraw
    render = render_color if color else render_mono
    tiles = [to_pil(render(img)) if img.width and img.height else None for img in images]
    cell_w = max((t.width for t in tiles if t), default=1) + pad
    cell_h = max((t.height for t in tiles if t), default=1) + pad + 10
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), (40, 40, 60))
    draw = ImageDraw.Draw(sheet)
    for i, (img, tile) in enumerate(zip(images, tiles)):
        x, y = (i % columns) * cell_w, (i // columns) * cell_h
        draw.text((x + 1, y), str(img.index), fill=(255, 255, 0))
        if tile:
            sheet.paste(tile, (x, y + 10))
    return sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)
