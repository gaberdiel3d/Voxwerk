# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Derselbe Lauf muss dasselbe Ergebnis geben.

**Wie es aufgefallen ist.** Beim Vergleich der Suchtoleranz meldeten
zwei Durchgänge desselben Skripts für dieselbe Einstellung 113 gegen
114 Iterationen und 8,133350 gegen 8,133547. Gleiche Eingaben,
gleicher Code. Damit war der Vergleich wertlos: Ein Teil der
gemessenen Abweichung kam gar nicht von der Einstellung.

**Woher der Zufall kam.** `pyamg.smoothed_aggregation_solver` glättet
die Prolongation mit Jacobi und braucht dafür den Spektralradius.
`approximate_spectral_radius` schätzt ihn mit Lanczos und nimmt dazu
laut eigener Dokumentation "a random initial guess", wenn keiner
übergeben wird. Der geschätzte Radius schwankt leicht, damit die
Dämpfung, damit der ganze weitere Weg.

Gemessen an einem eingespannten Quader, dreimal gelöst:

    ohne Keim   0,037691919403119493 / ...195 / ...542
    mit Keim    0,037691919403119473  (dreimal gleich)

Für sich genommen sind das 1e-16. Das Abbruchkriterium liegt aber mit
5e-3 im Bereich seiner eigenen Schwankung (`rms|dx|` endet bei 0,004
bis 0,005, siehe Arbeitsstand) -- eine Iteration früher oder später
abzubrechen macht daraus zwei Prozent im Ergebnis.

CONTRIBUTING.md verlangt: "Zufall nur mit festem Seed". Das galt für den
eigenen Code und wurde von einer Abhängigkeit unterlaufen.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.problem import Gitter
from voxwerk.fem.loeser import LOESER_KEIM, AmgLoeser, starrkoerpermoden
from voxwerk.fem.operator import FEOperator, simp_skalierung


@pytest.fixture
def aufgabe():
    gitter = Gitter(12, 7, 7, h_mm=1.0)
    c = np.eye(6) * 1000.0
    c[:3, :3] = np.array([[2000.0, 800.0, 800.0], [800.0, 2000.0, 800.0], [800.0, 800.0, 2000.0]])
    knoten = gitter.knotenkoordinaten()
    fest = np.flatnonzero(knoten[:, 0] <= 1e-9)
    gesperrt = np.concatenate([3 * fest, 3 * fest + 1, 3 * fest + 2])
    operator = FEOperator(gitter, c, gesperrt)
    matrix = operator.zusammenbauen(simp_skalierung(np.full(operator.nel, 0.5)))
    kraft = np.zeros(operator.ndof)
    kraft[-3] = -1.0
    return operator, matrix, kraft, starrkoerpermoden(knoten)


class TestZweiLoeserGebenDasselbe:
    def test_die_loesung_ist_bitgleich(self, aufgabe):
        _, matrix, kraft, moden = aufgabe
        erste = AmgLoeser(matrix, moden).solve(kraft)
        zweite = AmgLoeser(matrix, moden).solve(kraft)
        assert np.array_equal(erste, zweite)

    def test_auch_die_iterationszahl(self, aufgabe):
        _, matrix, kraft, moden = aufgabe
        a = AmgLoeser(matrix, moden)
        a.solve(kraft)
        b = AmgLoeser(matrix, moden)
        b.solve(kraft)
        assert a.iterationen == b.iterationen

    def test_dreimal_hintereinander(self, aufgabe):
        """Zweimal koennte Zufall sein."""
        _, matrix, kraft, moden = aufgabe
        werte = [float(kraft @ AmgLoeser(matrix, moden).solve(kraft)) for _ in range(3)]
        assert werte[0] == werte[1] == werte[2]

    def test_auch_ueber_den_operator_gebaut(self, aufgabe):
        operator, matrix, kraft, _ = aufgabe
        erste = operator.faktorisieren(matrix, "amg").solve(kraft)
        zweite = operator.faktorisieren(matrix, "amg").solve(kraft)
        assert np.array_equal(erste, zweite)


class TestDerZufallBleibtDrinnen:
    """Ein fester Keim darf den Zufall des Aufrufers nicht umstellen.

    Geprueft wird hier ausdruecklich die **alte** globale Quelle von
    NumPy, nicht ein eigener `Generator`: Genau auf sie greift pyamg zu,
    und nur dort kann der Eingriff sichtbar werden. Deshalb steht in
    diesen Tests `noqa: NPY002`.
    """

    def test_der_zustand_der_vorgabequelle_bleibt(self, aufgabe):
        _, matrix, _, moden = aufgabe
        np.random.seed(12345)  # noqa: NPY002
        vorher = np.random.random()  # noqa: NPY002
        np.random.seed(12345)  # noqa: NPY002
        AmgLoeser(matrix, moden)
        nachher = np.random.random()  # noqa: NPY002
        assert vorher == nachher

    def test_zwei_loeser_hintereinander_stoeren_nicht(self, aufgabe):
        _, matrix, _, moden = aufgabe
        np.random.seed(7)  # noqa: NPY002
        erwartet = [np.random.random() for _ in range(3)]  # noqa: NPY002
        np.random.seed(7)  # noqa: NPY002
        AmgLoeser(matrix, moden)
        AmgLoeser(matrix, moden)
        assert [np.random.random() for _ in range(3)] == erwartet  # noqa: NPY002


class TestDerKeimIstEineKonstante:
    def test_er_steht_fest(self):
        """Keine stille Vorgabe: Der Keim ist benannt und nachlesbar."""
        assert isinstance(LOESER_KEIM, int)


class TestDerGanzeLaufIstWiederholbar:
    def test_zwei_laeufe_geben_dasselbe_dichtefeld(self):
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus

        aufgabe = _kragarm()
        konstanten = Konstanten(max_iterationen=6)
        erste = fuehre_lauf_aus(aufgabe, konstanten=konstanten)
        zweite = fuehre_lauf_aus(aufgabe, konstanten=konstanten)
        assert np.array_equal(erste.ergebnis.dichte, zweite.ergebnis.dichte)
        assert erste.ergebnis.nachgiebigkeit == zweite.ergebnis.nachgiebigkeit
