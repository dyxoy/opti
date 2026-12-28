"""Les essais du faux PC, et la règle : rien n'est modifié hors d'un faux PC."""

from __future__ import annotations

import json

import pytest

from optimiseur import essais
from optimiseur.actions import nombre
from optimiseur.catalogue import OPTIONS, par_id
from optimiseur.essais import Avis, Essais, Phase
from optimiseur.journal import Journal
from optimiseur.moteur import Moteur
from optimiseur.simulation.pc_demo import windows_demo
from optimiseur.windows.base import ErreurWindows


class PC:
    """Un faux Windows avec une horloge et des redémarrages."""

    def __init__(self, dossier, w=None):
        self.w, self.dossier, self.heure, self.demarrage = w or windows_demo(), dossier, 1000.0, 0.0
        self.ouvrir()

    def ouvrir(self) -> None:
        self.e = Essais(Moteur(self.w, Journal(self.dossier / "historique.jsonl")), OPTIONS, self.dossier,
                        lambda: self.demarrage, lambda: self.heure)

    def redemarrer(self) -> None:
        self.heure += 100
        self.demarrage = self.heure
        self.heure += 60
        self.ouvrir()


def test_visibles_existent():
    assert all(par_id(i).reversible for i in essais.VISIBLES)


def test_parcours_complet(tmp_path):
    pc = PC(tmp_path)
    depart = pc.w.instantane()
    pc.e.commencer()
    s = pc.e.suivi
    assert s.phase is Phase.APPLIQUES and set(s.un_par_un) == {o.id for o in OPTIONS}
    assert set(s.un_par_un.values()) <= {"ok", "absent", "condition", "déjà fait"}
    assert len(s.appliques) > 40 and not pc.e.redemarre()
    pc.redemarrer()
    assert pc.e.suivi == s and pc.e.redemarre()
    pc.e.donner_avis("S03", Avis.VU)
    pc.e.donner_avis("E03", Avis.PAS_VU)
    pc.e.donner_avis("J02", Avis.VU)
    pc.e.donner_avis("J02", None)
    assert pc.e.redemarre()  # donner son avis ne demande pas un autre redémarrage
    pc.e.tout_annuler()
    assert pc.e.suivi.phase is Phase.ANNULES and not pc.e.redemarre() and pc.w.instantane() == depart
    pc.redemarrer()
    pc.e.comparer()
    assert pc.e.suivi.phase is Phase.FINI and not pc.e.suivi.retour and not pc.e.suivi.apres_redemarrage
    t = pc.e.rapport("opti")
    assert "Vus à l'écran : S03\nPas vus : E03\n" in t and t.endswith("redémarrage :\n  rien")
    assert pc.w.utilisateur not in t and "Moi" not in t


def test_les_problemes_se_voient(tmp_path):
    """Un réglage refusé, un remis par Windows, un changé après l'annulation."""
    pc = PC(tmp_path)

    def refuser(quoi, details):
        if "Start_TrackProgs" in str(details):  # P04
            raise ErreurWindows("refusé")

    pc.w.sur_ecriture = refuser
    pc.e.commencer()
    pc.w.sur_ecriture = None
    assert pc.e.suivi.un_par_un["P04"].startswith("appliquer : ") and "P04" not in pc.e.suivi.appliques
    a, b = par_id("P02").actions[0], par_id("P05").actions[0]
    pc.w.poser(a.ruche, a.cle, a.nom, nombre(1))
    pc.redemarrer()
    pc.e.tout_annuler()
    assert list(pc.e.suivi.apres_redemarrage) == ["P02"]
    pc.w.poser(b.ruche, b.cle, b.nom, nombre(7))
    pc.redemarrer()
    pc.e.comparer()
    assert list(pc.e.suivi.retour) == ["P05:0"]
    assert "P05:0 : avant" in pc.e.rapport("x")


def test_coupure_puis_recommencer(tmp_path):
    pc = PC(tmp_path)
    depart, n = pc.w.instantane(), 0

    class Coupure(BaseException):
        pass

    def couper(quoi, details):
        nonlocal n
        n += 1
        if n == 90:
            raise Coupure

    pc.w.sur_ecriture = couper
    with pytest.raises(Coupure):
        pc.e.commencer()
    pc.w.sur_ecriture = None
    pc.redemarrer()
    assert pc.e.suivi.phase is Phase.EN_COURS
    pc.e.commencer()
    assert pc.e.suivi.phase is Phase.APPLIQUES
    pc.redemarrer()
    pc.e.tout_annuler()
    assert pc.w.instantane() == depart


@pytest.mark.parametrize("contenu", ["", "[]", "{}", '{"phase": "x"}', json.dumps({"phase": "fini", "inconnu": 1})])
def test_progression_abimee(tmp_path, contenu):
    (tmp_path / essais.NOM).write_text(contenu)
    assert PC(tmp_path).e.suivi.phase is Phase.EN_COURS


# ---------------------------------------------------------------- hors d'un faux PC
@pytest.mark.parametrize(("fabricant", "modele", "virtuel"), [
    ("innotek GmbH", "VirtualBox", True), ("Microsoft Corporation", "Virtual Machine", True),
    ("VMware, Inc.", "VMware20,1", True), ("QEMU", "Standard PC (Q35 + ICH9, 2009)", True),
    ("Microsoft Corporation", "Surface Laptop 7", False), ("ASUS", "System Product Name", False),
    ("Micro-Star International Co., Ltd.", "MS-7E26", False), ("Gigabyte Technology Co., Ltd.", "B650", False),
    ("", "", False), ("To Be Filled By O.E.M.", "To Be Filled By O.E.M.", False)])
def test_faux_pc_reconnu(fabricant, modele, virtuel):
    from optimiseur.windows.machines import est_virtuel

    assert est_virtuel(fabricant, modele) is virtuel


def test_hors_d_un_faux_pc_demonstration(tmp_path, monkeypatch):
    from optimiseur import __main__ as programme
    from optimiseur import pc

    def refuse():
        raise pc.PasUnFauxPC

    monkeypatch.setattr(programme.sys, "platform", "win32")
    monkeypatch.setattr(pc, "reel", refuse)
    ouvert = programme._pc(tmp_path, demonstration=False)
    assert ouvert.demonstration and ouvert.essais is None
    monkeypatch.setattr(pc, "reel", lambda: "vrai")
    assert programme._pc(tmp_path, demonstration=False) == "vrai"
    assert programme._pc(tmp_path, demonstration=True).demonstration
