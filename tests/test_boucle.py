"""US-085 : la boucle du portage appelle les mêmes routines que TOPCTRL.S, dans le même ordre.

La boucle de src/room/roomtest.asm remplace MainLoop, NextFrame, DoKid et DoShad : un appel oublié
disparaît sans erreur. Tout écart avec l'original doit être déclaré dans OMITTED, avec sa raison.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPCTRL = ROOT / "upstream/Prince-of-Persia-Apple-II/01 POP Source/Source/TOPCTRL.S"
PORT = ROOT / "src/room/roomtest.asm"

OMITTED = {
    "strobe": "clavier et manette Apple : read_input",
    "demokeys": "mode démonstration, non porté",
    "flashon": "éclairs : routine flash",
    "flashoff": "éclairs : routine flash",
    "songcues": "musiques, non portées",
    "yellowcheck": "protection contre la copie",
}


def original_routine(lines, name):
    """Lignes de la routine NAME : jusqu'à la prochaine ligne de séparation « *--- »."""
    start = lines.index(name)
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("*---"))
    return lines[start + 1:end]


def original_calls():
    lines = TOPCTRL.read_text(encoding="latin-1").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    nested = {"NextFrame", "DoKid", "DoShad"}

    def calls(name):
        for line in original_routine(lines, name):
            m = re.match(r"\S*\s+(?:jsr|jmp)\s+(\w+)", line)
            if not m:
                continue
            if m[1] in nested:
                yield from calls(m[1])
            elif "jsr" in line.split(";")[0] or m[1] == "SaveShad":    # « jmp SaveShad » finit DoShad
                yield m[1].lower()

    return [c for c in calls("MainLoop") if c != "frameadv"]         # dessin : fait par la HAL


def port_calls():
    text = PORT.read_text(encoding="utf-8")

    def block(start, end):
        return text[text.index(f"\n{start}:"):text.index(f"\n{end}", text.index(f"\n{start}:"))]

    nested = {"do_shad": block("do_shad", "sh_done:"), "timekeep": block("timekeep", "tk_safe:")}

    def calls(body):
        for name in re.findall(r"^[^;\n]*\bjsr\s+(\w+)", body, re.M):
            if name in nested:
                yield from calls(nested[name])
            elif name.startswith("POP_"):
                yield name[4:].lower()

    return list(calls(block("anim_loop", ".if PLAY\n-       jsr frame_count")))


def test_the_loop_makes_the_calls_of_the_original_in_the_same_order():
    original = original_calls()
    assert {"rnd", "addsfx", "ctrlplayer", "savekid", "enemycoll", "saveshad", "keeptime",
            "zerosound"} <= set(original)                 # la lecture de TOPCTRL.S fonctionne
    expected = [c for c in original if c not in OMITTED]
    assert [c for c in port_calls() if c in original] == expected


def test_omitted_calls_are_really_in_the_original():
    assert set(OMITTED) <= set(original_calls())
