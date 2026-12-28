"""Les applications que la personne peut retirer de son compte (SPEC.md §5.6). Noms des paquets : Win11Debloat.

Toujours irréversible : l'application peut revenir, pas ses données. Jamais dans un profil."""

from __future__ import annotations

from ..actions import RetirerApplication
from ..windows.base import Constat
from .fiche import Categorie, Option, Preuve, Relance

SOURCE = "https://github.com/Raphire/Win11Debloat"
EFFET = "L'application est retirée de votre compte Windows."
SANS_PERTE = "Les réglages de l'application sont perdus."
SAUVEGARDE = "Tout ce qui n'existe que dans cette application est perdu. Sauvegardez d'abord."

# (paquet, nom affiché, ce qu'on perd)
_PEU_DE_RISQUE = (
    ("Microsoft.BingNews", "Actualités", SANS_PERTE),
    ("Microsoft.BingWeather", "Météo", SANS_PERTE),
    ("Microsoft.MicrosoftSolitaireCollection", "Solitaire", "Les scores non liés à un compte sont perdus."),
    ("Microsoft.WindowsFeedbackHub", "Hub de commentaires", "Envoyer un avis à Microsoft n'est plus possible."),
    ("Microsoft.Getstarted", "Astuces", SANS_PERTE),
    ("Microsoft.WindowsMaps", "Cartes", "Les cartes téléchargées et les lieux enregistrés sont perdus."),
    ("Microsoft.Windows.DevHome", "Dev Home", SANS_PERTE),
    ("Microsoft.PowerAutomateDesktop", "Power Automate", "Vos automatisations ne se lancent plus."),
    ("Microsoft.Microsoft3DViewer", "Visionneuse 3D", SANS_PERTE),
    ("Microsoft.MSPaint", "Paint 3D", SAUVEGARDE),
    ("Microsoft.MixedReality.Portal", "Portail de réalité mixte", "Les casques de ce type ne marchent plus."),
    ("Microsoft.SkypeApp", "Skype", SANS_PERTE),
    ("Microsoft.People", "Contacts", SANS_PERTE),
    ("king.com.CandyCrushSaga", "Candy Crush Saga", "La partie en cours peut être perdue."),
    ("king.com.CandyCrushSodaSaga", "Candy Crush Soda Saga", "La partie en cours peut être perdue."),
    ("Microsoft.Copilot", "Copilot", "La touche Copilot du clavier n'a plus d'effet."),
)
_AVEC_DONNEES = (
    ("Microsoft.MicrosoftStickyNotes", "Pense-bêtes", SAUVEGARDE),
    ("Microsoft.WindowsSoundRecorder", "Enregistreur vocal", SAUVEGARDE),
    ("Microsoft.OutlookForWindows", "Outlook", SAUVEGARDE),
    ("Microsoft.Office.OneNote", "OneNote", SAUVEGARDE),
    ("Microsoft.Todos", "To Do", SAUVEGARDE),
    ("Clipchamp.Clipchamp", "Clipchamp", SAUVEGARDE),
    ("5319275A.WhatsAppDesktop", "WhatsApp", SAUVEGARDE),
)
_UTILES = (
    ("MSTeams", "Teams", "Les appels et les réunions Teams ne s'ouvrent plus sur ce PC."),
    ("Microsoft.YourPhone", "Mobile connecté", "Le lien entre votre téléphone et le PC est coupé."),
    ("MicrosoftCorporationII.QuickAssist", "Assistance rapide", "Se faire aider à distance avec cet outil n'est plus "
                                                                "possible."),
    ("Microsoft.MicrosoftOfficeHub", "Microsoft 365", "L'accueil de Word, Excel et PowerPoint disparaît."),
    ("Microsoft.Windows.Photos", "Photos", "Vos photos restent, mais il faudra une autre application."),
    ("Microsoft.Paint", "Paint", "Il faudra une autre application pour dessiner ou recadrer."),
    ("Microsoft.WindowsNotepad", "Bloc-notes", "Les onglets jamais enregistrés sont perdus. Il faudra une autre "
                                               "application pour ouvrir les fichiers texte."),
    ("Microsoft.WindowsCalculator", "Calculatrice", "La touche Calculatrice du clavier n'a plus d'effet."),
    ("Microsoft.ScreenSketch", "Capture d'écran", "Le raccourci Windows + Maj + S ne marche plus."),
    ("Microsoft.WindowsCamera", "Caméra", "Vos photos et vidéos restent dans le dossier Images."),
)
_JEUX = (
    ("Microsoft.GamingApp", "Application Xbox (Game Pass)",
     "Les jeux du Game Pass ne peuvent plus être installés, mis à jour ni, pour certains, lancés."),
    ("Microsoft.XboxGamingOverlay", "Game Bar",
     "Plus de clips, de captures ni de discussion dans les jeux. Un message peut s'afficher au lancement d'un jeu.",
     Constat.SANS_X3D_DOUBLE),
)
_ENFANTS = (
    ("MicrosoftCorporationII.MicrosoftFamily", "Microsoft Family", "Le contrôle parental n'a plus d'écran sur ce PC.",
     Constat.SANS_COMPTE_ENFANT),
)
GROUPES = {"peu_de_risque": _PEU_DE_RISQUE, "avec_donnees": _AVEC_DONNEES, "utiles": _UTILES, "jeux": _JEUX,
           "enfants": _ENFANTS}


def _options() -> tuple[Option, ...]:
    lignes = [x for groupe in GROUPES.values() for x in groupe]
    return tuple(Option(f"R{i:02d}", Categorie.APPLICATIONS, nom, EFFET, perte, Preuve.COMMUNAUTE, SOURCE,
                        (RetirerApplication(paquet),), Relance.AUCUNE, tuple(conditions))
                 for i, (paquet, nom, perte, *conditions) in enumerate(lignes, 1))


APPLICATIONS = _options()
