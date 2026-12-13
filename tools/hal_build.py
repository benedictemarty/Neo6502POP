#!/usr/bin/env python3
"""Génère la configuration de la HAL Neo6502 (src/hal/hal.asm) et l'assemble.

halcfg.inc  : adresse de la HAL, zone de jeu, symboles d'origine utilisés (équates)
haldata.inc : nom du fichier d'images, index des images (8 octets par image) :
              présence (0 ou $FF), offset en mémoire graphique (16 bits), largeur de blit
              (px, multiple de 8), hauteur, stride, largeur réelle (px), largeur Apple (octets)
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HAL_ADDR = 0x6400
HAL_LIMIT = 0x8E00             # début du tampon de relecture du banc de test (roomtest.asm)
SCREEN_X0, SCREEN_Y0 = 20, 24
HAL_SYMBOLS = ["genCLS", "bgX", "bgY", "bgIMG", "bgOP", "fgX", "fgY", "fgIMG", "fgOP",
               "midX", "midOFF", "midY", "midIMG", "midOP", "midTYP", "midTAB",
               "midCU", "midCD", "midCL", "midCR", "wipeX", "wipeY", "wipeH", "wipeW", "wipeCOL",
               "objX", "msgX", "msgOFF", "msgY", "msgIMG", "msgOP"]
# répertoire des tables : emplacement -> (table d'images, variante)
#   0-3 : décor, table 1/2 x normal/inversé (bit 7 de l'image, mode AND)
#   4-10 : tables des personnages 0-6 (chtable1..7, midTAB)
N_SLOTS = 11


def bg_slots(bg_names):
    """Emplacements 0-3 pour les deux tables du décor."""
    t1, t2 = bg_names
    return {0: (t1, "normal"), 1: (t1, "inverted"), 2: (t2, "normal"), 3: (t2, "inverted")}


def index_lines(where, slots, ram=None):
    """RAM : {emplacement: adresse} des tables placées en RAM 6502 (page $00)."""
    ram = ram or {}
    lines = ["slot_page"]
    lines += [f"        .byte ${0 if slot in ram else 0x90:02x}" for slot in range(N_SLOTS)]
    # un index s'arrête à la dernière image présente de sa table (la place manque)
    count = {slot: max((i + 1 for i in range(128)
                        if where.get((name, i, False, variant)) is not None), default=0)
             for slot, (name, variant) in slots.items()}
    lines.append("slot_count")
    lines += [f"        .byte {count.get(slot, 0)}" for slot in range(N_SLOTS)]
    lines.append("idx_ptr")
    for slot in range(N_SLOTS):
        lines.append(f"        .word idx_{slot}" if slot in slots else "        .word 0")
    for slot, (name, variant) in sorted(slots.items()):
        lines.append(f"idx_{slot}                           ; {name} {variant}")
        for idx in range(count[slot]):
            p = where.get((name, idx, False, variant))
            if p is None or p.image.height == 0:
                lines.append("        .byte $ff, 0, 0, 0, 0, 0, 0, 0")
            else:
                im = p.image
                off = p.offset + ram.get(slot, 0)
                lines.append(f"        .byte 0, ${off & 0xff:02x}, ${off >> 8:02x}, "
                             f"{im.stride * 8}, {im.height}, {im.stride}, {im.width_px}, "
                             f"{im.width_px // 7}")
    return lines


def build(out, symbols, where, slots, gfx_name, ram=None):
    """Écrit halcfg.inc et haldata.inc dans OUT, assemble la HAL. Renvoie (binaire, symboles)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = ["; Généré par tools/hal_build.py — ne pas modifier.",
           f"HAL = ${HAL_ADDR:04x}", f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}"]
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
    if table["hal_end"] > HAL_LIMIT:
        raise RuntimeError(f"HAL trop grande : fin ${table['hal_end']:04X} > ${HAL_LIMIT:04X}")
    return binary, table
