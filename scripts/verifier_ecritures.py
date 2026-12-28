"""Contrôle : tout ce qui touche à Windows ou au disque est à sa place (SPEC.md §6.1 et §11, étape 2).

- registre, fonctions de Windows et programmes externes : seulement dans `optimiseur/windows/` ;
- fichiers écrits ou effacés : seulement dans `optimiseur/windows/`, `journal.py`, `secours.py` et `essais.py` ;
- programmes externes : seulement par `optimiseur/windows/commandes.py` ;
- les fonctions `_ecrire…` de Windows, qui ne contrôlent pas la liste noire : seulement par `windows/base.py`.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
MODULES_WINDOWS = {"winreg", "ctypes", "win32api", "wmi", "winrt", "_winapi", "msvcrt"}
MODULES_PROGRAMMES = {"subprocess", "multiprocessing", "pty"}
MODULES_FICHIERS = {"shutil", "tempfile"}
MODULES_CODE = {"importlib", "runpy", "pickle", "marshal", "code"}
APPELS_PROGRAMMES = {"system", "popen", "startfile", "execv", "execve", "spawnv", "spawnl", "fork"}
APPELS_FICHIERS = {"unlink", "remove", "rmdir", "removedirs", "rename", "renames", "replace", "truncate", "write_text",
                   "write_bytes", "rmtree", "touch", "symlink_to", "hardlink_to", "chmod"}
APPELS_CODE = {"eval", "exec", "compile", "__import__"}
FICHIERS_PERMIS = {"journal.py", "secours.py", "essais.py"}
_BASE = ast.parse((RACINE / "optimiseur/windows/base.py").read_text(encoding="utf-8"))
PRIVEES = {f.name for f in ast.walk(_BASE) if isinstance(f, ast.FunctionDef) and f.name.startswith("_")}


def problemes(chemin: str, code: str) -> list[str]:
    """``chemin`` : depuis `optimiseur/`, avec des « / »."""
    dans_windows = chemin.startswith("windows/")
    ecrit_des_fichiers = dans_windows or chemin in FICHIERS_PERMIS
    vus: list[str] = []

    def dire(noeud: ast.AST, texte: str) -> None:
        vus.append(f"optimiseur/{chemin}:{getattr(noeud, 'lineno', 0)} {texte}")

    for n in ast.walk(ast.parse(code)):
        modules = ([a.name for a in n.names] if isinstance(n, ast.Import)
                   else [n.module or ""] if isinstance(n, ast.ImportFrom) and not n.level else [])
        for m in (m.split(".")[0] for m in modules):
            if m in MODULES_WINDOWS and not dans_windows:
                dire(n, f"import {m} hors de optimiseur/windows/")
            if m in MODULES_PROGRAMMES and chemin != "windows/commandes.py":
                dire(n, f"import {m} hors de optimiseur/windows/commandes.py")
            demo = chemin == "__main__.py" and m == "tempfile"  # le dossier jetable de la démonstration
            if m in MODULES_FICHIERS and not dans_windows and not demo or m in MODULES_CODE:
                dire(n, f"import {m} interdit ici")
        if isinstance(n, ast.ImportFrom) and n.module == "os" and not dans_windows:
            dire(n, "from os import … : écrire os.… pour que l'appel soit contrôlé")
        if isinstance(n, ast.Attribute) and n.attr in PRIVEES and chemin != "windows/base.py":
            dire(n, f"{n.attr} appelée sans le contrôle de la liste noire")
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        nom = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
        if nom in APPELS_CODE and isinstance(f, ast.Name):
            dire(n, f"{nom}() interdit")
        if nom in APPELS_PROGRAMMES:
            dire(n, f"{nom}() : programme lancé hors de optimiseur/windows/commandes.py")
        texte_remplace = nom == "replace" and (len(n.args) >= 2 or n.keywords)  # str.replace, dataclasses.replace
        if nom in APPELS_FICHIERS and not ecrit_des_fichiers and not texte_remplace and not (
                nom == "remove" and not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                                         and f.value.id == "os")):  # liste.remove(x)
            dire(n, f"{nom}() : fichier modifié hors des endroits permis")
        if nom == "open" and not ecrit_des_fichiers:
            position = 0 if isinstance(f, ast.Attribute) else 1
            mode = (n.args[position] if len(n.args) > position
                    else next((k.value for k in n.keywords if k.arg == "mode"), None))
            if mode is not None and not (isinstance(mode, ast.Constant) and set(str(mode.value)) <= set("rbt")):
                dire(n, "open() en écriture hors des endroits permis")
    return vus


def main() -> int:
    dossier = RACINE / "optimiseur"
    vus = [p for f in sorted(dossier.rglob("*.py"))
           for p in problemes(f.relative_to(dossier).as_posix(), f.read_text(encoding="utf-8"))]
    print("\n".join(vus) or "OK : registre, programmes et fichiers seulement aux endroits prévus")
    return 1 if vus else 0


if __name__ == "__main__":
    sys.exit(main())
