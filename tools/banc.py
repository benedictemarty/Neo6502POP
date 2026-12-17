#!/usr/bin/env python3
"""Banc de lecture de la clé (US-061).

Usage : tools/banc.py                prépare build/banc (BANC.NEO et ses fichiers, à copier sur la clé)
        tools/banc.py BANC.TXT       traduit un rapport rapporté de la carte
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FILES = {"BANC32.BIN": 32768, "BANC4.BIN": 4096, "BANC1.BIN": 1024}
LABELS = ["3,2 : 32 Ko vers la mémoire graphique", "3,2 : 4 Ko en RAM", "3,2 : 1 Ko en RAM",
          "3,6 + 3,8 : 1 Ko, fichier ouvert", "3,6 + 3,27 : 4 Ko vers la mémoire graphique",
          "3,6 + 3,27 : 1 Ko en RAM"]


def build(out, emulator=False):
    """Écrit BANC.NEO et les fichiers à lire dans OUT ; renvoie le chemin du .NEO."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, size in FILES.items():
        (out / name).write_bytes(bytes(i & 0xFF for i in range(size)))
    src = (ROOT / "src/spike/banc.asm").read_text(encoding="utf-8")
    (out / "banc.asm").write_text(src.replace("NEO = 0", f"NEO = {int(emulator)}", 1), encoding="utf-8")
    subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(out / "banc.bin"),
                    str(out / "banc.asm")], check=True)
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(out / "BANC.NEO"),
                    f"800:{out / 'banc.bin'}", "--exec", "800"], check=True)
    return out / "BANC.NEO"


def parse(text):
    """[(libellé, millisecondes par lecture, erreurs)] ; refuse un rapport incomplet."""
    lines = text.replace("\r", "\n").split("\n")
    if "FIN" not in lines:
        raise ValueError("rapport incomplet")
    result = []
    for line in lines:
        if line.startswith("M"):
            number, reps, ticks, errors = line[1:].split()
            result.append((LABELS[int(number)], int(ticks, 16) * 10 / int(reps, 16), int(errors, 16)))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rapport", nargs="?", type=Path)
    args = ap.parse_args(argv)
    if args.rapport:
        for label, ms, errors in parse(args.rapport.read_text(encoding="latin-1")):
            print(f"{label:46} {ms:8.1f} ms" + (f"   {errors} erreurs" if errors else ""))
    else:
        print(build(ROOT / "build/banc").parent)
    return 0


if __name__ == "__main__":
    sys.exit(main())
