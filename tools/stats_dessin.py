#!/usr/bin/env python3
"""Dessins par image du jeu (US-084, étude Oric) : nombre de dessins et d'octets affichés, mesurés par les
compteurs de la HAL (hal_blits, hal_lines) pendant des scénarios de l'émulateur Neo6502.

Pour chaque scénario : l'entrée dans la salle (1 image, tout le décor) et une image ordinaire (différence entre
deux durées, divisée par l'écart). Estimation du coût sur Oric avec le modèle mesuré par oric/hires2.s :
21 cycles par octet affiché, 40 par ligne, 100 par dessin (27 par octet avec masque). Les octets Oric sont les
octets Neo6502 x 4/3 (6 pixels par octet au lieu de 8) plus un par ligne (octet de report du décalage).

Usage : python3 tools/stats_dessin.py"""
import re
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "tools"), str(RACINE / "tests")]
import roomtest_run  # noqa: E402
import test_roomtest as t  # noqa: E402


def compteurs(res):
    sym = (res["out"] / "hal" / "hal.sym").read_text()
    mem = (res["out"] / "memory.dump").read_bytes()
    adr = lambda n: int(re.search(rf"^{n}\s*= \$(\w+)", sym, re.M)[1], 16)
    b, l = adr("hal_blits"), adr("hal_lines")
    blits = mem[b] | mem[b + 1] << 8
    lignes = [mem[l + 2 * i] | mem[l + 2 * i + 1] << 8 for i in range(16)]
    e = adr("hal_entries")
    return blits, lignes, mem[e] | mem[e + 1] << 8


def mesure(niveau, salle, entree, frames, entrees):
    with tempfile.TemporaryDirectory() as d:
        res = roomtest_run.run(niveau, salle, Path(d), t.NEO, kid=True, frames=frames,
                               inputs=entrees, start=entree)
        return compteurs(res)


def resume(blits, lignes):
    nl = sum(lignes)
    octets_neo = sum(i * n for i, n in enumerate(lignes))
    octets_oric = octets_neo * 4 // 3 + nl
    cycles = octets_oric * 21 + nl * 40 + blits * 100
    return blits, nl, octets_oric, cycles, cycles + octets_oric * 6


def main():
    """Scénarios repris des essais (tests/test_roomtest.py) : le prince est dans la salle affichée."""
    garde = ([0] * 20 + [4] * 4 + [0] * 4 + [16] * 4) * 6         # attendre, parer, frapper
    scenarios = [
        ("niveau 1, salle 1, le prince court à gauche", 1, (1, 3, "r"), [t.LEFT] * 100, False),
        ("niveau 1, salle 1, le prince immobile", 1, (1, 3, "r"), [0] * 100, False),
        ("niveau 1, salle 3, combat contre le garde (le prince attaque)", 3, (3, 12, "r"), garde, True),
        ("niveau 1, salle 3, le garde et le prince immobile", 3, (3, 12, "r"), [0] * 100, True),
    ]
    for nom, salle, dep, entrees, epee in scenarios:
        def lance(n):
            with tempfile.TemporaryDirectory() as d:
                res = roomtest_run.run(1, salle, Path(d), t.NEO, kid=True, frames=n, inputs=entrees[:n - 1],
                                       start=dep, sword=epee)
                return compteurs(res)
        (b1, l1, e1), (b2, l2, e2), (b3, l3, e3) = lance(1), lance(21), lance(61)
        bi, li, ei = (b3 - b2) / 40, [(y - x) / 40 for x, y in zip(l2, l3)], (e3 - e2) / 40
        print(nom)
        for lib, bb, ll, ee in (("  entrée dans la salle (1re image)", b1, l1, e1), ("  image ordinaire (moyenne)", bi, li, ei)):
            nl = sum(ll)
            octets_neo = sum(i * n for i, n in enumerate(ll))
            octets_oric = octets_neo * 4 / 3 + nl
            cy = octets_oric * 21 + nl * 40 + bb * 100
            passes = bb / ee if ee else 0
            print(f"{lib:36s} {bb:6.1f} dessins pour {ee:5.1f} éléments ({passes:.2f} par élément), {octets_oric:7.0f} octets Oric, "
                  f"~{cy:8.0f} cycles (OU) ; en une passe par élément : ~{cy / passes if passes else 0:8.0f}")


if __name__ == "__main__":
    main()
