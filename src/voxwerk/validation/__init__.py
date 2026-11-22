# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Nachweis: unabhaengige Nachrechnung des Ergebnisses.

Der Normalweg laeuft ueber scikit-fem auf Tetraedern; CalculiX ist die
zusaetzliche, vollstaendig unabhaengige Gegenprobe, wo es verfuegbar ist
(Entscheidung zu OP-7, siehe docs/befunde.md).

Das Tetraedernetz des Nachweises kommt seit dem 01.11.2026 von fTetWild
(`ftetwild`, MPL-2.0), STEP liest OCP (`occ_step`). Der Gmsh-Adapter (GPL-2+)
ist seit demselben Tag nicht mehr im Paket; er liegt als Vergleichswerkzeug
unter spikes/gmsh_adapter.py.
"""

from voxwerk.validation.calculix import (
    ccx_benutzbar,
    finde_ccx,
    lies_dat_block,
    rufe_ccx,
    schreibe_inp,
)
from voxwerk.validation.calculix import loese as loese_mit_calculix
from voxwerk.validation.ftetwild import (
    FTetWildFehlt,
    ftetwild_benutzbar,
    vernetze_tetraeder_ftetwild,
)
from voxwerk.validation.nachweis import (
    Nachweisfall,
    Steifigkeitsvergleich,
    nachgiebigkeit_netzmodell,
    nachgiebigkeit_voxelmodell,
    vergleiche_steifigkeit,
)
from voxwerk.validation.tetraeder_fe import (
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
    "Nachweisfall",
    "Steifigkeitsvergleich",
    "TetErgebnis",
    "baue_basis",
    "ccx_benutzbar",
    "dof_richtungen",
    "doflagen",
    "finde_ccx",
    "flaechenlast",
    "freiheitsgrade_in",
    "ftetwild_benutzbar",
    "lies_dat_block",
    "loese_mit_calculix",
    "loese_tetraeder",
    "nachgiebigkeit_netzmodell",
    "nachgiebigkeit_voxelmodell",
    "quadernetz",
    "rufe_ccx",
    "schreibe_inp",
    "steifigkeitsmatrix",
    "tetraedervolumen",
    "vergleiche_steifigkeit",
    "vernetze_tetraeder_ftetwild",
]
