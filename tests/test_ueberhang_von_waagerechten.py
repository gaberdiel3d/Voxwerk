# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Überhangwinkel wird von der Waagerechten angezeigt (Nutzer, 05.12.2026).

Bambu Studio, OrcaSlicer und PrusaSlicer messen den Schwellwinkel für Stützen von der
Waagerechten; diese Slicer sind die verbreiteten, also zeigt Voxwerk den Winkel ebenso.
Intern und in den Dateien bleibt er von der Senkrechten (Konzept), damit alte Projekte
unverändert gelten: Anzeige = 90 Grad - intern. Anzeige 0 Grad heißt: kein Filter.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from voxwerk.manufacturing.ueberhang import anzeigewinkel, winkelhinweis


class TestUmrechnung:
    @pytest.mark.parametrize(
        ("intern", "anzeige"), [(60.0, 30.0), (45.0, 45.0), (0.0, 90.0), (90.0, 0.0)]
    )
    def test_anzeige_ist_der_gegenwinkel(self, intern, anzeige):
        assert anzeigewinkel(intern) == pytest.approx(anzeige)

    @pytest.mark.parametrize("w", [0.0, 12.5, 45.0, 63.4, 90.0])
    def test_hin_und_zurueck_ergibt_denselben_wert(self, w):
        assert anzeigewinkel(anzeigewinkel(w)) == pytest.approx(w)


class TestHinweis:
    def test_der_hinweis_nennt_die_werte_von_der_waagerechten(self):
        # intern 30 Grad = Anzeige 60; wirksam intern axial 26,6 / diagonal 19,5
        text = winkelhinweis(30.0)
        assert "60 Grad" in text and "Waagerechten" in text
        assert "axial 63.4 Grad" in text and "diagonal 70.5 Grad" in text
        assert "Stützbereich: 2" in text


class TestPruefansicht:
    def test_der_winkel_steht_von_der_waagerechten_da(self):
        from test_ui_pruefansicht import aufgabe

        from voxwerk.ui.pruefansicht import pruefansicht

        a = aufgabe()
        a = replace(a, drucker=replace(a.drucker, ueberhangwinkel_grad=60.0))
        zeilen = {z.name: z for ab in pruefansicht(a).abschnitte for z in ab.zeilen}
        assert zeilen["Überhangwinkel"].wert.startswith("30 ")
        assert "Waagerechten" in zeilen["Überhangwinkel"].anmerkung
        # intern 60 Grad: Steigung 5/3, axial 59,0 intern = 31,0 von der Waagerechten
        assert zeilen["Wirksamer Überhangwinkel"].wert.startswith("axial 31.0, diagonal 35.3")


class TestBibliothek:
    def test_die_abweichung_steht_von_der_waagerechten_da(self):
        from voxwerk.config.bibliothek import vergleiche_maschine
        from voxwerk.core import DruckerVorgaben

        a = DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=60.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        )
        b = replace(a, ueberhangwinkel_grad=45.0)
        (abw,) = vergleiche_maschine(a, b)
        assert (abw.projekt, abw.bibliothek) == ("30", "45")
