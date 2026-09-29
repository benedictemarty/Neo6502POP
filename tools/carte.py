#!/usr/bin/env python3
"""Pilotage de la carte Neo6502 (firmware Trinity) par sonde SWD.

Principe : CHARGEUR.NEO (src/carte/chargeur.asm), lancé une fois depuis la clé,
surveille une boîte aux lettres en $EFF0. Ce script écrit un programme dans la
RAM 6502 (tableau cpuMemory du firmware) avec OpenOCD, en demande l'exécution,
attend la fin, puis relit le journal ($2000, longueur en $1FFE) et l'écran.

Règles (guide ~/Neo6502TeleStrat/docs/SONDE_SWD.md) : une seule session sur la
carte, attribuée par bmarty ; aucun arrêt de cœur (lectures et écritures mémoire
seulement) ; un seul OpenOCD à la fois. Toute commande qui touche la carte
exige l'option --carte-attribuee.

Usage :
  tools/carte.py --carte-attribuee verifier
  tools/carte.py --carte-attribuee blitbench
  tools/carte.py --carte-attribuee salle NIVEAU SALLE
  tools/carte.py --carte-attribuee ecran FICHIER.png
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_OPENOCD = Path.home() / ".local/openocd-dev/bin/openocd"
DEFAULT_ELF = Path.home() / "Neo6502Trinity/firmware/firmware.elf"

MB = 0xEFF0
PROTECTED_END = 0xFC00        # boîte aux lettres $EFF0 + chargeur $F000-$FBFF
MAGIC = b"POPL"
CMD_RUN, CMD_BUSY, CMD_DONE = 1, 2, 3
LOG_LEN, LOG = 0x1FFE, 0x2000
SCREEN_W, SCREEN_H = 320, 240


class CarteError(Exception):
    pass


def symbols(elf, nm="arm-none-eabi-nm"):
    """Adresses et tailles des symboles de l'ELF (arm-none-eabi-nm -S)."""
    out = subprocess.run([nm, "-S", str(elf)], capture_output=True, text=True, check=True).stdout
    table = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 4:
            table[parts[3]] = (int(parts[0], 16), int(parts[1], 16))
    return table


class Carte:
    def __init__(self, openocd=DEFAULT_OPENOCD, elf=DEFAULT_ELF, speed=2000,
                 runner=subprocess.run, sym=None):
        self.openocd = str(openocd)
        self.speed = speed
        self.runner = runner
        sym = sym if sym is not None else symbols(elf)
        try:
            self.cpu = sym["cpuMemory"][0]
            self.vram = sym["graphicsMemory"][0]
        except KeyError as e:
            raise CarteError(f"symbole {e} absent de l'ELF")

    # ---- OpenOCD : une session par appel, jamais d'arrêt de cœur ----------
    def ocd(self, *commands):
        args = [self.openocd, "-f", "interface/cmsis-dap.cfg", "-f", "target/rp2040.cfg",
                "-c", f"adapter speed {self.speed}", "-c", "init"]
        for c in commands:
            if re.search(r"\b(halt|reset|program|flash)\b", c):
                raise CarteError(f"commande interdite par ce script : {c}")
            args += ["-c", c]
        args += ["-c", "shutdown"]
        r = self.runner(args, capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise CarteError(f"OpenOCD a échoué :\n{r.stderr[-2000:]}")
        return r.stdout + r.stderr

    def read(self, addr, n, base=None):
        base = self.cpu if base is None else base
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lecture.bin"
            self.ocd(f"dump_image {path} {base + addr:#x} {n}")
            return path.read_bytes()

    def write_bytes(self, addr, data):
        cmds = [f"mwb {self.cpu + addr + i:#x} {b:#x}" for i, b in enumerate(data)]
        self.ocd(*cmds)

    def load_blocks(self, blocks):
        """blocks : [(adresse 6502, fichier binaire)] en une seule session."""
        for addr, path in blocks:
            size = Path(path).stat().st_size
            if addr < PROTECTED_END and addr + size > MB:
                raise CarteError(f"bloc ${addr:04X}+{size} écraserait le chargeur ($EFF0-$FBFF)")
        self.ocd(*[f"load_image {path} {self.cpu + addr:#x} bin" for addr, path in blocks])

    # ---- chargeur ------------------------------------------------------------
    def mailbox(self):
        mb = self.read(MB, 8)
        return {"magic": mb[:4], "cmd": mb[4], "addr": mb[5] | mb[6] << 8, "beat": mb[7]}

    def check_loader(self):
        a = self.mailbox()
        if a["magic"] != MAGIC:
            raise CarteError(f"signature {a['magic']!r} au lieu de {MAGIC!r} : CHARGEUR.NEO non "
                             "lancé, ou l'ELF ne correspond pas au firmware flashé")
        b = self.mailbox()
        if a["beat"] == b["beat"] and a["cmd"] != CMD_BUSY:
            raise CarteError("le chargeur ne tourne pas (battement figé)")
        return b

    def run(self, blocks, entry, timeout=300, poll=0.5):
        state = self.check_loader()
        if state["cmd"] == CMD_BUSY:
            raise CarteError("un programme est déjà en cours")
        self.load_blocks(blocks)
        self.write_bytes(LOG_LEN, bytes([0, 0x20]))           # journal vide
        self.write_bytes(MB + 5, bytes([entry & 0xFF, entry >> 8]))
        self.write_bytes(MB + 4, bytes([CMD_RUN]))
        t0 = time.monotonic()
        while True:
            cmd = self.read(MB + 4, 1)[0]
            if cmd == CMD_DONE:
                break
            if time.monotonic() - t0 > timeout:
                raise CarteError(f"programme non terminé après {timeout} s (commande = {cmd})")
            time.sleep(poll)
        return self.journal()

    def journal(self):
        n = self.read(LOG_LEN, 2)
        end = n[0] | n[1] << 8
        if not LOG <= end <= 0xEFF0:
            raise CarteError(f"longueur de journal invalide : ${end:04X}")
        return self.read(LOG, end - LOG).decode("latin-1").replace("\r", "\n")

    def screen(self):
        """Mémoire vidéo du mode 0 : 320x240 octets."""
        return self.read(0, SCREEN_W * SCREEN_H, base=self.vram)


# ---------------------------------------------------------------------------
def assemble(asm, out, replacements=()):
    src = Path(asm).read_text(encoding="utf-8")
    for a, b in replacements:
        src = src.replace(a, b, 1)
    target = Path(out) / Path(asm).name
    target.write_text(src, encoding="utf-8")
    binary = target.with_suffix(".bin")
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(binary), str(target)],
                       capture_output=True, text=True)
    if r.returncode:
        raise CarteError(r.stderr)
    return binary


def blitbench_blocks(out):
    import spike_build
    spike_build.build(out)
    return [(0x0800, assemble(ROOT / "src/spike/blitbench.asm", out))]


def room_blocks(out, level_no, scrn):
    import roomtest_build
    blocks = roomtest_build.build(out, level_no, scrn)
    return blocks + [(0x6000, assemble(ROOT / "src/room/roomtest.asm", out))]


def screen_png(vram, path, x0=0, y0=0, w=SCREEN_W, h=SCREEN_H):
    from PIL import Image
    im = Image.new("L", (w, h))
    im.putdata([255 if vram[(y0 + y) * SCREEN_W + x0 + x] else 0
                for y in range(h) for x in range(w)])
    im.save(path)


def compare_room(vram, expected):
    """Écart (pixels) entre la zone de jeu relue et l'écran attendu."""
    import roomtest_build as rb
    diff = 0
    for y, row in enumerate(expected["screen"]):
        base = (rb.SCREEN_Y0 + y) * SCREEN_W + rb.SCREEN_X0
        for x, c in enumerate(row):
            diff += (vram[base + x] != 0) != (c == "1")
    return diff


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carte-attribuee", action="store_true",
                    help="confirme que bmarty a attribué la carte à ce projet")
    ap.add_argument("--openocd", default=os.environ.get("OPENOCD", str(DEFAULT_OPENOCD)))
    ap.add_argument("--elf", default=os.environ.get("TRINITY_ELF", str(DEFAULT_ELF)))
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/carte_swd")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verifier")
    sub.add_parser("blitbench")
    s = sub.add_parser("salle")
    s.add_argument("level", type=int)
    s.add_argument("scrn", type=int)
    e = sub.add_parser("ecran")
    e.add_argument("png", type=Path)
    args = ap.parse_args(argv)
    if not args.carte_attribuee:
        print("Refusé : la carte est partagée. Relancer avec --carte-attribuee "
              "une fois que bmarty l'a attribuée à ce projet.", file=sys.stderr)
        return 3
    sys.path.insert(0, str(HERE))
    carte = Carte(args.openocd, args.elf)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.cmd == "verifier":
        st = carte.check_loader()
        print(f"chargeur actif (commande {st['cmd']}, battement {st['beat']}), "
              f"cpuMemory = {carte.cpu:#x}")
    elif args.cmd == "blitbench":
        print(carte.run(blitbench_blocks(args.out), 0x0800), end="")
    elif args.cmd == "salle":
        blocks = room_blocks(args.out, args.level, args.scrn)
        print(carte.run(blocks, 0x6000), end="")
        vram = carte.screen()
        screen_png(vram, args.out / f"carte_L{args.level:02d}_S{args.scrn:02d}.png")
        exp = json.loads((args.out / "expected.json").read_text())
        print("pixels différents (zone de jeu, écran de la carte) :", compare_room(vram, exp))
    elif args.cmd == "ecran":
        screen_png(carte.screen(), args.png)
        print(args.png)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CarteError as err:
        print(f"erreur : {err}", file=sys.stderr)
        sys.exit(1)
