"""Le catalogue des options (SPEC.md §5). Une fiche décrit ; elle ne contient jamais de commande."""

from .fiche import Option, Preuve, Relance
from .options import OPTIONS, par_id
from .profils import PROFILS

__all__ = ["OPTIONS", "PROFILS", "Option", "Preuve", "Relance", "par_id"]
