"""Programmes lancés avec Windows (SPEC.md §5.10, D01) : la même liste et le même interrupteur que le Gestionnaire des
tâches. Couper un programme ne le désinstalle pas."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .actions import REG_BINARY, REG_EXPAND_SZ, REG_SZ, EcrireValeur, Ruche, Valeur, lire_texte
from .catalogue.fiche import Categorie, Option, Preuve, Relance
from .interdits import ANTIVIRUS, raison_cle
from .windows.base import Windows

WINDOWS = r"Software\Microsoft\Windows\CurrentVersion"
APPROUVES = WINDOWS + r"\Explorer\StartupApproved"
COUPE = Valeur(REG_BINARY, bytes([3]) + bytes(11))
SOURCES = ((Ruche.UTILISATEUR, WINDOWS + r"\Run", "Run"), (Ruche.PC, WINDOWS + r"\Run", "Run"),
           (Ruche.PC, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32"))
# Pilotes : coupés, le son, le pavé tactile ou les touches spéciales peuvent ne plus répondre.
PILOTES = re.compile(r"rtkaud|rthdv|realtek|synaptics|syntp|etdctrl|\belan|nahimic|dolby|\bwaves|maxxaudio|sonicstudio|"
                     r"hotkey", re.I)
# En plus de la liste noire, qui les refuse aussi au moteur : d'autres antivirus et anti-triche.
PROTECTIONS = re.compile(r"anti-?(cheat|virus|malware)|webroot|\bwrsa|comodo|bullguard|zonealarm|hitmanpro|punkbuster|"
                         r"pnkbstr|gameguard|xigncode|\besea", re.I)
COMPTE = re.compile(r"[a-z]:\\users\\[^\\\"]+", re.I)  # « Melanie » contient « elan » : le nom du compte ne compte pas
ILLISIBLE = "illisible"
SOURCE = "https://github.com/Raphire/Win11Debloat"


@dataclass(frozen=True)
class Programme:
    nom: str
    editeur: str  # annoncé par le programme, pas vérifié
    commande: str
    actif: bool
    verrou: str  # vide : peut être coupé ; sinon la raison
    option: Option


def lister(w: Windows) -> list[Programme]:
    trouves: list[Programme] = []
    for ruche, cle, partie in SOURCES:
        for nom in w.lister_valeurs(ruche, cle):
            v = w.lire_valeur(ruche, cle, nom)
            if nom and v is not None:
                trouves.append(_programme(w, ruche, partie, nom, _commande(v)))
    for ruche in Ruche:
        trouves += [_programme(w, ruche, "StartupFolder", nom, "") for nom in w.raccourcis_demarrage(ruche)]
    return sorted(trouves, key=lambda p: (p.nom.lower(), p.option.id))


def _commande(v: Valeur) -> str | None:
    """None : pas un texte. Un programme mal écrit n'empêche pas de lire les autres."""
    try:
        return lire_texte(v) if v.type in (REG_SZ, REG_EXPAND_SZ) else None
    except UnicodeDecodeError:
        return None


def _programme(w: Windows, ruche: Ruche, partie: str, nom: str, lue: str | None) -> Programme:
    commande = lue or ""
    cle = f"{APPROUVES}\\{partie}"
    etat = w.lire_valeur(ruche, cle, nom)
    actif = etat is None or not etat.donnees or etat.donnees[0] % 2 == 0
    # Le nom ou le programme suffit à verrouiller.
    neutre = COMPTE.sub("", re.sub(r"[\0-\x1f]", " ", commande))
    motif = raison_cle(ruche.value, cle, nom) or (neutre and raison_cle(ruche.value, cle, neutre)) or ""
    if not motif and PROTECTIONS.search(f"{nom} {neutre}"):
        motif = ANTIVIRUS
    if not motif and PILOTES.search(f"{nom} {neutre}"):
        motif = "pilote"
    if not motif and lue is None:  # peut-être un antivirus : dans le doute, c'est non
        motif = ILLISIBLE
    affiche = nom.removesuffix(".lnk")
    return Programme(affiche, w.editeur(commande), commande, actif, motif, Option(
        f"D01:{ruche.value}:{partie}:{nom}", Categorie.DEMARRAGE, affiche, "Ne se lance plus tout seul avec Windows.",
        "Ses fonctions en arrière-plan attendent que vous l'ouvriez.", Preuve.COMMUNAUTE, SOURCE,
        (EcrireValeur(ruche, cle, nom, COUPE),), Relance.SESSION))
