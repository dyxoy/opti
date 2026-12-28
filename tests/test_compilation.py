"""Le programme compilé contient tout ce que l'onglet « Carte graphique » lance à côté de lui. Il manquait quatre programmes
aux premières versions d'essai : toute recherche y était refusée."""

from __future__ import annotations

import re
import runpy
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
VENTILATEURS = "gpu-tuner-ventilateurs"  # en Rust, ajouté après PyInstaller


def cherches() -> set[str]:
    """Les programmes nommés dans le code de Gpu-auto-tweak."""
    code = "\n".join(f.read_text(encoding="utf-8") for f in (RACINE / "gpu-auto-tweak" / "gpu_tuner").rglob("*.py"))
    return set(re.findall(r'"(gpu-tuner[\w-]*)\.exe"', code))


def programmes() -> dict[str, Path]:
    """Ceux de `opti.spec`, lu avec un PyInstaller qui ne fait que noter."""
    vus: dict[str, Path] = {}

    class Analyse:
        pure = binaries = datas = ()

        def __init__(self, lanceurs, **options):
            self.scripts = lanceurs
            assert options["runtime_hooks"] and all(Path(f).is_file() for f in options["runtime_hooks"])

    def exe(_archive, lanceurs, _rien, *, name, **_options):
        vus[name] = Path(lanceurs[0])

    dossier = RACINE / "installateur"
    runpy.run_path(str(dossier / "opti.spec"), {"SPECPATH": str(dossier), "Analysis": Analyse, "PYZ": lambda _: None,
                                                "EXE": exe, "COLLECT": lambda *_, **__: None})
    return vus


def test_tous_les_programmes_sont_compiles():
    noms = cherches()
    assert {"gpu-tuner", "gpu-tuner-cli", "gpu-tuner-surveillant", VENTILATEURS} <= noms
    compiles = programmes()
    assert noms - {VENTILATEURS} <= set(compiles) and "opti" in compiles
    assert all(f.is_file() for f in compiles.values())
    essai = (RACINE / ".github" / "workflows" / "version-essai.yml").read_text(encoding="utf-8")
    assert "compiler_ventilateurs.py dist/opti" in essai


@pytest.mark.parametrize("arguments, attendu", [(["--dossier", "x", "--demarrage"], "carte"), ([], "opti")])
def test_gpu_tuner_exe(monkeypatch, arguments, attendu):
    """Tâche de démarrage de Windows : sans fenêtre. Clic sur la notification : opti."""
    import gpu_tuner.interface.gui as gui

    import optimiseur.__main__ as opti

    monkeypatch.setattr(gui, "main", lambda: "carte")
    monkeypatch.setattr(opti, "main", lambda: "opti")
    monkeypatch.setattr(sys, "argv", ["gpu-tuner.exe", *arguments])
    principal = runpy.run_path(str(RACINE / "installateur" / "lanceur_gpu.py"))["principal"]
    assert principal(arguments) == attendu
