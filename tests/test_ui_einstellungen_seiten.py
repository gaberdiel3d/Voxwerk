# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Scrollbare Einstellungen, Vorschau und bestätigte Werte bleiben konsistent."""

import pytest

qt = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")


@pytest.fixture
def app():
    return qt.QApplication.instance() or qt.QApplication([])


def test_seiten_sind_scrollbar_und_fenster_passt_auf_kleinere_bildschirme(app):
    from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

    d = EinstellungenDialog()
    assert d.seiten.count() == 3
    assert all(isinstance(d.seiten.widget(i), qt.QScrollArea) for i in range(3))
    assert d.minimumSizeHint().height() < 700
    d.close()


def test_zahlenbeispiel_aendert_keine_globalen_einstellungen(app):
    from voxwerk.ui import zahlen
    from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

    vorher = zahlen.einstellung()
    d = EinstellungenDialog()
    d._trenner.setCurrentIndex(d._trenner.findData(zahlen.KOMMA))
    assert "1.234,56" in d._zahlenbeispiel.text()
    d._trenner.setCurrentIndex(d._trenner.findData(zahlen.PUNKT))
    assert "1,234.56" in d._zahlenbeispiel.text()
    assert zahlen.einstellung() == vorher
    d.close()


def test_programmkuerzel_sperrt_ok_und_uebernehmen(app):
    from PySide6.QtGui import QKeySequence

    from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

    d = EinstellungenDialog(reservierte_kuerzel={"Ctrl+S": "Speichern"})
    d._kuerzelfelder["kraft"].setKeySequence(QKeySequence("Ctrl+S"))
    buttons = d.findChild(qt.QDialogButtonBox)
    assert not buttons.button(qt.QDialogButtonBox.StandardButton.Ok).isEnabled()
    assert not buttons.button(qt.QDialogButtonBox.StandardButton.Apply).isEnabled()
    d.close()


@pytest.mark.parametrize("uebernehmen", [False, True])
def test_vorschau_bei_abbruch_stellt_letzten_bestaetigten_stand_her(app, monkeypatch, uebernehmen):
    from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    vorher = f._darstellung
    vorher_gespeichert = f._einstellungen.value("darstellung/deckkraft")

    def ausfuehren(d):
        d._transparenz.setValue(10)
        assert f._darstellung.deckkraft == 0.9
        assert f._einstellungen.value("darstellung/deckkraft") == vorher_gespeichert
        if uebernehmen:
            d._uebernehmen()
            assert float(f._einstellungen.value("darstellung/deckkraft")) == 0.9
        d._transparenz.setValue(40)
        assert f._darstellung.deckkraft == 0.6
        return qt.QDialog.DialogCode.Rejected

    monkeypatch.setattr(EinstellungenDialog, "exec", ausfuehren)
    f._einstellungen_aendern()
    assert f._darstellung.deckkraft == (0.9 if uebernehmen else vorher.deckkraft)
    if not uebernehmen:
        assert f._einstellungen.value("darstellung/deckkraft") == vorher_gespeichert
    f.close()


def test_alte_layoutpraeferenz_wird_ignoriert(app):
    from voxwerk.ui.qt.ablage import oeffne_ablage
    from voxwerk.ui.qt.fenster import Hauptfenster

    oeffne_ablage().setValue("oberflaeche", "klassisch")
    f = Hauptfenster()
    assert f.centralWidget() is f._arbeitsoberflaeche.modern
    assert all(a.text() != "Oberfläche" for a in f.menuBar().actions())
    f.close()


def test_sprachwechsel_uebernehmen_beschriftet_offenen_dialog_neu(app):
    from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog
    from voxwerk.ui.sprache import setze_sprache, sprache, uebersetze

    vorher = sprache()
    try:
        setze_sprache("de")
        d = EinstellungenDialog(bei_uebernehmen=lambda: setze_sprache("en"))
        d._uebernehmen()
        assert d.navigation.item(0).text() == uebersetze("Allgemein")
        d._bei_uebernehmen = lambda: setze_sprache("de")
        d._uebernehmen()
        assert d.navigation.item(0).text() == "Allgemein"
        d.close()
    finally:
        setze_sprache(vorher)


def test_uebernehmen_laesst_beispiel_und_prozentanzeigen_stehen(app):
    """Audit B8 (04.12.2026): Der Übersetzer setzte sie auf die Startwerte zurück."""
    from voxwerk.ui import zahlen
    from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

    d = EinstellungenDialog()
    d._trenner.setCurrentIndex(d._trenner.findData(zahlen.PUNKT))
    d._transparenz.setValue(37)
    d._kanten_intensitaet.setValue(42)
    beispiel = d._zahlenbeispiel.text()
    d._uebernehmen()
    assert d._zahlenbeispiel.text() == beispiel
    assert d._transparenz_anzeige.text() == "37 %"
    assert d._intensitaet_anzeige.text() == "42 %"
    d.close()
