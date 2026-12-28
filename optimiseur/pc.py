"""Le PC montré par la fenêtre : le vrai, ou une démonstration où rien n'est modifié."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .catalogue import OPTIONS
from .catalogue.fiche import Option
from .journal import Journal
from .moteur import Moteur
from .secours import tenir_a_jour
from .windows.base import Windows
from .windows.bilan import Bilan
from .windows.disque import Disque

WINDOWS_10 = "windows_10"  # avec celles de `windows/compte.py`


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
    pages_ouvertes: list[str] = field(default_factory=list)

    @property
    def demonstration(self) -> bool:
        return self.dossier_demo is not None

    def options(self, edition: str | None) -> tuple[Option, ...]:
        return OPTIONS if self.essai else tuple(o for o in OPTIONS if o.publiable(edition or ""))


def demonstration(dossier: Path) -> PC:
    from .simulation.pc_demo import bilan_demo, disque_demo, windows_demo

    w = windows_demo()
    ouvertes: list[str] = []
    return PC(w, disque_demo(), Moteur(w, Journal(dossier / "historique.jsonl")), bilan_demo, ouvertes.append,
              dossier_demo=dossier, pages_ouvertes=ouvertes)


def reel() -> PC:
    """Le vrai PC. À tester dans le faux PC (SPEC.md §11, partie B) avant tout autre."""
    from .windows import bilan, commandes, compte
    from .windows.coffre import dossier_protege
    from .windows.fichiers import DisqueReel
    from .windows.reel import WindowsReel

    raison = compte.raison_lecture_seule()
    b = bilan.lire()
    if raison is None and b.windows_11 is not True:
        raison = WINDOWS_10
    w = WindowsReel()
    if raison == compte.SANS_DROITS:  # rien ne sera écrit : l'historique n'a pas besoin d'un dossier protégé
        journal, apres = Journal(Path("historique-absent")), None
    else:
        dossier = dossier_protege("opti")
        journal = Journal(dossier / "historique.jsonl")
        apres = tenir_a_jour(dossier / f"secours-{w.utilisateur}.reg", w.utilisateur)
    return PC(w, DisqueReel(), Moteur(w, journal, apres), bilan.lire, commandes.ouvrir_page, lecture_seule=raison)
