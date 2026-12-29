# Backlog produit

Priorités : **P1** (indispensable) → **P3** (confort). Estimations en points (1, 2, 3, 5, 8, 13).

## Épopée E0 : Fondations
| ID | Story | Prio | Pts | Statut |
|---|---|---|---|---|
| US-001 | En tant que développeur, je veux un dépôt initialisé avec le source d'origine en sous-module, afin de travailler sur une base traçable. | P1 | 1 | Terminé (sprint 1) |
| US-002 | En tant que développeur, je veux une analyse technique du source Apple II, afin de planifier le portage. | P1 | 3 | Terminé (sprint 1) |
| US-003 | En tant que développeur, je veux choisir une chaîne d'assemblage (Merlin → ca65/64tass) et la documenter dans un ADR. | P1 | 3 | Terminé (sprint 2, ADR-001) |
| US-006 | En tant que développeur, je veux un spike de rendu sur Trinity (blitter 1 bit depuis les banques de flash, modes 0 et 1) mesurant le débit, afin de valider l'ADR-002 et d'alimenter l'étude T-90. | P1 | 5 | Terminé (sprint 5) : mesuré sur la carte (ADR-002) |
| US-007 | En tant que développeur, je veux un traducteur Merlin → 64tass testé (`tools/merlin2tass.py`). | P1 | 8 | Terminé (sprint 3) |
| US-004 | En tant que développeur, je veux un Makefile qui assemble le source d'origine sans modification (ou avec des adaptations syntaxiques automatiques), afin de vérifier que la traduction syntaxique est fidèle. | P1 | 8 | À faire |
| US-005 | En tant que développeur, je veux un émulateur Neo6502 lancé depuis les tests, afin de valider automatiquement les binaires. | P2 | 5 | Terminé (`tools/run_neo.py`, lancé par les tests) |
| US-008 | En tant que développeur, je veux traduire les modes d'opacité d'origine (AND/ORA/STA/EOR/masque) en actions du blitter. | P1 | 3 | Terminé (sprint 5, ADR-003) |
| US-009 | En tant que joueur, je veux retrouver les couleurs du décor (artefacts NTSC convertis en palette). | P2 | 5 | Première étape faite (sprint 7, v0.50.0) : teinte par liste ; reste le détail des motifs |
| US-050 | En tant que développeur, je veux lancer mes programmes sur la carte et en relire les résultats par sonde SWD (chargeur + `tools/carte.py`). | P1 | 5 | Terminé (sprint 5) : dépôt, lancement et relecture validés sur la carte |
| US-060 | En tant que joueur, je veux que le jeu n'écrive jamais dans la flash de la carte : images chargées depuis la clé (ADR-004). | P1 | 3 | Terminé (sprint 5) pour les prototypes ; retournements et contours à la volée à faire (avec US-040) |
| US-040 | En tant que développeur, je veux une vraie HAL `drawall` (remplace GRAFIX.DRAWALL dans le binaire du jeu) et la boucle SURE/FAST. | P1 | 8 | En cours (sprint 6) : HAL branchée, retournement à la volée, tables perso et découpes, **prince affiché par le code d'origine** ; enchaînement des trames et fond restauré (v0.12.0) ; commandes du joueur et changement de salle (v0.13.0) ; reste msg, contours XOR, essai sur la carte |
| US-042 | En tant que joueur, je veux perdre de la vie, mourir et recommencer le niveau sans relancer le programme. | P1 | 3 | Terminé (sprint 6, v0.14.0) dans l'émulateur ; messages en images à faire |
| US-044 | En tant que développeur, je veux libérer assez de mémoire pour les images des gardes. | P1 | 3 | index de la HAL raccourcis puis compactés (v0.15.3), environ 9,1 Ko disponibles ; CHTAB4.GD et les images de combat de CHTAB5 sont chargées (v0.15.4). Terminé dans l'émulateur |
| US-045 | En tant que joueur, je veux ramasser l'épée. | P1 | 2 | Terminé (sprint 6, v0.16.0) dans l'émulateur ; musique de l'épée à faire |
| US-046 | En tant que joueur, je veux boire les fioles. | P2 | 2 | Terminé (sprint 6, v0.18.0) dans l'émulateur ; reste l'écran retourné, la fin de l'apesanteur et les sons |
| US-047 | En tant que joueur, je veux affronter les gardes à l'épée. | P1 | 8 | Terminé (sprint 6, v0.17.0) dans l'émulateur ; musiques et sons à faire |
| US-049 | En tant que joueur, je veux gravir l'escalier de sortie et passer au niveau suivant. | P1 | 3 | Terminé (sprint 6, v0.19.0) dans l'émulateur pour les niveaux 1 et 2 ; messages, musique et écrans de la princesse à faire |
| US-051 | En tant que développeur, je veux charger les images de l'adversaire selon le niveau. | P1 | 3 | Terminé (sprint 6, v0.20.0) dans l'émulateur |
| US-052 | En tant que joueur, je veux jouer le niveau 3 (lames, point de reprise), sans le squelette. | P1 | 5 | Terminé (sprint 6, v0.21.0) dans l'émulateur |
| US-053 | En tant que joueur, je veux affronter le squelette du niveau 3. | P1 | 5 | Terminé (sprint 6, v0.22.0) dans l'émulateur |
| US-054 | En tant que joueur, je veux jouer le niveau 4 au palais. | P1 | 8 | Terminé (sprint 6, v0.23.0) dans l'émulateur, sans le miroir |
| US-055 | En tant que joueur, je veux le miroir du niveau 4 et son ombre. | P1 | 8 | Terminé (sprint 6, v0.24.0) dans l'émulateur, sans le son |
| US-056 | En tant que développeur, je veux charger depuis la clé le code propre à un niveau. | P1 | 3 | Terminé (sprint 6, v0.25.0) dans l'émulateur |
| US-048 | Défaut : la pointe des flammes des torches laisse jusqu'à 3 pixels d'une trame à l'autre (plus fréquent depuis la 0.51.3). | P3 | 1 | À faire |
| US-043 | En tant que joueur, je veux voir ma jauge de vie. | P1 | 2 | Terminé (sprint 6, v0.15.0) dans l'émulateur ; monochrome (couleurs : US-009) |
| US-057 | En tant que développeur, je veux une carte mémoire unique et contrôlée. | P1 | 3 | Terminé (sprint 7, v0.26.0) dans l'émulateur |
| US-058 | En tant que développeur, je veux connaître la RAM réellement libre et m'en servir. | P1 | 5 | Terminé (sprint 7, v0.27.0) dans l'émulateur |
| US-059 | En tant que développeur, je veux un jeu sans code ni mémoire réservés aux essais. | P1 | 3 | Terminé (sprint 7, v0.28.0) dans l'émulateur |
| US-060 bis | En tant que développeur, je veux un index d'images compact. | P1 | 3 | Terminé (sprint 7, v0.29.0) dans l'émulateur |
| US-061 | En tant que développeur, je veux mesurer les lectures de la clé sur la carte. | P1 | 2 | Terminé (sprint 7, v0.30.0) dans l'émulateur |
| US-062 | En tant que joueur, je veux le niveau 5 et son voleur de potion. | P1 | 5 | Terminé (sprint 7, v0.31.0) dans l'émulateur |
| US-063 | En tant qu'équipe, je veux déposer et lancer le banc de lecture par la sonde. | P1 | 2 | Terminé (sprint 7, v0.32.0) dans l'émulateur |
| US-064 | En tant qu'équipe, je veux essayer le jeu et mesurer la clé sur la carte réelle. | P1 | 3 | Terminé (sprint 7, v0.33.0) dans l'émulateur |
| US-065 | En tant que joueur, je veux un changement d'images d'adversaire plus court sur la carte. | P1 | 3 | Terminé (sprint 7, v0.34.0) dans l'émulateur |
| US-066 | En tant qu'équipe, je veux mesurer sur la carte le chargement des images d'adversaire. | P1 | 2 | Terminé (sprint 7, v0.35.0) dans l'émulateur |
| US-067 | En tant qu'équipe, je veux de la place dans le code avant le niveau 6 et les sons. | P1 | 3 | Terminé (sprint 7, v0.36.0) dans l'émulateur |
| US-068 | En tant qu'équipe, je veux savoir si des programmes chaînés conviennent pour le titre et les scènes. | P1 | 2 | Terminé (sprint 7, v0.37.0) dans l'émulateur |
| US-069 | En tant que joueur, je veux que les niveaux et leurs images viennent d'un seul fichier de banques sur la clé, pour pouvoir porter tous les niveaux. | P1 | 3 | Terminé (sprint 7, v0.38.0) dans l'émulateur |
| US-070 | En tant que joueur, je veux jouer le niveau 6 : le gros garde, l'ombre et la chute. | P1 | 3 | Terminé (sprint 7, v0.39.0) dans l'émulateur |
| US-071 | En tant qu'équipe, je veux que le paquet destiné à la carte contienne le fichier de banques. | P1 | 1 | Terminé (sprint 7, v0.39.1) dans l'émulateur |
| US-072 | En tant que joueur, je veux jouer le niveau 7. | P1 | 3 | Terminé (sprint 7, v0.40.0) dans l'émulateur |
| US-073 | En tant que joueur, je veux un décor complet après un passage du donjon au palais ou l'inverse. | P1 | 2 | Terminé (sprint 7, v0.40.0) dans l'émulateur |
| US-074 | En tant que joueur, je veux qu'un niveau commence comme dans l'original, sans collision fantôme. | P1 | 1 | Terminé (sprint 7, v0.40.0) dans l'émulateur |
| US-075 | En tant que joueur, je veux jouer le niveau 8. | P1 | 3 | Terminé (sprint 7, v0.41.0) dans l'émulateur |
| US-076 | En tant que joueur, je veux jouer le niveau 9. | P1 | 1 | Terminé (sprint 7, v0.42.0) dans l'émulateur |
| US-077 | En tant que joueur, je veux que la potion du niveau 9 retourne l'écran. | P1 | 2 | Terminé (sprint 7, v0.43.0) dans l'émulateur |
| US-078 | En tant que joueur, je veux jouer les niveaux 10 et 11. | P1 | 1 | Terminé (sprint 7, v0.44.0) dans l'émulateur |
| US-080 | En tant que joueur, je ne veux aucune image manquante au changement de salle (blit refusé au bord gauche). | P2 | 2 | Terminé (sprint 7, v0.47.1) dans l'émulateur |
| US-079 | Niveau 12 : l'ombre | P1 | 5 | Terminé (sprint 7, v0.45.0) dans l'émulateur |
| US-081 | Niveau 13 : le vizir | P1 | 5 | Terminé (sprint 7, v0.46.0) dans l'émulateur |
| US-082 | Niveau 14 et victoire | P1 | 5 | Terminé (sprint 7, v0.47.0) dans l'émulateur |
| US-083 | Limite de temps : 60 minutes, messages, défaite à zéro | P1 | 3 | Terminé (sprint 7, v0.48.0) dans l'émulateur |
| US-084 | Étude de faisabilité d'une version Oric avec LOCI (`docs/ETUDE-ORIC.md`) | P3 | 2 | Étude et deux essais terminés (voir docs/ETUDE-ORIC.md §10) ; dessin prédécalé et par tables mesurés, formats réduits A 180×150 et B 144×120 ; verrous : mémoire (aucune table ne tient), largeur 280→240 px, vitesse LOCI (§14-15) |
| US-085 | En tant que joueur, je veux entendre les coups parés et affronter des gardes aussi imprévisibles que dans l'original (`addsfx` et `rnd` oubliés par la boucle), avec un test qui compare la boucle à `TOPCTRL.S`. | P1 | 2 | Terminé (sprint 7, v0.51.3) dans l'émulateur |
| US-086 | En tant qu'équipe, je veux un dépôt git distant privé, afin de ne pas perdre le projet avec ce PC. | P1 | 1 | Terminé (2026-12-27) : `github.com/benedictemarty/Neo6502POP`, privé ; rendu public le 2026-12-29 à la demande de bmarty |
| US-087 | En tant que joueur, je veux une séance de jeu sur la carte réelle (niveaux 1 à 3) : touches, vitesse, sons, couleurs, changements de salle et de niveau. | P1 | 3 | À faire (à jouer par bmarty) |
| US-088 | En tant que joueur, je veux mettre le jeu en pause et le quitter sans redémarrer la carte. | P2 | 3 | Terminé (sprint 7, v0.52.0) dans l'émulateur ; retour à NeoDOS non essayé sur la carte |
| US-089 | En tant qu'équipe, je veux que chaque niveau soit parcouru à pied du départ à la sortie, sans déplacer le départ du prince. | P2 | 8 | À faire |
| US-090 | En tant que développeur, je veux séparer la boucle du jeu du banc d'essai (`roomtest.asm`, `roomtest_build.py`). | P2 | 5 | À faire |
| US-091 | En tant que développeur, je veux retirer du jeu livré les compteurs d'essai de la HAL (`hal_blits`, `hal_entries`, `hal_lines`). | P3 | 1 | À faire |
| US-092 | En tant que développeur, je veux un dépôt sans fichiers étrangers : `memory.dump` à retirer, `oric/` à déplacer dans OricPOP. | P3 | 1 | En cours : `memory.dump` retiré (v0.52.0) ; `oric/` à déplacer, accord de bmarty attendu |
| US-093 | En tant qu'équipe, je veux un backlog et un README exacts : statuts dépassés (US-020 à 024, 031 à 033), US-060 en double, « monochrome », instructions de jeu lisibles. | P2 | 2 | Terminé (sprint 7, v0.52.0) |
| US-094 | En tant que joueur, je veux que le jeu tienne compte de mes réglages (touches, volume) et revienne au titre quand je quitte. | P1 | 3 | Terminé (sprint 7, v0.53.0) dans l'émulateur |
| US-095 | En tant que joueur, je veux un écran titre en image, dans un programme à part. | P1 | 5 | Terminé (sprint 7, v0.53.0) dans l'émulateur |
| US-096 | En tant que joueur, je veux un menu : jouer, réglages, quitter. | P1 | 2 | Terminé (sprint 7, v0.53.0) dans l'émulateur |
| US-097 | En tant que joueur, je veux deux sous-menus, volume et touches de chaque action, et les retrouver au lancement suivant. | P1 | 5 | Terminé (sprint 7, v0.53.0) dans l'émulateur |
| US-098 | En tant que joueur, je veux une musique d'ambiance orientale sur l'écran titre. | P2 | 3 | Terminé (sprint 7, v0.53.0) dans l'émulateur ; son validé à l'oreille par bmarty le 2026-12-28 ; carte non essayée |
| US-100 | En tant que joueur, je veux une page « à propos » : version, auteurs, droits. | P3 | 1 | Terminé (sprint 7, v0.53.0) dans l'émulateur |
| US-099 | En tant que joueur, je veux voir le prince courir d'un bord à l'autre de l'écran titre. | P2 | 2 | Terminé (sprint 7, v0.53.0) dans l'émulateur |

## Épopée E1 : Données
| ID | Story | Prio | Pts | Statut |
|---|---|---|---|---|
| US-010 | Décoder les fichiers LEVEL en une structure lisible (JSON), avec tests. | P1 | 3 | Terminé (sprint 2) |
| US-011 | Convertir les tables d'images (IMG.CHTAB*, IMG.BGTAB*) en PNG, afin de les visualiser. | P1 | 5 | Terminé (sprint 2) |
| US-012 | Convertir les images au format 1 bit par pixel du blitter Neo6502 (ADR-002). | P1 | 5 | Terminé (sprint 3) |
| US-013 | Convertir les sons. | P3 | 3 | Terminé (sprint 7, v0.49.0) dans l'émulateur |

## Épopée E2 : Couche matérielle (HAL) Neo6502
| ID | Story | Prio | Pts | Statut |
|---|---|---|---|---|
| US-020 | Remplacer l'affichage hires (double page) par un rendu Neo6502. | P1 | 13 | Terminé par US-040 (page unique, blitter) dans l'émulateur |
| US-021 | Remplacer la lecture clavier et manette. | P1 | 3 | Terminé (v0.13.0) dans l'émulateur ; carte : US-087 |
| US-022 | Remplacer le haut-parleur par l'API son du Neo6502. | P2 | 3 | Terminé (sprint 7, v0.49.0) dans l'émulateur |
| US-023 | Remplacer les chargements disque par des lectures de fichiers. | P1 | 5 | Terminé (sprint 5, puis US-069 : `POP.BNK`) |
| US-024 | Remplacer la gestion mémoire Apple (RAM auxiliaire, language card) par une carte mémoire à plat. | P1 | 8 | Terminé par US-057 (v0.26.0) |

## Épopée E3 : Jeu
| ID | Story | Prio | Pts | Statut |
|---|---|---|---|---|
| US-030 | Afficher une salle statique du niveau 1. | P1 | 5 | Terminé (sprint 5) : code d'origine sur Neo6502, écran exact au pixel près dans l'émulateur ; couleurs → US-009 |
| US-031 | Faire courir, sauter et grimper le prince dans le niveau 1. | P1 | 8 | Terminé (v0.13.0) dans l'émulateur ; carte : US-087 |
| US-032 | Faire fonctionner gardes et combats. | P1 | 8 | Terminé par US-047 (v0.17.0) dans l'émulateur |
| US-033 | Rendre jouables les niveaux 1 à 14, avec le chronomètre. | P1 | 8 | Terminé par US-083 (v0.48.0) dans l'émulateur ; parcours à pied : US-089 |
| US-034 | Intégrer les écrans d'introduction et les cinématiques. | P3 | 5 | Terminé (sprint 7, v0.54.0) dans l'émulateur ; carte : US-087 |
| US-101 | En tant que joueur, je veux entendre les airs du jeu (danger, potion, épée, victoire, mort...), comme dans OricPOP. | P2 | 5 | À faire |
| US-102 | En tant que joueur, je veux des bruitages fidèles : même rythme que le haut-parleur de l'Apple II, très courts compris. | P2 | 5 | À étudier : possibilités du son du Neo6502 |
| US-103 | En tant que joueur, je veux une musique dont les voix restent ensemble (retour de bmarty : « le son n'est pas bon »). | P1 | 2 | Terminé (sprint 7, v0.54.1) dans l'émulateur ; son validé à l'oreille par bmarty le 2026-12-28 ; carte non essayée |
| US-035 | Sauvegarder et charger une partie. | P3 | 3 | À faire |
