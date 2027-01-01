# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Jede Einwirkung hat ihren eigenen Knopf: direkt (auf eine Fläche) oder allgemein (Nutzer,
21.12.2026)."""

from __future__ import annotations

import numpy as np
import pytest
from test_ui_drehgriff import OBEN, _klicke, anwendung, fenster  # noqa: F401

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.ui.qt import varianten  # noqa: E402


def _gedrueckt(f) -> set[str]:
    return {k for k, knopf in f._knoepfe.items() if knopf.isCheckable() and knopf.isChecked()}


def _setze_kraft(f, monkeypatch) -> None:
    f._markiermodus_kraft()
    _klicke(f, monkeypatch, OBEN)
    f._markiermodus_kraft()


def _dialog(monkeypatch, klasse: str, tun=lambda _d: None, ok: bool = True) -> list:
    """Der echte kleine Dialog, ohne Warten: `tun` füllt ihn aus."""
    from voxwerk.ui.qt import lastdetails

    gesehen: list = []

    def ausfuehren(self):
        gesehen.append(self._an.isChecked())
        tun(self)
        code = qt.QDialog.DialogCode
        return code.Accepted if ok else code.Rejected

    monkeypatch.setattr(getattr(lastdetails, klasse), "exec", ausfuehren)
    return gesehen


class TestDirekt:
    @pytest.mark.parametrize("unterart", ["kraft", "druck", "moment", "torsion"])
    def test_genau_der_eigene_knopf_ist_gedrueckt(self, fenster, unterart):  # noqa: F811
        ruf = getattr(fenster, f"_markiermodus_{unterart}")
        ruf()
        assert fenster._markierung == "kraft" and _gedrueckt(fenster) == {f"markieren.{unterart}"}
        ruf()
        assert fenster._markierung == "aus" and _gedrueckt(fenster) == set()

    def test_von_kraft_auf_druck_wechselt_statt_abzuschalten(self, fenster):  # noqa: F811
        fenster._markiermodus_kraft()
        fenster._markiermodus_druck()
        assert _gedrueckt(fenster) == {"markieren.druck"}
        fenster._messmodus_umschalten()  # Messen schaltet jede Markierart ab
        assert fenster._markierung == "aus"

    def test_druck_legt_einen_druck_an(self, fenster, monkeypatch):  # noqa: F811
        def tun(dialog, _bild):
            assert dialog.windowTitle() == "Druck" and dialog.name() == "Druck 1"
            dialog._druck.setze_intern(2.0)

        fenster._markiermodus_druck()
        _klicke(fenster, monkeypatch, OBEN, tun)
        (last,) = fenster.aktuelle_konfiguration().kraefte
        assert last.druck_MPa == pytest.approx(2.0) and not np.any(last.kraft_N)

    def test_federlager_legt_eine_feder_an(self, fenster, monkeypatch):  # noqa: F811
        fenster._markiermodus_feder()
        assert _gedrueckt(fenster) == {"markieren.feder"}
        _klicke(fenster, monkeypatch, OBEN, lambda d, _b: d._federfelder[2].setValue(50.0))
        k = fenster.aktuelle_konfiguration()
        assert len(k.federn) == 1 and not k.lager

    def test_gesammeltes_gehoert_noch_zum_alten_knopf(self, fenster, monkeypatch):  # noqa: F811
        arten: list[str] = []
        monkeypatch.setattr(
            type(fenster), "_lege_an", lambda s, _art, _stellen: arten.append(s._unterart)
        )
        fenster._markiermodus_moment()
        _klicke(fenster, monkeypatch, OBEN, strg=True)
        fenster._markiermodus_druck()
        assert arten == ["moment"] and fenster._unterart == "druck"

    def test_torsion_auf_einer_ebenen_flaeche_wird_erklaert(self, fenster, monkeypatch):  # noqa: F811
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "warning", staticmethod(lambda _e, _t, text, *a: meldungen.append(text))
        )
        monkeypatch.setattr(type(fenster), "_picke", lambda _s: OBEN)
        monkeypatch.setattr(type(fenster), "_strg_gedrueckt", lambda _s: False)
        fenster._markiermodus_torsion()
        fenster._angeklickt()
        assert "Bohrung oder Welle" in meldungen[0]
        assert not fenster.aktuelle_konfiguration().kraefte


class TestAllgemein:
    def test_ohne_direkte_einwirkung_sagt_eine_meldung_was_fehlt(self, fenster, monkeypatch):  # noqa: F811
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "information",
            staticmethod(lambda _e, _t, text, *a: meldungen.append(text)),
        )
        gesehen = _dialog(monkeypatch, "SchwerkraftDialog")
        fenster._schwerkraft_festlegen()
        assert "zuerst" in meldungen[0] and gesehen == []

    def test_schwerkraft_ist_schon_eingeschaltet_und_kommt_an(self, fenster, monkeypatch):  # noqa: F811
        _setze_kraft(fenster, monkeypatch)
        gesehen = _dialog(monkeypatch, "SchwerkraftDialog")
        fenster._schwerkraft_festlegen()
        k = fenster.aktuelle_konfiguration()
        assert gesehen == [True] and len(k.kraefte) == 1
        np.testing.assert_allclose(k.schwerkraft.richtung, [0.0, 0.0, -1.0])
        assert fenster._veraltet and fenster._geaendert

    def test_abbrechen_und_ausschalten(self, fenster, monkeypatch):  # noqa: F811
        _setze_kraft(fenster, monkeypatch)
        _dialog(monkeypatch, "FliehkraftDialog", ok=False)
        fenster._fliehkraft_festlegen()
        assert fenster.konfiguration.fliehkraft is None
        _dialog(monkeypatch, "FliehkraftDialog", lambda d: d._drehzahl.setValue(500.0))
        fenster._fliehkraft_festlegen()
        assert fenster.konfiguration.fliehkraft.drehzahl_U_min == 500.0
        _dialog(monkeypatch, "FliehkraftDialog", lambda d: d._an.setChecked(False))
        fenster._fliehkraft_festlegen()
        assert fenster.konfiguration.fliehkraft is None

    def test_die_uebersicht_zeigt_und_loescht_sie(self, fenster, monkeypatch):  # noqa: F811
        _setze_kraft(fenster, monkeypatch)
        _dialog(monkeypatch, "SchwerkraftDialog")
        fenster._schwerkraft_festlegen()
        a = fenster._arbeitsoberflaeche
        a.aktualisiere()
        gruppen = {
            a.baum.topLevelItem(i).text(0): a.baum.topLevelItem(i)
            for i in range(a.baum.topLevelItemCount())
        }
        assert gruppen["Direkte Einwirkungen"].childCount() == 1
        (eintrag,) = [gruppen["Allgemeine Einwirkungen"].child(0)]
        assert eintrag.text(0) == "Schwerkraft"
        assert eintrag.data(0, varianten.ROLLE_ALLGEMEIN) == "schwerkraft"
        eintrag.setSelected(True)
        a._auswahl_loeschen()
        k = fenster.aktuelle_konfiguration()
        assert k.schwerkraft is None and len(k.kraefte) == 1


class TestEingaben:
    """Die Angaben je Definition, so wie man sie benutzt (Durchsicht vom 21.12.2026)."""

    def test_druck_zeigt_einen_pfeil_ins_bauteil_und_die_gesamtkraft(self, fenster, monkeypatch):  # noqa: F811
        from voxwerk.ui.qt.szene import kraftpfeile

        def tun(dialog, _bild):
            dialog._druck.setze_intern(0.5)
            assert dialog._druckkraft.text() == "600,0 N"  # 0,5 MPa auf 60 x 20 mm
            assert "kraftpfeil_0_0" in fenster.ansicht.actors

        fenster._markiermodus_druck()
        _klicke(fenster, monkeypatch, OBEN, tun)
        k = fenster.aktuelle_konfiguration()
        punkte = fenster._gedrehtes_netz()[0]
        ((_n, _k, _mitte, richtung),), _laenge = kraftpfeile(
            fenster._system, punkte, k.kraefte, 0.5
        )
        np.testing.assert_allclose(richtung, [0.0, 0.0, -1.0], atol=1e-9)

    def test_moment_in_newtonmeter_mit_drehpfeil(self, fenster, monkeypatch):  # noqa: F811
        from voxwerk.ui import einheiten as eh

        fenster._einheiten = eh.Einheitenwahl(moment="N·m")

        def tun(dialog, _bild):
            dialog._momentfelder[2].setValue(1.5)
            pfeil = fenster.ansicht.actors["kraftpfeil_0_0_dreh"].mapper.dataset
            oben = fenster._gedrehtes_netz()[0][:, 2].max()
            assert pfeil.bounds[4] > oben  # liegt nicht im Bauteil
            dialog._momentfelder[0].setValue(1.5)  # Achse nun schräg zur Fläche
            pfeil = fenster.ansicht.actors["kraftpfeil_0_0_dreh"].mapper.dataset
            assert pfeil.bounds[4] > oben
            dialog._momentfelder[0].setValue(0.0)

        fenster._markiermodus_moment()
        _klicke(fenster, monkeypatch, OBEN, tun)
        (last,) = fenster.aktuelle_konfiguration().kraefte
        np.testing.assert_allclose(last.moment_Nmm, [0.0, 0.0, 1500.0])

    def test_der_drehpfeil_dreht_nach_der_rechten_hand(self):
        from voxwerk.ui.qt.szene import drehpfeil

        netz = drehpfeil(np.zeros(3), np.array([0.0, 0.0, 5.0]), 10.0)
        p = np.asarray(netz.points)
        breit = p[np.abs(p[:, 2]) > 1.0]  # nur der Kegelboden ragt so weit aus der Ebene
        boden = breit.mean(axis=0)
        # Die Kegelspitze ist der Punkt in der Ebene, der vom Boden aus am weitesten in
        # Drehrichtung (e x r) liegt; hinter dem Boden beginnt das Rohr.
        vor = np.cross([0.0, 0.0, 1.0], boden) / np.linalg.norm(boden)
        nah = p[np.linalg.norm(p - boden, axis=1) < 6.0]
        assert float(((nah - boden) @ vor).max()) == pytest.approx(5.0, abs=0.3)

    def test_lager_nur_in_einer_richtung(self, fenster, monkeypatch):  # noqa: F811
        def tun(dialog, _bild):
            assert dialog.richtungen() == ("x", "y", "z")
            wahl = dialog._lagerwahl
            assert wahl.wahl.findData("bolzen") < 0  # nur an Bohrungen
            assert wahl.wahl.findData("gleiten") >= 0  # die Oberseite ist eben und achsparallel
            for r in ("x", "y"):
                wahl.kaesten[r].setChecked(False)

        fenster._markiermodus_lager()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert fenster.aktuelle_konfiguration().lager[0].richtungen == ("z",)

    def test_kraft_in_gegenrichtung_als_eigener_lastfall(self, fenster, monkeypatch):  # noqa: F811
        _setze_kraft(fenster, monkeypatch)
        from test_ui_drehgriff import RECHTS

        def tun(dialog, _bild):
            assert dialog.lastfall() == 1 and dialog._lastfall.maximum() == 2
            dialog._lastfall.setValue(2)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, RECHTS, tun)
        assert [k.lastfall for k in fenster.aktuelle_konfiguration().kraefte] == [1, 2]

    def test_die_erste_last_hat_nur_lastfall_eins(self, fenster, monkeypatch):  # noqa: F811
        def tun(dialog, _bild):
            assert dialog._lastfall.maximum() == 1  # die Nummern müssen fortlaufend sein

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_druck_auf_eine_bohrung_wird_gleich_erklaert(self, fenster, monkeypatch):  # noqa: F811
        from voxwerk.ui.flaechen import Zylinderfund
        from voxwerk.ui.qt.fenster import Stelle

        fund = Zylinderfund(
            achse=np.array([0.0, 0.0, 1.0]),
            mittelpunkt_mm=np.zeros(3),
            radius_mm=3.0,
            laenge_mm=10.0,
            loch=True,
            abweichung_mm=0.0,
            dreiecke=40,
        )
        fenster._unterart = "druck"
        with pytest.raises(ValueError, match="hebt sich rundherum auf"):
            fenster._lege_an("kraft", [Stelle((0, 0, 0), (0, 0, 1), fund, None)])

    def test_fliehkraft_nimmt_die_achse_einer_bohrung(self, anwendung):  # noqa: F811
        from voxwerk.ui.qt.lastdetails import FliehkraftDialog

        achse = ("welle", np.array([1.0, 2.0, 3.0]), np.array([1.0, 0.0, 0.0]))
        angabe = FliehkraftDialog(None, (1,), einschalten=True, achsen=[achse]).ergebnis()
        np.testing.assert_allclose(angabe.achse_punkt_mm, [1.0, 2.0, 3.0])
        np.testing.assert_allclose(angabe.achse_richtung, [1.0, 0.0, 0.0])

    def test_ein_moment_im_aufbau_gibt_einen_drehpfeil_statt_zufallspfeil(self, monkeypatch):
        """Die Knotenkräfte eines Moments heben sich nur bis auf Rundung auf."""
        from types import SimpleNamespace

        from voxwerk.fem.lasten import moment_als_kraeftepaar
        from voxwerk.ui.qt import szene

        g = np.linspace(0.0, 1.0, 5)
        knoten = np.array([[x, y, 0.0] for y in g for x in g]) + 0.1
        feld = moment_als_kraeftepaar(knoten, (0.0, 0.0, 700.0))
        gezeichnet: dict[str, object] = {}
        ansicht = SimpleNamespace(
            add_mesh=lambda netz, name="", **_k: gezeichnet.update({name: netz})
        )
        aufgabe = SimpleNamespace(
            gitter=SimpleNamespace(h_mm=0.25),
            lastfaelle=[SimpleNamespace(nummer=1, kraft_N=feld.ravel(), gegen_zu=None)],
        )
        monkeypatch.setattr(
            szene, "drehpfeil", lambda _m, e, _r, _b: ("dreh", tuple(np.round(e, 6)))
        )
        assert szene._zeichne_kraefte(ansicht, aufgabe, knoten, mit_punkten=False) == 1
        assert gezeichnet == {"kraft1_0": ("dreh", (0.0, 0.0, 1.0))}


class TestGegenrichtung:
    """Eine Last, die in beide Richtungen wirkt, auch verschieden stark (Nutzer, 21.12.2026)."""

    def test_ohne_haken_bleibt_es_bei_einer_richtung(self, fenster, monkeypatch):  # noqa: F811
        def tun(dialog, _bild):
            assert not dialog._gegen.isChecked()
            assert not dialog._bewegung.innen.isRowVisible(dialog._gegenzeile)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert fenster.aktuelle_konfiguration().kraefte[0].gegenanteil is None

    def test_wert_und_prozent_sind_gekoppelt(self, fenster, monkeypatch):  # noqa: F811
        def tun(dialog, _bild):
            dialog._betrag.setze_intern(120.0)
            einfach = fenster.ansicht.actors["kraftpfeil_0_0"].mapper.dataset.n_points
            dialog._gegen.setChecked(True)
            assert fenster.ansicht.actors["kraftpfeil_0_0"].mapper.dataset.n_points > einfach
            assert dialog._bewegung.innen.isRowVisible(dialog._gegenzeile)
            dialog._betrag.setValue(120.0)
            assert dialog._gegenwert.intern() == pytest.approx(120.0)
            dialog._gegenwert.setValue(40.0)
            assert dialog._gegenprozent.value() == pytest.approx(33.3)
            dialog._betrag.setValue(240.0)  # der Anteil bleibt, ohne Rundung
            assert dialog._gegenwert.intern() == pytest.approx(80.0)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert fenster.aktuelle_konfiguration().kraefte[0].gegenanteil == pytest.approx(1 / 3)

    @pytest.mark.parametrize("unterart", ["druck", "moment"])
    def test_auch_bei_druck_und_moment(self, fenster, monkeypatch, unterart):  # noqa: F811
        def tun(dialog, _bild):
            assert not dialog._gegenwert.isEnabled()  # noch null: worauf bezöge sich der Wert
            feld = dialog._druck if unterart == "druck" else dialog._momentfelder[2]
            feld.setze_intern(5.0)
            dialog._gegen.setChecked(True)
            dialog._gegenprozent.setValue(50.0)
            assert dialog._gegenwert.isEnabled()
            assert dialog._gegenwert.intern() == pytest.approx(2.5)

        getattr(fenster, f"_markiermodus_{unterart}")()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert fenster.aktuelle_konfiguration().kraefte[0].gegenanteil == pytest.approx(0.5)

    def test_null_in_gegenrichtung_wird_erklaert(self, fenster, monkeypatch):  # noqa: F811
        def tun(dialog, _bild):
            dialog._gegen.setChecked(True)
            dialog._gegenprozent.setValue(0.0)
            assert "Gegenrichtung" in dialog._fehlende_zahl()
            dialog._fest.setChecked(True)
            assert dialog._fehlende_zahl() is None

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_die_liste_behaelt_die_gegenrichtung(self, fenster, monkeypatch):  # noqa: F811
        from voxwerk.ui.lasten import uebernimm, zeilen_aus

        def tun(dialog, _bild):
            dialog._gegen.setChecked(True)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)
        k = fenster.aktuelle_konfiguration()
        assert uebernimm(k, zeilen_aus(k)).kraefte[0].gegenanteil == 1.0

    def test_doppelpfeile_haben_zwei_spitzen(self):
        from voxwerk.ui.qt.szene import drehpfeil, lastpfeil

        e = np.array([0.0, 0.0, -1.0])
        for beide in (False, True):
            netz = lastpfeil(np.zeros(3), e, 10.0, beide)
            np.testing.assert_allclose(netz.bounds[4:], [0.0, 10.0], atol=1e-6)
        assert (
            drehpfeil(np.zeros(3), e, 5.0, True).n_points > drehpfeil(np.zeros(3), e, 5.0).n_points
        )
