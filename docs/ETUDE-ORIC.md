# Étude de faisabilité : une version Oric avec une LOCI

Date : 2026-12-18. Statut : **étude seulement**, aucun code. Question posée par bmarty : peut-on faire une version Oric en gardant la même gestion de la mémoire (données chargées à la demande depuis un support de masse) mais avec une LOCI ?

Dans ce document, « **connu** » veut dire vérifié dans ce dépôt ; « **à vérifier** » veut dire connaissance générale de l'Oric, à confirmer sur la documentation ou la machine ; « **inconnu** » veut dire que je n'ai pas l'information.

## 1. Ce que l'on sait de la LOCI

- Carte pour le port d'extension de l'Oric-1 et de l'Atmos. Elle émule des ROM, des disquettes et des cassettes, et gère des périphériques USB simples (souris, clavier, manettes). Source : la fiche du produit chez 8bitclub (Tindie).
- **Inconnu** : si un programme Oric peut lire des **fichiers** du support USB (comme `3,4` / `3,6` / `3,8` sur le Neo6502), ou s'il ne voit que des images de disquette (secteurs) ou de ROM. C'est la question qui décide du reste de l'étude.
- **Inconnu** : si la LOCI fournit de la RAM en plus (par exemple à la place de la ROM de l'Oric), et comment on la sélectionne.
- **Inconnu** : la vitesse d'une lecture, et si un émulateur Oric simule la LOCI (pour les essais automatiques).

## 2. Ce qui se réutilise du portage Neo6502

| Élément | Réutilisable | Remarque |
|---|---|---|
| Code d'origine (34 490 octets assemblés, 17 modules) | oui, tel quel | Le processeur est un 6502 à 1 MHz comme l'Apple II : la vitesse de jeu d'origine est retrouvée sans pacing artificiel |
| Outils `merlin2tass.py`, `memmap.py`, tests de données | oui | Chaîne 64tass inchangée |
| Niveaux et tables décodés | oui | Format indépendant de la machine |
| Découpage en groupes chargés à la demande (`POP.BNK`) | le principe | Dépend de la question 1 sur les fichiers |
| Table des sons (20 effets, hauteur et durée) | oui | À convertir pour le circuit sonore de l'Oric (AY-3-8912, à vérifier) |
| HAL (`src/hal/hal.asm`) | **non** | Elle repose sur le blitter, la mémoire graphique et la palette du Neo6502 |
| Chaîne d'essais (émulateur Trinity, lecture de l'écran) | **non** | À refaire avec un émulateur Oric |

## 3. Budget mémoire (le point dur)

Chiffres du dépôt : code d'origine assemblé 34 490 octets ; niveau 2 304 octets ; images du prince 32 711 octets (`KIDGFX.BIN`), table `CHTAB1` 17 286 octets, décor 12 015 (donjon) ou 13 196 octets (palais) ; l'ensemble des données (`POP.BNK`) fait 331 Ko. Ces tailles sont au format du Neo6502 (8 pixels par octet) : au format Oric (6 pixels par octet, à vérifier) elles augmentent d'environ un tiers.

Chiffres de l'Oric (à vérifier) : 48 Ko de RAM de 0 à $BFFF, dont environ 8 Ko pour l'écran haute résolution (en haut, vers $A000), et la page zéro et la pile à retirer. Reste environ 38 Ko, sans compter la ROM de l'Oric ($C000-$FFFF) que l'on ne peut garder qu'en renonçant à ses routines.

Bilan : le code d'origine seul (34,5 Ko) prend presque tout. Il faut y ajouter le dessin au processeur (3 à 4 Ko, estimation), le niveau, et les images courantes (plusieurs dizaines de Ko). **Cela ne tient pas** sans l'une de ces solutions :
1. de la RAM supplémentaire fournie par la LOCI (inconnu) ;
2. un code à recouvrement (découper les 17 modules et n'en charger que certains) ;
3. des images compressées en RAM, ou chargées par salle depuis le support de masse.

Le Neo6502 évite ce problème par sa mémoire graphique de 128 Ko, où vivent les images. L'Oric n'a rien d'équivalent : la gestion de mémoire n'est donc **pas** transposable à l'identique, seul le chargement à la demande l'est.

## 4. Écran

- L'Oric affiche 240×200 en haute résolution (à vérifier) ; le jeu est conçu pour 280×192. Il manque 40 colonnes : rogner (les bords de salle), ou redimensionner les images, ce qui change le dessin.
- Pas de blitter : tout le dessin (fonds, personnages, masques, retournement, découpe) passe par le processeur. L'Apple II faisait déjà ainsi, avec le code du module HIRES que le portage Neo6502 a remplacé ; il faudrait écrire un équivalent pour le format de l'Oric.
- Les couleurs de l'Oric passent par des octets d'attribut dans la ligne (à vérifier) : une couleur de plus se paie par une cellule de plus. Les couleurs du portage Neo6502 (une couleur par appel de dessin) ne se transposent pas ; un rendu monochrome avec une encre et un papier par zone est le plus sûr.
- Pas de seconde page d'écran : le problème de clignotement rencontré sur le Neo6502 (effacer puis redessiner sur une seule page) se pose pareillement, et le dessin au processeur est plus lent.

## 5. Essais

Aujourd'hui, toutes les vérifications comparent l'écran de l'émulateur à un rendu de référence calculé en Python. Pour l'Oric il faudrait un émulateur pilotable en ligne de commande, capable de relire l'écran et la mémoire, et idéalement de simuler la LOCI. **Inconnu** : l'émulateur à choisir (Oricutron est le plus connu ; sa prise en charge de la LOCI n'est pas vérifiée).

## 6. Risques

1. **Mémoire** : le projet peut échouer sur ce seul point (section 3).
2. **Fichiers** : si la LOCI ne donne accès qu'à des images de disquette, il faut un système de fichiers ou des adresses de secteurs, ce qui change la gestion des données.
3. **Écran** : perte de 40 colonnes et de la couleur.
4. **Charge** : c'est un second portage, de taille comparable au premier moins les données.

## 7. Étapes proposées (courtes, dans cet ordre)

1. **Matériel et documentation** (bmarty) : modèle de l'Oric, version de la LOCI et de son micrologiciel, lien vers sa documentation de programmation. Cela tranche les trois inconnues de la section 1.
2. **Essai d'accès aux données** : un petit programme Oric qui lit un fichier de 1 Ko et de 40 Ko depuis la LOCI et mesure le temps (équivalent de ce qui a été fait sur la carte Neo6502).
3. **Essai d'écran** : afficher une image du prince au format Oric, mesurer le temps de dessin d'une image au processeur.
4. **Budget mémoire chiffré** avec les résultats précédents, puis décision : aller plus loin ou arrêter.

Les étapes 2 et 3 sont indépendantes et ne demandent qu'un petit programme chacune ; elles disent si le projet est réaliste avant d'y investir.

## 8. Décision attendue

Ne pas écrire de code Oric avant la réponse à l'étape 1.
