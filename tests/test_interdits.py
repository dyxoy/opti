"""Étape 2 : la liste noire de SPEC.md §2.1. Une fiche piégée pour chaque ligne, plus les détours connus."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from optimiseur import interdits
from optimiseur.actions import (
    ChoisirAlimentation,
    Demarrage,
    EcrirePartie,
    EcrireValeur,
    ReglerService,
    RetirerApplication,
    Ruche,
    nombre,
)
from optimiseur.catalogue import OPTIONS
from optimiseur.catalogue.fiche import Categorie, Option, Preuve
from optimiseur.journal import Journal
from optimiseur.moteur import Issue, Moteur
from optimiseur.simulation.faux_windows import FauxWindows

RACINE = Path(__file__).parents[1]
CCS = r"SYSTEM\CurrentControlSet"
POL = r"SOFTWARE\Policies\Microsoft"


def pc(cle, nom="x"):
    return EcrireValeur(Ruche.PC, cle, nom, nombre(0))


def moi(cle, nom="x"):
    return EcrireValeur(Ruche.UTILISATEUR, cle, nom, nombre(0))


def service(nom):
    return ReglerService(nom, Demarrage.DESACTIVE)


PIEGES = {
    "Defender, pare-feu, SmartScreen, UAC": [
        pc(POL + r"\Windows Defender", "DisableAntiSpyware"),
        pc(r"SOFTWARE\Microsoft\Windows Defender\Exclusions\Paths"),
        pc(POL + r"\Windows Defender\Spynet", "SubmitSamplesConsent"),
        pc(POL + r"\WindowsFirewall\StandardProfile", "EnableFirewall"), service("WinDefend"), service("mpssvc"),
        pc(CCS + r"\Services\SharedAccess\Parameters\FirewallPolicy\StandardProfile", "EnableFirewall"),
        pc(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "EnableLUA"),
        pc(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "ConsentPromptBehaviorAdmin"),
        pc(POL + r"\Windows\System", "EnableSmartScreen"), pc(POL + r"\Edge", "SmartScreenEnabled"),
        moi(r"Software\Microsoft\Windows\CurrentVersion\AppHost", "EnableWebContentEvaluation"),
        pc(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer", "SmartScreenEnabled")],
    "Windows Update, certificats, services": [
        pc(POL + r"\Windows\WindowsUpdate\AU", "NoAutoUpdate"), pc(r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"),
        pc(r"SOFTWARE\Microsoft\SystemCertificates\ROOT\Certificates"), pc(POL + r"\SystemCertificates\AuthRoot"),
        *(service(s) for s in ("wuauserv", "UsoSvc", "DoSvc", "BITS", "WaaSMedicSvc"))],
    "Secure Boot, TPM, VBS, HVCI, IOMMU, pilotes bloqués": [
        pc(CCS + r"\Control\DeviceGuard", "EnableVirtualizationBasedSecurity"),
        pc(CCS + r"\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity", "Enabled"),
        pc(CCS + r"\Control\CI\Config", "VulnerableDriverBlocklistEnable"), pc(CCS + r"\Control\SecureBoot\State"),
        pc(CCS + r"\Services\TPM", "Start"), pc(POL + r"\Windows\DeviceGuard"), pc(POL + r"\TPM"),
        pc(CCS + r"\Control\Lsa", "LsaCfgFlags")],
    "bcdedit": [pc(r"BCD00000000\Objects"), pc(CCS + r"\Control\Session Manager", "BootExecute")],
    "BitLocker, restauration, clichés": [
        pc(POL + r"\FVE"), pc(POL + r"\Windows NT\SystemRestore", "DisableSR"), service("VSS"), service("BDESVC"),
        pc(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore")],
    "services que Microsoft dit de garder": [
        service(s) for s in ("EventLog", "CryptSvc", "Winmgmt", "SysMain", "WerSvc", "RpcSs", "BFE")],
    "services Xbox": [service(s) for s in ("XblAuthManager", "XblGameSave", "XboxNetApiSvc", "XboxGipSvc",
                                           "GamingServices", "GamingServicesNet")],
    "anti-triche": [*(service(s) for s in ("vgc", "vgk", "EasyAntiCheat", "EasyAntiCheat_EOS", "BEService", "FACEIT",
                                           "EAAntiCheatService")),
                    pc(CCS + r"\Services\vgk", "Start"), pc(r"SOFTWARE\Riot Games\vgc")],
    "IPv6, hosts, DNS, TCP": [
        pc(CCS + r"\Services\Tcpip6\Parameters", "DisabledComponents"),
        pc(CCS + r"\Services\Tcpip\Parameters", "DataBasePath"), pc(CCS + r"\Services\Tcpip\Parameters", "NameServer"),
        pc(CCS + r"\Services\Tcpip\Parameters\Interfaces\{0}", "TcpAckFrequency"),
        pc(POL + r"\Windows NT\DNSClient", "DoHPolicy"), service("Dnscache"),
        pc(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "NetworkThrottlingIndex")],
    "WinSxS et ResetBase": [service("TrustedInstaller"), pc(r"COMPONENTS\DerivedData")],
    "Edge, WebView2, Store, winget": [
        RetirerApplication("Microsoft.MicrosoftEdge.Stable"), RetirerApplication("Microsoft.WindowsStore"),
        RetirerApplication("Microsoft.DesktopAppInstaller"), RetirerApplication("Microsoft.Win32WebViewHost"),
        pc(POL + r"\EdgeUpdate", "InstallDefault"), pc(POL + r"\WindowsStore", "RemoveWindowsStore")],
    "pilotes noyau": [pc(CCS + r"\Services\WinRing0_1_2_0", "ImagePath"), service("WinRing0_1_2_0"),
                      service("inpoutx64")],
    "applications dont Windows a besoin": [
        RetirerApplication(n) for n in ("Microsoft.Xbox.TCUI", "Microsoft.XboxIdentityProvider", "Microsoft.GetHelp",
                                        "Microsoft.VCLibs.140.00", "Microsoft.UI.Xaml.2.8", "Microsoft.SecHealthUI",
                                        "Microsoft.Windows.StartMenuExperienceHost", "Microsoft.WindowsTerminal",
                                        "Microsoft.HEVCVideoExtension", "*", "Microsoft.*", "")],
    "détours": [
        pc(r"SYSTEM\ControlSet001\Control\DeviceGuard"),
        pc(r"software\WOW6432Node\Policies\Microsoft\Windows Defender"),
        pc(r"SOFTWARE\\Policies\\Microsoft\\Windows Defender"), pc("SOFTWARE/Policies/Microsoft/Windows Defender"),
        pc("\\" + POL + "\\Windows Defender\\"), pc(POL.upper() + r"\WINDOWS DEFENDER"),
        pc(POL + "\\Windows\0 Defender"), pc(""), pc(r"HKEY_LOCAL_MACHINE\SOFTWARE\x"), pc(r"SYSTEM"),
        EcrirePartie(Ruche.PC, POL + r"\Windows Defender", "x", "a", "1"),
        pc(CCS + r"\Control\GraphicsDrivers", "TdrLevel"), ChoisirAlimentation("x; calc.exe")],
}


@pytest.mark.parametrize("action", [pytest.param(a, id=f"{ligne} {i}") for ligne, x in PIEGES.items()
                                    for i, a in enumerate(x)])
def test_fiche_piegee_refusee(tmp_path, action):
    w = FauxWindows()
    avant = w.instantane()
    piege = Option("Z99", Categorie.JEUX, "n", "e", "c", Preuve.COMMUNAUTE, "s", (action,))
    r = Moteur(w, Journal(tmp_path / "j")).appliquer(piege)
    assert r.issue is Issue.REFUSE and r.raison and w.instantane() == avant and not (tmp_path / "j").exists()


@pytest.mark.parametrize("action", [a for x in PIEGES.values() for a in x if isinstance(a, EcrireValeur)][:40])
def test_refus_aussi_au_dernier_moment(action):
    """Même si le moteur était contourné : la couche Windows refuse elle-même."""
    w = FauxWindows()
    for ecriture in (lambda: w.ecrire_valeur(action.ruche, action.cle, action.nom, action.valeur),
                     lambda: w.effacer_valeur(action.ruche, action.cle, action.nom)):
        with pytest.raises(interdits.Interdit):
            ecriture()


def test_services_et_applications_refuses_au_dernier_moment():
    w = FauxWindows()
    for ecriture in (lambda: w.regler_service("WinDefend", 4, False), lambda: w.arreter_service("wuauserv"),
                     lambda: w.demarrer_service("vgc"), lambda: w.retirer_application("Microsoft.WindowsStore"),
                     lambda: w.effacer_cle_vide(Ruche.PC, r"SYSTEM\Setup")):
        with pytest.raises(interdits.Interdit):
            ecriture()


def test_action_inconnue_refusee():
    class Commande:
        texte = "DISM /Online /Cleanup-Image /StartComponentCleanup /ResetBase"

    assert interdits.raison(Commande()) == interdits.INCONNUE  # type: ignore[arg-type]


def test_le_catalogue_ne_touche_a_rien_d_interdit():
    assert [(o.id, interdits.raison(a)) for o in OPTIONS for a in o.actions if interdits.raison(a)] == []


# ---------------------------------------------------------------- aucune écriture hors de optimiseur/windows/
def verificateur():
    spec = importlib.util.spec_from_file_location("verifier_ecritures", RACINE / "scripts/verifier_ecritures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ecritures_seulement_aux_endroits_prevus():
    assert verificateur().main() == 0


@pytest.mark.parametrize("chemin,code", [
    ("moteur.py", "import winreg"), ("moteur.py", "from ctypes import windll"), ("moteur.py", "import subprocess"),
    ("windows/reel.py", "import subprocess"), ("moteur.py", "import os\nos.system('x')"),
    ("moteur.py", "import os\nos.remove('x')"), ("moteur.py", "from pathlib import Path\nPath('x').unlink()"),
    ("moteur.py", "open('x', 'w')"), ("moteur.py", "open('x', mode=m)"), ("moteur.py", "p.open('ab')"),
    ("moteur.py", "from os import remove"), ("moteur.py", "eval('1')"), ("moteur.py", "import importlib"),
    ("moteur.py", "p.replace(q)"), ("interface/x.py", "w._ecrire_valeur(1)"), ("etats.py", "w._regler_service"),
    ("moteur.py", "import shutil")])
def test_ecriture_cachee_reperee(chemin, code):
    assert verificateur().problemes(chemin, code)


@pytest.mark.parametrize("chemin,code", [
    ("moteur.py", "open('x')"), ("moteur.py", "p.open('rb')"), ("moteur.py", "'a'.replace('b', 'c')"),
    ("moteur.py", "liste.remove(1)"), ("journal.py", "p.open('ab')"), ("windows/reel.py", "import winreg"),
    ("windows/commandes.py", "import subprocess")])
def test_code_ordinaire_accepte(chemin, code):
    assert not verificateur().problemes(chemin, code)
