#!/usr/bin/env python3
"""Scènes de la princesse (US-034) : ce qu'elles montrent, image par image.

Usage : tools/scenes.py SCENE SABLIER DOSSIER     (aperçu en PNG)

Le code d'origine (PLAYCUT, SUBS.S) est exécuté par un 65C02 simulé (py65), sans dessin ; ses listes
de dessin sont relevées à chaque « drawall », puis composées ici sur le décor de la chambre. Scène 0 :
l'ouverture ; 1 à 5 et 8 : entre les niveaux ; 6 : temps écoulé ; 7 : retrouvailles.
Sablier : 3 (plein) à 7 (dernières minutes), choisi par « getglass » d'après les minutes restantes.
"""
import argparse
import functools
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from popdata import asmbin, imgtab, memmap, room  # noqa: E402

MODULES = ("GRAFIX", "TABLES", "FRAMEADV", "GAMEBG", "TOPCTRL", "AUTO", "CTRLSUBS", "CTRL", "COLL", "MOVER",
           "SPECIALK", "SEQTABLE", "FRAMEDEF", "SUBS")
MINUTES = {3: 0x60, 4: 0x40, 5: 0x20, 6: 0x10, 7: 0x05}      # MinLeft (BCD) de chaque état du sablier
LISTS = {"bg": ("X", "Y", "IMG", "OP"),
         "mid": ("X", "OFF", "Y", "IMG", "OP", "TYP", "TAB", "CU", "CD", "CL", "CR"),
         "fg": ("X", "Y", "IMG", "OP")}
RTS = 0x60
END = 0x0200                                                 # adresse de retour de PLAYCUT


def record(scene, glass):
    """[{"SPEED", "sand", "GlassState", "bg", "mid", "fg", "song"}] : les images de la scène.

    "song" = (numéro d'air, images jouées à sa place quand le son est coupé)."""
    from py65.devices.mpu65c02 import MPU
    from py65.memory import ObservableMemory
    ram = [0] * 0x10000
    sym = {}
    for name in MODULES:
        m = asmbin.load(name)
        ram[m.start:m.start + len(m.data)] = m.data
        sym.update(m.symbols)
    subs = asmbin.load("SUBS").symbols
    special = asmbin.load("SPECIALK")
    ram[special.start:special.start + len(special.data)] = [RTS] * len(special.data)   # ni clavier ni manette
    ram[memmap.SOUND_STUB:memmap.SOUND_STUB + 12] = [RTS] * 12                          # bruitages : sans effet
    for name in ("PAUSE", "pburn", "pstars", "pflow", "flashon", "flashoff", "PlaySong", "vblank", "strobe",
                 "PAGEFLIP", "drawall"):
        ram[subs[name]] = RTS
    ram[sym["soundon"]] = 0
    ram[sym["level"]] = 1
    ram[sym["MinLeft"]] = MINUTES[glass]
    ram[sym["purpleflag"]] = 1
    memory = ObservableMemory(subject=ram)
    cpu = MPU(memory=memory, pc=subs["PLAYCUT"])
    cpu.a, cpu.sp = scene, 0xFD
    ram[0x1FE], ram[0x1FF] = (END - 1) & 255, (END - 1) >> 8
    songs = {subs["PlaySong"]: False, subs["PlaySongX"]: True, subs["PlaySongI"]: True}
    frames = []
    for _ in range(40_000_000):
        if cpu.pc == END:
            return frames
        if cpu.pc in songs and frames:
            frames[-1]["song"] = (cpu.a, cpu.x if songs[cpu.pc] else 0)
        elif cpu.pc == subs["drawall"]:
            frame = {n: ram[sym[n]] for n in ("SPEED", "GlassState")}
            frame["sand"] = ram[subs["psandcount"]] < 128
            for group, fields in LISTS.items():
                n = ram[sym[group + "X"]]
                frame[group] = [{f: ram[sym[group + f] + k] for f in fields} for k in range(1, n + 1)]
            frames.append(frame)
        cpu.step()
    raise RuntimeError(f"scène {scene} : sans fin")


# ---- décor de la chambre ------------------------------------------------------------------------
DRAWINGS = ROOT / "upstream/Prince-of-Persia-Apple-II/04 Support/DRAZ/SS"
SPLIT, GLASS_COLS, GLASS_ROWS = 13, range(18, 22), range(121, 155)


def unpack(packed):
    """Écran hires (8 Ko) d'un fichier PAC (SNGEXPAND, UNPACK.S) : colonnes de droite à gauche, lignes
    par adresses décroissantes ; $FE, n, v : n fois l'octet v."""
    screen, i, left, value = bytearray(0x2000), 0, 0, 0
    for col in range(39, -1, -1):
        for third in (0x50, 0x28, 0):
            for block in range(7, -1, -1):
                for line in range(7, -1, -1):
                    if not left:
                        if packed[i] == 0xFE:
                            left, value, i = packed[i + 1] or 256, packed[i + 2], i + 3
                        else:
                            left, value, i = 1, packed[i], i + 1
                    screen[line * 0x400 + block * 0x80 + third + col] = value
                    left -= 1
    return [list(screen[(y & 7) * 1024 + (y >> 3 & 7) * 128 + (y >> 6) * 40:][:40]) for y in range(192)]


@functools.lru_cache
def chamber():
    """La chambre vide, 192 lignes de 40 octets. Son fichier n'est pas publié ; deux dessins
    préparatoires la donnent : ROOM2 (fenêtre, coussins ; des personnages à partir de la colonne 13)
    et HG (sans personnage, mais avec le sablier)."""
    room2, hg = (unpack((DRAWINGS / f"PAC.{n}").read_bytes()) for n in ("ROOM2", "HG"))
    return [[room2[y][c] if c < SPLIT or (c in GLASS_COLS and y in GLASS_ROWS) else hg[y][c]
             for c in range(40)] for y in range(192)]


# ---- composition ----------------------------------------------------------------------------------
AND, ORA, STA, EOR, MASK = range(5)
PEOPLE = {0: "IMG.CHTAB1", 1: "IMG.CHTAB2", 2: "IMG.CHTAB3", 3: "IMG.CHTAB4.GD", 4: "IMG.CHTAB5", 6: "IMG.CHTAB7"}
TORCHES = ((13, 0, 113), (25, 6, 113))                       # ptorchx, ptorchoff, ptorchy
FLAMES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 3, 5, 7, 1, 4, 9, 2, 8, 6)       # ptorchflame
SAND, STARS = (0x16, 0x17, 0x18), ((0x62, 0x2A), (0x65, 0x2B), (0x6D, 0x2B), (0x72, 0x2A))


@functools.lru_cache
def tables(scene):
    """Tables 0 à 6 des personnages ; « decor » : la table 6 d'origine, à la place du décor."""
    t = {k: {i.index: i for i in imgtab.load(n)} for k, n in PEOPLE.items()}
    t[5] = t["decor"] = {i.index: i for i in imgtab.load("IMG.CHTAB6.A" if scene == 0 else "IMG.CHTAB6.B")}
    return t


class Canvas:
    """Écran de l'Apple II : 192 lignes de 40 octets (7 pixels, bit 0 à gauche ; bit 7 : palette)."""

    def __init__(self, rows):
        self.rows = [line[:] for line in rows]

    def put(self, img, x, shift, y, op, top=0, bottom=192, left=0, right=40):
        """LAY : image décalée de SHIFT pixels, ligne du bas en Y ; bit 7 de OP : retournée, bord droit en X."""
        masks = room.Data().masks
        mirror, op = op & 0x80, op & 0x7F
        if mirror:
            x -= img.width
        for i in range(img.height):
            row = y - i
            if not max(top, 0) <= row < bottom:
                continue
            data = img.row(img.height - 1 - i)
            bits = [b >> k & 1 for b in data for k in range(7)]
            palette = [b & 0x80 for b in data]
            if mirror:
                bits.reverse()
                palette.reverse()
            bits = [0] * shift + bits + [0] * ((7 - shift) % 7)
            for c in range(len(bits) // 7):
                if not (left <= x + c < right and 0 <= x + c < 40):
                    continue
                v = sum(bits[c * 7 + k] << k for k in range(7))
                zone = sum((shift <= c * 7 + k < shift + img.width * 7) << k for k in range(7))
                old = self.rows[row][x + c]
                m, p = old & 0x7F, old & 0x80
                if op == AND:
                    new = m & (v | ~zone & 0x7F)
                elif op == ORA:
                    new = m | v
                elif op == EOR:
                    new = m ^ v
                elif op == MASK:
                    new = m & masks[v] | v
                else:
                    new = m & ~zone & 0x7F | v
                if v and op != AND:
                    p = palette[min(c, len(palette) - 1)]
                self.rows[row][x + c] = new | p


def compose(frames, scene):
    """Écrans (192 lignes de 40 octets) des images : flammes, étoiles et sable compris (tirage fixe)."""
    dice, base, t = random.Random(6), Canvas(chamber()), tables(scene)
    flames, stars, sand, out = [1, 6], [0] * 4, 0, []
    for f in frames:
        for e in f["bg"]:                                    # le sablier, qui reste
            base.put(t["decor"][e["IMG"]], e["X"], 0, e["Y"], e["OP"])
        stars = [max(0, s - 1) for s in stars]
        if dice.random() < 10 / 256:
            stars[dice.randrange(4)] = 5 + dice.randrange(4)
        screen = Canvas(base.rows)
        for k, (x, shift, y) in enumerate(TORCHES):
            flames[k] = (flames[k] + 1 + dice.randrange(17)) % 18
            screen.put(t["decor"][FLAMES[flames[k]]], x, shift, y, STA)
        for lit, (y, image) in zip(stars, STARS):
            if lit:
                screen.put(t["decor"][image], 2, 0, y, EOR)
        for e in f["mid"]:
            table = e["TAB"] if e["TYP"] & 0x80 else "decor"
            screen.put(t[table][e["IMG"] & 0x7F], e["X"], e["OFF"], e["Y"], e["OP"], e["CU"], e["CD"], e["CL"], e["CR"])
        if f["sand"] and f["GlassState"] < 8:                # FLOW : coupé au niveau du sable tombé
            screen.put(t["decor"][SAND[sand]], 20, 0, 149, STA, bottom=151 - f["GlassState"])
            sand = (sand + 1) % 3
        for e in f["fg"]:
            screen.put(t["decor"][e["IMG"]], e["X"], 0, e["Y"], e["OP"])
        out.append(screen.rows)
    return out


# ---- couleurs --------------------------------------------------------------------------------------
BLACK, WHITE, VIOLET, GREEN, BLUE, ORANGE = range(6)


def colours(rows):
    """Écran de 192 lignes de 280 pixels, valeurs 0 à 5 : couleurs hires de l'Apple II. Deux pixels
    voisins allumés sont blancs ; un pixel isolé prend la teinte de sa colonne et de la palette de son
    octet, et la donne au pixel éteint qui le sépare du suivant."""
    out = []
    for row in rows:
        bits = [0] + [b >> k & 1 for b in row for k in range(7)] + [0, 0]
        hue = lambda x: (VIOLET, GREEN, BLUE, ORANGE)[(row[x // 7] >> 7) * 2 + (x & 1)]
        line = []
        for x in range(280):
            if bits[x + 1]:
                line.append(WHITE if bits[x] or bits[x + 2] else hue(x))
            else:
                line.append(hue(x - 1) if bits[x] and bits[x + 2] and not (x > 1 and bits[x - 1]) else BLACK)
        out.append(line)
    return out
