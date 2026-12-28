"""Nettoyage du disque (SPEC.md §5.11). Irréversible : on calcule, on montre, puis on efface ce qui a été montré.

Une liste fermée de dossiers, aucun lien suivi, un fichier utilisé est ignoré."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .windows.base import ErreurWindows
from .windows.disque import Disque, Dossier, Genre

JOUR = 86400.0


@dataclass(frozen=True)
class Element:
    id: str
    nom: str
    effet: str
    perte: str
    dossiers: tuple[Dossier, ...] = ()
    age_jours: int = 0  # plus récent : gardé


ELEMENTS = (
    Element("N01", "Fichiers temporaires", "Efface les fichiers temporaires de plus de 7 jours qui ne servent pas.",
            "Ces fichiers ne reviennent pas. Un fichier utilisé est gardé.",
            (Dossier.TEMP_COMPTE, Dossier.TEMP_WINDOWS), 7),
    Element("N02", "Corbeille", "Vide la corbeille de tous les disques.",
            "Tout ce qui s'y trouve est effacé pour de bon. Regardez dedans avant."),
    Element("N06", "Cache des shaders",
            "Efface les effets graphiques gardés par DirectX, NVIDIA et AMD. Utile pour réparer un problème "
            "d'affichage, pas pour gagner en vitesse.",
            "Vos jeux peuvent saccader le temps de les refaire.",
            tuple(d for d in Dossier if d.value.startswith("shaders"))),
)


@dataclass(frozen=True)
class Trouve:
    dossier: Dossier
    relatif: tuple[str, ...]
    genre: Genre
    taille: int


@dataclass
class Bilan:
    element: Element
    trouves: list[Trouve] = field(default_factory=list)  # chaque dossier après son contenu
    nombre: int = 0
    taille: int = 0
    illisibles: int = 0
    calcule_a: float = 0.0


@dataclass(frozen=True)
class Fait:
    nombre: int
    taille: int
    gardes: int  # utilisés, modifiés depuis, ou refusés par Windows


def examiner(disque: Disque, element: Element, maintenant: Callable[[], float] = time.time) -> Bilan:
    """Lecture seule."""
    b = Bilan(element, calcule_a=maintenant())
    if not element.dossiers:
        b.nombre, b.taille = disque.corbeille()
        return b
    limite = b.calcule_a - element.age_jours * JOUR
    for d in element.dossiers:
        racine = disque.chemin(d)
        if racine is not None:
            _parcourir(disque, b, d, racine, (), limite)
    b.nombre = sum(t.genre is Genre.FICHIER for t in b.trouves)
    b.taille = sum(t.taille for t in b.trouves)
    return b


def _parcourir(disque: Disque, b: Bilan, d: Dossier, racine: str, relatif: tuple[str, ...], limite: float) -> bool:
    """Vrai si tout le contenu de ce dossier peut partir."""
    try:
        entrees = disque.lister("\\".join((racine, *relatif)))
    except ErreurWindows:
        b.illisibles += 1
        return False
    tout = True
    for e in entrees:
        chemin = (*relatif, e.nom)
        if e.genre is Genre.FICHIER and e.date <= limite:
            b.trouves.append(Trouve(d, chemin, Genre.FICHIER, e.taille))
        elif e.genre is Genre.DOSSIER:
            if _parcourir(disque, b, d, racine, chemin, limite) and e.date <= limite:
                b.trouves.append(Trouve(d, chemin, Genre.DOSSIER, 0))
            else:
                tout = False
        else:  # récent, lien, ou inconnu
            tout = False
    return tout


def nettoyer(disque: Disque, b: Bilan) -> Fait:
    """Seulement ce que le bilan a montré, et qui n'a pas changé depuis."""
    if not b.element.dossiers:
        if disque.corbeille() != (b.nombre, b.taille):  # quelque chose vient d'y être jeté : à montrer d'abord
            raise ErreurWindows("la corbeille a changé depuis le calcul")
        disque.vider_corbeille()
        reste, taille = disque.corbeille()
        return Fait(b.nombre - reste, b.taille - taille, reste)
    nombre = taille = gardes = 0
    for t in b.trouves:
        # Vider un dossier change sa date : elle ne compte plus. Il n'est effacé que s'il est vide.
        avant = b.calcule_a - b.element.age_jours * JOUR if t.genre is Genre.FICHIER else None
        try:
            disque.supprimer(t.dossier, t.relatif, t.genre, avant)
        except ErreurWindows:
            gardes += t.genre is Genre.FICHIER
            continue
        nombre += t.genre is Genre.FICHIER
        taille += t.taille
    return Fait(nombre, taille, gardes)
