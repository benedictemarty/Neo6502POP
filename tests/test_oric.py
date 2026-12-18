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
