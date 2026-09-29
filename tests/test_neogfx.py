"""Tests de la conversion vers le format blitter Neo6502 (tools/popdata/neogfx.py)."""
import json

import pytest

from popdata import imgtab, neogfx
from popdata.imgtab import HiresImage


def test_pack_row_msb_is_left():
    assert neogfx.pack_row([1, 0, 0, 0, 0, 0, 0, 0, 1]) == bytes([0x80, 0x80])


def test_pack_unpack_roundtrip():
    bits = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1]
    assert neogfx.unpack_row(neogfx.pack_row(bits), len(bits)) == bits


def test_convert_ignores_palette_bit_and_mirrors():
    # 1 octet Apple : 0x81 -> pixel 0 allumé, bit de palette ignoré
    img = HiresImage(1, 1, 1, bytes([0x81]))
    normal = neogfx.convert("IMG.CHTAB1", img)
    mirror = neogfx.convert("IMG.CHTAB1", img, mirrored=True)
    assert normal.width_px == 7 and normal.stride == 1
    assert normal.data == bytes([0x80])          # pixel 0 à gauche
    assert mirror.data == bytes([0x02])          # pixel 6 (dernier des 7)


def test_convert_keeps_top_to_bottom_order():
    img = HiresImage(1, 1, 2, bytes([0x01, 0x02]))    # déjà retournée par imgtab
    assert neogfx.convert("T", img).data == bytes([0x80, 0x40])


def test_mirror_needed():
    assert neogfx.mirror_needed("IMG.CHTAB4.GD")
    assert not neogfx.mirror_needed("IMG.BGTAB1.DUN")


def test_bank_never_straddles():
    bs = neogfx.BankSet()
    for k in range(5):
        bs.add(neogfx.NeoImage("T", k, False, 8, 3000, bytes(3000)))
    for p in bs.placements:
        assert p.offset + len(p.image.data) <= neogfx.BANK_SIZE
    assert len(bs.banks) == 3


def test_image_too_big_rejected():
    with pytest.raises(ValueError):
        neogfx.BankSet().add(neogfx.NeoImage("T", 1, False, 8, 9000, bytes(9000)))


@pytest.fixture(scope="module")
def all_tables():
    from popdata import IMAGES_DIR
    return {p.name: imgtab.load(p.name) for p in sorted(IMAGES_DIR.glob("IMG.*"))}


def test_whole_game_fits_flash_banks(all_tables):
    from popdata import opacity
    bs = neogfx.build(all_tables)
    assert len(bs.banks) <= neogfx.MAX_BANKS
    n_images = sum(len(v) for v in all_tables.values())
    n_mirror = sum(len(v) for k, v in all_tables.items() if neogfx.mirror_needed(k))
    n_eor = 2 * sum(len(v) for k, v in all_tables.items() if k in opacity.EOR_TABLES)
    n_inv = 2 * len(opacity.AND_IMAGES)
    assert len(bs.placements) == n_images + n_mirror + n_eor + n_inv


def test_build_without_variants(all_tables):
    bs = neogfx.build({"IMG.CHTAB1": all_tables["IMG.CHTAB1"]}, variants=False)
    assert {p.image.variant for p in bs.placements} == {"normal"}


def test_placements_match_bank_content(all_tables):
    bs = neogfx.build(all_tables)
    banks = bs.padded()
    for p in bs.placements:
        chunk = banks[p.bank][p.offset:p.offset + len(p.image.data)]
        assert chunk == p.image.data


def test_roundtrip_against_hires_decoder(all_tables):
    """Chaque pixel converti = pixel du décodeur hires (sans le bit de palette)."""
    for name in ("IMG.CHTAB1", "IMG.BGTAB1.PAL"):
        for img in all_tables[name]:
            neo = neogfx.convert(name, img)
            for y in range(img.height):
                row = neo.data[y * neo.stride:(y + 1) * neo.stride]
                assert neogfx.unpack_row(row, neo.width_px) == [on for on, _ in img.bits(y)]


def test_cli_outputs(tmp_path):
    import imgtab2neo
    assert imgtab2neo.main(["-o", str(tmp_path), "IMG.CHTAB7", "IMG.BGTAB2.DUN"]) == 0
    index = json.loads((tmp_path / "index.json").read_text())
    # CHTAB7 : 8 + 8 miroirs ; BGTAB2.DUN : 51 + « blank » (12) inversé, normal et miroir
    assert len(index) == 8 * 2 + 51 + 2
    assert sum(1 for e in index if e["variant"] == "inverted") == 2
    for bank in tmp_path.glob("bank*.bin"):
        assert bank.stat().st_size == neogfx.BANK_SIZE
    inc = (tmp_path / "gfxindex.inc").read_text()
    assert "CHTAB7_COUNT = 8" in inc and "CHTAB7_M_COUNT = 8" in inc


def test_trinity_t61_line_check_satisfied(all_tables):
    """Contournement blitter.cpp:622 : dernière ligne + largeur en pixels dans la banque."""
    bs = neogfx.build(all_tables)
    for p in bs.placements:
        im = p.image
        if im.height:
            last = p.offset + (im.height - 1) * im.stride
            assert last + im.stride * 8 <= neogfx.BANK_SIZE, im.key
