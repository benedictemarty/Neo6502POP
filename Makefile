# Prince of Persia pour Neo6502 : raccourcis. `make` seul affiche l'aide.
PYTHON ?= python3
LEVEL  ?=

.PHONY: help run neo-run test carte

help:
	@echo "make run                écran titre, menu et jeu dans l'émulateur Trinity (fermer la fenêtre pour quitter)"
	@echo "make run LEVEL=1..14    lance directement ce niveau, sans l'écran titre"
	@echo "make neo-run            même chose que make run"
	@echo "make test               lance tous les tests (environ 15 minutes)"
	@echo "make carte              prépare les fichiers pour la carte dans build/carte"

run:
	$(PYTHON) tools/play.py $(if $(LEVEL),--level $(LEVEL))

neo-run: run

test:
	$(PYTHON) -m pytest tests/ -q -p no:cacheprovider

carte:
	$(PYTHON) tools/build_carte.py
