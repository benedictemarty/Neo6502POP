# Étude de faisabilité : une version Oric avec une LOCI

Date : 2026-12-18. Statut : **étude seulement**, aucun code (mise à jour section 8). Question posée par bmarty : peut-on faire une version Oric en gardant la même gestion de la mémoire (données chargées à la demande depuis un support de masse) mais avec une LOCI ?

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

## 8. Mise à jour du 2026-12-18 : ce que montrent Phosphoric et Neo6502Civ5

Sources : lecture par sous-agents de `~/Projets/Phosphoric` et `~/Projets/Neo6502Civ5` (rapports non relus fichier par fichier ; les références ci-dessous sont à vérifier avant de s'y fier).

**Réponses aux inconnues de la section 1**
- **Accès fichiers par la LOCI : oui.** API de 36 opérations (ouvrir, lire, écrire, positionner, répertoire, monter) via `$03AC`-`$03AF` (`Phosphoric/docs/loci.md:148-167`). Civ 5 l'utilise : ouverture `$14`, lecture `$17`, fermeture `$15`, volumes `1:` à `4:` (`Neo6502Civ5/docs/ORIC-LOCI.md:56-57`, `src/hal/oric/souris.s:325-352`).
- **Mémoire en plus : oui, de deux façons.**
  1. *Overlay Microdisc* (Phosphoric) : un bit du registre `$0314` met de la RAM en `$C000-$DFFF`, soit RAM de `$0000` à `$DFFF` (56 Ko) ; `$E000-$FFFF` reste ROM (`memory.c:186-211`, `microdisc.c:158-172`).
  2. *Banques LOCI de 16 Ko en `$C000-$FFFF`* (Civ 5) : opcode `$A7` par `$03AF`, routines `ovl_in`/`ovl_out`, pile de 4 niveaux, interruptions coupées, vecteurs en `$3FFA` de chaque banque (`src/hal/oric/bank.s:78-177`). Civ 5 y met son IA, sa religion et son menu.
- **Émulateur et essais : oui.** Phosphoric émule la LOCI (modèle, co-simulation du micrologiciel, matériel réel) et se pilote en ligne de commande : `-n -c CYCLES`, `--realtime`, `--type-keys`, `--screenshot`, `--dump-ram-at`, mode `--control` (lecture mémoire, chargement binaire). Civ 5 a déjà 7 cibles d'essais Oric sur ce principe.

**Corrections de mon étude**
- Civ 5 n'utilise **pas** Sedoric ni un remplacement de la ROM : il garde la ROM BASIC 1.1, charge son code en `$0600` (jusqu'à `$95FF`), ses banques en `$9600` et utilise l'API LOCI. Je n'ai trouvé nulle part dans les projets un « Sedoric réécrit a minima ». Si tu en as un, dis-moi où : sinon, l'API de fichiers de la LOCI rend Sedoric inutile.
- Le budget mémoire s'améliore : environ 38 Ko sans overlay, **56 Ko avec** l'overlay, **plus 16 Ko par banque LOCI** commutable. Le code d'origine (34,5 Ko) tient seul ; les images restent à charger par salle depuis la clé. Cela ne règle pas le dessin au processeur ni les images courantes : à chiffrer par un essai.
- Les deux mécanismes (overlay Microdisc, banques LOCI) ne sont pas de même nature ; **je ne sais pas** si on peut les combiner, ni comment un programme bascule lui-même l'overlay.

**Toujours inconnu** : vitesse de lecture de la LOCI (Civ 5 n'en a mesuré aucune sur l'Oric ; sur la carte Neo6502 : 4 Ko lus en 12 ms), et compatibilité de la RAM overlay avec les banques.

**Acquis côté écran (Civ 5)** : hires 240×200, 40 octets par ligne, tuiles monochromes 24×22 (4 octets par ligne), blit au processeur en page zéro (`src/hal/oric/hires.s`). Mon estimation de la section 4 est confirmée.

## 9. Projets existants à DOS minimal (lecture par sous-agent, à vérifier)

bmarty a indiqué que certains de ses projets n'utilisent qu'un minimum de DOS. Deux correspondent :

- **Neo6502AigleDorEngine** (`~/Projets/Neo6502AigleDorEngine`) : la disquette Sedoric ne sert qu'à l'amorçage (`ENGINE.COM` en AUTO, `tools/mkdsk.py`) ; le moteur ne revient jamais à Sedoric. Pilote disque maison pour le WD1793 en `$0310-$0318` (`src/hal_oric.s:593-650`), fichier de jeu lu par secteur logique à partir du secteur 544, trois emplacements de sauvegarde en fin de disque. L'overlay (`$0314 = $80`) met le code résident en `$C000-$FEFF` (16 128 octets, `src/kernel.s:48-56`, `src/mem_oric.inc:12-42`). Le moteur prend la machine (`SEI`, la ROM n'est plus appelée). C'est le modèle le plus proche de ce qu'il faudrait pour Prince of Persia.
- **OricScoop** (`~/Projets/OricScoop`) : DOS minimal sans Sedoric. Lecteur de secteurs maison (`port/disque.s` : lecture, écriture, positionnement), amorçage par la ROM Microdisc (`docs/AMORCE.md`), programme en `$0500`. Budget mesuré : 39 778 octets nécessaires ; 42 623 disponibles sans overlay, 58 751 avec (`docs/ETUDE.md:197-206`). Overlay vérifié sous émulateur seulement.
- **Sedoric documenté** : `Phosphoric/docs/SEDORIC.md:158-228` (points d'entrée du DOS en overlay, motif de chargement d'un fichier).

Non trouvés : le `bbsoric` cité par `phosphoric-findings.md` (hors des dossiers fouillés) et tout `JSR $04F2` dans les projets cherchés.

Conséquences pour Prince of Persia :
- Pas besoin de réécrire Sedoric : un pilote de secteurs de quelques centaines d'octets suffit, déjà écrit deux fois. À partir d'une disquette, Prince of Persia lit ses données par secteur logique. À partir de la LOCI, il passe par l'API de fichiers (section 8).
- Avec l'overlay, les budgets d'OricScoop (58,7 Ko) et d'AigleDorEngine (code en `$C000-$FEFF`) donnent un ordre de grandeur : le code d'origine (34,5 Ko) tient, il reste à placer les images courantes.
- Le mode « disquette seule » (sans LOCI) devient possible avec le même pilote ; la LOCI est alors un confort (clé USB), pas une obligation. **Je ne sais pas** si la LOCI présente un fichier image de disquette au WD1793 émulé : c'est le cas du mode `--loci-mount` de Phosphoric, à confirmer sur le matériel.

## 10. Résultats des deux essais (2026-12-18, sous Phosphoric, sans la ROM)

Code : `oric/lecture.s`, `oric/hires.s`, `oric/images.py`, mesures par `oric/mesure.py` et `oric/mesure_hires.py`, tests `tests/test_oric.py`. Les programmes sont chargés en RAM par le mode `--control` de Phosphoric (`load-mem`, `set PC`), les étapes sont des points d'arrêt, les cycles viennent de `regs`.

**Essai 1 : lecture d'un fichier de 32 768 octets de la clé USB par l'API de la LOCI.** Réussi : ouverture (`$14`), lecture vers la XRAM (`$17`), fermeture (`$15`), puis recopie XRAM vers RAM par `MIA_RW0`. Contenu identique octet par octet.
- La lecture est servie par l'émulateur en 104 cycles : **le modèle de Phosphoric n'a aucune latence de lecture**. La vitesse réelle de la LOCI reste donc **inconnue**, et ne peut se mesurer que sur le matériel.
- La recopie XRAM vers RAM coûte 15 cycles par octet avec une boucle simple, soit 492 700 cycles (0,49 s à 1 MHz) pour 32 Ko. Un déroulage ou un code auto-modifié devrait descendre vers 9 à 10 cycles par octet (estimation, non mesurée). Les données d'une salle (quelques Ko) se recopient donc en une fraction de seconde.
- Le fichier est lu **par la XRAM, pas directement en RAM** : c'est une étape de recopie de plus par rapport au Neo6502, où les données arrivent déjà dans la mémoire graphique.

**Essai 2 : dessin au processeur d'une image du prince de 49×41 pixels (371 octets au format Oric), avec décalage au pixel près.** Réussi : six copies décalées de 0 à 5 pixels, écran identique à un calcul Python.
- Coût mesuré : environ 26 400 cycles à décalage 0, puis environ 5 500 cycles de plus par pixel de décalage (54 000 cycles à décalage 5). Soit 64 cycles par octet affiché à décalage 0 et 13,5 cycles de plus par pixel de décalage.
- La boucle d'origine tourne à environ 12 images par seconde, soit environ 83 000 cycles par image. **Un seul personnage dessiné ainsi consomme déjà la moitié à deux tiers du temps d'une image** : cette version simple est trop lente, avant même de compter le décor.
- Pistes (estimations, non mesurées) : images **prédécalées** (6 versions de chaque image : 6 fois plus de mémoire, de l'ordre de 25 cycles par octet), code déroulé et auto-modifié, tables de décalage. Il faut choisir entre mémoire et vitesse, et la mémoire est justement le point dur (section 3).
- Le dessin ici est en blanc sur noir, sans attributs de couleur.

**Limites de ces mesures** : émulateur, pas matériel ; un seul personnage, sans masque, sans retournement, sans découpe aux bords.

**Conclusion provisoire** : l'accès aux données par la LOCI fonctionne et coûte peu côté processeur ; le dessin au processeur est le vrai risque. Prochaine étape utile, avant tout portage : un essai de dessin avec images prédécalées et boucle optimisée, pour savoir si une image complète (décor, deux personnages) tient dans le budget d'une trame.

## 11. Essai 3 : images prédécalées (2026-12-18)

Code : `oric/hires2.s` (`-DMASQUE=0` : OU seul ; `-DMASQUE=1` : ET puis OU), `oric/images.py` (`decale`), tests dans `tests/test_oric.py`. Même image (49×41 px, 410 octets par version décalée de 10 octets par ligne), mêmes six positions que l'essai 2. Écran identique au calcul Python dans les deux cas.

| Méthode | Cycles par dessin | Rapport |
|---|---|---|
| Décalage à l'exécution (essai 2) | 26 400 à 54 000 | 1 |
| Prédécalée, OU seul | **10 200** | 2,6 à 5,3 fois plus rapide |
| Prédécalée, ET puis OU (masque) | **12 800** | 2,1 à 4,2 fois plus rapide |

Soit 25 cycles par octet affiché en OU seul (boucle `lda (src),y / ora (dst),y / sta (dst),y / dey`) et 31 avec masque, constants quel que soit le décalage. Un déroulage ou un code auto-modifié gagnerait encore, sans mesure à ce jour.

**Le coût est en mémoire** (octets, au format Oric, une version de chaque décalage de 0 à 5, sans masque / avec masques) :

| Table | Images | Une version | Prédécalée ×6 | Avec masques |
|---|---|---|---|---|
| `CHTAB1` (prince) | 65 | 11 202 | 81 204 | 162 408 |
| `CHTAB2` | 70 | 11 208 | 82 764 | 165 528 |
| `CHTAB3` | 78 | 7 512 | 56 124 | 112 248 |
| `CHTAB4.GD` (garde) | 32 | 6 261 | 43 950 | 87 900 |
| `BGTAB1.DUN` (décor) | 127 | 10 967 | 80 592 | 161 184 |

Le prince seul prédécalé (81 Ko) dépasse déjà la RAM de l'Oric (56 Ko avec l'overlay, avec le code en plus). **Le prédécalage complet est donc impossible en mémoire.**

**Conséquences**
- Il faut un compromis : n'avoir en mémoire que les frames utiles à la salle et à l'action en cours (chargées par la LOCI), et/ou ne prédécaler que deux versions (par exemple 0 et 3 pixels) avec un décalage d'au plus deux pixels à l'exécution. Ces variantes ne sont **pas mesurées**.
- La précision horizontale réellement nécessaire n'est pas établie. Je n'ai pas vérifié si le jeu d'origine positionne ses personnages au pixel près ou par pas plus gros ; si c'est plus gros, moins de versions suffisent.
- **Non mesuré** : le nombre de dessins par image du jeu complet. Sans lui, je ne peux pas dire si une scène (décor, prince, garde) tient dans les 83 000 cycles d'une image. Mesure à faire côté Neo6502 en comptant les dessins et les octets par image dans les essais existants.

**Conclusion provisoire** : le dessin d'un personnage à 10 000 à 13 000 cycles laisse de la marge, mais seulement si les images tiennent en mémoire, ce qui exige un chargement par la LOCI à l'exécution (vitesse inconnue, section 10). Le projet reste plausible, pas démontré.

## 12. Dessins par image du jeu complet (2026-12-18)

Mesure côté Neo6502 : la HAL compte les dessins (`hal_blits`) et les lignes dessinées par largeur en octets (`hal_lines`), à chaque appel du blitter. Script : `tools/stats_dessin.py` (scénarios de l'émulateur Neo6502 ; l'entrée dans la salle est mesurée sur une image, une image ordinaire par différence entre des durées de 21 et 61 images). Estimation du coût Oric par le modèle mesuré à l'essai 3 : 21 cycles par octet affiché (27 avec masque), 40 par ligne, 100 par dessin ; octets Oric = octets Neo6502 × 4/3 plus un par ligne (report du décalage).

| Scénario (niveau 1) | Dessins | Lignes | Octets Oric | Cycles estimés (OU / masque) |
|---|---|---|---|---|
| Salle 1, entrée dans la salle (1re image) | 186 | 3 994 | 23 533 | 673 000 / 814 000 |
| Salle 1, image ordinaire, le prince court | 11,8 | 330 | 1 741 | 51 000 / 61 000 |
| Salle 1, image ordinaire, le prince immobile | 11,0 | 349 | 1 328 | 43 000 / 51 000 |
| Salle 3 (garde), entrée dans la salle | 203 | 4 971 | 29 586 | 840 000 / 1 018 000 |
| Salle 3, combat, le prince attaque | 32,8 | 686 | 4 564 | **127 000 / 154 000** |
| Salle 3, le garde et le prince immobiles | 33,5 | 705 | 4 836 | **133 000 / 162 000** |

**Lecture, avec ses réserves**
- **Hors combat, une image ordinaire tient dans le budget du dessin** : 43 000 à 61 000 cycles sur les 83 000 d'une image à 12 images par seconde. Mais ce budget est celui d'une image **entière** : la logique du jeu (code d'origine, 34,5 Ko de 6502) consomme le reste, et je ne l'ai pas mesurée côté Oric. Je ne peux donc pas dire si l'ensemble tient ; la marge est mince.
- **Ces chiffres sont plutôt majorants** : la HAL du Neo6502 dessine certains éléments en plusieurs appels (le masque en plusieurs passes, les personnages en deux plans blanc et orange). Un dessin Oric en une seule passe ET puis OU en compterait moins. Je n'ai pas mesuré l'écart.
- **L'entrée dans une salle coûte 0,7 à 0,8 s** à 1 MHz (tout le décor, 186 dessins). Cela se voit mais reste supportable ; l'Apple II d'origine redessinait aussi la salle entière.
- **Avec un garde, l'image dépasse le budget** : 127 000 à 162 000 cycles de dessin seul pour 83 000 disponibles, même quand rien ne bouge (33 dessins par image contre 11 : le garde, son épée, l'épée du prince, les jauges et leurs redessins de fond). Même en divisant par deux pour tenir compte des passes multiples de la HAL Neo6502 (réserve ci-dessus), on reste à 63 000 à 81 000 cycles de dessin seul, sans la logique du jeu : **un combat ne tiendrait pas à 12 images par seconde avec ce nombre de passes** (corrigé section 13 : les passes de la HAL ne sont pas toutes nécessaires).
- Hors combat (salle 1), une image ordinaire tient (43 000 à 61 000 cycles).
- Ces chiffres supposent les images prédécalées (essai 3). Avec le décalage à l'exécution de l'essai 2, le coût d'un personnage serait 2,6 à 5,3 fois plus élevé, et l'image ordinaire dépasserait le budget.

## 13. Passes de dessin par élément : correction de la section 12 (2026-12-19)

La HAL compte aussi les éléments dessinés (`hal_entries`, un par appel de `draw_entry`). Résultat : une image ordinaire ne comporte que **3 à 7 éléments**, mais la HAL du Neo6502 les dessine en **3,4 à 5,2 passes** chacun (le masque en plusieurs passes, les personnages en deux plans blanc et orange, les effacements du fond). Les chiffres de la section 12 comptaient toutes ces passes : ils surestiment le coût d'un dessin Oric en une passe.

| Scénario (niveau 1) | Éléments | Passes par élément | Cycles de la section 12 | Une passe par élément | Deux passes par élément |
|---|---|---|---|---|---|
| Salle 1, prince qui court | 3,5 | 3,35 | 51 000 | 15 200 | 30 400 |
| Salle 1, prince immobile | 3,0 | 3,67 | 43 000 | 11 700 | 23 400 |
| Salle 3, combat | 6,3 | 5,20 | 127 000 | 24 300 | 48 700 |
| Salle 3, garde et prince immobiles | 6,8 | 4,91 | 133 000 | 27 100 | 54 200 |

- « Une passe par élément » suppose qu'un élément se dessine d'un seul ET puis OU (essai 3) et que l'effacement de l'ancienne position est compris dans la passe. « Deux passes » ajoute une restauration du fond sous chaque élément : c'est la borne haute raisonnable.
- **Conclusion corrigée** : le dessin d'une image, combat compris, coûte entre 12 000 et 27 000 cycles (une passe) et 23 000 à 54 000 (deux passes), contre 83 000 disponibles par image. **Le combat tient**, avec 29 000 à 60 000 cycles laissés à la logique du jeu. La section 12 concluait le contraire à tort, en prenant les passes de la HAL pour des dessins nécessaires.
- Réserve : la restauration du fond n'est pas comptée à part (les effacements passent par `draw_wipes`, hors `draw_entry`) ; l'estimation reste à ± un facteur 2. L'entrée dans une salle (100 à 107 éléments, 190 à 200 dessins) coûterait 390 000 à 420 000 cycles en une passe, soit 0,4 s.
- Ce qui reste bloquant n'a pas changé : la mémoire des images prédécalées (section 11), la vitesse réelle de la LOCI (section 10) et le coût de la logique du jeu, non mesuré.

## 14. Le verrou mémoire (2026-12-19)

Tailles calculées sur les tables d'images d'origine, au format Oric (6 pixels par octet). « Décalée » = une version décalée d'un nombre de pixels, avec un octet de plus par ligne.

| Table | Images | Base | 1 version décalée | 2 versions | 6 versions |
|---|---|---|---|---|---|
| CHTAB1 (prince) | 65 | 11 202 | 13 534 | 27 068 | 81 204 |
| CHTAB2 (prince, suite) | 70 | 11 208 | 13 794 | 27 588 | 82 764 |
| CHTAB3 (prince, suite) | 78 | 7 512 | 9 354 | 18 708 | 56 124 |
| CHTAB4 (garde, une variante) | 32 | 5 265 à 6 261 | 6 138 à 7 325 | 12 276 à 14 650 | 36 828 à 43 950 |
| CHTAB5 (prince à l'épée) | 45 | 7 508 | 9 034 | 18 068 | 54 204 |
| CHTAB6 A + B | 176 | 21 470 | 26 338 | 52 676 | 158 028 |
| BGTAB1 + BGTAB2 (décor, un jeu) | 178 | 15 250 | 18 600 | non utile (voir ci-dessous) | |

Autres faits mesurés :
- Le code du jeu d'origine, assemblé, fait **34 490 octets** (tables et séquences comprises). La HAL du Neo6502 en ajoute plusieurs Ko, qu'il faudrait réécrire pour l'Oric.
- La RAM de l'Oric avec l'overlay fait 56 Ko, dont 8 Ko d'écran hires et environ 1,5 Ko de pages système : il reste environ 46 Ko. Code du jeu + HAL (au moins 6 Ko, estimation) occupent déjà 40 Ko. **Il reste 5 à 6 Ko pour les images, le niveau et les tampons.** Une seule table du prince fait 11 à 13 Ko.
- **Conclusion mesurée : aucune table d'images ne tient en RAM avec le jeu.** Toutes les images doivent venir de la LOCI à la demande (ou le code doit vivre dans les banques de 16 Ko de la LOCI).
- Les décors sont posés sur la grille des blocs (28 pixels d'origine). Sur l'Oric, la période commune de 28 et 6 est 84 pixels, soit **3 versions décalées** pour les décors, pas 6.
- Les personnages peuvent être à n'importe quelle abscisse : il faut 6 versions, ou un décalage à l'exécution (trop lent, section 10).

Point non encore traité, découvert en faisant ce calcul : **l'écran de l'Apple II fait 280 pixels de large, celui de l'Oric 240**. Le jeu ne tient donc pas tel quel : il faut soit rogner les côtés des salles, soit redimensionner les images : voir la section « Formats réduits » (le rapport 6/7 seul ne suffit pas, les pixels n'ayant pas la même forme). C'est un verrou de même poids que la mémoire.

### Point 1 : placement de la mémoire avec les banques LOCI (2026-12-19)

**Besoin d'images par niveau** (tables d'origine au format Oric, toutes images, sans décalage) : prince 29 922 octets, épée 7 508, décor 15 248 (donjon) ou 16 697 (palais), ennemi 5 265 à 6 261. Total **57 900 à 60 400 octets par niveau**, contre 46 Ko de RAM libre. Réduits aux formats de la section « Formats réduits » : environ 30 Ko (format A) ou 21 Ko (format B). Le portage Neo6502 ne charge qu'une partie des images ; la part réellement utilisée par niveau n'est pas encore calculée. Les données de niveau font environ 2,3 Ko chacune (`POP.BNK`).

**Décalage des personnages.** L'Apple II d'origine ne prédécale pas : chaque image est stockée une fois et `HIRES.S` la décale de 0 à 6 pixels à l'affichage, par consultation de deux tables `SHIFTL` et `SHIFTH` (`HIRES.S:160, 692-696, 775`). Mon essai 2 utilisait des boucles de décalage, pas cette méthode. Le décalage par tables (64 entrées par décalage sur l'Oric, environ 640 octets au total) n'est pas encore mesuré.

**Banques LOCI** (lecture de Phosphoric et de la spécification de banque, rapport de sous-agent ; **pas vérifié sur matériel**) :
- Opcode `$A7` : l'argument porte l'activation (bit 7) et le numéro de banque (bits 3 à 0, replié sur 0 à 3). La XRAM fait 64 Ko, soit 4 banques de 16 Ko, remplies par la fenêtre DMA (`$03A4`/`$03A6`).
- Vue en `$C000-$FFFF`, une banque est en **lecture seule** et remplace la ROM. L'activation ne remet pas le 6502 à zéro.
- La spécification de la banque 3 (image ROM) est un projet : le firmware n'est ni compilé ni validé sur matériel.
- Overlay Microdisc : rien ne l'arbitre. Sous Phosphoric, l'activation d'une banque force l'overlay à inactif, puis la désactivation restaure les drapeaux ; une écriture de `$0314` pendant la banque change l'état sans test (le dernier écrivain gagne). Un programme peut écrire `$0314` lui-même. Le comportement de la vraie carte est inconnu.
- Débit : aucune mesure du basculement. Mesures de matériel citées : lecture LOCI en 61 à 118 cycles LOCI de 8,33 ns (estimés).

**Conséquences pour le placement** (raisonnement, non mesuré) :
- Le code du jeu (34,5 Ko) pourrait loger dans 3 banques, en lecture seule, ce qui libérerait environ 34 Ko de RAM. Mais le code d'origine se modifie lui-même (par exemple l'opérande `$FFFF` des tables de décalage dans `HIRES.S`), ce qui impose de garder ces routines en RAM.
- Une seule banque est visible à la fois en `$C000-$FFFF` : tout appel d'une banque à une autre passe par un tremplin en RAM.
- Les 4 banques occupent toute la XRAM de 64 Ko, alors que la lecture de fichier passe aussi par la XRAM (section 1). Les deux usages se disputent la même mémoire : à vérifier.
- Overlay et banques occupent la même zone `$C000-$FFFF` : il faut choisir l'un ou l'autre à chaque instant, ou savoir quel est l'état réel sur la carte.

### Essai 4 : décalage par tables, comme l'Apple II (2026-12-19)

`oric/hires3.s` : une seule image non décalée (`prince.bin`, 9 octets par ligne, 49×41 pixels). Pour chaque octet source, deux tables donnent la partie haute (même octet de l'écran) et la partie basse (octet suivant, reportée par un registre). L'opérande du code est modifié pour choisir la paire de tables, comme dans `HIRES.S`. Résultat sous Phosphoric, écran conforme au calcul Python :

| Méthode | Cycles par image | Mémoire des images du prince |
|---|---|---|
| Boucles de décalage (essai 2) | 26 400 à 54 000, croissant avec le décalage | 11 202 octets (CHTAB1) |
| **Tables (essai 4)** | **16 724 à 16 737, constant** | **11 202 octets + 5 paires de tables** |
| Prédécalées, OU seul (essai 3) | 10 200 | 81 204 octets (×7,2) |
| Prédécalées avec masque (essai 3) | 12 800 | 162 408 octets |

Les tables (une paire de 64 entrées utiles par décalage de 0 à 5) coûtent 640 octets au minimum ; l'essai les place en pages de 256 octets (3 Ko) pour simplifier. Le décalage par tables est environ **1,6 fois plus lent que le prédécalé** mais **2 à 3 fois plus rapide que les boucles**, et il garde la taille d'origine des images. Marge d'optimisation non mesurée : dérouler la boucle de colonnes (environ 10 %). Pas de masque dans cet essai : un dessin avec masque ajouterait une troisième table et environ 30 % de cycles (estimation, d'après l'essai 3).

Rapporté à la section 13 (même modèle, coût par octet multiplié par 16 730 / 10 200 = 1,64 au lieu du prédécalé) : combat en salle 3 d'environ 40 000 cycles avec une passe par élément, environ 80 000 avec deux passes, pour un budget de 83 000 par image ; course en salle 1 d'environ 25 000 (une passe) à 50 000 (deux passes). **En combat à deux passes, le décalage par tables ne laisse presque rien à la logique du jeu.** Pour les formats réduits, voir la section suivante.

### Formats réduits de la zone de jeu (2026-12-19)

**Correction.** Ma première proposition, 180×120, comparait des nombres de pixels. Or les pixels n'ont pas la même forme : sur un écran 4:3, celui de l'Apple II (280×192) est plus haut que large (rapport 0,91), celui de l'Oric (240×200) plus large que haut (1,11). Une zone 180×120 occuperait 3,0 × 1,8 unités d'écran, soit un format 5:3 au lieu de 4:3 : tout paraîtrait étiré d'environ 25 % en largeur. Hypothèse : les deux écrans sont affichés en 4:3, non vérifié sur du matériel.

Deux formats gardent la forme de l'original (`oric/reduction.py`) :

| | Zone | Facteurs (largeur, hauteur) | Bloc de décor (28 px) | Images (surface) |
|---|---|---|---|---|
| Origine | 280×192 | 1, 1 | 28 px | 100 % |
| **A** | 180×150 | 0,643 ; 0,781 | 18 px = 3 octets, aligné | environ 52 % |
| **B** | 144×120 | 0,514 ; 0,625 | 14,4 px = 2,4 octets, non aligné | environ 34 % |

**Tailles mesurées** (octets au format Oric, sans décalage ; réduction par moyenne de zone puis seuil à 50 %) :

| Table | Origine | A | B |
|---|---|---|---|
| CHTAB1 (prince) | 11 202 | 5 888 | 3 848 |
| CHTAB2 | 11 208 | 5 878 | 3 956 |
| CHTAB3 | 7 512 | 3 930 | 2 667 |
| CHTAB5 (épée) | 7 508 | 3 977 | 2 598 |
| CHTAB4.GD (garde) | 6 261 | 3 276 | 2 147 |
| BGTAB1 + 2 donjon | 15 248 | 7 558 | 5 541 |
| BGTAB1 + 2 palais | 16 697 | 8 155 | 6 143 |
| **Total par niveau** | **57 900 à 60 400** | **30 000 à 31 100** | **20 400 à 21 400** |

**Qualité.** La quantité de pixels allumés est conservée (prince, image 39 : 19,1 % à l'origine, 18,8 % au format A, 18,2 % au format B). Les traits fins disparaissent : au format B, les lignes de l'épée de l'image 39 s'effacent, et le format A les garde en partie. Jugement fait sur une seule image, par la vue `python3 oric/reduction.py SORTIE.png` ; une revue de toutes les images (visage, flammes, jauges) reste à faire.

**Coûts de dessin estimés** (décalage par tables, essai 4 ; proportion des octets : 0,53 au format A, 0,34 au format B ; non mesuré sur images réduites) :

| Scénario | Origine | A | B |
|---|---|---|---|
| Course en salle 1, une à deux passes | 25 000 à 50 000 | 13 000 à 26 000 | 8 500 à 17 000 |
| Combat en salle 3, une à deux passes | 40 000 à 80 000 | 21 000 à 42 000 | 14 000 à 27 000 |

Budget : 83 000 cycles par image. Au format A, le combat à deux passes laisse environ 41 000 cycles à la logique du jeu ; au format B, environ 56 000.

**Reste à traiter, quel que soit le format :**
- Même réduit, le total par niveau (21 à 31 Ko) dépasse les 5 à 6 Ko de RAM libre : il faut toujours charger par salle ou placer le code en banques (point 1).
- Les positions du jeu (coordonnées d'origine) doivent être converties à chaque dessin, avec des arrondis différents en x et en y.
- Le format B a des décors non alignés sur les octets (14,4 px) : il faudrait des versions décalées des décors, ou choisir 15 px (2,5 octets, 6 px par octet : pas d'alignement non plus) ; le format A n'a pas ce problème.

### Dessin mesuré sur images réduites (2026-12-19)

Même routine par tables (`oric/hires3.s`), même image du prince (n° 39 de CHTAB1), réduite par `oric/reduction.py`. Écran conforme au calcul Python dans les trois cas :

| Image | Taille | Octets par ligne | Cycles par dessin | Rapport à l'origine |
|---|---|---|---|---|
| Origine | 49×41 | 9 | 16 730 | 1 |
| Format A | 32×32 | 6 | 9 320 | 0,557 |
| Format B | 25×26 | 5 | 6 570 | 0,393 |

Le rapport est un peu au-dessus de la proportion des octets que j'avais utilisée (0,53 et 0,34) : l'arrondi à l'octet entier et le coût par ligne ne diminuent pas avec la largeur. **Estimations corrigées** (même modèle que ci-dessus, avec ces rapports) :

| Scénario | Origine | A | B |
|---|---|---|---|
| Course en salle 1, une à deux passes | 25 000 à 50 000 | 14 000 à 28 000 | 10 000 à 20 000 |
| Combat en salle 3, une à deux passes | 40 000 à 80 000 | 22 000 à 45 000 | 16 000 à 32 000 |

Marge laissée à la logique du jeu (budget 83 000) : en combat à deux passes, environ 38 000 cycles au format A et 51 000 au format B. L'extrapolation reste approximative : une seule image mesurée, un prince, et les autres éléments (épées, jauges, garde) n'ont pas été mesurés réduits.

**Images « réellement utilisées ».** Le portage Neo6502 charge les tables entières (prince CHTAB1 à 3, décor BGTAB1 et 2, table de l'ennemi) ; seule CHTAB5 est réduite aux postures de combat 150 à 211 (`fight_images` dans `tools/roomtest_build.py`). Le total par niveau de la section 14 n'est donc pas un maximum théorique mais proche de ce que charge déjà le portage. Savoir quelles images une salle précise utilise (décor visible, pose du prince) demande une analyse de chaque salle, non faite ici.

### Le code d'origine réparti en banques (2026-12-19, `tools/banques_oric.py`)

Analyse **statique** des listings assemblés (`build/asm/*.lst`) : elle compte des instructions `jsr` et `jmp`, pas des exécutions. La fréquence réelle des appels par image n'est pas mesurée.

**Tailles.** 14 modules de code : 28 766 octets (GRAFIX 2 514, FRAMEADV 3 353, TOPCTRL 2 040, CTRL 2 814, COLL 1 777, GAMEBG 1 557, AUTO 2 496, CTRLSUBS 2 302, SPECIALK 1 317, SUBS 2 405, SOUND 300, MOVER 2 659, MASTER 1 909, MISC 1 323). Les données (FRAMEDEF 2 001, SEQTABLE 2 546, TABLES 1 161) font 5 708 octets, lisibles en lecture seule. Total 34 490 octets : **3 banques de 16 Ko** au minimum (2 pour le code, 1 pour les données et la HAL Oric).

**Couplage.** 1 025 instructions d'appel d'un module à un autre. Le centre est `CTRLSUBS` (522 des 2 050 extrémités d'appel) : avec `CTRL` 160 appels, `COLL` 66, `MASTER` 62, `AUTO` 61, `SUBS` 53, `MOVER` 39, `MISC` 34, `TOPCTRL` 33. Autre axe : `GRAFIX` avec `TOPCTRL` 35, `FRAMEADV` 27, `SUBS` 27, `MASTER` 25, `MOVER` 21.

**Partition en deux banques de code** (au plus 15 000 octets chacune, 1 Ko de marge pour les tremplins), choisie par essai exhaustif des 16 384 répartitions :
- banque 1 : FRAMEADV, GAMEBG, GRAFIX, MOVER, SPECIALK, SUBS (13 805 octets) ;
- banque 2 : AUTO, COLL, CTRL, CTRLSUBS, MASTER, MISC, SOUND, TOPCTRL (14 961 octets) ;
- **308 des 1 025 appels (30 %) changent de banque**, au mieux. Chacun passe par un tremplin en RAM et par un changement de banque de la LOCI (durée inconnue).

Une répartition plus naturelle (commandes d'un côté, dessin de l'autre) donne 342 appels croisés (33 %).

**Limites.** Un appel d'une instruction n'est pas un appel par image : il faudrait compter les exécutions (traceur sur l'émulateur du Neo6502, non fait). Les écritures absolues à l'intérieur de chaque module (de 0 à 11 par module) n'ont pas été classées en variables ou en code modifié, ce qui décide si le module peut être en lecture seule. Une seule écriture d'un module dans un autre a été trouvée (MISC vers GRAFIX).

**Conclusion.** Mettre le code en banques libère environ 29 Ko de RAM, mais 30 % des appels croisent une banque. Tant que le coût d'un changement de banque est inconnu, on ne peut pas dire si c'est acceptable. Une seconde piste, moins coûteuse en banques : garder en RAM les modules les plus appelés (`CTRLSUBS`, 2,3 Ko) et ne mettre en banque que ceux qui s'appellent peu.

### Traceur d'appels : fréquences réelles par image (2026-12-19)

**Outil.** L'émulateur du Neo6502 n'a pas de traceur. Une **copie privée**, compilée hors du projet Trinity (non modifié), compte les `jsr` et `jmp` absolus par couple (adresse de l'instruction, cible) et écrit le résultat à la sortie (`tools/neo_trace.patch`, à appliquer à une copie de `emulator/src/core/6502.cpp`). `tools/trace_appels.py` lance les mêmes scénarios que `tools/stats_dessin.py` à deux durées (21 et 61 images) : la différence, divisée par 40, donne une image ordinaire sans l'entrée dans la salle. Cet émulateur est le seul qui exécute le jeu d'origine : Phosphoric (seule plate-forme LOCI) n'a pas de port du jeu.

**Résultats** (appels par image, niveau 1) :

| Scénario | `jsr`/`jmp` absolus | d'un module à un autre | internes à la HAL | module vers la HAL |
|---|---|---|---|---|
| Salle 1, le prince court | 1 888 | 148 | 1 136 | 5 |
| Salle 1, le prince immobile | 1 724 | 137 | 1 001 | 5 |
| Salle 3, combat | 3 420 | 225 | 2 279 | 7 |

Plus de la moitié des appels sont **internes à la HAL du Neo6502** (le dessin), que l'Oric remplace entièrement. Le jeu d'origine appelle la HAL environ 5 à 7 fois par image. Les liens les plus fréquents entre modules : `COLL` vers `CTRLSUBS` (49 à 65 par image) et `CTRLSUBS` vers `GRAFIX` (27 à 60).

**Appels qui changent de banque, par image**, selon la partition de la section précédente :

| Scénario | Partition A (commande / dessin) | Partition B (meilleure coupe statique) |
|---|---|---|
| Course | 39,6 | 41,8 |
| Immobile | 32,0 | 36,0 |
| Combat | 68,7 | 72,5 |

Un appel qui change de banque en demande **deux** changements (à l'appel et au retour). Il faut donc compter environ **65 à 145 changements de banque par image**. La partition B, meilleure sur le papier (nombre d'appels écrits), n'est pas meilleure à l'exécution : 308 contre 342 appels écrits, mais 42 contre 40 appels exécutés. Le critère statique ne suffit pas.

**Ce que cela veut dire pour la LOCI.** Pour que les changements restent sous 10 % du budget (8 300 cycles sur 83 000), chacun doit coûter moins de 128 cycles (cas à 65 par image) ou 57 cycles (cas à 145). Une opération de banque passe par trois écritures (`$03B4`, `$03AF`, attente `$03B0`) : au moins une trentaine de cycles côté 6502, plus le temps de service de la LOCI. Le seul chiffre trouvé (rechargement d'une banque complète avant le cache paginé : 64,6 ms) rendrait la solution impossible ; sans le cache, ou avec un simple changement de registre, elle serait faisable. **Je ne sais pas laquelle des deux situations est la bonne : il faut le mesurer sur ta LOCI.**

**Limites.** Un seul niveau (le 1), des scénarios courts (60 images) et seulement `jsr` et `jmp` absolus (les sauts indirects sont ignorés). Les 53 à 95 appels « ailleurs » sont du code déplacé par le portage Neo6502 (combat, code propre au niveau) non rattaché à un module.

### Correction : les banques `$A7` sont une extension expérimentale (2026-12-19)

Après l'indication « Phosphoric a la version 0.3.1 » : `docs/loci.md` de Phosphoric (ligne 11) précise que **0.3.1 est la version de référence du firmware LOCI** sur laquelle son émulation est alignée. Phosphoric lui-même est en version 2.1.1 (`git describe`, branche `main`). Ce que je tenais pour « la LOCI » est donc ce firmware de référence, simulé.

En relisant l'article de Phosphoric sur les extensions (`docs/articles/loci-extensions-tachibana.md`, section 5) et la fin de `docs/loci.md` :
- **`$A7` (banque de 16 Ko) et `$A8` (diffuseur de ressources) sont des extensions expérimentales, opt-in (`--loci-bank`), sur la branche `experiment/loci-coproc-acia-reliable`, pas dans `main`.** Je ne peux pas affirmer que le firmware 0.3.1 d'une vraie LOCI les offre : la spécification de banque de `~/loci/design-banking` indique d'ailleurs que le firmware n'est ni compilé ni validé sur matériel. Mes sections « Point 1 » et « Le code d'origine réparti en banques » supposaient l'inverse.
- **Activer une banque par `$A7 EN` remet le 6502 à zéro** (il relit son vecteur `$FFFC` dans la banque). Seul le basculement à chaud, fait par le diffuseur `$A8`, évite cette remise à zéro. Un changement de banque à chaque appel de sous-programme, tel que je l'ai estimé (65 à 145 par image), n'est donc pas réalisable par `$A7` seul.
- La mesure de 64,6 ms pour un rechargement de banque vient d'un firmware USB de la carte Feather (LOCI-USB), pas du firmware 0.3.1 ; elle ne s'applique pas telle quelle.
- Phosphoric ne mesure pas la durée d'un changement de banque (copie mémoire immédiate dans l'émulateur).

**Conséquence.** Le placement du code en banques reste une piste à vérifier sur du matériel et un firmware donnés. Sans `$A7`, il reste la RAM de 56 Ko, avec les images lues par fichier à la demande (section 1, essai 1). Avec le code d'origine (34,5 Ko) en RAM, les 5 à 6 Ko libres ne laissent de la place qu'à quelques images : le chargement par salle devient indispensable, au format A ou B, et il dépend lui aussi de la vitesse de lecture de la LOCI, inconnue.

### Mesure de la lecture sur ta LOCI (2026-12-19) : programme prêt, mesure à faire sur le matériel

`oric/chrono.s` lit `DONNEES.BIN` (32 768 octets) par l'API de la LOCI : OPEN, lecture de 256 octets, lecture de 16 384 octets, CLOSE, puis copie XRAM vers RAM. Il prend six instants avec le temps du VIA (compteur T1 de la ROM, tick de 10 ms, précision à la microseconde par la lecture de T1) et les affiche à l'écran en hexadécimal. Il s'intercale dans l'interruption de la ROM par le vecteur `$0244` de l'Atmos (vérifié dans la ROM 1.1b de Phosphoric : `JMP $EE22`).

**Fabrication :** `python3 oric/chrono_tap.py` crée `build/oric/CHRONO.TAP` et `build/oric/DONNEES.BIN` (le dossier `build/` n'est pas suivi par git).

**Sous Phosphoric** (LOCI sans latence, test `test_le_programme_de_mesure_de_la_loci_se_chronometre_correctement`) : OPEN 347 cycles, lecture de 256 octets 154, lecture de 16 384 octets 171, CLOSE 390, copie de 16 Ko par le processeur 581 000 cycles (35 par octet) ; somme de contrôle de la copie exacte ; le TAP se charge et se lance seul (chargement rapide). Le temps du programme (581 996 cycles) reste dans les 25 000 cycles du temps de l'émulateur (599 990), l'écart venant de l'effacement de l'écran et de l'affichage.

**Sur ta LOCI :**
1. Copier `DONNEES.BIN` à la racine du lecteur 1 de la LOCI (le programme l'ouvre sous le nom `1:/DONNEES.BIN`, même convention que mon essai 1 ; à adapter dans `chrono.s` si ton lecteur se nomme autrement).
2. Charger `CHRONO.TAP` par le menu de la LOCI et le lancer (il démarre seul).
3. Relever l'écran : six lignes `S0` à `S5` (ticks sur 6 chiffres, puis T1 sur 4), `N` (octets lus : 0100 puis 4000), `E` (erreur : 0000 attendu), `M` (somme : E000 attendu), `FIN`.
4. Temps écoulé entre deux instants, en microsecondes : `(ticks fin − ticks début) × 10002 + (T1 début − T1 fin)`, tout en hexadécimal converti.

**Ce qui n'est pas vérifié sur du matériel :** le nom du lecteur ; le comportement de l'API de la LOCI avec les interruptions de la ROM actives (Phosphoric ne simule aucune latence, donc ne le teste pas) ; une chance sur 2 500 environ qu'un instant perde un tick du VIA (un échantillon aberrant, repérable à son écart de 10 ms).

### Lecture avec le vrai firmware de la LOCI co-simulé (2026-12-19, `oric/cosim_chrono.py`)

Phosphoric sait exécuter le **vrai firmware RP2040** de la LOCI (`--loci-emu ELF`) à la place de son modèle interne. Avec `~/loci/firmware/build-xip/src/loci-firmware.elf` et une image de clé FAT16 contenant `DONNEES.BIN` (`~/loci/emul/tools/mkfat16.py`), `chrono.s` donne les mêmes résultats que le modèle interne : octets lus 0100 puis 4000, aucune erreur, somme de contrôle exacte. **Cela valide le protocole d'appel de l'API (OPEN, READ vers XRAM, CLOSE, lecture par la fenêtre `$03A4`) face au code réel du firmware**, pas seulement face au modèle de Phosphoric. Le test `test_la_lecture_de_la_loci_fonctionne_avec_le_vrai_firmware_co_simule` le vérifie (ignoré si `~/loci` est absent).

Durées observées : OPEN 324 cycles, lecture de 256 octets 171, lecture de 16 384 octets 221, CLOSE 117. **Elles ne mesurent pas la vitesse du firmware** : dans Phosphoric, le 6502 émulé est figé pendant que le firmware travaille (`docs/loci.md`, modèle de course du bus). Le temps que prendrait la lecture de la clé USB sur du matériel n'apparaît donc nulle part. Seule la mesure sur ta carte le donnera.

**Piège constaté.** Un fichier `<elf>.snap` ancien (ici celui de `build-xip`, daté du 31 octobre) fait échouer le montage de l'image USB (« échec du montage »), même avec la recette du README de `~/loci/emul`. Le script copie donc le firmware dans un dossier temporaire pour forcer un démarrage complet, ce qui laisse `~/loci` intact. Autre piège : sans `--loci-usb none`, Phosphoric attache la clé USB réelle montée sur le PC.

### Comparaison visuelle des formats (2026-12-19, `docs/oric-formats.png`)

`python3 oric/reduction.py planche docs/oric-formats.png` : chaque image à l'origine, au format A et au format B, à la même taille relative à sa zone de jeu, avec la forme réelle des pixels de chaque machine. Constats, jugés à l'œil sur 10 images (prince, garde, décors) :

- **Personnages** : le format A garde la silhouette, les bras et les jambes ; il perd les détails fins (le garde a des plis verticaux, qui deviennent des taches ou disparaissent). Le format B est nettement plus grossier : le garde devient une silhouette sans ses plis.
- **Décors** : les ombres de BGTAB sont des **trames de points isolés**. Avec une réduction par moyenne puis seuil à 50 %, **ces images deviennent entièrement noires** (n° 1, 8 et 30 de BGTAB1 donjon, planche de première version) : 5 images de BGTAB1 donjon au format A et 10 au format B sont effacées, 3 à 6 pour le palais. La **diffusion d'erreur** de Floyd-Steinberg (`reduire(..., "diffusion")`) conserve les trames : plus aucune image de BGTAB1 n'est effacée, en revanche 3 images de BGTAB2 (donjon et palais) le sont encore. Les décors réduits sont des points plus épars, pas les mêmes motifs.
- La quantité totale de pixels allumés est conservée à 1 à 6 % près sur chaque table, mais ce chiffre masque les petites images : **il ne faut pas juger la réduction sur une moyenne**.
- Il faudrait choisir la méthode image par image (seuil pour les personnages, diffusion pour les décors) et retoucher à la main les quelques images qui se perdent. Le travail graphique (jauges, flammes, torches, texte) n'est pas évalué ici.

**Avis** (jugement visuel, à confirmer par bmarty) : le format A est le seul qui garde des personnages lisibles ; le format B est à écarter si la qualité des personnages compte. Le format A coûte 30 Ko d'images par niveau.

### Format C : tout l'écran hires, 240×200 (2026-12-19)

bmarty a jugé les formats A et B « pas top » à l'œil. Le format C (`oric/reduction.py`, facteurs 0,857 en largeur et 1,042 en hauteur) utilise toute la zone hires de l'Oric (240×200) : le bloc de décor passe de 28 à 24 pixels, soit exactement 4 octets, aligné. C'est la fidélité maximale permise par l'écran. La planche `docs/oric-formats.png` a maintenant quatre colonnes : les plis du garde, les bras et les trames de décor y sont nettement mieux conservés qu'en A et B.

| | Origine | A (180×150) | B (144×120) | **C (240×200)** |
|---|---|---|---|---|
| Images par niveau (niveaux 1, 4, 14) | 58 900 à 60 400 | 30 500 à 31 100 | 20 800 à 21 400 | **47 900 à 49 100** |
| Dessin du prince par tables (mesuré) | 16 730 cycles | 9 320 | 6 570 | **14 176** (rapport 0,847) |
| Course en salle 1, une à deux passes | 25 000 à 50 000 | 14 000 à 28 000 | 10 000 à 20 000 | **21 000 à 42 000** |
| Combat en salle 3, une à deux passes | 40 000 à 80 000 | 22 000 à 45 000 | 16 000 à 32 000 | **34 000 à 68 000** |
| Reste pour la logique (budget 83 000), combat à deux passes | 3 000 | 38 000 | 51 000 | **15 000** |

(Les lignes d'estimation proviennent du même modèle que plus haut, avec le rapport mesuré sur le prince.)

**Lecture.** Le format C est le seul visuellement acceptable, mais il laisse peu de marge en combat : avec deux passes de dessin par élément, il ne reste qu'environ 15 000 cycles à la logique du jeu, jamais mesurée. Cela exige de réduire les passes (une seule passe par élément) ou d'alléger le dessin. En mémoire, 48 à 49 Ko d'images par niveau dépassent largement les 5 à 6 Ko libres : le chargement par salle devient obligatoire, avec un jeu d'images décor/personnages par salle ou par scène.

### Cycles de la logique du jeu (2026-12-19, `tools/cycles_jeu.py`)

Même copie privée de l'émulateur (`tools/neo_trace.patch`), qui compte en plus les cycles du processeur par page de 256 octets où se trouve l'instruction. Scénarios et méthode de `stats_dessin.py` (durées de 21 et 61 images, différence divisée par 40). Les zones : HAL du Neo6502 ($6400-$7CFF, que l'Oric remplace), harnais et code d'essai, et le reste = **logique du jeu d'origine**.

| Scénario (niveau 1) | HAL Neo6502 | Harnais et essai | **Logique du jeu** (cycles par image) |
|---|---|---|---|
| Salle 1, le prince court | 84 117 | 553 | **26 155** |
| Salle 1, le prince immobile | 82 680 | 548 | **25 125** |
| Salle 3, combat contre le garde | 231 691 | 670 | **38 335** |
| Salle 3, le garde et le prince immobiles | 248 229 | 671 | **38 581** |

Le budget de 83 000 cycles par image correspond à 12 images par seconde à 1 MHz. Mesuré sur le portage Neo6502 compilé en 65C02 : l'Oric a un 6502 NMOS, sans les instructions 65C02 (`stz`, `bra`, …) et avec des cycles un peu plus nombreux sur certaines instructions ; le code d'origine Apple II était en 6502 pur, mais mes adaptations ne le sont pas toujours. Le son (module SOUND remplacé par un `rts` dans ce banc) n'est pas compté.

**Bilan par format** (dessin estimé plus haut + logique mesurée, budget 83 000) :

| Scénario | Logique | Dessin C, 1 passe / 2 passes | Total C, 1 / 2 passes | Dessin A, 1 / 2 passes | Total A |
|---|---|---|---|---|---|
| Course (salle 1) | 26 000 | 21 000 / 42 000 | 47 000 / 68 000 : tient | 14 000 / 28 000 | 40 000 / 54 000 |
| Combat (salle 3) | 38 000 à 39 000 | 34 000 / 68 000 | **72 000 : tient (marge 11 000)** / **107 000 : ne tient pas** | 22 000 / 45 000 | 60 000 / 84 000 |

**Lecture.** Au format C, le combat tient si le dessin se limite à **une passe par élément** (marge d'environ 11 000 cycles, soit 13 %) ; avec deux passes il demande 107 000 cycles et le jeu tournerait à environ 9 images par seconde au lieu de 12. Le format A tient dans les deux cas (jusqu'à 84 000, à la limite). Le son et les écarts NMOS consommeraient une partie de la marge.

## 15. Décision attendue (mise à jour du 2026-12-19)

**Plate-forme.** bmarty n'a pas de LOCI réelle : la version Oric ne tournerait que sous **Phosphoric** (seule plate-forme LOCI à sa disposition). Conséquences :
- La vitesse de lecture de la LOCI n'est plus un risque pour lui : Phosphoric la sert sans latence, avec le modèle interne comme avec le vrai firmware co-simulé (6502 figé pendant le travail du firmware). Le programme `CHRONO.TAP` ne servira qu'à quelqu'un qui possède le matériel.
- Les extensions de Phosphoric (`$A7` banque, `$A8` diffuseur, option `--loci-bank`, branche `experiment/loci-coproc-acia-reliable`) peuvent être utilisées si l'on accepte de dépendre de cette branche. Un changement de banque par `$A7` remet le 6502 à zéro ; le basculement à chaud passe par `$A8`.

**Blocages qui restent** (par ordre de poids) :
1. **Mémoire** : 5 à 6 Ko libres avec tout le code en RAM ; le chargement par salle (images de 21 à 31 Ko par niveau réduit) devient la voie la plus simple, sans coût de lecture sous Phosphoric. Le code en banques exige l'extension expérimentale.
2. **Largeur d'écran** : format A (180×150) ou B (144×120), réduction des images à juger visuellement.
3. **Logique du jeu** : jamais mesurée sur Oric (le budget d'image restant en combat est d'environ 38 000 cycles au format A, 51 000 au B, d'après les estimations de dessin).
4. **Réécriture** : dessin (tables de décalage), son (AY), écran et entrées, soit toute la HAL.

Aucun code Oric de plus n'est écrit sans l'accord de bmarty.

**Suite (2026-12-19).** bmarty a demandé de poursuivre par un prototype **dans un autre répertoire** : `~/Projets/OricPOP` (plan dans `docs/PLAN.md` de ce projet). Cette étude et ses outils (`oric/`, `tools/`) restent ici comme référence ; le nouveau projet les reprend sans les copier d'office.
