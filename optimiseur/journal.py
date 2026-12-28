"""L'historique (SPEC.md §6.3) : chaque ligne est sur le disque AVANT le changement qu'elle annonce.

Une ligne = une somme de contrôle et un objet JSON. Une dernière ligne coupée (panne de courant) n'a encore été suivie
d'aucun changement : elle est retirée. Une ligne abîmée au milieu est gardée et signalée (`abime`)."""

from __future__ import annotations

import json
import os
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .actions import Action, de_l_utilisateur, depuis_dict, en_dict
from .etats import Etat

# Types de lignes : « debut » (état d'origine noté, l'écriture va commencer), « fin » (tout a été relu), « annulation »
# (le retour commence), « annule » (retour relu), « garde » (l'utilisateur garde l'état actuel : plus rien à annuler).
DEBUT, FIN, ANNULATION, ANNULE, GARDE = "debut", "fin", "annulation", "annule", "garde"


@dataclass(frozen=True)
class Pas:
    action: Action
    origine: Etat
    voulu: Etat


@dataclass
class Changement:
    """Une option appliquée, et pas encore annulée."""
    numero: int
    option: str
    utilisateur: str
    date: str
    pas: list[Pas]
    termine: bool = False  # faux : le PC s'est arrêté pendant le changement ou pendant son retour

    @property
    def du_pc(self) -> bool:
        return not any(de_l_utilisateur(p.action) for p in self.pas)


@dataclass
class Contenu:
    lignes: list[dict[str, Any]] = field(default_factory=list)
    actifs: dict[int, Changement] = field(default_factory=dict)
    cles: list[tuple[str, str, str]] = field(default_factory=list)  # (utilisateur, ruche, clé) créées par le logiciel
    abime: bool = False
    dernier: int = 0


def _ligne(objet: dict[str, Any]) -> bytes:
    corps = json.dumps(objet, ensure_ascii=False, separators=(",", ":")).encode(errors="surrogatepass")
    return b"%08x " % zlib.crc32(corps) + corps + b"\n"


def _objet(ligne: bytes) -> dict[str, Any] | None:
    somme, _, corps = ligne.partition(b" ")
    try:
        if int(somme, 16) != zlib.crc32(corps):
            return None
        objet = json.loads(corps)
    except (ValueError, RecursionError):
        return None
    return objet if isinstance(objet, dict) else None


class Journal:
    def __init__(self, fichier: Path):
        self.fichier = fichier

    # ---------------------------------------------------------------- disque
    def _octets(self) -> bytes:
        try:
            return self.fichier.read_bytes()
        except FileNotFoundError:
            return b""

    def _ajouter(self, octets: bytes) -> None:
        """Écrit, et attend que ce soit vraiment sur le disque."""
        with self.fichier.open("ab") as f:
            f.write(octets)
            f.flush()
            os.fsync(f.fileno())

    def _couper(self, longueur: int) -> None:
        with self.fichier.open("r+b") as f:
            f.truncate(longueur)
            f.flush()
            os.fsync(f.fileno())

    def noter(self, type_: str, **champs: Any) -> None:
        octets = self._octets()
        if octets and not octets.endswith(b"\n"):  # dernière ligne coupée par une panne
            self._couper(octets.rfind(b"\n") + 1)
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        self._ajouter(_ligne({"type": type_, "date": datetime.now().astimezone().isoformat(timespec="seconds"),
                              **champs}))

    # ---------------------------------------------------------------- lignes du moteur
    def debut(self, numero: int, option: str, utilisateur: str, pas: list[Pas], cles: list[tuple[str, str]]) -> None:
        self.noter(DEBUT, numero=numero, option=option, utilisateur=utilisateur, cles=[list(c) for c in cles],
                   pas=[{"action": en_dict(p.action), "origine": p.origine, "voulu": p.voulu} for p in pas])

    def reparer(self) -> Path:
        """Repart des lignes encore lisibles. L'historique abîmé est gardé à côté, sous le nom rendu."""
        lignes = self.lire().lignes
        n = 1
        while (copie := self.fichier.with_name(f"{self.fichier.stem}-abime-{n}{self.fichier.suffix}")).exists():
            n += 1
        neuf = self.fichier.with_suffix(".tmp")
        for fichier, octets in ((copie, self._octets()), (neuf, b"".join(map(_ligne, lignes)))):
            with fichier.open("wb") as f:
                f.write(octets)
                f.flush()
                os.fsync(f.fileno())
        os.replace(neuf, self.fichier)  # d'un coup : jamais un historique à moitié écrit
        return copie

    # ---------------------------------------------------------------- relecture
    def lire(self) -> Contenu:
        c = Contenu()
        lignes = self._octets().split(b"\n")
        for ligne in lignes[:-1]:  # la dernière est vide, ou coupée
            objet = _objet(ligne)
            try:
                if objet is None:
                    raise ValueError("ligne abîmée")
                self._compter(c, objet)
            except (KeyError, TypeError, ValueError):
                c.abime = True
                continue
            c.lignes.append(objet)
        return c

    @staticmethod
    def _compter(c: Contenu, o: dict[str, Any]) -> None:
        n = int(o["numero"])
        match o["type"]:
            case "debut":
                pas = [Pas(depuis_dict(p["action"]), dict(p["origine"]), dict(p["voulu"])) for p in o["pas"]]
                nouveau = Changement(n, str(o["option"]), str(o["utilisateur"]), str(o["date"]), pas)
                for ancien in [a for a in c.actifs.values()
                               if a.option == nouveau.option and (a.du_pc or a.utilisateur == nouveau.utilisateur)]:
                    del c.actifs[ancien.numero]  # réappliquée : la nouvelle ligne reprend la première origine
                c.actifs[n] = nouveau
                for ruche, cle in o["cles"]:
                    entree = (nouveau.utilisateur if ruche == "HKCU" else "", str(ruche), str(cle))
                    if entree not in c.cles:
                        c.cles.append(entree)
            case "fin":
                if n in c.actifs:
                    c.actifs[n].termine = True
            case "annulation":
                if n in c.actifs:
                    c.actifs[n].termine = False
            case "annule" | "garde":
                c.actifs.pop(n, None)
                effacees = {(u, r, k) for u, r, k in o.get("cles", [])}
                c.cles = [k for k in c.cles if k not in effacees]
            case _:
                raise ValueError(o["type"])
        c.dernier = max(c.dernier, n)
