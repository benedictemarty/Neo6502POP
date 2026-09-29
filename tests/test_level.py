"""Tests du décodeur de niveaux (tools/popdata/level.py)."""
import json

import pytest

from popdata import level


@pytest.fixture(scope="module")
def l1():
    return level.load(1)


def test_parse_rejects_wrong_size():
    with pytest.raises(ValueError):
        level.parse(b"\0" * 100)


def test_level1_kid_start(l1):
    assert (l1.kid_room, l1.kid_block, l1.kid_face) == (1, 0, 0xFF)


def test_level1_room1_neighbours(l1):
    r = l1.room(1)
    assert (r.left, r.right, r.up, r.down) == (5, 0, 0, 2)


def test_level1_room1_first_row(l1):
    names = [t.name for t in l1.room(1).tiles[:10]]
    assert names == ["space"] * 3 + ["floor"] * 5 + ["block"] * 2


def test_level1_guards(l1):
    guarded = {r.number: r.guard.block for r in l1.rooms if r.guard}
    assert guarded == {3: 17, 21: 6}


@pytest.mark.parametrize("n", range(15))
def test_all_levels_decode(n):
    lvl = level.load(n)
    assert len(lvl.rooms) == 24
    assert 1 <= lvl.kid_room <= 24
    assert 0 <= lvl.kid_block < 30
    for r in lvl.rooms:
        assert len(r.tiles) == 30
        assert all(t.piece < len(level.PIECES) for t in r.tiles)
        assert all(0 <= x <= 24 for x in (r.left, r.right, r.up, r.down))
        if r.guard:
            assert r.guard.block < level.NO_GUARD


# Nombre de liens de carte non réciproques dans les données d'origine
# (A->droite=B mais B->gauche!=A, idem bas/haut). Cause non établie.
MAP_ASYMMETRIES = {0: 2, 1: 3, 2: 0, 3: 2, 4: 0, 5: 5, 6: 10, 7: 0, 8: 6,
                   9: 0, 10: 8, 11: 0, 12: 0, 13: 5, 14: 3}


@pytest.mark.parametrize("n", range(15))
def test_map_asymmetries_snapshot(n):
    lvl = level.load(n)
    asym = 0
    for r in lvl.rooms:
        if r.right and lvl.room(r.right).left != r.number:
            asym += 1
        if r.down and lvl.room(r.down).up != r.number:
            asym += 1
    assert asym == MAP_ASYMMETRIES[n]


def test_decode_link_bits():
    link = level.decode_link(0x89, 0x60)  # LEVEL1, LINKLOC[0]/LINKMAP[0]
    assert (link.room, link.block, link.timer, link.last) == (12, 9, 0, True)


def test_links_from_stops_on_last(l1):
    chain = level.links_from(l1, 0)
    assert len(chain) == 1 and chain[0].last


def test_to_dict_is_json_serializable(l1):
    d = l1.to_dict()
    s = json.dumps(d)
    assert d["rooms"][0]["tiles"][3]["name"] == "floor"
    assert "raw" not in d and len(s) > 1000


def test_cli_writes_json(tmp_path):
    import level2json
    assert level2json.main(["-o", str(tmp_path), "1"]) == 0
    data = json.loads((tmp_path / "level01.json").read_text())
    assert data["kid_room"] == 1
