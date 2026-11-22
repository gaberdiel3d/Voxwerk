# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Spannungsbild: von Mises in MPa je Element, am Original und am optimierten Teil (Roadmap 2.2).

Nutzer (08.11.2026): "ohne Verformung und die Einheit in MPa", Original und optimiert, gleiche
Farbskala. Gerechnet wird am Voxelmodell mit den vorhandenen Bausteinen (`FEOperator`,
`elementspannungen`); von Mises ist die Vergleichsspannung des Spannungstensors.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_festigkeitspruefung import zugblock

from voxwerk.strength.spannungsbild import (
    Spannungsbild,
    spannungsbild,
    von_mises,
)


class TestVonMises:
    def test_einachsiger_zug_ist_die_spannung_selbst(self) -> None:
        s = np.array([[100.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
        assert von_mises(s)[0] == pytest.approx(100.0)

    def test_reiner_schub_ist_wurzel_drei_mal_tau(self) -> None:
        for stelle in (3, 4, 5):  # yz, xz, xy
            s = np.zeros((1, 6))
            s[0, stelle] = 50.0
            assert von_mises(s)[0] == pytest.approx(50.0 * np.sqrt(3.0))

    def test_allseitiger_druck_ist_null(self) -> None:
        s = np.array([[-30.0, -30.0, -30.0, 0.0, 0.0, 0.0]])
        assert von_mises(s)[0] == pytest.approx(0.0, abs=1e-12)

    def test_zwei_achsig_gleich_ist_die_spannung(self) -> None:
        s = np.array([[40.0, 40.0, 0.0, 0.0, 0.0, 0.0]])
        assert von_mises(s)[0] == pytest.approx(40.0)

    def test_falsche_form_wird_abgelehnt(self) -> None:
        with pytest.raises(ValueError, match="sechs"):
            von_mises(np.zeros((3, 5)))


class TestSpannungsbild:
    def test_zugblock_hat_ueberall_die_spannung_sigma0(self) -> None:
        aufgabe = zugblock(5.0)
        bild = spannungsbild(aufgabe, np.ones(aufgabe.gitter.nel))
        assert isinstance(bild, Spannungsbild)
        assert bild.original == pytest.approx(5.0, rel=1e-6)
        assert bild.optimiert == pytest.approx(5.0, rel=1e-6)

    def test_ein_leeres_element_hat_null_spannung(self) -> None:
        aufgabe = zugblock(5.0)
        dichte = np.ones(aufgabe.gitter.nel)
        dichte[0] = 0.0
        bild = spannungsbild(aufgabe, dichte)
        assert bild.optimiert[0] == 0.0
        assert bild.original[0] > 0.0  # im Original ist das Element noch da

    def test_weniger_material_hat_hoehere_spannung(self) -> None:
        """Im Mittelteil halbiert sich der Querschnitt. Die Lastfläche am Ende bleibt erhalten."""
        aufgabe = zugblock(5.0, nelx=4, nely=2, nelz=7)
        g = aufgabe.gitter
        dichte = np.ones(g.nel).reshape(g.nelz, g.nely, g.nelx)
        dichte[1:-1, :, 2:] = 0.0
        bild = spannungsbild(aufgabe, dichte.ravel())
        assert bild.optimiert.max() > bild.original.max()

    def test_die_skala_ist_fuer_beide_gleich(self) -> None:
        aufgabe = zugblock(5.0, nelx=4, nely=2, nelz=7)
        g = aufgabe.gitter
        dichte = np.ones(g.nel).reshape(g.nelz, g.nely, g.nelx)
        dichte[1:-1, :, 2:] = 0.0
        bild = spannungsbild(aufgabe, dichte.ravel())
        assert bild.skala_max == pytest.approx(max(bild.original.max(), bild.optimiert.max()))

    def test_falsche_laenge_des_dichtefelds_wird_abgelehnt(self) -> None:
        with pytest.raises(ValueError, match="Elemente"):
            spannungsbild(zugblock(5.0), np.ones(3))

    def test_mehrere_lastfaelle_gelten_als_huellkurve(self) -> None:
        """Je Element zählt der größte Wert über die Lastfälle."""
        from dataclasses import replace

        from voxwerk.core.problem import Lastfall

        aufgabe = zugblock(5.0)
        zweiter = Lastfall(2, aufgabe.lastfaelle[0].kraft_N * 2.0)
        aufgabe2 = replace(aufgabe, lastfaelle=(aufgabe.lastfaelle[0], zweiter))
        bild = spannungsbild(aufgabe2, np.ones(aufgabe.gitter.nel))
        assert bild.optimiert == pytest.approx(10.0, rel=1e-6)


class TestWerteAmNetz:
    """Die Elementwerte auf die Knoten eines Netzes übertragen (für das gefärbte Bauteil)."""

    @staticmethod
    def _gitter(n: int = 4):
        from voxwerk.core import Gitter

        return Gitter(n, n, n, h_mm=1.0, ursprung_mm=(0.0, 0.0, 0.0))

    def test_ein_konstantes_feld_gibt_ueberall_den_wert(self) -> None:
        from voxwerk.strength.spannungsbild import werte_am_netz

        g = self._gitter()
        wert = np.full(g.nel, 7.0)
        punkte = np.array([[0.0, 0.0, 0.0], [2.0, 2.0, 2.0], [4.0, 4.0, 4.0], [1.3, 0.2, 3.9]])
        assert werte_am_netz(punkte, wert, g) == pytest.approx(7.0)

    def test_leere_nachbarn_zaehlen_nicht_in_den_mittelwert(self) -> None:
        from voxwerk.strength.spannungsbild import werte_am_netz

        g = self._gitter()
        wert = np.zeros(g.nel).reshape(g.nelz, g.nely, g.nelx)
        wert[:, :, :2] = 10.0  # die linke Hälfte trägt
        # Ein Knoten an der Grenze x = 2 hat Nachbarn mit 10 und mit 0: Mittel nur über 10
        ergebnis = werte_am_netz(np.array([[2.0, 2.0, 2.0]]), wert.ravel(), g)
        assert ergebnis[0] == pytest.approx(10.0)

    def test_ohne_material_in_der_naehe_ist_der_wert_null(self) -> None:
        from voxwerk.strength.spannungsbild import werte_am_netz

        g = self._gitter()
        wert = np.zeros(g.nel)
        assert werte_am_netz(np.array([[2.0, 2.0, 2.0]]), wert, g)[0] == 0.0

    def test_punkte_ausserhalb_des_gitters_werden_zum_rand_gezogen(self) -> None:
        from voxwerk.strength.spannungsbild import werte_am_netz

        g = self._gitter()
        wert = np.full(g.nel, 3.0)
        assert werte_am_netz(np.array([[-5.0, 2.0, 99.0]]), wert, g)[0] == pytest.approx(3.0)


class TestAblage:
    def test_schreiben_und_lesen_ergibt_dasselbe(self, tmp_path) -> None:
        from voxwerk.strength.spannungsbild import (
            lies_spannungsbild,
            schreibe_spannungsbild,
        )

        aufgabe = zugblock(5.0)
        bild = spannungsbild(aufgabe, np.ones(aufgabe.gitter.nel))
        datei = tmp_path / "spannung.npz"
        schreibe_spannungsbild(datei, bild, aufgabe.gitter)
        gelesen, gitter = lies_spannungsbild(datei)
        assert np.allclose(gelesen.original, bild.original, rtol=1e-6)  # float32 in der Datei
        assert np.allclose(gelesen.optimiert, bild.optimiert, rtol=1e-6)
        assert (gitter.nelx, gitter.nely, gitter.nelz) == (
            aufgabe.gitter.nelx,
            aufgabe.gitter.nely,
            aufgabe.gitter.nelz,
        )
        assert gitter.h_mm == aufgabe.gitter.h_mm

    def test_eine_fehlende_datei_wird_gemeldet(self, tmp_path) -> None:
        from voxwerk.strength.spannungsbild import lies_spannungsbild

        with pytest.raises(ValueError, match="gibt es nicht"):
            lies_spannungsbild(tmp_path / "weg.npz")
