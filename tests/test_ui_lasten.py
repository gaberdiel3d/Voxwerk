# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lager und Kraefte als Liste: aendern und loeschen.

Markieren konnte die Oberflaeche laengst, zuruecknehmen nicht. Wer
einen Betrag korrigieren oder eine Kraft loswerden wollte, musste die
Konfigurationsdatei oeffnen.

**Was diese Tests festhalten**, und warum gerade das:

* Der Rundweg Konfiguration -> Zeilen -> Konfiguration aendert nichts.
  Eine Liste, die beim blossen Oeffnen und Schliessen etwas verstellt,
  waere schlimmer als keine.
* **Was die Liste nicht zeigt, bleibt erhalten**: Moment, Verteilung
  und die Auswahlgeometrie. Still ein Moment auf null zu setzen, weil
  die Tabelle keine Spalte dafuer hat, waere der schlimmste Fall.
* Geloescht wird, was fehlt -- und sonst nichts.
* Geprueft wird **hier**: doppelte Namen, Lastfall unter 1, Luecken in
  der Nummerierung. Der Leser lehnt all das ab; eine Oberflaeche, die
  eine Datei schreibt, die das eigene Programm nicht mehr oeffnet,
  waere die unangenehmste Art, eine Eingabe abzulehnen.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.config.lesen import (
    AuswahlAngabe,
    GeschuetztAngabe,
    Konfiguration,
    KraftAngabe,
    LagerAngabe,
)
from voxwerk.ui.lasten import (
    beschreibe_auswahl,
    drehung_von,
    mit_drehung,
    mit_offset,
    offset_von,
    uebernimm,
    zeilen_aus,
)


def zylinder(mitte=(10.0, 12.5, 15.0), radius=2.5) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="zylinder",
        werte={
            "mittelpunkt_mm": np.asarray(mitte, dtype=float),
            "achse": np.array([0.0, 1.0, 0.0]),
            "radius_mm": radius,
            "laenge_mm": 25.0,
        },
    )


def konfiguration(**felder) -> Konfiguration:
    """Eine Konfiguration mit zwei Lagern und zwei Kraeften."""
    grund = {
        "version": 1,
        "bauraum_datei": __import__("pathlib").Path("bauteil.stl"),
        "bauraum_einheit": "mm",
        "drucker": None,
        "bettflaechen": (),
        "richtung_wahl": "flach",
        "material": None,
        "material_name": "pla_basic",
        "voxelgroesse_mm": 2.0,
        "ziel": None,
        "lager": (
            LagerAngabe(name="links", auswahl=zylinder()),
            LagerAngabe(name="rechts", auswahl=zylinder(mitte=(10.0, 12.5, 60.0))),
        ),
        "kraefte": (
            KraftAngabe(
                name="last",
                lastfall=1,
                auswahl=zylinder(mitte=(135.0, 12.5, 60.0), radius=7.5),
                kraft_N=np.array([0.0, 0.0, -100.0]),
                moment_Nmm=np.array([0.0, 5.0, 0.0]),
                verteilung="bolzenpressung",
            ),
            KraftAngabe(
                name="quer",
                lastfall=2,
                auswahl=zylinder(mitte=(135.0, 12.5, 60.0), radius=7.5),
                kraft_N=np.array([50.0, 0.0, 0.0]),
                moment_Nmm=np.zeros(3),
            ),
        ),
        "geschuetzt": (
            GeschuetztAngabe(
                name="wandung",
                auswahl=AuswahlAngabe(
                    art="hohlzylinder",
                    werte={
                        "mittelpunkt_mm": np.array([10.0, 12.5, 15.0]),
                        "achse": np.array([0.0, 1.0, 0.0]),
                        "innen_radius_mm": 2.5,
                        "aussen_radius_mm": 5.5,
                        "laenge_mm": 25.0,
                    },
                ),
            ),
            GeschuetztAngabe(
                name="auflage",
                auswahl=AuswahlAngabe(
                    art="quader",
                    werte={
                        "mittelpunkt_mm": np.zeros(3),
                        "achsen": np.eye(3),
                        "kanten_mm": np.array([20.0, 8.0, 2.0]),
                    },
                ),
            ),
        ),
        "experte": {},
        "warnungen": (),
        "quelle": None,
    }
    grund.update(felder)
    return Konfiguration(**grund)


class TestDieListe:
    def test_sie_zeigt_lager_und_kraefte(self):
        liste = zeilen_aus(konfiguration())
        assert [z.name for z in liste] == [
            "links",
            "rechts",
            "last",
            "quer",
            "wandung",
            "auflage",
        ]
        assert [z.art for z in liste] == [
            "lager",
            "lager",
            "kraft",
            "kraft",
            "geschuetzt",
            "geschuetzt",
        ]

    def test_eine_kraft_traegt_betrag_und_lastfall(self):
        kraft = next(z for z in zeilen_aus(konfiguration()) if z.name == "last")
        assert kraft.lastfall == 1
        assert kraft.kraft_N == pytest.approx([0.0, 0.0, -100.0])

    def test_ein_lager_traegt_keinen_betrag(self):
        lager = next(z for z in zeilen_aus(konfiguration()) if z.name == "links")
        assert lager.kraft_N is None
        assert lager.lastfall is None

    def test_die_auswahl_steht_zum_wiedererkennen_dabei(self):
        liste = zeilen_aus(konfiguration())
        assert "Zylinder" in liste[0].beschreibung
        assert "2,50" in liste[0].beschreibung.replace(".", ",")


class TestDerRundweg:
    def test_ohne_aenderung_bleibt_alles_gleich(self):
        k = konfiguration()
        zurueck = uebernimm(k, zeilen_aus(k))
        assert [x.name for x in zurueck.lager] == [x.name for x in k.lager]
        assert [x.name for x in zurueck.kraefte] == [x.name for x in k.kraefte]
        for alt, neu in zip(k.kraefte, zurueck.kraefte, strict=True):
            assert neu.kraft_N == pytest.approx(alt.kraft_N)

    def test_moment_und_verteilung_bleiben_erhalten(self):
        """Der wichtigste Test hier. Die Liste zeigt beides nicht -- und
        darf es deshalb nicht verlieren."""
        k = konfiguration()
        liste = zeilen_aus(k)
        kraft = next(z for z in liste if z.name == "last")
        kraft.kraft_N = np.array([0.0, 0.0, -250.0])

        zurueck = uebernimm(k, liste)
        geaendert = next(x for x in zurueck.kraefte if x.name == "last")
        assert geaendert.kraft_N == pytest.approx([0.0, 0.0, -250.0])
        assert geaendert.moment_Nmm == pytest.approx([0.0, 5.0, 0.0])
        assert geaendert.verteilung == "bolzenpressung"

    def test_die_auswahl_bleibt_erhalten(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        liste[0].name = "links_neu"
        zurueck = uebernimm(k, liste)
        assert zurueck.lager[0].name == "links_neu"
        assert zurueck.lager[0].auswahl.werte["radius_mm"] == pytest.approx(2.5)


class TestAendernUndLoeschen:
    def test_die_richtung_laesst_sich_aendern(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "quer").kraft_N = np.array([0.0, -80.0, 0.0])
        zurueck = uebernimm(k, liste)
        assert next(x for x in zurueck.kraefte if x.name == "quer").kraft_N == pytest.approx(
            [0.0, -80.0, 0.0]
        )

    def test_der_lastfall_laesst_sich_aendern(self):
        """Damit gibt es den zweiten Lastfall endlich auch im Fenster."""
        k = konfiguration()
        liste = zeilen_aus(k)
        for zeile in liste:
            if zeile.ist_kraft:
                zeile.lastfall = 1
        zurueck = uebernimm(k, liste)
        assert sorted({x.lastfall for x in zurueck.kraefte}) == [1]

    def test_eine_zeile_weniger_heisst_geloescht(self):
        k = konfiguration()
        liste = [z for z in zeilen_aus(k) if z.name != "quer"]
        zurueck = uebernimm(k, liste)
        assert [x.name for x in zurueck.kraefte] == ["last"]

    def test_ein_lager_laesst_sich_loeschen(self):
        k = konfiguration()
        liste = [z for z in zeilen_aus(k) if z.name != "rechts"]
        zurueck = uebernimm(k, liste)
        assert [x.name for x in zurueck.lager] == ["links"]

    def test_alles_loeschen_geht_auch(self):
        """Ein leeres Ergebnis ist eine gueltige Zwischenstufe; ob die
        Aufgabe dann noch rechenbar ist, sagt der Aufbau."""
        zurueck = uebernimm(konfiguration(), [])
        assert zurueck.lager == ()
        assert zurueck.kraefte == ()
        assert zurueck.geschuetzt == ()


class TestWasAbgelehntWird:
    def test_ein_leerer_name(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        liste[0].name = "  "
        with pytest.raises(ValueError, match="Namen"):
            uebernimm(k, liste)

    def test_zwei_gleiche_namen(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        liste[1].name = liste[0].name
        with pytest.raises(ValueError, match="denselben Namen"):
            uebernimm(k, liste)

    def test_ein_lager_und_eine_kraft_duerfen_gleich_heissen(self):
        """Die Datei fuehrt sie getrennt, und der Leser prueft je Gruppe."""
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "last").name = "links"
        zurueck = uebernimm(k, liste)
        assert zurueck.lager[0].name == "links"
        assert zurueck.kraefte[0].name == "links"

    def test_ein_lastfall_unter_eins(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "last").lastfall = 0
        with pytest.raises(ValueError, match="Lastfall"):
            uebernimm(k, liste)

    def test_eine_luecke_in_der_nummerierung(self):
        """Der Leser verlangt "fortlaufend ab 1". Eine Datei mit 1 und 3
        waere nicht mehr zu oeffnen."""
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "quer").lastfall = 3
        with pytest.raises(ValueError, match="fortlaufend"):
            uebernimm(k, liste)

    def test_eine_kraft_ohne_betrag(self):
        """Ohne Kraft, Moment, Druck und Torsion ist die Last null.

        Ein Moment allein zählt als Last (wie im Leser der Konfiguration); seit 11.11.2026 lehnt die
        Liste ein Moment ohne Kraft nicht mehr ab.
        """
        k = konfiguration()
        liste = zeilen_aus(k)
        zeile = next(z for z in liste if z.name == "last")
        zeile.kraft_N = np.zeros(3)
        zeile.moment_Nmm = np.zeros(3)
        with pytest.raises(ValueError, match="null"):
            uebernimm(k, liste)

    def test_ein_moment_ohne_kraft_ist_eine_last(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "last").kraft_N = np.zeros(3)
        neu = uebernimm(k, liste)  # das Moment (0, 5, 0) bleibt
        assert not np.any(neu.kraefte[0].kraft_N)


class TestDieBeschreibung:
    @pytest.mark.parametrize(
        ("angabe", "erwartet"),
        [
            (
                AuswahlAngabe(
                    art="ebene",
                    werte={"punkt_mm": np.zeros(3), "normale": np.array([0.0, 0.0, 1.0])},
                ),
                "Ebene",
            ),
            (
                AuswahlAngabe(
                    art="hohlzylinder",
                    werte={
                        "mittelpunkt_mm": np.zeros(3),
                        "achse": np.array([0.0, 1.0, 0.0]),
                        "innen_radius_mm": 2.5,
                        "aussen_radius_mm": 5.5,
                        "laenge_mm": 25.0,
                    },
                ),
                "Hohlzylinder",
            ),
            (
                AuswahlAngabe(
                    art="quader",
                    werte={
                        "mittelpunkt_mm": np.zeros(3),
                        "achsen": np.eye(3),
                        "kanten_mm": np.array([20.0, 8.0, 2.0]),
                    },
                ),
                "Quader",
            ),
        ],
    )
    def test_jede_art_bekommt_einen_satz(self, angabe, erwartet):
        assert erwartet in beschreibe_auswahl(angabe)

    def test_die_zahlen_folgen_der_sprache(self):
        """Qt schreibt in den Drehfeldern daneben "0,00 N"; ein "2.50 mm"
        in derselben Zeile saehe aus wie ein Fehler."""
        from voxwerk.ui.sprache import setze_sprache

        try:
            assert "2,50" in beschreibe_auswahl(zylinder())
            setze_sprache("en")
            assert "2.50" in beschreibe_auswahl(zylinder())
        finally:
            setze_sprache("de")

    def test_auch_die_alte_quaderschreibweise(self):
        angabe = AuswahlAngabe(
            art="quader",
            werte={"unten_mm": np.zeros(3), "oben_mm": np.array([10.0, 10.0, 10.0])},
        )
        assert "Quader" in beschreibe_auswahl(angabe)


class TestGeschuetzteBereicheInDerListe:
    """Der Nutzer: "Geschuetzte Bereiche und Auswahlgeometrie reicht,
    wenn man sie loeschen kann; aber aendern macht keinen Sinn, da man
    dann sowieso alles neu machen kann. Wichtig waere nur das Aendern
    vom Offset in der Liste."

    Also: loeschen ja, Geometrie nein, Offset ja. Der Offset ist die
    eine Zahl, die nicht aus der Geometrie kommt, sondern vom Nutzer --
    wie viel Material stehen bleiben soll.
    """

    def test_sie_stehen_mit_in_der_liste(self):
        zonen = [z for z in zeilen_aus(konfiguration()) if z.ist_zone]
        assert [z.name for z in zonen] == ["wandung", "auflage"]

    def test_der_offset_einer_wandung_ist_die_wandstaerke(self):
        """Aussen 5,5 minus innen 2,5."""
        zone = next(z for z in zeilen_aus(konfiguration()) if z.name == "wandung")
        assert zone.offset_mm == pytest.approx(3.0)

    def test_der_offset_einer_kiste_ist_ihre_dicke(self):
        zone = next(z for z in zeilen_aus(konfiguration()) if z.name == "auflage")
        assert zone.offset_mm == pytest.approx(2.0)

    def test_ein_geaenderter_offset_waechst_nach_aussen(self):
        """Innen bleibt die Bohrung, aussen kommt dazu -- sonst waere
        das Loch ploetzlich enger."""
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "wandung").offset_mm = 5.0

        zone = next(x for x in uebernimm(k, liste).geschuetzt if x.name == "wandung")
        assert zone.auswahl.werte["innen_radius_mm"] == pytest.approx(2.5)
        assert zone.auswahl.werte["aussen_radius_mm"] == pytest.approx(7.5)

    def test_bei_einer_kiste_aendert_sich_nur_die_dicke(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "auflage").offset_mm = 4.0

        zone = next(x for x in uebernimm(k, liste).geschuetzt if x.name == "auflage")
        assert zone.auswahl.werte["kanten_mm"] == pytest.approx([20.0, 8.0, 4.0])

    def test_die_geometrie_bleibt_unberuehrt(self):
        """Mitte und Achse aendert man durch neues Markieren, nicht in
        einer Tabelle -- eine Zahl zu verstellen, ohne sie zu sehen,
        waere Raten."""
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "wandung").offset_mm = 5.0

        zone = next(x for x in uebernimm(k, liste).geschuetzt if x.name == "wandung")
        assert zone.auswahl.werte["mittelpunkt_mm"] == pytest.approx([10.0, 12.5, 15.0])
        assert zone.auswahl.werte["achse"] == pytest.approx([0.0, 1.0, 0.0])
        assert zone.auswahl.werte["laenge_mm"] == pytest.approx(25.0)

    def test_eine_zone_laesst_sich_loeschen(self):
        k = konfiguration()
        liste = [z for z in zeilen_aus(k) if z.name != "wandung"]
        assert [x.name for x in uebernimm(k, liste).geschuetzt] == ["auflage"]

    def test_ein_offset_von_null_wird_abgelehnt(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "wandung").offset_mm = 0.0
        with pytest.raises(ValueError, match="Offset"):
            uebernimm(k, liste)

    def test_zwei_zonen_mit_demselben_namen_werden_abgelehnt(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        next(z for z in liste if z.name == "auflage").name = "wandung"
        with pytest.raises(ValueError, match="denselben Namen"):
            uebernimm(k, liste)

    def test_eine_form_ohne_offset_wird_gemeldet(self):
        """Eine Markerdatei hat keine solche Zahl. Loeschen geht, aber
        verstellen nicht -- und das sagt die Meldung."""
        angabe = AuswahlAngabe(art="markerdatei", werte={"datei": "flaeche.stl"})
        assert offset_von(angabe) is None
        with pytest.raises(ValueError, match="keinen Offset"):
            mit_offset(angabe, 2.0)

    def test_auch_ein_zapfen_hat_einen_offset(self):
        """Dort ist er der Radius der Zone selbst."""
        angabe = AuswahlAngabe(
            art="zylinder",
            werte={
                "mittelpunkt_mm": np.zeros(3),
                "achse": np.array([0.0, 0.0, 1.0]),
                "radius_mm": 7.0,
                "laenge_mm": 12.0,
            },
        )
        assert offset_von(angabe) == pytest.approx(7.0)
        assert mit_offset(angabe, 9.0).werte["radius_mm"] == pytest.approx(9.0)


def _schale() -> AuswahlAngabe:
    """Senkung 90 Grad von r = 2 auf 4 mm, Offset 1 mm (Beispiel des Nutzers)."""
    return AuswahlAngabe(
        art="hohlkegel",
        werte={
            "mittelpunkt_mm": np.array([0.0, 0.0, -1.0]),
            "achse": np.array([0.0, 0.0, 1.0]),
            "innen_radius_anfang_mm": 2.0,
            "innen_radius_ende_mm": 4.0,
            "aussen_radius_anfang_mm": 3.0,
            "aussen_radius_ende_mm": 5.0,
            "laenge_mm": 2.0,
        },
    )


class TestSenkungInDerListe:
    def test_der_offset_ist_der_radiale_zuschlag(self):
        assert offset_von(_schale()) == pytest.approx(1.0)

    def test_ein_geaenderter_offset_waechst_an_beiden_kreisen(self):
        """Wie beim Loft: beide Kreise um den neuen Offset, die Senkung selbst bleibt."""
        neu = mit_offset(_schale(), 2.5)
        w = neu.werte
        assert (w["innen_radius_anfang_mm"], w["innen_radius_ende_mm"]) == (2.0, 4.0)
        assert w["aussen_radius_anfang_mm"] == pytest.approx(4.5)
        assert w["aussen_radius_ende_mm"] == pytest.approx(6.5)

    def test_die_beschreibung_nennt_die_senkung(self):
        from voxwerk.ui.lasten import beschreibe_auswahl

        text = beschreibe_auswahl(_schale())
        assert "Senkung" in text and "90" in text

    def test_der_offset_hat_eine_bedeutung(self):
        from voxwerk.ui.lasten import OFFSET_BEDEUTUNG

        assert "hohlkegel" in OFFSET_BEDEUTUNG


def _quader(achsen=None) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="quader",
        werte={
            "mittelpunkt_mm": np.array([1.0, 2.0, 3.0]),
            "achsen": np.eye(3) if achsen is None else achsen,
            "kanten_mm": np.array([20.0, 8.0, 2.0]),
        },
    )


class TestDrehungDesQuaders:
    """Ein Quader lässt sich in der Liste um seine Dickenrichtung drehen (Discord, 13.12.2026)."""

    def test_ein_achsparalleler_quader_hat_drehung_null(self):
        assert drehung_von(_quader()) == pytest.approx(0.0)

    def test_drehen_und_zuruecklesen(self):
        gedreht = mit_drehung(_quader(), 30.0)
        assert drehung_von(gedreht) == pytest.approx(30.0)
        a = np.asarray(gedreht.werte["achsen"])
        assert a @ a.T == pytest.approx(np.eye(3), abs=1e-12)
        assert a[2] == pytest.approx([0.0, 0.0, 1.0])
        assert a[0] == pytest.approx([np.cos(np.radians(30.0)), np.sin(np.radians(30.0)), 0.0])
        assert gedreht.werte["kanten_mm"] == pytest.approx([20.0, 8.0, 2.0])
        assert gedreht.werte["mittelpunkt_mm"] == pytest.approx([1.0, 2.0, 3.0])

    def test_ein_schraeger_quader_laesst_sich_geradestellen(self):
        w = np.radians(17.0)
        schraeg = np.array([[np.cos(w), np.sin(w), 0.0], [-np.sin(w), np.cos(w), 0.0], [0, 0, 1.0]])
        angabe = _quader(schraeg)
        assert drehung_von(angabe) == pytest.approx(17.0)
        gerade = mit_drehung(angabe, 0.0)
        assert np.asarray(gerade.werte["achsen"]) == pytest.approx(np.eye(3), abs=1e-12)

    def test_bei_senkrechter_dicke_zaehlt_die_y_achse(self):
        """Steht die Dicke in x, misst der Winkel von der y-Achse aus."""
        achsen = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])
        assert drehung_von(_quader(achsen)) == pytest.approx(0.0)

    def test_andere_formen_haben_keine_drehung(self):
        assert drehung_von(zylinder()) is None
        with pytest.raises(ValueError, match="Drehung"):
            mit_drehung(zylinder(), 10.0)

    def test_die_liste_traegt_die_drehung_zurueck_in_die_konfiguration(self):
        k = konfiguration()
        liste = zeilen_aus(k)
        zeile = next(z for z in liste if z.name == "auflage")
        assert zeile.drehung_grad == pytest.approx(0.0)
        zeile.drehung_grad = 45.0
        zurueck = uebernimm(k, liste)
        auflage = next(z for z in zurueck.geschuetzt if z.name == "auflage")
        assert drehung_von(auflage.auswahl) == pytest.approx(45.0)
