"""Un faux PC réaliste : certaines clés existent déjà, d'autres non ; textes et types variés."""

from __future__ import annotations

import random

from optimiseur.actions import (
    ChoisirAlimentation,
    EcrirePartie,
    EcrireValeur,
    ReglerService,
    RetirerApplication,
    Valeur,
    nombre,
    texte,
)
from optimiseur.catalogue import OPTIONS
from optimiseur.simulation.faux_windows import FauxWindows
from optimiseur.windows.base import Application, Service

REVERSIBLES = [o for o in OPTIONS if o.reversible]
PARTIES = ["", "VRROptimizeEnable=0;", "VRROptimizeEnable=0", "A=1;SwapEffectUpgradeEnable=0;B=2;",
           "swapeffectupgradeenable=0", "SwapEffectUpgradeEnable=1;"]


def faux_pc(graine: int = 0) -> FauxWindows:
    r = random.Random(graine)
    w = FauxWindows()
    for a in [a for o in OPTIONS for a in o.actions]:
        match a:
            case EcrirePartie():
                if r.random() < 0.7:
                    w.poser(a.ruche, a.cle, a.nom, texte(r.choice(PARTIES)))
            case EcrireValeur():
                hasard = r.random()
                if hasard < 0.2:
                    w.creer_cle(a.ruche, a.cle)
                elif hasard < 0.6:
                    w.poser(a.ruche, a.cle, a.nom, r.choice([
                        nombre(0), nombre(1), nombre(3), texte("1"), texte("é \\ \" ;"), a.valeur,
                        Valeur(3, bytes(r.randrange(256) for _ in range(5))), Valeur(1, b"x\0"), Valeur(4, b"")]))
                elif hasard < 0.8:  # la clé existe à moitié
                    w.creer_cle(a.ruche, a.cle.rpartition("\\")[0] or a.cle)
            case ReglerService():
                if r.random() < 0.9:
                    mode = r.choice([2, 3, 4])
                    w.services[a.nom.lower()] = Service(mode, mode == 2 and r.random() < 0.5,
                                                        mode != 4 and r.random() < 0.5)
            case RetirerApplication():
                if r.random() < 0.8:
                    w.applications[a.nom.lower()] = Application(f"1.{r.randrange(9)}", True)
            case ChoisirAlimentation():
                w.plans.add(a.plan)
    return w
