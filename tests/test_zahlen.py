# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Komma oder Punkt -- und warum das keine Kosmetik ist.

"1.234" heisst in Deutschland tausendzweihundertvierunddreissig und im
englischen Sprachraum eins Komma zwei drei vier. Wer eine Spannung von
"1.234 MPa" liest, liegt um den Faktor tausend daneben.

Der Nutzer hat eine **eigene Einstellung** dafuer verlangt, getrennt
von der Sprache -- jemand kann die Oberflaeche auf Englisch stellen und
trotzdem deutsche Zahlen lesen wollen.
"""

from __future__ import annotations

import pytest

from voxwerk.ui import zahlen
from voxwerk.ui.sprache import setze_sprache


@pytest.fixture(autouse=True)
def zuruecksetzen():
    """Jeder Test beginnt bei der Voreinstellung und auf Deutsch."""
    zahlen.setze_einstellung(zahlen.WIE_SPRACHE)
    setze_sprache("de")
    yield
    zahlen.setze_einstellung(zahlen.WIE_SPRACHE)
    setze_sprache("de")


class TestDieEinstellung:
    def test_voreingestellt_folgt_sie_der_sprache(self):
        assert zahlen.einstellung() == zahlen.WIE_SPRACHE
        assert zahlen.dezimal() == ","
        setze_sprache("en")
        assert zahlen.dezimal() == "."

    def test_sie_laesst_sich_gegen_die_sprache_stellen(self):
        """Englische Oberflaeche, deutsche Zahlen -- genau dafuer ist
        die Einstellung da."""
        setze_sprache("en")
        zahlen.setze_einstellung(zahlen.KOMMA)
        assert zahlen.dezimal() == ","
        assert zahlen.zahl(1234.56) == "1.234,56"

    def test_und_umgekehrt(self):
        zahlen.setze_einstellung(zahlen.PUNKT)
        assert zahlen.zahl(1234.56) == "1,234.56"

    def test_ein_unbekannter_wert_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Dezimaltrennzeichen"):
            zahlen.setze_einstellung(";")

    def test_jede_moeglichkeit_hat_einen_namen_fuers_menue(self):
        assert set(zahlen.NAMEN) == set(zahlen.TRENNER)


class TestDieBeidenZeichenVertauschenSichNicht:
    """Der naheliegende Fehler: erst alle Kommas zu Punkten, dann alle
    Punkte zu Kommas -- am Ende stehen ueberall Kommas."""

    def test_deutsch(self):
        assert zahlen.zahl(1234567.891, 3) == "1.234.567,891"

    def test_englisch(self):
        setze_sprache("en")
        assert zahlen.zahl(1234567.891, 3) == "1,234,567.891"

    def test_ohne_tausender_bleibt_nur_das_dezimalzeichen(self):
        assert zahlen.zahl(12.5, 1) == "12,5"


class TestDieForm:
    def test_die_stellen_werden_eingehalten(self):
        assert zahlen.zahl(2.5, 3) == "2,500"
        assert zahlen.zahl(2.5, 0) == "2"

    def test_eine_einheit_kommt_mit_abstand_dahinter(self):
        assert zahlen.zahl(1.24, 2, "g/cm^3") == "1,24 g/cm^3"

    def test_ohne_einheit_steht_kein_leerzeichen_am_ende(self):
        assert zahlen.zahl(1.24, 2) == "1,24"

    def test_ganze_zahlen_tragen_keinen_dezimalteil(self):
        assert zahlen.ganzzahl(46800) == "46.800"
        setze_sprache("en")
        assert zahlen.ganzzahl(46800) == "46,800"

    def test_auch_mit_einheit(self):
        assert zahlen.ganzzahl(46800, "Elemente") == "46.800 Elemente"

    def test_negative_zahlen_gehen_auch(self):
        assert zahlen.zahl(-100.0, 2, "N") == "-100,00 N"


class TestAuchProzentwerteFolgenDerEinstellung:
    """Der Bericht schrieb Prozentwerte immer mit Komma.

    `report.bericht._anteil` ersetzte den Punkt hart durch ein Komma und
    ging damit an der Einstellung vorbei, die es genau dafuer gibt. In
    einem englischen Bericht stand dann "+58,12 %" neben "22.48 N*mm" --
    derselbe Zahlendreher, vor dem die Einstellung schuetzen soll.
    """

    def test_mit_komma(self):
        from voxwerk.report.bericht import _anteil

        zahlen.setze_einstellung(zahlen.KOMMA)
        assert _anteil(0.5812) == "+58,12 %"

    def test_mit_punkt(self):
        from voxwerk.report.bericht import _anteil

        zahlen.setze_einstellung(zahlen.PUNKT)
        assert _anteil(0.5812) == "+58.12 %"

    def test_das_vorzeichen_bleibt_stehen(self):
        from voxwerk.report.bericht import _anteil

        zahlen.setze_einstellung(zahlen.PUNKT)
        assert _anteil(-0.0325) == "-3.25 %"
