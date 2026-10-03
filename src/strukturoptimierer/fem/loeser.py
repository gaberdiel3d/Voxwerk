"""Lineare Loeser hinter einer gemeinsamen Schnittstelle.

Konzept, "Austauschbare Schnittstellen": "`LinearSolver`: `factorize(K)` und
`solve(rhs)`. Implementierungen: direkter Sparse-Loeser, vorkonditioniertes CG,
Multigrid, spaeter GPU. Die Wahl richtet sich nach Groesse und Speicher; was auf
deinem Rechner gewinnt, entscheidet M0."

M0 hat entschieden (Spike A, siehe docs/befunde.md): **AMG mit den
Starrkoerpermoden als Nahnullraum**. Nicht weil es bei jeder Groesse das
schnellste ist, sondern weil seine Iterationszahl ueber die Groessen flach
bleibt (15 / 19 / 18 bei 16.000 / 57.344 / 153.600 Elementen), waehrend sie bei
CG mit Jacobi waechst (231 / 329 / 500). Der direkte Loeser braucht bei 16.000
Elementen bereits 45 s und 2 GB und scheidet darueber aus.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np
import scipy.sparse as sp

# Bis zu dieser Zahl an Freiheitsgraden ist der direkte Loeser schneller als der
# Aufbau einer AMG-Hierarchie (gemessen in Spike A: bei 7.623 Freiheitsgraden
# 0,55 s direkt). Darueber waechst er zu stark.
GRENZE_DIREKT_NDOF = 12_000

STANDARD_TOLERANZ = 1e-8
STANDARD_MAXIT = 2000


class Loeser(Protocol):
    """Ein faktorisierter oder vorbereiteter Loeser fuer eine feste Matrix."""

    def solve(self, rechte_seite: np.ndarray) -> np.ndarray:
        """Loest K u = rechte_seite."""
        ...


class DirekterLoeser:
    """Direkte Zerlegung mit SciPy (SuperLU).

    Genau, aber Speicher und Zeit wachsen stark. Fuer kleine Aufgaben und als
    Gegenprobe in Tests.
    """

    def __init__(self, k: sp.spmatrix) -> None:
        from scipy.sparse.linalg import splu  # noqa: PLC0415

        self._zerlegung = splu(sp.csc_matrix(k))

    def solve(self, rechte_seite: np.ndarray) -> np.ndarray:
        """Loest K u = rechte_seite."""
        return np.asarray(self._zerlegung.solve(np.asarray(rechte_seite, dtype=np.float64)))


class AmgLoeser:
    """CG mit algebraischem Mehrgitter (pyamg, smoothed aggregation).

    Die Starrkoerpermoden gehen als Nahnullraum ein. Das ist bei elastischen
    Problemen der uebliche Weg und der Grund, warum die Iterationszahl mit der
    Groesse nicht waechst.

    Hinweis: Die Randbedingungen stecken bereits in K (Zeile und Spalte genullt,
    ein Wert auf der Diagonalen). Die Starrkoerpermoden liegen damit nicht mehr
    exakt im Nullraum; als Naeherung sind sie trotzdem richtig und wirksam.
    """

    def __init__(
        self,
        k: sp.spmatrix,
        starrkoerpermoden: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
    ) -> None:
        import pyamg  # noqa: PLC0415

        moden = np.asarray(starrkoerpermoden, dtype=np.float64)
        if moden.ndim != 2 or moden.shape[0] != k.shape[0]:
            raise ValueError(
                f"Die Starrkoerpermoden muessen die Form ({k.shape[0]}, 6) haben, "
                f"angegeben ist {moden.shape}."
            )
        self._hierarchie = pyamg.smoothed_aggregation_solver(sp.csr_matrix(k), B=moden)
        self._toleranz = toleranz
        self._maxit = maxit
        self.iterationen: int | None = None

    def solve(self, rechte_seite: np.ndarray) -> np.ndarray:
        """Loest K u = rechte_seite."""
        verlauf: list[float] = []
        u = self._hierarchie.solve(
            np.asarray(rechte_seite, dtype=np.float64),
            tol=self._toleranz,
            accel="cg",
            residuals=verlauf,
            maxiter=self._maxit,
        )
        self.iterationen = max(len(verlauf) - 1, 0)
        return np.asarray(u)


def starrkoerpermoden(knotenkoordinaten: np.ndarray) -> np.ndarray:
    """Die sechs Starrkoerperbewegungen als Spalten eines (ndof, 6)-Feldes.

    Drei Verschiebungen und drei Drehungen um den Ursprung. Freiheitsgrad =
    3 * Knoten + Richtung.
    """
    koord = np.asarray(knotenkoordinaten, dtype=np.float64)
    if koord.ndim != 2 or koord.shape[1] != 3:
        raise ValueError(
            f"Die Knotenkoordinaten muessen die Form (nknoten, 3) haben, "
            f"angegeben ist {koord.shape}."
        )
    ndof = 3 * koord.shape[0]
    moden = np.zeros((ndof, 6), dtype=np.float64)
    for richtung in range(3):
        moden[richtung::3, richtung] = 1.0
    for achse in range(3):
        omega = np.zeros(3)
        omega[achse] = 1.0
        moden[:, 3 + achse] = np.cross(omega, koord).ravel()
    return moden


def waehle_loeser(
    k: sp.spmatrix,
    knotenkoordinaten: np.ndarray | None = None,
    verfahren: str = "automatisch",
) -> Loeser:
    """Baut den Loeser fuer eine Matrix.

    Args:
        k: Die Systemmatrix, Randbedingungen bereits eingebaut.
        knotenkoordinaten: Form (nknoten, 3); noetig fuer AMG.
        verfahren: "automatisch", "direkt" oder "amg".

    Die automatische Wahl folgt der Messung aus Spike A: unterhalb von
    GRENZE_DIREKT_NDOF Freiheitsgraden der direkte Loeser, darueber AMG.

    Raises:
        ValueError: bei unbekanntem Verfahren oder fehlenden Koordinaten.
    """
    if verfahren not in ("automatisch", "direkt", "amg"):
        raise ValueError(
            f"Unbekanntes Loeserverfahren '{verfahren}'. Moeglich sind 'automatisch', "
            "'direkt' und 'amg'."
        )
    if verfahren == "automatisch":
        verfahren = "direkt" if k.shape[0] < GRENZE_DIREKT_NDOF else "amg"

    if verfahren == "direkt":
        return DirekterLoeser(k)

    if knotenkoordinaten is None:
        raise ValueError(
            "AMG braucht die Knotenkoordinaten fuer die Starrkoerpermoden; es wurden keine "
            "uebergeben."
        )
    return AmgLoeser(k, starrkoerpermoden(knotenkoordinaten))
