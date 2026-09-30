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
SCREEN_X0, SCREEN_Y0 = 20, 24
HAL_SYMBOLS = ["genCLS", "bgX", "bgY", "bgIMG", "bgOP", "fgX", "fgY", "fgIMG", "fgOP",
               "midX", "midOFF", "midY", "midIMG", "midOP", "wipeX", "objX", "msgX"]


def index_lines(where, names):
    lines = ["img_index"]
    for name in names:
        for variant in ("normal", "inverted"):
            for idx in range(128):
                p = where.get((name, idx, False, variant))
                if p is None or p.image.height == 0:
                    lines.append("        .byte $ff, 0, 0, 0, 0, 0, 0, 0")
                else:
                    im = p.image
                    lines.append(f"        .byte 0, ${p.offset & 0xff:02x}, ${p.offset >> 8:02x}, "
                                 f"{im.stride * 8}, {im.height}, {im.stride}, {im.width_px}, "
                                 f"{im.width_px // 7}")
    return lines


def build(out, symbols, where, names, gfx_name):
    """Écrit halcfg.inc et haldata.inc dans OUT, assemble la HAL. Renvoie (binaire, symboles)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = ["; Généré par tools/hal_build.py — ne pas modifier.",
           f"HAL = ${HAL_ADDR:04x}", f"SX0 = {SCREEN_X0}", f"SY0 = {SCREEN_Y0}"]
    cfg += [f"POP_{s} = ${symbols[s]:04x}" for s in HAL_SYMBOLS]
    (out / "halcfg.inc").write_text("\n".join(cfg) + "\n")
    data = ["; Généré par tools/hal_build.py — ne pas modifier.", "gfx_name",
            f"        .byte {len(gfx_name)}\n        .text \"{gfx_name}\""] + index_lines(where, names)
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
    return binary, table
