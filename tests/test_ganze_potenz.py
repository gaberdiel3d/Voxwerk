# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ganzzahlige Potenzen durch Multiplikation statt `pow`.

**Warum.** Der Rückwärtsweg des Überhangfilters ist bei feinem Netz der
größte Posten einer Iteration. Er bildet je Schicht und je Ankerpaar
Potenzen mit Exponent 39 über Feldern von nur 4.131 Zellen (eine Schicht
des Bauteils aus `examples` bei 1 mm). Gemessen:

    Zellen    x**39.0     binäre Exponentiation
     4.131     68,7 us         18,0 us   (3,8x)
   400.000   6983,6 us       5770,0 us   (1,2x)

Bei Schicht-großen Feldern entscheidet die Rechenzeit von `pow`, bei großen
die Speicherbandbreite -- und der Filter arbeitet schichtweise.

**Nicht bitgleich zu `pow`**, und das gehört gesagt: Die Abweichung liegt bei
höchstens 3e-15 relativ (ein paar Einheiten der letzten Stelle). Anders als
bei der verworfenen Präfixsumme gibt es hier keine Auslöschung -- ein Produkt
positiver Faktoren verstärkt Rundungsfehler nur linear in der Zahl der
Multiplikationen. Geändert werden deshalb nur die **Ableitungen**; die
Vorwärtsrechnung bleibt, wie sie war, weil ihre Werte alle anderen sehen.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.manufacturing.ueberhang import GROESSTE_GANZE_POTENZ, _hoch


def _felder():
    rng = np.random.default_rng(0)
    return {
        "zwischen null und eins": rng.uniform(0.0, 1.0, 4131),
        "mit negativen Werten": rng.uniform(-0.3, 1.0, 4131),
        "leicht ueber eins": rng.uniform(0.9, 1.005, 4131),
        "winzig": 10.0 ** rng.uniform(-12.0, -2.0, 4131),
    }


class TestGleichWieDieEchtePotenz:
    @pytest.mark.parametrize("n", [2, 3, 5, 16, 39, 40, 63, 64])
    def test_ganzzahlige_exponenten(self, n):
        for name, x in _felder().items():
            soll = x ** float(n)
            ist = _hoch(x, float(n))
            # Relativ nur dort, wo das Ergebnis nicht unterläuft; unterlaufene
            # Werte (subnormal oder null) sind absolut zu messen.
            ausreichend = np.abs(soll) > 1e-290
            assert np.all(np.abs(ist - soll)[~ausreichend] < 1e-290), name
            if ausreichend.any():
                relativ = np.abs(ist - soll)[ausreichend] / np.abs(soll)[ausreichend]
                assert relativ.max() < 1e-13, name

    def test_das_vorzeichen_bleibt_bei_ungeraden_exponenten(self):
        x = np.array([-0.5, -0.1, 0.2, 0.9])
        assert np.all(np.sign(_hoch(x, 39.0)) == np.sign(x))

    def test_gerade_exponenten_sind_nicht_negativ(self):
        x = np.array([-0.5, -0.1, 0.2, 0.9])
        assert np.all(_hoch(x, 40.0) >= 0.0)

    def test_null_bleibt_null(self):
        assert np.all(_hoch(np.zeros(5), 39.0) == 0.0)

    def test_eins_bleibt_eins(self):
        assert np.all(_hoch(np.ones(5), 39.0) == 1.0)

    def test_unterlauf_gibt_null_und_nie_nan(self):
        """1e-10 hoch 39 ist 1e-390: Das ist null, nicht NaN und nicht unendlich."""
        x = np.array([1e-10, -1e-10, 1e-8, -1e-8])
        ergebnis = _hoch(x, 39.0)
        assert np.all(np.isfinite(ergebnis))
        assert np.all(np.abs(ergebnis) < 1e-290)

    def test_kein_zwischenergebnis_laeuft_ueber(self):
        x = np.array([1.005, -1.005, 1.2, -1.2])
        ergebnis = _hoch(x, 39.0)
        assert np.all(np.isfinite(ergebnis))
        assert np.allclose(ergebnis, x**39.0, rtol=1e-13)


class TestDieEingabeBleibtUnberuehrt:
    def test_das_feld_wird_nicht_veraendert(self):
        x = np.random.default_rng(1).uniform(0.0, 1.0, 100)
        kopie = x.copy()
        _hoch(x, 39.0)
        assert np.array_equal(x, kopie)

    def test_das_ergebnis_ist_ein_neues_feld(self):
        """Auch bei kleinsten Exponenten darf das Ergebnis nicht die Eingabe sein."""
        x = np.random.default_rng(2).uniform(0.0, 1.0, 10)
        for n in (2, 3, 4):
            assert _hoch(x, float(n)) is not x


class TestDerRueckfall:
    def test_nichtganzzahlige_exponenten_gehen_ueber_pow(self):
        x = np.random.default_rng(3).uniform(0.1, 1.0, 50)
        assert np.array_equal(_hoch(x, 2.5), x**2.5)

    def test_zu_grosse_exponenten_gehen_ueber_pow(self):
        x = np.random.default_rng(4).uniform(0.9, 1.0, 50)
        n = GROESSTE_GANZE_POTENZ + 1
        assert np.array_equal(_hoch(x, float(n)), x ** float(n))

    def test_exponent_eins_und_null_gehen_ueber_pow(self):
        x = np.random.default_rng(5).uniform(0.1, 1.0, 10)
        assert np.array_equal(_hoch(x, 1.0), x)
        assert np.array_equal(_hoch(x, 0.0), np.ones(10))

    def test_negative_exponenten_gehen_ueber_pow(self):
        x = np.random.default_rng(6).uniform(0.5, 1.0, 10)
        assert np.array_equal(_hoch(x, -2.0), x**-2.0)


class TestDieAbleitungDesFiltersBleibtRichtig:
    """Der eigentliche Zweck: dieselbe Ableitung wie vorher, nur schneller."""

    def _filter(self):
        from voxwerk.core import Gitter, Zonen
        from voxwerk.manufacturing import Ueberhangfilter

        gitter = Gitter(9, 7, 6, h_mm=1.0)
        rng = np.random.default_rng(7)
        fest = np.zeros(gitter.nel, dtype=bool)
        leer = np.zeros(gitter.nel, dtype=bool)
        fest[rng.choice(gitter.nel, gitter.nel // 12, replace=False)] = True
        frei = np.flatnonzero(~fest)
        leer[rng.choice(frei, len(frei) // 12, replace=False)] = True
        return Ueberhangfilter(
            gitter=gitter,
            zonen=Zonen(aktiv=~(fest | leer), fest=fest, leer=leer),
            winkel_grad=45.0,
            bruecken_laenge_mm=4.0,
        )

    def test_gleiche_ableitung_wie_mit_pow(self, monkeypatch):
        import voxwerk.manufacturing.ueberhang as modul

        f = self._filter()
        rng = np.random.default_rng(8)
        x = rng.uniform(0.1, 0.9, f.n_aktiv)
        gs = [rng.uniform(-1.0, 1.0, f.n_aktiv) for _ in range(3)]
        f.forward(x)
        neu = f.backward_many(x, gs)

        monkeypatch.setattr(modul, "_hoch", lambda basis, exponent: basis**exponent)
        alt = self._filter()
        alt.forward(x)
        mit_pow = alt.backward_many(x, gs)

        for a, b in zip(neu, mit_pow, strict=True):
            skala = np.max(np.abs(b))
            assert np.max(np.abs(a - b)) < 1e-12 * skala

    def test_vorwaerts_bleibt_bitgleich(self, monkeypatch):
        """Die Vorwärtsrechnung benutzt `_hoch` nicht."""
        import voxwerk.manufacturing.ueberhang as modul

        f = self._filter()
        x = np.random.default_rng(9).uniform(0.1, 0.9, f.n_aktiv)
        neu = f.forward(x)
        monkeypatch.setattr(modul, "_hoch", lambda basis, exponent: basis**exponent)
        alt = self._filter().forward(x)
        assert np.array_equal(neu, alt)

    def test_differenzenquotient(self):
        f = self._filter()
        rng = np.random.default_rng(10)
        x = rng.uniform(0.2, 0.8, f.n_aktiv)
        g = rng.uniform(-1.0, 1.0, f.n_aktiv)
        f.forward(x)
        analytisch = f.backward(x, g)
        for i in rng.choice(f.n_aktiv, 6, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            numerisch = (g @ f.forward(vor) - g @ f.forward(zurueck)) / 2e-6
            assert numerisch == pytest.approx(analytisch[i], abs=1e-5, rel=1e-4)
