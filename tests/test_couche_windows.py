"""La couche Windows sans Windows : seulement ce qui se décide avant de l'appeler."""

from __future__ import annotations

import pytest

from optimiseur import onedrive, pc
from optimiseur.actions import texte
from optimiseur.onedrive import Blocage
from optimiseur.windows import commandes, fichiers, reel
from optimiseur.windows.base import Application, ErreurWindows
from optimiseur.windows.disque import Entree, Genre


def test_applications_lues_une_seule_fois_meme_en_echec(monkeypatch):
    appels = []

    def powershell(script, nom=""):
        appels.append(script)
        if script in en_panne:
            raise ErreurWindows("accès refusé")
        return '[{"nom": "Microsoft.Todos", "version": "1.0"}]'
    monkeypatch.setattr(commandes, "powershell", powershell)
    w = reel.WindowsReel.__new__(reel.WindowsReel)
    en_panne = {"origines"}  # sans les droits administrateur
    w.relire()
    assert w.lire_application("microsoft.todos") == Application("1.0", False) and w.lire_application("x") is None
    assert appels == ["applications", "origines"]
    en_panne = {"applications"}
    w.relire()
    appels.clear()
    for _ in range(3):
        with pytest.raises(ErreurWindows):
            w.lire_application("x")
    assert appels == ["applications"]


def test_onedrive_derriere_un_lien(monkeypatch):
    """Le dossier de OneDrive est un raccourci vers un autre disque : « Documents » y est quand même reconnu."""
    vrais = {r"C:\Users\Moi\OneDrive": r"D:\OneDrive", r"C:\Users\Moi\OneDrive\Documents": r"D:\OneDrive\Documents"}
    monkeypatch.setattr(fichiers, "_reel", lambda c: vrais.get(c, c))
    monkeypatch.setattr(fichiers, "dossier_connu", lambda i: r"C:\Users\Moi" + (
        r"\OneDrive\Documents" if i == fichiers.PERSONNELS["Documents"] else ""))
    monkeypatch.setattr(fichiers.registre, "sous_cles", lambda r, c: ["Personal"] if "OneDrive" in c else [])
    monkeypatch.setattr(fichiers.registre, "lire", lambda *a: texte(r"C:\Users\Moi\OneDrive"))
    monkeypatch.setattr(fichiers, "lister", lambda c: [Entree("OneDrive", Genre.DOSSIER)] if c.endswith("Moi") else [])
    monkeypatch.setattr(fichiers.DisqueReel, "onedrive_des_autres", lambda self: [])
    d = fichiers.DisqueReel()
    assert [c.dossier for c in d.comptes_onedrive()] == [r"D:\OneDrive"]
    assert Blocage.REDIRIGE in onedrive.examiner(d).blocages


@pytest.mark.parametrize("adresse", ["calc.exe", "/select,x", "ms-settings:", 'https://a" /b', "https://a\nb", r"\\serveur\x"])
def test_lien_refuse(adresse):
    with pytest.raises(ErreurWindows, match="refusée"):
        commandes.ouvrir_lien(adresse)


# ---------------------------------------------------------------- ouvrir le vrai PC, même quand Windows répond mal
class FauxVerrou:
    def __init__(self, dossier):
        pass


@pytest.mark.parametrize(("panne", "raison"), [("compte", pc.INCONNU), ("dossier", pc.DOSSIER), ("verrou", pc.DEJA_OUVERT),
                                              (None, None)])
def test_ouverture_en_lecture_seule_au_lieu_de_planter(monkeypatch, tmp_path, panne, raison):
    from optimiseur.simulation.pc_demo import bilan_demo
    from optimiseur.windows import bilan, coffre, compte

    def refus(erreur):
        def f(*_):
            raise erreur
        return f
    monkeypatch.setattr(compte, "faux_pc", lambda: True)
    monkeypatch.setattr(compte, "raison_lecture_seule",
                        refus(ErreurWindows("x")) if panne == "compte" else lambda: None)
    monkeypatch.setattr(bilan, "lire", bilan_demo)
    monkeypatch.setattr(reel, "sid", lambda: "S-1")
    monkeypatch.setattr(coffre, "dossier_protege", refus(ErreurWindows("x")) if panne == "dossier" else lambda n: tmp_path)
    monkeypatch.setattr(coffre, "Verrou", refus(coffre.DejaOuvert()) if panne == "verrou" else FauxVerrou)
    p = pc.reel()
    assert p.lecture_seule == raison and p.edition == "Core" and (p.essais is None) == (raison is not None)
