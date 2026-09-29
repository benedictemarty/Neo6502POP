# Sprint 5 : Modes de dessin, mesures sur carte, salle statique

- **Date de début** : 2026-09-29
- **Objectif** : traduire les modes de dessin d'origine, mesurer le blitter sur la carte, choisir le mode d'affichage, puis afficher une salle.
- **Statut** : en cours

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-008 : modes d'opacité | 3 | ✅ ADR-003, `tools/popdata/opacity.py`, variantes en flash (v0.5.0) |
| US-006 : mesures sur carte | — | ⏳ `BLITBENCH.NEO` à lancer sur la carte |
| US-030 : salle statique du niveau 1 | 5 | ◐ Étape 1 : rendu de référence Python des 360 salles (`docs/RENDU-SALLE.md`) ; étape 2 (6502) à faire |

## Notes
- Validation d'US-008 : le modèle de référence Apple (d'après `HIRES.S`, avec `MASKTAB` lu dans le source) est comparé à sa traduction sur des images et des fonds aléatoires. AND, ORA et STA sont exacts ; les écarts du masque et du XOR sont bornés et testés.
- Le paquet de la carte est vérifié identique à celui de la v0.4.0.
