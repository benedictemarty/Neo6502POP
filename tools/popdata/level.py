"""Décodage des fichiers LEVEL (blueprint de 2304 octets).

Structure : EQ.S (dum blueprnt / dum INFO), indexation des salles 1..24.
"""
from dataclasses import dataclass, field, asdict

LEVEL_SIZE = 2304
ROOMS = 24
BLOCKS = 30                   # 3 rangées x 10 colonnes
NO_GUARD = 30                 # GdStartBlock >= 30 : pas de garde (AUTO.S:1271)

OFF_BLUETYPE = 0x000
OFF_BLUESPEC = 0x2D0
OFF_LINKLOC = 0x5A0
OFF_LINKMAP = 0x6A0
OFF_MAP = 0x7A0
OFF_INFO = 0x800

IDMASK = 0x1F                 # EQ.S : idmask
REQMASK = 0x20                # EQ.S : reqmask
SECMASK = 0xC0                # EQ.S : secmask

# BGDATA.S : identifiants de pièces
PIECES = [
    "space", "floor", "spikes", "posts", "gate", "dpressplate", "pressplate",
    "panelwif", "pillarbottom", "pillartop", "flask", "loose", "panelwof",
    "mirror", "rubble", "upressplate", "exit", "exit2", "slicer", "torch",
    "block", "bones", "sword", "window", "window2", "archbot", "archtop1",
    "archtop2", "archtop3", "archtop4",
]


@dataclass
class Tile:
    piece: int
    spec: int
    flags: int                # bits 5-7 bruts de BLUETYPE

    @property
    def name(self):
        return PIECES[self.piece] if self.piece < len(PIECES) else f"?{self.piece}"


@dataclass
class Guard:
    block: int
    face: int
    x: int
    seq: int                  # SeqH << 8 | SeqL
    prog: int


@dataclass
class Room:
    number: int               # 1..24
    left: int
    right: int
    up: int
    down: int
    tiles: list = field(default_factory=list)
    guard: Guard | None = None


@dataclass
class Link:
    room: int
    block: int
    timer: int
    last: bool


@dataclass
class Level:
    rooms: list
    links: list
    kid_room: int
    kid_block: int
    kid_face: int
    sword_room: int
    sword_block: int
    raw: bytes = field(repr=False, default=b"")

    def room(self, n):
        return self.rooms[n - 1]

    def to_dict(self):
        d = asdict(self)
        d.pop("raw")
        for r in d["rooms"]:
            for t, tile in zip(r["tiles"], self.room(r["number"]).tiles):
                t["name"] = tile.name
        return d


def decode_link(loc, lmap):
    """LINKLOC : bits0-4 bloc, bits5-6 salle(bas), bit7 fin ; LINKMAP : bits0-4 minuterie, bits5-7 salle(haut)."""
    return Link(
        room=((lmap >> 5) << 2) | ((loc >> 5) & 3),
        block=loc & 0x1F,
        timer=lmap & 0x1F,
        last=bool(loc & 0x80),
    )


def parse(data: bytes) -> Level:
    if len(data) != LEVEL_SIZE:
        raise ValueError(f"taille {len(data)} != {LEVEL_SIZE}")
    info = data[OFF_INFO:]
    gd = lambda k, i: info[0x47 + 24 * k + i]
    rooms = []
    for n in range(1, ROOMS + 1):
        base = (n - 1) * BLOCKS
        m = data[OFF_MAP + 4 * (n - 1): OFF_MAP + 4 * n]
        room = Room(n, *m)
        for b in range(BLOCKS):
            t = data[OFF_BLUETYPE + base + b]
            room.tiles.append(Tile(t & IDMASK, data[OFF_BLUESPEC + base + b], t & 0xE0))
        i = n - 1
        if gd(0, i) < NO_GUARD:
            room.guard = Guard(gd(0, i), gd(1, i), gd(2, i),
                               gd(5, i) << 8 | gd(3, i), gd(4, i))
        rooms.append(room)
    links = []
    for i in range(256):
        loc, lmap = data[OFF_LINKLOC + i], data[OFF_LINKMAP + i]
        links.append(decode_link(loc, lmap))
    return Level(rooms, links, info[0x40], info[0x41], info[0x42],
                 info[0x44], info[0x45], data)


def load(n: int) -> Level:
    from . import LEVELS_DIR
    return parse((LEVELS_DIR / f"LEVEL{n}").read_bytes())


def links_from(level: Level, index: int):
    """Suit la chaîne de liens d'une plaque de pression à partir de l'index LINKLOC."""
    out = []
    while index < 256:
        link = level.links[index]
        out.append(link)
        if link.last:
            break
        index += 1
    return out
