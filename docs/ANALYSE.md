# Analyse technique du source Apple II

Source analysé : `upstream/Prince-of-Persia-Apple-II`, commit `2524355`. Les références `fichier:ligne` renvoient à `01 POP Source/Source/`, sauf mention contraire.

Légende : ✔ = vérifié par script ou test ; ❓ = incertain, à confirmer.

## 1. Vue d'ensemble

- Environ 31 000 lignes d'assembleur **Merlin** 6502, réparties en 28 fichiers `.S`.
- Machine cible : Apple IIe/IIc/IIGS **128 Ko**, avec RAM auxiliaire et language card (LC) dans les deux banques.
- Pas de fichier maître : **chaque module est assemblé séparément** puis écrit à une piste précise du disque (directive `usr $a9,piste,offset`).
- Inclusions `put` communes : `EQ`, `GAMEEQ`, `SEQDATA`, `MOVEDATA`, `SOUNDNAMES`. FRAMEADV inclut aussi `BGDATA`, et HIRES inclut `HRPARAMS`.
- Les modules communiquent par des **tables de sauts** (`jmp` de 3 octets en tête de chaque module) déclarées sous forme de `dum` dans `EQ.S` et `GAMEEQ.S`. Seule la position d'une entrée compte, pas son nom.

### Rôle des modules

| Module | Emplacement | Rôle |
|---|---|---|
| BOOT | $0800 | Boot 5,25" : charge RW18 et saute vers MASTER |
| MASTER | LC main $F880 | Chargements disque, mode attract, titres, sauvegarde |
| HIRES | LC main $EE00 | Moteur de sprites hires (lay, fastlay, peel, cls…) |
| HRTABLES | LC main $E000 | Tables de lignes YLO/YHI, décalages, miroir, masques |
| UNPACK | LC main $EA00 | Décompression des écrans (RLE), fondus |
| GRAFIX | aux $0400 | Façade et table de sauts vers HIRES/MASTER, listes d'images, `drawall`, VBL, musique |
| TABLES | aux $0E00 | Tables de géométrie (blocs, pixels, multiplications) |
| FRAMEADV | aux $1290 | Construction des listes d'images du décor (`sure`/`fast`) |
| TOPCTRL | aux $2000 | Contrôle principal : `START`, `RESTART`, `MainLoop` |
| FRAMEDEF | aux $2800 | Définition des frames d'animation |
| SEQTABLE | aux $3000 | Séquences d'animation (bytecode) |
| CTRL | aux $3A00 | Contrôle du joueur et de l'adversaire |
| COLL | aux $4500 | Collisions, et l'interpréteur de séquences `ANIMCHAR` |
| GAMEBG | aux $4C00 | Jauges, personnages, objets, messages |
| AUTO | aux $5400 | IA des gardes, cinématiques enregistrées |
| CTRLSUBS | LC aux $D000 | Sous-routines personnages et blocs |
| SPECIALK | LC aux $D900 | Clavier, joystick, touches spéciales, chronomètre |
| SUBS | LC aux $E000 | PageFlip, torches, gravité, cinématiques |
| SOUND | LC aux $EA00 | Effets sonores (haut-parleur 1 bit) |
| MOVER | LC aux $EE00 | Objets animés (portes, pics, dalles) |
| MISC | LC aux $F900 | Potions, miroir, copie du code en LC aux, chargement de niveau |

## 2. Carte mémoire (Apple II, en jeu)

Le code du jeu tourne en RAM **aux** avec la page zéro aux (ALTZP). Les routines de la LC main (HIRES, MASTER) sont appelées via GRAFIX, qui recopie la page zéro $00-$17 et bascule RAMRD/RAMWRT.

| Adresse | Main | Aux |
|---|---|---|
| $0000-$03FF | Page zéro, pile, variables | Page zéro, pile, variables du jeu |
| $0400-$1FFF | Texte/lores ; chtable3 à $0800 | GRAFIX, TABLES, FRAMEADV |
| $2000-$3FFF | Page hires 1 | TOPCTRL, FRAMEDEF, SEQTABLE, CTRL |
| $4000-$5FFF | Page hires 2 | COLL, GAMEBG, AUTO, tampons $5E00 |
| $6000-$83FF | chtable1 | bgtable1 |
| $8400-$A7FF | chtable2 | bgtable2, chtable4 ($9600) |
| $A800-$BFFF | chtable5 | Listes d'images $AC00, objets $B600, sauvegarde $B6F0, **niveau $B700** |
| LC $D000 banque 1 | RW18 | Musique et copie du niveau |
| LC $D000 banque 2 | Tampons peel | CTRLSUBS, SPECIALK |
| LC $E000-$FFFF | HRTABLES, UNPACK, HIRES, MASTER | SUBS, SOUND, MOVER, MISC |

### Estimation des besoins mémoire

| Poste | Taille |
|---|---|
| Code (hors RW18, protection, IIGS, éditeur) | ≈ 44 Ko |
| Images du jeu (tables chargées pour un niveau) | ≈ 50 Ko |
| Deux pages hires | 16 Ko |
| Tampons peel, listes, niveau, divers | ≈ 11 Ko |
| **Total** | **≈ 125 Ko** |

**Conclusion** : le Neo6502 n'a que 64 Ko adressables par le 6502. Le portage n'est possible que si **les images et l'affichage sont confiés au RP2040**. Les pages hires, les tampons peel et les tables hires disparaissent alors. Il reste environ 44 Ko de code et quelques Ko de données. La place occupée par le noyau et l'API Neo6502 en haut de la mémoire reste à vérifier ❓.

## 3. Flux d'exécution

1. BOOT charge RW18 et la piste 1, puis MASTER exécute `FIRSTBOOT` : chargement permanent, puis `initsystem`, puis `AttractLoop`.
2. `AttractLoop` enchaîne crédits, titre, prologue, princesse et démo. Une touche appelle `DOSTARTGAME`, qui lance `TOPCTRL.START`.
3. `RESTART` : `LoadLevelX`, initialisations, puis **`MainLoop`** (`TOPCTRL.S:366`). Chaque frame exécute dans l'ordre :
   1. `rnd`, `strobe` (entrées), `misctimers` ;
   2. `NextFrame` : objets animés, `DoKid`, `DoShad`, combats, sons, chronomètre ;
      - `DoKid` : contrôle, `animchar`, gravité, collisions, sol, pièges ;
   3. `FrameAdv` : construction des listes d'images, puis `drawall` et `PageFlip`, ou redessin complet si l'on change d'écran ;
   4. `playback` : effets sonores ;
   5. passage au niveau suivant si besoin, avec cinématiques.
4. **Timing** : la boucle de jeu n'a aucune temporisation (`SPEED=1`, `TOPCTRL.S:247`). La cadence, environ **11-12 images/s**, vient uniquement du coût CPU à 1 MHz.
   - Le chronomètre compte en frames, mais sa constante est **incohérente** ✔ : `min = 725` dans `SPECIALK.S:68` contre `min = 1090` dans `SUBS.S:85`. Laquelle compte réellement ❓.
   - Sur Neo6502 il faudra **imposer une cadence fixe**.

## 4. Dépendances matérielles

| Domaine | Apple II | Difficulté | Stratégie Neo6502 |
|---|---|---|---|
| Graphismes | Hires 280×192, 7 px/octet, couleurs d'artefact NTSC ; double page $C054/$C055 ; blit auto-modifiant avec AND/OR/XOR/masque/miroir, clipping | **Élevée** | Réimplémenter l'API `lay`/`fastlay`/`peel`/`cls`/`fastmask`/`fastblack` sur l'API graphique du Neo6502, avec images converties hors ligne |
| Mémoire | RAM aux/main, ALTZP, deux banques LC | **Élevée** | Nouvelle carte mémoire à plat, suppression des bascules $C002-$C009/$C08x |
| Entrées | `$C000`/`$C010` clavier (une seule touche à la fois) ; paddles `$C064/5` chronométrés ; boutons `$C061/2` | Faible | Remplacer `KEYS`/`KREAD`/`JREAD`/`BREAD` (SPECIALK, GRAFIX) par l'API clavier/manette |
| Son | Haut-parleur 1 bit `$C030`, `tone(pitch, durée)` bloquant ; musique « Music System II » (MSYS.S) | Faible à moyenne | API son du Neo6502 ; **données musicales absentes du dépôt** ✔ |
| Disque | RW18, 18 secteurs/piste, appels avec paramètres en ligne ; sauvegarde de 16 octets piste 23 | Moyenne | Lecture de fichiers via l'API ; RW18 et protection supprimés |
| Protection | HLS : `purpleflag`/`yellowflag` testés dans GRAFIX, SUBS, TOPCTRL | Faible | Neutraliser (valeurs attendues forcées) |
| IIGS/IIc | Code 65816 (fondus, vitesse), IRQ VBL IIc | Faible | Supprimer |
| Processeur | Code auto-modifiant omniprésent (≈ 143 cas dans HIRES) ; aucun opcode illégal, aucun `JMP ($xxFF)` | Faible | Compatible 65C02 tant que le code reste en RAM |

Softswitches utilisés : `$C000-$C009`, `$C00C-$C00E`, `$C010`, `$C013/4`, `$C019` (VBL), `$C022`, `$C029`, `$C030`, `$C034-$C036`, `$C050-$C05F`, `$C061-$C065`, `$C070`, `$C078/9`, `$C080-$C08F`.

## 5. Formats de données

### Niveaux : `Levels/LEVEL0..14` (2304 octets ✔, chargés en $B700)

| Offset | Taille | Nom | Contenu |
|---|---|---|---|
| $000 | 720 | BLUETYPE | 24 salles × 30 blocs. Bits 0-4 = type de pièce (0-29), bit 5 = `reqmask`, bits 6-7 = `secmask` |
| $2D0 | 720 | BLUESPEC | Paramètre du bloc (lien de plaque, état, type de potion…) |
| $5A0 | 256 | LINKLOC | Cibles des plaques de pression : bloc, 2 bits bas de la salle, bit de fin |
| $6A0 | 256 | LINKMAP | Minuterie et 3 bits hauts de la salle |
| $7A0 | 96 | MAP | 24 × (gauche, droite, haut, bas) ; 0 = aucune salle |
| $800 | 256 | INFO | Données de l'éditeur, départ du kid ($840-$842), épée ($844-$845), gardes ($847…) |

Vérifié ✔ sur LEVEL1 : le kid part salle 1, bloc 0, face à gauche ($FF) ; `MAP[1]` = (5, 0, 0, 2). Gardes : index = salle − 1 ; un bloc ≥ 30 signifie « pas de garde » (`AUTO.S:1271`).

Anomalie ✔ : certaines cartes contiennent des liens non réciproques (A a B à droite, mais B n'a pas A à gauche). Il y en a de 0 à 10 selon le niveau, et 3 au niveau 1. Cause inconnue ❓ : salles inutilisées ou passages volontairement à sens unique.

Outils : `tools/level2json.py` (niveaux vers JSON) et `tools/imgtab2png.py` (tables d'images vers planches PNG).

### Tables d'images : `Images/IMG.*`

- Octet 0 = nombre d'images n, puis n pointeurs 16 bits **en base $6000** ✔, quelle que soit l'adresse de chargement.
- Chaque image : largeur (octets), hauteur (lignes), puis les données. Les lignes sont stockées **de bas en haut**. 7 px/octet, bit 0 = pixel de gauche, bit 7 = palette.
- Les personnages sont dessinés tournés vers la gauche ; le miroir est appliqué au rendu.

| Fichier | Images ✔ | Contenu |
|---|---|---|
| BGTAB1.DUN / .PAL | 127 / 127 | Décor donjon / palais (1) |
| BGTAB2.DUN / .PAL | 51 / 50 | Décor donjon / palais (2) |
| CHTAB1, CHTAB2 | 65, 70 | Le prince |
| CHTAB3 | 78 | Le prince (suite) et les épées |
| CHTAB4.GD/SKEL/FAT/SHAD/VIZ | 32 chacune | Adversaire du niveau |
| CHTAB5 | 45 | Le prince en combat |
| CHTAB6.A / .B | 103 / 73 | Cinématiques (princesse, vizir) |
| CHTAB7 | 8 | Sorts du vizir |

### Animations

- **FRAMEDEF** : 5 octets par frame (`Fimage`, `Fsword`, `Fdx`, `Fdy`, `Fcheck`). Table d'images = `(Fimage.bit7 << 2) | (Fsword >> 6)`.
- **SEQTABLE** : 114 pointeurs puis du bytecode. Un octet positif est un numéro de frame. Les octets négatifs sont des opcodes (`goto`, `aboutface`, `up`/`down`, `chx`/`chy`, `act`, `setfall`, `ifwtless`, `die`, `jaru`/`jard`, `effect`, `tap`, `nextlevel`), interprétés par `ANIMCHAR` (`COLL.S:992`).
- Les `goto` contiennent des adresses absolues ($3000). Il faudra un assembleur ou un parseur pour relocaliser.

### Sons

- 20 effets, définis dans le code sous forme de paramètres `tone`.
- 16 musiques de jeu et 12 de titre. Leurs **données sont absentes** du dépôt ✔.

### `04 Support`

- Copie identique des niveaux.
- Éditeur de sprites DRAZ, avec les images, variantes, écrans source et écrans PAC. Le format PAC est un RLE avec échappement $FE, parcouru colonne par colonne.
- Éditeur de niveaux (EDSORC).
- Variantes 5,25" du source, pilote musical MSYS.S.
- `CHARCOMMENTS.S` et `COMMENTS.S`, qui documentent les variables des personnages.

## 6. Points d'attention relevés dans le source

- `FinalDisk = 0` dans `SPECIALK.S:3`, alors qu'il vaut 1 ailleurs : les touches de triche sont probablement assemblées ❓.
- `peelbuf2` vaut $D800 dans `EQ.S` mais $D600 dans `HIRES.S` ❓.
- `rdch4` charge $9600-$ADFF, ce qui chevauche les listes d'images en $AC00 ❓.
- MISC, une fois assemblé, s'étend jusqu'à `$FE2B` ✔ (traduction 64tass). Il chevauche donc `$FC00`, l'adresse prévue pour DEBUGS, un module présent seulement dans `04 Support`. Probablement sans effet sur la version finale ❓.
- `SPECIALK.S:248` contient un `fin` sans `do` correspondant ✔. Avec les options d'origine (`FinalDisk = 0`, `DebugKeys = 0`), les deux lectures possibles produisent le même code.
- Le RW18 5,25" natif n'est pas présent dans `02 POP Disk Routines` (seule la version 3,5" y est).
- Des fichiers images dépassent l'espace chargé (`CHTAB4.GD` = 8999 octets), probablement du remplissage ❓.

## 7. Stratégie de portage recommandée

1. **Outils de données d'abord** (Python, testés) : décodeur de niveaux, extracteur d'images vers PNG, puis vers le format Neo6502, et parseurs FRAMEDEF/SEQTABLE/BGDATA.
2. **Traduction syntaxique** Merlin vers ca65 ou 64tass (tous deux installés), module par module, avec comparaison binaire quand c'est possible.
3. **Couche HAL Neo6502** qui remplace HIRES, GRAFIX (partie matérielle), les entrées de SPECIALK, SOUND et les chargements de MASTER. La logique (CTRL, COLL, AUTO, MOVER, FRAMEADV, SEQTABLE) est conservée.
4. **Affichage** : écran 320×240, zone de jeu de 280 px centrée (marges de 20 px), hauteur 192 plus 48 lignes libres pour l'interface. Couleurs : palette corrigée à la main à partir du rendu d'artefact.
5. **Cadence fixe** d'environ 12 images/s, calée sur le timer du Neo6502.

Les contraintes de l'API Neo6502 et les choix qui en découlent sont dans `docs/adr/` : ADR-001 (64tass) et ADR-002 (rendu, proposé).
