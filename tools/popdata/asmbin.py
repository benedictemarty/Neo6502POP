"""Accès aux données des modules d'origine, assemblés par tools/merlin2tass.py.

Les tables du jeu (BGDATA, TABLES, FRAMEDEF...) sont lues dans le binaire
traduit : on ne recopie aucune valeur à la main.
"""
import re
from functools import lru_cache
from pathlib import Path

from . import ROOT

CACHE = ROOT / "build/asm"


class Module:
    def __init__(self, name, data, symbols):
        self.name = name
        self.data = data
        self.symbols = symbols
        self.start = symbols["MODULE_START"]
        self.end = symbols["MODULE_END"]

    def addr(self, label):
        return self.symbols[label]

    def bytes_at(self, addr, length):
        off = addr - self.start
        if not (0 <= off and off + length <= len(self.data)):
            raise ValueError(f"{self.name} : ${addr:04X}+{length} hors module")
        return self.data[off:off + length]

    def table(self, label, length):
        return self.bytes_at(self.addr(label), length)

    def signed(self, label, length):
        return [b - 256 if b > 127 else b for b in self.table(label, length)]

    def word(self, label, index=0):
        b = self.bytes_at(self.addr(label) + 2 * index, 2)
        return b[0] | b[1] << 8


@lru_cache(maxsize=None)
def load(name, out=None):
    """Assemble (si besoin) et charge le module NAME (ex. « FRAMEADV »)."""
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import merlin2tass
    out = Path(out) if out else CACHE
    binary, sym = out / f"{name}.bin", out / f"{name}.sym"
    if not binary.exists() or not sym.exists():
        if merlin2tass.main(["-o", str(out), "--assemble", f"{name}.S"]) != 0:
            raise RuntimeError(f"assemblage de {name} impossible")
    text = sym.read_text()
    symbols = {k: int(v, 16) for k, v in re.findall(r"^(\S+)\s*=\s*\$([0-9a-fA-F]+)", text, re.M)}
    return Module(name, binary.read_bytes(), symbols)
