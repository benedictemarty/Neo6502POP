#!/usr/bin/env python3
"""Cycles du processeur par image du jeu, ventilés par zone de mémoire (US-084, étude Oric) : HAL du Neo6502 (dessin,
remplacée sur Oric), harnais et code de test, et reste = logique du jeu d'origine (code et routines déplacées).

Même copie privée de l'émulateur que tools/trace_appels.py (tools/neo_trace.patch : elle écrit NEO_TRACE.cyc, les cycles
par page de 256 octets où se trouve l'instruction). Une image ordinaire = différence entre deux durées, divisée par l'écart.
Usage : NEO_TRACE_BIN=/chemin/neo python3 tools/cycles_jeu.py"""
import os
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "tools"), str(RACINE / "tests")]
import roomtest_run  # noqa: E402
import test_roomtest as t  # noqa: E402

HAL = (0x64, 0x7D)          # pages de la HAL ($6400-$7CFF)
HARNAIS = (0x60, 0x64)      # harnais $6000-$63FF
ESSAI = (0x7D, 0x80)        # code de test $7D00-$7FFF


def lire(chemin):
    """{page: cycles}"""
    sortie = {}
    for ligne in Path(str(chemin) + ".cyc").read_text().splitlines():
        p, n = ligne.split()
        sortie[int(p, 16)] = int(n)
    return sortie


def zones(par_page):
    """(HAL, harnais et essai, jeu d'origine) en cycles."""
    hal = sum(n for p, n in par_page.items() if HAL[0] <= p < HAL[1])
    har = sum(n for p, n in par_page.items() if HARNAIS[0] <= p < HARNAIS[1] or ESSAI[0] <= p < ESSAI[1])
    return hal, har, sum(par_page.values()) - hal - har


def executer(neo, salle, depart, entrees, epee, frames):
    with tempfile.TemporaryDirectory() as d:
        trace = Path(d) / "trace.txt"
        os.environ["NEO_TRACE"] = str(trace)
        roomtest_run.run(1, salle, Path(d) / "run", Path(neo), kid=True, frames=frames,
                         inputs=entrees[:frames - 1], start=depart, sword=epee)
        return lire(trace)


def par_image(neo, salle, depart, entrees, epee, courte=21, longue=61):
    a = executer(neo, salle, depart, entrees, epee, courte)
    b = executer(neo, salle, depart, entrees, epee, longue)
    return zones({p: (b.get(p, 0) - a.get(p, 0)) / (longue - courte) for p in b})


def main():
    neo = os.environ.get("NEO_TRACE_BIN")
    if not neo or not Path(neo).is_file():
        print("NEO_TRACE_BIN : émulateur modifié introuvable", file=sys.stderr)
        return 1
    garde = ([0] * 20 + [4] * 4 + [0] * 4 + [16] * 4) * 6
    scenarios = [
        ("salle 1, le prince court", 1, (1, 3, "r"), [t.LEFT] * 100, False),
        ("salle 1, le prince immobile", 1, (1, 3, "r"), [0] * 100, False),
        ("salle 3, combat contre le garde", 3, (3, 12, "r"), garde, True),
        ("salle 3, le garde et le prince immobiles", 3, (3, 12, "r"), [0] * 100, True),
    ]
    for nom, salle, dep, entrees, epee in scenarios:
        hal, har, jeu = par_image(neo, salle, dep, entrees, epee)
        print(f"{nom} : HAL {hal:8.0f}, harnais et essai {har:7.0f}, jeu d'origine {jeu:8.0f} cycles par image")
    return 0


if __name__ == "__main__":
    sys.exit(main())
