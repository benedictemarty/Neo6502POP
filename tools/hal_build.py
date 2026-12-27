#!/usr/bin/env python3
"""Génère la configuration de la HAL Neo6502 (src/hal/hal.asm) et l'assemble.

halcfg.inc  : adresse de la HAL, zone de jeu, symboles d'origine utilisés (équates)
haldata.inc : nom du fichier d'images, index des images (4 octets par image) :
              offset ou adresse (16 bits), hauteur, largeur Apple (octets, bit 7 = en RAM ;
              0 = image absente) ; la HAL en déduit largeur réelle, stride et largeur de blit
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import airs  # noqa: E402
import scenes_build  # noqa: E402
from popdata import memmap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HAL_ADDR = memmap.HAL
HAL_LIMIT = memmap.CHTAB3
SCREEN_X0, SCREEN_Y0 = 20, 24
HAL_SYMBOLS = ["invert", "genCLS", "bgX", "bgY", "bgIMG", "bgOP", "fgX", "fgY", "fgIMG", "fgOP",
               "midX", "midOFF", "midY", "midIMG", "midOP", "midTYP", "midTAB",
               "midCU", "midCD", "midCL", "midCR", "wipeX", "wipeY", "wipeH", "wipeW", "wipeCOL",
               "objX", "msgX", "msgOFF", "msgY", "msgIMG", "msgOP", "soundon", "soundtable", "BGset1",
               "origstrength", "FrameCount", "NextTimeMsg", "timerequest", "MinLeft", "getminleft"]
# répertoire des tables : emplacement -> (table d'images, variante)
#   0-3 : décor, table 1/2 x normal/inversé (bit 7 de l'image, mode AND)
#   4-10 : tables des personnages 0-6 (chtable1..7, midTAB)
N_SLOTS = 11
# tables inversées du décor : quelques images seulement (mode AND), l'index ne garde qu'elles,
# précédé de la liste de leurs numéros (inv1_keys, inv3_keys)
SPARSE_SLOTS = (1, 3)
# Leurs listes de numéros sont à place et taille fixes, devant les index de taille variable :
# leur adresse est dans le code, qui n'est pas rechargé avec un jeu d'images.
SPARSE_KEYS = 8


def bg_slots(bg_names):
    """Emplacements 0-3 pour les deux tables du décor."""
    t1, t2 = bg_names
    return {0: (t1, "normal"), 1: (t1, "inverted"), 2: (t2, "normal"), 3: (t2, "inverted")}


def index_entry(p, slot, ram=None):
    """Les 4 octets d'index d'une image (P : placement, None si absente)."""
    ram = ram or {}
    if p is None or p.image.height == 0:
        return 0, 0, 0, 0
    im = p.image
    size = memmap.zone("tampon_image").end - memmap.IMGBUF
    if im.stride * im.height > size:
        raise ValueError(f"image {im.key} : plus grande que le tampon de {size} octets")
    if im.stride != (im.width_px + 7) // 8 or im.width_px % 7:
        raise ValueError(f"image {im.key} : largeur non reconstructible")
    page = getattr(p, "page", None)       # image placée individuellement
    if page is None:
        page, off = (0 if slot in ram else 0x90), p.offset + ram.get(slot, 0)
    else:
        off = p.offset
    return off & 0xFF, off >> 8, im.height, im.width_px // 7 | (0 if page == 0x90 else 0x80)

# Sons (SOUND.S d'origine) : chaque effet est une suite de « tone(hauteur, durée) » sur le haut-parleur
# de l'Apple II. La boucle de `tone` bascule le haut-parleur `durée` fois ; chaque bascule dure
# environ 13 + n_milieu * (9 * n_interne + 10) cycles à 1,023 MHz. Hauteur = octet bas (boucle interne)
# et octet haut (boucle du milieu) ; l'onde carrée a donc la fréquence 1,023 MHz / (2 * cycles).
CPU_HZ = 1_023_000
# numéro de son -> [(hauteur, durée), ...]
_SPLAT, _KEY, _FLASH = [(1000, 3)], [(15, 50)], [(500, 15), (100, 25)] * 2
SOUNDS = [[(70, 4)], [(90, 4)], [(70, 4)], _KEY, [(40, 50)], _SPLAT, _SPLAT, _SPLAT, _FLASH,
          [(35, 3)], [(40, 6)], [(20, 2)], [(7, 8)], _SPLAT, _SPLAT, _SPLAT, _FLASH, _KEY, _KEY,
          [(10, 50)]]
SOUND_VOLUME = 50


def tone_cycles(pitch):
    inner, middle = max(pitch & 255, 1), max(pitch >> 8, 1)
    return 13 + middle * (9 * inner + 10)


def sound_lines():
    """Tons au format de l'API 8,7 : fréquence (16 bits), durée (centièmes de seconde), type.
    Un ton plus court qu'un centième de seconde devient un bruit d'un pas du firmware (un déclic)."""
    lines, offsets, entries = [], [], []
    for tones in SOUNDS:
        offsets.append(len(entries) * 4)
        for pitch, duration in tones:
            cycles = tone_cycles(pitch)
            seconds = duration * cycles / CPU_HZ
            frequency = round(CPU_HZ / (2 * cycles))
            click = seconds < 0.01
            entries.append((frequency, airs.asked(max(1, round(seconds * 100 / airs.TICK))), 1 if click else 0))
    offsets.append(len(entries) * 4)
    lines.append("snd_count = %d" % len(SOUNDS))
    lines.append("snd_off")
    lines.append("        .byte " + ", ".join(map(str, offsets)))
    lines.append("snd_tones")
    lines += [f"        .byte ${f & 255:02x}, ${f >> 8:02x}, {cs}, {t}" for f, cs, t in entries]
    lines.append(f"snd_volume = {SOUND_VOLUME}")
    return lines


def index_lines(where, slots, ram=None):
    """RAM : {emplacement: adresse} des tables placées en RAM 6502 (page $00)."""
    ram = ram or {}
    lines = []
    # un index s'arrête à la dernière image présente de sa table (la place manque)
    present = {slot: [i for i in range(128) if where.get((name, i, False, variant)) is not None]
               for slot, (name, variant) in slots.items()}
    numbers = {slot: found if slot in SPARSE_SLOTS else list(range(max(found, default=-1) + 1))
               for slot, found in present.items()}
    count = {slot: len(found) for slot, found in numbers.items()}
    lines.append("slot_count")
    lines += [f"        .byte {count.get(slot, 0)}" for slot in range(N_SLOTS)]
    lines.append("idx_ptr")
    for slot in range(N_SLOTS):
        lines.append(f"        .word idx_{slot}" if slot in slots else "        .word 0")
    for slot in SPARSE_SLOTS:
        keys = numbers.get(slot, [])
        if len(keys) > SPARSE_KEYS:
            raise ValueError(f"table inversée {slot} : plus de {SPARSE_KEYS} images")
        lines.append(f"inv{slot}_keys")
        lines += [f"        .byte {n}" for n in keys + [0] * (SPARSE_KEYS - len(keys))]
    for slot, (name, variant) in sorted(slots.items()):
        lines.append(f"idx_{slot}                           ; {name} {variant}")
        for idx in numbers[slot]:
            p = where.get((name, idx, False, variant))
            lo, hi, height, width = index_entry(p, slot, ram)
            lines.append(f"        .byte ${lo:02x}, ${hi:02x}, {height}, ${width:02x}")
    return lines


def build(out, symbols, where, slots, gfx_name, ram=None, limit=HAL_LIMIT):
    """Écrit halcfg.inc et haldata.inc dans OUT, assemble la HAL. Renvoie (binaire, symboles)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = ["; Généré par tools/hal_build.py — ne pas modifier.",
           f"HAL = ${HAL_ADDR:04x}", f"PEELBUF = ${memmap.PEELBUF:04x}",
           f"PEELEND = ${memmap.PEEL_IMG:04x}", f"mbuf = ${memmap.IMGBUF:04x}",
           f"linebuf = ${memmap.ROWBUF:04x}", f"PEELTAB = ${memmap.PEELTAB:04x}", f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}",
           f"XFER = ${memmap.XFER:04x}"]
    cfg += [f"POP_{s} = ${symbols[s]:04x}" for s in HAL_SYMBOLS]
    (out / "halcfg.inc").write_text("\n".join(cfg) + "\n")
    events = [*(scenes_build.BEFORE_LEVEL.get(n, 0) for n in range(2, 15)), scenes_build.VICTORY, scenes_build.TIME_UP]
    data = ["; Généré par tools/hal_build.py — ne pas modifier.", "gfx_name",
            f"        .byte {len(gfx_name)}\n        .text \"{gfx_name}\""] + index_lines(where, slots, ram)
    data.insert(1, "scene_step .byte " + ", ".join(map(str, events)))
    (out / "haldata.inc").write_text("\n".join(data) + "\n")
    (out / "halsound.inc").write_text("; Généré par tools/hal_build.py — ne pas modifier.\n" + "\n".join(sound_lines()) + "\n")
    src = out / "hal.asm"
    src.write_text((ROOT / "src/hal/hal.asm").read_text(encoding="utf-8"), encoding="utf-8")
    binary, sym = out / "hal.bin", out / "hal.sym"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(binary),
                        "-l", str(sym), "-L", str(out / "hal.lst"), str(src)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"assemblage de la HAL :\n{r.stderr}")
    import re
    table = {k: int(v, 16) for k, v in re.findall(r"^(\S+)\s*=\s*\$([0-9a-fA-F]+)", sym.read_text(), re.M)}
    if table["hal_end"] > limit:
        raise RuntimeError(f"HAL trop grande : fin ${table['hal_end']:04X} > ${limit:04X}")
    return binary, table
