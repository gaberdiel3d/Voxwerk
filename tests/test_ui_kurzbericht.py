# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Berichtsfenster zeigt zuerst die Kurzfassung (Nutzer, 02.12.2026)."""

from __future__ import annotations

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    for seite in list(f._seiten):
        seite.close()
    f.close()


def _browser_und_knopf(fenster):
    (dialog,) = list(fenster._seiten)
    browser = dialog.findChild(qt.QTextBrowser)
    knoepfe = dialog.findChildren(qt.QPushButton)
    return browser, knoepfe


def test_mit_kurzfassung_zuerst_die_kurzfassung(fenster, tmp_path):
    (tmp_path / "bericht.html").write_text("<p>VOLLER BERICHT</p>", encoding="utf-8")
    (tmp_path / "kurzbericht.html").write_text(
        '<p>KURZFASSUNG</p><a href="bericht.html">x</a>', encoding="utf-8"
    )
    fenster._zeige_bericht(tmp_path / "bericht.html")
    browser, knoepfe = _browser_und_knopf(fenster)
    assert "KURZFASSUNG" in browser.toPlainText()
    (knopf,) = knoepfe
    knopf.click()
    assert "VOLLER BERICHT" in browser.toPlainText()
    knopf.click()
    assert "KURZFASSUNG" in browser.toPlainText()


def test_ohne_kurzfassung_wie_bisher(fenster, tmp_path):
    (tmp_path / "bericht.html").write_text("<p>VOLLER BERICHT</p>", encoding="utf-8")
    fenster._zeige_bericht(tmp_path / "bericht.html")
    browser, knoepfe = _browser_und_knopf(fenster)
    assert "VOLLER BERICHT" in browser.toPlainText()
    assert not knoepfe
