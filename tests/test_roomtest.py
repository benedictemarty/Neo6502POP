"""Rendu d'une salle sur Neo6502 avec le code d'origine (US-030, étape 2).

Le code 6502 d'origine (FRAMEADV.sure, traduit) tourne dans l'émulateur Trinity ;
ses listes d'images doivent être identiques à celles du rendu de référence Python,
et l'écran relu identique à l'écran attendu avec la sémantique de l'ADR-003.
"""
import shutil

import pytest

import roomtest_build
import roomtest_run
import run_neo
from popdata import room

NEO = run_neo.neo_binary()
needs_neo = pytest.mark.skipif(NEO is None or shutil.which("64tass") is None,
                               reason="émulateur Trinity (neo) ou 64tass absent")

# (niveau, salle) : donjon avec fiole et porte, palais
ROOMS = [(1, 5), (4, 2)]


def test_initialised_level_applies_setinitials():
    raw = roomtest_build.initialised_level(1)
    assert len(raw) == 2304


def test_expected_screen_ora_sta_and():
    from popdata import imgtab
    tables = [imgtab.load("IMG.BGTAB1.DUN"), imgtab.load("IMG.BGTAB2.DUN")]
    lists = room.Lists()
    lists.back.append(room.Entry(1, 0, 20, room.ORA))
    scr = roomtest_build.expected_screen(lists, tables)
    assert any("1" in "".join(map(str, row)) for row in scr)


@pytest.fixture(scope="module", params=ROOMS, ids=lambda r: f"L{r[0]}S{r[1]}")
def result(request, tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    level_no, scrn = request.param
    out = tmp_path_factory.mktemp(f"room{level_no}_{scrn}")
    return roomtest_run.run(level_no, scrn, out, NEO)


@needs_neo
def test_original_code_builds_same_lists(result):
    assert result["lists_equal"] == {"back": True, "mid": True, "fore": True}, result["counts"]


@needs_neo
def test_no_blit_error(result):
    assert "\nE00\n" in result["journal"], result["journal"]


@needs_neo
def test_screen_matches_expected_pixel_for_pixel(result):
    assert result["pixels_diff_neo"] == 0


@needs_neo
def test_close_to_original_apple_screen(result):
    # écarts assumés de l'ADR-003 (liseré des masques) : quelques dizaines de pixels au plus
    assert result["pixels_diff_apple"] <= 40
