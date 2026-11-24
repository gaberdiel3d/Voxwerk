"""Transparenz und verdeckte Kanten im Einstellungsfenster (Nutzer, 24.11.2026)."""

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

from voxwerk.ui import darstellung as da  # noqa: E402
from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog  # noqa: E402

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster(BEISPIEL)
    yield f
    f.close()


class TestDialog:
    def test_die_vorgabe_steht_als_transparenz_im_dialog(self, anwendung):
        dialog = EinstellungenDialog()
        try:
            assert dialog._transparenz.value() == 45  # Deckkraft 0,55
            assert dialog.gewaehlte_darstellung() == da.Darstellung()
        finally:
            dialog.close()

    def test_gesetzte_werte_kommen_zurueck(self, anwendung):
        dialog = EinstellungenDialog(darstellung=da.Darstellung(0.8, da.AUS))
        try:
            assert dialog._transparenz.value() == 20
            assert dialog._verdeckte.currentData() == da.AUS
            dialog._transparenz.setValue(60)
            dialog._verdeckte.setCurrentIndex(dialog._verdeckte.findData(da.WIE_SICHTBAR))
            assert dialog.gewaehlte_darstellung() == da.Darstellung(0.4, da.WIE_SICHTBAR)
        finally:
            dialog.close()

    def test_die_transparenz_ist_ein_slider_von_0_bis_100_prozent(self, anwendung):
        dialog = EinstellungenDialog()
        try:
            regler = dialog._transparenz
            assert isinstance(regler, qt.QSlider)
            assert (regler.minimum(), regler.maximum()) == (0, 100)
            regler.setValue(100)
            assert dialog.gewaehlte_darstellung().deckkraft == 0.0
            regler.setValue(0)
            assert dialog.gewaehlte_darstellung().deckkraft == 1.0
            regler.setValue(10_000)  # wird auf das Maximum begrenzt
            assert regler.value() == 100
        finally:
            dialog.close()

    def test_der_wert_steht_neben_dem_slider(self, anwendung):
        dialog = EinstellungenDialog()
        try:
            dialog._transparenz.setValue(37)
            assert "37" in dialog._transparenz_anzeige.text()
            assert "%" in dialog._transparenz_anzeige.text()
        finally:
            dialog.close()

    def test_alle_drei_arten_stehen_zur_wahl(self, anwendung):
        dialog = EinstellungenDialog()
        try:
            arten = {dialog._verdeckte.itemData(i) for i in range(dialog._verdeckte.count())}
            assert arten == set(da.KANTENARTEN)
        finally:
            dialog.close()


class TestImFenster:
    def test_die_vorgabe_gilt_ohne_eintrag(self, fenster):
        assert fenster._darstellung == da.Darstellung()

    def test_eine_aenderung_wird_gemerkt_und_beim_naechsten_start_gelesen(self, fenster):
        neu = da.Darstellung(0.7, da.AUS)
        fenster._darstellung_setzen(neu)
        assert fenster._darstellung == neu
        gelesen = da.aus_ablage(
            {k: fenster._einstellungen.value(f"darstellung/{k}") for k in da.zu_ablage(neu)}
        )
        assert gelesen == neu

    def test_dieselbe_darstellung_aendert_nichts(self, fenster, monkeypatch):
        aufrufe = []
        monkeypatch.setattr(
            "voxwerk.ui.qt.szene.setze_darstellung", lambda *a, **k: aufrufe.append(a)
        )
        fenster._darstellung_setzen(da.Darstellung())
        assert aufrufe == []
