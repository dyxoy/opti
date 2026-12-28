"""Le registre de Windows, octet par octet : une valeur relue puis remise est exactement la même."""

from __future__ import annotations

import ctypes
from ctypes import wintypes as t
from typing import Any

from ..actions import Ruche, Valeur
from .base import ErreurWindows

INTROUVABLE, PLUS_DE_PLACE, PLUS_RIEN = 2, 234, 259
VUE_64 = 0x100  # KEY_WOW64_64KEY : jamais la copie pour les anciens programmes 32 bits
LIRE, ECRIRE = 0x20019 | VUE_64, 0x20006 | VUE_64
RACINES = {Ruche.UTILISATEUR: 0x80000001, Ruche.PC: 0x80000002}


def _fonctions() -> Any:
    a = ctypes.WinDLL("advapi32")  # type: ignore[attr-defined]
    for nom, arguments in (
            ("RegOpenKeyExW", (t.HKEY, t.LPCWSTR, t.DWORD, t.DWORD, ctypes.POINTER(t.HKEY))),
            ("RegCreateKeyExW", (t.HKEY, t.LPCWSTR, t.DWORD, t.LPWSTR, t.DWORD, t.DWORD, t.LPVOID,
                                 ctypes.POINTER(t.HKEY), t.LPDWORD)),
            ("RegQueryValueExW", (t.HKEY, t.LPCWSTR, t.LPDWORD, t.LPDWORD, t.LPVOID, t.LPDWORD)),
            ("RegSetValueExW", (t.HKEY, t.LPCWSTR, t.DWORD, t.DWORD, t.LPCVOID, t.DWORD)),
            ("RegDeleteValueW", (t.HKEY, t.LPCWSTR)),
            ("RegDeleteKeyExW", (t.HKEY, t.LPCWSTR, t.DWORD, t.DWORD)),
            ("RegQueryInfoKeyW", (t.HKEY, t.LPWSTR, t.LPDWORD, t.LPDWORD, t.LPDWORD, t.LPDWORD, t.LPDWORD, t.LPDWORD,
                                  t.LPDWORD, t.LPDWORD, t.LPDWORD, t.LPVOID)),
            ("RegEnumKeyExW", (t.HKEY, t.DWORD, t.LPWSTR, t.LPDWORD, t.LPDWORD, t.LPWSTR, t.LPDWORD, t.LPVOID)),
            ("RegEnumValueW", (t.HKEY, t.DWORD, t.LPWSTR, t.LPDWORD, t.LPDWORD, t.LPDWORD, t.LPVOID, t.LPDWORD)),
            ("RegCloseKey", (t.HKEY,))):
        f = getattr(a, nom)
        f.restype, f.argtypes = ctypes.c_long, arguments
    return a


def _exiger(code: int, quoi: str) -> None:
    if code:
        raise ErreurWindows(f"{quoi} : {ctypes.FormatError(code).strip()} ({code})")  # type: ignore[attr-defined]


class _Cle:
    """Une clé ouverte ; ``None`` à l'entrée si elle n'existe pas."""
    def __init__(self, ruche: Ruche, cle: str, droits: int):
        self.a, self.ruche, self.cle, self.droits = _fonctions(), ruche, cle, droits
        self.h = t.HKEY()

    def __enter__(self) -> _Cle | None:
        code = self.a.RegOpenKeyExW(RACINES[self.ruche], self.cle, 0, self.droits, ctypes.byref(self.h))
        if code == INTROUVABLE:
            return None
        _exiger(code, self.cle)
        return self

    def __exit__(self, *_: object) -> None:
        if self.h:
            self.a.RegCloseKey(self.h)


def existe(ruche: Ruche, cle: str) -> bool:
    with _Cle(ruche, cle, LIRE) as k:
        return k is not None


def absentes(ruche: Ruche, cle: str) -> list[str]:
    morceaux = cle.split("\\")
    parents = ["\\".join(morceaux[:i + 1]) for i in range(len(morceaux))]
    return [p for p in parents if not existe(ruche, p)]


def lire(ruche: Ruche, cle: str, nom: str) -> Valeur | None:
    with _Cle(ruche, cle, LIRE) as k:
        if k is None:
            return None
        type_, taille = t.DWORD(0), t.DWORD(256)
        while True:
            tampon = ctypes.create_string_buffer(max(taille.value, 1))
            code = k.a.RegQueryValueExW(k.h, nom, None, ctypes.byref(type_), tampon, ctypes.byref(taille))
            if code == INTROUVABLE:
                return None
            if code != PLUS_DE_PLACE:
                _exiger(code, nom)
                return Valeur(type_.value, tampon.raw[:taille.value])


def ecrire(ruche: Ruche, cle: str, nom: str, valeur: Valeur) -> None:
    a, h = _fonctions(), t.HKEY()
    _exiger(a.RegCreateKeyExW(RACINES[ruche], cle, 0, None, 0, ECRIRE, None, ctypes.byref(h), None), cle)
    try:
        # Windows regarde après la fin d'un texte sans zéro final et, s'il y trouve un zéro, l'ajoute : la valeur remise
        # ne serait plus celle d'origine. Ces octets, jamais écrits, l'en empêchent.
        suite = valeur.donnees + b"\xff" * 4
        _exiger(a.RegSetValueExW(h, nom, 0, valeur.type, suite, len(valeur.donnees)), nom)
    finally:
        a.RegCloseKey(h)


def effacer(ruche: Ruche, cle: str, nom: str) -> None:
    with _Cle(ruche, cle, ECRIRE) as k:
        if k is not None:
            code = k.a.RegDeleteValueW(k.h, nom)
            if code != INTROUVABLE:
                _exiger(code, nom)


def effacer_cle_vide(ruche: Ruche, cle: str) -> bool:
    with _Cle(ruche, cle, LIRE) as k:
        if k is None:
            return True
        sous_cles, valeurs = t.DWORD(0), t.DWORD(0)
        _exiger(k.a.RegQueryInfoKeyW(k.h, None, None, None, ctypes.byref(sous_cles), None, None, ctypes.byref(valeurs),
                                     None, None, None, None), cle)
        if sous_cles.value or valeurs.value:
            return False
        a = k.a
    _exiger(a.RegDeleteKeyExW(RACINES[ruche], cle, VUE_64, 0), cle)
    return True


def valeurs(ruche: Ruche, cle: str) -> list[str]:
    noms: list[str] = []
    with _Cle(ruche, cle, LIRE) as k:
        while k is not None:
            tampon, taille = ctypes.create_unicode_buffer(16384), t.DWORD(16384)
            code = k.a.RegEnumValueW(k.h, len(noms), tampon, ctypes.byref(taille), None, None, None, None)
            if code == PLUS_RIEN:
                break
            _exiger(code, cle)
            noms.append(tampon.value)
    return noms


def sous_cles(ruche: Ruche, cle: str) -> list[str]:
    noms: list[str] = []
    with _Cle(ruche, cle, LIRE) as k:
        while k is not None:
            tampon, taille = ctypes.create_unicode_buffer(256), t.DWORD(256)
            code = k.a.RegEnumKeyExW(k.h, len(noms), tampon, ctypes.byref(taille), None, None, None, None)
            if code == PLUS_RIEN:
                break
            _exiger(code, cle)
            noms.append(tampon.value)
    return noms
