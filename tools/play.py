#!/usr/bin/env python3
"""Lance le jeu dans l'émulateur Trinity : écran titre, ou directement un niveau.

Usage : tools/play.py [--level 1 à 14] [--no-run] [--neo CHEMIN]

Sans --level : écran titre, menu et réglages (build/titre). Avec --level : ce niveau, sans titre,
avec les touches et le volume d'usine (build/play).
Commandes d'usine : flèches ou WASD (courir, sauter, se baisser), Z/X/C/V ou O/P/K/L (bouton),
ou une manette USB. Entrée : pause. Fermer la fenêtre pour quitter.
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
import titre_build  # noqa: E402
from popdata import level  # noqa: E402
from roomtest_build import PLAYABLE_LEVELS  # noqa: E402


def build(out=ROOT / "build/play", level_no=1):
    start_room = level.load(level_no).kid_room
    return roomtest_run.package(out, level_no, start_room, "POP.NEO", play=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-run", action="store_true", help="construire sans lancer")
    ap.add_argument("--neo")
    ap.add_argument("--level", type=int, choices=PLAYABLE_LEVELS)
    args = ap.parse_args(argv)
    neo_file = build(level_no=args.level) if args.level else titre_build.package(ROOT / "build/titre")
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
