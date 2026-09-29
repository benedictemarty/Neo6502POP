"""Tests du décodeur de tables d'images (tools/popdata/imgtab.py)."""
import pytest

from popdata import IMAGES_DIR, imgtab

ALL_TABLES = sorted(p.name for p in IMAGES_DIR.glob("IMG.*"))


def make_table(images):
    """Construit une table synthétique (liste de (w, h, data))."""
    n = len(images)
    body = b""
    ptrs = []
    offset = 1 + 2 * n
    for w, h, data in images:
        ptrs.append(imgtab.TABLE_BASE + offset + len(body))
        body += bytes([w, h]) + data
    head = bytes([n]) + b"".join(p.to_bytes(2, "little") for p in ptrs)
    return head + body


def test_synthetic_rows_are_flipped():
    # 1 octet de large, 2 lignes : stocké bas (0x01) puis haut (0x40)
    img, = imgtab.parse(make_table([(1, 2, bytes([0x01, 0x40]))]))
    assert img.row(0) == bytes([0x40]) and img.row(1) == bytes([0x01])


def test_bit0_is_leftmost_pixel():
    img, = imgtab.parse(make_table([(1, 1, bytes([0x81]))]))
    bits = img.bits(0)
    assert [on for on, _ in bits] == [1, 0, 0, 0, 0, 0, 0]
    assert all(pal == 1 for _, pal in bits)


def test_color_rules():
    # 0x03 : deux pixels voisins -> blancs ; 0x04 isolé en x=2 -> couleur paire
    img, = imgtab.parse(make_table([(1, 1, bytes([0x03])), ]))
    assert imgtab.render_color(img)[0][:2] == [imgtab.WHITE, imgtab.WHITE]
    img, = imgtab.parse(make_table([(1, 1, bytes([0x04]))]))
    assert imgtab.render_color(img)[0][2] == imgtab.ARTIFACT[0][0]
    assert imgtab.render_color(img, x0=1)[0][2] == imgtab.ARTIFACT[0][1]


def test_bad_pointer_raises():
    data = bytearray(make_table([(1, 1, b"\0")]))
    data[1:3] = (0x5000).to_bytes(2, "little")
    with pytest.raises(ValueError):
        imgtab.parse(bytes(data))


@pytest.mark.parametrize("name", ALL_TABLES)
def test_all_tables_decode(name):
    images = imgtab.load(name)
    assert images
    for img in images:
        assert len(img.data) == img.width * img.height


def test_chtab1_stand_frame():
    """Image 15 de CHTAB1 (prince debout) : 2 octets x 41 lignes."""
    img = imgtab.load("IMG.CHTAB1")[14]
    assert (img.width, img.height) == (2, 41)


def test_contact_sheet_and_cli(tmp_path):
    import imgtab2png
    assert imgtab2png.main(["-o", str(tmp_path), "--singles", "IMG.CHTAB7"]) == 0
    assert (tmp_path / "IMG.CHTAB7.mono.png").is_file()
    assert (tmp_path / "IMG.CHTAB7.color.png").is_file()
    assert len(list((tmp_path / "IMG.CHTAB7").glob("*.png"))) == 8
