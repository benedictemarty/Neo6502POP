# Sprint 5 : Modes de dessin, mesures sur carte, salle statique

- **Date de début** : 2026-09-29
- **Objectif** : traduire les modes de dessin d'origine, mesurer le blitter sur la carte, choisir le mode d'affichage, puis afficher une salle.
- **Statut** : en cours

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-008 : modes d'opacité | 3 | ✅ ADR-003, `tools/popdata/opacity.py`, variantes en flash (v0.5.0) |
| US-006 : mesures sur carte | — | ⏳ `BLITBENCH.NEO` à lancer sur la carte |
| US-030 : salle statique du niveau 1 | 5 | ✅ Référence Python (360 salles), puis code d'origine sur Neo6502 : listes identiques, écran exact au pixel près (v0.6.0) |

## Notes
- Validation d'US-008 : le modèle de référence Apple (d'après `HIRES.S`, avec `MASKTAB` lu dans le source) est comparé à sa traduction sur des images et des fonds aléatoires. AND, ORA et STA sont exacts ; les écarts du masque et du XOR sont bornés et testés.
- Le paquet de la carte est vérifié identique à celui de la v0.4.0.

## Revue (US-030)
- **Première exécution du code du jeu sur Neo6502.** Les modules traduits sont chargés à leurs adresses Apple. `SURE` d'origine construit des listes identiques à celles de la référence Python (7 salles testées, donjon et palais). Une HAL provisoire dessine avec le blitter, et l'écran relu est identique au pixel près.
- Défauts trouvés grâce à ce test :
  1. l'ADR-003 oubliait deux images tracées en AND (`gatecmask`, `doormask`) ; un test systématique les couvre désormais ;
  2. le rectangle du mode STA était arrondi à 8 pixels ; corrigé avec une source 1 octet par pixel ;
  3. un **défaut du blitter Trinity** (contrôle T-61 en pixels au lieu d'octets) ; contourné au placement en banques, et signalé à Trinity.
- Rétrospective : la comparaison « listes + pixels » contre une référence indépendante a trouvé trois défauts qu'aucun test unitaire n'aurait vus. On la garde pour toute la suite du portage.
