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
def test_mirror_on_the_fly_entry_present(result):
    mid = result["lists"]["mid"]
    assert mid and mid[-1][4] & 0x80                      # entrée retournée synthétique


@needs_neo
def test_original_code_builds_same_lists(result):
    assert result["lists_equal"] == {"back": True, "mid": True, "fore": True}, result["counts"]


@needs_neo
def test_hal_reports_no_error(result):
    # E erreurs listes_non_gérées : la HAL n'a rencontré aucune erreur
    assert "\nE00 00\n" in result["journal"], result["journal"]
    assert "\nG00\n" in result["journal"]                 # images chargées depuis la clé


@needs_neo
def test_screen_matches_expected_pixel_for_pixel(result):
    assert result["pixels_diff_neo"] == 0


@needs_neo
def test_close_to_original_apple_screen(result):
    # écarts assumés de l'ADR-003 (liseré des masques) : quelques dizaines de pixels au plus
    assert result["pixels_diff_apple"] <= 40


def test_grafix_drawall_patch():
    from popdata import asmbin, patches
    g = asmbin.load("GRAFIX")
    data = patches.patch_grafix_drawall(g, 0x6403)
    off = g.addr("drawall") - g.start
    assert data[off:off + 3] == bytes([0x4C, 0x03, 0x64])
    assert data[:off] == g.data[:off] and data[off + 3:] == g.data[off + 3:]


def test_patch_refuses_non_jump():
    from popdata import asmbin, patches
    with pytest.raises(ValueError):
        patches.redirect_jump(asmbin.load("TABLES"), "ByteTable", 0x1234)



# ---------------------------------------------------------------------------
# Prince : startkid, addchars, fast d'origine, dessin par la HAL (tables perso)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def kid(tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    return roomtest_run.run(1, 1, tmp_path_factory.mktemp("kid"), NEO, kid=True)


@needs_neo
def test_kid_start_screen_and_no_error(kid):
    j = kid["journal"]
    assert "\nS01\n" in j and "\nE00 00\n" in j and j.rstrip().endswith("FIN")


@needs_neo
def test_kid_entry_is_frame_102(kid):
    """Niveau 1 : le prince arrive en tombant (stepfall, trame 102 = table 1, image 50)."""
    from popdata import asmbin
    fd = asmbin.load("FRAMEDEF")
    fimage, fsword = fd.bytes_at(fd.addr("Fdef") + (102 - 1) * 5, 2)
    table, image = ((fimage >> 7) << 2) | (fsword >> 6), fimage & 0x7F
    chars = [e for e in kid["fast_lists"]["mid"] if e[5] & 0x80]
    assert len(chars) == 1
    x, off, y, img, op, typ, tab, cu, cd, cl, cr = chars[0]
    assert (tab, img) == (table, image) == (1, 50)
    assert op & 0x7F == 4 and typ == 0x82                  # masque, layrsave + lay


@needs_neo
def test_kid_screen_exact_and_visible(kid):
    assert kid["pixels_diff_neo"] == 0
    added = sum(a == "1" and b == "0" for ra, rb in zip(kid["screen"], kid["expected"]["screen"])
                for a, b in zip(ra, rb))
    assert added == 0                                      # identique à l'attendu
    assert kid["pixels_diff_apple"] > 50                   # le prince s'ajoute au décor d'origine


# ---------------------------------------------------------------------------
# Animation : enchaînement de trames, fond restauré sous le prince (peel)
# ---------------------------------------------------------------------------

FRAMES = 6


@pytest.fixture(scope="module")
def anim(tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    return roomtest_run.run(1, 1, tmp_path_factory.mktemp("anim"), NEO, kid=True, frames=FRAMES)


def frame_lines(journal):
    """Lignes « F posn y x erreurs non_gérées » du journal."""
    return [line.split()[1:] for line in journal.splitlines() if line.startswith("F ")]


@needs_neo
def test_anim_runs_all_frames_without_error(anim):
    frames = frame_lines(anim["journal"])
    assert len(frames) == FRAMES - 1, anim["journal"]
    assert all(f[3:] == ["00", "00"] for f in frames), anim["journal"]
    assert anim["journal"].rstrip().endswith("FIN")


@needs_neo
def test_anim_prince_moves(anim):
    frames = frame_lines(anim["journal"])
    assert len({tuple(f[:3]) for f in frames}) > 1, anim["journal"]


@needs_neo
def test_anim_leaves_no_trail(anim):
    """Écran final = décor + listes de la dernière trame : rien ne reste des précédentes."""
    assert anim["pixels_diff_neo"] == 0
