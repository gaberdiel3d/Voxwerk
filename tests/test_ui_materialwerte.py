# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Werte eines Materialprofils als Eingabemaske.

Konzept, "Oberflaeche": Material und Druckerprofil sind Dropdowns mit
gespeicherten Profilen, "**deren Werte sich ueberschreiben lassen** (beim
Material auch der Sicherheitsfaktor)". Im Fenster stand bisher nur der
Sicherheitsfaktor; E1, E3, die Festigkeiten, die Dichte, die Streuung,
die Datenqualitaet und das Probenprofil waren **gar nicht zu sehen**.

**Was diese Tests festhalten:**

* Der Rundweg Profil -> Maske -> Profil verliert nichts. Eine
  Eingabemaske, die beim Oeffnen und Schliessen den Wert veraendert,
  waere schlimmer als keine.
* Die Umrechnung in lesbare Einheiten (Dichte in g/cm^3, Streuung in
  Prozent) stimmt in beide Richtungen.
* Die Maske fuehrt **jeden** Wert des Profils. Ein neuer Wert in
  `Werkstoffprofil`, der hier vergessen wird, laesst sich sonst im
  Dialog nicht aendern und faellt niemandem auf.
* Fehlt ein Wert, gibt es eine Meldung und keinen stillen Vorgabewert.
"""

from __future__ import annotations

from dataclasses import fields

import pytest

from voxwerk.material.profil import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)
from voxwerk.ui.materialwerte import (
    DATENQUALITAET,
    FELDER,
    OHNE_EINHEIT,
    profil_aus_werten,
    weicht_ab,
    werte_aus_profil,
)

PLA = Werkstoffprofil(
    name="pla_basic",
    steifigkeit=OrthotropeKennwerte(
        E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
    ),
    festigkeit=Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0),
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
    streuung=Streuung(Zt=0.15, S=0.2, G13=0.1),
    datenqualitaet=2,
    probenprofil="0,2 mm, 100 % Fuellung",
)


class TestDerRundweg:
    def test_profil_maske_profil_verliert_nichts(self):
        zurueck = profil_aus_werten(PLA, werte_aus_profil(PLA))
        assert zurueck == PLA

    def test_auch_der_name_bleibt(self):
        """Ohne uebergebenen Namen bleibt der der Vorlage -- ein anderer
        Name ist ein anderes Profil, das entscheidet nicht die Maske."""
        assert profil_aus_werten(PLA, werte_aus_profil(PLA)).name == "pla_basic"

    def test_ein_neuer_name_kommt_durch(self):
        neu = profil_aus_werten(PLA, werte_aus_profil(PLA), name="pla_gemessen")
        assert neu.name == "pla_gemessen"
        assert neu.steifigkeit == PLA.steifigkeit

    def test_rundungsrauschen_der_anzeige_veraendert_nichts(self):
        """Audit B38 (05.12.2026): Kommt eine Zahl aus dem Feld ein ULP neben der angezeigten
        zurück, ist das keine Änderung; vorher wurde dann neu umgerechnet und gemeldet."""
        import math

        werte = werte_aus_profil(PLA)
        werte = {
            k: (math.nextafter(v, math.inf) if isinstance(v, float) and v else v)
            for k, v in werte.items()
        }
        assert weicht_ab(PLA, profil_aus_werten(PLA, werte)) is False


class TestEinheitenFuerMenschen:
    def test_die_dichte_steht_in_g_pro_kubikzentimeter(self):
        """1,24e-9 t/mm^3 will niemand in ein Feld tippen."""
        assert werte_aus_profil(PLA)["dichte_g_cm3"] == pytest.approx(1.24)

    def test_und_kommt_als_t_pro_kubikmillimeter_zurueck(self):
        werte = werte_aus_profil(PLA)
        werte["dichte_g_cm3"] = 1.04
        assert profil_aus_werten(PLA, werte).dichte_t_mm3 == pytest.approx(1.04e-9)

    def test_die_streuung_steht_in_prozent(self):
        assert werte_aus_profil(PLA)["streuung_Zt"] == pytest.approx(15.0)

    def test_und_kommt_als_anteil_zurueck(self):
        werte = werte_aus_profil(PLA)
        werte["streuung_S"] = 25.0
        assert profil_aus_werten(PLA, werte).streuung.S == pytest.approx(0.25)


class TestDieMaskeIstVollstaendig:
    def test_jeder_wert_des_profils_kommt_vor(self):
        """Ein Wert, den die Maske nicht fuehrt, laesst sich im Dialog
        nicht aendern -- und das faellt niemandem auf."""
        gefuehrt = {f.schluessel for f in FELDER}
        # Die drei stehen nicht als Zahlenfeld in der Maske, sondern als
        # Name, Auswahlliste und Textfeld.
        # Name, Stufe, Text und die beiden Kategorien stehen nicht als
        # Zahlenfeld in der Maske, sondern als Eingabe eigener Art.
        daneben = {"name", "datenqualitaet", "probenprofil", "hersteller", "klasse"}
        # TODO Stufe 3 (Dialog, Datenblatt-Modus): `datenblatt` bekommt Felder in der Maske;
        # `angenommen` ist abgeleitet und gehört nie in eine Maske.
        daneben |= {"datenblatt", "angenommen"}
        # TODO isotroper Modus, Stufe 3: Der Dialog bekommt eine eigene Maske für isotrope Profile
        # (E, nu, Streckgrenze); `streckgrenze_MPa` gehört dort hinein, nicht in die FDM-Maske.
        daneben |= {"streckgrenze_MPa"}
        # Die zusammengesetzten Werte stehen aufgeloest darin.
        zusammengesetzt = {"steifigkeit", "festigkeit", "streuung", "dichte_t_mm3"}
        namen = {f.name for f in fields(Werkstoffprofil)}
        offen = namen - daneben - zusammengesetzt - gefuehrt
        assert not offen, f"Nicht in der Maske: {offen}"

    def test_die_aufgeloesten_werte_sind_alle_da(self):
        gefuehrt = {f.schluessel for f in FELDER}
        for teil in (OrthotropeKennwerte, Festigkeiten):
            for feld in fields(teil):
                if feld.name == "von_mises":
                    # TODO isotroper Modus, Stufe 3: Kennzeichen des isotropen Profils, gehört in
                    # die eigene Maske für isotrope Werkstoffe, nicht in die FDM-Maske.
                    continue
                assert feld.name in gefuehrt, f"{teil.__name__}.{feld.name} fehlt in der Maske"
        for feld in fields(Streuung):
            assert f"streuung_{feld.name}" in gefuehrt

    def test_jedes_feld_hat_eine_sinnvolle_spanne(self):
        for feld in FELDER:
            assert feld.klein < feld.gross, feld.schluessel
            assert feld.stellen >= 0

    def test_die_datenqualitaet_hat_drei_stufen_mit_text(self):
        assert set(DATENQUALITAET) == {1, 2, 3}
        assert all(text.strip() for text in DATENQUALITAET.values())


class TestKeinStillerVorgabewert:
    def test_ein_fehlender_wert_wird_gemeldet(self):
        werte = werte_aus_profil(PLA)
        del werte["G13_MPa"]
        with pytest.raises(KeyError, match="G13_MPa"):
            profil_aus_werten(PLA, werte)

    def test_ein_unmoeglicher_wert_wird_abgelehnt(self):
        """Geprueft wird in den Datenklassen, nicht hier noch einmal --
        aber die Meldung muss durchkommen."""
        werte = werte_aus_profil(PLA)
        werte["sicherheitsfaktor"] = 0.5
        with pytest.raises(ValueError, match="Sicherheitsfaktor"):
            profil_aus_werten(PLA, werte)

    def test_eine_unmoegliche_steifigkeit_wird_abgelehnt(self):
        """nu13 nahe 1 ergibt keine positiv definite Nachgiebigkeit."""
        werte = werte_aus_profil(PLA)
        werte["nu13"] = 0.98
        with pytest.raises(ValueError):
            profil_aus_werten(PLA, werte)


class TestDieAbweichung:
    """Die Frage "muss der Nutzer das Profil speichern?"."""

    def test_gleich_ist_keine_abweichung(self):
        assert weicht_ab(PLA, PLA) is False

    def test_ein_anderer_zahlenwert_ist_eine(self):
        werte = werte_aus_profil(PLA)
        werte["Zt_MPa"] = 31.0
        assert weicht_ab(PLA, profil_aus_werten(PLA, werte)) is True

    def test_ein_anderes_probenprofil_ist_eine(self):
        anders = profil_aus_werten(PLA, werte_aus_profil(PLA), probenprofil="0,3 mm")
        assert weicht_ab(PLA, anders) is True

    def test_ein_anderer_name_ist_keine(self):
        """Ein anderer Name ist ein anderes Profil, keine Abweichung in
        den Werten -- sonst wuerde 'Profil speichern unter neuem Namen'
        hinterher behaupten, es sei noch etwas offen."""
        anders = profil_aus_werten(PLA, werte_aus_profil(PLA), name="pla_kopie")
        assert weicht_ab(PLA, anders) is False


class TestJedesFeldErklaertSich:
    """Der Nutzer: "Zudem sollte man, wenn man ueber die Felder mit der
    Maus hovert, angezeigt bekommen bzw. erklaert bekommen, was der
    Wert bedeutet. Hinter jedem Feld zum Eintippen sollte man die
    Einheit sehen."
    """

    def test_jedes_feld_hat_eine_erklaerung(self):
        ohne = [f.schluessel for f in FELDER if not f.hinweis.strip()]
        assert not ohne, f"Ohne Erklärung: {ohne}"

    def test_die_erklaerungen_sind_mehr_als_ein_wort(self):
        """Ein Hinweis "E1" erklärt nichts."""
        zu_kurz = [f.schluessel for f in FELDER if len(f.hinweis) < 30]
        assert not zu_kurz, f"Zu knapp: {zu_kurz}"

    def test_jedes_feld_zeigt_eine_einheit(self):
        """Auch die dimensionslosen -- ein leeres Feld ließe offen, ob
        die Einheit nur vergessen wurde."""
        ohne = [f.schluessel for f in FELDER if not f.einheit.strip()]
        assert not ohne, f"Ohne Einheit: {ohne}"

    def test_dimensionslose_tragen_einen_strich(self):
        for schluessel in ("nu12", "nu13", "sicherheitsfaktor"):
            feld = next(f for f in FELDER if f.schluessel == schluessel)
            assert feld.einheit == OHNE_EINHEIT
