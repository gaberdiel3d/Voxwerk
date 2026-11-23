# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zur Elementsteifigkeitsmatrix des trilinearen Hexaeders (H8).

Pflichttests nach Konzept, M1: "Symmetrie und Rang 18 der Elementmatrix;
Starrkoerperbewegung ohne Energie; Skalierung mit h; Patchtest bei konstanter
Dehnung; ... pyMOTO-Gegenprobe (uebersprungen, wenn pyMOTO fehlt)".

Dazu die Fallen aus "Typische Fehler":
- "Reihenfolge der lokalen Knoten oder der Freiheitsgrade vertauscht: die
  Steifigkeitsmatrix bleibt symmetrisch, aber falsch."
- "Ingenieurs- und Tensor-Scherung verwechselt: Faktor 2 in den Schubtermen."
"""

from __future__ import annotations

import numpy as np
import pytest
from hilfen_pymoto import pymoto_oder_ueberspringen

from voxwerk.fem.hexaeder import (
    GAUSS_PUNKTE,
    LOKALE_KNOTEN,
    b_matrizen,
    elementsteifigkeit,
    knotenkoordinaten,
)
from voxwerk.material import OrthotropeKennwerte, steifigkeit

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
C_ORTHO = steifigkeit(PLA)

E_ISO, NU_ISO = 1.0, 0.3
ISOTROP = OrthotropeKennwerte(
    E1_MPa=E_ISO, E3_MPa=E_ISO, nu12=NU_ISO, nu13=NU_ISO, G13_MPa=E_ISO / (2.0 * (1.0 + NU_ISO))
)
C_ISO = steifigkeit(ISOTROP)


# --------------------------------------------------------------------------- #
# Nummerierung
# --------------------------------------------------------------------------- #


def test_lokale_knotenreihenfolge_ist_x_dann_y_dann_z() -> None:
    """Konzept: "x am schnellsten, dann y, dann z. Lokale Hexaeder-Knoten in
    derselben Reihenfolge (identisch zu pyMOTO)".
    """
    erwartet = [
        (-1, -1, -1),
        (1, -1, -1),
        (-1, 1, -1),
        (1, 1, -1),
        (-1, -1, 1),
        (1, -1, 1),
        (-1, 1, 1),
        (1, 1, 1),
    ]
    assert [tuple(k) for k in LOKALE_KNOTEN] == erwartet


def test_knotenkoordinaten_liegen_im_wuerfel() -> None:
    h = 2.5
    koord = knotenkoordinaten(h)
    assert koord.shape == (8, 3)
    assert koord.min() == 0.0
    assert koord.max() == pytest.approx(h)
    # Der erste Knoten liegt im Ursprung, der letzte in der gegenueberliegenden Ecke.
    assert np.allclose(koord[0], [0.0, 0.0, 0.0])
    assert np.allclose(koord[7], [h, h, h])


def test_acht_gausspunkte() -> None:
    """2x2x2 Gauss-Punkte, wie im Konzept festgelegt."""
    assert GAUSS_PUNKTE.shape == (8, 3)
    assert np.allclose(np.abs(GAUSS_PUNKTE), 1.0 / np.sqrt(3.0))


# --------------------------------------------------------------------------- #
# Grundeigenschaften der Elementmatrix
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
def test_elementmatrix_ist_symmetrisch(c: np.ndarray) -> None:
    k = elementsteifigkeit(c, 1.0)
    assert k.shape == (24, 24)
    assert np.allclose(k, k.T, rtol=1e-12, atol=1e-14)


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
def test_elementmatrix_hat_rang_18(c: np.ndarray) -> None:
    """24 Freiheitsgrade minus sechs Starrkoerperbewegungen."""
    k = elementsteifigkeit(c, 1.0)
    assert np.linalg.matrix_rank(k, tol=1e-9 * np.abs(k).max()) == 18


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
def test_elementmatrix_ist_positiv_semidefinit(c: np.ndarray) -> None:
    k = elementsteifigkeit(c, 1.0)
    kleinster = float(np.linalg.eigvalsh(k).min())
    assert kleinster > -1e-9 * float(np.abs(k).max())


def starrkoerperbewegungen(h: float) -> np.ndarray:
    """Die sechs Starrkoerperbewegungen als Spalten eines (24, 6)-Feldes."""
    koord = knotenkoordinaten(h)
    moden = np.zeros((24, 6))
    for richtung in range(3):
        moden[richtung::3, richtung] = 1.0
    # Drehungen um x, y, z durch den Ursprung: u = omega x r
    for achse in range(3):
        omega = np.zeros(3)
        omega[achse] = 1.0
        moden[:, 3 + achse] = np.cross(omega, koord).ravel()
    return moden


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
@pytest.mark.parametrize("h", [0.5, 1.0, 3.7])
def test_starrkoerperbewegung_erzeugt_keine_energie(c: np.ndarray, h: float) -> None:
    """Konzept, Pflichttest: "Starrkoerperbewegung ohne Energie"."""
    k = elementsteifigkeit(c, h)
    moden = starrkoerperbewegungen(h)
    massstab = float(np.abs(k).max()) * float(np.abs(moden).max()) ** 2
    for spalte in range(moden.shape[1]):
        u = moden[:, spalte]
        assert abs(float(u @ k @ u)) < 1e-10 * massstab
        assert np.max(np.abs(k @ u)) < 1e-10 * float(np.abs(k).max()) * np.abs(u).max()


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
def test_elementmatrix_waechst_linear_mit_h(c: np.ndarray) -> None:
    """Konzept: "Bei kubischen Elementen und fester Konstitutivmatrix ist K_e
    proportional zu h (B proportional 1/h, Volumen proportional h^3)".
    """
    k1 = elementsteifigkeit(c, 1.0)
    for h in (0.25, 2.0, 7.5):
        assert np.allclose(elementsteifigkeit(c, h), h * k1, rtol=1e-12)


# --------------------------------------------------------------------------- #
# Patchtest und Scherungs-Konvention
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("h", [1.0, 2.5])
def test_patchtest_konstante_dehnung(h: float) -> None:
    """Konzept, Pflichttest: "Patchtest bei konstanter Dehnung".

    Wird den Knoten ein Verschiebungsfeld u = E x aufgezwungen, muss an jedem
    Gauss-Punkt genau die Dehnung E herauskommen -- in Voigt-Schreibweise mit
    Ingenieurs-Scherung. Dieser Test faellt sofort auf, wenn der Faktor 2 in
    den Schubtermen fehlt oder doppelt steckt.
    """
    rng = np.random.default_rng(3)
    # Ein beliebiger, aber fester konstanter Dehnungszustand (Tensor).
    e = rng.normal(size=(3, 3)) * 1e-3
    e = 0.5 * (e + e.T)
    erwartet_voigt = np.array([e[0, 0], e[1, 1], e[2, 2], 2 * e[1, 2], 2 * e[0, 2], 2 * e[0, 1]])

    koord = knotenkoordinaten(h)
    u = (koord @ e.T).ravel()  # u_i = E_ij x_j, Knoten fuer Knoten

    for b in b_matrizen(h):
        assert np.allclose(b @ u, erwartet_voigt, rtol=1e-10, atol=1e-14)


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
def test_spannung_bei_konstanter_dehnung(c: np.ndarray) -> None:
    """Aus konstanter Dehnung muss die Spannung C mal Dehnung folgen."""
    h = 1.3
    dehnung = np.array([1e-3, -4e-4, 2e-4, 3e-4, -1e-4, 5e-4])
    # Verschiebungsfeld zu dieser Voigt-Dehnung (Ingenieurs-Scherung beachten).
    e = np.array(
        [
            [dehnung[0], dehnung[5] / 2, dehnung[4] / 2],
            [dehnung[5] / 2, dehnung[1], dehnung[3] / 2],
            [dehnung[4] / 2, dehnung[3] / 2, dehnung[2]],
        ]
    )
    u = (knotenkoordinaten(h) @ e.T).ravel()
    for b in b_matrizen(h):
        assert np.allclose(c @ (b @ u), c @ dehnung, rtol=1e-10)


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
def test_energie_bei_konstanter_dehnung_stimmt_mit_der_handrechnung(c: np.ndarray) -> None:
    """u^T K u muss das Volumenintegral von eps^T C eps sein, also V * eps^T C eps."""
    h = 1.7
    dehnung = np.array([1e-3, -4e-4, 2e-4, 3e-4, -1e-4, 5e-4])
    e = np.array(
        [
            [dehnung[0], dehnung[5] / 2, dehnung[4] / 2],
            [dehnung[5] / 2, dehnung[1], dehnung[3] / 2],
            [dehnung[4] / 2, dehnung[3] / 2, dehnung[2]],
        ]
    )
    u = (knotenkoordinaten(h) @ e.T).ravel()
    k = elementsteifigkeit(c, h)
    erwartet = h**3 * float(dehnung @ c @ dehnung)
    assert float(u @ k @ u) == pytest.approx(erwartet, rel=1e-10)


# --------------------------------------------------------------------------- #
# Gegenprobe mit pyMOTO
# --------------------------------------------------------------------------- #


def test_gegenprobe_mit_pymoto() -> None:
    """Konzept, Pflichttest: "pyMOTO-Gegenprobe (uebersprungen, wenn pyMOTO fehlt)".

    pyMOTO baut seine eigene isotrope Elementmatrix. Stimmt unsere damit
    ueberein, sind Knotenreihenfolge, Freiheitsgradreihenfolge, Voigt-Reihenfolge
    und die Scherungs-Konvention gleich -- das ist die Voraussetzung dafuer,
    unsere orthotrope Matrix in `AssembleGeneral` einhaengen zu koennen.
    """
    pym = pymoto_oder_ueberspringen()
    domain = pym.VoxelDomain(1, 1, 1)
    ihre = pym.AssembleStiffness(domain, e_modulus=E_ISO, poisson_ratio=NU_ISO).stiffness_element
    unsere = elementsteifigkeit(C_ISO, 1.0)
    assert np.allclose(unsere, ihre, rtol=1e-10, atol=1e-12 * np.abs(ihre).max())


def test_knotenreihenfolge_stimmt_mit_pymoto() -> None:
    pym = pymoto_oder_ueberspringen()
    domain = pym.VoxelDomain(1, 1, 1)
    assert [tuple(n) for n in domain.node_numbering] == [tuple(k) for k in LOKALE_KNOTEN]


# --------------------------------------------------------------------------- #
# Fehlerhafte Eingaben
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("h", [0.0, -1.0, float("nan")])
def test_unsinnige_kantenlaenge_wird_abgewiesen(h: float) -> None:
    with pytest.raises(ValueError, match="Kantenlänge"):
        elementsteifigkeit(C_ISO, h)


def test_falsch_geformte_konstitutivmatrix_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="6x6"):
        elementsteifigkeit(np.eye(3), 1.0)


def test_unsymmetrische_konstitutivmatrix_wird_abgewiesen() -> None:
    c = C_ISO.copy()
    c[0, 1] += 1.0
    with pytest.raises(ValueError, match="symmetrisch"):
        elementsteifigkeit(c, 1.0)
