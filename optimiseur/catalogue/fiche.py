"""La forme d'une fiche."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ..actions import Action, RetirerApplication
from ..windows.base import Constat


class Categorie(StrEnum):
    CONFIDENTIALITE = "confidentialite"
    PUBLICITES = "publicites"
    RECHERCHE = "recherche"
    IA = "ia"
    ONEDRIVE_EDGE = "onedrive_edge"
    JEUX = "jeux"
    SERVICES = "services"
    APPLICATIONS = "applications"
    DEMARRAGE = "demarrage"  # programmes lancés avec Windows, lus sur le PC (`demarrage.py`)


class Preuve(StrEnum):
    """D'où vient le réglage (SPEC.md, « Signes utilisés »)."""
    MICROSOFT = "microsoft"  # page de Microsoft lue
    LIMITEE = "limitee"  # Microsoft, mais seulement pour Entreprise et Éducation
    COMMUNAUTE = "communaute"  # outils libres connus : hypothèse à confirmer


class Relance(StrEnum):
    """Quand l'effet se voit."""
    AUCUNE = "aucune"
    SESSION = "session"
    PC = "pc"
    EDGE = "edge"


@dataclass(frozen=True)
class Option:
    id: str
    categorie: Categorie
    nom: str  # ce que la personne lit d'abord
    effet: str  # ce que ça fait
    casse: str  # ce que ça peut casser
    preuve: Preuve
    source: str  # page de Microsoft, ou outil libre d'où vient le réglage
    actions: tuple[Action, ...]
    relance: Relance = Relance.SESSION
    conditions: tuple[Constat, ...] = ()
    # Éditions de Windows où l'option a été prouvée dans le faux PC (SPEC.md §11, étape 9). Vide : jamais proposée dans
    # une version publique.
    prouvee: frozenset[str] = frozenset()

    @property
    def reversible(self) -> bool:
        """Faux : quelque chose est perdu pour toujours (les données d'une application)."""
        return not any(isinstance(a, RetirerApplication) for a in self.actions)

    def publiable(self, edition: str) -> bool:
        return edition in self.prouvee
