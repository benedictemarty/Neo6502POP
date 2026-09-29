#!/usr/bin/env python3
"""Rendu de référence des salles (SURE d'origine) en PNG.

Usage : tools/room2png.py [-o DOSSIER] [--mono] NIVEAU [SALLE ...]
Sans SALLE : les 24 salles du niveau et une planche NIVEAU.png.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from popdata import room  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("level", type=int)
    ap.add_argument("rooms", nargs="*", type=int)
    ap.add_argument("-o", "--out", type=Path, default=Path("build/rooms"))
    ap.add_argument("--mono", action="store_true")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    data = room.Data()
    rooms = args.rooms or list(range(1, 25))
    images = []
    for s in rooms:
        scr, _ = room.render(args.level, s, data)
        path = args.out / f"L{args.level:02d}_S{s:02d}.png"
        images.append(room.to_png(scr, path, color=not args.mono, scale=1))
        print(path)
    if not args.rooms:
        from PIL import Image, ImageDraw
        cols = 6
        w, h = images[0].width + 4, images[0].height + 14
        sheet = Image.new("RGB", (cols * w, 4 * h), (40, 40, 60))
        draw = ImageDraw.Draw(sheet)
        for i, im in enumerate(images):
            x, y = (i % cols) * w, (i // cols) * h
            draw.text((x + 2, y), f"salle {i + 1}", fill=(255, 255, 0))
            sheet.paste(im, (x, y + 12))
        path = args.out / f"L{args.level:02d}.png"
        sheet.save(path)
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
