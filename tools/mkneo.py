#!/usr/bin/env python3
# SPDX-License-Identifier: EUPL-1.2
"""mkneo.py — assemble un exécutable .neo (format du firmware Neo6502, fileinterface.cpp).
# Origine : ~/Phosphoneo/tools/mkneo.py (bmarty, EUPL-1.2), copie telle quelle pour le
# portage Ozmoo -> Neo6502, puis copie pour Neo6502POP (tools/build_carte.py).

    tools/mkneo.py SORTIE.neo ADR:FICHIER [ADR:FICHIER…] [--exec ADR]

ADR en hexadécimal ; l'adresse FFFF désigne la mémoire graphique (sprites/tuiles).
Sans --exec, l'adresse d'exécution vaut FFFF (pas d'exécution automatique).
Auteur : bmarty <bmarty@mailo.com>
"""
import sys

def main(argv):
    if len(argv) < 3:
        print(__doc__); return 2
    out = argv[1]; blocks = []; exec_addr = 0xFFFF
    args = argv[2:]
    while args:
        a = args.pop(0)
        if a == "--exec":
            exec_addr = int(args.pop(0), 16); continue
        addr, path = a.split(":", 1)
        with open(path, "rb") as f:
            blocks.append((int(addr, 16), f.read()))
    data = bytes([3, ord("N"), ord("E"), ord("O"), 2, 0, exec_addr & 0xFF, exec_addr >> 8])
    for i, (addr, body) in enumerate(blocks):
        more = 0x80 if i + 1 < len(blocks) else 0
        data += bytes([more, addr & 0xFF, addr >> 8, len(body) & 0xFF, len(body) >> 8]) + b"\0" + body
    with open(out, "wb") as f:
        f.write(data)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
