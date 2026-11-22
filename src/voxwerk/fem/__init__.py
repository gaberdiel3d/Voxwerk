# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Hexaeder-FE auf dem Voxelgitter, Loeser, Lasteinleitung."""

from voxwerk.fem.hexaeder import (
    ANZAHL_FREIHEITSGRADE,
    ANZAHL_KNOTEN,
    GAUSS_PUNKTE,
    LOKALE_KNOTEN,
    b_matrizen,
    elementsteifigkeit,
    knotenkoordinaten,
)
from voxwerk.fem.lasten import (
    bolzenpressung,
    gleichmaessige_kraft,
    in_kraftvektor,
    knotenkraefte,
    moment_als_kraeftepaar,
    pruefe_resultierende,
)
from voxwerk.fem.loeser import (
    AmgLoeser,
    DirekterLoeser,
    Loeser,
    starrkoerpermoden,
    waehle_loeser,
)
from voxwerk.fem.mehrgitter import MehrgitterLoeser
from voxwerk.fem.operator import (
    FEOperator,
    nachgiebigkeit_und_ableitung,
    simp_skalierung,
)

__all__ = [
    "ANZAHL_FREIHEITSGRADE",
    "ANZAHL_KNOTEN",
    "GAUSS_PUNKTE",
    "LOKALE_KNOTEN",
    "AmgLoeser",
    "DirekterLoeser",
    "FEOperator",
    "Loeser",
    "MehrgitterLoeser",
    "b_matrizen",
    "bolzenpressung",
    "gleichmaessige_kraft",
    "in_kraftvektor",
    "knotenkraefte",
    "moment_als_kraeftepaar",
    "nachgiebigkeit_und_ableitung",
    "pruefe_resultierende",
    "elementsteifigkeit",
    "knotenkoordinaten",
    "simp_skalierung",
    "starrkoerpermoden",
    "waehle_loeser",
]
