#!/usr/bin/env python3
"""Construit SCENE.NEO et ses fichiers : textes de l'histoire et scènes de la princesse (US-034).

Usage : tools/scenes_build.py [-o DOSSIER]     (défaut build/scenes)

Étapes : au départ, premier texte, scène du vizir, second texte, puis le niveau 1 ; avant les niveaux
2, 4, 6, 8, 9 et 12, une scène choisie d'après le temps restant ; à la victoire, les retrouvailles
et le texte final ; quand le temps est écoulé, la chambre vide. Une touche passe à la suite.
"""
import argparse
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import airs  # noqa: E402
import scenes  # noqa: E402
from popdata import memmap  # noqa: E402

ADDRESS, BUFFER, BUFFER_END = 0x0800, 0x1000, 0xF800
XFER, HAL_XFER = memmap.XFER, 12                  # bloc confié d'un programme à l'autre : réglages et état
X0, Y0 = 20, 24                                   # zone de jeu, comme dans le jeu
GAME, TITLE = 0x80, 0x81
# étape : (nom du fichier, « ? » : chiffre du sablier ; suite ; suite si une touche l'interrompt)
STEPS = [("TXT1", 1, GAME), ("S0_3", 2, GAME), ("TXT2", GAME, GAME), ("S7_3", 4, 4), ("TXT3", TITLE, TITLE),
         ("S6_3", TITLE, TITLE), ("S1_?", GAME, GAME), ("S2_?", GAME, GAME), ("S8_?", GAME, GAME),
         ("S4_?", GAME, GAME), ("S5_?", GAME, GAME)]
START, VICTORY, TIME_UP = 0, 3, 5
BEFORE_LEVEL = {2: 6, 4: 7, 6: 6, 8: 8, 9: 9, 12: 10}       # TOPCTRL.S : scènes 1, 2, 3 (= 1), 8, 4, 5
GLASSES = tuple(scenes.MINUTES)
PALETTE = [(0, 0, 0), (255, 255, 255), (255, 68, 253), (20, 245, 60), (20, 207, 253), (255, 106, 60)]
TEXT_PALETTES = {1: [(0, 0, 90), (255, 255, 255), (255, 210, 60)], 3: [(90, 0, 0), (255, 255, 255), (255, 210, 60)]}
TEXT_PALETTES[2] = TEXT_PALETTES[1]
TEXT_TIME = 2000                                  # centièmes
# zones redessinées à part, en pixels : flammes, sablier, étoiles ; le reste forme un seul rectangle
REGIONS = ((88, 100, 98, 116), (174, 100, 192, 116), (132, 121, 154, 155), (12, 96, 22, 118))


def rectangles(before, after):
    """[(x, y, largeur, hauteur)], x et largeur pairs, qui couvrent les différences."""
    boxes = {}
    for y, (old, new) in enumerate(zip(before, after)):
        if old == new:
            continue
        for x, (a, b) in enumerate(zip(old, new)):
            if a != b:
                n = next((n for n, (l, t, r, d) in enumerate(REGIONS) if l <= x < r and t <= y < d), -1)
                l, t, r, d = boxes.get(n, (x, y, x, y))
                boxes[n] = min(l, x), min(t, y), max(r, x), max(d, y)
    return [(l & ~1, t, (r | 1) + 1 - (l & ~1), d + 1 - t) for l, t, r, d in boxes.values()]


def encode(frames, tones, palette, x0, y0):
    """Octets d'un fichier. FRAMES : [(centièmes, écran ou None s'il ne change pas, éclair)]."""
    out = bytearray(b"".join(bytes(c) for c in palette).ljust(48, b"\0"))
    before, t, ticks, queue, busy = None, 0, 0, sorted(tones), {}
    for cs, screen, flash in frames:
        t += cs
        length = round(t * 60 / 100) - ticks
        ticks += length
        now = []
        while queue and queue[0][0] < t:
            start, channel, f, duration, kind, volume = queue.pop(0)
            first, end = airs.ticks(start), airs.ticks(start + duration)
            gap = first - max(busy.get(channel, 0), airs.ticks(t - cs))   # silence avant la note : la file reste à l'heure
            if gap > 0:
                now.append(struct.pack("<BHBBB", channel, 100, airs.asked(gap), airs.SQUARE, 0))
            busy[channel] = end
            now.append(struct.pack("<BHBBB", channel, f, airs.asked(end - first), kind, volume))
        if screen is None:
            boxes = []
        elif before is None:
            boxes = [(0, 0, len(screen[0]), len(screen))]
        else:
            boxes = rectangles(before, screen)
        head = bytes([length, flash, len(now), len(boxes)]) + b"".join(now)
        address, table, data = BUFFER + len(head) + 15 * len(boxes), b"", b""
        for x, y, w, h in boxes:
            pixels = b"".join(bytes(a << 4 | b for a, b in zip(line[x:x + w:2], line[x + 1:x + w:2])) for line in screen[y:y + h])
            table += struct.pack("<HBBHBBBBHHB", address + len(data), 0, 0, w // 2, 1, 0, 0, h, w, x0 + x, y0 + y)
            data += pixels
        record = head + table + data
        assert 0 < length < 126 and BUFFER + len(record) <= BUFFER_END
        out += struct.pack("<H", len(record)) + record
        before = screen or before
    assert not queue, "des notes après la fin"
    return bytes(out) + b"\0\0"


def duration(frame):
    """Centièmes de seconde d'une image (PAUSE d'origine)."""
    return 8 + frame["SPEED"] // 8


def with_music(frames, scene):
    """(images, [(début en centièmes, air)]) : la scène attend la fin de chaque air, comme l'original ;
    s'il manque des images, la dernière est répétée (flammes, étoiles et sable continuent)."""
    numbers = airs.STORY if scene == 0 else airs.SCENES
    out, songs, t, wait = [], [], 0, None
    for k, frame in enumerate(frames):
        out.append(frame)
        t += duration(frame)
        if frame.get("song"):
            song = numbers[frame["song"][0]]
            songs.append((t, song))
            wait = (k + frame["song"][1], t + airs.duration(song))
        if wait and k == wait[0]:
            while t < wait[1]:
                out.append(frame)
                t += duration(frame)
            wait = None
    return out, songs


def scene_file(scene, glass):
    frames, songs = with_music(scenes.record(scene, glass), scene)
    screens = [scenes.colours(rows) for rows in scenes.compose(frames, scene)]
    tones = [tone for start, song in songs for tone in airs.tones(song, start)]
    timed = [(duration(f), screen, 0) for f, screen in zip(frames, screens)]
    if scene == 0:                                # le sablier apparaît : cinq éclairs, comme l'original, et le tonnerre
        k = next(k for k, f in enumerate(frames) if f["bg"])
        tones += airs.thunder(sum(cs for cs, *_ in timed[:k]))
        flashing = []
        for cs, screen, _ in timed[k:k + 5]:
            flashing += [(cs // 2, screen, 1), (cs - cs // 2, screen, 0x80)]
        timed[k:k + 5] = flashing
    return encode(timed, tones, PALETTE, X0, Y0)


def text_file(n):
    from PIL import Image
    image = Image.open(ROOT / f"assets/texte{n}.png")
    if image.mode != "P" or image.size != (320, 240):
        raise ValueError(f"texte{n}.png : image 320x240 à palette attendue")
    pixels = image.tobytes()
    screen = [list(pixels[y * 320:(y + 1) * 320]) for y in range(240)]
    song = airs.STORY[3 + n]
    return encode([(100, screen, 0)] + [(100, None, 0)] * (TEXT_TIME // 100 - 1), airs.tones(song, 20), TEXT_PALETTES[n], 0, 0)


def files():
    """{nom: octets} de tous les fichiers, gardés dans build/scenes tant que leurs sources ne changent pas."""
    cache = ROOT / "build/scenes"
    sources = [Path(__file__), HERE / "scenes.py", HERE / "airs.py", *(ROOT / f"assets/texte{n}.png" for n in (1, 2, 3))]
    mark = hashlib.sha1(b"".join(p.read_bytes() for p in sources)).hexdigest()
    names = {f"TXT{n}.BIN": (text_file, n) for n in (1, 2, 3)}
    names.update({f"S{s}_3.BIN": (scene_file, s, 3) for s in (0, 6, 7)})
    names.update({f"S{s}_{g}.BIN": (scene_file, 1 if s == 5 and g < 7 else s, g) for s in (1, 2, 8, 4, 5) for g in GLASSES})   # PlayCut5 = PlayCut1 tant qu'il reste du temps
    done = cache / "marque"
    if not done.exists() or done.read_text() != mark or not all((cache / n).exists() for n in names):
        cache.mkdir(parents=True, exist_ok=True)
        done.unlink(missing_ok=True)
        for name, (make, *args) in names.items():
            (cache / name).write_bytes(make(*args))
        done.write_text(mark)
    return {name: (cache / name).read_bytes() for name in names}


def build(out, hal_cfg, emulator=True):
    """Écrit SCENE.NEO et ses fichiers dans OUT/storage ; HAL_CFG : adresse des réglages dans JEU.NEO."""
    out = Path(out)
    storage = out / "storage"
    storage.mkdir(parents=True, exist_ok=True)
    for name, data in files().items():
        (storage / name).write_bytes(data)
    (out / "scenedata.inc").write_text("\n".join(
        ["; Généré par tools/scenes_build.py — ne pas modifier."] +
        [f"{k} = {v}" for k, v in dict(HAL_CFG=hal_cfg, XFER=XFER, HAL_XFER=HAL_XFER, BUFFER=BUFFER, GAME=GAME, TITLE=TITLE).items()]) + "\n")
    (out / "steps.inc").write_text("\n".join(
        ["step_name .text " + ", ".join(f'"{name}"' for name, *_ in STEPS),
         "step_next .byte " + ", ".join(str(n) for _, n, _ in STEPS),
         "step_skip .byte " + ", ".join(str(n) for *_, n in STEPS)]) + "\n")
    src = (ROOT / "src/scene/scene.asm").read_text(encoding="utf-8").replace("NEO = 0", f"NEO = {int(emulator)}", 1)
    (out / "scene.asm").write_text(src, encoding="utf-8")
    raw = out / "scene.bin"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(raw), "-l", str(out / "scene.sym"),
                        str(out / "scene.asm")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    neo = storage / "SCENE.NEO"
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(neo), f"{ADDRESS:x}:{raw}", "--exec", f"{ADDRESS:x}"], check=True)
    return neo


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/scenes_seules")
    print(build(ap.parse_args(argv).out, 0x6400))
    return 0


if __name__ == "__main__":
    sys.exit(main())
