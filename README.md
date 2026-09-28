# Neo6502POP

Portage du **Prince of Persia** original (Apple II, Jordan Mechner, 1985-1989) vers l'ordinateur rétro **Neo6502** (W65C02 + coprocesseur RP2040).

⚠️ Avertissement : ce programme est un programme généré par Claude Code sous la supervision d'un être humain : il a été utilisé pour améliorer, développer, rendre compatible ou traduire ce logiciel.

## État

Version `0.1.0` : initialisation du projet et analyse du code source d'origine. Aucun code exécutable sur Neo6502 pour l'instant.

## Organisation du dépôt

| Chemin | Contenu |
|---|---|
| `upstream/Prince-of-Persia-Apple-II/` | Source d'origine (sous-module git, commit figé `2524355`) |
| `docs/ANALYSE.md` | Analyse technique du source Apple II en vue du portage |
| `docs/agile/` | Documents agiles : vision, backlog, sprints, définition de « terminé » |
| `src/` | Code du portage Neo6502 (à venir) |
| `tools/` | Scripts de conversion des données (à venir) |
| `tests/` | Tests automatisés (`pytest`) |

## Démarrage

```bash
git clone --recurse-submodules <url-du-dépôt>
# ou, après un clone simple :
git submodule update --init

python3 -m pytest tests/
```

## Droits

Le code source Apple II appartient à Jordan Mechner. Dans son README, il autorise l'étude, la modification et les tentatives d'exécution du code, mais précise que cela **n'accorde aucun droit sur la franchise Prince of Persia**, qui appartient à Ubisoft. Ce dépôt ne recopie pas ce code : il le référence comme sous-module. Projet non commercial, à but d'étude.
