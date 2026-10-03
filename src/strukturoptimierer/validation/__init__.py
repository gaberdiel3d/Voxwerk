"""Nachweis: unabhaengige Nachrechnung des Ergebnisses.

Der Normalweg laeuft ueber scikit-fem auf Tetraedern; CalculiX ist die
zusaetzliche, vollstaendig unabhaengige Gegenprobe, wo es verfuegbar ist
(Entscheidung zu OP-7, siehe docs/befunde.md).
"""

from strukturoptimierer.validation.calculix import (
    ccx_benutzbar,
    finde_ccx,
    lies_dat_block,
    rufe_ccx,
    schreibe_inp,
)
from strukturoptimierer.validation.calculix import loese as loese_mit_calculix

__all__ = [
    "ccx_benutzbar",
    "finde_ccx",
    "lies_dat_block",
    "loese_mit_calculix",
    "rufe_ccx",
    "schreibe_inp",
]
