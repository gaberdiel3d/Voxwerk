# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests der Auswertevorschrift fuer Spitzenspannungen.

Konzept, M3, Abnahme: "Auswertevorschrift fuer Spitzenspannungen festgelegt."

Die Vorschrift steht im Abschnitt "Festigkeit": "Bewertet wird das Maximum des
Index aus geglaetteten Spannungen (Mittel ueber das Element und seine
Nachbarn) ausserhalb der Lasteinleitungszonen; Lasteinleitungszone sind die
Elemente der Lager- und Kraftauswahl plus zwei Elementlagen darum."

Geprueft wird jeder dieser drei Bestandteile einzeln -- Glaettung, Zone,
Maximum -- und dann ihr Zusammenspiel an dem Fall, fuer den es die Vorschrift
gibt: eine numerische Spitze direkt am Lager, die nicht gemeldet werden darf,
und eine echte Spitze im Bauteil, die gemeldet werden muss.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.strength.auswertung import (
    NACHBARLAGEN,
    Spitzenbefund,
    bewerte_spitzen,
    glaette_elementwerte,
    lasteinleitungszone,
)


def gitter() -> Gitter:
    return Gitter(12, 8, 6, h_mm=1.0)


class TestGlaettung:
    """Mittel ueber das Element und seine Nachbarn."""

    def test_ein_gleichmaessiges_feld_bleibt_gleich(self):
        g = gitter()
        werte = np.full(g.nel, 7.0)
        assert np.allclose(glaette_elementwerte(werte, g), 7.0)

    def test_eine_einzelne_spitze_wird_auf_ein_siebenundzwanzigstel_gedaempft(self):
        """Mitten im Bauteil hat ein Element 26 Nachbarn, macht 27 Werte."""
        g = gitter()
        werte = np.zeros(g.nel)
        mitte = g.elementnummer(6, 4, 3)
        werte[mitte] = 27.0
        geglaettet = glaette_elementwerte(werte, g)
        assert geglaettet[mitte] == pytest.approx(1.0)
        # Jeder Nachbar bekommt denselben Anteil ab.
        assert geglaettet[g.elementnummer(7, 4, 3)] == pytest.approx(1.0)
        assert geglaettet[g.elementnummer(7, 5, 4)] == pytest.approx(1.0)  # ueber Ecke

    def test_auch_nachbarn_ueber_kante_und_ecke_zaehlen(self):
        """Mit nur den sechs Flaechennachbarn bliebe die Kantenspitze stehen.

        Eine Treppenstufe des Voxelmodells erzeugt ihre Spitze gerade an einer
        Kante -- deshalb die volle Nachbarschaft.
        """
        g = gitter()
        werte = np.zeros(g.nel)
        werte[g.elementnummer(6, 4, 3)] = 1.0
        geglaettet = glaette_elementwerte(werte, g)
        ueber_ecke = g.elementnummer(7, 5, 4)
        assert geglaettet[ueber_ecke] > 0.0

    def test_leere_nachbarn_verduennen_den_mittelwert_nicht(self):
        """Sonst saehe ein Element an der Oberflaeche kuenstlich harmlos aus.

        Ausgerechnet dort sitzen die Spannungsspitzen -- eine Verduennung
        waere also genau am falschen Ort.
        """
        g = gitter()
        material = np.zeros(g.nel, dtype=bool)
        # Eine Reihe von drei Elementen, ringsum Luft.
        reihe = [g.elementnummer(x, 4, 3) for x in (5, 6, 7)]
        material[reihe] = True
        werte = np.zeros(g.nel)
        werte[reihe] = 10.0
        geglaettet = glaette_elementwerte(werte, g, material)
        assert np.allclose(geglaettet[reihe], 10.0)

    def test_leere_elemente_bleiben_null(self):
        g = gitter()
        material = np.zeros(g.nel, dtype=bool)
        material[g.elementnummer(6, 4, 3)] = True
        werte = np.full(g.nel, 5.0)
        geglaettet = glaette_elementwerte(werte, g, material)
        assert geglaettet[~material].max() == 0.0

    def test_falsche_form_wird_abgelehnt(self):
        g = gitter()
        with pytest.raises(ValueError, match="Form"):
            glaette_elementwerte(np.zeros(5), g)
        with pytest.raises(ValueError, match="Form"):
            glaette_elementwerte(np.zeros(g.nel), g, np.zeros(5, dtype=bool))


class TestLasteinleitungszone:
    """Die Elemente der Auswahl plus zwei Elementlagen darum."""

    def test_die_voreinstellung_sind_zwei_lagen(self):
        assert NACHBARLAGEN == 2

    def test_ein_einzelner_knoten_zieht_seine_elemente_und_zwei_lagen_nach(self):
        """Ein Innenknoten gehoert zu acht Elementen; zwei Lagen machen 6x6x6."""
        g = gitter()
        knoten = g.knotennummer(6, 4, 3)
        zone = lasteinleitungszone(g, np.array([knoten]), lagen=2)
        # 2x2x2 getroffene Elemente, je zwei Lagen in jede Richtung: 6x6x6.
        assert int(np.count_nonzero(zone)) == 6**3

    def test_ohne_lagen_bleiben_nur_die_getroffenen_elemente(self):
        g = gitter()
        zone = lasteinleitungszone(g, np.array([g.knotennummer(6, 4, 3)]), lagen=0)
        assert int(np.count_nonzero(zone)) == 8

    def test_mehrere_auswahlen_werden_zusammengefasst(self):
        g = gitter()
        a = np.array([g.knotennummer(1, 1, 1)])
        b = np.array([g.knotennummer(10, 6, 4)])
        zone = lasteinleitungszone(g, [a, b], lagen=1)
        einzeln = lasteinleitungszone(g, a, lagen=1) | lasteinleitungszone(g, b, lagen=1)
        assert np.array_equal(zone, einzeln)

    def test_eine_ganze_stirnflaeche_wird_erfasst(self):
        """Der uebliche Fall: Alle Knoten der Lagerebene."""
        g = gitter()
        koordinaten = g.knotenkoordinaten()
        lager = np.flatnonzero(koordinaten[:, 0] < 1e-9)
        zone = lasteinleitungszone(g, lager, lagen=2)
        mitten = g.elementmittelpunkte()
        # Die erste Elementlage plus zwei weitere, also x-Mitten bis 2,5 mm.
        assert np.all(mitten[zone][:, 0] <= 2.5 + 1e-9)
        assert np.all(mitten[~zone][:, 0] >= 3.5 - 1e-9)

    def test_leere_auswahl_wird_gemeldet(self):
        g = gitter()
        with pytest.raises(ValueError, match="kein Knoten"):
            lasteinleitungszone(g, np.array([], dtype=int))

    def test_knoten_ausserhalb_des_gitters_wird_gemeldet(self):
        g = gitter()
        with pytest.raises(ValueError, match="außerhalb"):
            lasteinleitungszone(g, np.array([g.nknoten + 5]))

    def test_negative_lagenzahl_wird_abgelehnt(self):
        g = gitter()
        with pytest.raises(ValueError, match="Lagen"):
            lasteinleitungszone(g, np.array([0]), lagen=-1)


class TestBewerteSpitzen:
    """Die drei Teile im Zusammenspiel."""

    def baue(self):
        g = gitter()
        material = np.ones(g.nel, dtype=bool)
        koordinaten = g.knotenkoordinaten()
        lager = np.flatnonzero(koordinaten[:, 0] < 1e-9)
        zone = lasteinleitungszone(g, lager, lagen=NACHBARLAGEN)
        return g, material, zone

    def test_eine_spitze_am_lager_wird_nicht_gemeldet(self):
        """Genau dafuer gibt es die Vorschrift.

        Direkt unter einem Lager ist die Spannung ein Ergebnis der
        Modellannahme -- das Konzept begruendet das bei OP-1 ausfuehrlich.
        """
        g, material, zone = self.baue()
        werte = np.ones(g.nel)
        werte[g.elementnummer(0, 4, 3)] = 1000.0
        befund = bewerte_spitzen(werte, g, material, zone)
        assert befund.wert < 10.0
        assert befund.ort_mm[0] > 3.0

    def test_eine_spitze_im_bauteil_wird_gemeldet_mit_ort(self):
        """Der Ort liegt im Umfeld der Spitze, nicht zwangslaeufig auf ihr.

        Nach der Glaettung tragen das heisse Element **und alle 26 Nachbarn**
        denselben Wert: Jedes von ihnen mittelt ueber dieselben 27 Werte. Der
        gemeldete Ort ist also einer aus diesem Wuerfel. Das ist keine
        Unschaerfe, sondern genau das, was Glaetten bedeutet -- die Aussage
        lautet "hier in dieser Gegend", nicht "in genau diesem Element".
        """
        g, material, zone = self.baue()
        werte = np.ones(g.nel)
        heiss = g.elementnummer(9, 4, 3)
        werte[heiss] = 28.0
        befund = bewerte_spitzen(werte, g, material, zone)
        assert isinstance(befund, Spitzenbefund)
        # 28 im Element, 1 in den 26 Nachbarn: (28 + 26) / 27 = 2.
        assert befund.wert == pytest.approx(2.0)
        abstand = np.abs(np.array(befund.ort_mm) - np.array([9.5, 4.5, 3.5]))
        assert np.all(abstand <= g.h_mm + 1e-9)

    def test_die_zahlen_im_befund_stimmen(self):
        g, material, zone = self.baue()
        befund = bewerte_spitzen(np.ones(g.nel), g, material, zone)
        assert befund.anzahl_ausgenommen == int(np.count_nonzero(zone))
        assert befund.anzahl_bewertet == g.nel - befund.anzahl_ausgenommen
        assert "Lasteinleitungszone" in befund.als_text()

    def test_leere_elemente_werden_nicht_bewertet(self):
        g, _material, zone = self.baue()
        material = np.ones(g.nel, dtype=bool)
        loch = g.elementnummer(9, 4, 3)
        material[loch] = False
        werte = np.ones(g.nel)
        werte[loch] = 1000.0
        befund = bewerte_spitzen(werte, g, material, zone)
        assert befund.element != loch
        # Der Wert des leeren Elements faellt auch aus der Glaettung heraus.
        assert befund.wert == pytest.approx(1.0)

    def test_wenn_alles_ausgenommen_ist_wird_das_gemeldet(self):
        g = gitter()
        material = np.ones(g.nel, dtype=bool)
        alles = np.ones(g.nel, dtype=bool)
        with pytest.raises(ValueError, match="kein Element"):
            bewerte_spitzen(np.ones(g.nel), g, material, alles)

    def test_falsche_maskenform_wird_abgelehnt(self):
        g, material, _zone = self.baue()
        with pytest.raises(ValueError, match="Form"):
            bewerte_spitzen(np.ones(g.nel), g, material, np.zeros(5, dtype=bool))


class TestWirkungDerVorschrift:
    """Dass die Vorschrift tut, wozu sie da ist: eine wiederholbare Zahl liefern."""

    def test_die_glaettung_daempft_eine_treppenstufe_mehr_als_eine_flaechige_last(self):
        """Eine einzelne Spitze ist numerisch, ein ganzes Gebiet ist es nicht.

        Das ist der Grund fuer die Glaettung: Sie soll den Einzelausreisser
        nehmen und die grossflaechige Beanspruchung stehen lassen.
        """
        g = gitter()
        einzeln = np.zeros(g.nel)
        einzeln[g.elementnummer(6, 4, 3)] = 27.0

        flaechig = np.zeros(g.nel)
        for x in (5, 6, 7):
            for y in (3, 4, 5):
                for z in (2, 3, 4):
                    flaechig[g.elementnummer(x, y, z)] = 27.0

        assert glaette_elementwerte(einzeln, g).max() == pytest.approx(1.0)
        assert glaette_elementwerte(flaechig, g).max() == pytest.approx(27.0)
