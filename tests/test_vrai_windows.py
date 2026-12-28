"""Le vrai Windows, sur les machines jetables de GitHub seulement : jamais sur le PC de quelqu'un.

Elles tournent avec Windows Server : ces essais prouvent que lire, écrire et revenir marche. Ils ne prouvent pas l'effet
visible de chaque option sous Windows 11 (SPEC.md §11, étape 9, dans le faux PC)."""

from __future__ import annotations

import os
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true",
                                reason="machines Windows de GitHub seulement")
if sys.platform == "win32":
    import winreg

    from optimiseur.windows import bilan, commandes, fichiers, registre, services
    from optimiseur.windows.reel import WindowsReel

from optimiseur import demarrage, interdits, nettoyage, onedrive  # noqa: E402
from optimiseur.actions import ReglerService, Ruche, Valeur, nombre, texte  # noqa: E402
from optimiseur.catalogue import OPTIONS, par_id  # noqa: E402
from optimiseur.journal import Journal  # noqa: E402
from optimiseur.moteur import Issue, Moteur, Statut  # noqa: E402
from optimiseur.secours import tenir_a_jour  # noqa: E402
from optimiseur.windows.base import Constat, ErreurWindows  # noqa: E402
from optimiseur.windows.disque import Dossier, Genre  # noqa: E402

ESSAI = r"Software\opti-essai\a\b"
MOI = Ruche.UTILISATEUR


@pytest.fixture
def w():
    return WindowsReel()


@pytest.fixture
def cle():
    yield ESSAI
    for c in (ESSAI, r"Software\opti-essai\a", r"Software\opti-essai"):
        for n in ("x", "é", "", "y"):
            registre.effacer(MOI, c, n)
        registre.effacer_cle_vide(MOI, c)


@pytest.mark.parametrize("valeur", [
    nombre(0), nombre(0xFFFFFFFF), texte(""), texte("é 日本 ;="), Valeur(3, bytes(range(256)) * 5), Valeur(1, b"x\0"),
    Valeur(1, b"a\0b\0"), Valeur(4, b""), Valeur(7, "a\0b\0\0".encode("utf-16-le")), Valeur(11, b"\1" * 8),
    Valeur(2, "%TEMP%\0".encode("utf-16-le")), Valeur(99, b"inconnu")])
@pytest.mark.parametrize("nom", ["x", "é", ""])
def test_registre_octet_par_octet(w, cle, valeur, nom):
    assert w.lire_valeur(MOI, cle, nom) is None
    w.ecrire_valeur(MOI, cle, nom, valeur)
    assert w.lire_valeur(MOI, cle, nom) == valeur and w.lire_valeur(MOI, cle.upper(), nom) == valeur
    w.effacer_valeur(MOI, cle, nom)
    assert w.lire_valeur(MOI, cle, nom) is None
    w.effacer_valeur(MOI, cle, nom)  # déjà absente : pas une erreur


def test_registre_lu_comme_windows(w, cle):
    w.ecrire_valeur(MOI, cle, "x", nombre(7))
    w.ecrire_valeur(MOI, cle, "y", texte("bonjour"))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle) as k:
        assert winreg.QueryValueEx(k, "x") == (7, winreg.REG_DWORD)
        assert winreg.QueryValueEx(k, "y") == ("bonjour", winreg.REG_SZ)


def test_cles_creees_puis_effacees(w, cle):
    parents = [r"Software\opti-essai", r"Software\opti-essai\a", cle]
    assert w.cles_absentes(MOI, cle) == parents
    w.ecrire_valeur(MOI, cle, "x", nombre(1))
    assert w.cles_absentes(MOI, cle) == [] and not w.effacer_cle_vide(MOI, cle)
    assert not w.effacer_cle_vide(MOI, parents[0])  # contient une autre clé
    w.effacer_valeur(MOI, cle, "x")
    assert all(w.effacer_cle_vide(MOI, c) for c in reversed(parents)) and w.cles_absentes(MOI, cle) == parents
    assert w.effacer_cle_vide(MOI, cle)  # déjà partie


def test_liste_noire_sur_le_vrai_windows(w):
    with pytest.raises(interdits.Interdit):
        w.ecrire_valeur(Ruche.PC, r"SOFTWARE\Policies\Microsoft\Windows Defender", "x", nombre(1))
    with pytest.raises(interdits.Interdit):
        w.regler_service("WinDefend", 4, False)


def test_compte_et_constats(w):
    assert w.utilisateur.startswith("S-1-5-")
    vus = {c: w.constat(c) for c in Constat}
    print(vus)
    assert vus[Constat.SANS_X3D_DOUBLE] is True and vus[Constat.SANS_COMPTE_ENFANT] is None
    assert all(v in (True, False, None) for v in vus.values())


def test_services(w):
    assert services.lire("service-qui-n-existe-pas") is None
    with pytest.raises(ErreurWindows):
        services.regler("service-qui-n-existe-pas", 3, False)
    presents = {a.nom: s for o in OPTIONS for a in o.actions if isinstance(a, ReglerService)
                and (s := w.lire_service(a.nom)) is not None}
    print(presents)
    assert presents, "aucun des services du catalogue sur cette machine"
    nom, avant = next(iter(presents.items()))
    for mode, differe in ((2, True), (2, False), (4, False), (3, False)):
        w.regler_service(nom, mode, differe)
        lu = w.lire_service(nom)
        assert (lu.demarrage, lu.differe) == (mode, differe)
    w.regler_service(nom, avant.demarrage, avant.differe)
    assert (w.lire_service(nom).demarrage, w.lire_service(nom).differe) == (avant.demarrage, avant.differe)


def test_alimentation(w):
    actif = w.lire_alimentation()
    assert w.alimentation_existe(actif) and not w.alimentation_existe("00000000-0000-0000-0000-000000000001")
    w.choisir_alimentation(actif)
    assert w.lire_alimentation() == actif


def test_applications_lues(w):
    assert w.lire_application("Application.Qui.N.Existe.Pas") is None
    print(sorted(w._applications)[:200])
    with pytest.raises(ErreurWindows):
        commandes.arguments("retirer", "x'; calc; '")


def test_application_retiree_puis_remise(w, tmp_path):
    """Le Hub de commentaires est sur ces machines : une vraie application, retirée puis remise sans Internet."""
    o = next(o for o in OPTIONS if o.nom == "Hub de commentaires")
    avant = w.lire_application(o.actions[0].nom)
    if avant is None:
        pytest.skip("application absente de cette machine")
    m = Moteur(w, Journal(tmp_path / "j"))
    r = m.appliquer(o)
    assert r.ok, r
    w.relire()
    assert w.lire_application(o.actions[0].nom) is None and m.statut(o) is Statut.APPLIQUEE
    r = m.annuler(o.id)
    print(avant, r)
    assert avant.origine is False or r.ok


def test_bilan():
    b = bilan.lire()
    print(b)
    assert b.windows and b.edition and b.build > 20000 and b.processeur and b.memoire > 1 << 30
    assert 0 < b.disque_libre < b.disque_total


def test_programmes_au_demarrage(w):
    print([(p.nom, p.editeur, p.actif, p.verrou) for p in demarrage.lister(w)])
    assert "Microsoft" in w.editeur(r'"C:\Windows\System32\notepad.exe" /x')
    assert w.editeur(r"\\serveur\x.exe") == "" and w.editeur("n'existe pas") == ""


# ---------------------------------------------------------------- disque
@pytest.fixture
def temp(tmp_path):
    """Un dossier d'essai dans le vrai dossier temporaire du compte."""
    d = fichiers.DisqueReel()
    racine = d.chemin(Dossier.TEMP_COMPTE)
    assert racine is not None
    essai = os.path.join(racine, "opti-essai")
    os.makedirs(os.path.join(essai, "sous"))
    yield d, essai
    import shutil

    shutil.rmtree(essai, ignore_errors=True)


def ecrire(*morceaux, vieux=False):
    chemin = os.path.join(*morceaux)
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("x" * 10)
    if vieux:
        os.utime(chemin, (1e9, 1e9))
    return chemin


def test_effacer_par_poignee(temp, tmp_path):
    d, essai = temp
    e, limite = os.path.basename(essai), 4e9
    ecrire(essai, "a.txt")
    ouvert = ecrire(essai, "ouvert.txt")
    with open(ouvert, encoding="utf-8"), pytest.raises(ErreurWindows):
        d.supprimer(Dossier.TEMP_COMPTE, (e, "ouvert.txt"), Genre.FICHIER, limite)
    with pytest.raises(ErreurWindows, match="modifié"):
        d.supprimer(Dossier.TEMP_COMPTE, (e, "a.txt"), Genre.FICHIER, 1e9)
    with pytest.raises(ErreurWindows):  # pas vide
        d.supprimer(Dossier.TEMP_COMPTE, (e,), Genre.DOSSIER, None)
    with pytest.raises(ErreurWindows, match="changé"):
        d.supprimer(Dossier.TEMP_COMPTE, (e, "a.txt"), Genre.DOSSIER, None)
    d.supprimer(Dossier.TEMP_COMPTE, (e, "a.txt"), Genre.FICHIER, limite)
    d.supprimer(Dossier.TEMP_COMPTE, (e, "ouvert.txt"), Genre.FICHIER, limite)
    d.supprimer(Dossier.TEMP_COMPTE, (e, "sous"), Genre.DOSSIER, None)
    assert os.listdir(essai) == []


def test_vrai_lien_piege(temp, tmp_path):
    """Une jonction vers un dossier précieux, posée avant ou après le calcul : rien n'y est effacé."""
    import _winapi

    d, essai = temp
    precieux = tmp_path / "Documents"
    precieux.mkdir()
    these = ecrire(precieux, "these.txt", vieux=True)
    _winapi.CreateJunction(str(precieux), os.path.join(essai, "piege"))
    e = os.path.basename(essai)
    genres = {x.nom: x.genre for x in d.lister(essai)}
    assert genres == {"piege": Genre.LIEN, "sous": Genre.DOSSIER}
    for relatif, genre in (((e, "piege", "these.txt"), Genre.FICHIER), ((e, "piege"), Genre.DOSSIER)):
        with pytest.raises(ErreurWindows, match="hors du dossier"):
            d.supprimer(Dossier.TEMP_COMPTE, relatif, genre, None)
    b = nettoyage.examiner(d, nettoyage.ELEMENTS[0])
    assert not [x for x in b.trouves if "piege" in x.relatif]
    assert os.path.exists(these) and os.path.exists(os.path.join(essai, "piege"))
    os.rmdir(os.path.join(essai, "piege"))


def test_nettoyage_garde_le_recent(temp):
    d, essai = temp
    ecrire(essai, "vieux.txt", vieux=True)  # créé à l'instant : Windows garde la vraie date de création
    b = nettoyage.examiner(d, nettoyage.ELEMENTS[0])
    print(b.nombre, b.taille, b.illisibles)
    assert not [x for x in b.trouves if "opti-essai" in x.relatif]


def test_corbeille_et_shaders(temp):
    d, _ = temp
    print(d.corbeille(), {x.value: d.chemin(x) for x in Dossier})
    nettoyage.nettoyer(d, nettoyage.examiner(d, nettoyage.ELEMENTS[1]))
    assert d.corbeille() == (0, 0)


def test_onedrive_reel(temp):
    d, _ = temp
    x = onedrive.examiner(d)
    print(x, d.dossiers_personnels(), d.comptes_onedrive(), d.onedrive_des_autres())
    assert set(d.dossiers_personnels()) >= {"Bureau", "Documents", "Téléchargements"}
    assert "illisible" not in x.blocages


# ---------------------------------------------------------------- le logiciel entier
def test_dossier_de_l_historique_protege():
    """Un compte ordinaire lit, n'écrit pas ; un dossier préparé par quelqu'un d'autre est refusé."""
    import subprocess

    from optimiseur.windows import coffre

    d = coffre.dossier_protege("opti-essai")
    try:
        assert coffre.proprietaire(d) == "S-1-5-32-544"
        (d / "historique.jsonl").write_text("x")
        for x in (d, d / "historique.jsonl"):
            lu = subprocess.run(["icacls", str(x)], capture_output=True, text=True, check=True).stdout
            print(lu)
            droits = [ligne.replace(str(x), "").strip() for ligne in lu.splitlines() if ":(" in ligne]
            assert len(droits) == 3
            assert [ligne for ligne in droits if "(F)" not in ligne and not ligne.endswith("(R)")] == []
            assert sum("(F)" in ligne for ligne in droits) == 2
        assert coffre.dossier_protege("opti-essai") == d and (d / "historique.jsonl").read_text() == "x"
        subprocess.run(["icacls", str(d), "/setowner", "*S-1-5-32-545"], capture_output=True, check=True)
        with pytest.raises(ErreurWindows):
            coffre.dossier_protege("opti-essai")
    finally:
        (d / "historique.jsonl").unlink(missing_ok=True)
        d.rmdir()


def test_une_seule_fenetre_a_la_fois():
    from optimiseur.windows import coffre

    d = coffre.dossier_protege("opti-essai-verrou")
    try:
        premier = coffre.Verrou(d)
        with pytest.raises(coffre.DejaOuvert):
            coffre.Verrou(d)
        premier.rendre()
        premier.rendre()
        coffre.Verrou(d).rendre()
        assert not list(d.iterdir())  # le fichier du verrou part avec lui
    finally:
        d.rmdir()


def test_onedrive_derriere_une_jonction(tmp_path, monkeypatch):
    import _winapi

    vrai, lien = tmp_path / "vrai", tmp_path / "OneDrive"
    (vrai / "Documents").mkdir(parents=True)
    _winapi.CreateJunction(str(vrai), str(lien))
    connu = fichiers.dossier_connu
    monkeypatch.setattr(fichiers, "dossier_connu", lambda i: {
        fichiers.PERSONNELS["Documents"]: str(lien / "Documents"), fichiers.PROFIL: str(tmp_path)}.get(i) or connu(i))
    try:
        assert onedrive.Blocage.REDIRIGE in onedrive.examiner(fichiers.DisqueReel()).blocages
    finally:
        os.rmdir(lien)


def test_compte_modifiable():
    from optimiseur.windows import compte

    raison = compte.raison_lecture_seule()
    print("lecture seule :", raison)
    assert raison in (None, compte.GERE)  # administrateur, dans son propre compte


def test_fenetre_sur_le_vrai_windows(w):
    """Un profil entier appliqué puis annulé par la fenêtre. Ces machines n'ont pas de carte graphique."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from optimiseur import pc
    from optimiseur.catalogue.profils import PROFILS
    from optimiseur.interface.fenetre import CARTE, Fenetre
    from tests.galerie import attendre

    app = QApplication.instance() or QApplication([])
    avant = etat_complet(w)
    p = pc.reel()
    assert pc.reel().lecture_seule == pc.DEJA_OUVERT  # une deuxième fenêtre ne peut rien modifier
    assert p.lecture_seule is None and not p.demonstration  # une machine virtuelle, reconnue comme telle
    assert p.essais is not None and p.essais.redemarre() and 0 < time.time() - p.essais.demarre_le() < 86400
    f = Fenetre(p, confirmer=lambda *_: True)
    messages = []
    f.informer = lambda *a: messages.append(a)
    f.show()
    attendre(f, 120)
    print(f.bilan, {i: x.statut.value for i, x in f.lignes.items()}, list(f.b_programmes))
    assert not messages and f.bilan.windows and f.bilan.processeur and not f.choisies()
    assert etat_complet(w) == avant  # ouvrir ne change rien
    f.aller(CARTE)
    app.processEvents()
    assert f.gpu.fenetre is None and f.gpu.v.count() == 1  # « carte inaccessible », sans planter

    f.choisir_profil("allege")
    choisies = [o.id for o in f.choisies()]
    f.b_appliquer.click()
    attendre(f, 120)  # appliquer, puis relire
    attendre(f, 120)
    faites = [i for i in choisies if f.lignes[i].statut is Statut.APPLIQUEE]
    print("choisies", choisies, "faites", faites, messages)
    f.b_tout_annuler.click()
    attendre(f, 120)
    attendre(f, 120)
    f.close()
    assert len(faites) > 15 and set(faites) <= set(PROFILS["allege"]) and faites == choisies
    assert not messages and not f.isVisible() and not p.moteur.actifs()
    libre = pc.reel()  # la place est rendue
    assert libre.lecture_seule is None
    libre.fermer()
    apres = etat_complet(w)
    assert {k: (avant[k], apres[k]) for k in avant if avant[k] != apres[k]} == {}


def etat_complet(w):
    """Tout ce que le catalogue peut toucher, clés comprises."""
    from optimiseur import etats

    lus = {}
    for o in OPTIONS:
        for a in o.actions:
            if hasattr(a, "ruche"):
                lus[(o.id, a.ruche, a.cle, a.nom)] = (w.lire_valeur(a.ruche, a.cle, a.nom),
                                                     tuple(w.cles_absentes(a.ruche, a.cle)))
            else:
                e = etats.lire(w, a)
                e.pop("en_marche", None)  # Windows lance et arrête ses services lui-même
                lus[(o.id, str(a))] = e
    return lus


def test_tout_appliquer_puis_tout_annuler(w, tmp_path):
    """Les options réversibles, pour de vrai, puis retour exact."""
    m = Moteur(w, Journal(tmp_path / "journal"), tenir_a_jour(tmp_path / "secours.reg", w.utilisateur))
    avant = etat_complet(w)
    issues = {o.id: m.appliquer(o) for o in OPTIONS if o.reversible}
    print({k: (r.issue.value, r.raison) for k, r in issues.items()})
    try:
        assert not [k for k, r in issues.items() if r.issue in (Issue.ECHEC, Issue.A_VERIFIER)]
        faites = [k for k, r in issues.items() if r.issue is Issue.FAIT]
        assert len(faites) > 30
        assert all(m.statut(par_id(k)) is Statut.APPLIQUEE for k in faites)
        assert (tmp_path / "secours.reg").stat().st_size > 1000
    finally:
        retours = m.tout_annuler()
    print([(r.option, r.issue.value, r.raison) for r in retours if not r.ok])
    assert all(r.ok for r in retours)
    apres = etat_complet(w)
    assert {k: (avant[k], apres[k]) for k in avant if avant[k] != apres[k]} == {}
