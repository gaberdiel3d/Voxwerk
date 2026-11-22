# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Eingabelogik der Oberflaeche -- ohne Qt.

Konzept, "Oberflaeche": "**Gewichtsreduktion** als Schieber von 5 % bis 95 %
oder als Eingabe in Gramm oder Kilogramm. Ausgangsmasse (Entwurfsraum) und
Zielmasse stehen daneben und aendern sich sofort mit; eine Eingabe der
Zielmasse stellt den Prozentwert um." Und: "**Voxelgroesse** als Schieber
(kleiner heisst genauer)."

**Warum das hier und nicht im Fenster steht.** Alles, was gerechnet wird,
liegt in qt-freien Modulen; die Qt-Schicht haelt nur die Verdrahtung. Ein
Fenster laesst sich schlecht pruefen, eine Umrechnung gut -- und eine Engine,
die Qt zum Importieren braucht, waere auf einem Rechner ohne Bildschirm nicht
mehr zu rechnen.

**Die Falle, die diese Tests festhalten:** Die Reduktion bezieht sich auf den
**Entwurfsraum ohne die geschuetzten Bereiche**, die gedruckte Masse enthaelt
sie aber. Wer 60 Prozent einstellt, bekommt kein Bauteil mit 40 Prozent der
Ausgangsmasse, sobald es geschuetzte Zonen gibt. Deshalb weist das
Massenbild beide Zahlen aus.
"""

from __future__ import annotations

import pytest

from voxwerk.core.problem import (
    EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER,
    REDUKTION_MAX_PROZENT,
    REDUKTION_MIN_PROZENT,
    VOXELTEILER,
)
from voxwerk.ui.eingabe import (
    Massenbild,
    groesste_voxelgroesse_mm,
    massenbild,
    reduktion_aus_zielmasse,
)

# 100 g Entwurfsraum, 20 g geschuetzt -- in Tonnen, wie intern gerechnet wird.
ENTWURFSRAUM_T = 100e-6
GESCHUETZT_T = 20e-6


class TestMassenbild:
    def test_die_zielmasse_folgt_aus_der_reduktion(self):
        b = massenbild(ENTWURFSRAUM_T, GESCHUETZT_T, 60.0)
        assert isinstance(b, Massenbild)
        assert b.entwurfsraum_g == pytest.approx(100.0)
        assert b.ziel_entwurfsraum_g == pytest.approx(40.0)

    def test_das_bauteil_ist_schwerer_als_der_entwurfsraum_nach_der_reduktion(self):
        """Die geschuetzten Zonen bleiben stehen und werden mitgedruckt.

        Genau hier verrechnet sich ein Nutzer: 60 Prozent Reduktion ergeben
        nicht 40 Prozent der Ausgangsmasse, sondern 40 Prozent **plus** die
        geschuetzte Masse.
        """
        b = massenbild(ENTWURFSRAUM_T, GESCHUETZT_T, 60.0)
        assert b.geschuetzt_g == pytest.approx(20.0)
        assert b.bauteil_g == pytest.approx(60.0)
        assert b.bauteil_g > b.ziel_entwurfsraum_g

    def test_ohne_geschuetzte_zonen_fallen_beide_zusammen(self):
        b = massenbild(ENTWURFSRAUM_T, 0.0, 60.0)
        assert b.bauteil_g == pytest.approx(b.ziel_entwurfsraum_g)

    def test_die_reduktion_wird_unveraendert_durchgereicht(self):
        assert massenbild(ENTWURFSRAUM_T, 0.0, 42.5).reduktion_prozent == pytest.approx(42.5)

    @pytest.mark.parametrize("prozent", [4.9, 95.1, 0.0, 100.0, -5.0])
    def test_ausserhalb_von_5_bis_95_wird_abgelehnt(self, prozent):
        """Die Grenzen stehen in `core.problem` und werden nicht noch einmal
        hingeschrieben -- sonst laufen zwei Fassungen auseinander."""
        with pytest.raises(ValueError, match="Gewichtsreduktion"):
            massenbild(ENTWURFSRAUM_T, 0.0, prozent)

    @pytest.mark.parametrize("prozent", [REDUKTION_MIN_PROZENT, REDUKTION_MAX_PROZENT])
    def test_die_grenzen_selbst_sind_erlaubt(self, prozent):
        assert massenbild(ENTWURFSRAUM_T, 0.0, prozent).reduktion_prozent == prozent

    def test_eine_leere_aufgabe_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Entwurfsraum"):
            massenbild(0.0, GESCHUETZT_T, 60.0)

    def test_negative_geschuetzte_masse_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="geschützte"):
            massenbild(ENTWURFSRAUM_T, -1e-6, 60.0)


class TestReduktionAusZielmasse:
    """Der Rueckweg: Der Nutzer tippt die Zielmasse, der Schieber folgt."""

    def test_der_rueckweg_trifft_den_hinweg(self):
        b = massenbild(ENTWURFSRAUM_T, GESCHUETZT_T, 60.0)
        zurueck = reduktion_aus_zielmasse(b.ziel_entwurfsraum_g, b.entwurfsraum_g)
        assert zurueck == pytest.approx(60.0)

    def test_die_haelfte_sind_fuenfzig_prozent(self):
        assert reduktion_aus_zielmasse(50.0, 100.0) == pytest.approx(50.0)

    def test_eine_zielmasse_ueber_der_ausgangsmasse_wird_abgelehnt(self):
        """Mehr als da war, laesst sich nicht stehen lassen."""
        with pytest.raises(ValueError, match="größer"):
            reduktion_aus_zielmasse(120.0, 100.0)

    def test_eine_zielmasse_von_null_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="positiv"):
            reduktion_aus_zielmasse(0.0, 100.0)

    def test_eine_zu_kleine_reduktion_wird_abgelehnt(self):
        """97 g von 100 g waeren 3 Prozent -- unter der Grenze des Konzepts."""
        with pytest.raises(ValueError, match="Gewichtsreduktion"):
            reduktion_aus_zielmasse(97.0, 100.0)

    def test_eine_zu_grosse_reduktion_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Gewichtsreduktion"):
            reduktion_aus_zielmasse(2.0, 100.0)


class TestGroessteVoxelgroesse:
    """Die empfohlene obere Grenze der Voxelkante ist ausrechenbar, die untere nicht.

    Empfohlen sind 4 Voxel je Mindestdurchmesser (`EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER`,
    gemessen, je ein Lauf, [A]); die Rechenuntergrenze bleibt 3 Voxel (`VOXELTEILER`). Nach
    unten gibt das Konzept nichts her -- kleiner heisst nur genauer und teurer. Was es kostet,
    sagt die Schaetzung des Planers; der Schieber sperrt dort nichts.
    """

    def test_ein_viertel_des_kleinsten_durchmessers(self):
        assert groesste_voxelgroesse_mm(3.0) == pytest.approx(0.75)
        assert groesste_voxelgroesse_mm(1.8) == pytest.approx(0.45)

    def test_die_empfehlung_steht_an_einer_stelle(self):
        assert groesste_voxelgroesse_mm(6.0) == pytest.approx(
            6.0 / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER
        )

    def test_die_empfehlung_liegt_unter_der_rechenuntergrenze(self):
        """Wer der Empfehlung folgt, bekommt nie den Rechenhinweis: d/4 < d/3."""
        assert groesste_voxelgroesse_mm(6.0) < 6.0 / VOXELTEILER

    @pytest.mark.parametrize("d_min", [0.0, -1.0, float("inf"), float("nan")])
    def test_ein_unbrauchbarer_durchmesser_wird_abgelehnt(self, d_min):
        with pytest.raises(ValueError, match="Durchmesser"):
            groesste_voxelgroesse_mm(d_min)


class TestDieWarnungKommtAusDerKonfiguration:
    """Ueber der Grenze sperrt nichts -- es warnt, und zwar mit demselben Satz.

    Das Konzept fuehrt die Voxelregel als **Warnung**, nicht als Abbruch
    (`config/lesen.py`). Die Oberflaeche darf daraus keinen eigenen Text
    machen: Dann saehe der Nutzer im Dialog etwas anderes als im Bericht.

    Drei Bereiche: ueber d/3 bindet die Rechenuntergrenze ("löst erst"), zwischen d/4 und
    d/3 bindet die Druckbarkeit, aber knapp ("umfasst nur"), ab der Empfehlung d/4 kein
    Hinweis.
    """

    @staticmethod
    def _drucker():
        from voxwerk.config.lesen import DruckerVorgaben

        return DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        )

    def test_derselbe_satz_wie_in_der_konfiguration(self):
        from voxwerk.config.lesen import vorgabenwarnungen

        zu_grob = (3.0 / VOXELTEILER) * 1.5
        hinweise = vorgabenwarnungen(self._drucker(), zu_grob, ())
        assert any("Druckbarkeit" in h and "löst erst" in h for h in hinweise)

    def test_auf_der_rechenuntergrenze_keine_rechenwarnung_nur_der_knappheitshinweis(self):
        """Bei genau d/3 bindet die Druckbarkeit: kein "löst erst", aber 3 < 4 Voxel."""
        from voxwerk.config.lesen import vorgabenwarnungen

        hinweise = vorgabenwarnungen(self._drucker(), 3.0 / VOXELTEILER, ())
        assert not any("Druckbarkeit" in h for h in hinweise)
        assert sum("umfasst nur" in h for h in hinweise) == 1

    def test_auf_der_empfehlung_kein_hinweis_zur_voxelkante(self):
        """Bei genau d/4 (die Empfehlung) weder Rechen- noch Knappheitshinweis."""
        from voxwerk.config.lesen import vorgabenwarnungen

        hinweise = vorgabenwarnungen(self._drucker(), groesste_voxelgroesse_mm(3.0), ())
        assert not any("Druckbarkeit" in h for h in hinweise)
        assert not any("umfasst nur" in h for h in hinweise)
