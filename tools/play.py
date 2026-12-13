#!/usr/bin/env python3
"""Lance le prince jouable au niveau 1 dans l'émulateur Trinity.

Usage : tools/play.py [--no-run] [--neo CHEMIN]

Commandes : flèches ou WASD (courir, sauter, se baisser), Z/X/C/V ou O/P/K/L (bouton),
ou une manette USB. Fermer la fenêtre pour quitter.

Produit build/play/POP.NEO et build/play/storage/KIDGFX.BIN.
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import roomtest_run  # noqa: E402
import run_neo  # noqa: E402


def build(out=ROOT / "build/play"):
    return roomtest_run.package(out, 1, 1, "POP.NEO", play=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-run", action="store_true", help="construire sans lancer")
    ap.add_argument("--neo")
    args = ap.parse_args(argv)
    neo_file = build()
    print(neo_file)
    if args.no_run:
        return 0
    neo = run_neo.neo_binary(args.neo)
    if neo is None:
        print("émulateur neo introuvable", file=sys.stderr)
        return 2
    return subprocess.run([str(neo), neo_file.name], cwd=neo_file.parent).returncode


if __name__ == "__main__":
    sys.exit(main())
