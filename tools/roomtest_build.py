#!/usr/bin/env python3
"""Prépare le test de rendu d'une salle sur Neo6502 (US-030, étape 2).

Le code d'origine traduit (GRAFIX, TABLES, FRAMEADV, GAMEBG, CTRLSUBS) est chargé
à ses adresses d'origine ; src/room/roomtest.asm appelle GETSCRNS, ZEROLSTS et
sure, puis dessine les listes avec le blitter (ADR-003) et relit l'écran.

Usage : tools/roomtest_build.py [-o DOSSIER] NIVEAU SALLE

Produit dans DOSSIER :
  storage/BANKnn.BIN      images du décor (normal + inversées) en banques de 8 Ko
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
from popdata import asmbin, imgtab, level as lvlmod, neogfx, opacity, room  # noqa: E402
import spike_build  # noqa: E402

MODULES = {"GRAFIX": 0x0400, "TABLES": 0x0E00, "FRAMEADV": 0x1290, "GAMEBG": 0x4C00,
           "CTRLSUBS": 0xD000}
LEVEL_ADDR = 0xB700
HARNESS = 0x6000
SCREEN_X0, SCREEN_Y0 = 20, 24          # zone de jeu 280x192 centrée dans 320x240
# symboles d'origine utilisés par le banc de test
SYMBOLS = ["VisScrn", "SCRNUM", "level", "BGset1", "KidScrn", "genCLS",
           "bgX", "bgY", "bgIMG", "bgOP", "fgX", "fgY", "fgIMG", "fgOP",
           "midX", "midOFF", "midY", "midIMG", "midOP"]
ROUTINES = {"GETSCRNS": "CTRLSUBS", "ZEROLSTS": "GRAFIX", "SURE": "FRAMEADV"}


def bank_prefix(level_no):
    """RDUN (donjon) ou RPAL (palais) : noms distincts de ceux de BLITBENCH sur la clé."""
    return "RPAL" if room.Data().bgset1[level_no] == 1 else "RDUN"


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
            rows = neogfx.pixel_rows(img)
            top = e.y - img.height + 1
            x = e.x * 7 + (e.offset if group == "mid" else 0)
            if e.op == room.ORA:
                blit(rows, x, top, 1)
            elif e.op == room.STA:
                blit([[1] * len(r) for r in rows], x, top, 0)
                blit(rows, x, top, 1)
            elif e.op == room.AND:
                blit(opacity.variant_bitmap(rows, "inverted"), x, top, 0)
            elif e.op == room.MASK:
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
    bs = neogfx.build(dict(zip(names, tables)))
    storage = out / "storage"
    storage.mkdir(exist_ok=True)
    banks = bs.padded()
    prefix = bank_prefix(level_no)
    for n, blob in enumerate(banks):
        (storage / f"{prefix}{n:02d}.BIN").write_bytes(blob)
    where = {p.image.key: p for p in bs.placements}

    sym = {}
    for m in mods.values():
        sym.update(m.symbols)
    lines = ["; Généré par tools/roomtest_build.py — ne pas modifier.",
             f"LEVELNO = {level_no}", f"SCRN = {scrn}", f"BGSET = {data.bgset1[level_no]}",
             f"NBANKS = {len(banks)}", f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}"]
    for s in SYMBOLS:
        lines.append(f"POP_{s} = ${sym[s]:04x}")
    for r, mod in ROUTINES.items():
        lines.append(f"POP_{r} = ${mods[mod].symbols[r]:04x}")
    lines.append("bank_sums")
    for blob in banks:
        s1, s2 = spike_build.fletcher(blob)
        lines.append(f"        .word ${s1:04x}, ${s2:04x}")
    lines.append("bank_names")
    for n in range(len(banks)):
        nm = f"{prefix}{n:02d}.BIN"         # 10 caractères (entrées de 11 octets)
        lines.append(f"        .byte {len(nm)}\n        .text \"{nm}\"")
    # index : [table][variante][image 0..127] -> banque, offset, largeur blit (px), hauteur,
    #         stride, largeur réelle (px), 2 octets libres
    lines.append("; index : 4 blocs de 128 x 8 octets (table 1 normal, 1 inversé, 2 normal, 2 inversé)")
    lines.append("img_index")
    for t, name in enumerate(names):
        for variant in ("normal", "inverted"):
            for idx in range(128):
                p = where.get((name, idx, False, variant))
                if p is None or p.image.height == 0:
                    lines.append("        .byte $ff, 0, 0, 0, 0, 0, 0, 0")
                else:
                    im = p.image
                    lines.append(f"        .byte {p.bank}, ${p.offset & 0xff:02x}, ${p.offset >> 8:02x}, "
                                 f"{im.stride * 8}, {im.height}, {im.stride}, {im.width_px}, 0")
    (out / "roomdata.inc").write_text("\n".join(lines) + "\n")

    mdir = out / "modules"
    mdir.mkdir(exist_ok=True)
    blocks = []
    for name, org in MODULES.items():
        path = mdir / f"{name}.bin"
        path.write_bytes(mods[name].data)
        blocks.append((org, path))
    lpath = mdir / f"LEVEL{level_no}.bin"
    lpath.write_bytes(initialised_level(level_no))
    blocks.append((LEVEL_ADDR, lpath))

    ref_screen, lists = room.render(level_no, scrn, data)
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
