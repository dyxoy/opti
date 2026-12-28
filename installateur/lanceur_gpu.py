"""`gpu-tuner.exe` : le nom que cherche Gpu-auto-tweak pour la remise du réglage au démarrage de Windows, et quand on
clique sur sa notification. Avec `--demarrage`, il fait ce travail sans fenêtre ; sinon, il ouvre opti."""

import sys


def principal(arguments: list[str]) -> int:
    if "--demarrage" in arguments:
        from gpu_tuner.interface.gui import main
    else:
        from optimiseur.__main__ import main
    return main()


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
