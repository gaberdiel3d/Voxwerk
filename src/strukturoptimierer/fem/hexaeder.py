"""Trilineares Hexaeder (H8) mit 2x2x2 Gauss-Punkten.

Konzept, "FE-Diskretisierung": "Regelmaessiges Gitter der Kantenlaenge h,
trilineares Hexaeder (H8) mit 2x2x2 Gauss-Punkten. Bei kubischen Elementen und
fester Konstitutivmatrix ist K_e proportional zu h (B proportional 1/h, Volumen
proportional h^3); die Einheitsmatrix wird einmal berechnet."

Konventionen (verbindlich, siehe CLAUDE.md):
- Lokale Knoten: x am schnellsten, dann y, dann z -- identisch zu pyMOTO.
- Freiheitsgrad = 3 * Knoten + Richtung.
- Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), Schub als Ingenieurs-Scherung.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

# Lokale Knoten in natuerlichen Koordinaten (xi, eta, zeta) aus {-1, +1}.
# Reihenfolge: x am schnellsten, dann y, dann z.
LOKALE_KNOTEN: np.ndarray = np.array(
    [
        [-1, -1, -1],
        [+1, -1, -1],
        [-1, +1, -1],
        [+1, +1, -1],
        [-1, -1, +1],
        [+1, -1, +1],
        [-1, +1, +1],
        [+1, +1, +1],
    ],
    dtype=np.int8,
)

_G = 1.0 / math.sqrt(3.0)
# 2x2x2 Gauss-Punkte, in derselben Reihenfolge wie die Knoten. Alle Gewichte sind 1.
GAUSS_PUNKTE: np.ndarray = _G * LOKALE_KNOTEN.astype(np.float64)

ANZAHL_KNOTEN = 8
ANZAHL_FREIHEITSGRADE = 24


def knotenkoordinaten(h: float) -> np.ndarray:
    """Koordinaten der acht Knoten eines Wuerfels der Kantenlaenge h.

    Der Ursprung liegt in der Ecke des Elements, nicht in seiner Mitte: So
    entsprechen die Koordinaten unmittelbar der Lage im Gitter.
    """
    _pruefe_kantenlaenge(h)
    return (LOKALE_KNOTEN.astype(np.float64) + 1.0) * 0.5 * h


def _pruefe_kantenlaenge(h: float) -> None:
    if not math.isfinite(h) or h <= 0.0:
        raise ValueError(f"Die Kantenlaenge h muss eine positive Zahl sein, angegeben ist {h}.")


def _pruefe_konstitutivmatrix(c: np.ndarray) -> None:
    if c.shape != (6, 6):
        raise ValueError(f"Die Konstitutivmatrix muss 6x6 sein (Voigt), angegeben ist {c.shape}.")
    if not np.allclose(c, c.T, rtol=1e-10, atol=1e-12 * max(float(np.abs(c).max()), 1.0)):
        raise ValueError("Die Konstitutivmatrix muss symmetrisch sein.")


@lru_cache(maxsize=4)
def _b_matrizen_einheit() -> np.ndarray:
    """Die acht B-Matrizen fuer einen Wuerfel der Kantenlaenge 1.

    Form (8, 6, 24): je Gauss-Punkt eine 6x24-Matrix. Fuer eine andere
    Kantenlaenge h gilt B(h) = B(1) / h, weil die Ableitungen nach der Laenge
    skalieren.
    """
    b_alle = np.zeros((ANZAHL_KNOTEN, 6, ANZAHL_FREIHEITSGRADE), dtype=np.float64)
    vorzeichen = LOKALE_KNOTEN.astype(np.float64)  # (8, 3)

    for g, (xi, eta, zeta) in enumerate(GAUSS_PUNKTE):
        natuerlich = np.array([xi, eta, zeta])
        # Ableitungen der Formfunktionen nach (xi, eta, zeta), Form (8, 3).
        # N_n = 1/8 (1 + xi_n xi)(1 + eta_n eta)(1 + zeta_n zeta)
        faktoren = 1.0 + vorzeichen * natuerlich  # (8, 3)
        dn_nat = np.empty((ANZAHL_KNOTEN, 3), dtype=np.float64)
        for richtung in range(3):
            andere = [a for a in range(3) if a != richtung]
            dn_nat[:, richtung] = (
                0.125 * vorzeichen[:, richtung] * faktoren[:, andere[0]] * faktoren[:, andere[1]]
            )
        # Jacobi-Matrix eines Wuerfels der Kante 1: J = (1/2) I, also d/dx = 2 d/dxi.
        dn = 2.0 * dn_nat  # (8, 3), Ableitungen nach x, y, z

        b = b_alle[g]
        for knoten in range(ANZAHL_KNOTEN):
            dx, dy, dz = dn[knoten]
            spalte = 3 * knoten
            # Normalanteile
            b[0, spalte + 0] = dx
            b[1, spalte + 1] = dy
            b[2, spalte + 2] = dz
            # Schub als Ingenieurs-Scherung: gamma_yz = du_y/dz + du_z/dy usw.
            b[3, spalte + 1] = dz
            b[3, spalte + 2] = dy
            b[4, spalte + 0] = dz
            b[4, spalte + 2] = dx
            b[5, spalte + 0] = dy
            b[5, spalte + 1] = dx
    return b_alle


def b_matrizen(h: float) -> np.ndarray:
    """Die acht B-Matrizen fuer einen Wuerfel der Kantenlaenge h, Form (8, 6, 24)."""
    _pruefe_kantenlaenge(h)
    return _b_matrizen_einheit() / h


@lru_cache(maxsize=1)
def _b_matrix_mitte_einheit() -> np.ndarray:
    """Die B-Matrix im Elementmittelpunkt (xi = eta = zeta = 0), Kante 1.

    **Warum nicht einer der Gauss-Punkte.** Das Konzept bewertet die Spannung
    "am Elementmittelpunkt" (Abschnitt "Festigkeit"), und der Mittelpunkt ist
    keiner der acht Gauss-Punkte. Im Mittelpunkt sind die
    Formfunktionsableitungen am einfachsten: Von
    `dN_n/dx = 1/4 * xi_n * (1 + eta_n eta)(1 + zeta_n zeta)` bleibt bei
    (0, 0, 0) genau `xi_n / 4` uebrig.

    Nebenbei ist diese Matrix auch das Mittel der acht Gauss-Matrizen -- die
    gemischten Glieder heben sich ueber die symmetrisch liegenden Punkte weg.
    Ein Test prueft das: Stimmen die beiden Wege nicht ueberein, ist eine der
    beiden Rechnungen falsch.
    """
    b = np.zeros((6, ANZAHL_FREIHEITSGRADE), dtype=np.float64)
    vorzeichen = LOKALE_KNOTEN.astype(np.float64)  # (8, 3)
    # Jacobi-Matrix eines Wuerfels der Kante 1: J = (1/2) I, also d/dx = 2 d/dxi.
    dn = 2.0 * 0.125 * vorzeichen  # (8, 3), Ableitungen nach x, y, z

    for knoten in range(ANZAHL_KNOTEN):
        dx, dy, dz = dn[knoten]
        spalte = 3 * knoten
        b[0, spalte + 0] = dx
        b[1, spalte + 1] = dy
        b[2, spalte + 2] = dz
        # Schub als Ingenieurs-Scherung: gamma_yz = du_y/dz + du_z/dy usw.
        b[3, spalte + 1] = dz
        b[3, spalte + 2] = dy
        b[4, spalte + 0] = dz
        b[4, spalte + 2] = dx
        b[5, spalte + 0] = dy
        b[5, spalte + 1] = dx
    return b


def b_matrix_mitte(h: float) -> np.ndarray:
    """Die B-Matrix im Mittelpunkt eines Wuerfels der Kantenlaenge h, Form (6, 24).

    Wie bei `b_matrizen` gilt `B(h) = B(1) / h`.
    """
    _pruefe_kantenlaenge(h)
    return _b_matrix_mitte_einheit() / h


def elementsteifigkeit(c: np.ndarray, h: float) -> np.ndarray:
    """Elementsteifigkeitsmatrix (24, 24) eines Wuerfels der Kantenlaenge h.

    Args:
        c: Konstitutivmatrix (6, 6) in Voigt-Reihenfolge, in MPa.
        h: Kantenlaenge des Wuerfels in mm.

    Returns:
        Die Elementsteifigkeitsmatrix in N/mm.

    Die Matrix waechst linear mit h. Berechnet wird sie fuer h = 1 und dann
    skaliert -- das ist nicht nur schneller, sondern haelt die Rechnung auch
    frei von Rundungsunterschieden zwischen verschiedenen Kantenlaengen.

    Raises:
        ValueError: bei unsinniger Kantenlaenge oder falsch geformter oder
            unsymmetrischer Konstitutivmatrix.
    """
    _pruefe_kantenlaenge(h)
    c = np.asarray(c, dtype=np.float64)
    _pruefe_konstitutivmatrix(c)

    # Fuer h = 1: Determinante der Jacobi-Matrix ist (1/2)^3, alle acht Gewichte sind 1.
    b_einheit = _b_matrizen_einheit()
    k_einheit = np.zeros((ANZAHL_FREIHEITSGRADE, ANZAHL_FREIHEITSGRADE), dtype=np.float64)
    for b in b_einheit:
        k_einheit += b.T @ c @ b
    k_einheit *= 0.125

    # Symmetrie gegen Rundungsfehler absichern.
    k_einheit = 0.5 * (k_einheit + k_einheit.T)
    return h * k_einheit


def elementvolumen(h: float) -> float:
    """Volumen eines Wuerfelelements in mm^3."""
    _pruefe_kantenlaenge(h)
    return h**3
