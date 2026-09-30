# ADR-002 : Architecture du rendu et des images

- **Statut** : Proposé. À valider par le spike US-006.
- **Date** : 2026-09-29 (révisé le même jour : cible Trinity)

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

## Révision : cible firmware Trinity

Source : réponses de la session Trinity (dépôt `~/Neo6502Trinity`, branche `trinity`, version 0.16.55 ; commits `a9ff0cd` et `a0009ce`).

### Faits propres à Trinity
Ces fonctions n'existent pas dans le firmware amont `dc70908` :
- **Banques de flash** : 32 × 8 Ko = 256 Ko, lisibles **directement par le blitter** (pages `$A0`-`$BF`, en 12,2 et 12,3), en lecture seule.
- **Pages** : 5,11 choisit la page de dessin, 5,12 la page affichée. La bascule a lieu à la trame suivante. Nombre de pages = 76 800 / taille d'une page, au plus 2 :
  - mode 0 (320×240, 8 bits) : **une seule page** ;
  - mode 1 (720×350, 1 bit) : **deux pages**.
- **Trame** : interruption de trame 1,16 (60 Hz) et compteur 5,37.
- **Fichiers** : lecture de fichier vers la mémoire vidéo ou graphique avec 3,27, et en arrière-plan avec 3,28.
- **Mode 320×240 en 16 couleurs à deux pages** (ticket T-90) : **à l'étude seulement**, pas de réalisation prévue (décision de bmarty, 2026-09-29).

### Conséquences sur la proposition
1. **Images en flash** : tout le jeu, versions retournées comprises, tient dans **21 banques** (mesuré, voir `docs/FORMATS.md`). Les problèmes de mémoire des personnages et du décor disparaissent.
2. **Miroir** : précalculé dans les banques. Le 6502 n'a plus à retourner les images (le point 3 de la proposition initiale devient caduc).
3. **Deux cibles d'affichage restent candidates**. Le spike US-006 départagera, en mesurant le débit du blitter depuis la flash dans chaque mode :

| | Trinity mode 0 | Trinity mode 1 |
|---|---|---|
| Couleurs | 256 (palette) | monochrome |
| Double tampon | non : trame composée puis copiée au retour de trame | oui (5,11 / 5,12) |
| Résolution | 320×240, zone de jeu 280×192 centrée | 720×350, zone de jeu 560×192 (pixels doublés) ou 280×192 |
| Risque | scintillement si la copie dépasse le retour de trame | perte des couleurs |

4. **Si T-90 est réalisé**, le mode 16 couleurs à deux pages devient la cible préférée. Besoins transmis : écriture du blitter vers le 16 couleurs, abscisse impaire, pas négatif, bascule de page, lecture des banques, palette, effacement rapide.

## Résultats du spike US-006 (émulateur Trinity, 2026-09-29)

Programme : `src/spike/blitbench.asm`, lancé par `tools/run_neo.py` ; paquet pour la carte : `tools/build_carte.py`.

**Validé dans l'émulateur `neo`** (Trinity, HEAD `89eeab3`) :
- Installation des images du prince en flash (1,22). Au lancement suivant, les banques identiques ne sont pas réécrites : leur somme Fletcher (1,26) est comparée d'abord.
- Blit 12,3 en `solidmasked`, d'une source 1 bit en flash (`$A0`+n) vers la mémoire vidéo du mode 0. Pour les 6 images de test, dont 2 retournées, la relecture par 5,33 (nombre de pixels, somme des x, somme des y) est **identique** à la valeur calculée en Python.
- Copie brute 12,2 de 8 Ko, de la flash vers la mémoire vidéo, dans les modes 0, 1 et 2 : sans erreur.
- Le paquet `.NEO` se charge et s'exécute.

**Contrainte découverte** : avec une source 1 bit, le blitter traite la largeur par groupes de 8 pixels (`n = n / 8`, `blitter.cpp`). Il faut donc passer **largeur = stride × 8**. Les bits de remplissage valent 0 et restent transparents en `solidmasked`.

**Non mesuré** : les durées valent 0 dans l'émulateur (5,42), et le timer ne voit pas le coût du blitter, qui est exécuté en C sur le PC. **Les mesures doivent être faites sur la carte** avec `BLITBNCH.NEO`, qui affiche :
- `US` : durée du blit le plus long, en µs ;
- `BULK` : 250 blits, en centièmes de seconde ;
- `Mm` : pour chaque mode, la durée de la copie de 8 Ko et les mesures du cœur 1.

## Rendu d'une salle avec le code d'origine (US-030, 2026-09-29)

Programme : `src/room/roomtest.asm` ; lancement : `tools/roomtest_run.py NIVEAU SALLE`.

Les modules d'origine traduits (GRAFIX, TABLES, FRAMEADV, GAMEBG, CTRLSUBS) sont chargés **à leurs adresses Apple**, et le niveau en `$B700`. Le code d'origine `GETSCRNS`, `ZEROLSTS` et `SURE` construit les listes. Une couche HAL remplace `DRAWALL` : elle dessine les listes avec le blitter selon l'ADR-003.

**Résultats dans l'émulateur** (salles 1, 5 et 7 du niveau 1, salles 1 et 2 du niveau 4, salle 1 du niveau 12, salle 3 du niveau 6) :
- les listes bg, mid et fore construites par le 6502 sont **identiques** à celles du rendu de référence Python ;
- l'écran relu est **identique au pixel près** à l'écran attendu avec la sémantique Neo6502 ;
- il diffère de l'écran Apple d'origine de 0 à 19 pixels, qui correspondent aux écarts assumés de l'ADR-003.

**Défaut du firmware Trinity trouvé** : `blitter.cpp:622-624` (`_BLTLineFits`, contrôle T-61) compare `source->width`, exprimée en *valeurs* (pixels pour une source 1 bit), à la place restante *en octets*. Le blit d'une image 1 bit placée près de la fin d'une banque est alors refusé à tort (erreur 1, image à moitié dessinée).

**Contournement** (`neogfx.BankSet.footprint`) : chaque image garantit `début de la dernière ligne + largeur en pixels ≤ 8192`. Tout le jeu tient toujours dans 28 banques. Le défaut est signalé à la session Trinity.

**Corrigé dans Trinity 0.16.61** (ticket T-97, commit `36360de`) : le contrôle compte désormais les octets réellement lus et écrits, arrondis au-dessous (`largeur / 8` en 1 bit). Le contournement est **conservé** tant que la carte peut tourner avec un firmware antérieur à 0.16.61. Il ne coûte que quelques octets par banque, et on pourra le retirer quand la version minimale exigée sera 0.16.61.

**Correction du mode STA** : le rectangle noir doit avoir la largeur **réelle** de l'image (7 × largeur Apple), sans l'arrondi à 8 pixels. Il est dessiné avec une source 1 octet par pixel (format 0), qui n'est pas arrondie. L'index des images passe à 8 octets par entrée pour stocker cette largeur réelle.

## Mesures sur la carte (2026-09-30, Trinity v0.16.62)

Méthode : `tools/carte.py`. On vérifie d'abord que l'ELF est bien le firmware de la carte, puis on dépose les fichiers dans `\POP` par la sonde (T-98), on lance le programme au clavier sous NeoDOS et on relit le journal dans `cpuMemory`.

| Mesure | Valeur |
|---|---|
| Rendu des 6 images de test depuis la flash | identique à l'attendu (relecture 5,33) |
| Blit le plus long (personnage, 5,42 P0=1) | **112 µs** |
| 250 blits avec la boucle 6502 | 30 ms, soit **≈ 120 µs par blit** |
| Copie 12,2 de 8 Ko, flash → VRAM | mode 0 : 2 717 µs ; mode 1 : 1 509 µs ; mode 2 : 1 491 µs |
| Cœur 1 pendant la copie (P2, P3, P4) | mode 0 : 0, 0, 0 ; mode 1 : 0, 33, 0 ; mode 2 : 15 µs, 65, 1 ligne en retard |
| Salle 5 du niveau 1 et salle 2 du niveau 4 avec le code d'origine | listes identiques, **0 pixel d'écart**, aucune erreur du blitter |

**Conclusion.** La vitesse n'est pas un obstacle. Une salle complète demande 100 à 200 blits, soit environ 12 à 25 ms, et une trame de jeu dure environ 83 ms à 12 images/s.

Le vrai critère est l'**absence de page cachée en mode 0** : sans elle, le dessin est visible pendant le balayage.
- **Retenu pour la suite** : mode 0, en limitant le redessin aux zones qui changent. C'est ce que fait déjà le moteur d'origine avec `fast` et `peel`, et le dessin se cale sur le retour de trame.
- **Cible préférée si Trinity réalise T-90** (blit 1 bit vers le mode 2 à deux pages) : le mode 2. Les mesures ont été transmises à Trinity pour son étude.

## Consigne de bmarty (2026-09-30) : pas de mémoire flash
Les images **ne doivent plus être écrites dans les banques de flash** : elles seront chargées **depuis la clé USB**. Voir l'ADR-004.

Pour mémoire, les essais du 2026-09-30 ont écrit les banques de flash 0, 1 et 2 de la carte (journaux `B00 W`, `B01 W`, `B02 W`). Leur contenu antérieur, s'il servait à un autre projet, a été remplacé.
