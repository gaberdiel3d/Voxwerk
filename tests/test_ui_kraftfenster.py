# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Kraftfenster in Bereichen und die Kräfteliste (Nutzer, 31.12.2026: „undurchsichtig“)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from test_ui_lasten import konfiguration  # noqa: E402
from test_ui_lasten_arten import kraft  # noqa: E402

from voxwerk.config.lesen import AuswahlAngabe, GeschuetztAngabe  # noqa: E402
from voxwerk.core.drehbereich import Drehbereich  # noqa: E402
from voxwerk.ui.lasten import bewegungstext  # noqa: E402


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


def _fenster(unterart: str = "kraft", fund=None, **vor):
    from voxwerk.ui.qt.markierdialog import MarkierDialog, Vorbelegung

    werte = {"kraft": (), "druck": (2.0,)}.get(unterart, ())
    vorbelegung = Vorbelegung(
        betrag_N=20.0 if unterart == "kraft" else None,
        richtung=(0.0, 0.0, -1.0) if unterart == "kraft" else None,
        offset_mm=0.0,
        werte=werte,
        **vor,
    )
    art = unterart if unterart in ("lager", "geschuetzt") else "kraft"
    return MarkierDialog(art, "last", fund, vorbelegung=vorbelegung, unterart=unterart)


class TestBewegung:
    def test_es_gilt_immer_genau_eine_art(self, anwendung):
        d = _fenster()
        assert d._fest.isChecked() and d.gegenanteil() is None
        d._gegen.setChecked(True)
        assert not d._fest.isChecked() and d.gegenanteil() == 1.0
        d._drehfelder.knopf.setChecked(True)
        assert not d._gegen.isChecked() and d.gegenanteil() is None
        assert d.zusatzfelder()["drehbereich"] == Drehbereich(-45.0, 45.0)
        d._fest.setChecked(True)
        assert d.gegenanteil() is None and d.zusatzfelder()["drehbereich"] is None

    def test_gespeichertes_steht_gleich_da(self, anwendung):
        assert _fenster(gegenanteil=0.5)._gegen.isChecked()
        assert _fenster(zusatz={"drehbereich": Drehbereich(0, 30)})._drehfelder.knopf.isChecked()

    def test_ein_druck_hat_keinen_winkelbereich(self, anwendung):
        d = _fenster("druck")
        assert d._drehfelder is None and len(d._bewegungsart.buttons()) == 2

    def test_die_zeichnung_folgt_den_winkeln(self, anwendung):
        d = _fenster(zusatz={"drehbereich": Drehbereich(-10, 30)})
        assert d._drehfelder.bild.winkel() == (-10.0, 30.0)
        d._drehfelder._felder[1].setValue(60.0)
        assert d._drehfelder.bild.winkel() == (-10.0, 60.0)


def test_null_grad_zeigt_nach_unten_und_plus_nach_rechts():
    """Wie die gerechnete Kraft, gesehen entgegen der Achse (y zum Betrachter: x rechts, z oben
    gespiegelt; hier Achse z, Kraft nach -y)."""
    from voxwerk.ui.qt.schwenkbild import endpunkt

    assert endpunkt(0.0, 10.0) == pytest.approx((0.0, 10.0))
    x, y = endpunkt(30.0, 10.0)
    # Achse z zeigt zum Betrachter, x nach rechts, y nach oben; +30° nach der Rechte-Hand-Regel.
    w = np.radians(30.0)
    kraft_xy = np.array([[np.cos(w), -np.sin(w)], [np.sin(w), np.cos(w)]]) @ [0.0, -10.0]
    assert (x, -y) == pytest.approx(tuple(kraft_xy))


class TestBereiche:
    def test_die_grenzen_sind_zu_bis_es_welche_gibt(self, anwendung):
        assert not _fenster()._grenzbereich.ist_offen()
        d = _fenster(zusatz={"verschiebung_mm": 0.5})
        assert d._grenzbereich.ist_offen()
        assert d._grenzfelder.zusammenfassung() != "keine Grenze"

    def test_der_knopf_schaltet_die_ringe(self, anwendung):
        d = _fenster()
        assert not d.kraftringe_an()
        d._ringknopf.setChecked(True)
        assert d.kraftringe_an()
        assert not _fenster("druck").kraftringe_an()

    @pytest.mark.parametrize("loch, text", [(True, "Wandstärke"), (False, "Offset")])
    def test_an_einer_bohrung_heisst_der_offset_wandstaerke(self, anwendung, loch, text):
        from voxwerk.ui.flaechen import Zylinderfund

        fund = Zylinderfund(
            achse=np.array([0.0, 0.0, 1.0]),
            mittelpunkt_mm=np.zeros(3),
            radius_mm=3.0,
            laenge_mm=10.0,
            loch=loch,
            abweichung_mm=0.0,
            dreiecke=40,
        )
        d = _fenster(fund=fund)
        assert d._bereichsmaske.labelForField(d._offset).text() == text


@pytest.mark.parametrize(
    "felder, text",
    [
        ({}, "eine Richtung"),
        ({"gegenanteil": 0.4}, "beide Richtungen, zurück 40 %"),
        ({"drehbereich": Drehbereich(-45, 30)}, "Winkel -45° bis 30°"),
    ],
)
def test_bewegungstext(felder, text):
    assert bewegungstext(replace(kraft(), **felder)) == text


def _zone(name: str, dicke: float = 4.0) -> GeschuetztAngabe:
    werte = {
        "mittelpunkt_mm": np.zeros(3),
        "achsen": np.eye(3),
        "kanten_mm": np.array([20.0, 10.0, dicke]),
    }
    return GeschuetztAngabe(name=name, auswahl=AuswahlAngabe(art="quader", werte=werte))


class TestListe:
    @staticmethod
    def _liste(k, **kw):
        from voxwerk.ui.qt.lastendialog import LastenDialog

        return LastenDialog(k, **kw)

    @staticmethod
    def _nummer(d, art):
        return next(i for i, z in enumerate(d._zeilen) if z.art == art)

    def _mit_zone(self, **felder):
        felder = {"kraft_N": np.array([0.0, 0.0, -100.0]), **felder}
        k = replace(kraft(), name="last", **felder)
        return konfiguration(kraefte=(k,), geschuetzt=(_zone("last_zone"), _zone("andere", 9.0)))

    def test_die_zeile_sagt_bewegung_schutz_und_grenze(self, anwendung):
        from voxwerk.ui.qt.lastendialog import BEWEGUNG, GRENZE, SCHUTZ

        d = self._liste(self._mit_zone(gegenanteil=1.0, verschiebung_mm=0.5, verdrehung_grad=1.0))
        i = self._nummer(d, "kraft")
        texte = [d.tabelle.item(i, s).text() for s in (BEWEGUNG, SCHUTZ, GRENZE)]
        assert texte[0] == "beide Richtungen, zurück 100 %"
        assert texte[1].startswith("4") and texte[1].endswith("mm")
        assert "mm, 1°" in texte[2]
        d.kategorien.setCurrentIndex(2)
        assert not any(d.tabelle.isColumnHidden(s) for s in (3, 4, 5, BEWEGUNG, SCHUTZ, GRENZE))

    def test_druck_und_torsion_nur_wenn_es_sie_gibt(self, anwendung):
        from voxwerk.ui.qt.lastendialog import DRUCK, TORSION

        d = self._liste(self._mit_zone())
        d.kategorien.setCurrentIndex(2)
        assert d.tabelle.isColumnHidden(DRUCK) and d.tabelle.isColumnHidden(TORSION)
        d = self._liste(self._mit_zone(kraft_N=np.zeros(3), druck_MPa=2.0))
        d.kategorien.setCurrentIndex(2)
        assert not d.tabelle.isColumnHidden(DRUCK) and d.tabelle.isColumnHidden(TORSION)

    def test_ein_neuer_offset_steht_auch_bei_der_kraft(self, anwendung):
        from voxwerk.ui.qt.lastendialog import OFFSET, SCHUTZ

        d = self._liste(self._mit_zone())
        zone = next(i for i, z in enumerate(d._zeilen) if z.name == "last_zone")
        d.tabelle.cellWidget(zone, OFFSET).setValue(7.0)
        assert d.tabelle.item(self._nummer(d, "kraft"), SCHUTZ).text().startswith("7")

    def test_doppelklick_uebernimmt_und_merkt_die_zeile(self, anwendung):
        from voxwerk.ui.qt.lastendialog import AUSWAHL

        d = self._liste(self._mit_zone())
        i = self._nummer(d, "kraft")
        d.tabelle.cellWidget(i, 3).setze_intern(55.0)
        d.tabelle.cellDoubleClicked.emit(i, 1)  # der Name bleibt an Ort und Stelle änderbar
        assert d.wunsch is None and d.result() == 0
        d.tabelle.cellDoubleClicked.emit(i, AUSWAHL)
        assert d.wunsch == ("kraft", "last")
        assert d.result() == qt.QDialog.DialogCode.Accepted
        assert d.konfiguration.kraefte[0].kraft_N[0] == 55.0

    def test_eine_abgelehnte_tabelle_oeffnet_nichts(self, anwendung, monkeypatch):
        gemeldet = []
        monkeypatch.setattr(qt.QMessageBox, "warning", lambda *a: gemeldet.append(a[-1]))
        d = self._liste(self._mit_zone())
        i = self._nummer(d, "kraft")
        d.tabelle.item(i, 1).setText("")
        d.tabelle.selectRow(i)
        d._zeile_bearbeiten()
        assert gemeldet and d.wunsch is None and d.result() == 0

    def test_ohne_bauteil_im_bild_gibt_es_kein_fenster(self, anwendung):
        d = self._liste(self._mit_zone(), bearbeitbar=False)
        d.tabelle.selectRow(self._nummer(d, "kraft"))
        assert not d.knopf_bearbeiten.isEnabled()
        d._zeile_bearbeiten()
        assert d.wunsch is None and d.result() == 0


def test_nach_dem_fenster_geht_die_liste_wieder_auf(monkeypatch):
    from types import SimpleNamespace

    from voxwerk.ui.qt.fenster import Hauptfenster

    antworten = [("kraft", "last"), None]
    ablauf: list = []

    def liste():
        ablauf.append("liste")
        return antworten.pop(0)

    f = SimpleNamespace(
        _system=object(), _lastenliste=liste, _bearbeite_aus_liste=lambda *a: ablauf.append(a)
    )
    Hauptfenster._lasten_bearbeiten(f)
    assert ablauf == ["liste", ("kraft", "last"), "liste"]
