# Neo6502POP

Portage du **Prince of Persia** original (Apple II, Jordan Mechner, 1985-1989) vers l'ordinateur rétro **Neo6502** (W65C02 + coprocesseur RP2040).

⚠️ Avertissement : ce programme est un programme généré par Claude Code sous la supervision d'un être humain : il a été utilisé pour améliorer, développer, rendre compatible ou traduire ce logiciel.

## In English

Amateur port of *Prince of Persia* (Apple II, from the source code published by Jordan Mechner) to the **Olimex Neo6502** with the **Trinity** firmware. Beta: all 14 levels are in, in colour, with the story scenes and sound. On a real board, only the start of the game and the first room have been checked, and nobody has played it from start to end. Testers are very welcome: please open an issue.

- Play in the browser: <https://prophet.3617.fr/play?id=princeofpersia-neo>
- Files for the board: <https://prophet.3617.fr>, "Prince of Persia (Neo6502, beta)". Copy them all into one folder on the USB drive and run `POP.NEO`.

![Title screen](docs/captures/titre.png)
![Princess scene](docs/captures/princesse.png)
![Level 1, first room](docs/captures/cellule.png)
![Level 1, guard](docs/captures/garde.png)

Video (opening story and the whole of level 1): <https://youtu.be/N8S-owHp-y8>

Not affiliated with Ubisoft, owner of the *Prince of Persia* trademark. No reuse licence is granted. The rest of the documentation is in French.

## État

Version `0.54.1`. Les 14 niveaux sont jouables dans l'émulateur Trinity, avec écran titre et musique, textes de l'histoire et scènes de la princesse, réglage des touches et du volume, couleurs, effets sonores, limite de temps et pause.

- **Méthode** : le source d'origine est traduit automatiquement en 64tass ; une couche matérielle remplace l'affichage, le son, les entrées et les chargements.
- **Images** : converties au format du blitter et chargées depuis la clé USB, **sans jamais écrire dans la flash** (ADR-004).
- **Sur la carte réelle** : le jeu démarre et affiche la première salle (v0.51.2). Touches, vitesse, sons, couleurs, changements de salle et de niveau n'y sont **pas encore essayés**.
- **Non vérifié** : aucun niveau n'a été parcouru à pied du départ à la sortie par les tests (US-089).
- **Histoire** : au début, un texte, la scène du vizir et un second texte ; une scène avant les niveaux 2, 4, 6, 8, 9 et 12 ; les retrouvailles et un texte à la victoire. Une touche passe à la suite.
- **Absents** : airs pendant le jeu, sauvegarde. L'image du titre et toutes les musiques sont des créations de ce projet : celles d'origine ne sont pas publiées.

## Jouer

`make run` ouvre l'écran titre ; `make run LEVEL=5` lance directement un niveau (1 à 14), sans l'histoire, avec les touches et le volume d'usine ; `make help` liste les autres cibles.

| Touche | Action |
|---|---|
| Flèches ou WASD | courir, sauter, se baisser, grimper |
| Z, X, C, V (ou O, P, K, L) | bouton : ramasser, boire, s'agripper, frapper |
| Entrée | pause, puis reprise |
| Q pendant la pause | revenir à l'écran titre |

Menu du titre : haut et bas pour choisir, Entrée, Espace ou le bouton pour valider. **SETTINGS** a deux sous-menus : **VOLUME** (gauche et droite, dix barres) et **KEYS** (la touche de chacune des cinq actions : gauche, droite, haut, bas, action ; « Default keys » rétablit les touches ci-dessus). **ABOUT** donne la version et les auteurs. « BACK » enregistre dans `POP.CFG`, sur la clé. Entrée et Échap ne peuvent pas être affectées. Dès qu'une touche est changée, seules les cinq touches choisies (et les manettes USB) commandent le prince.

Une manette USB est acceptée. Dans l'émulateur, Échap ferme la fenêtre.

- **Combat** : face à un garde, le prince dégaine. Bouton pour frapper, haut pour parer, gauche et droite pour avancer ou reculer, bas pour rengainer. Sans épée, il meurt au premier coup ou presque.
- **Vie** : la jauge du prince est en bas à gauche, celle du garde en bas à droite. Le dernier point clignote ; à la mort, un appui sur le bouton recommence le niveau.
- **Épée** : au niveau 1, en salle 15.
- **Sortie** : une dalle ouvre la porte ; devant elle, haut pour monter l'escalier.

<details>
<summary>Particularités des niveaux (révèle des surprises)</summary>

| Niveau | À savoir |
|---|---|
| 1 | Gardes salles 3 et 21 ; fioles salles 5, 14, 17 et 22 ; sortie salle 9 |
| 3 | Lames ; point de reprise après la première grille ; en salle 1, sortie ouverte, un squelette invincible : le repousser ou le fuir |
| 4 | Palais ; à l'ouverture de la sortie, un miroir à traverser d'un saut avec élan |
| 5 | En salle 24, ouvrir la porte fait venir l'ombre, qui boit la potion |
| 6 | Un gros garde ; en salle 1, l'ombre ferme la grille ; la chute mène au niveau 7 |
| 7 | Le prince arrive en tombant : bouton maintenu pour s'agripper |
| 8 | Sortie ouverte, attendre en salle 16 : une souris ouvre la grille |
| 9 | Deux potions (salles 7 et 10) retournent l'écran ; une seconde, ou la mort, le remet à l'endroit |
| 10, 11 | Palais |
| 12 | Salle 15 : rengainer (bas), puis aller à l'ombre pour s'y réunir |
| 13 | Tuer le vizir ouvre la sortie |
| 14 | Rejoindre la princesse mène à la fin de l'histoire, puis à l'écran titre |

</details>

## Organisation du dépôt

| Chemin | Contenu |
|---|---|
| `upstream/Prince-of-Persia-Apple-II/` | Source d'origine (sous-module git, commit figé `2524355`) |
| `docs/ANALYSE.md` | Analyse technique du source Apple II en vue du portage |
| `docs/RENDU-SALLE.md` | Algorithme de rendu d'une salle (SURE) et sa validation |
| `docs/HAL.md` | Couche matérielle Neo6502 : branchement sur le code d'origine, points d'entrée |
| `docs/CARTE.md` | Utilisation de la carte : clé USB, chargeur et pilotage par sonde SWD, essais et mesures sur la carte |
| `docs/FORMATS.md` | Formats des données produites (images, code traduit) |
| `docs/adr/` | Décisions d'architecture (ADR) |
| `docs/agile/` | Documents agiles : vision, backlog, sprints, définition de « terminé » |
| `src/spike/` | Prototype de rendu `blitbench.asm` (US-006) |
| `src/hal/` | Couche matérielle Neo6502 (`hal.asm`), qui remplace DRAWALL d'origine |
| `src/game/` | Compléments du jeu : `misc.asm`, remplacement réduit du module MISC (perte de vie, jauge) |
| `src/carte/` | Chargeur résident piloté par sonde SWD, `chargeur.asm` |
| `src/titre/` | Écran titre, menu, réglages et musique, `titre.asm` (US-095 à US-100) |
| `src/scene/` | Textes de l'histoire et scènes de la princesse, `scene.asm` (US-034) |
| `assets/` | Image du titre (`tools/titre_image.py`) et textes de l'histoire (`tools/textes_image.py`) |
| `src/room/` | Rendu d'une salle avec le code d'origine, `roomtest.asm` (US-030) |
| `tools/` | Outils : `carte.py` (pilotage de la carte par sonde SWD), `room2png.py` (rendu de référence des salles), `run_neo.py` (exécution dans l'émulateur), `build_carte.py` (paquet pour la clé USB), `merlin2tass.py` (Merlin → 64tass), `imgtab2neo.py` (images → banques Neo6502), `level2json.py` (niveaux → JSON), `imgtab2png.py` (images → PNG), paquet `popdata` |
| `tests/` | Tests automatisés (`pytest`) |

## Démarrage

```bash
git clone --recurse-submodules https://github.com/benedictemarty/Neo6502POP.git
# ou, après un clone simple :
git submodule update --init

python3 -m pytest tests/       # émulateur sans fenêtre ; NEO_SHOW=1 pour la voir

# Extraire les données d'origine dans build/
python3 tools/level2json.py          # build/levels/levelNN.json
python3 tools/imgtab2png.py          # build/images/IMG.*.{mono,color}.png
python3 tools/imgtab2neo.py          # build/gfx/bankNN.bin, index.json, gfxindex.inc
python3 tools/room2png.py 1          # build/rooms/L01_Snn.png + planche L01.png
python3 tools/merlin2tass.py --assemble TOPCTRL.S   # build/asm/TOPCTRL.{asm,bin,lst,sym}
```

Dépendances : Python 3.10+, `pytest`, `Pillow`, `py65` (exécute le code d'origine des scènes), `64tass` (≥ 1.59), `xvfb-run` et `xdotool` (tests du titre et de la pause) ; pour exécuter : l'émulateur `neo` de Trinity (`~/Neo6502Trinity/bin/neo`, ou la variable `NEO_BIN`). Les tests qui en ont besoin sont ignorés s'il est absent.

### Prototype de rendu

```bash
python3 tools/spike_build.py && python3 tools/run_neo.py -o build/spike src/spike/blitbench.asm
python3 tools/build_carte.py     # build/carte : BLITBNCH.NEO, S0105.NEO, S0402.NEO + images, pour la clé USB
python3 tools/roomtest_run.py 1 5 # salle 5 du niveau 1 : code d'origine sur Neo6502, comparé à la référence
python3 tools/roomtest_run.py --prince 1 1   # début du niveau 1 avec le prince
python3 tools/roomtest_run.py --prince --frames 24 1 1   # chute et réception animées
```

Cible matérielle visée : Neo6502 avec le firmware **Trinity**. Voir `docs/adr/ADR-002-architecture-rendu.md`.

## Droits

Le code source Apple II appartient à Jordan Mechner. Dans son README, il autorise l'étude, la modification et les tentatives d'exécution du code, mais précise que cela **n'accorde aucun droit sur la franchise Prince of Persia**, qui appartient à Ubisoft. Ce dépôt ne recopie pas ce code : il le référence comme sous-module. Projet non commercial, à but d'étude.
