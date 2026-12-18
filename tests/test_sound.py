"""US-013 / US-022 : les sons d'origine (SOUND.S) convertis pour le synthétiseur du Neo6502."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import hal_build  # noqa: E402


def test_there_are_twenty_sounds_like_the_original_lookup_table():
    assert len(hal_build.SOUNDS) == 20           # SOUND.S : `lookup`, de DoPlateDown à DoJawsClash


def test_a_tone_has_the_frequency_of_the_apple_speaker_loop():
    # tone(70, 4) : 13 + 1 * (9 * 70 + 10) = 653 cycles par bascule
    assert hal_build.tone_cycles(70) == 653
    assert round(hal_build.CPU_HZ / (2 * hal_build.tone_cycles(70))) == 783
    # une hauteur sur deux octets : l'octet haut multiplie la boucle du milieu (SplatPitch = 1000)
    assert hal_build.tone_cycles(1000) == 13 + 3 * (9 * 232 + 10)


def test_the_generated_table_is_consistent():
    lines = hal_build.sound_lines()
    offsets = [int(v) for v in lines[lines.index("snd_off") + 1].split(".byte")[1].split(",")]
    tones = lines[lines.index("snd_tones") + 1:-1]
    assert len(offsets) == 21 and offsets == sorted(offsets)
    assert offsets[-1] == 4 * len(tones)          # 4 octets par ton : fréquence, durée, type
    assert offsets[1] - offsets[0] == 4           # DoPlateDown : un seul ton
    assert offsets[9] - offsets[8] == 16          # DoGotKey : deux fois (grave, aigu), soit quatre tons


def test_very_short_tones_become_clicks_and_long_ones_stay_tones():
    lines = hal_build.sound_lines()
    tones = [row.split(".byte")[1].split(",") for row in lines[lines.index("snd_tones") + 1:-1]]
    kinds = [int(t[3]) for t in tones]
    assert kinds[0] == 1                          # plaque : 2,5 ms, un déclic (bruit)
    assert kinds[8] == 0                          # « flash message » : 32 ms, un vrai ton
    assert all(int(t[2]) >= 1 for t in tones)     # jamais de durée nulle
