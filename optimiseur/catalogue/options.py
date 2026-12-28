"""Les options de la version 1 (SPEC.md §5). Clés vérifiées à leur source le 28/12/2026 ; aucune n'a encore été essayée
dans un vrai Windows (`prouvee` vide partout)."""

from __future__ import annotations

from ..actions import (
    Action,
    ChoisirAlimentation,
    Demarrage,
    EcrirePartie,
    EcrireValeur,
    ReglerService,
    Ruche,
    Valeur,
    nombre,
    texte,
)
from ..windows.base import Constat
from .applications import APPLICATIONS
from .fiche import Categorie, Option, Preuve, Relance

_MS = "https://learn.microsoft.com/en-us/"
CONNEXIONS = _MS + ("windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services")
CSP = _MS + "windows/client-management/mdm/policy-csp-"
EDGE = _MS + "deployedge/microsoft-edge-browser-policies/"
SERVICES = _MS + "windows/iot/iot-enterprise/optimize/services"
DEBLOAT = "https://github.com/Raphire/Win11Debloat"
WINUTIL = "https://github.com/ChrisTitusTech/winutil"
SOPHIA = "https://github.com/farag2/Sophia-Script-for-Windows"

WIN = r"Software\Microsoft\Windows\CurrentVersion"
CDM = WIN + r"\ContentDeliveryManager"
AVANCE = WIN + r"\Explorer\Advanced"
STRATEGIE = r"SOFTWARE\Policies\Microsoft\Windows"
STRATEGIE_EDGE = r"SOFTWARE\Policies\Microsoft\Edge"

RIEN = "Rien de connu."
GRISE = " Windows affichera que ce réglage est géré par votre organisation : c'est normal."


def _moi(cle: str, **valeurs: int | str) -> tuple[Action, ...]:
    return _valeurs(Ruche.UTILISATEUR, cle, valeurs)


def _pc(cle: str, **valeurs: int | str) -> tuple[Action, ...]:
    return _valeurs(Ruche.PC, cle, valeurs)


def _valeurs(ruche: Ruche, cle: str, valeurs: dict[str, int | str]) -> tuple[Action, ...]:
    def valeur(v: int | str) -> Valeur:
        return nombre(v) if isinstance(v, int) else texte(v)
    return tuple(EcrireValeur(ruche, cle, nom, valeur(v)) for nom, v in valeurs.items())


def _abonnements(*numeros: int) -> tuple[Action, ...]:
    return _moi(CDM, **{f"SubscribedContent-{n}Enabled": 0 for n in numeros})


C, M = Categorie, Preuve.MICROSOFT
L, X = Preuve.LIMITEE, Preuve.COMMUNAUTE

_CONFIDENTIALITE = (
    Option("P01", C.CONFIDENTIALITE, "Données de diagnostic au minimum",
           "Windows n'envoie plus que les données de diagnostic obligatoires.",
           "Le programme Windows Insider ne marche plus." + GRISE, M, CSP + "system",
           _pc(STRATEGIE + r"\DataCollection", AllowTelemetry=1), Relance.PC),
    Option("P02", C.CONFIDENTIALITE, "Identifiant publicitaire coupé",
           "Les applications ne peuvent plus vous suivre avec un identifiant commun. Il reste des publicités, moins "
           "ciblées.", RIEN, X, DEBLOAT, _moi(WIN + r"\AdvertisingInfo", Enabled=0), Relance.AUCUNE),
    Option("P03", C.CONFIDENTIALITE, "Pas de contenu personnalisé selon votre usage",
           "Microsoft n'utilise plus vos données de diagnostic pour vous montrer des conseils et des publicités.",
           RIEN, X, DEBLOAT, _moi(WIN + r"\Privacy", TailoredExperiencesWithDiagnosticDataEnabled=0), Relance.AUCUNE),
    Option("P04", C.CONFIDENTIALITE, "Ne pas suivre les applications lancées",
           "Windows ne note plus quelles applications vous ouvrez.",
           "La liste des applications les plus utilisées disparaît du menu Démarrer.", M, CONNEXIONS,
           _moi(AVANCE, Start_TrackProgs=0)),
    Option("P05", C.CONFIDENTIALITE, "Ne pas donner la liste de vos langues aux sites",
           "Les sites web ne peuvent plus lire vos langues dans Windows.",
           "Certains sites peuvent s'afficher en anglais.", M, CONNEXIONS,
           _moi(r"Control Panel\International\User Profile", HttpAcceptLanguageOptOut=1),
           Relance.AUCUNE),
    Option("P06", C.CONFIDENTIALITE, "Reconnaissance vocale en ligne coupée",
           "Votre voix n'est plus envoyée à Microsoft.", "La dictée vocale (Windows + H) ne marche plus.", M,
           CONNEXIONS,
           _moi(r"Software\Microsoft\Speech_OneCore\Settings\OnlineSpeechPrivacy", HasAccepted=0), Relance.AUCUNE),
    Option("P07", C.CONFIDENTIALITE, "Pas d'apprentissage de votre écriture",
           "Windows n'analyse plus ce que vous tapez ou écrivez au stylet pour s'améliorer.",
           "Les suggestions de mots sont moins bonnes.", M, CONNEXIONS,
           _moi(r"Software\Microsoft\InputPersonalization", RestrictImplicitTextCollection=1,
                RestrictImplicitInkCollection=1)),
    Option("P08", C.CONFIDENTIALITE, "Historique d'activité non envoyé",
           "La liste de ce que vous faites sur le PC n'est plus publiée ni envoyée à Microsoft.",
           "Reprendre une activité sur un autre appareil ne marche plus.", M, CONNEXIONS,
           _pc(STRATEGIE + r"\System", PublishUserActivities=0, UploadUserActivities=0)),
    Option("P09", C.CONFIDENTIALITE, "Plus de demandes d'avis",
           "Windows ne vous demande plus votre avis.", RIEN, M, CONNEXIONS,
           _moi(r"Software\Microsoft\Siuf\Rules", NumberOfSIUFInPeriod=0, PeriodInNanoSeconds=0), Relance.AUCUNE),
    Option("P10", C.CONFIDENTIALITE, "Service de télémétrie arrêté",
           "Le service qui rassemble et envoie les données de diagnostic est désactivé.",
           "Le programme Windows Insider et certains rapports de Microsoft peuvent ne plus marcher.", M, SERVICES,
           (ReglerService("DiagTrack", Demarrage.DESACTIVE),), Relance.AUCUNE),
    Option("P11", C.CONFIDENTIALITE, "Ne plus partager les mises à jour avec d'autres PC",
           "Votre PC n'envoie plus de morceaux de mises à jour à d'autres PC. Les mises à jour restent actives.",
           "Téléchargements plus longs si vous avez plusieurs PC chez vous." + GRISE, M, CONNEXIONS,
           _pc(STRATEGIE + r"\DeliveryOptimization", DODownloadMode=99), Relance.AUCUNE),
    Option("P12", C.CONFIDENTIALITE, "Localisation coupée",
           "Aucune application ne peut savoir où se trouve le PC.",
           "La météo locale, le fuseau horaire automatique et « Localiser mon appareil » ne marchent plus." + GRISE, M,
           CONNEXIONS, _pc(STRATEGIE + r"\LocationAndSensors", DisableLocation=1)),
)

_PUBLICITES = (
    Option("A01", C.PUBLICITES, "Pas de suggestions dans le menu Démarrer",
           "Le menu Démarrer ne propose plus d'applications ni de conseils.", RIEN, X, DEBLOAT,
           _moi(CDM, SystemPaneSuggestionsEnabled=0) + _abonnements(338388)
           + _moi(AVANCE, Start_IrisRecommendations=0)),
    Option("A02", C.PUBLICITES, "Pas de suggestions dans Paramètres",
           "L'application Paramètres ne montre plus de contenu suggéré.", RIEN, X, DEBLOAT,
           _abonnements(338393, 353694, 353696), Relance.AUCUNE),
    Option("A03", C.PUBLICITES, "Pas d'astuces de Windows",
           "Windows n'affiche plus d'astuces pendant que vous l'utilisez.", "Moins d'aide si vous débutez.", X, DEBLOAT,
           _abonnements(338389) + _moi(CDM, SoftLandingEnabled=0), Relance.AUCUNE),
    Option("A04", C.PUBLICITES, "Pas d'écran « Terminer la configuration »",
           "Windows n'ouvre plus d'écran de bienvenue ou de configuration après une mise à jour.", RIEN, X, DEBLOAT,
           _abonnements(310093) + _moi(WIN + r"\UserProfileEngagement", ScoobeSystemSettingEnabled=0)),
    Option("A05", C.PUBLICITES, "Pas d'astuces sur l'écran de verrouillage",
           "L'écran de verrouillage ne montre plus de textes ni de liens. L'image reste.", RIEN, X, DEBLOAT,
           _abonnements(338387) + _moi(CDM, RotatingLockScreenOverlayEnabled=0)),
    Option("A06", C.PUBLICITES, "Pas d'applications installées sans vous",
           "Windows n'installe plus tout seul des applications suggérées.", RIEN, X, DEBLOAT,
           _moi(CDM, SilentInstalledAppsEnabled=0, PreInstalledAppsEnabled=0, OemPreInstalledAppsEnabled=0)),
    Option("A07", C.PUBLICITES, "Pas de publicités dans l'Explorateur",
           "L'Explorateur de fichiers n'affiche plus d'annonces, par exemple pour OneDrive.",
           "Peut cacher un avis utile de OneDrive.", X, DEBLOAT, _moi(AVANCE, ShowSyncProviderNotifications=0)),
    Option("A08", C.PUBLICITES, "Pas de notifications de suggestion",
           "Les notifications « Suggestions » de Windows sont coupées.", RIEN, X, DEBLOAT,
           _moi(WIN + r"\Notifications\Settings\Windows.SystemToast.Suggested", Enabled=0)),
    Option("A09", C.PUBLICITES, "Pas de publicités Microsoft 365 dans Paramètres",
           "L'accueil de Paramètres ne propose plus d'abonnement.", RIEN, L, CSP + "experience",
           _pc(STRATEGIE + r"\CloudContent", DisableConsumerAccountStateContent=1)),
    Option("A10", C.PUBLICITES, "Pas de contenus grand public",
           "Windows ne propose plus d'applications ni de contenus sponsorisés.", RIEN, L, CSP + "experience",
           _pc(STRATEGIE + r"\CloudContent", DisableWindowsConsumerFeatures=1)),
)

_RECHERCHE = (
    Option("S01", C.RECHERCHE, "Pas de résultats web dans la recherche",
           "La recherche de Windows ne montre que ce qui est sur votre PC.",
           "Plus de réponses du web depuis le menu Démarrer.", X, DEBLOAT,
           _moi(r"Software\Policies\Microsoft\Windows\Explorer", DisableSearchBoxSuggestions=1)),
    Option("S02", C.RECHERCHE, "Pas d'images du jour dans la recherche",
           "La recherche n'affiche plus d'images ni de contenus du jour.", RIEN, M, CSP + "search",
           _pc(STRATEGIE + r"\Windows Search", EnableDynamicContentInWSB=0)),
    Option("S03", C.RECHERCHE, "Widgets coupés",
           "Les widgets (actualités, météo) sont retirés de la barre des tâches et ne tournent plus.",
           "La météo de la barre des tâches disparaît." + GRISE, M, CSP + "newsandinterests",
           _pc(r"SOFTWARE\Policies\Microsoft\Dsh", AllowNewsAndInterests=0)),
    Option("S04", C.RECHERCHE, "Pas de suggestions du Store dans la recherche",
           "La recherche ne propose plus d'applications à installer.", RIEN, X, DEBLOAT,
           _moi(WIN + r"\SearchSettings", IsStoreSuggestionsEnabled=0)),
    Option("S05", C.RECHERCHE, "Fichiers récents cachés",
           "Les derniers fichiers ouverts n'apparaissent plus dans le menu Démarrer.",
           "Les fichiers récents disparaissent aussi de l'Explorateur.", M, CONNEXIONS,
           _moi(AVANCE, Start_TrackDocs=0)),
)

_IA = (
    Option("I02", C.IA, "Bouton et rappels de Copilot cachés",
           "Le bouton Copilot quitte la barre des tâches et Windows ne vous le propose plus.", RIEN, X, DEBLOAT,
           _moi(AVANCE, ShowCopilotButton=0, ShowCopilotNudges=0)),
    Option("I03", C.IA, "IA de Paint coupée",
           "Les outils d'intelligence artificielle de Paint sont retirés.",
           "Créer une image ou un remplissage avec l'IA n'est plus possible dans Paint.", M, CSP + "windowsai",
           _pc(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Paint", DisableCocreator=1, DisableGenerativeFill=1,
               DisableImageCreator=1), Relance.AUCUNE),
    Option("I04", C.IA, "IA du Bloc-notes coupée",
           "Les outils d'intelligence artificielle du Bloc-notes sont retirés.",
           "Réécrire ou résumer un texte n'est plus possible dans le Bloc-notes.", X, DEBLOAT,
           _pc(r"SOFTWARE\Policies\WindowsNotepad", DisableAIFeatures=1), Relance.AUCUNE),
)

_ONEDRIVE_EDGE = (
    Option("O02", C.ONEDRIVE_EDGE, "OneDrive caché dans l'Explorateur",
           "Le raccourci OneDrive quitte la colonne de gauche. Vos fichiers et la synchronisation ne changent pas.",
           RIEN, X, DEBLOAT, (EcrireValeur(Ruche.UTILISATEUR,
                                           r"Software\Classes\CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}",
                                           "System.IsPinnedToNameSpaceTree", nombre(0)),)),
    Option("E01", C.ONEDRIVE_EDGE, "Edge ne se précharge plus",
           "Edge n'est plus lancé en avance au démarrage de Windows.", "Edge s'ouvre un peu plus lentement." + GRISE, M,
           EDGE + "startupboostenabled", _pc(STRATEGIE_EDGE, StartupBoostEnabled=0), Relance.EDGE),
    Option("E02", C.ONEDRIVE_EDGE, "Edge ne reste plus en arrière-plan",
           "Edge s'arrête vraiment quand vous fermez sa dernière fenêtre.",
           "Les notifications de sites web n'arrivent plus quand Edge est fermé." + GRISE, M,
           EDGE + "backgroundmodeenabled", _pc(STRATEGIE_EDGE, BackgroundModeEnabled=0), Relance.EDGE),
    Option("E03", C.ONEDRIVE_EDGE, "Page d'accueil d'Edge sans actualités",
           "La page des nouveaux onglets n'affiche plus d'articles.", "Rien d'autre de connu." + GRISE, M,
           EDGE + "newtabpagecontentenabled", _pc(STRATEGIE_EDGE, NewTabPageContentEnabled=0), Relance.EDGE),
    Option("E04", C.ONEDRIVE_EDGE, "Edge sans achats, récompenses ni conseils",
           "Edge ne propose plus de bons de réduction, de points Microsoft Rewards ni de conseils.",
           "Ces fonctions disparaissent." + GRISE, M, EDGE + "edgeshoppingassistantenabled",
           _pc(STRATEGIE_EDGE, EdgeShoppingAssistantEnabled=0, ShowMicrosoftRewards=0, ShowRecommendationsEnabled=0),
           Relance.EDGE),
    Option("E05", C.ONEDRIVE_EDGE, "Edge sans barre latérale ni Copilot",
           "La barre latérale et le bouton Copilot d'Edge sont retirés.", "Ces fonctions disparaissent." + GRISE, M,
           EDGE + "hubssidebarenabled",
           _pc(STRATEGIE_EDGE, HubsSidebarEnabled=0, Microsoft365CopilotChatIconEnabled=0), Relance.EDGE),
)

_JEUX = (
    Option("J01", C.JEUX, "Mode Jeu activé",
           "Windows donne la priorité au jeu et repousse certaines tâches. Souvent déjà actif.", RIEN, X, WINUTIL,
           _moi(r"Software\Microsoft\GameBar", AutoGameModeEnabled=1, AllowAutoGameMode=1), Relance.AUCUNE),
    Option("J02", C.JEUX, "Enregistrement des jeux en arrière-plan coupé",
           "Windows n'enregistre plus vos parties en continu.",
           "Les clips et les captures vidéo de la Game Bar ne marchent plus.", X, DEBLOAT,
           _moi(WIN + r"\GameDVR", AppCaptureEnabled=0) + _moi(r"System\GameConfigStore", GameDVR_Enabled=0)),
    Option("J03", C.JEUX, "Optimisations des jeux en fenêtre",
           "Moins de retard à l'image pour les jeux DirectX 10 et 11 affichés dans une fenêtre.",
           "Un jeu peut mal s'afficher : ce réglage se coupe alors jeu par jeu dans Windows.", X,
           "https://support.microsoft.com/en-us/windows/hardware/display-graphics/"
           "optimizations-for-windowed-games-in-windows-11",
           (EcrirePartie(Ruche.UTILISATEUR, r"Software\Microsoft\DirectX\UserGpuPreferences",
                         "DirectXUserGlobalSettings", "SwapEffectUpgradeEnable", "1"),), Relance.AUCUNE),
    Option("J04", C.JEUX, "Précision du pointeur coupée",
           "La souris parcourt toujours la même distance à l'écran, que vous la bougiez vite ou lentement.",
           "La souris paraît différente les premiers jours.", X, DEBLOAT,
           _moi(r"Control Panel\Mouse", MouseSpeed="0", MouseThreshold1="0", MouseThreshold2="0"), Relance.AUCUNE),
    Option("J05", C.JEUX, "Planification du GPU par la carte graphique",
           "La carte graphique gère elle-même sa mémoire et son travail. Demandé par la génération d'images de NVIDIA.",
           "Peut gêner certains jeux ou logiciels de capture, selon la carte et le pilote.", X, SOPHIA,
           _pc(r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", HwSchMode=2), Relance.PC),
    Option("J06", C.JEUX, "Mode d'alimentation « Performances élevées »",
           "Le processeur ralentit moins entre deux efforts.",
           "Plus de bruit, de chaleur et de consommation. Déconseillé sur les processeurs Ryzen X3D.", M,
           _MS + "windows/win32/power/power-policy-settings",
           (ChoisirAlimentation("8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"),), Relance.AUCUNE, (Constat.PC_FIXE,)),
    Option("J07", C.JEUX, "La manette n'ouvre plus la Game Bar",
           "Le bouton central de la manette n'ouvre plus la Game Bar.", "Le raccourci de la manette est perdu.", X,
           DEBLOAT, _moi(r"Software\Microsoft\GameBar", UseNexusForGameBarEnabled=0), Relance.AUCUNE),
)


def _service(numero: str, nom: str, service: str, effet: str, casse: str, demarrage: Demarrage,
             *conditions: Constat) -> Option:
    return Option(numero, C.SERVICES, nom, effet, casse, M, SERVICES, (ReglerService(service, demarrage),),
                  Relance.AUCUNE, conditions)


_SERVICES = (
    _service("V01", "Cartes hors ligne", "MapsBroker", "Le service des cartes téléchargées ne démarre plus tout seul.",
             "Les cartes hors ligne se mettent à jour moins souvent.", Demarrage.MANUEL),
    _service("V02", "Mode démonstration des magasins", "RetailDemo",
             "Le mode prévu pour les PC exposés en magasin est désactivé.", RIEN, Demarrage.DESACTIVE),
    _service("V03", "Télécopie", "Fax", "Le service de télécopie est désactivé.",
             "Envoyer ou recevoir une télécopie n'est plus possible.", Demarrage.DESACTIVE, Constat.SANS_FAX),
    _service("V04", "Partage Windows Media", "WMPNetworkSvc",
             "Votre musique et vos vidéos ne sont plus partagées sur le réseau par Windows Media.",
             "Une télévision ou une console ne verra plus ces fichiers.", Demarrage.DESACTIVE),
    _service("V05", "Impression", "Spooler", "Le service d'impression est désactivé.",
             "Plus aucune impression, même « Imprimer en PDF ».", Demarrage.DESACTIVE, Constat.SANS_IMPRIMANTE),
    _service("V06", "Indexation des fichiers", "WSearch", "Windows ne prépare plus la recherche en arrière-plan.",
             "La recherche de fichiers devient lente.", Demarrage.MANUEL),
)

# Pas encore ici : I05 à I07 (Recall, Click to Do) attendent la version 1.1 ; I01 (Copilot) est avec les applications ;
# D01/O01 (démarrage), O03 (désinstaller OneDrive), E06 (Edge) et le nettoyage ont leur propre écran.
OPTIONS: tuple[Option, ...] = (_CONFIDENTIALITE + _PUBLICITES + _RECHERCHE + _IA + _ONEDRIVE_EDGE + _JEUX + _SERVICES
                               + APPLICATIONS)


def par_id(numero: str) -> Option:
    return next(o for o in OPTIONS if o.id == numero)
