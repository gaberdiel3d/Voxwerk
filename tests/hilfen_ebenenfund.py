# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein angeklicktes ebenes Flächenstück für Tests, die einen Klick auf Lager oder Kraft nachstellen.

Seit dem 24.11.2026 verlangt `auswahl_aus_klick` für ein Lager und eine Kraft das Flächenstück
(`Ebenenfund`); ohne es gäbe es eine unbegrenzte Ebene, die jede Stelle des Bauteils auf ihr trifft.
"""

from __future__ import annotations

import numpy as np

from voxwerk.ui.flaechen import Ebenenfund


def ebenenfund_bei(punkt, normale, halbe_kanten=(5.0, 5.0)) -> Ebenenfund:
    """Ein Flächenstück um `punkt`, im System, in dem der Klick liegt."""
    n = np.asarray(normale, dtype=np.float64)
    n = n / np.linalg.norm(n)
    a1 = np.cross(n, [1.0, 0.0, 0.0])
    if np.linalg.norm(a1) < 1e-6:
        a1 = np.cross(n, [0.0, 1.0, 0.0])
    a1 = a1 / np.linalg.norm(a1)
    a2 = np.cross(n, a1)
    return Ebenenfund(
        normale=n,
        achse1=a1,
        achse2=a2,
        mittelpunkt_mm=np.asarray(punkt, dtype=np.float64),
        halbe_kanten_mm=np.asarray(halbe_kanten, dtype=np.float64),
        abweichung_mm=0.0,
        dreiecke=2,
    )
