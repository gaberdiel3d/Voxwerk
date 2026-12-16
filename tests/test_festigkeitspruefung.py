# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zum Nachweisschritt am binarisierten Ergebnis (M6).

Konzept, "Festigkeit": "Im Nachweisschritt gilt das binarisierte Ergebnis
(Dichte ueber der Schwelle gleich 1). Zwischendichten werden dort nicht
bewertet. Bewertet wird das Maximum des Index aus geglaetteten Spannungen
(Mittel ueber das Element und seine Nachbarn) ausserhalb der
Lasteinleitungszonen ... Entschieden wird mit dem mittleren Materialwert und
dem Sicherheitsfaktor; ueberschreitet der Index mit dem niedrigen Wert die
Grenze, erscheint eine Warnung."

Konzept, "Ablauf", Schritt 5: "Festigkeitspruefung am binarisierten Ergebnis:
Versagensindex je Element und Lastfall, mit niedrigem, mittlerem und hohem
Wert fuer Z-Festigkeit, Schubfestigkeit und G13 (aus der Streuung im Profil).
... Der Index in geschuetzten Zonen loest keine Nachbesserung aus und wird nur
als Hinweis auf die Lasteinleitung berichtet."

**Warum drei Rechnungen und nicht eine.** Die Streuung betrifft Zt, S **und
G13** -- und G13 ist ein Steifigkeitswert. Ein anderes G13 ergibt ein anderes
Verschiebungsfeld und damit andere Spannungen. Die drei Stufen sind deshalb
drei vollstaendige Rechnungen, nicht dieselbe Spannung durch drei
Festigkeiten geteilt. Ein Test haelt genau das fest.

**Der Pruefkoerper.** Ein Block unter gleichmaessigem Zug in Druckrichtung,
gelagert wie im Integrationstest von `test_festigkeit.py`: nur die
z-Verschiebung der Bodenflaeche, dazu drei Freiheitsgrade gegen
Starrkoerperbewegung. Die Loesung ist dann exakt einachsiger Zug, der Index
also `sigma0 / Zt` in **jedem** Element -- und damit von Hand bekannt, auch
nach dem Glaetten (ein konstantes Feld bleibt beim Mitteln konstant).
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.problem import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.fem.lasten import flaechenlast_auf_ebene
from voxwerk.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)
from voxwerk.strength.pruefung import STUFEN, pruefe_festigkeit

PLA_STEIF = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
PLA_FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=55.0, Zt_MPa=25.0, Zc_MPa=40.0, S_MPa=20.0)
DRUCKER = DruckerVorgaben(
    schichthoehe_mm=0.2,
    ueberhangwinkel_grad=45.0,
    bruecken_laenge_mm=10.0,
    min_durchmesser_xy_mm=3.0,
)


def profil(streuung: Streuung | None = None, sicherheitsfaktor: float = 2.0) -> Werkstoffprofil:
    return Werkstoffprofil(
        name="PLA Pruefwert",
        steifigkeit=PLA_STEIF,
        festigkeit=PLA_FEST,
        dichte_t_mm3=1.24e-9,
        sicherheitsfaktor=sicherheitsfaktor,
        streuung=streuung or Streuung(),
    )


def zugblock(
    sigma0: float,
    nelx: int = 2,
    nely: int = 2,
    nelz: int = 7,
    werkstoff: Werkstoffprofil | None = None,
    fest: np.ndarray | None = None,
    richtung: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> Aufgabe:
    """Block unter gleichmaessigem Zug in z, Loesung exakt einachsig.

    Gelagert wird nur die z-Verschiebung des Bodens, damit sich der Block quer
    frei zusammenziehen kann; drei weitere Freiheitsgrade verhindern
    Starrkoerperbewegung und Drehung um z.
    """
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    boden = np.flatnonzero(knoten[:, 2] < 1e-9)
    gesperrt = list(3 * boden + 2)
    ecke = boden[np.lexsort((knoten[boden, 1], knoten[boden, 0]))][0]
    gesperrt += [3 * ecke, 3 * ecke + 1]
    zweite = boden[np.flatnonzero((knoten[boden, 1] < 1e-9) & (knoten[boden, 0] > 1e-9))][0]
    gesperrt += [3 * zweite + 1]

    kraft = flaechenlast_auf_ebene(
        gitter,
        np.ones(gitter.nel, dtype=bool),
        2,
        nelz * gitter.h_mm,
        tuple(sigma0 * r for r in richtung),
    )
    geschuetzt = np.zeros(gitter.nel, dtype=bool) if fest is None else fest
    return Aufgabe(
        gitter=gitter,
        material=werkstoff or profil(),
        zonen=Zonen(aktiv=~geschuetzt, fest=geschuetzt, leer=np.zeros(gitter.nel, dtype=bool)),
        gesperrte_dofs=np.array(sorted(set(gesperrt)), dtype=np.int64),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DRUCKER,
        ziel=Zielvorgabe(60.0),
    )


class TestDerGrundfall:
    """Einachsiger Zug: der Index ist von Hand bekannt."""

    def test_die_auslastung_stimmt_mit_der_handrechnung(self):
        """`sigma0 / Zt * SF`, und das Glaetten aendert daran nichts.

        Ein konstantes Feld bleibt beim Mitteln ueber die Nachbarn konstant --
        deshalb ist dieser Aufbau auch nach der Auswertevorschrift exakt.
        """
        sigma0 = 5.0
        pruefung = pruefe_festigkeit(zugblock(sigma0), np.ones(2 * 2 * 7))
        erwartet = sigma0 / PLA_FEST.Zt_MPa * 2.0
        assert pruefung.auslastung("mittel") == pytest.approx(erwartet, rel=1e-6)

    def test_bei_halber_festigkeit_und_sf_zwei_ist_die_grenze_erreicht(self):
        pruefung = pruefe_festigkeit(zugblock(12.5), np.ones(2 * 2 * 7))
        assert pruefung.auslastung("mittel") == pytest.approx(1.0, rel=1e-6)
        assert pruefung.in_ordnung

    def test_knapp_darueber_haelt_nicht(self):
        pruefung = pruefe_festigkeit(zugblock(13.0), np.ones(2 * 2 * 7))
        assert pruefung.auslastung("mittel") > 1.0
        assert not pruefung.in_ordnung

    def test_die_fuehrende_mode_wird_benannt(self):
        """Zug in Druckrichtung laeuft gegen Zt -- fuer den Nutzer eine andere
        Massnahme als Schub (anders ausrichten statt mehr Material)."""
        pruefung = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7))
        assert pruefung.schlimmster.mode == "zug_quer"

    def test_der_ort_der_hoechsten_auslastung_steht_drin(self):
        pruefung = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7))
        x, y, z = pruefung.schlimmster.spitze.ort_mm
        assert 0.0 <= x <= 2.0 and 0.0 <= y <= 2.0 and 0.0 <= z <= 7.0


class TestDreiMaterialwerte:
    """Konzept: "mit niedrigem, mittlerem und hohem Wert ... die Auslastung
    erscheint als Bereich"."""

    def test_ohne_streuung_sind_alle_drei_stufen_gleich(self):
        pruefung = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7))
        niedrig, mittel, hoch = pruefung.bereich
        assert niedrig == pytest.approx(mittel) == pytest.approx(hoch)

    def test_mit_streuung_ist_niedrig_am_strengsten(self):
        aufgabe = zugblock(5.0, werkstoff=profil(Streuung(Zt=0.2, S=0.2, G13=0.1)))
        pruefung = pruefe_festigkeit(aufgabe, np.ones(2 * 2 * 7))
        niedrig, mittel, hoch = pruefung.bereich
        assert hoch < mittel < niedrig

    def test_der_niedrige_wert_entscheidet_nicht_sondern_warnt(self):
        """Konzept: "Entschieden wird mit dem mittleren Materialwert ...
        ueberschreitet der Index mit dem niedrigen Wert die Grenze, erscheint
        eine Warnung"."""
        # Mittel knapp unter 1, niedrig darueber: Zt faellt um 20 Prozent.
        aufgabe = zugblock(12.0, werkstoff=profil(Streuung(Zt=0.2, S=0.2, G13=0.0)))
        pruefung = pruefe_festigkeit(aufgabe, np.ones(2 * 2 * 7))
        assert pruefung.auslastung("mittel") < 1.0
        assert pruefung.auslastung("niedrig") > 1.0
        assert pruefung.in_ordnung, "der mittlere Wert entscheidet"
        assert any("niedrig" in w for w in pruefung.warnungen)

    def test_g13_aendert_die_spannungen_und_nicht_nur_die_festigkeit(self):
        """Der Grund fuer drei **Rechnungen** statt einer Division.

        G13 ist ein Steifigkeitswert. Hier streut **nur** G13 und keine
        Festigkeit -- wuerde die Pruefung je Stufe bloss die Festigkeiten
        tauschen, kaemen alle drei Stufen auf denselben Wert. Aufgebracht wird
        Schub auf der Deckflaeche, damit G13 ueberhaupt eingeht; bei reinem
        Zug in z steht G13 nicht in der Rechnung.
        """
        aufgabe = zugblock(
            4.0,
            nelz=11,
            werkstoff=profil(Streuung(G13=0.3)),
            richtung=(1.0, 0.0, 0.0),
        )
        pruefung = pruefe_festigkeit(aufgabe, np.ones(aufgabe.gitter.nel))
        niedrig, mittel, hoch = pruefung.bereich
        assert niedrig != pytest.approx(mittel), "G13 muss die Spannungen ändern"
        assert hoch != pytest.approx(mittel)


class TestBinarisierung:
    """Konzept: "Im Nachweisschritt gilt das binarisierte Ergebnis.
    Zwischendichten werden dort nicht bewertet"."""

    def test_graue_dichten_werden_binarisiert(self):
        """0,6 und 1,0 muessen dasselbe Ergebnis geben."""
        grau = pruefe_festigkeit(zugblock(5.0), np.full(2 * 2 * 7, 0.6))
        voll = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7))
        assert grau.auslastung("mittel") == pytest.approx(voll.auslastung("mittel"))

    def test_unter_der_schwelle_ist_das_element_leer(self):
        """Ein Feld unter der Schwelle laesst nichts zu bewerten uebrig."""
        with pytest.raises(ValueError, match="kein Material"):
            pruefe_festigkeit(zugblock(5.0), np.full(2 * 2 * 7, 0.4))

    def test_die_schwelle_laesst_sich_setzen(self):
        pruefung = pruefe_festigkeit(zugblock(5.0), np.full(2 * 2 * 7, 0.45), schwelle=0.4)
        assert pruefung.auslastung("mittel") > 0.0


class TestAusgenommeneZonen:
    """Pflichttest aus M6: "Der Index in geschuetzten Zonen und
    Lasteinleitungszonen loest keine Neuberechnung aus"."""

    def test_die_lasteinleitungszone_wird_nicht_bewertet(self):
        """Sie waechst aus den Lager- und Kraftknoten plus zwei Lagen."""
        pruefung = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7))
        spitze = pruefung.schlimmster.spitze
        assert spitze.anzahl_ausgenommen > 0
        assert spitze.anzahl_bewertet + spitze.anzahl_ausgenommen == 2 * 2 * 7

    def test_ein_block_der_ganz_in_der_zone_liegt_wird_gemeldet(self):
        """Bei drei Elementlagen reicht die Zone von beiden Seiten durch."""
        with pytest.raises(ValueError, match="Lasteinleitungszone"):
            pruefe_festigkeit(zugblock(5.0, nelz=3), np.ones(2 * 2 * 3))

    def test_geschuetzte_zonen_bleiben_aus_der_entscheidung(self):
        """Sie sind eine Vorgabe des Nutzers -- der Optimierer kann daran
        nichts aendern, also darf ihr Index keine Nachbesserung ausloesen.

        Der Block ist elf Lagen hoch: Die Lasteinleitungszone frisst von jeder
        Seite drei Elementlagen (eine getroffene plus zwei Nachbarlagen), und
        es muss noch etwas uebrig bleiben, wenn eine Lage geschuetzt ist.
        """
        nelz = 11
        nel = 2 * 2 * nelz
        maske = np.zeros((nelz, 2, 2), dtype=bool)
        maske[5, :, :] = True  # eine ganze Lage in der Mitte
        ohne = pruefe_festigkeit(zugblock(5.0, nelz=nelz), np.ones(nel))
        mit = pruefe_festigkeit(zugblock(5.0, nelz=nelz, fest=maske.ravel()), np.ones(nel))
        assert mit.schlimmster.spitze.anzahl_bewertet < ohne.schlimmster.spitze.anzahl_bewertet
        assert mit.auslastung("mittel") == pytest.approx(ohne.auslastung("mittel"), rel=1e-6)

    def test_der_index_in_geschuetzten_zonen_wird_trotzdem_berichtet(self):
        """Konzept: "wird nur als Hinweis auf die Lasteinleitung berichtet"."""
        nelz = 11
        maske = np.zeros((nelz, 2, 2), dtype=bool)
        maske[5, :, :] = True
        pruefung = pruefe_festigkeit(
            zugblock(5.0, nelz=nelz, fest=maske.ravel()), np.ones(2 * 2 * nelz)
        )
        assert pruefung.schlimmster.in_geschuetzt > 0.0


class TestMehrereLastfaelle:
    """Konzept: "Versagensindex je Element und Lastfall"."""

    def test_der_schlimmste_lastfall_entscheidet(self):
        aufgabe = zugblock(5.0)
        gitter = aufgabe.gitter
        stark = flaechenlast_auf_ebene(
            gitter, np.ones(gitter.nel, dtype=bool), 2, gitter.nelz * gitter.h_mm, (0.0, 0.0, 10.0)
        )
        zwei = Aufgabe(
            gitter=gitter,
            material=aufgabe.material,
            zonen=aufgabe.zonen,
            gesperrte_dofs=aufgabe.gesperrte_dofs,
            lastfaelle=(*aufgabe.lastfaelle, Lastfall(2, stark)),
            drucker=aufgabe.drucker,
            ziel=aufgabe.ziel,
        )
        pruefung = pruefe_festigkeit(zwei, np.ones(gitter.nel))
        assert pruefung.schlimmster.lastfall == 2
        assert pruefung.auslastung("mittel") == pytest.approx(10.0 / 25.0 * 2.0, rel=1e-6)

    def test_jeder_lastfall_und_jede_stufe_wird_berichtet(self):
        aufgabe = zugblock(5.0)
        pruefung = pruefe_festigkeit(aufgabe, np.ones(aufgabe.gitter.nel))
        assert len(pruefung.befunde) == len(STUFEN) * len(aufgabe.lastfaelle)


class TestFehlerbehandlung:
    def test_eine_falsche_feldlaenge_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Elemente"):
            pruefe_festigkeit(zugblock(5.0), np.ones(5))

    @pytest.mark.parametrize("schwelle", [0.0, 1.0, -0.5])
    def test_eine_unbrauchbare_schwelle_wird_abgelehnt(self, schwelle):
        with pytest.raises(ValueError, match="Schwelle"):
            pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7), schwelle=schwelle)

    def test_eine_unbekannte_stufe_wird_abgelehnt(self):
        pruefung = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7))
        with pytest.raises(ValueError, match="Stufe"):
            pruefung.auslastung("mittelpraechtig")


class TestNurDieEntscheidendeStufe:
    """Der volle Entwurfsraum braucht nur „mittel“ (Auslastung „vorher“, Spannungsbild).

    16.12.2026: Gerechnet wurden alle drei Stufen, zwei davon las niemand.
    """

    def test_dieselbe_auslastung_wie_mit_allen_stufen(self):
        aufgabe = zugblock(5.0, werkstoff=profil(Streuung(Zt=0.2, S=0.2, G13=0.1)))
        alle = pruefe_festigkeit(aufgabe, np.ones(2 * 2 * 7), verfahren="direkt")
        eine = pruefe_festigkeit(
            aufgabe, np.ones(2 * 2 * 7), verfahren="direkt", stufen=("mittel",)
        )
        assert eine.auslastung() == pytest.approx(alle.auslastung(), rel=1e-12)
        assert eine.nachgiebigkeit == pytest.approx(alle.nachgiebigkeit, rel=1e-12)
        assert {b.stufe for b in eine.befunde} == {"mittel"}

    def test_eine_nicht_gerechnete_stufe_ist_ein_fehler_keine_null(self):
        eine = pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7), stufen=("mittel",))
        with pytest.raises(ValueError, match="nicht gerechnet"):
            eine.auslastung("niedrig")
        with pytest.raises(ValueError, match="nicht gerechnet"):
            _ = eine.bereich

    @pytest.mark.parametrize("stufen", [(), ("niedrig",), ("mittel", "mittelpraechtig")])
    def test_ohne_die_entscheidende_oder_mit_unbekannter_stufe_abgelehnt(self, stufen):
        with pytest.raises(ValueError, match="Stufe"):
            pruefe_festigkeit(zugblock(5.0), np.ones(2 * 2 * 7), stufen=stufen)

    def test_der_volle_entwurfsraum_rechnet_nur_mittel(self):
        from voxwerk.optimize.nachrechnung import pruefe_vollen_entwurfsraum

        voll = pruefe_vollen_entwurfsraum(zugblock(5.0))
        assert {b.stufe for b in voll.befunde} == {"mittel"}


class TestDieNachgiebigkeitDesBinarisiertenModells:
    """Sie faellt in der Pruefung ohnehin an und wird dort herausgegeben.

    Gebraucht wird sie als **Vergleichswert** fuer den Nachweis am
    fertigen Netz. Vorher stand dort die Nachgiebigkeit des grauen
    Entwurfs mit Strafexponent; die Prozentzahl dagegen vermischte
    Strafexponent, Binarisierung, Glaettung und CAD-Schnitt.
    """

    def test_sie_ist_positiv_und_endlich(self):
        aufgabe = zugblock(sigma0=10.0)
        pruefung = pruefe_festigkeit(aufgabe, np.ones(aufgabe.gitter.nel))
        assert pruefung.nachgiebigkeit > 0.0
        assert np.isfinite(pruefung.nachgiebigkeit)

    def test_ohne_befunde_ist_sie_null(self):
        from voxwerk.strength.pruefung import Festigkeitspruefung

        assert Festigkeitspruefung(befunde=(), schwelle=0.5).nachgiebigkeit == 0.0

    def test_sie_summiert_die_lastfaelle_gewichtet(self):
        from voxwerk.strength.auswertung import Spitzenbefund
        from voxwerk.strength.pruefung import Festigkeitspruefung, Stufenbefund

        spitze = Spitzenbefund(
            element=0, wert=0.5, ort_mm=(0.0, 0.0, 0.0), anzahl_bewertet=1, anzahl_ausgenommen=0
        )

        def befund(stufe: str, lastfall: int, c: float, gewicht: float) -> Stufenbefund:
            return Stufenbefund(
                stufe=stufe,
                lastfall=lastfall,
                spitze=spitze,
                mode="zug_laengs",
                in_geschuetzt=0.0,
                nachgiebigkeit=c,
                gewicht=gewicht,
            )

        pruefung = Festigkeitspruefung(
            befunde=(
                befund("mittel", 1, 10.0, 1.0),
                befund("mittel", 2, 4.0, 2.0),
                # Andere Stufen zaehlen nicht mit: Der Wert soll zu der
                # Auslastung passen, die im Bericht steht.
                befund("niedrig", 1, 99.0, 1.0),
            ),
            schwelle=0.5,
        )
        assert pruefung.nachgiebigkeit == pytest.approx(18.0)
