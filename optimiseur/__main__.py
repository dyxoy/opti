"""Ouvre opti : `python -m optimiseur`, ou `opti.exe` (version d'essai).

Dans un faux PC (machine virtuelle), il lit et modifie ce Windows. Partout ailleurs : démonstration sur un PC imaginaire,
jusqu'à l'étape 15 (SPEC.md §11). `--demonstration` la demande toujours."""

from __future__ import annotations

import contextlib
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pc import PC

if not getattr(sys, "frozen", False):  # lancé depuis les sources
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gpu-auto-tweak"))


def _pc(dossier: Path, demonstration: bool) -> PC:
    from . import pc

    if sys.platform == "win32" and not demonstration:
        with contextlib.suppress(pc.PasUnFauxPC):
            return pc.reel()
    return pc.demonstration(dossier)


def main() -> int:
    from gpu_tuner.interface.cli import dossier_defaut
    from gpu_tuner.interface.gui import appliquer_sens
    from PySide6.QtWidgets import QApplication, QMessageBox

    from . import langue
    from .interface.fenetre import Fenetre
    from .windows.base import ErreurWindows

    langue.activer(base=dossier_defaut())
    app = QApplication.instance() or QApplication(sys.argv)
    appliquer_sens()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        try:
            f = Fenetre(_pc(Path(d), "--demonstration" in sys.argv[1:]))
        except ErreurWindows as e:
            if "--verifier" not in sys.argv[1:]:
                QMessageBox.critical(None, "opti", langue.tr("opti ne peut pas lire ce Windows : {raison}", raison=e))
            return 4
        f.show()
        if "--verifier" in sys.argv[1:]:  # contrôle du programme compilé, sur GitHub : s'ouvre, lit, se ferme
            while f.travail is not None:
                app.processEvents()
            lu = f.bilan.windows is not None and not f.pc.demonstration
            f.close()
            return 0 if lu else 3
        return app.exec()  # type: ignore[union-attr]


if __name__ == "__main__":
    sys.exit(main())
