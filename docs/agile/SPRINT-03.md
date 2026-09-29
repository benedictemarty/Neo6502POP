# Sprint 3 : Traducteur et images au format Neo6502

- **Date** : 2026-09-29
- **Objectif** : rendre le source d'origine assemblable avec 64tass, et produire les images au format du blitter.
- **Version livrée** : `0.3.0`

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-007 : traducteur Merlin → 64tass | 8 | ✅ Les 22 modules du jeu s'assemblent |
| US-012 : images au format blitter | 5 | ✅ 21 banques de 8 Ko pour tout le jeu |
| US-006 : spike de rendu | 5 | ⏭ Reporté : il faut la carte ou l'émulateur Trinity |

## Revue
- **Fidélité de la traduction.** Aucun binaire d'origine n'est disponible, donc la validation est indirecte :
  - chaque module démarre à son `org` et tient dans sa zone de la carte mémoire d'origine, parfois de justesse (HIRES s'arrête en `$F843`, alors que MASTER commence en `$F880`) ;
  - les tables de sauts pointent dans leur module ;
  - les tables de TABLES sont exactes ;
  - le bytecode des 114 séquences se parcourt entièrement (220 `goto`).
- **Pièges Merlin traités** :
  - évaluation de gauche à droite (`t-60*min`) ;
  - labels variables (`]x`) et variables redéfinies dans les boucles ;
  - label placé sur une ligne `dum` ;
  - `fin` orphelin (SPECIALK) et `do` non refermé en fin de fichier (GRAFIX) ;
  - labels en collision avec des mots réservés de 64tass (`clr`, `_lay`).
- **Constat** : MISC s'arrête en `$FE2B`, au-delà de `$FC00`, l'adresse de DEBUGS. Ce module de débogage n'est présent que dans `04 Support`.
- **Trinity.** Le mode 16 couleurs (ticket T-90) reste à l'étude. L'ADR-002 est révisée pour viser Trinity : images en flash, miroirs précalculés.

## Rétrospective
- À garder : valider par des invariants (carte mémoire, bytecode) quand il n'y a pas de référence binaire.
- À améliorer : aucun test ne tourne encore sur la cible. US-006 devient la priorité.

## Proposition pour le sprint 4
US-006 (spike de rendu sur Trinity, mesure du débit), US-008 (modes d'opacité), puis l'affichage d'une salle statique (US-030).
