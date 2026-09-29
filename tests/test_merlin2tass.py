"""Tests du traducteur Merlin -> 64tass (tools/merlin2tass.py)."""
import re
import shutil

import pytest

import merlin2tass as m2t

HAS_TASS = shutil.which("64tass") is not None
needs_tass = pytest.mark.skipif(not HAS_TASS, reason="64tass absent")

GAME_MODULES = ["AUTO", "BOOT", "COLL", "CTRL", "CTRLSUBS", "FRAMEADV", "FRAMEDEF",
                "GAMEBG", "GRAFIX", "HIRES", "HRTABLES", "MASTER", "MISC", "MOVER",
                "SEQTABLE", "SOUND", "SPECIALK", "SUBS", "TABLES", "TOPCTRL",
                "UNPACK", "VERSION"]

# Zone disponible de chaque module dans la carte mémoire d'origine
# (début = org, fin exclusive = module suivant ou vecteurs).
MEMORY_LIMITS = {
    "GRAFIX": (0x0400, 0x0E00), "TABLES": (0x0E00, 0x1290),
    "FRAMEADV": (0x1290, 0x2000), "TOPCTRL": (0x2000, 0x2800),
    "FRAMEDEF": (0x2800, 0x3000), "SEQTABLE": (0x3000, 0x3A00),
    "CTRL": (0x3A00, 0x4500), "COLL": (0x4500, 0x4C00),
    "GAMEBG": (0x4C00, 0x5400), "AUTO": (0x5400, 0x5E00),
    "CTRLSUBS": (0xD000, 0xD900), "SPECIALK": (0xD900, 0xDFD8),
    "VERSION": (0xDFD8, 0xE000), "SUBS": (0xE000, 0xEA00),
    "SOUND": (0xEA00, 0xEE00), "MOVER": (0xEE00, 0xF900),
    "MISC": (0xF900, 0xFFFA), "HRTABLES": (0xE000, 0xEA00),
    "UNPACK": (0xEA00, 0xEE00), "HIRES": (0xEE00, 0xF880),
    "MASTER": (0xF880, 0xFFFA), "BOOT": (0x0800, 0x0A00),
}


def translate(src, tmp_path):
    path = tmp_path / "T.S"
    # retire l'indentation Python (4 espaces) sans toucher à la colonne Merlin
    lines = src.lstrip("\n").splitlines()
    path.write_text("\n".join(ln[4:] if ln.startswith("    ") else ln for ln in lines) + "\n")
    text, errors, warnings = m2t.translate_file(path)
    assert not errors, errors
    return text, warnings


def assemble_text(text, tmp_path):
    asm = tmp_path / "t.asm"
    asm.write_text(text)
    r = m2t.assemble(asm, tmp_path / "t.bin")
    assert r.returncode == 0, r.stderr
    return (tmp_path / "t.bin").read_bytes()


# ---------- découpage ----------

def test_split_line_fields():
    assert m2t.split_line("label lda #1 ;commentaire") == ("label", "lda", "#1", ";commentaire")
    assert m2t.split_line(" asc \"A B\" suite") == ("", "asc", "\"A B\"", "suite")
    assert m2t.split_line("* commentaire")[1] == ""


def test_string_bytes_high_bit():
    assert m2t.string_bytes('"AB"') == [0xC1, 0xC2]
    assert m2t.string_bytes("'AB'") == [0x41, 0x42]


# ---------- expressions ----------

@needs_tass
def test_left_to_right_evaluation(tmp_path):
    # Merlin : t-60*min = (t-60)*min
    text, _ = translate("""
     org $1000
    t = 60
    min = 10
     dw t-55*min
     db 2+3*4
    """, tmp_path)
    b = assemble_text(text, tmp_path)
    assert b[0] | b[1] << 8 == 50        # (60-55)*10
    assert b[2] == 20                    # (2+3)*4


@needs_tass
def test_low_high_bytes_and_negatives(tmp_path):
    text, _ = translate("""
     org $1000
    val = $1234
     lda #<val
     lda #>val
     lda #-1
     db >val,#val,-4
    """, tmp_path)
    b = assemble_text(text, tmp_path)
    assert list(b) == [0xA9, 0x34, 0xA9, 0x12, 0xA9, 0xFF, 0x12, 0x34, 0xFC]


@needs_tass
def test_char_constants_and_operators(tmp_path):
    text, _ = translate("""
     org $1000
     lda #"A"
     lda #'A'
     db $0F.$30,$FF&$0F,$FF!$0F
    """, tmp_path)
    assert list(assemble_text(text, tmp_path)) == [0xA9, 0xC1, 0xA9, 0x41, 0x3F, 0x0F, 0xF0]


# ---------- labels ----------

@needs_tass
def test_local_labels_are_scoped(tmp_path):
    text, _ = translate("""
     org $1000
    one ldx #1
    :loop dex
     bne :loop
    two ldx #2
    :loop dex
     bne :loop
    """, tmp_path)
    b = assemble_text(text, tmp_path)
    assert b[3:5] == bytes([0xD0, 0xFD]) and b[8:10] == bytes([0xD0, 0xFD])


@needs_tass
def test_variable_labels_backward_then_forward(tmp_path):
    text, _ = translate("""
     org $1000
     jmp ]x
    ]x nop
     jmp ]x
    ]x rts
     jmp ]x
    """, tmp_path)
    b = assemble_text(text, tmp_path)
    # 1er jmp : aucune définition avant -> la suivante ($1003)
    assert b[1] | b[2] << 8 == 0x1003
    assert b[5] | b[6] << 8 == 0x1003
    assert b[9] | b[10] << 8 == 0x1007


@needs_tass
def test_variable_equates_in_loops(tmp_path):
    text, _ = translate("""
     org $1000
    ]v = 0
     lup 3
     db ]v
    ]v = ]v+1
     --^
    """, tmp_path)
    assert list(assemble_text(text, tmp_path)) == [0, 1, 2]


@needs_tass
def test_reserved_and_underscore_names(tmp_path):
    text, _ = translate("""
     org $1000
    clr = 1
    _lay = $2000
     lda #clr
     jsr _lay
    """, tmp_path)
    assert list(assemble_text(text, tmp_path)) == [0xA9, 1, 0x20, 0x00, 0x20]


@needs_tass
def test_dum_label_takes_current_address(tmp_path):
    text, _ = translate("""
     org $1000
     nop
    area dum 0
    :a ds 1
     dend
     jmp area
    """, tmp_path)
    b = assemble_text(text, tmp_path)
    assert b[2] | b[3] << 8 == 0x1001


# ---------- directives ----------

@needs_tass
def test_conditionals_orphan_fin_and_eof(tmp_path):
    text, warnings = translate("""
     org $1000
    flag = 0
     do flag
     db 1
     else
     db 2
     fin
     fin
     do 1
     db 3
    """, tmp_path)
    assert list(assemble_text(text, tmp_path)) == [2, 3]
    assert any("fin sans do" in w for w in warnings)
    assert any("non refermé" in w for w in warnings)


@needs_tass
def test_hex_asc_rev_ds(tmp_path):
    text, _ = translate("""
     org $1000
     hex 01,02FF
     asc "OK"
     rev "AB"
     ds 2
     db 9
    """, tmp_path)
    assert list(assemble_text(text, tmp_path)) == [1, 2, 0xFF, 0xCF, 0xCB, 0xC2, 0xC1, 0, 0, 9]


@needs_tass
def test_accumulator_and_aliases(tmp_path):
    text, _ = translate("""
     org $1000
     dec
     inc
     blt *
    """, tmp_path)
    assert list(assemble_text(text, tmp_path)) == [0x3A, 0x1A, 0x90, 0xFE]


def test_unknown_directive_reported(tmp_path):
    path = tmp_path / "T.S"
    path.write_text(" org $1000\n zzz 1\n")
    _, errors, _ = m2t.translate_file(path)
    assert errors and "zzz" in errors[0]


# ---------- source d'origine ----------

@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not HAS_TASS:
        pytest.skip("64tass absent")
    out = tmp_path_factory.mktemp("asm")
    assert m2t.main(["-o", str(out), "--assemble", *[m + ".S" for m in GAME_MODULES]]) == 0
    return out


def symbols(built, mod):
    text = (built / f"{mod}.sym").read_text()
    return {k: int(v, 16) for k, v in re.findall(r"^(\S+)\s*=\s*\$([0-9a-fA-F]+)", text, re.M)}


@pytest.mark.parametrize("mod", GAME_MODULES)
def test_module_fits_original_memory_map(built, mod):
    sym = symbols(built, mod)
    start, end = sym["MODULE_START"], sym["MODULE_END"]
    lo, hi = MEMORY_LIMITS[mod]
    assert start == lo and end <= hi, f"{mod}: ${start:04X}-${end:04X}"
    assert (built / f"{mod}.bin").stat().st_size == end - start


@pytest.mark.parametrize("mod", ["AUTO", "CTRL", "CTRLSUBS", "FRAMEADV", "GAMEBG",
                                 "MASTER", "MOVER", "UNPACK"])
def test_jump_tables_target_own_module(built, mod):
    b = (built / f"{mod}.bin").read_bytes()
    sym = symbols(built, mod)
    start, end = sym["MODULE_START"], sym["MODULE_END"]
    n = 0
    while b[3 * n] == 0x4C:
        target = b[3 * n + 1] | b[3 * n + 2] << 8
        assert start <= target < end, f"{mod} entrée {n}: ${target:04X}"
        n += 1
    assert n > 0


def test_tables_content(built):
    b = (built / "TABLES.bin").read_bytes()
    assert list(b[:256]) == [v for v in range(36) for _ in range(7)] + [36] * 4
    assert list(b[256:512]) == [v for _ in range(36) for v in range(7)] + [0, 1, 2, 3]


def test_seqtable_bytecode_is_consistent(built):
    """Toutes les séquences se parcourent : frames 0..240, goto dans la table."""
    b = (built / "SEQTABLE.bin").read_bytes()
    base = 0x3000
    nargs = {0xFE: 0, 0xFD: 0, 0xFC: 0, 0xFB: 1, 0xFA: 1, 0xF9: 1, 0xF8: 2,
             0xF7: 2, 0xF6: 0, 0xF5: 0, 0xF4: 0, 0xF3: 1, 0xF2: 1, 0xF1: 0}
    ptrs = [b[2 * i] | b[2 * i + 1] << 8 for i in range(114)]
    for p in ptrs:
        pc, seen = p, set()
        while pc not in seen:
            seen.add(pc)
            assert base <= pc < base + len(b)
            op = b[pc - base]
            if op == 0xFF:
                pc = b[pc - base + 1] | b[pc - base + 2] << 8
            elif op >= 0xF1:
                pc += 1 + nargs[op]
            else:
                assert op <= 240
                pc += 1


def test_version_string(built):
    assert b"9/7/89" in bytes(c & 0x7F for c in (built / "VERSION.bin").read_bytes())
