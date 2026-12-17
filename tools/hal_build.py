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
from popdata import memmap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HAL_ADDR = memmap.HAL
HAL_LIMIT = memmap.CHTAB3
SCREEN_X0, SCREEN_Y0 = 20, 24
HAL_SYMBOLS = ["invert", "genCLS", "bgX", "bgY", "bgIMG", "bgOP", "fgX", "fgY", "fgIMG", "fgOP",
               "midX", "midOFF", "midY", "midIMG", "midOP", "midTYP", "midTAB",
               "midCU", "midCD", "midCL", "midCR", "wipeX", "wipeY", "wipeH", "wipeW", "wipeCOL",
               "objX", "msgX", "msgOFF", "msgY", "msgIMG", "msgOP"]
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
           f"linebuf = ${memmap.ROWBUF:04x}", f"PEELTAB = ${memmap.PEELTAB:04x}", f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}"]
    cfg += [f"POP_{s} = ${symbols[s]:04x}" for s in HAL_SYMBOLS]
    (out / "halcfg.inc").write_text("\n".join(cfg) + "\n")
    data = ["; Généré par tools/hal_build.py — ne pas modifier.", "gfx_name",
            f"        .byte {len(gfx_name)}\n        .text \"{gfx_name}\""] + index_lines(where, slots, ram)
    (out / "haldata.inc").write_text("\n".join(data) + "\n")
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
