"""« Mon PC » (SPEC.md §5.1) : lecture seule. Ce que Windows ne dit pas reste « inconnu », jamais deviné."""

from __future__ import annotations

import ctypes
import shutil
from collections.abc import Callable
from ctypes import wintypes as t
from dataclasses import dataclass
from typing import Any

from ..actions import Ruche, lire_texte
from . import registre
from .fichiers import DOSSIER_WINDOWS, dossier_connu

VERSION = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
CARTES = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
CODE_INTEGRITE = 103  # SystemCodeIntegrityInformation
HVCI_ACTIF = 0x400


@dataclass(frozen=True)
class Bilan:
    windows: str | None = None
    edition: str | None = None  # « Core » : Famille ; « Professional » : Professionnel
    build: int | None = None
    processeur: str | None = None
    memoire: int | None = None  # octets
    cartes: tuple[str, ...] | None = None  # « nom · pilote »
    ecran_hz: int | None = None
    ecran_hz_max: int | None = None  # à la même définition
    disque_libre: int | None = None
    disque_total: int | None = None
    secure_boot: bool | None = None
    tpm2: bool | None = None
    integrite_memoire: bool | None = None

    @property
    def windows_11(self) -> bool | None:
        return None if self.build is None else self.build >= 22000


def lire() -> Bilan:
    v: dict[str, Any] = {}
    for f in (_windows, _processeur, _memoire, _cartes, _ecran, _disque, _secure_boot, _tpm, _integrite):
        v.update(_sur(f))
    return Bilan(**v)


def _sur(f: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return f()
    except Exception:  # noqa: BLE001 - une information absente n'empêche pas les autres
        return {}


def _texte(cle: str, nom: str) -> str | None:
    v = registre.lire(Ruche.PC, cle, nom)
    return lire_texte(v).strip() if v is not None else None


def _nombre(cle: str, nom: str) -> int | None:
    v = registre.lire(Ruche.PC, cle, nom)
    return int.from_bytes(v.donnees[:4], "little") if v is not None and len(v.donnees) >= 4 else None


def _windows() -> dict[str, Any]:
    build, edition = int(_texte(VERSION, "CurrentBuildNumber") or 0) or None, _texte(VERSION, "EditionID")
    # « ProductName » dit encore « Windows 10 » sous Windows 11.
    nom = (_texte(VERSION, "ProductName") or "Windows")
    if build and build >= 22000:
        nom = nom.replace("Windows 10", "Windows 11")
    morceaux = (nom, _texte(VERSION, "DisplayVersion"), f"({build}.{_nombre(VERSION, 'UBR') or 0})")
    return {"windows": " ".join(x for x in morceaux if x), "edition": edition, "build": build}


def _processeur() -> dict[str, Any]:
    return {"processeur": _texte(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")}


def _memoire() -> dict[str, Any]:
    ko = ctypes.c_ulonglong(0)
    if not ctypes.WinDLL("kernel32").GetPhysicallyInstalledSystemMemory(ctypes.byref(ko)):  # type: ignore[attr-defined]
        return {}
    return {"memoire": ko.value * 1024}


def _cartes() -> dict[str, Any]:
    vues = []
    for n in registre.sous_cles(Ruche.PC, CARTES):
        if n.isdigit() and (nom := _texte(f"{CARTES}\\{n}", "DriverDesc")):
            pilote = _texte(f"{CARTES}\\{n}", "DriverVersion")
            vues.append(f"{nom} · {pilote}" if pilote else nom)
    return {"cartes": tuple(dict.fromkeys(vues)) or None}


class _Mode(ctypes.Structure):  # DEVMODEW, champs de l'écran
    _fields_ = [("nom", t.WCHAR * 32), ("version", t.WORD), ("version_pilote", t.WORD), ("taille", t.WORD),
                ("suite", t.WORD), ("champs", t.DWORD), ("position", ctypes.c_byte * 16), ("couleur", t.WORD),
                ("duplex", t.WORD), ("y", t.WORD), ("tt", t.WORD), ("assembler", t.WORD), ("feuille", t.WCHAR * 32),
                ("logpixels", t.WORD), ("bits", t.DWORD), ("largeur", t.DWORD), ("hauteur", t.DWORD),
                ("drapeaux", t.DWORD), ("hz", t.DWORD), ("reste", t.DWORD * 8)]


def _ecran() -> dict[str, Any]:
    u = ctypes.WinDLL("user32")  # type: ignore[attr-defined]
    m = _Mode()
    m.taille = ctypes.sizeof(_Mode)
    if not u.EnumDisplaySettingsW(None, ctypes.c_uint(0xFFFFFFFF), ctypes.byref(m)) or m.hz <= 1:  # 1 : « par défaut »
        return {}
    actuel, taille, i, plus = m.hz, (m.largeur, m.hauteur), 0, m.hz
    while u.EnumDisplaySettingsW(None, i, ctypes.byref(m)):
        if (m.largeur, m.hauteur) == taille:
            plus = max(plus, m.hz)
        i += 1
    return {"ecran_hz": actuel, "ecran_hz_max": plus}


def _disque() -> dict[str, Any]:
    d = shutil.disk_usage(dossier_connu(DOSSIER_WINDOWS)[:3])
    return {"disque_libre": d.free, "disque_total": d.total}


def _secure_boot() -> dict[str, Any]:
    n = _nombre(r"SYSTEM\CurrentControlSet\Control\SecureBoot\State", "UEFISecureBootEnabled")
    return {"secure_boot": None if n is None else n == 1}


class _Tpm(ctypes.Structure):
    _fields_ = [("structure", t.DWORD), ("version", t.DWORD), ("interface", t.DWORD), ("revision", t.DWORD)]


def _tpm() -> dict[str, Any]:
    i = _Tpm()
    code = ctypes.WinDLL("tbs").Tbsi_GetDeviceInfo(ctypes.sizeof(i), ctypes.byref(i)) & 0xFFFFFFFF  # type: ignore[attr-defined]
    if code == 0x8028400F:  # TBS_E_TPM_NOT_FOUND
        return {"tpm2": False}
    return {"tpm2": i.version == 2} if code == 0 else {}


def _integrite() -> dict[str, Any]:
    """Ce qui tourne vraiment, pas seulement ce qui est demandé."""
    infos = (t.ULONG * 2)(8, 0)
    if ctypes.WinDLL("ntdll").NtQuerySystemInformation(CODE_INTEGRITE, infos, 8, None):  # type: ignore[attr-defined]
        return {}
    return {"integrite_memoire": bool(infos[1] & HVCI_ACTIF)}
