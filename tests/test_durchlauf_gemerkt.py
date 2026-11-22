# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Überhangfilter rechnete seinen Vorwärtslauf viermal je Iteration.

`Ueberhangfilter.backward` bildet den `Durchlauf` neu, obwohl `forward`
ihn gerade erst gebildet hat. In einer echten Iteration ruft
`Funktionale.zustand` die Kette einmal vorwärts und dreimal rückwärts
(Nachgiebigkeit, Festigkeit, Volumen -- das Volumen endet bei der
vorletzten Stufe, und das **ist** der Überhangfilter). Gemessen am
Bauteil aus `examples` bei 1 mm:

    vorwärts                    2.221 ms
    rückwärts Nachgiebigkeit   12.628 ms
    rückwärts Festigkeit       14.387 ms
    rückwärts Volumen          13.885 ms
    zusammen                   43.121 ms

Davon entfielen 9.321 ms auf vier `_durchlauf`-Aufrufe, **7.0 s
davon doppelt**.

Gemerkt wird der letzte Durchlauf samt der Stelle, an der er gilt. Das
ist eine Memoisierung einer reinen Funktion: Zu gleichem `x` gehört
derselbe Durchlauf. Die Kette hält mit `_zwischenwerte` ohnehin schon
den Zustand des letzten Vorwärtslaufs.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing import Ueberhangfilter


@pytest.fixture
def filter_():
    gitter = Gitter(6, 5, 4, h_mm=1.0)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    return Ueberhangfilter(
        gitter=gitter,
        zonen=zonen,
        winkel_grad=45.0,
        bruecken_laenge_mm=3.0,
    )


@pytest.fixture
def zaehler(monkeypatch):
    """Zaehlt, wie oft `_durchlauf` wirklich rechnet."""
    echt = Ueberhangfilter._durchlauf
    stand = {"n": 0}

    def zaehlend(self, feld):
        stand["n"] += 1
        return echt(self, feld)

    monkeypatch.setattr(Ueberhangfilter, "_durchlauf", zaehlend)
    return stand


class TestDerDurchlaufWirdWiederverwendet:
    def test_vorwaerts_rechnet_einmal(self, filter_, zaehler):
        filter_.forward(np.full(filter_.n_aktiv, 0.5))
        assert zaehler["n"] == 1

    def test_rueckwaerts_danach_rechnet_nicht_noch_einmal(self, filter_, zaehler):
        x = np.full(filter_.n_aktiv, 0.5)
        filter_.forward(x)
        filter_.backward(x, np.ones(filter_.n_aktiv))
        assert zaehler["n"] == 1

    def test_drei_rueckwaertsgaenge_rechnen_zusammen_einmal(self, filter_, zaehler):
        """Der Fall einer echten Iteration mit Festigkeitsbedingung."""
        x = np.full(filter_.n_aktiv, 0.5)
        filter_.forward(x)
        for _ in range(3):
            filter_.backward(x, np.ones(filter_.n_aktiv))
        assert zaehler["n"] == 1

    def test_eine_andere_stelle_rechnet_neu(self, filter_, zaehler):
        """Sonst waere es kein Gedaechtnis, sondern ein Fehler."""
        rng = np.random.default_rng(0)
        filter_.forward(np.full(filter_.n_aktiv, 0.5))
        filter_.forward(rng.uniform(0.1, 0.9, filter_.n_aktiv))
        assert zaehler["n"] == 2

    def test_eine_winzige_aenderung_rechnet_neu(self, filter_, zaehler):
        x = np.full(filter_.n_aktiv, 0.5)
        filter_.forward(x)
        y = x.copy()
        y[0] += 1e-15
        filter_.forward(y)
        assert zaehler["n"] == 2

    def test_rueckwaerts_ohne_vorwaerts_rechnet_selbst(self, filter_, zaehler):
        """`backward` darf nicht verlangen, dass vorher `forward` lief."""
        x = np.full(filter_.n_aktiv, 0.5)
        filter_.backward(x, np.ones(filter_.n_aktiv))
        assert zaehler["n"] == 1

    def test_das_gemerkte_x_ist_eine_kopie(self, filter_, zaehler):
        """Sonst entwertet der Aufrufer den Schluessel, ohne es zu merken."""
        x = np.full(filter_.n_aktiv, 0.5)
        filter_.forward(x)
        x[0] = 0.9
        filter_.forward(x)
        assert zaehler["n"] == 2


class TestDasErgebnisBleibtGleich:
    """Die Zusage: dieselben Zahlen, nur nicht mehrfach gerechnet."""

    def test_die_gedruckte_dichte_ist_bitgleich(self, filter_):
        rng = np.random.default_rng(1)
        x = rng.uniform(0.0, 1.0, filter_.n_aktiv)
        erste = filter_.forward(x)
        zweite = filter_.forward(x)
        assert np.array_equal(erste, zweite)

    def test_die_ableitung_ist_bitgleich_ueber_mehrere_aufrufe(self, filter_):
        rng = np.random.default_rng(2)
        x = rng.uniform(0.0, 1.0, filter_.n_aktiv)
        g = rng.uniform(-1.0, 1.0, filter_.n_aktiv)
        filter_.forward(x)
        erste = filter_.backward(x, g)
        zweite = filter_.backward(x, g)
        assert np.array_equal(erste, zweite)

    def test_mit_und_ohne_gedaechtnis_dieselbe_ableitung(self, filter_):
        """Gegen eine frisch gebaute Stufe, die nichts gemerkt hat."""
        rng = np.random.default_rng(3)
        x = rng.uniform(0.0, 1.0, filter_.n_aktiv)
        g = rng.uniform(-1.0, 1.0, filter_.n_aktiv)

        filter_.forward(x)
        mit = filter_.backward(x, g)

        frisch = Ueberhangfilter(
            gitter=filter_.gitter,
            zonen=filter_.zonen,
            winkel_grad=filter_.winkel_grad,
            bruecken_laenge_mm=filter_.bruecken_laenge_mm,
        )
        ohne = frisch.backward(x, g)
        assert np.array_equal(mit, ohne)

    def test_der_gradient_stimmt_weiter(self, filter_):
        """Differenzenquotient -- das Gedaechtnis darf ihn nicht verschieben."""
        rng = np.random.default_rng(4)
        x = rng.uniform(0.2, 0.8, filter_.n_aktiv)
        g = rng.uniform(-1.0, 1.0, filter_.n_aktiv)
        filter_.forward(x)
        analytisch = filter_.backward(x, g)

        schritt = 1e-6
        for i in rng.choice(filter_.n_aktiv, size=5, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += schritt
            zurueck[i] -= schritt
            numerisch = (g @ filter_.forward(vor) - g @ filter_.forward(zurueck)) / (2 * schritt)
            assert numerisch == pytest.approx(analytisch[i], abs=1e-5, rel=1e-4)
