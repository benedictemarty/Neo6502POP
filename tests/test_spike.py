"""Tests du spike de rendu US-006 (src/spike/blitbench.asm)."""
import json
import re
import shutil
import subprocess
import sys

import pytest

import build_carte
import run_neo
import spike_build

ROOT = spike_build.Path(__file__).resolve().parent.parent
NEO = run_neo.neo_binary()
needs_neo = pytest.mark.skipif(NEO is None or shutil.which("64tass") is None,
                               reason="émulateur Trinity (neo) ou 64tass absent")


def test_fletcher_matches_firmware_blank_bank():
    # Doc 1,26 : une banque jamais écrite lit $FF, s1 = $E000
    s1, _ = spike_build.fletcher(b"\xff" * 8192)
    assert s1 == 0xE000


def test_fletcher_small():
    assert spike_build.fletcher(bytes([1, 2, 3])) == (6, 1 + 3 + 6)


def test_expected_readback_mirror_symmetry(tmp_path):
    exp = spike_build.build(tmp_path)
    by = {(e["image"], e["mirrored"]): e for e in exp}
    a, b = by[(15, False)], by[(15, True)]
    assert a["count"] == b["count"] and a["sumy"] == b["sumy"]
    assert a["sumx"] != b["sumx"]


def test_build_outputs(tmp_path):
    spike_build.build(tmp_path)
    banks = sorted((tmp_path / "storage").glob("BANK*.BIN"))
    assert banks and all(b.stat().st_size == 8192 for b in banks)
    inc = (tmp_path / "spike_data.inc").read_text()
    assert f"NBANKS = {len(banks)}" in inc and "NTESTS = 6" in inc


def test_mkneo_header(tmp_path):
    raw = tmp_path / "p.bin"
    raw.write_bytes(b"\xea\x60")
    out = tmp_path / "P.NEO"
    subprocess.run([sys.executable, str(ROOT / "tools/mkneo.py"), str(out), f"800:{raw}",
                    "--exec", "800"], check=True)
    d = out.read_bytes()
    assert d[:4] == b"\x03NEO" and d[6:8] == b"\x00\x08"
    assert d[8:14] == bytes([0, 0x00, 0x08, 2, 0, 0]) and d[14:] == b"\xea\x60"


@pytest.fixture(scope="module")
def journal(tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    out = tmp_path_factory.mktemp("spike")
    spike_build.build(out)
    first = run_neo.run(ROOT / "src/spike/blitbench.asm", out, NEO)
    second = run_neo.run(ROOT / "src/spike/blitbench.asm", out, NEO)
    return first, second, json.loads((out / "expected.json").read_text())


@needs_neo
def test_banks_written_then_skipped(journal):
    first, second, _ = journal
    assert re.findall(r"^B\w\w W 00$", first, re.M)
    assert not re.search(r"^B\w\w W", second, re.M)
    assert re.findall(r"^B\w\w =$", second, re.M)


@needs_neo
def test_blit_from_flash_matches_expected_pixels(journal):
    first, _, expected = journal
    lines = re.findall(r"^T(\w\w) (\w\w) (\w{4}) (\w{4}) (\w{4})$", first, re.M)
    assert len(lines) == len(expected)
    for (n, err, cnt, sx, sy), exp in zip(lines, expected):
        assert err == "00", f"test {n} : erreur blitter {err}"
        assert (int(cnt, 16), int(sx, 16), int(sy, 16)) == \
            (exp["count"], exp["sumx"], exp["sumy"]), f"test {n}"


@needs_neo
def test_modes_and_end(journal):
    first, _, _ = journal
    modes = re.findall(r"^M(\w\w) (\w\w) (\w\w) ", first, re.M)
    assert [m for m, _, _ in modes] == ["00", "01", "02"]
    assert all(e == "00" and c == "00" for _, e, c in modes), modes
    assert first.rstrip().endswith("FIN")


@needs_neo
def test_neo_package_runs_in_emulator(tmp_path):
    out = tmp_path / "carte"
    build_carte.build(out, neo_flag=1)
    run = tmp_path / "run"
    (run / "storage").mkdir(parents=True)
    for f in out.iterdir():
        shutil.copy(f, run / "storage" / f.name)
    shutil.copy(out / "BLITBENCH.NEO", run / "BLITBENCH.NEO")
    subprocess.run([str(NEO), "BLITBENCH.NEO"], cwd=run, timeout=120,
                   env={**__import__("os").environ, "NEO_NO_HOST_INPUT": "1"},
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    mem = (run / "memory.dump").read_bytes()
    end = mem[0x1FFE] | mem[0x1FFF] << 8
    assert mem[0x2000:end].decode("latin-1").rstrip().endswith("FIN")
