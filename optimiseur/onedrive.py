"""Peut-on désinstaller OneDrive sans perdre un fichier ? (SPEC.md §5.7). Lecture seule : rien n'est ouvert, déplacé ni
effacé. Dans le doute, la réponse est non."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .windows.base import ErreurWindows
from .windows.disque import EN_LIGNE_SEULEMENT, CompteOneDrive, Disque, Genre

EXEMPLES = 5


class Blocage(StrEnum):
    REDIRIGE = "redirige"  # Bureau, Documents… est dans OneDrive
    EN_LIGNE = "en_ligne"  # des fichiers ne sont pas sur ce PC
    ILLISIBLE = "illisible"
    AUTRE_COMPTE = "autre_compte"
    PROFESSIONNEL = "professionnel"


@dataclass
class Examen:
    blocages: dict[Blocage, list[str]] = field(default_factory=dict)  # avec quelques exemples à montrer
    en_ligne: int = 0
    fichiers: int = 0  # à comparer après la désinstallation

    @property
    def permis(self) -> bool:
        return not self.blocages

    def bloquer(self, b: Blocage, exemple: str) -> None:
        exemples = self.blocages.setdefault(b, [])
        if len(exemples) < EXEMPLES:
            exemples.append(exemple)


def _dedans(chemin: str, dossier: str) -> bool:
    c, d = (x.replace("/", "\\").rstrip("\\").lower() for x in (chemin, dossier))
    return c == d or c.startswith(d + "\\")


def examiner(disque: Disque) -> Examen:
    x = Examen()
    comptes: list[CompteOneDrive] = []
    try:
        comptes = disque.comptes_onedrive()
        for nom, chemin in disque.dossiers_personnels().items():
            if any(_dedans(chemin, c.dossier) for c in comptes):
                x.bloquer(Blocage.REDIRIGE, nom)
        for dossier in disque.onedrive_des_autres():
            x.bloquer(Blocage.AUTRE_COMPTE, dossier)
    except ErreurWindows as e:
        x.bloquer(Blocage.ILLISIBLE, str(e))
    for c in comptes:
        if c.professionnel:
            x.bloquer(Blocage.PROFESSIONNEL, c.dossier)
        _parcourir(disque, x, c.dossier)
    return x


def _parcourir(disque: Disque, x: Examen, racine: str) -> None:
    a_voir = [racine]
    while a_voir:
        dossier = a_voir.pop()
        try:
            entrees = disque.lister(dossier)
        except ErreurWindows:
            x.bloquer(Blocage.ILLISIBLE, dossier)
            continue
        for e in entrees:
            chemin = f"{dossier}\\{e.nom}"
            x.fichiers += e.genre is Genre.FICHIER
            if e.attributs & EN_LIGNE_SEULEMENT:  # un dossier « en ligne » n'est pas parcouru : le lister l'appellerait
                x.en_ligne += 1
                x.bloquer(Blocage.EN_LIGNE, chemin)
            elif e.genre in (Genre.DOSSIER, Genre.NUAGE):
                a_voir.append(chemin)
            elif e.genre is Genre.INCONNU:
                x.bloquer(Blocage.ILLISIBLE, chemin)
