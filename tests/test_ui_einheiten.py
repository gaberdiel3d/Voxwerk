# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Einheiten-Einstellung der Oberfläche -- reines Modul `ui/einheiten.py`.

Die Einstellung wirkt **nur** auf Anzeige und Eingabe der Zahlenfelder. Intern
bleibt alles in mm, t, s, N, MPa; was hier geprüft wird, ist die Umrechnung an
dieser Grenze und dass sie nichts verfälscht.
"""

from __future__ import annotations

from dataclasses import asdict

import numpy as np
import pytest
from hilfen_ui import ZOLL

from voxwerk.ui import einheiten as e
from voxwerk.ui import zahlen


@pytest.fixture(autouse=True)
def _punkt_und_komma():
    zahlen.setze_einstellung(zahlen.KOMMA)
    yield
    zahlen.setze_einstellung(zahlen.WIE_SPRACHE)


class TestFaktoren:
    """Die Umrechnungsfaktoren sind exakt die der Definitionen."""

    def test_zoll(self):
        assert e.einheit("laenge", "in").faktor == 25.4

    def test_kn(self):
        kn = e.einheit("kraft", "kN")
        assert e.nach_intern(1.5, kn) == 1500.0
        assert e.stellen(kn, 0.01) == 5  # 0,01 N bleiben auch in kN eingebbar

    def test_lbf(self):
        assert e.einheit("kraft", "lbf").faktor == 4.4482216152605

    def test_psi(self):
        assert e.einheit("spannung", "psi").faktor == 0.006894757293168

    def test_pfund(self):
        # intern t: 0,45359237 kg je lb sind 0,45359237e-3 t
        assert e.einheit("masse", "lb").faktor == pytest.approx(0.45359237e-3, rel=1e-15)

    def test_gramm_und_kilogramm_in_tonnen(self):
        assert e.einheit("masse", "g").faktor == pytest.approx(1e-6, rel=1e-15)
        assert e.einheit("masse", "kg").faktor == pytest.approx(1e-3, rel=1e-15)

    def test_die_internen_einheiten_haben_den_faktor_eins(self):
        assert e.einheit("laenge", "mm").faktor == 1.0
        assert e.einheit("kraft", "N").faktor == 1.0
        assert e.einheit("spannung", "MPa").faktor == 1.0

    def test_ein_zoll_sind_25_4_mm(self):
        assert e.nach_anzeige(25.4, e.einheit("laenge", "in")) == pytest.approx(1.0, rel=1e-15)
        assert e.nach_intern(1.0, e.einheit("laenge", "in")) == 25.4

    def test_ein_psi_in_mpa(self):
        assert e.nach_intern(1000.0, e.einheit("spannung", "psi")) == pytest.approx(
            6.894757293168, rel=1e-14
        )

    def test_ein_pfund_in_gramm(self):
        gramm = e.nach_anzeige(1.0 * 0.45359237e-3, e.einheit("masse", "g"))
        assert gramm == pytest.approx(453.59237, rel=1e-14)


class TestAuswahl:
    def test_moegliche_einheiten(self):
        assert e.namen("laenge") == ("mm", "in")
        assert e.namen("kraft") == ("N", "kN", "lbf")
        assert e.namen("spannung") == ("MPa", "psi")
        assert e.namen("masse") == ("g", "kg", "lb")
        assert e.namen("moment") == ("N·mm", "N·m", "lbf·in")
        assert e.nach_intern(2.0, e.einheit("moment", "N·m")) == 2000.0

    def test_unbekannte_einheit_wird_abgelehnt(self):
        with pytest.raises(ValueError, match=r"Unbekannte Einheit 'furlong'.*mm, in"):
            e.einheit("laenge", "furlong")

    def test_einheit_der_falschen_groesse_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Unbekannte Einheit 'N'"):
            e.einheit("laenge", "N")

    def test_unbekannte_groesse_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Unbekannte Größe 'zeit'"):
            e.namen("zeit")

    def test_die_wahl_ist_voreingestellt_metrisch(self):
        w = e.Einheitenwahl()
        assert (w.laenge, w.kraft, w.spannung, w.masse) == ("mm", "N", "MPa", "g")
        assert w == e.METRISCH

    def test_zoll_ist_komplett(self):
        w = ZOLL
        assert (w.laenge, w.kraft, w.spannung, w.masse) == ("in", "lbf", "psi", "lb")

    def test_die_wahl_prueft_jede_einheit(self):
        with pytest.raises(ValueError, match="Unbekannte Einheit 'psi'"):
            e.Einheitenwahl(laenge="psi")

    def test_einheit_der_wahl_nach_groesse(self):
        w = e.Einheitenwahl(laenge="in", masse="kg")
        assert w.einheit("laenge").name == "in"
        assert w.einheit("masse").name == "kg"
        assert w.einheit("kraft").name == "N"

    def test_rundlauf_ueber_ein_woerterbuch(self):
        """So liegt die Wahl in der Qt-Ablage."""
        w = e.Einheitenwahl("in", "lbf", "psi", "lb")
        assert e.Einheitenwahl.aus_woerterbuch(asdict(w)) == w

    def test_ein_unbekannter_gemerkter_wert_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Unbekannte Einheit 'cm'"):
            e.Einheitenwahl.aus_woerterbuch({**asdict(e.METRISCH), "laenge": "cm"})

    def test_ein_fehlender_eintrag_wird_gemeldet(self):
        with pytest.raises(ValueError, match="fehlt"):
            e.Einheitenwahl.aus_woerterbuch({"laenge": "mm"})


GROESSEN_UND_AUFLOESUNG = [
    ("laenge", 0.01),
    ("laenge", 0.1),
    ("kraft", 0.01),
    ("spannung", 0.01),
    ("spannung", 0.1),
    ("masse", 1e-8),  # 0,01 g
]


class TestRundlauf:
    @pytest.mark.parametrize("groesse", e.GROESSEN)
    def test_hin_und_zurueck_ohne_drift(self, groesse):
        """Hundertmal hin und her ergibt dieselbe Zahl wie einmal."""
        rng = np.random.default_rng(7)
        for name in e.namen(groesse):
            einheit = e.einheit(groesse, name)
            for wert in rng.uniform(1e-6, 1e6, size=200):
                x = float(wert)
                y = x
                for _ in range(100):
                    y = e.nach_intern(e.nach_anzeige(y, einheit), einheit)
                assert y == pytest.approx(x, rel=1e-14)

    @pytest.mark.parametrize(("groesse", "aufloesung"), GROESSEN_UND_AUFLOESUNG)
    def test_gerundete_anzeige_aendert_den_wert_nicht_ueber_die_eingabegenauigkeit(
        self, groesse, aufloesung
    ):
        """intern -> Anzeige (gerundet auf `stellen`) -> intern.

        Die Abweichung darf höchstens eine halbe Auflösung der Eingabe sein.
        """
        rng = np.random.default_rng(11)
        for name in e.namen(groesse):
            einheit = e.einheit(groesse, name)
            d = e.stellen(einheit, aufloesung)
            for wert in rng.uniform(aufloesung, aufloesung * 1e5, size=500):
                # Ein Wert, der auf der Eingabeauflösung liegt.
                intern = round(float(wert) / aufloesung) * aufloesung
                angezeigt = round(e.nach_anzeige(intern, einheit), d)
                zurueck = e.nach_intern(angezeigt, einheit)
                assert abs(zurueck - intern) <= 0.5 * aufloesung * (1 + 1e-9)

    def test_stellen_in_zoll_brauchen_mehr_als_in_mm(self):
        """0,1 mm = 0,0039 in: vier Stellen für zwei Stellen in mm."""
        assert e.stellen(e.einheit("laenge", "mm"), 0.01) == 2
        assert e.stellen(e.einheit("laenge", "in"), 0.01) == 4
        assert e.stellen(e.einheit("laenge", "in"), 0.1) == 3

    def test_stellen_psi_braucht_keine_nachkommastellen(self):
        assert e.stellen(e.einheit("spannung", "psi"), 0.01) == 0

    def test_stellen_lbf(self):
        assert e.stellen(e.einheit("kraft", "lbf"), 0.01) == 3

    def test_stellen_masse(self):
        assert e.stellen(e.einheit("masse", "g"), 1e-8) == 2
        assert e.stellen(e.einheit("masse", "kg"), 1e-8) == 5
        assert e.stellen(e.einheit("masse", "lb"), 1e-8) == 5

    def test_stellen_sind_nie_negativ(self):
        assert e.stellen(e.einheit("spannung", "psi"), 100.0) == 0

    def test_nicht_positive_aufloesung_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Auflösung"):
            e.stellen(e.einheit("laenge", "mm"), 0.0)


class TestFormatierung:
    def test_mm_mit_einheit(self):
        assert e.formatiere(2.5, e.einheit("laenge", "mm"), 0.01) == "2,50 mm"

    def test_zoll_mit_einheit(self):
        assert e.formatiere(25.4, e.einheit("laenge", "in"), 0.01) == "1,0000 in"

    def test_ohne_einheit(self):
        assert e.formatiere(25.4, e.einheit("laenge", "in"), 0.01, mit_einheit=False) == "1,0000"

    def test_psi_hat_den_tausendertrenner(self):
        assert e.formatiere(100.0, e.einheit("spannung", "psi"), 0.01) == "14.504 psi"

    def test_suffix_hat_ein_leerzeichen_davor(self):
        assert e.suffix(e.einheit("kraft", "lbf")) == " lbf"
