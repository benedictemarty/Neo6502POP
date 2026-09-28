"""Vérifie les formats de données décrits dans docs/ANALYSE.md."""
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "upstream/Prince-of-Persia-Apple-II/01 POP Source"

IMAGE_COUNTS = {
    "IMG.BGTAB1.DUN": 127, "IMG.BGTAB1.PAL": 127,
    "IMG.BGTAB2.DUN": 51, "IMG.BGTAB2.PAL": 50,
    "IMG.CHTAB1": 65, "IMG.CHTAB2": 70, "IMG.CHTAB3": 78,
    "IMG.CHTAB4.FAT": 32, "IMG.CHTAB4.GD": 32, "IMG.CHTAB4.SHAD": 32,
    "IMG.CHTAB4.SKEL": 32, "IMG.CHTAB4.VIZ": 32,
    "IMG.CHTAB5": 45, "IMG.CHTAB6.A": 103, "IMG.CHTAB6.B": 73, "IMG.CHTAB7": 8,
}


def level(n):
    return (SRC / f"Levels/LEVEL{n}").read_bytes()


def test_level1_kid_start():
    d = level(1)
    assert (d[0x840], d[0x841], d[0x842]) == (1, 0, 0xFF)


def test_level1_map_room1():
    assert list(level(1)[0x7A0:0x7A4]) == [5, 0, 0, 2]


@pytest.mark.parametrize("n", range(15))
def test_level_piece_types_in_range(n):
    blue = level(n)[:720]
    assert all((b & 0x1F) <= 29 for b in blue)


@pytest.mark.parametrize("n", range(15))
def test_level_map_links_valid(n):
    m = level(n)[0x7A0:0x800]
    assert all(r <= 24 for r in m)


@pytest.mark.parametrize("name,count", sorted(IMAGE_COUNTS.items()))
def test_image_table_structure(name, count):
    b = (SRC / "Images" / name).read_bytes()
    assert b[0] == count
    for i in range(count):
        off = (b[1 + 2 * i] | b[2 + 2 * i] << 8) - 0x6000
        assert 0 < off < len(b) - 2
        w, h = b[off], b[off + 1]
        assert off + 2 + w * h <= len(b), f"image {i} déborde"


def test_timer_constants_inconsistent():
    """Incohérence documentée : 725 (SPECIALK) contre 1090 (SUBS)."""
    s = (SRC / "Source/SPECIALK.S").read_text(errors="replace")
    u = (SRC / "Source/SUBS.S").read_text(errors="replace")
    assert "min = 725" in s and "min = 1090" in u
