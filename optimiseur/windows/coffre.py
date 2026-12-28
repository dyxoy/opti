"""Le dossier de l'historique (SPEC.md §6.3) : seuls Windows et un administrateur peuvent y écrire. Sinon, un programme
malveillant pourrait y poser une fausse « valeur d'origine », que le logiciel remettrait avec ses droits."""

from __future__ import annotations

import ctypes
from ctypes import wintypes as t
from pathlib import Path

from .base import ErreurWindows
from .fichiers import dossier_connu

PROGRAM_DATA = "62AB5D82-FDC1-4DC3-A9DD-070D1D495D97"
# Propriétaire : administrateurs. Écriture : Windows et administrateurs. Lecture : tout le monde. Rien d'hérité.
DROITS = "O:BAG:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FR;;;BU)"
SURS = ("S-1-5-32-544", "S-1-5-18")  # administrateurs, Windows
EXISTE_DEJA = 183


class _Attributs(ctypes.Structure):
    _fields_ = [("taille", t.DWORD), ("descripteur", ctypes.c_void_p), ("herite", t.BOOL)]


def dossier_protege(nom: str) -> Path:
    chemin = Path(dossier_connu(PROGRAM_DATA)) / nom
    a = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    k.LocalFree.argtypes = (ctypes.c_void_p,)
    k.CreateDirectoryW.argtypes = (t.LPCWSTR, ctypes.c_void_p)
    a.SetFileSecurityW.argtypes = (t.LPCWSTR, t.DWORD, ctypes.c_void_p)
    d = ctypes.c_void_p()
    if not a.ConvertStringSecurityDescriptorToSecurityDescriptorW(DROITS, 1, ctypes.byref(d), None):
        raise _erreur("droits")
    try:
        attributs = _Attributs(ctypes.sizeof(_Attributs), d, False)
        if not k.CreateDirectoryW(str(chemin), ctypes.byref(attributs)):
            if ctypes.get_last_error() != EXISTE_DEJA:  # type: ignore[attr-defined]
                raise _erreur(str(chemin))
            if chemin.is_symlink() or chemin.is_junction() or proprietaire(chemin) not in SURS:
                raise ErreurWindows(f"{chemin} : créé par un autre programme, à supprimer")
            if not a.SetFileSecurityW(str(chemin), 0x80000004, d):  # droits du dossier, rien d'hérité
                raise _erreur(str(chemin))
    finally:
        k.LocalFree(d)
    return chemin


def proprietaire(chemin: Path) -> str:
    a = ctypes.WinDLL("advapi32")  # type: ignore[attr-defined]
    k = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
    k.LocalFree.argtypes = (ctypes.c_void_p,)
    sid, d, texte = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    if a.GetNamedSecurityInfoW(str(chemin), 1, 1, ctypes.byref(sid), None, None, None, ctypes.byref(d)):
        raise ErreurWindows(f"{chemin} : propriétaire illisible")
    try:
        if not a.ConvertSidToStringSidW(sid, ctypes.byref(texte)):
            raise ErreurWindows(f"{chemin} : propriétaire illisible")
        try:
            return ctypes.wstring_at(texte.value or 0)
        finally:
            k.LocalFree(texte)
    finally:
        k.LocalFree(d)


def _erreur(quoi: str) -> ErreurWindows:
    code = ctypes.get_last_error()  # type: ignore[attr-defined]
    return ErreurWindows(f"{quoi} : {ctypes.FormatError(code).strip()} ({code})")  # type: ignore[attr-defined]
