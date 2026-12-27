"""Rendu d'une salle sur Neo6502 avec le code d'origine (US-030, étape 2).

Le code 6502 d'origine (FRAMEADV.sure, traduit) tourne dans l'émulateur Trinity ;
ses listes d'images doivent être identiques à celles du rendu de référence Python,
et l'écran relu identique à l'écran attendu avec la sémantique de l'ADR-003.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import hal_build
import play as play_tool
import roomtest_build
from popdata import memmap
import roomtest_run
import run_neo
from popdata import level, room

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
    """Lignes « F posn y x salle erreurs non_gérées » du journal."""
    return [line.split()[1:] for line in journal.splitlines() if line.startswith("F ")]


@needs_neo
def test_anim_runs_all_frames_without_error(anim):
    frames = frame_lines(anim["journal"])
    assert len(frames) == FRAMES - 1, anim["journal"]
    assert all(f[4:] == ["00", "00"] for f in frames), anim["journal"]
    assert anim["journal"].rstrip().endswith("FIN")


@needs_neo
def test_anim_prince_moves(anim):
    frames = frame_lines(anim["journal"])
    assert len({tuple(f[:3]) for f in frames}) > 1, anim["journal"]


@needs_neo
def test_anim_leaves_no_trail(anim):
    """Écran final = décor + listes de la dernière trame : rien ne reste des précédentes, hors
    la pointe des flammes (US-048)."""
    assert differences_outside_flames(anim) == []


@needs_neo
def test_anim_full_redraw_is_exact(tmp_path_factory):
    """Même partie, redessinée en entier : aucun écart, flammes comprises."""
    res = roomtest_run.run(1, 1, tmp_path_factory.mktemp("animfull"), NEO, kid=True,
                           frames=FRAMES, redraw=True)
    assert res["pixels_diff_neo"] == 0


# ---------------------------------------------------------------------------
# Commandes du joueur : ctrlplayer d'origine
# ---------------------------------------------------------------------------

LEFT, RIGHT, UP, DOWN, BUTTON = 1, 2, 4, 8, 16
SETTLE = 24                      # trames sans commande : chute puis redressement
NEXT_ROOM = [RIGHT] * 45 + [0] * 20 + [LEFT] * 35          # salle 1 -> salle 2


def play(tmp_path_factory, name, held, count=0, redraw=False):
    """HELD : une commande tenue COUNT trames, ou une liste de commandes."""
    if NEO is None:
        pytest.skip("émulateur absent")
    inputs = [0] * SETTLE + (held if isinstance(held, list) else [held] * count)
    res = roomtest_run.run(1, 1, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(inputs) + 1, inputs=inputs, redraw=redraw)
    frames = [[int(v, 16) for v in f] for f in frame_lines(res["journal"])]
    assert len(frames) == len(inputs), res["journal"]
    return res, frames


@pytest.fixture(scope="module", params=[("rest", 0), ("left", LEFT), ("right", RIGHT),
                                        ("up", UP), ("down", DOWN)], ids=lambda p: p[0])
def played(request, tmp_path_factory):
    name, held = request.param
    return name, *play(tmp_path_factory, name, held, 14)


@needs_neo
def test_play_no_error(played):
    _, res, frames = played
    assert all(f[4:] == [0, 0] for f in frames), res["journal"]


@needs_neo
@pytest.mark.parametrize("held,count", [(0, 14), (LEFT, 14), (RIGHT, 14), (NEXT_ROOM, 0)],
                         ids=["rest", "left", "right", "next-room"])
def test_play_incremental_screen_equals_full_redraw(tmp_path_factory, held, count):
    """Aucune traînée : l'écran mis à jour trame par trame est celui d'un redessin complet."""
    inc, _ = play(tmp_path_factory, "inc", held, count)
    full, _ = play(tmp_path_factory, "full", held, count, redraw=True)
    diff = [(x, y) for y in range(192) for x in range(280) if inc["screen"][y][x] != full["screen"][y][x]]
    assert not diff, (len(diff), min(diff), max(diff))


@needs_neo
def test_play_each_command_acts(played):
    """Debout au repos sans commande ; chaque direction change la pose du prince."""
    name, _, frames = played
    poses = {f[0] for f in frames[SETTLE:]}
    if name == "rest":
        assert poses == {15}                        # 15 = debout immobile
    else:
        assert poses - {15}, (name, poses)


@needs_neo
@pytest.mark.parametrize("held,sign", [(LEFT, -1), (RIGHT, 1)], ids=["left", "right"])
def test_play_runs_in_direction(tmp_path_factory, held, sign):
    _, frames = play(tmp_path_factory, "run", held, 14)
    assert sign * (frames[-1][2] - frames[SETTLE - 1][2]) > 5   # demi-tour compris à gauche


@needs_neo
def test_play_changes_room(tmp_path_factory):
    res, frames = play(tmp_path_factory, "cut", NEXT_ROOM)
    assert frames[SETTLE][3] == 1 and frames[-1][3] == 2, res["journal"]
    assert all(f[4:] == [0, 0] for f in frames), res["journal"]


@needs_neo
def test_play_package_loops_until_closed(tmp_path):
    """Le jeu jouable (tools/play.py) démarre et tourne sans rendre la main."""
    neo_file = play_tool.build(tmp_path)
    env = dict(os.environ, NEO_NO_HOST_INPUT="1")
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([str(NEO), neo_file.name], cwd=tmp_path, env=env, timeout=8,
                       capture_output=True)
    assert (tmp_path / "storage/KIDGFX.BIN").is_file()


# s'approcher d'un rebord, puis s'y agripper et monter (vers la droite, puis vers la gauche)
CLIMBS = {"right": [RIGHT] + [0] * 20 + [UP] * 40,
          "left": [RIGHT] * 13 + [0] * 15 + [LEFT] * 9 + [0] * 20 + [UP] * 40}


@needs_neo
@pytest.mark.parametrize("side", sorted(CLIMBS))
def test_climb_leaves_hal_intact_and_reports_no_error(tmp_path_factory, side):
    res, frames = play(tmp_path_factory, "climb_" + side, CLIMBS[side])
    out = res["out"]
    assert frames[-1][1] < frames[-41][1], res["journal"]              # monté d'un étage (40 trames « haut »)
    assert all(f[4:] == [0, 0] for f in frames), res["journal"]
    # les index d'images, en fin de HAL, ne doivent pas être écrasés 
    sym = (out / "hal/hal.sym").read_text()
    start, end = (int(re.search(rf"^{n}\s*=\s*\$(\w+)", sym, re.M)[1], 16) for n in ("idx_0", "hal_end"))
    mem = (out / "memory.dump").read_bytes()
    binary = (out / "hal/hal.bin").read_bytes()
    assert mem[start:end] == binary[start - hal_build.HAL_ADDR:end - hal_build.HAL_ADDR]


# ---------------------------------------------------------------------------
# US-042 : perte de vie, mort et redémarrage (chutes obtenues en déplaçant le départ)
# ---------------------------------------------------------------------------
MEDIUM_FALL, DEADLY_FALL = (15, 1), (22, 3)                  # (salle, bloc) du niveau 1


def fall(tmp_path_factory, name, start, held):
    """Le prince part en l'air à START ; HELD = commandes, une par trame."""
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, 1, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(held) + 1, inputs=held, start=(*start, "l"))
    out = res["out"]
    mem = (out / "memory.dump").read_bytes()
    inc = (out / "roomdata.inc").read_text()

    def var(label):
        return mem[int(re.search(rf"^POP_{label} = \$(\w+)", inc, re.M)[1], 16)]

    frames = [[int(v, 16) for v in f] for f in frame_lines(res["journal"])]
    assert len(frames) == len(held), res["journal"]
    return dict(res, frames=frames, mem=mem, var=var)


@pytest.fixture(scope="module")
def dead(tmp_path_factory):
    return fall(tmp_path_factory, "dead", DEADLY_FALL, [0] * 60)


@pytest.fixture(scope="module")
def reborn(tmp_path_factory):
    return fall(tmp_path_factory, "reborn", DEADLY_FALL, [0] * 60 + [BUTTON] + [0] * 3)


@needs_neo
def test_medium_fall_costs_one_life_point(tmp_path_factory):
    res = fall(tmp_path_factory, "medium", MEDIUM_FALL, [0] * 40)
    assert res["var"]("KidLife") == 0xFF                      # vivant
    assert res["var"]("KidStrength") == 2


@needs_neo
def test_deadly_fall_kills_and_asks_for_button(dead):
    assert dead["var"]("KidStrength") == 0
    assert dead["var"]("KidLife") < 0x80                      # mort
    assert dead["var"]("message") == 2 and dead["var"]("msgtimer") > 0
    # l'invite est écrite en bas de la zone de jeu, par-dessus le décor attendu
    diff = sum(a != b for got, exp in zip(dead["screen"][182:190], dead["expected"]["screen"][182:190])
               for a, b in zip(got[68:212], exp[68:212]))
    assert diff > 150


def level_without_animations(mem):
    """Niveau en mémoire, sans l'image courante des flammes et des fioles (tirée au hasard)."""
    data = bytearray(mem[0xB700:0xC000])
    animated = {level.PIECES.index(n) for n in ("torch", "flask")}
    for i in range(720):
        if data[level.OFF_BLUETYPE + i] & level.IDMASK in animated:
            data[level.OFF_BLUESPEC + i] = 0
    return bytes(data)


@needs_neo
def test_button_restarts_the_level(tmp_path_factory, dead, reborn):
    assert reborn["var"]("KidLife") == 0xFF and reborn["var"]("KidStrength") == 3
    assert reborn["var"]("msgtimer") == 0
    room_of = lambda f: f[3]
    assert room_of(reborn["frames"][59]) != DEADLY_FALL[0]    # le corps est tombé plus bas
    assert room_of(reborn["frames"][60]) == DEADLY_FALL[0]    # revenu au départ
    out = reborn["out"]
    # le niveau est rechargé depuis la clé : après 3 trames, même état qu'à un premier départ
    fresh = fall(tmp_path_factory, "fresh", DEADLY_FALL, [0] * 3)
    assert len(roomtest_build.read_level(out / "storage/POP.BNK", 1)[0]) == 2304
    assert level_without_animations(reborn["mem"]) == level_without_animations(fresh["mem"])
    extra = (out / "extra.bin").read_bytes()                  # code de redémarrage intact
    addr = roomtest_build.EXTRA_ADDR
    assert reborn["mem"][addr:addr + len(extra)] == extra


# ---------------------------------------------------------------------------
# US-043 : jauge de vie du prince (bas gauche, un triangle tous les 8 pixels)
# ---------------------------------------------------------------------------
# BGTAB2 $88, lignes 188-191, dessiné deux fois à un pixel d'écart (triangle plein)
FULL_TRIANGLE = ["0111100", "0111111", "0111111", "0111100"]


def full_triangles(screen):
    """Positions (0 = gauche) où un triangle plein est affiché."""
    return [u for u in range(10)
            if [screen[y][8 * u:8 * u + 7] for y in range(188, 192)] == FULL_TRIANGLE]


@needs_neo
def test_meter_shows_three_points_at_start(kid):
    assert full_triangles(kid["screen"]) == [0, 1, 2]


@needs_neo
def test_meter_loses_a_point_after_medium_fall(tmp_path_factory):
    res = fall(tmp_path_factory, "meter", MEDIUM_FALL, [0] * 40)
    assert full_triangles(res["screen"]) == [0, 1]


@needs_neo
def test_meter_empty_at_death_and_full_after_restart(dead, reborn):
    assert full_triangles(dead["screen"]) == []
    assert full_triangles(reborn["screen"]) == [0, 1, 2]


@needs_neo
def test_last_point_flashes(tmp_path_factory):
    shown = []
    for frames in (6, 7, 8, 9):
        res = roomtest_run.run(1, 1, tmp_path_factory.mktemp("flash"), NEO, kid=True,
                               frames=frames, strength=1)
        shown.append(full_triangles(res["screen"]))
    assert shown in ([[0], [], [0], []], [[], [0], [], [0]])


@needs_neo
def test_torches_burn_in_the_start_room(tmp_path_factory):
    """Les deux torches de la salle de départ changent de flamme d'une trame à l'autre."""
    flames = [set(), set()]
    for frames in (20, 21, 22, 23):
        res = roomtest_run.run(1, 1, tmp_path_factory.mktemp("torch"), NEO, kid=True, frames=frames)
        for seen, x in zip(flames, (28, 56)):
            seen.add("".join(res["screen"][y][x:x + 21] for y in range(64, 84)))
    assert all(len(seen) > 1 for seen in flames), [len(f) for f in flames]


# ---------------------------------------------------------------------------
# US-044 : index d'images de la HAL réduits à la taille de chaque table
# ---------------------------------------------------------------------------
def test_hal_index_stops_at_last_image_of_each_table():
    class Image:
        height, width_px, stride = 4, 7, 1

    class Placement:
        image, offset = Image(), 0x1234

    where = {("T", i, False, "normal"): Placement() for i in (1, 3)}
    lines = hal_build.index_lines(where, {0: ("T", "normal")})
    entries = lines[lines.index(next(l for l in lines if l.startswith("idx_0 "))) + 1:]
    assert len(entries) == 4                                  # images 0 à 3, pas 128
    assert entries[1] == "        .byte $34, $12, 4, $01"     # adresse, hauteur, octets
    assert lines[lines.index("slot_count") + 1] == "        .byte 4"


def test_hal_index_keeps_only_present_inverted_images():
    class Image:
        height, width_px, stride = 4, 7, 1

    class Placement:
        image, offset = Image(), 0x1234

    where = {("T", i, False, "inverted"): Placement() for i in (3, 109)}
    lines = hal_build.index_lines(where, {1: ("T", "inverted")})
    assert lines[lines.index("slot_count") + 2] == "        .byte 2"
    start = lines.index(next(l for l in lines if l.startswith("idx_1 "))) + 1
    assert len(lines[start:]) == 2
    assert lines[lines.index("inv1_keys") + 1:][:2] == ["        .byte 3", "        .byte 109"]


@needs_neo
def test_fight_images_loaded_and_intact(tmp_path_factory):
    """Garde (CHTAB4.GD) et combat (CHTAB5) : chaque image est en mémoire graphique (fichier
    de la clé) ou en RAM, et la RAM est intacte après un combat."""
    from popdata import asmbin
    res = fight(tmp_path_factory, ATTACK, 101)
    out = res["out"]
    mem = (out / "memory.dump").read_bytes()
    picked = roomtest_build.fight_images(asmbin.load("FRAMEDEF"))
    assert sum(1 for slot, _ in picked if slot == 7) == 32      # le garde
    assert sum(1 for slot, _ in picked if slot == 8) == 43      # le prince : combat, fioles
    sym = (out / "hal/hal.sym").read_text()
    gfx = (out / "storage/KIDGFX.BIN").read_bytes()
    assert len(gfx) <= 32768
    hal = (out / "hal/haldata.inc").read_text().splitlines()
    pages = set()
    for (slot, number), (_, data) in picked.items():
        first = next(i for i, line in enumerate(hal) if line.startswith(f"idx_{slot} "))
        assert slot not in hal_build.SPARSE_SLOTS      # index dense : rang = numéro
        fields = hal[first + 1 + number].split(".byte")[1].split(",")
        lo, hi, width = (int(fields[i].strip().lstrip("$"), 16) for i in (0, 1, 3))
        page, addr = 0x00 if width & 0x80 else 0x90, lo | hi << 8
        source = gfx if page == 0x90 else mem
        assert source[addr:addr + len(data)] == data, (slot, number, page, addr)
        pages.add(page)
    assert pages == {0x00, 0x90}
    end = int(re.search(r"^hal_end\s*=\s*\$(\w+)", sym, re.M)[1], 16)
    low = (out / "ramlow.bin").stat().st_size
    assert end <= 0x9000 - low                                  # la HAL ne les recouvre pas
    peel = (out / "rampeel.bin").stat().st_size                 # après le tampon des fonds
    assert roomtest_build.PEEL_IMG + peel <= roomtest_build.PEEL_IMG_END


# ---------------------------------------------------------------------------
# US-044 : l'épée de la salle 15 se ramasse (séquence, image et effet d'origine)
# ---------------------------------------------------------------------------
SWORD_ROOM, SWORD_BLOCK = 15, 22
PICK = [0] * 30 + [16] * 6 + [0] * 60         # debout, on presse le bouton près de l'épée


def pick_up(tmp_path_factory, block, face, frames):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, SWORD_ROOM, tmp_path_factory.mktemp("sword"), NEO, kid=True,
                           frames=frames, inputs=PICK[:frames - 1],
                           start=(SWORD_ROOM, block, face))
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    sym = (res["out"] / "roomtest.sym").read_text()
    res["flash"] = mem[int(re.search(r"^flashcol\s*=\s*\$(\w+)", sym, re.M)[1], 16)]
    cell = level.OFF_BLUETYPE + (SWORD_ROOM - 1) * 30 + SWORD_BLOCK
    res["piece"] = mem[roomtest_build.LEVEL_ADDR + cell] & level.IDMASK
    res["posns"] = [int(line.split()[1], 16) for line in res["journal"].splitlines()
                    if line.startswith("F ")]
    res["errors"] = {line.split()[5] + line.split()[6]
                     for line in res["journal"].splitlines() if line.startswith("F ")}
    return res


def test_initialised_level_can_move_the_start():
    raw = roomtest_build.initialised_level(1, start=(15, 23, "r"))
    assert list(raw[level.OFF_INFO + 0x40:level.OFF_INFO + 0x43]) == [15, 23, 0xFF]


@needs_neo
@pytest.mark.parametrize("block, face", [(23, "l"), (21, "r")])
def test_sword_is_picked_up_from_both_sides(tmp_path_factory, block, face):
    res = pick_up(tmp_path_factory, block, face, len(PICK))
    assert res["var"]("gotsword") == 1
    assert res["piece"] == level.PIECES.index("floor")        # la case redevient du sol
    assert set(range(229, 241)) <= set(res["posns"])          # brandie puis rengainée
    assert res["posns"][-1] == 15                             # debout à la fin
    assert res["errors"] == {"0000"}
    assert res["pixels_diff_neo"] == 0
    assert res["flash"] == 0                                  # les éclairs sont finis


@needs_neo
def test_sword_stays_without_the_button(tmp_path_factory):
    res = pick_up(tmp_path_factory, 23, "l", 30)
    assert res["var"]("gotsword") == 0
    assert res["piece"] == level.PIECES.index("sword")


@needs_neo
def test_sword_pickup_flashes_white(tmp_path_factory):
    posns = pick_up(tmp_path_factory, 23, "l", 64)["posns"]
    effect = posns.index(229)                 # l'effet précède la première posture brandie
    shown = [pick_up(tmp_path_factory, 23, "l", effect + 2 + k)["flash"] for k in (0, 1, 2, 3)]
    assert shown == [1, 1, 1, 0]              # trois trames blanches puis le noir


@needs_neo
def test_hurt_flashes_red(tmp_path_factory):
    flashes = []
    for frames in range(8, 24):
        res = fall(tmp_path_factory, f"red{frames}", MEDIUM_FALL, [0] * frames)
        mem = (res["out"] / "memory.dump").read_bytes()
        sym = (res["out"] / "roomtest.sym").read_text()
        flashes.append(mem[int(re.search(r"^flashcol\s*=\s*\$(\w+)", sym, re.M)[1], 16)])
        if flashes[-2:] == [2, 0]:
            break
    assert flashes.count(2) == 1, flashes     # une seule trame rouge, à la réception


# ---------------------------------------------------------------------------
# US-044 : le garde de la salle 3, le combat et sa jauge
# ---------------------------------------------------------------------------
GUARD_ROOM = 3
IDLE = [0] * 100
ATTACK = ([0] * 20 + [4] * 4 + [0] * 4 + [16] * 4) * 4       # attendre, parer, frapper
DUEL = ([0] * 10 + [4] * 3 + [0] * 3 + [16] * 3) * 7          # un rythme qui bat ce garde


def fight(tmp_path_factory, held, frames, sword=True, room=GUARD_ROOM, block=12,
          screen_room=None):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, screen_room or room, tmp_path_factory.mktemp("guard"), NEO,
                           kid=True, frames=frames, inputs=held[:frames - 1],
                           start=(room, block, "r"), sword=sword)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["errors"] = {line.split()[5] + line.split()[6]
                     for line in res["journal"].splitlines() if line.startswith("F ")}
    return res


def differences_outside_flames(res):
    """Pixels différents de la référence, hors la pointe des flammes (US-048) : le rendu
    incrémental y laisse quelques pixels allumés par torche. Lignes 6 à 8 de chaque étage ;
    lignes 4 et 5 : seulement un pixel resté allumé, aux colonnes 11 et 15 d'une case."""
    def flame(x, y, got):
        row = y % 63
        return row in (6, 7, 8) or (row in (4, 5) and got == "1" and x % 28 in (11, 15))

    return [(x, y) for y, (got, want) in enumerate(zip(res["screen"], res["expected"]["screen"]))
            for x, (a, b) in enumerate(zip(got, want)) if a != b and not flame(x, y, a)]


def test_combat_routines_fit_before_mover(tmp_path):
    binary, symbols, overlays, (window, end) = roomtest_build.build_combat(tmp_path)
    assert window == roomtest_build.COMBAT_ADDR + binary.stat().st_size
    assert end <= roomtest_build.COMBAT_END
    assert set(symbols) == set(roomtest_build.COMBAT_ENTRIES + roomtest_build.OVL_ENTRIES)
    assert all(roomtest_build.COMBAT_ADDR <= a < end for a in symbols.values())
    assert all(window + p.stat().st_size <= end for p in overlays.values())


@needs_neo
def test_no_guard_in_the_start_room(tmp_path_factory):
    res = fight(tmp_path_factory, IDLE, 5, room=1, block=0)
    assert res["var"]("ShadFace") == 86                       # « pas d'adversaire »


@needs_neo
@pytest.mark.parametrize("frames", [12, 36, 60])
def test_fight_screen_matches_and_no_hal_error(tmp_path_factory, frames):
    """Prince, garde, épées et deux jauges : même écran que la référence, trame par trame."""
    res = fight(tmp_path_factory, IDLE, frames)
    assert res["var"]("ShadFace") != 86 and res["var"]("EnemyAlert") == 2
    assert res["errors"] == {"0000"}
    assert differences_outside_flames(res) == []


@needs_neo
def test_guard_kills_an_idle_prince(tmp_path_factory):
    res = fight(tmp_path_factory, IDLE, 101)
    assert res["var"]("KidStrength") == 0 and res["var"]("KidLife") < 0x80
    assert res["var"]("OppStrength") == 3
    assert res["errors"] == {"0000"}


@needs_neo
def test_prince_can_kill_the_guard(tmp_path_factory):
    res = fight(tmp_path_factory, DUEL, 127)
    assert res["var"]("OppStrength") == 0
    assert res["var"]("KidStrength") == 3
    assert res["errors"] == {"0000"}


@needs_neo
def test_guard_kills_the_prince_without_sword(tmp_path_factory):
    res = fight(tmp_path_factory, IDLE, 101, sword=False)
    assert res["var"]("KidStrength") == 0


@needs_neo
def test_prince_can_flee_to_the_next_room(tmp_path_factory):
    flee = [0] * 14 + [8] * 3 + [0] * 14 + [1] * 90           # se baisser, puis courir à gauche
    res = fight(tmp_path_factory, flee, 121, sword=False, screen_room=2)
    assert res["var"]("KidScrn") == 2 and res["var"]("ShadFace") == 86
    assert res["errors"] == {"0000"}
    assert differences_outside_flames(res) == []


@needs_neo
def test_second_guard_in_room_21(tmp_path_factory):
    res = fight(tmp_path_factory, IDLE, 40, room=21, block=2)
    assert res["var"]("ShadFace") != 86 and res["var"]("OppStrength") == 3
    assert res["errors"] == {"0000"}
    assert differences_outside_flames(res) == []


def test_runner_accepts_a_finished_program_only(tmp_path):
    """L'émulateur reste parfois ouvert après la fin : le journal doit alors finir par FIN."""
    mem = bytearray(0x10000)
    start = roomtest_build.JOURNAL_KID
    for text, ended in ((b"ROOMTEST 2\rFIN\r", True), (b"ROOMTEST 2\r", False)):
        mem[start:start + len(text)] = text
        mem[0x1FFE:0x2000] = (start + len(text)).to_bytes(2, "little")
        assert roomtest_run.program_ended(bytes(mem), True) is ended


def test_background_restore_draws_no_black_rectangle_first():
    """La restauration du fond pose chaque pixel directement à sa valeur finale : un rectangle
    noir préalable se voyait à l'écran (une seule page) pendant les sauts."""
    source = (Path(__file__).resolve().parent.parent / "src/hal/hal.asm").read_text(encoding="utf-8")
    body = source[source.index("\nrestore_under:"):source.index("\ninvert_saved:")]
    assert "blit_ones" not in body and body.count("jsr blit_img") == 2


# ---------------------------------------------------------------------------
# Taille des images : DIMCHAR d'origine passe par HIRES, absent (MOVER est à sa place)
# ---------------------------------------------------------------------------
def test_grafix_never_calls_the_missing_hires_module():
    from popdata import asmbin, patches
    grafix = asmbin.load("GRAFIX")
    data = patches.patch_grafix_hires(grafix, grafix.data, 0x6438, 0x6488)
    targets = {a for n, a in grafix.symbols.items() if n.startswith("u_") and 0xEE00 <= a < 0xEE30}
    calls = [data[i + 1] | data[i + 2] << 8 for i in range(len(data) - 2) if data[i] in (0x20, 0x4C)]
    assert not targets & set(calls)
    entry = grafix.addr("dimchar") - grafix.start
    assert data[entry:entry + 3] == bytes([0x4C, 0x38, 0x64])


@needs_neo
def test_wall_hides_the_prince_who_backs_into_it(tmp_path_factory):
    """Dos au mur de droite, en prenant son élan pour sauter : le mur reste devant le prince."""
    res = roomtest_run.run(1, 1, tmp_path_factory.mktemp("wall"), NEO, kid=True, frames=38,
                           inputs=([0] * 30 + [4] * 3 + [0] * 4), start=(1, 7, "l"))
    mem = (res["out"] / "memory.dump").read_bytes()
    decor = roomtest_build.decor_screen(1, 1, mem)
    wrong = [(x, y) for y in range(8, 62) for x in range(225, 280)
             if int(res["screen"][y][x]) != decor[y][x]]
    assert wrong == []
    assert res["lists"]["fore"]                              # la face du mur est redessinée


# ---------------------------------------------------------------------------
# US-046 : fioles (POTIONEFFECT d'origine)
# ---------------------------------------------------------------------------
FLASK_ROOM, FLASK_BLOCK = 17, 23
DRINK = [0] * 30 + [16] * 6 + [0] * 70


def drink(tmp_path_factory, block, face, frames=len(DRINK), **options):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, FLASK_ROOM, tmp_path_factory.mktemp("flask"), NEO, kid=True,
                           frames=frames, inputs=DRINK[:frames - 1],
                           start=(FLASK_ROOM, block, face), **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    sym = (res["out"] / "roomtest.sym").read_text()
    res["flash"] = mem[int(re.search(r"^flashcol\s*=\s*\$(\w+)", sym, re.M)[1], 16)]
    res["piece"] = mem[roomtest_build.LEVEL_ADDR + level.OFF_BLUETYPE
                       + (FLASK_ROOM - 1) * 30 + FLASK_BLOCK] & level.IDMASK
    res["posns"] = [int(line.split()[1], 16) for line in res["journal"].splitlines()
                    if line.startswith("F ")]
    res["errors"] = {line.split()[5] + line.split()[6]
                     for line in res["journal"].splitlines() if line.startswith("F ")}
    return res


def test_potion_type_can_be_forced_for_tests():
    raw = roomtest_build.initialised_level(1, potion=2)
    cell = (FLASK_ROOM - 1) * 30 + FLASK_BLOCK
    assert raw[level.OFF_BLUESPEC + cell] == 2 << 5


@needs_neo
@pytest.mark.parametrize("block,face", [(FLASK_BLOCK - 1, "r"), (FLASK_BLOCK + 1, "l")])
def test_potion_gives_back_a_life_point(tmp_path_factory, block, face):
    res = drink(tmp_path_factory, block, face, hurt=2)
    assert res["piece"] == level.PIECES.index("floor")        # la fiole a été prise
    assert set(range(191, 206)) <= set(res["posns"])          # il boit
    assert res["var"]("KidStrength") == 2                     # 1 + 1
    assert res["var"]("MaxKidStr") == 3
    assert res["errors"] == {"0000"}
    assert differences_outside_flames(res) == []
    assert res["flash"] == 0


@needs_neo
def test_big_potion_adds_a_life_and_flashes_orange(tmp_path_factory):
    res = drink(tmp_path_factory, FLASK_BLOCK - 1, "r", potion=2, hurt=1)
    assert res["var"]("MaxKidStr") == 4 and res["var"]("KidStrength") == 4
    assert res["errors"] == {"0000"}
    seen = {drink(tmp_path_factory, FLASK_BLOCK - 1, "r", frames=n, potion=2)["flash"]
            for n in range(res["posns"].index(205) + 2, res["posns"].index(205) + 12, 2)}
    assert 3 in seen                                          # orange


# ---------------------------------------------------------------------------
# US-049 : escaliers et passage au niveau 2
# ---------------------------------------------------------------------------
EXIT_ROOM, EXIT_BLOCK = 9, 13                # sortie du niveau 1
CLIMB = [0] * SETTLE + [UP] * 3 + [0] * 90
STAIR_POSNS = range(217, 229)                # trames « climbstairs »


def stairs(tmp_path_factory, name, level_no, room, block, view, exit_open=True, climb=CLIMB,
           **options):
    """Le prince part à côté de la sortie et pousse vers le haut. VIEW = (niveau, salle) finaux."""
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(level_no, room, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(climb) + 1, inputs=climb, start=(room, block, "r"),
                           exit_open=exit_open, view=view, **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["frames"] = [[int(v, 16) for v in f] for f in frame_lines(res["journal"])]
    assert len(res["frames"]) == len(climb), res["journal"]
    assert all(f[4:] == [0, 0] for f in res["frames"]), res["journal"]
    return res


@pytest.fixture(scope="module")
def upstairs(tmp_path_factory):
    return stairs(tmp_path_factory, "upstairs", 1, EXIT_ROOM, EXIT_BLOCK, (2, 5))


@needs_neo
def test_stairs_load_the_next_level(upstairs):
    var = upstairs["var"]
    assert any(f[0] in STAIR_POSNS for f in upstairs["frames"])
    assert var("level") == var("NextLevel") == 2
    assert var("KidScrn") == level.load(2).kid_room == 5
    assert var("gotsword") == 1                       # épée dès le niveau 2
    assert var("KidStrength") == var("MaxKidStr") == 3
    assert len(roomtest_build.read_level(upstairs["out"] / "storage/POP.BNK", 2)[0]) == 2304


@needs_neo
def test_next_level_screen_matches_reference(upstairs):
    assert differences_outside_flames(upstairs) == []


@needs_neo
def test_closed_exit_keeps_the_level(tmp_path_factory):
    res = stairs(tmp_path_factory, "closed", 1, EXIT_ROOM, EXIT_BLOCK, (1, EXIT_ROOM),
                 exit_open=False)
    assert res["var"]("level") == 1 and res["var"]("KidScrn") == EXIT_ROOM
    assert not any(f[0] in STAIR_POSNS for f in res["frames"])


@needs_neo
def test_last_level_starts_again(tmp_path_factory):
    """Au-delà du dernier niveau ouvert (ici le 2, pour l'essai), la sortie le recommence."""
    room, block = next((r.number, i) for r in level.load(2).rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != level.load(2).kid_room)
    res = stairs(tmp_path_factory, "last", 2, room, block, (2, room), last_level=2)
    assert res["var"]("level") == res["var"]("NextLevel") == 2
    posns = [f[0] for f in res["frames"]]
    climbed = next(i for i, p in enumerate(posns) if p in STAIR_POSNS)
    gone = next(i for i in range(climbed, len(posns)) if posns[i] == 0)     # sorti
    assert posns[-1] != 0 and any(posns[gone:])                             # revenu


@needs_neo
def test_entrance_slams_shut_on_level_2(tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    start = level.load(2).kid_room
    res = roomtest_run.run(2, start, tmp_path_factory.mktemp("entrance"), NEO, kid=True,
                           frames=60, inputs=[0] * 59)
    mem = (res["out"] / "memory.dump").read_bytes()
    spec = [mem[0xB700 + level.OFF_BLUESPEC + (start - 1) * 30 + i]
            for i, t in enumerate(level.load(2).rooms[start - 1].tiles)
            if level.PIECES[t.piece] == "exit"]
    assert spec == [0]
    assert differences_outside_flames(res) == []


@needs_neo
def test_level_2_guard_without_hal_error(tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    guard_room = next(r for r in level.load(2).rooms if r.guard)
    res = roomtest_run.run(2, guard_room.number, tmp_path_factory.mktemp("guard2"), NEO,
                           kid=True, frames=80, inputs=IDLE[:79],
                           start=(guard_room.number, guard_room.guard.block // 10 * 10 + 1, "r"),
                           sword=True)
    assert all(line.split()[5:] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    assert mem[int(re.search(r"^POP_ShadFace = \$(\w+)", inc, re.M)[1], 16)] != 86


# ---------------------------------------------------------------------------
# US-051 : images de l'adversaire chargées selon le niveau
# ---------------------------------------------------------------------------
def chset_files(out, n):
    """Parties du jeu N, lues à la suite dans son groupe de POP.BNK (US-069)."""
    parts = roomtest_build.read_set(out / "storage/POP.BNK", n)
    return {part: data for part, (_, data) in parts.items()}


def chset_addresses(out, n):
    """Adresses de chargement du jeu N, une par partie ; 0 : partie vide."""
    parts = roomtest_build.read_set(out / "storage/POP.BNK", n)
    return {part: addr for part, (addr, _) in parts.items()}


def assert_chset_in_memory(out, n):
    mem = (out / "memory.dump").read_bytes()
    files, addr = chset_files(out, n), chset_addresses(out, n)
    for part in "ABCDEI":                        # « G » : mémoire graphique, hors image mémoire
        if addr[part]:
            assert mem[addr[part]:addr[part] + len(files[part])] == files[part], part
    assert addr["C"] and addr["I"]


def test_image_sets_fit_in_memory(tmp_path):
    """Chaque jeu tient dans ses zones, sans recouvrir la HAL."""
    roomtest_build.build(tmp_path, 1, 1, kid=True)
    for n in range(len(roomtest_build.SETS)):
        files, addr = chset_files(tmp_path, n), chset_addresses(tmp_path, n)
        assert len(files["G"]) <= 32768 and addr["G"] == 0xFFFF
        limits = {"A": memmap.IMLISTS, "B": roomtest_build.PEEL_IMG_END,
                  "C": roomtest_build.KID_RAM_ADDR, "D": roomtest_build.TEXTLINE,
                  "E": roomtest_build.COMBAT_END}
        for part, limit in limits.items():
            assert not files[part] or addr[part] + len(files[part]) <= limit, (n, part)
        assert addr["I"] + len(files["I"]) <= addr["C"]


@needs_neo
def test_other_set_is_loaded_from_the_key(tmp_path_factory):
    """Lancé avec les images du squelette, le niveau 1 recharge celles du garde : le combat
    s'affiche comme la référence."""
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, GUARD_ROOM, tmp_path_factory.mktemp("boot1"), NEO, kid=True,
                           frames=101, inputs=ATTACK[:100], start=(GUARD_ROOM, 12, "r"),
                           sword=True, boot_set=1)
    assert all(line.split()[5:] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    assert differences_outside_flames(res) == []
    assert_chset_in_memory(res["out"], 0)


@needs_neo
def test_level_3_loads_the_skeleton_set(tmp_path_factory):
    """Sortie du niveau 2 : niveau 3, les images changent."""
    room, block = next((r.number, i) for r in level.load(2).rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != level.load(2).kid_room)
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(2, room, tmp_path_factory.mktemp("level3"), NEO, kid=True,
                           frames=len(CLIMB) + 1, inputs=CLIMB, start=(room, block, "r"),
                           exit_open=True, view=(3, level.load(3).kid_room))
    assert all(line.split()[5:] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    assert mem[int(re.search(r"^POP_level = \$(\w+)", inc, re.M)[1], 16)] == 3
    assert_chset_in_memory(res["out"], 1)
    assert_overlay_in_memory(res["out"], 3)                 # lancé avec celui du niveau 2
    assert differences_outside_flames(res) == []


def assert_overlay_in_memory(out, n):
    mem = (out / "memory.dump").read_bytes()
    window = int(re.search(r"^OVL_ADDR = \$(\w+)", (out / "roomdata.inc").read_text(), re.M)[1], 16)
    code = roomtest_build.read_level(out / "storage/POP.BNK", n)[1]
    assert mem[window:window + len(code)] == code


# ---------------------------------------------------------------------------
# US-052 : niveau 3, lames et point de reprise
# ---------------------------------------------------------------------------
HALVED, IMPALED = 178, 177                   # postures « halve » et « impale »
SLICER_ROOM = 5
GAP = {**{(7, block): "floor" for block in range(5)}, (2, 9): "floor"}   # gouffre et grille


def level_3(tmp_path_factory, name, room, held, view=None, **options):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(3, room, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(held) + 1, inputs=held, view=view, **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["frames"] = [[int(v, 16) for v in f] for f in frame_lines(res["journal"])]
    assert len(res["frames"]) == len(held), res["journal"]
    assert all(f[4:] == [0, 0] for f in res["frames"]), res["journal"]
    return res


@needs_neo
def test_slicer_cuts_the_prince(tmp_path_factory):
    res = level_3(tmp_path_factory, "slicer", SLICER_ROOM, [0] * SETTLE + [LEFT] * 50,
                  start=(SLICER_ROOM, 7, "l"))
    assert res["frames"][-1][0] == HALVED
    assert res["var"]("KidStrength") == 0
    # hors l'invite « Press button to continue », écrite en bas après la mort
    assert [(x, y) for x, y in differences_outside_flames(res)
            if not (182 <= y < 190 and 68 <= x < 212)] == []


@needs_neo
def test_passing_the_first_gate_sets_the_checkpoint(tmp_path_factory):
    res = level_3(tmp_path_factory, "pass", 7, [0] * SETTLE + [LEFT] * 80, view=(3, 2),
                  start=(7, 7, "r"), pieces=GAP)          # « r » : startkid retourne le prince
    assert res["var"]("milestone") == 1


@needs_neo
def test_death_after_the_checkpoint_restarts_there(tmp_path_factory):
    held = [0] * SETTLE + [LEFT] * 90 + [BUTTON] * 3 + [0] * 9
    res = level_3(tmp_path_factory, "again", 7, held, view=(3, 2), start=(7, 7, "r"),
                  pieces={**GAP, (2, 5): "spikes"})
    dead = next(i for i, f in enumerate(res["frames"]) if f[0] == IMPALED)
    assert res["frames"][-1][0] != IMPALED and res["frames"][dead][3] == 2
    assert res["var"]("KidScrn") == 2 and res["var"]("KidStrength") == 3
    assert res["var"]("milestone") == 1


@needs_neo
def test_checkpoint_removes_the_loose_floor(tmp_path_factory):
    """STARTKID d'origine : reprise en salle 2, la dalle branlante de la salle 7 est retirée."""
    res = level_3(tmp_path_factory, "mile", 2, [0] * 30, milestone=True)
    assert res["var"]("KidScrn") == 2
    mem = (res["out"] / "memory.dump").read_bytes()
    piece = mem[0xB700 + level.OFF_BLUETYPE + 6 * 30 + 4] & level.IDMASK
    assert level.PIECES[piece] == "space"


# ---------------------------------------------------------------------------
# US-053 : squelette du niveau 3
# ---------------------------------------------------------------------------
SKEL_ROOM, BONES_BLOCK, SKELETON = 1, 15, 4                  # CharID 4
SKEL_FIGHT = (([0] * 20 + [UP] * 4 + [0] * 4 + [BUTTON] * 4) * 4)[:120]


def skeleton(tmp_path_factory, name, held, block=12, exit_open=True):
    res = level_3(tmp_path_factory, name, SKEL_ROOM, held, start=(SKEL_ROOM, block, "r"),
                  sword=True, exit_open=exit_open)
    mem = (res["out"] / "memory.dump").read_bytes()
    offset = 0xB700 + level.OFF_BLUETYPE + (SKEL_ROOM - 1) * 30 + BONES_BLOCK
    res["piece"] = level.PIECES[mem[offset] & level.IDMASK]
    return res


def outside_prompt(res):
    """Écarts hors pointe des flammes et hors l'invite affichée après la mort."""
    return [(x, y) for x, y in differences_outside_flames(res)
            if not (182 <= y < 190 and 68 <= x < 212)]


@needs_neo
def test_skeleton_rises_when_the_exit_is_open(tmp_path_factory):
    res = skeleton(tmp_path_factory, "rise", [0] * 22)
    assert res["var"]("ShadID") == SKELETON and res["var"]("ShadFace") != 86
    assert res["piece"] == "floor"                              # le tas d'os a disparu
    assert outside_prompt(res) == []


@needs_neo
def test_bones_stay_while_the_exit_is_closed(tmp_path_factory):
    res = skeleton(tmp_path_factory, "quiet", [0] * 30, exit_open=False)
    assert res["var"]("ShadFace") == 86 and res["piece"] == "bones"
    assert res["var"]("KidStrength") == 3


@needs_neo
def test_skeleton_kills_an_idle_prince(tmp_path_factory):
    res = skeleton(tmp_path_factory, "idle", [0] * 60)
    assert res["var"]("KidStrength") == 0
    assert outside_prompt(res) == []


@needs_neo
def test_fighting_the_skeleton_does_not_wound_it(tmp_path_factory):
    res = skeleton(tmp_path_factory, "duel", SKEL_FIGHT)
    assert res["var"]("OppStrength") == 3                       # invincible (STABCHAR)


# ---------------------------------------------------------------------------
# US-054 : niveau 4, décor du palais chargé selon le niveau
# ---------------------------------------------------------------------------
PALACE_SET = 2


@needs_neo
def test_level_4_loads_the_palace_set(tmp_path_factory):
    """Sortie du niveau 3 : le niveau 4 s'affiche avec le décor du palais, lu sur la clé."""
    room, block = next((r.number, i) for r in level.load(3).rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != level.load(3).kid_room)
    res = stairs(tmp_path_factory, "palace", 3, room, block, (4, level.load(4).kid_room))
    assert res["var"]("level") == 4 and res["var"]("BGset1") == 1
    assert_chset_in_memory(res["out"], PALACE_SET)
    # au palais, la pointe des flammes (US-048) remonte jusqu'à la ligne 4 de l'étage
    assert [(x, y) for x, y in differences_outside_flames(res) if y % 63 not in (4, 5)] == []


@needs_neo
@pytest.mark.parametrize("number", [r.number for r in level.load(4).rooms if r.guard])
def test_palace_guard_without_hal_error(tmp_path_factory, number):
    if NEO is None:
        pytest.skip("émulateur absent")
    guard = level.load(4).rooms[number - 1].guard
    res = roomtest_run.run(4, number, tmp_path_factory.mktemp("guard4"), NEO, kid=True,
                           frames=60, inputs=IDLE[:59], sword=True,
                           start=(number, guard.block // 10 * 10 + 1, "r"))
    assert all(line.split()[5:] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    assert_chset_in_memory(res["out"], PALACE_SET)          # intact après la partie


# ---------------------------------------------------------------------------
# US-055 : miroir du niveau 4, reflet et ombre
# ---------------------------------------------------------------------------
MIRROR_ROOM, MIRROR_BLOCK, EXIT_PLATE, SHADOW = 4, 4, 17, 1
WITH_MIRROR = {(MIRROR_ROOM, MIRROR_BLOCK): "mirror"}
JUMP = [0] * SETTLE + [LEFT] * 9 + [LEFT | UP] * 14 + [0] * 30


def mirror_room(tmp_path_factory, name, held, block, **options):
    """Le miroir est posé d'avance, sauf si PIECES est donné."""
    if NEO is None:
        pytest.skip("émulateur absent")
    options.setdefault("pieces", WITH_MIRROR)
    res = roomtest_run.run(4, MIRROR_ROOM, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(held) + 1, inputs=held, sword=True,
                           start=(MIRROR_ROOM, block, "r"), **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["piece"] = level.PIECES[mem[0xB700 + level.OFF_BLUETYPE
                                    + (MIRROR_ROOM - 1) * 30 + MIRROR_BLOCK] & level.IDMASK]
    res["chars"] = [e for e in res["fast_lists"]["mid"] if e[5] & 0x80]
    assert all(line.split()[5:] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    return res


def outside_meter(res):
    """Écarts hors flammes (au palais, dès la ligne 4) et hors la jauge, qui clignote."""
    return [(x, y) for x, y in differences_outside_flames(res)
            if y % 63 not in (4, 5) and y < 184]


@needs_neo
def test_mirror_shows_the_reflection(tmp_path_factory):
    res = mirror_room(tmp_path_factory, "reflect", ([0] * SETTLE + [LEFT] * 16 + [0] * 22)[:55], 6)
    assert len(res["chars"]) == 2                       # le prince et son reflet
    assert res["var"]("ShadFace") == 86                 # pas encore d'ombre
    assert outside_meter(res) == []


@needs_neo
def test_running_jump_through_the_mirror_frees_the_shadow(tmp_path_factory):
    res = mirror_room(tmp_path_factory, "jump", JUMP[:47], 9)
    assert res["var"]("ShadID") == SHADOW and res["var"]("ShadFace") != 86
    assert res["var"]("KidStrength") == 1               # l'ombre emporte sa force
    assert any(e[4] & 0x7F == 3 for e in res["chars"])  # ombre dessinée en contours
    assert outside_meter(res) == []


@needs_neo
def test_mirror_appears_when_the_exit_opens(tmp_path_factory):
    held = [0] * SETTLE + [LEFT] * 6 + [0] * 90         # un pas sur la dalle de sortie
    res = mirror_room(tmp_path_factory, "appear", held, EXIT_PLATE + 1, pieces=None)
    assert res["var"]("exitopen") and res["piece"] == "mirror"


# ---------------------------------------------------------------------------
# US-056 : code propre à un niveau chargé depuis la clé
# ---------------------------------------------------------------------------
@needs_neo
def test_every_level_has_its_code(tmp_path_factory):
    res = mirror_room(tmp_path_factory, "ovl", [0] * SETTLE, 6)
    out = tmp_path_factory.mktemp("codes")
    roomtest_build.build(out, 1, 1, play=True)                # tous les niveaux jouables
    code = {n: roomtest_build.read_level(out / "storage/POP.BNK", n)[1] for n in (1, 3, 4, 5, 8)}
    assert code[1] == code[5] == b"\x60\xea\xea" * 3            # aucun code : trois « rts »
    # un saut par routine présente : squelette, miroir, souris
    assert [code[n][0:9:3] for n in (3, 4, 8)] == [b"\x4c\x60\x60", b"\x60\x4c\x60",
                                                  b"\x60\x60\x4c"]
    assert_overlay_in_memory(res["out"], 4)


# ---------------------------------------------------------------------------
# US-062 : niveau 5, le voleur de potion (l'ombre, salle 24)
# ---------------------------------------------------------------------------
THIEF_ROOM, THIEF_FLASK, THIEF_PLATE = 24, 3, 17


def thief(tmp_path_factory, name, held):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(5, THIEF_ROOM, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(held) + 1, inputs=held,
                           start=(THIEF_ROOM, THIEF_PLATE, "r"))
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["flask"] = level.PIECES[mem[0xB700 + level.OFF_BLUETYPE
                                    + (THIEF_ROOM - 1) * 30 + THIEF_FLASK] & level.IDMASK]
    assert all(line.split()[5:] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    return res


STEP_ON_PLATE = [0] * SETTLE + [LEFT] * 6 + [0] * 97


@needs_neo
def test_shadow_comes_when_the_gate_opens(tmp_path_factory):
    res = thief(tmp_path_factory, "coming", STEP_ON_PLATE[:45])
    assert res["var"]("ShadID") == SHADOW and res["var"]("ShadFace") != 86
    assert any(e[4] & 0x7F == 3 and e[5] & 0x80 for e in res["fast_lists"]["mid"])   # contours
    assert res["flask"] == "flask" and outside_meter(res) == []


@needs_neo
def test_shadow_drinks_the_potion_and_leaves(tmp_path_factory):
    res = thief(tmp_path_factory, "stolen", STEP_ON_PLATE)
    assert res["flask"] == "floor" and res["var"]("ShadFace") == 86
    assert outside_meter(res) == []


@needs_neo
def test_stairs_of_level_4_lead_to_level_5(tmp_path_factory):
    old = level.load(4)
    room, block = next((r.number, i) for r in old.rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != old.kid_room)
    # un garde tient la sortie : le prince monte sans attendre
    res = stairs(tmp_path_factory, "level5", 4, room, block, (5, level.load(5).kid_room),
                 climb=CLIMB[SETTLE:])
    assert res["var"]("level") == 5 and res["var"]("KidScrn") == level.load(5).kid_room
    assert_overlay_in_memory(res["out"], 5)                 # le miroir n'y est plus
    # les bulles de la fiole (x 210-221) sont lues en avance d'une trame par la référence
    assert [(x, y) for x, y in differences_outside_flames(res)
            if not (210 <= x <= 221 and 45 <= y <= 59)] == []


@needs_neo
def test_truncated_set_file_is_reported(tmp_path_factory, monkeypatch):
    """US-065, US-069 : une lecture plus courte que prévu compte comme une erreur."""
    if NEO is None:
        pytest.skip("émulateur absent")
    package = roomtest_run.package

    def truncated(out, *args, **kwargs):
        program = package(out, *args, **kwargs)
        path = out / "storage/POP.BNK"
        data = path.read_bytes()
        start = int.from_bytes(data[4 * roomtest_build.BNK_SETS:][:4], "little")
        path.write_bytes(data[:start + 1000])     # au milieu du jeu 0
        return program

    monkeypatch.setattr(roomtest_run, "package", truncated)
    res = roomtest_run.run(1, GUARD_ROOM, tmp_path_factory.mktemp("court"), NEO, kid=True,
                           frames=3, start=(GUARD_ROOM, 12, "r"), boot_set=1)
    errors = [line.split()[5] for line in res["journal"].splitlines() if line.startswith("F ")]
    assert errors and all(e != "00" for e in errors)


# ---------------------------------------------------------------------------
# US-069 : banques sur la clé
# ---------------------------------------------------------------------------
def test_bank_file_holds_levels_and_sets(tmp_path):
    """Un seul fichier : les niveaux jouables avec leur code, puis les jeux d'images."""
    roomtest_build.build(tmp_path, 1, 1, play=True)
    storage = tmp_path / "storage"
    assert sorted(p.name for p in storage.iterdir()) == ["KIDGFX.BIN", "POP.BNK"]
    groups = roomtest_build.read_bank(storage / "POP.BNK")
    sets = range(roomtest_build.BNK_SETS, roomtest_build.BNK_GROUPS)
    assert sorted(groups) == [*roomtest_build.PLAYABLE_LEVELS, *sets]
    for n in roomtest_build.PLAYABLE_LEVELS:
        (address, data), (window, code) = groups[n]
        assert address == memmap.LEVEL and data == roomtest_build.initialised_level(n)
        assert memmap.COMBAT < window < window + len(code) <= memmap.MOVER
    for n in sets:
        assert len(groups[n]) == len(roomtest_build.CHSET_PARTS)


@needs_neo
def test_missing_bank_file_is_reported(tmp_path_factory, monkeypatch):
    """Sans POP.BNK, le niveau chargé avec le programme reste jouable et l'erreur est comptée."""
    if NEO is None:
        pytest.skip("émulateur absent")
    package = roomtest_run.package

    def without(out, *args, **kwargs):
        program = package(out, *args, **kwargs)
        (out / "storage/POP.BNK").unlink()
        return program

    monkeypatch.setattr(roomtest_run, "package", without)
    res = roomtest_run.run(1, GUARD_ROOM, tmp_path_factory.mktemp("sans"), NEO, kid=True,
                           frames=3, start=(GUARD_ROOM, 12, "r"))
    errors = [line.split()[5] for line in res["journal"].splitlines() if line.startswith("F ")]
    assert errors and all(e != "00" for e in errors)


# ---------------------------------------------------------------------------
# US-070 : niveau 6, le gros garde, l'ombre et la chute
# ---------------------------------------------------------------------------
FAT_ROOM, PLUNGE_ROOM = 6, 1


def level_6(tmp_path_factory, name, room, block, held, **options):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(6, room, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(held) + 1, inputs=held, start=(room, block, "l"), **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["frames"] = [[int(v, 16) for v in f] for f in frame_lines(res["journal"])]
    assert all(f[4:] == [0, 0] for f in res["frames"]), res["journal"]
    return res


@needs_neo
def test_stairs_of_level_5_lead_to_level_6(tmp_path_factory):
    # la salle 18 a la sortie du niveau 5 (la salle 7 est celle du départ)
    res = stairs(tmp_path_factory, "level6", 5, 18, 13, (6, level.load(6).kid_room))
    assert res["var"]("level") == 6 and res["var"]("KidScrn") == level.load(6).kid_room
    assert_chset_in_memory(res["out"], 3)                   # palais et gros garde
    assert differences_outside_flames(res) == []


@needs_neo
@pytest.mark.parametrize("frames", [12, 30])
def test_fat_guard_screen_matches(tmp_path_factory, frames):
    res = level_6(tmp_path_factory, f"fat{frames}", FAT_ROOM, 16, [0] * frames, sword=True)
    assert res["var"]("ShadFace") != 86
    assert outside_meter(res) == []
    assert_chset_in_memory(res["out"], 3)


@needs_neo
def test_shadow_waits_in_the_plunge_room(tmp_path_factory):
    res = level_6(tmp_path_factory, "shadow6", PLUNGE_ROOM, 18, [0] * 30)
    assert res["var"]("ShadID") == SHADOW and res["var"]("ShadFace") != 86
    assert outside_meter(res) == []


@needs_neo
@pytest.mark.parametrize("run, jump, shadow_x", [(6, False, 81), (10, True, 92)])
def test_shadow_steps_forward_when_the_prince_jumps(tmp_path_factory, run, jump, shadow_x):
    """ShadLevel6 : au saut en course, l'ombre appuie sur la dalle et avance. Le gouffre est
    comblé ici pour que l'élan soit possible depuis la salle 1."""
    held = [0] * SETTLE + [LEFT] * run + [LEFT | UP if jump else 0] * 14 + [0] * 40
    res = level_6(tmp_path_factory, f"saut{run}", PLUNGE_ROOM, 19, held,
                  pieces={(PLUNGE_ROOM, block): "floor" for block in (13, 14, 15, 16)})
    from popdata import asmbin
    address = asmbin.load("CTRL").symbols["ShadX"]
    assert (res["out"] / "memory.dump").read_bytes()[address] == shadow_x


@needs_neo
def test_falling_from_room_1_of_level_6_loads_level_7(tmp_path_factory):
    """Niveau 7 : le prince arrive en tombant de la salle 17 dans la salle 1. La protection
    contre la copie (« timebomb ») reste désarmée."""
    held = [0] * SETTLE + [LEFT] * 24 + [BUTTON] * 62        # bouton : s'agripper au rebord
    res = level_6(tmp_path_factory, "plunge", PLUNGE_ROOM, 19, held,
                  view=(7, level.load(7).room(17).down))
    assert any(f[0] == 106 for f in res["frames"])
    assert res["var"]("level") == res["var"]("NextLevel") == 7
    assert res["var"]("KidScrn") == level.load(7).room(17).down
    assert res["var"]("timebomb") == 0 and res["var"]("KidLife") == 0xFF
    assert res["frames"][-1][0] == 91                       # suspendu au rebord
    assert_chset_in_memory(res["out"], 0)                   # donjon et garde
    assert outside_meter(res) == []


# ---------------------------------------------------------------------------
# US-072 : niveau 7 et fin de l'apesanteur
# ---------------------------------------------------------------------------
@needs_neo
def test_float_potion_wears_off(tmp_path_factory):
    """DoKid d'origine : « wtlessflash » décompte l'apesanteur (200 trames)."""
    res = drink(tmp_path_factory, FLASK_BLOCK - 1, "r", potion=3)
    assert 0 < res["var"]("weightless") < 200
    assert res["errors"] == {"0000"}


def test_hal_code_is_the_same_for_every_set(tmp_path):
    """Seuls le répertoire et l'index sont rechargés avec un jeu : le code de la couche
    matérielle, avant eux, ne doit dépendre d'aucun jeu."""
    roomtest_build.build(tmp_path, 1, 1, kid=True)
    codes = []
    for n in range(len(roomtest_build.SETS)):
        directory = tmp_path / f"hal_set{n}"
        start = int(re.search(r"^slot_count\s*=\s*\$(\w+)", (directory / "hal.sym").read_text(),
                              re.M)[1], 16)
        codes.append((directory / "hal.bin").read_bytes()[:start - hal_build.HAL_ADDR])
    assert codes == [codes[0]] * len(codes)


@needs_neo
def test_stairs_of_level_3_lead_to_the_palace(tmp_path_factory):
    """Niveau 4 : le décor passe du donjon au palais en cours de partie."""
    old = level.load(3)
    room, block = next((r.number, i) for r in old.rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != old.kid_room)
    res = stairs(tmp_path_factory, "level4", 3, room, block, (4, level.load(4).kid_room))
    assert res["var"]("level") == 4
    assert_chset_in_memory(res["out"], 2)
    assert outside_meter(res) == []


# ---------------------------------------------------------------------------
# US-075 : niveau 8, la souris
# ---------------------------------------------------------------------------
MOUSE, MOUSE_ROOM, MOUSE_TIMER = 24, 16, 150


def level_8(tmp_path_factory, name, frames, timer):
    """Le prince attend en salle 16, sortie ouverte ; le compteur de la souris part de TIMER."""
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(8, MOUSE_ROOM, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=frames + 1, inputs=[0] * frames, start=(MOUSE_ROOM, 1, "r"),
                           exit_open=timer)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["frames"] = [[int(v, 16) for v in f] for f in frame_lines(res["journal"])]
    assert all(f[4:] == [0, 0] for f in res["frames"]), res["journal"]
    return res


@needs_neo
def test_no_mouse_before_its_time(tmp_path_factory):
    res = level_8(tmp_path_factory, "early", 30, 1)
    assert res["var"]("ShadFace") == 86                     # pas encore de souris
    assert res["var"]("exitopen") == 31                     # le compteur avance


@needs_neo
def test_the_mouse_comes_to_the_rescue(tmp_path_factory):
    res = level_8(tmp_path_factory, "mouse", 20, MOUSE_TIMER - 10)
    from popdata import asmbin
    assert res["var"]("ShadFace") != 86
    shadow = asmbin.load("CTRL").symbols["ShadPosn"]
    mem = (res["out"] / "memory.dump").read_bytes()
    assert mem[shadow] in (186, 187, 188)                   # posture de la souris
    assert any(e[3] & 0x7F in (0x44, 0x45, 0x46) for e in res["fast_lists"]["mid"])
    assert outside_meter(res) == []


@needs_neo
def test_the_mouse_opens_the_gate_and_leaves(tmp_path_factory):
    res = level_8(tmp_path_factory, "leaves", 60, MOUSE_TIMER - 5)
    mem = (res["out"] / "memory.dump").read_bytes()
    gate = mem[roomtest_build.LEVEL_ADDR + level.OFF_BLUESPEC + (MOUSE_ROOM - 1) * 30 + 3]
    assert gate > 100                                       # la grille est montée
    assert res["var"]("ShadFace") == 86                     # la souris est repartie


# ---------------------------------------------------------------------------
# US-076 : niveau 9
# ---------------------------------------------------------------------------
@needs_neo
def test_stairs_of_level_8_lead_to_level_9(tmp_path_factory):
    old = level.load(8)
    room, block = next((r.number, i) for r in old.rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != old.kid_room)
    res = stairs(tmp_path_factory, "level9", 8, room, block, (9, level.load(9).kid_room))
    assert res["var"]("level") == res["var"]("NextLevel") == 9
    assert res["var"]("KidScrn") == level.load(9).kid_room
    assert_chset_in_memory(res["out"], 0)                   # donjon et garde
    assert outside_meter(res) == []


def test_level_9_has_two_upside_down_potions():
    """Type 4 (écran retourné, pas encore rendu) : salles 7 et 10."""
    rooms = [r.number for r in level.load(9).rooms for t in r.tiles
             if level.PIECES[t.piece] == "flask" and t.spec == 4]
    assert rooms == [7, 10]


# ---------------------------------------------------------------------------
# US-077 : la potion qui retourne l'écran
# ---------------------------------------------------------------------------
@needs_neo
def test_upside_down_potion_turns_the_screen(tmp_path_factory):
    res = drink(tmp_path_factory, FLASK_BLOCK - 1, "r", potion=4)
    assert res["var"]("invert") == 0xFF
    assert res["errors"] == {"0000"}
    want = res["expected"]["screen"][::-1]                  # la référence, tête en bas
    diff = [(x, y) for y, (got, row) in enumerate(zip(res["screen"], want))
            for x, (a, b) in enumerate(zip(got, row))
            if a != b and (191 - y) % 63 not in (4, 5, 6, 7, 8) and 191 - y < 184]
    assert diff == []


# ---------------------------------------------------------------------------
# US-078 : niveaux 10 et 11 (palais et garde)
# ---------------------------------------------------------------------------
@needs_neo
@pytest.mark.parametrize("next_level", [10, 11])
def test_stairs_lead_to_the_last_palace_levels(tmp_path_factory, next_level):
    """L'écran est comparé au redessin complet : au niveau 10, la référence Python omet des
    pixels du décor (colonne 224) que le code d'origine dessine."""
    old = level.load(next_level - 1)
    room, block = next((r.number, i) for r in old.rooms for i, t in enumerate(r.tiles)
                       if level.PIECES[t.piece] == "exit" and r.number != old.kid_room
                       and r.guard is None)                 # un garde tuerait le prince
    kid_room = level.load(next_level).kid_room
    res, full = (stairs(tmp_path_factory, f"level{next_level}", next_level - 1, room, block,
                        (next_level, kid_room), redraw=redraw) for redraw in (False, True))
    assert res["var"]("level") == res["var"]("NextLevel") == next_level
    assert res["var"]("KidScrn") == kid_room
    assert_chset_in_memory(res["out"], 2)                   # palais et garde
    diff = [(x, y) for y, (got, want) in enumerate(zip(res["screen"], full["screen"]))
            for x, (a, b) in enumerate(zip(got, want))     # hors flammes et jauge, qui clignote
            if a != b and y % 63 not in (4, 5, 6, 7, 8) and y < 184]
    assert diff == []


# ---------------------------------------------------------------------------
# US-079 : niveau 12, l'ombre
# ---------------------------------------------------------------------------
SHADOW_ROOM = 15
# épée de la salle 15 déjà volée ; dalles fragiles remplacées : le prince arrive par la droite
SHADOW_FLOOR = {(15, 1): "floor", (15, 5): "floor", (15, 6): "floor"}
ARRIVE = [0] * 4 + [LEFT] * 10                             # passe sous x = 150 : l'ombre tombe
MERGE = ARRIVE + [0] * 26 + [DOWN] * 2 + [0] * 10 + [LEFT] * 28 + [0] * 36


def level_12(tmp_path_factory, name, held, room=SHADOW_ROOM, block=7, face="r", refused=0,
             **options):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(12, room, tmp_path_factory.mktemp(name), NEO, kid=True, sword=True,
                           frames=len(held) + 1, inputs=held, start=(room, block, face), **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    from popdata import asmbin
    symbols = asmbin.load("CTRL").symbols

    def var(n):
        m = re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)
        return mem[int(m[1], 16) if m else symbols[n]]

    res["var"], res["mem"] = var, mem
    assert all(int(line.split()[5], 16) <= refused and line.split()[6] == "00"
               for line in res["journal"].splitlines() if line.startswith("F "))
    return res


@needs_neo
def test_the_shadow_drops_when_the_prince_comes(tmp_path_factory):
    res = level_12(tmp_path_factory, "drop", ARRIVE + [0] * 12, pieces=SHADOW_FLOOR)
    assert res["var"]("ShadID") == SHADOW
    assert res["var"]("ShadY") == res["var"]("KidY") == 55  # posée au même étage
    assert outside_meter(res) == []


@needs_neo
def test_sheathing_and_touching_the_shadow_merges_them(tmp_path_factory):
    res = level_12(tmp_path_factory, "merge", MERGE, pieces=SHADOW_FLOOR)
    assert res["var"]("ShadID") == 0                        # l'ombre n'est plus là
    assert res["var"]("MaxKidStr") == res["var"]("KidStrength") == 4
    assert res["var"]("mergetimer") == 0xFF
    assert res["var"]("KidScrn") == SHADOW_ROOM and res["var"]("KidY") == 55
    assert outside_meter(res) == []


@needs_neo
def test_hurting_the_shadow_hurts_the_prince(tmp_path_factory):
    """« chgmeters » d'origine : au niveau 12, les deux perdent ensemble."""
    res = level_12(tmp_path_factory, "shared", ARRIVE + [0] * 80, pieces=SHADOW_FLOOR)
    assert res["var"]("KidStrength") < 3
    assert res["var"]("OppStrength") < 4


@needs_neo
def test_the_shadow_steals_the_sword(tmp_path_factory):
    """« cutright » d'origine : en quittant la salle 18 (sous celle de l'épée) par la droite,
    l'épée de la salle 15 disparaît."""
    cell = roomtest_build.LEVEL_ADDR + level.OFF_BLUETYPE + (SHADOW_ROOM - 1) * 30 + 1
    assert level.PIECES[level.load(12).room(SHADOW_ROOM).tiles[1].piece] == "sword"
    path = {(21, 8): "floor", (21, 9): "floor", **{(18, i): "floor" for i in range(10)},
            (19, 0): "floor", (19, 1): "floor", (19, 2): "floor"}
    res = level_12(tmp_path_factory, "steal", [RIGHT] * 60, room=21, block=8, face="l",
                   pieces=path)                     # US-080 : plus aucun blit refusé à l'entrée
    assert res["var"]("KidScrn") == 19
    assert res["mem"][cell] & level.IDMASK == level.PIECES.index("floor")


@needs_neo
def test_leaving_room_23_ends_level_12(tmp_path_factory):
    res = level_12(tmp_path_factory, "exit12", [0] * 6, room=23, block=17)
    assert res["var"]("level") == res["var"]("NextLevel") == 13


# ---------------------------------------------------------------------------
# US-081 : niveau 13, le vizir
# ---------------------------------------------------------------------------
VIZIER_ROOM = 1
PARRY_AND_STRIKE = ([0] * 6 + [UP] * 3 + [0] * 3 + [BUTTON] * 3) * 30


def level_13(tmp_path_factory, name, held, room=VIZIER_ROOM, block=4, **options):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(13, room, tmp_path_factory.mktemp(name), NEO, kid=True, sword=True,
                           strength=10, frames=len(held) + 1, inputs=held,
                           start=(room, block, "r"), **options)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    res["cells"] = lambda offset, number: mem[roomtest_build.LEVEL_ADDR + offset
                                             + (number - 1) * 30:][:30]
    assert all(line.split()[5:7] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    return res


@needs_neo
def test_the_vizier_fights(tmp_path_factory):
    res = level_13(tmp_path_factory, "vizier", [0] * 47)
    assert res["var"]("ShadID") == 2
    assert res["var"]("OppStrength") == 6
    assert res["var"]("KidStrength") < 10
    assert outside_meter(res) == []
    assert_chset_in_memory(res["out"], 5)                   # images du vizir


@needs_neo
def test_killing_the_vizier_opens_the_exit(tmp_path_factory):
    """« deadenemy » d'origine : la porte de la salle 3 s'ouvre en entier."""
    res = level_13(tmp_path_factory, "kill", PARRY_AND_STRIKE[:126], foe=2)
    assert res["var"]("OppStrength") == 0
    assert res["var"]("exitopen") == 1
    assert level.PIECES[level.load(13).room(3).tiles[13].piece] == "exit"
    assert res["cells"](level.OFF_BLUESPEC, 3)[13] == roomtest_build.EXIT_OPEN
    assert outside_meter(res) == []


@needs_neo
def test_loose_floors_crumble_above_the_start_room(tmp_path_factory):
    """« crumble » d'origine : les dalles de la salle 17, au-dessus de la 23, tombent."""
    loose = level.PIECES.index("loose")
    assert [t.piece for t in level.load(13).room(17).tiles[22:28]] == [loose] * 6
    res = level_13(tmp_path_factory, "crumble", [0] * 59, room=23)
    cells = res["cells"](level.OFF_BLUETYPE, 17)
    assert [c & level.IDMASK for c in cells[22:28]] == [level.PIECES.index("space")] * 6


# ---------------------------------------------------------------------------
# US-082 : niveau 14 et victoire
# ---------------------------------------------------------------------------
PRINCESS_PATH = {**{(1, i): "floor" for i in range(10)}, **{(5, i): "floor" for i in (7, 8, 9)}}
TO_PRINCESS = [LEFT] * 50


def level_14(tmp_path_factory, name, held):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(14, 1, tmp_path_factory.mktemp(name), NEO, kid=True,
                           frames=len(held) + 1, inputs=held, start=(1, 3, "r"),
                           pieces=PRINCESS_PATH)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    res["var"] = lambda n: mem[int(re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)[1], 16)]
    assert all(line.split()[5:7] == ["00", "00"]
               for line in res["journal"].splitlines() if line.startswith("F "))
    return res


@needs_neo
def test_stairs_lead_to_level_14(tmp_path_factory):
    old = level.load(13)
    block = next(i for i, t in enumerate(old.room(3).tiles) if level.PIECES[t.piece] == "exit")
    res = stairs(tmp_path_factory, "level14", 13, 3, block, (14, level.load(14).kid_room))
    assert res["var"]("level") == res["var"]("NextLevel") == 14
    assert res["var"]("KidScrn") == level.load(14).kid_room
    assert_chset_in_memory(res["out"], 6)                   # palais, images du vizir


@needs_neo
def test_reaching_the_princess_wins_and_freezes_the_game(tmp_path_factory):
    there, later = (level_14(tmp_path_factory, f"win{n}", TO_PRINCESS + [0] * n) for n in (0, 8))
    assert there["var"]("KidScrn") == 5 and there["var"]("level") == 14
    assert there["var"]("VisScrn") != 5                     # la salle n'est pas dessinée
    assert there["screen"][-10:] == later["screen"][-10:]


@needs_neo
def test_a_button_after_the_victory_starts_a_new_game(tmp_path_factory):
    res = level_14(tmp_path_factory, "again", TO_PRINCESS + [0] * 5 + [BUTTON] * 2 + [0] * 8)
    assert res["var"]("level") == res["var"]("NextLevel") == 1
    assert res["var"]("KidScrn") == level.load(1).kid_room
    assert res["var"]("gotsword") == 0 and res["var"]("KidStrength") == 3



# ---------------------------------------------------------------------------
# US-083 : la limite de temps (KEEPTIME, SHOWTIME, « YouLose » d'origine)
# ---------------------------------------------------------------------------
MINUTE = 725                                                # trames par « minute » (SPECIALK.S)


def timed(tmp_path_factory, name, clock, frames, after=()):
    """Niveau 1, départ habituel ; `clock` trames déjà écoulées."""
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, 1, tmp_path_factory.mktemp(name), NEO, kid=True, frames=frames + len(after) + 1,
                           inputs=[0] * frames + list(after), start=(1, 3, "r"), clock=clock)
    mem = (res["out"] / "memory.dump").read_bytes()
    inc = (res["out"] / "roomdata.inc").read_text()
    sym = (res["out"] / "roomtest.sym").read_text()

    def var(n):
        if (m := re.search(rf"^POP_{n} = \$(\w+)", inc, re.M)):
            return mem[int(m[1], 16)]
        return mem[int(re.search(rf"^{n}\s*= \$(\w+)", sym, re.M | re.I)[1], 16)]

    res["var"], res["mem"] = var, mem
    return res


@needs_neo
def test_the_clock_runs_while_the_prince_lives(tmp_path_factory):
    res = timed(tmp_path_factory, "tick", 100, 8)
    assert 106 <= res["var"]("FrameCount") <= 108           # une trame de plus par tour de boucle


@needs_neo
def test_the_time_is_announced_in_minutes(tmp_path_factory):
    """À 5 minutes de la fin, « 5 minutes left » : message 3 (TimeMsg), MinLeft en BCD."""
    res = timed(tmp_path_factory, "announce", 55 * MINUTE - 3, 12)
    assert res["var"]("message") == 3 and res["var"]("MinLeft") == 5
    assert res["var"]("won") == 0


@needs_neo
def test_running_out_of_time_loses_the_game(tmp_path_factory):
    res = timed(tmp_path_factory, "late", 60 * MINUTE - 3, 12)
    assert res["var"]("MinLeft") == 0 and res["var"]("SecLeft") == 0
    assert res["var"]("won") in (1, 2)                      # partie figée, comme la victoire


@needs_neo
def test_a_new_game_after_the_time_is_up_restarts_the_clock(tmp_path_factory):
    res = timed(tmp_path_factory, "newgame", 60 * MINUTE - 3, 40, after=[BUTTON] * 2 + [0] * 8)
    assert res["var"]("won") == 0 and res["var"]("level") == 1
    assert res["var"]("FrameCount") < 40 and res["var"]("MinLeft") == 0x60   # BCD : 60 minutes


# ---------------------------------------------------------------------------
# US-013 / US-022 : les sons passent par le synthétiseur
# ---------------------------------------------------------------------------
def played_sounds(res):
    sym = (res["out"] / "hal" / "hal.sym").read_text()
    mem = (res["out"] / "memory.dump").read_bytes()
    return mem[int(re.search(r"^hal_sounds\s*= \$(\w+)", sym, re.M)[1], 16)]


@needs_neo
def test_footsteps_are_played_without_an_error(tmp_path_factory):
    if NEO is None:
        pytest.skip("émulateur absent")
    res = roomtest_run.run(1, 1, tmp_path_factory.mktemp("steps"), NEO, kid=True, frames=31,
                           inputs=[LEFT] * 30, start=(1, 3, "r"))
    assert played_sounds(res) >= 3                          # DoFootstep, à chaque pas
    assert all(line.split()[5] == "00" for line in res["journal"].splitlines() if line.startswith("F "))


@needs_neo
def test_no_sound_when_the_prince_stands_still(tmp_path_factory):
    """Après son entrée (quelques pas), le prince immobile ne fait plus de bruit."""
    if NEO is None:
        pytest.skip("émulateur absent")
    counts = [played_sounds(roomtest_run.run(1, 1, tmp_path_factory.mktemp(f"quiet{n}"), NEO, kid=True,
                                             frames=n + 1, inputs=[0] * n, start=(1, 3, "r")))
              for n in (25, 60)]
    assert counts[0] == counts[1]


PARRY = [0] * 20 + ([UP] + [0] * 2) * 27                     # parades répétées


@needs_neo
def test_a_blocked_strike_clashes(tmp_path_factory):
    """US-085 : ADDSFX d'origine, le choc des lames quand le coup du garde est paré.

    ZEROSOUND ne remet à zéro que le compteur : le dernier son reste lisible dans la table."""
    res = fight(tmp_path_factory, PARRY, 101)
    assert res["var"]("ShadPosn") == 167                      # le garde vient d'être paré
    inc = (res["out"] / "roomdata.inc").read_text()
    table = int(re.search(r"^POP_soundtable = \$(\w+)", inc, re.M)[1], 16)
    assert (res["out"] / "memory.dump").read_bytes()[table + 1] == 18      # SwordClash2
    assert res["errors"] == {"0000"}                          # ton accepté par le firmware
