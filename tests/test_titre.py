"""US-095 à US-098 : écran titre, menu, réglages et musique."""
import re

import pytest

import titre_build
from clavier import needs_keys, type_keys

DEFAULT_KEYS = [0x50, 0x4F, 0x52, 0x51, 0x1D]
PLAY = ("Return", "wait", "space", "wait")            # JOUER, le premier texte, passé, puis le jeu
IJKL = [0x0D, 0x0F, 0x0C, 0x0E, 0x2C]                      # J, L, I, K, Espace


def test_picture_is_a_full_screen_with_sixteen_colours():
    data = titre_build.picture()
    assert len(data) == 48 + 320 * 240 and max(data[48:]) < 16


def test_runner_images_fit_their_tile_and_the_graphics_memory():
    t = titre_build
    assert t.RUN_TILE + t.RUN_W * t.RUN_H <= 32768
    picture = t.picture()[48:]
    assert len(t.runner(picture)) == t.RUN_TILE - t.RUN_STRIP
    for image in t.RUN_IMAGES:
        tile = t.runner_tile(image)
        assert set(tile) == {0, 13, 15, t.RUN_CLEAR}
        used = [n % t.RUN_W for n, v in enumerate(tile) if v != t.RUN_CLEAR]
        # la case suivante doit recouvrir tout le prince, même après le plus grand pas
        assert min(used) >= 2 * max(t.RUN_STEPS)


def test_every_bar_lasts_eight_eighths_and_channels_loop_together():
    assert all(sum(length for _, length in bar) == 8 for bar in titre_build.MELODY)
    assert len(titre_build.ROOTS) == len(titre_build.MELODY)
    lengths = {sum(cs for _, cs, _ in tones) for tones in titre_build.channels()}
    assert lengths == {len(titre_build.MELODY) * 8 * titre_build.EIGHTH}
    assert all(0 < cs < 256 for tones in titre_build.channels() for _, cs, _ in tones)


def test_channels_stay_together_when_the_firmware_plays_them():
    """Le firmware joue cs // 2 + 1 pas de 20 ms : la mélodie prenait 2,7 s de retard sur la basse par tour."""
    total = len(titre_build.MELODY) * 8 * titre_build.EIGHTH
    for tones in titre_build.channels():
        asked, wanted, now = titre_build.airs.in_ticks(tones), 0, 0
        assert len(asked) == len(tones)
        for (f, length, kind), (g, cs, k) in zip(tones, asked):
            assert (f, kind) == (g, k) and 0 < cs < 256 and abs(now - wanted) <= 1    # chaque ton à son instant
            wanted += length
            now += (cs // 2 + 1) * 2
        assert now == total                                             # les quatre canaux reprennent ensemble


def test_the_melody_stays_in_the_hijaz_scale():
    hijaz = {2, 3, 6, 7, 9, 10, 0}                       # ré mi♭ fa# sol la si♭ do
    assert {note % 12 for bar in titre_build.MELODY for note, _ in bar if note} == hijaz


@pytest.fixture(scope="module")
def title(tmp_path_factory):
    return titre_build.package(tmp_path_factory.mktemp("titre"))


@pytest.fixture(autouse=True)
def factory_settings(request):
    if "title" in request.fixturenames:
        (request.getfixturevalue("title").parent / "storage/POP.CFG").unlink(missing_ok=True)


def symbol(path, name):
    return int(re.search(rf"^{name}\s*=\s*\$(\w+)", path.read_text(), re.M | re.I)[1], 16)


def settings(title):
    data = (title.parent / "storage/POP.CFG").read_bytes()
    assert len(data) == 16 and data[:4] == b"POP1"
    assert (0x5A + sum(data[:15])) & 0xFF == data[15]
    return data[4], list(data[5:10])


def hal_cfg(title, mem):
    at = symbol(title.parent / "jeu/hal/hal.sym", "hal_cfg")
    return list(mem[at:at + 6])


@needs_keys
def test_quit_ends_the_program(title):
    assert type_keys(title, "Up", "Return")[0]              # « QUIT » est la dernière ligne


@needs_keys
def test_music_plays_without_an_error(title):
    ended, mem = type_keys(title, "wait")
    sym = title.parent / "titre.sym"
    assert not ended and mem[symbol(sym, "music_errors")] == 0
    first, now = symbol(sym, "music0"), symbol(sym, "mptr")
    assert (mem[now] | mem[now + 1] << 8) > first + 4 * 8      # la mélodie avance


def test_the_about_page_gives_the_version(title):
    version = (titre_build.ROOT / "VERSION").read_text().strip()
    assert f"Prince of Persia for Neo6502 - v{version}".encode() in title.read_bytes()


@needs_keys
def test_about_returns_to_the_menu(title):
    # ABOUT, une touche pour revenir, puis QUIT, juste en dessous
    assert type_keys(title, "Down", "Down", "Return", "Return", "Down", "Return")[0]
    assert not type_keys(title, "Down", "Down", "Return")[0]


@needs_keys
def test_the_prince_runs_across_the_screen(title):
    sym = title.parent / "titre.sym"
    ended, mem = type_keys(title, "wait", "wait")            # une traversée dure environ 5 s
    assert not ended and mem[symbol(sym, "runner")] == 1
    assert mem[symbol(sym, "run_errors")] == 0 and mem[symbol(sym, "run_laps")] >= 1


@needs_keys
def test_play_starts_the_game_with_the_factory_settings(title):
    ended, mem = type_keys(title, *PLAY)
    assert not ended and hal_cfg(title, mem) == [50, 0, 0, 0, 0, 0]


@needs_keys
def test_all_keys_and_the_volume_are_saved_and_given_to_the_game(title):
    keys = ["Down", "Return"]                               # SETTINGS
    keys += ["Return", "Right", "Right", "Down", "Return"]  # VOLUME : 7, BACK
    keys += ["Down", "Return"]                              # KEYS
    for key in ("j", "l", "i", "k", "space"):               # les cinq actions, l'une après l'autre
        keys += ["Return", key, "Down"]
    keys += ["Down", "Return", "Down", "Return"]            # BACK, puis BACK au menu principal
    ended, mem = type_keys(title, *keys, "Up", *PLAY)
    assert settings(title) == (7, IJKL)
    assert not ended and hal_cfg(title, mem) == [70] + IJKL
    # réglages relus au lancement suivant ; la touche L fait courir le prince vers la droite
    inc = title.parent / "jeu/roomdata.inc"
    x = lambda m: m[symbol(inc, "POP_KidX")]
    still = type_keys(title, *PLAY)[1]
    moved = type_keys(title, *PLAY, "hold:l")[1]
    arrow = type_keys(title, *PLAY, "hold:Right")[1]
    assert x(moved) > x(still) and x(arrow) == x(still)


@needs_keys
def test_a_key_already_used_is_swapped(title):
    type_keys(title, "Down", "Return", "Down", "Return", "Return", "Right", "Up", "Return")
    assert settings(title)[1] == [0x4F, 0x50] + DEFAULT_KEYS[2:]


@needs_keys
def test_the_volume_stays_between_zero_and_ten(title):
    volume = ["Down", "Return", "Return"]
    type_keys(title, *volume, *["Left"] * 6, "Down", "Return")
    assert settings(title) == (0, DEFAULT_KEYS)
    type_keys(title, *volume, *["Right"] * 11, "Down", "Return")
    assert settings(title) == (10, DEFAULT_KEYS)


@needs_keys
def test_default_keys_are_restored(title):
    type_keys(title, "Down", "Return", "Down", "Return", "Return", "j", *["Down"] * 5, "Return", "Down", "Return")
    assert settings(title)[1] == DEFAULT_KEYS


@needs_keys
def test_a_damaged_settings_file_is_ignored(title):
    (title.parent / "storage/POP.CFG").write_bytes(b"POP1" + bytes([99] * 12))
    _, mem = type_keys(title, *PLAY)
    assert hal_cfg(title, mem) == [50, 0, 0, 0, 0, 0]


@needs_keys
def test_leaving_the_game_goes_back_to_the_title(title):
    assert not type_keys(title, *PLAY, "Return", "q", "wait")[0]
    assert type_keys(title, *PLAY, "Return", "q", "wait", "Up", "Return")[0]
