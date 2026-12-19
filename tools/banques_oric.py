#!/usr/bin/env python3
"""Étude Oric (US-084) : répartition du code d'origine en banques de 16 Ko de la LOCI.

Lit les listings assemblés (build/asm/*.lst) : taille de chaque module, appels (jsr, jmp) d'un module à un autre
et écritures dans un module (code qui se modifie lui-même : non logeable en banque, qui est en lecture seule).
Analyse STATIQUE : elle compte des instructions, pas des exécutions. Usage : python3 tools/banques_oric.py"""
import re
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
ASM = RACINE / "build" / "asm"
LIGNE = re.compile(r"^\.([0-9a-f]{4})\t((?:[0-9a-f]{2} ?)+)\t(\w+)\s*(.*)$")
ECRITURES = {"sta", "stx", "sty", "stz", "inc", "dec", "asl", "lsr", "rol", "ror", "tsb", "trb"}


def modules():
    """{nom: (début, fin exclue)} d'après les listings (première et dernière adresses, octets émis)."""
    plages = {}
    for lst in sorted(ASM.glob("*.lst")):
        bas = haut = None
        for ligne in lst.read_text(errors="replace").splitlines():
            m = re.match(r"^\.([0-9a-f]{4})\t((?:[0-9a-f]{2} ?)+)", ligne)
            if m:
                a = int(m.group(1), 16)
                n = len(m.group(2).split())
                bas = a if bas is None else min(bas, a)
                haut = a + n if haut is None else max(haut, a + n)
        if bas is not None:
            plages[lst.stem] = (bas, haut)
    return plages


def analyser():
    plages = modules()

    def module(adr):
        return next((n for n, (a, b) in plages.items() if a <= adr < b), None)

    appels, ecritures = Counter(), Counter()
    for nom in plages:
        for ligne in (ASM / f"{nom}.lst").read_text(errors="replace").splitlines():
            m = LIGNE.match(ligne)
            if not m:
                continue
            mnem, op = m.group(3), m.group(4).split("\t")[0].strip()
            c = re.match(r"^\$([0-9a-f]{4})(,[xy])?$", op)
            if not c:
                continue
            cible = module(int(c.group(1), 16))
            if cible is None:
                continue
            if mnem in ("jsr", "jmp") and cible != nom:
                appels[nom, cible, mnem] += 1
            elif mnem in ECRITURES and cible == nom and int(c.group(1), 16) < plages[nom][1]:
                ecritures[nom] += 1 if not c.group(2) else 0
            elif mnem in ECRITURES and cible != nom:
                ecritures[nom, cible] += 1
    return plages, appels, ecritures


def main():
    plages, appels, ecritures = analyser()
    print(f"{'module':10} {'début':>6} {'taille':>7}")
    for n, (a, b) in sorted(plages.items(), key=lambda t: t[1]):
        print(f"{n:10} ${a:04X} {b - a:7}")
    print("total", sum(b - a for a, b in plages.values()))
    print("\nappels entre modules (instructions jsr / jmp, d'un module vers un autre) :")
    par_paire = Counter()
    for (de, vers, _), n in appels.items():
        par_paire[tuple(sorted((de, vers)))] += n
    for (a, b), n in par_paire.most_common(25):
        print(f"  {a:10} <-> {b:10} {n:4}")
    print("\nécritures d'un module dans un AUTRE module (cible = code ou données de l'autre) :")
    for k, n in sorted(((k, n) for k, n in ecritures.items() if isinstance(k, tuple)), key=lambda t: -t[1])[:20]:
        print(f"  {k[0]:10} écrit dans {k[1]:10} {n:4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
