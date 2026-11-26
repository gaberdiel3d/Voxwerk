# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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
from hilfen_ebenenfund import ebenenfund_bei  # noqa: E402

from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem
from voxwerk.ui.flaechen import Ebenenfund, Kegelfund, Zylinderfund
from voxwerk.ui.klick import (
    ARTEN,
    auswahl_aus_klick,
    bettflaeche_aus_klick,
    flaeche_aus_fund,
    wandung_aus_fund,
    zone_aus_ebene,
)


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
        angabe = auswahl_aus_klick(
            s,
            (1.0, 2.0, 3.0),
            (0.0, 0.0, 1.0),
            art="lager",
            fund=ebenenfund_bei((1.0, 2.0, 3.0), (0.0, 0.0, 1.0)),
        )
        auswahl = angabe.erzeuge("probe", np.eye(3), np.zeros(3))
        assert auswahl.name == "probe"

    def test_sie_laesst_sich_schreiben_und_wieder_lesen(self, tmp_path):
        """Der Weg, den die Oberflaeche wirklich geht: Klick -> Angabe ->
        Datei -> Leser."""
        import yaml

        s = system()
        angabe = auswahl_aus_klick(
            s,
            (1.0, 2.0, 3.0),
            (0.0, 1.0, 0.0),
            art="kraft",
            fund=ebenenfund_bei((1.0, 2.0, 3.0), (0.0, 1.0, 0.0)),
        )
        from voxwerk.config.schreiben import _auswahl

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
    Klick (`ui/flaechen.py`); die **Wandstaerke** kommt vom Nutzer --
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
        # **Der Offset gilt auch hier.** Er fiel im ersten Entwurf unter
        # den Tisch: Der Zapfen bekam nur seinen gemessenen Radius von
        # 4 mm, und der Nutzer haette eine Zone bestellt und eine andere
        # bekommen.
        assert angabe.werte["radius_mm"] == pytest.approx(7.0)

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


def ebenenfund(
    mitte=(10.0, 4.0, 0.0),
    normale=(0.0, 0.0, 1.0),
    achse1=(1.0, 0.0, 0.0),
    achse2=(0.0, 1.0, 0.0),
    halbe=(10.0, 4.0),
) -> Ebenenfund:
    return Ebenenfund(
        normale=np.asarray(normale, dtype=float),
        achse1=np.asarray(achse1, dtype=float),
        achse2=np.asarray(achse2, dtype=float),
        mittelpunkt_mm=np.asarray(mitte, dtype=float),
        halbe_kanten_mm=np.asarray(halbe, dtype=float),
        abweichung_mm=0.0,
        dreiecke=50,
    )


class TestDerOffsetUmEineFlaeche:
    """Der Wunsch des Nutzers: Wer ein Lager oder eine Kraft markiert,
    soll einen **Offset** angeben koennen; das Material darin wird nicht
    mehr angetastet. Fuer eine Flaeche "wie eine symmetrische Extrusion
    (im CAD) in beide Seiten oder eine, je nach Auswahl".
    """

    def test_beidseitig_liegt_der_offset_auf_jeder_seite(self):
        angabe = zone_aus_ebene(system(), ebenenfund(), offset_mm=1.0, seite="beidseitig")
        assert angabe.art == "quader"
        # 20 x 8 mm Flaeche, 1 mm nach jeder Seite: 2 mm dick.
        assert angabe.werte["kanten_mm"] == pytest.approx([20.0, 8.0, 2.0])
        assert angabe.werte["mittelpunkt_mm"] == pytest.approx([10.0, 4.0, 0.0])

    def test_einseitig_liegt_die_zone_nur_auf_einer_seite(self):
        """Dann ist sie halb so dick und sitzt versetzt -- sonst waere
        "einseitig" nur ein anderes Wort fuer dasselbe."""
        angabe = zone_aus_ebene(system(), ebenenfund(), offset_mm=1.0, seite="ins Bauteil")
        assert angabe.werte["kanten_mm"] == pytest.approx([20.0, 8.0, 1.0])
        assert angabe.werte["mittelpunkt_mm"] == pytest.approx([10.0, 4.0, -0.5])

    def test_nach_aussen_liegt_sie_auf_der_anderen(self):
        angabe = zone_aus_ebene(system(), ebenenfund(), offset_mm=1.0, seite="nach außen")
        assert angabe.werte["mittelpunkt_mm"] == pytest.approx([10.0, 4.0, 0.5])

    def test_quer_zur_flaeche_waechst_nichts(self):
        """Geschuetzt wird, worauf geklickt wurde -- der Offset zieht die
        Flaeche heraus, er macht sie nicht groesser."""
        angabe = zone_aus_ebene(system(), ebenenfund(), offset_mm=5.0, seite="beidseitig")
        assert angabe.werte["kanten_mm"][:2] == pytest.approx([20.0, 8.0])

    def test_die_achsen_kommen_aus_der_flaeche(self):
        """Eine gedrehte Flaeche ergibt eine gedrehte Kiste -- die
        achsparallele waere groesser als das Angeklickte."""
        schraeg = ebenenfund(
            achse1=(0.7071067811865476, 0.7071067811865476, 0.0),
            achse2=(-0.7071067811865476, 0.7071067811865476, 0.0),
        )
        angabe = zone_aus_ebene(system(), schraeg, offset_mm=1.0)
        achsen = np.asarray(angabe.werte["achsen"])
        assert achsen @ achsen.T == pytest.approx(np.eye(3), abs=1e-9)
        assert achsen[0] == pytest.approx([0.7071067811865476, 0.7071067811865476, 0.0])

    def test_sie_laesst_sich_als_auswahl_erzeugen(self):
        """Der Weg in die Datei und zurueck ins Auswahlobjekt."""
        angabe = zone_aus_ebene(system(), ebenenfund(), offset_mm=1.0)
        auswahl = angabe.erzeuge("zone", np.eye(3), np.zeros(3))
        assert auswahl.halbe_kanten_mm == pytest.approx([10.0, 4.0, 1.0])

    def test_ein_offset_von_null_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Offset"):
            zone_aus_ebene(system(), ebenenfund(), offset_mm=0.0)

    def test_eine_unbekannte_seite_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Seite"):
            zone_aus_ebene(system(), ebenenfund(), offset_mm=1.0, seite="oben")

    def test_gedreht_wird_ins_cad_system(self):
        s = system(normale=(0.0, 1.0, 0.0))
        angabe = zone_aus_ebene(s, ebenenfund(), offset_mm=1.0)
        erwartet = s.richtung_zurueck(np.array([0.0, 0.0, 1.0]))
        assert np.asarray(angabe.werte["achsen"])[2] == pytest.approx(erwartet)


def _senkung(loch: bool = True) -> Kegelfund:
    """Bohrung 4 mm, 90-Grad-Senkung auf 8 mm (2 mm tief); Achse +z, anfang unten."""
    return Kegelfund(
        achse=np.array([0.0, 0.0, 1.0]),
        mittelpunkt_mm=np.array([10.0, 20.0, -1.0]),
        radius_anfang_mm=2.0,
        radius_ende_mm=4.0,
        laenge_mm=2.0,
        loch=loch,
        abweichung_mm=0.0,
        dreiecke=96,
    )


class TestSenkungAusDemFund:
    """Die Schale um eine Senkung: innen die Senkung, außen der Loft um den Offset
    (Entscheidung des Nutzers, 26.11.2026)."""

    def test_mit_offset_wird_es_ein_hohlkegel(self):
        angabe = wandung_aus_fund(system(), _senkung(), wandstaerke_mm=1.0)
        assert angabe.art == "hohlkegel"
        w = angabe.werte
        assert (w["innen_radius_anfang_mm"], w["innen_radius_ende_mm"]) == (2.0, 4.0)
        assert (w["aussen_radius_anfang_mm"], w["aussen_radius_ende_mm"]) == (3.0, 5.0)
        assert w["laenge_mm"] == pytest.approx(2.0)
        assert w["mittelpunkt_mm"] == pytest.approx(np.array([10.0, 20.0, -1.0]))

    def test_die_angabe_laesst_sich_wieder_lesen(self):
        angabe = wandung_aus_fund(system(), _senkung(), wandstaerke_mm=1.0)
        schale = angabe.erzeuge("s", np.eye(3), np.zeros(3))
        assert schale.aussen_radius_ende_mm == pytest.approx(5.0)

    def test_als_lager_wird_es_die_kegelflaeche(self):
        angabe = flaeche_aus_fund(system(), _senkung())
        assert angabe.art == "kegel"
        assert (angabe.werte["radius_anfang_mm"], angabe.werte["radius_ende_mm"]) == (2.0, 4.0)

    def test_gedreht_wird_ins_cad_system(self):
        s = system(normale=(0.0, 1.0, 0.0))
        angabe = wandung_aus_fund(s, _senkung(), wandstaerke_mm=1.0)
        assert angabe.werte["achse"] == pytest.approx(s.richtung_zurueck(np.array([0, 0, 1.0])))
        assert angabe.werte["mittelpunkt_mm"] == pytest.approx(
            s.punkt_zurueck(np.array([10.0, 20.0, -1.0]))
        )

    def test_ein_kegeliger_zapfen_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Zapfen"):
            wandung_aus_fund(system(), _senkung(loch=False), wandstaerke_mm=1.0)

    def test_eine_wandstaerke_von_null_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Wandstärke"):
            wandung_aus_fund(system(), _senkung(), wandstaerke_mm=0.0)
