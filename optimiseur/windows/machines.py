"""Reconnaître un faux PC (machine virtuelle) à ce que sa carte mère annonce."""

from __future__ import annotations

# (début du fabricant, début du modèle), en minuscules. Une Surface est aussi « Microsoft Corporation ».
MACHINES_VIRTUELLES = (("innotek", "virtualbox"), ("oracle", "virtualbox"), ("microsoft corporation", "virtual machine"),
                       ("vmware", "vmware"), ("qemu", ""))


def est_virtuel(fabricant: str, modele: str) -> bool:
    f, m = fabricant.strip().lower(), modele.strip().lower()
    return any(f.startswith(a) and m.startswith(b) for a, b in MACHINES_VIRTUELLES)
