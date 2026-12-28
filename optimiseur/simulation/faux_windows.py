"""Le faux Windows : registre, services, applications et alimentation en mémoire.

Chaque écriture passe par `_etape`, où les tests peuvent couper le courant (`Coupure`) ou faire refuser Windows."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..actions import Demarrage, Ruche, Valeur
from ..windows.base import Application, Constat, ErreurWindows, Service, Windows

EQUILIBRE = "381b4222-f694-41f0-9685-ff5bb260df2e"
PERFORMANCES = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"


class FauxWindows(Windows):
    def __init__(self, utilisateur: str = "S-1-5-21-1-1001"):
        self.utilisateur = utilisateur
        # {(ruche, clé en minuscules): (clé, {nom en minuscules: (nom, valeur)})}
        self.registre: dict[tuple[str, str], tuple[str, dict[str, tuple[str, Valeur]]]] = {}
        self.services: dict[str, Service] = {}
        self.applications: dict[str, Application] = {}
        self.retirees: dict[str, Application] = {}
        self.plans, self.plan = {EQUILIBRE, PERFORMANCES}, EQUILIBRE
        self.constats: dict[Constat, bool | None] = {c: True for c in Constat}
        self.souris_relue = 0
        self.raccourcis: dict[Ruche, list[str]] = {}
        self.editeurs: dict[str, str] = {}
        self.sur_ecriture: Callable[[str, tuple[Any, ...]], None] | None = None
        for r in Ruche:
            self.registre[(r.value, "")] = ("", {})

    # ---------------------------------------------------------------- pour les tests
    def _etape(self, quoi: str, *details: Any) -> None:
        if self.sur_ecriture is not None:
            self.sur_ecriture(quoi, details)

    def creer_cle(self, ruche: Ruche, cle: str) -> None:
        for c in self.cles_absentes(ruche, cle):
            self.registre[(ruche.value, c.lower())] = (c, {})

    def poser(self, ruche: Ruche, cle: str, nom: str, valeur: Valeur) -> None:
        self.creer_cle(ruche, cle)
        self.registre[(ruche.value, cle.lower())][1][nom.lower()] = (nom, valeur)

    def instantane(self) -> dict[str, Any]:
        """Tout l'état, à comparer avant et après."""
        return {"registre": {k: (c, dict(v)) for k, (c, v) in self.registre.items()}, "services": dict(self.services),
                "applications": dict(self.applications), "plan": self.plan}

    # ---------------------------------------------------------------- lectures
    def lire_valeur(self, ruche: Ruche, cle: str, nom: str) -> Valeur | None:
        trouve = self.registre.get((ruche.value, cle.lower()))
        return trouve[1][nom.lower()][1] if trouve and nom.lower() in trouve[1] else None

    def cles_absentes(self, ruche: Ruche, cle: str) -> list[str]:
        morceaux = cle.split("\\")
        parents = ["\\".join(morceaux[:i + 1]) for i in range(len(morceaux))]
        return [p for p in parents if (ruche.value, p.lower()) not in self.registre]

    def lister_valeurs(self, ruche: Ruche, cle: str) -> list[str]:
        return [nom for nom, _ in self.registre.get((ruche.value, cle.lower()), ("", {}))[1].values()]

    def raccourcis_demarrage(self, ruche: Ruche) -> list[str]:
        return list(self.raccourcis.get(ruche, []))

    def editeur(self, commande: str) -> str:
        return self.editeurs.get(commande, "")

    def lire_service(self, nom: str) -> Service | None:
        return self.services.get(nom.lower())

    def lire_application(self, nom: str) -> Application | None:
        return self.applications.get(nom.lower())

    def lire_alimentation(self) -> str:
        return self.plan

    def alimentation_existe(self, plan: str) -> bool:
        return plan in self.plans

    def constat(self, quoi: Constat) -> bool | None:
        return self.constats[quoi]

    # ---------------------------------------------------------------- écritures
    def _ecrire_valeur(self, ruche: Ruche, cle: str, nom: str, valeur: Valeur) -> None:
        for c in self.cles_absentes(ruche, cle):
            self._etape("creer_cle", ruche, c)
            self.registre[(ruche.value, c.lower())] = (c, {})
        self._etape("ecrire_valeur", ruche, cle, nom)
        valeurs = self.registre[(ruche.value, cle.lower())][1]
        ancien = valeurs.get(nom.lower())
        valeurs[nom.lower()] = (ancien[0] if ancien else nom, valeur)

    def _effacer_valeur(self, ruche: Ruche, cle: str, nom: str) -> None:
        self._etape("effacer_valeur", ruche, cle, nom)
        trouve = self.registre.get((ruche.value, cle.lower()))
        if trouve:
            trouve[1].pop(nom.lower(), None)

    def _effacer_cle_vide(self, ruche: Ruche, cle: str) -> bool:
        trouve = self.registre.get((ruche.value, cle.lower()))
        if trouve is None:
            return True
        if trouve[1] or any(r == ruche.value and c.startswith(cle.lower() + "\\") for r, c in self.registre):
            return False
        self._etape("effacer_cle", ruche, cle)
        del self.registre[(ruche.value, cle.lower())]
        return True

    def _service(self, nom: str) -> Service:
        if nom.lower() not in self.services:
            raise ErreurWindows(f"service absent : {nom}")
        return self.services[nom.lower()]

    def _regler_service(self, nom: str, demarrage: Demarrage, differe: bool) -> None:
        s = self._service(nom)
        self._etape("regler_service", nom)
        self.services[nom.lower()] = Service(int(demarrage), differe, s.en_marche)

    def _arreter_service(self, nom: str) -> None:
        s = self._service(nom)
        self._etape("arreter_service", nom)
        self.services[nom.lower()] = Service(s.demarrage, s.differe, False)

    def _demarrer_service(self, nom: str) -> None:
        s = self._service(nom)
        if s.demarrage == Demarrage.DESACTIVE:
            raise ErreurWindows(f"service désactivé : {nom}")
        self._etape("demarrer_service", nom)
        self.services[nom.lower()] = Service(s.demarrage, s.differe, True)

    def _retirer_application(self, nom: str) -> None:
        self._etape("retirer_application", nom)
        a = self.applications.pop(nom.lower(), None)
        if a is not None:
            self.retirees[nom.lower()] = a

    def _remettre_application(self, nom: str) -> None:
        a = self.retirees.get(nom.lower())
        if a is not None and a.origine:
            self._etape("remettre_application", nom)
            self.applications[nom.lower()] = a

    def rafraichir_souris(self) -> None:
        self.souris_relue += 1

    def _choisir_alimentation(self, plan: str) -> None:
        if plan not in self.plans:
            raise ErreurWindows("mode d'alimentation absent")
        self._etape("choisir_alimentation", plan)
        self.plan = plan
