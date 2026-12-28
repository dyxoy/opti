"""Ouvre opti : `python -m optimiseur`. Démonstration par défaut, tant qu'aucune option n'est prouvée (SPEC.md §11).
`--vrai-windows` : le PC où il tourne. Dans le faux PC seulement, avant l'étape 15."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gpu-auto-tweak"))  # lancé depuis les sources


def main() -> int:
    from gpu_tuner.interface.cli import dossier_defaut
    from gpu_tuner.interface.gui import appliquer_sens
    from PySide6.QtWidgets import QApplication

    from . import langue, pc
    from .interface.fenetre import Fenetre

    langue.activer(base=dossier_defaut())
    app = QApplication.instance() or QApplication(sys.argv)
    appliquer_sens()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f = Fenetre(pc.reel() if "--vrai-windows" in sys.argv[1:] else pc.demonstration(Path(d)))
        f.show()
        return app.exec()  # type: ignore[union-attr]


if __name__ == "__main__":
    sys.exit(main())
