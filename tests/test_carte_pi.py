"""Dépôt par la sonde du Pi (US-064), face à une clé simulée."""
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
