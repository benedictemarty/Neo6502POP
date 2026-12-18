# Prince of Persia pour Neo6502 : raccourcis. `make` seul affiche l'aide.
PYTHON ?= python3
LEVEL  ?= 1

.PHONY: help run test carte

help:
	@echo "make run [LEVEL=1..14]  lance le jeu dans l'émulateur Trinity (fenêtre ; fermer pour quitter)"
	@echo "make test               lance tous les tests (environ 15 minutes)"
	@echo "make carte              prépare les fichiers pour la carte dans build/carte"

run:
	$(PYTHON) tools/play.py --level $(LEVEL)

test:
	$(PYTHON) -m pytest tests/ -q -p no:cacheprovider

carte:
	$(PYTHON) tools/build_carte.py
