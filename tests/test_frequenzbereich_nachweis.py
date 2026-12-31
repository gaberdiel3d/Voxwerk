# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Frequenzbereiche freihalten: Nachweis am Netz, Urteil, Bericht, Suche und Datei."""

from __future__ import annotations

import json

import numpy as np
import pytest
from test_lagerkraefte import FEST, _kraft, _nachweis, ordner  # noqa: F401 -- Fixture

from voxwerk.core.frequenz import Frequenzbereich, frequenzausnutzung, pruefe_bereich
from voxwerk.leichtsuche import lies_befund
from voxwerk.projekt import _frequenzschritt
from voxwerk.report.bericht import Bericht, _resonanz_in_bericht, als_html
from voxwerk.strength.resonanzbild import lies_schwingungen, schreibe_schwingungen
from voxwerk.urteil import BEANSTANDET, BESTANDEN, NICHT_AUSFUEHRBAR, STATUS_JSON
from voxwerk.validation.am_netz import Netznachweis
from voxwerk.validation.resonanz import Resonanzbefund, Schwingung

MASCHINE = Frequenzbereich("Maschine", 45.0, 55.0)
MOTOR = Frequenzbereich("Motor", 100.0, 150.0)


def _befund(*frequenzen, bereiche=(MASCHINE, MOTOR), weitere=False) -> Resonanzbefund:
    schwingungen = tuple(Schwingung(f, (0.0, 0.0, 0.5)) for f in frequenzen)
    return Resonanzbefund(schwingungen, bis_Hz=150.0, weitere=weitere, bereiche=bereiche)


# --- Vergleich ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("frequenzen", "vollstaendig", "darin", "frei"),
    [
        ((60.0, 200.0), False, (), True),  # eine darüber belegt: Darin fehlt keine
        ((60.0, 120.0), False, (120.0,), False),
        ((60.0,), False, (), False),  # bis 150 Hz könnte noch eine kommen
        ((60.0,), True, (), True),
        ((100.0,), True, (100.0,), False),  # die Enden gehören dazu
        ((150.0,), True, (150.0,), False),
    ],
)
def test_frei_ist_ein_bereich_ohne_frequenz_darin(frequenzen, vollstaendig, darin, frei):
    b = pruefe_bereich(MOTOR, frequenzen, vollstaendig)
    assert (b.darin_Hz, b.frei) == (darin, frei)


def test_die_ausnutzung_trennt_gestoert_von_frei():
    def anteil(*f):
        return frequenzausnutzung(_befund(*f).bereichsbefunde, f)

    assert anteil(200.0) == pytest.approx((150 / 200) ** 2)
    assert anteil(120.0) == pytest.approx((150 / 120) ** 2)
    assert anteil(150.0) > 1.0  # genau am Ende: gestört
    # Zwischen den Bereichen stört eine Frequenz nicht; es zählt der Abstand der nächsten.
    assert anteil(70.0, 300.0) == pytest.approx(0.25)


# --- Urteil ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("befund", "zustand", "text"),
    [
        (_befund(200.0), BESTANDEN, ""),
        (_befund(70.0, 200.0), BESTANDEN, ""),
        (_befund(51.25, 200.0), BEANSTANDET, "bei 51,2 Hz mit; 'Maschine' soll von 45 bis 55 Hz"),
        (_befund(120.0, 130.0), BEANSTANDET, "bei 120,0 Hz mit; 'Motor'"),
        (_befund(20.0, weitere=True), NICHT_AUSFUEHRBAR, "mehr Resonanzfrequenzen"),
        (Resonanzbefund(hinweis="Kein Speicher.", bereiche=(MOTOR,)), NICHT_AUSFUEHRBAR, "Kein"),
        (None, NICHT_AUSFUEHRBAR, "Nachweis am fertigen Netz"),
    ],
)
def test_das_urteil_nennt_die_stoerende_frequenz(befund, zustand, text):
    schritt = _frequenzschritt(befund)
    assert (schritt.name, schritt.zustand) == ("frequenzbereich", zustand)
    assert text in schritt.grund


# --- Nachweis ----------------------------------------------------------------------------------


def _rechne(ordner, feld=None, **zusatz):  # noqa: F811
    angaben = {"resonanzfeld": feld, **zusatz}
    return _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -20])], zusatz=angaben).resonanz


def test_der_nachweis_rechnet_auch_ohne_den_haken(ordner):  # noqa: F811
    vier = [s.frequenz_Hz for s in _rechne(ordner, resonanzen=4).schwingungen]
    feld: dict = {}

    def mit(von, bis, **zusatz):
        return _rechne(ordner, feld, frequenzbereiche=(Frequenzbereich("b", von, bis),), **zusatz)

    # Unter der tiefsten: frei, und drei Schwingungen darüber stehen trotzdem da.
    r = mit(0.0, 0.5 * vier[0])
    assert [s.frequenz_Hz for s in r.schwingungen] == pytest.approx(vier[:3], rel=1e-5)
    assert r.bereichsbefunde[0].frei and len(feld["formen"]) == 3

    # Die dritte liegt darin; alle bis dahin sind da.
    r = mit(0.99 * vier[2], 1.001 * vier[2])
    (b,) = r.bereichsbefunde
    assert b.darin_Hz == pytest.approx((vier[2],), rel=1e-5)
    assert b.darunter_Hz == pytest.approx(vier[:2], rel=1e-5)

    # Eine verlangte Anzahl gilt weiter.
    assert len(mit(0.0, 1.0, resonanzen=4).schwingungen) == 4


# --- Bericht, Datei, Suche ---------------------------------------------------------------------


def _html(befund) -> str:
    b = Bericht(titel="Probe")
    _resonanz_in_bericht(b, Netznachweis(resonanz=befund))
    return als_html(b)


def test_der_bericht_sagt_was_in_und_unter_dem_bereich_liegt():
    text = _html(_befund(38.0, 51.2, 200.0))
    assert "Maschine: 45 bis 55 Hz" in text and "nicht frei" in text
    assert "schwingt das Bauteil mit: 51,2 Hz" in text
    assert "Darunter liegt eine Resonanzfrequenz bei 51,2 Hz" in text  # unter dem Motor
    assert "nicht frei" not in _html(_befund(200.0))


def test_die_bereiche_stehen_in_der_datei_der_schwingungen(tmp_path):
    knoten, tets = np.zeros((4, 3)), np.array([[0, 1, 2, 3]])
    werte = ([50.0], np.zeros((1, 3)), np.zeros((1, 4, 3)))
    datei = tmp_path / "r.npz"
    schreibe_schwingungen(datei, knoten, tets, *werte, bereiche=(MASCHINE, MOTOR))
    assert lies_schwingungen(datei).bereiche == (MASCHINE, MOTOR)
    schreibe_schwingungen(datei, knoten, tets, *werte)
    assert lies_schwingungen(datei).bereiche == ()
    # Eine Datei von früher kennt die Bereiche nicht.
    with np.load(datei) as d:
        alt = {n: d[n] for n in d.files if not n.startswith("bereich")}
    np.savez(datei, **alt)
    assert lies_schwingungen(datei).bereiche == ()


@pytest.mark.parametrize(("ausnutzung", "haelt"), [(0.8, True), (1.2, False)])
def test_die_suche_wertet_den_bereich(tmp_path, ausnutzung, haelt):
    werte = {"koerper": 1, "auslastung_netz": 0.4, "frequenzausnutzung": ausnutzung}
    daten = {"schritte": {}, "messwerte": werte}
    (tmp_path / STATUS_JSON).write_text(json.dumps(daten), encoding="utf-8")
    b = lies_befund(tmp_path, 50)
    assert b.kennzahlen["frequenz"] == ausnutzung and b.haelt == haelt
