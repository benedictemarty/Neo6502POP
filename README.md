# Neo6502POP

Portage du **Prince of Persia** original (Apple II, Jordan Mechner, 1985-1989) vers l'ordinateur rétro **Neo6502** (W65C02 + coprocesseur RP2040).

⚠️ Avertissement : ce programme est un programme généré par Claude Code sous la supervision d'un être humain : il a été utilisé pour améliorer, développer, rendre compatible ou traduire ce logiciel.

## État

Version `0.2.0` : analyse du source, décisions techniques (ADR) et outils de décodage des niveaux et des images. Aucun code exécutable sur Neo6502 pour l'instant.

## Organisation du dépôt

| Chemin | Contenu |
|---|---|
| `upstream/Prince-of-Persia-Apple-II/` | Source d'origine (sous-module git, commit figé `2524355`) |
| `docs/ANALYSE.md` | Analyse technique du source Apple II en vue du portage |
| `docs/adr/` | Décisions d'architecture (ADR) |
| `docs/agile/` | Documents agiles : vision, backlog, sprints, définition de « terminé » |
| `src/` | Code du portage Neo6502 (à venir) |
| `tools/` | Outils de données : `level2json.py` (niveaux → JSON), `imgtab2png.py` (images → PNG), paquet `popdata` |
| `tests/` | Tests automatisés (`pytest`) |

## Démarrage

```bash
git clone --recurse-submodules <url-du-dépôt>
# ou, après un clone simple :
git submodule update --init

python3 -m pytest tests/

# Extraire les données d'origine dans build/
python3 tools/level2json.py          # build/levels/levelNN.json
python3 tools/imgtab2png.py          # build/images/IMG.*.{mono,color}.png
```

Dépendances : Python 3.10+, `pytest`, `Pillow`.

## Droits

Le code source Apple II appartient à Jordan Mechner. Dans son README, il autorise l'étude, la modification et les tentatives d'exécution du code, mais précise que cela **n'accorde aucun droit sur la franchise Prince of Persia**, qui appartient à Ubisoft. Ce dépôt ne recopie pas ce code : il le référence comme sous-module. Projet non commercial, à but d'étude.
