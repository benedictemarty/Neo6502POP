#!/usr/bin/env python3
"""Traducteur de source Merlin (Apple II) vers 64tass.

Usage : tools/merlin2tass.py [-o DOSSIER] [--assemble] MODULE.S ...

Principes (voir docs/adr/ADR-001-chaine-assemblage.md) :
- les `put` sont développés en ligne (portée des labels locaux conservée) ;
- expressions : Merlin évalue de gauche à droite sans priorité, on parenthèse ;
- labels locaux `:x` renommés par portée (dernier label global) ;
- labels variables `]x` : les affectations `]x = e` deviennent des variables
  64tass (`:=`), les définitions d'adresse sont renommées de façon unique et
  chaque référence pointe vers la dernière définition précédente (sinon la
  suivante) ;
- directives d'édition/disque (`lst`, `tr`, `usr`, `sav`...) neutralisées ;
- instructions 65816 (code IIGS uniquement) émises en octets bruts.
"""
import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream/Prince-of-Persia-Apple-II"
SOURCE_DIRS = [
    UPSTREAM / "01 POP Source/Source",
    UPSTREAM / "02 POP Disk Routines/CP.525",
    UPSTREAM / "02 POP Disk Routines/RW1835",
    UPSTREAM / "04 Support/MakeDisk/S",
]

MNEMONICS = set("""
adc and asl bcc bcs beq bit bmi bne bpl brk bvc bvs clc cld cli clv cmp cpx
cpy dec dex dey eor inc inx iny jmp jsr lda ldx ldy lsr nop ora pha php pla
plp rol ror rti rts sbc sec sed sei sta stx sty tax tay tsx txa txs tya
bra phx phy plx ply stz trb tsb wai stp
""".split())
ALIASES = {"blt": "bcc", "bge": "bcs"}
# 65816 (code IIGS) : opcode et taille de l'opérande
OPS_65816 = {"xce": (0xFB, 0), "phb": (0x8B, 0), "plb": (0xAB, 0),
             "rep": (0xC2, 1), "sep": (0xE2, 1), "mvn": (0x54, 2)}
IGNORED = {"lst", "lstdo", "tr", "xc", "mx", "sav", "usr", "exp", "end", "typ", "dsk"}
RESERVED = MNEMONICS | {"a", "x", "y", "s", "b", "k", "d", "r", "z", "clr", "gcc", "gcs",
                        "geq", "gne", "gmi", "gpl", "gvc", "gvs", "gra", "shl", "shr",
                        "lsl", "asr", "gge", "glt", "blt", "bge", "gle", "ggt", "rol", "cpa",
                        "jml", "jsl", "rtl", "brl", "tcd", "tcs", "tdc", "tsc", "txy", "tyx", "xba"}

TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<hex>\$[0-9A-Fa-f]+)
  | (?P<bin>%[01]+)
  | (?P<dec>\d+)
  | (?P<chr>"[^"]"?|'[^']'?)
  | (?P<sym>[:\]]?[A-Za-z_?][A-Za-z0-9_?]*|:[0-9A-Za-z_?]+|\][0-9]+)
  | (?P<op>[-+*/&.!<>=^#(),])
""", re.X)


class TranslationError(Exception):
    pass


@dataclass
class Line:
    label: str
    op: str
    operand: str
    comment: str
    src: str        # "FICHIER:ligne"
    raw: str


def find_source(name):
    """Résout `put nom` (sans extension, casse indifférente)."""
    target = name.lower()
    for d in SOURCE_DIRS:
        for p in d.glob("*"):
            if p.name.lower() in (target + ".s", target):
                return p
    return None


def split_line(text):
    """Découpe une ligne Merlin en (label, op, opérande, commentaire)."""
    text = text.rstrip("\r\n")
    if not text.strip() or text.lstrip().startswith(";") or text.startswith("*"):
        return "", "", "", text
    label = ""
    rest = text
    if not text[0].isspace():
        m = re.match(r"(\S+)", text)
        label, rest = m.group(1), text[m.end():]
    rest = rest.lstrip()
    if rest.startswith(";"):
        return label, "", "", rest
    m = re.match(r"(\S+)", rest)
    if not m:
        return label, "", "", ""
    op, rest = m.group(1), rest[m.end():]
    rest = rest.lstrip()
    # opérande : jusqu'au premier blanc hors chaîne
    operand, i, quote = "", 0, None
    while i < len(rest):
        c = rest[i]
        if quote:
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c.isspace() or (c == ";" and op.lower() not in ("asc", "rev")):
            break
        operand += c
        i += 1
    return label, op, operand, rest[i:].strip()


def read_lines(path, stack=()):
    """Lit un fichier et développe récursivement les `put`."""
    if path in stack:
        raise TranslationError(f"inclusion récursive de {path.name}")
    out = []
    for n, raw in enumerate(path.read_text(encoding="latin-1").splitlines(), 1):
        label, op, operand, comment = split_line(raw)
        src = f"{path.name}:{n}"
        if op.lower() == "put":
            inc = find_source(operand)
            if inc is None:
                out.append(Line("", "!missing", operand, comment, src, raw))
                continue
            out.append(Line(label, "", "", f"--- début de {inc.name}", src, raw))
            out.extend(read_lines(inc, stack + (path,)))
            out.append(Line("", "", "", f"--- fin de {inc.name}", src, raw))
        else:
            out.append(Line(label, op, operand, comment, src, raw))
    return out


class Translator:
    def __init__(self, lines):
        self.lines = lines
        self.names = {}          # nom Merlin global -> nom 64tass
        self.local = {}          # (portée, :x) -> nom 64tass
        self.var_labels = {}     # ]x -> [(index de ligne, nom 64tass)]
        self.var_equates = set()
        self.macros = set()
        self.errors = []
        self.started = False
        self._prepare()

    # ---------- noms ----------
    def sanitize(self, name):
        if name in self.names:
            return self.names[name]
        base = re.sub(r"[^A-Za-z0-9_]", lambda m: {"?": "_Q", ".": "_D"}.get(m.group(), "_"), name)
        if base.startswith("_"):
            base = "u" + base
        if base.lower() in RESERVED or base[0].isdigit():
            base = "m_" + base
        candidate, k = base, 1
        used = set(self.names.values())
        while candidate in used:
            k += 1
            candidate = f"{base}_{k}"
        self.names[name] = candidate
        return candidate

    def _prepare(self):
        """Premier passage : portées locales, labels variables, macros."""
        scope = "_top"
        for i, ln in enumerate(self.lines):
            lab, op = ln.label, ln.op.lower()
            ln.scope = scope
            if not lab:
                continue
            if op == "mac":
                self.macros.add(lab.lower())
                continue
            if lab.startswith(":"):
                key = (scope, lab)
                self.local[key] = self.sanitize(f"L_{scope}_{lab[1:]}")
            elif lab.startswith("]"):
                if op == "=":
                    self.var_equates.add(lab)
                else:
                    name = self.sanitize(f"V_{lab[1:]}_{i}")
                    self.var_labels.setdefault(lab, []).append((i, name))
            elif op != "=":
                scope = lab
                ln.scope = scope

    def resolve(self, sym, index, scope):
        if sym.startswith(":"):
            key = (scope, sym)
            if key not in self.local:
                raise TranslationError(f"label local {sym} inconnu dans la portée {scope}")
            return self.local[key]
        if sym.startswith("]"):
            if sym[1:].isdigit():
                return "\\" + sym[1:]          # paramètre de macro
            if sym in self.var_equates:
                return self.sanitize("VAR_" + sym[1:])
            defs = self.var_labels.get(sym)
            if not defs:
                raise TranslationError(f"label variable {sym} inconnu")
            before = [n for i, n in defs if i <= index]
            return before[-1] if before else defs[0][1]
        return self.sanitize(sym)

    # ---------- expressions ----------
    def expr(self, text, index, scope):
        """Traduit une expression Merlin (gauche à droite) en 64tass."""
        toks = []
        pos = 0
        while pos < len(text):
            m = TOKEN_RE.match(text, pos)
            if not m:
                raise TranslationError(f"expression illisible : {text!r}")
            pos = m.end()
            kind = m.lastgroup
            if kind != "ws":
                toks.append((kind, m.group()))
        out = []           # opérandes et opérateurs binaires
        expect_value = True
        prefix = ""
        paren_stack = []
        for kind, val in toks:
            if expect_value:
                if kind == "op" and val in "-<>^" and not prefix:
                    prefix = val
                    continue
                if kind == "op" and val == "*":
                    atom = "*"
                elif kind == "op" and val == "(":
                    paren_stack.append((out, prefix))
                    out, prefix = [], ""
                    continue
                elif kind == "hex" or kind == "bin" or kind == "dec":
                    atom = val
                elif kind == "chr":
                    c = val[1]
                    atom = f"${(ord(c) | (0x80 if val[0] == '\"' else 0)):02x}"
                elif kind == "sym":
                    atom = self.resolve(val, index, scope)
                else:
                    raise TranslationError(f"valeur attendue dans {text!r}")
                if prefix:
                    atom = apply_prefix(prefix, atom)
                    prefix = ""
                out.append(atom)
                expect_value = False
            else:
                if kind == "op" and val == ")":
                    inner = self._fold(out)
                    out, pfx = paren_stack.pop()
                    atom = f"({inner})"
                    if pfx:
                        atom = apply_prefix(pfx, atom)
                    out.append(atom)
                    continue
                if kind != "op" or val not in "+-*/&.!<>=":
                    raise TranslationError(f"opérateur attendu dans {text!r}")
                out.append({".": "|", "!": "^", "=": "=="}.get(val, val))
                expect_value = True
        if paren_stack or expect_value and out:
            raise TranslationError(f"expression incomplète : {text!r}")
        return self._fold(out)

    @staticmethod
    def _fold(items):
        """Gauche à droite ; l'expression complète n'est pas parenthésée
        (64tass prendrait « (e) » pour un adressage indirect)."""
        if not items:
            return ""
        acc = items[0]
        for i in range(1, len(items), 2):
            op, rhs = items[i], items[i + 1]
            op = "//" if op == "/" else op
            acc = f"{acc} {op} {rhs}"
            if i + 2 < len(items):
                acc = f"({acc})"
        return acc

    # ---------- opérandes d'instruction ----------
    def operand(self, text, index, scope):
        if not text:
            return ""
        if text.startswith("#"):
            body = text[1:]
            mode = "<"
            if body[:1] in "<>^":
                mode, body = body[0], body[1:]
            e = self.expr(body, index, scope)
            return "#" + apply_prefix(mode, e)
        m = re.fullmatch(r"\((.*)\),[yY]", text)
        if m:
            return f"({self.expr(m.group(1), index, scope)}),y"
        m = re.fullmatch(r"\((.*),[xX]\)", text)
        if m:
            return f"({self.expr(m.group(1), index, scope)},x)"
        m = re.fullmatch(r"(.*),([xXyY])", text)
        if m:
            return f"{self.expr(m.group(1), index, scope)},{m.group(2).lower()}"
        m = re.fullmatch(r"\((.*)\)", text)
        if m:
            return f"({self.expr(m.group(1), index, scope)})"
        return self.expr(text, index, scope)

    def data_items(self, text, index, scope, width):
        items = []
        for part in split_commas(text):
            part = part.strip()
            mode = ""
            if part[:1] in "#<>":
                mode, part = part[0], part[1:]
            e = self.expr(part, index, scope)
            if mode in ("<", ">"):
                e = apply_prefix(mode, e)
            mask = "$ff" if width == 1 else "$ffff"
            items.append(f"({e}) & {mask}")
        return items

    # ---------- traduction ----------
    def translate(self):
        out = ["; Généré par tools/merlin2tass.py — ne pas modifier.",
               "        .cpu \"w65c02\""]
        in_dum = False
        in_macro = False
        depth = 0
        self.warnings = []
        for i, ln in enumerate(self.lines):
            try:
                op = ln.op.lower()
                if op == "fin" and depth == 0:
                    # Merlin ignore un fin orphelin
                    self.warnings.append(f"{ln.src}: fin sans do, ignoré")
                    out.append(f"{self._label(ln, i)} ; [merlin] fin orphelin ignoré")
                    continue
                depth += {"do": 1, "fin": -1}.get(op, 0)
                out.extend(self._line(i, ln, in_dum, in_macro))
                if op == "dum":
                    in_dum = True
                elif op == "dend":
                    in_dum = False
                elif op == "mac":
                    in_macro = True
                elif op == "<<<":
                    in_macro = False
            except TranslationError as e:
                self.errors.append(f"{ln.src}: {e}  [{ln.raw.strip()}]")
                out.append(f"        .error \"traduction : {ln.src}\"")
        if in_dum:
            out.append("        .endv")
        out.append("MODULE_END" if self.started else "")
        if depth:
            # Merlin referme les do ouverts en fin de fichier
            self.warnings.append(f"{depth} do non refermé(s) en fin de fichier")
            out.extend(["        .endif ; [merlin] fermeture implicite"] * depth)
        return "\n".join(out) + "\n"

    def _label(self, ln, i):
        lab = ln.label
        if not lab:
            return ""
        if lab.startswith(":"):
            return self.local[(ln.scope, lab)]
        if lab.startswith("]"):
            for idx, name in self.var_labels.get(lab, []):
                if idx == i:
                    return name
        return self.sanitize(lab)

    def _line(self, i, ln, in_dum, in_macro):
        op = ln.op.lower()
        opnd = ln.operand
        sc = ln.scope
        cmt = f" ; {ln.comment}" if ln.comment and op else ""
        if not op:
            text = ln.comment.lstrip("*;") if ln.comment else ""
            lab = self._label(ln, i) if ln.label else ""
            return [f"{lab}" + (f" ; {text}" if text else "")] if (lab or text) else [""]
        if op == "!missing":
            raise TranslationError(f"fichier inclus introuvable : {opnd}")
        lab = self._label(ln, i) if ln.label and op not in ("=", "mac") else ""
        if op == "=":
            if ln.label.startswith("]"):
                return [f"{self.sanitize('VAR_' + ln.label[1:])} := {self.expr(opnd, i, sc)}{cmt}"]
            return [f"{self.sanitize(ln.label)} = {self.expr(opnd, i, sc)}{cmt}"]
        if op in IGNORED:
            return [f"{lab} ; [merlin] {ln.op} {opnd}".rstrip()]
        if op == "org":
            res = [f"        * = {self.expr(opnd, i, sc)}{cmt}"]
            if not self.started and not in_dum:
                self.started = True
                res.append("MODULE_START")
            return res + ([lab] if lab else [])
        if op == "dum":
            pre = ["        .endv"] if in_dum else []
            # Merlin : le label d'une ligne dum prend l'adresse courante
            return pre + ([lab] if lab else []) + [f"        .virtual {self.expr(opnd, i, sc)}{cmt}"]
        if op == "dend":
            return [f"        .endv{cmt}"]
        if op == "ds":
            if opnd == "\\":
                return [f"{lab} .fill (256 - (* & $ff)) & $ff{cmt}"]
            size = split_commas(opnd)
            # Merlin remplit de zéros ; en section virtuelle, pas de contenu
            fill = f", {self.expr(size[1], i, sc)}" if len(size) > 1 else ("" if in_dum else ", 0")
            return [f"{lab} .fill {self.expr(size[0], i, sc)}{fill}{cmt}"]
        if op in ("db", "dfb"):
            return [f"{lab} .byte " + ", ".join(self.data_items(opnd, i, sc, 1)) + cmt]
        if op in ("dw", "da"):
            return [f"{lab} .word " + ", ".join(self.data_items(opnd, i, sc, 2)) + cmt]
        if op == "hex":
            digits = opnd.replace(",", "")
            if len(digits) % 2 or not re.fullmatch(r"[0-9A-Fa-f]*", digits):
                raise TranslationError(f"hex invalide : {opnd}")
            return [f"{lab} .byte " + ", ".join(f"${digits[k:k+2]}" for k in range(0, len(digits), 2)) + cmt]
        if op in ("asc", "rev"):
            data = string_bytes(opnd)
            if op == "rev":
                data = data[::-1]
            return [f"{lab} .byte " + ", ".join(f"${b:02x}" for b in data) + cmt]
        if op == "do":
            return ([lab] if lab else []) + [f"        .if ({self.expr(opnd, i, sc)}) != 0{cmt}"]
        if op == "else":
            return ([lab] if lab else []) + [f"        .else{cmt}"]
        if op == "fin":
            return ([lab] if lab else []) + [f"        .endif{cmt}"]
        if op == "lup":
            return ([lab] if lab else []) + [f"        .rept {self.expr(opnd, i, sc)}{cmt}"]
        if op == "--^":
            return ([lab] if lab else []) + [f"        .endrept{cmt}"]
        if op == "mac":
            return [f"{self.sanitize(ln.label)} .macro"]
        if op == "<<<":
            return ["        .endm"]
        if op in OPS_65816:
            code, size = OPS_65816[op]
            args = [a.lstrip("#") for a in split_commas(opnd)] if opnd else []
            if op == "mvn":           # Merlin : mvn src,dst ; code : $54 dst src
                args = args[::-1]
            vals = [f"({self.expr(a, i, sc)}) & $ff" for a in args][:size]
            return [f"{lab} .byte ${code:02x}" + "".join(", " + v for v in vals) + f" ; 65816 {ln.op} {opnd}"]
        if op in self.macros:
            raw_opnd = re.split(r"\s+", ln.raw.strip())
            raw_opnd = raw_opnd[1] if not ln.label and len(raw_opnd) > 1 else (raw_opnd[2] if len(raw_opnd) > 2 else "")
            args = ", ".join(self.expr(a, i, sc) for a in raw_opnd.split(";"))
            return [f"{lab} #{self.sanitize(op)} {args}{cmt}"]
        mnem = ALIASES.get(op, op)
        if mnem in ("inc", "dec") and not opnd:
            opnd = "a"
        if mnem in MNEMONICS:
            if opnd.lower() == "a":
                return [f"{lab} {mnem} a{cmt}"]
            return [f"{lab} {mnem} {self.operand(opnd, i, sc)}{cmt}".rstrip()]
        raise TranslationError(f"directive ou instruction inconnue : {ln.op}")


def apply_prefix(prefix, atom):
    """Préfixes unaires Merlin : - (négation), < (octet bas), > (octet haut), ^ (banque)."""
    if prefix == "-":
        return f"-{atom}"
    shift = {"<": 0, ">": 8, "^": 16}[prefix]
    return f"(({atom}) >> {shift} & $ff)" if shift else f"(({atom}) & $ff)"


def split_commas(text):
    parts, cur, quote = [], "", None
    for c in text:
        if quote:
            cur += c
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
            cur += c
        elif c == ",":
            parts.append(cur)
            cur = ""
        else:
            cur += c
    parts.append(cur)
    return parts


def string_bytes(text):
    """asc "ABC" -> octets avec bit 7 ; asc 'ABC' -> sans ; suffixe hex éventuel."""
    m = re.match(r"""(["'])(.*?)(?:\1|$)(.*)""", text)
    if not m:
        raise TranslationError(f"chaîne invalide : {text}")
    hi = 0x80 if m.group(1) == '"' else 0
    data = [ord(c) | hi for c in m.group(2)]
    tail = m.group(3).lstrip(",")
    if tail:
        if not re.fullmatch(r"[0-9A-Fa-f]+", tail) or len(tail) % 2:
            raise TranslationError(f"suffixe de chaîne invalide : {tail}")
        data += [int(tail[k:k + 2], 16) for k in range(0, len(tail), 2)]
    return data


def translate_file(path):
    tr = Translator(read_lines(Path(path)))
    text = tr.translate()
    return text, tr.errors, tr.warnings


def assemble(asm_path, bin_path, list_path=None):
    cmd = ["64tass", "--mw65c02", "-C", "-a", "--nostart", "-q",
           "-l", str(Path(bin_path).with_suffix(".sym")),
           "-o", str(bin_path), str(asm_path)]
    if list_path:
        cmd[1:1] = ["-L", str(list_path)]
    return subprocess.run(cmd, capture_output=True, text=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modules", nargs="+", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "build/asm")
    ap.add_argument("--assemble", action="store_true")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    status = 0
    for mod in args.modules:
        src = mod if mod.exists() else find_source(mod.stem)
        if src is None:
            print(f"{mod}: introuvable", file=sys.stderr)
            status = 1
            continue
        text, errors, warnings = translate_file(src)
        for w in warnings:
            print(f"{src.stem.upper()}: avertissement : {w}", file=sys.stderr)
        name = src.stem.upper()
        asm = args.out / f"{name}.asm"
        asm.write_text(text, encoding="utf-8")
        for e in errors:
            print(f"{name}: {e}", file=sys.stderr)
        if errors:
            status = 1
        if args.assemble:
            r = assemble(asm, args.out / f"{name}.bin", args.out / f"{name}.lst")
            if r.returncode:
                print(f"{name}: échec 64tass\n{r.stderr}", file=sys.stderr)
                status = 1
            else:
                print(f"{name}: OK ({(args.out / f'{name}.bin').stat().st_size} octets)")
    return status


if __name__ == "__main__":
    sys.exit(main())
