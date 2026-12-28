"""Ce qu'une option a le droit de faire (SPEC.md §6.1). La liste est fermée : pas de commande libre, pas de fichier à
écrire. Une fiche du catalogue ne contient que ces actions ; `interdits.py` les contrôle, `windows/` les exécute."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import IntEnum, StrEnum
from typing import Any


class Ruche(StrEnum):
    UTILISATEUR = "HKCU"
    PC = "HKLM"


class Demarrage(IntEnum):
    """Mode de démarrage d'un service (valeurs de Windows)."""
    AUTOMATIQUE = 2
    MANUEL = 3
    DESACTIVE = 4


REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD = 1, 2, 3, 4


@dataclass(frozen=True)
class Valeur:
    """Une valeur du registre, telle quelle : le type de Windows et les octets exacts."""
    type: int
    donnees: bytes


def nombre(n: int) -> Valeur:
    return Valeur(REG_DWORD, n.to_bytes(4, "little"))


def texte(t: str) -> Valeur:
    return Valeur(REG_SZ, t.encode("utf-16-le") + b"\0\0")


def lire_texte(v: Valeur) -> str:
    return v.donnees.decode("utf-16-le", errors="surrogatepass").split("\0", 1)[0]


@dataclass(frozen=True)
class EcrireValeur:
    ruche: Ruche
    cle: str
    nom: str
    valeur: Valeur


@dataclass(frozen=True)
class EcrirePartie:
    """Une partie d'un texte « A=1;B=0; ». Les autres parties, écrites par Windows, sont gardées."""
    ruche: Ruche
    cle: str
    nom: str
    partie: str
    contenu: str


@dataclass(frozen=True)
class ReglerService:
    nom: str
    demarrage: Demarrage
    arreter: bool = True


@dataclass(frozen=True)
class RetirerApplication:
    """Retire l'application pour l'utilisateur en cours. Ses données sont perdues."""
    nom: str


@dataclass(frozen=True)
class ChoisirAlimentation:
    plan: str


Action = EcrireValeur | EcrirePartie | ReglerService | RetirerApplication | ChoisirAlimentation
TYPES: dict[str, type] = {t.__name__: t for t in (EcrireValeur, EcrirePartie, ReglerService, RetirerApplication,
                                                  ChoisirAlimentation)}


def cible(a: Action) -> tuple[str, ...]:
    """Ce que l'action touche : deux options ne doivent jamais avoir la même cible."""
    match a:
        case EcrireValeur():
            return ("registre", a.ruche.value, a.cle.lower(), a.nom.lower())
        case EcrirePartie():
            return ("registre", a.ruche.value, a.cle.lower(), a.nom.lower(), a.partie.lower())
        case ReglerService():
            return ("service", a.nom.lower())
        case RetirerApplication():
            return ("application", a.nom.lower())
        case ChoisirAlimentation():
            return ("alimentation",)
    raise TypeError(f"action inconnue : {type(a).__name__}")


def de_l_utilisateur(a: Action) -> bool:
    """L'action ne concerne que le compte Windows en cours."""
    return isinstance(a, RetirerApplication) or getattr(a, "ruche", None) is Ruche.UTILISATEUR


def en_dict(a: Action) -> dict[str, Any]:
    d = asdict(a)
    if isinstance(a, EcrireValeur):
        d["valeur"] = {"type": a.valeur.type, "donnees": a.valeur.donnees.hex()}
    return {"quoi": type(a).__name__, **d}


def depuis_dict(d: dict[str, Any]) -> Action:
    champs = {k: v for k, v in d.items() if k != "quoi"}
    if "valeur" in champs:
        champs["valeur"] = Valeur(int(champs["valeur"]["type"]), bytes.fromhex(champs["valeur"]["donnees"]))
    if "ruche" in champs:
        champs["ruche"] = Ruche(champs["ruche"])
    if "demarrage" in champs:
        champs["demarrage"] = Demarrage(champs["demarrage"])
    return TYPES[d["quoi"]](**champs)
