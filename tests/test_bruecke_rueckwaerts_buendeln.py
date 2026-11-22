# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Rückwärtsweg der Brücke bündelt die Gewichte je Verschiebung (13.11.2026).

Von der Adjungierten hängt je Ankerpaar nur eine Multiplikation ab; die Gewichte (Kandidat,
Normierung, Potenzen) sind für alle Adjungierten gleich. Weil `Summe_k shift_v(nt * W_k) =
shift_v(nt * Summe_k W_k)` gilt, werden die Gewichte aller Paare je Verschiebung `(sy, sx)` und
Ziel (`nach_anker`, `nach_x`) vorweg summiert; danach kostet jede Adjungierte nur noch eine
Multiplikation und ein Zurückstreuen je Verschiebung. Gemessen im Spike `bruecke_buendeln`
(Fassung A): etwa 2,3 s von 27 s je Iteration bei 1 mm.

Die Summationsreihenfolge ändert sich, das Ergebnis ist deshalb **nicht mehr bitgleich** zur
eingefrorenen Referenz in `test_bruecke_rueckwaerts_bitgleich.py`, sondern auf etwa 1e-15 relativ
gleich (Entscheidung des Nutzers, 13.11.2026: "wie es am meisten Sinn macht"). Der Vorwärtsweg
bleibt bitgleich.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_bruecke_rueckwaerts_bitgleich import FAELLE, _entwuerfe, _filter, _mit_referenz

import voxwerk.manufacturing.ueberhang as ueberhang

TOLERANZ = 1e-12


def _relativ(a: np.ndarray, b: np.ndarray) -> float:
    massstab = max(1.0, float(np.max(np.abs(b)))) if b.size else 1.0
    return float(np.max(np.abs(a - b))) / massstab if a.size else 0.0


class TestNaheDerReferenz:
    @pytest.mark.parametrize("fall", list(FAELLE))
    @pytest.mark.parametrize("anzahl", [1, 3])
    def test_backward_many_stimmt_auf_1e_12_relativ(self, fall: str, anzahl: int):
        argumente = FAELLE[fall]
        neu = _filter(*argumente)
        alt = _mit_referenz(_filter(*argumente))
        rng = np.random.default_rng(20261113)
        for name, x in _entwuerfe(neu.n_aktiv, rng).items():
            gs = [rng.standard_normal(neu.n_aktiv) for _ in range(anzahl)]
            assert np.array_equal(neu.forward(x), alt.forward(x)), name
            for g_neu, g_alt in zip(
                neu.backward_many(x, gs), alt.backward_many(x, gs), strict=True
            ):
                assert _relativ(g_neu, g_alt) < TOLERANZ, f"{fall}, {name}"

    def test_anderer_strafexponent(self):
        from voxwerk.core import Gitter, Zonen

        for p in (7.0, 2.5, 3.0):
            gitter = Gitter(9, 7, 6, h_mm=1.0)
            zonen = Zonen(
                aktiv=np.ones(gitter.nel, bool),
                fest=np.zeros(gitter.nel, bool),
                leer=np.zeros(gitter.nel, bool),
            )
            neu = ueberhang.Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0)
            alt = _mit_referenz(
                ueberhang.Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0)
            )
            rng = np.random.default_rng(7)
            x = rng.uniform(0.2, 0.9, neu.n_aktiv)
            gs = [rng.standard_normal(neu.n_aktiv) for _ in range(3)]
            for a, b in zip(neu.backward_many(x, gs), alt.backward_many(x, gs), strict=True):
                assert _relativ(a, b) < TOLERANZ, p

    def test_die_reihenfolge_der_adjungierten_aendert_das_ergebnis_je_vektor_nicht(self):
        argumente = FAELLE["10x8x6 h1 L6 fest+leer"]
        filt = _filter(*argumente)
        rng = np.random.default_rng(3)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        gs = [rng.standard_normal(filt.n_aktiv) for _ in range(3)]
        gerade = filt.backward_many(x, gs)
        umgekehrt = filt.backward_many(x, gs[::-1])[::-1]
        for a, b in zip(gerade, umgekehrt, strict=True):
            assert _relativ(a, b) < TOLERANZ


class TestEsWirdGebuendelt:
    """Das Zurückstreuen läuft je Verschiebung einmal und nicht je Paar und Term."""

    def test_die_zahl_der_streuungen_je_schicht_ist_durch_die_verschiebungen_begrenzt(
        self, monkeypatch
    ):
        filt = _filter(*FAELLE["11x9x7 h1 L8 fest+leer (lange Brücken)"])
        verschiebungen = set()
        for (dy, dx), _a_max, _b_max, paare in filt._brueckengruppen:
            for a, b in paare:
                verschiebungen.add(("anker", -a * dy, -a * dx))
                verschiebungen.add(("anker", b * dy, b * dx))
                verschiebungen.update(("x", v * dy, v * dx) for v in range(-(a - 1), b))
        aufrufe = []
        echt = ueberhang._produkt_zurueck_dazu

        def zaehle(ziel, faktor, gewicht, dy, dx):
            aufrufe.append((dy, dx))
            return echt(ziel, faktor, gewicht, dy, dx)

        monkeypatch.setattr(ueberhang, "_produkt_zurueck_dazu", zaehle)
        rng = np.random.default_rng(5)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        filt.backward_many(x, [rng.standard_normal(filt.n_aktiv) for _ in range(3)])
        schichten = filt.gitter.nelz
        assert 0 < len(aufrufe) <= schichten * len(verschiebungen)
        # Ohne Bündeln waeren es je Schicht (Paare x Terme) Aufrufe -- ein Vielfaches davon
        terme = sum(
            len(paare) * (a + b + 1) for _, _, _, paare in filt._brueckengruppen for a, b in paare
        )
        assert len(aufrufe) < schichten * terme

    def test_die_eingaben_bleiben_unberuehrt(self):
        filt = _filter(*FAELLE["9x7x6 h1 L4"])
        rng = np.random.default_rng(1)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        g = rng.standard_normal(filt.n_aktiv)
        x0, g0 = x.copy(), g.copy()
        filt.backward_many(x, [g])
        assert np.array_equal(x, x0) and np.array_equal(g, g0)
