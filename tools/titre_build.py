#!/usr/bin/env python3
"""Construit l'écran titre (US-095 à US-100) et le jeu qu'il lance.

Usage : tools/titre_build.py [-o DOSSIER]     (défaut build/titre)

Produit : POP.NEO (titre, menu, réglages, musique ; src/titre/titre.asm), et dans storage/ :
SCENE.NEO et ses fichiers (textes et scènes), JEU.NEO (le jeu), TITRE.BIN (palette et image), POP.NEO (pour le retour au menu), images et
banques du jeu. L'image vient de assets/titre.png ; le prince, des images d'origine.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import airs  # noqa: E402
import roomtest_run  # noqa: E402
import scenes_build  # noqa: E402
from popdata import imgtab, level, memmap, neogfx  # noqa: E402

PICTURE = ROOT / "assets/titre.png"
ADDRESS = 0x0800
# ---- le prince court : cycle d'origine (SEQTABLE.S, runcyc1 à 8) -------------------------------
RUN_IMAGES = range(7, 15)                         # CHTAB1
RUN_STEPS = (5, 1, 2, 4, 5, 2, 3, 4)              # chx : avance après chaque image, en 1/140 d'écran
RUN_EVEN = (8, 13)                                # FRAMEDEF.S, Fcheck bit 7 : sans le pixel de plus
RUN_PERIOD = 5                                     # trames par image : 12 images par seconde
RUN_W, RUN_H, RUN_BACK, RUN_FEET = 56, 44, 52, 146     # case ; sa partie à gauche de run_x ; sol
RUN_Y = RUN_FEET - RUN_H + 2
RUN_STRIDE = 320 + 2 * RUN_W
RUN_CLEAR = 7                                     # couleur absente du prince
RUN_STRIP = 0                                     # mémoire graphique : 32 Ko en tout
RUN_FRAMES = RUN_STRIP + RUN_STRIDE * RUN_H
RUN_TILE = RUN_FRAMES + 8 * RUN_W * RUN_H // 2

# ---- musique : air original en hijaz sur ré (ré mi♭ fa# sol la si♭ do) --------------------------
EIGHTH = 22                                       # centièmes de seconde
D, EB, FS, G, A, BB, C, D5, EB5 = 62, 63, 66, 67, 69, 70, 72, 74, 75
R = None
MELODY = [                                        # une mesure par ligne : (note, croches)
    [(D, 2), (EB, 1), (FS, 1), (G, 1), (FS, 1), (EB, 2)],
    [(FS, 1), (G, 1), (A, 2), (G, 1), (FS, 1), (EB, 1), (D, 1)],
    [(A, 2), (BB, 1), (A, 1), (G, 1), (FS, 1), (G, 2)],
    [(FS, .5), (G, .5), (FS, .5), (EB, .5), (D, 4), (R, 2)],
    [(D, 2), (EB, 1), (FS, 1), (G, 1), (A, 1), (BB, 2)],
    [(A, 1), (BB, .5), (A, .5), (G, 1), (FS, 1), (G, .5), (FS, .5), (EB, 1), (FS, 2)],
    [(G, 1), (FS, 1), (EB, 1), (FS, .5), (EB, .5), (D, 1), (C - 12, 1), (EB, 2)],
    [(D, 5), (R, 3)],
    [(D5, 2), (C, 1), (BB, 1), (A, 1), (BB, 1), (C, 1), (BB, 1)],
    [(A, 2), (BB, .5), (A, .5), (G, 1), (FS, 1), (G, 1), (A, 2)],
    [(D5, 1), (EB5, .5), (D5, .5), (C, 1), (BB, 1), (C, .5), (BB, .5), (A, 1), (BB, 2)],
    [(A, .5), (BB, .5), (A, .5), (G, .5), (FS, 1), (G, 1), (A, 3), (R, 1)],
    [(BB, 1), (A, 1), (G, 1), (BB, 1), (A, 1), (G, 1), (FS, 1), (A, 1)],
    [(G, 1), (FS, 1), (EB, 1), (G, 1), (FS, 1), (EB, 1), (D, 1), (FS, 1)],
    [(D, .5), (EB, .5), (FS, .5), (G, .5), (A, .5), (BB, .5), (A, .5), (G, .5), (FS, .5), (G, .5), (FS, .5),
     (EB, .5), (D, .5), (EB, .5), (FS, 1)],
    [(EB, 1), (FS, .5), (EB, .5), (D, 4), (R, 2)],
]
ROOTS = [D, D, G, D, D, G, C - 12, D, G, D, G, D, G, C - 12, D, D]     # basse de chaque mesure
CHANNEL_VOLUME = (70, 50, 45, 25)                 # mélodie, basse, percussion, écho


def hz(note):
    return round(440 * 2 ** ((note - 69) / 12))


def melody():
    """[(fréquence, durée, genre)] : notes longues ornées d'un mordant, notes détachées."""
    scale = [C - 12, D, EB, FS, G, A, BB, C, D5, EB5, 78]
    tones = []
    for bar in MELODY:
        for note, length in bar:
            cs = round(length * EIGHTH)
            if note is None:
                tones.append((100, cs, 2))
                continue
            if length >= 2:                       # mordant : note, voisine du dessus, note
                upper = scale[scale.index(note) + 1]
                tones += [(hz(note), 6, 0), (hz(upper), 5, 0)]
                cs -= 11
            tones += [(hz(note), cs - 2, 0), (100, 2, 2)]
    return tones


def bass():
    tones = []
    for root in ROOTS:
        low, fifth = hz(root - 12), hz(root - 12 + (6 if root == A else 7))
        for f, eighths in ((low, 1.5), (low, 1.5), (low, 1), (fifth, 2), (low, 2)):
            cs = round(eighths * EIGHTH)
            tones += [(f, cs - 5, 0), (100, 5, 2)]
    return tones


def drums():
    """Rythme maqsum : doum tek . tek doum . tek ."""
    tones = []
    for bar in range(len(ROOTS)):
        fill = bar % 4 == 3
        for k in range(8):
            hit = "DT.TD.TT"[k] if fill else "DT.TD.T."[k]
            if hit == ".":
                tones.append((100, EIGHTH, 2))
            else:
                f, cs = (220, 7) if hit == "D" else (3500, 3)
                tones += [(f, cs, 1), (100, EIGHTH - cs, 2)]
    return tones


def echo(tones, delay=EIGHTH * 3 // 4):
    """La mélodie, retardée ; la boucle garde la même durée (la fin passe devant)."""
    out, left = list(tones), delay
    head = []
    while left:
        f, cs, kind = out.pop()
        take = min(cs, left)
        head.insert(0, (f, take, kind))
        if cs > take:
            out.append((f, cs - take, kind))
        left -= take
    return head + out


def channels():
    m = melody()
    return [m, bass(), drums(), echo(m)]


def music_lines():
    lines = ["music_table .word " + ", ".join(f"music{n}" for n in range(4)), "music_volume"]
    for lv in range(11):
        lines.append("        .byte " + ", ".join(str(round(v * lv / 10)) for v in CHANNEL_VOLUME))
    lines += ["game_volume .byte " + ", ".join(str(lv * 10) for lv in range(11))]
    for n, tones in enumerate(channels()):
        lines.append(f"music{n}")
        lines += [f"        .byte {f & 255}, {f >> 8}, {cs}, {kind}" for f, cs, kind in airs.in_ticks(tones)]
        lines.append("        .byte 0, 0, 0, 0")
    return lines


# ---- image --------------------------------------------------------------------------------------
def picture():
    """Octets de TITRE.BIN : 16 couleurs (48 octets), puis 320x240 pixels."""
    img = Image.open(PICTURE)
    if img.mode != "P" or img.size != (320, 240):
        raise ValueError("assets/titre.png : image 320x240 à palette attendue")
    palette = bytes(img.getpalette()[:48]).ljust(48, b"\0")
    pixels = bytearray(img.tobytes())
    if max(pixels) > 15:
        raise ValueError("assets/titre.png : 16 couleurs au plus")
    return palette + bytes(pixels)


def runner_tile(image):
    """Case RUN_W x RUN_H : le prince tourné vers la droite, cerné de noir ; RUN_CLEAR ailleurs."""
    rows = neogfx.pixel_rows(imgtab.load("IMG.CHTAB1")[image - 1], mirrored=True)
    lit = lambda x, y: 0 <= y < len(rows) and 0 <= x < len(rows[y]) and rows[y][x]
    left = RUN_BACK - len(rows[0]) + (image not in RUN_EVEN)
    top = RUN_H - 1 - len(rows)
    tile = bytearray([RUN_CLEAR]) * (RUN_W * RUN_H)
    for y in range(-1, len(rows) + 1):
        for x in range(-1, len(rows[0]) + 1):
            if any(lit(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                alone = not lit(x - 1, y) and not lit(x + 1, y)
                tile[(top + y) * RUN_W + left + x] = (13 if alone else 15) if lit(x, y) else 0
    return bytes(tile)


def runner(pixels):
    """Suite de TITRE.BIN : bande de décor prolongée des deux côtés, puis 8 images à 4 bits."""
    out = bytearray()
    for y in range(RUN_Y, RUN_Y + RUN_H):
        out += bytes(RUN_W) + pixels[y * 320:(y + 1) * 320] + bytes(RUN_W)
    for image in RUN_IMAGES:
        tile = runner_tile(image)
        out += bytes(a << 4 | b for a, b in zip(tile[::2], tile[1::2]))
    return bytes(out)


def runner_lines():
    frames = [RUN_FRAMES + n * RUN_W * RUN_H // 2 for n in range(8)]
    values = dict(RUN_W=RUN_W, RUN_H=RUN_H, RUN_BACK=RUN_BACK, RUN_Y=RUN_Y, RUN_STRIDE=RUN_STRIDE,
                  RUN_CLEAR=RUN_CLEAR, RUN_PERIOD=RUN_PERIOD, RUN_STRIP=RUN_STRIP, RUN_TILE=RUN_TILE,
                  RUN_DATA=RUN_STRIP, RUN_SIZE=RUN_TILE - RUN_STRIP, RUN_END=320 + RUN_BACK)
    return [f"{k} = {v}" for k, v in values.items()], [
        "run_lo  .byte " + ", ".join(str(f & 255) for f in frames),
        "run_hi  .byte " + ", ".join(str(f >> 8) for f in frames),
        "run_step .byte " + ", ".join(str(2 * s) for s in RUN_STEPS)]


def package(out, emulator=True):
    """Construit le titre et le jeu dans OUT ; renvoie POP.NEO."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    storage = out / "storage"
    storage.mkdir(exist_ok=True)
    game_dir = out / "jeu"
    game = roomtest_run.package(game_dir, 1, level.load(1).kid_room, "JEU.NEO", emulator=emulator, play=True)
    for f in [game, *sorted((game_dir / "storage").iterdir())]:
        shutil.copy(f, storage / f.name)
    sym = (game_dir / "hal/hal.sym").read_text()
    address = next(line.split("$")[1] for line in sym.splitlines() if line.split("=")[0].strip() == "hal_cfg")
    scenes_build.build(out, int(address, 16), emulator)
    version = (ROOT / "VERSION").read_text().strip()
    (out / "titredata.inc").write_text("\n".join(
        ["; Généré par tools/titre_build.py — ne pas modifier.", f"XFER = ${memmap.XFER:04x}", *runner_lines()[0]]) + "\n")
    (out / "musique.inc").write_text("\n".join(
        [f't_version .ptext "Prince of Persia for Neo6502 - v{version}"', *runner_lines()[1], *music_lines()]) + "\n")
    image = picture()
    (storage / "TITRE.BIN").write_bytes(image + runner(image[48:]))
    src = (ROOT / "src/titre/titre.asm").read_text(encoding="utf-8").replace("NEO = 0", f"NEO = {int(emulator)}", 1)
    (out / "titre.asm").write_text(src + '        .include "musique.inc"\n', encoding="utf-8")
    raw = out / "titre.bin"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(raw), "-l", str(out / "titre.sym"),
                        "-L", str(out / "titre.lst"), str(out / "titre.asm")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    neo = out / "POP.NEO"
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(neo), f"{ADDRESS:x}:{raw}", "--exec", f"{ADDRESS:x}"],
                   check=True)
    shutil.copy(neo, storage / neo.name)
    return neo


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/titre")
    print(package(ap.parse_args(argv).out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
