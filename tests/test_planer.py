# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests des Planers.

Konzept, "Regeln fuer die Numerik": "Vor jedem Lauf schaetzt ein Planer
Elementzahl, Freiheitsgrade, Speicher und Zeit; die Zeitschaetzung wird aus
einem kurzen Kalibrierlauf auf dem Rechner abgeleitet, nicht aus Annahmen."

Der Satz teilt die Aufgabe, und die Tests folgen der Teilung.

**Ausrechenbar** sind Elementzahl, Freiheitsgrade und die Groesse der
Systemmatrix. Dafuer gibt es geschlossene Formeln, und die Tests pruefen sie
gegen die wirklich aufgebaute Matrix -- nicht gegen sich selbst.

**Gemessen** sind Zeit und Speicher. Dort pruefen die Tests nicht den Wert,
der von der Maschine abhaengt, sondern das Verhalten des Verfahrens: dass es
ohne Messpunkte nichts behauptet, dass es ein bekanntes Potenzgesetz
zurueckgewinnt, und dass es warnt, sobald das Ziel ausserhalb des gemessenen
Bereichs liegt.

Der letzte Punkt ist aus Schaden gelernt. Fehler 40 in `arbeitsstand.md`: Ein
Kostenmodell, angepasst auf 2.250 bis 11.532 Elemente, wurde auf 58.000
angewandt. Gemessen lagen die Kosten je Element dort 35 bis 100 Prozent
hoeher; aus geschaetzten 3,6 Stunden wurden 5,2. **Eine Schaetzung ohne ihren
Gueltigkeitsbereich ist eine Zahl ohne Aussage**, und deshalb traegt jede
Schaetzung hier ihren Messbereich und ihre Streckung mit sich.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.config.material import Festigkeiten
from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import OrthotropeKennwerte, Werkstoffprofil, steifigkeit
from voxwerk.optimize import Konstanten
from voxwerk.optimize.planer import (
    ANLAUF_UNTERSCHAETZUNG,
    STRECKUNG_WARNUNG,
    Groessen,
    Messpunkt,
    Schaetzung,
    aus_zeiten,
    groessen,
    matrixeintraege,
    miss,
    plane,
    potenzgesetz,
    schaetze,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def kragbalken(
    nelx: int = 8,
    nely: int = 4,
    nelz: int = 3,
    *,
    h: float = 1.0,
    mit_zonen: bool = False,
) -> Aufgabe:
    """Ein kleiner eingespannter Balken, Last am freien Ende unten."""
    gitter = Gitter(nelx, nely, nelz, h_mm=h)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()

    if mit_zonen:
        mitten = gitter.elementmittelpunkte()
        fest = mitten[:, 0] > (nelx - 1.5) * h
        leer = (mitten[:, 0] < 1.5 * h) & (mitten[:, 1] > (nely - 1.5) * h)
    else:
        fest = np.zeros(nel, dtype=bool)
        leer = np.zeros(nel, dtype=bool)

    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx * h - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size

    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(aktiv=~(fest | leer), fest=fest, leer=leer),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=1.5,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=50.0),
    )


# --------------------------------------------------------------------------- #
# Die ausrechenbare Haelfte
# --------------------------------------------------------------------------- #


class TestGroessen:
    """Was ohne jede Messung feststeht, muss auf das Element genau stimmen."""

    def test_elemente_knoten_und_freiheitsgrade(self):
        g = groessen(kragbalken(8, 4, 3))
        assert g.elemente == 8 * 4 * 3
        assert g.knoten == 9 * 5 * 4
        assert g.freiheitsgrade == 3 * 9 * 5 * 4

    def test_aktive_elemente_zaehlen_nur_den_entwurfsraum(self):
        """Feste und leere Zonen sind keine Entwurfsvariablen.

        Die Zahl der Variablen bestimmt, was MMA zu tun hat -- sie ist eine
        andere Groesse als die Elementzahl des Gitters und wird getrennt
        ausgewiesen.
        """
        aufgabe = kragbalken(8, 4, 3, mit_zonen=True)
        g = groessen(aufgabe)
        assert g.elemente == 96
        assert g.aktive_elemente == int(aufgabe.zonen.aktiv.sum())
        assert g.aktive_elemente < g.elemente

    def test_freie_freiheitsgrade_ziehen_die_lager_ab(self):
        aufgabe = kragbalken(8, 4, 3)
        g = groessen(aufgabe)
        gesperrt = np.unique(aufgabe.gesperrte_dofs).size
        assert g.freie_freiheitsgrade == g.freiheitsgrade - gesperrt
        assert gesperrt > 0

    def test_die_lastfaelle_werden_gezaehlt(self):
        """Jeder Lastfall kostet eine eigene rechte Seite je Iteration."""
        assert groessen(kragbalken()).lastfaelle == 1


class TestMatrixeintraege:
    """Die Zahl der Nichtnullen steht geschlossen da und wird nachgemessen."""

    @pytest.mark.parametrize(
        ("nelx", "nely", "nelz"),
        [(1, 1, 1), (2, 1, 1), (3, 2, 1), (4, 3, 2), (5, 5, 5)],
    )
    def test_die_formel_trifft_die_aufgebaute_matrix(self, nelx, nely, nelz):
        """Gegen die Wirklichkeit, nicht gegen die eigene Herleitung.

        Ein Knoten koppelt an alle Knoten, mit denen er sich ein Element
        teilt -- in einem Quadergitter an die bis zu 27 Nachbarn im Index.
        Je Knotenpaar stehen 9 Eintraege (3 x 3 Freiheitsgrade). Das ergibt
        `9 * Produkt(3 * (n_d + 1) - 2)`. Ob die Herleitung stimmt, kann nur
        die zusammengebaute Matrix sagen.
        """
        gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
        operator = FEOperator(gitter, steifigkeit(PLA), gitter.freiheitsgrade(np.array([0])))
        k = operator.zusammenbauen_ohne_lager(np.ones(gitter.nel))
        assert matrixeintraege(gitter) == k.nnz

    def test_ein_einzelnes_element(self):
        """Acht Knoten, alle miteinander gekoppelt: 24 x 24 = 576."""
        assert matrixeintraege(Gitter(1, 1, 1, h_mm=1.0)) == 576

    def test_leere_zonen_aendern_nichts(self):
        """SIMP laesst leere Elemente mit `E_min` in der Matrix stehen.

        Sonst waere sie singulaer. Die Formel darf also **nicht** die
        aktiven Elemente zaehlen -- sie zaehlt das Gitter. Geprueft an einer
        Aufgabe mit festen und leeren Zonen gegen dieselbe ohne.
        """
        aufgabe = kragbalken(8, 4, 3, mit_zonen=True)
        gitter = aufgabe.gitter
        assert groessen(aufgabe).aktive_elemente < gitter.nel

        # Die Matrix mit den leeren Elementen bei `E_min` -- so, wie die
        # Schleife sie baut.
        dichte = np.where(aufgabe.zonen.leer, 0.0, 1.0)
        operator = FEOperator(gitter, steifigkeit(PLA), gitter.freiheitsgrade(np.array([0])))
        k = operator.zusammenbauen_ohne_lager(
            simp_skalierung(dichte, e_min=1e-9, strafexponent=3.0)
        )
        assert matrixeintraege(gitter) == k.nnz

    def test_der_speicher_der_matrix_folgt_aus_den_eintraegen(self):
        g = groessen(kragbalken(4, 3, 2))
        erwartet = g.matrixeintraege * 12 / 1024**2  # 8 Byte Wert + 4 Byte Index
        assert g.matrixspeicher_mb == pytest.approx(erwartet)


# --------------------------------------------------------------------------- #
# Die gemessene Haelfte: das Potenzgesetz
# --------------------------------------------------------------------------- #


class TestPotenzgesetz:
    """Die Anpassung muss ein bekanntes Gesetz genau zurueckgeben."""

    def test_ein_bekanntes_gesetz_wird_getroffen(self):
        x = np.array([1000.0, 4000.0, 16000.0])
        y = 3.0e-5 * x**1.2
        a, b = potenzgesetz(x, y)
        assert a == pytest.approx(3.0e-5, rel=1e-9)
        assert b == pytest.approx(1.2, rel=1e-9)

    def test_zwei_punkte_genuegen(self):
        x = np.array([500.0, 5000.0])
        y = 2.0 * x**0.8
        a, b = potenzgesetz(x, y)
        assert a == pytest.approx(2.0, rel=1e-9)
        assert b == pytest.approx(0.8, rel=1e-9)

    def test_ein_einzelner_punkt_wird_abgelehnt(self):
        """Durch einen Punkt gehen unendlich viele Potenzgesetze."""
        with pytest.raises(ValueError, match="zwei"):
            potenzgesetz(np.array([1000.0]), np.array([1.0]))

    def test_gleiche_groessen_werden_abgelehnt(self):
        with pytest.raises(ValueError, match="verschieden"):
            potenzgesetz(np.array([1000.0, 1000.0]), np.array([1.0, 2.0]))

    def test_nicht_positive_werte_werden_abgelehnt(self):
        """Der Logarithmus braucht positive Zahlen; eine Zeit von 0 ist keine."""
        with pytest.raises(ValueError, match="positiv"):
            potenzgesetz(np.array([100.0, 200.0]), np.array([1.0, 0.0]))


# --------------------------------------------------------------------------- #
# Die Schaetzung
# --------------------------------------------------------------------------- #


def messpunkt(elemente: int, sekunden: float, speicher_mb: float = 1.0) -> Messpunkt:
    """Ein Messpunkt von Hand, fuer die Tests der Rechenwege.

    `aus_dem_anlauf=False`, weil diese Punkte keine Herkunft haben: Sie
    pruefen das Rechnen, nicht die Herkunft der Zahlen. Die Warnung zum
    Anlauf hat ihre eigenen Tests.
    """
    return Messpunkt(
        elemente=elemente,
        freiheitsgrade=3 * elemente,
        sekunden_je_iteration=sekunden,
        loeserspeicher_mb=speicher_mb,
        sekunden_je_iteration_einzeln=(sekunden,),
        erste_iteration_sekunden=sekunden,
        aus_dem_anlauf=False,
    )


def ziel(elemente: int) -> Groessen:
    """Eine Zielgroesse von Hand; nur `elemente` geht in die Schaetzung ein."""
    seite = max(int(round(elemente ** (1 / 3))), 1)
    return groessen(kragbalken(seite, seite, seite))


class TestSchaetzung:
    def test_am_gemessenen_punkt_steht_die_messung(self):
        """Keine Anpassung darf den Punkt verfehlen, an dem gemessen wurde."""
        punkte = [messpunkt(1000, 0.5), messpunkt(8000, 4.0)]
        s = schaetze(punkte, ziel=ziel(1000), iterationen=10)
        assert s.sekunden_je_iteration == pytest.approx(0.5, rel=1e-9)

    def test_ein_einzelner_punkt_an_der_zielgroesse_genuegt(self):
        """Der Normalfall "kurzer Lauf am echten Teil" braucht keine Anpassung."""
        g = ziel(1000)
        s = schaetze([messpunkt(g.elemente, 2.0)], ziel=g, iterationen=50)
        assert s.sekunden_je_iteration == pytest.approx(2.0)
        assert s.streckung == pytest.approx(1.0)
        assert s.warnungen == ()

    def test_ein_einzelner_punkt_anderer_groesse_wird_abgelehnt(self):
        """Eine Messung sagt nichts ueber eine andere Groesse.

        Genau das war Fehler 40: ein Modell, aus kleinen Laeufen gewonnen,
        auf das Fuenffache angewandt.
        """
        with pytest.raises(ValueError, match="einzelne Messung"):
            schaetze([messpunkt(1000, 2.0)], ziel=ziel(27000), iterationen=50)

    def test_ohne_messpunkt_keine_schaetzung(self):
        with pytest.raises(ValueError, match="kein Messpunkt"):
            schaetze([], ziel=ziel(1000), iterationen=50)

    def test_die_gesamtzeit_ist_zeit_mal_iterationen(self):
        g = ziel(1000)
        s = schaetze([messpunkt(g.elemente, 1.5)], ziel=g, iterationen=120)
        assert s.sekunden_gesamt == pytest.approx(180.0)

    def test_ohne_iterationen_keine_schaetzung(self):
        g = ziel(1000)
        with pytest.raises(ValueError, match="mindestens eine Iteration"):
            schaetze([messpunkt(g.elemente, 1.5)], ziel=g, iterationen=0)

    def test_linearer_aufwand_wird_linear_verlaengert(self):
        """Bei Exponent 1 kostet das Doppelte an Elementen das Doppelte."""
        punkte = [messpunkt(1000, 1.0), messpunkt(2000, 2.0)]
        s = schaetze(punkte, ziel=ziel(1728), iterationen=1)
        assert s.sekunden_je_iteration == pytest.approx(1.728, rel=1e-6)

    def test_jenseits_des_messbereichs_wird_gewarnt(self):
        punkte = [messpunkt(1000, 1.0), messpunkt(2000, 2.0)]
        weit = ziel(27000)
        s = schaetze(punkte, ziel=weit, iterationen=10)
        assert s.streckung > STRECKUNG_WARNUNG
        assert s.warnungen, "außerhalb des Messbereichs muss gewarnt werden"

    def test_die_warnung_nennt_den_faktor_und_die_richtung(self):
        """Wer die Warnung liest, muss wissen, wie weit und wohin sie irrt."""
        punkte = [messpunkt(1000, 1.0), messpunkt(2000, 2.0)]
        s = schaetze(punkte, ziel=ziel(27000), iterationen=10)
        text = " ".join(s.warnungen)
        assert f"{s.streckung:.1f}" in text
        assert "untere" in text.lower() or "mindestens" in text.lower()

    def test_innerhalb_des_messbereichs_keine_warnung(self):
        punkte = [messpunkt(1000, 1.0), messpunkt(27000, 27.0)]
        s = schaetze(punkte, ziel=ziel(8000), iterationen=10)
        assert s.streckung <= 1.0
        assert s.warnungen == ()

    def test_unter_dem_messbereich_wird_auch_gewarnt(self):
        """Nach unten ist es die harmlose Richtung, aber auch ausserhalb.

        Die Streckung bleibt klein -- sie misst gegen den **groessten**
        Messpunkt. Wer nur auf sie sieht, haelt eine Verlaengerung nach
        unten fuer gedeckt.
        """
        punkte = [messpunkt(8000, 8.0), messpunkt(27000, 27.0)]
        s = schaetze(punkte, ziel=ziel(1000), iterationen=10)
        assert s.streckung < 1.0
        assert any("unter" in w for w in s.warnungen)

    def test_der_text_nennt_messbereich_und_streckung(self):
        punkte = [messpunkt(1000, 1.0), messpunkt(2000, 2.0)]
        s = schaetze(punkte, ziel=ziel(27000), iterationen=10)
        text = s.als_text()
        assert "1000" in text.replace(".", "") or "1.000" in text
        assert "Messbereich" in text


# --------------------------------------------------------------------------- #
# Der Kalibrierlauf am echten Modell
# --------------------------------------------------------------------------- #


class TestKalibrierlauf:
    """`miss` faehrt wirklich ein paar Iterationen der echten Schleife."""

    def test_der_messpunkt_passt_zur_aufgabe(self):
        aufgabe = kragbalken(6, 3, 2)
        punkt = miss(aufgabe, iterationen=3)
        assert punkt.elemente == aufgabe.gitter.nel
        assert punkt.freiheitsgrade == aufgabe.gitter.ndof
        assert punkt.sekunden_je_iteration > 0.0
        assert punkt.loeserspeicher_mb > 0.0

    def test_jede_iteration_wird_einzeln_festgehalten(self):
        """Drei Iterationen, drei Zeiten -- der Mittelwert allein verdeckt zu viel."""
        punkt = miss(kragbalken(6, 3, 2), iterationen=3)
        assert len(punkt.sekunden_je_iteration_einzeln) == 3
        assert all(s > 0.0 for s in punkt.sekunden_je_iteration_einzeln)

    def test_die_erste_iteration_zaehlt_nicht_mit(self):
        """Sie traegt den einmaligen Aufbau und ist kein Mass fuer den Lauf.

        Der ausgewiesene Wert muss aus den **spaeteren** Iterationen kommen;
        gepruefft wird das am Median der Zeiten ohne die erste.
        """
        punkt = miss(kragbalken(6, 3, 2), iterationen=4)
        spaeter = sorted(punkt.sekunden_je_iteration_einzeln[1:])
        median = (
            spaeter[len(spaeter) // 2]
            if len(spaeter) % 2
            else ((spaeter[len(spaeter) // 2 - 1] + spaeter[len(spaeter) // 2]) / 2)
        )
        assert punkt.sekunden_je_iteration == pytest.approx(median)
        assert punkt.erste_iteration_sekunden == punkt.sekunden_je_iteration_einzeln[0]

    def test_eine_einzige_iteration_reicht_nicht(self):
        """Ohne eine zweite bliebe nur der Aufbau uebrig."""
        with pytest.raises(ValueError, match="mindestens zwei"):
            miss(kragbalken(4, 2, 2), iterationen=1)


class TestAnlaufwarnung:
    """Die ersten Iterationen eines Laufs sind billiger als der Lauf.

    **Gemessen, nicht vermutet.** `spikes/planer_abweichung.py` am Kragarm
    mit 9.920 Elementen: Die ersten vier Iterationen ergaben 1,225 s, der
    Median ueber alle 137 gefahrenen 1,638 s -- 34 Prozent mehr. Je Block
    von 25 Iterationen stieg die Zeit von 1,314 auf 1,794 s und pendelte
    sich bei rund 1,6 s ein. Der Grund steht im Konzept: Die Loesungszeit
    "verschlechtert sich durch Hohlraeume (E_min)", und Hohlraeume entstehen
    erst im Lauf.

    Der erste Entwurf dieses Moduls hatte diese Warnung **nicht**, und drei
    Tests hielten ausdruecklich fest, dass eine Messung an der Zielgroesse
    warnungsfrei sei. Die Messung hat das widerlegt.
    """

    def test_eine_messung_aus_dem_anlauf_warnt(self):
        g = ziel(1000)
        s = schaetze([aus_zeiten([2.0, 1.0, 1.0, 1.0], g)], ziel=g, iterationen=150)
        assert any("Anfang" in w for w in s.warnungen)

    def test_die_warnung_nennt_die_gemessene_groessenordnung(self):
        g = ziel(1000)
        s = schaetze([aus_zeiten([2.0, 1.0, 1.0, 1.0], g)], ziel=g, iterationen=150)
        text = " ".join(s.warnungen)
        assert f"{100 * ANLAUF_UNTERSCHAETZUNG:.0f}" in text
        assert "untere Schranke" in text

    def test_wer_den_ganzen_lauf_gemessen_hat_wird_nicht_gewarnt(self):
        """Dann ist die Zahl keine untere Schranke mehr, sondern die Zahl."""
        g = ziel(1000)
        zeiten = [2.0] + [1.0] * 149
        s = schaetze([aus_zeiten(zeiten, g, aus_dem_anlauf=False)], ziel=g, iterationen=150)
        assert not any("Anfang" in w for w in s.warnungen)

    def test_wer_nicht_weiter_rechnet_als_er_gemessen_hat_wird_nicht_gewarnt(self):
        g = ziel(1000)
        s = schaetze([aus_zeiten([2.0, 1.0, 1.0, 1.0], g)], ziel=g, iterationen=4)
        assert not any("Anfang" in w for w in s.warnungen)


class TestAusZeiten:
    """Der Weg fuer einen Lauf, der schon rechnet.

    Ein laufender Lauf stoppt seine Iterationen ohnehin. Wer daraus
    schaetzt, zahlt nichts -- ein eigener Kalibrierlauf waere bei 150
    Iterationen rund drei Prozent Rechenzeit fuer eine Zahl, die schon da
    ist.
    """

    def test_die_erste_zeit_wird_verworfen_und_der_rest_gemittelt(self):
        g = ziel(1000)
        punkt = aus_zeiten([9.0, 2.0, 3.0, 4.0], g)
        assert punkt.sekunden_je_iteration == pytest.approx(3.0)
        assert punkt.erste_iteration_sekunden == pytest.approx(9.0)
        assert punkt.aufschlag_der_ersten == pytest.approx(3.0)

    def test_der_median_laesst_sich_von_einem_ausreisser_nicht_ziehen(self):
        g = ziel(1000)
        ruhig = aus_zeiten([5.0, 2.0, 2.0, 2.0, 2.0], g).sekunden_je_iteration
        gestoert = aus_zeiten([5.0, 2.0, 2.0, 2.0, 60.0], g).sekunden_je_iteration
        assert gestoert == pytest.approx(ruhig)

    def test_eine_einzige_zeit_reicht_nicht(self):
        with pytest.raises(ValueError, match="mindestens"):
            aus_zeiten([1.0], ziel(1000))

    def test_eine_zeit_von_null_wird_abgelehnt(self):
        """Eine gemessene Null heisst, dass die Uhr zu grob war."""
        with pytest.raises(ValueError, match="null"):
            aus_zeiten([1.0, 0.0], ziel(1000))

    def test_ohne_faktorisierung_bleibt_der_speicher_offen(self):
        punkt = aus_zeiten([2.0, 1.0, 1.0], ziel(1000))
        assert punkt.loeserspeicher_mb is None

    def test_dann_nennt_die_schaetzung_nur_die_matrix_und_sagt_es(self):
        """Keine stille Ersatzzahl -- eine untere Schranke, die sich meldet."""
        g = ziel(1000)
        s = schaetze([aus_zeiten([2.0, 1.0, 1.0], g)], ziel=g, iterationen=10)
        assert s.speicher_mb == pytest.approx(g.matrixspeicher_mb)
        assert any("Löser" in w for w in s.warnungen)


class TestPlane:
    """Der Weg, den das Konzept mit "vor jedem Lauf" meint."""

    def test_die_schaetzung_ist_vollstaendig(self):
        aufgabe = kragbalken(6, 3, 2)
        s = plane(aufgabe, konstanten=Konstanten(max_iterationen=40), kalibrier_iterationen=3)
        assert isinstance(s, Schaetzung)
        assert s.groessen.elemente == aufgabe.gitter.nel
        assert s.iterationen == 40
        assert s.sekunden_gesamt == pytest.approx(40 * s.sekunden_je_iteration)
        assert s.speicher_mb > 0.0

    def test_am_echten_teil_gemessen_gibt_es_keine_streckung(self):
        """Gemessen wird an der Zielgroesse selbst -- also wird nicht gestreckt.

        Warnungsfrei ist die Schaetzung deshalb **nicht**: Sie misst den
        Anlauf und rechnet auf den ganzen Lauf hoch. Der erste Entwurf
        behauptete hier Warnungsfreiheit; die Messung in
        `spikes/planer_abweichung.py` hat das widerlegt.
        """
        s = plane(kragbalken(6, 3, 2), kalibrier_iterationen=3)
        assert s.streckung == pytest.approx(1.0)
        assert not any("Messpunkt" in w for w in s.warnungen)
        assert any("Anfang" in w for w in s.warnungen)

    def test_der_text_nennt_alle_vier_geforderten_groessen(self):
        """Konzept: Elementzahl, Freiheitsgrade, Speicher und Zeit."""
        text = plane(kragbalken(6, 3, 2), kalibrier_iterationen=3).als_text()
        for wort in ("Elemente", "Freiheitsgrade", "Speicher", "Zeit"):
            assert wort in text
