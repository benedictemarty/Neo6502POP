"""Dépôt par la sonde du Pi (US-064), face à une clé simulée."""
import pytest

import carte_pi


class Cle:
    def __init__(self, fichiers):
        self.fichiers, self.ecrits, self.dossiers = dict(fichiers), [], []

    def _nom(self, chemin):
        self.nom = chemin

    def commande(self, n, tolere=()):
        if n == 6:
            self.dossiers.append(self.nom)

    def lire_fichier(self, chemin):
        return self.fichiers.get(chemin)

    def ecrire_fichier(self, chemin, donnees):
        self.ecrits.append(chemin)
        self.fichiers[chemin] = donnees


def test_deposit_stays_in_pop_backs_up_and_skips_identical(tmp_path):
    fichiers = tmp_path / "f"
    fichiers.mkdir()
    for nom, contenu in (("A.BIN", b"a"), ("B.BIN", b"neuf"), ("C.BIN", b"c")):
        (fichiers / nom).write_bytes(contenu)
    cle = Cle({"/POP/A.BIN": b"a", "/POP/B.BIN": b"ancien"})
    bilan = carte_pi.deposer(cle, sorted(fichiers.iterdir()), tmp_path / "anciens")
    assert bilan == [("A.BIN", "identique"), ("B.BIN", "remplacé"), ("C.BIN", "écrit")]
    assert cle.dossiers == ["/POP"]
    assert cle.ecrits == ["/POP/B.BIN", "/POP/C.BIN"]
    assert [p.read_bytes() for p in (tmp_path / "anciens").iterdir()] == [b"ancien"]


@pytest.mark.parametrize("dossier", ["/", "/CIV5", "/POPX", "/POP/../CIV5"])
def test_deposit_refuses_other_folders(dossier, tmp_path):
    cle = Cle({})
    with pytest.raises(SystemExit):
        carte_pi.deposer(cle, [], tmp_path, dossier)
    assert cle.dossiers == [] and cle.ecrits == []


class Sonde:
    """RAM du 6502 qui évolue à chaque lecture de l'horloge ; le clavier est ignoré."""

    def __init__(self):
        self.t = 0.0
        self.etapes = [(0, 1, 0), (1, 2, 0), (3, 2, 1), (5, 3, 1)]    # (instant, niveau, jeu)

    def horloge(self):
        self.t += 0.5
        return self.t

    def lire(self, adresse, n):
        a = adresse - carte_pi.RAM_6502
        if a not in (0x10, 0x11):
            return bytes([0])
        _, niveau, jeu = [e for e in self.etapes if e[0] <= self.t][-1]
        return bytes([jeu if a == 0x10 else niveau])

    def ecrire(self, adresse, donnees):
        pass


def test_stopwatch_measures_the_set_change():
    sonde = Sonde()
    secondes = carte_pi.chrono(sonde, "X", jeu=1, niveau=3, avant=2, adr_jeu=0x10, adr_niveau=0x11,
                               horloge=sonde.horloge)
    assert 1.0 <= secondes <= 3.0
