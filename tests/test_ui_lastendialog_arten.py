# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Lastendialog kennt Druck, Torsion, Fernkraft, Moment und Schwerkraft.

Offscreen-Qt wie `test_ui_fenster.py`. Die Entscheidungen stehen qt-frei in `ui/lasten.py`
(geprüft in `test_ui_lasten_arten.py`); hier wird nachgesehen, dass die Tabelle sie zeigt und
zurückgibt.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_ui_lasten import konfiguration
from test_ui_lasten_arten import ebene, kraft

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.config.lesen import SchwerkraftAngabe  # noqa: E402


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


def _dialog(anwendung, k):
    from voxwerk.ui.qt.lastendialog import LastenDialog

    return LastenDialog(k)


def _mit(*angaben, **felder):
    return konfiguration(kraefte=tuple(angaben), **felder)


def _zeile_der_kraft(dialog) -> int:
    return next(i for i, z in enumerate(dialog._zeilen) if z.ist_kraft)


class TestDieTabelle:
    def test_druck_und_torsion_haben_spalten(self, anwendung):
        from voxwerk.ui.qt.lastendialog import SPALTEN

        assert "Druck" in SPALTEN and "Torsion" in SPALTEN

    def test_ein_druck_steht_im_feld(self, anwendung):
        from voxwerk.ui.qt.lastendialog import DRUCK

        dialog = _dialog(anwendung, _mit(kraft(auswahl=ebene(), druck_MPa=2.5)))
        try:
            nummer = _zeile_der_kraft(dialog)
            assert dialog.tabelle.cellWidget(nummer, DRUCK).intern() == pytest.approx(2.5)
        finally:
            dialog.close()

    def test_die_torsion_ist_nur_beim_zylinder_ein_feld(self, anwendung):
        from voxwerk.ui.qt.lastendialog import TORSION

        dialog = _dialog(
            anwendung,
            _mit(
                kraft(torsion_Nmm=300.0),
                kraft(name="b", lastfall=1, auswahl=ebene(), kraft_N=np.array([0.0, 0.0, -1.0])),
            ),
        )
        try:
            nummern = [i for i, z in enumerate(dialog._zeilen) if z.ist_kraft]
            auf_zylinder = dialog.tabelle.cellWidget(nummern[0], TORSION)
            auf_ebene = dialog.tabelle.cellWidget(nummern[1], TORSION)
            assert auf_zylinder is not None and auf_zylinder.value() == pytest.approx(300.0)
            assert auf_ebene is None
        finally:
            dialog.close()


class TestOkMitDenNeuenLastarten:
    @pytest.mark.parametrize(
        "angabe",
        [
            kraft(auswahl=ebene(), druck_MPa=2.0),
            kraft(torsion_Nmm=500.0),
            kraft(kraft_N=np.array([0.0, 0.0, -50.0]), angriffspunkt_mm=np.array([5.0, 6.0, 7.0])),
        ],
        ids=["druck", "torsion", "fernkraft"],
    )
    def test_ok_ohne_aenderung_lehnt_nichts_ab(self, anwendung, angabe, monkeypatch):
        """Der Fehler vom 11.11.2026: Eine Druck-Last wurde als 'Kraft ist null' abgelehnt."""
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        dialog = _dialog(anwendung, _mit(angabe))
        try:
            dialog._annehmen()
            assert meldungen == []
            neu = dialog.konfiguration.kraefte[0]
            assert neu.druck_MPa == angabe.druck_MPa
            assert neu.torsion_Nmm == angabe.torsion_Nmm
        finally:
            dialog.close()

    def test_ein_geaenderter_druck_kommt_an(self, anwendung):
        from voxwerk.ui.qt.lastendialog import DRUCK

        dialog = _dialog(anwendung, _mit(kraft(auswahl=ebene(), druck_MPa=2.0)))
        try:
            nummer = _zeile_der_kraft(dialog)
            dialog.tabelle.cellWidget(nummer, DRUCK).setze_intern(4.5)
            dialog._annehmen()
            assert dialog.konfiguration.kraefte[0].druck_MPa == pytest.approx(4.5)
        finally:
            dialog.close()

    def test_eine_geaenderte_torsion_kommt_an(self, anwendung):
        from voxwerk.ui.qt.lastendialog import TORSION

        dialog = _dialog(anwendung, _mit(kraft(torsion_Nmm=500.0)))
        try:
            nummer = _zeile_der_kraft(dialog)
            dialog.tabelle.cellWidget(nummer, TORSION).setValue(-120.0)
            dialog._annehmen()
            assert dialog.konfiguration.kraefte[0].torsion_Nmm == pytest.approx(-120.0)
        finally:
            dialog.close()

    def test_kraft_und_druck_zugleich_wird_gemeldet_und_der_dialog_bleibt(
        self, anwendung, monkeypatch
    ):
        from voxwerk.ui.qt.lastendialog import DRUCK

        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        dialog = _dialog(
            anwendung, _mit(kraft(auswahl=ebene(), kraft_N=np.array([0.0, 0.0, -5.0])))
        )
        try:
            nummer = _zeile_der_kraft(dialog)
            dialog.tabelle.cellWidget(nummer, DRUCK).setze_intern(1.0)
            dialog._annehmen()
            assert meldungen and "Kraft und Druck" in meldungen[0]
            assert dialog.result() != qt.QDialog.DialogCode.Accepted
        finally:
            dialog.close()


class TestFernkraftUndMoment:
    def test_der_detaildialog_zeigt_und_liefert(self, anwendung):
        from voxwerk.ui.lasten import zeilen_aus
        from voxwerk.ui.qt.lastdetails import KraftDetailDialog

        k = _mit(
            kraft(
                kraft_N=np.array([0.0, 0.0, -50.0]),
                angriffspunkt_mm=np.array([5.0, 6.0, 7.0]),
                moment_Nmm=np.array([1.0, 2.0, 3.0]),
            )
        )
        zeile = next(z for z in zeilen_aus(k) if z.ist_kraft)
        dialog = KraftDetailDialog(zeile)
        try:
            punkt, moment = dialog.ergebnis()
            assert np.allclose(punkt, [5.0, 6.0, 7.0]) and np.allclose(moment, [1.0, 2.0, 3.0])
            dialog._fern.setChecked(False)
            punkt, _ = dialog.ergebnis()
            assert punkt is None
        finally:
            dialog.close()

    def test_ohne_angriffspunkt_ist_die_fernkraft_aus(self, anwendung):
        from voxwerk.ui.lasten import zeilen_aus
        from voxwerk.ui.qt.lastdetails import KraftDetailDialog

        zeile = next(
            z for z in zeilen_aus(_mit(kraft(kraft_N=np.array([0.0, 0.0, -5.0])))) if z.ist_kraft
        )
        dialog = KraftDetailDialog(zeile)
        try:
            assert dialog._fern.isChecked() is False
            assert dialog.ergebnis()[0] is None
        finally:
            dialog.close()

    def test_die_details_der_zeile_kommen_beim_ok_an(self, anwendung):
        dialog = _dialog(anwendung, _mit(kraft(kraft_N=np.array([0.0, 0.0, -5.0]))))
        try:
            nummer = _zeile_der_kraft(dialog)
            dialog._details_setzen(nummer, np.array([9.0, 8.0, 7.0]), np.array([0.0, 40.0, 0.0]))
            dialog._annehmen()
            neu = dialog.konfiguration.kraefte[0]
            assert np.allclose(neu.angriffspunkt_mm, [9.0, 8.0, 7.0])
            assert np.allclose(neu.moment_Nmm, [0.0, 40.0, 0.0])
        finally:
            dialog.close()

    def test_der_knopf_gilt_nur_fuer_eine_kraftzeile(self, anwendung):
        dialog = _dialog(anwendung, _mit(kraft(kraft_N=np.array([0.0, 0.0, -5.0]))))
        try:
            assert dialog.knopf_details.isEnabled() is False  # nichts gewählt
            dialog.tabelle.selectRow(_zeile_der_kraft(dialog))
            assert dialog.knopf_details.isEnabled() is True
            dialog.tabelle.selectRow(0)  # ein Lager
            assert dialog.knopf_details.isEnabled() is False
        finally:
            dialog.close()


class TestSchwerkraft:
    def test_der_dialog_ohne_schwerkraft(self, anwendung):
        from voxwerk.ui.qt.lastdetails import SchwerkraftDialog

        dialog = SchwerkraftDialog(None, lastfaelle=(1, 2))
        try:
            assert dialog._an.isChecked() is False
            assert dialog.ergebnis() is None
        finally:
            dialog.close()

    def test_eingeschaltet_liefert_er_eine_normierte_angabe(self, anwendung):
        from voxwerk.ui.qt.lastdetails import SchwerkraftDialog

        dialog = SchwerkraftDialog(None, lastfaelle=(1, 2))
        try:
            dialog._an.setChecked(True)
            dialog._lastfall.setValue(2)
            for kasten, wert in zip(dialog._richtung, (0.0, 0.0, -4.0), strict=True):
                kasten.setValue(wert)
            sw = dialog.ergebnis()
            assert sw.lastfall == 2 and np.allclose(sw.richtung, [0.0, 0.0, -1.0])
            assert sw.beschleunigung_m_s2 == pytest.approx(9.80665)
        finally:
            dialog.close()

    def test_eine_vorhandene_schwerkraft_steht_im_dialog(self, anwendung):
        from voxwerk.ui.qt.lastdetails import SchwerkraftDialog

        sw = SchwerkraftAngabe(
            lastfall=2, richtung=np.array([0.0, 1.0, 0.0]), beschleunigung_m_s2=3.71
        )
        dialog = SchwerkraftDialog(sw, lastfaelle=(1, 2))
        try:
            assert dialog._an.isChecked() is True and dialog._lastfall.value() == 2
            assert dialog._g.value() == pytest.approx(3.71)
            assert np.allclose(dialog.ergebnis().richtung, [0.0, 1.0, 0.0])
        finally:
            dialog.close()

    def test_die_lastfaelle_der_auswahl_sind_die_der_kraefte(self, anwendung):
        from voxwerk.ui.qt.lastdetails import SchwerkraftDialog

        dialog = SchwerkraftDialog(None, lastfaelle=(1, 2))
        try:
            # Null steht für „alle“ und ist seit 21.12.2026 der Vorschlag.
            assert dialog._lastfall.minimum() == 0 and dialog._lastfall.maximum() == 2
            assert dialog._lastfall.value() == 0 and dialog._lastfall.text() == "alle"
        finally:
            dialog.close()

    def test_die_schwerkraft_kommt_beim_ok_an(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            dialog._schwerkraft_setzen(
                SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
            )
            dialog._annehmen()
            assert dialog.konfiguration.schwerkraft.lastfall == 1
        finally:
            dialog.close()

    def test_wer_die_kraft_ihres_lastfalls_loescht_bekommt_eine_meldung(
        self, anwendung, monkeypatch
    ):
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        dialog = _dialog(anwendung, konfiguration())
        try:
            dialog._schwerkraft_setzen(
                SchwerkraftAngabe(lastfall=2, richtung=np.array([0.0, 0.0, -1.0]))
            )
            nummer = next(
                i for i, z in enumerate(dialog._zeilen) if z.ist_kraft and z.lastfall == 2
            )
            dialog.tabelle.selectRow(nummer)
            dialog.loesche_ausgewaehlte()
            dialog._annehmen()
            assert meldungen and "Schwerkraft" in meldungen[0]
        finally:
            dialog.close()

    def test_die_vorhandene_schwerkraft_bleibt_ohne_anruehren(self, anwendung):
        from dataclasses import replace

        sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
        dialog = _dialog(anwendung, replace(konfiguration(), schwerkraft=sw))
        try:
            dialog._annehmen()
            assert dialog.konfiguration.schwerkraft.lastfall == 1
        finally:
            dialog.close()

    def test_der_knopf_nennt_den_stand(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            aus = dialog.knopf_schwerkraft.text()
            dialog._schwerkraft_setzen(
                SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
            )
            assert dialog.knopf_schwerkraft.text() != aus
        finally:
            dialog.close()


class TestLagerRichtungenImDialog:
    def _kaesten(self, dialog, nummer):
        from voxwerk.ui.qt.lastendialog import RICHTUNGEN

        widget = dialog.tabelle.cellWidget(nummer, RICHTUNGEN)
        return widget.findChildren(qt.QCheckBox)

    def test_ein_lager_hat_drei_kaesten_alle_an(self, anwendung):
        from voxwerk.config.lesen import LagerAngabe

        lager = (LagerAngabe(name="flaeche", auswahl=ebene()),)
        dialog = _dialog(anwendung, konfiguration(lager=lager))
        try:
            kaesten = self._kaesten(dialog, 0)
            # Die Bolzenrichtungen gibt es nur bei Bohrungen: keine Vorwahl, keine Haken.
            wahl = kaesten[0].parent()
            assert wahl.wahl.findData("bolzen") < 0
            wahl.wahl.setCurrentIndex(wahl.wahl.findData("eigene"))
            sichtbar = [k for k in kaesten if k.isVisibleTo(wahl)]
            assert [k.text() for k in sichtbar] == ["x", "y", "z"]
            assert all(k.isChecked() for k in sichtbar)
        finally:
            dialog.close()

    def test_ein_lager_auf_bohrungen_hat_auch_die_bolzenrichtungen(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            kaesten = self._kaesten(dialog, 0)
            assert [k.property("richtung") for k in kaesten] == [
                "x",
                "y",
                "z",
                "radial",
                "axial",
                "tangential",
            ]
            assert [k.isChecked() for k in kaesten] == [True] * 3 + [False] * 3
        finally:
            dialog.close()

    def test_radial_nimmt_x_y_z_weg_und_kommt_als_bolzenlager_an(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            kaesten = self._kaesten(dialog, 0)
            kaesten[3].setChecked(True)
            kaesten[4].setChecked(True)
            assert not any(k.isChecked() for k in kaesten[:3])
            dialog._annehmen()
            lager = dialog.konfiguration.lager[0]
            assert lager.richtungen == ("radial", "axial") and lager.ist_bolzenlager
            # Und zurück: ein Haken bei x nimmt die Bolzenrichtungen weg
            kaesten[0].setChecked(True)
            assert not any(k.isChecked() for k in kaesten[3:])
        finally:
            dialog.close()

    def test_ein_abgewaehlter_kasten_kommt_an(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            self._kaesten(dialog, 0)[1].setChecked(False)
            dialog._annehmen()
            assert dialog.konfiguration.lager[0].richtungen == ("x", "z")
        finally:
            dialog.close()

    def test_ohne_jeden_haken_gibt_es_eine_meldung(self, anwendung, monkeypatch):
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        dialog = _dialog(anwendung, konfiguration())
        try:
            for k in self._kaesten(dialog, 0):
                k.setChecked(False)
            dialog._annehmen()
            assert meldungen and "mindestens" in meldungen[0]
        finally:
            dialog.close()

    def test_eine_kraft_hat_keine_richtungskaesten(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            from voxwerk.ui.qt.lastendialog import RICHTUNGEN

            nummer = _zeile_der_kraft(dialog)
            assert dialog.tabelle.cellWidget(nummer, RICHTUNGEN) is None
        finally:
            dialog.close()


class TestFederlagerImDialog:
    @staticmethod
    def _konfig(k=(0.0, 20.0, 5.0)):
        from voxwerk.config.lesen import FederAngabe

        feder = FederAngabe(name="gummi", auswahl=ebene(), steifigkeit_N_mm=np.array(k))
        return konfiguration(federn=(feder,))

    @staticmethod
    def _zeile_der_feder(dialog) -> int:
        return next(i for i, z in enumerate(dialog._zeilen) if z.art == "feder")

    def test_die_federzeile_hat_drei_felder_in_n_pro_mm(self, anwendung):
        dialog = _dialog(anwendung, self._konfig())
        try:
            nummer = self._zeile_der_feder(dialog)
            werte = [dialog.tabelle.cellWidget(nummer, s).value() for s in (3, 4, 5)]
            assert werte == pytest.approx([0.0, 20.0, 5.0])
            assert "N/mm" in dialog.tabelle.cellWidget(nummer, 3).suffix()
        finally:
            dialog.close()

    def test_eine_aenderung_kommt_an(self, anwendung):
        dialog = _dialog(anwendung, self._konfig())
        try:
            nummer = self._zeile_der_feder(dialog)
            dialog.tabelle.cellWidget(nummer, 3).setValue(9.0)
            dialog._annehmen()
            assert np.array_equal(dialog.konfiguration.federn[0].steifigkeit_N_mm, [9.0, 20.0, 5.0])
        finally:
            dialog.close()

    def test_alle_null_gibt_eine_meldung(self, anwendung, monkeypatch):
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        dialog = _dialog(anwendung, self._konfig())
        try:
            nummer = self._zeile_der_feder(dialog)
            for spalte in (3, 4, 5):
                dialog.tabelle.cellWidget(nummer, spalte).setValue(0.0)
            dialog._annehmen()
            assert meldungen and "mindestens" in meldungen[0]
        finally:
            dialog.close()

    def test_loeschen_nimmt_die_feder_heraus(self, anwendung):
        dialog = _dialog(anwendung, self._konfig())
        try:
            dialog.tabelle.selectRow(self._zeile_der_feder(dialog))
            dialog.loesche_ausgewaehlte()
            dialog._annehmen()
            assert dialog.konfiguration.federn == ()
        finally:
            dialog.close()

    def test_eine_feder_bleibt_beim_ok_erhalten(self, anwendung):
        dialog = _dialog(anwendung, self._konfig())
        try:
            dialog._annehmen()
            assert len(dialog.konfiguration.federn) == 1
        finally:
            dialog.close()


class TestSymmetrieImDialog:
    @staticmethod
    def _konfig():
        from voxwerk.config.lesen import SymmetrieAngabe

        e = SymmetrieAngabe(
            name="mitte", punkt_mm=np.array([0.0, 10.0, 0.0]), normale=np.array([0, 1, 0])
        )
        return konfiguration(symmetrie=(e,))

    def test_die_zeile_bleibt_beim_ok_erhalten(self, anwendung):
        dialog = _dialog(anwendung, self._konfig())
        try:
            dialog._annehmen()
            assert len(dialog.konfiguration.symmetrie) == 1
        finally:
            dialog.close()

    def test_loeschen_nimmt_die_ebene_heraus(self, anwendung):
        dialog = _dialog(anwendung, self._konfig())
        try:
            nummer = next(i for i, z in enumerate(dialog._zeilen) if z.art == "symmetrie")
            dialog.tabelle.selectRow(nummer)
            dialog.loesche_ausgewaehlte()
            dialog._annehmen()
            assert dialog.konfiguration.symmetrie == ()
        finally:
            dialog.close()


class TestFliehkraftImDialog:
    @staticmethod
    def _angabe(lastfall=1):
        from voxwerk.config.lesen import FliehkraftAngabe

        return FliehkraftAngabe(
            lastfall=lastfall,
            achse_punkt_mm=np.array([-30.0, 0.0, 0.0]),
            achse_richtung=np.array([0.0, 0.0, 1.0]),
            drehzahl_U_min=3000.0,
        )

    def test_der_dialog_ohne_fliehkraft(self, anwendung):
        from voxwerk.ui.qt.lastdetails import FliehkraftDialog

        dialog = FliehkraftDialog(None, lastfaelle=(1, 2))
        try:
            assert dialog._an.isChecked() is False and dialog.ergebnis() is None
        finally:
            dialog.close()

    def test_eingeschaltet_liefert_er_eine_normierte_angabe(self, anwendung):
        from voxwerk.ui.qt.lastdetails import FliehkraftDialog

        dialog = FliehkraftDialog(None, lastfaelle=(1, 2))
        try:
            dialog._an.setChecked(True)
            dialog._lastfall.setValue(2)
            for kasten, wert in zip(dialog._richtung, (0.0, 3.0, 0.0), strict=True):
                kasten.setValue(wert)
            dialog._drehzahl.setValue(1200.0)
            fl = dialog.ergebnis()
            assert fl.lastfall == 2 and fl.drehzahl_U_min == pytest.approx(1200.0)
            assert np.allclose(fl.achse_richtung, [0.0, 1.0, 0.0])
        finally:
            dialog.close()

    def test_eine_vorhandene_fliehkraft_steht_im_dialog(self, anwendung):
        from voxwerk.ui.qt.lastdetails import FliehkraftDialog

        dialog = FliehkraftDialog(self._angabe(2), lastfaelle=(1, 2))
        try:
            assert dialog._an.isChecked() and dialog._lastfall.value() == 2
            assert dialog._drehzahl.value() == pytest.approx(3000.0)
            assert np.allclose(dialog.ergebnis().achse_punkt_mm, [-30.0, 0.0, 0.0])
        finally:
            dialog.close()

    def test_die_fliehkraft_kommt_beim_ok_an(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            dialog._fliehkraft_setzen(self._angabe())
            dialog._annehmen()
            assert dialog.konfiguration.fliehkraft.drehzahl_U_min == pytest.approx(3000.0)
        finally:
            dialog.close()

    def test_der_knopf_zeigt_den_zustand(self, anwendung):
        dialog = _dialog(anwendung, konfiguration())
        try:
            assert "aus" in dialog.knopf_fliehkraft.text()
            dialog._fliehkraft_setzen(self._angabe())
            assert "3000" in dialog.knopf_fliehkraft.text()
        finally:
            dialog.close()

    def test_wer_die_kraft_ihres_lastfalls_loescht_bekommt_eine_meldung(
        self, anwendung, monkeypatch
    ):
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        dialog = _dialog(anwendung, konfiguration())
        try:
            dialog._fliehkraft_setzen(self._angabe(2))
            nummer = next(
                i for i, z in enumerate(dialog._zeilen) if z.ist_kraft and z.lastfall == 2
            )
            dialog.tabelle.selectRow(nummer)
            dialog.loesche_ausgewaehlte()
            dialog._annehmen()
            assert meldungen and "Fliehkraft" in meldungen[0]
        finally:
            dialog.close()

    def test_die_vorhandene_fliehkraft_bleibt_ohne_anruehren(self, anwendung):
        from dataclasses import replace

        dialog = _dialog(anwendung, replace(konfiguration(), fliehkraft=self._angabe()))
        try:
            dialog._annehmen()
            assert dialog.konfiguration.fliehkraft is not None
        finally:
            dialog.close()


class TestAuswahlPerKlick:
    def test_jede_zelle_waehlt_die_zeile(self, anwendung):
        """Audit B9 (04.12.2026): Art, Auswahl und Strich waren nicht wählbar."""
        from PySide6 import QtCore

        dialog = _dialog(anwendung, _mit(kraft(kraft_N=np.array([0.0, 0.0, -5.0]))))
        try:
            t = dialog.tabelle
            for zeile in range(t.rowCount()):
                for spalte in range(t.columnCount()):
                    item = t.item(zeile, spalte)
                    if item is not None:
                        assert item.flags() & QtCore.Qt.ItemFlag.ItemIsSelectable, (zeile, spalte)
        finally:
            dialog.close()


class TestTorsionGenau:
    def test_ok_ohne_aenderung_rundet_die_torsion_nicht(self, anwendung):
        """Audit B23 (04.12.2026): Das Feld hatte eine Stelle; 123,456 wurde 123,5."""
        from voxwerk.ui.qt.lastendialog import TORSION

        dialog = _dialog(anwendung, _mit(kraft(torsion_Nmm=123.456)))
        try:
            nummer = _zeile_der_kraft(dialog)
            assert dialog.tabelle.cellWidget(nummer, TORSION).decimals() >= 3
            zeile = dialog.gelesene_zeilen()[nummer]
            assert zeile.torsion_Nmm == 123.456
        finally:
            dialog.close()

    def test_mehrere_zylinder_haben_kein_torsionsfeld(self, anwendung):
        """Audit B23: Die Datei lehnt Torsion bei mehreren Auswahlen ab; das Feld lud dazu ein."""
        from test_ui_lasten import zylinder

        from voxwerk.ui.qt.lastendialog import TORSION

        angabe = kraft(kraft_N=np.array([0.0, 0.0, -5.0]), weitere_auswahlen=(zylinder(),))
        dialog = _dialog(anwendung, _mit(angabe))
        try:
            assert dialog.tabelle.cellWidget(_zeile_der_kraft(dialog), TORSION) is None
        finally:
            dialog.close()

    def test_der_kopftext_nennt_die_druckeinheit(self, anwendung):
        """Audit B23: „ein Druck in MPa“ stand fest, auch bei psi."""
        from PySide6 import QtWidgets

        from voxwerk.ui import einheiten as eh
        from voxwerk.ui.qt.lastendialog import LastenDialog

        einheiten = eh.Einheitenwahl(spannung="psi")
        dialog = LastenDialog(_mit(kraft(torsion_Nmm=1.0)), einheiten=einheiten)
        try:
            texte = [w.text() for w in dialog.findChildren(QtWidgets.QLabel)]
            assert any("Druck in psi" in t for t in texte)
        finally:
            dialog.close()


class TestFelderFolgenDemHaken:
    @pytest.mark.parametrize("art", ["SchwerkraftDialog", "FliehkraftDialog"])
    def test_ohne_haken_sind_die_felder_aus(self, anwendung, art):
        """Audit B30 (04.12.2026): Die Felder blieben bedienbar, obwohl sie nichts bewirkten."""
        from voxwerk.ui.qt import lastdetails

        dialog = getattr(lastdetails, art)(None, lastfaelle=(1,))
        try:
            assert not dialog._an.isChecked()
            assert not dialog._lastfall.isEnabled()
            assert not dialog._richtung[0].isEnabled()
            dialog._an.setChecked(True)
            assert dialog._lastfall.isEnabled() and dialog._richtung[0].isEnabled()
        finally:
            dialog.close()
