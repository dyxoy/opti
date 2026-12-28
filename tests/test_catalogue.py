"""Étape 5 : chaque fiche est complète, sourcée et sans surprise (SPEC.md §5)."""

from __future__ import annotations

import re
from collections import Counter

from optimiseur.actions import EcrirePartie, EcrireValeur, Ruche, cible, de_l_utilisateur
from optimiseur.catalogue import OPTIONS, PROFILS, Preuve
from optimiseur.catalogue.fiche import Categorie
from optimiseur.moteur import Moteur, Statut
from optimiseur.simulation.faux_windows import FauxWindows


def test_textes_complets():
    for o in OPTIONS:
        for t in (o.nom, o.effet, o.casse):
            assert t and t == t.strip() and "  " not in t, o.id
        assert o.effet.endswith(".") and o.casse.endswith((".", "normal.")) and not o.nom.endswith("."), o.id
        assert len(o.nom) <= 60 and o.actions, o.id


def test_aucune_promesse():
    """Ni pourcentage, ni images par seconde, ni ton alarmant (SPEC.md §1 et §2, règle 7)."""
    for o in OPTIONS:
        t = f"{o.nom} {o.effet} {o.casse}".lower()
        assert not re.search(r"\d ?%|\bfps\b|par seconde|boost|accélér|plus rapide|danger|menace|espion", t), o.id


def test_numeros_et_cibles_uniques():
    assert not [n for n, k in Counter(o.id for o in OPTIONS).items() if k > 1]
    cibles = Counter(cible(a) for o in OPTIONS for a in o.actions)
    assert not [c for c, k in cibles.items() if k > 1]
    valeurs = {cible(a) for o in OPTIONS for a in o.actions if isinstance(a, EcrireValeur)}
    assert not [a for o in OPTIONS for a in o.actions if isinstance(a, EcrirePartie) and cible(a)[:4] in valeurs]


def test_sources():
    for o in OPTIONS:
        microsoft = o.source.startswith(("https://learn.microsoft.com/", "https://support.microsoft.com/"))
        assert o.source.startswith("https://"), o.id
        assert microsoft or o.preuve is Preuve.COMMUNAUTE, o.id


def test_reglages_du_compte_ou_du_pc_jamais_les_deux():
    """Sinon « Annuler » depuis un autre compte ne rendrait que la moitié de l'état."""
    assert not [o.id for o in OPTIONS if len({de_l_utilisateur(a) for a in o.actions}) > 1]


def test_une_strategie_du_pc_previent():
    """Une clé « Policies » peut afficher « géré par votre organisation » : la fiche le dit pour Edge et les réglages
    visibles dans Paramètres."""
    edge = [o for o in OPTIONS if any(getattr(a, "cle", "").endswith(r"Microsoft\Edge") for a in o.actions)]
    assert len(edge) == 5 and all("organisation" in o.casse for o in edge)
    assert not [o.id for o in edge if any(a.ruche is not Ruche.PC for a in o.actions)]


def test_profils():
    par_numero = {o.id: o for o in OPTIONS}
    assert set(PROFILS) == {"discret", "joueur", "allege"}
    for nom, options in PROFILS.items():
        assert len(set(options)) == len(options)
        for n in options:
            assert par_numero[n].reversible and par_numero[n].categorie is not Categorie.APPLICATIONS, (nom, n)
    assert not {"P06", "P10", "P12"} & set(PROFILS["discret"])


def test_applications_irreversibles():
    assert all(o.reversible == (o.categorie is not Categorie.APPLICATIONS) for o in OPTIONS)


def test_rien_n_est_applique_ni_proposable_au_depart(tmp_path):
    """Windows neuf : aucune option n'est vue comme faite ; et rien n'est publiable avant d'être prouvé."""
    from optimiseur.journal import Journal

    m = Moteur(FauxWindows(), Journal(tmp_path / "j"))
    assert {m.statut(o) for o in OPTIONS} == {Statut.PAS_APPLIQUEE, Statut.SANS_OBJET}
    assert not [o.id for o in OPTIONS if o.publiable("Core") or o.publiable("Professional")]
