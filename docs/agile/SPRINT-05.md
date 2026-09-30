# Sprint 5 : Modes de dessin, mesures sur carte, salle statique

- **Date de début** : 2026-09-29
- **Objectif** : traduire les modes de dessin d'origine, mesurer le blitter sur la carte, choisir le mode d'affichage, puis afficher une salle.
- **Statut** : en cours

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-008 : modes d'opacité | 3 | ✅ ADR-003, `tools/popdata/opacity.py`, variantes en flash (v0.5.0) |
| US-006 : mesures sur carte | — | ✅ 112 µs par blit, rendu exact sur la carte (v0.8.0) |
| US-050 : pilotage par sonde SWD | 5 | ✅ Chargeur + `tools/carte.py`, validés dans l'émulateur et avec un OpenOCD simulé (v0.7.0) |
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

## Revue (US-050)
- Les sessions bbc et telestrat ont expliqué leur usage de la sonde (Debugprobe, OpenOCD de développement, lectures et écritures mémoire sans arrêt de cœur). Aucune ne lance de programme 6502 par SWD : d'où le **chargeur résident** à boîte aux lettres.
- La signature `POPL` vérifie en même temps que le chargeur tourne et que l'ELF de Trinity correspond au firmware flashé.
- Rien n'a été fait sur la carte (partagée) : le premier essai attend son attribution par bmarty.

## Revue (essais sur la carte, 2026-09-30)
- Pilotage par sonde selon la méthode de Trinity (`neotests.py`, T-98) :
  1. vérification que l'ELF est le firmware de la carte (v0.16.62) ;
  2. dépôt de 12 fichiers dans `\POP`, relus à l'identique ;
  3. frappe au clavier par la file du firmware ;
  4. relecture du journal et de l'écran en RAM.
- **BLITBENCH** : rendu exact, blit de 112 µs, ≈ 120 µs par blit en série.
- **Rendu de salle avec le code d'origine** (niveau 1 salle 5, niveau 4 salle 2) : listes identiques, 0 pixel d'écart.
- L'écriture sur la clé partagée a d'abord été bloquée par le contrôle de permissions, puis explicitement autorisée par bmarty.
- Le chargeur résident (`CHARGEUR.NEO`) devient une méthode de réserve : la méthode NeoDOS suffit.

## Revue (US-060, ADR-004)
- Consigne de bmarty : ne plus utiliser la flash. Les prototypes chargent leurs images depuis la clé dans la mémoire graphique (3,2 vers `$FFFF`) et blittent depuis la page `$90`.
- Validé dans l'émulateur, avec des résultats identiques à ceux de la flash. Pas réessayé sur la carte : elle est prise par une autre session (NeoShock).
- Paquet de la clé : 7 fichiers, sans banque. Le dossier de travail est désormais vidé à chaque construction, ce qui a corrigé des fichiers périmés dans le paquet.
