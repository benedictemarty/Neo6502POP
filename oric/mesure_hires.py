#!/usr/bin/env python3
"""Essai 2 (US-084) : cycles du dessin de oric/hires.s sous Phosphoric, et image de l'écran hires relu en mémoire.
Usage : python3 oric/mesure_hires.py [SORTIE.png]"""
import re, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mesure  # noqa: E402

ICI = mesure.ICI
BASE, LIGNES, COLS = 0xA000, 200, 40


def ecran(e):
    mem = b""
    for a in range(BASE, BASE + LIGNES * COLS, 0x1000):
        n = min(0x1000, BASE + LIGNES * COLS - a)
        mem += bytes.fromhex(e.cmd(f"read {a:X} {n:X}")[3:].replace(" ", ""))
    return mem


def png(mem, chemin, zoom=3):
    from PIL import Image
    im = Image.new("L", (COLS * 6, LIGNES))
    for y in range(LIGNES):
        for c in range(COLS):
            b = mem[y * COLS + c]
            for p in range(6):
                im.putpixel((c * 6 + p, y), 255 if b & (1 << (5 - p)) else 0)
    im.resize((im.width * zoom, im.height * zoom), Image.NEAREST).save(chemin)


def executer(source="hires.s", defs=(), fmt=None):
    """Assemble et exécute hires.s ; rend (cycles de chaque dessin, mémoire de l'écran)."""
    subprocess.run([sys.executable, str(ICI / "images.py")], check=True, stdout=subprocess.DEVNULL)
    defs = list(defs)
    if fmt or source == "hires3.s":            # image du prince, réduite au format A ou B (oric/reduction.py) ou entière
        import reduction
        from images import pixels, vers_oric_lignes
        from popdata import imgtab
        img = imgtab.load("IMG.CHTAB1")[39]
        lignes = reduction.reduire(img, fmt) if fmt else pixels(img)
        fmt = fmt or "0"
        donnees = vers_oric_lignes(lignes)
        (ICI / f"prince_{fmt}.bin").write_bytes(donnees)
        defs += [f"LARG={donnees[0]}", f"HAUT={donnees[1]}", f'IMAGE="prince_{fmt}.bin"']
    binf, lab = mesure.assembler(ICI / source, defs)
    e = mesure.Emu(tempfile.mkdtemp(prefix="usb-"))
    try:
        e.cmd(f"load-mem {binf} 500")
        e.cmd(f"set PC {lab['debut']:X}")
        e.cmd(f"break {lab['apres_blit']:X}")
        prec, cycles = e.cycles(), []
        for _ in range(6):
            e.cmd("continue")
            stop = e.attendre("EVT stopped")
            c = int(re.search(r"cycles=(\d+)", stop).group(1))
            cycles.append(c - prec)
            prec = c
        return cycles, ecran(e)
    finally:
        e.fin()


def attendu(fmt=None):
    """Écran que doit produire hires.s, calculé en Python : six copies décalées de 0 à 5 pixels."""
    from images import pixels
    from popdata import imgtab
    img = imgtab.load("IMG.CHTAB1")[39]
    if fmt:
        import reduction
        lignes = reduction.reduire(img, fmt)
    else:
        lignes = pixels(img)
    mem = bytearray([0x40] * (LIGNES * COLS))
    for (col, y), s in zip([(1, 10), (14, 10), (27, 10), (1, 100), (14, 100), (27, 100)], range(6)):
        for dy, l in enumerate(lignes):
            for x, on in enumerate(l):
                if on:
                    px = col * 6 + s + x
                    mem[(y + dy) * COLS + px // 6] |= 1 << (5 - px % 6)
    return bytes(mem)


def main():
    cycles, mem = executer()
    # le premier intervalle comprend l'effacement de l'écran ($2000 octets)
    print("cycles par dessin (image 49x41 px, décalages 0 à 5) :")
    for s, c in enumerate(cycles):
        print(f"  décalage {s} : {c:7d} cycles ({c / 1000:6.1f} ms à 1 MHz)")
    print("  (le décalage 0 comprend l'effacement de l'écran, environ 104 000 cycles)")
    print("écran conforme au calcul Python :", mem == attendu())
    if len(sys.argv) > 1:
        png(mem, sys.argv[1])
        print("écran :", sys.argv[1])


if __name__ == "__main__":
    main()
