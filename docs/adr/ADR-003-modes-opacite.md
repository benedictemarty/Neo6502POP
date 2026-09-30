# ADR-003 : Traduction des modes d'opacité

- **Statut** : Accepté (validé par modèle et tests ; pas encore exécuté sur la cible)
- **Date** : 2026-09-29

## Contexte
Le moteur hires d'origine dessine chaque image selon `OPACITY` (`HIRES.S:164-170`) :

| Mode | Opération Apple | Usages relevés |
|---|---|---|
| 0 AND | écran ← écran ET image | masques de décor `maska`=3 et `maskb`=4 (BGTAB1), `gatecmask`=13 et `doormask`=109 (BGTAB1, portes et sorties), `blank`=$8C de la jauge (BGTAB2 n° 12), masques de la princesse `pmaski` 44 et 34 (CHTAB6) |
| 1 ORA | écran ← écran OU image | décor, objets, messages |
| 2 STA | écran ← image | pièces de décor, écrans |
| 3 XOR spécial | écran ← (écran OU image) XOR (image décalée d'1 pixel à droite) | ombre du prince (`DrawEored`), étoiles |
| 4 masque | écran ← (écran ET halo) OU image | personnages (`DrawNormal`, `DrawShifted`), premier plan (`maddfore`) |

Le halo du mode 4 est donné par `MASKTAB` (`HRTABLES.S`). Vérifié ✔ par test : c'est la **dilatation d'un pixel, limitée à l'octet** de 7 pixels.

Le blitter (API 12,3) ne sait faire que `copy`, `copymasked` et `solidmasked`. Il n'a ni ET, ni OU, ni XOR logiques.

## Décision
Chaque mode devient une suite d'appels `solidmasked` (écrire une valeur là où le bitmap source vaut 1) :

| Mode | Blits | Traduction | Fidélité |
|---|---|---|---|
| ORA | 1 | image → couleur | exacte |
| STA | 2 | rectangle plein → noir (ligne de `$FF` et pas nul), puis image → couleur | exacte |
| AND | 1 | image **inversée** → noir | exacte |
| masque | 3 | image décalée de −1 et de +1 → noir, puis image → couleur | noircit un peu plus que l'original, voir ci-dessous |
| XOR | 2 | image → noir, puis variante **contour** (`image XOR décalage`) → couleur | exacte sur fond noir, voir ci-dessous |

Variantes précalculées dans les banques de flash :
- **inversée** : seulement pour les 14 images tracées en AND, en versions normale et retournée. `gatecmask` et `doormask` ont été ajoutées le 2026-09-29, après leur découverte par le test de rendu sur Neo6502. Un test vérifie désormais que toutes les images tracées en AND dans les 360 salles ont leur version inversée ;
- **contour** : pour toutes les images du prince (CHTAB1, 2, 3, 5), en versions normale et retournée. Pour une image retournée, le contour est calculé **après** le retournement, car `MLayXOR` décale lui aussi vers la droite de l'écran.

Bilan : tout le jeu tient dans **28 banques sur 32** (98 % de remplissage).

`DrawShifted` (garde décalé d'un pixel) servait uniquement à changer la couleur d'artefact NTSC. Sur Neo6502, il devient un **choix de couleur** de palette, sans décalage.

## Écarts assumés (vérifiés par tests)
- **Masque** : l'original limite le halo à l'octet ; le Neo6502 dilate sur toute la ligne. Seuls des pixels voisins de l'image, à une frontière d'octet ou au bord de l'image, sont noircis **en plus**. Le liseré noir autour du personnage devient régulier.
- **XOR** : identique sur fond noir. Sur fond allumé, seuls les pixels juste à droite d'un bord droit de l'image diffèrent (l'original les éteint, le Neo6502 les allume). Cela ne concerne que l'ombre, dessinée sur le décor.

## Conséquences
- Coût : au plus 3 blits par personnage et par trame, à confronter aux mesures de `BLITBENCH` sur la carte.
- Le modèle de référence et sa traduction sont dans `tools/popdata/opacity.py`, et comparés sur des images et des fonds aléatoires (`tests/test_opacity.py`).

## Précision (2026-09-30) : le masque dépend de la liste
- Liste **fore** : `FASTMASK` (GRAFIX `DRAWFORE`) applique **seulement** le halo noir. L'image est une entrée ORA séparée (`maddfore`).
- Liste **mid** : `LayMask` (`HIRES.S:833`) applique le halo **puis** l'image, dans le même appel.

La traduction « halo à x−1, x+1, x » vaut pour les deux. Dans la liste mid, un blit de l'image en couleur s'y ajoute. La HAL et la référence Python appliquaient d'abord la règle de fore partout : le défaut a été vu à l'œil lors du premier affichage du prince, qui n'apparaissait que par son liseré.
