"""L'onglet « Carte graphique » : la fenêtre de Gpu-auto-tweak, telle quelle, dans celle d'opti (SPEC.md §9).

Rien ne se lance avant que la personne n'ouvre l'onglet. Vraie carte : à tester sur le PC."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from .outils import label


class OngletGpu(QWidget):
    def __init__(self, dossier_demo: Path | None) -> None:
        super().__init__()
        self.dossier_demo = dossier_demo  # None : la vraie carte
        self.fenetre: Any = None
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)

    def ouvrir(self) -> None:
        if self.fenetre is not None:
            return
        self.fenetre = self._demonstration(self.dossier_demo) if self.dossier_demo else self._vraie_carte()
        if self.fenetre is not None:
            self.fenetre.setWindowFlags(Qt.WindowType.Widget)
            self.v.addWidget(self.fenetre)
            self.fenetre.show()

    def _demonstration(self, dossier: Path) -> Any:
        from gpu_tuner.interface.accueil import FenetreAccueil

        return FenetreAccueil(dossier / "carte" / "demonstration")

    def _vraie_carte(self) -> Any:
        """Comme `gpu_tuner.interface.gui._vraie_carte`, sans la recherche de mise à jour : c'est opti qui se met à
        jour (SPEC.md §6.1)."""
        from gpu_tuner.interface.accueil import FenetreAccueil
        from gpu_tuner.interface.cartes import CarteReelle
        from gpu_tuner.interface.cli import dossier_defaut
        from gpu_tuner.interface.gui import prevenir_avant_l_extinction, texte_carte_inaccessible
        from gpu_tuner.interface.materiel import Materiel, dossier_materiel
        from gpu_tuner.systeme import communaute, extinction
        from gpu_tuner.systeme.reprise_auto import executer_reel

        dossier = dossier_materiel(dossier_defaut())
        dossier.mkdir(parents=True, exist_ok=True)
        carte = CarteReelle(dossier, materiel=Materiel(communaute=communaute.lire))
        try:
            carte.pilote()
            carte.identifier()
        except Exception as e:  # noqa: BLE001 - pas de carte dédiée, pilote absent…
            while self.v.count():
                self.v.takeAt(0).widget().deleteLater()
            self.v.addWidget(label(texte_carte_inaccessible(e), "alerte"))
            return None
        f = FenetreAccueil(dossier, carte=carte, taches=executer_reel, lire_communaute=communaute.lire,
                           eteindre=extinction.eteindre)
        app = QApplication.instance()
        if app is not None:
            prevenir_avant_l_extinction(app, f)  # type: ignore[arg-type]
        QTimer.singleShot(0, lambda: f.ouverture(lambda: (False, None)))
        return f

    def en_cours(self) -> bool:
        return self.fenetre is not None and self.fenetre.fil is not None and self.fenetre.fil.isRunning()

    def fermer(self, ensuite: Callable[[], object]) -> bool:
        """Faux : une recherche se met en pause ; ``ensuite`` est appelé dès que l'origine est remise."""
        if self.fenetre is None:
            return True
        fil = self.fenetre.fil
        if self.fenetre.close():
            return True
        if fil is not None:
            fil.finished.connect(ensuite, Qt.ConnectionType.UniqueConnection)
        return False
