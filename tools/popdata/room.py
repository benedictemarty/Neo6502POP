"""Rendu de référence d'une salle, fidèle à SURE (FRAMEADV.S) et DRAWALL (GRAFIX.S).

Écran hires simulé : 192 lignes x 40 octets (7 pixels + bit de palette).
Toutes les tables et constantes viennent des binaires traduits (popdata.asmbin).
Les personnages, messages et jauges ne sont pas dessinés.
Spécification et références : docs/RENDU-SALLE.md.
"""
from dataclasses import dataclass, field

from . import asmbin, imgtab, level as lvlmod
from .opacity import masktab

AND, ORA, STA, MASK = 0, 1, 2, 4
ROWS, COLS, BYTES = 192, 10, 40

# identifiants de pièces (BGDATA.S)
(SPACE, FLOOR, SPIKES, POSTS, GATE, DPRESS, PRESS, PANELWIF, PILLARBOTTOM, PILLARTOP,
 FLASK, LOOSE, PANELWOF, MIRROR, RUBBLE, UPRESS, EXIT, EXIT2, SLICER, TORCH, BLOCK,
 BONES, SWORD, WINDOW, WINDOW2, ARCHBOT, ARCHTOP1, ARCHTOP2, ARCHTOP3, ARCHTOP4) = range(30)


def u8(v):
    return v & 0xFF


class Data:
    """Tables du jeu lues dans les modules assemblés."""

    def __init__(self):
        fa = asmbin.load("FRAMEADV")
        self.fa = fa
        t = {}
        for name in ("maska", "piecea", "pieceay", "maskb", "pieceb", "pieceby", "bstripe",
                     "piecec", "pieced", "fronti", "fronty", "frontx"):
            t[name] = fa.table(name, 30)
        for name, n in (("gate8c", 8), ("gate8b", 8), ("spikea", 10), ("spikeb", 10),
                        ("slicerseq", 7), ("slicertop", 5), ("slicerbot", 5),
                        ("slicerbot2", 5), ("slicergap", 5), ("slicerfrnt", 5),
                        ("loosea", 11), ("looseby", 11), ("loosed", 11), ("panelb", 3),
                        ("panelc", 3), ("spaceb", 4), ("spaceby", 4), ("floorb", 4),
                        ("floorby", 4), ("blockb", 2), ("blockc", 2), ("blockd", 2),
                        ("blockfr", 2), ("initsettings", 2)):
            t[name] = fa.table(name, n)
        self.t = t
        self.c = {k: fa.symbols[k] for k in (
            "gatebotSTA", "gatebotORA", "gateB1", "gatecmask", "stairs", "door", "doormask",
            "toprepair", "archpanel", "specialflask", "swordgleam0", "swordgleam1", "looseb",
            "panelb0", "panelc0")}
        tb = asmbin.load("TABLES")
        self.blockbot = list(tb.table("BlockBot", 5))
        gb = asmbin.load("GAMEBG")
        self.torchflame = list(gb.table("torchflame", 18))
        self.bubble = list(gb.table("bubble", 9))
        misc = asmbin.load("MISC")
        self.bgset1 = list(misc.table("bgset1", 15))
        self.masks = masktab()


@dataclass
class Entry:
    image: int          # bit 7 : bgtable2
    x: int              # XCO (octets)
    y: int              # YCO (ligne du bas)
    op: int
    offset: int = 0


@dataclass
class Lists:
    back: list = field(default_factory=list)
    mid: list = field(default_factory=list)
    fore: list = field(default_factory=list)
    notes: list = field(default_factory=list)   # cas incertains rencontrés


class Room:
    def __init__(self, data, lvl, level_no, scrn):
        self.d, self.lvl, self.level_no, self.scrn = data, lvl, level_no, scrn
        self.bgset = data.bgset1[level_no]
        self.palace = self.bgset == 1
        self.lists = Lists()
        self.spec = self._initial_spec()
        r = lvl.room(scrn) if scrn else None
        self.left, self.right, self.above, self.below = (
            (r.left, r.right, r.up, r.down) if r else (0, 0, 0, 0))
        self.belowl = lvl.room(self.below).left if self.below else 0
        self.state = 0

    # ---- données de niveau -------------------------------------------------
    def _initial_spec(self):
        """BLUESPEC après SETINITIALS (SUBS.S:1441, getinitobj1)."""
        raw = self.lvl.raw
        spec = bytearray(raw[lvlmod.OFF_BLUESPEC:lvlmod.OFF_BLUESPEC + 720])
        for i in range(720):
            piece = raw[lvlmod.OFF_BLUETYPE + i] & 0x1F
            if piece == GATE:
                s = spec[i]
                spec[i] = self.d.t["initsettings"][s - 1] if 1 <= s <= 2 else s
            elif piece == LOOSE:
                spec[i] = 0
            elif piece == FLASK:
                spec[i] = u8(spec[i] << 5)
        return spec

    def getobjid(self, scrn, y):
        """(objid, state) ; getobjid FRAMEADV.S:2041."""
        if scrn == 0:
            return SPACE, self.state
        idx = (scrn - 1) * 30 + y
        state = self.spec[idx]
        oid = self.lvl.raw[lvlmod.OFF_BLUETYPE + idx] & 0x1F
        if oid == PRESS:
            if self.lvl.raw[lvlmod.OFF_LINKMAP + state] & 0x1F >= 2:
                oid = DPRESS
        elif oid == UPRESS:
            if self.lvl.raw[lvlmod.OFF_LINKMAP + state] & 0x1F >= 2:
                state, oid = 0, FLOOR
        return oid, state

    # ---- listes (ADDBACK / ADDFORE rejettent YCO >= 192) --------------------
    def add(self, lst, image, x, y, op, offset=0):
        y = u8(y)
        if image == 0 or y >= 192:
            return
        lst.append(Entry(image, u8(x), y, op, offset))

    def back(self, image, x, y, op):
        self.add(self.lists.back, image, x, y, op)

    def fore(self, image, x, y, op):
        self.add(self.lists.fore, image, x, y, op)

    # ---- parcours SURE ------------------------------------------------------
    def build(self):
        d = self.d
        self.prev, self.sprev = self.getprev()
        for rowno in (2, 1, 0):
            self.Dy = d.blockbot[rowno + 1]
            self.Ay = u8(self.Dy - 3)
            self.rowno = rowno
            self.yindex = rowno * 10
            self.preced, self.spreced = self.prev[rowno], self.sprev[rowno]
            self.getbelow()
            for colno in range(COLS):
                self.colno, self.blockxco = colno, colno * 4
                self.objid, self.state = self.getobjid(self.scrn, self.yindex)
                self.red_block_sure()
                self.preced, self.spreced = self.objid, self.state
                self.yindex += 1
        # rangée du dessus (FRAMEADV.S:113-179)
        self.rowno, self.Dy, self.Ay, self.yindex = 2, 2, 0xFF, 20
        self.preced = SPACE           # spreced garde la valeur précédente
        saved = (self.below, self.belowl)
        self.below, self.belowl = self.scrn, self.left
        self.getbelow()
        for colno in range(COLS):
            self.colno, self.blockxco = colno, colno * 4
            if self.above == 0:
                self.objid = FLOOR    # 'state' non modifié (valeur périmée)
            else:
                self.objid, self.state = self.getobjid(self.above, self.yindex)
            self.red_d_sure()
            self.preced, self.spreced = self.objid, self.state
            self.yindex += 1
        self.below, self.belowl = saved
        return self.lists

    def getprev(self):
        if self.left == 0:
            return [BLOCK] * 3, [0] * 3
        pairs = [self.getobjid(self.left, 9 + 10 * r) for r in range(3)]
        return [p[0] for p in pairs], [p[1] for p in pairs]

    def getbelow(self):
        self.BELOW = getattr(self, "BELOW", [FLOOR] * 10)
        self.SBELOW = getattr(self, "SBELOW", [0] * 10)
        if self.rowno < 2:
            self.BELOW[0], self.SBELOW[0] = self.prev[self.rowno + 1], self.sprev[self.rowno + 1]
            for x in range(1, 10):
                self.BELOW[x], self.SBELOW[x] = self.getobjid(self.scrn, self.rowno * 10 + 10 + x - 1)
            return
        if self.below:
            for x in range(1, 10):
                self.BELOW[x], self.SBELOW[x] = self.getobjid(self.below, x - 1)
        else:
            for x in range(1, 10):
                self.BELOW[x] = FLOOR
        if self.belowl:
            self.BELOW[0], self.SBELOW[0] = self.getobjid(self.belowl, 9)
        else:
            self.BELOW[0] = SPACE if self.level_no == 12 else BLOCK

    def red_block_sure(self):
        self.drawc(); self.drawmc(); self.drawb(); self.drawmb(); self.drawd()
        self.drawmd(); self.drawa(); self.drawma(); self.drawfrnt()

    def red_d_sure(self):
        self.drawc(); self.drawmc(); self.drawb(); self.drawd(); self.drawmd(); self.drawfrnt()

    # ---- sections -----------------------------------------------------------
    def checkc(self):
        return self.objid in (SPACE, PILLARTOP, PANELWOF) or self.objid >= ARCHTOP1

    def drawc(self):
        if self.checkc():
            self.dodrawc()
            self.domaskb()

    def dodrawc(self):
        t = self.d.t
        b, sb = self.BELOW[self.colno], self.SBELOW[self.colno]
        if b == BLOCK:
            img = t["blockc"][sb if sb < 2 else 0]
        else:
            img = t["piecec"][b]
            if img == self.d.c["panelc0"]:
                img = t["panelc"][sb] if sb < 3 else 0
        self.back(img, self.blockxco, self.Dy, ORA)

    def domaskb(self):
        img = self.d.t["maskb"][self.preced]
        self.back(img, self.blockxco, self.Dy, AND)

    def drawmc(self):
        if self.objid in (SPACE, PANELWOF, PILLARTOP) and self.BELOW[self.colno] == GATE:
            c = self.d.c
            self.back(c["gatecmask"], self.blockxco, self.Dy, AND)
            p = min(self.SBELOW[self.colno], 188) >> 2
            self.back(self.d.t["gate8c"][p & 7], self.blockxco, self.Dy, ORA)

    def drawb(self):
        t = self.d.t
        if self.objid == BLOCK:
            return
        x, sp = self.preced, self.spreced
        if x == SPACE:
            if sp < 4 and t["spaceb"][sp]:
                self.back(t["spaceb"][sp], self.blockxco, self.Ay + t["spaceby"][sp], ORA)
            return
        if x == FLOOR:
            i = sp if sp < 4 else 0
            if t["floorb"][i]:
                self.back(t["floorb"][i], self.blockxco, self.Ay + t["floorby"][i], ORA)
            return
        if x == BLOCK:
            self.back(t["blockb"][sp if sp < 2 else 0], self.blockxco, self.Ay + t["pieceby"][BLOCK], ORA)
            return
        img = t["pieceb"][x]
        if img == self.d.c["panelb0"]:
            if sp < 3:
                self.back(t["panelb"][sp], self.blockxco, self.Ay + t["pieceby"][x], ORA)
            return
        if img:
            self.back(img, self.blockxco, self.Ay + t["pieceby"][x], ORA)
        if self.palace and t["bstripe"][x]:
            self.back(t["bstripe"][x], self.blockxco, self.Ay - 32, ORA)

    def getloosey(self, state):
        if not state & 0x80:
            return state
        y = state & 0x7F
        return 1 if y > 10 else y

    def drawmb(self):
        x, sp, t, c = self.preced, self.spreced, self.d.t, self.d.c
        if x == GATE:
            self.drawgateb()
        elif x == SPIKES:
            self.back(t["spikeb"][5 if sp & 0x80 else sp], self.blockxco, self.Ay - 1, ORA)
        elif x == LOOSE:
            y = self.getloosey(sp)
            self.back(c["looseb"], self.blockxco, self.Ay + t["looseby"][y], ORA)
        elif x == TORCH:
            if self.blockxco == 0:
                return
            if sp <= 17:
                self.back(self.d.torchflame[sp], self.blockxco + 1, self.Ay - 43, STA)
            else:
                self.lists.notes.append("torche : état > 17 (image périmée), ignorée")
        elif x == EXIT:
            self.drawexitb()

    def drawgateb(self):
        t, c = self.d.t, self.d.c
        blockthr = u8(self.Dy - 62)
        gp = (min(self.spreced, 188) >> 2) + 1
        gatebot = u8(self.Ay - gp)
        if u8(gatebot + 12) < self.Ay:
            self.back(c["gatebotSTA"], self.blockxco, gatebot, STA)
        else:
            self.back(t["pieceb"][GATE], self.blockxco, self.Ay + t["pieceby"][GATE], STA)
            if self.checkc():
                self.dodrawc()
            self.drawa()
            self.back(c["gatebotORA"], self.blockxco, gatebot - 2, ORA)
        y = u8(gatebot - 12)
        yco = y
        while True:
            yco = y
            if y >= 192:
                return
            if y < 7 or u8(y - 7) < blockthr:
                break
            self.back(c["gateB1"], self.blockxco, y, STA)
            y = u8(y - 8)
            if y == 0:
                break
        h = u8(yco - blockthr + 1)
        if 1 <= h <= 8:
            self.back(t["gate8b"][h - 1], self.blockxco, yco, STA)

    def drawexitb(self):
        c = self.d.c
        if self.blockxco >= 36:
            return
        x = self.blockxco + 1
        if self.scrn != self.lvl.kid_room:
            self.back(c["stairs"], x, self.Ay - 12, STA)
        blockthr = u8(self.Dy - 67)
        if blockthr >= 192:
            return
        y = u8(self.Ay - 14 - (self.spreced >> 2))
        while True:
            self.back(c["doormask"], x, y, AND)
            self.back(c["door"], x, y, ORA)
            y = u8(y - 4)
            if y < blockthr:
                break
        top = u8(self.Ay - 64)
        if top < 192:
            self.back(c["toprepair"], x, top, STA)

    def drawd(self):
        t = self.d.t
        if self.objid == BLOCK:
            self.back(t["blockd"][self.state if self.state < 2 else 0], self.blockxco, self.Dy, STA)
        elif self.objid == PANELWOF:
            self.back(t["pieced"][PANELWOF], self.blockxco, self.Dy, ORA)
        else:
            self.back(t["pieced"][self.objid], self.blockxco, self.Dy, STA)

    def drawmd(self):
        if self.objid == LOOSE:
            self.back(self.d.t["loosed"][self.getloosey(self.state)], self.blockxco, self.Dy, STA)

    def drawa(self):
        t = self.d.t
        if self.preced == ARCHTOP1 and self.objid == PANELWOF:
            self.back(self.d.c["archpanel"], self.blockxco, self.Ay + t["pieceay"][PANELWOF], ORA)
        if self.preced in (PANELWIF, PANELWOF, PILLARTOP, BLOCK):
            self.back(t["maska"][self.objid], self.blockxco, self.Ay, AND)
        if self.objid == LOOSE:
            img = t["loosea"][self.getloosey(self.state)]
        else:
            img = t["piecea"][self.objid]
        self.back(img, self.blockxco, self.Ay + t["pieceay"][self.objid], ORA)

    def slicer_k(self):
        s = min(self.state & 0x7F, 6)
        return self.d.t["slicerseq"][s] - 1

    def drawma(self):
        t, c, st = self.d.t, self.d.c, self.state
        if self.objid == SPIKES:
            self.back(t["spikea"][5 if st & 0x80 else st], self.blockxco, self.Ay - 1, ORA)
        elif self.objid == SLICER:
            k = self.slicer_k()
            bot = t["slicerbot2"][k] if st & 0x80 and t["slicerbot2"][k] else t["slicerbot"][k]
            self.back(bot, self.blockxco, self.Ay, ORA)
            self.back(t["slicertop"][k], self.blockxco, self.Ay - t["slicergap"][k], ORA)
        elif self.objid == FLASK:
            x, y, off, typ = self.blockxco, self.Ay, 2, st & 0xE0
            if typ == 0x40:
                y -= 4
            elif typ > 0x40:
                off, y = 3, y - 4
            frame = st & 0x1F
            img = self.d.bubble[frame] if frame <= 8 else 0
            self.add(self.lists.mid, img, x + 2, y - 14, STA, off)
        elif self.objid == SWORD:
            self.back(c["swordgleam1"] if st == 1 else c["swordgleam0"], self.blockxco, self.Ay, STA)

    def drawfrnt(self):
        t, c, oid, st = self.d.t, self.d.c, self.objid, self.state
        if self.preced == GATE:
            self.lists.notes.append("DrawGateBF? ignoré (dépend du prince)")
        if oid == SLICER:
            img = t["slicerfrnt"][self.slicer_k()]
            self.fore(img, self.blockxco, self.Ay, MASK)
            self.fore(img, self.blockxco, self.Ay, ORA)
            return
        img = t["fronti"][oid]
        if oid == FLASK:
            typ = st & 0xE0
            if not (typ == 0xA0 or typ < 0x40):
                img = c["specialflask"]
        if not img:
            return
        y = self.Ay + t["fronty"][oid]
        x = self.blockxco + t["frontx"][oid]
        if oid >= ARCHTOP2:
            self.fore(img, x, y, STA)
        elif not self.palace and oid == POSTS:
            self.fore(img, x, y, STA)
        elif oid == BLOCK:
            self.fore(t["blockfr"][st if st < 2 else 0], x, y, STA)
        else:
            self.fore(img, x, y, MASK)
            self.fore(img, x, y, ORA)


# ---------------------------------------------------------------------------
# DRAWALL : écran hires simulé
# ---------------------------------------------------------------------------

class Screen:
    def __init__(self, masks):
        self.mem = [[0x80] * BYTES for _ in range(ROWS)]     # CLS : octet $80
        self.masks = masks
        self.notes = []

    def _rows(self, img, yco):
        """(ligne écran, octets) du bas vers le haut, clip haut seulement."""
        for i in range(img.height):
            y = yco - i
            if y < 0:
                break
            yield y, img.row(img.height - 1 - i)

    def fastlay(self, img, xco, yco, op):
        for y, row in self._rows(img, yco):
            line = self.mem[y]
            for i, b in enumerate(row):
                x = xco + i
                if x >= BYTES:
                    self.notes.append(f"débordement en X (octet {x})")
                    continue
                if op == AND:
                    line[x] &= b
                elif op == ORA:
                    line[x] |= b
                else:
                    line[x] = b

    def fastmask(self, img, xco, yco):
        for y, row in self._rows(img, yco):
            for i, b in enumerate(row):
                x = xco + i
                if x < BYTES:
                    if not b & 0x80:
                        self.notes.append("FASTMASK sur un octet sans bit 7")
                    self.mem[y][x] &= self.masks[b & 0x7F]

    def lay_offset(self, img, xco, yco, offset, mirror=False):
        """LAY (STA) avec décalage de 0 à 6 pixels : écrit la zone couverte.

        mirror : MLAY (HIRES.S) : XCO <- XCO - WIDTH, puis pixels de la ligne inversés.
        """
        if mirror:
            xco -= img.width
        for y, row in self._rows(img, yco):
            bits = []
            for b in row:
                bits += [(b >> k) & 1 for k in range(7)]
            if mirror:
                bits.reverse()
            start = xco * 7 + offset
            pal = row[0] & 0x80 if row else 0
            for p, bit in enumerate(bits):
                sx = start + p
                bx, k = divmod(sx, 7)
                if bx >= BYTES:
                    continue
                v = self.mem[y][bx]
                v = (v | (1 << k)) if bit else (v & ~(1 << k))
                self.mem[y][bx] = (v & 0x7F) | pal

    def pixels(self):
        """Lignes de (pixel, bit de palette) pour le rendu PNG."""
        return [[((b >> k) & 1, b >> 7) for b in line for k in range(7)] for line in self.mem]


def bg_tables(data, level_no):
    kind = "PAL" if data.bgset1[level_no] == 1 else "DUN"
    return {0: imgtab.load(f"IMG.BGTAB1.{kind}"), 1: imgtab.load(f"IMG.BGTAB2.{kind}")}


def draw(lists, tables, masks):
    """DRAWALL : écran effacé, puis listes bg, mid, fore. Renvoie le Screen."""
    scr = Screen(masks)

    def image(n):
        tab = tables[n >> 7]
        idx = n & 0x7F
        return tab[idx - 1] if 1 <= idx <= len(tab) else None

    for group, entries in (("back", lists.back), ("mid", lists.mid), ("fore", lists.fore)):
        for e in entries:
            img = image(e.image)
            if img is None:
                scr.notes.append(f"image {e.image:#x} absente")
                continue
            if group == "mid":
                scr.lay_offset(img, e.x, e.y, e.offset, mirror=bool(e.op & 0x80))
            elif group == "fore" and e.op == MASK:
                scr.fastmask(img, e.x, e.y)
            else:
                scr.fastlay(img, e.x, e.y, e.op)
    return scr


def build_lists(level_no, scrn, data=None):
    data = data or Data()
    return Room(data, lvlmod.load(level_no), level_no, scrn).build()


def render(level_no, scrn, data=None):
    """Construit les listes de SURE puis exécute DRAWALL. Renvoie (Screen, Lists)."""
    data = data or Data()
    lists = build_lists(level_no, scrn, data)
    return draw(lists, bg_tables(data, level_no), data.masks), lists


def to_png(scr, path, color=True, scale=2):
    from PIL import Image
    rows = scr.pixels()
    out = []
    for line in rows:
        img = imgtab.HiresImage(0, BYTES, 1, bytes(
            sum(line[b * 7 + k][0] << k for k in range(7)) | (line[b * 7][1] << 7)
            for b in range(BYTES)))
        out.append(imgtab.render_color(img)[0] if color else imgtab.render_mono(img)[0])
    im = imgtab.to_pil(out)
    im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(path)
    return im
