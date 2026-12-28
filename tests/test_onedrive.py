"""Étape 6 : chaque cas de blocage bloque, seul (SPEC.md §5.7)."""

from __future__ import annotations

import inspect

import pytest

from optimiseur import onedrive
from optimiseur.onedrive import Blocage
from optimiseur.simulation.faux_disque import FauxDisque
from optimiseur.windows.base import ErreurWindows
from optimiseur.windows.disque import CompteOneDrive, Disque, Genre

OD = r"C:\Users\Moi\OneDrive"


@pytest.fixture
def d():
    d = FauxDisque()
    d.comptes = [CompteOneDrive(OD, False)]
    d.poser(OD + r"\a.txt", attributs=0x80020)  # « Toujours conserver sur cet appareil »
    d.poser(OD + r"\Photos", genre=Genre.NUAGE, attributs=0x410)
    d.poser(OD + r"\Photos\b.jpg", attributs=0x420)
    return d


def test_tout_est_sur_le_pc(d):
    x = onedrive.examiner(d)
    assert x.permis and x.fichiers == 2 and not x.en_ligne


@pytest.mark.parametrize("attribut", [0x1000, 0x40000, 0x400000])
@pytest.mark.parametrize("ou", [r"\c.txt", r"\Photos\c.txt"])
def test_fichier_en_ligne_seulement(d, attribut, ou):
    d.poser(OD + ou, attributs=attribut | 0x20)
    x = onedrive.examiner(d)
    assert list(x.blocages) == [Blocage.EN_LIGNE] and x.en_ligne == 1 and x.blocages[Blocage.EN_LIGNE] == [OD + ou]


def test_dossier_en_ligne_jamais_liste(d):
    d.poser(OD + r"\Loin", genre=Genre.NUAGE, attributs=0x40010)
    assert list(onedrive.examiner(d).blocages) == [Blocage.EN_LIGNE]
    assert OD + r"\Loin" not in d.listes


@pytest.mark.parametrize("chemin", [OD + r"\Documents", OD.upper() + r"\DOCUMENTS", OD,
                                    OD.replace("\\", "/") + "/Doc/"])
def test_dossier_personnel_redirige(d, chemin):
    d.personnels["Documents"] = chemin
    x = onedrive.examiner(d)
    assert x.blocages == {Blocage.REDIRIGE: ["Documents"]}


def test_nom_qui_ressemble_a_onedrive(d):
    d.personnels["Documents"] = OD + r" perso\Documents"
    assert onedrive.examiner(d).permis


def test_dossier_illisible(d):
    d.poser(OD + r"\Prive", genre=Genre.DOSSIER, illisible=True)
    assert list(onedrive.examiner(d).blocages) == [Blocage.ILLISIBLE]


def test_dossier_principal_disparu(d):
    d.comptes = [CompteOneDrive(r"E:\OneDrive", False)]
    assert list(onedrive.examiner(d).blocages) == [Blocage.ILLISIBLE]


def test_element_inconnu(d):
    d.poser(OD + r"\bizarre", genre=Genre.INCONNU)
    assert list(onedrive.examiner(d).blocages) == [Blocage.ILLISIBLE]


def test_autre_compte_du_pc(d):
    d.autres = [r"C:\Users\Autre\OneDrive"]
    assert list(onedrive.examiner(d).blocages) == [Blocage.AUTRE_COMPTE]


def test_compte_professionnel(d):
    d.comptes.append(CompteOneDrive(r"C:\Users\Moi\OneDrive - Travail", True))
    d.poser(r"C:\Users\Moi\OneDrive - Travail\x.txt")
    assert list(onedrive.examiner(d).blocages) == [Blocage.PROFESSIONNEL]


@pytest.mark.parametrize("fonction", ["comptes_onedrive", "dossiers_personnels", "onedrive_des_autres"])
def test_windows_ne_repond_pas(d, monkeypatch, fonction):
    def panne():
        raise ErreurWindows("pas de réponse")
    monkeypatch.setattr(d, fonction, panne)
    assert Blocage.ILLISIBLE in onedrive.examiner(d).blocages


def test_lien_dans_onedrive_pas_suivi(d):
    d.poser(r"C:\Ailleurs\x.txt", attributs=0x400000)
    d.poser(OD + r"\lien", genre=Genre.LIEN, vers=r"C:\Ailleurs")
    assert onedrive.examiner(d).permis


def test_exemples_limites(d):
    for i in range(50):
        d.poser(OD + rf"\{i}.txt", attributs=0x400000)
    x = onedrive.examiner(d)
    assert x.en_ligne == 50 and len(x.blocages[Blocage.EN_LIGNE]) == onedrive.EXEMPLES


def test_rien_ne_peut_ouvrir_ni_modifier_un_fichier():
    """Ni `open`, ni suppression : la seule porte est `Disque`, et l'examen n'y utilise que des lectures."""
    code = inspect.getsource(onedrive)
    for mot in ("open(", "supprimer", "vider", "import os", "pathlib"):
        assert mot not in code
    assert not [n for n in vars(Disque) if n.startswith(("ouvrir", "ecrire", "deplacer", "renommer", "lire"))]
