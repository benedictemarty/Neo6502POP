#!/usr/bin/env python3
"""Convertit les tables d'images hires au format blitter Neo6502 (1 bit/pixel, banques de 8 Ko).

Usage : tools/imgtab2neo.py [-o DOSSIER] [IMG.XXX ...]  (défaut : toutes les tables)

Sorties :
  bankNN.bin     banques de 8192 octets
  index.json     (table, image, miroir) -> banque, offset, largeur, hauteur, stride
  gfxindex.inc   même index en source 64tass
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from popdata import IMAGES_DIR, imgtab, neogfx  # noqa: E402


def symbol(table):
    return table.replace("IMG.", "").replace(".", "_")


def write_outputs(bs, out):
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("bank*.bin"):
        old.unlink()
    for n, data in enumerate(bs.padded()):
        (out / f"bank{n:02d}.bin").write_bytes(data)
    entries = sorted(bs.placements, key=lambda p: p.image.key)
    index = [{
        "table": p.image.table, "image": p.image.index, "mirrored": p.image.mirrored,
        "variant": p.image.variant,
        "bank": p.bank, "offset": p.offset, "width": p.image.width_px,
        "height": p.image.height, "stride": p.image.stride,
    } for p in entries]
    (out / "index.json").write_text(json.dumps(index, indent=1))
    lines = ["; Généré par tools/imgtab2neo.py — ne pas modifier.",
             "; Par entrée : banque, offset (16 bits), largeur px, hauteur, stride"]
    by_table = {}
    for p in entries:
        by_table.setdefault((p.image.table, p.image.mirrored, p.image.variant), []).append(p)
    suffix = {"normal": "", "inverted": "_INV", "eor": "_EOR"}
    for (table, mirrored, variant), items in sorted(by_table.items()):
        name = f"{symbol(table)}{suffix[variant]}{'_M' if mirrored else ''}"
        lines.append(f"{name}_COUNT = {len(items)}")
        lines.append(f"{name}_INDEX")
        for p in items:
            im = p.image
            lines.append(f"        .byte {p.bank}\n        .word ${p.offset:04x}\n"
                         f"        .byte {im.width_px}, {im.height}, {im.stride}"
                         f"   ; image {im.index}")
    (out / "gfxindex.inc").write_text("\n".join(lines) + "\n")
    return index


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tables", nargs="*")
    ap.add_argument("-o", "--out", type=Path, default=Path("build/gfx"))
    args = ap.parse_args(argv)
    names = args.tables or sorted(p.name for p in IMAGES_DIR.glob("IMG.*"))
    bs = neogfx.build({n: imgtab.load(n) for n in names})
    index = write_outputs(bs, args.out)
    used = sum(len(b) for b in bs.banks)
    print(f"{len(index)} images, {len(bs.banks)} banques, {used} octets utiles "
          f"({used * 100 // (len(bs.banks) * neogfx.BANK_SIZE)} % de remplissage)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
