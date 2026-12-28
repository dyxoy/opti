"""Les textes d'opti. Même méthode que Gpu-auto-tweak (`gpu_tuner/langue.py`) : écrits en français dans `tr("…")`, le
texte français est la clé de sa traduction, dans
`optimiseur/donnees/langues/<code>.json`. Texte absent : anglais, puis français."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from gpu_tuner import langue as gpu

DOSSIER = Path(__file__).resolve().parent / "donnees" / "langues"  # pas celui de gpu_tuner
_textes: dict[str, Any] = {}


def activer(base: Path | None = None, code: str | None = None) -> str:
    """Les deux parties du logiciel parlent toujours la même langue."""
    global _textes
    actif = gpu.activer(code, base=base)
    _textes = {} if actif == gpu.SOURCE else {**_lire(gpu.SECOURS), **_lire(actif)}
    return actif


def _lire(code: str) -> dict[str, Any]:
    try:
        textes = json.loads((DOSSIER / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return textes if isinstance(textes, dict) else {}


def tr(texte: str, /, **valeurs: object) -> str:
    traduit = _textes.get(texte)
    return _ensemble(gpu._remplir(traduit if isinstance(traduit, str) else texte, texte, valeurs))


def _ensemble(t: str) -> str:
    """Français : « : » ou « ? » ne commence jamais une ligne."""
    return re.sub(r" (?=[:;?!»])|(?<=«) ", "\u00a0", t) if gpu.code_actif == gpu.SOURCE else t


def trn(un: str, plusieurs: str, n: int, /, **valeurs: object) -> str:
    francais = (un, plusieurs)[gpu.forme("0-1", n)]
    formes = _textes.get(gpu.cle_pluriel(un, plusieurs))
    traduit = francais
    if isinstance(formes, list) and formes:
        i = gpu.forme(gpu.active().pluriel, n)
        traduit = formes[i] if i < len(formes) else formes[-1]
    return _ensemble(gpu._remplir(traduit, francais, {"n": n, **valeurs}))


def a_traduire(texte: str) -> str:
    return texte


def taille(octets: int) -> str:
    """« 1,4 Go », « 320 Mo »."""
    if octets >= 1 << 30:
        n = f"{octets / (1 << 30):.1f}".removesuffix(".0").replace(".", gpu.active().decimale)
        return tr("{n} Go", n=n)
    return tr("{n} Mo", n=max(round(octets / (1 << 20)), 1 if octets else 0))
