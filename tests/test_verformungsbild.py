# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Verformung für die Ansicht: ablegen, lesen, auf das Ergebnisnetz übertragen, überhöhen."""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.strength.verformungsbild import (
    ANTEIL_DIAGONALE,
    automatische_ueberhoehung,
    lies_verformung,
    schreibe_verformung,
    verschiebung_auf_punkte,
)

KNOTEN = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0], [0, 0, 2], [2, 2, 2]], dtype=np.float64)
TETS = np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64)


def _linear(p):
    return np.column_stack([0.1 * p[:, 0], 0.2 * p[:, 1] - 0.1 * p[:, 2], 0.3 + 0.0 * p[:, 0]])


def test_ein_lineares_feld_kommt_genau_an():
    punkte = np.array([[0.2, 0.3, 0.4], [1.0, 1.0, 1.0], [1.4, 1.2, 1.3], [2.0, 0.0, 0.0]])
    u = verschiebung_auf_punkte(punkte, KNOTEN, TETS, _linear(KNOTEN))
    assert np.allclose(u, _linear(punkte))


def test_knapp_ausserhalb_bleibt_der_wert_in_den_grenzen():
    u = verschiebung_auf_punkte(np.array([[-0.5, 0.2, 0.2]]), KNOTEN, TETS, _linear(KNOTEN))
    assert np.all(u <= _linear(KNOTEN).max(axis=0) + 1e-12)
    assert np.all(u >= _linear(KNOTEN).min(axis=0) - 1e-12)


def test_schreiben_und_lesen(tmp_path):
    datei = tmp_path / "v.npz"
    u = np.stack([_linear(KNOTEN), -_linear(KNOTEN)])
    schreibe_verformung(datei, KNOTEN, TETS, ("1 (hin)", "2 (zurück)"), u, (0.5, 0.25))
    v = lies_verformung(datei)
    assert v.lastfaelle == ("1 (hin)", "2 (zurück)")
    assert v.groesste_mm == pytest.approx((0.5, 0.25))
    assert np.allclose(v.verschiebung, u, atol=1e-6)


def test_unpassende_formen_werden_abgelehnt(tmp_path):
    with pytest.raises(ValueError, match="Lastfall"):
        schreibe_verformung(tmp_path / "v.npz", KNOTEN, TETS, ("a",), np.zeros((2, 5, 3)), (0.0,))


@pytest.mark.parametrize("inhalt", [None, b"kaputt"])
def test_fehlt_oder_kaputt_wird_gemeldet(tmp_path, inhalt):
    datei = tmp_path / "v.npz"
    if inhalt is not None:
        datei.write_bytes(inhalt)
    with pytest.raises(ValueError, match="Verformung"):
        lies_verformung(datei)


def test_die_automatik_macht_die_groesste_verformung_zum_anteil_der_diagonale():
    f = automatische_ueberhoehung(KNOTEN, 0.01)
    assert f * 0.01 == pytest.approx(ANTEIL_DIAGONALE * np.sqrt(12.0))


def test_ohne_verformung_wird_nicht_ueberhoeht():
    assert automatische_ueberhoehung(KNOTEN, 0.0) == 1.0
