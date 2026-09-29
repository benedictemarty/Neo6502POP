#!/usr/bin/env python3
"""Extrait les tables d'images hires en planches PNG (mono et couleur).

Usage : tools/imgtab2png.py [-o DOSSIER] [--singles] [IMG.XXX ...]  (défaut : toutes)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from popdata import IMAGES_DIR, imgtab  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tables", nargs="*")
    ap.add_argument("-o", "--out", type=Path, default=Path("build/images"))
    ap.add_argument("--singles", action="store_true", help="une PNG par image")
    args = ap.parse_args(argv)
    names = args.tables or sorted(p.name for p in IMAGES_DIR.glob("IMG.*"))
    args.out.mkdir(parents=True, exist_ok=True)
    for name in names:
        images = imgtab.load(name)
        for color, suffix in ((False, "mono"), (True, "color")):
            path = args.out / f"{name}.{suffix}.png"
            imgtab.contact_sheet(images, color=color).save(path)
            print(path)
        if args.singles:
            d = args.out / name
            d.mkdir(exist_ok=True)
            for img in images:
                if img.width and img.height:
                    imgtab.to_pil(imgtab.render_mono(img)).save(d / f"{img.index:03d}.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
