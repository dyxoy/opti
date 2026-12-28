"""Petits morceaux de fenêtre, dans le style de Gpu-auto-tweak."""

from __future__ import annotations

import contextlib
import sys
import threading
from collections.abc import Callable
from typing import Any

from gpu_tuner.interface.accueil import ICONES, _bouton, _label, _vider
from PySide6.QtCore import QDir, QObject, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

label, bouton, vider = _label, _bouton, _vider

STYLE = f"""
QListWidget#menu {{ background: rgba(0, 0, 0, 0.25); border: none; border-right: 1px solid #2c2140; outline: none;
    padding: 10px 0; font-size: 15px; font-weight: 600; }}
QListWidget#menu::item {{ padding: 9px 18px; color: #9a8fb8; border-left: 3px solid transparent; }}
QListWidget#menu::item:hover {{ color: #ece6ff; background: rgba(255, 255, 255, 0.04); }}
QListWidget#menu::item:selected {{ color: #ffffff; background: rgba(143, 69, 255, 0.18); border-left: 3px solid #ff8a1f; }}
QFrame#ligne {{ background: rgba(255, 255, 255, 0.04); border: 1px solid #2c2140; border-radius: 12px; }}
QFrame#danger {{ background: rgba(255, 46, 77, 0.08); border: 2px solid #ff2e4d; border-radius: 12px; }}
QFrame#bandeau {{ background: rgba(255, 138, 31, 0.14); border-bottom: 1px solid #ff8a1f; }}
QFrame#profil {{ background: rgba(255, 255, 255, 0.04); border: 2px solid #8f45ff; border-radius: 14px; }}
QLabel#nom_option {{ color: #ffffff; font-size: 16px; font-weight: 700; }}
QLabel#titre_page {{ color: #ffffff; font-size: 24px; font-weight: 700; }}
QLabel#fait {{ color: #6fe3a1; font-weight: 600; }}
QLabel#pas_fait {{ color: #9a8fb8; font-weight: 600; }}
QLabel#rouge {{ color: #ff6a80; font-weight: 600; }}
QPushButton#principal {{ border: none; color: white; font-size: 16px; font-weight: 700; padding: 10px 22px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff2e4d, stop:1 #ff8a1f); }}
QPushButton#principal:disabled {{ background: #2a2238; color: #5e5478; }}
QPushButton:checked {{ border: 2px solid #ff8a1f; background: rgba(255, 138, 31, 0.25); }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border-radius: 5px; border: 2px solid #6b5a8f; background: #1f1630; }}
QCheckBox::indicator:hover {{ border-color: #c07bff; }}
QCheckBox::indicator:checked {{ border-color: #ff8a1f; image: url("{ICONES.as_posix()}/coche.png");
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff2e4d, stop:1 #ff8a1f); }}
QCheckBox::indicator:disabled {{ border-color: #2a2238; background: #16101f; }}
"""


def cadre(nom: str = "ligne") -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName(nom)
    v = QVBoxLayout(f)
    v.setContentsMargins(18, 14, 18, 14)
    v.setSpacing(6)
    return f, v


def page() -> tuple[QScrollArea, QVBoxLayout]:
    """Une page qui défile : un texte long, une petite fenêtre ou une autre langue ne coupe jamais rien."""
    zone, w = QScrollArea(), QWidget()
    zone.setObjectName("defil")
    zone.setWidgetResizable(True)
    zone.setFrameShape(QFrame.Shape.NoFrame)
    w.setObjectName("page")
    v = QVBoxLayout(w)
    v.setContentsMargins(28, 22, 28, 22)
    v.setSpacing(10)
    v.setAlignment(Qt.AlignmentFlag.AlignTop)
    zone.setWidget(w)
    return zone, v


class Liens(QObject):
    """Sous Windows, tous les liens de la fenêtre, onglet « Carte graphique » compris, passent par l'Explorateur : ouvert
    directement, le navigateur aurait les droits administrateur d'opti."""
    def __init__(self) -> None:
        super().__init__()
        if sys.platform == "win32":
            self.brancher()

    def brancher(self) -> None:
        for genre in ("http", "https", "file"):
            QDesktopServices.setUrlHandler(genre, self, "ouvrir")

    @Slot(QUrl)
    def ouvrir(self, lien: QUrl) -> None:
        from ..windows.base import ErreurWindows
        from ..windows.commandes import ouvrir_lien

        with contextlib.suppress(ErreurWindows):  # la page ne s'ouvre pas : rien d'autre à faire
            ouvrir_lien(QDir.toNativeSeparators(lien.toLocalFile()) if lien.isLocalFile() else lien.toString())


class Travail(QObject):
    """Une action longue hors de la fenêtre, qui reste vivante. Une seule à la fois (`Fenetre.travailler`)."""
    fini = Signal(object, object)  # résultat, erreur

    def lancer(self, action: Callable[[], Any]) -> None:
        def faire() -> None:
            resultat = erreur = None
            try:
                resultat = action()
            except Exception as e:  # noqa: BLE001 - montrée dans la fenêtre
                erreur = e
            try:
                self.fini.emit(resultat, erreur)
            except RuntimeError:  # fenêtre fermée entre-temps
                return

        self.fil = threading.Thread(target=faire)  # pas « daemon » : jamais coupé entre deux écritures
        self.fil.start()
