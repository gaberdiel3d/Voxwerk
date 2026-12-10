# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Nachläufe rechnen matrixfrei wie die Schleife (Durchsicht Tempo und Speicher, 10.12.2026).

Gemessen vorher: Festigkeitsprüfung, voller Entwurfsraum und Spannungsbild bauten je Lösung die
CSR-Matrix samt `datamap`; die Prozessspitze lag dort bei 9,3 bis 9,9 GB je Million Elemente, in
der Schleife bei rund 5. `FEOperator.matrix_zum_loesen` wählt wie `Funktionale`: mit dem
Mehrgitter und Numba das matrixfreie Produkt, sonst die CSR-Matrix.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_mehrgitter import KENNWERTE

import voxwerk.fem.operator as operator_modul
from voxwerk.core import Gitter
from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem.loeser import GRENZE_DIREKT_NDOF
from voxwerk.fem.matrixfrei import MatrixfreieMatrix
from voxwerk.fem.operator import FEOperator
from voxwerk.material import steifigkeit

numba_noetig = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")


def _operator(abm):
    gitter = Gitter(*abm, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    return FEOperator(gitter, steifigkeit(KENNWERTE), gesperrt), gitter


def _kraft(gitter):
    knoten = gitter.knotenkoordinaten()
    ende = np.flatnonzero(knoten[:, 0] > gitter.nelx - 1e-9)
    f = np.zeros(gitter.ndof)
    f[3 * ende + 2] = -1.0 / ende.size
    return f


# Gross genug fuer das Mehrgitter (ueber GRENZE_DIREKT_NDOF), klein genug fuer einen Test.
GROSS = (24, 12, 16)


def test_das_grosse_gitter_liegt_ueber_der_grenze():
    _, gitter = _operator(GROSS)
    assert gitter.ndof >= GRENZE_DIREKT_NDOF


@numba_noetig
def test_mit_mehrgitter_und_numba_matrixfrei():
    op, gitter = _operator(GROSS)
    k = op.matrix_zum_loesen(np.ones(gitter.nel))
    assert isinstance(k, MatrixfreieMatrix)


def test_unter_der_grenze_die_matrix():
    op, gitter = _operator((4, 3, 3))
    k = op.matrix_zum_loesen(np.ones(gitter.nel))
    assert not isinstance(k, MatrixfreieMatrix)


def test_ausdruecklich_direkt_die_matrix():
    op, gitter = _operator(GROSS)
    k = op.matrix_zum_loesen(np.ones(gitter.nel), "direkt")
    assert not isinstance(k, MatrixfreieMatrix)


def test_ohne_numba_die_matrix(monkeypatch):
    monkeypatch.setattr(operator_modul, "waehle_kern", lambda kern: "numpy")
    op, gitter = _operator(GROSS)
    k = op.matrix_zum_loesen(np.ones(gitter.nel))
    assert not isinstance(k, MatrixfreieMatrix)


@numba_noetig
def test_die_loesung_gleicht_der_csr_loesung(monkeypatch):
    op, gitter = _operator(GROSS)
    s = np.random.default_rng(3).uniform(0.05, 1.0, gitter.nel)
    f = _kraft(gitter)
    frei = op.loese_mehrere(s, [f])[0]
    monkeypatch.setattr(operator_modul, "waehle_kern", lambda kern: "numpy")
    csr = op.loese_mehrere(s, [f])[0]
    # Beide iterativ mit STANDARD_TOLERANZ: gleich im Rahmen der Toleranz, nicht bitgleich.
    assert np.linalg.norm(frei - csr) <= 1e-6 * np.linalg.norm(csr)


@numba_noetig
def test_kein_csr_zusammenbau_in_loese_mehrere(monkeypatch):
    op, gitter = _operator(GROSS)

    def verboten(self, skalierung):
        raise AssertionError("CSR-Zusammenbau im matrixfreien Weg")

    monkeypatch.setattr(FEOperator, "zusammenbauen", verboten)
    u = op.loese_mehrere(np.ones(gitter.nel), [_kraft(gitter)])[0]
    assert np.all(np.isfinite(u))
