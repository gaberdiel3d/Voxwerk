# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Spannung je Element aus den Knotenverschiebungen.

Konzept, "Festigkeit": "Spannungen werden im Druckkoordinatensystem aus
sigma_e = C_0 B u am Elementmittelpunkt gebildet."

Und fuer die Schleife: "Spannung je Element sigma_e = rho_e^q * C0 B u_e mit
gedruckter Dichte rho_e und q < p (Startwert q = 0,5 bei p = 3), damit leere
Elemente keine Scheinspannungen erzeugen."

**Warum die Skalierung nicht `rho^p` ist.** Mit p = 3 faellt die Spannung in
halbvollem Material auf ein Achtel -- der Optimierer saehe dort fast keine
Beanspruchung und liesse sie wachsen. Mit q = 0,5 bleibt gut das Siebenfache
davon stehen. Das Konzept nennt unter den typischen Fehlern ausdruecklich:
"Spannung mit rho^p statt rho^q oder in leeren Elementen ausgewertet:
Scheinspannungen in leeren Bereichen, der Optimierer bleibt haengen."

**C_0, nicht C(rho).** Die Konstitutivmatrix ist die des vollen Werkstoffs; die
Dichte steckt allein im Vorfaktor. Das ist der Unterschied zur
Steifigkeitsmatrix, in der `C_min + rho^p (C_ortho - C_min)` steht.

**Warum der Operator uebergeben wird und nicht das Gitter.** Die Zuordnung der
24 Freiheitsgrade je Element kommt aus pyMOTO (`get_dofconnectivity`), und die
Konstitutivmatrix steht ebenfalls am Operator. Beides hier nachzubilden waere
eine zweite Wahrheit -- und eine vertauschte Knotenreihenfolge ist nach dem
Konzept der erste der typischen Fehler: "die Steifigkeitsmatrix bleibt
symmetrisch, aber falsch."
"""

from __future__ import annotations

import numpy as np

from voxwerk.fem.hexaeder import b_matrix_mitte
from voxwerk.fem.operator import FEOperator

# Konzept: "q < p (Startwert q = 0,5 bei p = 3)".
SPANNUNGSEXPONENT = 0.5
STRAFEXPONENT_OBERGRENZE = 3.0

# Die gedruckte Dichte des Ueberhangfilters ueberschiesst 1 um sqrt(eps)/2,
# also um 0,005 bei eps = 1e-4. Das ist bekannt, hergeleitet und harmlos --
# die Pruefung hier darf daran nicht scheitern.
DICHTE_TOLERANZ = 1e-2


def spannungsskalierung(dichte: np.ndarray, q: float = SPANNUNGSEXPONENT) -> np.ndarray:
    """Der Vorfaktor `rho^q` der Spannungsrechnung.

    Args:
        dichte: Die **gedruckte** Dichte je Element, Werte in [0, 1].
        q: Der Spannungsexponent. Muss zwischen 0 (ausschliesslich) und dem
            Strafexponenten p liegen -- bei q >= p verschwindet der Zweck.

    Raises:
        ValueError: bei unbrauchbarem q oder Dichten ausserhalb von [0, 1].
    """
    if not np.isfinite(q) or not 0.0 < q < STRAFEXPONENT_OBERGRENZE:
        raise ValueError(
            f"Der Spannungsexponent q muss zwischen 0 und {STRAFEXPONENT_OBERGRENZE:g} liegen "
            f"(Konzept: q < p, Startwert 0,5), angegeben ist {q}."
        )
    rho = np.asarray(dichte, dtype=np.float64)
    if rho.size and (rho.min() < 0.0 or rho.max() > 1.0 + DICHTE_TOLERANZ):
        raise ValueError(
            f"Die Dichte muss zwischen 0 und 1 liegen, angegeben ist {rho.min():.4g} "
            f"bis {rho.max():.4g}."
        )
    return np.clip(rho, 0.0, 1.0) ** q


def elementspannungen(
    operator: FEOperator,
    u: np.ndarray,
    skalierung: np.ndarray | None = None,
) -> np.ndarray:
    """Spannungsvektor je Element am Elementmittelpunkt.

    Args:
        operator: Das FE-Modell. Liefert Gitter, Konstitutivmatrix und die
            Zuordnung der Freiheitsgrade.
        u: Verschiebungsfeld, Form (ndof,).
        skalierung: Vorfaktor je Element, etwa `rho^q` aus
            `spannungsskalierung`. Ohne Angabe wird nicht skaliert -- das ist
            der Nachweisschritt, der am binarisierten Ergebnis rechnet.

    Returns:
        Spannungen (nel, 6) in Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), in
        MPa. Der Spannungsvektor traegt **keinen** Faktor zwei in den
        Schubtermen -- den traegt nur die Verzerrung (Ingenieurs-Scherung).

    Raises:
        ValueError: bei falschen Formen.
    """
    verschiebung = np.asarray(u, dtype=np.float64).ravel()
    if verschiebung.size != operator.ndof:
        raise ValueError(
            f"Das Verschiebungsfeld braucht {operator.ndof} Freiheitsgrade, angegeben sind "
            f"{verschiebung.size}."
        )

    # Erst C B bilden, dann je Element einmal anwenden: Andersherum (B u je
    # Element, dann C) kaeme dasselbe heraus, aber C B wird nur einmal
    # gebraucht.
    cb = operator.konstitutivmatrix @ b_matrix_mitte(operator.gitter.h_mm)
    spannungen = verschiebung[operator.dofzuordnung] @ cb.T  # (nel, 6)

    if skalierung is not None:
        s = np.asarray(skalierung, dtype=np.float64).ravel()
        if s.size != operator.nel:
            raise ValueError(
                f"Die Skalierung braucht einen Wert je Element ({operator.nel}), angegeben "
                f"sind {s.size}."
            )
        spannungen = spannungen * s[:, None]
    return spannungen
