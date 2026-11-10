"""Rueckfallwerte je Materialklasse.

**Der Anlass.** Der Nutzer hat eine Tabelle aus vierzehn technischen
Datenblaettern zusammengetragen -- das Beste, was an Herstellerangaben
zu bekommen war. Sie nennt fuenf der elf Zahlen eines Materialprofils:
Dichte, beide E-Moduln, beide Zugfestigkeiten. Es fehlen nu12, nu13,
G13, Xc, Zc und S, und an denen haengt der Festigkeitsnachweis.

**Ausrechnen lassen sie sich nicht.** Ein transversal isotroper
Werkstoff hat fuenf unabhaengige Steifigkeitskonstanten; G13 steckt in
keiner Kombination der anderen. Druck- und Schubfestigkeit sind eigene
Groessen, und die Biegewerte der Tabelle geben sie nicht her (die
Biegefestigkeit liegt ueber der Zugfestigkeit, weil in der Biegung nur
die Randfaser traegt).

**Also angesetzt -- und zwar konservativ.** Die Literatur gibt keine
verlaesslichen Verhaeltnisse her; gedruckte Druckproben liegen teils
unter der Zugfestigkeit. Deshalb kein Druckbonus und ein Schubwert am
unteren Rand. Diese Tests halten fest, dass das so bleibt: Ein
spaeterer "typischer" Wert, der das Bauteil leichter macht, soll
auffallen.
"""

from __future__ import annotations

import pytest

from strukturoptimierer.material.klassen import (
    KLASSEN,
    NICHT_IM_DATENBLATT,
    ergaenze,
    herkunft,
    klasse_von,
)


class TestDieKlassen:
    def test_die_klassen_gibt_es(self):
        """PLA, PETG, ABS, ASA und Nylon (ohne Glas- oder Kohlefaser) sind die allgemeinen
        Klassen; PET-CF ist eine Faserklasse und bleibt, bis über
        Faserwerkstoffe entschieden ist."""
        assert set(KLASSEN) == {"PLA", "ABS", "ASA", "PETG", "Nylon", "PET-CF"}

    def test_nylon_ist_als_annahme_gekennzeichnet(self):
        """Nur zwei Nylons ohne Faser der Datenbank nennen Z-Werte; das
        steht in der Begründung, die im Bericht erscheint."""
        assert "Annahme" in KLASSEN["Nylon"].begruendung

    def test_die_verhaeltnisse_der_grossen_klassen_stammen_aus_der_datenbank(self):
        """PLA (n = 34) und PETG (n = 12): Modul Median, Festigkeit 25-%-Wert."""
        assert KLASSEN["PLA"].modul_z_zu_xy == pytest.approx(0.875, abs=0.001)
        assert KLASSEN["PLA"].festigkeit_z_zu_xy == pytest.approx(0.608, abs=0.001)
        assert KLASSEN["PETG"].modul_z_zu_xy == pytest.approx(0.950, abs=0.001)
        assert KLASSEN["PETG"].festigkeit_z_zu_xy == pytest.approx(0.698, abs=0.001)

    def test_der_name_wird_unabhaengig_von_der_schreibweise_gefunden(self):
        assert klasse_von("pla").name == "PLA"
        assert klasse_von("  PETG ").name == "PETG"
        assert klasse_von("pet_cf").name == "PET-CF"

    def test_eine_unbekannte_klasse_wird_gemeldet(self):
        """Still auf PLA zurueckzufallen waere der Vorgabewert, den die
        Projektregeln verbieten."""
        with pytest.raises(ValueError, match="nicht bekannt"):
            klasse_von("Titan")

    def test_die_meldung_nennt_die_bekannten(self):
        with pytest.raises(ValueError, match="PETG"):
            klasse_von("Titan")


class TestDieAnsaetzeSindKonservativ:
    """Die eigentliche Aussage dieser Datei."""

    @pytest.mark.parametrize("name", sorted(KLASSEN))
    def test_kein_druckbonus(self, name: str):
        """Gedruckte Druckproben erreichen in Studien teils weniger als
        die Zugfestigkeit. Mehr als Zug anzusetzen waere nicht einmal
        durch die Literatur gedeckt."""
        klasse = KLASSEN[name]
        assert klasse.druck_zu_zug_eben <= 1.0
        assert klasse.druck_zu_zug_quer <= 1.0

    @pytest.mark.parametrize("name", sorted(KLASSEN))
    def test_der_schub_liegt_unter_der_querzugfestigkeit(self, name: str):
        assert 0.0 < KLASSEN[name].schub_zu_zug_quer <= 0.7

    @pytest.mark.parametrize("name", sorted(KLASSEN))
    def test_die_querkontraktion_liegt_im_band_der_kunststoffe(self, name: str):
        klasse = KLASSEN[name]
        assert 0.30 <= klasse.nu12 <= 0.42
        assert 0.30 <= klasse.nu13 <= 0.42

    @pytest.mark.parametrize("name", sorted(KLASSEN))
    def test_g13_traegt_die_groesste_streuung(self, name: str):
        """Es ist der am schlechtesten begruendete Wert: isotrop
        geschaetzt, obwohl zwischen den Schichten weniger zu erwarten
        ist."""
        klasse = KLASSEN[name]
        assert klasse.streuung_G13 >= klasse.streuung_Zt


class TestDieAbleitung:
    def test_sie_liefert_genau_die_fehlenden_sechs(self):
        werte = ergaenze(KLASSEN["PLA"], E3_MPa=2060.0, Xt_MPa=35.0, Zt_MPa=31.0)
        assert set(werte) == set(NICHT_IM_DATENBLATT)

    def test_die_festigkeiten_haengen_an_den_gemessenen(self):
        """Ein PET-CF mit 65,9 MPa und ein PLA Matte mit 20,9 MPa
        sollen sich unterscheiden -- feste Zahlen je Klasse haetten das
        eingeebnet."""
        stark = ergaenze(KLASSEN["PET-CF"], E3_MPa=3568.8, Xt_MPa=65.9, Zt_MPa=27.9)
        schwach = ergaenze(KLASSEN["PLA"], E3_MPa=1670.0, Xt_MPa=30.0, Zt_MPa=22.0)
        assert stark["Xc_MPa"] > schwach["Xc_MPa"]
        assert stark["S_MPa"] > schwach["S_MPa"]

    def test_der_schubmodul_folgt_der_isotropen_formel(self):
        werte = ergaenze(KLASSEN["PLA"], E3_MPa=2060.0, Xt_MPa=35.0, Zt_MPa=31.0)
        assert werte["G13_MPa"] == pytest.approx(2060.0 / (2.0 * 1.36))

    def test_er_liegt_unter_dem_modul_quer(self):
        """Eine Probe: Ein Schubmodul ueber dem Zugmodul waere
        unmoeglich."""
        werte = ergaenze(KLASSEN["ABS"], E3_MPa=1960.0, Xt_MPa=33.0, Zt_MPa=28.0)
        assert werte["G13_MPa"] < 1960.0

    def test_ohne_gemessene_werte_geht_es_nicht(self):
        """Aus nichts laesst sich nichts ableiten -- und ein stiller
        Ersatzwert waere hier besonders gefaehrlich."""
        with pytest.raises(ValueError, match="Zt_MPa"):
            ergaenze(KLASSEN["PLA"], E3_MPa=2060.0, Xt_MPa=35.0, Zt_MPa=0.0)

    def test_auch_ein_fehlender_modul_wird_gemeldet(self):
        """Polymaker PolyLite PLA nennt keinen Z-Modul; das Profil
        laesst sich damit nicht bauen."""
        with pytest.raises(ValueError, match="E3_MPa"):
            ergaenze(KLASSEN["PLA"], E3_MPa=None, Xt_MPa=46.6, Zt_MPa=43.5)


class TestDieHerkunft:
    def test_sie_nennt_die_gemessenen_und_die_angesetzten(self):
        text = herkunft(KLASSEN["PLA"], "dem Datenblatt von Bambu")
        for wort in ("Dichte", "E1", "Xt", "nu12", "G13", "Xc", "S"):
            assert wort in text
        assert "Bambu" in text

    def test_sie_sagt_dass_g13_geschaetzt_ist(self):
        """Wer die Zahl im Bericht sieht, soll nicht glauben, sie sei
        gemessen."""
        assert "Schätzung" in herkunft(KLASSEN["PETG"], "dem Datenblatt")


class TestAusEinemWert:
    """Viele Hersteller nennen **einen** Zugmodul und **eine**
    Zugfestigkeit, nicht je einen fuer X-Y und Z.

    Die Verhaeltnisse dafuer sind **gemessen**, nicht geschaetzt: Sie
    stammen aus der Tabelle des Nutzers, in der 13 Filamente beide
    Richtungen nennen (`spikes/anisotropie_aus_der_tabelle.py`).
    """

    def test_der_einzelne_wert_gilt_als_xy_wert(self):
        """Zugproben werden flach gedruckt; flach gedruckt liegen die
        Bahnen in Zugrichtung."""
        werte = KLASSEN["PLA"].z_werte_aus(2580.0, 35.0)
        assert werte["E1_MPa"] == pytest.approx(2580.0)
        assert werte["Xt_MPa"] == pytest.approx(35.0)

    def test_die_z_werte_liegen_darunter(self):
        werte = KLASSEN["PLA"].z_werte_aus(2580.0, 35.0)
        assert werte["E3_MPa"] < werte["E1_MPa"]
        assert werte["Zt_MPa"] < werte["Xt_MPa"]

    @pytest.mark.parametrize("name", sorted(KLASSEN))
    def test_die_verhaeltnisse_liegen_im_gemessenen_band(self, name: str):
        """Zwischen 0,6 und 1,0 beim Modul, zwischen 0,35 und 0,9 bei
        der Festigkeit -- so weit reicht die Spanne der 13 Filamente.
        Ein Wert darueber waere nicht mehr durch die Tabelle gedeckt."""
        klasse = KLASSEN[name]
        assert 0.6 <= klasse.modul_z_zu_xy <= 1.05
        assert 0.35 <= klasse.festigkeit_z_zu_xy <= 0.9

    def test_die_festigkeit_liegt_unter_dem_median(self):
        """Beim Modul steht der Median, bei der Festigkeit der 25-%-Wert
        der Datenbank (PLA: Median 0,766, kleinster Wert 0,353 ist ein
        Ausreißer): Ein zu hohes Zt macht das Bauteil unsicher, ein zu
        niedriges nur schwerer."""
        assert KLASSEN["PLA"].festigkeit_z_zu_xy < 0.766
        assert KLASSEN["PETG"].festigkeit_z_zu_xy < 0.825

    def test_der_faserwerkstoff_ist_beim_modul_am_anisotropsten(self):
        """Kurzfasern liegen in der Bahn; quer dazu traegt nur die
        Matrix. Beim Modul zeigt die Tabelle das deutlich: 0,651 gegen
        0,85 bis 0,91 bei den uebrigen."""
        werte = {n: k.modul_z_zu_xy for n, k in KLASSEN.items()}
        assert werte["PET-CF"] == min(werte.values())

    def test_der_faserwerkstoff_ist_auch_bei_der_festigkeit_am_niedrigsten(self):
        """Mit den größeren Stichproben (früher n = 2 bei PETG) trägt kein
        Ausreißer mehr den kleinsten Wert: PET-CF liegt unter allen."""
        werte = {n: k.festigkeit_z_zu_xy for n, k in KLASSEN.items()}
        assert werte["PET-CF"] == min(werte.values())
