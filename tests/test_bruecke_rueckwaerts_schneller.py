# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der schnellere Rückwärtsweg der Brücke vom 14.11.2026.

Drei Änderungen sind bitgleich (Puffer in `_hoch_mehrere`, Rahmen um die Zellen mit
Beitrag, Gewichte je Richtung als Stapel); geprüft wird das gegen die Referenz in
`test_bruecke_rueckwaerts_buendeln.py`. Eine ist es nicht: Der Vorfaktor der Normierung
kommt aus der Wurzel des Kandidaten statt aus zwei Potenzen,

    M^(P/q - 1) * S^(1/q - 1) = (Summe t^P)^(1/q) / (M * S),

und das nur, solange die rohe Summe nicht subnormal ist. Hier steht, dass beide Wege
übereinstimmen und dass der Rückfall greift, wo der kurze Weg nicht trägt.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing.ueberhang import (
    Ueberhangfilter,
    _hoch_mehrere,
    _rahmen_von,
)


def _filter(p: float = 40.0) -> Ueberhangfilter:
    gitter = Gitter(6, 5, 4, h_mm=1.0)
    n = gitter.nel
    zonen = Zonen(aktiv=np.ones(n, bool), fest=np.zeros(n, bool), leer=np.zeros(n, bool))
    return Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0)


def _terme(groesster: np.ndarray, rng: np.random.Generator, n: int = 7) -> np.ndarray:
    """Ein Stapel von n Termen je Zelle, dessen Betragsmaximum `groesster` ist."""
    anteile = rng.uniform(-0.05, 1.0, (n, *groesster.shape))
    anteile[rng.integers(0, n, groesster.shape), *np.indices(groesster.shape)] = 1.0
    return anteile * groesster


def _wurzel(filt: Ueberhangfilter, terme: np.ndarray, q: float) -> np.ndarray:
    """Wie im Brückenkandidaten: rohe Summe mit `pow`, dann hoch 1/q."""
    summe = terme[0] ** filt.p
    for zeile in terme[1:]:
        summe = summe + zeile**filt.p
    return summe ** (1.0 / q)


class TestKurzerWegDerNormierung:
    def test_stimmt_mit_den_potenzen_ueberein(self):
        filt = _filter()
        rng = np.random.default_rng(14)
        groesster = rng.uniform(1e-3, 1.0, (5, 6))
        terme = _terme(groesster, rng)
        q = 38.5
        lang, teiler, gew_lang = filt._normierung(terme, q, mit_gewichten=True)
        kurz, teiler_k, gew_kurz = filt._normierung(
            terme, q, mit_gewichten=True, wurzel=_wurzel(filt, terme, q)
        )
        assert np.array_equal(teiler, teiler_k)
        assert np.array_equal(gew_lang, gew_kurz)
        assert np.allclose(kurz, lang, rtol=1e-13, atol=0.0)
        assert not np.array_equal(kurz, lang)  # der kurze Weg ist wirklich gelaufen

    @pytest.mark.parametrize("winzig", [1e-9, 1e-12, 1e-200])
    def test_faellt_zurueck_wenn_die_rohe_summe_unterlaeuft(self, winzig):
        filt = _filter()
        rng = np.random.default_rng(3)
        groesster = rng.uniform(0.1, 1.0, (5, 6))
        groesster[2, 3] = winzig  # dort ist M^40 subnormal oder null
        terme = _terme(groesster, rng)
        q = 38.5
        lang, _, _ = filt._normierung(terme, q, mit_gewichten=True)
        kurz, _, _ = filt._normierung(terme, q, mit_gewichten=True, wurzel=_wurzel(filt, terme, q))
        assert np.all(np.isfinite(kurz))
        assert np.array_equal(kurz, lang)

    def test_zellen_ohne_terme_bleiben_null(self):
        filt = _filter()
        rng = np.random.default_rng(5)
        groesster = rng.uniform(0.1, 1.0, (5, 6))
        terme = _terme(groesster, rng)
        terme[:, 1, 1] = 0.0
        q = 38.5
        kurz, _, _ = filt._normierung(terme, q, mit_gewichten=True, wurzel=_wurzel(filt, terme, q))
        assert kurz[1, 1] == 0.0 and np.all(np.isfinite(kurz))

    @pytest.mark.parametrize("p", [7.0, 2.5])
    def test_nur_fuer_gerades_ganzes_p(self, p):
        filt = _filter(p)
        rng = np.random.default_rng(9)
        terme = _terme(rng.uniform(0.1, 1.0, (5, 6)), rng)
        q = p - 0.5
        lang, _, _ = filt._normierung(terme, q, mit_gewichten=True)
        mit, _, _ = filt._normierung(terme, q, mit_gewichten=True, wurzel=np.full((5, 6), np.nan))
        assert np.array_equal(lang, mit, equal_nan=True)


class TestPufferUndRahmen:
    def test_hoch_mehrere_mit_puffern_ist_bitgleich_und_schreibt_hinein(self):
        rng = np.random.default_rng(1)
        basis = rng.uniform(-0.2, 1.0, (4, 5, 6))
        puffer = [np.empty_like(basis) for _ in range(8)]
        ohne = _hoch_mehrere(basis, (40.0, 39.0, 32.0))
        mit = _hoch_mehrere(basis, (40.0, 39.0, 32.0), puffer)
        for a, b in zip(ohne, mit, strict=True):
            assert np.array_equal(a, b)
        assert all(any(np.shares_memory(m, f) for f in puffer) for m in mit)
        assert not np.shares_memory(mit[0], mit[2])

    def test_rahmen(self):
        maske = np.zeros((5, 7), bool)
        assert _rahmen_von(maske) is None
        maske[1, 2] = maske[3, 5] = True
        assert _rahmen_von(maske) == (slice(1, 4), slice(2, 6))
