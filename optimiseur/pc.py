"""Le PC montré par la fenêtre : le vrai, ou une démonstration où rien n'est modifié."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from .catalogue import OPTIONS
from .catalogue.fiche import Option
from .essais import Essais
from .journal import Journal
from .moteur import Moteur
from .secours import tenir_a_jour
from .windows.base import ErreurWindows, Windows
from .windows.bilan import Bilan
from .windows.disque import Disque

if TYPE_CHECKING:
    from .windows.coffre import Verrou


class PasUnFauxPC(Exception):
    """Version d'essai : rien n'est jamais modifié hors d'une machine virtuelle."""


# Raisons de ne rien modifier, avec celles de `windows/compte.py`.
WINDOWS_10, INCONNU, DOSSIER, DEJA_OUVERT = "windows_10", "inconnu", "dossier", "deja_ouvert"


@dataclass
class PC:
    windows: Windows
    disque: Disque
    moteur: Moteur
    lire_bilan: Callable[[], Bilan]
    ouvrir_page: Callable[[str], None]
    dossier_demo: Path | None = None  # démonstration : son dossier
    lecture_seule: str | None = None  # pourquoi rien ne peut être modifié
    # Version d'essai : toutes les options sont montrées. Version publique : seulement celles prouvées ici.
    essai: bool = True
    edition: str | None = None  # de ce Windows
    pages_ouvertes: list[str] = field(default_factory=list)
    essais: Essais | None = None  # faux PC seulement
    verrou: Verrou | None = None  # rendu à la fermeture

    @property
    def demonstration(self) -> bool:
        return self.dossier_demo is not None

    def options(self) -> tuple[Option, ...]:
        return OPTIONS if self.essai else tuple(o for o in OPTIONS if o.publiable(self.edition or ""))

    def fermer(self) -> None:
        if self.verrou is not None:
            self.verrou.rendre()


def demonstration(dossier: Path) -> PC:
    from .simulation.pc_demo import bilan_demo, disque_demo, windows_demo

    w = windows_demo()
    ouvertes: list[str] = []
    return PC(w, disque_demo(), Moteur(w, Journal(dossier / "historique.jsonl")), bilan_demo, ouvertes.append,
              dossier_demo=dossier, pages_ouvertes=ouvertes)


def reel() -> PC:
    """Le Windows où le logiciel tourne. Dans un faux PC seulement, jusqu'à l'étape 15 (SPEC.md §11)."""
    from .windows import bilan, commandes, compte

    if not compte.faux_pc():
        raise PasUnFauxPC
    from .windows.coffre import DejaOuvert, Verrou, dossier_protege
    from .windows.fichiers import DisqueReel
    from .windows.reel import WindowsReel

    try:
        raison = compte.raison_lecture_seule()
    except ErreurWindows:
        raison = INCONNU
    b = bilan.lire()
    if raison is None and b.windows_11 is not True:
        raison = WINDOWS_10
    w = WindowsReel()
    dossier, journal, apres, verrou = None, Journal(Path("historique-absent")), None, None
    if raison != compte.SANS_DROITS:  # sans eux, rien ne sera écrit : pas besoin d'un dossier protégé
        try:
            dossier = dossier_protege("opti")
            verrou = Verrou(dossier)
        except DejaOuvert:
            raison = raison or DEJA_OUVERT
        except ErreurWindows:
            raison = raison or DOSSIER
    if dossier is not None:
        journal = Journal(dossier / "historique.jsonl")
        apres = tenir_a_jour(dossier / f"secours-{w.utilisateur}.reg", w.utilisateur)
    moteur = Moteur(w, journal, apres)
    essais = Essais(moteur, OPTIONS, dossier, compte.demarre_le, time.time) if dossier and raison is None else None
    return PC(w, DisqueReel(), moteur, bilan.lire, commandes.ouvrir_page, lecture_seule=raison, essais=essais,
              edition=b.edition, verrou=verrou)
