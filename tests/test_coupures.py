"""Étape 4 : le PC s'éteint à n'importe quel instant (SPEC.md §7.2, règle 4). L'origine revient toujours."""

from __future__ import annotations

import pytest

from optimiseur.catalogue import par_id
from optimiseur.journal import Journal
from optimiseur.moteur import Moteur
from optimiseur.windows.base import Service
from tests.aides import faux_pc


class Coupure(BaseException):
    """Comme une panne de courant : aucun `except Exception` ne la rattrape."""


class Courant:
    """Coupe au n-ième instant. Un instant = avant ou après une écriture dans Windows ou sur le disque."""
    def __init__(self, n: int):
        self.reste = n

    def instant(self) -> bool:
        self.reste -= 1
        return self.reste < 0


class JournalCoupable(Journal):
    courant: Courant | None = None

    def _ajouter(self, octets: bytes) -> None:
        if self.courant is None:
            return super()._ajouter(octets)
        if self.courant.instant():
            raise Coupure
        if self.courant.instant():  # la ligne n'est écrite qu'à moitié
            super()._ajouter(octets[:len(octets) // 2])
            raise Coupure
        if self.courant.instant():  # tout sauf la fin de ligne
            super()._ajouter(octets[:-1])
            raise Coupure
        super()._ajouter(octets)
        if self.courant.instant():
            raise Coupure

    def _couper(self, longueur: int) -> None:
        if self.courant is not None and self.courant.instant():
            raise Coupure
        super()._couper(longueur)


# Les trois premières sont aussi réappliquées. Pas J03 : son texte est partagé avec Windows, dont les changements sont
# gardés (test_partie_de_texte_le_reste_est_garde).
OPTIONS = ("P01", "E04", "A01", "P10", "J04", "J06", "J03")


def scene(tmp_path, graine):
    w = faux_pc(graine)
    w.services["diagtrack"] = Service(2, True, True)
    j = JournalCoupable(tmp_path / f"j{graine}")
    return w, j, Moteur(w, j)


def brancher(w, j, n):
    c = Courant(n)
    j.courant = c

    def etape(quoi, details):
        if c.instant():
            raise Coupure
    w.sur_ecriture = etape


def rallumer(w, j):
    j.courant = w.sur_ecriture = None
    return Moteur(w, Journal(j.fichier))


def scenario(m, quoi):
    if quoi == "appliquer":
        for o in OPTIONS:
            m.appliquer(par_id(o))
    elif quoi == "annuler":
        m.tout_annuler()
    else:  # Windows a remis des réglages, la personne réapplique
        for o in OPTIONS[:3]:
            m.appliquer(par_id(o))


@pytest.mark.parametrize("graine", range(4))
@pytest.mark.parametrize("quoi", ["appliquer", "annuler", "reappliquer"])
def test_coupure_a_chaque_instant(tmp_path, graine, quoi):
    n = coupures = 0
    while True:
        w, j, m = scene(tmp_path / f"{n}", graine)
        depart = w.instantane()
        if quoi != "appliquer":
            scenario(m, "appliquer")
        if quoi == "reappliquer":
            notees = {x.option for x in m.actifs()}  # les autres étaient déjà comme voulu : jamais touchées
            for o in notees & set(OPTIONS[:3]):
                a = par_id(o).actions[0]
                w.effacer_valeur(a.ruche, a.cle, a.nom)
        brancher(w, j, n)
        try:
            scenario(m, quoi)
        except Coupure:
            coupures += 1
        else:
            break
        m = rallumer(w, j)
        assert not m.historique().abime, n
        assert all(r.ok for r in m.tout_annuler(forcer=quoi == "reappliquer")), n
        assert w.instantane() == depart, n
        assert not m.actifs() and not m.historique().cles, n
        n += 1
    assert coupures > 25


def test_deux_coupures_de_suite(tmp_path):
    """Coupé pendant l'application, puis encore pendant le retour."""
    for n in range(0, 60, 7):
        for k in range(12):
            w, j, m = scene(tmp_path / f"{n}-{k}", n)
            depart = w.instantane()
            for essai, action in ((n, "appliquer"), (k, "annuler")):
                brancher(w, j, essai)
                try:
                    scenario(m, action)
                except Coupure:
                    pass
                j.courant = w.sur_ecriture = None
                m = Moteur(w, j)
            assert all(r.ok for r in m.tout_annuler()) and w.instantane() == depart, (n, k)


def test_changement_interrompu_montre_a_l_ouverture(tmp_path):
    w, j, m = scene(tmp_path, 1)
    brancher(w, j, 5)
    with pytest.raises(Coupure):
        m.appliquer(par_id("E04"))
    m = rallumer(w, j)
    assert [x.option for x in m.en_suspens()] == ["E04"]
    assert m.appliquer(par_id("E04")).ok and not m.en_suspens()  # ou bien : reprendre là où ça s'est arrêté
