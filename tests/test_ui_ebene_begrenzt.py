# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Im Fenster wird eine angeklickte Fläche zu einer begrenzten Ebene (24.11.2026).

Der Befund am Wandwinkel: Wer eine gekrümmte Fläche (die Senkung einer Bohrung) anklickte, bekam
eine **unbegrenzte** Ebene durch den Trefferpunkt; sie sperrte jede Stelle des Bauteils auf ihr.
Jetzt trägt die Ebene aus einem Klick eine Begrenzung, und eine gekrümmte Fläche wird mit einer
Erklärung abgelehnt, statt still auf die unbegrenzte Ebene zurückzufallen.

Offscreen-Qt wie `test_ui_strg_auswahl.py`, dessen Dialogattrappe und Klickhilfe mitbenutzt werden.
"""

# ruff: noqa: F811 -- Fixtures aus test_ui_strg_auswahl.py, hier als Parameter benutzt
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("PySide6")

from test_ui_strg_auswahl import (  # noqa: E402, F401
    LINKS,
    OBEN,
    RECHTS,
    _dialog,
    _klicke,
    anwendung,
    fenster,
    mit_bauteil,
    qt,
)


def _letzte_auswahl(fenster, art: str):
    eintrag = [e for e in fenster._neue if e[0] == art][-1]
    return eintrag[2]


class TestEineEbeneAusDemKlick:
    def test_ein_lager_auf_einer_ebenen_flaeche_traegt_die_begrenzung(
        self, mit_bauteil, monkeypatch
    ):
        mit_bauteil._markiermodus_lager()
        _klicke(mit_bauteil, monkeypatch, OBEN)
        w = _letzte_auswahl(mit_bauteil, "lager").werte
        assert "begrenzung" in w
        # Die Begrenzung sitzt auf der angeklickten Fläche (Oberseite, 60 x 20 mm).
        assert w["begrenzung"]["mittelpunkt_mm"] == pytest.approx([30.0, 10.0, 10.0], abs=0.5)
        assert w["begrenzung"]["kanten_mm"][0] > 60.0 and w["begrenzung"]["kanten_mm"][1] > 20.0

    def test_eine_kraft_traegt_sie_auch(self, mit_bauteil, monkeypatch):
        mit_bauteil._markiermodus_kraft()
        _klicke(mit_bauteil, monkeypatch, RECHTS)
        assert "begrenzung" in _letzte_auswahl(mit_bauteil, "kraft").werte

    def test_die_ebene_trifft_nur_das_angeklickte_stueck(self, mit_bauteil, monkeypatch):
        """Die Gegenseite liegt nicht auf der Ebene, ein Punkt weit daneben auch nicht."""
        from voxwerk.geometry_in.auswahl import Ebene

        mit_bauteil._markiermodus_lager()
        _klicke(mit_bauteil, monkeypatch, OBEN)
        angabe = _letzte_auswahl(mit_bauteil, "lager")
        e: Ebene = angabe.erzeuge("e", np.eye(3), np.zeros(3))
        d = e.abstand(np.array([[30.0, 10.0, 10.0], [300.0, 10.0, 10.0], [30.0, 500.0, 10.0]]))
        assert np.isfinite(d[0])
        assert np.isinf(d[1]) and np.isinf(d[2])


class TestEineGekruemmteFlaeche:
    def test_sie_wird_abgelehnt_und_nichts_vorgemerkt(self, mit_bauteil, monkeypatch):
        gemeldet: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "warning", staticmethod(lambda *a, **k: gemeldet.append(str(a[2])))
        )
        monkeypatch.setattr(type(mit_bauteil), "_flaechenfund", lambda _s, _o: None)
        vorher = len(mit_bauteil._neue)
        mit_bauteil._markiermodus_lager()
        _klicke(mit_bauteil, monkeypatch, OBEN)
        assert len(mit_bauteil._neue) == vorher, "Es darf keine unbegrenzte Ebene entstehen."
        assert len(gemeldet) == 1
        assert "gekrümmte Fläche" in gemeldet[0]
        assert "Bohrung" in gemeldet[0]

    def test_auch_das_sammeln_mit_strg_lehnt_sie_ab(self, mit_bauteil, monkeypatch):
        gemeldet: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "warning", staticmethod(lambda *a, **k: gemeldet.append(str(a[2])))
        )
        monkeypatch.setattr(type(mit_bauteil), "_flaechenfund", lambda _s, _o: None)
        mit_bauteil._markiermodus_lager()
        _klicke(mit_bauteil, monkeypatch, LINKS, strg=True)
        assert mit_bauteil._sammlung == []
        assert len(gemeldet) == 1

    def test_der_geschuetzte_bereich_behaelt_seinen_eigenen_satz(self, mit_bauteil, monkeypatch):
        """Für ihn ist die Meldung unverändert (Zone statt Auswahl)."""
        gemeldet: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "warning", staticmethod(lambda *a, **k: gemeldet.append(str(a[2])))
        )
        monkeypatch.setattr(type(mit_bauteil), "_flaechenfund", lambda _s, _o: None)
        mit_bauteil._markiermodus_geschuetzt()
        _klicke(mit_bauteil, monkeypatch, OBEN)
        assert len(gemeldet) == 1
        assert "weder eine Bohrung, eine Senkung noch eine ebene" in gemeldet[0]
        assert "STEP" in gemeldet[0]


class TestEineBohrungBleibtEinZylinder:
    def test_der_zylinder_hat_weiter_keine_begrenzung_noetig(self, mit_bauteil, monkeypatch):
        """Ein Zylinder ist durch seine Länge begrenzt; an ihm ändert sich nichts."""
        from voxwerk.ui.flaechen import Zylinderfund

        fund = Zylinderfund(
            mittelpunkt_mm=np.array([30.0, 10.0, 5.0]),
            achse=np.array([0.0, 0.0, 1.0]),
            radius_mm=2.0,
            laenge_mm=10.0,
            loch=True,
            abweichung_mm=0.0,
            dreiecke=20,
        )
        monkeypatch.setattr(type(mit_bauteil), "_flaechenfund", lambda _s, _o: fund)
        mit_bauteil._markiermodus_lager()
        _klicke(mit_bauteil, monkeypatch, OBEN)
        assert _letzte_auswahl(mit_bauteil, "lager").art == "zylinder"
