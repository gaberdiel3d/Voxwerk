# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Audit Paket C (05.12.2026): Häkchen, gedämpfter Hauptknopf, scharfe Symbole.

Was hier steht, ist prüfbar ohne Hinsehen: dass Qt das Stylesheet ohne Fehler liest, dass das
Häkchen als Bild entsteht und dass die Regeln für den Zustand "aus" da sind. Wie es aussieht,
zeigt erst ein Blick ins Fenster.
"""

from __future__ import annotations

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets")
from PySide6 import QtCore, QtGui  # noqa: E402


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


def test_qt_liest_das_stylesheet_ohne_warnung(anwendung, tmp_path: Path) -> None:
    from voxwerk.ui.qt.stil import haken_bild, stylesheet

    meldungen: list[str] = []

    def merke(_art, _ort, text):
        meldungen.append(text)

    alt = QtCore.qInstallMessageHandler(merke)
    try:
        knopf = qt.QCheckBox("x")
        knopf.setStyleSheet(stylesheet(haken_bild(tmp_path)))
        knopf.ensurePolished()
    finally:
        QtCore.qInstallMessageHandler(alt)
    assert not [m for m in meldungen if "parse" in m.lower()]


def test_das_haeckchen_ist_ein_bild_in_doppelter_aufloesung(anwendung, tmp_path: Path) -> None:
    from voxwerk.ui.qt.stil import haken_bild

    pfad = Path(haken_bild(tmp_path))
    bild = QtGui.QImage(str(pfad))
    assert not bild.isNull() and bild.width() == 28
    assert "image: url(" in __import__("voxwerk.ui.qt.stil", fromlist=["x"]).stylesheet(str(pfad))


def test_der_hauptknopf_hat_einen_zustand_aus() -> None:
    from voxwerk.ui.qt.stil import stylesheet

    css = stylesheet()
    assert "QPushButton#hauptknopf:disabled" in css
    assert "QPushButton#hauptknopf:pressed" in css


def test_farbsymbol_in_doppelter_aufloesung(anwendung) -> None:
    from voxwerk.ui.qt.stil import farbsymbol

    bild = farbsymbol("#ff0000").pixmap(QtCore.QSize(16, 16), 2.0)
    assert bild.devicePixelRatio() == 2.0
    assert bild.width() == 32


def test_protokoll_in_festbreitenschrift(anwendung) -> None:
    from voxwerk.ui.qt.stil import festbreite

    feld = qt.QPlainTextEdit()
    festbreite(feld)
    assert feld.font().fixedPitch()
    assert feld.font().families()[0] == "Consolas"


class TestZeiger:
    """Punkt 10: Beim Markieren und Messen ein Fadenkreuz über der Ansicht."""

    def test_markieren_und_messen_zeigen_ein_fadenkreuz(self, anwendung) -> None:
        pytest.importorskip("pyvistaqt")
        from voxwerk.ui.qt.fenster import Hauptfenster

        f = Hauptfenster()
        try:
            f._setze_markierung("lager")
            assert f.ansicht.cursor().shape() == QtCore.Qt.CursorShape.CrossCursor
            f._setze_markierung("lager")
            assert f.ansicht.cursor().shape() == QtCore.Qt.CursorShape.ArrowCursor
            f._messmodus_umschalten()
            assert f.ansicht.cursor().shape() == QtCore.Qt.CursorShape.CrossCursor
            f._messmodus_umschalten()
            assert f.ansicht.cursor().shape() == QtCore.Qt.CursorShape.ArrowCursor
        finally:
            f.close()


def test_die_befehlsleiste_folgt_ihrem_inhalt(anwendung) -> None:
    """Punkt 5: statt fester 94 px die Höhe des Inhalts, ohne die versteckte Reiterzeile."""
    pytest.importorskip("pyvistaqt")
    from voxwerk.ui.qt.fenster import Hauptfenster
    from voxwerk.ui.qt.varianten import LEISTENHOEHE_MIN

    f = Hauptfenster()
    try:
        a = f._arbeitsoberflaeche
        inhalt = f._leiste.sizeHint().height() + a.befehle.horizontalScrollBar().sizeHint().height()
        assert a.befehle.height() == max(LEISTENHOEHE_MIN, inhalt)
        assert inhalt < LEISTENHOEHE_MIN + 30  # die Reiterzeile (36 px) zählt nicht mit
    finally:
        f.close()


def test_der_rollbalken_richtet_sich_nach_dem_offenen_reiter(anwendung) -> None:
    """Rechnen hat zwei Knöpfe und rollte trotzdem, weil Vorbereiten nicht passte (29.12.2026)."""
    pytest.importorskip("pyvistaqt")
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    try:
        a = f._arbeitsoberflaeche
        a.flaeche.setCurrentWidget(a.teilung)
        f.show()

        def oeffne(nummer: int) -> QtCore.QSize:
            a.phasen.setCurrentIndex(nummer)
            for _ in range(5):
                anwendung.processEvents()
            return f._leiste.minimumSizeHint()

        bedarf = [oeffne(nummer) for nummer in range(3)]
        hoehe = {b.height() for b in bedarf}
        assert max(bedarf[1].width(), bedarf[2].width()) < bedarf[0].width()
        # So breit, dass Rechnen gerade passt und Vorbereiten nicht.
        a.befehle.setFixedWidth(max(bedarf[1].width(), bedarf[2].width()))
        rollt = []
        for nummer in range(3):
            oeffne(nummer)
            rollt.append(a.befehle.horizontalScrollBar().maximum() > 0)
        assert rollt == [True, False, False]
        assert len(hoehe) == 1  # sonst springt der Arbeitsplatz beim Wechsel
    finally:
        f.close()
