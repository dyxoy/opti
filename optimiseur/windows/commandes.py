"""Seul endroit qui lance un programme : PowerShell, par son chemin complet, avec les modules de Windows seulement.

La liste des scripts est fermée. Un nom d'application n'y entre qu'après contrôle de ses caractères."""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
from pathlib import Path

from .base import ErreurWindows

SCRIPTS = {
    "applications": "ConvertTo-Json -Compress -InputObject @(Get-AppxPackage | ForEach-Object { @{ nom = $_.Name; "
                    "version = [string]$_.Version } })",
    "origines": "ConvertTo-Json -Compress -InputObject @(Get-AppxProvisionedPackage -Online | "
                "ForEach-Object { $_.DisplayName })",
    "retirer": "$p = @(Get-AppxPackage -Name '{nom}'); if ($p) {{ $p | Remove-AppxPackage }}",
    # Le paquet est encore dans Windows (jamais téléchargé d'Internet ici). À prouver dans le faux PC.
    "remettre": "$p = Get-AppxPackage -AllUsers -Name '{nom}' | Select-Object -First 1; "
                "if ($p) {{ Add-AppxPackage -RegisterByFamilyName -MainPackage $p.PackageFamilyName }}",
}
NOM = re.compile(r"[A-Za-z0-9][A-Za-z0-9.\-]*")
DELAI_S = 180


def dossier_systeme() -> Path:
    """Donné par Windows, pas par une variable qu'un autre programme peut changer."""
    tampon = ctypes.create_unicode_buffer(260)
    if not 0 < ctypes.WinDLL("kernel32").GetSystemDirectoryW(tampon, 260) < 260:  # type: ignore[attr-defined]
        raise ErreurWindows("dossier de Windows introuvable")
    return Path(tampon.value)


def arguments(script: str, nom: str = "") -> list[str]:
    if nom and not NOM.fullmatch(nom):
        raise ErreurWindows(f"nom refusé : {nom!r}")
    corps = SCRIPTS[script].format(nom=nom) if "{nom}" in SCRIPTS[script] else SCRIPTS[script]
    return ["-NoProfile", "-NonInteractive", "-Command",
            "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; "
            "$env:PSModulePath = $PSHOME + '\\Modules'; [Console]::OutputEncoding = [Text.Encoding]::UTF8; " + corps]


# Pages de Paramètres que le logiciel peut ouvrir. Il n'y change rien : la personne décide là-bas.
PAGES = {"applications": "ms-settings:appsfeatures", "stockage": "ms-settings:storagesense",
         "ecran": "ms-settings:display-advanced", "store": "ms-windows-store://home"}


def ouvrir_page(page: str) -> None:
    code = ctypes.WinDLL("shell32").ShellExecuteW(None, "open", PAGES[page], None, None, 1)  # type: ignore[attr-defined]
    if code <= 32:
        raise ErreurWindows(f"page de Windows ({code})")


def ouvrir_lien(adresse: str) -> None:
    """Page web ou fichier, par l'Explorateur déjà ouvert : le navigateur n'hérite pas des droits administrateur d'opti.
    À tester dans le faux PC."""
    if not re.match(r"https?://|[A-Za-z]:\\", adresse) or set(adresse) & set('"\r\n'):
        raise ErreurWindows(f"adresse refusée : {adresse!r}")
    try:
        subprocess.Popen([str(dossier_systeme().parent / "explorer.exe"), adresse], stdin=subprocess.DEVNULL)
    except OSError as e:
        raise ErreurWindows(f"Explorateur : {e}") from e


def powershell(script: str, nom: str = "") -> str:
    exe = dossier_systeme() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    # Sans les variables qui feraient charger du code étranger avec les droits administrateur (profileur de .NET…).
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("COR_", "CORECLR_", "COMPLUS_", "DOTNET_", "PSMODULEPATH", "PSEXECUTION"))}
    try:
        p = subprocess.run([str(exe), *arguments(script, nom)], capture_output=True, timeout=DELAI_S, check=False,
                           env=env, stdin=subprocess.DEVNULL, cwd=exe.parent,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErreurWindows(f"PowerShell : {e}") from e
    if p.returncode != 0:
        lignes = p.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise ErreurWindows(f"PowerShell : {lignes[0] if lignes else p.returncode}")
    return p.stdout.decode("utf-8", errors="replace").strip()
