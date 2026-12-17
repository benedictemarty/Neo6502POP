# Sprint 6 : Couche matérielle (HAL) intégrée au code d'origine

- **Date de début** : 2026-09-30
- **Objectif** : remplacer les routines matérielles Apple par la HAL Neo6502, sans modifier le source d'origine, et préparer l'animation.
- **Statut** : en cours

## Engagement
| Story | Pts | Résultat |
|---|---|---|
| US-040 : HAL drawall et boucle SURE/FAST | 8 | ◐ `hal_drawall` branché par correction binaire de GRAFIX, retournement à la volée (v0.10.0) ; reste FAST, peel, obj, msg, contours XOR |

## Revue (enchaînement des trames, v0.12.0, 2026-12-13)
- `hal_drawall` restaure le fond sous le prince puis le redessine ; liste `wipe` ajoutée (non exercée par les tests).
- Le code d'origine anime la chute puis la réception (trames 103 à 109) sur 24 images, écran exact au pixel près (émulateur).
- Contrôle négatif : sans restauration, 707 pixels faux sur 6 images.
- Reste : commandes du joueur (`ctrlplayer`), messages, contours XOR, essai sur la carte.

## Revue (commandes du joueur, v0.13.0, 2026-12-13)
- Le prince court, saute, se baisse et change de salle (1 vers 2), piloté par le `ctrlplayer` d'origine (émulateur).
- L'écran mis à jour trame par trame est identique à un redessin complet, herse en mouvement comprise.
- Manque : gardes (CHTAB4), épée (CHTAB5), son, messages et redémarrage après la mort, couleurs.
- Non vérifié : touches réelles, carte Neo6502, cadence réelle.

## Notes
- Correction binaire vérifiée (`patches.py`) : on n'écrit que sur un `jmp` d'origine.
- Retournement fidèle à `MLAY`. Une entrée synthétique est retournée par le 6502 et comparée au pixel près à la référence, qui gère désormais `MLAY`.
- La carte était prise par NeoShock : tout est validé dans l'émulateur uniquement.

## Revue (prince affiché, v0.11.0)
- Le code d'origine (`startkid`, `addchars`, `fast`) positionne le prince et le transfère dans la liste mid. La HAL le dessine depuis CHTAB2, en mémoire graphique : trame 102, retournée, masquée, écran exact au pixel près.
- Chargés à leurs adresses d'origine : TOPCTRL, FRAMEDEF, SEQTABLE, CTRL, COLL, AUTO, SPECIALK, SUBS, MOVER. MISC est remplacé par des `rts` : il chevauche le noyau.
- Défaut trouvé à l'œil : le sens du mode masque diffère entre la liste mid (`LayMask`) et la liste fore (`FASTMASK`). Corrigé dans la HAL et dans la référence, et documenté dans l'ADR-003.
- Rétrospective : une référence écrite par moi-même peut partager mes erreurs d'interprétation. Le contrôle visuel reste indispensable, et la référence doit s'appuyer sur le code d'origine commenté.

## Revue (défaut à l'escalade, v0.13.2, 2026-12-13)
- Signalé au premier essai avec de vraies touches, dans l'émulateur : le prince disparaît en grimpant.
- Cause : journal et enregistrements écrits par-dessus les index d'images de la HAL.
- Rétrospective : les tests ne grimpaient jamais, et la limite `HAL_LIMIT` ne connaissait pas le journal. Un test d'escalade vérifie désormais les index en mémoire.
- À vérifier contre le jeu d'origine : le prince est presque entièrement masqué par le pilier pendant la première partie de la montée.

## Revue (US-042 : mort et redémarrage, v0.14.0, 2026-12-13)
- Une chute moyenne retire un point, une grande chute tue ; un appui sur le bouton recharge le niveau.
- Découverte : le prince ne pouvait pas mourir, `DECSTR` faisant partie du module MISC non chargé.
- Rétrospective : `$5E00` semblait libre et ne l'était pas ; un test de l'invite trop faible laissait passer une chaîne vide. Les zones de code sont désormais comparées en mémoire après exécution.
- Non vérifié : mort sur les pics, touches réelles, carte.

## Revue (US-043 : jauge de vie, v0.15.0, 2026-12-13)
- La HAL dessine la liste `msg` ; `DRAWKIDMETER` d'origine est utilisé tel quel.
- Tests : 3 points au départ, 2 après une chute moyenne, 0 à la mort, 3 après redémarrage, clignotement à 1 point ; écran comparé à une référence Python de la jauge.
- Défaut trouvé et corrigé : le banc de test pouvait dépasser `$6400` et écraser l'entrée de la HAL sans que la construction échoue (garde-fou placé avant les dernières variables). `level_start` déplacé en `$F9C0`.
- Non vérifié : la carte réelle.

## Retour d'essai (v0.15.1, 2026-12-13)
- Jauge illisible (rayures blanches sur sol blanc) : dessinée en orange plein. La v0.15.0 était validée par comparaison de pixels, sans contrôle de lisibilité.
- Torches éteintes dans la salle de départ et après une mort : le démarrage passe par `PrepCut`, comme `FirstFrame` d'origine.
- Vérifié, pas un défaut : le prince disparaît derrière le pilier de la salle de départ (case 3, étage du milieu) parce que l'original dessine la colonne avant des pilotis en mode opaque dans le donjon (`FRAMEADV.S`, lignes 803-804), sur 21 × 59 pixels. À cet endroit, « haut » fait sauter contre le plafond ; la prise est une case à gauche, face à droite.

## Préparation des gardes (v0.15.2, 2026-12-13)
- Niveau 1 : épée en salle 15, gardes en salles 3 et 21.
- Mémoire : CHTAB4.GD demande 5134 octets ; libres : environ 3 Ko en RAM (après ce changement) et 3,5 Ko en mémoire graphique. La table devra être répartie entre les deux.
- À établir : quelles autres tables d'images le combat exige.

## Mémoire du combat (v0.15.3, 2026-12-13)
- Le combat demande deux tables : CHTAB4.GD (garde, 5135 octets) et 19 images de CHTAB5 (prince l'épée à la main, images 150 à 179, 3277 octets). Les lames sont dans CHTAB3, déjà chargée.
- Index à 5 octets par image avec la page de la source ; tampon de relecture déplacé ; HAL jusqu'à `$7C06`.

## Revue (US-044 : images de combat, v0.15.4, 2026-12-13)
- 51 images chargées, contrôlées une à une en mémoire après une chute et des changements de salle. Aucune n'est encore affichée : le garde n'est pas activé.
- Restes : 9 octets en mémoire graphique, 7 octets après CHTAB3, 338 octets entre la HAL et les images.
- Risque : le code du garde et de l'épée devra trouver sa place (bloc `$F9C0`, zone SOUND `$EA0C-$EDFF`, marge de la HAL), à vérifier zone par zone.

## Revue (US-045 : l'épée, v0.16.0, 2026-12-13)
- Ramassage joué par le code d'origine depuis les deux côtés de la salle 15 ; contrôle visuel : épée au sol, brandie, rengainée, puis case vide.
- Éclairs blancs (épée) et rouge (blessure) par la palette.
- Non vérifié : le trajet du joueur depuis le départ jusqu'à la salle 15 ; la carte réelle.
- Trouvé : boire une fiole affiche un prince invisible (US-046, défaut antérieur).
- Place restante : 217 octets dans le bloc `$F9C0`, 35 après MISC, 334 dans le banc de test.

## Revue (US-047 : gardes et combat, v0.17.0, 2026-12-14)
- Gardes des salles 3 et 21 joués par le code d'origine ; le prince peut tuer, être tué ou fuir.
- Contrôles : écran identique à la référence (hors pointe des flammes), aucune erreur de la HAL, combats reproductibles d'un essai à l'autre.
- Trouvé en route : postures 180-210 absentes, tampon des fonds trop petit, largeur non multiple de 8 à la restauration.
- L'émulateur ne se ferme pas toujours à la fin du programme (une fois sur une trentaine, cause inconnue) ; c'est probablement l'échec non identifié d'une suite de la v0.15.x, sans certitude.
- Non vérifié : la carte réelle, la vitesse du jeu pendant un combat, le trajet à pied jusqu'aux salles 3, 15 et 21.

## Retour d'essai (v0.17.1, 2026-12-14)
- Signalé : zone noire en hauteur pendant un saut. Cause retenue : le rectangle noir dessiné avant la restauration du fond. Les comparaisons d'écran, faites en fin de trame, ne pouvaient pas le voir.
- À confirmer par un essai à l'écran.

## Retour d'essai (v0.17.2, 2026-12-14)
- Signalé (capture) : le prince dessiné par-dessus le mur, dos au mur. Reproduit : 33 trames sur 112 d'un balayage ; aucune après correction.
- Cause : appel à `HIRES`, absent, depuis la v0.12.0. Les tests comparaient l'écran à des listes produites par le même code : ils ne pouvaient pas voir une découpe fausse.
- Marge mémoire restante : 87 octets entre la HAL et les images. La prochaine fonction devra d'abord libérer de la place.

## Revue (US-046 : les potions, v0.18.0, 2026-12-14)
- Routine d'origine ; contrôles : fiole bue depuis les deux côtés (1 point de vie rendu), grande potion forcée par un essai (vie maximale 4, éclairs orange), aucune erreur de la HAL.
- Non vérifié : le trajet du joueur jusqu'aux fioles (salles 5, 14, 17, 22) ; la carte réelle ; les types 3 et 5 (aucun au niveau 1).

## Revue (US-049 : fin de niveau, v0.19.0, 2026-12-16)
- Critères : la sortie ouverte mène au niveau 2 ; fermée, rien ne se passe ; la porte d'entrée du niveau 2 se referme ; la sortie du niveau 2 le recommence.
- Aucune mémoire d'images supplémentaire : la montée utilise `CHTAB1`. La HAL n'est pas modifiée.
- Contrôle visuel : montée découpée par le cadre de la porte, arrivée devant la porte close.
- Non vérifié : le trajet à pied jusqu'à la dalle et à la sortie (les essais déplacent le départ et ouvrent la porte), la carte réelle.

## Revue (US-051 : images par niveau, v0.20.0, 2026-12-17)
- Critères : le jeu présent au lancement est remplacé depuis la clé quand le niveau en demande un autre ; le combat s'affiche alors comme la référence ; le passage au niveau 3 (autorisé par l'essai) charge le squelette.
- Contrôle en mémoire des zones RAM et de l'index ; la mémoire graphique n'est contrôlée que par l'affichage du garde. Les images du squelette ne sont encore jamais affichées.
- Bloc haut plein à l'octet près (découvert par la suite : 3 essais ne s'assemblaient plus) ; déplacé en `$F990`.
- La fenêtre de l'émulateur prenait le focus pendant les tests : pilote vidéo factice dans `conftest.py`.
- Non vérifié : la carte réelle, dont la durée de chargement des fichiers (jusqu'à 32 Ko).

## Revue (US-052 : niveau 3 sans squelette, v0.21.0, 2026-12-17)
- Critères : la lame tue ; le point de reprise est posé, respecté à la mort et retire la dalle ; la sortie fonctionne ; aucune erreur de la HAL.
- Lames : écran conforme à la référence et au redessin complet (hors pointe des flammes).
- Les essais du point de reprise remplacent des cases (sol sur le gouffre, grille retirée) : le saut avec rattrapage qu'exige le vrai trajet n'a pas pu être scripté.
- Non vérifié : le niveau 3 à pied, la lisibilité des mâchoires des lames en jeu, la carte réelle.

## Revue (US-053 : squelette, v0.22.0, 2026-12-17)
- Critères : le tas d'os se relève seulement si la sortie est ouverte ; le squelette attaque ; sa force ne baisse pas ; aucune erreur de la HAL ; écran conforme (hors flammes et invite).
- `OppStrength` inchangée ne prouve pas à elle seule qu'un coup a porté : l'invincibilité repose sur le code d'origine.
- Les essais ouvrent la sortie et déplacent le départ. Non vérifié : le trajet de la dalle (salle 6) à la salle 1, la chute du squelette et ses suites, la carte réelle.

## Revue (US-054 : palais, v0.23.0, 2026-12-17)
- Critères : la sortie du niveau 3 charge le palais ; les quatre gardes apparaissent sans erreur de la HAL ; les zones d'images sont intactes après la partie ; l'écran est conforme (hors pointe des flammes).
- La pointe des flammes (US-048) remonte de deux lignes de plus au palais.
- Images du garde reprises pour le jeu `chset` 2, sans certitude.
- Non vérifié : le niveau à pied, les arches en mouvement, la carte réelle. Sans miroir, je ne sais pas si la sortie reste atteignable.

## Revue (US-055 : miroir et ombre, v0.24.0, 2026-12-17)
- Critères : le miroir apparaît quand la dalle ouvre la sortie ; le reflet s'affiche ; le saut avec élan libère l'ombre, dessinée en contours ; aucune erreur de la HAL ; écran conforme (hors flammes et jauge clignotante).
- L'ADR-003 prévoyait des contours précalculés en flash : ils sont calculés à la volée (ADR-004).
- Les essais posent le miroir ou ouvrent la sortie depuis la salle 4. Non vérifié : le niveau à pied, la carte réelle.

## Revue (US-056 : code par niveau sur la clé, v0.25.0, 2026-12-17)
- Critères : le fichier du niveau est en mémoire après le chargement, y compris au passage 2 → 3 ; suite complète réussie.
- Gain mesuré : 129 octets au palais (de 100 à 229). Il est modeste, car seuls le réveil du squelette et le reflet sont découpables ; l'intérêt est que les prochains niveaux n'ajoutent que ce qui dépasse la plus grande fenêtre.
- Banques Trinity écartées : elles écrivent en flash (ADR-004).
- Non vérifié sur la carte.
