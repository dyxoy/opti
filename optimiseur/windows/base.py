"""Ce que le moteur demande à Windows. Les méthodes publiques contrôlent la liste noire, puis appellent celles en « _ »,
écrites deux fois : pour le vrai Windows et pour le faux des tests."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from .. import interdits
from ..actions import Demarrage, Ruche, Valeur


class ErreurWindows(Exception):
    """Windows a refusé, ou n'a pas répondu."""


@dataclass(frozen=True)
class Service:
    demarrage: int
    differe: bool
    en_marche: bool


@dataclass(frozen=True)
class Application:
    version: str
    origine: bool  # le paquet d'origine est toujours dans Windows : l'application peut être remise sans Internet


class Constat(StrEnum):
    """Conditions connues d'une option. `Windows.constat` répond None quand il ne sait pas : l'option est refusée."""
    SANS_IMPRIMANTE = "sans_imprimante"
    SANS_FAX = "sans_fax"
    PC_FIXE = "pc_fixe"
    SANS_X3D_DOUBLE = "sans_x3d_double"  # Ryzen X3D à deux blocs : la Game Bar y sert à reconnaître les jeux
    SANS_COMPTE_ENFANT = "sans_compte_enfant"


class Windows(ABC):
    utilisateur: str  # identifiant (SID) du compte Windows en cours

    # ---------------------------------------------------------------- lectures
    @abstractmethod
    def lire_valeur(self, ruche: Ruche, cle: str, nom: str) -> Valeur | None: ...

    @abstractmethod
    def cles_absentes(self, ruche: Ruche, cle: str) -> list[str]:
        """La clé et ses parents qui n'existent pas encore, du plus haut au plus profond."""

    @abstractmethod
    def lister_valeurs(self, ruche: Ruche, cle: str) -> list[str]:
        """Noms des valeurs d'une clé ; vide si elle n'existe pas."""

    @abstractmethod
    def raccourcis_demarrage(self, ruche: Ruche) -> list[str]:
        """Noms des fichiers du dossier « Démarrage » du compte, ou de tout le PC."""

    @abstractmethod
    def editeur(self, commande: str) -> str:
        """L'éditeur annoncé par le programme de cette ligne de commande ; vide si inconnu. Pas une signature."""

    @abstractmethod
    def lire_service(self, nom: str) -> Service | None: ...

    @abstractmethod
    def lire_application(self, nom: str) -> Application | None: ...

    @abstractmethod
    def lire_alimentation(self) -> str: ...

    @abstractmethod
    def alimentation_existe(self, plan: str) -> bool: ...

    @abstractmethod
    def constat(self, quoi: Constat) -> bool | None: ...

    # ---------------------------------------------------------------- écritures, toujours contrôlées
    def ecrire_valeur(self, ruche: Ruche, cle: str, nom: str, valeur: Valeur) -> None:
        interdits.exiger(interdits.raison_cle(ruche.value, cle, nom))
        self._ecrire_valeur(ruche, cle, nom, valeur)

    def effacer_valeur(self, ruche: Ruche, cle: str, nom: str) -> None:
        interdits.exiger(interdits.raison_cle(ruche.value, cle, nom))
        self._effacer_valeur(ruche, cle, nom)

    def effacer_cle_vide(self, ruche: Ruche, cle: str) -> bool:
        """Efface la clé seulement si elle ne contient rien. Faux : elle existe encore."""
        interdits.exiger(interdits.raison_cle(ruche.value, cle, ""))
        return self._effacer_cle_vide(ruche, cle)

    def regler_service(self, nom: str, demarrage: int, differe: bool) -> None:
        interdits.exiger(interdits.raison_service(nom))
        self._regler_service(nom, Demarrage(demarrage), differe)

    def arreter_service(self, nom: str) -> None:
        interdits.exiger(interdits.raison_service(nom))
        self._arreter_service(nom)

    def demarrer_service(self, nom: str) -> None:
        interdits.exiger(interdits.raison_service(nom))
        self._demarrer_service(nom)

    def retirer_application(self, nom: str) -> None:
        interdits.exiger(interdits.raison_application(nom))
        self._retirer_application(nom)

    def remettre_application(self, nom: str) -> None:
        """Depuis le paquet d'origine de Windows, s'il existe. Sinon rien : elle se reprend dans le Store."""
        interdits.exiger(interdits.raison_application(nom))
        self._remettre_application(nom)

    def choisir_alimentation(self, plan: str) -> None:
        self._choisir_alimentation(plan)

    @abstractmethod
    def rafraichir_souris(self) -> None:
        """Windows relit les réglages de la souris tout de suite, sans fermer la session."""

    @abstractmethod
    def _ecrire_valeur(self, ruche: Ruche, cle: str, nom: str, valeur: Valeur) -> None: ...

    @abstractmethod
    def _effacer_valeur(self, ruche: Ruche, cle: str, nom: str) -> None: ...

    @abstractmethod
    def _effacer_cle_vide(self, ruche: Ruche, cle: str) -> bool: ...

    @abstractmethod
    def _regler_service(self, nom: str, demarrage: Demarrage, differe: bool) -> None: ...

    @abstractmethod
    def _arreter_service(self, nom: str) -> None: ...

    @abstractmethod
    def _demarrer_service(self, nom: str) -> None: ...

    @abstractmethod
    def _retirer_application(self, nom: str) -> None: ...

    @abstractmethod
    def _remettre_application(self, nom: str) -> None: ...

    @abstractmethod
    def _choisir_alimentation(self, plan: str) -> None: ...
