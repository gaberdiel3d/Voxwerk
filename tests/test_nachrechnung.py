# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zur Volumen-Nachrechnung (M6, Schritt 5).

Konzept, "Ablauf" Schritt 5: "Liegt der bewertete Index ... ueber der Grenze
oder war die Bedingung nicht erfuellbar, rechnet das Programm bis zu dreimal
mit geringerer Gewichtsreduktion neu (Warmstart) und schlaegt dem Nutzer die
hoechste Reduktion vor, die haelt. Der erste Lauf bleibt gespeichert, das Ziel
wird nie still geaendert."

Konzept, "Vorgaben": "Neuberechnung mit V_neu = V * (1 + 0,5 * (r - 1)),
r = Index geteilt durch die Grenze, mit Warmstart, hoechstens drei
Durchlaeufe. Das Ergebnis ist ein Vorschlag an den Nutzer, das Ziel wird nicht
still geaendert. Heuristik ohne Konvergenzgarantie."

**Warum die Regel als eigene Funktionen geprueft wird und nicht nur am Lauf.**
Ein Durchlauf kostet 150 Iterationen. Die Entscheidungen -- wann abgebrochen wird,
welches Volumen als naechstes drankommt, welcher Durchlauf am Ende empfohlen
wird -- sind hier in Millisekunden pruefbar. Nur der Zusammenbau laeuft einmal
echt durch.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from hilfen import alte_mindestdicke_regel
from test_kette_mit_filter import aufgabe as kragarm

from voxwerk.core.problem import Zielvorgabe
from voxwerk.optimize.nachrechnung import (
    ANNAEHERUNG,
    GRUND_DURCHLAEUFE_ERSCHOEPFT,
    GRUND_EINGESCHACHTELT,
    GRUND_ERSTER_HAELT,
    GRUND_GEFUNDEN,
    GRUND_VOLL_REICHT_NICHT,
    GRUND_VOLUMEN_UNMOEGLICH,
    HOECHSTENS_DURCHLAEUFE,
    Durchlauf,
    aufgabe_mit_volumenanteil,
    baue_laeufer,
    naechster_schritt,
    naechster_volumenanteil,
    rechne_nach,
    verhaeltnis,
)


def aufgabe(reduktion: float = 60.0):
    """Der Kragarm der uebrigen Tests, mit frei waehlbarem Ziel.

    Gerechnet wird hier nichts -- die Aufgabe dient nur dazu, dass
    `rechne_nach` eine echte, eingefrorene `Aufgabe` abzuleiten hat.
    """
    return replace(kragarm(nelx=6, nely=5, nelz=3), ziel=Zielvorgabe(reduktion))


class Pruefungsattrappe:
    """Nur so viel von `Festigkeitspruefung`, wie die Regel anfasst."""

    def __init__(self, wert: float) -> None:
        self._wert = wert

    def auslastung(self, stufe: str = "mittel") -> float:
        return self._wert


class TestDasVerhaeltnis:
    """`r = Index geteilt durch die Grenze`, und die Grenze ist 1."""

    def test_es_ist_der_nachweisindex(self):
        assert verhaeltnis(Pruefungsattrappe(1.4)) == pytest.approx(1.4)

    def test_g_geht_nicht_ein(self):
        """**Diese Festlegung hat eine Messung erzwungen.** Der erste Entwurf
        nahm `max(Nachweis, G)`, weil das Konzept zwei Ausloeser nennt. Am
        Kragarm bei Last 80 N liegt der Nachweis aber durchgehend bei 0,85 --
        das Bauteil haelt -- waehrend `G` bei 1,07 bis 1,12 liegt und mit mehr
        Volumen **steigt** statt zu fallen:

            V 0,400  Nachweis 0,852  G 1,073
            V 0,415  Nachweis 0,855  G 1,108
            V 0,437  Nachweis 0,846  G 1,119
            V 0,463  Nachweis 0,847  G 1,114

        Mit `max(...)` haette das Programm drei Durchlaeufe verbraucht und am
        Ende "haelt nicht" gemeldet -- fuer ein Bauteil, das haelt. Der Grund:
        `G` rechnet am grauen Feld mit `rho^(q-p)`, Exponent negativ, also
        kann ein graues Feld schlechter aussehen als dasselbe Feld voll.

        Das Konzept nennt nur **eine** Annahmebedingung ("die hoechste
        Reduktion, die haelt"), und was haelt, entscheidet der Nachweis.
        """
        nur_nachweis = verhaeltnis(Pruefungsattrappe(0.9))
        assert nur_nachweis == pytest.approx(0.9)

    @pytest.mark.parametrize("schlecht", [float("nan"), float("inf"), -0.1])
    def test_ein_unbrauchbarer_index_wird_gemeldet(self, schlecht: float):
        with pytest.raises(ValueError, match="Auslastung"):
            verhaeltnis(Pruefungsattrappe(schlecht))


class TestWasHaeltUndWasWarnt:
    def test_der_nachweis_entscheidet(self):
        assert durchlauf(0.40, 0.9).haelt
        assert not durchlauf(0.40, 1.1).haelt

    def test_genau_auf_der_grenze_haelt(self):
        """`r = 1` heisst voll ausgelastet, nicht ueberlastet -- der
        Sicherheitsfaktor steckt in der Auslastung schon drin."""
        assert durchlauf(0.40, 1.0).haelt

    def test_ein_unerfuelltes_g_aendert_die_annahme_nicht(self):
        d = Durchlauf(
            volumenanteil=0.40,
            ergebnis=object(),
            pruefung=Pruefungsattrappe(0.85),
            auslastung=0.85,
            g_max=1.07,
            r=0.85,
        )
        assert d.haelt
        assert not d.bedingung_erfuellt

    def test_ohne_bedingung_gilt_sie_als_erfuellt(self):
        """Es gibt dann nichts zu verletzen -- und nichts zu warnen."""
        assert durchlauf(0.40, 0.9).bedingung_erfuellt

    @pytest.mark.parametrize("schlecht", [float("nan"), float("inf"), -0.1])
    def test_ein_unbrauchbares_g_wird_gemeldet(self, schlecht: float):
        with pytest.raises(ValueError, match="Bedingungswert G"):
            Durchlauf(
                volumenanteil=0.40,
                ergebnis=object(),
                pruefung=Pruefungsattrappe(0.5),
                auslastung=0.5,
                g_max=schlecht,
                r=0.5,
            )


class TestDasNaechsteVolumen:
    """`V_neu = V * (1 + 0,5 * (r - 1))`."""

    def test_die_formel_steht_so_im_konzept(self):
        assert naechster_volumenanteil(0.40, 1.5) == pytest.approx(0.40 * 1.25)
        assert ANNAEHERUNG == 0.5

    def test_sie_geht_nur_den_halben_weg(self):
        """Der Daempfungsfaktor ist der Unterschied zu `V * r`.

        Ohne ihn waere die Nachrechnung ein Newton-Schritt auf eine Groesse,
        die nicht linear vom Volumen abhaengt -- und schoesse ueber. Mit 0,5
        naehert sie sich von unten an und liefert eher einen Durchlauf mehr
        als eine zu grosse Reduktion.
        """
        voll = 0.40 * 1.5
        gedaempft = naechster_volumenanteil(0.40, 1.5)
        assert gedaempft < voll
        assert gedaempft > 0.40

    @pytest.mark.parametrize("r", [1.05, 1.2, 2.0, 5.0])
    def test_mehr_ueberschreitung_heisst_mehr_volumen(self, r: float):
        assert naechster_volumenanteil(0.40, r) > 0.40

    def test_bei_r_gleich_eins_gaebe_es_nichts_zu_tun(self):
        """Kein stiller Rueckgabewert: Wer die Formel bei `r <= 1` aufruft,
        hat die Abbruchbedingung vergessen, und das soll auffallen."""
        with pytest.raises(ValueError, match="nur bei einer Überschreitung"):
            naechster_volumenanteil(0.40, 1.0)

    @pytest.mark.parametrize("anteil", [0.0, -0.1, 1.5, float("nan")])
    def test_ein_unbrauchbarer_anteil_wird_gemeldet(self, anteil: float):
        with pytest.raises(ValueError, match="Volumenanteil"):
            naechster_volumenanteil(anteil, 1.5)

    def test_das_ergebnis_darf_ueber_eins_liegen(self):
        """Die Formel rechnet, sie urteilt nicht.

        Ein Wert ueber 1 heisst "der ganze Entwurfsraum reicht nicht" -- das
        ist eine Aussage, die der Aufrufer dem Nutzer weitergeben muss, und
        keine, die hier stillschweigend auf 1 gekappt werden darf.
        """
        assert naechster_volumenanteil(0.9, 3.0) > 1.0


class TestDieObergrenze:
    def test_das_konzept_nennt_drei(self):
        assert HOECHSTENS_DURCHLAEUFE == 3


def durchlauf(anteil: float, r: float) -> Durchlauf:
    """Ein Durchlauf, auf das Noetige verkuerzt."""
    return Durchlauf(
        volumenanteil=anteil,
        ergebnis=object(),
        pruefung=Pruefungsattrappe(r),
        auslastung=r,
        g_max=None,
        r=r,
    )


class Laeuferattrappe:
    """Liefert vorgegebene Verhaeltnisse, statt 150 Iterationen zu rechnen.

    Sie merkt sich, womit sie aufgerufen wurde und was sie geliefert hat --
    daran haengen die Tests zum Warmstart und zur Zahl der Durchlaeufe.
    """

    def __init__(self, *verhaeltnisse: float) -> None:
        self.verhaeltnisse = list(verhaeltnisse)
        self.anteile: list[float] = []
        self.warmstarts: list[object] = []
        self.geliefert: list[Durchlauf] = []

    def __call__(self, aufgabe, warmstart):
        anteil = aufgabe.ziel.verbleibender_anteil
        self.anteile.append(anteil)
        self.warmstarts.append(warmstart)
        fertig = durchlauf(anteil, self.verhaeltnisse[len(self.geliefert)])
        self.geliefert.append(fertig)
        return fertig


class TestWennDerErsteLaufHaelt:
    def test_wird_nicht_nachgerechnet(self):
        laeufer = Laeuferattrappe()
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 0.8), laeufer)
        assert laeufer.anteile == []
        assert vorschlag.grund == GRUND_ERSTER_HAELT
        assert len(vorschlag.durchlaeufe) == 1

    def test_und_der_erste_lauf_ist_der_vorschlag(self):
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 0.8), Laeuferattrappe())
        assert vorschlag.empfohlen is vorschlag.erster
        assert vorschlag.haelt

    def test_genau_auf_der_grenze_haelt_noch(self):
        """`r = 1` heisst voll ausgelastet, nicht ueberlastet -- der
        Sicherheitsfaktor steckt in der Auslastung schon drin."""
        assert rechne_nach(aufgabe(), durchlauf(0.40, 1.0), Laeuferattrappe()).haelt


class TestWennNachgerechnetWird:
    def test_es_wird_aufgehoert_sobald_einer_haelt(self):
        laeufer = Laeuferattrappe(1.2, 0.9, 0.5)
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 1.6), laeufer, auslastung_voll=0.9)
        assert len(laeufer.anteile) == 2, "Der dritte Durchlauf war ueberfluessig."
        assert vorschlag.grund == GRUND_GEFUNDEN
        assert vorschlag.haelt

    def test_das_erste_neue_volumen_folgt_der_formel(self):
        laeufer = Laeuferattrappe(0.9)
        rechne_nach(aufgabe(), durchlauf(0.40, 1.6), laeufer, auslastung_voll=0.9)
        assert laeufer.anteile[0] == pytest.approx(naechster_volumenanteil(0.40, 1.6))

    def test_jeder_durchlauf_rechnet_auf_dem_vorigen_weiter(self):
        """Das Volumen waechst von Durchlauf zu Durchlauf, und jeder nimmt
        das Verhaeltnis **seines** Vorgaengers -- nicht immer das des
        ersten. Sonst liefe die Folge an einem schon verbesserten Entwurf
        vorbei und schlueg zu viel Masse vor."""
        laeufer = Laeuferattrappe(1.4, 1.1, 0.9)
        rechne_nach(aufgabe(), durchlauf(0.40, 1.6), laeufer, auslastung_voll=0.9)
        assert laeufer.anteile == sorted(laeufer.anteile)
        assert laeufer.anteile[1] == pytest.approx(naechster_volumenanteil(laeufer.anteile[0], 1.4))
        assert laeufer.anteile[2] == pytest.approx(naechster_volumenanteil(laeufer.anteile[1], 1.1))

    def test_der_warmstart_kommt_vom_jeweils_vorigen_lauf(self):
        """Konzept: "mit Warmstart". Ohne ihn faengt jeder Durchlauf von vorn
        an und kostet das volle Iterationsbudget noch einmal."""
        erster = durchlauf(0.40, 1.6)
        laeufer = Laeuferattrappe(1.2, 0.9)
        rechne_nach(aufgabe(), erster, laeufer, auslastung_voll=0.9)
        assert laeufer.warmstarts[0] is erster.ergebnis
        assert laeufer.warmstarts[1] is laeufer.geliefert[0].ergebnis

    def test_alle_durchlaeufe_stehen_im_vorschlag(self):
        """Auch die, die nicht gehalten haben -- der Bericht soll den Weg
        zeigen koennen, nicht nur das Ziel."""
        vorschlag = rechne_nach(
            aufgabe(), durchlauf(0.40, 1.6), Laeuferattrappe(1.2, 0.9), auslastung_voll=0.9
        )
        assert len(vorschlag.durchlaeufe) == 3
        assert [d.r for d in vorschlag.durchlaeufe] == [1.6, 1.2, 0.9]


class TestDieObergrenzeGreift:
    @pytest.mark.parametrize("ueberhang_aktiv", [True, False])
    def test_meldung_unterscheidet_vollen_raum_und_optimiertes_ergebnis(self, ueberhang_aktiv):
        aufg = aufgabe()
        aufg = replace(aufg, drucker=replace(aufg.drucker, support_aktiv=ueberhang_aktiv))
        vorschlag = rechne_nach(
            aufg, durchlauf(0.40, 1.6), Laeuferattrappe(1.5, 1.5, 1.5), auslastung_voll=0.9
        )
        assert "Der volle Entwurfsraum besteht die Festigkeitsprüfung" in vorschlag.grund
        assert ("Druckausrichtung" in vorschlag.grund) is ueberhang_aktiv
        assert ("Stützstrukturen" in vorschlag.grund) is ueberhang_aktiv

    def test_hoechstens_drei_durchlaeufe(self):
        """Konzept: "bis zu dreimal ... neu". Ohne Obergrenze liefe eine
        unerfuellbare Aufgabe endlos."""
        laeufer = Laeuferattrappe(*[1.5] * 10)
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 1.6), laeufer, auslastung_voll=0.9)
        assert len(laeufer.anteile) == HOECHSTENS_DURCHLAEUFE
        assert vorschlag.grund.startswith(GRUND_DURCHLAEUFE_ERSCHOEPFT)
        assert not vorschlag.haelt
        assert vorschlag.empfohlen is None

    def test_der_erste_lauf_bleibt_auch_dann_erhalten(self):
        """Konzept: "Der erste Lauf bleibt gespeichert." Auch wenn nichts
        gefunden wurde -- der Nutzer hat ihn bestellt."""
        erster = durchlauf(0.40, 1.6)
        vorschlag = rechne_nach(aufgabe(), erster, Laeuferattrappe(*[1.5] * 5), auslastung_voll=0.9)
        assert vorschlag.erster is erster
        assert vorschlag.durchlaeufe[0] is erster


class TestDerSchritt:
    """`naechster_schritt` -- Formel, solange sie brauchbar ist."""

    def test_unterhalb_des_bekannten_haelt_gilt_die_formel(self):
        anteil, eingeschachtelt = naechster_schritt(0.40, 1.2, unten=0.40, oben=1.0)
        assert anteil == pytest.approx(naechster_volumenanteil(0.40, 1.2))
        assert not eingeschachtelt

    def test_ein_ueberschuss_wird_eingeschachtelt(self):
        """**Diese Spur hat eine Messung erzwungen.** Am bemassten Kragarm bei
        75,3 N liefert der Lauf mit Bedingung einen Nachweisindex von 14,655
        (ohne Bedingung: 1,224) -- der Entwurf ist zerstoert, weil die
        Bedingung unerfuellbar war. Die Formel rechnet daraus
        `V_neu = 3,131`, das Dreifache des Entwurfsraums, und die
        Nachrechnung gab auf -- obwohl die Vorabpruefung festgestellt hatte,
        dass der volle Raum haelt (0,941). Das Programm widersprach sich
        selbst.
        """
        anteil, eingeschachtelt = naechster_schritt(0.40, 14.655, unten=0.40, oben=1.0)
        assert eingeschachtelt
        assert anteil == pytest.approx(0.70)

    def test_genau_auf_dem_bekannten_haelt_wird_auch_eingeschachtelt(self):
        """Ein Volumen vorzuschlagen, von dem schon bekannt ist, dass es
        haelt, ist kein Fortschritt -- gesucht ist die hoechste Reduktion."""
        anteil, eingeschachtelt = naechster_schritt(0.50, 3.0, unten=0.50, oben=1.0)
        assert eingeschachtelt
        assert anteil == pytest.approx(0.75)

    def test_das_intervall_engt_sich_ein(self):
        """Drei Halbierungen machen aus 0,6 Breite 0,075."""
        unten, oben = 0.40, 1.0
        for _ in range(3):
            mitte, _ = naechster_schritt(unten, 9.0, unten, oben)
            oben = mitte
        assert oben - unten == pytest.approx(0.075)

    def test_aus_einem_haltenden_lauf_wird_halbiert(self):
        """Die Formel sagt, wie viel Material **fehlt**. Bei `r <= 1` fehlt
        keines, und gesucht wird in der anderen Richtung -- nach einer
        hoeheren Reduktion. Der erste Entwurf rief hier die Formel auf und
        lief in ihre eigene Fehlermeldung ("nur bei einer Ueberschreitung");
        gefunden hat das der Test unten, der nach einem Treffer weitersucht.
        """
        anteil, eingeschachtelt = naechster_schritt(0.70, 0.9, unten=0.40, oben=0.70)
        assert eingeschachtelt
        assert anteil == pytest.approx(0.55)

    @pytest.mark.parametrize(
        ("unten", "oben"), [(0.5, 0.5), (0.8, 0.4), (float("nan"), 1.0), (0.4, float("inf"))]
    )
    def test_ein_leeres_intervall_wird_gemeldet(self, unten: float, oben: float):
        with pytest.raises(ValueError, match="Intervall"):
            naechster_schritt(0.4, 2.0, unten, oben)


class TestWennDasVolumenNichtReicht:
    def test_ein_unmoegliches_volumen_beendet_die_nachrechnung(self):
        """Auch die Einschachtelung kann in verbotenes Gebiet geraten.

        Haelt 0,96 nicht und ist nur bis 0,95 erlaubt (die kleinste
        Gewichtsreduktion ist 5 Prozent), liegt das ganze Intervall im
        verbotenen Band. Dann ist "geht nicht" die richtige Auskunft -- und
        kein Absturz.
        """
        laeufer = Laeuferattrappe(1.5)
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.96, 1.5), laeufer, auslastung_voll=0.9)
        assert laeufer.anteile == [], "Es wurde gerechnet, obwohl das Volumen nicht geht."
        assert vorschlag.grund == GRUND_VOLUMEN_UNMOEGLICH
        assert vorschlag.empfohlen is None
        assert not vorschlag.haelt


class TestDieEinschachtelungSuchtWeiter:
    """In der Formelspur ist beim ersten Treffer Schluss, hier nicht."""

    def test_nach_einem_treffer_wird_weiter_eingeengt(self):
        """Der erste Treffer liegt irgendwo in der oberen Haelfte eines
        breiten Intervalls -- "die hoechste Reduktion, die haelt" ist dort
        noch nicht gefunden."""
        laeufer = Laeuferattrappe(0.9, 0.9, 1.1)
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 14.655), laeufer, auslastung_voll=0.9)
        assert laeufer.anteile == pytest.approx([0.70, 0.55, 0.475])
        assert vorschlag.grund == GRUND_EINGESCHACHTELT

    def test_vorgeschlagen_wird_das_kleinste_haltende_volumen(self):
        laeufer = Laeuferattrappe(0.9, 0.9, 1.1)
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 14.655), laeufer, auslastung_voll=0.9)
        assert vorschlag.empfohlen.volumenanteil == pytest.approx(0.55)
        assert vorschlag.empfohlen.gewichtsreduktion_prozent == pytest.approx(45.0)

    def test_haelt_keine_der_haelften_bleibt_es_bei_erschoepft(self):
        laeufer = Laeuferattrappe(1.2, 1.2, 1.2)
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 14.655), laeufer, auslastung_voll=0.9)
        assert vorschlag.grund.startswith(GRUND_DURCHLAEUFE_ERSCHOEPFT)
        assert vorschlag.empfohlen is None


class TestDasZielDesNutzers:
    def test_bleibt_unveraendert(self):
        """Konzept: "das Ziel wird nie still geaendert"."""
        a = aufgabe()
        vorher = a.ziel.gewichtsreduktion_prozent
        rechne_nach(a, durchlauf(0.40, 1.6), Laeuferattrappe(1.2, 0.9), auslastung_voll=0.9)
        assert a.ziel.gewichtsreduktion_prozent == vorher

    def test_die_abgeleitete_aufgabe_traegt_das_neue_ziel(self):
        a = aufgabe()
        abgeleitet = aufgabe_mit_volumenanteil(a, 0.55)
        assert abgeleitet.ziel.gewichtsreduktion_prozent == pytest.approx(45.0)
        assert abgeleitet.gitter is a.gitter
        assert a.ziel.gewichtsreduktion_prozent == pytest.approx(60.0)

    def test_ein_unmoegliches_ziel_wird_mit_grund_gemeldet(self):
        with pytest.raises(ValueError, match="Nachrechnung käme auf"):
            aufgabe_mit_volumenanteil(aufgabe(), 0.99)


class TestDieVorabpruefung:
    """Der vollstaendig gefuellte Entwurfsraum als Untergrenze."""

    def test_sie_laesst_leere_zonen_leer(self):
        """Eine leere Zone ist eine Vorgabe des Nutzers. Sie zu fuellen hiesse,
        eine Aufgabe nachzuweisen, die niemand gestellt hat -- und das
        Ergebnis waere zu guenstig."""
        import numpy as np

        from voxwerk.core.problem import Zonen
        from voxwerk.optimize.nachrechnung import volles_dichtefeld

        a = kragarm(nelx=6, nely=5, nelz=3)
        leer = np.zeros(a.gitter.nel, dtype=bool)
        leer[:4] = True
        mit_leer = replace(
            a,
            zonen=Zonen(
                aktiv=~leer,
                fest=np.zeros(a.gitter.nel, dtype=bool),
                leer=leer,
            ),
        )
        feld = volles_dichtefeld(mit_leer)
        assert feld[:4].tolist() == [0.0, 0.0, 0.0, 0.0]
        assert feld[4:].min() == 1.0

    def test_sie_stimmt_mit_dem_nachweis_am_vollen_feld(self):
        from voxwerk.optimize.nachrechnung import (
            auslastung_vollstaendig_gefuellt,
            volles_dichtefeld,
        )
        from voxwerk.strength import pruefe_festigkeit

        a = kragarm(nelx=8, nely=5, nelz=3, last_N=80.0)
        erwartet = pruefe_festigkeit(a, volles_dichtefeld(a)).auslastung()
        assert auslastung_vollstaendig_gefuellt(a) == pytest.approx(erwartet)

    def test_haelt_der_volle_raum_nicht_wird_nicht_nachgerechnet(self):
        """Gemessen am Kragarm bei 120 N: voll gefuellt 1,189. Ohne die
        Vorabpruefung haetten drei Durchlaeufe das Volumen von 0,40 auf 0,78
        getrieben und am Ende dasselbe gesagt -- auf einer bemassten Aufgabe
        sind das 299 s je Lauf gegen eine Loesung hier."""
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus
        from voxwerk.optimize.nachrechnung import beurteile

        a = kragarm(nelx=10, nely=6, nelz=3, d_min=1.5, last_N=120.0)
        with alte_mindestdicke_regel():  # h = 1 > d_min / 3, wissentlich (siehe Hilfe)
            lauf = fuehre_lauf_aus(a, konstanten=Konstanten(max_iterationen=25), verfahren="direkt")
        erster = beurteile(a, lauf.ergebnis)
        assert not erster.haelt, "Der Pruefkoerper hält schon -- dann prueft der Test nichts."

        laeufer = Laeuferattrappe(0.5)
        vorschlag = rechne_nach(a, erster, laeufer)
        assert laeufer.anteile == [], "Es wurde gerechnet, obwohl voll gefüllt nicht hält."
        assert vorschlag.grund == GRUND_VOLL_REICHT_NICHT
        assert vorschlag.empfohlen is None


class TestDieNachrechnungRechnetWirklich:
    """Einmal durch die echte Kette -- Lauf, Nachweis, Bewertung, Warmstart.

    Die Attrappen oben pruefen die Regeln; hier geht es nur darum, dass die
    Teile zusammenpassen: dass `baue_laeufer` eine abgeleitete Aufgabe
    annimmt, dass der Warmstart die **absolute** Iterationsgrenze nicht
    ueberlaeuft (die Schleife rechnet `range(erste_iteration,
    max_iterationen)` -- eine Grenze von 150 bei Start 150 waere ein Fehler),
    und dass `beurteile` beide Groessen einsammelt.

    **Die Untergrenze wird hier von Hand hereingegeben**, damit der Test nicht
    an einem schmalen Lastfenster haengt. Auf dem kleinen Pruefkoerper haelt
    der volle Raum bis etwa 101 N, der optimierte Entwurf bei V = 0,40 aber
    nur bis etwa 97 N -- das Fenster, in dem nachgerechnet wird und die
    Vorabpruefung nicht vorher abbricht, ist vier Newton breit. Ein Test, der
    darin liegen muss, bricht beim naechsten Eingriff an der Kette. Die echte
    Vorabpruefung prueft `TestDieVorabpruefung`.

    **Die Aufgabe ist dieselbe filterueberlastete wie in der Abnahme**, aus
    demselben Grund: Eine bemasste braucht mindestens 31 Elemente ueber die
    Hoehe und rechnet Minuten je Durchlauf.
    """

    def test_ein_ueberlasteter_kragarm_bekommt_mehr_volumen_vorgeschlagen(self):
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus
        from voxwerk.optimize.nachrechnung import baue_laeufer, beurteile

        a = kragarm(nelx=10, nely=6, nelz=3, d_min=1.5, last_N=120.0)
        k = Konstanten(max_iterationen=40)
        # Eine geschützte Leiste verbindet die vier belasteten Knoten an der Stirnkante.
        ix, iy, _iz = a.gitter.elementindizes()
        leiste = (ix == a.gitter.nelx - 1) & (iy == 0)
        a = replace(a, zonen=replace(a.zonen, aktiv=~leiste, fest=leiste))
        erst = fuehre_lauf_aus(a, konstanten=k, verfahren="direkt", mit_festigkeit=True)
        erster = beurteile(a, erst.ergebnis)
        assert not erster.haelt, (
            f"Der Pruefkoerper hält schon ohne Nachrechnung (r = {erster.r:.3f}) -- "
            "dann prueft der Test die Nachrechnung gar nicht."
        )

        vorschlag = rechne_nach(
            a,
            erster,
            baue_laeufer(konstanten=k, verfahren="direkt", iterationen_je_durchlauf=20),
            auslastung_voll=0.9,
        )

        assert vorschlag.erster is erster, "Der erste Lauf muss erhalten bleiben."
        assert vorschlag.nachgerechnet >= 1, "Es wurde gar nicht nachgerechnet."
        anteile = [d.volumenanteil for d in vorschlag.durchlaeufe]
        assert anteile == sorted(anteile), f"Das Volumen ist nicht gewachsen: {anteile}"
        assert a.ziel.gewichtsreduktion_prozent == pytest.approx(60.0), (
            "Das Ziel des Nutzers wurde veraendert."
        )
        # Ob die Festigkeit am Ende haelt, ist hier **nicht** zugesichert --
        # das Konzept nennt die Nachrechnung ausdruecklich eine "Heuristik
        # ohne Konvergenzgarantie". Zugesichert ist, dass jeder Durchlauf eine
        # Auskunft hinterlaesst.
        for d in vorschlag.durchlaeufe:
            assert d.r > 0.0
            assert d.g_max is not None, "Mit Bedingung gerechnet, aber kein G im Ergebnis."
        assert vorschlag.grund.startswith(
            (GRUND_GEFUNDEN, GRUND_DURCHLAEUFE_ERSCHOEPFT, GRUND_VOLUMEN_UNMOEGLICH)
        )

    def test_ohne_festigkeitsbedingung_bleibt_g_leer(self):
        """Dann zaehlt allein der Nachweis -- und `beurteile` kommt damit
        zurecht, statt ueber ein fehlendes `G` zu stolpern."""
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus
        from voxwerk.optimize.nachrechnung import beurteile

        a = kragarm(nelx=8, nely=5, nelz=3, d_min=1.5, last_N=100.0)
        # 30 Iterationen: Nach 15 zerfiel das Bauteil in lose Teile, an denen die Last hing (32
        # Elemente Material, nur 25 am Lager). Dafür gibt es keine Festigkeitsprüfung
        # (`strength/zusammenhang.py`); der Test braucht ein zusammenhängendes Ergebnis.
        with alte_mindestdicke_regel():  # h = 1 > d_min / 3, wissentlich (siehe Hilfe)
            lauf = fuehre_lauf_aus(a, konstanten=Konstanten(max_iterationen=30), verfahren="direkt")
        d = beurteile(a, lauf.ergebnis)
        assert d.g_max is None
        assert d.bedingung_erfuellt
        assert d.r == pytest.approx(d.auslastung)


class TestDieWarnung:
    """Der zweite Ausloeser des Konzepts landet als Warnung, nicht in der
    Annahme."""

    def test_ein_unerfuelltes_g_wird_gewarnt(self):
        erster = Durchlauf(
            volumenanteil=0.40,
            ergebnis=object(),
            pruefung=Pruefungsattrappe(0.85),
            auslastung=0.85,
            g_max=1.07,
            r=0.85,
        )
        vorschlag = rechne_nach(aufgabe(), erster, Laeuferattrappe())
        assert vorschlag.grund == GRUND_ERSTER_HAELT
        assert vorschlag.haelt
        assert len(vorschlag.warnungen) == 1
        assert "nicht erfüllbar" in vorschlag.warnungen[0]
        assert "1.070" in vorschlag.warnungen[0]

    def test_ein_erfuelltes_g_wird_nicht_gewarnt(self):
        vorschlag = rechne_nach(aufgabe(), durchlauf(0.40, 0.85), Laeuferattrappe())
        assert vorschlag.warnungen == ()

    def test_ohne_empfehlung_gibt_es_keine_warnung_dazu(self):
        """Wenn nichts haelt, ist die Auskunft der Grund -- eine Warnung ueber
        einen Entwurf, der nicht vorgeschlagen wird, waere irrefuehrend."""
        vorschlag = rechne_nach(
            aufgabe(), durchlauf(0.40, 1.6), Laeuferattrappe(*[1.5] * 5), auslastung_voll=0.9
        )
        assert vorschlag.empfohlen is None
        assert vorschlag.warnungen == ()


class TestBeurteileMitSchonGerechneterPruefung:
    """Durchsicht 12./13.11.2026: `projekt` prüft das gelieferte Ergebnis mit der Schwelle des
    exportierten Netzes (`fertig.schwelle`) und ruft danach `beurteile` auf, das mit dem
    Vorgabewert 0,5 noch einmal prüfte. Hielt das Teil bei der Netzschwelle nicht, bei 0,5 aber
    doch, meldete das Programm "Die Festigkeit hält nicht" und rechnete dann einen ersten
    Durchlauf, der hielt. Der erste Durchlauf soll das gelieferte Bauteil sein: dieselbe Prüfung,
    ohne zweite Lösung."""

    def _lauf(self):
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus

        a = kragarm(nelx=8, nely=5, nelz=3, d_min=1.5, last_N=100.0)
        with alte_mindestdicke_regel():
            lauf = fuehre_lauf_aus(a, konstanten=Konstanten(max_iterationen=30), verfahren="direkt")
        return a, lauf

    def test_die_uebergebene_pruefung_wird_benutzt_und_nicht_neu_gerechnet(self, monkeypatch):
        from voxwerk.optimize.nachrechnung import beurteile
        from voxwerk.strength import pruefe_festigkeit

        a, lauf = self._lauf()
        pruefung = pruefe_festigkeit(a, lauf.ergebnis.dichte, schwelle=0.4)

        def verboten(*args, **kwargs):
            raise AssertionError("Es wurde noch einmal geprüft.")

        monkeypatch.setattr("voxwerk.strength.pruefung.pruefe_festigkeit", verboten)
        d = beurteile(a, lauf.ergebnis, pruefung=pruefung)
        assert d.pruefung is pruefung
        assert d.auslastung == pruefung.auslastung()

    def test_ohne_uebergabe_gilt_weiter_der_vorgabewert(self):
        from voxwerk.optimize.nachrechnung import beurteile
        from voxwerk.strength import pruefe_festigkeit

        a, lauf = self._lauf()
        d = beurteile(a, lauf.ergebnis)
        assert d.auslastung == pytest.approx(
            pruefe_festigkeit(a, lauf.ergebnis.dichte).auslastung()
        )

    def test_die_uebergebene_pruefung_bestimmt_auslastung_und_verhaeltnis(self):
        from voxwerk.optimize.nachrechnung import beurteile, verhaeltnis
        from voxwerk.strength import pruefe_festigkeit

        a, lauf = self._lauf()
        pruefung = pruefe_festigkeit(a, lauf.ergebnis.dichte, schwelle=0.3)
        d = beurteile(a, lauf.ergebnis, pruefung=pruefung)
        assert d.r == pytest.approx(verhaeltnis(pruefung))


def test_der_zweite_durchlauf_setzt_mit_der_absoluten_iteration_fort():
    """Durchsicht 29.11.2026: Der Warmstart zaehlte nur den letzten Durchlauf.

    Der zweite Durchlauf begann bei Iteration 20 statt 60 -- mit p 2 und beta 1 von vorn.
    """
    from voxwerk.optimize import Konstanten
    from voxwerk.optimize.lauf import fuehre_lauf_aus

    a = kragarm(nelx=10, nely=6, nelz=3, d_min=1.5, last_N=120.0)
    k = Konstanten(max_iterationen=12)
    erst = fuehre_lauf_aus(a, konstanten=k, verfahren="direkt")
    laeufer = baue_laeufer(
        konstanten=k,
        verfahren="direkt",
        mit_festigkeit=False,
        iterationen_je_durchlauf=5,
        mindestgroesse_robust=False,
    )
    d1 = laeufer(aufgabe_mit_volumenanteil(a, 0.5), erst.ergebnis)
    d2 = laeufer(aufgabe_mit_volumenanteil(a, 0.55), d1.ergebnis)
    ende_1 = d1.ergebnis.protokoll[-1].iteration
    assert d1.ergebnis.protokoll[0].iteration == erst.ergebnis.protokoll[-1].iteration + 1
    assert d2.ergebnis.protokoll[0].iteration == ende_1 + 1
    assert d2.ergebnis.naechste_iteration == d2.ergebnis.protokoll[-1].iteration + 1
