# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Linke Leiste bei breiter Schrift und Qts eigene Texte (Test unter Linux, 29.12.2026)."""

from __future__ import annotations

import re

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pyvistaqt")

from PySide6 import QtGui, QtWidgets  # noqa: E402


@pytest.fixture
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    vorher, blatt, farben = app.font(), app.styleSheet(), app.palette()
    art = app.style().objectName()
    yield app
    from voxwerk.ui.qt.uebersetzen import stelle_qt_um
    from voxwerk.ui.sprache import setze_sprache

    app.setStyle(art)
    app.setStyleSheet(blatt)
    app.setPalette(farben)
    app.setFont(vorher)
    setze_sprache("de")
    stelle_qt_um()


@pytest.mark.parametrize("groesse", [5, 6])
def test_die_linke_leiste_schneidet_nichts_ab(app, groesse):
    """Ohne Bildschirm nimmt Qt eine Ersatzschrift, rund doppelt so breit wie eine echte: 5 und 6
    Punkt sind dort so breit wie 9 Punkt unter Windows und 11 Punkt unter Ubuntu."""
    from voxwerk.ui.qt import stil
    from voxwerk.ui.qt.fenster import Hauptfenster

    schrift = QtGui.QFont(app.font())
    schrift.setPointSize(groesse)
    app.setFont(schrift)
    stil.wende_an(app)  # wie `fenster.starte`
    app.setFont(schrift)
    fenster = Hauptfenster()
    try:
        fenster.resize(1500, 900)
        flaeche = fenster._arbeitsoberflaeche
        flaeche.flaeche.setCurrentWidget(flaeche.teilung)
        fenster.show()
        app.processEvents()
        for nummer in range(3):
            flaeche.phasen.setCurrentIndex(nummer)
            app.processEvents()
            rolle = flaeche.seiten.widget(nummer)
            assert rolle.horizontalScrollBar().maximum() == 0, flaeche.phasen.tabText(nummer)
        assert flaeche.inspektor.width() <= 500
    finally:
        fenster.close()
        fenster.deleteLater()


@pytest.mark.parametrize("breite", [1280, 1500])
def test_umbrochene_texte_behalten_ihre_hoehe(app, breite):
    """Bei wenig Fensterhöhe gab das Formular einem zweizeiligen Text nur eine Zeile."""
    from voxwerk.ui.qt import stil
    from voxwerk.ui.qt.fenster import Hauptfenster

    schrift = QtGui.QFont(app.font())
    schrift.setPointSize(6)
    app.setFont(schrift)
    stil.wende_an(app)
    app.setFont(schrift)
    fenster = Hauptfenster()
    try:
        fenster.resize(breite, 700)
        flaeche = fenster._arbeitsoberflaeche
        flaeche.flaeche.setCurrentWidget(flaeche.teilung)
        flaeche.phasen.setCurrentIndex(1)
        fenster.show()
        app.processEvents()
        for text in ("kurz", "Rechenzeit: noch nicht gemessen -- 'Kalibrieren' misst sie. " * 2):
            for feld in (fenster._zeittext, fenster._voxeltext, fenster._bauteilmasse):
                feld.setText(text)
            for _ in range(10):
                app.processEvents()
            for feld in (fenster._zeittext, fenster._voxeltext, fenster._bauteilmasse):
                assert feld.height() >= feld.heightForWidth(feld.width()), text
    finally:
        fenster.close()
        fenster.deleteLater()


def _knopftexte() -> set[str]:
    kasten = QtWidgets.QMessageBox()
    art = QtWidgets.QMessageBox.StandardButton
    kasten.setStandardButtons(art.Yes | art.No | art.Cancel)
    return {k.text().replace("&", "") for k in kasten.buttons()}


def test_qts_eigene_knoepfe_folgen_der_sprache(app):
    from voxwerk.ui.qt.uebersetzen import stelle_qt_um
    from voxwerk.ui.sprache import setze_sprache

    for kuerzel, texte in (
        ("de", {"Ja", "Nein", "Abbrechen"}),
        ("en", {"Yes", "No", "Cancel"}),
        ("de", {"Ja", "Nein", "Abbrechen"}),
    ):
        setze_sprache(kuerzel)
        stelle_qt_um()
        assert _knopftexte() == texte


def test_ohne_sprachwechsel_bleibt_qts_uebersetzer_eingesetzt(app):
    """Jeder Tausch benachrichtigt alle Fenster; mit vielen offenen dauerte das Sekunden."""
    from voxwerk.ui.qt import uebersetzen
    from voxwerk.ui.sprache import setze_sprache

    setze_sprache("de")
    uebersetzen.stelle_qt_um()
    erster = uebersetzen._QT_SPRACHE["de"]
    uebersetzen.stelle_qt_um()
    assert uebersetzen._QT_SPRACHE == {"de": erster}


def test_qt_kennt_jede_farbe_des_berichts():
    """Vierstellige Farben (#rgba) kennt der Bericht im Browser, das Fenster (Qt) nicht."""
    from voxwerk.report.bericht import _STIL

    assert not re.search(r"#(?:[0-9a-fA-F]{4}|[0-9a-fA-F]{8})\b", _STIL)
