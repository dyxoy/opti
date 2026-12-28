"""La liste noire (SPEC.md §2.1) : ce que le logiciel ne modifie jamais, même en mode expert.

Contrôlée deux fois : par le moteur avant de noter quoi que ce soit, et par `windows/base.py` juste avant chaque
écriture, retours en arrière compris."""

from __future__ import annotations

import re

from .actions import Action, ChoisirAlimentation, EcrirePartie, EcrireValeur, ReglerService, RetirerApplication, Ruche


class Interdit(Exception):
    """L'action touche à la sécurité, aux mises à jour, au démarrage de Windows ou à un anti-triche."""


DEFENDER = "protection du PC (Defender, pare-feu, SmartScreen, contrôle de compte)"
MISES_A_JOUR = "mises à jour de sécurité et certificats"
ANTI_TRICHE = "exigé par des anti-triche (Secure Boot, TPM, VBS, intégrité mémoire, pilotes bloqués)"
DEMARRAGE = "démarrage de Windows"
SECOURS = "sauvegardes et chiffrement du disque"
RESEAU = "réseau (IPv6, DNS, TCP)"
SYSTEME = "partie du système jamais modifiée"
EDGE = "Edge, WebView2, le Store ou winget"
ANTIVIRUS = "antivirus ou anti-triche"
SERVICE = "service absent de la liste permise"
APPLICATION = "application dont Windows ou les jeux ont besoin"
INCONNUE = "action inconnue"

# Programmes au démarrage jamais coupés, reconnus à leur nom : antivirus et anti-triche.
VERROUILLES = (r".*(securityhealth|defender|vanguard|vgtray|faceit|easyanticheat|battleye|avast|avg|bitdefender|"
               r"kaspersky|norton|mcafee|eset|egui|malwarebytes|mbam|sophos|trend ?micro|f-?secure|avira|gdata).*")

# (ruche, clé et tout ce qu'elle contient, nom de la valeur ou None pour toutes). Expressions, sans la casse.
_T = r"(\\.*)?"
_CLES: tuple[tuple[str, str, str | None, str], ...] = (
    ("HKLM", r"(sam|security|bcd[^\\]*|hardware|drivers|components)" + _T, None, DEMARRAGE),
    # HKLM\SYSTEM : tout est refusé, sauf les exceptions exactes de _PERMISES.
    ("HKLM", r"system\\currentcontrolset\\control\\(deviceguard|lsa|ci|secureboot|integrityservices)" + _T, None,
     ANTI_TRICHE),
    ("HKLM", r"system\\currentcontrolset\\services\\(tcpip6?|dnscache|netbt|afd|lanman[^\\]*)" + _T, None, RESEAU),
    ("HKLM", r"system\\currentcontrolset\\services\\(windefend|wdfilter|wdnis[^\\]*|mpssvc|bfe|wscsvc|securityhealth"
             r"[^\\]*|sense)" + _T, None, DEFENDER),
    ("HKLM", r"system\\currentcontrolset\\services\\(wuauserv|usosvc|dosvc|bits|waasmedicsvc)" + _T, None,
     MISES_A_JOUR),
    ("HKLM", r"system" + _T, None, SYSTEME),
    ("*", r"software\\(policies\\)?microsoft\\(windows defender|windows advanced threat protection|windowsfirewall|"
          r"windows security health|security center|microsoft antimalware)[^\\]*" + _T, None, DEFENDER),
    ("*", r"software\\policies\\microsoft\\(mrt|smartscreen[^\\]*)" + _T, None, DEFENDER),
    ("*", r"software\\microsoft\\windows\\currentversion\\policies\\(system|attachments)" + _T, None, DEFENDER),
    ("*", r"software\\.*", r".*smartscreen.*|enablewebcontentevaluation|preventoverride.*", DEFENDER),
    ("*", r"software\\policies\\microsoft\\windows\\windowsupdate" + _T, None, MISES_A_JOUR),
    ("*", r"software\\microsoft\\(windowsupdate|windowsselfhost|windows\\currentversion\\windowsupdate|"
          r"windows\\currentversion\\deliveryoptimization)" + _T, None, MISES_A_JOUR),
    ("*", r"software\\(policies\\)?microsoft\\(systemcertificates|enterprisecertificates|cryptography)" + _T, None,
     MISES_A_JOUR),
    ("HKLM", r"software\\policies\\microsoft\\windows\\(deviceguard|codeintegrity)" + _T, None, ANTI_TRICHE),
    ("HKLM", r"software\\policies\\microsoft\\(fve|tpm)" + _T, None, SECOURS),
    ("HKLM", r"software\\(policies\\)?microsoft\\windows nt\\(currentversion\\)?systemrestore" + _T, None, SECOURS),
    ("HKLM", r"software\\policies\\microsoft\\windows nt\\dnsclient" + _T, None, RESEAU),
    ("HKLM", r"software\\microsoft\\windows nt\\currentversion\\(winlogon|image file execution options|windows|"
             r"silentprocessexit|schedule|multimedia)" + _T, None, SYSTEME),
    ("*", r"software\\microsoft\\windows\\currentversion\\explorer\\startupapproved" + _T, VERROUILLES, ANTIVIRUS),
    ("*", r"software\\(policies\\)?microsoft\\edgeupdate" + _T, None, EDGE),
    ("*", r"software\\policies\\microsoft\\windows\\appinstaller" + _T, None, EDGE),
    ("*", r"software\\policies\\microsoft\\windowsstore" + _T, None, EDGE),
    ("*", r"software\\(microsoft\\gamingservices|riot games|easyanticheat[^\\]*|battleye|faceit)" + _T, None,
     ANTI_TRICHE),
)
# Une valeur précise de HKLM\SYSTEM, sans danger pour le démarrage ni pour les anti-triche.
_PERMISES = {("HKLM", r"system\currentcontrolset\control\graphicsdrivers", "hwschmode")}  # planification GPU (J05)

# Les seuls services réglables. Tous les autres sont refusés, dont ceux que Microsoft dit de ne pas désactiver, ceux de
# Xbox et ceux des anti-triche.
SERVICES_PERMIS = frozenset(s.lower() for s in ("DiagTrack", "MapsBroker", "RetailDemo", "Fax", "WMPNetworkSvc",
                                                "Spooler", "WSearch"))

# Jamais retirées, même demandées par une fiche : Windows, les jeux ou d'autres applications en ont besoin.
APPLICATIONS_GARDEES = tuple(m.lower() for m in (
    "Microsoft.WindowsStore", "Microsoft.StorePurchaseApp", "Microsoft.DesktopAppInstaller", "Microsoft.Winget",
    "Microsoft.MicrosoftEdge", "Microsoft.Win32WebViewHost", "MicrosoftWindows.Client", "Microsoft.SecHealthUI",
    "Microsoft.WindowsTerminal", "Microsoft.GetHelp", "Microsoft.Xbox.TCUI", "Microsoft.XboxIdentityProvider",
    "Microsoft.XboxSpeechToTextOverlay", "Microsoft.GamingServices", "Microsoft.VCLibs", "Microsoft.NET.",
    "Microsoft.UI.Xaml", "Microsoft.WindowsAppRuntime", "Microsoft.Services.Store", "Microsoft.Windows.",
    "Microsoft.HEIF", "Microsoft.HEVC", "Microsoft.VP9", "Microsoft.AV1", "Microsoft.WebMedia", "Microsoft.WebpImage",
    "Microsoft.RawImage", "Microsoft.AVCEncoder", "Microsoft.MPEG2"))
# « Microsoft.Windows.… » : le menu Démarrer, la recherche, l'écran de verrouillage… sauf ces deux applications.
_ORDINAIRES = {"microsoft.windows.photos", "microsoft.windows.devhome"}


def normaliser(cle: str) -> str:
    """Une seule écriture par clé, pour qu'un détour (`ControlSet001`, `WOW6432Node`, `/`, `\\\\`) ne passe pas."""
    c = re.sub(r"[\\/]+", r"\\", cle).strip("\\ ").lower()
    c = re.sub(r"^system\\controlset\d+", r"system\\currentcontrolset", c)
    return re.sub(r"^software\\(?:classes\\)?wow6432node(?=\\|$)", "software", c)


def raison_cle(ruche: str, cle: str, nom: str) -> str | None:
    c, n = normaliser(cle), nom.lower()
    if not c or any(ord(x) < 32 for x in cle + nom) or c.startswith("hkey_"):
        return SYSTEME
    if (ruche, c, n) in _PERMISES:
        return None
    for r, motif, valeur, raison in _CLES:
        if r in ("*", ruche) and re.fullmatch(motif, c) and (valeur is None or re.fullmatch(valeur, n)):
            return raison
    return None


def raison_service(nom: str) -> str | None:
    return None if nom.lower() in SERVICES_PERMIS else SERVICE


def raison_application(nom: str) -> str | None:
    n = nom.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9.\-]*", n):  # jamais de joker : « * » retirerait tout
        return APPLICATION
    return APPLICATION if n not in _ORDINAIRES and n.startswith(APPLICATIONS_GARDEES) else None


def raison(a: Action) -> str | None:
    """Pourquoi cette action est interdite ; None : elle est permise."""
    match a:
        case EcrireValeur() | EcrirePartie():
            return raison_cle(Ruche(a.ruche).value, a.cle, a.nom)
        case ReglerService():
            return raison_service(a.nom)
        case RetirerApplication():
            return raison_application(a.nom)
        case ChoisirAlimentation():
            return None if re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", a.plan) else INCONNUE
    return INCONNUE


def exiger(motif: str | None) -> None:
    if motif is not None:
        raise Interdit(motif)
