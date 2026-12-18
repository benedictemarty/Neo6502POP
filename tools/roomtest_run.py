#!/usr/bin/env python3
"""Exécute le rendu d'une salle sur Neo6502 (émulateur Trinity) et le compare au rendu de référence.

Usage : tools/roomtest_run.py [-o DOSSIER] [--neo CHEMIN] NIVEAU SALLE

Compare :
  1. les listes bg/mid/fore construites par le code d'origine (FRAMEADV.sure, 6502)
     à celles du rendu de référence Python ;
  2. l'écran relu (280x192) à l'écran attendu avec la sémantique Neo6502 (ADR-003) ;
  3. et indique l'écart avec l'écran Apple d'origine (pixels allumés).
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import roomtest_build
from popdata import audit, memmap  # noqa: E402
import run_neo  # noqa: E402

IMLISTS = 0xAC00


MID_EXTRA = ["midTYP", "midTAB", "midCU", "midCD", "midCL", "midCR"]


def read_lists(mem, sym, extra=False):
    def lst(names):
        n = mem[sym[names[0]]]
        return [[mem[sym[k] + i] for k in names] for i in range(1, n + 1)]
    mid = ["midX", "midOFF", "midY", "midIMG", "midOP"] + (MID_EXTRA if extra else [])
    return {"back": lst(["bgX", "bgY", "bgIMG", "bgOP"]), "mid": lst(mid),
            "fore": lst(["fgX", "fgY", "fgIMG", "fgOP"])}


def lists_from_mem(got):
    """Listes lues dans la mémoire du 6502 -> objets room.Lists (champs mid complets)."""
    from popdata import room
    lists = room.Lists()
    lists.back = [room.Entry(img, x, y, op) for x, y, img, op in got["back"]]
    lists.fore = [room.Entry(img, x, y, op) for x, y, img, op in got["fore"]]
    for x, off, y, img, op, typ, tab, cu, cd, cl, cr in got["mid"]:
        e = room.Entry(img, x, y, op, off)
        e.typ, e.tab, e.window = typ, tab, (cu, cd, cl, cr)
        lists.mid.append(e)
    return lists


def read_screen(mem, base=roomtest_build.PACKED):
    rows = []
    for y in range(192):
        line = mem[base + y * 35: base + (y + 1) * 35]
        bits = "".join(f"{b:08b}" for b in line)[:280]
        rows.append(bits)
    return rows


def package(out, level_no, scrn, name, emulator=True, **options):
    """Construit et assemble le banc de test (ou le jeu : play=True) en un .NEO dans OUT.
    emulator=False : variante pour la carte (NEO = 0)."""
    out = Path(out)
    blocks = roomtest_build.build(out, level_no, scrn, **options)
    src = (ROOT / "src/room/roomtest.asm").read_text(encoding="utf-8").replace("NEO = 0", f"NEO = {int(emulator)}", 1)
    (out / "roomtest.asm").write_text(src, encoding="utf-8")
    raw = out / "roomtest.bin"
    r = subprocess.run(["64tass", "--mw65c02", "--nostart", "-q", "-o", str(raw),
                        "-L", str(out / "roomtest.lst"), "-l", str(out / "roomtest.sym"),
                        str(out / "roomtest.asm")],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    neo_file = out / name
    # le code après « extra_start » est chargé à part, en EXTRA_ADDR
    symbols = (out / "roomtest.sym").read_text()
    cut, begin, org = (int(v[1:], 16) if v.startswith("$") else int(v) for v in (
        re.search(rf"^{name}\s*=\s*(\S+)", symbols, re.M)[1]
        for name in ("extra_start", "test_begin", "test_org")))
    whole = raw.read_bytes()
    main_part, extra = whole[:cut - roomtest_build.HARNESS], whole[cut - roomtest_build.HARNESS:]
    test = b""
    if org != begin:                          # code d'essai, chargé à part en TESTCODE
        main_part, test = main_part[:begin - roomtest_build.HARNESS], main_part[begin - roomtest_build.HARNESS:]
    raw.write_bytes(main_part)
    args = [f"{org:x}:{path}" for org, path in blocks] + [f"{roomtest_build.HARNESS:x}:{raw}"]
    if extra:
        (out / "extra.bin").write_bytes(extra)
        args.append(f"{roomtest_build.EXTRA_ADDR:x}:{out / 'extra.bin'}")
    if test:
        (out / "essai.bin").write_bytes(test)
        args.append(f"{org:x}:{out / 'essai.bin'}")
    loaded = [a.split(":", 1) for a in args]
    memmap.check([(Path(p).name, int(a, 16), Path(p).stat().st_size) for a, p in loaded
                  if int(a, 16) != 0xFFFF])
    if os.environ.get("POP_AUDIT") and emulator:
        args += audit.fill_args(out, [(int(a, 16), Path(p).stat().st_size) for a, p in loaded])
    subprocess.run([sys.executable, str(HERE / "mkneo.py"), str(neo_file), *args,
                    "--exec", "6000"], check=True)
    return neo_file


def run_emulator(command, out, env, timeout):
    """Lance l'émulateur ; False s'il a fallu l'arrêter. L'arrêt est demandé (SIGTERM) avant
    d'être forcé, pour qu'il écrive son image mémoire."""
    with open(out / "neo.log", "w") as log:
        process = subprocess.Popen(command, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            process.wait(timeout=timeout)
            return True
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            return False


def program_ended(mem, kid):
    """Le journal se termine par « FIN » : le programme avait fini, c'est l'émulateur qui ne
    s'est pas fermé (constaté environ une fois sur trente, cause inconnue)."""
    end = mem[0x1FFE] | mem[0x1FFF] << 8
    start = roomtest_build.JOURNAL_KID if kid else roomtest_build.JOURNAL
    return mem[start:end].endswith(b"FIN\r")


def run(level_no, scrn, out, neo, timeout=None, kid=False, frames=1, inputs=(), redraw=False,
        strength=3, start=None, sword=False, hurt=0, potion=None, exit_open=False, view=None,
        last_level=None, boot_set=None, milestone=False, pieces=None, foe=0, clock=None):
    """view : (niveau, salle) affichés à la fin, s'ils diffèrent de ceux de la construction."""
    out = Path(out)
    neo_file = package(out, level_no, scrn, "ROOMTEST.NEO", kid=kid, frames=frames,
                       inputs=inputs, redraw=redraw, strength=strength, start=start, sword=sword,
                       hurt=hurt, potion=potion, exit_open=exit_open, last_level=last_level,
                       boot_set=boot_set, milestone=milestone, pieces=pieces, foe=foe, clock=clock)
    dump = out / "memory.dump"
    if dump.exists():
        dump.unlink()
    records = out / "storage" / roomtest_build.REC_FILE
    records.unlink(missing_ok=True)
    timeout = timeout or int(os.environ.get("NEO_TIMEOUT", "600"))
    env = dict(os.environ, NEO_NO_HOST_INPUT="1")
    if not os.environ.get("NEO_SHOW"):      # banc sans fenêtre, même lancé hors de pytest
        env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    finished = run_emulator([str(neo), neo_file.name], out, env, timeout)
    if not dump.exists():
        raise SystemExit("pas de memory.dump : le programme ne s'est pas terminé")
    mem = dump.read_bytes()
    if os.environ.get("POP_AUDIT"):
        audit.record(out, mem)
    if not finished and not program_ended(mem, kid):
        raise SystemExit(f"émulateur arrêté après {timeout} s")
    end = mem[0x1FFE] | mem[0x1FFF] << 8
    journal = mem[roomtest_build.JOURNAL_KID if kid else roomtest_build.JOURNAL:end].decode("latin-1").replace("\r", "\n")
    if kid and frames > 1:          # enregistrements binaires -> lignes « F ... » du journal
        data = records.read_bytes() if records.exists() else b""
        lines = "".join("F " + " ".join(f"{v:02X}" for v in data[a:a + 6]) + "\n"
                        for a in range(0, len(data), 6))
        journal = journal.replace("\nE", "\n" + lines + "E", 1)
    sym = {}
    for name in roomtest_build.MODULES:
        from popdata import asmbin
        sym.update(asmbin.load(name).symbols)
    exp = json.loads((out / "expected.json").read_text())
    got_lists = read_lists(mem, sym, extra=kid)
    got_screen = read_screen(mem, roomtest_build.PACKED_KID if kid else roomtest_build.PACKED)
    if kid:
        # décor attendu (référence Python), puis listes de FAST produites par le 6502
        from popdata import imgtab
        base = roomtest_build.decor_screen(*(view or (level_no, scrn)), mem)
        kind = "PAL" if roomtest_build.room.Data().bgset1[(view or (level_no,))[0]] == 1 else "DUN"
        tables = [imgtab.load(f"IMG.BGTAB1.{kind}"), imgtab.load(f"IMG.BGTAB2.{kind}")]
        chars = [imgtab.load(n) for n in roomtest_build.KID_TABLES + [roomtest_build.KID_RAM_TABLE]
                 + [name if frames else roomtest_build.CHSETS[roomtest_build.SETS[
                     roomtest_build.LEVEL_SET.get((view or (level_no,))[0], 0)][1]]
                    for name, frames in roomtest_build.FIGHT_TABLES.values()]]
        fast = lists_from_mem(got_lists)
        inc = (out / "roomdata.inc").read_text()
        var = {k: mem[int(re.search(rf"^POP_{k} = \$(\w+)", inc, re.M)[1], 16)]
               for k in ("KidStrength", "MaxKidStr", "OppStrength", "PAGE", "ShadID")}
        meter = (roomtest_build.meter_entries(var["KidStrength"], var["MaxKidStr"], var["PAGE"])
                 # GAMEBG.S : ni le squelette (CharID 4) ni l'ombre (1, hors niveau 12) n'ont de jauge
                 + roomtest_build.opp_meter_entries(0 if var["ShadID"] in (1, 4) else var["OppStrength"],
                                                    var["PAGE"]))
        scr = roomtest_build.expected_screen(fast, tables, chars, scr=base, msg=meter)
        exp = dict(exp, screen=["".join(map(str, r)) for r in scr])
        result_kid = {"fast_lists": got_lists}
    else:
        result_kid = {}
    diff_neo = sum(a != b for ra, rb in zip(got_screen, exp["screen"]) for a, b in zip(ra, rb))
    diff_apple = sum(a != b for ra, rb in zip(got_screen, exp["apple"]) for a, b in zip(ra, rb))
    result = {
        "journal": journal, "out": out, **result_kid,
        "lists_equal": ({} if kid else {k: got_lists[k] == exp[k] for k in ("back", "mid", "fore")}),
        "counts": {k: (len(got_lists[k]), len(exp[k])) for k in ("back", "mid", "fore")},
        "pixels_diff_neo": diff_neo,
        "pixels_diff_apple": diff_apple,
        "lists": got_lists, "expected": exp, "screen": got_screen,
    }
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("level", type=int)
    ap.add_argument("scrn", type=int)
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/roomtest")
    ap.add_argument("--neo")
    ap.add_argument("--prince", action="store_true", help="affiche aussi le prince (startkid, fast)")
    ap.add_argument("--frames", type=int, default=1, help="nombre de trames animées (avec --prince)")
    args = ap.parse_args(argv)
    neo = run_neo.neo_binary(args.neo)
    if neo is None:
        print("émulateur neo introuvable", file=sys.stderr)
        return 2
    res = run(args.level, args.scrn, args.out, neo, kid=args.prince, frames=args.frames)
    print(res["journal"], end="")
    print("listes identiques :", res["lists_equal"], "comptes (6502, réf.) :", res["counts"])
    print("pixels différents : Neo attendu", res["pixels_diff_neo"],
          "/ Apple d'origine", res["pixels_diff_apple"])
    if args.prince:
        print("entrées mid de FAST (X, OFF, Y, IMG, OP, TYP, TAB, CU, CD, CL, CR) :")
        for e in res["fast_lists"]["mid"]:
            print("   ", e)
    ok = all(res["lists_equal"].values()) and res["pixels_diff_neo"] == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
