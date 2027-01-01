# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Laufende Rechnungen und das Fenster (Audit B2, 04.12.2026).

Schließen während eines Laufs zerstörte den Rechenthread („QThread: Destroyed while thread is still
running“), und ein Projektwechsel mitten im Lauf schrieb dessen Ergebnis ins neue Projekt.
"""

from __future__ import annotations

import pytest

qt = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")
from PySide6 import QtGui  # noqa: E402


class _Laeuft:
    def isRunning(self) -> bool:  # noqa: N802 -- wie QThread
        return True


@pytest.fixture(autouse=True)
def keine_dialoge(monkeypatch):
    """Kein Dialog darf auf eine Eingabe warten (der Test hinge sonst)."""
    for art in ("information", "warning", "critical"):
        monkeypatch.setattr(qt.QMessageBox, art, lambda *a, **k: qt.QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(
        qt.QMessageBox, "question", lambda *a, **k: qt.QMessageBox.StandardButton.No
    )


@pytest.fixture
def fenster():
    from voxwerk.ui.qt.fenster import Hauptfenster

    app = qt.QApplication.instance() or qt.QApplication([])
    f = Hauptfenster()
    yield f
    f._laufwerk = None
    f._geaendert = False
    f.close()
    app.processEvents()


def test_schliessen_waehrend_lauf_fragt_und_wartet(fenster, monkeypatch):
    fenster._laufwerk = _Laeuft()
    monkeypatch.setattr(fenster, "_frage_laufender_vorgang", lambda: False)
    ereignis = QtGui.QCloseEvent()
    fenster.closeEvent(ereignis)
    assert not ereignis.isAccepted()


def test_schliessen_waehrend_lauf_sofort_beenden(fenster, monkeypatch):
    fenster._laufwerk = _Laeuft()
    beendet = []
    monkeypatch.setattr(fenster, "_frage_laufender_vorgang", lambda: True)
    monkeypatch.setattr(fenster, "_sofort_beenden", lambda: beendet.append(True))
    fenster.closeEvent(QtGui.QCloseEvent())
    assert beendet == [True]


def test_ohne_lauf_keine_frage(fenster, monkeypatch):
    monkeypatch.setattr(
        fenster, "_frage_laufender_vorgang", lambda: pytest.fail("ohne Lauf keine Frage")
    )
    ereignis = QtGui.QCloseEvent()
    fenster.closeEvent(ereignis)
    assert ereignis.isAccepted()


def test_waehrend_lauf_sind_neu_oeffnen_vorschau_und_uebernehmen_gesperrt(fenster):
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))  # ein Lauf hat ein Projekt
    fenster._setze_bedienbar(False)
    for kennung in ("datei.neu", "datei.oeffnen", "rechnen.vorschau"):
        assert not fenster._knoepfe[kennung].isEnabled(), kennung
    assert not fenster._arbeitsoberflaeche.anwenden.isEnabled()
    fenster._setze_bedienbar(True)
    for kennung in ("datei.neu", "datei.oeffnen", "rechnen.vorschau"):
        assert fenster._knoepfe[kennung].isEnabled(), kennung


def test_oeffnen_waehrend_lauf_wird_abgelehnt(fenster, monkeypatch, tmp_path):
    fenster._laufwerk = _Laeuft()
    hinweise = []
    monkeypatch.setattr(qt.QMessageBox, "information", lambda *a, **k: hinweise.append(a[2]))
    fenster.oeffne(tmp_path / "gibt_es_nicht.sopt")
    assert hinweise and fenster.konfiguration is None


def test_markierungen_im_system_des_aufbaus(fenster, monkeypatch):
    """Audit B5: Eine alte Vorschau stach den neuen Aufbau aus (Markierungen im alten System)."""
    from types import SimpleNamespace

    from voxwerk.ui.qt import szene

    benutzt = []
    monkeypatch.setattr(
        szene, "zeichne_markierungen", lambda ansicht, system, *a, **k: benutzt.append(system) or {}
    )
    monkeypatch.setattr(fenster, "_gedrehtes_netz", lambda: ((), ()))
    monkeypatch.setattr(fenster, "_flaechenwissen", lambda *a: None)
    monkeypatch.setattr(fenster, "aktuelle_konfiguration", lambda: object())
    fenster.konfiguration = object()
    fenster.vorschau = SimpleNamespace(system="alt")
    fenster.aufbau = SimpleNamespace(system="neu")
    fenster._zeige_markierungen()
    assert benutzt == ["neu"]


def test_vorschau_vergisst_das_alte_ergebnis(fenster, monkeypatch):
    """Audit B7: Nach dem Wechsel zur Vorschau blieben Ergebnis, Export und Farbskala stehen."""
    from types import SimpleNamespace

    from voxwerk.geometry_in import aufbau as aufbau_modul
    from voxwerk.ui.qt import fenster as fenster_modul

    monkeypatch.setattr(aufbau_modul, "lade_vorschau", lambda *a, **k: SimpleNamespace(system=None))
    monkeypatch.setattr(fenster_modul, "zeichne_vorschau", lambda *a, **k: {})
    monkeypatch.setattr(fenster, "_zeige_markierungen", lambda: None)
    monkeypatch.setattr(fenster, "aktuelle_konfiguration", lambda: None)
    monkeypatch.setattr(fenster, "_gewaehlte_lage", lambda: None)
    monkeypatch.setattr(fenster, "_zeige_was_fehlt", lambda: None)
    fenster._ergebnisnetz = object()
    fenster._farbskala.show()
    fenster._zeige_vorschau()
    assert fenster._ergebnisnetz is None
    assert not fenster._farbskala.isVisible()
    assert not fenster._exportieren.isEnabled()


def _kragarm_mit_ziel(fenster, ziel):
    from dataclasses import replace
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    datei = Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml"
    k = replace(lies_konfiguration(datei), ziel=ziel)
    fenster.konfiguration = k
    fenster.pfad = datei
    fenster._fuelle_felder()
    return k


def test_masseziel_bleibt_ohne_aufbau_erhalten(fenster):
    """Audit B6: Ein Masseziel wurde beim Laden still durch den alten Schieberwert ersetzt."""
    from voxwerk.config.lesen import ZielAngabe

    ziel = ZielAngabe(einheit="gramm", wert=3.0)
    _kragarm_mit_ziel(fenster, ziel)
    assert fenster.aktuelle_konfiguration().ziel == ziel


def test_masseziel_wird_nach_dem_aufbau_umgerechnet(fenster):
    """Audit B6: Nach dem Aufbau steht das Masseziel (zu entfernen) als Prozent im Schieber."""
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    fenster._uebernehmen()
    ausgang_g = fenster.aufbau.aufgabe.entwurfsraum_masse_t() * 1e6
    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="gramm", wert=0.3 * ausgang_g))
    assert fenster._reduktion.feld.text() == f"{fenster._reduktion.value()} %"  # Audit B13
    fenster._uebernehmen()
    assert fenster._reduktion.value() == 30
    assert fenster._reduktion.feld.text() == "30 %"
    assert fenster.aktuelle_konfiguration().ziel == ZielAngabe(einheit="prozent", wert=30.0)


def test_materialprofil_signal_nur_einmal_verbunden(fenster):
    """Audit B10: Jedes Öffnen verband das Signal neu; der Handler lief dann mehrfach."""
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    signal = "2currentTextChanged(QString)"
    einmal = fenster._materialprofil.receivers(signal)
    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    assert fenster._materialprofil.receivers(signal) == einmal


def test_trennzeichen_wie_die_sprache_folgt_dem_sprachwechsel(fenster, monkeypatch):
    """Audit B11: „wie die Sprache“ wurde vor dem Sprachwechsel angewandt (altes Zeichen)."""
    from voxwerk.ui import zahlen
    from voxwerk.ui.qt import fenster as fenster_modul
    from voxwerk.ui.sprache import setze_sprache, sprache

    vorher_sprache, vorher_trenner = sprache(), zahlen.einstellung()

    class Attrappe:
        def __init__(self, *a, bei_uebernehmen=None, **k):
            self.gewaehlte_kuerzel = fenster._kuerzel_aus_einstellungen
            self.gewaehlte_maus = lambda: fenster._kamerastil.belegung
            self.gewaehltes_trennzeichen = lambda: zahlen.WIE_SPRACHE
            self.gewaehlte_einheiten = lambda: fenster._einheiten
            self.gewaehlte_sprache = lambda: "en"
            self.gewaehlte_darstellung = lambda: fenster._darstellung

        def exec(self):
            return qt.QDialog.DialogCode.Accepted

    monkeypatch.setattr(fenster_modul, "EinstellungenDialog", Attrappe)
    try:
        setze_sprache("de")
        fenster._einstellungen_aendern()
        assert fenster._sicherheit.locale().decimalPoint() == "."
    finally:
        setze_sprache(vorher_sprache)
        zahlen.setze_einstellung(vorher_trenner)


def test_uebernehmen_ohne_neue_markierungen_frischt_die_konfiguration_auf(fenster):
    """Audit B12: Ohne neue Markierungen blieb `konfiguration` beim alten Stand der Felder."""
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    vorher = fenster.konfiguration.voxelgroesse_mm
    schieber = fenster._voxel
    schieber.setValue(schieber.value() - 1 if schieber.value() > schieber.minimum() else 1)
    assert fenster.aktuelle_konfiguration().voxelgroesse_mm != vorher
    fenster._uebernehmen()
    assert fenster.konfiguration.voxelgroesse_mm != vorher
    assert fenster.konfiguration.voxelgroesse_mm == fenster.aktuelle_konfiguration().voxelgroesse_mm


def test_laden_setzt_die_freigaben_der_druckerfelder(fenster):
    """Audit B13: Nach dem Laden standen Unterfelder im Aktiv-Zustand des vorigen Projekts."""
    from dataclasses import replace

    from voxwerk.config.lesen import ZielAngabe

    k = _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    assert fenster._winkel.isEnabled() and fenster._durchmesser.isEnabled()
    aus = replace(k.drucker, mindestdicke_aktiv=False, bruecke_aktiv=False)
    fenster.konfiguration = replace(k, drucker=aus)
    fenster._fuelle_felder()
    assert not fenster._durchmesser.isEnabled()
    assert not fenster._bruecke.isEnabled()


def test_vorgeschlagene_namen_sind_frei(fenster):
    """Audit B19: `lager1` wurde vorgeschlagen, obwohl es schon in der Konfiguration stand."""
    from dataclasses import replace

    from voxwerk.config.lesen import ZielAngabe

    k = _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    erstes = replace(k.lager[0], name="lager1")
    fenster.konfiguration = replace(k, lager=(erstes, *k.lager[1:]))
    vorschlag = fenster._freier_name("lager")
    vorhanden = {e.name for e in fenster.aktuelle_konfiguration().lager}
    assert vorschlag.startswith("Lager ") and vorschlag not in vorhanden
    assert fenster._freier_name("symmetrie") == "Symmetrie 1"


def test_profil_speichern_prueft_den_namen(fenster, monkeypatch):
    """Audit B25: Ein Name mit Pfadzeichen ging ungeprüft an die Datei."""
    from voxwerk.config.lesen import ZielAngabe
    from voxwerk.ui.qt import fenster as fenster_modul

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    gemeldet = []
    monkeypatch.setattr(qt.QMessageBox, "critical", lambda *a, **k: gemeldet.append(a[2]))
    monkeypatch.setattr(qt.QInputDialog, "getText", lambda *a, **k: ("../weg", True))
    fenster._profil_speichern()
    assert gemeldet
    assert not (fenster_modul.eigene_profile().parent / "weg.yaml").exists()


def test_profil_speichern_zeigt_das_neue_profil(fenster, monkeypatch):
    """Audit B25: Die sichtbare Materialauswahl blieb beim alten Namen."""
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    monkeypatch.setattr(qt.QInputDialog, "getText", lambda *a, **k: ("Mein PLA", True))
    fenster._profil_speichern()
    assert "Mein PLA" in fenster._materialauswahl.text()


def test_das_materialmenue_haeuft_keine_untermenues_an(fenster):
    """Audit B25: Jedes Öffnen des Menüs legte alle Untermenüs neu an, ohne die alten zu löschen."""
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    fenster._materialmenue_fuellen()
    qt.QApplication.processEvents()
    einmal = len(fenster._materialmenue.findChildren(qt.QMenu))
    for _ in range(3):
        fenster._materialmenue_fuellen()
    qt.QApplication.sendPostedEvents(None, 0)  # deleteLater ausführen
    qt.QApplication.processEvents()
    assert len(fenster._materialmenue.findChildren(qt.QMenu)) == einmal


def _ersetzen_vorbereiten(fenster, monkeypatch, tmp_path):
    from voxwerk.config.lesen import ZielAngabe

    k = _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    fenster.pfad = tmp_path / "projekt.yaml"
    fenster._projektdatei = tmp_path / "projekt.sopt"
    (tmp_path / "bauteil").mkdir()
    alt = tmp_path / "bauteil" / "teil.step"
    alt.write_bytes(b"alter Inhalt")
    (tmp_path / "neu").mkdir()
    neu = tmp_path / "neu" / "teil.step"
    neu.write_bytes(b"neuer Inhalt")
    monkeypatch.setattr(qt.QFileDialog, "getOpenFileName", lambda *a, **k: (str(neu), ""))
    return k, alt


def test_bauteil_ersetzen_gleicher_name_bleibt_bei_fehler(fenster, monkeypatch, tmp_path):
    """Audit B25: Die eingebettete Datei war schon überschrieben, wenn der Aufbau scheiterte."""
    from voxwerk.geometry_in import aufbau as aufbau_modul

    k, alt = _ersetzen_vorbereiten(fenster, monkeypatch, tmp_path)
    fenster.aufbau = object()

    def scheitert(*a, **kw):
        raise ValueError("passt nicht")

    monkeypatch.setattr(aufbau_modul, "baue_aufgabe", scheitert)
    fenster._bauteil_ersetzen()
    assert alt.read_bytes() == b"alter Inhalt"
    assert fenster.konfiguration.bauraum_datei == k.bauraum_datei


def test_bauteil_ersetzen_in_der_vorschau_rollt_zurueck(fenster, monkeypatch, tmp_path):
    """Audit B25: Ohne Aufbau (Vorschau) blieb bei einem Fehler die neue Datei eingetragen."""
    from voxwerk.geometry_in import aufbau as aufbau_modul

    k, alt = _ersetzen_vorbereiten(fenster, monkeypatch, tmp_path)
    fenster.aufbau = None

    def scheitert(*a, **kw):
        raise ValueError("passt nicht")

    monkeypatch.setattr(aufbau_modul, "baue_aufgabe", scheitert)
    monkeypatch.setattr(aufbau_modul, "lade_vorschau", scheitert)
    fenster._bauteil_ersetzen()
    assert alt.read_bytes() == b"alter Inhalt"
    assert fenster.konfiguration.bauraum_datei == k.bauraum_datei


def test_speichern_unter_yaml_meldet_schreibfehler(fenster, monkeypatch, tmp_path):
    """Audit B25: Ein Schreibfehler beim YAML-Speichern lief ungefangen durch."""
    from voxwerk.config.lesen import ZielAngabe
    from voxwerk.ui.qt import fenster as fenster_modul

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    ziel = tmp_path / "kopie.yaml"
    monkeypatch.setattr(qt.QFileDialog, "getSaveFileName", lambda *a, **k: (str(ziel), ""))
    monkeypatch.setattr(
        qt.QMessageBox, "question", lambda *a, **k: qt.QMessageBox.StandardButton.Yes
    )
    gemeldet = []
    monkeypatch.setattr(qt.QMessageBox, "critical", lambda *a, **k: gemeldet.append(a[2]))

    def scheitert(*a, **k):
        raise OSError("Platte voll")

    monkeypatch.setattr(fenster_modul, "schreibe_konfiguration", scheitert)
    assert fenster._speichern_unter() is False
    assert gemeldet and "Platte voll" in gemeldet[0]


def test_speichern_unter_dieselbe_yaml_ist_gespeichert(fenster, monkeypatch, tmp_path):
    """Audit B25: Ohne Projekt ist die YAML die Fensterdatei; dann gilt sie als gespeichert."""
    from voxwerk.config.lesen import ZielAngabe

    _kragarm_mit_ziel(fenster, ZielAngabe(einheit="prozent", wert=50.0))
    fenster._projektdatei = None
    fenster.pfad = tmp_path / "eigen.yaml"
    fenster._geaendert = True
    monkeypatch.setattr(qt.QFileDialog, "getSaveFileName", lambda *a, **k: (str(fenster.pfad), ""))
    monkeypatch.setattr(
        qt.QMessageBox, "question", lambda *a, **k: qt.QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(fenster, "_aufgabe_vollstaendig", lambda: True)
    assert fenster._speichern_unter() is True
    assert not fenster._geaendert


def test_beim_start_gehen_neu_und_oeffnen(fenster):
    """Nachtrag zu B2: Die Sperre während eines Laufs sperrte sie auch beim Start ohne Projekt."""
    assert fenster._knoepfe["datei.neu"].isEnabled()
    assert fenster._knoepfe["datei.oeffnen"].isEnabled()
    assert not fenster._arbeitsoberflaeche.anwenden.isEnabled()  # Audit B25: ohne Projekt nicht


def test_projektwechsel_vergisst_die_kalibrierung(fenster):
    """Audit B25: Die Messpunkte des vorigen Bauteils schätzten die Rechenzeit des neuen."""
    fenster._messpunkte = [object()]
    fenster._vergiss_vorgemerktes()
    assert fenster._messpunkte == []


def test_ein_ergebnis_wird_einmal_gezeichnet(fenster, monkeypatch, tmp_path):
    """Audit B25: `setCurrentIndex` zeichnete schon, dann noch einmal von Hand."""
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as fenster_modul

    (tmp_path / "ergebnis.stl").write_text("solid x\nendsolid x\n")
    gezeichnet = []
    monkeypatch.setattr(
        fenster_modul, "zeichne_ergebnis", lambda *a, **k: gezeichnet.append(1) or {}
    )
    monkeypatch.setattr(fenster, "_umrisse", lambda: {})
    fenster.aufbau = SimpleNamespace()
    fenster._zeige_ergebnis(tmp_path)
    assert len(gezeichnet) == 1


def test_ergebnis_vergessen_zeichnet_nicht_selbst(fenster, monkeypatch):
    """Audit B25: Das Entfernen der gezeigten Ansicht zeichnete, und der Aufrufer noch einmal."""
    from voxwerk.ui.qt.bausteine import uebersetzter_eintrag

    uebersetzter_eintrag(fenster._ansichtswahl, "Ergebnis", "Ergebnis")
    fenster._ansichtswahl.setCurrentIndex(fenster._ansichtswahl.findData("Ergebnis"))
    gezeichnet = []
    monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: gezeichnet.append(name))
    fenster._ergebnis_vergessen()
    assert gezeichnet == []
