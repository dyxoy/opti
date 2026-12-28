# CLAUDE.md — opti

Optimiseur Windows 11 (produit principal). Gpu-auto-tweak en est l'onglet « Carte graphique ». Plan : `SPEC.md`.

## Les deux dépôts
- `gpu-auto-tweak/` est la copie **exacte** d'une vraie version de https://github.com/dyxoy/Gpu-auto-tweak. **Ne jamais la modifier ici** : corriger dans Gpu-auto-tweak, publier sa version, elle arrive seule. `tests/test_synchroniser_gpu.py` échoue sinon.
- `.github/workflows/synchronisation.yml` : chaque heure, cherche une nouvelle vraie version (jamais une démo), la teste sous Linux et Windows, l'enregistre dans `main`, puis lance `publication.yml` d'opti avec le numéro suivant.
- `publication.yml` n'existe pas encore : à écrire avec la première version d'opti (entrée `version`). Sans vraie version d'opti déjà publiée, la synchronisation s'arrête après la copie.
- La première vraie version d'opti : seulement si l'utilisateur la demande clairement. Les suivantes, dues à une mise à jour de Gpu-auto-tweak, partent toutes seules (demande de l'utilisateur, 28/12/2026).

## Commandes
- Copie intacte ? `python scripts/synchroniser_gpu.py verifier`
- Installation : `pip install -e "./gpu-auto-tweak[dev]"` (PySide6, pytest, ruff) et les bibliothèques de Qt (voir `gpu-auto-tweak/CLAUDE.md`)
- Tests d'opti : `python -m pytest -q tests` ; style : `ruff check .` ; contrôle : `python scripts/verifier_ecritures.py`
- Version d'essai pour le faux PC : `.github/workflows/version-essai.yml` (à chaque envoi, à prendre dans « Artifacts » ; rien n'est publié) ; guide : `docs/FAUX_PC.md`
- Démonstration (PC imaginaire) : `python -m optimiseur` ; images de tous les écrans : `python -m tests.galerie dossier`

## Pièges
- Fenêtre : toute lecture ou écriture de Windows passe par `Fenetre.travailler` (hors du fil de Qt, une seule à la fois, refusée pendant une recherche sur la carte). Elle ne se ferme pas au milieu d'un changement.
- L'onglet « Carte graphique » contient la vraie `FenetreAccueil` ; elle se ferme par `OngletGpu.fermer`, sinon l'origine de la carte n'est pas remise.
- Une seule fenêtre d'opti modifie le PC (`coffre.Verrou`, rendu par `PC.fermer`) ; une deuxième est en lecture seule. Tout problème à l'ouverture (`pc.reel`) donne une lecture seule expliquée, jamais un plantage.
- Liens : toujours `QDesktopServices.openUrl` ; sous Windows, `outils.Liens` les fait ouvrir par l'Explorateur, sans les droits administrateur (à tester dans le faux PC).
- Une clé de registre à créer sous un endroit protégé (HKLM\SYSTEM) ne pourrait pas être retirée : l'option devient « sans objet ».
- Programme compilé : Gpu-auto-tweak lance d'autres programmes (surveillant, reprise, démarrage, ventilateurs) cherchés à côté d'`opti.exe` sous leur nom d'origine ; ils sont dans `installateur/opti.spec` et `version-essai.yml`, et `tests/test_compilation.py` les compte.
- Fichiers effacés par poignée (`windows/fichiers.py`), après contrôle du vrai chemin : jamais `unlink` ou `rmtree`.
- Journaux GitHub lisibles : `gh api repos/dyxoy/opti/actions/jobs/<id>/logs`.

## Gpu-auto-tweak
- Depuis `gpu-auto-tweak/`, commandes de son `CLAUDE.md`

## Règles
- Celles de `gpu-auto-tweak/CLAUDE.md` valent ici : jamais de vrai matériel depuis Claude, textes en français dans `tr("…")`, « à tester sur le PC » pour ce qui n'est pas prouvé.
- Liste noire de `SPEC.md` §2.1 : jamais modifiée, même en mode expert.
- Toute écriture passe par `Moteur` puis `windows/base.py`, qui contrôlent chacun la liste noire. Une fiche ne contient que des actions connues, jamais une commande. `verifier_ecritures.py` échoue sinon.
- Rien n'est modifié hors d'un faux PC (`compte.faux_pc`, contrôlé par `pc.reel`) jusqu'à l'étape 15 du SPEC. Ne pas contourner. `tests/test_vrai_windows.py` : machines Windows de GitHub seulement.
- `Option.prouvee` (`catalogue/fiche.py`) : remplie seulement après l'étape 9 du SPEC, édition par édition. Une version publique ne montre que les options prouvées.
- README.md en anglais, README.fr.md en français : modifier les deux.
