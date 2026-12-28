"""Images des écrans d'opti : `python -m tests.galerie dossier`. Démonstration, sans écran."""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gpu-auto-tweak"))


def attendre(f, delai_s: float = 20.0) -> None:
    from PySide6.QtWidgets import QApplication

    fin = time.monotonic() + delai_s
    while f.travail is not None:
        QApplication.processEvents()
        assert time.monotonic() < fin, "la fenêtre travaille encore"
    QApplication.processEvents()


def main(dossier: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from optimiseur import nettoyage, pc
    from optimiseur.interface.fenetre import ACCUEIL, CARTE, HISTORIQUE, NETTOYAGE, Fenetre

    app = QApplication.instance() or QApplication([])
    dossier.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        f = Fenetre(pc.demonstration(Path(d)), confirmer=lambda *_: True)
        f.informer = lambda *_: None
        f.resize(1280, 860)
        f.show()
        attendre(f)

        def image(nom: str) -> None:
            app.processEvents()
            f.grab().save(str(dossier / f"{nom}.png"))

        f.lignes["P01"]._detail()
        for cle in (ACCUEIL, "confidentialite", "applications", "jeux", "onedrive_edge", "demarrage", CARTE):
            f.aller(cle)
            image(cle)
        f.aller("onedrive_edge")
        f.verifier_onedrive()
        attendre(f)
        zone = f.pile.currentWidget()
        zone.verticalScrollBar().setValue(10_000)
        image("onedrive_verifie")
        f.aller(NETTOYAGE)
        for e in nettoyage.ELEMENTS:
            f.calculer(e)
            attendre(f)
        image(NETTOYAGE)
        f.cocher(("P01", "P02", "S03", next(i for i, x in f.lignes.items() if x.option.nom == "Pense-bêtes")))
        f.montrer_resume()
        image("resume")
        f.accord.setChecked(True)
        f.b_appliquer.click()
        attendre(f)
        image("resultat")
        f.aller(HISTORIQUE)
        image(HISTORIQUE)
        f.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
