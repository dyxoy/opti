"""Étape 8 : la fenêtre, sur le PC de démonstration."""

from __future__ import annotations

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from optimiseur import nettoyage, pc  # noqa: E402
from optimiseur.catalogue.profils import PROFILS  # noqa: E402
from optimiseur.interface.fenetre import ACCUEIL, CARTE, HISTORIQUE, NETTOYAGE, RESUME, Fenetre  # noqa: E402
from optimiseur.moteur import Statut  # noqa: E402
from optimiseur.pc import PC  # noqa: E402
from tests.galerie import attendre  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ouvrir(app, tmp_path):
    ouvertes = []

    def faire(**changements) -> Fenetre:
        p = pc.demonstration(tmp_path / str(len(ouvertes)))
        for k, v in changements.items():
            setattr(p, k, v)
        f = Fenetre(p, confirmer=lambda *a: f.questions.append(a) or f.reponse)
        f.questions, f.messages, f.reponse = [], [], True
        f.informer = lambda *a: f.messages.append(a)
        f.resize(1280, 860)
        f.show()
        attendre(f)
        ouvertes.append(f)
        return f

    yield faire
    for f in ouvertes:
        attendre(f)
        f.close()


def numero(f, nom):
    return next(i for i, x in f.lignes.items() if x.option.nom == nom)


def test_rien_n_est_coche_ni_modifie_a_l_ouverture(ouvrir):
    f = ouvrir()
    depart = f.pc.windows.instantane()
    for i in range(f.menu.count()):
        f.menu.setCurrentRow(i)
    assert not f.choisies() and not f.b_resume.isEnabled() and f.pc.windows.instantane() == depart


@pytest.mark.parametrize("nom", list(PROFILS))
def test_un_profil_coche_montre_et_n_applique_rien(ouvrir, nom):
    f = ouvrir()
    depart = f.pc.windows.instantane()
    f.b_profils[nom].click()
    assert f.pile.currentIndex() == f.pages[RESUME] and f.b_appliquer.isEnabled()
    choisies = {o.id for o in f.choisies()}
    assert choisies and choisies == {i for i in PROFILS[nom] if f.lignes[i].statut in (Statut.PAS_APPLIQUEE, Statut.EN_PARTIE)}
    lus = " ".join(x.text() for x in f.zone_resume.findChildren(QLabel)).replace("\u00a0", " ")
    assert all(o.nom in lus for o in f.choisies())
    assert f.pc.windows.instantane() == depart


def test_appliquer_puis_tout_annuler(ouvrir):
    f = ouvrir()
    depart = f.pc.windows.instantane()
    f.choisir_profil("allege")
    f.b_appliquer.click()
    attendre(f)
    attendre(f)
    assert not f.choisies() and all(f.lignes[i].statut is Statut.APPLIQUEE for i in PROFILS["allege"])
    assert not f.lignes["P01"].case.isEnabled()
    f.aller(HISTORIQUE)
    f.b_tout_annuler.click()
    attendre(f)
    attendre(f)
    assert f.pc.windows.instantane() == depart and not f.pc.moteur.actifs() and not f.messages


def test_irreversible_demande_une_case_a_part(ouvrir):
    f = ouvrir()
    f.cocher((numero(f, "Pense-bêtes"), "P01"))
    f.montrer_resume()
    assert f.accord.isVisible() and not f.accord.isChecked() and not f.b_appliquer.isEnabled()
    f.accord.setChecked(True)
    assert f.b_appliquer.isEnabled()
    f.accord.setChecked(False)
    assert not f.b_appliquer.isEnabled()


def test_modifie_depuis_on_demande(ouvrir):
    from optimiseur.actions import nombre

    f = ouvrir()
    f.cocher(("P04",))
    f.montrer_resume()
    f.b_appliquer.click()
    attendre(f)
    a = f.lignes["P04"].option.actions[0]
    f.pc.windows.poser(a.ruche, a.cle, a.nom, nombre(9))
    f.reponse = False
    f.annuler(["P04"])
    attendre(f)
    assert len(f.questions) == 1 and f.pc.windows.lire_valeur(a.ruche, a.cle, a.nom) == nombre(9)
    f.reponse = True
    f.annuler(["P04"])
    attendre(f)
    attendre(f)
    assert f.pc.windows.lire_valeur(a.ruche, a.cle, a.nom) is None


@pytest.mark.parametrize("raison", ["sans_droits", "gere", "autre_compte", "windows_10"])
def test_lecture_seule(ouvrir, raison):
    f = ouvrir(lecture_seule=raison)
    assert not any(x.case.isEnabled() for x in f.lignes.values())
    assert not any(b.isEnabled() for b in f.b_programmes.values())
    f.choisir_profil("allege")
    assert not f.choisies() and not f.b_appliquer.isEnabled()
    f.calculer(nettoyage.ELEMENTS[0])
    attendre(f)
    assert not f.b_nettoyer["N01"].isEnabled()


def test_version_publique_ne_montre_que_le_prouve(ouvrir):
    assert not PC.options(ouvrir(essai=False).pc, "Core")


def test_demarrage(ouvrir):
    f = ouvrir()
    assert not any(f.b_programmes[x].isEnabled() for x in ("SecurityHealth", "Riot Vanguard", "RtkAudUService"))
    f.reponse = False
    f.b_programmes["Discord"].click()
    assert f.travail is None and not f.pc.moteur.actifs()
    f.reponse = True
    f.b_programmes["Discord"].click()
    attendre(f)
    attendre(f)
    assert len(f.pc.moteur.actifs()) == 1
    f.b_programmes["Discord"].click()  # maintenant « Annuler »
    attendre(f)
    attendre(f)
    assert not f.pc.moteur.actifs()


def test_nettoyage(ouvrir):
    f = ouvrir()
    f.aller(NETTOYAGE)
    avant = f.pc.disque.tous()
    f.b_nettoyer["N01"].click()
    attendre(f)
    assert f.pc.disque.tous() == avant  # calculer n'efface rien
    f.reponse = False
    f.b_nettoyer["N01"].click()
    assert f.pc.disque.tous() == avant
    f.reponse = True
    f.b_nettoyer["N01"].click()
    attendre(f)
    assert len(f.pc.disque.tous()) == len(avant) - 41 and len(f.messages) == 1


def test_onedrive(ouvrir):
    f = ouvrir()
    f.b_onedrive.click()
    attendre(f)
    f.b_onedrive.click()  # toujours « Vérifier »
    attendre(f)
    assert not f.pc.pages_ouvertes
    f.pc.disque.comptes = []
    f.b_onedrive.click()
    attendre(f)
    f.b_onedrive.click()
    assert f.pc.pages_ouvertes == ["applications"]


def test_fermer_pendant_un_changement_attend_la_fin(ouvrir, app):
    f = ouvrir()

    def lente(quoi, details):
        time.sleep(0.02)
    f.pc.windows.sur_ecriture = lente
    f.choisir_profil("discret")
    f.b_appliquer.click()
    f.close()
    assert f.isVisible() and f.travail is not None
    attendre(f)
    assert not f.isVisible() and not f.pc.moteur.en_suspens()
    assert {x.option for x in f.pc.moteur.actifs()} == set(PROFILS["discret"])


# ---------------------------------------------------------------- essais du faux PC
def test_essais_du_faux_pc(ouvrir, app, tmp_path):
    from optimiseur.catalogue import OPTIONS
    from optimiseur.essais import Essais, Phase
    from optimiseur.interface.fenetre import ESSAIS

    assert ESSAIS not in ouvrir().pages  # jamais montrés ailleurs
    p = pc.demonstration(tmp_path / "e")
    (tmp_path / "e").mkdir()
    demarrage = [0.0]
    p.essais = Essais(p.moteur, OPTIONS, tmp_path / "e", lambda: demarrage[0], lambda: 1000.0)
    f = ouvrir(moteur=p.moteur, windows=p.windows, essais=p.essais)
    depart = p.windows.instantane()
    f.aller(ESSAIS)
    f.reponse = False
    f.b_essais.click()
    assert f.travail is None and p.windows.instantane() == depart
    f.reponse = True
    f.b_essais.click()
    attendre(f)
    attendre(f)
    assert p.essais.suivi.phase is Phase.APPLIQUES and not f.b_essais.isEnabled()  # redémarrer d'abord
    demarrage[0] = 2000.0
    f._montrer_essais()
    f.b_avis["S03"]["vu"].click()
    f.b_avis["S03"]["pas_vu"].click()
    f.b_avis["E03"]["vu"].click()
    assert p.essais.suivi.avis == {"S03": "pas_vu", "E03": "vu"}
    f.grab().save(str(tmp_path / "essais.png"))
    for phase in (Phase.ANNULES, Phase.FINI):
        f.b_essais.click()
        attendre(f)
        attendre(f)
        assert p.essais.suivi.phase is phase
    assert p.windows.instantane() == depart and not p.essais.suivi.retour and not f.messages


# ---------------------------------------------------------------- onglet carte graphique
def test_carte_rien_avant_d_ouvrir_l_onglet(ouvrir):
    f = ouvrir()
    assert f.gpu.fenetre is None
    f.aller(CARTE)
    premiere = f.gpu.fenetre
    f.aller(ACCUEIL)
    f.aller(CARTE)
    assert premiere is not None and f.gpu.fenetre is premiere and not f.gpu.en_cours()


def test_fermer_pendant_une_recherche_remet_l_origine(ouvrir, app):
    """Comme avant dans Gpu-auto-tweak : pause, origine remise, puis la fenêtre se ferme."""
    from gpu_tuner.modeles import Mode

    f = ouvrir()
    f.aller(CARTE)
    g = f.gpu.fenetre
    g.confirmer, g.choisir, g.informer = (lambda *_: True), (lambda *_: 0), (lambda *_: None)
    def reglage():
        lus = []
        assert g.carte.avec_pilote(lambda p: (lus.append(p.lire_reglage()), (True, ""))[1])[0]
        return lus[0]

    origine = reglage()
    g.lancer(Mode.UV)
    assert g.fil is not None
    if f.gpu.en_cours():  # le reste du logiciel attend
        assert f.travailler(lambda: None, lambda _: None) is False and f.messages
    f.close()
    fin = time.monotonic() + 30
    while f.isVisible() and time.monotonic() < fin:
        app.processEvents()
    assert not f.isVisible() and not f.gpu.en_cours()
    assert reglage() == origine


# ---------------------------------------------------------------- lisible
@pytest.mark.parametrize("longueur", [1, 1.6])  # 1,6 : comme une langue bien plus longue que le français
@pytest.mark.parametrize("taille", [(1280, 860), (1024, 640)])
def test_aucun_texte_coupe(ouvrir, app, monkeypatch, taille, longueur):
    if longueur > 1:
        from optimiseur import langue

        monkeypatch.setattr(langue, "_ensemble", lambda t: t + " " + t[:int(len(t) * (longueur - 1))])
    f = ouvrir()
    f.resize(*taille)
    f.verifier_onedrive()
    attendre(f)
    coupes = []
    for cle in f.pages:
        if cle in (CARTE, RESUME):
            continue
        f.aller(cle)
        app.processEvents()
        page = f.pile.currentWidget()
        assert page.horizontalScrollBar().maximum() == 0, cle
        for x in page.findChildren(QLabel):
            if x.isVisible() and x.text():
                voulu = x.heightForWidth(x.width()) if x.wordWrap() else x.sizeHint().height()
                if x.height() < voulu or not x.wordWrap() and x.width() < x.sizeHint().width():
                    coupes.append((cle, x.text()))
    assert not coupes
    largeur = f.menu.viewport().width()
    assert all(f.menu.visualItemRect(f.menu.item(i)).width() <= largeur for i in range(f.menu.count()))
    assert f.menu.sizeHintForColumn(0) <= largeur
