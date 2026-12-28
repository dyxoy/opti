"""Étape 8 : la fenêtre, sur le PC de démonstration."""

from __future__ import annotations

import os
import random
import sys
import time
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

from optimiseur import nettoyage, pc  # noqa: E402
from optimiseur.catalogue.profils import PROFILS  # noqa: E402
from optimiseur.interface.fenetre import ACCUEIL, CARTE, HISTORIQUE, NETTOYAGE, RESUME, Fenetre  # noqa: E402
from optimiseur.moteur import Statut  # noqa: E402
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


@pytest.mark.parametrize("raison", ["sans_droits", "gere", "autre_compte", "windows_10", "inconnu", "dossier", "deja_ouvert"])
def test_lecture_seule(ouvrir, raison):
    f = ouvrir(lecture_seule=raison)
    assert not any(x.case.isEnabled() for x in f.lignes.values())
    assert not any(b.isEnabled() for b in f.b_programmes.values())
    f.choisir_profil("allege")
    assert not f.choisies() and not f.b_appliquer.isEnabled()
    f.calculer(nettoyage.ELEMENTS[0])
    attendre(f)
    assert not f.b_nettoyer["N01"].isEnabled()


def test_version_publique_ne_montre_que_le_prouve(ouvrir, monkeypatch):
    from optimiseur.catalogue import OPTIONS

    assert not ouvrir(essai=False, edition="Core").lignes
    prouvees = (replace(OPTIONS[0], prouvee=frozenset({"Core"})), replace(OPTIONS[1], prouvee=frozenset({"Professional"})))
    monkeypatch.setattr(pc, "OPTIONS", prouvees)
    assert list(ouvrir(essai=False, edition="Core").lignes) == [OPTIONS[0].id]
    assert not ouvrir(essai=False, edition=None).lignes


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


def test_lecture_seule_l_historique_aussi(ouvrir):
    f = ouvrir()
    appliquer(f, "P04")
    f.pc.lecture_seule = "deja_ouvert"
    f.relire()
    attendre(f)
    avant = f.pc.windows.instantane()
    assert not f.b_tout_annuler.isEnabled()
    f.tout_annuler()
    f.appliquer([f.lignes["P05"].option])
    assert f.travail is None and f.pc.windows.instantane() == avant


def appliquer(f, *numeros):
    f.cocher(numeros)
    f.montrer_resume()
    if not f.accord.isHidden():
        f.accord.setChecked(True)
    f.b_appliquer.click()
    attendre(f)
    attendre(f)


def test_corbeille_changee_depuis_le_calcul(ouvrir):
    """L'ancien calcul ne reste pas à l'écran : sinon la même erreur revient sans fin."""
    f = ouvrir()
    for _ in range(2):
        f.b_nettoyer["N02"].click()
        attendre(f)
        f.pc.disque.poubelle = (f.pc.disque.poubelle[0] + 1, 5)
        f.b_nettoyer["N02"].click()
        attendre(f)
        assert "N02" not in f.nettoyages and f.messages
    f.b_nettoyer["N02"].click()
    attendre(f)
    f.b_nettoyer["N02"].click()
    attendre(f)
    assert f.pc.disque.poubelle[0] == 0


def test_recalculer(ouvrir):
    f = ouvrir()
    f.pc.disque.poubelle = (0, 0)
    f.b_nettoyer["N02"].click()
    attendre(f)
    assert not f.b_nettoyer["N02"].isEnabled()
    f.pc.disque.poubelle = (3, 10)
    f.b_recalculer["N02"].click()
    attendre(f)
    assert f.b_nettoyer["N02"].isEnabled() and f.nettoyages["N02"].nombre == 3


def test_echec_montre_meme_apres_une_question(ouvrir):
    from optimiseur.actions import nombre
    from optimiseur.windows.base import ErreurWindows

    f = ouvrir()
    appliquer(f, "P04", "P05")
    a = f.lignes["P04"].option.actions[0]
    f.pc.windows.poser(a.ruche, a.cle, a.nom, nombre(9))

    def refus(quoi, details):
        if "HttpAcceptLanguageOptOut" in details:
            raise ErreurWindows("accès refusé")
    f.pc.windows.sur_ecriture = refus
    f.b_tout_annuler.click()
    for _ in range(3):
        attendre(f)
    assert [x.option for x in f.pc.moteur.actifs()] == ["P05"] and len(f.messages) == 1
    assert f._nom("P05") in f.messages[0][1] and "accès refusé" in f.messages[0][1]


def test_application_a_reprendre_dans_le_store_puis_gardee(ouvrir):
    from optimiseur.windows.base import Application

    f = ouvrir()
    i = numero(f, "Pense-bêtes")
    f.pc.windows.applications[f.lignes[i].option.actions[0].nom.lower()] = Application("1", False)
    appliquer(f, i)
    f.annuler([i])
    attendre(f)
    attendre(f)
    assert "Store" in f.messages[0][1] and f.pc.moteur.actifs()[0].termine
    f.b_garder[i].click()
    attendre(f)
    attendre(f)
    assert not f.pc.moteur.actifs()


@pytest.mark.parametrize("oui", [True, False])
def test_changement_interrompu_propose_a_l_ouverture(ouvrir, oui):
    """Coupure de courant : l'ouverture suivante propose de revenir, une seule fois."""
    f = ouvrir()
    depart = f.pc.windows.instantane()
    appliquer(f, "P04", "P05")
    m = f.pc.moteur
    m.journal.noter("annulation", numero=m.actifs()[0].numero)  # commencée, jamais finie
    g = ouvrir_avec_reponse(ouvrir, oui, moteur=m, windows=f.pc.windows)
    assert len(g.questions) == 1 and "P04" not in g.questions[0][1] and g._nom("P04") in g.questions[0][1]
    assert [x.option for x in m.actifs()] == (["P05"] if oui else ["P04", "P05"])
    g.reponse = True
    if not oui:
        assert g.pile.currentIndex() == g.pages[HISTORIQUE] and "P04" in g.b_garder
    g.b_tout_annuler.click()
    attendre(g)
    attendre(g)
    assert len(g.questions) == 2 and f.pc.windows.instantane() == depart


def ouvrir_avec_reponse(ouvrir, reponse, **quoi):
    f = ouvrir(lecture_seule="gere", **quoi)  # la question attend que le PC soit modifiable
    f.reponse, f.pc.lecture_seule = reponse, None
    f.relire()
    for _ in range(3):
        attendre(f)
    return f


def test_historique_abime_montre_puis_repare(ouvrir):
    f = ouvrir()
    appliquer(f, "P04")
    j = f.pc.moteur.journal.fichier
    j.write_bytes(b"abime\n" + j.read_bytes())
    g = ouvrir(moteur=f.pc.moteur, windows=f.pc.windows)
    assert g.pile.currentIndex() == g.pages[HISTORIQUE]
    g.b_reparer.click()
    attendre(g)
    attendre(g)
    assert not f.pc.moteur.historique().abime and [x.option for x in f.pc.moteur.actifs()] == ["P04"]
    appliquer(g, "P05")
    assert len(f.pc.moteur.actifs()) == 2


def test_carte_attend_la_fin_d_un_changement(ouvrir):
    f = ouvrir()
    f.travailler(lambda: time.sleep(0.05), lambda _: None)
    f.aller(CARTE)
    assert f.gpu.fenetre is None and not f.gpu.isEnabled()
    attendre(f)
    assert f.gpu.fenetre is not None and f.gpu.isEnabled()
    f.travailler(lambda: time.sleep(0.05), lambda _: None)
    assert not f.gpu.fenetre.isEnabled()
    attendre(f)


def test_demarrage_illisible_le_reste_est_montre(ouvrir, monkeypatch):
    from optimiseur import demarrage
    from optimiseur.windows.base import ErreurWindows

    def panne(w):
        raise ErreurWindows("accès refusé")
    monkeypatch.setattr(demarrage, "lister", panne)
    f = ouvrir()
    assert f.bilan.windows and f.lignes["P01"].case.isEnabled() and not f.messages and not f.b_programmes


def test_tous_les_liens_passent_par_l_explorateur(ouvrir, app, monkeypatch):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    from optimiseur.windows import commandes

    ouverts = []
    monkeypatch.setattr(commandes, "ouvrir_lien", ouverts.append)
    f = ouvrir()
    f.liens.brancher()
    try:
        assert all(QDesktopServices.openUrl(QUrl(x)) for x in ("https://example.org/a?b=c", "http://example.org"))
        QDesktopServices.openUrl(QUrl.fromLocalFile("/tmp/rapport.html"))
        app.processEvents()
        assert ouverts[:2] == ["https://example.org/a?b=c", "http://example.org"] and "rapport.html" in ouverts[2]
    finally:
        for genre in ("http", "https", "file"):
            QDesktopServices.unsetUrlHandler(genre)


@pytest.mark.parametrize("graine", range(6))
def test_clics_au_hasard(ouvrir, monkeypatch, graine):
    """N'importe quels clics, avec un Windows qui refuse parfois : aucune erreur, et tout revient."""
    from optimiseur.windows.base import ErreurWindows

    erreurs, r = [], random.Random(graine)
    monkeypatch.setattr(sys, "excepthook", lambda *a: erreurs.append(a))
    f = ouvrir()
    f.lignes = {i: x for i, x in f.lignes.items() if x.option.reversible or not x.case.setChecked(False)}
    f.confirmer = lambda *_: r.random() < 0.7
    depart = f.pc.windows.instantane()

    def parfois(quoi, details):
        if r.random() < 0.05:
            raise ErreurWindows("refusé")
    f.pc.windows.sur_ecriture = parfois
    for _ in range(60):
        for cle in r.sample([c for c in f.pages if c not in (CARTE, RESUME)], 1):
            f.aller(cle)
        for x in r.sample(list(f.lignes.values()), 5):
            if x.case.isEnabled():
                x.case.click()
        if r.random() < 0.4:
            f.montrer_resume()
            f.accord.setChecked(True)
        boutons = [b for b in f.pile.currentWidget().findChildren(QPushButton) if b.isEnabled() and b.isVisible()
                   and b.text() not in ("Voir la source", "Garder")]
        if boutons:
            r.choice(boutons).click()
        for _ in range(3):
            attendre(f)
    f.pc.windows.sur_ecriture = None
    assert all(x.ok for x in f.pc.moteur.tout_annuler(forcer=True)) and not f.pc.moteur.actifs()
    assert not erreurs and f.pc.windows.instantane() == depart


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
