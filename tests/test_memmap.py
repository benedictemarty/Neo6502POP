"""Carte mémoire unique (US-057)."""
import pytest

import memoire
from popdata import memmap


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
