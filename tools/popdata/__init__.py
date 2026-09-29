"""Décodage des données d'origine de Prince of Persia (Apple II)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM_SRC = ROOT / "upstream/Prince-of-Persia-Apple-II/01 POP Source"
LEVELS_DIR = UPSTREAM_SRC / "Levels"
IMAGES_DIR = UPSTREAM_SRC / "Images"
