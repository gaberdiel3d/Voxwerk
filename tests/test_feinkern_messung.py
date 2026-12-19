# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Messbefehl `voxwerk feinkern-test` (fem/feinkern_messung.py), 19.12.2026."""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem import feinkern, feinkern_messung

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")

KLEIN = (12, 9, 7)


@pytest.fixture(autouse=True)
def _frische_wahl(monkeypatch):
    monkeypatch.delenv(feinkern.UMGEBUNGSVARIABLE, raising=False)
    feinkern.waehle.cache_clear()
    yield
    feinkern.waehle.cache_clear()


def test_das_testgitter_ist_fest_und_halb_leer():
    ke, s, fm, x, liste = feinkern_messung.testgitter(KLEIN)
    ke2, s2, *_ = feinkern_messung.testgitter(KLEIN)
    assert np.array_equal(s, s2) and np.array_equal(ke, ke2)
    assert np.allclose(ke, ke.T)
    assert (s == 0.0).mean() >= feinkern_messung.LEERANTEIL
    assert x.size == fm.size == 3 * 13 * 10 * 8
    assert np.all(np.diff(liste) > 0)


def test_messung_mit_c_kern():
    if feinkern._lade_c().art != "c":
        pytest.skip("C-Feinkern hier nicht verfügbar")
    m = feinkern_messung.messe(KLEIN, wiederholungen=2)
    assert m.c_f64_ms is not None and m.c_f64_ms > 0.0
    assert m.abweichung_f64 is not None and m.abweichung_f64 <= 1e-12
    assert m.abweichung_f32 is not None and m.abweichung_f32 <= 1e-5
    zeilen = feinkern_messung.als_text(m)
    assert zeilen[-1].startswith("Ergebnis: ")
    assert "C " in zeilen[-1] and "x (float64)" in zeilen[-1]


def test_messung_ohne_c_kern_nennt_den_grund(monkeypatch):
    monkeypatch.setenv(feinkern.UMGEBUNGSVARIABLE, "numba")
    m = feinkern_messung.messe(KLEIN, wiederholungen=1)
    assert m.c_f64_ms is None and m.abweichung_f64 is None
    assert m.numba_f64_ms > 0.0
    assert feinkern_messung.als_text(m)[-1].endswith(
        "Numba (eingestellt mit VOXWERK_FEINKERN=numba)"
    )


def test_keine_wiederholung_ist_ein_fehler():
    with pytest.raises(ValueError, match="mindestens 1"):
        feinkern_messung.messe(KLEIN, wiederholungen=0)


def test_englische_ausgabe():
    from voxwerk.ui import sprache

    m = feinkern_messung.Messung(
        "Testprozessor",
        "testarch",
        True,
        4,
        "C mit AVX2",
        (2, 2, 2),
        27,
        10.0,
        11.0,
        4.0,
        3.0,
        1e-16,
        1e-7,
    )
    alt = sprache.sprache()
    try:
        sprache.setze_sprache("en")
        zeilen = feinkern_messung.als_text(m)
    finally:
        sprache.setze_sprache(alt)
    assert zeilen[0] == "Processor: Testprozessor (testarch), AVX2/FMA: yes, 4 threads"
    assert zeilen[1] == "Fine kernel: C with AVX2"
    assert zeilen[-1] == (
        "Result: Testprozessor | testarch | 4 threads | C 2.50x (float64), 3.67x (float32)"
    )


def test_prozessorname_ist_nicht_leer():
    assert feinkern_messung.prozessorname().strip()


def test_befehl_in_der_kommandozeile(capsys, monkeypatch):
    from voxwerk import cli

    monkeypatch.setattr(feinkern_messung, "ABMESSUNGEN", KLEIN)
    monkeypatch.setattr(
        feinkern_messung,
        "messe",
        lambda wiederholungen: feinkern_messung.Messung(
            "P", "a", True, 2, "C mit AVX2", KLEIN, 10, 1.0, 1.0, 0.5, 0.25, 0.0, 0.0
        ),
    )
    assert cli.haupt(["feinkern-test", "--wiederholungen", "3"]) == 0
    ausgabe = capsys.readouterr().out
    assert "Ergebnis: P | a | 2 Threads | C 2.00x (float64), 4.00x (float32)" in ausgabe
