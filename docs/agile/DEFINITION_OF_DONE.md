# Définition de « terminé »

Une user story est terminée quand :

- [ ] le code et les scripts sont versionnés dans git (auteur `bmarty <bmarty@mailo.com>`) ;
- [ ] des tests automatisés couvrent le changement et `python3 -m pytest tests/` passe entièrement ;
- [ ] la documentation (`README.md`, `docs/`) est à jour ;
- [ ] le `CHANGELOG.md` local est mis à jour ;
- [ ] le fichier `VERSION` est incrémenté (SemVer) et un tag `vX.Y.Z` est posé ;
- [ ] les critères d'acceptation de la story sont vérifiés.
