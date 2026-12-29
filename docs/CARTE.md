# Utilisation de la carte Neo6502

La carte et la sonde SWD sont **partagées** entre plusieurs projets. bmarty décide qui les a (guide commun : `~/Neo6502TeleStrat/docs/SONDE_SWD.md`). Il faut annoncer quand on prend la carte et quand on la rend, avec le firmware qu'on y laisse. Ce projet ne flashe **jamais** la carte : il suppose le firmware **Trinity** déjà installé.

## 1. Préparer la clé USB
```bash
python3 tools/build_carte.py          # build/carte/
```
Copier **tout** le contenu de `build/carte/` à la racine de la clé :

| Fichier | Rôle |
|---|---|
| `BLITBNCH.NEO`, `CHTAB1.BIN` | prototype de rendu et mesures du blitter |
| `S0105.NEO`, `S0402.NEO` | rendu de salle (niveau 1 salle 5, niveau 4 salle 2) avec le code d'origine |
| `POP.NEO`, `TITRE.BIN` | écran titre, menu et réglages ; lance `JEU.NEO` et enregistre `POP.CFG` (US-095, non essayé sur la carte) |
| `SCENE.NEO`, `TXT1` à `TXT3.BIN`, `S0_3` à `S8_7.BIN` | textes de l'histoire et scènes de la princesse (US-034, non essayé sur la carte) |
| `JEU.NEO`, `KIDGFX.BIN`, `POP.BNK` | jeu jouable aux niveaux 1 à 14 ; `POP.BNK` réunit niveaux, code propre et images d'adversaire (US-069) |
| `CHARGEUR.NEO` | chargeur résident piloté par la sonde SWD |
| `BGDUN.BIN`, `BGPAL.BIN` | images du décor du donjon et du palais, pour le rendu de salle |

**Aucun programme n'écrit dans la mémoire flash** (ADR-004). Chaque programme charge ses images depuis la clé dans la mémoire graphique (3,2 vers `$FFFF`).

## 2. Lancement manuel (sans sonde)
Depuis NeoDOS (`CD \POP`), lancer `BLITBNCH`, puis relever à l'écran les lignes `US`, `BULK` et `M00` à `M02`.

### Essayer le jeu (US-040)
Depuis NeoDOS : `CD \POP`, puis `POP`. Flèches ou WASD pour courir, sauter et se baisser ; Z, X, C, V pour le bouton ; manette USB acceptée. Entrée met en pause ; Q pendant la pause revient à l'écran titre, dont « QUIT » rend la main à NeoDOS (depuis la 0.53.0, non essayé sur la carte : sinon, la redémarrer).

À relever : les touches répondent-elles, le prince se déplace-t-il, l'image laisse-t-elle des traînées, la vitesse paraît-elle normale, le passage à la salle suivante fonctionne-t-il ?

## 3. Pilotage par sonde SWD (méthode NeoDOS, recommandée)
Même méthode que `firmware/scripts/neotests.py` de Trinity (T-98) :
```bash
python3 tools/carte.py --carte-attribuee firmware          # l'ELF est-il le firmware de la carte ? (lecture seule)
python3 tools/carte.py --carte-attribuee deposer           # jeu et banc -> \POP sur la clé, relus à l'identique
python3 tools/carte.py --carte-attribuee lancer BLITBNCH   # tape CD \POP puis le nom, relit le journal
python3 tools/carte.py --carte-attribuee salle 1 5         # lance S0105, relit listes et écran en RAM, compare
```
- Toute commande commence par vérifier que l'ELF est le firmware de la carte : bannière et 256 octets de code comparés dans la flash. En cas d'écart, rien n'est écrit.
- Frappe : file de touches du firmware (`_ZL5queue` de 65 octets, `_ZL9queueTail`), 40 ms par touche, cœur 0 seulement.
- Dépôt : protocole `diagUp*` (T-98). **Il écrit sur la clé USB partagée** : il faut l'autorisation explicite de bmarty.
- Vérifié le 2026-09-30 : le firmware de la carte est **Trinity v0.16.62**, identique à l'ELF. La frappe de `DIR` fonctionne. NeoDOS affiche en mode 2, sur la page 1.

## 4. Pilotage par sonde SWD (méthode du chargeur, de réserve)
1. Depuis NeoDOS, lancer **une fois** `CHARGEUR.NEO`. L'écran ne change pas : le chargeur attend en boucle.
2. Depuis le PC, une fois la carte attribuée par bmarty :
```bash
python3 tools/carte.py --carte-attribuee verifier          # signature POPL + battement
python3 tools/carte.py --carte-attribuee blitbench         # journal de BLITBENCH
python3 tools/carte.py --carte-attribuee salle 1 5         # salle 5 du niveau 1 + comparaison au pixel près
python3 tools/carte.py --carte-attribuee ecran capture.png # copie de la mémoire vidéo
```

### Fonctionnement
- Le chargeur (`src/carte/chargeur.asm`) réside en `$F000`, sous le noyau, avec une boîte aux lettres en `$EFF0` :
  - la signature `POPL` ;
  - la commande : 1 = lancer, 2 = en cours, 3 = terminé ;
  - l'adresse de lancement ;
  - un battement, qui prouve que le chargeur tourne.
- `tools/carte.py` écrit les blocs dans `cpuMemory` (adresse lue dans l'ELF de Trinity par `arm-none-eabi-nm`) avec `load_image`. Il déclenche ensuite la commande, attend la valeur 3, puis relit le journal (`$2000`, longueur en `$1FFE`) et la mémoire vidéo (`graphicsMemory`).
- **Sécurité** :
  - aucune commande `halt`, `reset`, `program` ni `flash` n'est acceptée ;
  - un bloc qui écraserait `$EFF0-$FBFF` est refusé ;
  - toute commande exige `--carte-attribuee`.
- La signature `POPL` relue à `cpuMemory + $EFF0` prouve que l'ELF correspond bien au firmware flashé. Sinon, `verifier` échoue sans rien écrire.
- OpenOCD : `~/.local/openocd-dev/bin/openocd`, ou la variable `OPENOCD`. ELF : `~/Neo6502Trinity/firmware/firmware.elf`, ou la variable `TRINITY_ELF`.

### Validé sans la carte
- Dans l'émulateur, le chargeur lance BLITBENCH puis le rendu de salle et reprend la main (`tests/test_carte.py`).
- `carte.py` est testé face à un OpenOCD simulé en mémoire : déroulement complet, refus des commandes interdites, zone protégée, mauvaise signature.
- **Pas encore essayé sur la carte.**

## Sonde sur Raspberry Pi (US-064), méthode utilisée

La sonde est un Raspberry Pi (`ssh utilisateur@raspberrypi`) où OpenOCD tourne en permanence ; elle n'est pas branchée sur le PC, donc `tools/carte.py` ne peut pas l'atteindre. `tools/carte_pi.py` s'exécute **sur le Pi** et réutilise les outils du projet Civ 5 (`~/depot-civ` : `depot_cle.py`, `patient.py`).
```bash
python3 tools/build_carte.py && python3 tools/banc.py     # puis réunir les fichiers
scp tools/carte_pi.py utilisateur@raspberrypi:depot-pop/     # fichiers à déposer : depot-pop/fichiers/
# sur le Pi, dans ~/depot-pop :
python3 ~/depot-civ/patient.py carte_pi.py deposer
python3 ~/depot-civ/patient.py carte_pi.py taper 'CD \POP' BANC
python3 ~/depot-civ/patient.py carte_pi.py lire BANC.TXT BANC.TXT
python3 ~/depot-civ/patient.py carte_pi.py ecran ecran.bin
```
- La flash est comparée à Trinity 0.16.119 avant toute écriture ; les adresses du clavier et de l'écran sont celles de cette version.
- `patient.py` recommence les accès SWD ratés (5 reprises lors du premier dépôt complet).
- Après un dépôt interrompu : redémarrer la carte (`rp3s.py redemarrer`), puis relancer.
- Les fichiers remplacés sont sauvegardés dans `~/depot-pop/anciens/`.

## Premier essai sur la carte (2026-12-17)

Firmware Trinity 0.16.119. `POP` démarre et affiche la salle de départ du niveau 1 ([copie de l'écran](carte-pop-20261217.png), relue par la sonde). Comparée à l'œil seulement. **Non essayés** : les touches, la manette, la vitesse, le changement de salle.

### `POP.BNK` (US-069, v0.39.1)

Le jeu 0.39.1 est déposé dans `\POP`, puis lancé après un redémarrage de la carte (2026-12-17). Relu par la sonde : `POP.BNK` ouvert, aucune erreur, niveau 1 chargé depuis la banque, salle de départ affichée (comparée à l'œil). **Non essayés** sur la carte : le changement de niveau, les images d'un autre jeu, le niveau 6, le temps de chargement. Les fichiers `LEVELn.BIN`, `OVLn.BIN` et `CHSn.BIN` des versions précédentes restent dans `\POP`, inutilisés.

La 0.40.0 (niveaux 1 à 7) a ensuite été déposée et lancée de la même façon (2026-12-17) : `POP.BNK` ouvert, aucune erreur au niveau 1. Elle corrige le décor incomplet de la 0.39.1 à partir du niveau 4. Le changement de niveau n'a toujours pas été essayé sur la carte.

La 0.47.1 (niveaux 1 à 14, correctif du bord gauche) a été déposée et lancée de la même façon (2026-12-18) : quatre fichiers écrits dans `\POP` (`POP.BNK`, `POP.NEO`, `S0105.NEO`, `S0402.NEO`), relus par la sonde, carte redémarrée, `POP` lancé. L'écran relu montre la salle de départ du niveau 1 (comparé à l'œil). **Non essayés** : les touches, le changement de niveau, les niveaux 8 à 14, le temps de chargement des gros niveaux.

La 0.48.0 (limite de temps) a été déposée et lancée de la même façon (2026-12-18) : trois fichiers écrits (`POP.NEO`, `S0105.NEO`, `S0402.NEO`), carte redémarrée. L'écran relu montre la salle de départ avec « 60 minutes left » au bas de la zone de jeu (comparé à l'œil). Mêmes points non essayés.

La 0.49.0 (effets sonores) a été déposée et lancée de la même façon (2026-12-18) : quatre fichiers écrits (`POP.BNK`, `POP.NEO`, `S0105.NEO`, `S0402.NEO`), carte redémarrée. L'écran relu montre la salle de départ avec « 60 minutes left ». **Les sons n'ont pas été écoutés par le projet** (la sonde ne les entend pas) : à juger à l'oreille, et à régler dans `tools/hal_build.py` (`SOUNDS`, `SOUND_VOLUME`).

La 0.50.0 (couleurs du décor) a été déposée et lancée de la même façon (2026-12-18) : quatre fichiers écrits, carte redémarrée. L'écran relu par la sonde contient les indices de couleur 0, 11, 12 et 15 : le décor est en 12, le prince en 15, les jauges en 11 (la sonde lit les indices, pas les teintes : **le rendu réel est à juger à l'œil**).

La 0.51.2 a été déposée et lancée de la même façon (2026-12-18) : quatre fichiers écrits, carte redémarrée. Elle corrige la palette et les sons de la 0.50.0, appelés à l'envers (A = fonction, X = groupe). L'écran relu contient les indices 0, 11, 12 et 15 (décor 12, personnage 15, flamme et jauges 11). **Couleurs, sons et absence de clignotement : à juger sur la carte** (la sonde ne les voit ni ne les entend).

### Changement d'images d'adversaire (US-066)

Version d'essai à commandes enregistrées : le prince prend la sortie du niveau 2. `carte_pi.py chrono` mesure par la sonde le temps entre le début du chargement et la fin du début du niveau 3 (images de l'adversaire et code du niveau). Trois essais par version, aucune erreur.

| Version | Durée |
|---|---|
| 0.33.0, sept fichiers | 511, 511, 512 ms |
| 0.34.0, un fichier | 293, 293, 293 ms |

Gain : environ 218 ms, soit 36 ms par ouverture évitée. C'est deux fois moins que ce que le banc laissait prévoir (environ 70 ms) ; la cause n'est pas connue.

L'écran final, relu par la sonde ([copie](carte-niveau3-20261217.png)), est identique au pixel près à celui de l'émulateur sous la ligne 40 ; le haut est recouvert par le bandeau de NeoDOS, réaffiché à la fin du programme d'essai.

Les versions d'essai restent sur la clé dans `\POP\E33` et `\POP\E34`. Les anciens fichiers `CHSnG.BIN` à `CHSnI.BIN` restent dans `\POP`, inutilisés.

Mesures du banc (une seule exécution, aucune erreur) :

| Lecture | Temps par lecture |
|---|---|
| `3,2` : 32 Ko vers la mémoire graphique | 122,0 ms |
| `3,2` : 4 Ko en RAM | 75,0 ms |
| `3,2` : 1 Ko en RAM | 72,5 ms |
| `3,6` + `3,8` : 1 Ko, fichier ouvert | 12,3 ms |
| `3,6` + `3,27` : 4 Ko vers la mémoire graphique | 15,0 ms |
| `3,6` + `3,27` : 1 Ko en RAM | 12,0 ms |

`3,2` coûte environ 70 ms quelle que soit la taille ; un fichier gardé ouvert évite ce coût.

## Banc de lecture de la clé (US-061)

À lancer une fois pour mesurer les temps réels, que l'émulateur ne reproduit pas.

1. `python3 tools/banc.py` prépare `build/banc/`.
2. Copier `BANC.NEO`, `BANC32.BIN`, `BANC4.BIN` et `BANC1.BIN` dans un même dossier de la clé.
3. Lancer `BANC.NEO` ; il écrit `BANC.TXT` à côté.
4. `python3 tools/banc.py BANC.TXT` donne les millisecondes par lecture.

Avec la sonde : `deposer`, puis `lancer BANC`, qui relit le rapport dans le journal ; l'enregistrer et le donner à `tools/banc.py`.

Les chiffres sont connus (ci-dessus) : le chargement par `3,27` (étape 6 du plan mémoire) est justifié.

## Chaînage de programmes (US-068)

`python3 tools/chaine.py` prépare `build/chaine/`. `DEPART.NEO` remplit la mémoire graphique, pose des repères en RAM, ouvre un fichier, puis charge `SUITE.NEO` par `3,2` et saute à son adresse (`jmp $FF08`). `DEPART2.NEO` fait de même avec `GRANDE.NEO` (40 Ko, à peu près la taille du jeu). Chaque suite écrit `CHAINEn.TXT`.

Mesuré sur la carte le 2026-12-17 (Trinity 0.16.119, trois essais chacun) :

| Programme chargé | Durée | Page zéro, RAM haute | Mémoire graphique | Fichier resté ouvert |
|---|---|---|---|---|
| `SUITE.NEO` (432 octets) | 20 à 30 ms | conservées | conservée | lisible à la suite |
| `GRANDE.NEO` (41 Ko) | 90 à 100 ms | conservées | conservée | lisible à la suite |

- Le chronomètre compte par pas de 10 ms.
- Les repères testés sont en `$00E0`, `$E000` et dans la mémoire graphique ; les autres zones n'ont pas été contrôlées.
- Le bout de code qui charge (ici en `$0300`) ne doit pas être recouvert par le programme chargé.

