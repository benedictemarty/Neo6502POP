#!/usr/bin/env python3
"""Convertit un ou plusieurs fichiers LEVEL en JSON lisible.

Usage : tools/level2json.py [-o DOSSIER] [N ...]   (défaut : tous les niveaux 0..14)
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from popdata import level  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("levels", nargs="*", type=int, default=list(range(15)))
    ap.add_argument("-o", "--out", type=Path, default=Path("build/levels"))
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    for n in args.levels:
        path = args.out / f"level{n:02d}.json"
        path.write_text(json.dumps(level.load(n).to_dict(), indent=1))
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
