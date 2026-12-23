# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Resonanzfrequenzen im ganzen Nachweis: Lager, Punktmassen und Lage aus der Aufgabe."""

from __future__ import annotations

import numpy as np
import pytest
from test_lagerkraefte import (  # noqa: F401 -- `ordner` ist eine Fixture
    FEST,
    RECHTS,
    B,
    H,
    L,
    _kraft,
    _nachweis,
    ordner,
)

ZUG = [_kraft(kraft_N=[0, 0, -20])]
MOTOR = {"name": "motor", "masse_g": 60.0, "schwerpunkt_mm": [L, B / 2, H / 2], "auswahl": RECHTS}
SCHWER = {"lastfall": 1, "richtung": [0, 0, -1]}


def _rechne(ordner, anzahl=3, feld=None, lager=FEST, **weitere):  # noqa: F811
    zusatz = {"resonanzen": anzahl, "resonanzfeld": feld}
    return _nachweis(ordner, lager, ZUG, zusatz=zusatz, **weitere)


def test_ohne_auftrag_keine_rechnung(ordner):  # noqa: F811
    assert _nachweis(ordner, FEST, ZUG).resonanz is None


def test_die_punktmasse_senkt_die_frequenz(ordner):  # noqa: F811
    leer = _rechne(ordner).resonanz
    schwer = _rechne(ordner, punktmassen=[MOTOR], schwerkraft=SCHWER).resonanz
    balken = 1.24e-3 * L * B * H
    assert leer.bauteilmasse_g == pytest.approx(balken) and leer.punktmasse_g == 0.0
    assert schwer.punktmasse_g == pytest.approx(60.0)
    # Dieselbe Steifigkeit am Ende: f² verhält sich wie 1 / (m + 33/140 Balken).
    verhaeltnis = np.sqrt(33 / 140 * balken / (60.0 + 33 / 140 * balken))
    gemessen = schwer.schwingungen[0].frequenz_Hz / leer.schwingungen[0].frequenz_Hz
    assert gemessen == pytest.approx(verhaeltnis, rel=0.03)


def test_der_nachweis_selbst_bleibt_gleich(ordner):  # noqa: F811
    ohne, mit = _nachweis(ordner, FEST, ZUG), _rechne(ordner)
    assert mit.auslastung_netz == ohne.auslastung_netz
    assert mit.verformungen == ohne.verformungen


def test_die_massenanteile_stehen_in_cad_koordinaten(ordner):  # noqa: F811
    """Anders gedruckt schwingt der Balken trotzdem quer zu seiner Länge, der CAD-Achse x."""
    r = _rechne(ordner, bett=(1, 0, 0)).resonanz
    laengs, quer, hoch = r.schwingungen[0].massenanteil
    assert laengs < 1e-3 and quer + hoch > 0.5


def test_das_feld_fuer_die_ansicht(ordner):  # noqa: F811
    feld: dict = {}
    r = _rechne(ordner, anzahl=2, feld=feld).resonanz
    assert feld["formen"].shape == (2, len(feld["knoten"]), 3) and len(r.schwingungen) == 2
    assert np.linalg.norm(feld["formen"][0], axis=1).max() == pytest.approx(1.0, abs=1e-6)
    assert np.all(feld["formen"][0][feld["knoten"][:, 0] < 1e-6] == 0.0)


def test_scheitert_sie_bleibt_der_nachweis_stehen(ordner, monkeypatch):  # noqa: F811
    def wirf(*_a, **_k):
        raise RuntimeError("kein Ergebnis")

    monkeypatch.setattr("voxwerk.validation.resonanz.rechne_resonanzen", wirf)
    feld: dict = {}
    e = _rechne(ordner, feld=feld)
    assert e.gelaufen and e.verformungen and not feld
    assert e.resonanz.hinweis == "kein Ergebnis" and not e.resonanz.schwingungen


def test_die_starre_punktmasse_haelt_ihre_flaechen_zusammen(ordner):  # noqa: F811
    """Ein Teil auf der Oberseite von x = 20 bis 60: Starr federt nur noch das Stück davor."""
    leicht = {
        **MOTOR,
        "schwerpunkt_mm": [L / 2, B / 2, H],
        "auswahl": {
            "flaechenstueck": {
                "eckpunkte_mm": [[20, 0, H], [60, 0, H], [60, B, H], [20, B, H]],
                "dreiecke": [[0, 1, 2], [0, 2, 3]],
            }
        },
    }
    fest = {**leicht, "verbindet_starr": True}
    lose = _rechne(ordner, punktmassen=[leicht], schwerkraft=SCHWER)
    starr = _rechne(ordner, punktmassen=[fest], schwerkraft=SCHWER)
    assert (lose.resonanz.starr, lose.resonanz.nur_gewicht) == ((), ("motor",))
    assert (starr.resonanz.starr, starr.resonanz.nur_gewicht) == (("motor",), ())
    f_lose, f_starr = (r.resonanz.schwingungen[0].frequenz_Hz for r in (lose, starr))
    # Weg der Masse bei x = 40: ohne Haken ∫ (40 - x)² über 0 bis 40, mit Haken nur über 0 bis 20.
    assert f_starr / f_lose == pytest.approx(np.sqrt(40**3 / (40**3 - 20**3)), rel=0.01)
    # Verformung und Festigkeit bleiben gleich.
    assert starr.verformungen == lose.verformungen
    assert starr.auslastung_netz == lose.auslastung_netz


def test_alle_bis_zu_einer_frequenz(ordner):  # noqa: F811
    vier = [s.frequenz_Hz for s in _rechne(ordner, anzahl=4).resonanz.schwingungen]
    feld: dict = {}

    def bis(hz):
        zusatz = {"resonanz_bis_Hz": hz, "resonanzfeld": feld}
        return _nachweis(ordner, FEST, ZUG, zusatz=zusatz).resonanz

    r = bis(1.001 * vier[2])
    assert [s.frequenz_Hz for s in r.schwingungen] == pytest.approx(vier[:3], rel=1e-5)
    assert len(feld["formen"]) == 3 and r.bis_Hz and not r.weitere
    # Darunter keine: Die niedrigste steht trotzdem da.
    r = bis(0.5 * vier[0])
    assert [s.frequenz_Hz for s in r.schwingungen] == pytest.approx(vier[:1], rel=1e-5)
