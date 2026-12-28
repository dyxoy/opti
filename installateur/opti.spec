# PyInstaller, mode dossier. Version d'essai pour le faux PC (SPEC.md §11, partie B), compilée par
# .github/workflows/version-essai.yml. L'installateur viendra à l'étape 13.
# -*- mode: python -*-
import os

RACINE = os.path.abspath(os.path.join(SPECPATH, ".."))  # noqa: F821 - SPECPATH fourni par PyInstaller
GPU = os.path.join(RACINE, "gpu-auto-tweak")
DONNEES = [(os.path.join(GPU, "donnees"), "donnees"), (os.path.join(RACINE, "LICENSE"), "."),
           (os.path.join(RACINE, "NOTICE"), ".")]
# Avant tout le reste : les variables d'environnement qui feraient charger du code d'ailleurs.
AVANT = [os.path.join(GPU, "installateur", "avant_tout.py")]

a = Analysis([os.path.join(SPECPATH, "lanceur.py")], pathex=[RACINE, GPU], datas=DONNEES,  # noqa: F821
             hiddenimports=["pynvml", "adlx", "adlx.ADLX"], runtime_hooks=AVANT)
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="opti", console=False, uac_admin=True)  # noqa: F821
COLLECT(exe, a.binaries, a.datas, name="opti")  # noqa: F821
