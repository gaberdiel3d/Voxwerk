# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Umbau der Oberfläche nach der Durchsicht vom 27.12.2026: klare Fehler, Reiter Ergebnis,
Läufe in der Projektübersicht, Warnungen als eine Zeile."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.report.kennzahlen import Kennzahlen, schreibe_kennzahlen  # noqa: E402
from voxwerk.ui.sprache import setze_sprache  # noqa: E402
from voxwerk.ui.zahlen import mit_trennzeichen  # noqa: E402

WERTE = Kennzahlen(350.0, 70.0, 0.34, True, 0.262, 2)


@pytest.fixture
def fenster(monkeypatch, tmp_path: Path):
    from voxwerk.ui.qt.fenster import Hauptfenster

    monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))
    app = qt.QApplication.instance() or qt.QApplication([])
    setze_sprache("de")
    f = Hauptfenster()
    f._sprache_umstellen("de")
    yield f
    f._geaendert = False
    f._sprache_umstellen("de")
    f.close()
    app.processEvents()


def _lauf(projekt: Path, nummer: int, urteil: str = "bestanden", ergebnis: bool = True) -> Path:
    ordner = pd.ergebnisordner(projekt) / f"lauf_{nummer:03d}"
    ordner.mkdir(parents=True)
    (ordner / "status.json").write_text(
        f'{{"urteil": "{urteil}", "schritte": {{"mindestdicke": '
        f'{{"zustand": "{urteil}", "grund": "zu dünn", "pflicht": true}}}}}}',
        encoding="utf-8",
    )
    if ergebnis:
        (ordner / "ergebnis.stl").write_bytes(b"solid x\nendsolid x\n")
        schreibe_kennzahlen(ordner, WERTE)
    return ordner


def _ergebnisgruppe(baum):
    for i in range(baum.topLevelItemCount()):
        if baum.topLevelItem(i).text(0) == "Ergebnis":
            return baum.topLevelItem(i)
    return None


# --- Klare Fehler ------------------------------------------------------------------------------


def test_auswahlfelder_haben_einen_pfeil(tmp_path: Path) -> None:
    from voxwerk.ui.qt.stil import pfeil_bild, stylesheet

    qt.QApplication.instance() or qt.QApplication([])
    pfad = pfeil_bild(tmp_path)
    assert Path(pfad).is_file()
    text = stylesheet(pfeil=pfad)
    assert "QComboBox::down-arrow" in text and pfad in text


def test_neben_den_reitern_steht_kein_strich(fenster) -> None:
    assert not fenster._arbeitsoberflaeche.phasen.drawBase()


def test_gezaehlt_werden_lastfaelle_nicht_pfeile() -> None:
    from voxwerk.ui.qt.szene import anzahl_lastfaelle

    aufgabe = SimpleNamespace(
        lastfaelle=(
            SimpleNamespace(nummer=1, gegen_zu=None, stellung_zu=None),
            SimpleNamespace(nummer=2, gegen_zu=1, stellung_zu=None),
            SimpleNamespace(nummer=3, gegen_zu=None, stellung_zu=None),
            SimpleNamespace(nummer=4, gegen_zu=None, stellung_zu=3),
        )
    )
    assert anzahl_lastfaelle(aufgabe) == 2


def test_trennzeichen_in_fertigen_saetzen() -> None:
    setze_sprache("de")
    assert mit_trennzeichen("verlangt 1.8 mm, löst 1.95 mm auf.") == (
        "verlangt 1,8 mm, löst 1,95 mm auf."
    )
    # Datum, Versionsnummer und Namen in Anführungszeichen bleiben.
    assert mit_trennzeichen("vom 28.11.2026, 'Teil 1.5'") == "vom 28.11.2026, 'Teil 1.5'"
    setze_sprache("en")
    assert mit_trennzeichen("1.8 mm") == "1.8 mm"
    setze_sprache("de")


def test_die_art_heisst_in_der_tabelle_wie_im_fenster() -> None:
    from voxwerk.ui.lasten import ART_NAMEN

    assert ART_NAMEN == {
        "lager": "Lager",
        "feder": "Federlager",
        "kraft": "Kraft",
        "geschuetzt": "Geschützt",
        "symmetrie": "Symmetrie",
    }


def test_der_knopf_heisst_auf_deutsch_ok() -> None:
    from voxwerk.ui.sprache import urtext_von

    assert urtext_von("OK") == "OK"


# --- Ergebnis und Läufe ------------------------------------------------------------------------


def test_die_uebersicht_zeigt_alle_laeufe_neueste_oben(fenster, tmp_path: Path) -> None:
    projekt = tmp_path / "Teil.sopt"
    _lauf(projekt, 1)
    _lauf(projekt, 2, ergebnis=False)
    ordner = _lauf(projekt, 3)
    fenster._projektdatei = projekt
    v = fenster._arbeitsoberflaeche
    v.aktualisiere()
    gruppe = _ergebnisgruppe(v.baum)
    assert gruppe.childCount() == 3
    assert "70 g · 80 % leichter" in gruppe.child(0).text(0)
    assert gruppe.child(1).isDisabled()

    gezeigt: list[Path] = []
    fenster._zeige_ergebnis = gezeigt.append
    fenster._laeufe_aktion.setEnabled(True)
    v.baum.itemClicked.emit(gruppe.child(0), 0)
    qt.QApplication.processEvents()
    assert gezeigt == [ordner]
    assert v.phasen.currentIndex() == 2


def test_ein_klick_auf_den_gezeigten_lauf_laedt_nicht_neu(fenster, tmp_path: Path) -> None:
    projekt = tmp_path / "Teil.sopt"
    ordner = _lauf(projekt, 1)
    fenster._projektdatei = projekt
    fenster._ergebnisnetz = ordner / "ergebnis.stl"
    v = fenster._arbeitsoberflaeche
    v.aktualisiere()
    eintrag = _ergebnisgruppe(v.baum).child(0)
    assert eintrag.font(0).bold()
    ansichten: list[str] = []
    fenster._ansicht_gewaehlt = ansichten.append
    fenster._ansichtswahl.addItem("Ergebnis", "Ergebnis")
    gezeigt: list[Path] = []
    fenster._zeige_ergebnis = gezeigt.append
    fenster._laeufe_aktion.setEnabled(True)
    v.baum.itemClicked.emit(eintrag, 0)
    qt.QApplication.processEvents()
    assert gezeigt == [] and ansichten == ["Ergebnis"]


def test_waehrend_einer_rechnung_oeffnet_ein_klick_keinen_lauf(fenster, tmp_path: Path) -> None:
    projekt = tmp_path / "Teil.sopt"
    _lauf(projekt, 1)
    fenster._projektdatei = projekt
    v = fenster._arbeitsoberflaeche
    v.aktualisiere()
    gezeigt: list[Path] = []
    fenster._zeige_ergebnis = gezeigt.append
    fenster._laeufe_aktion.setEnabled(False)
    v.baum.itemClicked.emit(_ergebnisgruppe(v.baum).child(0), 0)
    qt.QApplication.processEvents()
    assert gezeigt == []


def test_die_karte_zeigt_urteil_grund_und_werte(tmp_path: Path) -> None:
    from voxwerk.ui.qt.ergebniskarte import Ergebniskarte

    qt.QApplication.instance() or qt.QApplication([])
    setze_sprache("de")
    projekt = tmp_path / "Teil.sopt"
    ordner = _lauf(projekt, 1, "beanstandet")
    karte = Ergebniskarte()
    karte.zeige(ordner)
    assert karte.urteil.text() == "Beanstandet"
    assert "Mindestdicke: zu dünn" in karte.gruende.text()
    werte = {name: feld.text() for name, feld in karte.werte.items()}
    assert werte["Masse"] == "70,0 g (80 % leichter)"
    assert werte["Auslastung"] == "0,34"
    assert werte["Verformung"] == "0,262 mm"
    assert werte["Startinseln"] == "2, im Slicer stützen"
    karte.zeige(None)
    assert "Noch kein Ergebnis" in karte.urteil.text()
    assert not karte.werte["Masse"].isVisibleTo(karte)


def test_die_liste_vergleicht_die_laeufe_und_benennt_um(tmp_path: Path, monkeypatch) -> None:
    from voxwerk.ui.qt.laufdialog import LaufDialog

    qt.QApplication.instance() or qt.QApplication([])
    setze_sprache("de")
    projekt = tmp_path / "Teil.sopt"
    _lauf(projekt, 1)
    dialog = LaufDialog(pd.lies_laeufe(projekt))
    zeile = [dialog.tabelle.item(0, s).text() for s in range(dialog.tabelle.columnCount())]
    assert zeile[3:] == ["70,0 g", "80 %", "0,34", "0,262 mm"]
    monkeypatch.setattr(
        qt.QInputDialog, "getText", staticmethod(lambda *a, **k: ("Mit Rippe", True))
    )
    dialog.knopf_umbenennen.click()
    assert dialog.umbenannt
    assert pd.lies_laeufe(projekt)[0].name == "Mit Rippe"
    assert dialog.tabelle.item(0, 0).text() == "Mit Rippe (lauf_001)"


def test_name_eines_laufs(tmp_path: Path) -> None:
    projekt = tmp_path / "Teil.sopt"
    ordner = _lauf(projekt, 1)
    vorher = pd.lies_laeufe(projekt)[0].angelegt
    pd.benenne_lauf(ordner, "  Mit\nRippe ")
    assert pd.lies_laeufe(projekt)[0].name == "Mit Rippe"
    pd.benenne_lauf(ordner, "")
    lauf = pd.lies_laeufe(projekt)[0]
    assert lauf.name == "" and lauf.angelegt == vorher
    assert isinstance(lauf.angelegt, datetime)
    with pytest.raises(ValueError, match="gibt es nicht"):
        pd.benenne_lauf(tmp_path / "fehlt", "x")


def test_gruende_alter_laeufe_sind_uebersetzt() -> None:
    from voxwerk.ui.sprache import uebersetze

    setze_sprache("en")
    text = uebersetze("0.17% der geschnittenen Fläche ist zu dünn (244 Stellen)")
    setze_sprache("de")
    assert text == "0.17% of the cut area is too thin (244 places)"


# --- Warnungen ---------------------------------------------------------------------------------


def test_warnungen_sind_eine_zeile_zum_aufklappen(fenster) -> None:
    v = fenster._arbeitsoberflaeche
    fenster._setze_warnungen(["Erste 1.8 mm.", "Zweite."])
    v.aktualisiere()
    assert v.warnknopf.text() == "2 Warnungen"
    assert v.warnknopf.isVisibleTo(v.inspektor)
    assert not v.warnungen.isVisibleTo(v.inspektor)
    v.warnknopf.click()
    assert v.warnungen.isVisibleTo(v.inspektor)
    assert "1,8 mm" in v.warnungen.text()
    v.phasen.setCurrentIndex(2)
    assert not v.warnknopf.isVisibleTo(v.inspektor)
    assert not v.warnungen.isVisibleTo(v.inspektor)
    v.phasen.setCurrentIndex(0)
    fenster._setze_warnungen(["Erste."])
    v.aktualisiere()
    assert v.warnknopf.text() == "1 Warnung"
    fenster._setze_warnungen([])
    v.aktualisiere()
    assert not v.warnknopf.isVisibleTo(v.inspektor)


def test_die_warnung_folgt_sprache_und_trennzeichen(fenster) -> None:
    fenster._setze_warnungen(["Die Druckbarkeit verlangt 1.8 mm."])
    fenster._sprache_umstellen("en")
    assert "1.8 mm" in fenster._warnfeld.text()
    fenster._sprache_umstellen("de")
    assert fenster._warnfeld.text() == "Die Druckbarkeit verlangt 1,8 mm."


def test_ein_eingabefehler_steht_offen_da(fenster) -> None:
    v = fenster._arbeitsoberflaeche
    fenster._setze_warnungen(["Die Schichthöhe fehlt."], fehler=True)
    v.aktualisiere()
    assert v.warnungen.isVisibleTo(v.inspektor)
    assert not v.warnknopf.isVisibleTo(v.inspektor)


def test_die_bettflaeche_ist_ein_grauer_hinweis(fenster) -> None:
    v = fenster._arbeitsoberflaeche
    fenster._setze_warnungen([], ["Es ist nur eine Bettfläche angegeben ('a')."])
    v.aktualisiere()
    assert not v.warnknopf.isVisibleTo(v.inspektor)
    assert v.hinweise.isVisibleTo(v.inspektor)
    assert v.hinweise.property("rolle") == "hinweis"
