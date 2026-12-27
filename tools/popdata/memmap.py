"""Carte mémoire unique du jeu : toutes les adresses fixes, et les contrôles de recouvrement.

Les outils de construction tirent leurs adresses d'ici et les transmettent à l'assembleur ;
le tableau de docs/HAL.md est produit par table() (tools/memoire.py --doc)."""
from collections import namedtuple

# usage : « jeu » (toujours), « essai » (bancs d'essai seulement)
Zone = namedtuple("Zone", "name start end use content")

XFER = 0x0380              # réglages et état confiés aux scènes, puis rendus au jeu (hors des programmes)
HARNESS = 0x6000           # programme principal
HAL = 0x6400               # couche matérielle, puis images jusqu'à CHTAB3
CHTAB3 = 0x9000            # table du prince en RAM, puis images
IMLISTS = 0xAC00           # listes d'images d'origine (GRAFIX)
LEVEL = 0xB700
PEELBUF = 0xC100           # $C000-$C0FF : commutateurs Apple écrits par le code d'origine
PEEL_IMG = 0xC500
IMGBUF = 0x5216            # HAL : image retournée ou contours (trou entre GAMEBG et AUTO)
JOURNAL = 0x5380           # journal des bancs d'essai
PEELTAB = 0x5DC1           # HAL : rectangles des fonds sauvegardés (trou après AUTO)
INPUTS = 0xE966            # commandes des essais : trou entre SUBS et le module son
ROWBUF = 0xF8AA            # HAL : une ligne relue (trou après les rts de MASTER)
LINEBUF = 0xDB40           # relecture de l'écran, après la dernière trame d'un essai
TEXTLINE = 0xDFD8          # GAMEEQ : fin de la zone libre après SPECIALK
SOUND_STUB = 0xEA00
COMBAT = 0xEA10            # routines de combat de MISC, code du niveau, images
MOVER = 0xEE00
MASTER_STUB = 0xF880
MISC = 0xF900
HIGH = 0xF990              # début de niveau, redémarrage, invite
KERNEL = 0xFC00
TESTCODE = 0x7F00          # essais : code à part, entre la HAL et les images de tous les jeux
TESTEND = 0x8100
GFX_SIZE = 0x8000          # mémoire graphique (page blitter $90), hors espace du 65C02

ZONES = (
    Zone("programme", HARNESS, HAL, "jeu", "boucle de jeu (`src/room/roomtest.asm`)"),
    Zone("hal", HAL, CHTAB3, "jeu", "couche matérielle, index, puis images de combat"),
    Zone("chtab3", CHTAB3, IMLISTS, "jeu", "table `CHTAB3`, puis images de combat"),
    Zone("listes", IMLISTS, LEVEL, "jeu", "listes d'images du code d'origine"),
    Zone("niveau", LEVEL, 0xC000, "jeu", "niveau, relu de la clé"),
    Zone("fonds", PEELBUF, PEEL_IMG, "jeu", "fonds sauvegardés sous les personnages"),
    Zone("images", PEEL_IMG, 0xD000, "jeu", "images de combat"),
    Zone("son", SOUND_STUB, COMBAT, "jeu", "`rts` à la place du module son"),
    Zone("combat", COMBAT, MOVER, "jeu", "combat, code du niveau, puis images"),
    Zone("maitre", MASTER_STUB, ROWBUF, "jeu", "`rts` à la place du module MASTER"),
    Zone("misc", MISC, HIGH, "jeu", "MISC réduit (`src/game/misc.asm`)"),
    Zone("haut", HIGH, KERNEL, "jeu", "début de niveau et redémarrage"),
    Zone("commandes", INPUTS, SOUND_STUB, "essai", "commandes enregistrées"),
    Zone("tampon_image", IMGBUF, JOURNAL, "jeu", "couche matérielle : image retournée, contours"),
    Zone("journal", JOURNAL, 0x5400, "essai", "journal des bancs d'essai"),
    Zone("tampon_fonds", PEELTAB, 0x5E00, "jeu", "couche matérielle : table des fonds sauvegardés"),
    Zone("tampon_ligne", ROWBUF, ROWBUF + 80, "jeu", "couche matérielle : ligne relue"),
)


def zone(name):
    return next(z for z in ZONES if z.name == name)


def overlaps(blocks):
    """BLOCKS : [(nom, début, taille)]. Renvoie les couples de noms qui se recouvrent."""
    ordered = sorted((start, start + size, name) for name, start, size in blocks if size)
    found, last_end, last = [], 0, None
    for start, end, name in ordered:
        if start < last_end:
            found.append((last, name))
        if end > last_end:
            last_end, last = end, name
    return found


def check(blocks):
    """Refuse des blocs chargés qui se recouvrent ou qui atteignent le noyau."""
    bad = overlaps(blocks)
    if bad:
        raise ValueError(f"blocs en recouvrement : {bad}")
    over = [name for name, start, size in blocks if start + size > KERNEL and start < 0x10000
            and start != 0xFFFF]
    if over:
        raise ValueError(f"blocs sur le noyau : {over}")


def table(modules=()):
    """Tableau Markdown de la carte ; MODULES : [(nom, début, fin)] du code d'origine."""
    rows = [(z.start, z.end, z.content + (" (essais seulement)" if z.use == "essai" else ""))
            for z in ZONES]
    rows += [(start, end, f"module d'origine `{name}`") for name, start, end in modules]
    lines = ["| Zone | Octets | Contenu |", "|---|---|---|"]
    lines += [f"| `${s:04X}`-`${e - 1:04X}` | {e - s} | {c} |" for s, e, c in sorted(rows)]
    return "\n".join(lines) + "\n"
