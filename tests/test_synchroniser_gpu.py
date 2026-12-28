"""La copie de Gpu-auto-tweak : essayée avec deux petits dépôts git locaux, sans Internet."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "synchroniser_gpu", Path(__file__).resolve().parents[1] / "scripts" / "synchroniser_gpu.py")
s = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(s)


def git(dossier: Path, *arguments: str) -> str:
    return subprocess.run(["git", "-c", "user.name=essai", "-c", "user.email=essai@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *arguments],
                          cwd=dossier, check=True, capture_output=True, text=True).stdout.strip()


def publier(source: Path, version: str, fichiers: dict[str, str], annotee: bool = False) -> str:
    for ancien in source.iterdir():
        if ancien.is_file():
            ancien.unlink()
    for nom, texte in fichiers.items():
        (source / nom).write_text(texte, encoding="utf-8", newline="\n")
    git(source, "add", "-A")
    git(source, "commit", "-q", "-m", version)
    git(source, "tag", *(["-a", "-m", version] if annotee else []), version)
    return git(source, "rev-parse", "HEAD")


@pytest.fixture
def depots(tmp_path: Path) -> tuple[Path, Path]:
    source, opti = tmp_path / "source", tmp_path / "opti"
    for d in (source, opti):
        d.mkdir()
        git(d, "init", "-q", "-b", "main")
        git(d, "config", "core.autocrlf", "false")
    git(source, "config", "uploadpack.allowAnySHA1InWant", "true")
    (opti / "README.md").write_text("opti\n", encoding="utf-8")
    git(opti, "add", "-A")
    git(opti, "commit", "-q", "-m", "départ")
    return source, opti


def enregistrer(opti: Path) -> None:
    git(opti, "commit", "-q", "-m", "copie")


def test_copie_puis_mise_a_jour(depots: tuple[Path, Path]) -> None:
    source, opti = depots
    un = publier(source, "v0.1.0", {"a.txt": "1\n", "retire.txt": "x\n"})
    assert s.copier("v0.1.0", un, opti, str(source))
    enregistrer(opti)
    deux = publier(source, "v0.2.0", {"a.txt": "2\n", "nouveau.txt": "y\n"}, annotee=True)
    assert s.copier("v0.2.0", deux, opti, str(source))
    enregistrer(opti)
    assert sorted(f.name for f in (opti / s.DOSSIER).iterdir()) == ["a.txt", "nouveau.txt"]
    assert (opti / s.DOSSIER / "a.txt").read_text(encoding="utf-8") == "2\n"
    assert (opti / "README.md").exists()  # rien d'autre n'est touché
    assert s.verifier(opti)["version"] == "v0.2.0"
    assert git(opti, "rev-parse", f"HEAD:{s.DOSSIER}") == git(source, "rev-parse", "HEAD^{tree}")
    assert not s.copier("v0.2.0", deux, opti, str(source))  # déjà à jour


def test_jamais_de_retour_en_arriere(depots: tuple[Path, Path]) -> None:
    source, opti = depots
    un = publier(source, "v0.9.0", {"a.txt": "1\n"})
    dix = publier(source, "v0.10.0", {"a.txt": "2\n"})
    assert s.copier("v0.10.0", dix, opti, str(source))  # 10 est plus grand que 9, même si « 1 » est avant « 9 »
    enregistrer(opti)
    assert not s.copier("v0.9.0", un, opti, str(source))
    assert s.lire_fiche(opti)["version"] == "v0.10.0"


def test_etiquette_deplacee_refusee(depots: tuple[Path, Path]) -> None:
    source, opti = depots
    un = publier(source, "v0.1.0", {"a.txt": "1\n"})
    s.copier("v0.1.0", un, opti, str(source))
    enregistrer(opti)
    git(source, "tag", "-d", "v0.1.0")
    autre = publier(source, "v0.1.0", {"a.txt": "autre\n"})
    with pytest.raises(s.Refus, match="même commit"):
        s.copier("v0.1.0", autre, opti, str(source))
    with pytest.raises(s.Refus, match="ne désigne pas"):
        s.copier("v0.1.0", un, opti, str(source))


def test_copie_modifiee_a_la_main_refusee(depots: tuple[Path, Path]) -> None:
    source, opti = depots
    un = publier(source, "v0.1.0", {"a.txt": "1\n"})
    s.copier("v0.1.0", un, opti, str(source))
    enregistrer(opti)
    (opti / s.DOSSIER / "a.txt").write_text("à la main\n", encoding="utf-8")
    with pytest.raises(s.Refus, match="modifié ici"):
        s.verifier(opti)
    deux = publier(source, "v0.2.0", {"a.txt": "2\n"})
    with pytest.raises(s.Refus, match="pas enregistrés"):
        s.copier("v0.2.0", deux, opti, str(source))
    git(opti, "commit", "-q", "-am", "modification")
    with pytest.raises(s.Refus, match="modifié ici"):
        s.verifier(opti)


@pytest.mark.parametrize("version", ["v0.1.0-demo26", "0.1.0", "v1.2", "v1.2.3\nautre=1", "main"])
def test_seulement_les_vraies_versions(version: str) -> None:
    with pytest.raises(s.Refus):
        s.numero(version)


def test_copie_du_depot_intacte() -> None:
    """La vraie copie de ce dépôt."""
    s.verifier()


@pytest.mark.parametrize(("publiee", "ici", "voulue"), [
    ("v0.1.0", "v0.1.0", None), ("v0.1.0", "v0.2.0", "v1.0.4"), ("v0.9.0", "v0.10.0", "v1.0.4"), ("v0.2.0", "v0.1.0", None)])
def test_publication_comparee_a_ce_qui_est_publie(publiee, ici, voulue) -> None:
    """Une publication ratée est retentée : seule compte la copie contenue dans la dernière version d'opti."""
    assert s.suivante("v1.0.3", {"version": publiee}, {"version": ici}) == voulue
