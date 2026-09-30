# Sprint 6 : Couche matérielle (HAL) intégrée au code d'origine

- **Date de début** : 2026-09-30
- **Objectif** : remplacer les routines matérielles Apple par la HAL Neo6502, sans modifier le source d'origine, et préparer l'animation.
- **Statut** : en cours

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-040 : HAL drawall et boucle SURE/FAST | 8 | ◐ `hal_drawall` branché par correction binaire de GRAFIX, retournement à la volée (v0.10.0) ; reste FAST, peel, obj, msg, contours XOR |

## Notes
- Correction binaire vérifiée (`patches.py`) : on n'écrit que sur un `jmp` d'origine.
- Retournement fidèle à `MLAY`. Une entrée synthétique est retournée par le 6502 et comparée au pixel près à la référence, qui gère désormais `MLAY`.
- La carte était prise par NeoShock : tout est validé dans l'émulateur uniquement.
