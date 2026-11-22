# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Mehrere Ableitungen in einem Rückwärtsgang.

Eine Iteration mit Festigkeitsbedingung geht **dreimal** rückwärts
durch die Kette: Nachgiebigkeit, Festigkeit und Volumen. Nachgemessen
hängt im Überhangfilter fast nichts vom Adjungiertenvektor ab -- die
Brückenkandidaten nicht, die Normierungen nicht, und keine der Potenzen
`(t / teiler)**(P-1)`. Verschieden sind nur eine Multiplikation und
das Aufaddieren.

Gemessen am Bauteil aus `examples` bei 1 mm, drei Adjungierte:

    dreimal einzeln   44.121 ms
    in einem Gang     16.804 ms   (2,63x)

**Bitgleich**, und das ist hier die Bedingung, unter der die Änderung
überhaupt in Frage kommt: Je Vektor bleiben Werte **und**
Summationsreihenfolge unverändert, nur die Schleifen sind vertauscht.
Dafür muss auch die Klammerung stehen bleiben -- `a * b * c` ist
`(a * b) * c`, und wer `b * c` zusammenfasst, bekommt eine andere
letzte Stelle.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.design import Dichtefilter, Entwurfskette, HeavisideProjektion, Zonenmaske
from voxwerk.manufacturing import Ueberhangfilter


def _zonen(nel: int, keim: int = 0) -> Zonen:
    rng = np.random.default_rng(keim)
    fest = np.zeros(nel, dtype=bool)
    leer = np.zeros(nel, dtype=bool)
    fest[rng.choice(nel, nel // 10, replace=False)] = True
    frei = np.flatnonzero(~fest)
    leer[rng.choice(frei, len(frei) // 10, replace=False)] = True
    return Zonen(aktiv=~(fest | leer), fest=fest, leer=leer)


@pytest.fixture
def filter_():
    gitter = Gitter(7, 5, 5, h_mm=1.0)
    return Ueberhangfilter(
        gitter=gitter,
        zonen=_zonen(gitter.nel),
        winkel_grad=45.0,
        bruecken_laenge_mm=4.0,
    )


@pytest.fixture
def kette():
    gitter = Gitter(7, 5, 5, h_mm=1.0)
    zonen = _zonen(gitter.nel, keim=1)
    return Entwurfskette(
        Dichtefilter(gitter, zonen, r_xy_mm=1.5),
        HeavisideProjektion(beta=2.0),
        Ueberhangfilter(gitter=gitter, zonen=zonen, winkel_grad=45.0, bruecken_laenge_mm=4.0),
        Zonenmaske(zonen),
    )


class TestDieStufeRechnetMehrereZugleich:
    def test_eine_einzige_ableitung_bleibt_dieselbe(self, filter_):
        rng = np.random.default_rng(2)
        x = rng.uniform(0.1, 0.9, filter_.n_aktiv)
        g = rng.uniform(-1.0, 1.0, filter_.n_aktiv)
        filter_.forward(x)
        assert np.array_equal(filter_.backward_many(x, [g])[0], filter_.backward(x, g))

    def test_drei_ableitungen_sind_bitgleich(self, filter_):
        rng = np.random.default_rng(3)
        x = rng.uniform(0.1, 0.9, filter_.n_aktiv)
        gs = [rng.uniform(-1.0, 1.0, filter_.n_aktiv) for _ in range(3)]
        filter_.forward(x)
        einzeln = [filter_.backward(x, g) for g in gs]
        zusammen = filter_.backward_many(x, gs)
        for a, b in zip(einzeln, zusammen, strict=True):
            assert np.array_equal(a, b)

    def test_auch_ohne_brueckenterm(self, filter_):
        """Der Zweig ohne Bruecken laeuft woanders durch."""
        ohne = Ueberhangfilter(
            gitter=filter_.gitter,
            zonen=filter_.zonen,
            winkel_grad=45.0,
            bruecken_laenge_mm=0.0,
        )
        rng = np.random.default_rng(4)
        x = rng.uniform(0.1, 0.9, ohne.n_aktiv)
        gs = [rng.uniform(-1.0, 1.0, ohne.n_aktiv) for _ in range(2)]
        ohne.forward(x)
        for a, b in zip([ohne.backward(x, g) for g in gs], ohne.backward_many(x, gs), strict=True):
            assert np.array_equal(a, b)

    def test_eine_leere_liste_gibt_eine_leere_liste(self, filter_):
        x = np.full(filter_.n_aktiv, 0.5)
        filter_.forward(x)
        assert filter_.backward_many(x, []) == []

    def test_die_reihenfolge_bleibt_erhalten(self, filter_):
        """Wer drei Ableitungen hineingibt, bekommt sie in seiner Reihenfolge."""
        rng = np.random.default_rng(5)
        x = rng.uniform(0.1, 0.9, filter_.n_aktiv)
        gs = [np.full(filter_.n_aktiv, w) for w in (1.0, 2.0, 3.0)]
        filter_.forward(x)
        zusammen = filter_.backward_many(x, gs)
        for g, ergebnis in zip(gs, zusammen, strict=True):
            assert np.array_equal(ergebnis, filter_.backward(x, g))


class TestJedeStufeKannEs:
    """Die Vorgabe reicht fuer die uebrigen Stufen -- gleich muss es sein."""

    def test_dichtefilter(self):
        gitter = Gitter(6, 4, 4, h_mm=1.0)
        zonen = _zonen(gitter.nel, keim=6)
        stufe = Dichtefilter(gitter, zonen, r_xy_mm=1.5)
        rng = np.random.default_rng(7)
        x = rng.uniform(0.0, 1.0, zonen.n_aktiv)
        gs = [rng.uniform(-1.0, 1.0, zonen.n_aktiv) for _ in range(3)]
        stufe.forward(x)
        for a, b in zip(
            [stufe.backward(x, g) for g in gs], stufe.backward_many(x, gs), strict=True
        ):
            assert np.array_equal(a, b)

    def test_heaviside(self):
        stufe = HeavisideProjektion(beta=3.0)
        rng = np.random.default_rng(8)
        x = rng.uniform(0.0, 1.0, 40)
        gs = [rng.uniform(-1.0, 1.0, 40) for _ in range(3)]
        for a, b in zip(
            [stufe.backward(x, g) for g in gs], stufe.backward_many(x, gs), strict=True
        ):
            assert np.array_equal(a, b)


class TestDieKetteRechnetMehrereZugleich:
    def test_drei_gleiche_einstiege(self, kette):
        """Am Kettenende hat die Ableitung die Groesse des ganzen Gitters.

        Die Zonenmaske streut die aktiven Elemente ins volle Feld; was
        danach kommt, ist `nel` lang, nicht `n_aktiv`.
        """
        rng = np.random.default_rng(9)
        zonen = kette.stufen[-1].zonen
        n, nel = zonen.n_aktiv, zonen.nel
        x = rng.uniform(0.1, 0.9, n)
        gs = [rng.uniform(-1.0, 1.0, nel) for _ in range(3)]
        kette.forward(x)
        einzeln = [kette.backward(g) for g in gs]
        zusammen = kette.backward_many([(g, None) for g in gs])
        for a, b in zip(einzeln, zusammen, strict=True):
            assert np.array_equal(a, b)

    def test_gemischte_einstiege(self, kette):
        """Der Fall aus `Funktionale.zustand`: Volumen steigt frueher ein."""
        rng = np.random.default_rng(10)
        zonen = kette.stufen[-1].zonen
        n, nel = zonen.n_aktiv, zonen.nel
        x = rng.uniform(0.1, 0.9, n)
        kette.forward(x)
        vorletzte = len(kette.stufen) - 2
        auftraege = [
            (rng.uniform(-1.0, 1.0, nel), None),
            (rng.uniform(-1.0, 1.0, nel), None),
            (np.full(n, 1.0 / n), vorletzte),
        ]
        einzeln = [kette.backward(g, von_stufe=s) for g, s in auftraege]
        zusammen = kette.backward_many(auftraege)
        for a, b in zip(einzeln, zusammen, strict=True):
            assert np.array_equal(a, b)

    def test_ohne_vorwaertslauf_ist_es_ein_fehler(self, kette):
        nel = kette.stufen[-1].zonen.nel
        with pytest.raises(RuntimeError, match="forward"):
            kette.backward_many([(np.ones(nel), None)])

    def test_eine_unbekannte_stufe_wird_abgelehnt(self, kette):
        zonen = kette.stufen[-1].zonen
        kette.forward(np.full(zonen.n_aktiv, 0.5))
        with pytest.raises(ValueError, match="Stufe"):
            kette.backward_many([(np.ones(zonen.nel), 99)])


class TestDerLaufBleibtDerselbe:
    def test_die_iterationswerte_sind_bitgleich(self):
        """`Funktionale.zustand` mit Festigkeitsbedingung, gegen sich selbst."""
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415
        from voxwerk.optimize.lauf import baue_funktionale

        aufgabe = _kragarm(nelx=8, nely=5, nelz=5)
        funktionale = baue_funktionale(aufgabe, mit_festigkeit=True)
        rng = np.random.default_rng(11)
        x = rng.uniform(0.2, 0.8, funktionale.n_aktiv)
        erste = funktionale.auswerten(x, strafexponent=3.0, nachfuehren=False)
        zweite = funktionale.auswerten(x, strafexponent=3.0, nachfuehren=False)
        assert np.array_equal(erste.d_nachgiebigkeit, zweite.d_nachgiebigkeit)
        assert np.array_equal(erste.d_volumenanteil, zweite.d_volumenanteil)
