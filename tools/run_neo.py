#!/usr/bin/env python3
"""Assemble un programme 64tass et l'exécute dans l'émulateur neo (firmware Trinity).

Usage : tools/run_neo.py [--neo CHEMIN] [-o DOSSIER] PROGRAMME.asm

Le programme doit suivre la convention des tests d'API de Trinity : `NEO = 0` en
tête (remplacé par 1, fin par jmp $FFFF) et un journal en RAM $2000.., dont la
longueur est en $1FFE. Le journal est affiché et écrit dans DOSSIER/journal.txt.
Les fichiers de DOSSIER/storage sont visibles du programme (3,2).
Émulateur : --neo, sinon $NEO_BIN, sinon ~/Neo6502Trinity/bin/neo.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_NEO = Path.home() / "Neo6502Trinity/bin/neo"


def neo_binary(explicit=None):
    path = Path(explicit or os.environ.get("NEO_BIN") or DEFAULT_NEO)
    return path if path.is_file() and os.access(path, os.X_OK) else None


def run(asm, out, neo, timeout=None):
    # la vitesse de l'émulateur varie beaucoup avec la charge de la machine (5 à 70 s mesurés)
    timeout = timeout or int(os.environ.get("NEO_TIMEOUT", "600"))
    out.mkdir(parents=True, exist_ok=True)
    (out / "storage").mkdir(exist_ok=True)
    src = asm.read_text(encoding="utf-8")
    src, n = re.subn(r"^NEO = 0", "NEO = 1", src, count=1, flags=re.M)
    if not n:
        raise SystemExit(f"{asm}: ligne « NEO = 0 » absente")
    built = out / asm.name
    built.write_text(src, encoding="utf-8")
    for inc in asm.parent.glob("*.inc"):          # includes voisins, sauf s'ils sont générés dans out
        if not (out / inc.name).exists():
            shutil.copy(inc, out / inc.name)
    binary = out / (asm.stem + ".neo6502")
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(binary),
                        "-L", str(out / (asm.stem + ".lst")), str(built)],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"échec 64tass :\n{r.stderr}")
    dump = out / "memory.dump"
    if dump.exists():
        dump.unlink()
    env = dict(os.environ, NEO_NO_HOST_INPUT="1")
    try:
        subprocess.run([str(neo), f"{binary.name}@800", "run@800"], cwd=out, env=env,
                       stdout=open(out / "neo.log", "w"), stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"émulateur arrêté après {timeout} s (NEO_TIMEOUT pour allonger)")
    if not dump.exists():
        raise SystemExit("l'émulateur n'a pas produit memory.dump (programme non terminé ?)")
    mem = dump.read_bytes()
    end = mem[0x1FFE] | mem[0x1FFF] << 8
    journal = mem[0x2000:end].decode("latin-1").replace("\x0c", "").replace("\r", "\n")
    (out / "journal.txt").write_text(journal)
    return journal


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("program", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("build/run"))
    ap.add_argument("--neo")
    args = ap.parse_args(argv)
    neo = neo_binary(args.neo)
    if neo is None:
        print("émulateur neo introuvable (--neo ou NEO_BIN)", file=sys.stderr)
        return 2
    print(run(args.program, args.out, neo), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
