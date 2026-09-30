# Formats de données produits pour le Neo6502

## Images : `tools/imgtab2neo.py`

Entrée : les tables hires d'origine `IMG.*` (format décrit dans `docs/ANALYSE.md`).

### Une image convertie
| Propriété | Valeur |
|---|---|
| Profondeur | 1 bit par pixel, correspond au format source 2 du blitter (API 12,3) |
| Ordre des bits | bit 7 = pixel de gauche, comme dans le firmware (`copy_BitsTo*`, `blitter.cpp`) |
| Largeur | 7 × largeur Apple en pixels. Le bit de palette (bit 7 Apple) est ignoré |
| Stride | ⌈largeur / 8⌉ octets par ligne |
| Ordre des lignes | de haut en bas (l'ordre d'origine, de bas en haut, est inversé) |
| Miroir | version retournée horizontalement, précalculée pour les tables `CHTAB*` (personnages) |
| Variantes | `inverted` (images tracées en AND) et `eor` (contour pour l'ombre, images du prince) : voir ADR-003 |

### Banques (historique : versions 0.3 à 0.8)
> Depuis l'ADR-004, les images ne vont plus en flash : elles sont regroupées dans des fichiers de 32 Ko au plus (`neogfx.build(..., bank_size=GFX_SIZE, max_banks=1)`), chargés en mémoire graphique (page `$90`). Le placement suit la même règle, avec une seule zone.

- Banques de **8192 octets** (`bankNN.bin`), destinées aux banques de flash Trinity `$A0`-`$BF`, soit 32 au maximum.
- Une image ne chevauche **jamais** deux banques.
- Placement : tri par taille décroissante, puis première banque qui a la place.

Résultats mesurés :

| Ensemble | Images | Banques | Remplissage |
|---|---|---|---|
| Tout le jeu (16 tables, avec miroirs) | 1559 | 21 | 96 % |
| Tout le jeu, avec les variantes de l'ADR-003 | 2095 | 28 | 98 % |
| Niveau 1 (kid, garde, donjon) | 758 | 10 | 97 % |

### Index
- `index.json` : pour chaque (table, image, miroir, variante), donne `bank`, `offset`, `width`, `height` et `stride`.
- `gfxindex.inc` : le même index en source 64tass. Pour chaque table, un symbole `<TABLE>[_INV|_EOR][_M]_INDEX` pointe sur des entrées de 6 octets : banque, offset sur 16 bits, largeur, hauteur, stride. L'entrée *n* correspond à l'image *n* + 1.

### Utilisation avec le blitter
Le blitter traite une source 1 bit par groupes de 8 pixels : il faut passer la **largeur = stride × 8** (validé dans l'émulateur, ADR-002).

### Limites connues
- Pas de couleur : les couleurs d'artefact du décor seront traitées séparément (ADR-002, question ouverte).
- Les modes d'opacité sont traduits en suites de blits (ADR-003). Aucun moteur de rendu ne les exécute encore sur la cible.

## Code : `tools/merlin2tass.py`
Traduit un module Merlin en source 64tass (`build/asm/MODULE.asm`). Avec `--assemble`, il produit aussi `MODULE.bin`, `MODULE.lst` et `MODULE.sym`.
- Les symboles `MODULE_START` et `MODULE_END` bornent le module.
- Les écarts de syntaxe traités sont documentés dans l'en-tête du script et dans ADR-001.
