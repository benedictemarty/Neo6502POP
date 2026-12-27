#!/usr/bin/env python3
"""Prépare le test de rendu d'une salle sur Neo6502 (US-030, étape 2).

Le code d'origine traduit (GRAFIX, TABLES, FRAMEADV, GAMEBG, CTRLSUBS) est chargé
à ses adresses d'origine ; src/room/roomtest.asm appelle GETSCRNS, ZEROLSTS et
sure, puis dessine les listes avec le blitter (ADR-003) et relit l'écran.

Usage : tools/roomtest_build.py [-o DOSSIER] NIVEAU SALLE

Produit dans DOSSIER :
  storage/BGDUN.BIN ou BGPAL.BIN   images du décor (normal + inversées), chargées en mémoire
                          graphique ($90) par 3,2 : aucune écriture en flash (ADR-004)
  roomdata.inc            symboles d'origine, index des images, paramètres (64tass)
  modules/*.bin           modules et niveau, pour mkneo
  expected.json           listes et écran attendus (rendu de référence Python)
"""
import argparse
import json
import re
import subprocess
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from popdata import asmbin, imgtab, level as lvlmod, memmap, neogfx, opacity, patches, room  # noqa: E402
import hal_build  # noqa: E402

MODULES = {"GRAFIX": 0x0400, "TABLES": 0x0E00, "FRAMEADV": 0x1290, "GAMEBG": 0x4C00,
           "CTRLSUBS": 0xD000}
# modules supplémentaires pour afficher le prince (startkid, addchars, fast)
KID_MODULES = {"TOPCTRL": 0x2000, "FRAMEDEF": 0x2800, "SEQTABLE": 0x3000, "CTRL": 0x3A00,
               "COLL": 0x4500, "AUTO": 0x5400, "SPECIALK": 0xD900, "SUBS": 0xE000,
               "MOVER": 0xEE00}
# MISC ($F900-$FE2B) chevauche le noyau Neo6502 ($FC00) : non chargé, sa table de sauts
# (19 entrées, GAMEEQ « dum misc ») est remplacée par des rts (US-024 : le déplacer)
MISC_ADDR = memmap.MISC
# modules non chargés mais appelés : table de sauts remplacée par des rts
STUBS = {"SOUND": (memmap.SOUND_STUB, 4), "MASTER": (memmap.MASTER_STUB, 14)}
# MISC : table de sauts réduite, avec DECSTR et les jauges (src/game/misc.asm)
MARKMETERS, MARKKIDMETER, MARKOPPMETER = (MISC_ADDR + 3 * n for n in (4, 10, 11))
FIRSTGUARD, UNHOLY, CHECKALERT, BONESRISE = (MISC_ADDR + 3 * n for n in (3, 8, 16, 12))
# routines de combat de MISC, assemblées à part dans la zone des sons (stubs en $EA00)
COMBAT_ADDR, COMBAT_END = memmap.COMBAT, memmap.MOVER
COMBAT_ENTRIES = ["VANISHCHAR", "FIRSTGUARD", "STABCHAR", "UNHOLY", "CHECKALERT", "POTIONEFFECT"]
# tranches du MISC traduit : (première ligne, début de la ligne qui suit la tranche)
COMBAT_SLICES = [("VANISHCHAR", "V_rts_1499 rts"), ("FIRSTGUARD", " ;  Mark strength meters"),
                 ("V_rts_1665 rts", " ;  Mouse rescues you"),     # fioles
                 ("STABCHAR", " ;   R E F L E C T I O N"), ("gfightthres", "DISPVERSION")]
# Code propre à un niveau : une fenêtre chargée au changement de niveau (rangé avec lui dans POP.BNK ; n :
# numéro du niveau, 0 : aucun code). Elle commence par ces sauts ; « rts » pour les routines
# qu'elle ne contient pas, car MISC les appelle à chaque niveau.
OVL_ENTRIES = ["BONESRISE", "REFLECTION", "MOUSERESCUE"]
OVERLAYS = {0: [], 3: [("skelscrn", "        .endif")],     # réveil du squelette
            4: [("REFLECTION", "skelscrn")],               # miroir et naissance de l'ombre
            8: [("MOUSERESCUE", " ;  Stab character")]}    # la souris qui vient à la rescousse
RESTART_VEC = 0x6003                      # « jmp restart » du banc de test
MISC_SYMBOLS = ["CharID", "KidStrength", "OppStrength", "ChgKidStr", "ChgOppStr",
                "height", "markred", "markwipe"]
JOURNAL, JOURNAL_KID = 0x2000, memmap.JOURNAL    # TOPCTRL occupe $2000 en mode KID
PACKED, PACKED_KID = 0x9000, 0x2000       # écran relu, écrit après la dernière trame
INPUTS_ADDR = memmap.INPUTS
PEEL_IMG, PEEL_IMG_END = memmap.PEEL_IMG, memmap.zone("images").end  # images de combat, après le tampon des fonds
KID_TABLES = ["IMG.CHTAB1", "IMG.CHTAB2"]     # tables perso 0 et 1 (chtable1, chtable2)
# 3e table (CHTAB3) : la mémoire graphique est pleine, elle est chargée en RAM
KID_RAM_TABLE, KID_RAM_ADDR = "IMG.CHTAB3", memmap.CHTAB3
# combat (US-044) : chtable4 (garde) et chtable5 (prince l'épée à la main), réparties entre
# la fin de la mémoire graphique et la RAM libre. Emplacement HAL -> (table, images de jeu
# de FRAMEDEF qui l'utilisent : jeu de postures, première image, liste)
FIGHT_TABLES = {7: ("IMG.CHTAB4.GD", None), 8: ("IMG.CHTAB5", range(150, 211))}
# jeux de personnages (US-051) : l'adversaire (emplacement 7) change selon le niveau, ses images
# sont rechargées depuis la clé. Table « chset » de MISC.S ; le 3 est le gros garde (niveau 6, rang 2
# ici) .
CHSETS = ("IMG.CHTAB4.GD", "IMG.CHTAB4.SKEL", "IMG.CHTAB4.FAT", "IMG.CHTAB4.SHAD",
          "IMG.CHTAB4.VIZ")
# jeux d'images chargés ensemble (US-054) : (décor, images de l'adversaire). Au niveau 4, « chset »
# vaut 2 : aucun fichier à son nom, les images du garde (jeu 0) sont reprises.
SETS = (("DUN", 0), ("DUN", 1), ("PAL", 0), ("PAL", 2), ("DUN", 3), ("DUN", 4), ("PAL", 4))
LEVEL_SET = {1: 0, 2: 0, 3: 1, 4: 2, 5: 2, 6: 3, 7: 0, 8: 0, 9: 0, 10: 2, 11: 2, 12: 4, 13: 5, 14: 6}
# parties d'un jeu : mémoire graphique, après CHTAB3, bloc $C500, bloc bas, après SPECIALK,
# après les routines de combat, index de la HAL
CHSET_PARTS = "GABCDEI"
BANK_FILE = "POP.BNK"          # banques sur la clé : niveaux et jeux d'images (US-069)
BNK_SETS = 15                  # groupe du premier jeu d'images (avant lui : les niveaux)
BNK_GROUPS = BNK_SETS + len(SETS)
TEXTLINE = memmap.TEXTLINE
REC_FILE = "RECORDS.BIN"      # essais : 6 octets par trame             # mode KID : 6 octets par trame (posn, y, x, salle, erreurs, non gérées)
KID_SYMBOLS = ["rnd", "addsfx", "soundtable", "KidPosn", "ShadPosn", "KidX", "redrawflg", "CharLife", "invert", "timebomb", "yellowflag", "misctimers", "wtlessflash", "weightless", "initCDbuf", "PreRecPtr", "PlayCount", "cutorder",
               "ShadFace", "nummob", "createshad", "mergetimer", "backtolife",
               "ChgKidStr", "origstrength", "gotsword", "zerored", "zeropeels",
               "startkid", "fast", "LoadKid", "SaveKid", "animchar", "gravity",
               "addfall", "setupchar", "rereadblocks", "getedges", "checkfloor",
               "CharPosn", "KidY", "CharY", "CharX", "CharScrn", "cutscrn", "cutplan", "CUTTIMER",
               "numtrans", "exitopen", "lightning", "EnemyAlert", "stunned", "heroic", "OppStrength",
               "msgtimer", "message", "vibes", "joyon", "ManCtrl", "kbdX", "kbdY", "BTN0", "BTN1",
               "clrSEL", "ctrlplayer", "animmobs", "animtrans", "checkbarr", "collisions", "checkgate",
               "checkpress", "checkspikes", "checkimpale", "checkslice", "shakeloose", "cutcheck",
               "PrepCut", "chgmeters", "KidLife", "KidStrength", "ChgOppStr",
               "LoadKidwOp", "LoadShadwOp", "SaveShad", "ShadCtrl", "checkslice2", "enemycoll",
               "checkstrike", "checkstab", "cutguard", "initialguards", "ShadID",
               "NextLevel", "entrance", "milestone", "SongCue", "MinLeft", "SecLeft", "KEEPTIME", "SHOWTIME", "playback", "zerosound", "soundon", "getminleft", "FrameCount", "NextTimeMsg", "timerequest", "PAGE", "MaxKidStr", "lightcolor"]
OFF_KIDSTART = lvlmod.OFF_INFO + 0x40    # INFO : salle, case et sens de départ du prince
LEVEL_ADDR = memmap.LEVEL
PLAYABLE_LEVELS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14)
EXIT_OPEN = 43 * 4                        # MOVER « emaxval » : sortie grande ouverte
HARNESS = memmap.HARNESS
EXTRA_ADDR = memmap.HIGH
SCREEN_X0, SCREEN_Y0 = hal_build.SCREEN_X0, hal_build.SCREEN_Y0   # zone de jeu centrée
# entrée retournée synthétique ajoutée à la liste mid (test du miroir à la volée) :
# image 26 de BGTAB1 (pilier, asymétrique), STA + miroir, XCO 30, OFFSET 3, YCO 150
MIRROR_TEST = {"x": 30, "offset": 3, "y": 150, "image": 26, "op": 0x82}
# symboles d'origine utilisés par le banc de test
SYMBOLS = ["VisScrn", "SCRNUM", "level", "BGset1", "KidScrn", "bgX", "fgX",
           "midX", "midOFF", "midY", "midIMG", "midOP", "midTYP", "midTAB",
           "midCU", "midCD", "midCL", "midCR", "drawall"]
ROUTINES = {"GETSCRNS": "CTRLSUBS", "ZEROLSTS": "GRAFIX", "SURE": "FRAMEADV"}


def write_bank(path, groups):
    """Écrit POP.BNK (US-069) : une table de BNK_GROUPS décalages sur 4 octets, puis les
    groupes. Un groupe est une suite d'enregistrements (adresse, longueur sur 2 octets, puis
    données ; adresse $FFFF : mémoire graphique ; longueur 0 : rien à lire), close par une
    adresse nulle. Un groupe absent vise la fin du fichier : sa lecture signale une erreur.

    GROUPS : {numéro: [(adresse, données)]} ; 1 à 14 : niveaux, BNK_SETS + n : jeu d'images n."""
    offsets, body = {}, bytearray()
    for number in sorted(groups):
        offsets[number] = 4 * BNK_GROUPS + len(body)
        for addr, data in groups[number]:
            body += struct.pack("<HH", addr, len(data)) + data
        body += struct.pack("<HH", 0, 0)
    absent = 4 * BNK_GROUPS + len(body)
    table = struct.pack(f"<{BNK_GROUPS}I", *(offsets.get(n, absent) for n in range(BNK_GROUPS)))
    Path(path).write_bytes(table + body)


def read_bank(path):
    """{numéro de groupe: [(adresse, données)]} d'un fichier POP.BNK."""
    data, result = Path(path).read_bytes(), {}
    for number, offset in enumerate(struct.unpack_from(f"<{BNK_GROUPS}I", data)):
        if offset >= len(data):
            continue
        records = result[number] = []
        while True:
            addr, size = struct.unpack_from("<HH", data, offset)
            offset += 4
            if not addr:
                break
            if offset + size > len(data):
                raise ValueError(f"{path} : groupe {number} tronqué")
            records.append((addr, data[offset:offset + size]))
            offset += size
    return result


def read_set(path, n):
    """{partie: (adresse, données)} du jeu d'images N de POP.BNK ; adresse 0 : partie vide."""
    records = read_bank(path)[BNK_SETS + n]
    return {letter: (addr if data else 0, data)
            for letter, (addr, data) in zip(CHSET_PARTS, records, strict=True)}


def read_level(path, n):
    """(niveau, code propre au niveau) du niveau N de POP.BNK."""
    (_, level_data), (_, code) = read_bank(path)[n]
    return level_data, code


def gfx_file(level_no):
    """Fichier des images du décor sur la clé : BGDUN.BIN (donjon) ou BGPAL.BIN (palais)."""
    return "BGPAL.BIN" if room.Data().bgset1[level_no] == 1 else "BGDUN.BIN"


def initialised_level(level_no, start=None, potion=None, exit_open=False, pieces=None):
    """Niveau avec BLUESPEC après SETINITIALS (même règle que popdata.room).

    start (tests) : (salle, case 0-29, sens 'l' ou 'r') remplace le départ du prince ;
    potion (tests) : type donné à toutes les fioles du niveau ;
    exit_open (tests) : sortie ouverte sans passer par la dalle ;
    pieces (tests) : {(salle, case): nom de pièce} remplace des cases du niveau."""
    data = room.Data()
    lvl = lvlmod.load(level_no)
    r = room.Room(data, lvl, level_no, 1)
    raw = bytearray(lvl.raw)
    raw[lvlmod.OFF_BLUESPEC:lvlmod.OFF_BLUESPEC + 720] = r.spec
    if potion is not None:
        flask = lvlmod.PIECES.index("flask")
        for i in range(720):
            if raw[lvlmod.OFF_BLUETYPE + i] & lvlmod.IDMASK == flask:
                raw[lvlmod.OFF_BLUESPEC + i] = potion << 5
    if exit_open:
        door = lvlmod.PIECES.index("exit")
        for i in range(720):
            if raw[lvlmod.OFF_BLUETYPE + i] & lvlmod.IDMASK == door:
                raw[lvlmod.OFF_BLUESPEC + i] = EXIT_OPEN
    for (scrn, block), name in (pieces or {}).items():
        i = (scrn - 1) * 30 + block
        raw[lvlmod.OFF_BLUETYPE + i] = lvlmod.PIECES.index(name)
        raw[lvlmod.OFF_BLUESPEC + i] = 0
    if start:
        scrn, block, face = start
        raw[OFF_KIDSTART:OFF_KIDSTART + 3] = scrn, block, {"l": 0x00, "r": 0xFF}[face]
    return bytes(raw)


def meter_entries(strength, maximum, page=1):
    """Jauge de vie du prince (GAMEBG.S, DRAWKIDMETER) -> entrées « msg » attendues.

    Images de BGTAB2 : triangles pleins groupés par 1 à 3, le dernier toujours seul, puis
    triangles vides jusqu'à MAXIMUM. Avec un seul point de vie, le triangle n'est dessiné
    qu'une page sur deux (PAGE non nul) : il clignote."""
    xs, offs = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12), (0, 1, 2, 3, 4, 5, 6, 0, 1, 2, 3, 4)
    entries, drawn = [], 0

    def add(image, unit, op=room.STA):
        entries.append(room.Entry(image, xs[unit], 191, op, offs[unit]))

    while strength - drawn >= 2:
        n = min(strength - drawn - 1, 3)
        add((0x89, 0x8A, 0x8B)[n - 1], drawn)
        drawn += n
    if strength > drawn:                      # dernier point de vie
        if strength >= 2 or page:
            add(0x88, drawn)
        drawn = strength
    for unit in range(drawn, maximum):
        add(0x8C, unit, room.AND)
    return entries


def opp_meter_entries(strength, page=1):
    """Jauge de l'adversaire (GAMEBG.S, DRAWOPPMETER) : mêmes groupes, en miroir depuis la
    droite, sans triangles vides."""
    xs, offs = (39, 38, 37, 36, 35, 34, 32, 31, 30, 29, 28, 27), (5, 4, 3, 2, 1, 0, 6, 5, 4, 3, 2, 1)
    entries, drawn = [], 0
    while strength - drawn >= 2:
        n = min(strength - drawn - 1, 3)
        entries.append(room.Entry((0x89, 0x8A, 0x8B)[n - 1], xs[drawn], 191, room.STA | 0x80,
                                  offs[drawn]))
        drawn += n
    if strength > drawn:
        blank = strength < 2 and not page
        entries.append(room.Entry(0x8C if blank else 0x88, xs[drawn], 191,
                                  (room.AND if blank else room.STA) | 0x80, offs[drawn]))
    return entries


def expected_screen(lists, tables, char_tables=None, scr=None, msg=()):
    """Écran 280x192 (0/1) attendu avec la sémantique Neo6502 de l'ADR-003 et de la HAL.

    Entrées mid : attributs facultatifs typ, tab, window=(cu, cd, cl, cr) ; type 0 = fastlay
    (ni décalage ni découpe) ; bit 7 de typ = table perso (char_tables[tab]).
    Découpe horizontale : pixels hors [cl*7, cr*7) effacés avant les blits (HAL hcrop)."""
    scr = scr if scr is not None else [[0] * 280 for _ in range(192)]

    def blit(bitmap, x, top, value):
        for r, row in enumerate(bitmap):
            y = top + r
            if not 0 <= y < 192:
                continue
            for p, bit in enumerate(row):
                sx = x + p
                if bit and 0 <= sx < 280:
                    scr[y][sx] = value

    for group, entries in (("back", lists.back), ("mid", lists.mid), ("fore", lists.fore),
                           ("msg", msg)):
        for e in entries:
            typ = getattr(e, "typ", 1 if group == "mid" else 0)
            if typ & 0x80:
                img = char_tables[e.tab][(e.image & 0x7F) - 1]
            else:
                img = tables[e.image >> 7][(e.image & 0x7F) - 1]
            mirrored = bool(e.op & 0x80)
            rows = neogfx.pixel_rows(img, mirrored=mirrored)
            top = e.y - img.height + 1
            xb = e.x - img.width if mirrored else e.x          # MLAY : XCO <- XCO - WIDTH
            fast = group != "msg" and (group != "mid" or (typ & 0x7F) == 0)
            x = xb * 7 + (0 if fast else e.offset)
            cu, cd, cl, cr = (0, 192, 0, 40) if fast else getattr(e, "window", (0, 192, 0, 40))
            rows = [[b if cl * 7 <= x + i < cr * 7 else 0 for i, b in enumerate(r)] for r in rows]
            rows = [r if cu <= top + k <= cd - 1 else [0] * len(r) for k, r in enumerate(rows)]
            op = e.op & 0x7F
            if op == room.ORA:
                blit(rows, x, top, 1)
            elif op == room.STA and fast is False and (cl > 0 or cr < 40):
                raise ValueError("STA découpé : non géré par la HAL")
            elif op == room.STA:
                blit([[1] * len(r) if cu <= top + k <= cd - 1 else [0] * len(r)
                      for k, r in enumerate(rows)], x, top, 0)
                blit(rows, x, top, 1)
                if group == "msg":    # jauges : pleines, comme à l'écran couleur d'origine
                    blit(rows, x + 1, top, 1)
            elif op == room.AND:
                blit(opacity.variant_bitmap(rows, "inverted"), x, top, 0)
            elif op == 3:             # ombre : image en noir, puis son contour
                blit(rows, x, top, 0)
                blit([[a ^ b for a, b in zip((r + [0])[:(len(r) + 7) // 8 * 8],
                                             [0] + r)] for r in rows], x, top, 1)
            elif op == room.MASK:
                for dx in (-1, 1, 0):
                    blit(rows, x + dx, top, 0)
                if group == "mid":        # LayMask : masque puis image ; FASTMASK (fore) : masque seul
                    blit(rows, x, top, 1)
    return scr


def decor_screen(level_no, scrn, mem):
    """Décor de référence (0/1) avec l'état des torches et des fioles lu en mémoire (leur
    image de départ est tirée au hasard), et celui de l'épée (reflet). Une case vidée (épée ou
    fiole ramassée) devient du sol."""
    data = room.Data()
    raw = bytearray(lvlmod.load(level_no).raw)
    animated = {lvlmod.PIECES.index(n) for n in ("torch", "flask", "exit", "slicer", "gate")}
    sword, flask, bones = (lvlmod.PIECES.index(n) for n in ("sword", "flask", "bones"))
    mirror = lvlmod.PIECES.index("mirror")    # posé en cours de partie (MIRAPPEAR)
    for i in range(720):
        piece = raw[lvlmod.OFF_BLUETYPE + i] & lvlmod.IDMASK
        if piece in animated or piece == sword:
            raw[lvlmod.OFF_BLUESPEC + i] = mem[LEVEL_ADDR + lvlmod.OFF_BLUESPEC + i]
        if mem[LEVEL_ADDR + lvlmod.OFF_BLUETYPE + i] & lvlmod.IDMASK == mirror:
            raw[lvlmod.OFF_BLUETYPE + i] = mem[LEVEL_ADDR + lvlmod.OFF_BLUETYPE + i]
        if piece in (sword, flask, bones):    # ramassé ou relevé, la case devient du sol
            raw[lvlmod.OFF_BLUETYPE + i] = mem[LEVEL_ADDR + lvlmod.OFF_BLUETYPE + i]
    # compte à rebours des dalles : une dalle enfoncée en cours de partie se dessine à plat
    links = slice(lvlmod.OFF_LINKMAP, lvlmod.OFF_LINKMAP + 256)
    raw[links] = mem[LEVEL_ADDR + links.start:LEVEL_ADDR + links.stop]
    lists = room.Room(data, lvlmod.parse(bytes(raw)), level_no, scrn).build()
    kind = "PAL" if data.bgset1[level_no] == 1 else "DUN"
    tables = [imgtab.load(f"IMG.BGTAB{n}.{kind}") for n in (1, 2)]
    return expected_screen(lists, tables)


def fight_images(framedef, chset=0):
    """Images à charger pour le combat : {(emplacement, numéro): image}. CHTAB5 est réduite
    aux images des postures 150 à 179 (combat) ; le reste (potions) n'est pas encore utile."""
    picked = {}
    for slot, (name, frames) in FIGHT_TABLES.items():
        if frames is None:
            name = CHSETS[chset]
        table = imgtab.load(name)
        if frames is None:
            numbers = range(1, len(table) + 1)
        else:
            base = framedef.symbols.get("Fdef", framedef.start) - framedef.start
            numbers = set()
            for frame in frames:
                image, sword = framedef.data[base + 5 * (frame - 1):base + 5 * (frame - 1) + 2]
                if image & 0x7F and ((image & 0x80) + ((sword & 0xC0) >> 1)) >> 5 == slot - 4:
                    numbers.add(image & 0x7F)
        bank = neogfx.build({name: table}, bank_size=neogfx.GFX_SIZE, max_banks=1,
                            mirrors=False, eor=False)
        for p in bank.placements:
            number = p.image.key[1]
            if number in numbers and p.image.height:
                size = p.image.stride * p.image.height
                picked[slot, number] = (p, bytes(bank.banks[0][p.offset:p.offset + size]))
    return picked


def place_images(picked, regions, low_top=KID_RAM_ADDR):
    """Répartit les images (les plus grandes d'abord) dans REGIONS {nom: (début, fin, page)},
    le reste en RAM sous LOW_TOP (partie « C », au-dessus de la HAL).
    Renvoie (placements, {nom: octets}, adresse de la partie C)."""
    parts = {name: bytearray() for name in regions}
    placed, low = {}, []
    for key, (p, data) in sorted(picked.items(), key=lambda kv: (-len(kv[1][1]), kv[0])):
        for name, (start, end, page) in regions.items():
            if start + len(parts[name]) + len(data) <= end:
                placed[key] = SimpleNamespace(image=p.image, page=page,
                                              offset=start + len(parts[name]))
                parts[name] += data
                break
        else:
            low.append((key, p, data))
    low_addr = low_top - sum(len(d) for _, _, d in low)
    blob = bytearray()
    for key, p, data in low:
        placed[key] = SimpleNamespace(image=p.image, page=0, offset=low_addr + len(blob))
        blob += data
    parts = {name: bytes(v) for name, v in parts.items()}
    parts["C"] = bytes(blob)
    return placed, parts, low_addr


def combat_source(text, ranges=COMBAT_SLICES, org=COMBAT_ADDR, jumps=()):
    """Routines de combat découpées dans le MISC traduit (code d'origine, sans retouche),
    précédées de ses équates et assemblées en COMBAT_ADDR."""
    lines = text.splitlines()
    origin = lines.index("        * = org")           # table de sauts, puis les équates
    table_end = next(i for i, l in enumerate(lines) if l.strip() == "jmp DISPVERSION")
    start = next(i for i, l in enumerate(lines) if l.startswith("VANISHCHAR"))
    preamble = lines[:origin] + lines[table_end + 1:start]
    slices = []
    for first, stop in ranges:
        # la dernière occurrence : la première est celle de la version de démonstration
        a = max(i for i, l in enumerate(lines) if l == first or l.startswith(first + " "))
        b = next(i for i in range(a, len(lines)) if lines[i].startswith(stop))
        if stop.startswith("V_rts"):                  # le « rts » final fait partie de la tranche
            b += 1
        slices.append(lines[a:b])
    # les « ]rts » de Merlin visent le rts précédent, parfois dans une routine non reprise :
    # une tranche qui ne contient pas le sien reçoit un rts à elle, placé juste avant (un
    # branchement porte à 127 octets)
    body = []
    for n, part in enumerate(slices):
        text = "\n".join(part)
        defined = set(re.findall(r"^(V_rts_\d+)\b", text, re.M))
        for label in sorted(set(re.findall(r"\bV_rts_\d+\b", text)) - defined):
            body.append(f"{label}_{n} rts")
            text = re.sub(rf"\b{label}\b", f"{label}_{n}", text)
        body += text.split("\n")
    head = [f"        * = ${org:04x}"]
    for name in jumps:                # saut vers la routine, ou « rts » si elle est absente
        present = any(re.match(rf"{name}\b", l) for l in body)
        head += [f"        jmp {name}"] if present else ["        rts", "        nop", "        nop"]
    return "\n".join(preamble + head + body) + "\n"


def assemble_slices(out, name, ranges, org, jumps=()):
    """Assemble des tranches du MISC traduit ; renvoie (binaire, {symbole: adresse})."""
    asmbin.load("MISC")                               # produit build/asm/MISC.asm
    src, binary, labels = out / f"{name}.asm", out / f"{name}.bin", out / f"{name}.sym"
    src.write_text(combat_source((asmbin.CACHE / "MISC.asm").read_text(encoding="utf-8"),
                                 ranges, org, jumps), encoding="utf-8")
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-C", "-o", str(binary),
                        "-l", str(labels), str(src)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"assemblage de {name} :\n{r.stderr}")
    found = dict(re.findall(r"^(\S+)\s*=\s*\$([0-9a-fA-F]+)", labels.read_text(), re.M))
    return binary, {n: int(v, 16) for n, v in found.items()}


def build_combat(out):
    """Assemble les routines de combat puis les codes propres aux niveaux, à leur suite ;
    renvoie (binaire, {nom: adresse}, {niveau: binaire}, début et fin de la fenêtre)."""
    binary, found = assemble_slices(out, "combat", COMBAT_SLICES, COMBAT_ADDR)
    entries = {n: found[n] for n in COMBAT_ENTRIES}
    window = COMBAT_ADDR + binary.stat().st_size
    overlays = {n: assemble_slices(out, f"ovl{n}", ranges, window, OVL_ENTRIES)[0]
                for n, ranges in OVERLAYS.items()}
    end = window + max(p.stat().st_size for p in overlays.values())
    if end > COMBAT_END:
        raise ValueError("les routines de combat débordent sur MOVER")
    entries.update({n: window + 3 * i for i, n in enumerate(OVL_ENTRIES)})
    return binary, entries, overlays, (window, end)


def build_misc(out, symbols, combat):
    """Assemble src/game/misc.asm (MISC réduit) ; renvoie le chemin du binaire."""
    (out / "miscdata.inc").write_text(
        "".join(f"POP_{n} = ${symbols[n]:04x}\n" for n in MISC_SYMBOLS)
        + "".join(f"CMB_{n} = ${a:04x}\n" for n, a in combat.items()))
    src, binary = out / "misc.asm", out / "misc.bin"
    src.write_text((ROOT / "src/game/misc.asm").read_text(encoding="utf-8"), encoding="utf-8")
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(binary), str(src)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"assemblage de MISC :\n{r.stderr}")
    return binary


def build(out, level_no, scrn, kid=False, frames=1, inputs=(), play=False, redraw=False,
          strength=3, start=None, sword=False, hurt=0, potion=None, exit_open=False,
          last_level=None, boot_set=None, milestone=False, pieces=None, foe=0, clock=None):
    """last_level, boot_set (tests) : dernier niveau atteignable, et jeu de personnages présent
    au lancement à la place de celui du niveau (il est alors rechargé depuis la clé)."""
    kid = kid or play
    if kid and not play and frames > 129:     # limite historique des essais
        raise ValueError("128 trames animées au plus")
    out.mkdir(parents=True, exist_ok=True)
    modules = dict(MODULES, **(KID_MODULES if kid else {}))
    mods = {name: asmbin.load(name) for name in modules}
    for name, org in modules.items():
        assert mods[name].start == org, name

    data = room.Data()
    kind = "PAL" if data.bgset1[level_no] == 1 else "DUN"
    names = [f"IMG.BGTAB1.{kind}", f"IMG.BGTAB2.{kind}"]
    tables = [imgtab.load(n) for n in names]
    storage = out / "storage"
    storage.mkdir(exist_ok=True)
    gfx_name = "KIDGFX.BIN" if kid else gfx_file(level_no)
    sym = {}
    for m in mods.values():
        sym.update(m.symbols)

    def bg_bank(bg_names, extra=()):
        """Fichier de la mémoire graphique (décor et tables EXTRA) : (octets, placements)."""
        wanted = {n: imgtab.load(n) for n in list(bg_names) + list(extra)}
        bs = neogfx.build(wanted, bank_size=neogfx.GFX_SIZE, max_banks=1,
                          mirrors=False, eor=False)      # ADR-004 : à la volée
        return bytes(bs.banks[0]), {p.image.key: p for p in bs.placements}

    if not kid:
        gfx_data, where = bg_bank(names)
        (storage / gfx_name).write_bytes(gfx_data)
        hal_bin, hal_sym = hal_build.build(out / "hal", sym, where,
                                           hal_build.bg_slots(names), gfx_name)
    else:
        rs = neogfx.build({KID_RAM_TABLE: imgtab.load(KID_RAM_TABLE)}, bank_size=neogfx.GFX_SIZE,
                          max_banks=1, mirrors=False, eor=False)
        ram_table = bytes(rs.banks[0]).rstrip(b"\0") + bytes(8)
        table_end = KID_RAM_ADDR + len(ram_table)
        if table_end > memmap.IMLISTS:
            raise ValueError("la table en RAM recouvre les listes d'images")
        combat_bin, combat_sym, overlays, window = build_combat(out)
        gaps = {"D": (mods["SPECIALK"].start + len(mods["SPECIALK"].data), TEXTLINE),
                "E": (window[1], COMBAT_END)}
        boot_set = LEVEL_SET.get(level_no, 0) if boot_set is None else boot_set

        def image_set(n, directory):
            """Construit le jeu N : images, index et HAL."""
            bg, chset = SETS[n]
            bg_names = [f"IMG.BGTAB1.{bg}", f"IMG.BGTAB2.{bg}"]
            gfx, where = bg_bank(bg_names, KID_TABLES)
            where.update({p.image.key: p for p in rs.placements})
            regions = {"G": (len(gfx), neogfx.GFX_SIZE, 0x90), "A": (table_end, memmap.IMLISTS, 0),
                       "B": (PEEL_IMG, PEEL_IMG_END, 0)}
            regions.update({name: (start, end, 0) for name, (start, end) in gaps.items()})
            placed, parts, low_addr = place_images(
                fight_images(mods["FRAMEDEF"], chset), regions)
            addr = {name: start for name, (start, _, _) in regions.items()}
            addr["G"], addr["C"] = 0xFFFF, low_addr
            # la mémoire graphique ne se charge que depuis son début : fichier complet
            parts["G"] = gfx + parts["G"]
            slots = hal_build.bg_slots(bg_names)
            slots.update({4 + i: (t, "normal") for i, t in enumerate(KID_TABLES + [KID_RAM_TABLE])})
            for (slot, number), p in placed.items():
                name = CHSETS[chset] if FIGHT_TABLES[slot][1] is None else FIGHT_TABLES[slot][0]
                where[name, number, False, "normal"] = p
                slots[slot] = (name, "normal")
            hal_bin, hal_sym = hal_build.build(directory, sym, where, slots, gfx_name,
                                               {4 + len(KID_TABLES): KID_RAM_ADDR}, limit=low_addr)
            addr["I"] = hal_sym["slot_count"]     # répertoire et index : jusqu'à la fin
            parts["I"] = hal_bin.read_bytes()[addr["I"] - hal_build.HAL_ADDR:]
            return SimpleNamespace(parts=parts, addr=addr, hal=(hal_bin, hal_sym), bg=bg)

        sets = [image_set(n, out / f"hal_set{n}") for n in range(len(SETS))]
        boot = image_set(boot_set, out / "hal")       # la HAL chargée au lancement
        hal_bin, hal_sym = boot.hal
        (storage / gfx_name).write_bytes(boot.parts["G"])
        (out / "ramtable.bin").write_bytes(
            ram_table.ljust(boot.addr["A"] - KID_RAM_ADDR, b"\0") + boot.parts["A"])
        (out / "ramlow.bin").write_bytes(boot.parts["C"])
        (out / "rampeel.bin").write_bytes(boot.parts["B"])
        for letter in "DE":
            (out / f"gap{letter}.bin").write_bytes(boot.parts[letter])
    last = last_level or (max(PLAYABLE_LEVELS) if level_no in PLAYABLE_LEVELS else level_no)
    lines = ["; Généré par tools/roomtest_build.py — ne pas modifier.",
             f"LEVELNO = {level_no}", f"SCRN = {scrn}", f"BGSET = {data.bgset1[level_no]}",
             f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}",
             f"HAL_INIT = ${hal_build.HAL_ADDR:04x}", f"HARNESS = ${HARNESS:04x}",
             f"HIGH = ${EXTRA_ADDR:04x}", f"KERNEL = ${memmap.KERNEL:04x}",
             f"LINEBUF = ${memmap.LINEBUF:04x}",
             f"TESTCODE = ${memmap.TESTCODE:04x}", f"TESTEND = ${memmap.TESTEND:04x}",
             f"HAL_ERRORS = ${hal_sym['hal_errors']:04x}", f"HAL_UNSUP = ${hal_sym['hal_unsup']:04x}",
             f"HAL_PAUSE = ${hal_sym['hal_pause']:04x}", f"HAL_INPUT = ${hal_sym['hal_input']:04x}",
             f"HAL_TITLE = ${hal_sym['hal_title']:04x}", f"HAL_SCENE = ${hal_sym['hal_scene']:04x}", f"HAL_RESUME = ${hal_sym['hal_resume']:04x}", f"HAL_PEELN = ${hal_sym['peel_n']:04x}", f"HAL_TMIN = ${hal_sym['hal_tmin']:04x}",
             f"HAL_TSEC = ${hal_sym['hal_tsec']:04x}", f"HAL_TUP = ${hal_sym['hal_tup']:04x}", f"LEVEL_ADDR = ${LEVEL_ADDR:04x}",
             f"LASTLEVEL = {last}", "PROMPT_X = 88", "PROMPT_Y = 206",
             f"MIR_X = {MIRROR_TEST['x']}", f"MIR_OFF = {MIRROR_TEST['offset']}",
             f"MIR_Y = {MIRROR_TEST['y']}", f"MIR_IMG = {MIRROR_TEST['image']}",
             f"MIR_OP = ${MIRROR_TEST['op']:02x}", f"KID = {1 if kid else 0}", f"FRAMES = {frames}",
             f"PLAY = {1 if play else 0}", f"ENTRANCE = {int(start is None)}", f"KIDMILE = {int(milestone)}", f"KIDEXIT = {int(exit_open)}", f"KIDSTR = {strength}", f"KIDSWORD = {int(sword)}", f"KIDHURT = {hurt}", f"KIDFOE = {foe}", f"KIDCLOCK = {clock or 0}", f"KIDTIME = {int(bool(play) or clock is not None)}", f"REDRAW = {1 if redraw else 0}", f"JOURNAL = ${JOURNAL_KID if kid else JOURNAL:04x}",
             f"PACKED = ${PACKED_KID if kid else PACKED:04x}",
             f"POP_addchars = ${mods['TOPCTRL'].symbols['addchars']:04x}" if kid else "POP_addchars = 0"]
    if kid:
        lines += [f"POP_{k} = ${sym[k]:04x}" for k in KID_SYMBOLS]
        lines += [f"POP_markmeters = ${MARKMETERS:04x}", f"POP_markkidmeter = ${MARKKIDMETER:04x}",
                  f"POP_markoppmeter = ${MARKOPPMETER:04x}", f"POP_firstguard = ${FIRSTGUARD:04x}",
                  f"POP_unholy = ${UNHOLY:04x}", f"POP_checkalert = ${CHECKALERT:04x}",
                  f"POP_bonesrise = ${BONESRISE:04x}"]
    for s_ in SYMBOLS:
        lines.append(f"POP_{s_} = ${sym[s_]:04x}")
    for r, mod in ROUTINES.items():
        lines.append(f"POP_{r} = ${mods[mod].symbols[r]:04x}")
    if kid:
        lines.append(f"BOOTSET = {boot_set}")
        lines += [f"OVL_ADDR = ${window[0]:04x}", f"BNK_SETS = {BNK_SETS}"]
        levels = range(1, last + 1)
        table = ["level_sets"] + ["        .byte " + ", ".join(
            str(LEVEL_SET.get(n, boot_set)) for n in levels)]
        table += ["level_bgset"] + ["        .byte " + ", ".join(
            str(data.bgset1[n]) for n in levels)]
        (out / "chsets.inc").write_text("\n".join(table) + "\n")
    (out / "roomdata.inc").write_text("\n".join(lines) + "\n")
    # une commande par trame animée (complétées par « rien »)
    held = (list(inputs) + [0] * frames)[:max(frames - 1, 1)]
    (out / "inputs.inc").write_text(f"inputs = ${INPUTS_ADDR:04x}\n")
    (out / "inputs.bin").write_bytes(bytes(held))
    if len(held) > memmap.zone("commandes").end - INPUTS_ADDR:
        raise ValueError("commandes : trop longues pour leur zone")

    mdir = out / "modules"
    mdir.mkdir(exist_ok=True)
    blocks = []
    for name, org in modules.items():
        path = mdir / f"{name}.bin"
        blob = mods[name].data
        if name == "GRAFIX":                  # « drawall » -> HAL
            blob = patches.patch_grafix_drawall(mods[name], hal_sym["hal_drawall"])
            blob = patches.patch_grafix_hires(mods[name], blob, hal_sym["hal_dimchar"],
                                              hal_sym["hal_nohires"])
        elif name == "TOPCTRL":               # « RESTART » -> banc de test
            blob = patches.patch_topctrl_restart(mods[name], RESTART_VEC)
        path.write_bytes(blob)
        blocks.append((org, path))
    blocks.append((hal_build.HAL_ADDR, hal_bin))
    if kid:
        for name, (addr, entries) in STUBS.items():
            stub = mdir / f"{name}_STUB.bin"
            stub.write_bytes(bytes([0x60, 0xEA, 0xEA]) * entries)
            if name == "SOUND":               # PLAYBACK : la HAL joue les sons
                stub.write_bytes(bytes([0x4C, hal_sym["hal_playback"] & 255,
                                        hal_sym["hal_playback"] >> 8]) + stub.read_bytes()[3:])
            blocks.append((addr, stub))
        blocks.append((COMBAT_ADDR, combat_bin))
        blocks.append((window[0], overlays[level_no if level_no in OVERLAYS else 0]))
        misc_bin = build_misc(out, sym, combat_sym)
        if MISC_ADDR + misc_bin.stat().st_size > EXTRA_ADDR:
            raise ValueError("MISC réduit : recouvre le bloc haut")
        blocks.append((MISC_ADDR, misc_bin))
        blocks.append((KID_RAM_ADDR, out / "ramtable.bin"))
        blocks.append((boot.addr["C"], out / "ramlow.bin"))
        blocks.append((PEEL_IMG, out / "rampeel.bin"))
        blocks += [(gaps[n][0], out / f"gap{n}.bin") for n in "DE" if boot.parts[n]]
    lpath = mdir / f"LEVEL{level_no}.bin"
    lpath.write_bytes(initialised_level(level_no, start, potion, exit_open, pieces))
    blocks.append((LEVEL_ADDR, lpath))
    if not play:
        blocks.append((INPUTS_ADDR, out / "inputs.bin"))
    if kid:                                   # banques : relues à chaque début de niveau
        levels = {level_no: lpath.read_bytes()}
        if level_no in PLAYABLE_LEVELS:       # niveaux suivants, chargés à la sortie
            for other in range(level_no + 1, last + 1):
                levels[other] = initialised_level(other)
            if last == 14 and level_no != 1:     # la victoire ramène au niveau 1
                levels[1] = initialised_level(1)
        groups = {n: [(LEVEL_ADDR, data_),
                      (window[0], overlays[n if n in OVERLAYS else 0].read_bytes())]
                  for n, data_ in levels.items()}
        for n, part in enumerate(sets):       # adresse 0 = fin de groupe : partie vide à $FFFF
            groups[BNK_SETS + n] = [(part.addr[x] if part.parts[x] else 0xFFFF, part.parts[x])
                                    for x in CHSET_PARTS]
        write_bank(storage / BANK_FILE, groups)

    lists = room.build_lists(level_no, scrn, data)
    if not kid:
        lists.mid.append(room.Entry(MIRROR_TEST["image"], MIRROR_TEST["x"], MIRROR_TEST["y"],
                                    MIRROR_TEST["op"], MIRROR_TEST["offset"]))
    ref_screen = room.draw(lists, {0: tables[0], 1: tables[1]}, data.masks)
    ignored = sum(1 for n in lists.notes if n.startswith("DrawGateBF"))
    exp = {
        "level": level_no, "scrn": scrn, "ignored_gate_fronts": ignored,
        "back": [[e.x, e.y, e.image, e.op] for e in lists.back],
        "mid": [[e.x, e.offset, e.y, e.image, e.op] for e in lists.mid],
        "fore": [[e.x, e.y, e.image, e.op] for e in lists.fore],
        "screen": ["".join(map(str, row)) for row in expected_screen(lists, tables)],
        "apple": ["".join(str(p) for p, _ in line) for line in ref_screen.pixels()],
    }
    (out / "expected.json").write_text(json.dumps(exp))
    return blocks


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("level", type=int)
    ap.add_argument("scrn", type=int)
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/roomtest")
    args = ap.parse_args(argv)
    blocks = build(args.out, args.level, args.scrn)
    print(f"{args.out}: {len(blocks)} blocs à charger")
    return 0


if __name__ == "__main__":
    sys.exit(main())
