"""Vom Klick im 3D-Fenster zu einem Eintrag in der Konfigurationsdatei.

Konzept, "Oberflaeche": "**Modellansicht:** 3D-Fenster, in dem Kraefte,
Lager, geschuetzte Bereiche und Bettflaechen durch Anklicken markiert
werden."

**Die Falle, um die es hier geht.** Die Modellansicht zeigt alles im
**Druckkoordinatensystem** (z = Druckrichtung, Bettebene bei z = 0) -- ein
Klick liefert also Koordinaten in diesem System. Die Konfigurationsdatei
dagegen sagt ausdruecklich: "Alle Koordinaten und Richtungen im
CAD-Koordinatensystem; das Programm dreht sie mit." Wer den Klickpunkt
unverrechnet hineinschreibt, erzeugt eine Datei, die beim naechsten Oeffnen
etwas anderes bedeutet.

Und es ist ein Fehler, der sich versteckt: In der Lage "flach" eines Teils,
das ohnehin flach liegt, ist die Drehung die Einheitsmatrix und alles
stimmt. Erst bei einer gekippten oder hochkant stehenden Lage sitzt das
Lager dann woanders.

Deshalb pruefen diese Tests nicht das Fenster, sondern die Umrechnung --
und zwar an einer Lage, bei der sie etwas tut.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem
from strukturoptimierer.ui.klick import (
    ARTEN,
    auswahl_aus_klick,
    bettflaeche_aus_klick,
    wandung_aus_fund,
)
from strukturoptimierer.ui.zylinderfit import Zylinderfund


def system(normale=(0.0, 0.0, 1.0), punkt=(0.0, 0.0, 0.0)) -> Druckkoordinatensystem:
    return Druckkoordinatensystem.aus_bettflaeche(
        np.asarray(punkt, dtype=float), np.asarray(normale, dtype=float), "probe"
    )


class TestDieUmrechnungInsCadSystem:
    def test_bei_unveraenderter_lage_bleibt_alles_stehen(self):
        """Die Bettnormale ist schon +z -- dann ist nichts zu drehen."""
        s = system()
        angabe = auswahl_aus_klick(s, (10.0, 5.0, 3.0), (1.0, 0.0, 0.0), art="ebene")
        assert angabe.art == "ebene"
        assert np.allclose(angabe.werte["punkt_mm"], [10.0, 5.0, 3.0])
        assert np.allclose(angabe.werte["normale"], [1.0, 0.0, 0.0])

    def test_bei_gekippter_lage_wird_wirklich_gedreht(self):
        """Der Test, der den Fehler faengt.

        Bettnormale +y: Was im Druckkoordinatensystem nach +z zeigt, zeigt
        im CAD-System nach +y. Eine Umrechnung, die nichts tut, faellt hier
        auf.
        """
        s = system(normale=(0.0, 1.0, 0.0))
        angabe = auswahl_aus_klick(s, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), art="ebene")
        assert np.allclose(np.abs(angabe.werte["normale"]), [0.0, 1.0, 0.0]), angabe.werte

    def test_hin_und_zurueck_trifft_sich(self):
        """Die eigentliche Probe: Punkt ins Druck-System und wieder heraus."""
        s = system(normale=(0.0, 1.0, 0.0), punkt=(3.0, -2.0, 7.0))
        im_cad = np.array([12.0, 4.0, 5.0])
        im_druck = s.punkt_hin(im_cad)
        angabe = auswahl_aus_klick(s, im_druck, (1.0, 0.0, 0.0), art="ebene")
        assert np.allclose(angabe.werte["punkt_mm"], im_cad)

    def test_die_normale_bleibt_normiert(self):
        s = system(normale=(1.0, 1.0, 0.0))
        angabe = auswahl_aus_klick(s, (0.0, 0.0, 0.0), (0.0, 2.5, 0.0), art="ebene")
        assert np.linalg.norm(angabe.werte["normale"]) == pytest.approx(1.0)


class TestWasAngelegtWerdenKann:
    def test_die_arten_sind_benannt(self):
        """Nur, was aus einem Klick wirklich folgt.

        "geschuetzt" kam dazu, als die Flaeche unter dem Klick
        ausgewertet wurde statt nur der Punkt: Aus der Bohrungswand
        folgen Achse, Mitte, Radius und Laenge ().
        Ein Quader folgt daraus weiter nicht -- seine Kantenlaengen
        stehen in keiner angeklickten Flaeche.
        """
        assert set(ARTEN) == {"lager", "kraft", "bettflaeche", "geschuetzt"}

    def test_eine_unbekannte_art_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="zylinder"):
            auswahl_aus_klick(system(), (0, 0, 0), (0, 0, 1), art="zylinder")

    def test_eine_nullnormale_wird_abgelehnt(self):
        """Ein Klick ohne Flaechennormale ist kein Klick auf eine Flaeche."""
        with pytest.raises(ValueError, match="Normale"):
            auswahl_aus_klick(system(), (0, 0, 0), (0, 0, 0), art="ebene")


class TestBettflaeche:
    """Fuer die Druckrichtung zeigt die Normale **ins Bauteil**."""

    def test_die_normale_wird_umgedreht(self):
        """Angeklickt wird die Aussenseite; die Bettflaeche braucht die
        Richtung, in die das Bauteil liegt. Wer das vergisst, stellt das
        Teil auf den Kopf -- und der Ueberhangfilter arbeitet dann gegen
        die falsche Seite.
        """
        s = system()
        flaeche = bettflaeche_aus_klick(s, (5.0, 5.0, 0.0), (0.0, 0.0, -1.0), name="unten")
        assert np.allclose(flaeche.normale, [0.0, 0.0, 1.0])
        assert flaeche.name == "unten"

    def test_der_punkt_liegt_auf_der_angeklickten_flaeche(self):
        s = system()
        flaeche = bettflaeche_aus_klick(s, (5.0, 5.0, 0.0), (0.0, 0.0, -1.0), name="unten")
        assert np.allclose(flaeche.punkt_mm, [5.0, 5.0, 0.0])

    def test_auch_sie_steht_im_cad_system(self):
        s = system(normale=(0.0, 1.0, 0.0))
        im_cad = np.array([2.0, 3.0, 4.0])
        flaeche = bettflaeche_aus_klick(s, s.punkt_hin(im_cad), (0.0, 0.0, -1.0), name="probe")
        assert np.allclose(flaeche.punkt_mm, im_cad)

    def test_ein_leerer_name_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Name"):
            bettflaeche_aus_klick(system(), (0, 0, 0), (0, 0, -1), name="  ")


class TestDieAngabeIstLesbarUndSchreibbar:
    """Was hier entsteht, muss der Leser der Konfigurationsdatei annehmen."""

    def test_die_auswahl_laesst_sich_zu_einem_objekt_machen(self):
        s = system()
        angabe = auswahl_aus_klick(s, (1.0, 2.0, 3.0), (0.0, 0.0, 1.0), art="lager")
        auswahl = angabe.erzeuge("probe", np.eye(3), np.zeros(3))
        assert auswahl.name == "probe"

    def test_sie_laesst_sich_schreiben_und_wieder_lesen(self, tmp_path):
        """Der Weg, den die Oberflaeche wirklich geht: Klick -> Angabe ->
        Datei -> Leser."""
        import yaml

        s = system()
        angabe = auswahl_aus_klick(s, (1.0, 2.0, 3.0), (0.0, 1.0, 0.0), art="kraft")
        from strukturoptimierer.config.schreiben import _auswahl

        text = yaml.safe_dump({"auswahl": _auswahl(angabe)}, sort_keys=False)
        assert "!!python" not in text
        zurueck = yaml.safe_load(text)["auswahl"]
        assert set(zurueck) == {"ebene"}
        assert np.allclose(zurueck["ebene"]["punkt_mm"], [1.0, 2.0, 3.0])


class TestDieWandungAusEinemKlick:
    """Konzept: "Kraefte, Lager, **geschuetzte Bereiche** und Bettflaechen
    werden durch Anklicken markiert."

    Ein geschuetzter Bereich um eine Bohrung ist ein Hohlzylinder. Achse,
    Mittelpunkt, Radius und Laenge kommen aus der **Flaeche** unter dem
    Klick (`ui/zylinderfit.py`); die **Wandstaerke** kommt vom Nutzer --
    wie viel Material stehen bleiben soll, steht in keiner Geometrie.
    """

    def test_aus_einem_fund_wird_ein_hohlzylinder(self):
        fund = Zylinderfund(
            achse=np.array([0.0, 0.0, 1.0]),
            mittelpunkt_mm=np.array([10.0, 20.0, 5.0]),
            radius_mm=2.5,
            laenge_mm=25.0,
            loch=True,
            abweichung_mm=0.001,
            dreiecke=120,
        )
        angabe = wandung_aus_fund(system(), fund, wandstaerke_mm=3.0)

        assert angabe.art == "hohlzylinder"
        assert angabe.werte["innen_radius_mm"] == pytest.approx(2.5)
        assert angabe.werte["aussen_radius_mm"] == pytest.approx(5.5)
        assert angabe.werte["laenge_mm"] == pytest.approx(25.0)
        assert angabe.werte["mittelpunkt_mm"] == pytest.approx(np.array([10.0, 20.0, 5.0]))
        assert angabe.werte["achse"] == pytest.approx(np.array([0.0, 0.0, 1.0]))

    def test_die_angabe_laesst_sich_wieder_lesen(self):
        """Sie geht in die Konfigurationsdatei -- und muss von dort
        zurueckkommen, sonst ist die Markierung beim naechsten Oeffnen
        weg."""
        fund = Zylinderfund(
            achse=np.array([0.0, 1.0, 0.0]),
            mittelpunkt_mm=np.array([135.0, 12.5, 60.0]),
            radius_mm=7.5,
            laenge_mm=25.0,
            loch=True,
            abweichung_mm=0.0006,
            dreiecke=276,
        )
        angabe = wandung_aus_fund(system(), fund, wandstaerke_mm=3.0)
        auswahl = angabe.erzeuge("wandung", np.eye(3), np.zeros(3))
        assert auswahl.innen_radius_mm == pytest.approx(7.5)
        assert auswahl.aussen_radius_mm == pytest.approx(10.5)

    def test_eine_wandstaerke_von_null_wird_abgelehnt(self):
        """Ein Hohlzylinder ohne Wand umschliesst kein Element -- die
        Markierung waere wirkungslos, und niemand saehe warum."""
        fund = Zylinderfund(
            achse=np.array([0.0, 0.0, 1.0]),
            mittelpunkt_mm=np.zeros(3),
            radius_mm=2.5,
            laenge_mm=10.0,
            loch=True,
            abweichung_mm=0.0,
            dreiecke=100,
        )
        with pytest.raises(ValueError, match="Wandstärke"):
            wandung_aus_fund(system(), fund, wandstaerke_mm=0.0)

    def test_ein_zapfen_wird_zum_zylinder_statt_zum_hohlzylinder(self):
        """Material innen statt aussen: Dort ist nicht die Wandung zu
        schuetzen, sondern der Zapfen selbst."""
        fund = Zylinderfund(
            achse=np.array([0.0, 0.0, 1.0]),
            mittelpunkt_mm=np.zeros(3),
            radius_mm=4.0,
            laenge_mm=12.0,
            loch=False,
            abweichung_mm=0.0,
            dreiecke=100,
        )
        angabe = wandung_aus_fund(system(), fund, wandstaerke_mm=3.0)
        assert angabe.art == "zylinder"
        assert angabe.werte["radius_mm"] == pytest.approx(4.0)

    def test_gedreht_wird_ins_cad_system(self):
        """Dieselbe Regel wie fuer Lager und Kraefte: In der Datei stehen
        CAD-Koordinaten, die Ansicht zeigt das gedrehte Teil."""
        fund = Zylinderfund(
            achse=np.array([0.0, 0.0, 1.0]),
            mittelpunkt_mm=np.array([1.0, 2.0, 3.0]),
            radius_mm=2.0,
            laenge_mm=10.0,
            loch=True,
            abweichung_mm=0.0,
            dreiecke=100,
        )
        s = system(normale=(0.0, 1.0, 0.0))
        angabe = wandung_aus_fund(s, fund, wandstaerke_mm=1.0)
        erwartet_achse = s.richtung_zurueck(np.array([0.0, 0.0, 1.0]))
        assert angabe.werte["achse"] == pytest.approx(erwartet_achse)
