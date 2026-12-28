"""Copie de Gpu-auto-tweak dans ce dépôt, tenue à jour toute seule.

Le dossier `gpu-auto-tweak/` est la copie EXACTE d'une version publiée de https://github.com/dyxoy/Gpu-auto-tweak.
On ne le modifie jamais à la main : une correction se fait dans Gpu-auto-tweak, puis elle arrive ici avec sa version
suivante. `gpu-auto-tweak.json` note la version, le commit et l'empreinte (« arbre » git) de la copie.

Seules les vraies versions (vX.Y.Z) sont suivies, jamais les démos (vX.Y.Z-demoN).

    python scripts/synchroniser_gpu.py chercher    une version plus récente est-elle publiée ? (lecture seule)
    python scripts/synchroniser_gpu.py copier vX.Y.Z <commit>    remplace la copie, sans faire de commit
    python scripts/synchroniser_gpu.py suivante vX.Y.Z <fiche de cette version>    numéro d'opti à publier, ou rien
    python scripts/synchroniser_gpu.py verifier    la copie est-elle intacte ? (sans Internet)

Lancé par `.github/workflows/synchronisation.yml`. Code de sortie 0 si tout va bien, 1 sinon.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DEPOT = "dyxoy/Gpu-auto-tweak"
ADRESSE = f"https://github.com/{DEPOT}"
DOSSIER = "gpu-auto-tweak"
FICHE = "gpu-auto-tweak.json"
VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
COMMIT = re.compile(r"[0-9a-f]{40}")


class Refus(Exception):
    """La copie ne peut pas être faite sans risque : rien n'est changé."""


def numero(version: str) -> tuple[int, ...]:
    trouve = VERSION.fullmatch(version)
    if not trouve:
        raise Refus(f"« {version} » n'est pas une vraie version (vX.Y.Z)")
    return tuple(int(n) for n in trouve.groups())


def git(*arguments: str, racine: Path = RACINE) -> str:
    fait = subprocess.run(["git", *arguments], cwd=racine, check=False, capture_output=True, text=True,
                          encoding="utf-8")
    if fait.returncode:
        raise Refus(f"git {arguments[0]} : {fait.stderr.strip()}")
    return fait.stdout.strip()


def lire_fiche(racine: Path = RACINE) -> dict[str, str] | None:
    fichier = racine / FICHE
    return json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else None


def derniere_version() -> str:
    """La dernière vraie version publiée (GitHub n'y met ni les brouillons ni les pré-versions)."""
    demande = urllib.request.Request(f"https://api.github.com/repos/{DEPOT}/releases/latest",
                                     headers={"Accept": "application/vnd.github+json"})
    if jeton := os.environ.get("GITHUB_TOKEN"):
        demande.add_header("Authorization", f"Bearer {jeton}")
    with urllib.request.urlopen(demande, timeout=30) as reponse:
        version = json.load(reponse)["tag_name"]
    numero(version)
    return version


def commit_de(version: str, adresse: str = ADRESSE) -> str:
    """Le commit de l'étiquette. « ^{} » : celui que désigne une étiquette annotée."""
    lignes = dict(reversed(ligne.split("\t")) for ligne in
                  git("ls-remote", adresse, f"refs/tags/{version}", f"refs/tags/{version}^{{}}").splitlines())
    commit = lignes.get(f"refs/tags/{version}^{{}}") or lignes.get(f"refs/tags/{version}")
    if not commit:
        raise Refus(f"étiquette {version} introuvable")
    return commit


def a_copier(fiche: dict[str, str] | None, version: str, commit: str) -> bool:
    """Vrai si cette version est plus récente que la copie. Une version publiée ne change jamais de contenu."""
    if fiche is None or numero(version) > numero(fiche["version"]):
        return True
    if version == fiche["version"] and commit != fiche["commit"]:
        raise Refus(f"l'étiquette {version} ne désigne plus le même commit : à regarder avant toute copie")
    return False


def copier(version: str, commit: str, racine: Path = RACINE, adresse: str = ADRESSE) -> bool:
    """Remplace la copie. Faux si elle est déjà à jour."""
    if not COMMIT.fullmatch(commit):
        raise Refus(f"commit invalide : {commit}")
    if commit_de(version, adresse) != commit:
        raise Refus(f"{version} ne désigne pas {commit}")
    if not a_copier(lire_fiche(racine), version, commit):
        return False
    if git("status", "--porcelain", racine=racine):
        raise Refus("des fichiers ne sont pas enregistrés dans git : la copie pourrait les écraser")
    git("fetch", "--quiet", "--no-tags", "--depth=1", adresse, commit, racine=racine)
    if git("ls-files", DOSSIER, racine=racine):
        git("rm", "-r", "--quiet", DOSSIER, racine=racine)
    git("read-tree", f"--prefix={DOSSIER}/", "-u", commit, racine=racine)
    arbre = git("rev-parse", f"{commit}^{{tree}}", racine=racine)
    fiche = {"depot": ADRESSE, "version": version, "commit": commit, "arbre": arbre}
    (racine / FICHE).write_text(json.dumps(fiche, indent=2) + "\n", encoding="utf-8", newline="\n")
    git("add", FICHE, racine=racine)
    verifier(racine)
    return True


def verifier(racine: Path = RACINE) -> dict[str, str]:
    """La copie préparée ou enregistrée est, au bit près, celle de la fiche ; aucun fichier n'y a été touché."""
    fiche = lire_fiche(racine)
    if fiche is None:
        raise Refus(f"{FICHE} absent")
    numero(fiche["version"])
    ecrit = git("write-tree", f"--prefix={DOSSIER}/", racine=racine)
    if ecrit != fiche["arbre"]:
        raise Refus(f"{DOSSIER}/ a été modifié ici. Les corrections se font dans {ADRESSE}")
    if touches := git("diff", "--name-only", "--", DOSSIER, racine=racine):
        raise Refus(f"{DOSSIER}/ a été modifié ici :\n{touches}")
    return fiche


def suivante(derniere: str, publiee: dict[str, str], ici: dict[str, str] | None) -> str | None:
    """La version d'opti à publier, si la dernière (``derniere``, fiche ``publiee``) n'a pas la copie d'ici. Comparé à ce
    qui est vraiment publié : une publication ratée est donc retentée à l'heure suivante."""
    if ici is None or numero(ici["version"]) <= numero(publiee["version"]):
        return None
    a, b, c = numero(derniere)
    return f"v{a}.{b}.{c + 1}"


def sortie(**valeurs: str) -> None:
    """Résultats pour l'étape suivante de GitHub Actions, et à l'écran."""
    lignes = "".join(f"{cle}={valeur}\n" for cle, valeur in valeurs.items())
    print(lignes, end="")
    if fichier := os.environ.get("GITHUB_OUTPUT"):
        with open(fichier, "a", encoding="utf-8") as f:
            f.write(lignes)


def main(arguments: list[str]) -> int:
    try:
        match arguments:
            case ["chercher"]:
                version = derniere_version()
                commit = commit_de(version)
                sortie(nouvelle=str(a_copier(lire_fiche(), version, commit)).lower(), version=version, commit=commit)
            case ["copier", version, commit]:
                print(f"copie de {version}" if copier(version, commit) else f"{version} : déjà à jour")
            case ["suivante", derniere, fichier]:
                print(suivante(derniere, json.loads(Path(fichier).read_text(encoding="utf-8")), lire_fiche()) or "")
            case ["verifier"]:
                print(f"OK : {DOSSIER}/ est la copie exacte de {verifier()['version']}")
            case _:
                print(__doc__)
                return 1
    except (Refus, OSError) as e:
        print(f"REFUS : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
