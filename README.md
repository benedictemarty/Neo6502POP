# Neo6502POP

Portage du **Prince of Persia** original (Apple II, Jordan Mechner, 1985-1989) vers l'ordinateur rétro **Neo6502** (W65C02 + coprocesseur RP2040).

⚠️ Avertissement : ce programme est un programme généré par Claude Code sous la supervision d'un être humain : il a été utilisé pour améliorer, développer, rendre compatible ou traduire ce logiciel.

## État

Version `0.51.0` : le source d'origine est traduit automatiquement en 64tass (les 22 modules s'assemblent), et les images sont converties au format du blitter Neo6502, puis chargées depuis la clé USB en mémoire graphique, **sans jamais écrire dans la flash** (ADR-004). Un premier programme Neo6502, le prototype de rendu `BLITBENCH`, affiche des images du prince depuis la flash ; il est validé dans l'émulateur Trinity. Les modes de dessin d'origine (AND, OR, STA, XOR, masque) sont traduits en suites d'appels au blitter (ADR-003). **Le code 6502 d'origine dessine une salle complète sur Neo6502, et y place le prince**, identique au pixel près au rendu attendu, **dans l'émulateur et sur la carte réelle** (monochrome pour l'instant). Les trames s'enchaînent : le prince tombe puis se réceptionne, avec restauration du fond (validé dans l'émulateur seulement). Le jeu lui-même démarre sur la carte (2026-12-17) ; touches, vitesse et changement de salle n'y sont pas encore essayés.

**Jouer** (les 14 niveaux, avec les effets sonores, sans musique ni scènes) : `make run` ou `python3 tools/play.py` (`make run LEVEL=5`, ou `--level 2` à `14`, pour commencer plus loin ; `make help` liste les autres cibles). Flèches ou WASD pour courir, sauter et se baisser ; Z, X, C, V pour le bouton ; manette USB acceptée. La jauge de vie (trois triangles en bas à gauche) diminue à chaque chute ; le dernier point clignote ; à la mort, un appui sur le bouton recommence le niveau. L'épée se ramasse par un appui sur le bouton à côté d'elle (salle 15). Des gardes attendent salles 3 et 21 : face à eux, le prince dégaine ; bouton pour frapper, haut pour parer, gauche et droite pour avancer ou reculer, bas pour rengainer. Sans épée, il meurt au premier coup ou presque. La jauge du garde est en bas à droite. Les fioles (salles 5, 14, 17 et 22) se boivent par un appui sur le bouton à côté d'elles et rendent un point de vie. La dalle de la sortie ouvre la porte (salle 9 au niveau 1) : devant elle, haut pour monter l'escalier et passer au niveau suivant. Au niveau 3, les lames coupent, et passer la première grille pose un point de reprise ; en salle 1, une fois la sortie ouverte, un squelette invincible se relève : on ne peut que le repousser ou le fuir. Le niveau 4 se déroule au palais ; quand la sortie s'ouvre, un miroir apparaît, qu'un saut avec élan permet de traverser. Au niveau 5, en salle 24, ouvrir la porte fait venir l'ombre, qui boit la potion et s'en va. Au niveau 6, au palais, un gros garde tient un passage ; en salle 1, l'ombre attend de l'autre côté d'un gouffre et ferme la grille au saut du prince. La chute mène au niveau 7 : le prince y arrive en tombant et doit s'agripper au rebord (bouton maintenu). Au niveau 8, sortie ouverte, attendre en salle 16 fait venir une souris, qui ouvre la grille. Au niveau 9, deux potions (salles 7 et 10) retournent l'écran ; une seconde potion de ce type, ou la mort, le remet à l'endroit. Les niveaux 10 et 11 se déroulent au palais. Au niveau 12, l'ombre attend salle 15 : rengainer (bas) puis aller à elle les réunit. Au niveau 13, tuer le vizir ouvre la sortie. Au niveau 14, rejoindre la princesse affiche un message de victoire ; un appui recommence au niveau 1.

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
| `src/room/` | Rendu d'une salle avec le code d'origine, `roomtest.asm` (US-030) |
| `tools/` | Outils : `carte.py` (pilotage de la carte par sonde SWD), `room2png.py` (rendu de référence des salles), `run_neo.py` (exécution dans l'émulateur), `build_carte.py` (paquet pour la clé USB), `merlin2tass.py` (Merlin → 64tass), `imgtab2neo.py` (images → banques Neo6502), `level2json.py` (niveaux → JSON), `imgtab2png.py` (images → PNG), paquet `popdata` |
| `tests/` | Tests automatisés (`pytest`) |

## Démarrage

```bash
git clone --recurse-submodules <url-du-dépôt>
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

Dépendances : Python 3.10+, `pytest`, `Pillow`, `64tass` (≥ 1.59) ; pour exécuter : l'émulateur `neo` de Trinity (`~/Neo6502Trinity/bin/neo`, ou la variable `NEO_BIN`). Les tests qui en ont besoin sont ignorés s'il est absent.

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
