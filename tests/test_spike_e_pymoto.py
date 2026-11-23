# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bindet Spike E in die Testsuite ein.

Geprueft wird vor allem das Modul `ZonenMaske`: Es ist der Beleg dafuer, dass
sich eigene Stufen in die Kette von pyMOTO einhaengen lassen, und es setzt die
Zonenregel des Konzepts um. Dazu der Gradiententest ueber die ganze Kette, denn
eine Stufe ohne gepruefte Rueckwaertsableitung ist im Konzept nicht zulaessig.

Die Gitter sind bewusst winzig, damit die Tests schnell bleiben. Die
Zeitmessung gehoert in den Spike, nicht in die Testsuite.
"""

from __future__ import annotations

import numpy as np
import pytest
from hilfen_pymoto import pymoto_oder_ueberspringen

pym = pymoto_oder_ueberspringen()
spike_e = pytest.importorskip("spike_e_pymoto")


# --------------------------------------------------------------------------- #
# ZonenMaske
# --------------------------------------------------------------------------- #


def test_zonenmaske_streut_richtig() -> None:
    aktiv = np.array([True, False, True, False])
    fest = np.array([False, True, False, False])
    maske = spike_e.ZonenMaske(aktiv, fest)
    rho = maske(np.array([0.25, 0.75]))
    # aktiv bekommt die Variablen, fest wird 1, der Rest (leer) bleibt 0.
    assert np.allclose(rho, [0.25, 1.0, 0.75, 0.0])


def test_zonenmaske_rueckwaerts_nimmt_nur_aktive() -> None:
    aktiv = np.array([True, False, True, False])
    fest = np.array([False, True, False, False])
    maske = spike_e.ZonenMaske(aktiv, fest)
    maske(np.array([0.25, 0.75]))
    drho = np.array([1.0, 2.0, 3.0, 4.0])
    assert np.allclose(maske._sensitivity(drho), [1.0, 3.0])


def test_zonenmaske_weist_ueberschneidende_zonen_ab() -> None:
    aktiv = np.array([True, True])
    fest = np.array([False, True])
    with pytest.raises(ValueError, match="gleichzeitig aktiv und fest"):
        spike_e.ZonenMaske(aktiv, fest)


def test_zonenmaske_weist_falsche_anzahl_variablen_ab() -> None:
    maske = spike_e.ZonenMaske(np.array([True, False]), np.array([False, True]))
    with pytest.raises(ValueError, match="Entwurfsvariablen"):
        maske(np.array([0.5, 0.5]))


def test_volumenanteil_zaehlt_nur_aktive() -> None:
    """Konzept: "Volumen und Zielmasse zaehlen nur aktive Elemente"."""
    aktiv = np.array([True, False, True, False])
    volumen = spike_e.Volumenanteil(aktiv)
    # Das feste Element steht mit 1 im Feld, darf aber nicht mitzaehlen.
    assert volumen(np.array([0.2, 1.0, 0.4, 0.0])) == pytest.approx(0.3)
    assert np.allclose(volumen._sensitivity(1.0), [0.5, 0.0, 0.5, 0.0])


# --------------------------------------------------------------------------- #
# Ganze Kette
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def aufgabe() -> spike_e.Kragbalken:
    return spike_e.Kragbalken(8, 4, 4, mit_zonen=True)


def test_testfall_hat_ueberhaupt_zonen(aufgabe: spike_e.Kragbalken) -> None:
    """Ohne feste und leere Elemente wuerde der Rest nichts beweisen."""
    assert np.count_nonzero(aufgabe.fest) > 0
    assert np.count_nonzero(aufgabe.leer) > 0
    assert np.count_nonzero(aufgabe.aktiv) == aufgabe.domain.nel - np.count_nonzero(
        aufgabe.fest | aufgabe.leer
    )


def test_zonen_bleiben_in_der_kette_erhalten(aufgabe: spike_e.Kragbalken) -> None:
    fn, s_x, s_rho, _s_c, s_g = aufgabe.baue()
    fn.response()
    assert s_x.state.size == aufgabe.n_aktiv
    assert np.all(s_rho.state[aufgabe.fest] == 1.0)
    assert np.all(s_rho.state[aufgabe.leer] == 0.0)
    # Die Volumenbedingung ist V/V* - 1 und muss beim Startwert genau 0 sein.
    assert float(s_g.state) == pytest.approx(0.0, abs=1e-12)


def test_sensitivitaeten_sind_negativ(aufgabe: spike_e.Kragbalken) -> None:
    """Konzept, "Typische Fehler": dc/drho ist negativ, mehr Material macht steifer."""
    fn, s_x, _s_rho, s_c, _s_g = aufgabe.baue()
    fn.response()
    s_c.sensitivity = 1.0
    fn.sensitivity()
    assert s_x.sensitivity.size == aufgabe.n_aktiv
    assert np.all(s_x.sensitivity < 0.0)


def test_gradient_stimmt_mit_differenzenquotient(aufgabe: spike_e.Kragbalken) -> None:
    """Gradiententest ueber die ganze Kette, mit festen und leeren Zonen."""
    fn, s_x, _s_rho, s_c, s_g = aufgabe.baue()
    fn.response()
    s_x.state = np.random.default_rng(0).uniform(0.3, 0.9, size=aufgabe.n_aktiv)
    pym.finite_difference(
        function=fn, fromsig=s_x, tosig=[s_c, s_g], dx=1e-6, tol=1e-4, verbose=False
    )
