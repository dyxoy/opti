# Essayer opti dans un faux PC

Un faux PC (machine virtuelle) est un Windows complet dans une fenêtre. Ce qui s'y passe ne touche pas le vrai PC, et un clic le ramène à l'état d'avant.

**Règle de sécurité** : la version d'essai ne modifie Windows que si elle reconnaît un faux PC. Ouverte sur un vrai PC, elle montre un PC imaginaire.

Le guide vient du manuel de VirtualBox et de la page de Microsoft sur les [exigences de Windows 11](https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements). Je n'ai pas pu le suivre moi-même : un nom de bouton peut différer.

## 1. Préparer (une seule fois)
Il faut environ 80 Go libres et 16 Go de mémoire.

1. Installer **VirtualBox** : https://www.virtualbox.org/wiki/Downloads (« Windows hosts »). Il marche avec toutes les éditions de Windows. Il ajoute ses propres pilotes au vrai PC ; si un jeu ou un anti-triche s'en plaint, le désinstaller les retire.
2. Télécharger **l'image ISO de Windows 11** (64 bits, x64) : https://www.microsoft.com/software-download/windows11

## 2. Créer le faux PC
Dans VirtualBox, **New** (Nouvelle) :

| Réglage | Choix |
|---|---|
| Name | `opti-essai` |
| ISO Image | le fichier téléchargé |
| Edition | **Windows 11 Home** (Famille) |
| Unattended installation | coché |
| User Name / Password | ce que tu veux ; rien de personnel |
| Product Key | vide |
| Install Guest Additions | coché (sert à glisser un fichier dans le faux PC) |
| Base Memory | 8192 Mo |
| Processors | 4 |
| Disk Size | 80 Go |
| Use EFI | coché |

Avant de le démarrer, dans **Settings → System** : **TPM Version** 2.0 et **Secure Boot** coché.

Puis **Start**. L'installation dure de 20 à 60 minutes, presque sans rien demander. Si elle s'arrête sur une erreur de clé ou de licence, recommencer sans « Unattended installation » et choisir « Je n'ai pas de clé de produit ». Windows non activé suffit pour les essais.

## 3. Prendre l'instantané
Quand le bureau de Windows est là, **laisser Windows Update finir**, redémarrer, puis dans la fenêtre du faux PC : **Machine → Take Snapshot**, nom `propre`.

Pour y revenir : éteindre le faux PC, puis dans VirtualBox **Snapshots → `propre` → Restore**.

## 4. Mettre opti dedans
1. Sur le vrai PC, connecté à GitHub : [version-essai](https://github.com/dyxoy/opti/actions/workflows/version-essai.yml), ouvrir la ligne la plus récente avec une coche verte, puis en bas, **Artifacts → `opti-essai`**. Un fichier de 50 Mo environ se télécharge ; GitHub le garde 30 jours.
2. Menu **Devices → Drag and Drop → Host to Guest**, puis glisser `opti-essai.zip` sur le bureau du faux PC.
3. Clic droit → **Extraire tout**, puis ouvrir `opti\opti.exe`.
4. Windows prévient que l'éditeur est inconnu, car le programme n'est pas signé : « Informations complémentaires », puis « Exécuter quand même ».

En haut, le bandeau doit dire « Version d'essai ». S'il dit « Démonstration », le faux PC n'a pas été reconnu : rien ne sera modifié. Envoyer une capture d'écran.

## 5. Lancer les essais
Menu **Essais du faux PC** :

1. **Commencer les essais** : opti essaie chaque réglage un par un, puis les applique tous. Quelques minutes.
2. **Redémarrer** le faux PC, rouvrir opti, revenir sur la page. Regarder chaque réglage de la liste et répondre « Je le vois » ou « Non ». Dans le doute, ne pas répondre.
3. **J'ai fini de regarder : tout annuler**, puis redémarrer et rouvrir opti.
4. **Comparer avec le départ**, puis **Copier le rapport** et le coller dans la conversation avec Claude. Si le copier-coller ne sort pas du faux PC, une capture d'écran suffit.

Le rapport ne contient ni nom de compte ni nom de PC. Il décide quels réglages seront gardés dans la version publique.

## Ensuite
Revenir à l'instantané `propre`, puis refaire la même chose avec **Windows 11 Pro**. Viendront après : OneDrive avec un compte d'essai, la santé de Windows après « tout appliquer » et l'installation (SPEC.md §11, étapes 11 à 14).
