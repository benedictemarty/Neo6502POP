#!/usr/bin/env python3
"""Fabrique CHRONO.TAP et DONNEES.BIN (dossier build/oric/) pour mesurer la lecture de la LOCI sur du matériel.
Il faut 64tass et l'outil bin2tap de Phosphoric (variable BIN2TAP, sinon ~/Projets/Phosphoric/bin2tap)."""
import os
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import donnees  # noqa: E402

SORTIE = ICI.parent / "build" / "oric"
BIN2TAP = os.environ.get("BIN2TAP", str(Path.home() / "Projets/Phosphoric/bin2tap"))


def fabriquer():
    SORTIE.mkdir(parents=True, exist_ok=True)
    binf = SORTIE / "chrono.bin"
    subprocess.run(["64tass", "-q", "--nostart", "-o", str(binf), str(ICI / "chrono.s")], check=True)
    tap = SORTIE / "CHRONO.TAP"
    subprocess.run([BIN2TAP, str(binf), "--start", "0x0500", "--exec", "0x0500", "-o", str(tap), "--name", "CHRONO"],
                   check=True, stdout=subprocess.DEVNULL)
    (SORTIE / "DONNEES.BIN").write_bytes(donnees.donnees())
    return tap, SORTIE / "DONNEES.BIN"


if __name__ == "__main__":
    for f in fabriquer():
        print(f, f.stat().st_size, "octets")
    print(f"somme attendue à l'écran (ligne M) : {donnees.somme_attendue():04X}")
