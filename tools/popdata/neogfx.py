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
MAX_BANKS = 32                 # banques de flash Trinity $A0-$BF (abandonnées : ADR-004)
GFX_SIZE = 32768               # mémoire graphique, page blitter $90 (ADR-004)


@dataclass
class NeoImage:
    table: str
    index: int                 # numéro d'image dans la table (1..n)
    mirrored: bool
    width_px: int
    height: int
    data: bytes                # height * stride octets
    variant: str = "normal"    # normal, inverted (mode AND), eor (mode XOR)

    @property
    def stride(self):
        return (self.width_px + 7) // 8

    @property
    def key(self):
        return (self.table, self.index, self.mirrored, self.variant)


def pack_row(bits):
    """Liste de 0/1 (gauche -> droite) -> octets, bit 7 = pixel de gauche."""
    out = bytearray((len(bits) + 7) // 8)
    for x, on in enumerate(bits):
        if on:
            out[x >> 3] |= 0x80 >> (x & 7)
    return bytes(out)


def unpack_row(data, width_px):
    return [(data[x >> 3] >> (7 - (x & 7))) & 1 for x in range(width_px)]


def pixel_rows(img, mirrored=False):
    """Lignes de pixels 0/1 d'une HiresImage, éventuellement retournées."""
    rows = []
    for y in range(img.height):
        bits = [on for on, _ in img.bits(y)]
        if mirrored:
            bits.reverse()
        rows.append(bits)
    return rows


def convert(table_name, img, mirrored=False, variant="normal"):
    """HiresImage (popdata.imgtab) -> NeoImage (variante : voir popdata.opacity)."""
    from .opacity import variant_bitmap
    rows = variant_bitmap(pixel_rows(img, mirrored), variant)
    width = len(rows[0]) if rows else img.width * 7
    return NeoImage(table_name, img.index, mirrored, width, img.height,
                    b"".join(pack_row(r) for r in rows), variant)


@dataclass
class Placement:
    image: NeoImage
    bank: int
    offset: int


@dataclass
class BankSet:
    banks: list = field(default_factory=list)        # bytearray par banque
    placements: list = field(default_factory=list)
    bank_size: int = BANK_SIZE
    max_banks: int = MAX_BANKS

    def footprint(self, image):
        """Place à réserver dans la banque.

        Contournement du firmware Trinity (blitter.cpp:622, T-61) : la vérification
        de fin de zone compare la largeur en PIXELS au reste de la banque, alors
        qu'une ligne 1 bit n'occupe que stride octets. On garantit donc que
        début de la dernière ligne + largeur en pixels <= fin de banque.
        """
        size = len(image.data)
        if image.height == 0:
            return size
        return max(size, (image.height - 1) * image.stride + image.stride * 8)

    def add(self, image):
        size = len(image.data)
        need = self.footprint(image)
        if need > self.bank_size:
            raise ValueError(f"image {image.key} trop grande ({size} o)")
        # premier ajustement : première banque ayant la place
        for n, bank in enumerate(self.banks):
            if len(bank) + need <= self.bank_size:
                break
        else:
            if len(self.banks) >= self.max_banks:
                raise ValueError(f"place insuffisante ({self.max_banks} x {self.bank_size} o)")
            self.banks.append(bytearray())
            n = len(self.banks) - 1
        placement = Placement(image, n, len(self.banks[n]))
        self.banks[n] += image.data
        self.placements.append(placement)
        return placement

    def padded(self):
        return [bytes(b) + bytes(self.bank_size - len(b)) for b in self.banks]


def mirror_needed(table_name):
    """Les personnages (CHTAB*) sont dessinés dans les deux sens ; le décor non."""
    return "CHTAB" in table_name


def variants_needed(table_name, index, eor=True):
    """Variantes à précalculer en plus de « normal » (ADR-003)."""
    from .opacity import AND_IMAGES, EOR_TABLES
    out = []
    if (table_name, index) in AND_IMAGES:
        out.append("inverted")
    if eor and table_name in EOR_TABLES:
        out.append("eor")
    return out


def build(tables, first_bank=0, variants=True, bank_size=BANK_SIZE, max_banks=MAX_BANKS,
          mirrors=True, eor=True):
    """mirrors / eor : précalculer les retournements des personnages et les contours XOR.
    ADR-004 : False (calculés à la volée par le 6502)."""
    """tables : dict nom -> liste de HiresImage. Renvoie un BankSet.

    Les images sont triées par taille décroissante pour limiter les pertes.
    """
    images = []
    for name, imgs in tables.items():
        for img in imgs:          # images vides gardées (taille 0) : index = numéro
            extra = variants_needed(name, img.index, eor) if variants else []
            for variant in ["normal"] + extra:
                images.append(convert(name, img, variant=variant))
                if (mirrors and mirror_needed(name)) or variant == "inverted":
                    images.append(convert(name, img, mirrored=True, variant=variant))
    images.sort(key=lambda i: (-len(i.data), i.key))
    bs = BankSet(bank_size=bank_size, max_banks=max_banks)
    for im in images:
        bs.add(im)
    return bs
