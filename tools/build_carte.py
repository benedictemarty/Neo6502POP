#!/usr/bin/env python3
"""Prépare les fichiers de la clé USB de la carte.

Usage : tools/build_carte.py [-o DOSSIER]     (défaut build/carte)

Produit :
  BLITBNCH.NEO + CHTAB1.BIN      prototype de rendu (lancé en $800) et ses images
  S0105.NEO, S0402.NEO           rendu de salle (niveau 1 salle 5, niveau 4 salle 2), lancé en $6000
  POP.NEO, TITRE.BIN             écran titre, menu et réglages ; il lance le jeu
  JEU.NEO, KIDGFX.BIN, POP.BNK   jeu jouable (depuis le niveau 1), au clavier ou à la manette
  CHARGEUR.NEO                   chargeur résident piloté par sonde SWD (tools/carte.py)
  BGDUN.BIN, BGPAL.BIN           images du décor pour le rendu de salle (donjon, palais)
Aucun programme n'écrit dans la mémoire flash de la carte (ADR-004).
Copier le contenu du dossier à la racine de la clé USB (voir docs/CARTE.md).
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import spike_build  # noqa: E402


ROOM_TESTS = [(1, 5), (4, 2)]


def room_neo(level_no, scrn):
    return f"S{level_no:02d}{scrn:02d}.NEO"


def build(out, neo_flag=0):
    work = out.parent / (out.name + "_work")
    for d in (work, out):                     # pas de fichiers périmés dans le paquet
        if d.exists():
            shutil.rmtree(d)
    spike_build.build(work)
    src = (ROOT / "src/spike/blitbench.asm").read_text(encoding="utf-8")
    src = src.replace("NEO = 0", f"NEO = {neo_flag}", 1)
    (work / "blitbench.asm").write_text(src, encoding="utf-8")
    raw = work / "blitbench.bin"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(raw),
                        str(work / "blitbench.asm")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    out.mkdir(parents=True, exist_ok=True)
    neo = out / "BLITBNCH.NEO"                # 8.3 : NeoDOS lance par le nom court
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(neo), f"800:{raw}",
                    "--exec", "800"], check=True)
    for f in sorted((work / "storage").glob("*.BIN")):
        shutil.copy(f, out / f.name)
    # chargeur SWD
    lsrc = (ROOT / "src/carte/chargeur.asm")
    lraw = work / "chargeur.bin"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(lraw), str(lsrc)],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(out / "CHARGEUR.NEO"),
                    f"f000:{lraw}", "--exec", "f000"], check=True)
    # rendu de salle : niveau 1 salle 5 (donjon), niveau 4 salle 2 (palais)
    import carte
    for level_no, scrn in ROOM_TESTS:
        rdir = work / f"room{level_no}_{scrn}"
        blocks = carte.room_blocks(rdir, level_no, scrn)
        args = [f"{a:x}:{p}" for a, p in blocks]
        subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(out / room_neo(level_no, scrn)),
                        *args, "--exec", "6000"], check=True)
        for f in sorted((rdir / "storage").glob("*.BIN")):
            shutil.copy(f, out / f.name)
    # écran titre (US-095) et jeu jouable (US-040), variantes pour la carte
    import titre_build
    pdir = work / "play"
    titre_build.package(pdir, emulator=False)
    for f in sorted((pdir / "storage").iterdir()):     # programmes, images et banques
        shutil.copy(f, out / f.name)
    return neo


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/carte")
    args = ap.parse_args(argv)
    neo = build(args.out)
    print(f"{args.out} : " + ", ".join(sorted(p.name for p in args.out.iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
