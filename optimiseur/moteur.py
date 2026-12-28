"""Appliquer une option et revenir en arrière : capturer → noter → écrire → relire → noter (SPEC.md §2 et §7)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from . import etats, interdits
from .actions import Action, EcrirePartie, EcrireValeur, RetirerApplication, Ruche
from .catalogue.fiche import Option
from .journal import ANNULATION, ANNULE, FIN, GARDE, Changement, Contenu, Journal, Pas
from .windows.base import Windows


class Statut(StrEnum):
    """Où en est l'option sur ce PC, d'après une vraie lecture."""
    APPLIQUEE = "appliquee"
    PAS_APPLIQUEE = "pas_appliquee"
    EN_PARTIE = "en_partie"
    SANS_OBJET = "sans_objet"  # le service ou l'application n'existe pas ici
    CONDITION = "condition"  # par exemple : une imprimante est installée
    ILLISIBLE = "illisible"


class Issue(StrEnum):
    FAIT = "fait"
    DEJA = "deja"  # l'état voulu était déjà là : rien d'écrit, rien à annuler
    REFUSE = "refuse"  # rien n'a été modifié
    ECHEC = "echec"  # une écriture n'a pas pris : tout a été remis
    A_VERIFIER = "a_verifier"  # tout n'a pas pu être remis ; reste dans l'historique
    CHANGE = "change"  # modifié depuis par Windows ou par l'utilisateur : on demande avant d'écraser
    STORE = "store"  # Windows n'a plus l'application : seule la personne peut la reprendre dans le Store


@dataclass
class Resultat:
    option: str
    issue: Issue
    raison: str = ""
    cibles: list[Action] = field(default_factory=list)  # celles qui posent problème

    @property
    def ok(self) -> bool:
        return self.issue in (Issue.FAIT, Issue.DEJA)


class Moteur:
    def __init__(self, windows: Windows, journal: Journal, apres: Callable[[Contenu], object] | None = None):
        self.windows, self.journal = windows, journal
        self.apres = apres  # appelé après chaque ligne importante (fichier de secours, `secours.py`)

    # ---------------------------------------------------------------- lire
    def historique(self) -> Contenu:
        return self.journal.lire()

    def actifs(self, contenu: Contenu | None = None) -> list[Changement]:
        """Ce qui peut être annulé depuis ce compte Windows, du plus ancien au plus récent."""
        c = contenu or self.journal.lire()
        return [x for x in sorted(c.actifs.values(), key=lambda x: x.numero)
                if x.du_pc or x.utilisateur == self.windows.utilisateur]

    def en_suspens(self) -> list[Changement]:
        """Commencés et jamais terminés : le PC s'est arrêté au milieu."""
        return [x for x in self.actifs() if not x.termine]

    def statut(self, option: Option) -> Statut:
        try:
            if any(self.windows.constat(c) is not True for c in option.conditions):
                return Statut.CONDITION
            lus = [(a, etats.lire(self.windows, a)) for a in option.actions]
            if not any(etats.existe(self.windows, a, e) for a, e in lus):
                # Retirée ou désactivée par nous : « absente » est alors l'état voulu.
                return Statut.APPLIQUEE if self._actif(option.id) else Statut.SANS_OBJET
            faits = [etats.pareil(a, e, etats.voulu(a, e)) for a, e in lus if etats.existe(self.windows, a, e)]
        except Exception:  # noqa: BLE001 - une lecture ratée grise l'option, elle ne ferme pas le logiciel
            return Statut.ILLISIBLE
        return Statut.APPLIQUEE if all(faits) else Statut.EN_PARTIE if any(faits) else Statut.PAS_APPLIQUEE

    def _actif(self, option: str) -> Changement | None:
        return next((x for x in reversed(self.actifs()) if x.option == option), None)

    # ---------------------------------------------------------------- appliquer
    def appliquer(self, option: Option) -> Resultat:
        for a in option.actions:
            motif = interdits.raison(a)
            if motif is not None:
                return Resultat(option.id, Issue.REFUSE, motif, [a])
        contenu = self.journal.lire()
        if contenu.abime:
            return Resultat(option.id, Issue.REFUSE, "historique abîmé")
        try:
            if any(self.windows.constat(c) is not True for c in option.conditions):
                return Resultat(option.id, Issue.REFUSE, "condition non remplie")
            lus = [(a, etats.lire(self.windows, a)) for a in option.actions]
            lus = [(a, e) for a, e in lus if etats.existe(self.windows, a, e)]
            cles = self._cles_a_creer([a for a, _ in lus])
        except Exception as e:  # noqa: BLE001 - sans l'état d'origine, pas de retour possible : on ne touche à rien
            return Resultat(option.id, Issue.REFUSE, f"état actuel illisible : {e}")
        if not lus:
            return Resultat(option.id, Issue.REFUSE, "sans objet sur ce PC")

        ancien = next((x for x in reversed(self.actifs(contenu)) if x.option == option.id), None)
        if all(etats.pareil(a, e, etats.voulu(a, e)) for a, e in lus) and (ancien is None or ancien.termine):
            return Resultat(option.id, Issue.DEJA)
        # Première capture gardée : réappliquer n'écrase jamais l'état d'origine.
        origines = {p.action: p.origine for p in ancien.pas} if ancien is not None else {}
        pas = [Pas(a, origines.pop(a, e), etats.voulu(a, e)) for a, e in lus]
        if ancien is not None:  # une action retirée de la fiche depuis : son retour reste possible
            pas += [p for p in ancien.pas if p.action in origines]
        numero = contenu.dernier + 1
        try:
            self.journal.debut(numero, option.id, self.windows.utilisateur, pas, cles)
        except OSError as e:  # disque plein : rien n'est noté, donc rien n'est écrit
            return Resultat(option.id, Issue.REFUSE, f"historique non enregistré : {e}")
        self._prevenir()  # le fichier de secours connaît l'état d'origine avant la première écriture

        rates: list[Action] = []
        raison = ""
        for p in pas[:len(lus)]:
            try:
                etats.ecrire(self.windows, p.action, p.voulu)
                bon = etats.pareil(p.action, etats.lire(self.windows, p.action), p.voulu)
            except Exception as e:  # noqa: BLE001 - une écriture refusée : tout est remis, plus bas
                bon, raison = False, str(e)
            if not bon:
                rates.append(p.action)
                break
        if rates:
            retour = self._remettre(Changement(numero, option.id, self.windows.utilisateur, "", pas))
            self._rafraichir(option.actions)
            return Resultat(option.id, Issue.ECHEC if retour.ok else Issue.A_VERIFIER, raison or "Windows a gardé "
                            "l'ancienne valeur", rates + [c for c in retour.cibles if c not in rates])
        self._rafraichir(option.actions)
        return self._noter(option.id, FIN, numero)

    def _cles_a_creer(self, actions: list[Action]) -> list[tuple[str, str]]:
        cles: list[tuple[str, str]] = []
        for a in actions:
            if isinstance(a, EcrireValeur | EcrirePartie):
                cles += [(a.ruche.value, c) for c in self.windows.cles_absentes(a.ruche, a.cle)
                         if (a.ruche.value, c) not in cles]
        return cles

    # ---------------------------------------------------------------- revenir
    def annuler(self, option: str, forcer: bool = False) -> Resultat:
        """Retour à l'état capturé avant la première application. ``forcer`` : même si la valeur a changé depuis."""
        actif = self._actif(option)
        if actif is None:
            return Resultat(option, Issue.REFUSE, "rien à annuler")
        try:
            changees = [] if forcer else [p.action for p in actif.pas if self._changee(p)]
            store = [p.action for p in actif.pas if self._seulement_au_store(p)]
        except Exception as e:  # noqa: BLE001
            return Resultat(option, Issue.REFUSE, f"état actuel illisible : {e}")
        if changees:
            return Resultat(option, Issue.CHANGE, "modifié depuis", changees)
        if store:  # rien n'est commencé : l'option reste dans l'historique jusqu'à ce que l'application soit reprise
            return Resultat(option, Issue.STORE, "à reprendre dans le Store", store)
        try:
            self.journal.noter(ANNULATION, numero=actif.numero)
        except OSError as e:
            return Resultat(option, Issue.REFUSE, f"historique non enregistré : {e}")
        resultat = self._remettre(actif)
        self._rafraichir(tuple(p.action for p in actif.pas))
        return resultat

    def _changee(self, p: Pas) -> bool:
        courant = etats.lire(self.windows, p.action)
        return not etats.pareil(p.action, courant, p.voulu) and not etats.pareil(p.action, courant, p.origine)

    def _seulement_au_store(self, p: Pas) -> bool:
        return (isinstance(p.action, RetirerApplication) and p.origine["present"] and not p.origine["origine"]
                and not etats.lire(self.windows, p.action)["present"])

    def tout_annuler(self, forcer: bool = False) -> list[Resultat]:
        """Du plus récent au plus ancien. Un échec n'arrête pas la suite."""
        return [self.annuler(x.option, forcer) for x in reversed(self.actifs())]

    def garder(self, option: str) -> Resultat:
        """L'utilisateur garde l'état actuel : l'option quitte l'historique, sans rien écrire dans Windows."""
        actif = self._actif(option)
        if actif is None:
            return Resultat(option, Issue.REFUSE, "rien à garder")
        return self._noter(option, GARDE, actif.numero)

    def _remettre(self, c: Changement) -> Resultat:
        rates: list[Action] = []
        raison = ""
        for p in reversed(c.pas):
            try:
                courant = etats.lire(self.windows, p.action)
                if courant != p.origine:
                    etats.remettre(self.windows, p.action, p.origine, courant)
                if not etats.pareil(p.action, etats.lire(self.windows, p.action), p.origine):
                    rates.append(p.action)
            except Exception as e:  # noqa: BLE001 - la suite est remise quand même
                rates.append(p.action)
                raison = str(e)
        if rates:
            self._prevenir()
            return Resultat(c.option, Issue.A_VERIFIER, raison or "Windows a gardé la valeur", rates)
        return self._noter(c.option, ANNULE, c.numero, self._effacer_cles_vides())

    def _effacer_cles_vides(self) -> list[tuple[str, str, str]]:
        """Les clés créées par le logiciel et redevenues vides, des plus profondes aux plus hautes."""
        effacees = []
        for u, ruche, cle in sorted(self.journal.lire().cles, key=lambda k: -k[2].count("\\")):
            if u not in ("", self.windows.utilisateur):
                continue
            try:
                if self.windows.effacer_cle_vide(Ruche(ruche), cle):
                    effacees.append((u, ruche, cle))
            except Exception:  # noqa: BLE001 - une clé vide de trop est sans effet
                continue
        return effacees

    # ---------------------------------------------------------------- petites choses
    def _noter(self, option: str, type_: str, numero: int, cles: list[tuple[str, str, str]] | None = None) -> Resultat:
        """Dernière ligne d'un changement. Disque plein : Windows est dans le bon état, l'historique le dira « à
        vérifier »."""
        try:
            self.journal.noter(type_, numero=numero, **({"cles": [list(k) for k in cles]} if cles else {}))
        except OSError as e:
            return Resultat(option, Issue.A_VERIFIER, f"historique non enregistré : {e}")
        self._prevenir()
        return Resultat(option, Issue.FAIT)

    def _prevenir(self) -> None:
        if self.apres is not None:
            self.apres(self.journal.lire())

    def _rafraichir(self, actions: tuple[Action, ...]) -> None:
        if any(isinstance(a, EcrireValeur) and a.cle.lower() == r"control panel\mouse" for a in actions):
            try:
                self.windows.rafraichir_souris()
            except Exception:  # noqa: BLE001 - le réglage est écrit : il prendra à la prochaine session
                return
