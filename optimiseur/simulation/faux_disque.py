"""Le faux disque : un arbre en mémoire. « ouverts » note toute ouverture de fichier, qui serait un défaut."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..windows.base import ErreurWindows
from ..windows.disque import CompteOneDrive, Disque, Dossier, Entree, Genre


@dataclass
class Noeud:
    genre: Genre = Genre.FICHIER
    taille: int = 0
    date: float = 0.0
    attributs: int = 0
    utilise: bool = False
    illisible: bool = False
    vers: str = ""  # cible d'un lien
    enfants: dict[str, Noeud] = field(default_factory=dict)


class FauxDisque(Disque):
    def __init__(self) -> None:
        self.racine = Noeud(Genre.DOSSIER)
        self.dossiers = {Dossier.TEMP_COMPTE: r"C:\Users\Moi\AppData\Local\Temp",
                         Dossier.TEMP_WINDOWS: r"C:\Windows\Temp",
                         Dossier.SHADERS_DIRECTX: r"C:\Users\Moi\AppData\Local\D3DSCache"}
        self.personnels = {n: rf"C:\Users\Moi\{n}" for n in ("Bureau", "Documents", "Images")}
        self.comptes: list[CompteOneDrive] = []
        self.autres: list[str] = []
        self.poubelle: tuple[int, int] = (0, 0)
        self.listes: list[str] = []

    def poser(self, chemin: str, **quoi: object) -> Noeud:
        n = self.racine
        *parents, nom = chemin.split("\\")
        for p in parents:
            n = n.enfants.setdefault(p, Noeud(Genre.DOSSIER))
        n.enfants[nom] = Noeud(**quoi)  # type: ignore[arg-type]
        return n.enfants[nom]

    def noeud(self, chemin: str) -> Noeud | None:
        n: Noeud | None = self.racine
        for p in chemin.split("\\"):
            while n is not None and n.genre is Genre.LIEN:  # comme Windows : un lien au milieu d'un chemin est suivi
                n = self.noeud(n.vers)
            n = n.enfants.get(p) if n else None
        return n

    def tous(self, n: Noeud | None = None, ici: str = "") -> set[str]:
        n = n or self.racine
        return {x for nom, e in n.enfants.items() for x in ({f"{ici}{nom}"} | self.tous(e, f"{ici}{nom}\\"))
                } if n.enfants else set()

    def chemin(self, quoi: Dossier) -> str | None:
        c = self.dossiers.get(quoi)
        n = self.noeud(c) if c else None
        return c if n is not None and n.genre is Genre.DOSSIER else None

    def lister(self, chemin: str) -> list[Entree]:
        self.listes.append(chemin)
        n = self.noeud(chemin)
        if n is None or n.illisible:
            raise ErreurWindows(f"illisible : {chemin}")
        return [Entree(nom, e.genre, e.attributs, e.taille, e.date) for nom, e in n.enfants.items()]

    def _supprimer(self, quoi: Dossier, relatif: tuple[str, ...], genre: Genre, avant: float | None) -> None:
        racine = self.chemin(quoi)
        if racine is None:
            raise ErreurWindows("dossier absent")
        parent = self.noeud(racine)
        for p in relatif[:-1]:
            parent = parent.enfants.get(p) if parent else None
            if parent is None or parent.genre is not Genre.DOSSIER:  # remplacé par un lien depuis le calcul
                raise ErreurWindows("hors du dossier")
        n = parent.enfants.get(relatif[-1]) if parent else None
        if (n is None or n.genre is not genre or n.utilise or n.enfants
                or avant is not None and n.date > avant):
            raise ErreurWindows("utilisé ou modifié")
        assert parent is not None
        del parent.enfants[relatif[-1]]

    def corbeille(self) -> tuple[int, int]:
        return self.poubelle

    def vider_corbeille(self) -> None:
        self.poubelle = (0, 0)

    def dossiers_personnels(self) -> dict[str, str]:
        return dict(self.personnels)

    def comptes_onedrive(self) -> list[CompteOneDrive]:
        return list(self.comptes)

    def onedrive_des_autres(self) -> list[str]:
        return list(self.autres)
