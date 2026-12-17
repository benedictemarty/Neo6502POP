"""Chaînage de programmes (US-068). L'émulateur ne reproduit pas les durées."""
import os
import subprocess

import pytest

import chaine
import run_neo


def test_report_is_translated():
    text = f"T000C\rZ00\rR01\rG{chaine.GFX_SUM:04X}\rC00\rFIN"
    assert chaine.parse(text) == {"ms": 120, "page_zero": True, "ram": False, "graphique": True,
                                  "fichier": True}
    with pytest.raises(ValueError):
        chaine.parse("T000C\r")


@pytest.mark.parametrize("start, report", [("DEPART.NEO", "CHAINE1.TXT"), ("DEPART2.NEO", "CHAINE2.TXT")])
def test_next_program_finds_memory_and_open_file(start, report, tmp_path):
    neo = run_neo.neo_binary(None)
    if neo is None:
        pytest.skip("émulateur absent")
    files = chaine.build(tmp_path, emulator=True)
    storage = tmp_path / "storage"
    storage.mkdir()
    for path in files:
        (storage / path.name).write_bytes(path.read_bytes())
    subprocess.run([str(neo), start], cwd=tmp_path, timeout=600, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, env=dict(os.environ, NEO_NO_HOST_INPUT="1"))
    reports = [p for p in storage.iterdir() if p.name.upper() == report]
    assert reports, "pas de rapport"
    result = chaine.parse(reports[0].read_text(encoding="latin-1"))
    assert all(result[k] for k in ("page_zero", "ram", "graphique", "fichier")), result
