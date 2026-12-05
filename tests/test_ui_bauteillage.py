# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bauteillage im Fenster: vorgegebener Name, Farbe im Menü, Raster im Bild (23.11.2026).

Der Nutzer: Statt "gelbe_flaeche" soll "Bauteillage 1, 2, 3 ..." stehen, jede Lage in eigener Farbe,
und die Seite soll sich im Bild besser erkennen lassen (Raster auf der Fläche).
"""

from __future__ import annotations

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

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


@pytest.fixture
def fenster2(fenster):
    """Das Fenster mit einer zweiten und dritten Lage (die Beispieldatei hat nur eine)."""
    from voxwerk.ui.klick import bettflaeche_aus_klick

    for i, normale in enumerate(((0.0, 0.0, -1.0), (-1.0, 0.0, 0.0)), start=2):
        flaeche = bettflaeche_aus_klick(
            fenster.aufbau.system, (0.0, 0.0, 0.0), normale, name=f"Bauteillage {i}"
        )
        fenster._neue.append(("bettflaeche", flaeche, None, None))
    fenster._lage_menue_auffrischen()
    fenster._zeige_modell()
    return fenster


def _lagenamen(fenster) -> list[str]:
    return [fenster._lage.itemText(i) for i in range(fenster._lage.count())]


def _bettaktoren(fenster) -> set[str]:
    return {str(n) for n in fenster.ansicht.renderer.actors if str(n).startswith("bettflaeche_")}


class TestVorgegebenerName:
    def test_die_neue_bettflaeche_bekommt_den_naechsten_freien_namen(self, fenster) -> None:
        from voxwerk.ui.ausrichtung import naechster_name

        namen = [f.name for f in fenster.aktuelle_konfiguration().bettflaechen]
        assert fenster._vorgegebener_lagename() == naechster_name(namen)
        assert fenster._vorgegebener_lagename() == "Bauteillage 1"

    def test_eine_vorgemerkte_lage_zaehlt_mit(self, fenster) -> None:
        from voxwerk.ui.klick import bettflaeche_aus_klick

        flaeche = bettflaeche_aus_klick(
            fenster.aufbau.system, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), name="Bauteillage 1"
        )
        fenster._neue.append(("bettflaeche", flaeche, None, None))
        assert fenster._vorgegebener_lagename() == "Bauteillage 2"


class TestMenue:
    def test_eine_neu_markierte_lage_steht_sofort_im_menue(self, fenster) -> None:
        """Vorher erst nach "Übernehmen": Dann ließ sich die neue Lage nicht wählen und nicht
        vergleichen (Nutzer, 23.11.2026)."""
        from voxwerk.ui.klick import bettflaeche_aus_klick

        assert fenster._lage.count() == 1
        flaeche = bettflaeche_aus_klick(
            fenster.aufbau.system, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), name="Bauteillage 1"
        )
        fenster._neue.append(("bettflaeche", flaeche, None, None))
        fenster._lage_menue_auffrischen()
        assert fenster._lage.count() == 2
        assert "Bauteillage 1" in [fenster._lage.itemText(i) for i in range(2)]

    def test_die_gewaehlte_lage_bleibt_gewaehlt(self, fenster) -> None:
        from voxwerk.ui.klick import bettflaeche_aus_klick

        vorher = fenster._gewaehlte_lage()
        flaeche = bettflaeche_aus_klick(
            fenster.aufbau.system, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), name="Bauteillage 1"
        )
        fenster._neue.append(("bettflaeche", flaeche, None, None))
        fenster._lage_menue_auffrischen()
        assert fenster._gewaehlte_lage() == vorher


class TestFarbeImMenue:
    def test_jeder_eintrag_hat_eine_eigene_farbe_als_symbol(self, fenster2) -> None:
        from voxwerk.ui.ausrichtung import farbe_der_lage

        fenster = fenster2
        assert fenster._lage.count() == 3
        for i in range(fenster._lage.count()):
            bild = fenster._lage.itemIcon(i).pixmap(16, 16).toImage()
            gezeigt = bild.pixelColor(8, 8).name()
            assert gezeigt == farbe_der_lage(i), (i, gezeigt)

    def test_die_farben_sind_verschieden(self, fenster2) -> None:
        fenster = fenster2
        farben = {
            fenster._lage.itemIcon(i).pixmap(16, 16).toImage().pixelColor(8, 8).name()
            for i in range(fenster._lage.count())
        }
        assert len(farben) == fenster._lage.count()


class TestRasterImBild:
    def test_jede_lage_hat_ihre_flaeche_mit_raster_im_bild(self, fenster2) -> None:
        fenster = fenster2
        namen = _lagenamen(fenster)
        aktoren = _bettaktoren(fenster)
        for name in namen:
            assert f"bettflaeche_{name}" in aktoren, name
            assert f"bettflaeche_raster_{name}" in aktoren, name

    def test_jede_lage_hat_im_bild_ihre_farbe(self, fenster2) -> None:
        from voxwerk.ui.ausrichtung import farbe_der_lage

        fenster = fenster2
        for i, name in enumerate(_lagenamen(fenster)):
            aktor = fenster.ansicht.renderer.actors[f"bettflaeche_{name}"]
            rgb = [round(255 * c) for c in aktor.prop.color.float_rgb]
            erwartet = [int(farbe_der_lage(i)[j : j + 2], 16) for j in (1, 3, 5)]
            assert rgb == erwartet, (name, rgb, erwartet)

    def test_die_flaechen_nehmen_dem_bauteil_keinen_klick_weg(self, fenster2) -> None:
        fenster = fenster2
        for n in _bettaktoren(fenster):
            assert not fenster.ansicht.renderer.actors[n].GetPickable(), n

    def test_neu_zeichnen_haeuft_nichts_an(self, fenster2) -> None:
        fenster = fenster2
        erst = _bettaktoren(fenster)
        fenster._zeige_modell()
        assert _bettaktoren(fenster) == erst

    def test_eine_geloeschte_lage_verschwindet_aus_dem_bild(self, fenster2) -> None:
        from dataclasses import replace

        fenster = fenster2
        erste = fenster.konfiguration.bettflaechen[0].name
        assert f"bettflaeche_{erste}" in _bettaktoren(fenster)
        fenster.konfiguration = replace(
            fenster.konfiguration, bettflaechen=fenster.konfiguration.bettflaechen[1:]
        )
        fenster._neue.clear()
        fenster._zeige_modell()
        assert f"bettflaeche_{erste}" not in _bettaktoren(fenster)

    def test_die_gewaehlte_lage_ist_staerker_gezeichnet(self, fenster2) -> None:
        fenster = fenster2
        gewaehlt = fenster._gewaehlte_lage()
        andere = [n for n in _lagenamen(fenster) if n != gewaehlt]
        a = fenster.ansicht.renderer.actors
        assert (
            a[f"bettflaeche_{gewaehlt}"].prop.opacity > a[f"bettflaeche_{andere[0]}"].prop.opacity
        )


class _GewaehlterDialog:
    """Ersatz für den Ausrichtungsdialog: rechnet nicht, gibt die vorgegebene Wahl zurück."""

    wahl: str | None = None

    def __init__(self, _konfiguration, _eltern=None, _laenge=None) -> None:
        pass

    def starte(self) -> None:
        pass

    def exec(self):
        if self.wahl is None:
            return qt.QDialog.DialogCode.Rejected
        return qt.QDialog.DialogCode.Accepted

    def gewaehlt(self):
        return self.wahl


class TestNachDerWahlNurDieseLage:
    """Nutzer, 27.11.2026: Sobald man nach der Berechnung eine Lage wählt, sollen die anderen
    gelöscht werden."""

    def _waehle(self, fenster, monkeypatch, name):
        from voxwerk.ui.qt import fenster as modul

        _GewaehlterDialog.wahl = name
        monkeypatch.setattr(modul, "AusrichtungsDialog", _GewaehlterDialog)
        monkeypatch.setattr(modul, "kurzrechnung_geht_nicht", lambda _k: None)
        fenster._lage_empfehlen()

    def test_nur_die_gewaehlte_bleibt(self, fenster2, monkeypatch) -> None:
        self._waehle(fenster2, monkeypatch, "Bauteillage 2")
        k = fenster2.aktuelle_konfiguration()
        assert [b.name for b in k.bettflaechen] == ["Bauteillage 2"]
        assert k.richtung_wahl == "Bauteillage 2"
        assert _lagenamen(fenster2) == ["Bauteillage 2"]

    def test_auch_eine_lage_aus_der_datei_kann_bleiben(self, fenster2, monkeypatch) -> None:
        self._waehle(fenster2, monkeypatch, "gelbe_flaeche")
        k = fenster2.aktuelle_konfiguration()
        assert [b.name for b in k.bettflaechen] == ["gelbe_flaeche"]
        assert _lagenamen(fenster2) == ["gelbe_flaeche"]

    def test_die_geloeschten_verschwinden_aus_dem_bild(self, fenster2, monkeypatch) -> None:
        self._waehle(fenster2, monkeypatch, "Bauteillage 3")
        aktoren = _bettaktoren(fenster2)
        assert "bettflaeche_Bauteillage 3" in aktoren
        assert all("Bauteillage 3" in n for n in aktoren), aktoren

    def test_ohne_wahl_bleibt_alles(self, fenster2, monkeypatch) -> None:
        vorher = [b.name for b in fenster2.aktuelle_konfiguration().bettflaechen]
        self._waehle(fenster2, monkeypatch, None)
        assert [b.name for b in fenster2.aktuelle_konfiguration().bettflaechen] == vorher
