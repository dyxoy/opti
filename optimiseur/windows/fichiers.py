"""Le vrai disque. Tout effacement passe par une poignée : Windows dit le vrai chemin du fichier ouvert, et c'est ce
fichier-là qui est effacé. Un dossier remplacé par un lien pendant le nettoyage ne peut donc pas le détourner."""

from __future__ import annotations

import ctypes
import os
import re
import uuid
from ctypes import wintypes as t
from typing import Any

from ..actions import Ruche, lire_texte
from . import registre
from .base import ErreurWindows
from .disque import CompteOneDrive, Disque, Dossier, Entree, Genre

LOCAL, LOCAL_LOW = "F1B32785-6FBA-4FCF-9D55-7B8E7F157091", "A520A1A4-1780-4FF6-BD18-167343C5AF16"
DOSSIER_WINDOWS, PROFIL = "F38BF404-1D43-42F2-9305-67DE0B28FC23", "5E6C858F-0E22-4760-9AFE-EA3317B67173"
DEMARRAGE, DEMARRAGE_PC = "B97D20BB-F46A-4C97-BA10-5E3608430854", "82A5EA35-D9CD-47C5-9629-E15D2F714E6E"
PERSONNELS = {"Bureau": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
              "Images": "33E28130-4E1E-4676-835A-98395C3BC3BB", "Vidéos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC",
              "Musique": "4BD8D571-6D19-48D3-BE97-422220080E43",
              "Téléchargements": "374DE290-123F-4565-9164-39C4925E467B"}
ENDROITS = {Dossier.TEMP_COMPTE: (LOCAL, "Temp"), Dossier.TEMP_WINDOWS: (DOSSIER_WINDOWS, "Temp"),
            Dossier.SHADERS_DIRECTX: (LOCAL, "D3DSCache"), Dossier.SHADERS_NVIDIA_DX: (LOCAL, r"NVIDIA\DXCache"),
            Dossier.SHADERS_NVIDIA_GL: (LOCAL, r"NVIDIA\GLCache"),
            Dossier.SHADERS_NVIDIA: (LOCAL_LOW, r"NVIDIA\PerDriverVersion\DXCache"),
            Dossier.SHADERS_AMD_DX: (LOCAL, r"AMD\DxCache"), Dossier.SHADERS_AMD_DX12: (LOCAL, r"AMD\DxcCache"),
            Dossier.SHADERS_AMD_VULKAN: (LOCAL, r"AMD\VkCache"), Dossier.SHADERS_AMD_GL: (LOCAL, r"AMD\GLCache")}
PROFILS = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList"
ONEDRIVE = r"Software\Microsoft\OneDrive\Accounts"

EST_DOSSIER, EST_RENVOI = 0x10, 0x400
RENVOI_NUAGE, RENVOI_ONEDRIVE, RENVOI_LIEN, RENVOI_JONCTION = 0x9000001A, 0x80000021, 0xA000000C, 0xA0000003
EPOQUE = 11644473600  # secondes entre 1601 (Windows) et 1970


class _Infos(ctypes.Structure):
    _fields_ = [("attributs", t.DWORD), ("creation", t.FILETIME), ("lecture", t.FILETIME), ("ecriture", t.FILETIME),
                ("volume", t.DWORD), ("taille_h", t.DWORD), ("taille_b", t.DWORD), ("liens", t.DWORD),
                ("index_h", t.DWORD), ("index_b", t.DWORD)]


class _Corbeille(ctypes.Structure):
    _fields_ = [("cb", t.DWORD), ("taille", ctypes.c_int64), ("nombre", ctypes.c_int64)]


def _k32() -> Any:
    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    k.CreateFileW.restype = t.HANDLE
    k.CreateFileW.argtypes = (t.LPCWSTR, t.DWORD, t.DWORD, t.LPVOID, t.DWORD, t.DWORD, t.HANDLE)
    k.GetFinalPathNameByHandleW.argtypes = (t.HANDLE, t.LPWSTR, t.DWORD, t.DWORD)
    k.GetFileInformationByHandle.argtypes = (t.HANDLE, t.LPVOID)
    k.SetFileInformationByHandle.argtypes = (t.HANDLE, ctypes.c_int, t.LPVOID, t.DWORD)
    k.CloseHandle.argtypes = (t.HANDLE,)
    return k


def _long(chemin: str) -> str:
    return chemin if chemin.startswith("\\\\") else "\\\\?\\" + chemin


def dossier_connu(identifiant: str) -> str:
    """Donné par Windows, pas par une variable qu'un autre programme peut changer."""
    adresse = ctypes.c_wchar_p()
    octets = uuid.UUID(identifiant).bytes_le
    code = ctypes.WinDLL("shell32").SHGetKnownFolderPath(octets, 0, None, ctypes.byref(adresse))  # type: ignore[attr-defined]
    try:
        if code or not adresse.value:
            raise ErreurWindows(f"dossier de Windows introuvable ({code & 0xFFFFFFFF:#x})")
        return adresse.value
    finally:
        ctypes.WinDLL("ole32").CoTaskMemFree(adresse)  # type: ignore[attr-defined]


class _Poignee:
    """Un élément ouvert sans suivre un lien final, et son vrai chemin."""
    def __init__(self, chemin: str, droits: int, partage: int):
        self.k = _k32()
        self.h = self.k.CreateFileW(_long(chemin), droits, partage, None, 3, 0x02000000 | 0x00200000, None)
        if self.h in (None, t.HANDLE(-1).value):
            raise _erreur(chemin)

    def __enter__(self) -> _Poignee:
        return self

    def __exit__(self, *_: object) -> None:
        self.k.CloseHandle(self.h)

    def vrai_chemin(self) -> str:
        tampon = ctypes.create_unicode_buffer(32768)
        if not 0 < self.k.GetFinalPathNameByHandleW(self.h, tampon, 32768, 0) < 32768:
            raise _erreur("chemin")
        return tampon.value

    def infos(self) -> _Infos:
        i = _Infos()
        if not self.k.GetFileInformationByHandle(self.h, ctypes.byref(i)):
            raise _erreur("fichier")
        return i

    def effacer(self) -> None:
        oui = ctypes.c_ubyte(1)
        if not self.k.SetFileInformationByHandle(self.h, 4, ctypes.byref(oui), 1):  # FileDispositionInfo
            raise _erreur("effacement")


def _erreur(quoi: str) -> ErreurWindows:
    code = ctypes.get_last_error()  # type: ignore[attr-defined]
    return ErreurWindows(f"{quoi} : {ctypes.FormatError(code).strip()} ({code})")  # type: ignore[attr-defined]


def _secondes(f: t.FILETIME) -> float:
    return ((f.dwHighDateTime << 32) + f.dwLowDateTime) / 1e7 - EPOQUE


def genre(attributs: int, renvoi: int) -> Genre:
    dossier = bool(attributs & EST_DOSSIER)
    if not attributs & EST_RENVOI:
        return Genre.DOSSIER if dossier else Genre.FICHIER
    if renvoi & 0xFFFF0FFF == RENVOI_NUAGE or renvoi == RENVOI_ONEDRIVE:
        return Genre.NUAGE if dossier else Genre.FICHIER
    return Genre.LIEN if renvoi in (RENVOI_LIEN, RENVOI_JONCTION) else Genre.INCONNU


def lister(chemin: str) -> list[Entree]:
    # Sans cela, Windows peut cacher à un programme qu'un fichier OneDrive est « en ligne seulement ».
    if ctypes.WinDLL("ntdll").RtlSetProcessPlaceholderCompatibilityMode(ctypes.c_byte(2)) & 0x80:  # type: ignore[attr-defined]
        raise ErreurWindows("fichiers OneDrive illisibles")
    try:
        entrees = []
        with os.scandir(_long(chemin)) as liste:
            for e in liste:
                s = e.stat(follow_symlinks=False)  # vient de la liste : le fichier n'est pas ouvert
                entrees.append(Entree(e.name, genre(s.st_file_attributes, s.st_reparse_tag),  # type: ignore[attr-defined]
                                      s.st_file_attributes, s.st_size,  # type: ignore[attr-defined]
                                      max(s.st_mtime, getattr(s, "st_birthtime", s.st_mtime))))
        return entrees
    except OSError as e:
        raise ErreurWindows(f"{chemin} : {e.strerror}") from e


class DisqueReel(Disque):
    def chemin(self, quoi: Dossier) -> str | None:
        identifiant, suite = ENDROITS[quoi]
        chemin = f"{dossier_connu(identifiant)}\\{suite}"
        try:
            with _Poignee(chemin, 0x80, 7) as p:  # lire les attributs, sans gêner personne
                i = p.infos()
                bon = (i.attributs & EST_DOSSIER and not i.attributs & EST_RENVOI
                       and p.vrai_chemin().lower() == _long(chemin).lower())
        except ErreurWindows:
            return None
        return chemin if bon else None

    def lister(self, chemin: str) -> list[Entree]:
        return lister(chemin)

    def _supprimer(self, quoi: Dossier, relatif: tuple[str, ...], genre_: Genre, avant: float | None) -> None:
        racine = self.chemin(quoi)
        if racine is None:
            raise ErreurWindows("dossier absent")
        chemin = "\\".join((racine, *relatif))
        with _Poignee(chemin, 0x00010080, 0) as p:  # DELETE + lire les attributs ; refusé si quelqu'un l'utilise
            i = p.infos()
            if p.vrai_chemin().lower() != _long(chemin).lower() or i.attributs & EST_RENVOI:
                raise ErreurWindows("hors du dossier")
            if bool(i.attributs & EST_DOSSIER) != (genre_ is Genre.DOSSIER):
                raise ErreurWindows("a changé")
            if avant is not None and max(_secondes(i.creation), _secondes(i.ecriture)) > avant:
                raise ErreurWindows("modifié depuis")
            p.effacer()  # un dossier qui n'est pas vide est refusé par Windows

    def corbeille(self) -> tuple[int, int]:
        c = _Corbeille(ctypes.sizeof(_Corbeille))
        code = ctypes.WinDLL("shell32").SHQueryRecycleBinW(None, ctypes.byref(c))  # type: ignore[attr-defined]
        if code:
            raise ErreurWindows(f"corbeille illisible ({code & 0xFFFFFFFF:#x})")
        return c.nombre, c.taille

    def vider_corbeille(self) -> None:
        if self.corbeille()[0]:
            code = ctypes.WinDLL("shell32").SHEmptyRecycleBinW(None, None, 7)  # type: ignore[attr-defined]
            if code:
                raise ErreurWindows(f"corbeille ({code & 0xFFFFFFFF:#x})")

    def dossiers_personnels(self) -> dict[str, str]:
        return {nom: _reel(dossier_connu(i)) for nom, i in PERSONNELS.items()}

    def comptes_onedrive(self) -> list[CompteOneDrive]:
        comptes: dict[str, CompteOneDrive] = {}
        for nom in registre.sous_cles(Ruche.UTILISATEUR, ONEDRIVE):
            v = registre.lire(Ruche.UTILISATEUR, f"{ONEDRIVE}\\{nom}", "UserFolder")
            if v is not None and lire_texte(v):  # vrais chemins, comme pour les dossiers personnels qu'on y compare
                d = _reel(lire_texte(v))
                comptes[d.lower()] = CompteOneDrive(d, not nom.lower().startswith("personal"))
        # Dossiers restés là après une déconnexion : leurs fichiers comptent aussi.
        profil = dossier_connu(PROFIL)
        for e in lister(profil):
            # Un lien aussi : dossier OneDrive déplacé sur un autre disque. S'il est illisible, l'examen le dira.
            if e.nom.lower().startswith("onedrive") and e.genre is not Genre.FICHIER:
                d = _reel(f"{profil}\\{e.nom}")
                comptes.setdefault(d.lower(), CompteOneDrive(d, e.nom.lower().startswith("onedrive - ")))
        return list(comptes.values())

    def onedrive_des_autres(self) -> list[str]:
        from .reel import sid

        moi, trouves = sid().lower(), []
        for autre in registre.sous_cles(Ruche.PC, PROFILS):
            if not autre.lower().startswith("s-1-5-21-") or autre.lower() == moi:
                continue
            v = registre.lire(Ruche.PC, f"{PROFILS}\\{autre}", "ProfileImagePath")
            profil = os.path.expandvars(lire_texte(v)) if v is not None else ""
            if profil and os.path.isdir(profil):
                trouves += [f"{profil}\\{e.nom}" for e in lister(profil) if e.nom.lower().startswith("onedrive")]
        return trouves


def _reel(chemin: str) -> str:
    """Le vrai endroit d'un dossier, s'il est derrière un lien ; tel quel s'il n'existe pas."""
    try:
        return os.path.realpath(chemin)
    except OSError:
        return chemin


def raccourcis_demarrage(du_pc: bool) -> list[str]:
    try:
        return [e.nom for e in lister(dossier_connu(DEMARRAGE_PC if du_pc else DEMARRAGE))
                if e.genre is Genre.FICHIER and e.nom.lower() != "desktop.ini"]
    except ErreurWindows:
        return []


# ---------------------------------------------------------------- éditeur d'un programme
def programme(commande: str) -> str:
    """Le fichier lancé par une ligne de commande du registre."""
    c = os.path.expandvars(commande.strip())
    if c.startswith('"'):
        return c[1:].partition('"')[0]
    m = re.match(r".*?\.exe(?=\s|$)", c, re.I)
    return m.group(0) if m else c.partition(" ")[0]


def editeur(commande: str) -> str:
    """« CompanyName » du fichier : ce que le programme dit de lui-même."""
    chemin = programme(commande)
    if not re.match(r"[A-Za-z]:\\", chemin):  # jamais un chemin réseau : il ferait une connexion
        return ""
    v = ctypes.WinDLL("version")  # type: ignore[attr-defined]
    taille = v.GetFileVersionInfoSizeW(chemin, None)
    if not taille:
        return ""
    tampon, adresse, n = ctypes.create_string_buffer(taille), ctypes.c_void_p(), t.UINT(0)
    if not v.GetFileVersionInfoW(chemin, 0, taille, tampon) or not v.VerQueryValueW(
            tampon, r"\VarFileInfo\Translation", ctypes.byref(adresse), ctypes.byref(n)) or n.value < 4:
        return ""
    langue, page = (t.WORD * 2).from_address(adresse.value or 0)
    champ = rf"\StringFileInfo\{langue:04x}{page:04x}\CompanyName"
    if not v.VerQueryValueW(tampon, champ, ctypes.byref(adresse), ctypes.byref(n)) or not n.value:
        return ""
    return ctypes.wstring_at(adresse.value or 0, n.value).split("\0", 1)[0].strip()[:80]
