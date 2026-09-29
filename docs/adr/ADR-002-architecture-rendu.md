# ADR-002 : Architecture du rendu et des images

- **Statut** : Proposé. À valider par le spike US-006.
- **Date** : 2026-09-29

## Faits établis
Sources : firmware `neo6502-firmware` (commit `dc70908`) et doc neo6502.com.

- L'écran fait 320×240. La mémoire vidéo occupe **exactement 320×240 octets** (`blitter.cpp`, `pos < 320*240`) : **pas de zone hors écran, pas de double buffer**.
- Chaque octet se partage en **quartet bas = fond** et **quartet haut = sprites**. Palette de 256 entrées.
- La mémoire graphique de stockage fait **32 Ko** (`GFX_MEMORY_SIZE 0x8000`), page blitter `$90`.
- **Blitter** (API 12,3 Complex Blit) :
  - sources acceptées : octets, quartets ou **1 bit par pixel** (bit de poids fort = pixel de gauche, largeur arrondie à 8) ;
  - cibles : octet, quartet haut ou quartet bas ;
  - actions : `copy`, `copymasked`, `solidmasked` (couleur constante là où le bit vaut 1) ;
  - une **largeur de ligne (stride) négative dessine de bas en haut** ;
  - **pas de miroir horizontal**.
- La mémoire 6502 est libre de `$0000` à `$FBFF`. Le noyau occupe `$FC00-$FEFF`, et le bloc API est en `$FF00`.
- Le 6502 n'a **pas d'accès direct** à la mémoire vidéo : tout passe par l'API.

## Budget mémoire des images, pour un niveau (converties en 1 bit/pixel)

| Contenu | Taille |
|---|---|
| Prince (CHTAB1, 2, 3, 5) | 28,9 Ko |
| Adversaire (CHTAB4.*, maximum) | 5,1 Ko |
| Décor (BGTAB1 + BGTAB2) | 11,6 Ko (donjon) / 12,8 Ko (palais) |
| **Total** | **≈ 47 Ko**, alors que la mémoire graphique fait 32 Ko |

## Proposition
1. **Deux couches** :
   - le décor est dessiné dans le quartet bas, uniquement quand il change (changement de salle, blocs animés) ;
   - les personnages vont dans le quartet haut, effacé et redessiné à chaque image.

   Cela supprime les mécanismes `peel`/`layrsave`. Les éléments de premier plan (piliers, murs devant le prince) sont dessinés eux aussi dans le quartet haut, après les personnages.
2. **Images en 1 bit par pixel**, dessinées avec `solidmasked` et une largeur de ligne négative (les lignes sont stockées de bas en haut).
   - Personnages : une seule couleur par image (blanc ou couleur du garde).
   - Décor : un plan de 1 bit **par couleur** (les couleurs d'artefact sont précalculées hors ligne), à mesurer.
3. **Miroir** : réalisé par le 6502 dans un petit tampon (table d'inversion de 256 octets), car le blitter ne le fait pas.
4. **Répartition mémoire** :
   - prince et adversaire dans la mémoire graphique : 34 Ko, donc **dépassement de 2 Ko** à résoudre, par exemple en supprimant les images inutilisées ou en compressant les lignes vides ;
   - décor dans la RAM 6502, qui est accessible au blitter (page `$00`).

## Questions ouvertes (à résoudre par le spike)
- Vitesse réelle du blitter et coût d'un appel API. Quelle cadence atteint-on pour environ 30 blits par image ?
- Fréquence effective du 65C02. Le firmware récent l'a augmentée, valeur non vérifiée.
- Place réelle en RAM 6502 une fois le code traduit : l'estimation de 44 Ko reste à mesurer.
- Nombre de couleurs nécessaires pour le décor, donc nombre de plans.
- Un chargement à la demande depuis la clé USB ou la carte SD (API 3,8 vers `$FFFF`) est-il assez rapide pour servir de solution de repli ?

## Alternatives écartées pour l'instant
- **Sprites matériels** (fichier `.gfx`, 16×16 ou 32×32 en 4 bits) : les images des personnages dépassent le format 32×32 (jusqu’à 8 octets = 56 px de large et 57 lignes de haut, mesuré), et le format 4 bits multiplie la taille par 4.
- **Émulation d'un écran hires 8 Ko en RAM 6502, converti à chaque image** : il faudrait deux pages de 8 Ko, et la conversion complète à chaque image serait coûteuse.
