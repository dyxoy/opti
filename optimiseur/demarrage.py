"""Programmes lancés avec Windows (SPEC.md §5.10, D01) : la même liste et le même interrupteur que le Gestionnaire des
tâches. Couper un programme ne le désinstalle pas."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .actions import REG_BINARY, EcrireValeur, Ruche, Valeur, lire_texte
from .catalogue.fiche import Categorie, Option, Preuve, Relance
from .interdits import raison_cle
from .windows.base import Windows

WINDOWS = r"Software\Microsoft\Windows\CurrentVersion"
APPROUVES = WINDOWS + r"\Explorer\StartupApproved"
COUPE = Valeur(REG_BINARY, bytes([3]) + bytes(11))
SOURCES = ((Ruche.UTILISATEUR, WINDOWS + r"\Run", "Run"), (Ruche.PC, WINDOWS + r"\Run", "Run"),
           (Ruche.PC, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32"))
# Pilotes : coupés, le son, le pavé tactile ou les touches spéciales peuvent ne plus répondre.
PILOTES = re.compile(r"rtkaud|rthdv|realtek|synaptics|syntp|elan|nahimic|dolby|waves|maxxaudio|sonicstudio|hotkey",
                     re.I)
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
                trouves.append(_programme(w, ruche, partie, nom, lire_texte(v)))
    for ruche in Ruche:
        trouves += [_programme(w, ruche, "StartupFolder", nom, "") for nom in w.raccourcis_demarrage(ruche)]
    return sorted(trouves, key=lambda p: (p.nom.lower(), p.option.id))


def _programme(w: Windows, ruche: Ruche, partie: str, nom: str, commande: str) -> Programme:
    cle = f"{APPROUVES}\\{partie}"
    etat = w.lire_valeur(ruche, cle, nom)
    actif = etat is None or not etat.donnees or etat.donnees[0] % 2 == 0
    # Le nom ou le programme suffit à verrouiller.
    motif = raison_cle(ruche.value, cle, nom) or (commande and raison_cle(ruche.value, cle, commande)) or ""
    if not motif and PILOTES.search(f"{nom} {commande}"):
        motif = "pilote"
    affiche = nom.removesuffix(".lnk")
    return Programme(affiche, w.editeur(commande), commande, actif, motif, Option(
        f"D01:{ruche.value}:{partie}:{nom}", Categorie.DEMARRAGE, affiche, "Ne se lance plus tout seul avec Windows.",
        "Ses fonctions en arrière-plan attendent que vous l'ouvriez.", Preuve.COMMUNAUTE, SOURCE,
        (EcrireValeur(ruche, cle, nom, COUPE),), Relance.SESSION))
