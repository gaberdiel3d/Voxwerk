# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Farbskala als eigenes Qt-Element (Spannungsansichten).

Hintergrund (09.11.2026): Die Tiefenschattierung gab der Schrift der VTK-Skala einen Schatten;
eine zweite Renderebene ließ die Skala verschwinden. Qt zeichnet sie jetzt neben dem 3D-Bild.
"""

from __future__ import annotations

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("matplotlib")

from voxwerk.ui.qt.farbskala import (  # noqa: E402
    BREITE_PX,
    Farbskala,
    beschriftung,
    farbe_bei,
)


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


class TestBeschriftung:
    """Mit Dezimalpunkt eingestellt; das Komma prüft `test_dezimalzeichen_anzeige.py` (B37)."""

    @pytest.fixture(autouse=True)
    def _punkt(self):
        from voxwerk.ui import zahlen

        alt = zahlen.einstellung()
        zahlen.setze_einstellung(zahlen.PUNKT)
        yield
        zahlen.setze_einstellung(alt)

    def test_eine_nachkommastelle_bei_grossen_hoechstwerten(self) -> None:
        assert beschriftung(0.3, 1.6) == "0.3"
        assert beschriftung(1.6, 1.6) == "1.6"

    def test_zwei_nachkommastellen_unter_eins(self) -> None:
        assert beschriftung(0.25, 0.5) == "0.25"


class TestFarbe:
    def test_unten_dunkelblau_oben_dunkelrot(self) -> None:
        unten, oben = farbe_bei(0.0), farbe_bei(1.0)
        assert unten.blue() > unten.red()
        assert oben.red() > oben.blue()

    def test_werte_ausserhalb_werden_begrenzt(self) -> None:
        assert farbe_bei(-1.0).rgb() == farbe_bei(0.0).rgb()
        assert farbe_bei(2.0).rgb() == farbe_bei(1.0).rgb()


class TestElement:
    def test_anfangs_unsichtbar(self, anwendung) -> None:
        assert Farbskala().isHidden()

    def test_feste_breite(self, anwendung) -> None:
        assert Farbskala().width() == BREITE_PX

    def test_setze_merkt_sich_hoechstwert_und_titel(self, anwendung) -> None:
        s = Farbskala()
        s.setze(1.6, "von Mises [MPa]")
        assert s.maximum == 1.6 and s.titel == "von Mises [MPa]"

    def test_gezeichnet_ist_oben_rot_und_unten_blau(self, anwendung) -> None:
        s = Farbskala()
        s.resize(BREITE_PX, 400)
        s.setze(1.6, "von Mises [MPa]")
        bild = s.grab().toImage()
        x = 8 + 9  # Mitte des Balkens
        oben = bild.pixelColor(x, 48)
        unten = bild.pixelColor(x, bild.height() - 24)
        assert oben.red() > oben.blue()
        assert unten.blue() > unten.red()

    def test_die_beschriftung_wird_gezeichnet(self, anwendung) -> None:
        """Rechts vom Balken stehen dunkle Pixel (die Zahlen), sonst nur Hintergrund."""
        s = Farbskala()
        s.resize(BREITE_PX, 400)
        s.setze(1.6, "von Mises [MPa]")
        bild = s.grab().toImage()
        dunkel = 0
        for y in range(bild.height()):
            for x in range(34, BREITE_PX):
                if bild.pixelColor(x, y).lightness() < 100:
                    dunkel += 1
        assert dunkel > 30


class TestBreiteUndTitel:
    """Audit Paket C, Punkt 8 (05.12.2026): Werte ab 1000 und ein zweizeiliger Titel wurden
    abgeschnitten; die Breite war fest 96 px."""

    def test_grosse_werte_machen_die_skala_breiter(self, anwendung) -> None:
        from voxwerk.ui.qt.farbskala import BREITE_PX, Farbskala

        skala = Farbskala()
        skala.setze(10.0, "x")
        schmal = skala.width()
        skala.setze(123456.0, "x")
        assert schmal == BREITE_PX
        assert skala.width() > schmal

    def test_der_titel_bekommt_seine_hoehe(self, anwendung) -> None:
        from PySide6 import QtGui

        from voxwerk.ui.qt.farbskala import Farbskala

        skala = Farbskala()
        skala.setze(10.0, "von Mises [MPa] (Tetraedernetz)\nSpitze 42,3")
        zeile = QtGui.QFontMetrics(skala.font()).height()
        assert skala.titelhoehe() > 2 * zeile
