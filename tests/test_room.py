"""Tests du rendu de référence des salles (tools/popdata/room.py)."""
import hashlib

import pytest

from popdata import room


@pytest.fixture(scope="module")
def data():
    return room.Data()


def digest(scr):
    return hashlib.sha1(bytes(b for line in scr.mem for b in line)).hexdigest()[:12]


def test_tables_from_binaries(data):
    assert data.blockbot == [2, 65, 128, 191, 254]
    assert data.bgset1 == [0, 0, 0, 0, 1, 1, 1, 2, 2, 2, 1, 1, 2, 2, 1]
    assert data.c["gateB1"] == 0x37 and data.c["panelb0"] == 0x9E


@pytest.mark.parametrize("level_no", [1, 4])
def test_all_rooms_render_within_limits(data, level_no):
    for s in range(1, 25):
        scr, lists = room.render(level_no, s, data)
        assert len(lists.back) <= 199 and len(lists.fore) <= 99 and len(lists.mid) <= 45
        assert not scr.notes, (s, scr.notes)
        assert set(lists.notes) <= {"DrawGateBF? ignoré (dépend du prince)"}


def test_cls_background_is_black2(data):
    scr, _ = room.render(1, 1, data)
    assert scr.mem[0][0] & 0x80                       # bit de palette de $80 conservé


def test_screen_zero_is_empty_room(data):
    # SCRNUM = 0 : que des « space » ; seules les bordures issues des voisins nuls
    scr, lists = room.render(1, 0, data)
    assert all(e.op in (room.ORA, room.STA, room.AND) for e in lists.back)


def test_palace_draws_stripes(data):
    stripes = set(data.t["bstripe"]) - {0}
    pal = {e.image for s in range(1, 25) for e in room.render(4, s, data)[1].back}
    assert pal & stripes


# Non-régression : empreinte de l'écran simulé (à régénérer si le rendu change volontairement)
SNAPSHOTS = {(1, 1): '63864aaf3a14', (1, 5): 'b9b94e82177c', (4, 2): 'a28c13299dd1', (12, 1): '653667e6195a'}


@pytest.mark.parametrize("key", sorted(SNAPSHOTS))
def test_render_snapshot(data, key):
    assert digest(room.render(*key, data)[0]) == SNAPSHOTS[key]


def test_cli(tmp_path):
    import room2png
    assert room2png.main(["-o", str(tmp_path), "1", "1", "5"]) == 0
    assert (tmp_path / "L01_S01.png").is_file() and (tmp_path / "L01_S05.png").is_file()


def test_every_and_image_has_inverted_variant(data):
    """Toute image tracée en AND dans les 360 salles doit être dans opacity.AND_IMAGES."""
    from popdata import opacity
    found = set()
    for level_no in range(15):
        kind = "PAL" if data.bgset1[level_no] == 1 else "DUN"
        for s in range(1, 25):
            lists = room.render(level_no, s, data)[1]
            for e in lists.back + lists.fore + lists.mid:
                if e.op == room.AND:
                    found.add((f"IMG.BGTAB{1 + (e.image >> 7)}.{kind}", e.image & 0x7F))
    assert found <= opacity.AND_IMAGES, found - opacity.AND_IMAGES
