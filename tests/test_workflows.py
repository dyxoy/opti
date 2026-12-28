"""Les fichiers de GitHub Actions : une ligne « nom: valeur » dont la valeur contient « : » les rend illisibles, et GitHub
ne lance alors aucun test. Contrôle simple, sans bibliothèque de plus."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

FICHIERS = sorted((Path(__file__).resolve().parents[1] / ".github" / "workflows").glob("*.yml"))


def lignes_illisibles(texte: str) -> list[str]:
    mauvaises, bloc = [], None  # bloc : décalage de la clé d'un texte sur plusieurs lignes (« run: | »)
    for ligne in texte.splitlines():
        decalage = len(ligne) - len(ligne.lstrip())
        if not ligne.strip() or bloc is not None and decalage > bloc:
            continue
        bloc = None
        m = re.match(r"\s*(?:- )?[\w.-]+:\s+(.*)$", ligne)
        if m is None or ligne.lstrip().startswith("#"):
            continue
        valeur = re.split(r"\s#", m[1])[0].strip()
        if valeur in ("|", ">", "|-", ">-"):
            bloc = decalage
        elif valeur[:1] not in ('"', "'", "[", "{") and re.search(r":(\s|$)", valeur):
            mauvaises.append(ligne.strip())
    return mauvaises


@pytest.mark.parametrize("fichier", FICHIERS, ids=lambda f: f.name)
def test_lisible(fichier):
    assert lignes_illisibles(fichier.read_text(encoding="utf-8")) == []


def test_le_controle_voit_l_erreur():
    assert lignes_illisibles("a:\n  - name: 61 Mo : trop\n    run: pip install :all: -r x\n") != []
    assert lignes_illisibles('a:\n  - name: "61 Mo : trop"\n    run: |\n      echo a: b\n    if: x == 1  # a : b\n') == []
