"""La fenêtre d'opti (SPEC.md §3). Rien n'est coché au départ, rien ne part sans le résumé."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from gpu_tuner.interface.accueil import charger_polices, taille_initiale, theme
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCloseEvent, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__, demarrage, nettoyage, onedrive
from ..actions import RetirerApplication
from ..catalogue.fiche import Categorie, Option, Relance
from ..catalogue.options import RIEN
from ..catalogue.profils import PROFILS
from ..essais import VISIBLES, Avis, Phase
from ..journal import Changement
from ..langue import taille, tr, trn
from ..moteur import Issue, Resultat, Statut
from ..pc import PC
from ..windows.base import ErreurWindows
from ..windows.bilan import Bilan
from . import textes
from .onglet_gpu import OngletGpu
from .outils import STYLE, Liens, Travail, bouton, cadre, label, page, vider

ACCUEIL, NETTOYAGE, CARTE, HISTORIQUE, RESUME = "accueil", "nettoyage", "carte", "historique", "resume"
ESSAIS = "essais"  # faux PC seulement


class LigneOption(QFrame):
    def __init__(self, option: Option, change: Callable[[], None]) -> None:
        super().__init__()
        self.option, self.statut = option, Statut.ILLISIBLE
        self.setObjectName("ligne")
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 12, 18, 12)
        v.setSpacing(6)
        haut = QHBoxLayout()
        self.case = QCheckBox()
        self.case.setAccessibleName(tr(option.nom))
        self.case.toggled.connect(change)
        self.etat = label("", "pas_fait", retour=False)
        self.b_detail = bouton(tr("Détails"), "lien")
        self.b_detail.clicked.connect(self._detail)
        haut.addWidget(self.case)
        haut.addWidget(label(tr(option.nom), "nom_option"), 1)
        haut.addWidget(self.etat)
        haut.addWidget(self.b_detail)
        v.addLayout(haut)
        self.effet = label(tr(option.effet))
        v.addWidget(self.effet)
        self.casse = label(tr("Ce que ça peut casser : {texte}", texte=tr(option.casse)),
                           "discret" if option.casse == RIEN else "alerte")
        v.addWidget(self.casse)
        if not option.reversible:
            v.addWidget(label(tr("L'application peut revenir, pas ses données."), "rouge"))
        self.detail = QWidget()
        d = QVBoxLayout(self.detail)
        d.setContentsMargins(0, 0, 0, 0)
        for t in (tr("Réversible : « Annuler » remet l'état d'avant.") if option.reversible
                  else tr("Pas entièrement réversible."),
                  tr(textes.RELANCES[option.relance]), tr(textes.PREUVES[option.preuve])):
            d.addWidget(label("· " + t, "discret"))
        source = bouton(tr("Voir la source"), "lien")
        source.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(option.source)))
        d.addWidget(source, 0, Qt.AlignmentFlag.AlignLeft)
        self.detail.hide()
        v.addWidget(self.detail)

    def _detail(self) -> None:
        self.detail.setVisible(self.detail.isHidden())

    def montrer(self, statut: Statut, modifiable: bool) -> None:
        self.statut = statut
        self.etat.setText(tr(textes.STATUTS[statut]))
        self.etat.setObjectName("fait" if statut is Statut.APPLIQUEE else "pas_fait")
        self.etat.style().unpolish(self.etat)
        self.etat.style().polish(self.etat)
        possible = modifiable and statut in (Statut.PAS_APPLIQUEE, Statut.EN_PARTIE)
        self.case.setEnabled(possible)
        if not possible:
            self.case.setChecked(False)


class Fenetre(QMainWindow):
    def __init__(self, pc: PC, confirmer: Callable[[str, str, str], bool] | None = None) -> None:
        super().__init__()
        self.pc = pc
        self.confirmer = confirmer or self._confirmer
        self.bilan = Bilan()
        self.lignes: dict[str, LigneOption] = {}
        self.pages: dict[str, int] = {}
        self.nettoyages: dict[str, nettoyage.Bilan] = {}
        self.travail: Travail | None = None
        self.a_fermer = False
        self.suspens_montres = False
        self.liens = Liens()
        self.setWindowTitle("opti")
        self.setStyleSheet(theme(charger_polices()) + STYLE)
        self.resize(*taille_initiale())
        self._construire()
        self.relire()

    @property
    def modifiable(self) -> bool:
        return self.pc.lecture_seule is None

    # ---------------------------------------------------------------- construction
    def _construire(self) -> None:
        central = QWidget()
        central.setObjectName("fond")
        tout = QVBoxLayout(central)
        tout.setContentsMargins(0, 0, 0, 0)
        tout.setSpacing(0)
        bandeaux = [tr("Démonstration sur un PC imaginaire : rien n'est modifié sur le vôtre.")] * self.pc.demonstration
        bandeaux += [tr(textes.LECTURE_SEULE[self.pc.lecture_seule])] if self.pc.lecture_seule else []
        if self.pc.essai and not self.pc.demonstration:
            bandeaux.append(tr("Version d'essai : ces réglages n'ont pas encore été prouvés un par un sous Windows 11."))
        for texte in bandeaux:
            f, v = cadre("bandeau")
            v.setContentsMargins(18, 7, 18, 7)
            v.addWidget(label(texte))
            tout.addWidget(f)

        milieu = QHBoxLayout()
        milieu.setSpacing(0)
        self.menu = QListWidget()
        self.menu.setObjectName("menu")
        self.menu.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pile = QStackedWidget()
        milieu.addWidget(self.menu)
        milieu.addWidget(self.pile, 1)
        tout.addLayout(milieu, 1)

        self._ajouter(ACCUEIL, tr("Mon PC"), self._page_accueil())
        for c in (Categorie.CONFIDENTIALITE, Categorie.PUBLICITES, Categorie.RECHERCHE, Categorie.IA,
                  Categorie.APPLICATIONS, Categorie.ONEDRIVE_EDGE, Categorie.JEUX, Categorie.SERVICES):
            self._ajouter(c.value, tr(textes.PAGES[c]), self._page_options(c))
        zone, self.v_demarrage = page()
        self._ajouter(Categorie.DEMARRAGE.value, tr(textes.PAGES[Categorie.DEMARRAGE]), zone)
        zone, self.v_nettoyage = page()
        self._ajouter(NETTOYAGE, tr("Nettoyage du disque"), zone)
        self.gpu = OngletGpu(self.pc.dossier_demo)
        self._ajouter(CARTE, tr("Carte graphique"), self.gpu)
        zone, self.v_historique = page()
        self._ajouter(HISTORIQUE, tr("Historique"), zone)
        if self.pc.essais is not None:
            zone, self.v_essais = page()
            self._ajouter(ESSAIS, tr("Essais du faux PC"), zone)
        self.zone_resume, self.v_resume = page()
        self.pages[RESUME] = self.pile.addWidget(self.zone_resume)  # pas dans le menu
        self.menu.currentRowChanged.connect(self._changer_page)

        self.barre = QFrame()
        self.barre.setObjectName("barre_bas")
        h = QHBoxLayout(self.barre)
        h.setContentsMargins(24, 10, 24, 10)
        self.compte = label("", "info")
        self.b_aucun = bouton(tr("Tout décocher"))
        self.b_aucun.clicked.connect(lambda: self.cocher(()))
        self.b_resume = bouton(tr("Voir le résumé"), "principal")
        self.b_resume.clicked.connect(self.montrer_resume)
        h.addWidget(self.compte, 1)
        h.addWidget(self.b_aucun)
        h.addWidget(self.b_resume)
        self.progres = QProgressBar()
        self.progres.setRange(0, 0)
        self.progres.setTextVisible(False)
        self.progres.setMaximumHeight(4)
        tout.addWidget(self.progres)
        tout.addWidget(self.barre)
        self.setCentralWidget(central)
        self.menu.ensurePolished()  # dans la fenêtre d'abord : la largeur dépend de la police du thème
        self.menu.setFixedWidth(self.menu.sizeHintForColumn(0) + 6)
        self.menu.setCurrentRow(0)
        self._compter()

    def _ajouter(self, cle: str, nom: str, w: QWidget) -> None:
        self.pages[cle] = self.pile.addWidget(w)
        self.menu.addItem(nom)

    def _page_accueil(self) -> QScrollArea:
        zone, v = page()
        v.addWidget(label(tr("Mon PC"), "titre_page"))
        f = QFrame()
        f.setObjectName("panneau")
        self.grille = QGridLayout(f)
        self.grille.setContentsMargins(22, 18, 22, 18)
        self.grille.setHorizontalSpacing(28)
        self.grille.setVerticalSpacing(8)
        self.grille.setColumnStretch(1, 1)
        v.addWidget(f)
        v.addSpacing(8)
        v.addWidget(label(tr("Par où commencer ?"), "question"))
        v.addWidget(label(tr("Un profil coche des réglages pour vous. Rien n'est appliqué avant le résumé, et tout ce "
                             "qu'il coche peut être annulé."), "discret"))
        self.b_profils = {}
        for cle, (nom, texte) in textes.PROFILS.items():
            c, cv = cadre("profil")
            rangee, mots = QHBoxLayout(), QVBoxLayout()
            mots.addWidget(label(tr(nom), "nom_option"))
            mots.addWidget(label(tr(texte)))
            b = bouton(tr("Cocher ces réglages"))
            b.clicked.connect(lambda _=False, p=cle: self.choisir_profil(p))
            self.b_profils[cle] = b
            rangee.addLayout(mots, 1)
            rangee.addWidget(b)
            cv.addLayout(rangee)
            v.addWidget(c)
        return zone

    def _page_options(self, c: Categorie) -> QScrollArea:
        zone, v = page()
        v.addWidget(label(tr(textes.PAGES[c]), "titre_page"))
        if c is Categorie.APPLICATIONS:
            v.addWidget(label(tr("Une application retirée peut se réinstaller depuis le Store. Ce qu'elle contenait est "
                                 "perdu. Windows peut aussi la remettre après une grande mise à jour."), "alerte"))
        for o in self.pc.options():
            if o.categorie is c:
                self.lignes[o.id] = LigneOption(o, self._compter)
                v.addWidget(self.lignes[o.id])
        if c is Categorie.ONEDRIVE_EDGE:
            self.cadre_onedrive, self.v_onedrive = cadre()
            v.addWidget(self.cadre_onedrive)
            self._montrer_onedrive(None)
        return zone

    # ---------------------------------------------------------------- lire le PC
    def travailler(self, action: Callable[[], Any], suite: Callable[[Any], None],
                   echec: Callable[[], None] | None = None) -> bool:
        """Lance ``action`` hors de la fenêtre, puis ``suite`` avec son résultat. Jamais pendant une recherche sur la
        carte graphique : ses mesures seraient faussées."""
        if self.travail is not None:
            return False
        if self.gpu.en_cours():
            self.informer(tr("Recherche en cours"), tr("opti attend la fin du réglage de la carte graphique : changer "
                                                       "Windows maintenant fausserait ses mesures."))
            return False
        self.travail = t = Travail()
        self.progres.show()
        self._activer(False)

        def fini(resultat: Any, erreur: Exception | None) -> None:
            t.fil.join()
            self.travail = None
            self.progres.hide()
            self._activer(True)
            if self.a_fermer:
                self.a_fermer = False
                self.close()
            elif erreur is not None:
                if echec is not None:
                    echec()
                self.informer(tr("Windows n'a pas répondu comme prévu"), str(erreur))
            else:
                suite(resultat)

        t.fini.connect(fini)
        t.lancer(action)
        return True

    def _activer(self, oui: bool) -> None:
        """La carte graphique attend aussi : une recherche mesurée pendant que Windows change serait faussée."""
        for i in range(self.pile.count()):
            self.pile.widget(i).setEnabled(oui)
        self.barre.setEnabled(oui)
        if oui:
            self._ouvrir_carte()

    def _ouvrir_carte(self) -> None:
        if self.travail is None and self.pile.currentWidget() is self.gpu:
            self.gpu.ouvrir()

    def relire(self, suite: Callable[[], None] | None = None) -> None:
        def lire() -> tuple[Any, ...]:
            relire = getattr(self.pc.windows, "relire", None)  # la liste des applications est gardée entre deux lectures
            if relire is not None:
                relire()
            try:
                programmes = demarrage.lister(self.pc.windows)
            except ErreurWindows:  # le reste du PC est montré quand même
                programmes = None
            historique = self.pc.moteur.historique()
            return (self.pc.lire_bilan(), {i: self.pc.moteur.statut(x.option) for i, x in self.lignes.items()},
                    programmes, self.pc.moteur.actifs(historique), historique.abime)

        def montrer(lu: tuple[Any, ...]) -> None:
            self.bilan, statuts, programmes, actifs, abime = lu
            for i, s in statuts.items():
                self.lignes[i].montrer(s, self.modifiable)
            self._montrer_bilan()
            self._montrer_demarrage(programmes, {x.option for x in actifs})
            self._montrer_historique(actifs, abime)
            self._montrer_nettoyage()
            self._montrer_essais()
            self._compter()
            if suite is not None:
                suite()
            self._proposer_la_reprise(actifs, abime)

        self.travailler(lire, montrer)

    def _proposer_la_reprise(self, actifs: list[Changement], abime: bool) -> None:
        """Une fois, à l'ouverture (SPEC.md §7.2, règle 4)."""
        if self.suspens_montres or not self.modifiable:
            return
        self.suspens_montres = True
        coupes = [x.option for x in reversed(actifs) if not x.termine]
        if coupes and self.confirmer(
                tr("Changement interrompu"),
                tr("Ces changements ont commencé et ne sont pas arrivés au bout, par exemple après une coupure de "
                   "courant :\n{liste}\n\nRemettre l'état d'avant opti ?", liste="\n".join(map(self._nom, coupes))),
                tr("Remettre l'état d'avant")):
            self.annuler(coupes)
        elif coupes or abime:
            self.aller(HISTORIQUE)

    def _montrer_bilan(self) -> None:
        vider(self.grille)
        b, inconnu = self.bilan, tr("inconnu")
        oui_non = {True: tr("Oui"), False: tr("Non"), None: inconnu}
        ecran, alerte = inconnu, ""
        if b.ecran_hz:
            ecran = tr("{n} Hz", n=b.ecran_hz)
            if b.ecran_hz_max and b.ecran_hz_max > b.ecran_hz + 1:
                alerte = tr("Votre écran peut aller jusqu'à {n} Hz.", n=b.ecran_hz_max)
        disque = (tr("{libre} libres sur {total}", libre=taille(b.disque_libre), total=taille(b.disque_total))
                  if b.disque_libre is not None and b.disque_total else inconnu)
        lignes = [(tr("Windows"), b.windows or inconnu), (tr("Processeur"), b.processeur or inconnu),
                  (tr("Carte graphique"), "\n".join(b.cartes or (inconnu,))),
                  (tr("Mémoire"), taille(b.memoire) if b.memoire else inconnu), (tr("Écran"), ecran),
                  (tr("Disque de Windows"), disque), (tr("Secure Boot"), oui_non[b.secure_boot]),
                  (tr("TPM 2.0"), oui_non[b.tpm2]), (tr("Intégrité de la mémoire"), oui_non[b.integrite_memoire])]
        n = 0
        for nom, valeur in lignes:
            self.grille.addWidget(label(nom, "effet_nom", retour=False), n, 0, Qt.AlignmentFlag.AlignTop)
            self.grille.addWidget(label(valeur, "effet"), n, 1)
            n += 1
            if nom == tr("Écran") and alerte:
                self.grille.addWidget(label(alerte, "alerte"), n, 1)
                b_ecran = bouton(tr("Régler l'écran"), "lien")
                b_ecran.clicked.connect(lambda: self.pc.ouvrir_page("ecran"))
                self.grille.addWidget(b_ecran, n + 1, 1, Qt.AlignmentFlag.AlignLeft)
                n += 2
        self.grille.addWidget(label(tr("Secure Boot, TPM et intégrité de la mémoire protègent le PC, et des anti-triche "
                                       "les demandent. opti ne les modifie jamais."), "discret"), n, 0, 1, 2)

    # ---------------------------------------------------------------- choisir
    def choisies(self) -> list[Option]:
        return [x.option for x in self.lignes.values() if x.case.isChecked()]

    def cocher(self, numeros: tuple[str, ...]) -> None:
        for i, x in self.lignes.items():
            x.case.setChecked(i in numeros and x.case.isEnabled())

    def choisir_profil(self, nom: str) -> None:
        self.cocher(PROFILS[nom])
        self.montrer_resume()

    def _compter(self) -> None:
        if not hasattr(self, "b_resume"):
            return
        n = len(self.choisies())
        self.compte.setText(trn("{n} changement choisi", "{n} changements choisis", n) if n
                            else tr("Aucun changement choisi"))
        self.b_resume.setEnabled(n > 0)
        self.b_aucun.setEnabled(n > 0)

    def _changer_page(self, rang: int) -> None:
        self.pile.setCurrentIndex(rang)
        self.barre.setVisible(rang not in [self.pages.get(c) for c in (
            CARTE, NETTOYAGE, HISTORIQUE, ESSAIS, Categorie.DEMARRAGE.value)])
        self._ouvrir_carte()

    def aller(self, cle: str) -> None:
        if cle == RESUME:
            self.menu.blockSignals(True)
            self.menu.setCurrentRow(-1)
            self.menu.blockSignals(False)
            self.pile.setCurrentIndex(self.pages[RESUME])
            self.barre.hide()
        else:
            self.menu.setCurrentRow(self.pages[cle])

    # ---------------------------------------------------------------- résumé, puis appliquer
    def montrer_resume(self) -> None:
        options = self.choisies()
        vider(self.v_resume)
        self.v_resume.addWidget(label(tr("Résumé"), "titre_page"))
        if not options:
            self.v_resume.addWidget(label(tr("Rien à changer : ces réglages sont déjà faits, ou n'existent pas sur ce "
                                             "PC.")))
        pertes = [o for o in options if not o.reversible]
        self.accord = QCheckBox(tr("J'ai compris : ce que contiennent ces applications sera perdu."))
        self.accord.setVisible(False)
        if pertes:
            f, v = cadre("danger")
            v.addWidget(label(tr("Ne s'annule pas entièrement"), "rouge"))
            for o in pertes:
                v.addWidget(label(tr("Retirer {nom}", nom=tr(o.nom)), "nom_option"))
                v.addWidget(label(tr(o.casse)))
            v.addWidget(self.accord)
            self.accord.setVisible(True)
            self.v_resume.addWidget(f)
        for o in options:
            if o.reversible:
                f, v = cadre()
                v.addWidget(label(tr(o.nom), "nom_option"))
                v.addWidget(label(tr(o.effet)))
                v.addWidget(label(tr("Ce que ça peut casser : {texte}", texte=tr(o.casse)), "alerte"))
                self.v_resume.addWidget(f)
        h = QHBoxLayout()
        retour = bouton(tr("Revenir"))
        retour.clicked.connect(lambda: self.aller(ACCUEIL))
        self.b_appliquer = bouton(tr("Appliquer"), "principal")
        self.b_appliquer.setEnabled(bool(options) and not pertes)
        self.accord.toggled.connect(self.b_appliquer.setEnabled)
        self.b_appliquer.clicked.connect(lambda: self.appliquer(options))
        h.addWidget(retour)
        h.addStretch(1)
        h.addWidget(self.b_appliquer)
        self.v_resume.addLayout(h)
        self.aller(RESUME)

    def appliquer(self, options: list[Option]) -> None:
        if not self.modifiable:
            return
        self.travailler(lambda: [self.pc.moteur.appliquer(o) for o in options],
                        lambda r: self._montrer_resultats(options, r))

    def _montrer_resultats(self, options: list[Option], resultats: list[Resultat]) -> None:
        vider(self.v_resume)
        self.v_resume.addWidget(label(tr("Résultat"), "titre_page"))
        for relance in (Relance.PC, Relance.SESSION, Relance.EDGE):
            if any(r.issue is Issue.FAIT and o.relance is relance for o, r in zip(options, resultats, strict=True)):
                self.v_resume.addWidget(label(tr(textes.POUR_VOIR[relance]), "alerte"))
                break
        for o, r in zip(options, resultats, strict=True):
            self._ligne_resultat(self.v_resume, tr(o.nom), r)
        h = QHBoxLayout()
        b = bouton(tr("Voir l'historique"))
        b.clicked.connect(lambda: self.aller(HISTORIQUE))
        fin = bouton(tr("Terminé"), "principal")
        fin.clicked.connect(lambda: self.aller(ACCUEIL))
        h.addWidget(b)
        h.addStretch(1)
        h.addWidget(fin)
        self.v_resume.addLayout(h)
        self.cocher(())
        self.relire()

    def _ligne_resultat(self, v: QVBoxLayout, nom: str, r: Resultat) -> None:
        f, c = cadre()
        c.addWidget(label(nom, "nom_option"))
        c.addWidget(label(tr(textes.ISSUES[r.issue]), "fait" if r.ok else "rouge"))
        if r.raison and not r.ok:
            c.addWidget(label(r.raison, "discret"))
        v.addWidget(f)

    # ---------------------------------------------------------------- historique
    def _nom(self, numero: str) -> str:
        ligne = self.lignes.get(numero)
        if ligne is not None:
            return tr(ligne.option.nom)
        return numero.rsplit(":", 1)[-1].removesuffix(".lnk")

    def _montrer_historique(self, actifs: list[Changement], abime: bool = False) -> None:
        v = self.v_historique
        vider(v)
        v.addWidget(label(tr("Historique"), "titre_page"))
        if abime:
            f, c = cadre("danger")
            c.addWidget(label(tr("L'historique est abîmé"), "rouge"))
            c.addWidget(label(tr("Une partie de son fichier est illisible : un changement manque peut-être ci-dessous. opti "
                                 "n'applique plus rien tant que ce n'est pas réglé. Annulez d'abord ce qui peut l'être, puis "
                                 "réparez.")))
            self.b_reparer = bouton(tr("Réparer l'historique"))
            self.b_reparer.setEnabled(self.modifiable)
            self.b_reparer.clicked.connect(self.reparer)
            c.addWidget(self.b_reparer, 0, Qt.AlignmentFlag.AlignLeft)
            v.addWidget(f)
        if not actifs:
            v.addWidget(label(tr("Aucun changement à annuler. Tout ce que vous appliquerez apparaîtra ici."), "discret"))
            return
        self.b_tout_annuler = bouton(tr("Tout annuler"), "principal")
        self.b_tout_annuler.setEnabled(self.modifiable)
        self.b_tout_annuler.clicked.connect(self.tout_annuler)
        self.b_garder: dict[str, QPushButton] = {}
        v.addWidget(self.b_tout_annuler, 0, Qt.AlignmentFlag.AlignLeft)
        for x in reversed(actifs):
            f, c = cadre()
            h = QHBoxLayout()
            h.addWidget(label(self._nom(x.option), "nom_option"), 1)
            h.addWidget(label(x.date[:16].replace("T", " "), "discret", retour=False))
            b = bouton(tr("Annuler"))
            b.setEnabled(self.modifiable)
            b.clicked.connect(lambda _=False, n=x.option: self.annuler([n]))
            h.addWidget(b)
            c.addLayout(h)
            application = any(isinstance(p.action, RetirerApplication) for p in x.pas)
            if not x.termine:
                c.addWidget(label(tr("Ce changement n'est pas allé au bout : le PC s'est arrêté, ou Windows a refusé. "
                                     "« Annuler » remet l'état d'avant, « Garder » laisse tout comme maintenant."), "alerte"))
            elif application:
                c.addWidget(label(tr("« Annuler » remet l'application si Windows l'a encore. Sinon, reprenez-la dans le "
                                     "Store, ou choisissez « Garder » pour l'enlever de cette liste."), "discret"))
            if application or not x.termine:
                self.b_garder[x.option] = b = bouton(tr("Garder"))
                b.setEnabled(self.modifiable)
                b.clicked.connect(lambda _=False, n=x.option: self.garder(n))
                h.addWidget(b)
            v.addWidget(f)

    def tout_annuler(self) -> None:
        if self.confirmer(tr("Tout annuler"), tr("Chaque réglage revient à son état d'avant opti."), tr("Tout annuler")):
            self.annuler([x.option for x in reversed(self.pc.moteur.actifs())])

    def garder(self, numero: str) -> None:
        if self.confirmer(self._nom(numero), tr("Rien ne change dans Windows, mais opti ne pourra plus annuler ce "
                                                "changement."), tr("Garder")):
            self.travailler(lambda: self.pc.moteur.garder(numero), lambda r: self._dire_puis_relire([r]))

    def reparer(self) -> None:
        if self.confirmer(tr("Réparer l'historique"), tr("opti repart des lignes encore lisibles. Le fichier abîmé est gardé à "
                                                         "côté. Un changement illisible ne pourra plus être annulé par "
                                                         "opti."), tr("Réparer")):
            self.travailler(self.pc.moteur.journal.reparer, lambda _: self.relire())

    def _dire_puis_relire(self, resultats: list[Resultat]) -> None:
        rates = [r for r in resultats if not r.ok]
        if rates:
            self.informer(tr("Tout n'est pas revenu"), "\n".join(
                f"{self._nom(r.option)} : {tr(textes.ISSUES[r.issue])}" + (
                    f" ({r.raison})" if r.raison and r.issue is not Issue.STORE else "") for r in rates))
        self.relire()

    def annuler(self, numeros: list[str], forcer: bool = False, deja: tuple[Resultat, ...] = ()) -> None:
        """``deja`` : les échecs d'un premier passage, montrés à la fin avec les autres."""
        if not self.modifiable:
            return

        def suite(resultats: list[Resultat]) -> None:
            changes = [r.option for r in resultats if r.issue is Issue.CHANGE]
            rates = [*deja, *(r for r in resultats if not r.ok and r.issue is not Issue.CHANGE)]
            if changes and self.confirmer(
                    tr("Modifié depuis"), tr("Windows ou vous avez changé ces réglages après opti :\n{liste}\n\nRemettre "
                                             "quand même l'état d'avant opti ?", liste="\n".join(map(self._nom, changes))),
                    tr("Remettre")):
                self.annuler(changes, forcer=True, deja=tuple(rates))
            else:
                self._dire_puis_relire(rates)

        self.travailler(lambda: [self.pc.moteur.annuler(n, forcer) for n in numeros], suite)

    # ---------------------------------------------------------------- démarrage
    def _montrer_demarrage(self, programmes: list[demarrage.Programme] | None, coupes: set[str]) -> None:
        v = self.v_demarrage
        vider(v)
        v.addWidget(label(tr(textes.PAGES[Categorie.DEMARRAGE]), "titre_page"))
        v.addWidget(label(tr("Ces programmes se lancent avec Windows. Les couper ne les désinstalle pas. C'est la même liste "
                             "que dans le Gestionnaire des tâches."), "discret"))
        self.b_programmes = {}
        if programmes is None:
            v.addWidget(label(tr("Windows n'a pas donné cette liste. Rouvrez opti pour réessayer."), "alerte"))
            return
        for p in programmes:
            f, c = cadre()
            h = QHBoxLayout()
            h.addWidget(label(p.nom, "nom_option"), 1)
            h.addWidget(label(tr("Se lance avec Windows") if p.actif else tr("Coupé"), "pas_fait" if p.actif else "fait",
                              retour=False))
            b = bouton(tr("Couper") if p.actif else tr("Annuler"))
            b.setEnabled(self.modifiable and not p.verrou and (p.actif or p.option.id in coupes))
            if p.actif:
                b.clicked.connect(lambda _=False, o=p.option: self._couper(o))
            else:
                b.clicked.connect(lambda _=False, n=p.option.id: self.annuler([n]))
            h.addWidget(b)
            self.b_programmes[p.nom] = b
            c.addLayout(h)
            c.addWidget(label(tr("Éditeur annoncé : {nom}", nom=p.editeur or tr("inconnu")), "discret"))
            if p.verrou == demarrage.ILLISIBLE:
                c.addWidget(label(tr("Ce programme est mal inscrit dans Windows : opti ne sait pas ce que c'est, et n'y touche "
                                     "pas."), "alerte"))
            elif p.verrou:
                c.addWidget(label(tr("Protégé : antivirus, anti-triche ou pilote. opti n'y touche pas."), "alerte"))
            v.addWidget(f)

    def _couper(self, o: Option) -> None:
        if not self.confirmer(tr("Couper {nom}", nom=o.nom), f"{tr(o.effet)} {tr(o.casse)}", tr("Couper")):
            return

        def suite(r: Resultat) -> None:
            if not r.ok:
                self.informer(o.nom, tr(textes.ISSUES[r.issue]))
            self.relire()

        self.travailler(lambda: self.pc.moteur.appliquer(o), suite)

    # ---------------------------------------------------------------- nettoyage
    def _montrer_nettoyage(self) -> None:
        v = self.v_nettoyage
        vider(v)
        v.addWidget(label(tr("Nettoyage du disque"), "titre_page"))
        v.addWidget(label(tr("Ce qui est effacé ici ne revient pas. opti calcule d'abord, montre, puis demande. Vos "
                             "dossiers personnels ne sont jamais touchés."), "alerte"))
        self.b_nettoyer, self.b_recalculer = {}, {}
        for e in nettoyage.ELEMENTS:
            f, c = cadre()
            c.addWidget(label(tr(e.nom), "nom_option"))
            c.addWidget(label(tr(e.effet)))
            c.addWidget(label(tr(e.perte), "alerte"))
            b = self.nettoyages.get(e.id)
            h = QHBoxLayout()
            if b is None:
                action = bouton(tr("Calculer la place"))
                action.clicked.connect(lambda _=False, x=e: self.calculer(x))
            else:
                h.addWidget(label(trn("{n} élément · {taille}", "{n} éléments · {taille}", b.nombre,
                                      taille=taille(b.taille)), "effet"))
                action = bouton(tr("Effacer"), "arret")
                action.setEnabled(b.nombre > 0 and self.modifiable)
                action.clicked.connect(lambda _=False, x=b: self.nettoyer(x))
                self.b_recalculer[e.id] = encore = bouton(tr("Recalculer"))
                encore.clicked.connect(lambda _=False, x=e: self.calculer(x))
                h.addWidget(encore)
            self.b_nettoyer[e.id] = action
            h.addStretch(1)
            h.addWidget(action)
            c.addLayout(h)
            v.addWidget(f)
        f, c = cadre()
        c.addWidget(label(tr("Anciennes mises à jour et ancienne version de Windows"), "nom_option"))
        c.addWidget(label(tr("Windows a son propre outil, plus sûr pour ses fichiers. opti ouvre la page, rien de plus.")))
        b_page = bouton(tr("Ouvrir le stockage de Windows"))
        b_page.clicked.connect(lambda: self.pc.ouvrir_page("stockage"))
        c.addWidget(b_page, 0, Qt.AlignmentFlag.AlignLeft)
        v.addWidget(f)

    def calculer(self, e: nettoyage.Element) -> None:
        def suite(b: nettoyage.Bilan) -> None:
            self.nettoyages[e.id] = b
            self._montrer_nettoyage()

        self.travailler(lambda: nettoyage.examiner(self.pc.disque, e), suite)

    def nettoyer(self, b: nettoyage.Bilan) -> None:
        question = trn("{n} élément ({taille}) va être effacé pour de bon.",
                       "{n} éléments ({taille}) vont être effacés pour de bon.", b.nombre, taille=taille(b.taille))
        if not self.confirmer(tr(b.element.nom), question, tr("Effacer")):
            return

        def effacer() -> nettoyage.Fait:
            self.nettoyages.pop(b.element.id, None)  # réussi ou non, ce calcul ne vaut plus rien
            return nettoyage.nettoyer(self.pc.disque, b)

        def suite(f: nettoyage.Fait) -> None:
            self._montrer_nettoyage()
            texte = trn("{n} élément effacé, {taille} libérés.", "{n} éléments effacés, {taille} libérés.", f.nombre,
                        taille=taille(f.taille))
            if f.gardes:
                texte += "\n" + trn("{n} élément gardé, car il sert encore.", "{n} éléments gardés, car ils servent encore.",
                                    f.gardes)
            self.informer(tr(b.element.nom), texte)

        self.travailler(effacer, suite, self._montrer_nettoyage)

    # ---------------------------------------------------------------- OneDrive
    def _montrer_onedrive(self, x: onedrive.Examen | None) -> None:
        v = self.v_onedrive
        vider(v)
        v.addWidget(label(tr("Désinstaller OneDrive"), "nom_option"))
        v.addWidget(label(tr("opti vérifie d'abord qu'aucun fichier ne serait perdu. Il n'efface, ne déplace et n'ouvre aucun "
                             "de vos fichiers.")))
        self.b_onedrive = bouton(tr("Vérifier"))
        self.b_onedrive.clicked.connect(self.verifier_onedrive)
        if x is not None and x.permis:
            v.addWidget(label(tr("Aucun fichier en danger trouvé. Vérifiez que OneDrive affiche « À jour », puis "
                                 "désinstallez-le dans la page de Windows."), "fait"))
            self.b_onedrive = bouton(tr("Ouvrir la page de Windows"))
            self.b_onedrive.clicked.connect(lambda: self.pc.ouvrir_page("applications"))
        elif x is not None:
            v.addWidget(label(tr("Pas encore possible sans risque :"), "rouge"))
            for b, exemples in x.blocages.items():
                v.addWidget(label("· " + tr(textes.BLOCAGES[b])))
                v.addWidget(label("\n".join(exemples), "discret"))
        v.addWidget(self.b_onedrive, 0, Qt.AlignmentFlag.AlignLeft)

    def verifier_onedrive(self) -> None:
        self.travailler(lambda: onedrive.examiner(self.pc.disque), self._montrer_onedrive)

    # ---------------------------------------------------------------- essais du faux PC
    def _montrer_essais(self) -> None:
        e = self.pc.essais
        if e is None:
            return
        v, phase = self.v_essais, e.suivi.phase
        vider(v)
        v.addWidget(label(tr("Essais du faux PC"), "titre_page"))
        attente = phase in (Phase.APPLIQUES, Phase.ANNULES) and not e.redemarre()
        v.addWidget(label(tr("Redémarrez maintenant le faux PC, puis rouvrez opti et revenez ici.") if attente
                          else tr(textes.ESSAIS[phase]), "alerte"))
        if phase is Phase.APPLIQUES and not attente:
            v.addWidget(label(tr("« Je le vois » si l'effet est là. « Non » si rien n'a changé. Ne répondez pas si vous ne "
                                 "savez pas."), "discret"))
            self.b_avis = {}
            for i in e.suivi.appliques:
                if i in VISIBLES:
                    v.addWidget(self._ligne_avis(i))
        self.b_essais = bouton(tr(textes.ESSAIS_BOUTONS[phase]), "principal")
        self.b_essais.setEnabled(not attente)
        self.b_essais.clicked.connect(self.continuer_essais)
        v.addWidget(self.b_essais, 0, Qt.AlignmentFlag.AlignLeft)
        if phase is not Phase.DEPART:
            f, c = cadre()
            c.addWidget(label(tr("Rapport"), "nom_option"))
            c.addWidget(label(self._rapport(), "discret"))
            b = bouton(tr("Copier le rapport"))
            b.clicked.connect(lambda: QApplication.clipboard().setText(self._rapport()))
            c.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
            v.addWidget(f)

    def _ligne_avis(self, i: str) -> QFrame:
        assert self.pc.essais is not None
        f, c = cadre()
        h = QHBoxLayout()
        h.addWidget(label(self._nom(i), "nom_option"), 1)
        boutons = [(a, bouton(t)) for a, t in ((Avis.VU, tr("Je le vois")), (Avis.PAS_VU, tr("Non")))]
        for a, b in boutons:
            b.setCheckable(True)
            b.setChecked(self.pc.essais.suivi.avis.get(i) == a)
            h.addWidget(b)

        def choisir(a: Avis, coche: bool) -> None:
            for autre, b in boutons:
                b.setChecked(coche and autre is a)
            assert self.pc.essais is not None
            self.pc.essais.donner_avis(i, a if coche else None)

        for a, b in boutons:
            b.clicked.connect(lambda coche, x=a: choisir(x, coche))
        self.b_avis[i] = dict(boutons)
        c.addLayout(h)
        c.addWidget(label(tr(self.lignes[i].option.effet)))
        return f

    def _rapport(self) -> str:
        assert self.pc.essais is not None
        return self.pc.essais.rapport(f"opti {__version__} · {self.bilan.windows} · {self.bilan.edition}")

    def continuer_essais(self) -> None:
        e = self.pc.essais
        if e is None or not self.modifiable:
            return
        phase = e.suivi.phase
        action = {Phase.APPLIQUES: e.tout_annuler, Phase.ANNULES: e.comparer}.get(phase, e.commencer)
        if action == e.commencer and not self.confirmer(
                tr("Essais du faux PC"), tr("opti va modifier ce Windows et retirer des applications. À faire seulement dans "
                                            "un faux PC, après un instantané."), tr("Commencer")):
            return
        self.travailler(action, lambda _: self.relire())

    # ---------------------------------------------------------------- messages et fermeture
    def _confirmer(self, titre: str, texte: str, oui: str) -> bool:
        b = QMessageBox(QMessageBox.Icon.Warning, titre, texte, parent=self)
        b.setTextFormat(Qt.TextFormat.PlainText)
        accord = b.addButton(oui, QMessageBox.ButtonRole.AcceptRole)
        b.setDefaultButton(b.addButton(tr("Ne rien faire"), QMessageBox.ButtonRole.RejectRole))
        b.exec()
        return b.clickedButton() is accord

    def informer(self, titre: str, texte: str) -> None:
        b = QMessageBox(QMessageBox.Icon.Information, titre, texte, parent=self)
        b.setTextFormat(Qt.TextFormat.PlainText)
        b.addButton(tr("OK"), QMessageBox.ButtonRole.AcceptRole)
        b.exec()

    def closeEvent(self, ev: QCloseEvent) -> None:  # noqa: N802 - nom imposé par Qt
        """Jamais au milieu d'un changement ; une recherche sur la carte se met d'abord en pause."""
        if self.travail is not None:
            self.a_fermer = True
            ev.ignore()
        elif not self.gpu.fermer(self.close):
            ev.ignore()
        else:
            self.pc.fermer()
            super().closeEvent(ev)
