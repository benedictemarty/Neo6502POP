#!/usr/bin/env python3
"""Fait tourner oric/chrono.s sous Phosphoric (après le démarrage de la ROM) et relit les six instants affichés.
Compare le temps du programme (VIA) aux cycles de l'émulateur. Usage : python3 oric/mesure_chrono.py"""
import re, sys, tempfile, time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import donnees  # noqa: E402
import mesure  # noqa: E402


def decoder(ligne):
    m = re.match(r"S(\d)([0-9A-F]{6})([0-9A-F]{4})", ligne.replace(" ", ""))
    return int(m.group(2), 16), int(m.group(3), 16)


def lire_ecran(e):
    mem = bytes.fromhex(e.cmd("read BB80 460")[3:].replace(" ", ""))
    return [mem[40 * k:40 * k + 40].decode("latin1").rstrip() for k in range(28)]


def executer():
    usb = Path(tempfile.mkdtemp(prefix="usb-"))
    (usb / "DONNEES.BIN").write_bytes(donnees.donnees())
    binf, lab = mesure.assembler(ICI / "chrono.s")
    e = mesure.Emu(usb)
    try:
        e.cmd("continue")                         # la ROM démarre jusqu'à l'invite de BASIC
        time.sleep(1.5)
        e.p.stdin.write("pause\n"); e.p.stdin.flush()
        e.attendre("EVT stopped")
        e.cmd(f"load-mem {binf} 500")
        e.cmd(f"set PC {lab['debut']:X}")
        e.cmd(f"break {lab['fin']:X}")
        c0 = e.cycles()
        e.cmd("continue")
        stop = e.attendre("EVT stopped")
        c1 = int(re.search(r"cycles=(\d+)", stop).group(1))
        return lire_ecran(e), c1 - c0
    finally:
        e.fin()


def cycles(echantillons):
    (t0, v0), *autres = echantillons
    return [(t - t0) * 10002 + (v0 - v) for t, v in autres]


def main():
    lignes, ref = executer()
    print("\n".join(l for l in lignes if l.strip()))
    ech = [decoder(l) for l in lignes if re.match(r"S\d", l)]
    c = cycles(ech)
    noms = ["après OPEN", "après READ 256", "après READ 16 Ko", "après CLOSE", "après copie 16 Ko"]
    for n, v in zip(noms, c):
        print(f"  {n:20s} {v:9d} cycles (depuis S0)")
    print(f"  total mesuré par le programme : {c[-1]} cycles ; cycles de l'émulateur : {ref}")
    somme = [l for l in lignes if l.startswith("M")][0]
    print(f"  somme copiée {somme[1:].strip()} ; attendue {donnees.somme_attendue():04X}")


if __name__ == "__main__":
    main()
