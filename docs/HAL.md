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
| `HAL+3` | `hal_drawall` | Remplace DRAWALL : attend le retour de trame ; si `genCLS`, efface la zone de jeu, sinon restaure les fonds de la trame précédente ; puis dessine les listes wipe, bg, mid et fore. |

Variables : `hal_errors` (nombre d'erreurs), `hal_unsup` (toujours 0 depuis la v0.15.0 : toutes les listes sont dessinées), `hal_lasterr` (motif, liste, entrée, image et opération de la dernière erreur).

## Dessin
- **Modes d'opacité** : suites de blits `solidmasked`, selon l'ADR-003.
- **Masque selon la liste** :
  - liste **fore** : `FASTMASK` n'applique que le halo noir, et l'image suit dans une entrée ORA séparée (`maddfore`) ;
  - liste **mid** : `LayMask` applique le halo **puis** l'image, dans le même appel.

  Cette différence a été trouvée à l'affichage du prince.
- **Tables** : un répertoire `idx_ptr` de 11 emplacements.
  - Emplacements 0 à 3 : le décor, tables 1 et 2 en versions normale et inversée. La table est choisie par le bit 7 de l'image, la version inversée par le mode AND.
  - Emplacements 4 à 10 : les tables des personnages, chtable1 à chtable7, choisies par `midTAB` quand le bit 7 de `midTYP` est à 1.
- **Liste mid** :
  - type 0 (`fastlay`) : ni décalage ni découpe ;
  - types 1 et 2 (`lay`, `layrsave`) : décalage `OFFSET`, fenêtre `CU`, `CD`, `CL`, `CR` (lignes, octets).
- **Découpe horizontale** : l'image passe par le tampon en RAM, et les colonnes hors fenêtre y sont effacées (`hcrop`). Les octets entièrement à gauche de l'écran sont sautés. Un mode STA découpé horizontalement n'est pas géré (motif `C`).
- **Découpe verticale** : en arithmétique signée sur 16 bits, `haut = YCO − hauteur + 1`, fenêtre `CU..CD−1` et ligne ≥ 0.
- **Retournement à la volée** (bit 7 d'`OPACITY`, listes mid) :
  1. l'image est copiée de la mémoire graphique vers un tampon en RAM (12,2) ;
  2. le 6502 inverse chaque ligne : ordre des octets, table `revbits` de 256 octets, puis décalage du remplissage ;
  3. l'image est blittée depuis la RAM (page `$00`).

  Placement fidèle à `MLAY` : `XCO ← XCO − WIDTH`, puis `OFFSET`.
- **Coupe** : en haut seulement, comme FASTLAY.
- **Zone de jeu** : 280×192, en (20, 24) dans l'écran 320×240. Rendu monochrome (couleur 15) pour l'instant.

## Commandes et boucle de jeu (banc `src/room/roomtest.asm`, `tools/play.py`)
La manette (7,1 : bits 0 gauche, 1 droite, 2 haut, 3 bas, 4-7 boutons) est recopiée dans `kbdX`, `kbdY` et `BTN0`, puis le `ctrlplayer` d'origine interprète la commande. Chaque trame reprend `NextFrame` sans gardes, sons ni messages.

## Carte mémoire

Source unique : `tools/popdata/memmap.py`. Le tableau est produit par `python3 tools/memoire.py --doc` ; `python3 tools/memoire.py` affiche les marges. À la construction, deux blocs chargés qui se recouvrent sont refusés.

<!-- carte : début -->
| Zone | Octets | Contenu |
|---|---|---|
| `$0400`-`$0DD2` | 2515 | module d'origine `GRAFIX` |
| `$0E00`-`$1288` | 1161 | module d'origine `TABLES` |
| `$1290`-`$1FA9` | 3354 | module d'origine `FRAMEADV` |
| `$2000`-`$27F8` | 2041 | module d'origine `TOPCTRL` |
| `$2800`-`$2FD0` | 2001 | module d'origine `FRAMEDEF` |
| `$3000`-`$39F1` | 2546 | module d'origine `SEQTABLE` |
| `$3A00`-`$44FE` | 2815 | module d'origine `CTRL` |
| `$4500`-`$4BF1` | 1778 | module d'origine `COLL` |
| `$4C00`-`$5215` | 1558 | module d'origine `GAMEBG` |
| `$5216`-`$537F` | 362 | couche matérielle : image retournée, contours |
| `$5380`-`$53FF` | 128 | journal des bancs d'essai (essais seulement) |
| `$5400`-`$5DC0` | 2497 | module d'origine `AUTO` |
| `$5DC1`-`$5DFF` | 63 | couche matérielle : table des fonds sauvegardés |
| `$6000`-`$63FF` | 1024 | boucle de jeu (`src/room/roomtest.asm`) |
| `$6400`-`$8FFF` | 11264 | couche matérielle, index, puis images de combat |
| `$9000`-`$ABFF` | 7168 | table `CHTAB3`, puis images de combat |
| `$AC00`-`$B6FF` | 2816 | listes d'images du code d'origine |
| `$B700`-`$BFFF` | 2304 | niveau, relu de la clé |
| `$C100`-`$C4FF` | 1024 | fonds sauvegardés sous les personnages |
| `$C500`-`$CFFF` | 2816 | images de combat |
| `$D000`-`$D8FE` | 2303 | module d'origine `CTRLSUBS` |
| `$D900`-`$DE25` | 1318 | module d'origine `SPECIALK` |
| `$E000`-`$E965` | 2406 | module d'origine `SUBS` |
| `$E966`-`$E9FF` | 154 | commandes enregistrées (essais seulement) |
| `$EA00`-`$EA0F` | 16 | `rts` à la place du module son |
| `$EA10`-`$EDFF` | 1008 | combat, code du niveau, puis images |
| `$EE00`-`$F863` | 2660 | module d'origine `MOVER` |
| `$F880`-`$F8A9` | 42 | `rts` à la place du module MASTER |
| `$F8AA`-`$F8F9` | 80 | couche matérielle : ligne relue |
| `$F900`-`$F98F` | 144 | MISC réduit (`src/game/misc.asm`) |
| `$F990`-`$FBFF` | 624 | début de niveau et redémarrage |
<!-- carte : fin -->

Entre `$DE26` et `$DFD7`, et après le code du niveau jusqu'à `$EDFF`, des images de combat remplissent les trous (bornes calculées à la construction).

## Appels au module HIRES
`GRAFIX` confie une partie de son travail à `HIRES` (mémoire auxiliaire Apple, `$EE00`), qui n'est pas chargé : `MOVER` occupe ces adresses. `patches.patch_grafix_hires` envoie `dimchar` (largeur et hauteur d'une image du prince ou du garde) vers `hal_dimchar`, et tous les autres appels vers `hal_nohires`, qui compte une erreur « H ».

## Gardes et combat (US-047)
- Boucle : `checkalert`, DoKid (avec `firstguard`), DoShad, `checkstrike`, `checkstab`, `chgmeters`, `cutcheck`, `PrepCut` (qui appelle `addguard`), `cutguard`. Au début du niveau, `initialguards`.
- `MISC` ne peut pas être chargé à son adresse (noyau en `$FC00`). `tools/roomtest_build.py` découpe `VanishChar`, `firstguard`, `stabchar`, `unholy` et `checkalert` dans le source traduit, sans les retoucher, et les assemble en `$EA10` (zone du module son, remplacé par des `rts`) ; la table de sauts de `misc.asm` y renvoie.
- Fond sous les personnages : une image à 1 bit par pixel, relue ligne par ligne (12,2), compactée par le 6502, sur une largeur multiple de 8 (le blitter ne copie que des octets entiers en 1 bit). Elle est reposée en deux passes masquées, les pixels blancs puis les noirs (tampon inversé) : pas de rectangle noir préalable, qui se verrait sur l'unique page d'écran. L'action 3 (table de traduction) le ferait en une passe, mais les anciens firmwares Trinity l'ignorent sans erreur. La couleur des jauges ne serait pas rétablie si un rectangle les recouvrait (non constaté).
- Images : mémoire graphique, puis après `CHTAB3`, puis `$C500`-`$CFFF`, puis sous `$9000`.

## Épée et éclairs (US-045)
- `TryPickup`, `pickupsword` et `RemoveObj` d'origine sont utilisés tels quels ; `POTIONEFFECT` d'origine, découpé avec les routines de combat, pose `gotsword` et `lightning`.
- Potions (US-046) : la même routine traite le type de fiole (`lightcolor` `$99` = éclairs orange). L'écran retourné et `wtlessflash` sont portés (US-077, US-072).
- L'original fait un éclair en montrant une page basse résolution unie ; le banc change la couleur 0 (le fond noir) par 5,32 pendant la trame : blanc tant que `lightning` n'est pas nul, rouge quand le prince perd de la vie. Le blanc et le décor se confondent alors.
- Essais : `initialised_level(niveau, start=(salle, case, sens))` déplace le départ du prince.

## Niveau 3 (US-052)
- Lames : `addslicers`, `MOVER`, `checkslice` et la découpe du prince (posture 178) sont ceux d'origine.
- Point de reprise : `milestone3` (`AUTO`) le pose quand le prince quitte la salle 7 par la gauche ; `STARTKID` (`SUBS`) le fait alors repartir en salle 2 et retire la dalle branlante de la salle 7.
- Le banc de jeu remet `milestone` à zéro au lancement et au changement de niveau (`initgame` et `LoadNextLevel`), pas à la mort.
- `origstrength` n'est écrit qu'au lancement et au changement de niveau : `milestone3` y range la force acquise.
- Squelette (US-053) : `BONESRISE` est découpé dans le `MISC` traduit avec les routines de combat (zone `$EA10`), appelé par le rang 12 de la table de sauts et par la boucle après `animtrans`, comme `NextFrame`. Il lui faut `exitopen`, la salle 1 et le prince en colonne 2 ou 3. Ses images viennent du jeu d'images 1 ; il n'a pas de jauge.

## Images selon le niveau (US-051, US-054)
Le décor (`bgset1`) et l'adversaire (`chset`, `MISC.S`) changent selon le niveau, et la mémoire ne tient qu'un jeu d'images à la fois (`SETS` et `LEVEL_SET`, `tools/roomtest_build.py`) :

| Jeu | Décor | Adversaire | Niveaux |
|---|---|---|---|
| 0 | donjon | garde (`CHTAB4.GD`) | 1, 2 |
| 1 | donjon | squelette (`CHTAB4.SKEL`) | 3 |
| 2 | palais | garde | 4 |

Au niveau 4, `chset` vaut 2 et aucun fichier ne porte ce numéro : les images du garde sont reprises, sans certitude que ce soit celles de l'original.

Chaque jeu est indépendant : `place_images` répartit ses images de combat dans les zones libres, puis la HAL est assemblée pour en tirer son index. Parties du jeu `n`, rangées dans `POP.BNK` (US-069) :

| Partie | Destination |
|---|---|
| G | mémoire graphique complète (décor, `CHTAB1`, `CHTAB2`, images) : elle ne se charge que depuis son début (`$FFFF`) |
| A | après `CHTAB3`, jusqu'à `$AC00` |
| B | `$C500`-`$CFFF` |
| C | sous `$9000`, au-dessus de la HAL |
| D | après `SPECIALK`, jusqu'à `$DFD8` |
| E | après les routines de combat, jusqu'à `$EE00` |
| I | répertoire et index de la HAL (depuis `slot_count`) |

`load_level` (`roomtest.asm`) les recharge au début d'un niveau, seulement si le jeu change. Le programme lancé contient déjà le jeu de son premier niveau. Les jeux 2 et au-delà de `chset` propres à un fichier (gros garde, ombre, vizir) et le décor des niveaux 7 à 9 et 12-13 ne sont pas traités.

## Palais (US-054)
- Le banc de jeu pose `BGset1` selon le niveau (`level_bgset`).
- Miroir (US-055) : `MIRAPPEAR` (`SUBS`) le pose quand la sortie s'ouvre ; comme à l'origine, il ne se dessine qu'au redessin suivant de la salle. `COLL` le laisse traverser par un saut avec élan, et `REFLECTION` (`MISC`, rang 9 de la table de sauts) dessine le reflet puis fait naître l'ombre.
- Ombre : entrée mid en mode `eor`. La HAL écrit l'image en noir, remplace dans son tampon chaque ligne par `ligne XOR ligne décalée d'un pixel`, puis l'écrit en couleur (ADR-003). Une image de 56 pixels de large (8 octets Apple) perd le pixel de contour à sa droite.

## Fin de niveau (US-049)
- `ctrlplayer`, la séquence `climbstairs` et la dalle de sortie sont ceux d'origine. La séquence incrémente `NextLevel` ; `check_level` (`roomtest.asm`, bloc `$F990`) reprend le test de `MainLoop`.
- Le niveau suivant passe par le même chemin que la mort : `level_start` relit le niveau depuis la clé. La force maximale atteinte est conservée, et l'épée est donnée à partir du niveau 2.
- `entrance` (TOPCTRL) referme la porte d'arrivée. Un essai qui déplace le départ ne l'appelle pas : il refermerait la sortie de la salle choisie.
- `PLAYABLE_LEVELS` (`tools/roomtest_build.py`) vaut 1 à 14. Au-delà, le niveau courant recommence.
- Les images de la montée (postures 217 à 228) sont dans `CHTAB1`, déjà chargée.
- Non repris : `yellowcheck` (protection contre la copie), messages et musiques. Scènes de la princesse : US-034.

## Mort et redémarrage (US-042)
- Les chutes et les pics appellent `DECSTR` (`misc.asm`), puis `chgmeters` d'origine met à jour la force ; `ctrlplayer` d'origine détecte la mort.
- L'invite « Press button to continue » est du texte Neo6502 (5,6). Les messages en images, le clignotement et le retour à la démo après un délai ne sont pas faits.
- `RESTART` d'origine (`sta ALTZPon`) est remplacé par un saut vers `$6003` : écran effacé, fonds oubliés, niveau rechargé depuis la clé, puis même initialisation qu'au premier départ.

## Trames et fond sous les personnages (peel)
Le mode 0 n'a qu'une page : la restauration porte sur la trame **précédente** (et non deux trames avant, comme sur Apple II).

1. `hal_drawall` attend le changement du compteur de trames (5,37).
2. Les rectangles sauvegardés sont recopiés à l'écran (12,3), du dernier au premier. Si `genCLS`, ils sont abandonnés.
3. Avant de dessiner une entrée mid `layrsave`, le rectangle (une colonne de plus de chaque côté, pour le halo du masque) est copié de l'écran vers `$C100-$CFFF`.

Limites : 8 rectangles et 4 Ko par trame (au-delà : motif `P` dans `hal_lasterr`). La liste `peel` d'origine n'est pas utilisée. La durée du redessin par rapport au retour de trame (scintillement) n'est **pas mesurée** sur la carte.

## Personnages
La liste `obj` n'est pas dessinée par la HAL. Le `FAST` d'origine la transfère dans la liste mid, dans l'ordre (`drawobjs`, tri par Y). La HAL dessine ensuite les entrées mid de type `$82` : table de personnage, masque, retournement selon le sens, découpe.

## Pas encore géré
- Liste `msg` : dessinée en dernier avec les images du décor et le décalage en pixels ; le bit 6 de l'opération (fond sauvegardé sous un message) n'est pas géré et serait signalé en erreur `O`.
- Liste `wipe` : dessinée, mais aucun test ne la remplit encore.
- Couleurs : voir « Couleurs (US-009) » plus bas.
- Carte mémoire définitive du jeu complet : US-024. Aujourd'hui, la HAL occupe `$6400-$7D78`.

## Validation (prince)
`tools/roomtest_run.py --prince 1 1` exécute `startkid`, puis `sure` et `drawall` pour le décor, puis `zerolsts`, `addchars`, `fast` et `drawall` pour le prince.
- `fast` produit une entrée mid : table 1, image 50, soit la **trame 102** (`stepfall`) décodée depuis FRAMEDEF. C'est la façon d'entrer du prince au niveau 1.
- L'écran est exact au pixel près par rapport au décor de référence superposé aux listes produites par le 6502.
- Le prince est visible à l'œil sur la capture.
- MISC n'est pas chargé, car il chevauche le noyau ; sa table de sauts est remplacée par des `rts` (US-024).

## Validation (décor)
`tools/roomtest_run.py` et `tests/test_roomtest.py`, dans l'émulateur :
- `sure` d'origine suivi de `drawall` **par la table de sauts d'origine**, redirigée vers la HAL ;
- une entrée retournée synthétique est ajoutée à la liste mid ;
- listes identiques à la référence Python, écran exact au pixel près, et écart avec l'écran Apple limité aux liserés de l'ADR-003 (19 et 4 pixels).

## Jauge de vie (US-043)
- Couleur orange (11) et triangles pleins : sur l'Apple II, les pixels alternés de ces images donnent de l'orange plein ; la HAL dessine donc deux fois la liste `msg`, à un pixel d'écart. En blanc rayé, la jauge était illisible sur le sol.
- `DRAWKIDMETER` d'origine (GAMEBG) remplit la liste `msg` : images de BGTAB2 en `$88`-`$8C`, ligne 191.
- Elle n'est appelée par `FAST` que si les blocs 20 à 22 sont marqués : `MarkKidMeter` (`misc.asm`), appelé par `checkmeters` quand la force change, et par le banc de test après chaque décor neuf, comme `drawbg`.
- Dernier point de vie : l'original ne dessine le triangle que sur une de ses deux pages, d'où le clignotement. La HAL n'a qu'un écran : le banc de test alterne `PAGE` et marque la jauge à chaque trame.
- Jauge de l'adversaire : pas encore (aucun garde).

## Index des images (US-044)
- L'index d'une table s'arrête à sa dernière image présente (`slot_count`, une entrée par emplacement) au lieu de 128 entrées.
- Quatre octets par image (US-054) : adresse sur 16 bits, hauteur, largeur Apple en octets ; le bit 7 de la largeur désigne la RAM (sinon mémoire graphique), une largeur nulle une image absente. La HAL en déduit la largeur en pixels, le stride et la largeur de blit.
- La page étant notée par image, une table peut être répartie entre la mémoire graphique et la RAM.

## Images de combat (US-044)
CHTAB4.GD (garde, emplacement 7) et les 19 images de CHTAB5 des postures 150 à 179 (emplacement 8) sont réparties par `place_images` (`tools/roomtest_build.py`), les plus grandes d'abord :
1. fin du fichier `KIDGFX.BIN`, en mémoire graphique (32759 octets sur 32768 utilisés) ;
2. après CHTAB3 en RAM, jusqu'aux listes d'images `$AC00` ;
3. le reste sous CHTAB3 (`ramlow.bin`, 4406 octets), au-dessus de la HAL.

La mémoire d'images est pleine : toute nouvelle table demandera de libérer de la place ou de charger à la demande.

## Code propre à un niveau (US-056)

À la suite des routines de combat, une fenêtre reçoit le code propre au niveau, rangé avec lui dans `POP.BNK` et relu à chaque début de niveau et après une mort. Elle commence par deux sauts fixes, visés par la table de `misc.asm` : `+0` `BONESRISE`, `+3` `REFLECTION`. Une routine absente est remplacée par `rts`, car `REFLECTION` est appelée à chaque trame à tous les niveaux. Fenêtre : la taille du plus grand code (148 octets) ; les images commencent après.

Pour ajouter le code d'un niveau : une tranche de `MISC` dans `OVERLAYS` (`tools/roomtest_build.py`), et au besoin un saut de plus dans `OVL_ENTRIES`. Le code des modules d'origine (`MIRAPPEAR`, `SMASHMIRROR`) reste à sa place.

## Index des images (US-060 bis)

4 octets par image (adresse, hauteur, largeur). Une table s'arrête à sa dernière image présente. Les deux tables « inversées » du décor (mode AND, 6 images) ne gardent que leurs images réelles, précédées de la liste de leurs numéros (`inv1_keys`, `inv3_keys`) : `lookup` y cherche le numéro.

## Niveau 5 (US-062)

Palais, images du garde (jeu 2, comme le niveau 4) et aucun code propre (deux `rts`). Le voleur de potion est entièrement celui d'origine : `ADDGUARD` (`TOPCTRL`) place l'ombre en salle 24 tant que la fiole est là, `ShadLevel5` (`AUTO`) joue sa séquence enregistrée quand la porte s'ouvre.

## Code des essais à part (US-067)

- Le code réservé aux essais (journal, relecture de l'écran, enregistrements, redessin de contrôle) occupait le programme principal, et les variantes d'essai n'y tenaient plus. Il est chargé en `$7F00-$80FF`, entre la fin de la couche matérielle et les images de tous les jeux (436 octets au plus, sur 512). Le jeu jouable n'y charge rien.
- Le chargement des images passe du bloc haut au programme principal.
- Marges du jeu : programme principal 377 octets, bloc haut 165. Marges des essais : au moins 276 et 161.
- Un essai vérifie que la zone reste libre pour les trois jeux.

## Banques sur la clé : `POP.BNK` (US-069)

Un seul fichier remplace `LEVELn.BIN`, `OVLn.BIN` et `CHSn.BIN`.

| Contenu | Détail |
|---|---|
| Table | 18 décalages sur 4 octets (`BNK_GROUPS`), lus un à un à la demande |
| Groupes 1 à 14 | un niveau : données (2 304 octets en `$B700`) et code propre au niveau |
| Groupes 15 à 17 (`BNK_SETS` + n) | un jeu d'images : les sept parties du tableau plus haut |

- Un groupe est une suite d'enregistrements « adresse, longueur, données », close par une adresse nulle. Les 4 octets de tête d'un enregistrement sont les paramètres de sa lecture par `3,8` (`$FFFF` : mémoire graphique ; longueur 0 : rien à lire).
- `bank_load` ouvre le fichier au premier appel (canal 2) et le laisse ouvert. Il lit le décalage du groupe (`3,6`, `3,8`), puis les enregistrements à la suite.
- `load_level` charge le niveau à chaque début de niveau et après une mort, puis le jeu d'images s'il change.
- Une lecture courte, un groupe absent (niveau non construit) ou un fichier absent compte une erreur.
- La table est dans le fichier : ajouter un niveau ne coûte pas de place en mémoire.
- Temps sur la carte : non mesuré pour ce format. Les mesures d'US-066 (ouverture environ 70 ms, lecture de 1 Ko 12,3 ms, fichier ouvert) laissent prévoir un gain, à vérifier.

Ajouter un niveau : le mettre dans `PLAYABLE_LEVELS` et `LEVEL_SET` (`tools/roomtest_build.py`).

## Niveau 6 (US-070)

- Palais et gros garde : jeu d'images 3 (`IMG.CHTAB4.FAT`), groupe 18 de `POP.BNK`. Marges : 2 octets en mémoire graphique, 2 370 sous la HAL.
- L'ombre de la salle 1 est celle d'origine : `ADDGUARD` la place, `ShadLevel6` (`AUTO`) la fait avancer sur la dalle quand le prince est en posture 43 (saut avec élan) à une abscisse inférieure à `$80`.
- Tomber de la salle 1 mène au niveau suivant. Ce test fait partie de `NextFrame` (`TOPCTRL.S`), que la boucle du portage remplace : il est reporté dans `roomtest.asm`, après `cutguard`. Le test du niveau 12, au même endroit, reste à reporter.
- Non traités : la musique de danger de la salle 1.
- Non vérifié par un essai : le franchissement complet du vrai gouffre (l'essai de l'ombre le comble).

## Niveau 7 (US-072)

- Donjon et garde : jeu d'images 0. `bgset` 2 et `chset` 2 de l'original ne demandent pas d'images nouvelles (le code ne distingue que la valeur 1, palais).
- Le prince arrive en tombant de la salle 17 (`STARTKID` d'origine) ; bouton maintenu, il s'agrippe au rebord de la salle 1.
- `yellowflag` est mis à `$80` au début du niveau : sans cela, `STARTKID` arme `timebomb`, la seconde protection contre la copie, qui abîme le décodage des images.
- `level_start` arme `CUTTIMER` à 2, comme `drawbg` : sans cela, le prince, encore au-dessus de l'écran, passait aussitôt dans la salle du dessous.

## Ce que la boucle reprend de `MainLoop` et `DoKid`

La boucle du portage remplace ces routines ; tout appel qu'elle oublie disparaît sans erreur. Depuis la 0.51.3 (US-085), `tests/test_boucle.py` compare ses appels à ceux de `MainLoop`, `NextFrame`, `DoKid` et `DoShad` dans `TOPCTRL.S`, dans l'ordre ; les absences voulues y sont déclarées avec leur raison. Ajoutés à cette occasion : `rnd` (le hasard avance à chaque trame) et `addsfx` (choc des lames d'un coup paré). Ajoutés avec US-072 : `misctimers` (avant `NextFrame`) et `wtlessflash` (dans `DoKid`, sans quoi l'apesanteur d'une fiole ne finissait jamais). Non repris : l'inversion de l'écran d'une potion, les sons, les musiques, les messages.

## Index et changement de décor (US-073)

- Seuls le répertoire et l'index sont rechargés avec un jeu d'images. Le code, lui, contenait l'adresse des listes `inv1_keys` et `inv3_keys`, différente au donjon et au palais : après un changement de décor en cours de partie (niveau 3 vers 4, 6 vers 7), des images du décor manquaient.
- Ces listes sont maintenant à place et taille fixes (8 numéros) devant les index. Un essai vérifie que le code est identique pour tous les jeux.

## Remises à zéro de `RESTART` (US-074)

`level_start` reproduit une partie de `RESTART` (`TOPCTRL.S`). Il lui manquait `initCDbuf` (tampons de détection des collisions), `PreRecPtr` et `PlayCount` (séquence enregistrée de l'ombre) et `cutorder`. Sans `initCDbuf`, au premier lancement, les tampons vierges pouvaient repousser le prince à la première trame : constaté sur un départ d'essai, sur la rangée du bas de la salle 15.

## Niveau 8 (US-075)

- Donjon et garde : jeu d'images 0.
- Une fois la sortie ouverte, rester en salle 16 pendant 150 trames fait venir la souris (`misctimers`). `MOUSERESCUE`, routine de `MISC`, est le code propre du niveau 8 (rang 6 de la table de sauts, fenêtre à la suite des routines de combat). `MouseProg` (`AUTO`) la pilote et ses images sont dans `CHTAB2`.
- La référence des essais lit maintenant `LINKMAP` en mémoire : une dalle enfoncée se dessine à plat.
- Limite connue : après la montée de la grille de la salle 16, 5 pixels restent au bord (colonne 112) en rendu incrémental ; le redessin complet est exact. Cause non établie, et non vérifié sur d'autres grilles.

## Niveau 9 (US-076)
- Donjon et garde : jeu d'images 0. Aucun code propre au niveau trouvé.
- Types de fioles dans le fichier de niveau (`BLUESPEC`, avant décalage au chargement) : 1 soin, 2 vie en plus, 3 apesanteur, 4 écran retourné, 5 poison.
- Salles 7 et 10 : type 4, écran retourné (US-077).

## Écran retourné (US-077)
- La HAL lit la variable d'origine `invert` : `calc_vaddr` met la ligne en miroir dans la fenêtre de 192 lignes (`239 - y`) et donne à la cible un pas de -320. Le pas du blitter est signé (`int16_t`). `inverty` (tables Apple) reste sans effet.
- La boucle du portage exécute le redessin forcé de l'original (`develpatch`, `redrawflg`), demandé par `POTIONEFFECT`.
- Écran remis à l'endroit à la mort du prince (`DoKid`) et au chargement d'un niveau (`MASTER`). Ces deux retours ne sont pas couverts par un essai.
- Non essayé sur la carte.

## Niveaux 10 et 11 (US-078)
- Palais et garde : jeu d'images 2, celui des niveaux 4 et 5. Aucun test de `level` sur 10 ou 11 dans le code d'origine.
- Salle de départ du niveau 10 : la référence Python (`decor_screen`) omet 13 pixels du décor (colonne 224) que le code d'origine dessine ; l'écran incrémental est identique au redessin complet. L'essai compare donc ces deux écrans. Cause de l'omission non établie. Ce n'est pas la limite du niveau 8, où l'écran incrémental diffère bien du redessin complet.

## Niveau 12 (US-079)
- Donjon et ombre : nouveau jeu d'images 4 (`IMG.CHTAB4.SHAD`), valeur 4 de la table `chset`.
- Code d'origine repris tel quel : combat et fusion (`FinalShad`), dégâts partagés (`chgmeters`), vol de l'épée (`cutright`), minuteur de fusion (`misctimers`), pont invisible (`CTRL`).
- Ajouté à la boucle du portage (`NextFrame` d'origine) : sortir par la salle 23 mène au niveau suivant.
- Essais : l'ombre tombe, réunion, dégâts partagés, vol de l'épée, sortie. Le pont invisible (salles 2 et 13) et le trajet complet à pied ne sont pas couverts.

## Correctif : blit refusé au bord gauche (US-080)
- Cause : le halo du masque (`op_mask`) recule `px` d'un pixel ; à `px = 0` il devient −1 et `calc_vaddr` l'ajoutait comme un nombre non signé, ce qui poussait l'adresse cible dans la page suivante (au-delà de l'écran) : le firmware refusait le blit et l'image manquait.
- Correction : `calc_vaddr` retire le report en trop quand `px` est négatif. Le test du vol de l'épée (niveau 12) n'admet plus aucun blit refusé.

## Niveau 13 (US-081)
- Donjon et vizir : jeu d'images 5 (`IMG.CHTAB4.VIZ`), valeur 5 de la table `chset`.
- Code d'origine repris tel quel : vizir (`GuardProg`), dalles qui s'écroulent au-dessus des salles 16 et 23 (`crumble`), sortie ouverte et éclair à la mort du vizir (`deadenemy`).
- Écart avec l'original : sans sons, le vizir se met en garde sans attendre la fin de sa musique ; le joueur a donc moins de temps.
- Essais : duel, mort du vizir (points de vie de l'adversaire fixés par l'option `foe` du banc) et ouverture de la porte, écroulement. Le trajet à pied du départ au vizir puis à la sortie n'est pas couvert.

## Fenêtre de l'émulateur
- `roomtest_run.run` lance l'émulateur sans fenêtre, y compris hors de pytest ; `NEO_SHOW=1` la montre.

## Niveau 14 et victoire (US-082)
- Palais avec le jeu de personnages du vizir : jeu d'images 6.
- Victoire : « PrepCut » d'origine appelle `YouWin` en entrant dans la salle 5 (scène de la princesse, scène 7, épilogue). La boucle intercepte ce cas avant `PrepCut` (`win_room`) et lance les scènes (US-034) ; sans `SCENE.NEO` (niveau lancé seul, essais), elle affiche un message, fige le jeu (`check_win`), puis un appui après relâchement recommence au niveau 1.
- Essais : escalier du niveau 13 au 14, victoire, nouvelle partie. Le trajet à pied à travers le niveau 14 n'est pas couvert.

## Limite de temps (US-083)
- Code d'origine repris tel quel : `KEEPTIME` (compteur de trames, une « minute » = 725 trames, soit environ 60 s à 12 images/s), `SHOWTIME`, `GETMINLEFT`. La boucle du portage les appelle à la fin de chaque trame (`timekeep`, fin de `NextFrame`, TOPCTRL.S:575) : le temps s'arrête aux niveaux 13 (mort du vizir) et 14.
- Affichage : « NN minutes left » (secondes pendant la dernière minute), en texte au bas de la zone de jeu (`time_prompt`) ; les images de message d'origine ne sont pas portées.
- Temps écoulé (aux niveaux 1 à 12) : « Time is up! », la partie se fige comme à la victoire ; un appui recommence au niveau 1, horloge remise à zéro (`initgame`). Avec `SCENE.NEO`, la scène de `YouLose` remplace ce message, puis le titre revient (US-034).
- Bancs d'essai : sans message de temps, sauf si l'essai demande l'option `clock` (trames déjà écoulées).
- Non couvert : le raccourci clavier d'affichage du temps, `SHORTENTIME`, la fin de niveau avec la durée affichée.

## Sons (US-013, US-022)
- Original : `SOUND.S` (entrée `$EA00` → `PLAYBACK`) joue les numéros de la table `soundtable` en basculant le haut-parleur de l'Apple II (`tone(hauteur, durée)`). 20 effets, de `DoPlateDown` à `DoJawsClash`.
- Portage : `hal_playback` (HAL) lit la table et met chaque ton en file sur le canal 0 (API 8,7 : fréquence, durée en centièmes de seconde, type, volume). `$EA00` contient un `jmp hal_playback` ; la boucle appelle `playback` puis `zerosound` à la fin de chaque trame (`MainLoop` d'origine).
- Conversion (`tools/hal_build.py`, `SOUNDS`, `sound_lines`) : une bascule de `tone` dure `13 + milieu × (9 × interne + 10)` cycles à 1,023 MHz ; la fréquence est 1,023 MHz / (2 × cycles). Un ton de moins de 10 ms (la plupart des bruits de pas, de plaques et de portes) devient un déclic en bruit blanc, d'un pas du firmware (20 ms). Les tables sont dans `halsound.inc`, avant les index (taille variable), pour que le code de la HAL reste identique d'un jeu d'images à l'autre.
- Essais : conversion (fréquences, table), pas joués sans erreur du firmware, silence à l'arrêt. **Non vérifié à l'oreille** (ni dans l'émulateur, ni sur la carte). Pas de musique ni de `CUESONG` ; le vizir n'attend donc toujours pas sa musique.

## Couleurs (US-009, première étape)
- Les images restent à 1 bit par pixel ; la couleur est choisie à chaque blit, selon la liste de l'entrée : `bg` (0) et `fore` (2) prennent la teinte du décor (`DUNGEON` = 12, bleu clair, ou `PALACE` = 13, orange, selon `BGset1`), `mid` (1) et `msg` (3) restent blancs (15) ; jauges orange (11). `hal_palette` définit les indices 12 et 13 au démarrage (API 5,32).
- Le fond sauvegardé sous les personnages, et les rectangles « wipe », prennent la teinte du décor.
- Écart avec l'original (vidéo de référence) : les motifs tramés (bleu/blanc au donjon, orange/blanc au palais) deviennent des aplats ; flammes, gardes (tuniques) et fioles restent sans leur couleur propre. Aller plus loin demande un plan de 1 bit par couleur (ADR-002), donc de la mémoire graphique.
- Les essais comparent l'écran en noir et blanc : ils ne vérifient pas les couleurs, seulement l'absence d'erreur. Réglage : `pal_red`, `pal_green`, `pal_blue` dans `src/hal/hal.asm`.

## Couleurs des personnages et appels de l'API (v0.51.0)
- `api` : **A = fonction, X = groupe** (la notation « 5,32 » de la documentation Trinity est groupe,fonction : `lda #32` puis `ldx #5`). Une inversion ne produit aucune erreur : la palette et le son ont été appelés à l'envers de la 0.49.0 à la 0.50.x.
- Flammes (liste bg, images `$52`-`$56` et `$61`-`$64` de la table 1, `SETUPFLAME`) : orange (11). La salle de la princesse (table de personnages 6) n'est pas traitée.
- Personnages (liste mid) : `blit_mid` copie l'image visible dans `mbuf`, sépare les pixels sans voisin horizontal dans `isobuf` (362 octets), blit le plan blanc puis le plan orange. L'union des deux plans est l'image d'origine : les comparaisons d'écran des essais (noir et blanc) restent valables. Les pixels isolés ne sont pas répartis entre orange et bleu selon la parité de la colonne : tout en orange.
- v0.51.2 : `blit_mid` dessine d'abord l'image entière en blanc (comme avant les couleurs), puis calcule le plan des pixels isolés et le superpose en orange. Le calcul (environ 130 cycles par octet, jusqu'à 287 octets par image) retardait le dessin après l'effacement du fond : sur l'unique page d'écran, le sprite clignotait. Les gardes, plus gros que le prince, étaient les plus touchés. Piste si le défaut persiste : moins de blits par image (les trois passes du masque), ou composer dans une zone hors écran.

## Statistiques de dessin (étude Oric)
`blit_common` incrémente `hal_blits` (16 bits) et `hal_entries` (éléments dessinés, un par `draw_entry`) et `hal_lines[largeur en octets]` (16 entrées de 16 bits : lignes dessinées par largeur d'image). Environ 25 cycles par dessin ; aucun effet sur l'affichage. Lues par `tools/stats_dessin.py` dans `hal.sym` et `memory.dump`.

## Pause et sortie (US-088, v0.52.0)
- `hal_pause`, appelé par la boucle à la fin de chaque trame, vide la file du clavier (API 2,1). Entrée fige le jeu, y compris le temps ; Entrée le reprend ; Q pendant la pause quitte. Échap n'est pas utilisé : l'émulateur se ferme avec cette touche.
- Le message est écrit sous la zone de jeu (ligne 224) et effacé par des espaces : le décor n'est pas touché.
- Quitter : dans l'émulateur, fin du programme (`$FFFF`) ; sur la carte, `POP.BNK` est fermé et `rts` rend la main à NeoDOS, qui se recharge depuis la clé, comme après les programmes d'essai. **Non essayé sur la carte.**
- `tests/test_pause.py` envoie de vraies frappes dans un écran virtuel (`xvfb-run`, `xdotool`) ; ignoré s'ils sont absents.

## Écran titre et réglages (US-094 à US-100, v0.53.0)

`POP.NEO` (`src/titre/titre.asm`, en `$0800`) affiche le titre et le menu, puis charge `SCENE.NEO` (US-034), qui mène à `JEU.NEO`. `tools/titre_build.py` construit les trois.

- **Passage au jeu** : un bout de code copié en `$0300`, zone que le jeu ne charge pas, appelle 3,2, laisse les réglages en `$0380` (`XFER`) et saute en `$FF08` ; `SCENE.NEO` les écrit dans `hal_cfg`. La pile est rendue comme NeoDOS l'a donnée.
- **`hal_cfg`** (6 octets) : volume de 0 à 100, puis codes HID de gauche, droite, haut, bas, action. Première touche nulle : la HAL lit la manette du firmware (7,1), avec toutes ses touches d'usine.
- **`hal_input`** : même résultat que 7,1. Avec des touches réglées, il lit chacune par 1,2 et y ajoute les manettes USB (7,2 et 7,3).
- **`hal_title`** : après Q pendant la pause, recharge `POP.NEO` par le même moyen. Si le fichier manque (jeu lancé seul), le programme se termine comme avant.
- **`POP.CFG`** (16 octets) : `POP1`, volume de 0 à 10, 5 codes de touches, 5 caractères à afficher, somme de contrôle (`$5A` + les 15 premiers octets). Absent ou invalide : réglages d'usine. Écrit sur la clé, jamais en flash.
- **`TITRE.BIN`** : 16 couleurs (48 octets), puis 320×240 octets lus directement vers l'écran par 3,27, puis 28 864 octets pour le coureur, en mémoire graphique. L'image vient de `assets/titre.png`.
- **Coureur** : cycle de course d'origine (images 7 à 14 de `IMG.CHTAB1`, pas de `runcyc` dans `SEQTABLE.S`), une image toutes les 5 trames. Décor et prince sont composés dans une case de 56×44 en mémoire graphique, puis copiés à l'écran (12,4) : pas de clignotement. Occupation : 31 328 octets sur 32 768.
- **Musique** : air original de 16 mesures en mode hijaz sur ré, rythme maqsum. Quatre canaux : mélodie, basse, percussion (bruit), écho de la mélodie. À chaque trame, chaque canal reçoit un ton (8,7) si sa file en contient moins de 4 (8,6). Notes et volumes dans `tools/titre_build.py`.
- **Durée d'un ton** (v0.54.1) : le firmware ne joue pas la durée demandée à 8,7, mais `cs // 2 + 1` pas de 20 ms (`sndmanager.cpp` de Trinity), soit 10 à 20 ms de trop par ton. Des canaux au nombre de tons différent se décalaient (mélodie en retard de 2,7 s sur la basse à chaque tour). `airs.asked` et `airs.in_ticks` donnent la durée à demander ; titre, scènes et bruitages s'en servent. Son de l'émulateur enregistré (`SDL_AUDIODRIVER=disk`) et comparé à la partition : mélodie et basse restent à moins de 0,05 s l'une de l'autre pendant 64 s.
- **Vitesse dans l'émulateur** : jusqu'à Trinity 0.16.120, `neo` jouait les tons 1,2 fois trop vite (gestionnaire de son à 60 Hz, contre 50 sur la carte), sans changer de hauteur. Corrigé dans Trinity 0.16.121 (T-171) : musique du titre enregistrée au tempo de la partition.

## Textes de l'histoire et scènes de la princesse (US-034, v0.54.0)

`SCENE.NEO` (`src/scene/scene.asm`, en `$0800`) s'intercale entre le titre et le jeu, puis entre deux niveaux : la mémoire du jeu est pleine.

- **Étapes** (`STEPS`, `tools/scenes_build.py`) : premier texte, ouverture (scène 0), second texte, jeu ; avant les niveaux 2, 4, 6, 8, 9 et 12, scènes 1, 2, 3, 8, 4 et 5 ; victoire : scène 7, texte final, titre ; temps écoulé : scène 6, titre. Une touche passe à la suite, sauf si elle était déjà enfoncée ; au début, elle mène au jeu.
- **Relevé** (`tools/scenes.py`) : `PLAYCUT` d'origine est exécuté par un 65C02 simulé (`py65`) et ses listes de dessin sont lues à chaque `drawall`, puis composées sur le décor. Le décor n'est pas publié : il est refait à partir de deux dessins préparatoires (`PAC.ROOM2`, `PAC.HG`). Flammes, étoiles et sable, tirés au hasard dans l'original, ont ici un tirage fixe.
- **Couleurs** : celles du mode hires de l'Apple II (pixels voisins blancs, pixel isolé selon sa colonne et la palette de son octet).
- **Fichiers** : palette, puis une suite d'images (durée en trames, éclair, tons, rectangles qui changent, à 4 bits par pixel), lus au fil de l'eau par 3,8 et dessinés par 12,4. Environ 1,9 Mo en tout ; 310 Ko pour l'ouverture.
- **Passage d'état** : `hal_scene` pose en `$0380` (`XFER`) l'étape, le chiffre du sablier (`getglass` d'origine), les réglages et l'état du jeu (niveau, force, temps écoulé, annonces). `SCENE.NEO` recharge `JEU.NEO`, écrit réglages et état en `hal_cfg` et `hal_state` ; `hal_resume` reprend l'état au démarrage. Si `SCENE.NEO` manque (`make run LEVEL=n`), le niveau suivant commence directement.
- **Musique** (`tools/airs.py`) : airs de ce projet, ceux d'origine ne sont pas publiés. Chant et basse, canaux 0 et 1 ; tonnerre de l'ouverture, canal 2, avec cinq éclairs. Les silences sont mis en file aussi : chaque note tombe à son instant.
- **Textes** : redessinés d'après des captures du jeu sur Apple II (`tools/textes_image.py`), avec une autre police.
- Essais : `tests/test_scenes.py` (relevé, fichiers relus image par image, instant des notes, passage d'état, puis vraies frappes : escalier du niveau 1, victoire). Non vérifié : musique à l'oreille, durée des lectures sur la carte, temps écoulé depuis une vraie partie.
