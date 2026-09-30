# Couche matérielle Neo6502 (HAL)

Source : `src/hal/hal.asm`, en `$6400` pour l'instant. La configuration est générée par `tools/hal_build.py`.

## Branchement sur le code d'origine
La HAL remplace les routines Apple II qui touchent au matériel, **sans modifier le source d'origine**. Les modules traduits sont corrigés **au niveau binaire** (`tools/popdata/patches.py`) : dans la table de sauts de GRAFIX, l'entrée visée est redirigée vers la HAL. La correction vérifie d'abord que l'octet d'origine est bien un `jmp`.

| Entrée d'origine | Adresse | Redirigée vers |
|---|---|---|
| `GRAFIX.drawall` (au lieu de `DRAWALL`, qui passait par HIRES) | `$403` | `hal_drawall` |

## Points d'entrée
| Adresse | Routine | Rôle |
|---|---|---|
| `HAL+0` | `hal_init` | Passe en mode 0 et charge le fichier d'images de la clé dans la mémoire graphique (3,2 vers `$FFFF`, ADR-004). Renvoie l'erreur dans A. |
| `HAL+3` | `hal_drawall` | Remplace DRAWALL : si `genCLS`, efface la zone de jeu, puis dessine les listes bg, mid et fore. |

Variables : `hal_errors` (nombre d'erreurs), `hal_unsup` (non nul si une liste non gérée n'est pas vide), `hal_lasterr` (motif, liste, entrée, image et opération de la dernière erreur).

## Dessin
- **Modes d'opacité** : suites de blits `solidmasked`, selon l'ADR-003.
- **Retournement à la volée** (bit 7 d'`OPACITY`, listes mid) :
  1. l'image est copiée de la mémoire graphique vers un tampon en RAM (12,2) ;
  2. le 6502 inverse chaque ligne : ordre des octets, table `revbits` de 256 octets, puis décalage du remplissage ;
  3. l'image est blittée depuis la RAM (page `$00`).

  Placement fidèle à `MLAY` : `XCO ← XCO − WIDTH`, puis `OFFSET`.
- **Coupe** : en haut seulement, comme FASTLAY.
- **Zone de jeu** : 280×192, en (20, 24) dans l'écran 320×240. Rendu monochrome (couleur 15) pour l'instant.

## Pas encore géré
- Listes `wipe`, `peel`, `obj` (personnages) et `msg` : leur présence est signalée par `hal_unsup`.
- Contours de l'ombre (XOR) calculés à la volée.
- Couleurs : US-009.
- Carte mémoire définitive du jeu complet : US-024. Aujourd'hui, la HAL occupe `$6400-$7Fxx`, zone libre dans le banc de test.

## Validation
`tools/roomtest_run.py` et `tests/test_roomtest.py`, dans l'émulateur :
- `sure` d'origine suivi de `drawall` **par la table de sauts d'origine**, redirigée vers la HAL ;
- une entrée retournée synthétique est ajoutée à la liste mid ;
- listes identiques à la référence Python, écran exact au pixel près, et écart avec l'écran Apple limité aux liserés de l'ADR-003 (19 et 4 pixels).
