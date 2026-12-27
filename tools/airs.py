"""Airs des scènes (US-034) : airs originaux, en hijaz sur ré comme celui de l'écran titre. La musique
d'origine n'est pas dans les sources publiées ; numéros et noms sont ceux de l'original (s_Danger...).
Une note : nom, octave, durée en unités de 8 centièmes de seconde ; « - » : silence."""

TICK = 2                                          # le firmware compte les durées par pas de 2 centièmes


def ticks(cs):
    """Instant ou durée en centièmes -> pas du firmware, au plus proche."""
    return (cs + 1) // TICK


def asked(n):
    """Durée à demander à 8,7 pour entendre N pas : le firmware joue cs // 2 + 1 pas (sndmanager.cpp)."""
    return TICK * n - 1


def in_ticks(tones):
    """[(fréquence, centièmes, genre)] à la suite -> mêmes tons, durées à demander. Les instants sont
    arrondis depuis le début, pas les durées : des canaux de tons différents restent ensemble."""
    out, at = [], 0
    for f, cs, kind in tones:
        n = ticks(at + cs) - ticks(at)
        at += cs
        if n:
            out.append((f, asked(n), kind))
    return out


SCALE = {"C": 0, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
UNIT = 8
LOUD, SOFT, BASS = 7, 5, 5                        # volumes, en dixièmes du volume réglé
# numéro : (nom d'origine, chant, basse)
SCENES = {
    3: ("Danger", "D4:2 Eb4:1 D4:1 F#4:4 Eb4:2 C4:2 D4:8", "D2:2 D2:2 D2:2 D2:2 Eb2:2 Eb2:2 D2:8"),
    13: ("Timer", "D4:6 Eb4:2 F#4:4 Eb4:4 D4:8 C4:4 Eb4:4 D4:16", "D3:8 D3:8 G2:8 A2:8 D2:16"),
    14: ("Tragic", "A4:8 Bb4:4 A4:4 G4:8 F#4:4 Eb4:4 F#4:12 Eb4:4 D4:16", "D3:16 G2:16 A2:8 Eb2:8 D2:16"),
    15: ("Embrace", "D4:4 F#4:4 A4:8 Bb4:3 A4:1 G4:4 F#4:4 G4:4 A4:8 D5:8 C5:4 Bb4:4 A4:4 G4:2 A4:2 F#4:4 Eb4:4 D4:16",
         "D3:16 G2:8 D3:8 G2:8 D3:8 A2:8 G2:8 A2:8 D2:16"),
    16: ("Heartbeat", "-:16 A4:4 Bb4:2 A4:2 G4:4 F#4:4 Eb4:6 D4:16", "D2:2 D2:6 D2:2 D2:6 D2:2 D2:6 D2:2 D2:6 D2:2 D2:6 D2:2 D2:12"),
}
# la scène d'ouverture et les textes suivent la numérotation des airs du titre
STORY = {
    4: ("Prolog", "D4:12 Eb4:4 F#4:8 G4:8 A4:16 Bb4:4 A4:4 G4:8 F#4:8 G4:4 F#4:4 Eb4:16 D4:8 F#4:8 A4:16 D5:12 C5:4 Bb4:8 A4:8 G4:8 F#4:4 Eb4:4 D4:16",
        "D3:16 D3:16 D3:16 G2:16 D3:16 G2:16 D3:16 A2:16 G2:16 D3:16 G2:16 D2:16"),
    5: ("Sumup", "A4:8 D5:8 C5:4 Bb4:4 A4:8 Bb4:8 A4:4 G4:4 F#4:16 G4:8 A4:4 Bb4:4 A4:8 F#4:8 Eb4:8 F#4:4 G4:4 F#4:16 D4:8 A4:8 G4:4 F#4:4 Eb4:8 D4:32",
        "D3:16 A2:16 G2:16 D3:16 G2:16 D3:16 Eb3:16 D3:16 D3:16 A2:16 D2:32"),
    6: ("Epilog", "D4:8 F#4:8 A4:12 Bb4:4 A4:8 G4:8 F#4:16 G4:8 A4:8 D5:16 C5:8 Bb4:8 A4:16 D5:8 A4:8 Bb4:8 G4:8 A4:8 F#4:4 Eb4:4 D4:32",
        "D3:16 D3:16 G2:16 D3:16 G2:16 D3:16 G2:16 D3:16 D3:16 G2:16 A2:16 D3:32"),
    7: ("Princess", "A4:4 Bb4:2 A4:2 G4:4 F#4:4 G4:2 F#4:2 Eb4:4 D4:12", "D3:8 G2:8 A2:8 D3:12"),
    8: ("Squeek", "Eb5:1 D5:1 Eb5:1 -:2 D5:1 C5:1 D5:2", "-:8 -:1"),
    9: ("Vizier", "D3:4 Eb3:4 D3:2 Ab3:6 G3:4 Eb3:4 D3:12", "D2:8 D2:8 Eb2:8 D2:12"),
    10: ("Buildup", "D4:2 Eb4:2 D4:2 F#4:2 Eb4:2 G4:2 F#4:2 A4:2 G4:2 Bb4:2 A4:2 C5:2 Eb5:12", "D2:4 D2:4 Eb2:4 Eb2:4 F#2:4 G2:4 A2:12"),
    11: ("Magic", "D5:1 A4:1 F#4:1 D4:1 Eb5:1 Bb4:1 G4:1 Eb4:1 D5:1 A4:1 F#4:1 D4:1 Eb5:12", "D3:4 Eb3:4 D3:4 Eb3:12"),
    12: ("StTimer", "D4:6 Eb4:2 F#4:4 Eb4:4 D4:8 C4:4 Eb4:4 D4:16", "D3:8 D3:8 G2:8 A2:8 D2:16"),
}
SQUARE, NOISE = 0, 1
# le coup de tonnerre de l'ouverture : (fréquence du bruit, centièmes, volume) ; un claquement, puis
# un roulement qui s'éteint
THUNDER = [(3500, 4, 10), (2500, 4, 10), (1200, 4, 10), (600, 4, 9), (350, 8, 10)] + [
    (220, 8, v) for v in (9, 10, 8, 9, 9, 7, 9, 7, 8, 6, 7, 5, 7, 5, 5, 4, 5, 3, 3, 1)]


def notes(text):
    """[(note MIDI ou None, unités)]."""
    out = []
    for word in text.split():
        name, length = word.split(":")
        out.append((None if name == "-" else 12 * (int(name[-1]) + 1) + SCALE[name[:-1]], int(length)))
    return out


def duration(song):
    """Centièmes de seconde."""
    return UNIT * sum(n for _, n in notes(song[1]))


def tones(song, start):
    """[(instant en centièmes, canal, fréquence, durée, genre, volume)] : chant canal 0, basse canal 1.

    Une note longue faiblit à mi-durée ; toutes finissent par deux centièmes de silence."""
    out = []
    for channel, text in enumerate(song[1:]):
        t = start
        for note, units in notes(text):
            cs = UNIT * units
            if note is not None:
                f = round(440 * 2 ** ((note - 69) / 12))
                parts = [(cs - 2, BASS)] if channel or units < 4 else [(cs // 2, LOUD), (cs - cs // 2 - 2, SOFT)]
                at = t
                for length, volume in parts:
                    out.append((at, channel, f, length, SQUARE, volume if channel else (volume if units >= 4 else LOUD)))
                    at += length
            t += cs
    return out


def thunder(start):
    """Le tonnerre, sur le canal 2."""
    out, t = [], start
    for f, cs, volume in THUNDER:
        out.append((t, 2, f, cs, NOISE, volume))
        t += cs
    return out
