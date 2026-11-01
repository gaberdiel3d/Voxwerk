"""Nachweis: unabhaengige Nachrechnung des Ergebnisses.

Der Normalweg laeuft ueber scikit-fem auf Tetraedern; CalculiX ist die
zusaetzliche, vollstaendig unabhaengige Gegenprobe, wo es verfuegbar ist
(Entscheidung zu OP-7, siehe docs/befunde.md).

Das Tetraedernetz des Nachweises kommt seit dem 01.11.2026 von fTetWild
(`ftetwild`, MPL-2.0). Der Gmsh-Adapter (GPL-2+) dient nur noch dem
STEP-Rueckfall ohne pythonocc und faellt mit dessen Umstellung weg.
"""

from strukturoptimierer.validation.calculix import (
    ccx_benutzbar,
    finde_ccx,
    lies_dat_block,
    rufe_ccx,
    schreibe_inp,
)
from strukturoptimierer.validation.calculix import loese as loese_mit_calculix
from strukturoptimierer.validation.ftetwild import (
    FTetWildFehlt,
    ftetwild_benutzbar,
    vernetze_tetraeder_ftetwild,
)
from strukturoptimierer.validation.gmsh import (
    GmshFehlt,
    StepKenndaten,
    finde_gmsh,
    gmsh_benutzbar,
    lies_msh_tetraeder,
    lies_step_kenndaten,
    rufe_gmsh,
    vernetze_step_oberflaeche,
    vernetze_tetraeder,
)
from strukturoptimierer.validation.nachweis import (
    Nachweisfall,
    Steifigkeitsvergleich,
    nachgiebigkeit_netzmodell,
    nachgiebigkeit_voxelmodell,
    vergleiche_steifigkeit,
)
from strukturoptimierer.validation.tetraeder_fe import (
    TetErgebnis,
    baue_basis,
    dof_richtungen,
    doflagen,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder,
    quadernetz,
    steifigkeitsmatrix,
    tetraedervolumen,
)

__all__ = [
    "FTetWildFehlt",
    "GmshFehlt",
    "Nachweisfall",
    "StepKenndaten",
    "Steifigkeitsvergleich",
    "TetErgebnis",
    "baue_basis",
    "ccx_benutzbar",
    "dof_richtungen",
    "doflagen",
    "finde_ccx",
    "finde_gmsh",
    "flaechenlast",
    "freiheitsgrade_in",
    "ftetwild_benutzbar",
    "gmsh_benutzbar",
    "lies_dat_block",
    "lies_msh_tetraeder",
    "lies_step_kenndaten",
    "loese_mit_calculix",
    "loese_tetraeder",
    "nachgiebigkeit_netzmodell",
    "nachgiebigkeit_voxelmodell",
    "quadernetz",
    "rufe_ccx",
    "rufe_gmsh",
    "schreibe_inp",
    "steifigkeitsmatrix",
    "tetraedervolumen",
    "vernetze_step_oberflaeche",
    "vergleiche_steifigkeit",
    "vernetze_tetraeder",
    "vernetze_tetraeder_ftetwild",
]
