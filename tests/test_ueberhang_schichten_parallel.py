# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Brückengewichte der Schichten dürfen nebeneinander gerechnet werden (17.11.2026).

Sie hängen nur am Vorwärtslauf, nicht an den Adjungierten (`Ueberhangfilter._brueckengewichte`).
`backward_many` rechnet sie ab `THREAD_SCHWELLE` Elementen auf Threads vorweg; das Ergebnis muss
**bitgleich** zum seriellen Weg sein. Gemessen (1 mm, 318.087 Elemente, 3 Adjungierte): 3,65 s ->
3,02 s je `backward_many`; mehr Threads wurden langsamer (6: 3,4 s, 12: 4,0 s).
"""

from __future__ import annotations

import numpy as np
import pytest
from test_bruecke_rueckwaerts_bitgleich import FAELLE, _entwuerfe, _filter

import voxwerk.manufacturing.ueberhang as ueberhang


@pytest.mark.parametrize("fall", list(FAELLE))
@pytest.mark.parametrize("threads", [1, 2, 4])
def test_parallel_ist_bitgleich_zum_seriellen_weg(fall: str, threads: int, monkeypatch) -> None:
    filt = _filter(*FAELLE[fall])
    rng = np.random.default_rng(20261117)
    for name, x in _entwuerfe(filt.n_aktiv, rng).items():
        gs = [rng.standard_normal(filt.n_aktiv) for _ in range(3)]
        monkeypatch.setattr(ueberhang, "THREAD_SCHWELLE", 10**12)
        seriell = filt.backward_many(x, gs)
        monkeypatch.setattr(ueberhang, "THREAD_SCHWELLE", 0)
        monkeypatch.setattr(ueberhang, "THREADS", threads)
        parallel = filt.backward_many(x, gs)
        for a, b in zip(seriell, parallel, strict=True):
            assert np.array_equal(a, b), f"{fall}, {name}"


def test_unter_der_schwelle_wird_nicht_parallel_gerechnet(monkeypatch) -> None:
    filt = _filter(*FAELLE[next(iter(FAELLE))])

    def verboten(*_a, **_k):
        raise AssertionError("Threads unter der Schwelle")

    monkeypatch.setattr(ueberhang, "ThreadPoolExecutor", verboten)
    x = _entwuerfe(filt.n_aktiv, np.random.default_rng(1))
    name = next(iter(x))
    filt.backward_many(x[name], [np.ones(filt.n_aktiv)])
