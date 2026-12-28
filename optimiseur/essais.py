"""Les essais du faux PC (SPEC.md §11, étapes 9 et 10), dans la version d'essai seulement.

1. chaque réglage, un par un : appliqué, relu, annulé, retour exact ;
2. tous à la fois, puis redémarrage : toujours là ? visibles à l'écran ?
3. tout annuler, puis redémarrage : le PC est-il exactement comme au départ ?

La progression est enregistrée après chaque partie : le PC redémarre entre elles."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from . import etats
from .actions import EcrirePartie, EcrireValeur, RetirerApplication
from .catalogue.fiche import Option
from .moteur import Issue, Moteur, Statut
from .windows.base import Windows

NOM = "essais.json"
# Réglages dont l'effet se voit à l'écran sans outil. Pour les autres, seule la lecture du réglage est possible.
VISIBLES = ("P01", "P02", "P06", "P12", "A07", "S01", "S02", "S03", "S05", "I02", "I03", "I04", "O02", "E03", "E05", "J01",
            "J02", "J03", "J04", "J06")


class Phase(StrEnum):
    DEPART = "depart"
    EN_COURS = "en_cours"  # arrêté au milieu : à recommencer
    APPLIQUES = "appliques"  # redémarrer, puis regarder
    ANNULES = "annules"  # redémarrer, puis comparer
    FINI = "fini"


class Avis(StrEnum):
    VU = "vu"
    PAS_VU = "pas_vu"


@dataclass
class Suivi:
    phase: Phase = Phase.DEPART
    quand: float = 0.0  # fin de la dernière partie
    photo: dict[str, Any] = field(default_factory=dict)
    un_par_un: dict[str, str] = field(default_factory=dict)  # option → « ok », « absent », ou le problème
    appliques: list[str] = field(default_factory=list)
    refuses: dict[str, str] = field(default_factory=dict)  # réussis seuls, ratés tous ensemble
    apres_redemarrage: dict[str, str] = field(default_factory=dict)  # seulement les problèmes
    avis: dict[str, str] = field(default_factory=dict)
    retour: dict[str, str] = field(default_factory=dict)  # seulement les différences


def photo(w: Windows, options: tuple[Option, ...]) -> dict[str, Any]:
    """Tout ce que ces options peuvent toucher, clés comprises."""
    lus: dict[str, Any] = {}
    for o in options:
        for i, a in enumerate(o.actions):
            e = etats.lire(w, a)
            e.pop("en_marche", None)  # Windows lance et arrête ses services lui-même
            if isinstance(a, RetirerApplication):
                e = {"present": e["present"]}
            cles = w.cles_absentes(a.ruche, a.cle) if isinstance(a, EcrireValeur | EcrirePartie) else []
            lus[f"{o.id}:{i}"] = [e, cles]
    return json.loads(json.dumps(lus))  # comparable à une photo relue du disque


def differences(avant: dict[str, Any], apres: dict[str, Any]) -> dict[str, str]:
    return {k: f"avant {avant.get(k)}, maintenant {apres.get(k)}" for k in sorted({*avant, *apres})
            if avant.get(k) != apres.get(k)}


class Essais:
    def __init__(self, moteur: Moteur, options: tuple[Option, ...], dossier: Path, demarre_le: Callable[[], float],
                 maintenant: Callable[[], float]):
        self.moteur, self.options, self.fichier = moteur, options, dossier / NOM
        self.reversibles = tuple(o for o in options if o.reversible)
        self.demarre_le, self.maintenant = demarre_le, maintenant
        self.suivi = self._lire()

    # ---------------------------------------------------------------- progression
    def _lire(self) -> Suivi:
        try:
            lu = json.loads(self.fichier.read_text(encoding="utf-8"))
            return Suivi(**{**lu, "phase": Phase(lu["phase"])})
        except FileNotFoundError:
            return Suivi()
        except (OSError, ValueError, TypeError, KeyError):
            return Suivi(phase=Phase.EN_COURS)

    def _noter(self, phase: Phase) -> None:
        self.suivi.phase, self.suivi.quand = phase, self.maintenant()
        temporaire = self.fichier.with_suffix(".tmp")
        with open(temporaire, "w", encoding="utf-8") as f:
            f.write(json.dumps(asdict(self.suivi), ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporaire, self.fichier)

    def redemarre(self) -> bool:
        """Le PC a redémarré depuis la dernière partie."""
        return self.demarre_le() > self.suivi.quand - 5

    # ---------------------------------------------------------------- les trois parties
    def commencer(self) -> None:
        """Partie 1, puis tout appliquer. Un essai précédent coupé est d'abord annulé."""
        self.moteur.tout_annuler(forcer=True)
        if self.moteur.actifs():
            raise RuntimeError("des changements précédents ne s'annulent pas : remettez l'instantané du faux PC")
        self.suivi = Suivi(photo=photo(self.moteur.windows, self.options))
        self._noter(Phase.EN_COURS)
        for o in self.options:
            self.suivi.un_par_un[o.id] = self._un(o)
        for o in self.reversibles:
            r = self.moteur.appliquer(o)
            if r.issue is Issue.FAIT:
                self.suivi.appliques.append(o.id)
            elif not r.ok and self.suivi.un_par_un[o.id] == "ok":
                self.suivi.refuses[o.id] = f"{r.issue.value}, {r.raison}"
        self._noter(Phase.APPLIQUES)

    def _un(self, o: Option) -> str:
        statut = self.moteur.statut(o)
        if statut in (Statut.SANS_OBJET, Statut.CONDITION, Statut.ILLISIBLE):
            return {Statut.SANS_OBJET: "absent", Statut.CONDITION: "condition"}.get(statut, "état illisible")
        if statut is Statut.APPLIQUEE:
            return "déjà fait"
        try:
            avant = photo(self.moteur.windows, (o,))
            r = self.moteur.appliquer(o)
            if not r.ok:
                return f"appliquer : {r.issue.value}, {r.raison}"
            applique = self.moteur.statut(o) is Statut.APPLIQUEE
            r = self.moteur.annuler(o.id)
            if not r.ok:
                return f"annuler : {r.issue.value}, {r.raison}"
            ecarts = differences(avant, photo(self.moteur.windows, (o,)))
        except Exception as e:  # noqa: BLE001 - noté dans le rapport, les autres réglages sont essayés quand même
            return f"erreur : {e}"
        return ("n'a pas pris" if not applique else "retour différent : " + " ; ".join(ecarts.values()) if ecarts else "ok")

    def verifier_apres_redemarrage(self) -> None:
        for o in self.reversibles:
            if o.id in self.suivi.appliques and (s := self.moteur.statut(o)) is not Statut.APPLIQUEE:
                self.suivi.apres_redemarrage[o.id] = f"remis par Windows ({s.value})"

    def donner_avis(self, option: str, avis: Avis | None) -> None:
        self.suivi.avis.pop(option, None)
        if avis is not None:
            self.suivi.avis[option] = avis.value
        self._noter_sans_date()

    def _noter_sans_date(self) -> None:
        quand = self.suivi.quand
        maintenant, self.maintenant = self.maintenant, lambda: quand
        try:
            self._noter(self.suivi.phase)
        finally:
            self.maintenant = maintenant

    def tout_annuler(self) -> None:
        self.verifier_apres_redemarrage()
        for r in self.moteur.tout_annuler(forcer=True):
            if not r.ok:
                self.suivi.retour[r.option] = f"annuler : {r.issue.value}, {r.raison}"
        self._noter(Phase.ANNULES)

    def comparer(self) -> None:
        self.suivi.retour |= differences(self.suivi.photo, photo(self.moteur.windows, self.options))
        self._noter(Phase.FINI)

    # ---------------------------------------------------------------- rapport
    def rapport(self, entete: str) -> str:
        """À copier dans la conversation. Ni nom de compte, ni nom de PC."""
        s = self.suivi
        bons = [k for k, v in s.un_par_un.items() if v == "ok"]
        autres = {k: v for k, v in s.un_par_un.items() if v != "ok"}

        def liste(d: dict[str, str]) -> list[str]:
            return [f"  {k} : {v}" for k, v in d.items()] or ["  rien"]

        return "\n".join([
            entete, f"Partie : {s.phase.value}", f"Un par un, réussis ({len(bons)}) : {' '.join(bons)}",
            f"Un par un, les autres ({len(autres)}) :", *liste(autres),
            f"Tous à la fois : {len(s.appliques)} appliqués. Ratés alors qu'ils marchaient seuls :", *liste(s.refuses),
            "Remis par Windows après le redémarrage :",
            *liste(s.apres_redemarrage),
            "Vus à l'écran : " + (" ".join(k for k, v in s.avis.items() if v == Avis.VU) or "aucun"),
            "Pas vus : " + (" ".join(k for k, v in s.avis.items() if v == Avis.PAS_VU) or "aucun"),
            "Différences avec le départ, après annulation" + (" et redémarrage :" if s.phase is Phase.FINI
                                                              else " (pas encore comparé) :"), *liste(s.retour)])
