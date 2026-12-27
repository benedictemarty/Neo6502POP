#!/usr/bin/env python3
"""Traceur d'appels (US-084, étude Oric) : compte, par image du jeu, les jsr et jmp absolus entre modules du code d'origine.

Il faut une COPIE de l'émulateur Neo6502 dont le cœur 6502 compte les jsr / jmp absolus et écrit le fichier
NEO_TRACE à la sortie (patch : tools/neo_trace.patch, à appliquer à une COPIE de emulator/src/core/6502.cpp, compilée hors de Trinity). Chemin :
variable NEO_TRACE_BIN. Mêmes scénarios que tools/stats_dessin.py ; une image ordinaire = différence entre deux
durées, divisée par l'écart (l'entrée dans la salle disparaît).

Usage : NEO_TRACE_BIN=/chemin/neo python3 tools/trace_appels.py"""
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "tools"), str(RACINE / "tests")]
import banques_oric  # noqa: E402
import roomtest_run  # noqa: E402
import test_roomtest as t  # noqa: E402


def lire(chemin):
    """{(adresse de l'instruction, cible): nombre d'exécutions}."""
    sortie = {}
    for ligne in Path(chemin).read_text().splitlines():
        a, c, n = ligne.split()
        sortie[int(a, 16), int(c, 16)] = int(n)
    return sortie


def executer(neo, niveau, salle, depart, entrees, epee, frames):
    with tempfile.TemporaryDirectory() as d:
        trace = Path(d) / "trace.txt"
        os.environ["NEO_TRACE"] = str(trace)
        roomtest_run.run(niveau, salle, Path(d) / "run", Path(neo), kid=True, frames=frames,
                         inputs=entrees[:frames - 1], start=depart, sword=epee)
        return lire(trace)


def par_image(neo, niveau, salle, depart, entrees, epee, courte=21, longue=61):
    a = executer(neo, niveau, salle, depart, entrees, epee, courte)
    b = executer(neo, niveau, salle, depart, entrees, epee, longue)
    return {k: (b[k] - a.get(k, 0)) / (longue - courte) for k in b if b[k] != a.get(k, 0)}


def entre_modules(appels, plages):
    """{(module appelant, module appelé): appels par image} ; None pour une adresse hors des modules d'origine."""
    def module(adr):
        return next((n for n, (x, y) in plages.items() if x <= adr < y), None)
    sortie = Counter()
    for (site, cible), n in appels.items():
        sortie[module(site), module(cible)] += n
    return sortie


HAL = (0x6400, 0x7E00)      # couche matérielle du Neo6502 (remplacée par celle de l'Oric)


def ventilation(appels, plages):
    """Appels par image : (internes à la HAL, d'un module vers la HAL, de la HAL vers un module, autres)."""
    def module(adr):
        return next((n for n, (x, y) in plages.items() if x <= adr < y), None)
    en_hal = lambda a: HAL[0] <= a < HAL[1]
    interne = vers = depuis = autres = 0
    for (site, cible), n in appels.items():
        if en_hal(site) and en_hal(cible):
            interne += n
        elif module(site) and en_hal(cible):
            vers += n
        elif en_hal(site) and module(cible):
            depuis += n
        elif not (module(site) and module(cible)):
            autres += n
    return interne, vers, depuis, autres


def croisements(par_paire, banque):
    """Appels par image qui changent de banque, banque : {module: numéro}."""
    return sum(n for (d, v), n in par_paire.items() if d in banque and v in banque and banque[d] != banque[v])


def main():
    neo = os.environ.get("NEO_TRACE_BIN")
    if not neo or not Path(neo).is_file():
        print("NEO_TRACE_BIN : émulateur modifié introuvable", file=sys.stderr)
        return 1
    plages = banques_oric.modules()
    garde = ([0] * 20 + [4] * 4 + [0] * 4 + [16] * 4) * 6
    scenarios = [
        ("salle 1, le prince court", 1, (1, 3, "r"), [t.LEFT] * 100, False),
        ("salle 1, le prince immobile", 1, (1, 3, "r"), [0] * 100, False),
        ("salle 3, combat contre le garde", 3, (3, 12, "r"), garde, True),
    ]
    partitions = {
        "A (7 modules de commande / 7 de dessin)": {m: int(m in {"CTRLSUBS", "CTRL", "COLL", "AUTO", "TOPCTRL", "SUBS", "SPECIALK"}) for m in plages},
        "B (meilleure coupe statique)": {m: int(m in {"FRAMEADV", "GAMEBG", "GRAFIX", "MOVER", "SPECIALK", "SUBS"}) for m in plages},
    }
    for nom, salle, dep, entrees, epee in scenarios:
        appels = par_image(neo, 1, salle, dep, entrees, epee)
        pp = entre_modules(appels, plages)
        tous = sum(appels.values())
        inter = sum(n for (d, v), n in pp.items() if d != v and d and v)
        hors = sum(n for (d, v), n in pp.items() if not d or not v)
        print(f"{nom} : {tous:7.0f} jsr / jmp absolus par image, dont {inter:7.0f} d'un module à un autre "
              f"et {hors:7.0f} depuis ou vers du code hors des 14 modules (HAL, code déplacé)")
        i, vh, dh, au = ventilation(appels, plages)
        print(f"     HAL : {i:7.0f} internes, {vh:6.0f} d'un module vers la HAL, {dh:6.0f} de la HAL vers un module ; "
              f"{au:6.0f} ailleurs (code déplacé)")
        for (d, v), n in pp.most_common(8):
            if d != v and d and v:
                print(f"     {d:9} -> {v:9} {n:7.1f}")
        for nom_p, banque in partitions.items():
            c = croisements(pp, banque)
            print(f"   partition {nom_p} : {c:7.1f} appels par image changent de banque")
    return 0


if __name__ == "__main__":
    sys.exit(main())
