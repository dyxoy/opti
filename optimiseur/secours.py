"""Le fichier de secours (SPEC.md §7.2, règle 5) : un `.reg` d'annulation, utilisable sans le logiciel et en mode sans
échec. Il couvre le registre et le démarrage des services ; les applications se reprennent dans le Store."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from .actions import REG_DWORD, REG_SZ, EcrirePartie, EcrireValeur, ReglerService, Valeur, lire_texte
from .journal import Contenu

RUCHES = {"HKCU": "HKEY_CURRENT_USER", "HKLM": "HKEY_LOCAL_MACHINE"}


def _protege(t: str) -> str:
    return t.replace("\\", "\\\\").replace('"', '\\"')


def _donnee(type_: int, donnees: bytes) -> str:
    if type_ == REG_DWORD and len(donnees) == 4:
        return f"dword:{int.from_bytes(donnees, 'little'):08x}"
    if type_ == REG_SZ and donnees.endswith(b"\0\0") and len(donnees) % 2 == 0:
        t = lire_texte(Valeur(type_, donnees))
        if t.encode("utf-16-le", "surrogatepass") + b"\0\0" == donnees and t.isprintable():
            return f'"{_protege(t)}"'
    return f"hex({type_:x}):" + ",".join(f"{o:02x}" for o in donnees)


def texte_reg(contenu: Contenu, utilisateur: str) -> str:
    """Les lignes, du changement le plus récent au plus ancien."""
    lignes = ["Windows Registry Editor Version 5.00", ""]
    for c in sorted(contenu.actifs.values(), key=lambda x: -x.numero):
        if not c.du_pc and c.utilisateur != utilisateur:
            continue
        corps: list[str] = []
        for p in reversed(c.pas):
            a, o = p.action, p.origine
            if isinstance(a, EcrireValeur | EcrirePartie):
                valeur = _donnee(o["type"], bytes.fromhex(o["donnees"])) if o["present"] else "-"
                corps += [f"[{RUCHES[a.ruche.value]}\\{a.cle}]", f'"{_protege(a.nom)}"={valeur}', ""]
            elif isinstance(a, ReglerService) and o["present"]:
                corps += [f"[HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\{a.nom}]",
                          f'"Start"=dword:{o["demarrage"]:08x}',
                          '"DelayedAutostart"=' + ("dword:00000001" if o["differe"] else "-"), ""]
        if corps:
            lignes += [f"; {c.option}", *corps]
    return "\r\n".join(lignes) + "\r\n"


def tenir_a_jour(fichier: Path, utilisateur: str) -> Callable[[Contenu], None]:
    """À donner à `Moteur(apres=…)`. Remplacé d'un coup : jamais un fichier à moitié écrit."""
    def ecrire(contenu: Contenu) -> None:
        provisoire = fichier.with_suffix(".tmp")
        try:
            fichier.parent.mkdir(parents=True, exist_ok=True)
            with provisoire.open("wb") as f:
                f.write(b"\xff\xfe" + texte_reg(contenu, utilisateur).encode("utf-16-le", "surrogatepass"))
                f.flush()
                os.fsync(f.fileno())
            provisoire.replace(fichier)
        except OSError:  # disque plein : l'historique, lui, est écrit ; le secours sera refait au prochain changement
            return
    return ecrire
