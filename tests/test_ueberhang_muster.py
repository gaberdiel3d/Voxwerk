"""Mustertest des Ueberhangfilters nach Langelaar (2017), Abschnitt 3.1.

Die Arbeit prueft den Filter zuerst an einem **Muster** statt an einer
Optimierung: Ein Blaupausenfeld mit lauter kennzeichnenden Merkmalen geht
hinein, und daneben steht als Bild, was herauskommen muss. Das ist der einzige
Test, der qualitativ zeigt, ob der Filter das Richtige tut -- alle anderen
pruefen Einzelheiten.

Nachgebaut werden die Merkmale, nicht das Bild: senkrechte Linien mit
Bettkontakt (voll und mit Zwischendichte), eine senkrechte Linie **ohne**
Bettkontakt, eine Zickzacklinie mit 45 Grad, ein Portal (ein Block auf einer
einzelnen Saeule), eng stehende waagerechte Linien und ein schwebender Block.

**Jede Erwartung ist hergeleitet, nicht abgelesen.** Ein Element ist druckbar,
wenn in seinem Stuetzbereich eine Schicht tiefer etwas Gedrucktes liegt.
Daraus folgt fuer das Portal eine Treppe von genau einem Element je Schicht --
und genau das wird geprueft, nicht "sieht aus wie 45 Grad".

**Zur Uebertragung von 2D nach 3D.** Unsere Engine kennt nur H8 in drei
Dimensionen; das Muster liegt deshalb in einer Scheibe von einem Element Dicke
in y. Dann fallen zwei der fuenf Stuetzen staendig aus dem Gebiet, und es
bleiben die drei, die Langelaars 2D-Fall auch hat. Zahlengleich ist das
trotzdem nicht: Q wird bei uns aus n_S = 5 gebildet, bei ihm in 2D aus
n_S = 3. Ein gleichmaessiges Feld 0,5 kommt deshalb als 0,4956 heraus statt
als genau 0,5. Fuer einen qualitativen Test ist das ohne Belang -- es steht
hier, damit niemand spaeter einen Fehler sucht, wo keiner ist.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pytest

from strukturoptimierer.core import Gitter, Zonen
from strukturoptimierer.manufacturing import Ueberhangfilter

# --------------------------------------------------------------------------- #
# Das Muster
# --------------------------------------------------------------------------- #

BREITE = 34  # x
DICKE = 1  # y, die Scheibe
HOEHE = 16  # z, die Druckrichtung

VOLL_AM_BETT = 1  # senkrechte Linie, Dichte 1, vom Bett
GRAU_AM_BETT = 3  # senkrechte Linie, Dichte 0,6, vom Bett
OHNE_BETT = 5  # senkrechte Linie, Dichte 1, erst ab Schicht 4
OHNE_BETT_AB = 4
ZICKZACK = (7, 8, 9, 8)  # x-Werte, die sich je Schicht wiederholen
PORTAL_SAEULE = 12  # die einzelne Saeule unter dem Block
PORTAL_BLOCK = (12, 21)  # x von, x bis (ausschliesslich)
PORTAL_UNTERKANTE = 8  # ab dieser Schicht steht der Block
WAAGERECHT = (24, 29)  # x von, x bis
WAAGERECHT_SCHICHTEN = (6, 8)
SCHWEBER_X = (30, 33)
SCHWEBER_Z = (10, 13)

GRAUWERT = 0.6
SCHWELLE = 0.5  # dieselbe Entscheidungsschwelle wie ueberall im Projekt


def muster() -> np.ndarray:
    """Das Blaupausenfeld in der Form (z, y, x)."""
    feld = np.zeros((HOEHE, DICKE, BREITE), dtype=np.float64)

    feld[:, 0, VOLL_AM_BETT] = 1.0
    feld[:, 0, GRAU_AM_BETT] = GRAUWERT
    feld[OHNE_BETT_AB:, 0, OHNE_BETT] = 1.0

    for z in range(HOEHE):
        feld[z, 0, ZICKZACK[z % len(ZICKZACK)]] = 1.0

    feld[:PORTAL_UNTERKANTE, 0, PORTAL_SAEULE] = 1.0
    feld[PORTAL_UNTERKANTE:, 0, PORTAL_BLOCK[0] : PORTAL_BLOCK[1]] = 1.0

    for z in WAAGERECHT_SCHICHTEN:
        feld[z, 0, WAAGERECHT[0] : WAAGERECHT[1]] = 1.0

    feld[SCHWEBER_Z[0] : SCHWEBER_Z[1], 0, SCHWEBER_X[0] : SCHWEBER_X[1]] = 1.0
    return feld


# --------------------------------------------------------------------------- #
# Die beiden Schranken, beide hergeleitet
# --------------------------------------------------------------------------- #


def gesaettigter_rest(filter_: Ueberhangfilter, n_stuetzen: int = 3) -> float:
    """Obere Schranke fuer alles, was der Filter entfernt haben sollte.

    `sqrt(eps)/2` gilt nur fuer die **erste** ungestuetzte Schicht. Danach geht
    der Rest einer Schicht als Stuetzwert in die naechste ein und waechst:
    gemessen 0,0050, dann 0,0087, 0,0116, 0,0141 und so fort. Die Folge

        r_neu = smin(1, smax(r, r, r))

    laeuft aber in einen Fixpunkt, weil `smax` mit Q < P kleine Werte
    schrumpfen laesst und das glatte Minimum nur `sqrt(eps)/2` wieder
    hinzufuegt. Mit den Vorgabewerten liegt er bei 0,0288, also bei knapp
    6 % der Entscheidungsschwelle.

    **Das ist eine echte obere Schranke, keine Faustregel:** Liegen alle drei
    Stuetzen eines Elements auf dem Fixpunkt, kommt genau er wieder heraus.
    Per Induktion kann damit kein Element darueber steigen, dessen Blaupause
    hoechstens 1 ist.

    In der Scheibe von einem Element Dicke sind drei Stuetzen wirksam; Q kommt
    unveraendert aus n_S = 5, wie es die Arbeit am Gebietsrand auch haelt.
    """
    r = 0.0
    for _ in range(1000):
        gross_xi = (n_stuetzen * r**filter_.p) ** (1.0 / filter_.q)
        neu = (
            1.0 + gross_xi - np.sqrt((1.0 - gross_xi) ** 2 + filter_.eps) + np.sqrt(filter_.eps)
        ) / 2.0
        if abs(neu - r) < 1e-15:
            return float(neu)
        r = neu
    raise AssertionError("Der Rest laeuft nicht in einen Fixpunkt -- Formel pruefen.")


class Probe(NamedTuple):
    """Blaupause, gedrucktes Feld und die beiden Schranken."""

    feld: np.ndarray
    xi: np.ndarray
    weg: float  # darunter gilt ein Element als entfernt
    voll: float  # darueber gilt ein Element als erhalten


@pytest.fixture(scope="module")
def probe() -> Probe:
    gitter = Gitter(BREITE, DICKE, HOEHE, h_mm=1.0)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    filter_ = Ueberhangfilter(gitter, zonen, winkel_grad=45.0)
    feld = muster()
    xi = filter_.gedruckte_dichte(feld.ravel()).reshape((HOEHE, DICKE, BREITE))
    return Probe(
        feld=feld,
        xi=xi,
        weg=gesaettigter_rest(filter_),
        voll=1.0 - float(np.sqrt(filter_.eps)) / 2.0,
    )


# --------------------------------------------------------------------------- #
# Die Merkmale einzeln
# --------------------------------------------------------------------------- #


class TestMusterMerkmale:
    def test_die_senkrechte_linie_am_bett_bleibt_ganz(self, probe: Probe):
        """Jede Schicht stuetzt die naechste senkrecht -- nichts darf fehlen."""
        assert np.all(probe.xi[:, 0, VOLL_AM_BETT] >= probe.voll)

    def test_die_linie_ohne_bettkontakt_verschwindet(self, probe: Probe):
        """Unter Schicht 4 ist nichts, also kann darueber nichts entstehen."""
        assert np.all(probe.feld[OHNE_BETT_AB:, 0, OHNE_BETT] == 1.0)
        saeule = probe.xi[:, 0, OHNE_BETT]
        assert np.all(saeule < SCHWELLE)
        assert np.all(saeule <= probe.weg + 1e-12)

    def test_die_zwischendichte_verblasst_nach_dem_gesetz(self, probe: Probe):
        """Langelaar: duennere und weniger dichte Linien verblassen nach oben.

        Mit Q < P ist `smax(a, 0, 0) = a^(P/Q)` und damit fuer a < 1 kleiner
        als a. Hier laesst sich das nicht nur qualitativ pruefen, sondern
        **exakt vorhersagen**: Die Nachbarn der Saeule sind praktisch null, und
        ihr Beitrag `r^40` ist gegen `0,6^40` bedeutungslos. Von der Summe im
        glatten Maximum bleibt also nur der eigene Wert, und die Schichtfolge
        lautet

            r_neu = smin(a, r^(P/Q)).

        Geprueft wird gegen diese Folge, nicht gegen eine abgelesene Zahl.
        """
        filter_ = Ueberhangfilter(
            Gitter(BREITE, DICKE, HOEHE, h_mm=1.0),
            Zonen(
                aktiv=np.ones(BREITE * DICKE * HOEHE, dtype=bool),
                fest=np.zeros(BREITE * DICKE * HOEHE, dtype=bool),
                leer=np.zeros(BREITE * DICKE * HOEHE, dtype=bool),
            ),
        )
        r = GRAUWERT
        erwartet = [r]
        for _ in range(HOEHE - 1):
            gross_xi = r ** (filter_.p / filter_.q)
            r = (
                GRAUWERT
                + gross_xi
                - np.sqrt((GRAUWERT - gross_xi) ** 2 + filter_.eps)
                + np.sqrt(filter_.eps)
            ) / 2.0
            erwartet.append(r)

        saeule = probe.xi[:, 0, GRAU_AM_BETT]
        assert saeule == pytest.approx(erwartet, abs=1e-12)
        assert np.all(np.diff(saeule) < 0.0)  # streng fallend

    def test_eine_graue_saeule_ueberlebt_die_binarisierung_nicht_beliebig_hoch(self, probe: Probe):
        """Die Folge der Konsequenz: Irgendwann faellt sie unter 0,5.

        Das ist keine Panne, sondern die Absicht hinter Q < P -- der Filter
        soll fuer **volles** Material exakt sein und Zwischendichten
        bestrafen. Festgehalten wird, dass es wirklich passiert, damit
        niemand spaeter eine verschwundene graue Rippe fuer einen Fehler haelt.
        """
        saeule = probe.xi[:, 0, GRAU_AM_BETT]
        assert saeule[0] > SCHWELLE
        assert saeule[-1] < SCHWELLE

    def test_die_zickzacklinie_bleibt_ganz(self, probe: Probe):
        """Ein Versatz von einem Element je Schicht ist genau 45 Grad."""
        for z in range(HOEHE):
            x = ZICKZACK[z % len(ZICKZACK)]
            assert probe.xi[z, 0, x] >= probe.voll, f"Schicht {z}, x = {x}"

    def test_die_waagerechten_linien_verschwinden(self, probe: Probe):
        """Sie haengen frei.

        Beim FDM waeren das **Bruecken** -- aber nur, wenn sie an beiden Enden
        auf etwas stehen. Diese hier stehen auf nichts, also faellt auch der
        Brueckenterm nicht darauf herein: Er verlangt zwei Anker, und Anker
        muessen selbst von unten getragen sein. Der Test gilt deshalb
        unveraendert weiter, auch mit Brueckenlaenge groesser null.

        Wie sich eine richtig verankerte Bruecke verhaelt, steht in
        `test_bruecken.py`.
        """
        for z in WAAGERECHT_SCHICHTEN:
            linie = probe.xi[z, 0, WAAGERECHT[0] : WAAGERECHT[1]]
            assert np.all(linie < SCHWELLE)
            assert np.all(linie <= probe.weg + 1e-12)

    def test_der_schwebende_block_verschwindet(self, probe: Probe):
        block = probe.xi[SCHWEBER_Z[0] : SCHWEBER_Z[1], 0, SCHWEBER_X[0] : SCHWEBER_X[1]]
        assert np.all(block < SCHWELLE)
        assert np.all(block <= probe.weg + 1e-12)


# --------------------------------------------------------------------------- #
# Das Portal: hier ist die 45-Grad-Regel exakt nachrechenbar
# --------------------------------------------------------------------------- #


class TestPortal:
    """Ein Block auf einer einzelnen Saeule.

    Hergeleitet: In der untersten Blockschicht ist nur gestuetzt, was neben der
    Saeule liegt, also x = 12 und 13 (x = 11 gehoert nicht zum Block). Jede
    weitere Schicht reicht genau ein Element weiter, weil der Stuetzbereich
    einen Nachbarn links und rechts umfasst. In Schicht `PORTAL_UNTERKANTE + k`
    steht damit Material von x = 12 bis x = 13 + k -- die 45-Grad-Treppe, die
    Langelaar in seinem Bild zeigt.
    """

    @staticmethod
    def rechte_kante(k: int) -> int:
        """Bis zu welchem x die Schicht `PORTAL_UNTERKANTE + k` gedruckt ist."""
        return min(PORTAL_SAEULE + 1 + k, PORTAL_BLOCK[1] - 1)

    def test_die_saeule_traegt(self, probe: Probe):
        assert np.all(probe.xi[:PORTAL_UNTERKANTE, 0, PORTAL_SAEULE] >= probe.voll)

    def test_die_treppe_waechst_um_genau_ein_element_je_schicht(self, probe: Probe):
        for k in range(HOEHE - PORTAL_UNTERKANTE):
            z = PORTAL_UNTERKANTE + k
            bis = self.rechte_kante(k)
            steht = probe.xi[z, 0, PORTAL_BLOCK[0] : bis + 1]
            assert np.all(steht >= probe.voll), f"Schicht {z}: Material fehlt bis x = {bis}"
            fehlt = probe.xi[z, 0, bis + 1 : PORTAL_BLOCK[1]]
            assert np.all(fehlt < SCHWELLE), f"Schicht {z}: Material ueber x = {bis} hinaus"
            assert np.all(fehlt <= probe.weg + 1e-12)

    def test_die_oberste_schicht_ist_wieder_voll(self, probe: Probe):
        """Der Block ist so bemessen, dass die Treppe oben genau ankommt.

        Faellt dieser Test, stimmt die Geometrie des Musters nicht mehr mit der
        Herleitung ueberein -- dann ist das Muster zu berichtigen, nicht der
        Filter.
        """
        assert self.rechte_kante(HOEHE - PORTAL_UNTERKANTE - 1) == PORTAL_BLOCK[1] - 1
        assert np.all(probe.xi[-1, 0, PORTAL_BLOCK[0] : PORTAL_BLOCK[1]] >= probe.voll)

    def test_der_ueberhang_entspricht_dem_eingestellten_winkel(self, probe: Probe):
        """Die Treppe ist eins hoch und eins breit, also 45 Grad."""
        breiten = [
            int(np.count_nonzero(probe.xi[PORTAL_UNTERKANTE + k, 0, :] >= probe.voll))
            for k in range(3)
        ]
        zuwachs = np.diff(breiten)
        assert np.all(zuwachs == 1), f"Breitenzuwachs je Schicht: {zuwachs}"


# --------------------------------------------------------------------------- #
# Eigenschaften, die beim Bauen dieses Tests ans Licht kamen
# --------------------------------------------------------------------------- #


class TestRestverhalten:
    """Der Filter hinterlaesst neben Material nie eine exakte Null.

    Das faellt beim Mustertest auf und ist keine Panne, sondern eine
    Eigenschaft der glatten Operatoren: Das glatte Minimum laesst bei
    ungleichen Eingaben `sqrt(eps)/2` stehen, und der Stuetzbereich umfasst
    die Nachbarn links und rechts -- der Rest wandert also je Schicht um ein
    Element zur Seite und nach oben weiter. Beschraenkt ist er trotzdem.
    """

    def test_der_rest_bleibt_unter_der_hergeleiteten_schranke(self, probe: Probe):
        leer = probe.feld < 1e-12
        assert np.all(probe.xi[leer] <= probe.weg + 1e-12)

    def test_der_rest_bleibt_weit_unter_der_entscheidungsschwelle(self, probe: Probe):
        """Damit ist er fuer das Ergebnis ohne Belang: Binarisiert wird bei 0,5."""
        assert probe.weg < SCHWELLE / 10.0

    def test_neben_einer_vollen_saeule_entsteht_kein_material(self, probe: Probe):
        """Die seitliche Wanderung darf keine Null bleiben, aber nie Material werden."""
        nachbarn = probe.xi[:, 0, VOLL_AM_BETT + 1]
        assert np.all(probe.feld[:, 0, VOLL_AM_BETT + 1] == 0.0)
        assert np.any(nachbarn > 0.0)
        assert np.all(nachbarn < SCHWELLE)


# --------------------------------------------------------------------------- #
# Die Gegenprobe
# --------------------------------------------------------------------------- #


class TestGegenprobe:
    def test_der_filter_fuegt_nirgends_material_hinzu(self, probe: Probe):
        """Die gedruckte Dichte darf die gewuenschte nirgends uebersteigen.

        Bis auf den Rest des glatten Minimums -- Langelaar nennt dafuer eine
        Schranke von 0,5 % bei eps = 1e-4, und `sqrt(eps)/2` ist genau das.
        """
        schranke = 1.0 - probe.voll
        assert np.all(probe.xi <= probe.feld + schranke + 1e-12)

    def test_der_filter_entfernt_wirklich_etwas(self, probe: Probe):
        """Belegt, dass der Test ueberhaupt etwas prueft.

        Ohne diese Probe koennte das Muster so gewaehlt sein, dass der Filter
        gar nichts zu tun hat und alle Tests oben trivial bestehen. Die
        erwartete Zahl folgt aus dem **Muster**, nicht aus dem Ergebnis: die
        Saeule ohne Bettkontakt, beide waagerechten Linien und der schwebende
        Block muessen vollstaendig verschwinden.
        """
        mindestens = (
            (HOEHE - OHNE_BETT_AB)
            + len(WAAGERECHT_SCHICHTEN) * (WAAGERECHT[1] - WAAGERECHT[0])
            + (SCHWEBER_Z[1] - SCHWEBER_Z[0]) * (SCHWEBER_X[1] - SCHWEBER_X[0])
        )
        entfernt = int(np.count_nonzero((probe.feld > SCHWELLE) & (probe.xi < SCHWELLE)))
        assert entfernt >= mindestens, f"nur {entfernt} entfernt, mindestens {mindestens} erwartet"
