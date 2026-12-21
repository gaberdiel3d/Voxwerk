# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Einheiten-Einstellung in Fenster und Dialogen.

Geprüft wird, was an der Grenze zum Nutzer passieren muss: Die Einstellung
liegt in der Qt-Ablage (global), die Felder zeigen in der gewählten Einheit,
und der **interne** Wert (mm, N, MPa, t) ändert sich weder beim Umschalten
noch beim Hin- und Herschalten. Kein Klicken, kein pytest-qt, im Muster von
`test_ui_fenster.py`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from hilfen_ui import ZOLL

from voxwerk.ui import einheiten as eh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

WURZEL = Path(__file__).resolve().parents[1]
BEISPIEL = WURZEL / "examples" / "test1_kragarm.yaml"


@pytest.fixture(autouse=True)
def ablage_bleibt_wie_sie_war():
    """Die Ablage von Qt gehört dem Nutzer, nicht den Tests (wie in test_sprache).

    Vorher gemerkte Einheiten werden gesichert, für den Test gelöscht (dann
    gilt metrisch) und danach zurückgeschrieben oder wieder entfernt.
    """
    from voxwerk.ui.qt.ablage import oeffne_ablage

    ablage = oeffne_ablage()
    schluessel = [f"einheit_{g}" for g in eh.GROESSEN]
    vorher = {k: ablage.value(k) if ablage.contains(k) else None for k in schluessel}
    for k in schluessel:
        ablage.remove(k)
    yield ablage
    for k, v in vorher.items():
        if v is None:
            ablage.remove(k)
        else:
            ablage.setValue(k, v)


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


@pytest.fixture
def geladen(fenster):
    from voxwerk.config.lesen import lies_konfiguration

    fenster.pfad = BEISPIEL
    fenster.konfiguration = lies_konfiguration(BEISPIEL)
    fenster._fuelle_felder()
    return fenster


class TestDerDialog:
    def test_zeigt_die_uebergebene_wahl(self, anwendung):
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        dialog = EinstellungenDialog(None, ZOLL)
        assert dialog.gewaehlte_einheiten() == ZOLL

    def test_gibt_die_geaenderte_auswahl_nur_zurueck(self, anwendung):
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        dialog = EinstellungenDialog(None, eh.METRISCH)
        dialog._einheiten["laenge"].setCurrentIndex(dialog._einheiten["laenge"].findData("in"))
        dialog._einheiten["masse"].setCurrentIndex(dialog._einheiten["masse"].findData("lb"))
        assert dialog.gewaehlte_einheiten() == eh.Einheitenwahl(laenge="in", masse="lb")

    def test_bietet_je_groesse_genau_die_genannten_einheiten(self, anwendung):
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        dialog = EinstellungenDialog(None, eh.METRISCH)
        for groesse, kasten in dialog._einheiten.items():
            gezeigt = tuple(kasten.itemText(i) for i in range(kasten.count()))
            assert gezeigt == eh.namen(groesse)

    def test_ohne_angabe_ist_es_metrisch(self, anwendung):
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        assert EinstellungenDialog().gewaehlte_einheiten() == eh.METRISCH


class TestDieAblage:
    def test_ohne_gemerkten_wert_gilt_metrisch(self, fenster):
        assert fenster._einheiten == eh.METRISCH

    def test_umstellen_schreibt_in_die_ablage_und_ein_neues_fenster_liest_sie(
        self, fenster, ablage_bleibt_wie_sie_war
    ):
        from voxwerk.ui.qt.fenster import Hauptfenster

        fenster._einheiten_umstellen(ZOLL)
        assert str(ablage_bleibt_wie_sie_war.value("einheit_laenge")) == "in"
        neu = Hauptfenster()
        try:
            assert neu._einheiten == ZOLL
            assert neu._schichthoehe.einheit.name == "in"
        finally:
            neu.close()

    def test_ein_ungueltiger_gemerkter_wert_wird_nicht_uebernommen(
        self, anwendung, ablage_bleibt_wie_sie_war
    ):
        from voxwerk.ui.qt.fenster import Hauptfenster

        ablage_bleibt_wie_sie_war.setValue("einheit_laenge", "furlong")
        ablage_bleibt_wie_sie_war.setValue("einheit_kraft", "lbf")
        f = Hauptfenster()
        try:
            assert f._einheiten == eh.Einheitenwahl(laenge="mm", kraft="lbf")
        finally:
            f.close()

    def test_die_einstellung_steht_nicht_in_der_konfiguration(self, geladen):
        """YAML bleibt in mm: Die Konfiguration aus dem Fenster ist dieselbe."""
        vorher = geladen.aktuelle_konfiguration().drucker
        geladen._einheiten_umstellen(ZOLL)
        nachher = geladen.aktuelle_konfiguration().drucker
        assert nachher == vorher


class TestDasUmschalten:
    def test_suffix_und_wert_wechseln_der_interne_wert_nicht(self, geladen):
        feld = geladen._schichthoehe
        mm = feld.intern()
        assert feld.suffix() == " mm"

        geladen._einheiten_umstellen(eh.Einheitenwahl(laenge="in"))
        assert feld.suffix() == " in"
        assert feld.value() == pytest.approx(mm / 25.4, abs=1e-4)
        assert feld.intern() == mm

    def test_hin_und_her_driftet_nicht(self, geladen):
        """Die Anzeige in Zoll ist gerundet; der Wert dahinter darf es nicht werden."""
        feld = geladen._schichthoehe
        feld.setze_intern(0.2137)
        vor = (feld.intern(), geladen._bruecke.intern(), geladen._durchmesser.intern())

        for _ in range(50):
            geladen._einheiten_umstellen(eh.Einheitenwahl(laenge="in"))
            geladen._einheiten_umstellen(eh.METRISCH)

        assert (feld.intern(), geladen._bruecke.intern(), geladen._durchmesser.intern()) == vor
        assert feld.suffix() == " mm"

    def test_die_voxelzeile_zeigt_zoll(self, geladen):
        geladen._einheiten_umstellen(eh.Einheitenwahl(laenge="in"))
        assert " in" in geladen._voxeltext.text()
        assert " mm" not in geladen._voxeltext.text()

    def test_getippt_wird_in_der_angezeigten_einheit(self, geladen):
        geladen._einheiten_umstellen(eh.Einheitenwahl(laenge="in"))
        geladen._schichthoehe.setValue(0.01)  # wie getippt: 0,01 in
        assert geladen._schichthoehe.intern() == pytest.approx(0.254)

    def test_die_zielmasse_folgt_der_massenwahl(self, geladen):
        geladen._einheiten_umstellen(eh.Einheitenwahl(masse="lb"))
        assert geladen._masseneinheit.currentText() == "lb"
        assert geladen._zielmasse.suffix() == " lb"

    def test_die_zielmasse_behaelt_ihren_wert_beim_wechsel_der_masseneinheit(self, geladen):
        geladen._zielmasse.setze_intern(125.66 * eh.GRAMM_IN_T)
        for name in ("kg", "lb", "g"):
            geladen._masseneinheit.setCurrentText(name)
        assert geladen._zielmasse.intern() == 125.66 * eh.GRAMM_IN_T

    def test_ein_wert_ausserhalb_des_bereichs_wird_nicht_zurechtgeschnitten(self, geladen):
        """Der alte Fehler des Voxelschiebers, hier fuer ein Feld mit Einheit."""
        geladen._schichthoehe.setze_intern(50.0)  # Bereich geht bis 5 mm
        geladen._einheiten_umstellen(eh.Einheitenwahl(laenge="in"))
        geladen._einheiten_umstellen(eh.METRISCH)
        assert geladen._schichthoehe.intern() == 50.0


class TestDieDialoge:
    def test_markierdialog_kraft_in_lbf_behaelt_den_vorschlag_in_n(self, anwendung):
        from voxwerk.ui.qt.markierdialog import BETRAG_VORSCHLAG_N, MarkierDialog

        dialog = MarkierDialog("kraft", "k1", None, None, eh.Einheitenwahl(kraft="lbf"))
        assert dialog._betrag.suffix() == " lbf"
        assert dialog.betrag_N() == BETRAG_VORSCHLAG_N

    def test_markierdialog_kraft_in_komponenten(self, anwendung):
        """Wunsch des Nutzers (21.12.2026): Fx, Fy, Fz eingeben wie in anderen Programmen."""
        import numpy as np

        from voxwerk.ui.qt.markierdialog import MarkierDialog

        dialog = MarkierDialog("kraft", "k1", None, None, eh.METRISCH)
        for feld, wert in zip(dialog._komponenten, (0.0, -62.9, -158.1), strict=True):
            feld.setValue(wert)
        kraft = dialog.betrag_N() * dialog.richtung()
        np.testing.assert_allclose(kraft, [0.0, -62.9, -158.1], atol=1e-12)
        assert dialog._betrag.value() == pytest.approx(170.15, abs=0.0051)

    def test_markierdialog_der_betrag_skaliert_die_komponenten(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        dialog = MarkierDialog("kraft", "k1", None, None, eh.METRISCH)
        for feld, wert in zip(dialog._komponenten, (30.0, 0.0, -40.0), strict=True):
            feld.setValue(wert)
        dialog._betrag.setValue(100.0)
        assert [f.value() for f in dialog._komponenten] == pytest.approx([60.0, 0.0, -80.0])
        dialog._betrag.setValue(-100.0)  # negativ zeigt in die Gegenrichtung
        assert [f.value() for f in dialog._komponenten] == pytest.approx([-60.0, 0.0, 80.0])

    def test_markierdialog_komponenten_in_lbf(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        dialog = MarkierDialog("kraft", "k1", None, None, eh.Einheitenwahl(kraft="lbf"))
        assert {f.suffix() for f in dialog._komponenten} == {" lbf"}
        dialog._komponenten[2].setValue(-10.0)
        assert dialog.betrag_N() == pytest.approx(44.482216152605)

    def test_markierdialog_nullkraft_bleibt_offen(self, anwendung, monkeypatch):
        """Audit B22 (04.12.2026): Der Dialog schloss, und erst das Fenster scheiterte daran."""
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.markierdialog import MarkierDialog

        gemeldet = []
        monkeypatch.setattr(
            QtWidgets.QMessageBox, "warning", lambda *a, **k: gemeldet.append(a[2]) or None
        )
        dialog = MarkierDialog("kraft", "k1", None, None, eh.METRISCH)
        for feld in dialog._komponenten:
            feld.setValue(0.0)
        dialog._annehmen()
        assert dialog.result() != QtWidgets.QDialog.DialogCode.Accepted
        assert gemeldet and "von null verschieden" in gemeldet[0]

    def test_markierdialog_getippte_lbf_werden_zu_n(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        dialog = MarkierDialog("kraft", "k1", None, None, eh.Einheitenwahl(kraft="lbf"))
        dialog._betrag.setValue(10.0)
        assert dialog.betrag_N() == pytest.approx(44.482216152605)

    def test_markierdialog_offset_in_zoll(self, anwendung):
        from voxwerk.ui.qt.markierdialog import (
            WANDSTAERKE_VORSCHLAG_MM,
            MarkierDialog,
        )

        dialog = MarkierDialog("geschuetzt", "g1", None, None, eh.Einheitenwahl(laenge="in"))
        assert dialog._offset.suffix() == " in"
        assert dialog.offset_mm() == WANDSTAERKE_VORSCHLAG_MM
        dialog._offset.setValue(0.1)
        assert dialog.offset_mm() == pytest.approx(2.54)

    def test_markierdialog_ohne_einheiten_ist_metrisch(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        dialog = MarkierDialog("kraft", "k1", None, None)
        assert dialog._betrag.suffix() == " N"
        assert dialog._offset.suffix() == " mm"

    def test_beschreibung_zeigt_zoll(self):
        import numpy as np

        from voxwerk.ui.flaechen import Zylinderfund
        from voxwerk.ui.qt.markierdialog import beschreibe

        fund = Zylinderfund(
            mittelpunkt_mm=np.zeros(3),
            achse=np.array([0.0, 0.0, 1.0]),
            radius_mm=12.7,
            laenge_mm=25.4,
            loch=True,
            abweichung_mm=0.0,
            dreiecke=10,
        )
        text = beschreibe(fund, eh.Einheitenwahl(laenge="in"))
        assert " in" in text
        assert "mm" not in text

    def test_materialdialog_in_psi_laesst_die_werte_bitgenau(self, anwendung):
        from voxwerk.config.lesen import mitgelieferte_profile
        from voxwerk.config.material import lies_profil
        from voxwerk.ui.materialwerte import werte_aus_profil
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        profil = lies_profil(mitgelieferte_profile() / "pla_basic.yaml")
        dialog = MaterialDialog(profil, None, eh.Einheitenwahl(spannung="psi"))
        assert dialog._felder["E1_MPa"].suffix() == " psi"
        # Unveränderte Felder geben den Wert aus der Datei unverändert zurück.
        assert dialog.werte() == werte_aus_profil(profil)

    def test_materialdialog_dichte_und_prozent_bleiben(self, anwendung):
        from voxwerk.config.lesen import mitgelieferte_profile
        from voxwerk.config.material import lies_profil
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        profil = lies_profil(mitgelieferte_profile() / "pla_basic.yaml")
        dialog = MaterialDialog(profil, None, ZOLL)
        assert dialog._felder["dichte_g_cm3"].suffix() == " g/cm^3"
        assert dialog._felder["streuung_Zt"].suffix() == " %"

    def test_materialdialog_getippte_psi_werden_zu_mpa(self, anwendung):
        from voxwerk.config.lesen import mitgelieferte_profile
        from voxwerk.config.material import lies_profil
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        profil = lies_profil(mitgelieferte_profile() / "pla_basic.yaml")
        dialog = MaterialDialog(profil, None, eh.Einheitenwahl(spannung="psi"))
        dialog._felder["E1_MPa"].setValue(500000.0)
        assert dialog.werte()["E1_MPa"] == pytest.approx(500000.0 * 0.006894757293168)

    def test_lastendialog_kopfzeile_nennt_die_gewaehlte_krafteinheit(self, geladen):
        from voxwerk.ui.qt.lastendialog import LastenDialog

        dialog = LastenDialog(geladen.konfiguration, None, eh.Einheitenwahl(kraft="lbf"))
        texte = [t.text() for t in dialog.findChildren(qt.QLabel)]
        assert any("Beträge in lbf," in t for t in texte)
        assert not any("Beträge in N," in t for t in texte)

    def test_lastendialog_behaelt_n_und_mm_unberuehrt(self, geladen):
        """Ohne Änderung im Dialog kommen dieselben Beträge heraus -- auch in Zoll-Einheiten."""
        from voxwerk.ui.qt.lastendialog import LastenDialog

        k = geladen.konfiguration
        metrisch = LastenDialog(k, None, eh.METRISCH)
        zoll = LastenDialog(k, None, ZOLL)
        a = [(z.name, z.kraft_N, z.offset_mm) for z in metrisch.gelesene_zeilen()]
        b = [(z.name, z.kraft_N, z.offset_mm) for z in zoll.gelesene_zeilen()]
        assert str(a) == str(b)


class TestPfeilschritt:
    @pytest.mark.parametrize(
        "groesse, name, schritt",
        [("laenge", "mm", 1.0), ("laenge", "in", 0.1), ("kraft", "N", 1.0), ("masse", "kg", 0.001)],
    )
    def test_ein_pfeilklick_ist_ein_runder_kleiner_schritt(self, anwendung, groesse, name, schritt):
        """Audit B32 (04.12.2026): In Zoll sprang ein Pfeilklick um 1 in = 25,4 mm."""
        from voxwerk.ui.qt.einheitenfeld import EinheitenFeld

        feld = EinheitenFeld(groesse, eh.einheit(groesse, name), 1e-6, 0.0, 1e6)
        assert feld.singleStep() == pytest.approx(schritt)
