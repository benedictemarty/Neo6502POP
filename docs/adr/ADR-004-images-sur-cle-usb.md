# ADR-004 : Images chargées depuis la clé USB, sans mémoire flash

- **Statut** : Accepté (consigne de bmarty, 2026-09-30)
- **Date** : 2026-09-30
- **Remplace** : la partie « images en banques de flash » de l'ADR-002 et les variantes précalculées en flash de l'ADR-003.

## Contexte
- Les versions 0.3 à 0.8 écrivaient les images dans les **banques de flash** de Trinity (1,22), que le blitter lit en pages `$A0` à `$BF`.
- La flash est une ressource **partagée** entre les projets de la carte, et elle **s'use**. Les essais du 2026-09-30 ont écrit les banques 0 à 2.
- bmarty demande de **ne plus utiliser la flash** : les images viendront de la clé USB.

## Faits (firmware Trinity)
- La **mémoire graphique** fait 32 Ko (`gfxObjectMemory`, page blitter `$90`). Le blitter la lit comme la flash, et elle **n'est pas persistante**.
- **3,2** avec l'adresse `$FFFF` charge un fichier brut dans la mémoire graphique, à partir de l'offset 0, jusqu'à 32 Ko (`fileimplementation.cpp:129-161`).
- **3,27** lit un fichier ouvert vers une page et une adresse au choix (`$00`, `$80`, `$81`, `$90`). **3,28** fait la même chose en tâche de fond, pendant que le 65C02 continue de tourner.
- Le 6502 ne peut pas lire directement la mémoire graphique. Pour transformer une image, il faut la copier d'abord (12,2).

## Décision
1. **Aucune écriture en flash**. Aucun appel 1,22 n'est fait, et les pages `$A0`-`$BF` ne sont pas utilisées.
2. Les images sont regroupées **par jeu** dans des fichiers de 32 Ko au plus sur la clé, par exemple `BGDUN.BIN`, `BGPAL.BIN` ou `CHTAB1.BIN`. Chaque fichier est chargé en mémoire graphique au lancement, puis à chaque changement de niveau.
3. Budget mesuré en 1 bit/pixel :

| Jeu | Taille | Où |
|---|---|---|
| Décor du donjon (BGTAB1+2, avec les inversées AND) | 12,0 Ko | mémoire graphique |
| Décor du palais | 13,1 Ko | mémoire graphique |
| Prince (CHTAB1, 2, 3, 5), sans retournement | 28,9 Ko | à répartir, voir ci-dessous |
| Adversaire (CHTAB4.*) | 5,1 Ko au plus | idem |

4. Pour le jeu complet, décor, prince et adversaire font environ 46 Ko pour 32 Ko de mémoire graphique. Il faut donc :
   - mettre une partie en RAM 6502, lisible par le blitter en page `$00`. Cela dépend de la future carte mémoire du jeu (US-024) ;
   - calculer **à la volée** les **retournements** et les **contours de l'ombre** : le 6502 transforme l'image dans un tampon d'environ 450 octets, puis on blitte depuis ce tampon. Ils ne sont plus précalculés.

## Conséquences
- (+) La flash n'est plus touchée, donc on n'use plus la mémoire partagée et on ne gêne pas les autres projets.
- (+) Les fichiers se déposent sur la clé par la sonde (T-98) ou à la main.
- (−) Il faut un temps de chargement à chaque changement de niveau. Sa durée sur la carte reste à mesurer ; 3,28 pourra le masquer.
- (−) Retournements et contours coûtent du temps de 6502 à chaque trame, à mesurer.
- Prototypes adaptés et validés dans l'émulateur :
  - `BLITBENCH` : `CHTAB1.BIN` de 17,3 Ko, retournements compris pour ce test ;
  - rendu de salle : `BGDUN.BIN`, `BGPAL.BIN`.

  Résultats identiques à la version flash : relectures identiques, 0 pixel d'écart. **Pas encore réessayé sur la carte.**
- Les fichiers de banques déposés le 2026-09-30 dans `\POP` sur la clé (`BANK*`, `RDUN*`, `RPAL*`) sont devenus inutiles, et les banques de flash 0 à 2 gardent nos images. Leur nettoyage relève de bmarty, ou se fera à la prochaine attribution de la carte.
