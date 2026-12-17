#!/usr/bin/env python3
"""Carte réelle par la sonde Raspberry Pi (US-064). Ce script s'exécute SUR LE PI.

Il réutilise depot_cle.py et rp3s.py (dossier ~/depot-civ du Pi), qui vérifient que la flash
de la carte est le firmware des références avant toute écriture. Il n'écrit que dans le
dossier \\POP de la clé, sauvegarde tout fichier qu'il remplace et relit ce qu'il écrit.
Rien n'est écrit en flash.

Usage (depuis ~/depot-pop, fichiers à déposer dans ./fichiers) :
  carte_pi.py deposer [--dossier /POP/SOUS]
  carte_pi.py taper TEXTE [TEXTE ...]     chaque texte suivi d'Entrée
  carte_pi.py lire NOM SORTIE             fichier \\POP\\NOM
  carte_pi.py ecran SORTIE                mémoire vidéo brute (76 800 octets)
  carte_pi.py chrono NOM JEU NIVEAU AVANT ADR_JEU ADR_NIVEAU ADR_ERREURS
                                          lance NOM et chronomètre son changement d'images
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

DEPOT = Path.home() / "depot-civ"
REFS = DEPOT / "refs-0.16.119-USB.json"
DOSSIER = "/POP"
FR_EXIST = 8
# file du clavier et mémoire vidéo de Trinity 0.16.119 (arm-none-eabi-nm sur l'ELF)
FILE, TETE, QUEUE = 0x20007D68, 0x20039AE2, 0x20039AE3
VIDEO, VIDEO_TAILLE = 0x2002681C, 76800
RAM_6502 = 0x2000DF60                 # cpuMemory


def taper(sonde, texte, pause=2.0):
    for c in (texte + "\r").encode("latin-1"):
        fin = time.time() + 10
        while ((sonde.lire(QUEUE, 1)[0] + 1) & 63) == sonde.lire(TETE, 1)[0]:
            if time.time() > fin:
                sys.exit("file pleine : la carte ne lit pas le clavier")
        q = sonde.lire(QUEUE, 1)[0]
        sonde.ecrire(FILE + q, bytes([c]))
        sonde.ecrire(QUEUE, bytes([(q + 1) & 63]))
    time.sleep(pause)


def dans_le_projet(dossier):
    """Seuls \\POP et ses sous-dossiers sont écrits."""
    morceaux = dossier.split("/")
    if not (dossier == DOSSIER or (dossier.startswith(DOSSIER + "/") and ".." not in morceaux)):
        sys.exit(f"dossier refusé : {dossier} (seulement {DOSSIER})")
    return dossier


def chrono(sonde, texte, jeu, niveau, avant, adr_jeu, adr_niveau, delai=240.0, horloge=time.monotonic):
    """Secondes entre le début du chargement (« loadedset » passe à JEU) et la fin du début de
    niveau (POP_level passe à NIVEAU), une fois le programme TEXTE parti au niveau AVANT."""
    def octet(a):
        return sonde.lire(RAM_6502 + a, 1)[0]

    def attendre(condition, quoi):
        fin = horloge() + delai
        while not condition():
            if horloge() > fin:
                sys.exit(f"délai dépassé : {quoi}")
        return horloge()

    taper(sonde, texte, pause=0)
    attendre(lambda: octet(adr_niveau) == avant and octet(adr_jeu) != jeu, "départ du programme")
    debut = attendre(lambda: octet(adr_jeu) == jeu, "début du chargement")
    return attendre(lambda: octet(adr_niveau) == niveau, "fin du chargement") - debut


def deposer(depot, fichiers, anciens, dossier=DOSSIER):
    """[(nom, état)] ; état : « identique » (rien écrit), « écrit » ou « remplacé »."""
    depot._nom(dans_le_projet(dossier))
    depot.commande(6, tolere=(FR_EXIST,))
    bilan = []
    for f in fichiers:
        chemin = f"{dossier}/{f.name}"
        donnees = f.read_bytes()
        ancien = depot.lire_fichier(chemin)
        if ancien == donnees:
            bilan.append((f.name, "identique"))
            continue
        if ancien is not None:
            anciens.mkdir(parents=True, exist_ok=True)
            (anciens / f"{f.name}.{hashlib.md5(ancien).hexdigest()[:8]}").write_bytes(ancien)
        depot.ecrire_fichier(chemin, donnees)
        if depot.lire_fichier(chemin) != donnees:
            sys.exit(f"relecture différente : {chemin}")
        bilan.append((f.name, "écrit" if ancien is None else "remplacé"))
        print(*bilan[-1], flush=True)
    return bilan


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("deposer").add_argument("--dossier", default=DOSSIER)
    c = sub.add_parser("chrono")
    c.add_argument("nom")
    for champ in ("jeu", "niveau", "avant", "adr_jeu", "adr_niveau", "adr_erreurs"):
        c.add_argument(champ, type=lambda v: int(v, 0))
    sub.add_parser("taper").add_argument("textes", nargs="+")
    lire = sub.add_parser("lire")
    lire.add_argument("nom")
    lire.add_argument("sortie", type=Path)
    sub.add_parser("ecran").add_argument("sortie", type=Path)
    args = ap.parse_args(argv)

    sys.path.insert(0, str(DEPOT))
    import depot_cle
    import rp3s
    refs = json.loads(REFS.read_text())
    sonde = rp3s.Sonde()
    try:
        depot_cle.verifier_firmware(sonde, refs)
        if args.cmd == "taper":
            for texte in args.textes:
                taper(sonde, texte)
        elif args.cmd == "chrono":
            s = chrono(sonde, args.nom, args.jeu, args.niveau, args.avant, args.adr_jeu, args.adr_niveau)
            time.sleep(3)
            print(f"chargement {s * 1000:.0f} ms, erreurs {sonde.lire(RAM_6502 + args.adr_erreurs, 1)[0]}")
        elif args.cmd == "ecran":
            args.sortie.write_bytes(sonde.lire(VIDEO, VIDEO_TAILLE))
        else:
            depot = depot_cle.Depot(sonde, refs["variables"])
            depot.prendre()
            try:
                if args.cmd == "deposer":
                    bilan = deposer(depot, sorted(Path("fichiers").iterdir()), Path("anciens"), args.dossier)
                    print(f"{len(bilan)} fichiers, {sum(e != 'identique' for _, e in bilan)} écrits")
                else:
                    donnees = depot.lire_fichier(f"{DOSSIER}/{args.nom}")
                    if donnees is None:
                        sys.exit(f"{DOSSIER}/{args.nom} absent")
                    args.sortie.write_bytes(donnees)
            finally:
                depot.rendre()
    finally:
        sonde.fermer()
    return 0


if __name__ == "__main__":
    sys.exit(main())
