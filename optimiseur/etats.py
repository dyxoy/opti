"""L'état d'une cible : le lire, savoir ce que l'option veut, l'écrire, le remettre (SPEC.md §7.1).

Un état est un dictionnaire simple, enregistré tel quel dans le journal. « Absent » est un état comme un autre."""

from __future__ import annotations

import contextlib
from typing import Any

from . import interdits
from .actions import (
    Action,
    ChoisirAlimentation,
    EcrirePartie,
    EcrireValeur,
    ReglerService,
    RetirerApplication,
    Valeur,
    lire_texte,
    texte,
)
from .windows.base import ErreurWindows, Windows

Etat = dict[str, Any]
ABSENT: Etat = {"present": False}


def _etat_valeur(v: Valeur | None) -> Etat:
    return dict(ABSENT) if v is None else {"present": True, "type": v.type, "donnees": v.donnees.hex()}


def _valeur(e: Etat) -> Valeur | None:
    return Valeur(int(e["type"]), bytes.fromhex(e["donnees"])) if e["present"] else None


# ---------------------------------------------------------------- une partie d'un texte « A=1;B=0; »
def _lire_partie(t: str, partie: str) -> str | None:
    for morceau in t.split(";"):
        nom, egal, contenu = morceau.partition("=")
        if egal and nom.strip().lower() == partie.lower():
            return contenu
    return None


def _changer_partie(t: str, partie: str, contenu: str | None) -> str:
    """Remplace, ajoute ou (None) retire une partie. Les autres ne bougent pas."""
    morceaux, vu = [], False
    for morceau in t.split(";"):
        nom, egal, _ = morceau.partition("=")
        if egal and nom.strip().lower() == partie.lower():
            if contenu is not None and not vu:
                morceaux.append(f"{nom}={contenu}")
            vu = True
        elif morceau:
            morceaux.append(morceau)
    if contenu is not None and not vu:
        morceaux.append(f"{partie}={contenu}")
    return "".join(m + ";" for m in morceaux)


def _texte_de(e: Etat) -> str:
    v = _valeur(e)
    return lire_texte(v) if v is not None else ""


# ---------------------------------------------------------------- lire, vouloir, comparer
def lire(w: Windows, a: Action) -> Etat:
    match a:
        case EcrireValeur():
            return _etat_valeur(w.lire_valeur(a.ruche, a.cle, a.nom))
        case EcrirePartie():
            e = _etat_valeur(w.lire_valeur(a.ruche, a.cle, a.nom))
            return {**e, "partie": _lire_partie(_texte_de(e), a.partie)}
        case ReglerService():
            s = w.lire_service(a.nom)
            return dict(ABSENT) if s is None else {"present": True, "demarrage": int(s.demarrage),
                                                   "differe": s.differe, "en_marche": s.en_marche}
        case RetirerApplication():
            x = w.lire_application(a.nom)
            return dict(ABSENT) if x is None else {"present": True, "version": x.version, "origine": x.origine}
        case ChoisirAlimentation():
            return {"present": True, "plan": w.lire_alimentation()}
    raise TypeError(type(a).__name__)


def existe(w: Windows, a: Action, etat: Etat) -> bool:
    """L'option a un sens sur ce PC (le service, l'application ou le mode d'alimentation existe)."""
    if isinstance(a, ChoisirAlimentation):
        return w.alimentation_existe(a.plan)
    if isinstance(a, EcrireValeur | EcrirePartie):
        # Une clé qui ne pourrait pas être effacée au retour (HKLM, SYSTEM) n'est jamais créée.
        return not any(interdits.raison_cle(a.ruche.value, c, "") for c in w.cles_absentes(a.ruche, a.cle))
    return bool(etat["present"])


def voulu(a: Action, avant: Etat) -> Etat:
    """L'état après l'option, en partant de ``avant``."""
    match a:
        case EcrireValeur():
            return _etat_valeur(a.valeur)
        case EcrirePartie():
            return {**_etat_valeur(texte(_changer_partie(_texte_de(avant), a.partie, a.contenu))), "partie": a.contenu}
        case ReglerService():
            return {"present": True, "demarrage": int(a.demarrage), "differe": False,
                    "en_marche": avant["en_marche"] and not a.arreter}
        case RetirerApplication():
            return dict(ABSENT)
        case ChoisirAlimentation():
            return {"present": True, "plan": a.plan}
    raise TypeError(type(a).__name__)


def pareil(a: Action, x: Etat, y: Etat) -> bool:
    """Même état, pour ce que l'option règle. Pas la marche d'un service : Windows le lance et l'arrête seul."""
    match a:
        case EcrirePartie():
            return x["partie"] == y["partie"]
        case ReglerService():
            return all(x.get(k) == y.get(k) for k in ("present", "demarrage", "differe"))
        case RetirerApplication():
            return x["present"] == y["present"]
    return x == y


# ---------------------------------------------------------------- écrire et remettre
def ecrire(w: Windows, a: Action, etat: Etat) -> None:
    match a:
        case EcrireValeur() | EcrirePartie():
            v = _valeur(etat)
            if v is None:
                w.effacer_valeur(a.ruche, a.cle, a.nom)
            else:
                w.ecrire_valeur(a.ruche, a.cle, a.nom, v)
        case ReglerService():
            w.regler_service(a.nom, etat["demarrage"], etat["differe"])
            s = w.lire_service(a.nom)
            if s is not None and s.en_marche != etat["en_marche"]:
                with contextlib.suppress(ErreurWindows):  # Windows refuse parfois : vrai au prochain démarrage du PC
                    (w.demarrer_service if etat["en_marche"] else w.arreter_service)(a.nom)
        case RetirerApplication():
            (w.remettre_application if etat["present"] else w.retirer_application)(a.nom)
        case ChoisirAlimentation():
            w.choisir_alimentation(etat["plan"])


def remettre(w: Windows, a: Action, origine: Etat, courant: Etat) -> None:
    """Retour à l'état d'origine. Pour une partie de texte, ce que Windows a changé autour depuis est gardé."""
    if isinstance(a, EcrirePartie) and courant != voulu(a, origine) and courant["present"]:
        t = _changer_partie(_texte_de(courant), a.partie, origine["partie"])
        origine = {**(_etat_valeur(texte(t)) if t or origine["present"] else ABSENT), "partie": origine["partie"]}
    ecrire(w, a, origine)
