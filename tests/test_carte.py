"""Chargeur SWD (src/carte/chargeur.asm) et pilotage de la carte (tools/carte.py).

La carte n'est jamais utilisée ici : le chargeur est vérifié dans l'émulateur,
et carte.py face à un OpenOCD simulé en mémoire.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import carte
import run_neo

ROOT = Path(__file__).resolve().parent.parent
NEO = run_neo.neo_binary()
needs_neo = pytest.mark.skipif(NEO is None or shutil.which("64tass") is None,
                               reason="émulateur Trinity (neo) ou 64tass absent")


# ---------------------------------------------------------------------------
# Chargeur dans l'émulateur : boîte aux lettres préremplie (commande 1)
# ---------------------------------------------------------------------------

def run_with_loader(tmp_path, blocks, entry, storage_files=()):
    loader = carte.assemble(ROOT / "src/carte/chargeur.asm", tmp_path, [("NEO = 0", "NEO = 1")])
    mb = tmp_path / "mailbox.bin"
    mb.write_bytes(bytes([1, entry & 0xFF, entry >> 8]))        # $EFF4..$EFF6
    neo = tmp_path / "TEST.NEO"
    args = [f"{a:x}:{p}" for a, p in blocks] + [f"eff4:{mb}", f"f000:{loader}"]
    subprocess.run([sys.executable, str(ROOT / "tools/mkneo.py"), str(neo), *args,
                    "--exec", "f000"], check=True)
    (tmp_path / "storage").mkdir(exist_ok=True)
    for f in storage_files:
        shutil.copy(f, tmp_path / "storage" / Path(f).name)
    subprocess.run([str(NEO), neo.name], cwd=tmp_path, timeout=600,
                   env={**__import__("os").environ, "NEO_NO_HOST_INPUT": "1"},
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return (tmp_path / "memory.dump").read_bytes()


def journal(mem):
    end = mem[0x1FFE] | mem[0x1FFF] << 8
    return mem[0x2000:end].decode("latin-1").replace("\r", "\n")


@needs_neo
def test_loader_runs_blitbench(tmp_path):
    blocks = carte.blitbench_blocks(tmp_path / "bb")
    mem = run_with_loader(tmp_path, blocks, 0x0800,
                          sorted((tmp_path / "bb/storage").glob("*.BIN")))
    assert mem[0xEFF0:0xEFF4] == b"POPL"
    assert mem[0xEFF4] == carte.CMD_DONE
    assert journal(mem).rstrip().endswith("FIN")


@needs_neo
def test_loader_runs_room_and_returns(tmp_path):
    blocks = carte.room_blocks(tmp_path / "rt", 1, 7)
    mem = run_with_loader(tmp_path, blocks, 0x6000,
                          sorted((tmp_path / "rt/storage").glob("*.BIN")))
    assert mem[0xEFF4] == carte.CMD_DONE
    j = journal(mem)
    assert "\nE00 00\n" in j and j.rstrip().endswith("FIN")


# ---------------------------------------------------------------------------
# carte.py face à un OpenOCD simulé
# ---------------------------------------------------------------------------

CPU, VRAM = 0x2000DFA8, 0x20026B54


class FakeBoard:
    """Mémoire du RP2040 simulée ; « exécute » un programme quand la commande vaut 1."""

    def __init__(self, loader=True):
        self.mem = {}
        self.calls = []
        if loader:
            self.put(CPU + 0xEFF0, b"POPL\x00\x00\x00\x00")
        self.beat = 0

    def put(self, addr, data):
        for i, b in enumerate(data):
            self.mem[addr + i] = b

    def get(self, addr, n):
        return bytes(self.mem.get(addr + i, 0) for i in range(n))

    def __call__(self, args, capture_output=True, text=True, timeout=None):
        cmds = [args[i + 1] for i, a in enumerate(args) if a == "-c"]
        self.calls.append(cmds)
        self.beat = (self.beat + 1) & 0xFF
        self.put(CPU + 0xEFF7, bytes([self.beat]))
        for c in cmds:
            if m := re.fullmatch(r"dump_image (\S+) (0x[0-9a-f]+) (\d+)", c):
                Path(m[1]).write_bytes(self.get(int(m[2], 16), int(m[3])))
            elif m := re.fullmatch(r"load_image (\S+) (0x[0-9a-f]+) bin", c):
                self.put(int(m[2], 16), Path(m[1]).read_bytes())
            elif m := re.fullmatch(r"mwb (0x[0-9a-f]+) (0x[0-9a-f]+)", c):
                self.put(int(m[1], 16), bytes([int(m[2], 16)]))
        if self.get(CPU + 0xEFF4, 1)[0] == 1:                 # le « 6502 » exécute
            text_ = b"OK\rFIN\r"
            self.put(CPU + 0x2000, text_)
            end = 0x2000 + len(text_)
            self.put(CPU + 0x1FFE, bytes([end & 0xFF, end >> 8]))
            self.put(CPU + 0xEFF4, bytes([3]))
        return subprocess.CompletedProcess(args, 0, "", "")


def make(board):
    return carte.Carte("openocd", "firmware.elf", runner=board,
                       sym={"cpuMemory": (CPU, 0x10000), "graphicsMemory": (VRAM, 76800)})


def test_run_flow_and_journal(tmp_path):
    board = FakeBoard()
    prog = tmp_path / "p.bin"
    prog.write_bytes(b"\x60")
    out = make(board).run([(0x0800, prog)], 0x0800, poll=0)
    assert out == "OK\nFIN\n"
    assert board.get(CPU + 0x0800, 1) == b"\x60"
    assert board.get(CPU + 0xEFF5, 2) == b"\x00\x08"


def test_never_halts_or_resets(tmp_path):
    board = FakeBoard()
    prog = tmp_path / "p.bin"
    prog.write_bytes(b"\x60")
    make(board).run([(0x0800, prog)], 0x0800, poll=0)
    flat = " ".join(c for call in board.calls for c in call)
    assert not re.search(r"\b(halt|reset|program)\b", flat)
    assert all(call[0] == "set USE_CORE 0" and call[1].startswith("adapter speed")
               and call[-1] == "shutdown" for call in board.calls)


def test_forbidden_command_rejected():
    with pytest.raises(carte.CarteError):
        make(FakeBoard()).ocd("halt")


def test_wrong_magic_detected():
    with pytest.raises(carte.CarteError, match="signature"):
        make(FakeBoard(loader=False)).check_loader()


def test_protected_region(tmp_path):
    big = tmp_path / "big.bin"
    big.write_bytes(bytes(0x100))
    with pytest.raises(carte.CarteError, match="chargeur"):
        make(FakeBoard()).load_blocks([(0xEF80, big)])
    make(FakeBoard()).load_blocks([(0xD000, big)])      # autorisé


def test_room_comparison_counts_pixels():
    exp = {"screen": ["1" + "0" * 279] + ["0" * 280] * 191}
    vram = bytearray(320 * 240)
    import roomtest_build as rb
    assert carte.compare_room(vram, exp) == 1
    vram[rb.SCREEN_Y0 * 320 + rb.SCREEN_X0] = 15
    assert carte.compare_room(vram, exp) == 0


def test_cli_refuses_without_attribution(capsys):
    assert carte.main(["verifier"]) == 3
    assert "partagée" in capsys.readouterr().err


def test_script_rejects_forbidden_words():
    with pytest.raises(carte.CarteError, match="interdite"):
        make(FakeBoard()).script("reset run")


def test_typing_tcl_uses_keyboard_queue():
    c = carte.Carte("openocd", "firmware.elf", runner=FakeBoard(),
                    sym={"cpuMemory": (CPU, 0x10000), "graphicsMemory": (VRAM, 76800),
                         "_ZL5queue#41": (0x20009CB8, 0x41), "_ZL9queueTail": (0x20039DBD, 1)})
    tcl = c._typing_tcl("DIR")
    assert "touche 68" in tcl and "touche 73" in tcl and tcl.rstrip().endswith("touche 13")
    assert "& 63" in tcl


def test_room_neo_names_are_8_3():
    import build_carte
    for level_no, scrn in build_carte.ROOM_TESTS:
        base = build_carte.room_neo(level_no, scrn)[:-4]
        assert len(base) <= 8


def test_cli_requires_attribution_for_deposit(capsys):
    assert carte.main(["deposer"]) == 3


@pytest.mark.skipif(shutil.which("64tass") is None, reason="64tass absent")
def test_key_package_contains_playable_game(tmp_path):
    import build_carte
    build_carte.build(tmp_path / "carte")
    assert (tmp_path / "carte/POP.NEO").stat().st_size > 0
    assert (tmp_path / "carte/KIDGFX.BIN").stat().st_size > 0
    # tout ce que le jeu lit sur la clé est dans le paquet, banques comprises
    import roomtest_build
    storage = tmp_path / "carte_work/play/storage"
    assert (tmp_path / "carte/POP.BNK").stat().st_size > 0
    for f in storage.iterdir():
        assert (tmp_path / "carte" / f.name).read_bytes() == f.read_bytes()
    assert set(roomtest_build.read_bank(tmp_path / "carte/POP.BNK")) >= set(roomtest_build.PLAYABLE_LEVELS)
    # variante carte : pas de sortie réservée à l'émulateur
    for name in ("jeu/roomtest.asm", "titre.asm"):
        src = (tmp_path / "carte_work/play" / name).read_text(encoding="utf-8")
        assert "\nNEO = 0\n" in src
    assert {"POP.NEO", "JEU.NEO", "TITRE.BIN"} <= {f.name for f in (tmp_path / "carte").iterdir()}


def test_deposit_includes_the_bench(tmp_path):
    files = carte.deposit_files(tmp_path / "carte", tmp_path / "banc", build_game=lambda out: (
        out.mkdir(parents=True), (out / "POP.NEO").write_bytes(b"x")))
    names = {f.name for f in files}
    assert names == {"POP.NEO", "BANC.NEO", "BANC32.BIN", "BANC4.BIN", "BANC1.BIN"}
