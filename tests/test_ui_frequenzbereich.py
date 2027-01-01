# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Knopf „Frequenzbereich“, sein Fenster, die Liste und das Diagramm (Nutzer, 31.12.2026)."""

from __future__ import annotations

import numpy as np
import pytest
from test_ui_drehgriff import anwendung, fenster  # noqa: F401

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.core.frequenz import Frequenzbereich  # noqa: E402
from voxwerk.ui.qt import lastdetails, varianten  # noqa: E402


def _lege_an(f, monkeypatch, von, bis, name=None, neuer_name=None):
    def ausfuehren(self):
        self._von.setValue(von)
        self._bis.setValue(bis)
        if neuer_name is not None:
            self._name.setText(neuer_name)
        self._annehmen()
        return self.result()

    monkeypatch.setattr(lastdetails.FrequenzbereichDialog, "exec", ausfuehren)
    f._frequenzbereich_festlegen(name)


def _eintraege(f) -> list:
    f._arbeitsoberflaeche.aktualisiere()
    baum = f._arbeitsoberflaeche.baum
    for i in range(baum.topLevelItemCount()):
        gruppe = baum.topLevelItem(i)
        if gruppe.text(0) == "Allgemeine Einwirkungen":
            return [
                gruppe.child(j)
                for j in range(gruppe.childCount())
                if gruppe.child(j).data(0, varianten.ROLLE_ALLGEMEIN).startswith("frequenzbereich:")
            ]
    return []


def test_der_knopf_legt_bereiche_an_und_aendert_sie(fenster, monkeypatch):  # noqa: F811
    assert fenster.aktuelle_konfiguration().frequenzbereiche == ()
    assert _eintraege(fenster) == []
    assert "einwirkung.frequenzbereich" in fenster._knoepfe
    _lege_an(fenster, monkeypatch, 45.0, 55.0)
    _lege_an(fenster, monkeypatch, 0.0, 120.5, neuer_name="Motor")
    _lege_an(fenster, monkeypatch, 44.0, 55.0, name="Frequenzbereich 1")
    assert fenster.aktuelle_konfiguration().frequenzbereiche == (
        Frequenzbereich("Frequenzbereich 1", 44.0, 55.0),
        Frequenzbereich("Motor", 0.0, 120.5),
    )
    assert [e.text(0) for e in _eintraege(fenster)] == [
        "Frequenzbereich 1 · 44–55 Hz",
        "Motor · 0–120,5 Hz",
    ]


def test_ein_leerer_oder_verkehrter_bereich_wird_nicht_angenommen(anwendung, monkeypatch):  # noqa: F811
    gemeldet: list = []
    monkeypatch.setattr(qt.QMessageBox, "warning", lambda *a: gemeldet.append(a[2]))
    dialog = lastdetails.FrequenzbereichDialog(None)
    dialog._annehmen()
    dialog._von.setValue(100.0)
    dialog._bis.setValue(50.0)
    dialog._annehmen()
    assert len(gemeldet) == 2 and not dialog.result()
    dialog._bis.setValue(150.0)
    assert dialog._drehzahl.text() == "Das sind 6.000 bis 9.000 U/min."
    dialog._annehmen()
    assert dialog.result() and dialog.ergebnis().bis_Hz == 150.0


def test_gleicher_name_wird_abgelehnt(fenster, monkeypatch):  # noqa: F811
    gemeldet: list = []
    monkeypatch.setattr(qt.QMessageBox, "warning", lambda *a: gemeldet.append(a[2]))
    for _ in range(2):
        _lege_an(fenster, monkeypatch, 10.0, 20.0, neuer_name="Motor")
    assert len(gemeldet) == 1 and "Motor" in gemeldet[0]
    assert len(fenster.aktuelle_konfiguration().frequenzbereiche) == 1


def test_bearbeiten_und_loeschen_aus_der_liste(fenster, monkeypatch):  # noqa: F811
    _lege_an(fenster, monkeypatch, 45.0, 55.0, neuer_name="Maschine")
    _lege_an(fenster, monkeypatch, 100.0, 150.0, neuer_name="Motor")
    a = fenster._arbeitsoberflaeche
    (erster, _zweiter) = _eintraege(fenster)
    assert erster.data(0, varianten.ROLLE_ALLGEMEIN) == "frequenzbereich:Maschine"
    a.baum.setCurrentItem(erster)
    a._auswahl_loeschen()
    assert [b.name for b in fenster.aktuelle_konfiguration().frequenzbereiche] == ["Motor"]


def test_das_diagramm_zeigt_den_bereich(anwendung):  # noqa: F811
    from voxwerk.ui.qt.resonanztafel import Resonanztafel

    tafel = Resonanztafel()
    bereiche = (Frequenzbereich("Motor", 100.0, 150.0), Frequenzbereich("weit", 900.0, 1000.0))
    anteile = np.array([[0.0, 0.0, 0.6], [0.0, 0.5, 0.0]])
    tafel.fuelle([120.0, 400.0], anteile, bereiche)
    d = tafel.diagramm
    d.resize(360, d.height())
    ((links, rechts),) = d.baender_px()  # der zweite liegt über der Achse
    assert (links, rechts) == (d.stelle_px(100.0), d.stelle_px(150.0))
    bild = d.grab().toImage()

    def farbe(hz):
        punkt = bild.pixelColor(round(d.stelle_px(hz)), round(d._zeichenflaeche().top() + 3))
        return punkt.red() - punkt.blue()

    assert farbe(108.0) > farbe(250.0) + 20
    assert "'Motor'" in tafel.aussage.text()
    tafel.liste.setCurrentCell(1, 0)
    assert "'Motor'" not in tafel.aussage.text()
