# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Warmstart der Festigkeitsprüfung: jede Stufe beginnt bei der Lösung der vorigen (27.11.2026).

Die drei Materialstufen (niedrig, mittel, hoch) unterscheiden sich nur in Z-Festigkeit,
Schubfestigkeit und G13; ihre Verschiebungen liegen dicht beieinander. Gemessen am Wandwinkel
(1,2 mm, 2,6 Mio. Freiheitsgrade, mit Vorlage wie im Lauf): 69 s, davon 55 s in drei Lösungen zu je
41 bis 42 Mehrgitterschritten, jede von null aus.

Was die Tests festhalten: Der Startwert kommt beim Löser an, die zweite und dritte Stufe bekommen
die Lösung der vorigen, und das Ergebnis bleibt im Rahmen der Lösertoleranz dasselbe.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_festigkeitspruefung import zugblock

from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import steifigkeit
from voxwerk.strength.pruefung import pruefe_festigkeit


def _operator(aufgabe) -> FEOperator:
    return FEOperator(
        aufgabe.gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        federn=aufgabe.federn,
        aktiv=~aufgabe.zonen.leer,
    )


class TestLoeseMehrereMitStart:
    def test_der_startwert_kommt_beim_loeser_an(self, monkeypatch):
        aufgabe = zugblock(5.0, nelx=3, nely=3, nelz=6)
        operator = _operator(aufgabe)
        gesehen = []
        echt = operator.faktorisieren

        def faktorisieren(*args, **kwargs):
            loeser = echt(*args, **kwargs)
            alt = loeser.solve

            def solve(f, start=None):
                gesehen.append(start)
                return alt(f, start)

            loeser.solve = solve
            return loeser

        monkeypatch.setattr(operator, "faktorisieren", faktorisieren)
        s = simp_skalierung(np.ones(aufgabe.gitter.nel))
        f = aufgabe.lastfaelle[0].kraft_N
        start = np.full(operator.ndof, 0.25)
        andere = f.copy()  # kein Vielfaches: das würde nicht noch einmal gelöst
        andere[np.flatnonzero(f)[0]] *= 2.0
        operator.loese_mehrere(s, [f, andere], starts=[start, None])
        assert gesehen[0] is start
        assert gesehen[1] is None

    def test_ohne_startwerte_wie_bisher(self):
        aufgabe = zugblock(5.0, nelx=3, nely=3, nelz=6)
        operator = _operator(aufgabe)
        s = simp_skalierung(np.ones(aufgabe.gitter.nel))
        f = aufgabe.lastfaelle[0].kraft_N
        a = operator.loese_mehrere(s, [f])[0]
        b = operator.loese_mehrere(s, [f], starts=None)[0]
        assert np.array_equal(a, b)

    def test_die_zahl_der_startwerte_muss_passen(self):
        aufgabe = zugblock(5.0, nelx=3, nely=3, nelz=6)
        operator = _operator(aufgabe)
        s = simp_skalierung(np.ones(aufgabe.gitter.nel))
        f = aufgabe.lastfaelle[0].kraft_N
        with pytest.raises(ValueError, match="Startwert"):
            operator.loese_mehrere(s, [f, f], starts=[None])


class TestDieStufenStartenWarm:
    def test_jede_stufe_nach_der_ersten_beginnt_bei_der_vorigen(self, monkeypatch):
        aufgabe = zugblock(5.0, nelx=3, nely=3, nelz=8)
        aufrufe = []
        echt = FEOperator.loese_mehrere

        def loese_mehrere(
            self, skalierung, kraefte, verfahren="automatisch", starts=None, toleranz=None
        ):
            ergebnis = echt(
                self, skalierung, kraefte, verfahren=verfahren, starts=starts, toleranz=toleranz
            )
            aufrufe.append((starts, ergebnis))
            return ergebnis

        monkeypatch.setattr(FEOperator, "loese_mehrere", loese_mehrere)
        pruefe_festigkeit(aufgabe, np.ones(aufgabe.gitter.nel))
        assert len(aufrufe) == 3
        assert aufrufe[0][0] is None
        for (starts, _), (_, vorige) in zip(aufrufe[1:], aufrufe[:-1], strict=True):
            assert starts is not None
            assert all(s is u for s, u in zip(starts, vorige, strict=True))

    def test_mit_dem_iterativen_loeser_bleibt_das_ergebnis(self, monkeypatch):
        """Kalt gegen warm mit dem Mehrgitter: gleich bis auf die Lösertoleranz."""
        aufgabe = zugblock(5.0, nelx=3, nely=3, nelz=8)
        rho = np.ones(aufgabe.gitter.nel)
        warm = pruefe_festigkeit(aufgabe, rho, verfahren="mehrgitter")

        echt = FEOperator.loese_mehrere

        def kalt_loesen(
            self, skalierung, kraefte, verfahren="automatisch", starts=None, toleranz=None
        ):
            return echt(
                self, skalierung, kraefte, verfahren=verfahren, starts=None, toleranz=toleranz
            )

        monkeypatch.setattr(FEOperator, "loese_mehrere", kalt_loesen)
        kalt = pruefe_festigkeit(aufgabe, rho, verfahren="mehrgitter")
        for w, k in zip(warm.befunde, kalt.befunde, strict=True):
            assert w.spitze.wert == pytest.approx(k.spitze.wert, rel=1e-6)
            assert w.nachgiebigkeit == pytest.approx(k.nachgiebigkeit, rel=1e-6)
