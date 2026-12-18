#!/usr/bin/env python3
"""Mesure sous Phosphoric (US-084) : cycles de chaque étape de oric/lecture.s, sans la ROM.

Le programme est chargé en RAM par le mode --control, le PC est placé sur `debut`, puis chaque étiquette
sert de point d'arrêt ; `regs` donne le nombre de cycles écoulés. La mesure est celle de l'émulateur :
elle dit ce que le programme demande au modèle de la LOCI, pas la vitesse du matériel réel.
"""
import os, re, subprocess, sys, tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
EMU = os.environ.get("ORIC_EMU", str(Path.home() / "Projets/Phosphoric/phosphoric"))
ROM = os.environ.get("ORIC_ROM", str(Path.home() / "Projets/Phosphoric/roms/basic11b.rom"))
TAILLE = 0x8000


def assembler(src, defs=()):
    tmp = Path(tempfile.mkdtemp(prefix="oric-"))
    binf, lab = tmp / "p.bin", tmp / "p.lab"
    subprocess.run(["64tass", "-q", "--nostart", *[f"-D{d}" for d in defs], "-o", str(binf), "-l", str(lab), str(src)], check=True)
    labels = {}
    for ligne in lab.read_text().splitlines():
        m = re.match(r"(\w+)\s*=\s*\$([0-9a-fA-F]+)", ligne)
        if m:
            labels[m.group(1)] = int(m.group(2), 16)
    return binf, labels


class Emu:
    def __init__(self, usb):
        self.p = subprocess.Popen([EMU, "-n", "--control", "-m", "atmos", "-r", ROM, "--loci",
                                   "--loci-usb", "none", "--loci-usb", str(usb)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.attendre("EVT stopped")

    def attendre(self, prefixe):
        while True:
            l = self.p.stdout.readline()
            if not l:
                raise RuntimeError("émulateur arrêté")
            if l.startswith(prefixe) or l.startswith("ERR"):
                return l.strip()

    def cmd(self, c, prefixe="OK"):
        self.p.stdin.write(c + "\n")
        self.p.stdin.flush()
        l = self.attendre(prefixe)
        if l.startswith("ERR"):
            raise RuntimeError(f"{c} : {l}")
        return l

    def cycles(self):
        return int(re.search(r"cycles=(\d+)", self.cmd("regs")).group(1))

    def fin(self):
        try:
            self.p.stdin.write("quit\n"); self.p.stdin.flush()
        except Exception:
            pass
        self.p.wait(timeout=10)


def main():
    binf, lab = assembler(ICI / "lecture.s")
    usb = Path(tempfile.mkdtemp(prefix="usb-"))
    donnees = bytes((i * 7 + (i >> 8)) & 0xFF for i in range(TAILLE))
    (usb / "DONNEES.BIN").write_bytes(donnees)
    e = Emu(usb)
    try:
        e.cmd(f"load-mem {binf} 500")
        e.cmd(f"set PC {lab['debut']:X}")
        etapes = ["apres_ouverture", "apres_lecture", "apres_copie"]
        for nom in etapes + ["erreur"]:
            e.cmd(f"break {lab[nom]:X}")
        c0 = e.cycles()
        prec, vus = c0, {}
        for _ in range(len(etapes) + 1):
            e.cmd("continue")
            stop = e.attendre("EVT stopped")
            pc = int(re.search(r"pc=([0-9A-Fa-f]+)", stop).group(1), 16)
            nom = next((n for n in etapes + ["erreur"] if lab[n] == pc), None)
            c = int(re.search(r"cycles=(\d+)", stop).group(1))
            if nom is None:
                raise SystemExit(f"arrêt inattendu : {stop}")
            if nom == "erreur":
                raise SystemExit(f"erreur LOCI, errno=${e.cmd('read 3AD 2')[3:]}")
            vus[nom] = c - prec
            prec = c
            if nom == "apres_copie":
                break
        lu = b""
        for a in range(0x2000, 0x2000 + TAILLE, 0x1000):   # `read` : 4096 octets au plus par appel
            lu += bytes.fromhex(e.cmd(f"read {a:X} 1000")[3:].replace(" ", ""))
        ok = lu == donnees
        total = sum(vus.values())
        print(f"fichier de {TAILLE} octets, contenu {'conforme' if ok else 'DIFFÉRENT'} (tous les octets)")
        for nom, c in vus.items():
            print(f"  {nom:16s} {c:9d} cycles  {c / 1000:8.1f} ms à 1 MHz")
        print(f"  total            {total:9d} cycles  {total / 1000:8.1f} ms")
        return 0 if ok else 1
    finally:
        e.fin()


if __name__ == "__main__":
    sys.exit(main())
