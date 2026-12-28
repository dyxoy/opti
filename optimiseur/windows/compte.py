"""PC où le nettoyage reste en lecture seule (SPEC.md §2.2). Lecture seulement."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes as t

from ..actions import Ruche, lire_texte
from . import registre
from .base import ErreurWindows
from .machines import est_virtuel
from .reel import sid

GERE, AUTRE_COMPTE, SANS_DROITS = "gere", "autre_compte", "sans_droits"
DOMAINE = 3  # NetSetupDomainName
INSCRIPTIONS = r"SOFTWARE\Microsoft\Enrollments"


def raison_lecture_seule() -> str | None:
    """None : le logiciel peut modifier ce PC."""
    if not ctypes.WinDLL("shell32").IsUserAnAdmin():  # type: ignore[attr-defined]
        return SANS_DROITS
    if _domaine() or _entra() or _gestion_a_distance():
        return GERE
    bureau = _sid_du_bureau()
    return AUTRE_COMPTE if bureau is not None and bureau != sid() else None


def _domaine() -> bool:
    n = ctypes.WinDLL("netapi32")  # type: ignore[attr-defined]
    nom, etat = ctypes.c_wchar_p(), ctypes.c_int(0)
    if n.NetGetJoinInformation(None, ctypes.byref(nom), ctypes.byref(etat)):
        raise ErreurWindows("domaine illisible")
    n.NetApiBufferFree(nom)
    return etat.value == DOMAINE


def _entra() -> bool:
    return bool(registre.sous_cles(Ruche.PC, r"SYSTEM\CurrentControlSet\Control\CloudDomainJoin\JoinInfo"))


def _gestion_a_distance() -> bool:
    """Une inscription avec un fournisseur : le PC reçoit ses réglages d'une entreprise ou d'une école."""
    return any(registre.lire(Ruche.PC, f"{INSCRIPTIONS}\\{c}", "ProviderID") is not None
               and registre.lire(Ruche.PC, f"{INSCRIPTIONS}\\{c}", "UPN") is not None
               for c in registre.sous_cles(Ruche.PC, INSCRIPTIONS))


def _sid_du_bureau() -> str | None:
    """Le compte de la session ouverte ; None si aucun bureau n'est affiché."""
    u, k, a = (ctypes.WinDLL(x) for x in ("user32", "kernel32", "advapi32"))  # type: ignore[attr-defined]
    u.GetShellWindow.restype = t.HWND
    fenetre = u.GetShellWindow()
    if not fenetre:
        return None
    pid = t.DWORD(0)
    u.GetWindowThreadProcessId(t.HWND(fenetre), ctypes.byref(pid))
    k.OpenProcess.restype, k.CloseHandle.argtypes = t.HANDLE, (t.HANDLE,)
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        raise ErreurWindows("compte de la session illisible")
    try:
        a.OpenProcessToken.argtypes = (t.HANDLE, t.DWORD, ctypes.POINTER(t.HANDLE))
        return sid(h)
    finally:
        k.CloseHandle(h)


BIOS = r"HARDWARE\DESCRIPTION\System\BIOS"


def faux_pc() -> bool:
    """Ce Windows tourne dans une machine virtuelle connue. Au moindre doute : non."""
    lus = [registre.lire(Ruche.PC, BIOS, n) for n in ("SystemManufacturer", "SystemProductName")]
    return None not in lus and est_virtuel(*(lire_texte(v) for v in lus if v is not None))


def demarre_le() -> float:
    """L'heure du dernier démarrage de Windows, en secondes."""
    k = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    k.GetTickCount64.restype = ctypes.c_ulonglong
    return time.time() - k.GetTickCount64() / 1000
