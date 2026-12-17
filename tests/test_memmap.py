"""Carte mémoire unique (US-057)."""
import pytest

import memoire
import roomtest_run
import run_neo
from popdata import audit, memmap


def test_zones_do_not_overlap():
    assert memmap.overlaps([(z.name, z.start, z.end - z.start) for z in memmap.ZONES]) == []


def test_overlap_is_detected():
    assert memmap.overlaps([("a", 0x100, 16), ("b", 0x10F, 1), ("c", 0x200, 1)]) == [("a", "b")]
    with pytest.raises(ValueError):
        memmap.check([("a", 0x100, 16), ("b", 0x108, 1)])
    with pytest.raises(ValueError):
        memmap.check([("a", memmap.KERNEL - 4, 8)])


def test_zones_leave_the_original_modules_alone():
    """Une zone ne recouvre un module d'origine que si celui-ci n'est pas chargé là."""
    blocks = [(z.name, z.start, z.end - z.start) for z in memmap.ZONES]
    blocks += [(n, s, e - s) for n, s, e in memoire.modules()]
    assert memmap.overlaps(blocks) == []


def test_documented_map_is_up_to_date():
    assert memoire.doc_table() in memoire.DOC.read_text(encoding="utf-8")


def test_holes_and_untouched_ranges():
    assert audit.holes([(audit.FIRST, 0x100), (0x400, audit.LAST - 0x400)]) == [(0x300, 0x400)]
    seen = bytearray(0x10000)
    seen[0x1000:0x1100] = bytes([1]) * 0x100
    seen[0x1040] = 3                      # écrit
    seen[0x1080] = 5                      # chargé par un autre essai
    assert audit.untouched(seen, 32) == [(0x1000, 0x1040), (0x1041, 0x1080), (0x1081, 0x1100)]


def test_game_does_not_depend_on_zeroed_memory(tmp_path, monkeypatch):
    """Tout ce qui n'est pas chargé est rempli d'un motif : l'écran reste exact."""
    neo = run_neo.neo_binary(None)
    if neo is None:
        pytest.skip("émulateur absent")
    monkeypatch.setenv("POP_AUDIT", str(tmp_path / "seen.bin"))
    res = roomtest_run.run(1, 1, tmp_path / "out", neo, kid=True, frames=2, inputs=[0],
                           start=(1, 12, "r"))
    assert [(x, y) for y, (a, b) in enumerate(zip(res["screen"], res["expected"]["screen"]))
            for x, (u, v) in enumerate(zip(a, b)) if u != v and y % 63 not in (6, 7, 8)] == []


def test_test_code_area_is_free_for_every_set(tmp_path):
    """US-067 : le code d'essai tient entre la couche matérielle et les images des trois jeux,
    et le jeu jouable n'y charge rien."""
    import re

    import roomtest_build
    roomtest_build.build(tmp_path, 1, 1, kid=True)
    for n in range(len(roomtest_build.SETS)):
        sym = (tmp_path / f"hal_set{n}/hal.sym").read_text()
        assert int(re.search(r"^hal_end\s*=\s*\$(\w+)", sym, re.M)[1], 16) <= memmap.TESTCODE, n
        for part, (addr, data) in roomtest_build.read_set(tmp_path / f"storage/CHS{n}.BIN").items():
            if part != "G" and data:
                assert addr + len(data) <= memmap.TESTCODE or addr >= memmap.TESTEND, (n, part)
    roomtest_run.package(tmp_path / "jeu", 1, 1, "POP.NEO", play=True)
    assert not (tmp_path / "jeu/essai.bin").exists()
