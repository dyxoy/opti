"""Le vrai Windows. Essayé sur les machines Windows de GitHub (test_vrai_windows.py) ; à tester dans le faux PC."""

from __future__ import annotations

import ctypes
import json
import re
import uuid
from ctypes import wintypes as t

from ..actions import Demarrage, Ruche, Valeur, lire_texte
from . import commandes, fichiers, registre, services
from .base import Application, Constat, ErreurWindows, Service, Windows

IMPRIMANTES = r"SYSTEM\CurrentControlSet\Control\Print\Printers"
VIRTUELLES = re.compile(r"microsoft (print to pdf|xps document writer)|fax|(envoyer|send).*onenote.*|onenote.*", re.I)
X3D_DOUBLE = re.compile(r"\b(7900X3D|7950X3D|9900X3D|9950X3D|7945HX3D|9955HX3D)\b", re.I)
SPI_SETMOUSE = 0x0004


class WindowsReel(Windows):
    def __init__(self) -> None:
        self.utilisateur = sid()
        self._applications: dict[str, Application] | ErreurWindows | None = None

    # ---------------------------------------------------------------- lectures
    def lire_valeur(self, ruche: Ruche, cle: str, nom: str) -> Valeur | None:
        return registre.lire(ruche, cle, nom)

    def cles_absentes(self, ruche: Ruche, cle: str) -> list[str]:
        return registre.absentes(ruche, cle)

    def lister_valeurs(self, ruche: Ruche, cle: str) -> list[str]:
        return registre.valeurs(ruche, cle)

    def raccourcis_demarrage(self, ruche: Ruche) -> list[str]:
        return fichiers.raccourcis_demarrage(du_pc=ruche is Ruche.PC)

    def editeur(self, commande: str) -> str:
        return fichiers.editeur(commande)

    def lire_service(self, nom: str) -> Service | None:
        return services.lire(nom)

    def lire_application(self, nom: str) -> Application | None:
        if self._applications is None:  # une seule lecture pour toute la liste, même ratée : PowerShell est lent
            try:
                self._applications = _applications()
            except (ErreurWindows, ValueError, KeyError, TypeError) as e:
                self._applications = ErreurWindows(f"applications illisibles : {e}")
        if isinstance(self._applications, ErreurWindows):
            raise self._applications
        return self._applications.get(nom.lower())

    def relire(self) -> None:
        """Oublie la liste des applications : elle sera redemandée à Windows."""
        self._applications = None

    def lire_alimentation(self) -> str:
        p = ctypes.WinDLL("powrprof")  # type: ignore[attr-defined]
        adresse = ctypes.c_void_p()
        code = p.PowerGetActiveScheme(None, ctypes.byref(adresse))
        if code or not adresse.value:
            raise ErreurWindows(f"mode d'alimentation illisible ({code})")
        try:
            return str(uuid.UUID(bytes_le=ctypes.string_at(adresse.value, 16)))
        finally:
            liberer = ctypes.WinDLL("kernel32").LocalFree  # type: ignore[attr-defined]
            liberer.argtypes, liberer.restype = (ctypes.c_void_p,), ctypes.c_void_p
            liberer(adresse)

    def alimentation_existe(self, plan: str) -> bool:
        taille = t.DWORD(0)
        p = ctypes.WinDLL("powrprof")  # type: ignore[attr-defined]
        return p.PowerReadFriendlyName(None, uuid.UUID(plan).bytes_le, None, None, None, ctypes.byref(taille)) == 0

    def constat(self, quoi: Constat) -> bool | None:
        match quoi:
            case Constat.SANS_IMPRIMANTE:
                return not [n for n in self._imprimantes() if not VIRTUELLES.fullmatch(n)]
            case Constat.SANS_FAX:
                return not [n for n in self._imprimantes() if "fax" in n.lower() and n.lower() != "fax"]
            case Constat.PC_FIXE:
                etat = (ctypes.c_ubyte * 12)()  # SYSTEM_POWER_STATUS ; le 2e octet décrit la batterie
                if not ctypes.WinDLL("kernel32").GetSystemPowerStatus(etat) or etat[1] == 255:  # type: ignore[attr-defined]
                    return None
                return bool(etat[1] & 128)  # 128 : aucune batterie
            case Constat.SANS_X3D_DOUBLE:
                v = registre.lire(Ruche.PC, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
                return None if v is None else not X3D_DOUBLE.search(lire_texte(v))
        return None  # compte enfant : comment le reconnaître reste à trouver dans le faux PC ; dans le doute, refusé

    def _imprimantes(self) -> list[str]:
        return (registre.sous_cles(Ruche.PC, IMPRIMANTES)
                + registre.sous_cles(Ruche.UTILISATEUR, r"Printers\Connections"))

    # ---------------------------------------------------------------- écritures
    def _ecrire_valeur(self, ruche: Ruche, cle: str, nom: str, valeur: Valeur) -> None:
        registre.ecrire(ruche, cle, nom, valeur)

    def _effacer_valeur(self, ruche: Ruche, cle: str, nom: str) -> None:
        registre.effacer(ruche, cle, nom)

    def _effacer_cle_vide(self, ruche: Ruche, cle: str) -> bool:
        return registre.effacer_cle_vide(ruche, cle)

    def _regler_service(self, nom: str, demarrage: Demarrage, differe: bool) -> None:
        services.regler(nom, int(demarrage), differe)

    def _arreter_service(self, nom: str) -> None:
        services.arreter(nom)

    def _demarrer_service(self, nom: str) -> None:
        services.demarrer(nom)

    def _retirer_application(self, nom: str) -> None:
        self.relire()
        commandes.powershell("retirer", nom)

    def _remettre_application(self, nom: str) -> None:
        self.relire()
        commandes.powershell("remettre", nom)

    def _choisir_alimentation(self, plan: str) -> None:
        code = ctypes.WinDLL("powrprof").PowerSetActiveScheme(None, uuid.UUID(plan).bytes_le)  # type: ignore[attr-defined]
        if code:
            raise ErreurWindows(f"mode d'alimentation refusé ({code})")

    def rafraichir_souris(self) -> None:
        """Ce que le registre dit maintenant, donné tout de suite à Windows."""
        valeurs = [registre.lire(Ruche.UTILISATEUR, r"Control Panel\Mouse", n)
                   for n in ("MouseThreshold1", "MouseThreshold2", "MouseSpeed")]
        nombres = [int(x) if x.isdigit() else 0 for x in (lire_texte(v) if v else "" for v in valeurs)]
        ctypes.WinDLL("user32").SystemParametersInfoW(SPI_SETMOUSE, 0, (ctypes.c_int * 3)(*nombres), 0)  # type: ignore[attr-defined]


def _applications() -> dict[str, Application]:
    presentes = json.loads(commandes.powershell("applications") or "[]")
    try:
        origines = {str(x).lower() for x in json.loads(commandes.powershell("origines") or "[]")}
    except (ErreurWindows, ValueError):  # refusé sans les droits administrateur : rien n'est promis pour le retour
        origines = set()
    return {str(a["nom"]).lower(): Application(str(a["version"]), str(a["nom"]).lower() in origines) for a in presentes}


def sid(processus: int | None = None) -> str:
    """L'identifiant du compte Windows de ce programme, ou de celui de la poignée ``processus``."""
    k, a = ctypes.WinDLL("kernel32"), ctypes.WinDLL("advapi32")  # type: ignore[attr-defined]
    k.GetCurrentProcess.restype = t.HANDLE
    a.OpenProcessToken.argtypes = (t.HANDLE, t.DWORD, ctypes.POINTER(t.HANDLE))
    a.GetTokenInformation.argtypes = (t.HANDLE, ctypes.c_int, t.LPVOID, t.DWORD, t.LPDWORD)
    a.ConvertSidToStringSidW.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
    k.CloseHandle.argtypes, k.LocalFree.argtypes = (t.HANDLE,), (ctypes.c_void_p,)
    jeton = t.HANDLE()
    if not a.OpenProcessToken(processus or k.GetCurrentProcess(), 0x0008, ctypes.byref(jeton)):  # TOKEN_QUERY
        raise ErreurWindows("compte Windows illisible")
    try:
        tampon, taille = ctypes.create_string_buffer(256), t.DWORD(0)
        if not a.GetTokenInformation(jeton, 1, tampon, len(tampon), ctypes.byref(taille)):  # TokenUser
            raise ErreurWindows("compte Windows illisible")
        texte = ctypes.c_void_p()
        if not a.ConvertSidToStringSidW(ctypes.cast(tampon, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.byref(texte)):
            raise ErreurWindows("compte Windows illisible")
        try:
            return ctypes.wstring_at(texte.value)
        finally:
            k.LocalFree(texte)
    finally:
        k.CloseHandle(jeton)
