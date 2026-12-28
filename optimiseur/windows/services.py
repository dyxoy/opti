"""Services de Windows, par ses fonctions (gestionnaire de services), pas par le registre : l'effet est immédiat."""

from __future__ import annotations

import ctypes
import time
from collections.abc import Iterator
from contextlib import contextmanager
from ctypes import wintypes as t
from typing import Any

from .base import ErreurWindows, Service

CONNECTER, LIRE, MODIFIER, LANCER, ARRETER = 0x1, 0x1 | 0x4, 0x2, 0x10, 0x20
ABSENT, DEJA_LANCE, PAS_LANCE = 1060, 1056, 1062
NE_PAS_CHANGER = 0xFFFFFFFF
DEMARRAGE_DIFFERE = 3
ARRET, EN_MARCHE = 1, 4
ATTENTE_S = 20.0


class _Config(ctypes.Structure):
    _fields_ = [("type", t.DWORD), ("demarrage", t.DWORD), ("erreur", t.DWORD), ("chemin", t.LPWSTR),
                ("groupe", t.LPWSTR), ("etiquette", t.DWORD), ("dependances", t.LPWSTR), ("compte", t.LPWSTR),
                ("affiche", t.LPWSTR)]


class _Etat(ctypes.Structure):
    _fields_ = [(n, t.DWORD) for n in ("type", "etat", "acceptes", "code", "code_propre", "point", "attente")]


def _fonctions() -> Any:
    a = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
    for nom, retour, arguments in (
            ("OpenSCManagerW", t.HANDLE, (t.LPCWSTR, t.LPCWSTR, t.DWORD)),
            ("OpenServiceW", t.HANDLE, (t.HANDLE, t.LPCWSTR, t.DWORD)),
            ("CloseServiceHandle", t.BOOL, (t.HANDLE,)),
            ("QueryServiceConfigW", t.BOOL, (t.HANDLE, t.LPVOID, t.DWORD, t.LPDWORD)),
            ("QueryServiceConfig2W", t.BOOL, (t.HANDLE, t.DWORD, t.LPVOID, t.DWORD, t.LPDWORD)),
            ("QueryServiceStatus", t.BOOL, (t.HANDLE, t.LPVOID)),
            ("ChangeServiceConfigW", t.BOOL, (t.HANDLE, t.DWORD, t.DWORD, t.DWORD, t.LPCWSTR, t.LPCWSTR, t.LPDWORD,
                                              t.LPCWSTR, t.LPCWSTR, t.LPCWSTR, t.LPCWSTR)),
            ("ChangeServiceConfig2W", t.BOOL, (t.HANDLE, t.DWORD, t.LPVOID)),
            ("ControlService", t.BOOL, (t.HANDLE, t.DWORD, t.LPVOID)),
            ("StartServiceW", t.BOOL, (t.HANDLE, t.DWORD, t.LPVOID))):
        f = getattr(a, nom)
        f.restype, f.argtypes = retour, arguments
    return a


def _erreur(quoi: str) -> ErreurWindows:
    code = ctypes.get_last_error()  # type: ignore[attr-defined]
    return ErreurWindows(f"{quoi} : {ctypes.FormatError(code).strip()} ({code})")  # type: ignore[attr-defined]


@contextmanager
def _ouvrir(nom: str, droits: int) -> Iterator[tuple[Any, Any]]:
    """(fonctions, service) ; service None s'il n'existe pas."""
    a = _fonctions()
    gestionnaire = a.OpenSCManagerW(None, None, CONNECTER)
    if not gestionnaire:
        raise _erreur("services")
    try:
        s = a.OpenServiceW(gestionnaire, nom, droits)
        if not s and ctypes.get_last_error() != ABSENT:  # type: ignore[attr-defined]
            raise _erreur(nom)
        try:
            yield a, s
        finally:
            if s:
                a.CloseServiceHandle(s)
    finally:
        a.CloseServiceHandle(gestionnaire)


def _etat(a: Any, s: Any) -> int:
    e = _Etat()
    if not a.QueryServiceStatus(s, ctypes.byref(e)):
        raise _erreur("état du service")
    return e.etat


def _differe(a: Any, s: Any) -> bool:
    differe, besoin = t.BOOL(0), t.DWORD(0)
    if not a.QueryServiceConfig2W(s, DEMARRAGE_DIFFERE, ctypes.byref(differe), ctypes.sizeof(differe),
                                  ctypes.byref(besoin)):
        raise _erreur("démarrage du service")
    return bool(differe.value)


def lire(nom: str) -> Service | None:
    with _ouvrir(nom, LIRE) as (a, s):
        if not s:
            return None
        besoin = t.DWORD(0)
        a.QueryServiceConfigW(s, None, 0, ctypes.byref(besoin))
        tampon = ctypes.create_string_buffer(max(besoin.value, ctypes.sizeof(_Config)))
        if not a.QueryServiceConfigW(s, tampon, len(tampon), ctypes.byref(besoin)):
            raise _erreur(nom)
        demarrage = ctypes.cast(tampon, ctypes.POINTER(_Config)).contents.demarrage
        # « Différé » ne veut rien dire pour un service manuel ou désactivé, même si Windows garde la case.
        return Service(demarrage, demarrage == 2 and _differe(a, s), _etat(a, s) != ARRET)


def regler(nom: str, demarrage: int, differe: bool) -> None:
    with _ouvrir(nom, LIRE | MODIFIER) as (a, s):
        if not s:
            raise ErreurWindows(f"service absent : {nom}")
        if not a.ChangeServiceConfigW(s, NE_PAS_CHANGER, demarrage, NE_PAS_CHANGER, None, None, None, None, None, None,
                                      None):
            raise _erreur(nom)
        if demarrage == 2 and _differe(a, s) != differe:
            valeur = t.BOOL(differe)
            if not a.ChangeServiceConfig2W(s, DEMARRAGE_DIFFERE, ctypes.byref(valeur)):
                raise _erreur(nom)


def _attendre(a: Any, s: Any, voulu: int, nom: str) -> None:
    fin = time.monotonic() + ATTENTE_S
    while _etat(a, s) != voulu:
        if time.monotonic() > fin:
            raise ErreurWindows(f"{nom} : le service ne répond pas")
        time.sleep(0.2)


def arreter(nom: str) -> None:
    with _ouvrir(nom, LIRE | ARRETER) as (a, s):
        if not s:
            raise ErreurWindows(f"service absent : {nom}")
        if not a.ControlService(s, 1, ctypes.byref(_Etat())):
            if ctypes.get_last_error() == PAS_LANCE:  # type: ignore[attr-defined]
                return
            raise _erreur(nom)
        _attendre(a, s, ARRET, nom)


def demarrer(nom: str) -> None:
    with _ouvrir(nom, LIRE | LANCER) as (a, s):
        if not s:
            raise ErreurWindows(f"service absent : {nom}")
        if not a.StartServiceW(s, 0, None):
            if ctypes.get_last_error() == DEJA_LANCE:  # type: ignore[attr-defined]
                return
            raise _erreur(nom)
        _attendre(a, s, EN_MARCHE, nom)
