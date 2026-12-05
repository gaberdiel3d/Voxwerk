# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Audit B37 (05.12.2026): Zahlen mit dem eingestellten Dezimalzeichen, Längen in der Einheit.

Farbskala, Lagentabelle, Schnellanalyse und Lastentabelle schrieben einen festen Punkt und "mm",
gleich was eingestellt war.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen

ZOLL = eh.einheit("laenge", "in")


@pytest.fixture
def komma():
    alt = zahlen.einstellung()
    zahlen.setze_einstellung(zahlen.KOMMA)
    yield
    zahlen.setze_einstellung(alt)


def test_flaeche_in_der_laengeneinheit_zum_quadrat(komma) -> None:
    assert eh.formatiere_flaeche(1234.6, eh.einheit("laenge", "mm"), 0) == "1.235 mm²"
    assert eh.formatiere_flaeche(645.16, ZOLL, 3) == "1,000 in²"


def test_farbskala_mit_komma(komma) -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.farbskala import beschriftung

    assert beschriftung(1.5, 10.0) == "1,5"
    assert beschriftung(0.25, 0.5) == "0,25"


def test_lagentabelle_mit_komma_und_einheit(komma) -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.ausrichtungsdialog import zellentexte

    z = SimpleNamespace(
        rang=1,
        zwischenschicht=0.1234,
        stuetzbedarf=0.125,
        stuetzbedarf_zaehlt=True,
        bettflaeche_mm2=645.16,
        empfohlen=False,
    )
    texte = zellentexte(z, ZOLL)
    assert texte[2] == "0,123"
    assert texte[3] == "12,5 %"
    assert texte[4] == "1,000 in²"


def test_schnellanalyse_zusatz_in_der_einheit(komma) -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.analysedialog import zusatztext

    e = SimpleNamespace(
        auslastung_voll=0.5,
        auslastung_voll_gitter_mm=25.4,
        voxelkante_mm=2.54,
        elemente=1000,
        sekunden=12.0,
    )
    text = zusatztext(e, ZOLL)
    assert "0,500" in text
    assert "mm" not in text
    assert "Gitter 1 in" in text and "0,1000 in" in text


def test_lastentabelle_vektor_in_der_einheit(komma) -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.lastendialog import vektortext

    assert vektortext(np.array([25.4, 0.0, 2.54]), ZOLL) == "(1; 0; 0,1) in"
