"""Essais de l'étude Oric (US-084) sous Phosphoric : lecture par l'API de la LOCI et dessin hires au processeur.

Ignorés si l'émulateur Phosphoric est absent (variable ORIC_EMU, sinon ~/Projets/Phosphoric/phosphoric)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "oric"), str(RACINE / "tools")]
import mesure  # noqa: E402
import mesure_hires  # noqa: E402

pytestmark = pytest.mark.skipif(not os.access(mesure.EMU, os.X_OK), reason="Phosphoric absent")


def test_la_loci_lit_un_fichier_de_32_ko_sans_erreur():
    sortie = subprocess.run([sys.executable, str(RACINE / "oric" / "mesure.py")], capture_output=True, text=True, timeout=300)
    assert sortie.returncode == 0, sortie.stdout + sortie.stderr
    assert "conforme (tous les octets)" in sortie.stdout


def test_le_dessin_hires_decale_au_pixel_pres_est_exact():
    cycles, ecran = mesure_hires.executer()
    assert ecran == mesure_hires.attendu()
    # le coût croît avec le décalage (boucle de décalage de l'octet) : 0 < 1 < ... < 5
    assert cycles[1:] == sorted(cycles[1:])


@pytest.mark.parametrize("defs, maximum", [(["MASQUE=0"], 11000), (["MASQUE=1"], 13500)])
def test_le_dessin_predecale_est_exact_et_rapide(defs, maximum):
    cycles, ecran = mesure_hires.executer("hires2.s", defs)
    assert ecran == mesure_hires.attendu()
    # le premier intervalle comprend l'effacement de l'écran ; les autres sont des dessins seuls
    assert max(cycles[1:]) <= maximum
    # au moins 2 fois plus rapide que le décalage à l'exécution (oric/hires.s : 31 900 à 54 000 cycles)
    assert max(cycles[1:]) * 2 < 31900


def test_le_decalage_par_tables_est_exact_et_constant():
    cycles, ecran = mesure_hires.executer("hires3.s")
    assert ecran == mesure_hires.attendu()
    # même coût quel que soit le décalage (le premier intervalle comprend l'effacement de l'écran)
    assert max(cycles[1:]) - min(cycles[1:]) < 50
    # plus rapide que le décalage par boucles (essai 2 : 31 900 à 54 000 cycles), un peu plus lent que le prédécalé
    assert max(cycles[1:]) < 18000


def test_les_deux_formats_reduits_gardent_la_forme_de_l_original():
    import reduction
    from images import pixels
    from popdata import imgtab
    # forme affichée sur un écran 4:3 (pixel de l'Oric plus large que celui de l'Apple II)
    for f, (w, h) in reduction.FORMATS.items():
        assert abs(reduction.forme(w, h) - 4 / 3) < 0.001, f
    # le bloc de décor de 28 pixels fait 18 pixels (3 octets) au format A
    assert round(28 * reduction.facteurs("A")[0]) == 18
    img = imgtab.load("IMG.CHTAB1")[39]
    base = len(pixels(img)[0]), len(pixels(img))
    for f in reduction.FORMATS:
        sx, sy = reduction.facteurs(f)
        red = reduction.reduire(img, f)
        assert (len(red[0]), len(red)) == (round(base[0] * sx), round(base[1] * sy))
        # la quantité de pixels allumés est conservée à 15 % près
        assert abs(reduction.densite(red) / reduction.densite(pixels(img)) - 1) < 0.15


def test_la_taille_des_tables_reduites():
    import reduction
    for nom in ("IMG.CHTAB1", "IMG.BGTAB1.DUN"):
        base = reduction.taille_table(nom)
        assert 0.48 < reduction.taille_table(nom, "A") / base < 0.56
        assert 0.30 < reduction.taille_table(nom, "B") / base < 0.40


@pytest.mark.parametrize("fmt, maximum", [("A", 9500), ("B", 6700), ("C", 14300)])
def test_le_dessin_par_tables_d_une_image_reduite_est_exact(fmt, maximum):
    cycles, ecran = mesure_hires.executer("hires3.s", fmt=fmt)
    assert ecran == mesure_hires.attendu(fmt)
    assert max(cycles[1:]) <= maximum
    assert max(cycles[1:]) - min(cycles[1:]) < 50


def test_repartition_du_code_en_banques_est_calculable():
    import banques_oric
    if not banques_oric.ASM.is_dir() or not list(banques_oric.ASM.glob("*.lst")):
        pytest.skip("listings du jeu absents (build/asm)")
    plages, appels, _ = banques_oric.analyser()
    code = sum(b - a for a, b in plages.values())
    assert 28000 < code < 30000          # 14 modules de code : 28 766 octets
    assert sum(appels.values()) > 900    # appels (jsr, jmp) d'un module à un autre


def test_le_traceur_d_appels_regroupe_par_module(tmp_path):
    import trace_appels
    plages = {"X": (0x1000, 0x1100), "Y": (0x2000, 0x2100)}
    trace = tmp_path / "t.txt"
    trace.write_text("1010 2000 5\n1020 2000 3\n2010 1000 2\n1030 1040 7\n6500 6510 9\n1050 6500 4\n")
    appels = trace_appels.lire(trace)
    assert appels[0x1010, 0x2000] == 5
    pp = trace_appels.entre_modules(appels, plages)
    assert pp["X", "Y"] == 8 and pp["Y", "X"] == 2 and pp["X", "X"] == 7
    assert trace_appels.croisements(pp, {"X": 0, "Y": 1}) == 10      # X->Y et Y->X changent de banque
    assert trace_appels.croisements(pp, {"X": 0, "Y": 0}) == 0
    assert trace_appels.ventilation(appels, plages) == (9, 4, 0, 0)  # internes à la HAL, module -> HAL, HAL -> module, autres


def test_le_programme_de_mesure_de_la_loci_se_chronometre_correctement():
    import mesure_chrono
    lignes, ref = mesure_chrono.executer()
    assert any(l.startswith("FIN") for l in lignes)
    ech = [mesure_chrono.decoder(l) for l in lignes if l[:1] == "S" and l[1:2].isdigit()]
    assert len(ech) == 6
    c = mesure_chrono.cycles(ech)
    # le total du programme (VIA) est le temps du programme moins l'effacement de l'écran et l'affichage : 0 à 25 000 cycles
    assert ref - 25000 < c[-1] <= ref
    # la copie de 16 384 octets par le processeur domine (environ 35 cycles par octet)
    assert 540000 < c[-1] - c[-2] < 620000
    somme = next(l for l in lignes if l.startswith("M"))[1:].strip()
    import donnees
    assert somme == f"{donnees.somme_attendue():04X}"


def test_la_lecture_de_la_loci_fonctionne_avec_le_vrai_firmware_co_simule():
    elf = Path(os.environ.get("LOCI_ELF", str(Path.home() / "loci/firmware/build-xip/src/loci-firmware.elf")))
    mkfat = Path(os.environ.get("MKFAT", str(Path.home() / "loci/emul/tools/mkfat16.py")))
    if not (elf.is_file() and mkfat.is_file()):
        pytest.skip("firmware de la LOCI (~/loci) absent")
    import cosim_chrono
    import donnees
    lignes, _ = cosim_chrono.executer()
    assert next(l for l in lignes if l.startswith("N")).replace(" ", "") == "N01004000"   # 256 puis 16 384 octets lus
    assert next(l for l in lignes if l.startswith("E")).replace(" ", "") == "E0000"
    assert next(l for l in lignes if l.startswith("M"))[1:].strip() == f"{donnees.somme_attendue():04X}"


def test_la_reduction_des_decors_ne_fait_pas_disparaitre_les_trames():
    import reduction
    from images import pixels
    from popdata import imgtab
    images = [i for i in imgtab.load("IMG.BGTAB1.DUN") if i.height and sum(map(sum, pixels(i)))]
    for f in "AB":
        # le seuil efface les trames de points isolés, la diffusion d'erreur les garde
        assert any(sum(map(sum, reduction.reduire(i, f, "seuil"))) == 0 for i in images)
        assert all(sum(map(sum, reduction.reduire(i, f, "diffusion"))) > 0 for i in images)
    # au format C (240x200) rien ne disparaît, même au seuil
    assert all(sum(map(sum, reduction.reduire(i, "C", "seuil"))) > 0 for i in images)


def test_ventilation_des_cycles_par_zone(tmp_path):
    import cycles_jeu
    base = tmp_path / "t.txt"
    (tmp_path / "t.txt.cyc").write_text("60 10\n65 100\n7e 5\n10 1000\nea 50\n")
    pages = cycles_jeu.lire(base)
    assert pages[0x65] == 100
    # HAL = pages $64-$7C ; harnais $60-$63 et essai $7D-$7F ; le reste est le jeu d'origine
    assert cycles_jeu.zones(pages) == (100, 15, 1050)
