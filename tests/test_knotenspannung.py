# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gemittelte Knotenspannung an der Oberfläche -- die Auswertung des Nachweises am Netz.

Konzept, Nachweis, Auswertung (Nutzerentscheidung 30.11.2026): Bewertet wird die gemittelte
Knotenspannung an der Oberfläche. Bei quadratischen Tetraedern ist die Dehnung im Element linear;
die Spannung an den vier Ecken folgt exakt aus der Lösung. Je Knoten wird sie volumengewichtet
über die angrenzenden Tetraeder gemittelt; ein Knoten zählt nur, wenn alle angrenzenden
Tetraeder außerhalb der Ausnahmezone liegen.

Geprüft wird gegen **bekannte Felder** (homogen, linear veränderliche Dehnung), gegen eine
Handrechnung des Mittels und gegen den bisherigen Wert in der Elementmitte, nicht gegen sich
selbst. Die Ecken sind die Stelle, an der eine vertauschte Knotenreihenfolge still falsche Werte
gäbe -- deshalb ein Feld, dessen Wert an jeder Ecke ein anderer ist.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("skfem")

from hilfen import PLA_TET  # noqa: E402

from voxwerk.material import steifigkeit  # noqa: E402
from voxwerk.validation.festigkeit_netz import (  # noqa: E402
    bewertbare_randknoten,
    knotenmittel,
    tetvolumen,
)
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    dof_richtungen,
    doflagen,
    eckspannungen,
    exakter_quadraturgrad,
    quadernetz,
    tetspannungen,
)

C = steifigkeit(PLA_TET)


@pytest.fixture(scope="module")
def basis():
    knoten, tet = quadernetz((2.0, 3.0, 4.0), (2, 2, 3))
    return baue_basis(knoten, tet, ordnung=2, quadraturgrad=exakter_quadraturgrad(2))


def _feld(basis, funktion) -> np.ndarray:
    """Freiheitsgrade eines Verschiebungsfelds `funktion(x) -> (N, 3)` (P2 interpoliert exakt bis
    Grad 2)."""
    lage = doflagen(basis)
    return funktion(lage)[np.arange(basis.N), dof_richtungen(basis)]


def _ecken(basis) -> np.ndarray:
    """Koordinaten der Ecken je Tetraeder, Form (n, 4, 3), in der Reihenfolge von `mesh.t`."""
    return basis.mesh.p.T[basis.mesh.t[:4].T]


class TestEckspannungen:
    def test_in_bloecken_dasselbe_wie_am_stueck(self, basis, monkeypatch):
        from voxwerk.validation import tetraeder_fe

        u = np.random.default_rng(4).normal(size=basis.N)
        am_stueck = eckspannungen(basis, u, C)
        monkeypatch.setattr(tetraeder_fe, "ECKSPANNUNG_BLOCK", 7)  # 72 Tetraeder, Rest 2
        assert np.array_equal(eckspannungen(basis, u, C), am_stueck)

    def test_ein_homogenes_feld_gibt_an_jeder_ecke_dieselbe_spannung(self, basis):
        dehnung = np.array([1e-3, -2e-4, 3e-4, 0.0, 5e-4, 0.0])  # Voigt, Ingenieursscherung

        def u(x):
            # u_x = e_xx x + gamma_xz z, u_y = e_yy y, u_z = e_zz z
            return np.column_stack(
                [
                    dehnung[0] * x[:, 0] + dehnung[4] * x[:, 2],
                    dehnung[1] * x[:, 1],
                    dehnung[2] * x[:, 2],
                ]
            )

        s = eckspannungen(basis, _feld(basis, u), C)
        assert s.shape == (basis.mesh.t.shape[1], 4, 6)
        np.testing.assert_allclose(s, np.broadcast_to(C @ dehnung, s.shape), rtol=1e-10, atol=1e-10)

    def test_eine_linear_veraenderliche_dehnung_steht_an_der_richtigen_ecke(self, basis):
        """u_x = a x^2 -> eps_xx = 2 a x: jede Ecke hat ihren eigenen Wert."""
        a = 1e-3
        s = eckspannungen(
            basis,
            _feld(
                basis,
                lambda x: np.column_stack([a * x[:, 0] ** 2, np.zeros(len(x)), np.zeros(len(x))]),
            ),
            C,
        )
        x = _ecken(basis)[..., 0]
        erwartet = C[:, 0][None, None, :] * (2.0 * a * x)[..., None]
        np.testing.assert_allclose(s, erwartet, rtol=1e-9, atol=1e-12)

    def test_das_mittel_der_ecken_ist_der_wert_in_der_mitte(self, basis):
        """Bei linearer Dehnung ist das Eckenmittel der Wert im Schwerpunkt, also der bisherige
        Wert je Tetraeder (`tetspannungen`, Mittel über die Integrationspunkte)."""
        rng = np.random.default_rng(3)
        u = rng.standard_normal(basis.N) * 1e-3
        np.testing.assert_allclose(
            eckspannungen(basis, u, C).mean(axis=1),
            tetspannungen(basis, u, C),
            rtol=1e-9,
            atol=1e-9,
        )

    def test_falsche_formen_werden_gemeldet(self, basis):
        with pytest.raises(ValueError, match="6x6"):
            eckspannungen(basis, np.zeros(basis.N), np.eye(3))
        with pytest.raises(ValueError, match="Freiheitsgrad"):
            eckspannungen(basis, np.zeros(basis.N - 1), C)


class TestKnotenmittel:
    def test_von_hand_nachgerechnet(self, basis):
        n_tet = basis.mesh.t.shape[1]
        eck = np.zeros((n_tet, 4, 6))
        eck[:, :, 0] = np.arange(n_tet, dtype=float)[:, None]  # je Tetraeder ein Wert
        eck[:, 2, 1] = 7.0  # und an Ecke 2 ein eigener
        vol = tetvolumen(basis)
        t = basis.mesh.t[:4].T
        erwartet = np.zeros((basis.mesh.p.shape[1], 6))
        for knoten in range(basis.mesh.p.shape[1]):
            zeilen, ecken = np.nonzero(t == knoten)
            gewicht = vol[zeilen]
            erwartet[knoten] = (eck[zeilen, ecken, :] * gewicht[:, None]).sum(0) / gewicht.sum()
        np.testing.assert_allclose(knotenmittel(basis, eck), erwartet, rtol=1e-12)

    def test_ein_homogenes_feld_bleibt_homogen(self, basis):
        eck = np.broadcast_to(np.arange(6.0), (basis.mesh.t.shape[1], 4, 6))
        np.testing.assert_allclose(
            knotenmittel(basis, eck), np.broadcast_to(np.arange(6.0), (basis.mesh.p.shape[1], 6))
        )

    def test_falsche_form_wird_gemeldet(self, basis):
        with pytest.raises(ValueError, match="Form"):
            knotenmittel(basis, np.zeros((basis.mesh.t.shape[1], 6)))


class TestBewertbareRandknoten:
    def test_innere_knoten_zaehlen_nicht(self, basis):
        alle = np.ones(basis.mesh.t.shape[1], dtype=bool)
        b = bewertbare_randknoten(basis, alle)
        rand = np.zeros(basis.mesh.p.shape[1], dtype=bool)
        rand[basis.mesh.boundary_nodes()] = True
        np.testing.assert_array_equal(b, rand)
        assert (~rand).any(), "das Testnetz muss innere Knoten haben"

    def test_ein_ausgenommener_nachbar_nimmt_den_knoten_mit(self, basis):
        """Sonst trägt die Singularität eines starr gehaltenen Lagers in die Knoten am Zonenrand
        (gemessen am x_achse_test, 30.11.2026: 0,309 statt 0,142)."""
        bewertbar = np.ones(basis.mesh.t.shape[1], dtype=bool)
        bewertbar[0] = False
        b = bewertbare_randknoten(basis, bewertbar)
        assert not b[basis.mesh.t[:4, 0]].any()
        rand = np.zeros(basis.mesh.p.shape[1], dtype=bool)
        rand[basis.mesh.boundary_nodes()] = True
        andere = rand.copy()
        andere[basis.mesh.t[:4, 0]] = False
        nachbarn_von_0 = np.isin(np.arange(len(rand)), basis.mesh.t[:4, 0])
        np.testing.assert_array_equal(b, rand & ~nachbarn_von_0)
        assert andere.any()

    def test_falsche_laenge_wird_gemeldet(self, basis):
        with pytest.raises(ValueError, match="Tetraeder"):
            bewertbare_randknoten(basis, np.ones(3, dtype=bool))
