"""Étape 7 : rien n'est effacé hors de la liste fermée (SPEC.md §5.11)."""

from __future__ import annotations

import pytest

from optimiseur.nettoyage import ELEMENTS, JOUR, examiner, nettoyer
from optimiseur.simulation.faux_disque import FauxDisque
from optimiseur.windows.base import ErreurWindows
from optimiseur.windows.disque import Dossier, Genre

T = 1000 * JOUR
TEMP = r"C:\Users\Moi\AppData\Local\Temp"
N01, N02, N06 = ELEMENTS


@pytest.fixture
def d():
    d = FauxDisque()
    d.poser(r"C:\Users\Moi\Documents\these.docx", taille=9)
    d.poser(TEMP + r"\vieux.tmp", taille=100)
    d.poser(TEMP + r"\recent.tmp", taille=100, date=T - 6 * JOUR)
    d.poser(TEMP + r"\d\e\vieux2.tmp", taille=10)
    d.poser(r"C:\Windows\Temp\log.txt", taille=1)
    return d


def voir(d, e=N01):
    return examiner(d, e, lambda: T)


def test_vieux_fichiers_seulement(d):
    b = voir(d)
    assert (b.nombre, b.taille, b.illisibles) == (3, 111, 0) and len(d.tous()) == len(set(d.tous()))
    f = nettoyer(d, b)
    assert (f.nombre, f.taille, f.gardes) == (3, 111, 0)
    assert d.noeud(TEMP + r"\recent.tmp") and d.noeud(TEMP) and not d.noeud(TEMP + r"\d")
    assert d.noeud(r"C:\Users\Moi\Documents\these.docx")


def test_calculer_n_efface_rien(d):
    avant = d.tous()
    voir(d)
    voir(d, N06)
    assert d.tous() == avant


@pytest.mark.parametrize("ou", [r"\piege", r"\d\piege"])
def test_lien_piege_vers_documents(d, ou):
    d.poser(TEMP + ou, genre=Genre.LIEN, vers=r"C:\Users\Moi\Documents")
    nettoyer(d, voir(d))
    assert d.noeud(r"C:\Users\Moi\Documents\these.docx") and d.noeud(TEMP + ou)


def test_dossier_change_en_lien_entre_le_calcul_et_l_effacement(d):
    d.poser(r"C:\Users\Moi\Documents\vieux2.tmp", taille=10)
    b = voir(d)
    d.poser(TEMP + r"\d\e", genre=Genre.LIEN, vers=r"C:\Users\Moi\Documents")
    nettoyer(d, b)
    assert d.noeud(r"C:\Users\Moi\Documents\vieux2.tmp")


def test_dossier_temp_deplace_par_un_lien(d):
    d.poser(TEMP, genre=Genre.LIEN, vers=r"C:\Users\Moi\Documents")
    b = voir(d)
    assert {t.dossier for t in b.trouves} == {Dossier.TEMP_WINDOWS}


def test_fichier_utilise_ou_modifie_depuis(d):
    d.poser(TEMP + r"\ouvert.tmp", taille=5, utilise=True)
    b = voir(d)
    d.noeud(TEMP + r"\vieux.tmp").date = T
    f = nettoyer(d, b)
    assert f.gardes == 2 and d.noeud(TEMP + r"\ouvert.tmp") and d.noeud(TEMP + r"\vieux.tmp")


def test_fichier_arrive_apres_le_calcul(d):
    b = voir(d)
    d.poser(TEMP + r"\d\e\nouveau.tmp")
    nettoyer(d, b)
    assert d.noeud(TEMP + r"\d\e\nouveau.tmp")


def test_dossier_vide_mais_recent(d):
    d.poser(TEMP + r"\installateur", genre=Genre.DOSSIER, date=T)
    nettoyer(d, voir(d))
    assert d.noeud(TEMP + r"\installateur")


def test_dossier_illisible(d):
    d.poser(TEMP + r"\prive", genre=Genre.DOSSIER, illisible=True)
    b = voir(d)
    assert b.illisibles == 1 and nettoyer(d, b).nombre == 3 and d.noeud(TEMP + r"\prive")


def test_corbeille(d):
    d.poubelle = (3, 300)
    b = voir(d, N02)
    d.poubelle = (4, 400)
    with pytest.raises(ErreurWindows):
        nettoyer(d, b)
    assert d.poubelle == (4, 400) and nettoyer(d, voir(d, N02)).nombre == 4 and d.poubelle == (0, 0)


@pytest.mark.parametrize("relatif", [(), ("..", "x"), ("a", ".."), ("a\\b",), ("C:",), ("",), ("a/b",), ("*",)])
def test_chemins_refuses(d, relatif):
    with pytest.raises(ErreurWindows, match="refusée"):
        d.supprimer(Dossier.TEMP_COMPTE, relatif, Genre.FICHIER, None)


def test_dossier_hors_de_la_liste(d):
    with pytest.raises(ErreurWindows, match="refusée"):
        d.supprimer(r"C:\Users\Moi\Documents", ("these.docx",), Genre.FICHIER, None)


def test_aucun_dossier_personnel_dans_la_liste():
    assert not [x for x in Dossier if any(m in x for m in ("document", "bureau", "telecharg", "image", "onedrive"))]
    assert {x for e in ELEMENTS for x in e.dossiers} == set(Dossier)
    assert all(e.effet.endswith(".") and e.perte.endswith(".") for e in ELEMENTS)
