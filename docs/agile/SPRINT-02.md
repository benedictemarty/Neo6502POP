# Sprint 2 : Décisions techniques et outils de données

- **Date** : 2026-09-29
- **Objectif** : fixer la chaîne d'outils, décoder niveaux et images, et identifier les contraintes du matériel Neo6502.
- **Version livrée** : `0.2.0`

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-003 : ADR chaîne d'assemblage | 3 | ✅ ADR-001 (64tass) ; ADR-002 (rendu) proposé |
| US-010 : décodeur de niveaux | 3 | ✅ `tools/popdata/level.py`, `tools/level2json.py` |
| US-011 : extraction des images en PNG | 5 | ✅ `tools/popdata/imgtab.py`, `tools/imgtab2png.py` |

## Revue
- Les 16 tables d'images se décodent et les planches PNG sont lisibles. Le texte « PRESS BUTTON TO CONTINUE » confirme l'ordre des bits et des lignes.
- Les 15 niveaux se décodent. Anomalie relevée : certaines cartes ont des liens non réciproques (jusqu'à 10 au niveau 6). Ils sont figés en instantané dans les tests ; la cause reste inconnue.
- Découverte majeure : les images demandent environ 47 Ko en 1 bit par pixel, pour 32 Ko de mémoire graphique. Le Neo6502 n'a ni double buffer ni miroir matériel. Voir ADR-002.

## Rétrospective
- À garder : vérifier les affirmations des analyses par script avant de les documenter. Deux erreurs ont ainsi été corrigées (largeur maximale des sprites, symétrie des cartes).
- À améliorer : l'émulateur Neo6502 n'est pas encore installé, donc aucune validation sur la cible pour l'instant.

## Proposition pour le sprint 3
US-006 (spike de rendu sur l'émulateur), US-007 (traducteur Merlin → 64tass), US-012 (conversion des images en 1 bit par pixel).
