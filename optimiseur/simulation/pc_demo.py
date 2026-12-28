"""Un PC de joueur imaginaire, pour la démonstration et les images des écrans."""

from __future__ import annotations

from ..actions import Ruche, nombre, texte
from ..catalogue import OPTIONS
from ..catalogue.fiche import Categorie
from ..demarrage import WINDOWS as CLE_WINDOWS
from ..windows.base import Application, Constat, Service
from ..windows.bilan import Bilan
from ..windows.disque import CompteOneDrive, Dossier, Genre
from .faux_disque import FauxDisque
from .faux_windows import FauxWindows

GO = 1 << 30
ABSENTES = {"Skype", "Contacts", "Portail de réalité mixte", "Visionneuse 3D", "Paint 3D"}


def windows_demo() -> FauxWindows:
    w = FauxWindows()
    moi, pc = Ruche.UTILISATEUR, Ruche.PC
    w.creer_cle(pc, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers")
    w.poser(moi, r"Software\Microsoft\GameBar", "AutoGameModeEnabled", nombre(1))
    w.poser(moi, r"Software\Microsoft\GameBar", "AllowAutoGameMode", nombre(1))
    w.poser(moi, r"Control Panel\Mouse", "MouseSpeed", texte("1"))
    w.poser(moi, r"Control Panel\Mouse", "MouseThreshold1", texte("6"))
    w.poser(moi, r"Control Panel\Mouse", "MouseThreshold2", texte("10"))
    w.services = {"diagtrack": Service(2, False, True), "mapsbroker": Service(2, True, False),
                  "spooler": Service(2, False, True), "wsearch": Service(2, True, True),
                  "wmpnetworksvc": Service(3, False, False)}
    w.applications = {o.actions[0].nom.lower(): Application("1.0", True) for o in OPTIONS  # type: ignore[union-attr]
                      if o.categorie is Categorie.APPLICATIONS and o.nom not in ABSENTES}
    w.constats[Constat.SANS_IMPRIMANTE] = False
    for ruche, nom, commande, editeur in (
            (moi, "Discord", r"C:\Users\Moi\Discord\Update.exe", "Discord Inc."),
            (moi, "Steam", r"C:\Steam\steam.exe", "Valve Corporation"),
            (moi, "OneDrive", r"C:\Program Files\Microsoft OneDrive\OneDrive.exe", "Microsoft Corporation"),
            (pc, "SecurityHealth", r"C:\Windows\System32\SecurityHealthSystray.exe", "Microsoft Corporation"),
            (pc, "RtkAudUService", r"C:\Windows\RtkAudUService64.exe", "Realtek Semiconductor"),
            (pc, "Riot Vanguard", r"C:\Program Files\Riot Vanguard\vgtray.exe", "Riot Games, Inc.")):
        w.poser(ruche, CLE_WINDOWS + r"\Run", nom, texte(commande))
        w.editeurs[commande] = editeur
    return w


def disque_demo() -> FauxDisque:
    d = FauxDisque()
    for i in range(40):
        d.poser(rf"{d.dossiers[Dossier.TEMP_COMPTE]}\vieux{i}.tmp", taille=35 << 20)
        d.poser(rf"{d.dossiers[Dossier.SHADERS_DIRECTX]}\{i}.bin", taille=12 << 20)
    d.poser(rf"{d.dossiers[Dossier.TEMP_WINDOWS]}\installation.log", taille=4 << 20)
    d.poubelle = (18, 2 * GO)
    od = r"C:\Users\Moi\OneDrive"
    d.comptes = [CompteOneDrive(od, False)]
    d.poser(od + r"\Photos", genre=Genre.NUAGE, attributs=0x410)
    for i in range(3):
        d.poser(od + rf"\Photos\vacances{i}.jpg", attributs=0x400000)
    d.personnels["Documents"] = od + r"\Documents"
    return d


def bilan_demo() -> Bilan:
    return Bilan("Windows 11 Home 25H2 (26200.7462)", "Core", 26200, "AMD Ryzen 7 7800X3D 8-Core Processor", 32 * GO,
                 ("NVIDIA GeForce RTX 5070 · 32.0.15.9186",), 60, 165, 212 * GO, 931 * GO, True, True, False)
