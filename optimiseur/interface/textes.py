"""Les mots montrés à la place des valeurs du moteur. Aucune décision ne se prend sur un texte."""

from __future__ import annotations

from ..catalogue.fiche import Categorie, Preuve, Relance
from ..essais import Phase
from ..langue import a_traduire
from ..moteur import Issue, Statut
from ..onedrive import Blocage
from ..pc import DEJA_OUVERT, DOSSIER, INCONNU, WINDOWS_10

STATUTS = {Statut.APPLIQUEE: a_traduire("Déjà fait"), Statut.PAS_APPLIQUEE: a_traduire("Pas fait"),
           Statut.EN_PARTIE: a_traduire("Fait en partie"), Statut.SANS_OBJET: a_traduire("Absent de ce PC"),
           Statut.CONDITION: a_traduire("Pas pour ce PC"), Statut.ILLISIBLE: a_traduire("État illisible")}
ISSUES = {Issue.FAIT: a_traduire("Fait"), Issue.DEJA: a_traduire("Déjà fait"),
          Issue.REFUSE: a_traduire("Refusé : rien n'a été modifié"),
          Issue.ECHEC: a_traduire("Échec : l'état d'avant a été remis"),
          Issue.A_VERIFIER: a_traduire("À vérifier : tout n'a pas pu être remis"),
          Issue.STORE: a_traduire("À reprendre dans le Store : Windows n'a plus cette application"),
          Issue.CHANGE: a_traduire("Modifié depuis par Windows ou par vous")}
PREUVES = {Preuve.MICROSOFT: a_traduire("Réglage décrit par Microsoft"),
           Preuve.LIMITEE: a_traduire("Décrit par Microsoft, mais seulement pour les entreprises et les écoles"),
           Preuve.COMMUNAUTE: a_traduire("Réglage connu d'outils libres, pas trouvé chez Microsoft")}
POUR_VOIR = {Relance.PC: a_traduire("Redémarrez le PC pour que tout prenne effet."),
             Relance.SESSION: a_traduire("Fermez puis rouvrez votre session Windows pour que tout prenne effet."),
             Relance.EDGE: a_traduire("Fermez puis rouvrez Edge pour que tout prenne effet.")}
RELANCES = {Relance.AUCUNE: a_traduire("Effet immédiat"),
            Relance.SESSION: a_traduire("Fermez puis rouvrez votre session Windows"),
            Relance.PC: a_traduire("Redémarrez le PC"), Relance.EDGE: a_traduire("Fermez puis rouvrez Edge")}
PAGES = {Categorie.CONFIDENTIALITE: a_traduire("Confidentialité"), Categorie.PUBLICITES: a_traduire("Publicités"),
         Categorie.RECHERCHE: a_traduire("Recherche et Démarrer"), Categorie.IA: a_traduire("IA"),
         Categorie.APPLICATIONS: a_traduire("Applications"), Categorie.ONEDRIVE_EDGE: a_traduire("OneDrive et Edge"),
         Categorie.JEUX: a_traduire("Jeux"), Categorie.SERVICES: a_traduire("Services"),
         Categorie.DEMARRAGE: a_traduire("Démarrage")}
PROFILS = {
    "discret": (a_traduire("Discret"), a_traduire("Moins de données envoyées, moins de publicités.")),
    "joueur": (a_traduire("Joueur"), a_traduire("Réglages de jeu, sans enregistrement en arrière-plan, sans widgets.")),
    "allege": (a_traduire("Allégé"), a_traduire("Les deux à la fois. Regardez aussi la page Applications.")),
}
LECTURE_SEULE = {
    "sans_droits": a_traduire("Le logiciel n'a pas les droits administrateur : il montre l'état du PC sans rien pouvoir "
                              "modifier."),
    "gere": a_traduire("Ce PC est géré par une entreprise ou une école : il est montré en lecture seule."),
    "autre_compte": a_traduire("Le logiciel est ouvert avec un autre compte que votre session : les réglages iraient au "
                               "mauvais utilisateur. Rien ne peut être modifié."),
    INCONNU: a_traduire("Windows n'a pas dit à qui appartient ce PC. Dans le doute, rien ne peut être modifié."),
    DOSSIER: a_traduire("Le dossier de l'historique (ProgramData\\opti) n'est pas sûr : un autre programme l'a créé, ou "
                        "Windows le refuse. Supprimez-le, puis rouvrez opti. D'ici là, rien ne peut être modifié."),
    DEJA_OUVERT: a_traduire("opti est déjà ouvert dans une autre fenêtre ou une autre session. Celle-ci montre l'état du "
                            "PC sans rien modifier."),
    WINDOWS_10: a_traduire("Le nettoyage demande Windows 11. La carte graphique reste réglable."),
}
ESSAIS = {
    Phase.DEPART: a_traduire("Prenez d'abord un instantané du faux PC. opti va essayer chaque réglage, puis tous les "
                             "appliquer. Des applications de Windows seront retirées puis remises."),
    Phase.EN_COURS: a_traduire("L'essai s'est arrêté au milieu. Vous pouvez le recommencer : opti annule d'abord ce qui "
                               "était en cours."),
    Phase.APPLIQUES: a_traduire("Tout est appliqué. Regardez maintenant chaque réglage ci-dessous, puis continuez."),
    Phase.ANNULES: a_traduire("Tout est annulé. opti va comparer ce Windows avec celui du départ."),
    Phase.FINI: a_traduire("C'est fini. Copiez le rapport et collez-le dans la conversation avec Claude."),
}
ESSAIS_BOUTONS = {Phase.DEPART: a_traduire("Commencer les essais"), Phase.EN_COURS: a_traduire("Recommencer"),
                  Phase.APPLIQUES: a_traduire("J'ai fini de regarder : tout annuler"),
                  Phase.ANNULES: a_traduire("Comparer avec le départ"), Phase.FINI: a_traduire("Refaire les essais")}
BLOCAGES = {
    Blocage.REDIRIGE: a_traduire("Des dossiers personnels sont dans OneDrive. Dans les paramètres de OneDrive, arrêtez "
                                 "leur sauvegarde, puis vérifiez que vos fichiers sont revenus."),
    Blocage.EN_LIGNE: a_traduire("Des fichiers sont « en ligne seulement ». Clic droit sur le dossier OneDrive, puis "
                                 "« Toujours conserver sur cet appareil »."),
    Blocage.ILLISIBLE: a_traduire("Une partie de OneDrive n'a pas pu être vérifiée. Dans le doute, c'est non."),
    Blocage.AUTRE_COMPTE: a_traduire("OneDrive sert aussi à un autre compte de ce PC."),
    Blocage.PROFESSIONNEL: a_traduire("OneDrive sert à un compte professionnel ou scolaire."),
}
