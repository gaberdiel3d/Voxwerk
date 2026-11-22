# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Keine Referenzzyklen, die große Felder über eine Iteration hinaus festhalten.

Gemessen am 03.11.2026 (`docs/arbeitsstand.md`, "Feinste Voxelgröße der
Optimierung"): Ohne `gc.collect()` wuchs die Speicherspitze bei 1 mm um rund
1,2 GB je Iteration. Ursache (gefunden am 08.11.2026): Der V-Zyklus des
Mehrgitters war eine innere rekursive Funktion, die sich über ihre
Closure-Zelle selbst hielt -- und mit ihr die ganze Hierarchie samt feiner
Matrix. Solche Zyklen gibt erst der Garbage Collector der Generation 2 frei.

Die Tests laufen mit abgeschaltetem Garbage Collector: Was dann nicht über
die Referenzzählung frei wird, hängt in einem Zyklus.
"""

from __future__ import annotations

import gc
import weakref
from collections.abc import Iterator

import numpy as np
import pytest
import scipy.sparse as sp

from tests.test_mehrgitter import _aufgabe, _loeser, _modell
from voxwerk.fem import mehrgitter as mg
from voxwerk.optimize.lauf import baue_funktionale


@pytest.fixture
def ohne_gc() -> Iterator[None]:
    gc.collect()
    war_an = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        gc.set_debug(0)
        gc.garbage.clear()
        if war_an:
            gc.enable()


def _zyklischer_muell() -> list[object]:
    """Was der Garbage Collector jetzt nur noch über Zyklen fände."""
    gc.set_debug(gc.DEBUG_SAVEALL)
    try:
        gc.collect()
        return list(gc.garbage)
    finally:
        gc.set_debug(0)
        gc.garbage.clear()


def test_hierarchie_wird_ohne_garbage_collector_frei(ohne_gc: None) -> None:
    operator, k, s, kraft = _modell((8, 4, 4))
    loeser = _loeser(operator, k, s)
    assert loeser._hierarchie is not None
    loeser.solve(kraft)
    assert loeser.verfahren_zuletzt == "mehrgitter"
    hierarchie = weakref.ref(loeser._hierarchie)
    del loeser
    assert hierarchie() is None


def test_v_zyklus_hinterlaesst_keinen_zyklus(ohne_gc: None) -> None:
    operator, k, s, _kraft = _modell((8, 4, 4))
    loeser = _loeser(operator, k, s)
    assert loeser._hierarchie is not None
    mg.v_zyklus(loeser._hierarchie, np.ones(k.shape[0]), mg.TSCHEBYSCHOW_GRAD)
    del loeser
    muell = _zyklischer_muell()
    assert not [o for o in muell if isinstance(o, mg.Hierarchie | sp.spmatrix)]


def test_auswertung_mit_mehrgitter_hinterlaesst_keine_grossen_zyklen(ohne_gc: None) -> None:
    """Eine Iteration des Produktpfads (Zustand, Adjungierte, Festigkeit, Warmstart)."""
    funktionale = baue_funktionale(
        _aufgabe(), verfahren="mehrgitter", mit_festigkeit=True, warmstart=True
    )
    x = np.full(funktionale.n_aktiv, 0.5)
    # Die erste Auswertung darf einmalige Zyklen (Importe, Zwischenspeicher
    # von Bibliotheken) erzeugen; gezählt wird erst danach.
    funktionale.auswerten(x, strafexponent=3.0)
    _zyklischer_muell()
    for schritt in range(2):
        werte = funktionale.auswerten(x + 1e-3 * (schritt + 1), strafexponent=3.0)
        del werte
        muell = _zyklischer_muell()
        verdaechtig = [
            type(o).__qualname__
            for o in muell
            if isinstance(o, sp.spmatrix | mg.Hierarchie)
            or type(o).__module__.startswith("voxwerk")
        ]
        assert not verdaechtig, verdaechtig
