"""Le vrai Windows, sur les machines jetables de GitHub seulement : jamais sur le PC de quelqu'un.

Elles tournent avec Windows Server : ces essais prouvent que lire, écrire et revenir marche. Ils ne prouvent pas l'effet
visible de chaque option sous Windows 11 (SPEC.md §11, étape 9, dans le faux PC)."""

from __future__ import annotations

import os
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true",
                                reason="machines Windows de GitHub seulement")
if sys.platform == "win32":
    import winreg

    from optimiseur.windows import commandes, registre, services
    from optimiseur.windows.reel import WindowsReel

from optimiseur import interdits  # noqa: E402
from optimiseur.actions import ReglerService, Ruche, Valeur, nombre, texte  # noqa: E402
from optimiseur.catalogue import OPTIONS, par_id  # noqa: E402
from optimiseur.journal import Journal  # noqa: E402
from optimiseur.moteur import Issue, Moteur, Statut  # noqa: E402
from optimiseur.secours import tenir_a_jour  # noqa: E402
from optimiseur.windows.base import Constat, ErreurWindows  # noqa: E402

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
    for demarrage, differe in ((2, True), (2, False), (4, False), (3, False)):
        w.regler_service(nom, demarrage, differe)
        lu = w.lire_service(nom)
        assert (lu.demarrage, lu.differe) == (demarrage, differe)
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
