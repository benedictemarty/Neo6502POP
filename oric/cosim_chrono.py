#!/usr/bin/env python3
"""Lance oric/chrono.s sous Phosphoric avec le VRAI firmware de la LOCI co-simulé (--loci-emu), pas le modèle interne.
Le firmware est COPIÉ dans un dossier temporaire : Phosphoric y écrit son snapshot et sa flash, et un ancien snapshot
(`<elf>.snap`) restauré fait échouer le montage de l'image USB (constaté le 2026-12-19).
Variables : LOCI_ELF (défaut ~/loci/firmware/build-xip/src/loci-firmware.elf, XIP), MKFAT (outil d'image FAT).
Usage : python3 oric/cosim_chrono.py"""
import os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import donnees, mesure, mesure_chrono  # noqa: E402

ELF = os.environ.get("LOCI_ELF", str(Path.home() / "loci/firmware/build-xip/src/loci-firmware.elf"))
MKFAT = os.environ.get("MKFAT", str(Path.home() / "loci/emul/tools/mkfat16.py"))


def executer(attente=4.0):
    tmp = Path(tempfile.mkdtemp(prefix="cosim-"))
    elf = tmp / "loci-firmware.elf"
    shutil.copy(ELF, elf)
    (tmp / "DONNEES.BIN").write_bytes(donnees.donnees())
    subprocess.run([sys.executable, MKFAT, str(tmp / "usb.img"), str(tmp / "DONNEES.BIN")], check=True, stdout=subprocess.DEVNULL)
    binf, lab = mesure.assembler(ICI / "chrono.s")
    e = object.__new__(mesure.Emu)
    e.p = subprocess.Popen([mesure.EMU, "-n", "--control", "-m", "atmos", "-r", mesure.ROM, "--loci-emu", str(elf),
                            "--loci-emu-flash", "-", "--loci-usb", "none", "--loci-usb-image", str(tmp / "usb.img")],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(os.environ.get("COSIM_LOG", os.devnull), "w"), text=True)
    e.attendre("EVT stopped")
    try:
        e.cmd("continue")
        time.sleep(attente)                      # la ROM va jusqu'à l'invite de BASIC
        e.p.stdin.write("pause\n"); e.p.stdin.flush()
        e.attendre("EVT stopped")
        e.cmd(f"load-mem {binf} 500")
        e.cmd(f"set PC {lab['debut']:X}")
        e.cmd(f"break {lab['fin']:X}")
        c0 = e.cycles()
        e.cmd("continue")
        stop = e.attendre("EVT stopped")
        c1 = int(re.search(r"cycles=(\d+)", stop).group(1))
        return mesure_chrono.lire_ecran(e), c1 - c0
    finally:
        e.fin()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    lignes, ref = executer()
    print("\n".join(l for l in lignes if l.strip()))
    ech = [mesure_chrono.decoder(l) for l in lignes if re.match(r"S\d", l)]
    if len(ech) == 6:
        c = mesure_chrono.cycles(ech)
        for n, v in zip(["après OPEN", "après READ 256", "après READ 16 Ko", "après CLOSE", "après copie"], c):
            print(f"  {n:18s} {v:9d} cycles")
        print(f"  cycles de l'émulateur pour tout le programme : {ref}")
