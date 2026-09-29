# ADR-001 : Chaîne d'assemblage

- **Statut** : Accepté
- **Date** : 2026-09-29

## Contexte
- Le source d'origine est écrit pour l'assembleur **Merlin** (Apple II) : directives `org`, `put`, `dum`/`dend`, `ds`, `db`, `dw`, `hex`, `usr`, `do`/`else`/`fin`, `lst`, `tr`, et labels locaux `:nom`.
- Il n'existe pas d'assembleur Merlin maintenu sous Linux dans notre environnement.
- Les exemples officiels du Neo6502 utilisent **64tass** : `64tass --mw65c02 --nostart` (dépôt `neo6502-firmware`, `examples/assembly/`).
- Deux assembleurs sont installés : `64tass` et `ca65`.

## Décision
1. Assembleur cible : **64tass** en mode 65C02 (`--mw65c02`).
2. Le source Merlin **n'est pas modifié à la main**. Un traducteur `tools/merlin2tass.py` produit du source 64tass dans `build/`, de façon reproductible et testée.
3. Les modifications propres au portage vivent dans `src/`, sous forme de modules de remplacement et de correctifs appliqués après traduction, jamais dans `upstream/`.
4. L'include d'API `neo6502.asm.inc` de l'exemple officiel sert de référence pour les constantes de l'API.

## Conséquences
- (+) Même outil que la communauté Neo6502, donc les exemples et includes sont directement réutilisables.
- (+) La traduction automatique garde la traçabilité avec le source d'origine.
- (−) Il faut écrire et tester le traducteur. Point délicat : Merlin assemble chaque module séparément, avec des tables de sauts à des adresses fixes.
- Critère de validation : pour un module sans dépendance matérielle (par ex. `SEQTABLE`), le binaire 64tass doit être identique à l'assemblage Merlin attendu. En l'absence de binaire de référence, on compare les tables de données extraites.
