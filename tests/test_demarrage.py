"""D01 : les programmes au démarrage, comme dans le Gestionnaire des tâches."""

from __future__ import annotations

import pytest

from optimiseur import demarrage
from optimiseur.actions import Ruche, Valeur, texte
from optimiseur.journal import Journal
from optimiseur.moteur import Issue, Moteur, Statut
from optimiseur.simulation.faux_windows import FauxWindows

RUN = demarrage.WINDOWS + r"\Run"


@pytest.fixture
def w():
    w = FauxWindows()
    w.poser(Ruche.UTILISATEUR, RUN, "Discord", texte(r'"C:\Users\Moi\Discord\Update.exe" --processStart Discord.exe'))
    w.poser(Ruche.PC, RUN, "SecurityHealth", texte(r"%windir%\system32\SecurityHealthSystray.exe"))
    w.poser(Ruche.PC, RUN, "RtkAudUService", texte(r'"C:\Windows\RtkAudUService64.exe" -background'))
    w.raccourcis = {Ruche.UTILISATEUR: ["Jeu.lnk"]}
    return w


def test_liste(w):
    p = {x.nom: x for x in demarrage.lister(w)}
    assert set(p) == {"Discord", "SecurityHealth", "RtkAudUService", "Jeu"} and all(x.actif for x in p.values())
    assert not p["Discord"].verrou and not p["Jeu"].verrou and p["SecurityHealth"].verrou
    assert p["RtkAudUService"].verrou == "pilote"


@pytest.mark.parametrize(("octet", "actif"), [(2, True), (6, True), (3, False), (7, False)])
def test_etat_lu_comme_windows(w, octet, actif):
    w.poser(Ruche.UTILISATEUR, demarrage.APPROUVES + r"\Run", "Discord", Valeur(3, bytes([octet]) + bytes(11)))
    assert next(x for x in demarrage.lister(w) if x.nom == "Discord").actif is actif


@pytest.mark.parametrize("nom", ["Discord", "Jeu"])
@pytest.mark.parametrize("deja", [None, Valeur(3, bytes([2]) + bytes(11))])
def test_couper_puis_remettre(w, tmp_path, nom, deja):
    if deja:
        w.poser(Ruche.UTILISATEUR, demarrage.APPROUVES + r"\Run", "Discord", deja)
    depart, m = w.instantane(), Moteur(w, Journal(tmp_path / "j"))
    o = next(x for x in demarrage.lister(w) if x.nom == nom).option
    assert m.appliquer(o).ok and m.statut(o) is Statut.APPLIQUEE
    assert not next(x for x in demarrage.lister(w) if x.nom == nom).actif
    assert m.annuler(o.id).ok and w.instantane() == depart


def test_antivirus_et_anti_triche_refuses(w, tmp_path):
    m = Moteur(w, Journal(tmp_path / "j"))
    for nom in ("SecurityHealth", "Riot Vanguard", "vgtray", "FACEIT", "EasyAntiCheat", "AvastUI.exe", "Bitdefender"):
        w.poser(Ruche.PC, RUN, nom, texte("x.exe"))
        o = next(x for x in demarrage.lister(w) if x.nom == nom)
        assert o.verrou and m.appliquer(o.option).issue is Issue.REFUSE


def test_antivirus_sous_un_autre_nom(w):
    w.poser(Ruche.PC, RUN, "Protection", texte(r"C:\Program Files\Malwarebytes\mbamtray.exe"))
    assert next(x for x in demarrage.lister(w) if x.nom == "Protection").verrou
