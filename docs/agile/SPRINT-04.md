# Sprint 4 : Prototype de rendu (US-006)

- **Date** : 2026-09-29
- **Objectif** : valider l'ADR-002 sur le firmware Trinity, en dessinant les images du prince depuis la flash et en mesurant le blitter.
- **Version livrée** : `0.4.0`

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-006 : prototype de rendu | 5 | ◐ Validé dans l'émulateur ; mesures sur carte en attente |

## Revue
- Premier programme Neo6502 du projet : `src/spike/blitbench.asm`.
- **Chaîne complète validée dans l'émulateur Trinity** : conversion, installation en flash (sans réécrire les banques identiques), blit 1 bit depuis la flash, et relecture des pixels identique aux valeurs calculées, images retournées comprises.
- Contrainte découverte : la largeur passée au blitter doit être un multiple de 8 (stride × 8).
- Le paquet `.NEO` est prêt pour la carte (`tools/build_carte.py`) et vérifié dans l'émulateur.
- Outils : `run_neo.py` (exécution et journal), `mkneo.py` (repris des projets de bmarty, EUPL-1.2).
- Trinity a publié un mode 2 d'essai (320×240, 16 couleurs, deux pages, version 0.16.58). Le blit 1 bit → 16 couleurs n'y existe pas encore.

## Rétrospective
- À garder : vérifier le rendu par relecture des pixels, avec un résultat attendu calculé indépendamment.
- À améliorer : l'émulateur ne donne aucune mesure de temps. Il faut un passage sur la carte avant de choisir le mode d'affichage.

## Suite
1. Lancer `BLITBENCH.NEO` sur la carte, relever les lignes `US`, `BULK` et `M00`-`M02`, et les transmettre à l'étude T-90.
2. US-008 (modes d'opacité), puis US-030 (salle statique).
