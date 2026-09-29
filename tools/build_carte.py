#!/usr/bin/env python3
"""Prépare les fichiers de la clé USB de la carte.

Usage : tools/build_carte.py [-o DOSSIER]     (défaut build/carte)

Produit :
  BLITBENCH.NEO + BANKnn.BIN     prototype de rendu (lancé en $800), banques qu'il installe
  CHARGEUR.NEO                   chargeur résident piloté par sonde SWD (tools/carte.py)
  RDUNnn.BIN, RPALnn.BIN         banques du rendu de salle (donjon, palais)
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


def build(out, neo_flag=0):
    work = out.parent / (out.name + "_work")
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
    neo = out / "BLITBENCH.NEO"
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(neo), f"800:{raw}",
                    "--exec", "800"], check=True)
    for bank in sorted((work / "storage").glob("BANK*.BIN")):
        shutil.copy(bank, out / bank.name)
    # chargeur SWD
    lsrc = (ROOT / "src/carte/chargeur.asm")
    lraw = work / "chargeur.bin"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(lraw), str(lsrc)],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(out / "CHARGEUR.NEO"),
                    f"f000:{lraw}", "--exec", "f000"], check=True)
    # banques du rendu de salle : niveau 1 (donjon) et niveau 4 (palais)
    import roomtest_build
    for level_no in (1, 4):
        rdir = work / f"room{level_no}"
        roomtest_build.build(rdir, level_no, 1)
        for bank in sorted((rdir / "storage").glob("R*.BIN")):
            shutil.copy(bank, out / bank.name)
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
