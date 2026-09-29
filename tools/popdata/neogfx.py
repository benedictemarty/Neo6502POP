"""Conversion des images hires vers le format du blitter Neo6502.

Format d'une image convertie (voir docs/FORMATS.md) :
- 1 bit par pixel, bit de poids fort = pixel de gauche (blitter 12,3, format 2) ;
- largeur en pixels = 7 x largeur Apple (le bit de palette est ignoré) ;
- ligne complétée à l'octet : stride = ceil(largeur_px / 8) ;
- lignes de HAUT en BAS ;
- une version miroir horizontale pour les images de personnages.
Les images sont réparties dans des banques de 8 Ko sans chevauchement.
"""
from dataclasses import dataclass, field

BANK_SIZE = 8192
MAX_BANKS = 32                 # banques de flash Trinity $A0-$BF


@dataclass
class NeoImage:
    table: str
    index: int                 # numéro d'image dans la table (1..n)
    mirrored: bool
    width_px: int
    height: int
    data: bytes                # height * stride octets

    @property
    def stride(self):
        return (self.width_px + 7) // 8

    @property
    def key(self):
        return (self.table, self.index, self.mirrored)


def pack_row(bits):
    """Liste de 0/1 (gauche -> droite) -> octets, bit 7 = pixel de gauche."""
    out = bytearray((len(bits) + 7) // 8)
    for x, on in enumerate(bits):
        if on:
            out[x >> 3] |= 0x80 >> (x & 7)
    return bytes(out)


def unpack_row(data, width_px):
    return [(data[x >> 3] >> (7 - (x & 7))) & 1 for x in range(width_px)]


def convert(table_name, img, mirrored=False):
    """HiresImage (popdata.imgtab) -> NeoImage."""
    rows = []
    for y in range(img.height):
        bits = [on for on, _ in img.bits(y)]
        if mirrored:
            bits.reverse()
        rows.append(pack_row(bits))
    return NeoImage(table_name, img.index, mirrored, img.width * 7, img.height, b"".join(rows))


@dataclass
class Placement:
    image: NeoImage
    bank: int
    offset: int


@dataclass
class BankSet:
    banks: list = field(default_factory=list)        # bytearray par banque
    placements: list = field(default_factory=list)

    def add(self, image):
        size = len(image.data)
        if size > BANK_SIZE:
            raise ValueError(f"image {image.key} trop grande ({size} o)")
        # premier ajustement : première banque ayant la place
        for n, bank in enumerate(self.banks):
            if len(bank) + size <= BANK_SIZE:
                break
        else:
            if len(self.banks) >= MAX_BANKS:
                raise ValueError("plus de banques disponibles")
            self.banks.append(bytearray())
            n = len(self.banks) - 1
        placement = Placement(image, n, len(self.banks[n]))
        self.banks[n] += image.data
        self.placements.append(placement)
        return placement

    def padded(self):
        return [bytes(b) + bytes(BANK_SIZE - len(b)) for b in self.banks]


def mirror_needed(table_name):
    """Les personnages (CHTAB*) sont dessinés dans les deux sens ; le décor non."""
    return "CHTAB" in table_name


def build(tables, first_bank=0):
    """tables : dict nom -> liste de HiresImage. Renvoie un BankSet.

    Les images sont triées par taille décroissante pour limiter les pertes.
    """
    images = []
    for name, imgs in tables.items():
        for img in imgs:          # images vides gardées (taille 0) : index = numéro
            images.append(convert(name, img))
            if mirror_needed(name):
                images.append(convert(name, img, mirrored=True))
    images.sort(key=lambda i: (-len(i.data), i.key))
    bs = BankSet()
    for im in images:
        bs.add(im)
    return bs
