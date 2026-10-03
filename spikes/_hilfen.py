"""Gemeinsame Hilfen fuer die Spike-Skripte.

Der CalculiX-Teil ist inzwischen in das Paket gewandert
(`strukturoptimierer.validation.calculix`) -- dorthin gehoert er laut Konzept
("Externe Bausteine hinter Adaptern"). Hier stehen nur noch die Weiterleitungen,
damit die Spike-Skripte unveraendert laufen.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.validation.calculix import (  # noqa: E402
    CcxLauf,
    ccx_benutzbar,
    lies_dat_block,
    rufe_ccx,
    umgebung_mit_bibliothekspfad,
)
from strukturoptimierer.validation.calculix import finde_ccx as _finde_ccx  # noqa: E402


def finde_programm(name: str) -> Path | None:
    """Sucht ein Programm im Suchpfad und in der Umgebung des laufenden Python."""
    if name == "ccx":
        return _finde_ccx()
    import shutil

    gefunden = shutil.which(name)
    if gefunden is not None:
        return Path(gefunden)
    wurzel = Path(sys.prefix)
    for ordner in (wurzel / "Library" / "bin", wurzel / "bin", wurzel / "Scripts", wurzel):
        for endung in (".exe", ""):
            kandidat = ordner / f"{name}{endung}"
            if kandidat.is_file():
                return kandidat
    return None


__all__ = [
    "CcxLauf",
    "ccx_benutzbar",
    "finde_programm",
    "lies_dat_block",
    "rufe_ccx",
    "umgebung_mit_bibliothekspfad",
]
