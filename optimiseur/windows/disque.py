"""Ce que le logiciel demande au disque. Comme pour Windows : une version réelle, une fausse pour les tests.

Aucune fonction n'ouvre un fichier pour le lire : un fichier OneDrive « en ligne seulement » serait téléchargé."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from .base import ErreurWindows

HORS_LIGNE, RAPPEL_OUVERTURE, RAPPEL_DONNEES = 0x1000, 0x40000, 0x400000
EN_LIGNE_SEULEMENT = HORS_LIGNE | RAPPEL_OUVERTURE | RAPPEL_DONNEES


class Dossier(StrEnum):
    """Les seuls dossiers où le logiciel peut effacer quelque chose. Leur chemin est donné par Windows."""
    TEMP_COMPTE = "temp_compte"
    TEMP_WINDOWS = "temp_windows"
    SHADERS_DIRECTX = "shaders_directx"
    SHADERS_NVIDIA_DX = "shaders_nvidia_dx"
    SHADERS_NVIDIA_GL = "shaders_nvidia_gl"
    SHADERS_NVIDIA = "shaders_nvidia"
    SHADERS_AMD_DX = "shaders_amd_dx"
    SHADERS_AMD_DX12 = "shaders_amd_dx12"
    SHADERS_AMD_VULKAN = "shaders_amd_vulkan"
    SHADERS_AMD_GL = "shaders_amd_gl"


class Genre(StrEnum):
    FICHIER = "fichier"
    DOSSIER = "dossier"
    NUAGE = "nuage"  # dossier géré par OneDrive : il se parcourt normalement
    LIEN = "lien"  # raccourci de dossier, lien : jamais suivi
    INCONNU = "inconnu"


@dataclass(frozen=True)
class Entree:
    nom: str
    genre: Genre
    attributs: int = 0
    taille: int = 0
    date: float = 0.0  # la plus récente entre création et modification


@dataclass(frozen=True)
class CompteOneDrive:
    dossier: str
    professionnel: bool


class Disque(ABC):
    @abstractmethod
    def chemin(self, quoi: Dossier) -> str | None:
        """None : absent, ou remplacé par un lien vers un autre endroit (alors on n'y touche pas)."""

    @abstractmethod
    def lister(self, chemin: str) -> list[Entree]:
        """Lève `ErreurWindows` si le dossier ne peut pas être lu en entier."""

    def supprimer(self, quoi: Dossier, relatif: tuple[str, ...], genre: Genre, avant: float | None) -> None:
        """Un fichier, ou un dossier vide. ``avant`` : refusé s'il a changé depuis cette date."""
        if not isinstance(quoi, Dossier) or genre not in (Genre.FICHIER, Genre.DOSSIER) or not relatif or any(
                n in ("", ".", "..") or set(n) & set('\\/:*?"<>|') for n in relatif):
            raise ErreurWindows("suppression refusée")
        self._supprimer(quoi, relatif, genre, avant)

    @abstractmethod
    def _supprimer(self, quoi: Dossier, relatif: tuple[str, ...], genre: Genre, avant: float | None) -> None: ...

    @abstractmethod
    def corbeille(self) -> tuple[int, int]:
        """(nombre d'éléments, taille en octets)"""

    @abstractmethod
    def vider_corbeille(self) -> None: ...

    @abstractmethod
    def dossiers_personnels(self) -> dict[str, str]:
        """{« Bureau » : son vrai chemin, …}"""

    @abstractmethod
    def comptes_onedrive(self) -> list[CompteOneDrive]: ...

    @abstractmethod
    def onedrive_des_autres(self) -> list[str]:
        """Dossiers OneDrive des autres comptes Windows de ce PC."""
