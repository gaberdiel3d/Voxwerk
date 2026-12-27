# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Arbeitsoberfläche erhält Eingaben und den geöffneten Arbeitsstand."""

import pytest

qt = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")


@pytest.fixture
def fenster():
    from voxwerk.ui.qt.fenster import Hauptfenster

    app = qt.QApplication.instance() or qt.QApplication([])
    f = Hauptfenster()
    yield f
    f._geaendert = False
    f.close()
    app.processEvents()


def test_arbeitsbereichswechsel_erhaelt_eingaben_und_ansicht(fenster):
    f = fenster
    v = f._arbeitsoberflaeche
    ansicht = f.ansicht
    f._reduktion.setValue(47)
    f._glaettung.setValue(13)
    f.show()
    v.zeige_start(False)  # wie nach dem Öffnen eines Bauteils
    for phase in (1, 2, 0):
        v.phasen.setCurrentIndex(phase)
        assert f.centralWidget() is v.modern
        assert v.ansicht.isVisible()
        assert f._reduktion.value() == 47
        assert f._glaettung.value() == 13
        assert f.ansicht is ansicht


def test_arbeitsbereiche_zeigen_passende_einstellungen(fenster):
    v = fenster._arbeitsoberflaeche
    v.phasen.setCurrentIndex(2)
    assert fenster._glaettung.isVisibleTo(v.seiten.widget(2))
    v.phasen.setCurrentIndex(1)
    assert fenster._reduktion.isVisibleTo(v.seiten.widget(1))
    assert not fenster._glaettung.isVisibleTo(v.seiten.widget(1))


def test_laeufe_und_export_stehen_nur_im_ergebnisbereich(fenster):
    f = fenster
    v = f._arbeitsoberflaeche
    datei = f.menuBar().actions()[0].menu()
    for aktion in (f._laeufe_aktion, f._exportieren, f._step_exportieren):
        assert aktion not in datei.actions()
    seite = v.seiten.widget(2)
    beschriftungen = {b.text() for b in seite.findChildren(qt.QPushButton)}
    assert {
        "Läufe ...",
        "Ergebnis als STL exportieren ...",
        "Ergebnis als STEP exportieren ...",
    } <= beschriftungen


def test_projektbaum_zeigt_aktuelle_definitionen(fenster):
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    v = fenster._arbeitsoberflaeche
    v.aktualisiere()
    assert v.baum.topLevelItem(0).childCount() == len(k.lager)
    assert v.baum.topLevelItem(1).childCount() == len(k.kraefte)
    v.baum.setCurrentItem(v.baum.topLevelItem(0).child(0))
    assert k.lager[0].name in v.details.text()


def test_eigenschaften_aendern_kraft_ueber_bestehende_validierung(fenster):
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(1).child(0))
    v.komponenten[0].setze_intern(12.0)
    v._eigenschaften_uebernehmen()
    assert fenster.konfiguration.kraefte[0].kraft_N[0] == 12.0
    assert repr(fenster.konfiguration.kraefte[0].auswahl) == repr(k.kraefte[0].auswahl)
    assert fenster._veraltet
    assert fenster.aktuelle_konfiguration().kraefte[0].kraft_N[0] == 12.0


def test_sprachwechsel_der_arbeitsoberflaeche(fenster):
    v = fenster._arbeitsoberflaeche
    fenster._sprache_umstellen("en")
    assert v.phasen.tabText(0) == "Prepare"
    assert v.baum.headerItem().text(0) == "Project overview"
    fenster._sprache_umstellen("de")
    assert v.phasen.tabText(0) == "Vorbereiten"


def test_aktualisieren_springt_beim_editieren_nicht_zum_vorbereiten(fenster):
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(1).child(0))
    v.phasen.setCurrentIndex(1)
    fenster._reduktion.setValue(42)
    v.aktualisiere()
    assert v.phasen.currentIndex() == 1


def test_druckerbereich_bleibt_beim_reiterwechsel_verborgen(fenster):
    v = fenster._arbeitsoberflaeche
    fenster._drucker.hide()
    v.phasen.setCurrentIndex(1)
    v.phasen.setCurrentIndex(0)
    assert fenster._drucker.isHidden()


def test_entf_loescht_lager_mit_seinen_zugeordneten_zonen(fenster):
    from pathlib import Path

    from PySide6 import QtCore, QtTest

    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.ui.bearbeiten import zonen_zu

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    v = fenster._arbeitsoberflaeche
    v.zeige_start(False)
    fenster.show()
    item = v.baum.topLevelItem(0).child(0)
    name = item.text(0)
    zugeordnet = zonen_zu(name, (g.name for g in k.geschuetzt))
    v.baum.setCurrentItem(item)
    v.baum.setFocus()
    qt.QApplication.processEvents()
    QtTest.QTest.keyClick(v.baum, QtCore.Qt.Key.Key_Delete)
    assert name not in {lager.name for lager in fenster.konfiguration.lager}
    assert not set(zugeordnet) & {g.name for g in fenster.konfiguration.geschuetzt}
    assert len(fenster.konfiguration.lager) == len(k.lager) - 1
    assert fenster._veraltet
    assert name not in {lager.name for lager in fenster.aktuelle_konfiguration().lager}


def test_materialbereich_hat_eine_sichtbare_profilauswahl(fenster):
    for feld in (fenster._hersteller, fenster._materialklasse, fenster._materialprofil):
        assert feld.isHidden()
    assert fenster._materialauswahl.menu() is fenster._materialmenue
    assert fenster._materialauswahl.minimumHeight() >= 34
    form = fenster._material.innen
    labels = [
        item.widget().text()
        for i in range(form.rowCount())
        if (item := form.itemAt(i, qt.QFormLayout.ItemRole.LabelRole)) is not None
    ]
    assert "Aktives Profil" in labels
    assert "Hersteller" not in labels
    assert "Material" not in labels
    assert "Profil" not in labels


def test_material_hinzufuegen_speichert_und_waehlt_neues_profil(fenster, monkeypatch):
    from dataclasses import replace
    from pathlib import Path

    from voxwerk.config.lesen import eigene_profile, lies_konfiguration
    from voxwerk.config.material import finde_profil
    from voxwerk.ui.qt import fenster as modul

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    monkeypatch.setattr(qt.QInputDialog, "getText", lambda *a, **kw: ("Mein Material", True))

    class Dialog:
        def __init__(self, profil, *args):
            self.profil = replace(profil, hersteller="Eigene Materialien")

        def exec(self):
            return qt.QDialog.DialogCode.Accepted

    monkeypatch.setattr(modul, "MaterialDialog", Dialog)
    fenster._aktion_material_hinzufuegen.trigger()
    assert fenster.konfiguration.material_name == "Mein Material"
    assert fenster._materialauswahl.text().strip() == "Mein Material"
    assert "Mein Material" in fenster._profile
    assert finde_profil("Mein Material", eigene_profile()).hersteller == "Eigene Materialien"
    assert fenster._veraltet


def test_materialprofil_im_menue_exportieren_und_importieren(fenster, monkeypatch, tmp_path):
    from dataclasses import replace
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.config.material import lies_profil
    from voxwerk.ui.sprache import uebersetze

    bibliothek = tmp_path / "profile"
    monkeypatch.setenv("VOXWERK_PROFILE", str(bibliothek))
    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    entwurf = replace(k.material, sicherheitsfaktor=3.0)
    fenster._setze_material_entwurf(entwurf)
    datei = tmp_path / "geteilt.yaml"
    monkeypatch.setattr(qt.QFileDialog, "exec", lambda self: qt.QDialog.DialogCode.Accepted)
    monkeypatch.setattr(qt.QFileDialog, "selectedFiles", lambda self: [str(datei)])
    monkeypatch.setattr(qt.QFileDialog, "getOpenFileName", lambda *args: (str(datei), ""))
    monkeypatch.setattr(qt.QInputDialog, "getText", lambda *a, **kw: ("Geteiltes Profil", True))
    fenster._materialmenue_fuellen()

    def menueaktion(titel):
        return next(a for a in fenster._materialmenue.actions() if a.text() == uebersetze(titel))

    menueaktion("Aktives Profil exportieren ...").trigger()
    assert lies_profil(datei) == entwurf
    menueaktion("Materialprofil importieren ...").trigger()
    assert lies_profil(bibliothek / "Geteiltes Profil.yaml") == replace(
        entwurf, name="Geteiltes Profil"
    )
    assert "Geteiltes Profil" in fenster._profile
    assert fenster.konfiguration.material == k.material
    assert fenster._material_stand() == entwurf


def test_material_hinzufuegen_abbrechen_erhaelt_aufgabe(fenster, monkeypatch):
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    monkeypatch.setattr(qt.QInputDialog, "getText", lambda *a, **kw: ("", False))
    fenster._material_hinzufuegen()
    assert fenster.konfiguration is k


def test_projektuebersicht_steht_rechts(fenster):
    v = fenster._arbeitsoberflaeche
    assert v.teilung.widget(0) is v.inspektor
    assert v.teilung.widget(1) is v.ansicht
    assert v.teilung.widget(2) is v.definitionen
    assert v.definitionen.isAncestorOf(fenster._knopf_lasten)


def test_lager_direkt_bearbeiten_oeffnet_keine_liste(fenster, monkeypatch):
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    fenster.konfiguration = k
    fenster._fuelle_felder()
    v = fenster._arbeitsoberflaeche

    def keine_liste():
        pytest.fail("Direktbearbeitung darf den Listendialog nicht öffnen.")

    monkeypatch.setattr(fenster, "_lasten_bearbeiten", keine_liste)
    item = v.baum.topLevelItem(0).child(0)
    v.baum.setCurrentItem(item)
    v._eintrag_oeffnen(item, 0)
    assert v.definitionen.isAncestorOf(v.eigenschaften)
    assert not v.inspektor.isAncestorOf(v.eigenschaften)
    v.lagerwahl.kaesten["z"].setChecked(False)
    v._eigenschaften_uebernehmen()
    assert fenster.konfiguration.lager[0].richtungen == ("x", "y")


def test_direktbearbeitung_erhaelt_momente_und_erlaubt_mehrfaches_uebernehmen(fenster):
    from dataclasses import replace
    from pathlib import Path

    import numpy as np

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    kraft = replace(k.kraefte[0], moment_Nmm=np.array([1.0, 2.0, 3.0]))
    fenster.konfiguration = replace(k, kraefte=(kraft,))
    fenster._fuelle_felder()
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(1).child(0))
    v.komponenten[0].setze_intern(12)
    v._eigenschaften_uebernehmen()
    np.testing.assert_array_equal(fenster.konfiguration.kraefte[0].moment_Nmm, [1, 2, 3])
    v.komponenten[0].setze_intern(24)
    v.momente[1].setValue(5)
    v._eigenschaften_uebernehmen()
    assert fenster.konfiguration.kraefte[0].kraft_N[0] == 24
    np.testing.assert_array_equal(fenster.konfiguration.kraefte[0].moment_Nmm, [1, 5, 3])


def _kragarm(fenster, zone_fuer: str | None = None):
    from dataclasses import replace
    from pathlib import Path

    from voxwerk.config.lesen import lies_konfiguration

    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    if zone_fuer is not None:
        erste = replace(k.geschuetzt[0], name=f"{zone_fuer}_zone")
        k = replace(k, geschuetzt=(erste, *k.geschuetzt[1:]))
    fenster.konfiguration = k
    fenster._fuelle_felder()
    fenster._geaendert = False
    return k


def test_eigenschaften_uebernehmen_merkt_die_aenderung(fenster):
    """Audit B1 (04.12.2026): sonst kein Stern im Titel und keine Rückfrage beim Schließen."""
    _kragarm(fenster)
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(1).child(0))
    v.komponenten[0].setze_intern(12.0)
    v._eigenschaften_uebernehmen()
    assert fenster._geaendert


def test_auswahl_loeschen_merkt_die_aenderung(fenster):
    """Audit B1: Löschen in der Projektübersicht ging beim Schließen still verloren."""
    _kragarm(fenster)
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(0).child(0))
    v._auswahl_loeschen()
    assert fenster._geaendert


def test_umbenennen_nimmt_die_zugeordneten_zonen_mit(fenster):
    """Audit B18: Wie beim Bearbeiten im Fenster wandern `<Name>_zone*` mit dem Namen."""
    k = _kragarm(fenster, zone_fuer="schraubenloch_unten")
    v = fenster._arbeitsoberflaeche
    lager = v.baum.topLevelItem(0)
    eintrag = next(
        lager.child(i)
        for i in range(lager.childCount())
        if lager.child(i).text(0) == "schraubenloch_unten"
    )
    v.baum.setCurrentItem(eintrag)
    v.name.setText("lager_unten")
    v._eigenschaften_uebernehmen()
    namen = {g.name for g in fenster.konfiguration.geschuetzt}
    assert "lager_unten_zone" in namen
    assert "schraubenloch_unten_zone" not in namen
    assert len(namen) == len(k.geschuetzt)


def test_mausrad_verstellt_keine_eigenschaft(fenster):
    """Audit B24 (04.12.2026): Scrollen über dem Eigenschaftenfeld verstellte die Zahlen."""
    from test_ui_radschutz import _rad

    _kragarm(fenster)
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(1).child(0))
    feld = v.lastfall
    vorher = feld.value()
    _rad(feld, 120)
    assert feld.value() == vorher


def test_eine_aenderung_anderswo_verwirft_die_eingabe_nicht(fenster, monkeypatch):
    """Audit B24: Jede Änderung links (etwa die Voxelkante) machte die Eingabe rechts ungültig."""
    from PySide6 import QtWidgets

    gemeldet = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *a, **k: gemeldet.append(a[2]))
    _kragarm(fenster)
    v = fenster._arbeitsoberflaeche
    v.baum.setCurrentItem(v.baum.topLevelItem(1).child(0))
    schieber = fenster._voxel
    schieber.setValue(schieber.value() - 1 if schieber.value() > schieber.minimum() else 1)
    v.komponenten[0].setze_intern(12.0)
    v._eigenschaften_uebernehmen()
    assert not gemeldet
    assert fenster.konfiguration.kraefte[0].kraft_N[0] == 12.0
