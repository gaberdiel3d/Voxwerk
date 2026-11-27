# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das englische Fenster ist ganz englisch: Tooltips, Reiter, Dialoge, Start (27.11.2026).

Gemessen vorher (Hauptfenster, auf Englisch umgeschaltet): 33 von 111 sichtbaren Texten deutsch.
Ursachen außer fehlenden Katalogeinträgen: Der Übersetzer kannte keine Tooltips, keine Reiter und
keine Platzhalter; Dialoge entstehen nach dem Umschalten und wurden nur übersetzt, wo der Code es
ausdrücklich tat; und wer auf Englisch startete, bekam englische „Urtexte“, sodass das
Zurückschalten auf Deutsch an diesen Stellen nichts fand.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

from voxwerk.ui.sprache import KATALOG, setze_sprache  # noqa: E402

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster(BEISPIEL)
    yield f
    setze_sprache("de")
    f._geaendert = False
    f.close()


def _knopf(fenster, kennung: str):
    from voxwerk.ui.qt import leiste

    for k in fenster.findChildren(qt.QToolButton):
        if k.objectName() == kennung or k.property("befehl") == kennung:
            return k
    raise AssertionError(f"kein Knopf {kennung} ({leiste.__name__})")


def _reiter(fenster) -> list[str]:
    texte = []
    for leiste in fenster.findChildren(qt.QTabBar):
        texte += [leiste.tabText(i) for i in range(leiste.count())]
    return texte


class TestTooltipsUndReiter:
    def test_der_tooltip_eines_knopfs_wird_englisch(self, fenster) -> None:
        fenster._sprache_umstellen("en")
        knopf = _knopf(fenster, "datei.neu")
        assert knopf.text() == "New"
        assert knopf.toolTip().startswith("Creates a new task from a STEP or STL")

    def test_die_reiter_werden_englisch(self, fenster) -> None:
        fenster._sprache_umstellen("en")
        assert {"PREPARE", "CALCULATE", "RESULT"} <= set(_reiter(fenster))

    def test_zurueck_auf_deutsch(self, fenster) -> None:
        fenster._sprache_umstellen("en")
        fenster._sprache_umstellen("de")
        knopf = _knopf(fenster, "datei.neu")
        assert knopf.text() == "Neu" and knopf.toolTip().startswith("Legt aus einem STEP")
        assert "VORBEREITEN" in _reiter(fenster)


class TestStartAufEnglisch:
    def test_wer_englisch_startet_kann_zurueck_auf_deutsch(self, anwendung) -> None:
        from voxwerk.ui.qt.ablage import oeffne_ablage
        from voxwerk.ui.qt.fenster import Hauptfenster

        oeffne_ablage().setValue("sprache", "en")
        f = Hauptfenster(BEISPIEL)
        try:
            assert _knopf(f, "datei.neu").text() == "New"
            f._sprache_umstellen("de")
            assert _knopf(f, "datei.neu").text() == "Neu"
            assert "VORBEREITEN" in _reiter(f)
        finally:
            setze_sprache("de")
            f._geaendert = False
            f.close()


class TestDialoge:
    def test_ein_dialog_wird_beim_oeffnen_uebersetzt(self, fenster) -> None:
        fenster._sprache_umstellen("en")
        dialog = qt.QDialog(fenster)
        schild = qt.QLabel("Keine Änderung", dialog)
        knopf = qt.QPushButton("Diese Lage übernehmen", dialog)
        knopf.setToolTip(
            "Größe der Fläche, auf der das Teil steht; je größer, desto sicherer steht es."
        )
        dialog.show()
        anwendung = qt.QApplication.instance()
        anwendung.processEvents()
        try:
            assert schild.text() == "No change"
            assert knopf.text() == "Use this orientation"
            assert knopf.toolTip().startswith("Size of the face")
        finally:
            dialog.close()

    def test_auf_deutsch_bleibt_ein_dialog_deutsch(self, fenster) -> None:
        dialog = qt.QDialog(fenster)
        schild = qt.QLabel("Keine Änderung", dialog)
        dialog.show()
        qt.QApplication.instance().processEvents()
        try:
            assert schild.text() == "Keine Änderung"
        finally:
            dialog.close()


UMLAUT = re.compile(r"[äöüÄÖÜß]")


def test_im_englischen_hauptfenster_steht_kein_bekannter_deutscher_text(fenster) -> None:
    """Jeder sichtbare Text, Tooltip und Reiter, der im Katalog steht, erscheint übersetzt.

    Ausgenommen sind Warnfeld und Protokoll: Dort stehen Meldungen der Rechnung, die nach dem
    Konzept deutsch bleiben (der Umschalter sagt das).
    """
    fenster._sprache_umstellen("en")
    ausgenommen = {id(fenster._warnfeld), id(fenster._protokoll)}
    reste = []
    for w in fenster.findChildren(qt.QWidget):
        if id(w) in ausgenommen or not w.isVisibleTo(fenster):
            continue
        texte = [w.toolTip()]
        if isinstance(w, qt.QAbstractButton | qt.QLabel):
            texte.append(w.text())
        for t in texte:
            if t and t in KATALOG and KATALOG[t] != t:
                reste.append(t)
    reste += [t for t in _reiter(fenster) if t in KATALOG and KATALOG[t] != t]
    assert not reste, reste[:10]
