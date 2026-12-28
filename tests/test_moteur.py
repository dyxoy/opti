"""Étape 3 : appliquer puis annuler redonne exactement l'état de départ (SPEC.md §7)."""

from __future__ import annotations

import random

import pytest

from optimiseur import secours
from optimiseur.actions import Demarrage, EcrireValeur, ReglerService, Ruche, nombre, texte
from optimiseur.catalogue import OPTIONS, par_id
from optimiseur.journal import Journal
from optimiseur.moteur import Issue, Moteur, Statut
from optimiseur.simulation.faux_windows import FauxWindows
from optimiseur.windows.base import Application, Constat, ErreurWindows, Service
from tests.aides import REVERSIBLES, faux_pc


def moteur(tmp_path, w=None, **options):
    w = w or faux_pc()
    return w, Moteur(w, Journal(tmp_path / "journal"), **options)


class JournalRapide(Journal):
    """En mémoire : 1 000 suites sans attendre le disque."""
    def __init__(self):
        self.octets = b""

        class Fichier:
            parent = type("P", (), {"mkdir": lambda self, **k: None})()
        self.fichier = Fichier()

    def _octets(self):
        return self.octets

    def _ajouter(self, octets):
        self.octets += octets

    def _couper(self, longueur):
        self.octets = self.octets[:longueur]


@pytest.mark.parametrize("lot", range(10))
def test_mille_suites_au_hasard(lot):
    for graine in range(lot * 100, lot * 100 + 100):
        r = random.Random(graine)
        w = faux_pc(graine)
        depart = w.instantane()
        m = Moteur(w, JournalRapide())
        for _ in range(r.randrange(1, 25)):
            o = r.choice(REVERSIBLES)
            if r.random() < 0.65:
                issue = m.appliquer(o).issue
                assert issue in (Issue.FAIT, Issue.DEJA, Issue.REFUSE), (graine, o.id, issue)
                if issue is not Issue.REFUSE:
                    assert m.statut(o) is Statut.APPLIQUEE, (graine, o.id)
            else:
                assert m.annuler(o.id).issue in (Issue.FAIT, Issue.REFUSE), (graine, o.id)
        assert all(x.ok for x in m.tout_annuler()), graine
        assert w.instantane() == depart, graine
        c = m.historique()
        assert not c.actifs and not c.cles and not c.abime


def test_chaque_option_seule(tmp_path):
    for i, o in enumerate(OPTIONS):
        w, m = moteur(tmp_path / o.id, faux_pc(i))
        depart, avant = w.instantane(), m.statut(o)
        issue = m.appliquer(o).issue
        if avant is Statut.SANS_OBJET:
            assert issue is Issue.REFUSE
            continue
        assert issue is (Issue.DEJA if avant is Statut.APPLIQUEE else Issue.FAIT), o.id
        assert m.statut(o) is Statut.APPLIQUEE, o.id
        m.tout_annuler()
        assert w.instantane() == depart, o.id


def test_premiere_capture_gardee(tmp_path):
    """Windows remet le réglage, la personne réapplique : « Annuler » rend toujours l'état d'avant le logiciel."""
    w, m = moteur(tmp_path, FauxWindows())
    o = par_id("P04")
    a = o.actions[0]
    w.poser(a.ruche, a.cle, a.nom, nombre(7))
    assert m.appliquer(o).issue is Issue.FAIT
    w.poser(a.ruche, a.cle, a.nom, nombre(1))
    assert m.statut(o) is Statut.PAS_APPLIQUEE
    assert m.appliquer(o).issue is Issue.FAIT and len(m.actifs()) == 1
    assert m.annuler("P04").ok and w.lire_valeur(a.ruche, a.cle, a.nom) == nombre(7)


def test_change_entre_temps_on_demande(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    o = par_id("P04")
    a = o.actions[0]
    m.appliquer(o)
    w.poser(a.ruche, a.cle, a.nom, nombre(9))
    r = m.annuler("P04")
    assert r.issue is Issue.CHANGE and r.cibles == [a] and w.lire_valeur(a.ruche, a.cle, a.nom) == nombre(9)
    assert m.annuler("P04", forcer=True).ok and w.lire_valeur(a.ruche, a.cle, a.nom) is None


def test_change_entre_temps_et_garde(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    a = par_id("P04").actions[0]
    m.appliquer(par_id("P04"))
    w.poser(a.ruche, a.cle, a.nom, nombre(9))
    assert m.garder("P04").ok and not m.actifs() and w.lire_valeur(a.ruche, a.cle, a.nom) == nombre(9)
    assert m.annuler("P04").issue is Issue.REFUSE and m.garder("P04").issue is Issue.REFUSE


def test_cle_partagee_effacee_seulement_quand_elle_est_vide(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    depart = w.instantane()
    m.appliquer(par_id("E01"))
    m.appliquer(par_id("E02"))
    m.annuler("E01")  # la clé Edge, créée par E01, sert encore à E02
    assert m.statut(par_id("E02")) is Statut.APPLIQUEE
    m.annuler("E02")
    assert w.instantane() == depart


def test_cle_remplie_par_un_autre_programme_gardee(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    a = par_id("E01").actions[0]
    m.appliquer(par_id("E01"))
    w.poser(a.ruche, a.cle, "Autre", nombre(1))
    assert m.annuler("E01").ok and w.lire_valeur(a.ruche, a.cle, "Autre") == nombre(1)


def test_partie_de_texte_le_reste_est_garde(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    a = par_id("J03").actions[0]
    w.poser(a.ruche, a.cle, a.nom, texte("VRROptimizeEnable=0;"))
    m.appliquer(par_id("J03"))
    assert w.lire_valeur(a.ruche, a.cle, a.nom) == texte("VRROptimizeEnable=0;SwapEffectUpgradeEnable=1;")
    w.poser(a.ruche, a.cle, a.nom, texte("VRROptimizeEnable=1;SwapEffectUpgradeEnable=1;Neuf=3;"))  # par Windows
    assert m.annuler("J03").ok
    assert w.lire_valeur(a.ruche, a.cle, a.nom) == texte("VRROptimizeEnable=1;Neuf=3;")


def test_etat_illisible_rien_n_est_touche(tmp_path, monkeypatch):
    w, m = moteur(tmp_path)
    depart = w.instantane()

    def panne(*a):
        raise ErreurWindows("accès refusé")
    monkeypatch.setattr(w, "lire_valeur", panne)
    assert m.statut(par_id("P01")) is Statut.ILLISIBLE and m.appliquer(par_id("P01")).issue is Issue.REFUSE
    assert w.instantane() == depart and not m.historique().lignes


@pytest.mark.parametrize("refusee", range(3))
def test_ecriture_refusee_tout_est_remis(tmp_path, refusee):
    w, m = moteur(tmp_path, FauxWindows())
    o, depart = par_id("E04"), w.instantane()

    def refus(quoi, details):
        if quoi == "ecrire_valeur" and details[2] == o.actions[refusee].nom:
            raise ErreurWindows("accès refusé")
    w.sur_ecriture = refus
    r = m.appliquer(o)
    assert r.issue is Issue.ECHEC and "accès refusé" in r.raison and r.cibles == [o.actions[refusee]]
    assert w.instantane() == depart and not m.actifs()


def test_ecriture_ignoree_par_windows(tmp_path, monkeypatch):
    """Windows répond « réussi » sans rien changer : affiché comme un échec, jamais comme un succès."""
    w, m = moteur(tmp_path, FauxWindows())
    monkeypatch.setattr(w, "_ecrire_valeur", lambda *a: None)
    assert m.appliquer(par_id("P01")).issue is Issue.ECHEC and not m.actifs()


def test_retour_impossible_reste_dans_l_historique(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    m.appliquer(par_id("E04"))
    m.appliquer(par_id("P04"))

    def refus(quoi, details):
        if quoi == "effacer_valeur" and details[2] == "ShowMicrosoftRewards":
            raise ErreurWindows("accès refusé")
    w.sur_ecriture = refus
    issues = {r.option: r for r in m.tout_annuler()}
    assert issues["P04"].ok and issues["E04"].issue is Issue.A_VERIFIER
    assert [a.nom for a in issues["E04"].cibles] == ["ShowMicrosoftRewards"]
    assert [x.option for x in m.en_suspens()] == ["E04"]
    w.sur_ecriture = None
    assert m.annuler("E04").ok and not m.actifs()


def test_cle_du_systeme_jamais_creee(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    assert m.statut(par_id("J05")) is Statut.SANS_OBJET and m.appliquer(par_id("J05")).issue is Issue.REFUSE
    a = par_id("J05").actions[0]
    w.creer_cle(a.ruche, a.cle)
    assert m.appliquer(par_id("J05")).ok and w.lire_valeur(a.ruche, a.cle, a.nom) == nombre(2)


def test_souris_relue_tout_de_suite(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    m.appliquer(par_id("P04"))
    assert w.souris_relue == 0
    m.appliquer(par_id("J04"))
    m.annuler("J04")
    assert w.souris_relue == 2


def test_service_absent_et_service_qui_refuse_de_s_arreter(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    assert m.statut(par_id("V02")) is Statut.SANS_OBJET and m.appliquer(par_id("V02")).issue is Issue.REFUSE
    w.services["diagtrack"] = Service(2, True, True)

    def refus(quoi, details):
        if quoi == "arreter_service":
            raise ErreurWindows("le service ne répond pas")
    w.sur_ecriture = refus
    assert m.appliquer(par_id("P10")).ok and w.services["diagtrack"] == Service(4, False, True)  # vrai au redémarrage
    assert m.annuler("P10").ok and w.services["diagtrack"] == Service(2, True, True)


@pytest.mark.parametrize("reponse", [False, None])
def test_condition_non_remplie_ou_inconnue(tmp_path, reponse):
    w, m = moteur(tmp_path)
    w.services["spooler"] = Service(2, False, True)
    w.constats[Constat.SANS_IMPRIMANTE] = reponse
    assert m.statut(par_id("V05")) is Statut.CONDITION and m.appliquer(par_id("V05")).issue is Issue.REFUSE
    assert w.services["spooler"].demarrage == Demarrage.AUTOMATIQUE


def test_application_remise_ou_a_reprendre_dans_le_store(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    meteo, notes = (next(o for o in OPTIONS if o.nom == n) for n in ("Météo", "Pense-bêtes"))
    w.applications = {o.actions[0].nom.lower(): Application("1", o is meteo) for o in (meteo, notes)}
    assert m.appliquer(meteo).ok and m.appliquer(notes).ok and not w.applications
    assert m.statut(meteo) is Statut.APPLIQUEE
    assert m.annuler(meteo.id).ok and list(w.applications) == [meteo.actions[0].nom.lower()]
    r = m.annuler(notes.id)
    assert r.issue is Issue.STORE and [x.option for x in m.actifs()] == [notes.id]
    assert m.annuler(notes.id, forcer=True).issue is Issue.STORE and not m.en_suspens()  # rien d'« interrompu »
    w.applications[notes.actions[0].nom.lower()] = Application("2", False)  # reprise dans le Store
    assert m.annuler(notes.id).ok and not m.actifs()


def test_deux_comptes_windows(tmp_path):
    """Les réglages d'un compte ne s'annulent que depuis lui ; ceux du PC, depuis les deux."""
    a, ma = moteur(tmp_path, FauxWindows("S-A"))
    ma.appliquer(par_id("P04"))
    ma.appliquer(par_id("P01"))
    b = FauxWindows("S-B")
    b.registre = {k: v for k, v in a.registre.items() if k[0] == "HKLM"} | {("HKCU", ""): ("", {})}
    mb = Moteur(b, Journal(tmp_path / "journal"))
    assert [x.option for x in mb.actifs()] == ["P01"] and mb.annuler("P04").issue is Issue.REFUSE
    mb.appliquer(par_id("P04"))
    assert mb.annuler("P04").ok and mb.annuler("P01").ok
    assert [x.option for x in ma.actifs()] == ["P04"]
    assert ma.annuler("P04").ok and len(a.registre) >= 2 and ("HKCU", "software") not in a.registre


def test_disque_plein(tmp_path, monkeypatch):
    w, m = moteur(tmp_path)
    depart = w.instantane()

    def plein(octets):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(m.journal, "_ajouter", plein)
    assert m.appliquer(par_id("P01")).issue is Issue.REFUSE and w.instantane() == depart


def test_journal_abime_au_milieu(tmp_path):
    """Rien de nouveau n'est appliqué, mais ce qui reste lisible s'annule."""
    w, m = moteur(tmp_path, FauxWindows())
    m.appliquer(par_id("P04"))
    m.appliquer(par_id("P05"))
    lignes = m.journal.fichier.read_bytes().split(b"\n")
    lignes[1] = lignes[1].replace(b"fin", b"fun")
    m.journal.fichier.write_bytes(b"\n".join(lignes))
    assert m.historique().abime and m.appliquer(par_id("P02")).issue is Issue.REFUSE
    assert all(r.ok for r in m.tout_annuler()) and not m.actifs()


# ---------------------------------------------------------------- fichier de secours
def lire_reg(texte_reg: str) -> dict:
    """Relit le .reg comme Windows : la dernière ligne gagne."""
    valeurs, cle = {}, None
    for ligne in texte_reg.split("\r\n"):
        if ligne.startswith("["):
            cle = ligne[1:-1]
        elif ligne.startswith('"'):
            nom, _, v = ligne.partition('"=')
            valeurs[(cle, nom[1:])] = v
    return valeurs


def test_fichier_de_secours(tmp_path):
    fichier = tmp_path / "secours.reg"
    w = FauxWindows()
    w, m = moteur(tmp_path, w, apres=secours.tenir_a_jour(fichier, w.utilisateur))
    p4, p5, j4 = (par_id(x) for x in ("P04", "P05", "J04"))
    w.poser(Ruche.UTILISATEUR, p4.actions[0].cle, "Start_TrackProgs", nombre(1))
    w.poser(Ruche.UTILISATEUR, j4.actions[0].cle, "MouseSpeed", texte('a"\\'))
    w.poser(Ruche.UTILISATEUR, j4.actions[0].cle, "MouseThreshold1", texte("é\n"))
    w.services["diagtrack"] = Service(2, True, True)
    for o in (p4, p5, j4, par_id("P10")):
        assert m.appliquer(o).ok
    octets = fichier.read_bytes()
    assert octets.startswith(b"\xff\xfe") and not (tmp_path / "secours.tmp").exists()
    v = lire_reg(octets.decode("utf-16"))
    souris = "HKEY_CURRENT_USER\\Control Panel\\Mouse"
    assert v[("HKEY_CURRENT_USER\\" + p4.actions[0].cle, "Start_TrackProgs")] == "dword:00000001"
    assert v[("HKEY_CURRENT_USER\\" + p5.actions[0].cle, "HttpAcceptLanguageOptOut")] == "-"
    assert v[(souris, "MouseSpeed")] == '"a\\"\\\\"' and v[(souris, "MouseThreshold2")] == "-"
    assert v[(souris, "MouseThreshold1")] == "hex(1):e9,00,0a,00,00,00"
    service = "HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\DiagTrack"
    assert v[(service, "Start")] == "dword:00000002" and v[(service, "DelayedAutostart")] == "dword:00000001"
    m.tout_annuler()
    assert not lire_reg(fichier.read_bytes().decode("utf-16"))


def test_actions_relues_du_journal(tmp_path):
    from optimiseur.actions import depuis_dict, en_dict

    for a in [a for o in OPTIONS for a in o.actions]:
        assert depuis_dict(en_dict(a)) == a
    assert isinstance(depuis_dict(en_dict(ReglerService("Fax", Demarrage.MANUEL))).demarrage, Demarrage)
    assert isinstance(depuis_dict(en_dict(EcrireValeur(Ruche.PC, "a", "b", nombre(1)))).ruche, Ruche)


def test_secours_pret_avant_la_premiere_ecriture(tmp_path):
    """Le PC s'arrête pendant l'écriture : le .reg contient déjà l'état d'origine."""
    fichier = tmp_path / "secours.reg"
    w = FauxWindows()
    w, m = moteur(tmp_path, w, apres=secours.tenir_a_jour(fichier, w.utilisateur))
    vus = []
    w.sur_ecriture = lambda *_: vus.append(fichier.read_bytes().decode("utf-16") if fichier.exists() else "")
    assert m.appliquer(par_id("P04")).ok
    assert vus and all("Start_TrackProgs" in x for x in vus)


def test_historique_repare(tmp_path):
    w, m = moteur(tmp_path, FauxWindows())
    depart = w.instantane()
    for x in ("P04", "P05"):
        assert m.appliquer(par_id(x)).ok
    f = m.journal.fichier
    abime = f.read_bytes().replace(b'"fin"', b'"fun"', 1) + b"coup"
    f.write_bytes(abime)
    assert m.historique().abime
    avant = m.historique().lignes
    copie = m.journal.reparer()
    assert copie.read_bytes() == abime and m.journal.reparer() != copie  # jamais écrasée
    assert not m.historique().abime and m.historique().lignes == avant
    assert m.appliquer(par_id("P02")).ok and all(r.ok for r in m.tout_annuler()) and w.instantane() == depart


def test_nom_mal_code_dans_le_journal(tmp_path):
    """Windows accepte des noms de valeurs qui ne sont pas du texte correct."""
    from optimiseur.catalogue.fiche import Categorie, Option, Preuve

    w, m = moteur(tmp_path, FauxWindows())
    o = Option("X\ud800", Categorie.DEMARRAGE, "x", "x", "x", Preuve.COMMUNAUTE, "",
               (EcrireValeur(Ruche.UTILISATEUR, "Software\\x", "a\ud800", nombre(1)),))
    assert m.appliquer(o).ok and m.annuler(o.id).ok and not m.historique().abime
