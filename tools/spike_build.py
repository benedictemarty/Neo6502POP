#!/usr/bin/env python3
"""Prépare les données du spike de rendu US-006 (src/spike/blitbench.asm).

Produit dans DOSSIER (défaut build/spike) :
  storage/BANKnn.BIN   banques de 8 Ko (images du prince, avec miroirs)
  spike_data.inc       table des banques (sommes Fletcher) et des images de test (64tass)
  expected.json        résultat attendu de la relecture des pixels
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from popdata import imgtab, neogfx  # noqa: E402

TABLES = ["IMG.CHTAB1"]
BANK_PAGE = 0xA0
SCREEN_W = 320
# (table, image, miroir, x, y) : prince debout, course, saut ; normal et miroir
TESTS = [
    ("IMG.CHTAB1", 15, False, 10, 10),
    ("IMG.CHTAB1", 15, True, 70, 10),
    ("IMG.CHTAB1", 1, False, 130, 10),
    ("IMG.CHTAB1", 41, False, 10, 100),
    ("IMG.CHTAB1", 41, True, 130, 100),
    ("IMG.CHTAB1", 65, False, 250, 100),
]
BULK_TEST = 3            # image utilisée pour la mesure en série
BULK_COUNT = 250


def fletcher(data):
    """Somme de la fonction 1,26 de Trinity (s1, s2 modulo 65536)."""
    s1 = s2 = 0
    for b in data:
        s1 = (s1 + b) & 0xFFFF
        s2 = (s2 + s1) & 0xFFFF
    return s1, s2


def expected_readback(image):
    """Nombre de pixels allumés, somme des x, somme des y (relatifs, 16 bits)."""
    count = sx = sy = 0
    for y in range(image.height):
        row = image.data[y * image.stride:(y + 1) * image.stride]
        for x, on in enumerate(neogfx.unpack_row(row, image.stride * 8)):
            if on:
                count += 1
                sx += x
                sy += y
    return count & 0xFFFF, sx & 0xFFFF, sy & 0xFFFF


def build(out):
    bs = neogfx.build({t: imgtab.load(t) for t in TABLES}, variants=False)
    storage = out / "storage"
    storage.mkdir(parents=True, exist_ok=True)
    banks = bs.padded()
    for n, data in enumerate(banks):
        (storage / f"BANK{n:02d}.BIN").write_bytes(data)
    where = {p.image.key: p for p in bs.placements}

    lines = ["; Généré par tools/spike_build.py — ne pas modifier.",
             f"NBANKS = {len(banks)}", f"NTESTS = {len(TESTS)}",
             f"BULKTEST = {BULK_TEST}", f"BULKCOUNT = {BULK_COUNT}",
             "; somme Fletcher attendue par banque : s1 (16 bits), s2 (16 bits)",
             "bank_sums"]
    for data in banks:
        s1, s2 = fletcher(data)
        lines.append(f"        .word ${s1:04x}, ${s2:04x}")
    lines.append("bank_names")
    for n in range(len(banks)):
        name = f"BANK{n:02d}.BIN"
        lines.append(f"        .byte {len(name)}\n        .text \"{name}\"")
    lines.append("; test : page, adresse source (16), stride, hauteur, largeur (16),")
    lines.append(";        adresse cible (16), page cible, x (16), y")
    lines.append("tests")
    expected = []
    for table, index, mirrored, x, y in TESTS:
        p = where[(table, index, mirrored, "normal")]
        im = p.image
        tgt = y * SCREEN_W + x
        lines.append(f"        .byte ${BANK_PAGE + p.bank:02x}\n        .word ${p.offset:04x}\n"
                     f"        .byte {im.stride}, {im.height}\n        .word {im.stride * 8}\n"
                     f"        .word ${tgt & 0xFFFF:04x}\n        .byte ${0x80 + (tgt >> 16):02x}\n"
                     f"        .word {x}\n        .byte {y}"
                     f"   ; {table} {index}{' miroir' if mirrored else ''}")
        count, sx, sy = expected_readback(im)
        expected.append({"table": table, "image": index, "mirrored": mirrored,
                         "count": count, "sumx": sx, "sumy": sy})
    (out / "spike_data.inc").write_text("\n".join(lines) + "\n")
    (out / "expected.json").write_text(json.dumps(expected, indent=1))
    return expected


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", type=Path, default=Path("build/spike"))
    args = ap.parse_args(argv)
    exp = build(args.out)
    print(f"{args.out}: {len(exp)} images de test")
    return 0


if __name__ == "__main__":
    sys.exit(main())
