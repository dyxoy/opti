# CLAUDE.md — opti

Optimiseur Windows 11 (produit principal). Gpu-auto-tweak en est l'onglet « Carte graphique ». Plan : `SPEC.md`.

## Les deux dépôts
- `gpu-auto-tweak/` est la copie **exacte** d'une vraie version de https://github.com/dyxoy/Gpu-auto-tweak. **Ne jamais la modifier ici** : corriger dans Gpu-auto-tweak, publier sa version, elle arrive seule. `tests/test_synchroniser_gpu.py` échoue sinon.
- `.github/workflows/synchronisation.yml` : chaque heure, cherche une nouvelle vraie version (jamais une démo), la teste sous Linux et Windows, l'enregistre dans `main`, puis lance `publication.yml` d'opti avec le numéro suivant.
- `publication.yml` n'existe pas encore : à écrire avec la première version d'opti (entrée `version`). Sans vraie version d'opti déjà publiée, la synchronisation s'arrête après la copie.
- La première vraie version d'opti : seulement si l'utilisateur la demande clairement. Les suivantes, dues à une mise à jour de Gpu-auto-tweak, partent toutes seules (demande de l'utilisateur, 28/12/2026).

## Commandes
- Copie intacte ? `python scripts/synchroniser_gpu.py verifier`
- Tests d'opti : `python -m pytest -q tests`
- Gpu-auto-tweak : depuis `gpu-auto-tweak/`, commandes de son `CLAUDE.md`

## Règles
- Celles de `gpu-auto-tweak/CLAUDE.md` valent ici : jamais de vrai matériel depuis Claude, textes en français dans `tr("…")`, « à tester sur le PC » pour ce qui n'est pas prouvé.
- Liste noire de `SPEC.md` §2.1 : jamais modifiée, même en mode expert.
- README.md en anglais, README.fr.md en français : modifier les deux.
