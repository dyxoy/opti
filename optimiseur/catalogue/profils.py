"""Les profils (SPEC.md §3.1) : ils pré-cochent des options, jamais plus. Aucune option irréversible n'y a sa place."""

from __future__ import annotations

DISCRET = ("P01", "P02", "P03", "P04", "P05", "P07", "P08", "P09", "P11", "A01", "A02", "A03", "A04", "A05", "A06",
           "A07", "A08", "A09", "A10", "S01")
JOUEUR = ("J01", "J02", "J03", "S03", "E01", "E02")

PROFILS: dict[str, tuple[str, ...]] = {"discret": DISCRET, "joueur": JOUEUR, "allege": DISCRET + JOUEUR}
