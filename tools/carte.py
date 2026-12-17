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
  tools/carte.py --carte-attribuee deposer           # jeu et banc -> dossier POP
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

KEY_DIR = "POP"               # dossier de la clé USB réservé à ce projet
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
            addr, size = int(parts[0], 16), int(parts[1], 16)
            table.setdefault(parts[3], (addr, size))
            table[f"{parts[3]}#{size:x}"] = (addr, size)     # homonymes distingués par la taille
    return table


class Carte:
    def __init__(self, openocd=DEFAULT_OPENOCD, elf=DEFAULT_ELF, speed=2000,
                 runner=subprocess.run, sym=None):
        self.openocd = str(openocd)
        self.speed = speed
        self.runner = runner
        sym = sym if sym is not None else symbols(elf)
        self.sym = sym
        try:
            self.cpu = sym["cpuMemory"][0]
            self.vram = sym["graphicsMemory"][0]
        except KeyError as e:
            raise CarteError(f"symbole {e} absent de l'ELF")

    # ---- OpenOCD : une session par appel, jamais d'arrêt de cœur ----------
    def ocd(self, *commands):
        # cœur 0 seulement : s'attacher au cœur 1 perturbe l'encodeur vidéo (neopilot.sh, T-71)
        args = [self.openocd, "-f", "interface/cmsis-dap.cfg", "-c", "set USE_CORE 0",
                "-f", "target/rp2040.cfg", "-c", f"adapter speed {self.speed}", "-c", "init"]
        for c in commands:
            if re.search(r"\b(halt|reset|program|flash)\b", c) and not c.startswith(("set t ", "write_memory", "sleep")):
                raise CarteError(f"commande interdite par ce script : {c}")
            args += ["-c", c]
        args += ["-c", "shutdown"]
        r = self.runner(args, capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise CarteError(f"OpenOCD a échoué :\n{r.stderr[-2000:]}")
        return r.stdout + r.stderr

    def script(self, tcl, timeout=300):
        """Session OpenOCD unique exécutant un script Tcl (cœur 0 seulement, rien d'arrêté)."""
        for word in ("halt", "reset", "program", "flash "):
            if re.search(rf"\b{word.strip()}\b", tcl):
                raise CarteError(f"commande interdite dans le script : {word}")
        with tempfile.NamedTemporaryFile("w", suffix=".tcl", delete=False) as f:
            f.write("init\n" + tcl + "\nshutdown\n")
        try:
            r = self.runner([self.openocd, "-f", "interface/cmsis-dap.cfg", "-c", "set USE_CORE 0",
                             "-f", "target/rp2040.cfg", "-c", f"adapter speed {self.speed}",
                             "-f", f.name], capture_output=True, text=True, timeout=timeout)
        finally:
            os.unlink(f.name)
        log = r.stdout + r.stderr
        errors = [l for l in log.splitlines() if "rror" in l and "Polling" not in l]
        if r.returncode or errors:
            raise CarteError("OpenOCD : " + " / ".join(errors or [log[-500:]]))
        return log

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

    # ---- sécurité : l'ELF doit être le firmware de la carte -------------------
    def same_firmware(self, elf):
        """Compare la bannière (.rodata) et 256 octets de FISDebugUploadPoll lus dans la flash
        de la carte à ceux de l'ELF (règle de neotests.py, incident Trinity du 2026-09-30)."""
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", "--only-section=.rodata", str(elf),
                            f"{tmp}/ro.bin"], check=True)
            subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", "--only-section=.text", str(elf),
                            f"{tmp}/tx.bin"], check=True)
            head = subprocess.run(["arm-none-eabi-objdump", "-h", str(elf)], capture_output=True,
                                  text=True, check=True).stdout.split()
            ro = int(head[head.index(".rodata") + 2], 16)
            tx = int(head[head.index(".text") + 2], 16)
            rodata = Path(f"{tmp}/ro.bin").read_bytes()
            text = Path(f"{tmp}/tx.bin").read_bytes()
            k = rodata.find(b"Trinity Firmware: v")
            fn = self.sym["_Z18FISDebugUploadPollv"][0] & ~1
            want = [(ro + k, rodata[k:k + 32]), (fn, text[fn - tx:fn - tx + 256])]
            self.script("\n".join(f"dump_image {tmp}/b{i}.bin {a:#x} {len(b)}"
                                  for i, (a, b) in enumerate(want)))
            ok = all(Path(f"{tmp}/b{i}.bin").exists() and Path(f"{tmp}/b{i}.bin").read_bytes() == b
                     for i, (_, b) in enumerate(want))
        banner = rodata[k:k + 30].split(b"\r")[0].decode(errors="replace")
        if not ok:
            raise CarteError(f"l'ELF ({banner}) n'est pas le firmware de la carte : rien n'est écrit")
        return banner

    # ---- dépôt de fichiers sur la clé (Trinity T-98, diagUp*) ----------------
    def deposit(self, files, directory=""):
        """Copie des fichiers sur la clé USB de la carte, puis les relit pour comparer."""
        up = {k: self.sym[k][0] for k in ("diagUpCmd", "diagUpLen", "diagUpStatus", "diagUpBuffer")}
        chunk = 8192
        tcl = ["proc cmd {n} { mww %d $n; set k 0; while {[read_memory %d 32 1] != 0} { sleep 10; incr k;"
               " if {$k > 1000} { error \"délai : commande $n\" } }; set e [read_memory %d 32 1];"
               " if {$e != 0} { error \"commande $n : FatFs $e\" } }"
               % (up["diagUpCmd"], up["diagUpCmd"], up["diagUpStatus"]),
               "proc nom {buf texte} { set o {}; foreach c [split $texte \"\"] { lappend o [scan $c %c] };"
               " lappend o 0; write_memory $buf 8 $o }",
               "cmd 7", "set buf [read_memory %d 32 1]" % up["diagUpBuffer"]]
        if directory:
            tcl += [f"nom $buf /{directory}", "cmd 6"]
        prefix = f"/{directory}/" if directory else "/"
        with tempfile.TemporaryDirectory() as tmp:
            for k, f in enumerate(files):
                data = Path(f).read_bytes()
                name = prefix + Path(f).name
                tcl += [f"nom $buf {name}", "cmd 1"]
                for i in range(0, len(data), chunk):
                    part = Path(tmp) / f"f{k}_{i}.bin"
                    part.write_bytes(data[i:i + chunk])
                    tcl += [f"load_image {part} $buf bin", f"mww {up['diagUpLen']} {len(data[i:i + chunk])}",
                            "cmd 2"]
                tcl += ["cmd 3"]
                for i in range(0, len(data) + 1, chunk):
                    tcl += [f"nom $buf {name}", f"mww {up['diagUpLen']} {i}", "cmd 4",
                            f"set n [read_memory {up['diagUpLen']} 32 1]",
                            f"if {{$n > 0}} {{ dump_image {tmp}/r{k}_{i}.bin $buf $n }}"]
            tcl += ["cmd 5"]
            self.script("\n".join(tcl), timeout=600)
            bad = []
            for k, f in enumerate(files):
                data = Path(f).read_bytes()
                back = b"".join(Path(f"{tmp}/r{k}_{i}.bin").read_bytes()
                                for i in range(0, len(data) + 1, chunk)
                                if Path(f"{tmp}/r{k}_{i}.bin").exists())
                if back != data:
                    bad.append(Path(f).name)
        if bad:
            raise CarteError(f"relecture différente : {', '.join(bad)}")
        return len(files)

    # ---- lancement depuis NeoDOS ---------------------------------------------
    def launch(self, command, wait=300):
        """Tape COMMAND à l'invite NeoDOS ; journal complet quand sa longueur ne bouge plus 1,5 s."""
        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / "journal.bin"
            tcl = [self._typing_tcl("CLS"), "sleep 500",
                   f"write_memory {self.cpu + LOG_LEN:#x} 8 {{0 0}}",
                   self._typing_tcl(command),
                   "set p -1; set n 0; set t0 [clock milliseconds]",
                   f"while {{[clock milliseconds] - $t0 < {wait * 1000}}} {{",
                   f"  set l [read_memory {self.cpu + LOG_LEN:#x} 16 1]",
                   "  if {$l == $p && $l >= 0x2000} { incr n; if {$n >= 6} break } else { set n 0 }",
                   "  set p $l; sleep 250 }",
                   f"set l [read_memory {self.cpu + LOG_LEN:#x} 16 1]",
                   f"if {{$l > 0x2000}} {{ dump_image {dump} [expr {{{self.cpu:#x} + 0x2000}}] [expr {{$l - 0x2000}}] }}"]
            self.script("\n".join(tcl), timeout=wait + 120)
            return dump.read_bytes().decode("latin-1").replace("\x0c", "").replace("\r", "\n") \
                if dump.exists() else ""

    def _typing_tcl(self, text):
        queue = self.sym.get("_ZL5queue#41")
        tail = self.sym.get("_ZL9queueTail")
        if not queue or not tail:
            raise CarteError("file clavier introuvable dans l'ELF")
        lines = ["proc touche {c} { set t [read_memory %d 8 1]; write_memory [expr {%d + $t}] 8 [list $c];"
                 " write_memory %d 8 [list [expr {($t + 1) & 63}]]; sleep 40 }" % (tail[0], queue[0], tail[0])]
        return "\n".join(lines + [f"touche {ord(c)}" for c in text] + ["touche 13"])

    def type_text(self, text, enter=True):
        """Tape au clavier du Neo : file de touches du firmware (keyboard.cpp, queue/queueTail),
        comme firmware/scripts/neopilot.sh de Trinity. 40 ms entre deux touches."""
        queue = self.sym.get("_ZL5queue#41")
        tail = self.sym.get("_ZL9queueTail")
        if not queue or not tail:
            raise CarteError("file clavier introuvable dans l'ELF (_ZL5queue de 65 octets, _ZL9queueTail)")
        codes = [ord(ch) for ch in text] + ([13] if enter else [])
        cmds = []
        for code in codes:
            cmds += [f"set t [read_memory {tail[0]:#x} 8 1]",
                     f"write_memory [expr {{{queue[0]:#x} + $t}}] 8 [list {code}]",
                     f"write_memory {tail[0]:#x} 8 [list [expr {{($t + 1) & 63}}]]",
                     "sleep 40"]
        self.ocd(*cmds)

    def screen_mode1(self, page=0):
        """Mode 1 (720x350, 1 bit/pixel, 90 octets par ligne) -> lignes de pixels."""
        raw = self.read(page * 31500, 31500, base=self.vram)
        return [[(raw[y * 90 + x // 8] >> (7 - x % 8)) & 1 for x in range(720)] for y in range(350)]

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


def deposit_files(game_dir, bench_dir, build_game=None):
    """Fichiers à déposer sur la clé : le jeu et ses programmes, puis le banc de lecture."""
    import banc
    if build_game is None:
        import build_carte
        build_game = build_carte.build
    build_game(game_dir)
    banc.build(bench_dir)
    bench = [bench_dir / n for n in ("BANC.NEO", *banc.FILES)]
    return sorted(p for p in Path(game_dir).iterdir() if p.is_file()) + bench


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
    sub.add_parser("firmware")
    sub.add_parser("deposer")
    la = sub.add_parser("lancer")
    la.add_argument("nom")
    la.add_argument("--attente", type=int, default=120)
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
    # toute commande qui écrit sur la carte exige d'abord le bon firmware
    banner = carte.same_firmware(args.elf)
    print(f"firmware de la carte : {banner} (identique à l'ELF)")
    if args.cmd == "firmware":
        return 0
    if args.cmd == "deposer":
        files = deposit_files(ROOT / "build/carte", ROOT / "build/banc")
        n = carte.deposit(files, directory=KEY_DIR)
        print(f"{n} fichiers déposés dans \\{KEY_DIR} et relus à l'identique")
        return 0
    if args.cmd == "lancer":
        print(carte.launch(f"CD \\{KEY_DIR}", wait=5) and "", end="")
        print(carte.launch(args.nom, wait=args.attente), end="")
        return 0
    if args.cmd == "salle":
        import build_carte
        import roomtest_run
        name = build_carte.room_neo(args.level, args.scrn)[:-4]
        carte.launch(f"CD \\{KEY_DIR}", wait=5)
        print(carte.launch(name, wait=300), end="")
        mem = bytearray(0x10000)
        mem[0xAC00:0xB700] = carte.read(0xAC00, 0xB00)
        mem[roomtest_build.PACKED:roomtest_build.PACKED + 192 * 35] = carte.read(roomtest_build.PACKED, 192 * 35)
        from popdata import asmbin
        sym = {}
        for mod in roomtest_run.roomtest_build.MODULES:
            sym.update(asmbin.load(mod).symbols)
        work = ROOT / "build/carte_work" / f"room{args.level}_{args.scrn}"
        exp = json.loads((work / "expected.json").read_text())
        lists = roomtest_run.read_lists(mem, sym)
        scr = roomtest_run.read_screen(mem)
        same = {k: lists[k] == exp[k] for k in ("back", "mid", "fore")}
        diff = sum(a != b for ra, rb in zip(scr, exp["screen"]) for a, b in zip(ra, rb))
        from PIL import Image
        im = Image.new("L", (280, 192))
        im.putdata([255 if c == "1" else 0 for row in scr for c in row])
        png = args.out / f"carte_L{args.level:02d}_S{args.scrn:02d}.png"
        im.resize((560, 384), Image.NEAREST).save(png)
        print("listes identiques :", same, "/ pixels différents :", diff, "/", png)
        return 0 if all(same.values()) and diff == 0 else 1
    if args.cmd == "verifier":
        st = carte.check_loader()
        print(f"chargeur actif (commande {st['cmd']}, battement {st['beat']}), "
              f"cpuMemory = {carte.cpu:#x}")
    elif args.cmd == "blitbench":
        print(carte.run(blitbench_blocks(args.out), 0x0800), end="")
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
