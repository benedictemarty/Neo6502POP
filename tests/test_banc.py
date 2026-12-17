"""Banc de lecture de la clé (US-061). L'émulateur ne reproduit pas les temps : seuls le
déroulement, l'absence d'erreur et le rapport sont vérifiés."""
import os
import subprocess

import pytest

import banc
import run_neo


def test_report_is_translated_to_milliseconds():
    assert banc.parse("M0 000A 00000032 00\rFIN") == [(banc.LABELS[0], 50.0, 0)]
    with pytest.raises(ValueError):
        banc.parse("M0 000A 00000032 00\r")


def test_bench_runs_without_error(tmp_path):
    neo = run_neo.neo_binary(None)
    if neo is None:
        pytest.skip("émulateur absent")
    program = banc.build(tmp_path, emulator=True)
    storage = tmp_path / "storage"
    storage.mkdir()
    for name in banc.FILES:
        (storage / name).write_bytes((tmp_path / name).read_bytes())
    subprocess.run([str(neo), program.name], cwd=tmp_path, timeout=600, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, env=dict(os.environ, NEO_NO_HOST_INPUT="1"))
    reports = [p for p in storage.iterdir() if p.name.upper() == "BANC.TXT"]
    assert reports, "pas de rapport"
    result = banc.parse(reports[0].read_text(encoding="latin-1"))
    assert [label for label, _, _ in result] == banc.LABELS
    assert [errors for _, _, errors in result] == [0] * 6


def test_bench_report_reaches_the_probe_journal(tmp_path):
    """La sonde relit le journal ($2000, longueur en $1FFE) : le rapport complet y est copié."""
    neo = run_neo.neo_binary(None)
    if neo is None:
        pytest.skip("émulateur absent")
    banc.build(tmp_path)
    (tmp_path / "storage").mkdir()
    for name in banc.FILES:
        (tmp_path / "storage" / name).write_bytes((tmp_path / name).read_bytes())
    journal = run_neo.run(banc.ROOT / "src/spike/banc.asm", tmp_path, neo)
    assert [label for label, _, _ in banc.parse(journal)] == banc.LABELS
