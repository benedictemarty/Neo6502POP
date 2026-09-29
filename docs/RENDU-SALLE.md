# Rendu statique d'une salle (SURE d'origine)

Implémentation de référence : `tools/popdata/room.py` ; outil : `tools/room2png.py NIVEAU [SALLE…]`.
Références : `FRAMEADV.S` (SURE et routines draw*), `GRAFIX.S` (DRAWALL, listes), `HIRES.S` (FASTLAY, FASTMASK, LAY), `CTRLSUBS.S` (GETSCRNS).
Toutes les tables (BGDATA, TABLES, GAMEBG, MISC) et les constantes sont lues dans les binaires traduits (`popdata.asmbin`).

## Déroulement
1. L'écran est effacé à l'octet `$80` (CLS), c'est-à-dire en noir.
2. SURE remplit trois listes : **bg** (`addback`), **mid** (bulles des fioles) et **fore** (`drawfrnt`, lame du hachoir). DRAWALL les dessine ensuite dans cet ordre.
3. Les rangées sont parcourues **de bas en haut** (2, 1, 0), puis vient la rangée du dessus, prise dans la rangée 2 de la salle au-dessus. Chaque rangée va de la colonne 0 à la colonne 9.
4. Chaque bloc fait 4 octets (28 px) de large. `Dy` vaut `BlockBot[rangée+1]` (65, 128 ou 191) et `Ay` vaut `Dy − 3`. `YCO` désigne la ligne du **bas** de l'image.
5. Pour chaque bloc, on dessine dans l'ordre : C, C spécial (porte en dessous), B, B spécial (porte, pics, dalle branlante, torche, sortie), D, D spécial, A, A spécial (pics, hachoir, fiole, épée), puis le premier plan.
6. Les voisins interviennent : le bloc précédent (`PRECED`, qui est la colonne 9 de la salle de gauche pour la colonne 0), et le bloc « en dessous à gauche » (`BELOW`, pris dans la salle du dessous ou dans la salle en dessous à gauche).
7. Les listes rejettent une image dont `YCO` vaut 192 ou plus, calculé modulo 256.
8. Différences donjon/palais :
   - `bstripe`, la frise du palais ;
   - le premier plan de `posts` : STA au donjon, masque puis OR au palais ;
   - les tables d'images `BGTAB*.DUN` ou `BGTAB*.PAL`.
9. L'état initial vient de SETINITIALS : une porte prend la valeur `initsettings`, une dalle branlante vaut 0, une fiole vaut `spec << 5`.

## Validation
- Les 360 salles des 15 niveaux se rendent. Le maximum observé est de 164 entrées bg pour 199 permises, et de 30 entrées fore pour 99 permises. Aucune image n'est manquante et il n'y a aucun débordement horizontal.
- L'examen visuel des planches du niveau 1 (donjon) et du niveau 4 (palais) est conforme à l'aspect du jeu : briques, torches, portes, arches, frises, fenêtres, fioles et sorties. **Aucune capture de référence** du jeu Apple II n'a été comparée automatiquement.
- Des empreintes de l'écran simulé servent de non-régression (`tests/test_room.py`).

## Sur Neo6502 (étape 2)
Le code 6502 d'origine traduit (`FRAMEADV.sure`) tourne dans l'émulateur Trinity et produit **les mêmes listes** que cette référence. L'écran dessiné par le blitter est identique au pixel près au rendu attendu. Voir l'ADR-002, section « Rendu d'une salle avec le code d'origine », et `tests/test_roomtest.py`.

## Cas non traités ou incertains
- `DrawGateBF?`, le devant d'une porte, dépend de la position du prince : il est ignoré.
- Des valeurs périmées sont reproduites telles quelles : `state` quand il n'y a pas de salle au-dessus, `spreced` en colonne 0 de la rangée du dessus, et `SBELOW` sans salle en dessous.
- Une torche dont l'état dépasse 17 est ignorée, car l'original dessine alors une image périmée. Ce cas n'apparaît dans aucun niveau.
