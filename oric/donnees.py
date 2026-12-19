#!/usr/bin/env python3
"""Écrit DONNEES.BIN (32 768 octets) pour oric/chrono.s et affiche la somme attendue des 16 384 octets copiés."""
import sys
from pathlib import Path

TAILLE, TB, TA = 0x8000, 0x4000, 0x0100


def donnees():
    return bytes((i * 7 + (i >> 8)) & 0xFF for i in range(TAILLE))


def somme_attendue():
    return sum(donnees()[TA:TA + TB]) & 0xFFFF


if __name__ == "__main__":
    sortie = Path(sys.argv[1] if len(sys.argv) > 1 else "DONNEES.BIN")
    sortie.write_bytes(donnees())
    print(f"{sortie} : {TAILLE} octets ; somme attendue des octets copiés : {somme_attendue():04X}")
