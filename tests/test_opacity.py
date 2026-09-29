"""Tests des modes d'opacité : référence Apple contre traduction blitter (ADR-003)."""
import random

import pytest

from popdata import imgtab, neogfx, opacity as op

W, H = 40, 6


def rand_image(rng, w=14, h=H, density=0.4):
    return [[int(rng.random() < density) for _ in range(w)] for _ in range(h)]


def rand_screen(rng, density):
    return [[int(rng.random() < density) for _ in range(W)] for _ in range(H)]


def cases(n=300, seed=1):
    rng = random.Random(seed)
    for _ in range(n):
        yield rand_image(rng), rand_screen(rng, rng.choice([0, 0.3, 0.7])), rng.randrange(2, 20)


def test_masktab_parsed():
    m = op.masktab()
    assert len(m) == 128 and m[0] == 0xFF and m[1] == 0xFC and m[2] == 0xF8 and m[4] == 0xF1


def test_masktab_is_bytewise_dilation():
    """Le halo de MASKTAB = pixels allumés et leurs voisins, dans l'octet (7 pixels)."""
    m = op.masktab()
    for b in range(128):
        bits = [(b >> k) & 1 for k in range(7)]
        dil = [int(any(bits[j] for j in (k - 1, k, k + 1) if 0 <= j < 7)) for k in range(7)]
        clear = ~m[b] & 0x7F
        assert [(clear >> k) & 1 for k in range(7)] == dil, b


@pytest.mark.parametrize("mode", [op.AND, op.ORA, op.STA])
def test_exact_modes(mode):
    for img, scr, x in cases():
        assert op.neo_draw(scr, img, x, mode) == op.apple_draw(scr, img, x, mode)


def test_mask_differs_only_at_halo_edges():
    """Neo : dilatation complète ; Apple : limitée à l'octet. Écart = pixels noircis
    en plus, voisins d'un pixel de l'image à travers une frontière d'octet ou au bord."""
    for img, scr, x in cases():
        apple = op.apple_draw(scr, img, x, op.MASK)
        neo = op.neo_draw(scr, img, x, op.MASK)
        for y in range(H):
            for sx in range(W):
                if apple[y][sx] != neo[y][sx]:
                    assert apple[y][sx] == 1 and neo[y][sx] == 0     # Neo noircit plus
                    px = sx - x
                    boundary = [p for p in (px - 1, px + 1)
                                if 0 <= p < len(img[y]) and img[y][p] and p // 7 != px // 7]
                    assert boundary or not 0 <= px < len(img[y]), (y, sx)


def test_eor_exact_on_black_background():
    rng = random.Random(7)
    for _ in range(300):
        img = rand_image(rng)
        scr = [[0] * W for _ in range(H)]
        x = rng.randrange(2, 20)
        assert op.neo_draw(scr, img, x, op.EOR) == op.apple_draw(scr, img, x, op.EOR)


def test_eor_differs_only_under_lit_right_edges():
    for img, scr, x in cases():
        apple = op.apple_draw(scr, img, x, op.EOR)
        neo = op.neo_draw(scr, img, x, op.EOR)
        for y in range(H):
            ext = img[y] + [0]
            sh = op.shift_right(ext)
            for sx in range(W):
                if apple[y][sx] != neo[y][sx]:
                    px = sx - x
                    assert 0 <= px < len(ext) and not ext[px] and sh[px] and scr[y][sx]


def test_blit_counts():
    assert [op.blit_count(m) for m in (op.AND, op.ORA, op.STA, op.EOR, op.MASK)] == [1, 1, 2, 2, 3]


def test_variant_bitmaps():
    img = [[1, 1, 0, 1]]
    assert op.variant_bitmap(img, "inverted") == [[0, 0, 1, 0]]
    assert op.variant_bitmap(img, "eor") == [[1, 0, 1, 1, 1]]


def test_and_images_exist():
    tables = {}
    for table, index in op.AND_IMAGES:
        tables.setdefault(table, imgtab.load(table))
        assert 1 <= index <= len(tables[table])


def test_eor_variant_of_mirror_is_computed_after_mirroring():
    img = imgtab.load("IMG.CHTAB1")[14]
    m = neogfx.convert("IMG.CHTAB1", img, mirrored=True, variant="eor")
    rows = op.variant_bitmap(neogfx.pixel_rows(img, mirrored=True), "eor")
    assert m.data == b"".join(neogfx.pack_row(r) for r in rows)
    assert m.width_px == img.width * 7 + 1


def test_game_with_variants_fits_flash():
    from popdata import IMAGES_DIR
    bs = neogfx.build({p.name: imgtab.load(p.name) for p in sorted(IMAGES_DIR.glob("IMG.*"))})
    assert len(bs.banks) <= neogfx.MAX_BANKS
    variants = {p.image.variant for p in bs.placements}
    assert variants == {"normal", "inverted", "eor"}
