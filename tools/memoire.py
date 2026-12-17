#!/usr/bin/env python3
"""Carte mémoire du jeu et marges restantes.

Usage : tools/memoire.py            construit le jeu et affiche les marges
        tools/memoire.py --doc      réécrit le tableau de docs/HAL.md
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from popdata import asmbin, memmap  # noqa: E402
import roomtest_build  # noqa: E402

DOC = ROOT / "docs/HAL.md"
BEGIN, END = "<!-- carte : début -->\n", "<!-- carte : fin -->\n"


def modules():
    all_modules = dict(roomtest_build.MODULES, **roomtest_build.KID_MODULES)
    return [(n, org, org + len(asmbin.load(n).data)) for n, org in all_modules.items()]


def doc_table():
    return memmap.table(modules())


def margins(out):
    """{jeu: octets libres entre la fin de la HAL et les images}, et les autres zones tendues."""
    out = Path(out)
    lines = (out / "chsets.inc").read_text().splitlines()
    first = lines.index("set_addr") + 1
    result = {}
    for n in range(len(roomtest_build.SETS)):
        words = [int(w.strip()[1:], 16) for w in lines[first + n].split(".word")[1].split(",")]
        low = words[roomtest_build.CHSET_PARTS.index("C")]
        sym = (out / f"hal_set{n}/hal.sym").read_text()
        end = int(re.search(r"^hal_end\s*=\s*\$(\w+)", sym, re.M)[1], 16)
        result[f"HAL, jeu {n}"] = low - end
        gfx = (out / f"storage/CHS{n}G.BIN").stat().st_size
        result[f"mémoire graphique, jeu {n}"] = memmap.GFX_SIZE - gfx
    sym = (out / "roomtest.sym").read_text()
    address = lambda s: int(re.search(rf"^{s}\s*=\s*\$(\w+)", sym, re.M)[1], 16)
    result["programme principal"] = memmap.HAL - address("extra_start")
    extra = out / "extra.bin"
    result["bloc haut"] = memmap.KERNEL - memmap.HIGH - extra.stat().st_size
    return result


def main(argv):
    if "--doc" in argv:
        text = DOC.read_text(encoding="utf-8")
        head, rest = text.split(BEGIN)
        DOC.write_text(head + BEGIN + doc_table() + END + rest.split(END)[1], encoding="utf-8")
        return 0
    import roomtest_run
    out = ROOT / "build/memoire"
    roomtest_run.package(out, 1, 1, "POP.NEO", play=True)
    for name, free in margins(out).items():
        print(f"{name:28} {free:6} octets libres")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
