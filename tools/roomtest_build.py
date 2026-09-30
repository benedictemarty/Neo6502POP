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
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from popdata import asmbin, imgtab, level as lvlmod, neogfx, opacity, patches, room  # noqa: E402
import hal_build  # noqa: E402

MODULES = {"GRAFIX": 0x0400, "TABLES": 0x0E00, "FRAMEADV": 0x1290, "GAMEBG": 0x4C00,
           "CTRLSUBS": 0xD000}
LEVEL_ADDR = 0xB700
HARNESS = 0x6000
SCREEN_X0, SCREEN_Y0 = hal_build.SCREEN_X0, hal_build.SCREEN_Y0   # zone de jeu centrée
# entrée retournée synthétique ajoutée à la liste mid (test du miroir à la volée) :
# image 26 de BGTAB1 (pilier, asymétrique), STA + miroir, XCO 30, OFFSET 3, YCO 150
MIRROR_TEST = {"x": 30, "offset": 3, "y": 150, "image": 26, "op": 0x82}
# symboles d'origine utilisés par le banc de test
SYMBOLS = ["VisScrn", "SCRNUM", "level", "BGset1", "KidScrn", "bgX", "fgX",
           "midX", "midOFF", "midY", "midIMG", "midOP", "drawall"]
ROUTINES = {"GETSCRNS": "CTRLSUBS", "ZEROLSTS": "GRAFIX", "SURE": "FRAMEADV"}


def gfx_file(level_no):
    """Fichier des images du décor sur la clé : BGDUN.BIN (donjon) ou BGPAL.BIN (palais)."""
    return "BGPAL.BIN" if room.Data().bgset1[level_no] == 1 else "BGDUN.BIN"


def initialised_level(level_no):
    """Niveau avec BLUESPEC après SETINITIALS (même règle que popdata.room)."""
    data = room.Data()
    lvl = lvlmod.load(level_no)
    r = room.Room(data, lvl, level_no, 1)
    raw = bytearray(lvl.raw)
    raw[lvlmod.OFF_BLUESPEC:lvlmod.OFF_BLUESPEC + 720] = r.spec
    return bytes(raw)


def expected_screen(lists, tables):
    """Écran 280x192 (0/1) attendu avec la sémantique Neo6502 de l'ADR-003."""
    scr = [[0] * 280 for _ in range(192)]

    def blit(bitmap, x, top, value):
        for r, row in enumerate(bitmap):
            y = top + r
            if not 0 <= y < 192:
                continue
            for p, bit in enumerate(row):
                sx = x + p
                if bit and 0 <= sx < 280:
                    scr[y][sx] = value

    for group, entries in (("back", lists.back), ("mid", lists.mid), ("fore", lists.fore)):
        for e in entries:
            img = tables[e.image >> 7][(e.image & 0x7F) - 1]
            mirrored = bool(e.op & 0x80)
            rows = neogfx.pixel_rows(img, mirrored=mirrored)
            top = e.y - img.height + 1
            xb = e.x - img.width if mirrored else e.x          # MLAY : XCO <- XCO - WIDTH
            x = xb * 7 + (e.offset if group == "mid" else 0)
            op = e.op & 0x7F
            if op == room.ORA:
                blit(rows, x, top, 1)
            elif op == room.STA:
                blit([[1] * len(r) for r in rows], x, top, 0)
                blit(rows, x, top, 1)
            elif op == room.AND:
                blit(opacity.variant_bitmap(rows, "inverted"), x, top, 0)
            elif op == room.MASK:
                for dx in (-1, 1, 0):
                    blit(rows, x + dx, top, 0)
    return scr


def build(out, level_no, scrn):
    out.mkdir(parents=True, exist_ok=True)
    mods = {name: asmbin.load(name) for name in MODULES}
    for name, org in MODULES.items():
        assert mods[name].start == org, name

    data = room.Data()
    palace = data.bgset1[level_no] == 1
    kind = "PAL" if palace else "DUN"
    names = [f"IMG.BGTAB1.{kind}", f"IMG.BGTAB2.{kind}"]
    tables = [imgtab.load(n) for n in names]
    bs = neogfx.build(dict(zip(names, tables)), bank_size=neogfx.GFX_SIZE, max_banks=1)
    storage = out / "storage"
    storage.mkdir(exist_ok=True)
    gfx_name = gfx_file(level_no)
    (storage / gfx_name).write_bytes(bytes(bs.banks[0]))
    where = {p.image.key: p for p in bs.placements}

    sym = {}
    for m in mods.values():
        sym.update(m.symbols)
    hal_bin, hal_sym = hal_build.build(out / "hal", sym, where, names, gfx_name)
    lines = ["; Généré par tools/roomtest_build.py — ne pas modifier.",
             f"LEVELNO = {level_no}", f"SCRN = {scrn}", f"BGSET = {data.bgset1[level_no]}",
             f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}",
             f"HAL_INIT = ${hal_build.HAL_ADDR:04x}",
             f"HAL_ERRORS = ${hal_sym['hal_errors']:04x}", f"HAL_UNSUP = ${hal_sym['hal_unsup']:04x}",
             f"MIR_X = {MIRROR_TEST['x']}", f"MIR_OFF = {MIRROR_TEST['offset']}",
             f"MIR_Y = {MIRROR_TEST['y']}", f"MIR_IMG = {MIRROR_TEST['image']}",
             f"MIR_OP = ${MIRROR_TEST['op']:02x}"]
    for s_ in SYMBOLS:
        lines.append(f"POP_{s_} = ${sym[s_]:04x}")
    for r, mod in ROUTINES.items():
        lines.append(f"POP_{r} = ${mods[mod].symbols[r]:04x}")
    (out / "roomdata.inc").write_text("\n".join(lines) + "\n")

    mdir = out / "modules"
    mdir.mkdir(exist_ok=True)
    blocks = []
    for name, org in MODULES.items():
        path = mdir / f"{name}.bin"
        blob = mods[name].data
        if name == "GRAFIX":                  # « drawall » -> HAL
            blob = patches.patch_grafix_drawall(mods[name], hal_sym["hal_drawall"])
        path.write_bytes(blob)
        blocks.append((org, path))
    blocks.append((hal_build.HAL_ADDR, hal_bin))
    lpath = mdir / f"LEVEL{level_no}.bin"
    lpath.write_bytes(initialised_level(level_no))
    blocks.append((LEVEL_ADDR, lpath))

    lists = room.build_lists(level_no, scrn, data)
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
