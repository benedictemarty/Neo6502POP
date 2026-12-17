"""Audit de la RAM (US-058) : avec POP_AUDIT=FICHIER, chaque essai remplit d'un motif tout ce
qu'il ne charge pas, puis note dans FICHIER les octets qui ont changé. Un octet écrit avec la
valeur du motif, ou seulement lu, échappe au relevé."""
import os
from pathlib import Path

FIRST, LAST = 0x0200, 0xFC00             # sous la pile et sur le noyau : hors audit
PATTERN = 0xA5


def holes(blocks):
    """Plages [(début, fin)] non chargées par BLOCKS [(début, taille)]."""
    used = bytearray(0x10000)
    for start, size in blocks:
        if start != 0xFFFF:
            used[start:start + size] = b"\1" * size
    found, a = [], FIRST
    while a < LAST:
        if used[a]:
            a += 1
            continue
        b = a
        while b < LAST and not used[b]:
            b += 1
        found.append((a, b))
        a = b
    return found


def fill_args(out, blocks):
    """Arguments mkneo des blocs de motif ; la liste des trous est gardée pour record()."""
    args, found = [], holes(blocks)
    for a, b in found:
        path = out / f"audit_{a:04x}.bin"
        path.write_bytes(bytes([PATTERN]) * (b - a))
        args.append(f"{a:x}:{path}")
    (out / "audit.holes").write_text("".join(f"{a} {b}\n" for a, b in found))
    return args


def record(out, mem):
    """Cumule dans $POP_AUDIT (64 Ko) : bit 0 = octet vu dans un trou, bit 1 = il a changé, bit 2 = chargé par un essai."""
    path = Path(os.environ["POP_AUDIT"])
    seen = bytearray(path.read_bytes()) if path.exists() else bytearray(0x10000)
    free = bytearray(0x10000)
    for line in (out / "audit.holes").read_text().split("\n")[:-1]:
        a, b = map(int, line.split())
        free[a:b] = b"\1" * (b - a)
    for x in range(FIRST, LAST):
        if free[x]:
            seen[x] |= 1 | (2 if mem[x] != PATTERN else 0)
        else:
            seen[x] |= 4
    path.write_bytes(seen)


def untouched(seen, minimum=32):
    """Plages d'au moins MINIMUM octets jamais changés ni chargés, dans aucun essai."""
    found, a = [], FIRST
    while a < LAST:
        b = a
        while b < LAST and seen[b] == 1:
            b += 1
        if b - a >= minimum:
            found.append((a, b))
        a = max(b, a + 1)
    return found
