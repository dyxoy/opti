# PyInstaller, mode dossier. Version d'essai pour le faux PC (SPEC.md §11, partie B), compilée par
# .github/workflows/version-essai.yml. L'installateur viendra à l'étape 13.
# -*- mode: python -*-
import os

RACINE = os.path.abspath(os.path.join(SPECPATH, ".."))  # noqa: F821 - SPECPATH fourni par PyInstaller
GPU = os.path.join(RACINE, "gpu-auto-tweak")
LANCEURS_GPU = os.path.join(GPU, "installateur")
DONNEES = [(os.path.join(GPU, "donnees"), "donnees"), (os.path.join(RACINE, "LICENSE"), "."),
           (os.path.join(RACINE, "NOTICE"), ".")]
# Avant tout le reste : les variables d'environnement qui feraient charger du code d'ailleurs.
AVANT = [os.path.join(LANCEURS_GPU, "avant_tout.py")]

# L'onglet « Carte graphique » lance d'autres programmes, cherchés à côté d'opti.exe sous ces noms exacts. Sans eux,
# aucune recherche ne démarre. (gpu-tuner-ventilateurs.exe, en Rust, est ajouté ensuite : scripts/compiler_ventilateurs.py
# de Gpu-auto-tweak.) Les droits sont ceux de gpu-auto-tweak/installateur/gpu-tuner.spec.
PROGRAMMES = [
    ("opti", os.path.join(SPECPATH, "lanceur.py"), {"console": False, "uac_admin": True}),  # noqa: F821
    ("gpu-tuner", os.path.join(SPECPATH, "lanceur_gpu.py"), {"console": False, "uac_admin": True}),  # noqa: F821
    ("gpu-tuner-cli", os.path.join(LANCEURS_GPU, "lanceur_cli.py"), {"console": True}),
    ("gpu-tuner-surveillant", os.path.join(LANCEURS_GPU, "lanceur_surveillant.py"), {"console": False}),
]
morceaux = []
for nom, lanceur, options in PROGRAMMES:
    a = Analysis([lanceur], pathex=[RACINE, GPU], datas=DONNEES,  # noqa: F821
                 hiddenimports=["pynvml", "adlx", "adlx.ADLX"], runtime_hooks=AVANT)
    morceaux += [EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=nom, **options),  # noqa: F821
                 a.binaries, a.datas]
COLLECT(*morceaux, name="opti")  # noqa: F821
