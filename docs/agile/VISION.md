# Vision produit

## Pour qui
Les amateurs de rétro-informatique qui possèdent un Neo6502 (ou un émulateur) et veulent jouer au Prince of Persia original.

## Quoi
Un portage du Prince of Persia Apple II qui garde la logique de jeu d'origine (déplacements, combats, niveaux, pièges) et remplace les couches liées au matériel Apple II par des appels à l'API du Neo6502 : graphismes, son, entrées et chargement des fichiers.

## Principes
1. **Fidélité** : le comportement doit rester celui de la version Apple II. La logique d'origine est réutilisée autant que possible, pas réécrite.
2. **Couche d'abstraction** : tout ce qui dépend du matériel est isolé dans un module `hal` spécifique au Neo6502.
3. **Données converties par outils** : les niveaux, images et sons d'origine sont transformés par des scripts reproductibles et testés.
4. **Incréments jouables** : chaque sprint livre quelque chose de visible ou de testable.

## Hors périmètre (pour l'instant)
- La protection de copie et les routines disque RW18.
- L'éditeur de niveaux d'origine.
- Toute nouveauté de gameplay.
