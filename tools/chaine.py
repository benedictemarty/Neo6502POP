#!/usr/bin/env python3
"""Essai de chaînage de programmes (US-068).

Usage : tools/chaine.py                  prépare build/chaine (à copier sur la clé)
        tools/chaine.py CHAINE1.TXT ...  traduit les rapports rapportés de la carte
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GFX = bytes((i * 7 + (i >> 8)) & 0xFF for i in range(32768))
GFX_SUM = sum(GFX) & 0xFFFF
PADDING = 40 * 1024          # GRANDE.NEO : à peu près la taille du jeu (POP.NEO)


def assemble(out, name, **options):
    src = (ROOT / "src/spike/chaine.asm").read_text(encoding="utf-8")
    for key, value in options.items():
        src, n = re.subn(rf"^{key} = 0", f"{key} = {int(value)}", src, count=1, flags=re.M)
        assert n, key
    asm = out / f"{name}.asm"
    asm.write_text(src, encoding="utf-8")
    binary = out / f"{name}.bin"
    subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(binary), str(asm)], check=True)
    return binary


def neo(out, name, blocks):
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(out / name), *blocks,
                    "--exec", "800"], check=True)


def build(out, emulator=False):
    """DEPART.NEO -> SUITE.NEO (petit) et DEPART2.NEO -> GRANDE.NEO, avec GFX.BIN."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "GFX.BIN").write_bytes(GFX)
    (out / "bourrage").write_bytes(bytes(i & 0xFF for i in range(PADDING)))
    for name, grand in (("DEPART", False), ("DEPART2", True)):
        neo(out, f"{name}.NEO", [f"800:{assemble(out, name, NEO=emulator, GRAND=grand)}"])
    second = assemble(out, "suite", NEO=emulator, SECOND=True)
    neo(out, "SUITE.NEO", [f"800:{second}"])
    neo(out, "GRANDE.NEO", [f"800:{second}", f"4000:{out / 'bourrage'}"])
    return [out / n for n in ("DEPART.NEO", "DEPART2.NEO", "SUITE.NEO", "GRANDE.NEO", "GFX.BIN")]


def parse(text):
    """{durée en ms, repères faux, somme graphique correcte, fichier resté ouvert}."""
    lines = text.replace("\r", "\n").split("\n")
    if "FIN" not in lines:
        raise ValueError("rapport incomplet")
    values = {line[0]: int(line[1:], 16) for line in lines if line[:1] in "TZRGC" and len(line) > 1}
    return {"ms": values["T"] * 10, "page_zero": values["Z"] == 0, "ram": values["R"] == 0,
            "graphique": values["G"] == GFX_SUM, "fichier": values["C"] == 0}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rapports", nargs="*", type=Path)
    args = ap.parse_args(argv)
    for path in args.rapports:
        r = parse(path.read_text(encoding="latin-1"))
        print(f"{path.name} : chargement {r['ms']} ms ; " + ", ".join(
            f"{k} {'conservé' if r[k] else 'PERDU'}" for k in ("page_zero", "ram", "graphique", "fichier")))
    if not args.rapports:
        build(ROOT / "build/chaine")
        print(ROOT / "build/chaine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
