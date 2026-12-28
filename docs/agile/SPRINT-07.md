# Sprint 7 : la mémoire

Objectif : retrouver de la marge avant le niveau 5 (carte unique, audit, séparation des essais, index, chargement, mesures).

## Revue (US-057, v0.26.0, 2026-12-17)
- Marges au départ (octets) : HAL 1 343 / 2 180 / 229 selon le jeu ; mémoire graphique 57 / 34 / 1 ; programme 164 ; bloc haut 8.

## Revue (US-058, v0.27.0, 2026-12-17)
- Toute la suite passe avec la mémoire non chargée remplie d'un motif. Marges : HAL 1 995 / 2 832 / 881 octets.
- L'audit ne voit ni les lectures sans écriture ni les salles que les essais ne visitent pas.
- Essayé puis abandonné : source des rectangles au format « bits » (le blitter arrondit la largeur à 8).

## Revue (US-059, v0.28.0, 2026-12-17)
- Marges : HAL 3 034 / 3 805 / 1 930 octets ; programme principal 455 ; bloc haut 8.

## Revue (US-060 bis, v0.29.0, 2026-12-17)
- Marges : HAL 3 457 / 4 228 / 2 353 octets. Le format à 3 octets envisagé est abandonné : il ne rapportait qu'environ 150 octets de plus.

## Revue (US-061, v0.30.0, 2026-12-17)
- Essayé dans l'émulateur seulement ; la mesure sur la carte reste à faire. La durée d'une trame de jeu n'est pas mesurée par ce banc.

## Revue (US-062, v0.31.0, 2026-12-17)
- Le code d'origine a suffi. Non vérifié : le niveau à pied, la carte réelle, la sortie du niveau 5.
- Limite des essais : les bulles d'une fiole peuvent avoir une trame d'écart avec la référence.

## Revue (US-063, v0.32.0, 2026-12-17)
- 342 tests passent dans l'émulateur. Rien n'a encore été essayé sur la carte.

## Revue (US-064, v0.33.0, 2026-12-17)
- Le jeu affiche la salle de départ sur la carte (Trinity 0.16.119). Touches, vitesse et changement de salle non essayés.
- `3,2` coûte environ 70 ms par fichier, `3,27` sur fichier ouvert 12 à 15 ms : l'étape 6 du plan est justifiée.

## Revue (US-065, v0.34.0, 2026-12-17)
- 344 tests passent dans l'émulateur. Gain sur la carte non mesuré. Bloc haut : 7 octets libres.

## Revue (US-066, v0.35.0, 2026-12-17)
- Sur la carte : 511 ms avec sept fichiers, 293 ms avec un seul ; niveau 3 atteint, écran identique à l'émulateur sous la ligne 40.

## Revue (US-067, v0.36.0, 2026-12-17)
- Marges du jeu : programme principal 377 octets, bloc haut 165 (7 avant). Rien de changé à l'écran ; non essayé sur la carte.

## Revue (US-068, v0.37.0, 2026-12-17)
- Sur la carte : 20 à 30 ms pour 432 octets, 90 à 100 ms pour 41 Ko ; RAM, mémoire graphique et fichier ouvert conservés.

## Revue (US-069, v0.38.0, 2026-12-17)
- `POP.BNK` : table de 18 décalages, groupes de niveaux et de jeux d'images, ouvert au premier chargement et laissé ouvert.
- Un seul chargeur à la place de trois. Marges : programme principal 384 octets, bloc haut 219.
- Essais : 355 réussis dans l'émulateur. Pas essayé sur la carte ; temps de chargement non mesuré.

## Revue (US-070, v0.39.0, 2026-12-17)
- Niveau 6 jouable ; la vérification de chute de `NextFrame`, absente de la boucle du portage, est reportée.
- Le niveau 7 n'est pas porté : la chute fait recommencer le niveau 6.
- Essais : 362 réussis dans l'émulateur. Franchissement du vrai gouffre non couvert. Pas essayé sur la carte.

## Revue (US-071, v0.39.1, 2026-12-17)
- Paquet carte complet ; l'essai compare désormais chaque fichier lu par le jeu au paquet.
- Essais : 362 réussis dans l'émulateur.

## Revue (US-072, v0.40.0, 2026-12-17)
- Niveau 7 jouable. Trois défauts antérieurs trouvés et corrigés (US-073, US-074, apesanteur).
- Essais : 365 réussis dans l'émulateur. Pas déposé sur la carte.

## Revue (US-075, v0.41.0, 2026-12-18)
Niveau 8 porté (MOUSERESCUE). 368 tests passent. Non essayé sur la carte. Limite connue : 5 pixels restent au bord de la grille de la salle 16 en rendu incrémental, cause non établie.

## Revue (US-076, v0.42.0, 2026-12-18)
Niveau 9 porté. 370 tests passent. Non essayé sur la carte. Retournement d'écran à porter (US-077).

## Revue (US-077, v0.43.0, 2026-12-18)
Retournement porté (calc_vaddr de la HAL, redrawflg). 371 tests passent. Retours à l'endroit à la mort et au chargement non couverts. Non essayé sur la carte.

## Revue (US-078, v0.44.0, 2026-12-18)
Aucun code propre. 373 tests passent. Au niveau 10, la référence Python omet des pixels : l'essai compare au redessin complet. Non essayé sur la carte.

## Revue (US-079, v0.45.0, 2026-12-18)
Code d'origine repris pour le combat et la fusion ; seule la sortie par la salle 23 est ajoutée à la boucle. 378 essais (377 sur la suite complète, puis l'essai du vol de l'épée corrigé et rejoué avec les autres essais du niveau 12). Non couverts : pont invisible et trajet complet à pied.

## Revue (US-081, v0.46.0, 2026-12-18)
Code d'origine repris tel quel ; seuls le jeu d'images et la liste des niveaux jouables changent dans le jeu. 381 essais passés. Non couvert : le trajet à pied jusqu'au vizir puis à la sortie.

## Revue (US-082, v0.47.0, 2026-12-18)
Interception avant PrepCut, qui appelait YouWin vers des modules absents. 384 essais passés. Non couvert : le trajet à pied à travers le niveau 14.

## Revue (US-080, v0.47.1, 2026-12-18)
Cause trouvée en copiant les rectangles du blit au moment de l'échec : `px = -1` (halo du masque) ajouté sans signe. Correctif de 3 lignes dans `calc_vaddr` ; la marge du programme principal est inchangée.

## Revue (US-083, v0.48.0, 2026-12-18)
Limite de temps portée : `KEEPTIME` et `SHOWTIME` d'origine appelés par la boucle, message de temps en texte, défaite à zéro. Les messages de temps s'ajoutent un à un (un par message, comme à l'origine) : un saut d'horloge les met en file. Mémoire : programme principal 103 octets libres, bloc haut 34.

## Revue (US-013 et US-022, v0.49.0, 2026-12-18)
Effets sonores portés : la HAL met en file les tons sur le synthétiseur ; fréquence calculée d'après les cycles de la boucle `tone` de l'Apple II. À l'oreille sur la carte : non vérifié. Pas de musique (`CUESONG`).

## Revue (US-009, première étape, v0.50.0, 2026-12-18)
Teinte par liste : décor bleu (donjon) ou orange (palais), personnages blancs. Aucun coût de mémoire graphique (la mémoire du jeu 6 est pleine) : une couleur par appel de blit. Les motifs de l'original (trame bleu/blanc ou orange/blanc) ne sont pas reproduits : il faudrait un plan par couleur, donc de la mémoire graphique (ADR-002). Les essais comparent l'écran en noir et blanc : ils ne vérifient pas les couleurs.

## Revue (couleurs des personnages, v0.51.0, 2026-12-18)
Retour de bmarty (captures) : décor brun, torches et personnages mal colorés. Cause du décor : palette et son appelés avec A et X inversés. Personnages : plan blanc et plan orange calculés à chaque blit. Leçon : un essai qui ne compte que les appels ne prouve pas que le firmware les a pris ; vérifier à l'écran ou à l'oreille.

## Revue (US-085, v0.51.3, 2026-12-27)
Deux appels de l'original manquaient à la boucle : `addsfx` et `rnd`. Le test de comparaison avec `TOPCTRL.S` n'en trouve pas d'autre, hors absences déclarées. Programme principal : 135 octets libres (141 avant). Non écouté, non déposé sur la carte.
Le hasard change à chaque trame, donc les essais aussi : deux duels ont une nouvelle suite de touches, et la pointe des flammes (US-048) laisse plus souvent des pixels, jusqu'à la ligne 4 de l'étage. La tolérance des essais est étendue à ces lignes, aux seules colonnes des torches ; un redessin complet reste exact. 414 essais passés dans l'émulateur.

## Revue (US-088, US-093, v0.52.0, 2026-12-27)
Pause et sortie dans la HAL ; programme principal : 120 octets libres. README et backlog remis à jour. `memory.dump` retiré du dépôt. Zone du code des essais décalée en `$7E00`. 417 essais passés dans l'émulateur. Retour à NeoDOS non essayé sur la carte.

## Revue (US-094 à US-100, v0.53.0, 2026-12-27)
Demande de bmarty : écran titre en image, menu, réglage des touches et du volume, musique orientale, prince qui court à travers l'écran, dans un exécutable à part. `POP.NEO` devient le titre et charge le jeu, `JEU.NEO`. La HAL perd au plus 152 octets (984 libres au minimum), le programme principal 5 (115 libres). Réglages en deux sous-menus, volume et touches (retour de bmarty pendant l'essai). Essais avec de vraies frappes : menu, volume, cinq touches, échange, fichier abîmé, retour au titre. Non vérifié : la musique à l'oreille et tout le reste sur la carte. 433 essais passés dans l'émulateur.

## Revue (US-034, v0.54.0, 2026-12-27)
Demande de bmarty : mettre le projet au niveau d'OricPOP, en commençant par les textes et les scènes de l'histoire. Programme à part, `SCENE.NEO`, fichiers lus au fil de l'eau, état du jeu confié puis repris. Le relevé des scènes est identique image par image à celui d'OricPOP (comparaison faite une fois, sur huit cas), obtenu par un autre simulateur. Défauts trouvés par les essais : reprise au niveau 1 au lieu du suivant, notes décalées faute de silences, scène passée par une touche encore tenue. Programme principal : 102 octets libres, bloc haut : 12. Restent : airs pendant le jeu (US-101), bruitages fidèles (US-102), carte (US-087). 471 essais passés dans l'émulateur.

## Revue (US-103, v0.54.1, 2026-12-27)
Retour de bmarty : « le son n'est pas bon », sur l'écran titre. Cause trouvée : le firmware joue chaque ton 10 à 20 ms de plus que demandé, et les voix, qui n'ont pas le même nombre de tons, se décalaient (2,7 s entre mélodie et basse par tour). Durées demandées corrigées pour le titre, les scènes et les bruitages. Leçon : les essais comparaient les durées écrites, pas les durées jouées. Validé à l'oreille par bmarty dans l'émulateur le 2026-12-28 (« le son est bon ») ; reste : la carte. Cadence du son de l'émulateur (60 Hz au lieu de 50) : corrigée le même jour dans Trinity 0.16.121 (T-171).
