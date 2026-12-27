"""US-034 : textes de l'histoire, scènes de la princesse, et passage d'état entre les programmes."""
import re
import shutil
import struct
import subprocess
import sys

import pytest

import airs
import roomtest_run
import scenes
import scenes_build as sb
import titre_build
from clavier import needs_keys, type_keys
from popdata import level, memmap

pytest.importorskip("py65")
OPENING = 0


# ---- relevé et composition --------------------------------------------------------------------------
@pytest.mark.parametrize("scene, frames, songs", [(0, 218, [7, 8, 9, 10, 11, 12]), (1, 52, [13]), (2, 52, [16]), (4, 72, []),
                                                  (6, 102, [14]), (7, 74, [15]), (8, 110, [16])])
def test_the_original_code_plays_each_scene_to_its_end(scene, frames, songs):
    seen = scenes.record(scene, 3)
    assert len(seen) == frames and [f["song"][0] for f in seen if "song" in f] == songs


def test_the_ominous_scene_needs_the_last_minutes():
    assert len(scenes.record(5, 7)) == 84 and scenes.record(5, 6) == scenes.record(1, 6)


def test_the_hourglass_follows_the_time_left():
    glass = {g: next(f["GlassState"] for f in scenes.record(1, g) if f["bg"]) for g in sb.GLASSES}
    assert glass == {g: g for g in sb.GLASSES}


def test_isolated_pixels_are_coloured_and_neighbours_are_white():
    row = [0b0000101, 0x80 | 0b0000010, 0b0000011] + [0] * 37
    line = scenes.colours([row])[0]
    assert line[:3] == [scenes.VIOLET] * 3 and line[8] == scenes.BLUE and line[14:16] == [scenes.WHITE] * 2
    assert set(line[16:]) == {scenes.BLACK}


# ---- fichiers ----------------------------------------------------------------------------------------
def read(data):
    """[(trames, éclair, tons, écran 320x240)] d'un fichier de scène ; contrôle les adresses."""
    screen, at, out = [[None] * 320 for _ in range(240)], 48, []
    while True:
        size = struct.unpack_from("<H", data, at)[0]
        at += 2
        if not size:
            assert at == len(data)
            return out
        rec = data[at:at + size]
        assert len(rec) == size and sb.BUFFER + size <= sb.BUFFER_END
        at += size
        ticks, flash, n_tones, n_boxes = rec[:4]
        tones = [struct.unpack_from("<BHBBB", rec, 4 + 6 * k) for k in range(n_tones)]
        for k in range(n_boxes):
            address, page, pad, stride, form, _, _, h, w, x, y = struct.unpack_from("<HBBHBBBBHHB", rec, 4 + 6 * n_tones + 15 * k)
            assert (page, pad, form, stride * 2) == (0, 0, 1, w) and x + w <= 320 and y + h <= 240
            source = address - sb.BUFFER
            assert source + stride * h <= size
            for j in range(h):
                line = rec[source + j * stride:source + (j + 1) * stride]
                screen[y + j][x:x + w] = [v for b in line for v in (b >> 4, b & 15)]
        out.append((ticks, flash, tones, [line[:] for line in screen]))


@pytest.fixture(scope="module")
def files():
    return sb.files()


@pytest.mark.parametrize("scene, glass", [(0, 3), (1, 5), (7, 3)])
def test_a_file_gives_back_the_composed_screens(files, scene, glass):
    frames, _ = sb.with_music(scenes.record(scene, glass), scene)
    wanted = [scenes.colours(rows) for rows in scenes.compose(frames, scene)]
    got = [screen for _, flash, _, screen in read(files[f"S{scene}_{glass}.BIN"]) if flash != 0x80]
    assert len(got) == len(wanted)
    for seen, screen in zip(got, wanted):
        assert [line[sb.X0:sb.X0 + 280] for line in seen[sb.Y0:sb.Y0 + 192]] == screen


def test_every_file_is_complete_and_no_tone_overlaps_the_next(files):
    assert len(files) == 31
    for name, data in files.items():
        now, busy, pending = 0, [0, 0, 0], [[], [], []]
        for ticks, _, tones, _ in read(data):
            for channel, f, cs, kind, volume in tones:
                start = max(now * 100 / 60, busy[channel])
                busy[channel] = start + (cs // 2 + 1) * 2       # durée jouée par le firmware (sndmanager.cpp)
                pending[channel] = [e for e in pending[channel] if e > now * 100 / 60] + [busy[channel]]
                assert len(pending[channel]) <= 32 and 0 <= volume <= 10 and 30 < f < 4000, name
            now += ticks
        assert max(busy) <= now * 100 / 60 + 1, name


def test_every_note_is_played_at_its_time(files):
    """La file de chaque canal, vidée par le son au rythme des trames : chaque note tombe à son instant."""
    _, songs = sb.with_music(scenes.record(OPENING, 3), OPENING)
    for name, wanted in (("TXT1.BIN", airs.tones(airs.STORY[4], 20)), ("TXT3.BIN", airs.tones(airs.STORY[6], 20)),
                         ("S0_3.BIN", [t for at, song in songs for t in airs.tones(song, at)])):
        now, busy, heard = 0, [0, 0, 0], [[], [], []]
        for ticks, _, tones, _ in read(files[name]):
            for channel, f, cs, _, volume in tones:
                start = max(now * 100 / 60, busy[channel])
                busy[channel] = start + (cs // 2 + 1) * 2       # durée jouée par le firmware (sndmanager.cpp)
                if volume:
                    heard[channel].append((start, f))
            now += ticks
        for channel in (0, 1):
            expected = [(t[0], t[2]) for t in sorted(wanted) if t[1] == channel]
            assert [f for _, f in heard[channel]] == [f for _, f in expected]
            assert all(abs(a - b) < 4 for (a, _), (b, _) in zip(heard[channel], expected)), name


def test_the_thunder_and_five_flashes_come_with_the_hourglass(files):
    out = read(files["S0_3.BIN"])
    flashes = [k for k, (_, flash, *_) in enumerate(out) if flash == 1]
    assert len(flashes) == 5 and all(out[k + 1][1] == 0x80 for k in flashes)
    assert [b - a for a, b in zip(flashes, flashes[1:])] == [2] * 4
    noise = [k for k, (_, _, tones, _) in enumerate(out) for t in tones if t[3] == airs.NOISE]
    assert len(noise) == len(airs.THUNDER) and noise[0] == flashes[0]


def test_the_texts_last_twenty_seconds(files):
    for n in (1, 2, 3):
        out = read(files[f"TXT{n}.BIN"])
        assert sum(ticks for ticks, *_ in out) == 1200
        assert {v for line in out[0][3] for v in line} == {0, 1, 2}


def test_the_tunes_stay_in_their_scale_and_both_voices_end_together():
    for song in [*airs.SCENES.values(), *airs.STORY.values()]:
        chant, bass = (airs.notes(t) for t in song[1:])
        assert {n % 12 for n, _ in chant + bass if n is not None} <= {2, 3, 6, 7, 8, 9, 10, 0}, song[0]
        assert sum(n for _, n in bass) <= sum(n for _, n in chant), song[0]


def test_each_step_leads_to_a_program():
    for step in (sb.START, sb.VICTORY, sb.TIME_UP, *sb.BEFORE_LEVEL.values()):
        for column in (1, 2):
            at = step
            for _ in range(5):
                at = sb.STEPS[at][column] if at < sb.GAME else at
            assert at == (sb.TITLE if step in (sb.VICTORY, sb.TIME_UP) else sb.GAME)


# ---- la couche matérielle : hal_scene et hal_resume ------------------------------------------------------
@pytest.fixture(scope="module")
def title(tmp_path_factory):
    if not shutil.which("64tass"):
        pytest.skip("64tass absent")
    return titre_build.package(tmp_path_factory.mktemp("scenes"))


def symbols(path):
    return {k.lower(): int(v, 16) for k, v in re.findall(r"^(\S+)\s*=\s*\$([0-9a-fA-F]+)", path.read_text(), re.M)}


def call(title, entry, a=0, x=0xF0, **values):
    """Exécute une routine de la HAL jusqu'à son retour, ou jusqu'au chargement d'un programme ($0300)."""
    from py65.devices.mpu65c02 import MPU
    hal = title.parent / "jeu/hal"
    sym, pop = symbols(hal / "hal.sym"), symbols(hal / "halcfg.inc")
    ram = [0] * 0x10000
    data = (hal / "hal.bin").read_bytes()
    ram[memmap.HAL:memmap.HAL + len(data)] = data
    ram[pop["pop_getminleft"]] = 0x60
    for name, v in values.items():
        at = pop.get(name.lower()) or sym[name.lower()]
        ram[at:at + len(v)] = v
    cpu = MPU(memory=ram, pc=sym[entry])
    cpu.a, cpu.x, cpu.sp = a, x, 0xEF
    ram[0x1F0], ram[0x1F1] = 0xFE, 0x00
    while cpu.pc not in (0x00FF, 0x0300):
        cpu.step()
    return cpu, ram, pop


@pytest.mark.parametrize("minutes, glass", [(0x60, "3"), (0x41, "3"), (0x40, "4"), (0x21, "4"), (0x20, "5"), (0x11, "5"), (0x10, "6"),
                                            (0x06, "6"), (0x05, "7"), (0x00, "7")])
def test_a_scene_receives_the_settings_the_state_and_the_hourglass(title, minutes, glass):
    cpu, ram, _ = call(title, "hal_scene", 4, 0xE7, pop_MinLeft=[minutes], pop_origstrength=[5], pop_FrameCount=[0x34, 0x12],
                       pop_NextTimeMsg=[2], pop_timerequest=[1], hal_cfg=[70, 1, 2, 3, 4, 5])
    assert cpu.pc == 0x0300
    assert ram[memmap.XFER:memmap.XFER + 14] == [sb.BEFORE_LEVEL[4], ord(glass), 70, 1, 2, 3, 4, 5, 4, 5, 0x34, 0x12, 2, 1]
    name = ram[0x301] | ram[0x306] << 8
    assert bytes(ram[name + 1:name + 1 + ram[name]]) == b"SCENE.NEO"
    code = ram[0x300:0x340]
    assert [0xA2, 0xE7, 0x9A] in [code[k:k + 3] for k in range(60)]       # ldx #pile, txs


def test_only_some_levels_have_a_scene(title):
    for event in range(2, 17):
        cpu, ram, _ = call(title, "hal_scene", event)
        step = {**sb.BEFORE_LEVEL, 15: sb.VICTORY, 16: sb.TIME_UP}.get(event)
        assert cpu.pc == (0x00FF if step is None else 0x0300)
        assert step is None or ram[memmap.XFER] == step


def test_the_game_takes_its_state_back_once(title):
    cpu, ram, pop = call(title, "hal_resume", hal_state=[4, 5, 0x34, 0x12, 2, 1])
    assert cpu.a == 4 and not cpu.p & cpu.ZERO and ram[pop["pop_origstrength"]] == 5
    assert [ram[pop[f"pop_{n}"]] for n in ("framecount", "nexttimemsg", "timerequest")] == [0x34, 2, 1]
    assert ram[symbols(title.parent / "jeu/hal/hal.sym")["hal_state"]] == 0
    cpu = call(title, "hal_resume")[0]
    assert cpu.a == 0 and cpu.p & cpu.ZERO


# ---- dans l'émulateur, avec de vraies frappes ---------------------------------------------------------------
def start_scene(title, step, glass="3", state=(0,) * 6, cfg=(50, 0, 0, 0, 0, 0)):
    """SCENE.NEO lancé seul, avec le bloc que lui donnerait l'appelant."""
    out = title.parent
    (out / "xfer.bin").write_bytes(bytes([step, ord(glass), *cfg, *state]))
    subprocess.run([sys.executable, str(sb.HERE / "mkneo.py"), str(out / "ESSAI.NEO"), f"{sb.ADDRESS:x}:{out / 'scene.bin'}",
                    f"{memmap.XFER:x}:{out / 'xfer.bin'}", "--exec", f"{sb.ADDRESS:x}"], check=True)
    return out / "ESSAI.NEO"


def game(title, mem):
    """Lit une variable du jeu dans l'image de la mémoire."""
    pop = symbols(title.parent / "jeu/roomdata.inc")
    return lambda name: mem[pop[f"pop_{name.lower()}"]]


def player(title, mem):
    sym = symbols(title.parent / "scene.sym")
    return lambda name: mem[sym[name]]


def in_title(title, mem):
    """Le programme du titre est en mémoire (ses premiers octets)."""
    code = (title.parent / "titre.bin").read_bytes()[:64]
    return mem[0x0800:0x0800 + 64] == code


@needs_keys
def test_the_opening_plays_without_an_error(title):
    ended, mem = type_keys(start_scene(title, 1), *["wait"] * 6)
    see = player(title, mem)
    assert not ended and see("errors") == 0 and see("flashes") == 5 and see("tones") > 60
    at = symbols(title.parent / "scene.sym")["frames"]
    assert see("step") == 1 and mem[at] | mem[at + 1] << 8 > 200


@needs_keys
def test_a_key_skips_the_story_and_starts_level_1(title):
    for step in (0, 1, 2):
        ended, mem = type_keys(start_scene(title, step), "wait", "space", "wait")
        see = game(title, mem)
        assert not ended and see("level") == 1 and see("gotsword") == 0 and see("KidStrength") == 3


@needs_keys
def test_after_a_scene_the_game_resumes_with_its_state_and_settings(title):
    cfg, state = (70, 0x0D, 0x0F, 0x0C, 0x0E, 0x2C), (4, 5, 0x00, 0x12, 2, 0)
    ended, mem = type_keys(start_scene(title, sb.BEFORE_LEVEL[4], "4", state, cfg), "wait", "space", "wait")
    see = game(title, mem)
    hal = symbols(title.parent / "jeu/hal/hal.sym")["hal_cfg"]
    assert not ended and tuple(mem[hal:hal + 6]) == cfg
    assert see("level") == see("NextLevel") == 4 and see("KidStrength") == 5 and see("gotsword") == 1
    pop = symbols(title.parent / "jeu/roomdata.inc")["pop_framecount"]
    assert 0x1200 <= mem[pop] | mem[pop + 1] << 8 < 0x1300


@needs_keys
def test_the_end_of_the_story_goes_back_to_the_title(title):
    ended, mem = type_keys(start_scene(title, sb.VICTORY), "wait", "space")
    see = player(title, mem)
    assert not ended and see("step") == sb.VICTORY + 1 and see("errors") == 0      # le texte final
    for step, keys in ((sb.VICTORY, ("wait", "space", "wait", "space", "wait")), (sb.TIME_UP, ("wait", "space", "wait"))):
        ended, mem = type_keys(start_scene(title, step), *keys)
        assert not ended and in_title(title, mem)


def near(title, tmp_path, level_no, room, start, **options):
    """Le jeu lancé au NIVEAU, le prince placé en START, avec les scènes et le jeu complet sur la clé."""
    program = roomtest_run.package(tmp_path / "jeu", level_no, room, "ESSAI.NEO", play=True, start=start, **options)
    for f in sorted((title.parent / "storage").iterdir()):
        if not (program.parent / "storage" / f.name).exists():
            shutil.copy(f, program.parent / "storage" / f.name)
    return program


@needs_keys
def test_climbing_the_stairs_of_level_1_shows_a_scene_then_level_2(title, tmp_path):
    old = level.load(1)
    room = 9
    block = next(i for i, t in enumerate(old.room(room).tiles) if level.PIECES[t.piece] == "exit")
    program = near(title, tmp_path, 1, room, (room, block, "r"), exit_open=True)
    ended, mem = type_keys(program, "hold:Up", "wait")
    see = player(title, mem)
    assert not ended and mem[memmap.XFER] == see("step") == sb.BEFORE_LEVEL[2] and see("errors") == 0
    ended, mem = type_keys(program, "hold:Up", "wait", "space", "wait")
    see = game(title, mem)
    assert not ended and see("level") == 2 and see("gotsword") == 1 and see("KidStrength") == 3


@needs_keys
def test_reaching_the_princess_shows_the_ending(title, tmp_path):
    path = {**{(1, i): "floor" for i in range(10)}, **{(5, i): "floor" for i in (7, 8, 9)}}
    program = near(title, tmp_path, 14, 1, (1, 0, "l"), pieces=path)
    ended, mem = type_keys(program, "hold:Left", "wait")      # touche encore tenue à l'arrivée
    see = player(title, mem)
    assert not ended and mem[memmap.XFER] == sb.VICTORY and see("step") == sb.VICTORY and see("errors") == 0


@needs_keys
def test_a_level_started_alone_goes_on_without_the_scenes(tmp_path):
    """« make run LEVEL=1 » : SCENE.NEO n'est pas là, le niveau 2 suit directement."""
    block = next(i for i, t in enumerate(level.load(1).room(9).tiles) if level.PIECES[t.piece] == "exit")
    program = roomtest_run.package(tmp_path, 1, 9, "ESSAI.NEO", play=True, start=(9, block, "r"), exit_open=True)
    ended, mem = type_keys(program, "hold:Up", "wait", "wait")
    assert not ended and mem[symbols(tmp_path / "roomdata.inc")["pop_level"]] == 2
