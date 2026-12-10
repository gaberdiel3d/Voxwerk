# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Ueberhangfilter in der Entwurfskette und in der Schleife.

Konzept, "Dichtekette": "Die Kette laeuft: Dichtefilter, Heaviside-Projektion,
Ueberhang- und Brueckenfilter (ab M5; er kennt feste Elemente bereits als
stuetzend und leere als Luecke), Setzen der festen Elemente und der leeren
Elemente, SIMP-Interpolation."

Und zum Volumen: "Ab M5 wird das Volumen auf der Ausgabe des Ueberhangfilters
gebildet und seine Ableitung durch den Filter zurueckgefuehrt." Das ist der
Punkt, an dem sich leicht ein stiller Fehler einnistet -- das Konzept fuehrt
ihn selbst unter "typische Fehler": "Volumen auf x statt auf der projizierten
Dichte gerechnet: Optimierer trifft die Zielmasse nicht."
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pytest
from hilfen import alte_mindestdicke_regel, gesaettigter_rest

from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.design import (
    Dichtefilter,
    Entwurfskette,
    HeavisideProjektion,
    Zonenmaske,
)
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
from voxwerk.optimize import Konstanten
from voxwerk.optimize.funktionale import stufe_volumen
from voxwerk.optimize.lauf import (
    baue_entwurfskette,
    baue_funktionale,
    fuehre_lauf_aus,
)
from voxwerk.strength import schleifenauslastung

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def aufgabe(
    nelx: int = 12,
    nely: int = 8,
    nelz: int = 5,
    winkel: float = 45.0,
    bruecke: float = 0.0,
    d_min: float = 1.5,
    last_N: float = 100.0,
) -> Aufgabe:
    """Kragarm, links eingespannt, Last unten rechts."""
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -last_N / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(
            aktiv=np.ones(nel, dtype=bool),
            fest=np.zeros(nel, dtype=bool),
            leer=np.zeros(nel, dtype=bool),
        ),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=winkel,
            bruecken_laenge_mm=bruecke,
            min_durchmesser_xy_mm=d_min,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


class TestKettenaufbau:
    def test_die_stufen_stehen_in_der_reihenfolge_des_konzepts(self):
        kette = baue_entwurfskette(aufgabe())
        arten = [type(s) for s in kette.stufen]
        assert arten == [Dichtefilter, HeavisideProjektion, Ueberhangfilter, Zonenmaske]

    def test_der_filter_bekommt_den_winkel_vom_drucker(self):
        """Eine Brückenlänge kennt der Filter seit 30.11.2026 nicht mehr (Konzept)."""
        kette = baue_entwurfskette(aufgabe(winkel=60.0, bruecke=4.0))
        filter_ = kette.stufen[2]
        assert filter_.winkel_grad == pytest.approx(60.0)
        assert not hasattr(filter_, "bruecken_laenge_mm")

    def test_der_filter_steht_vor_der_zonenmaske(self):
        """Langelaar: der AM-Filter soll die letzte Stufe sein.

        Unsere Kette setzt danach noch die Zonen. Das ist nur zulaessig, weil
        der Filter sie schon kennt -- geprueft wird, dass das Setzen wirklich
        nichts mehr aendert.
        """
        rng = np.random.default_rng(3)
        a = aufgabe()
        kette = baue_entwurfskette(a)
        x = rng.random(a.zonen.n_aktiv)
        kette.forward(x)
        vor_der_maske = kette.zwischenwert(2)
        maske = Zonenmaske(a.zonen)
        assert maske.forward(vor_der_maske) == pytest.approx(kette.forward(x))


class TestVolumen:
    def test_das_volumen_entsteht_auf_der_ausgabe_des_filters(self):
        """Nicht auf der Projektion davor -- sonst zaehlt der Optimierer
        Material mit, das der Drucker gar nicht ablegen kann.
        """
        rng = np.random.default_rng(5)
        a = aufgabe()
        f = baue_funktionale(a, verfahren="direkt")
        x = rng.random(a.zonen.n_aktiv)
        gemessen = f.volumenanteil(x)

        f.kette.forward(x)
        nach_filter = float(f.kette.zwischenwert(2).mean())
        nach_projektion = float(f.kette.zwischenwert(1).mean())
        assert gemessen == pytest.approx(nach_filter)
        assert gemessen != pytest.approx(nach_projektion), (
            "Filter und Projektion liefern dasselbe -- der Test prueft dann nichts"
        )

    def test_der_filter_nimmt_volumen_weg_statt_es_hinzuzufuegen(self):
        rng = np.random.default_rng(7)
        a = aufgabe()
        f = baue_funktionale(a, verfahren="direkt")
        x = rng.random(a.zonen.n_aktiv)
        f.kette.forward(x)
        assert f.kette.zwischenwert(2).mean() <= f.kette.zwischenwert(1).mean() + 1e-9


class TestAbleitung:
    def test_gradient_durch_die_ganze_kette(self):
        """Pflichttest: die Sensitivitaet muss durch den Filter zurueckkommen."""
        rng = np.random.default_rng(11)
        a = aufgabe(nelx=6, nely=5, nelz=3, bruecke=3.0)
        f = baue_funktionale(a, verfahren="direkt")
        n = a.zonen.n_aktiv
        x = rng.uniform(0.3, 0.7, n)

        werte = f.auswerten(x, strafexponent=3.0)
        analytisch = werte.d_nachgiebigkeit

        h = 1e-6
        numerisch = np.zeros(n)
        for k in range(n):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = (
                f.auswerten(auf, 3.0).nachgiebigkeit - f.auswerten(ab, 3.0).nachgiebigkeit
            ) / (2 * h)
        assert analytisch == pytest.approx(numerisch, rel=2e-4, abs=1e-7)

    def test_die_volumenableitung_laeuft_durch_den_filter(self):
        rng = np.random.default_rng(13)
        a = aufgabe(nelx=6, nely=5, nelz=3)
        f = baue_funktionale(a, verfahren="direkt")
        n = a.zonen.n_aktiv
        x = rng.uniform(0.3, 0.7, n)

        analytisch = f.auswerten(x, strafexponent=3.0).d_volumenanteil
        h = 1e-6
        numerisch = np.zeros(n)
        for k in range(n):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = (f.volumenanteil(auf) - f.volumenanteil(ab)) / (2 * h)
        assert analytisch == pytest.approx(numerisch, rel=2e-4, abs=1e-9)


class TestLauf:
    def test_das_ergebnis_ist_selbsttragend(self):
        """Der eigentliche Zweck von M5.

        Geprueft wird nicht, ob sich die Dichte beim nochmaligen Filtern
        bewegt -- das tut sie immer, weil das glatte Minimum bei ungleichen
        Eingaben einen Rest laesst. Geprueft wird, ob dabei ein Element die
        **Entscheidungsschwelle** wechselt. Genau das hiesse, dass der Entwurf
        nicht druckbar ist, sondern nur gefiltert wurde.

        Die Bewegung selbst wird gegen den gesaettigten Rest geprueft, nicht
        gegen `sqrt(eps)/2`. Hier stand `sqrt(eps)/2`, und das war falsch:
        Diese Schranke gilt nur fuer die erste ungestuetzte Schicht, danach
        waechst der Rest von Schicht zu Schicht. Gehalten hat die Behauptung
        nur, weil dieses Gitter vier Schichten hoch ist. Aufgefallen ist sie
        bei einer Messung mit 50 Schichten, wo die Bewegung 1,2e-2 erreichte
        -- mehr als das Doppelte der alten Schranke und immer noch klar unter
        dem Fixpunkt 0,0319.
        """
        a = aufgabe(nelx=14, nely=10, nelz=4)
        with alte_mindestdicke_regel():  # h = 1 > d_min / 3, wissentlich (siehe Hilfe)
            lauf = fuehre_lauf_aus(
                a,
                konstanten=Konstanten(max_iterationen=60, strafexponent_alle=10, beta_alle=12),
                verfahren="direkt",
            )
        dichte = lauf.ergebnis.dichte
        filter_ = Ueberhangfilter(a.gitter, a.zonen, winkel_grad=45.0)
        nochmal = filter_.gedruckte_dichte(dichte[a.zonen.aktiv])

        gewechselt = int(np.count_nonzero((nochmal >= 0.5) != (dichte >= 0.5)))
        assert gewechselt == 0, f"{gewechselt} Elemente waren doch nicht druckbar"
        # Und die Bewegung bleibt in der hergeleiteten Schranke. Im vollen
        # Gitter werden fuenf Stuetzen wirksam, nicht drei wie in einer
        # Scheibe von einem Element Dicke.
        schranke = gesaettigter_rest(filter_, n_stuetzen=len(filter_.stuetzversaetze))
        assert np.abs(nochmal - dichte).max() <= schranke + 1e-9

    def test_der_lauf_trifft_das_zielvolumen_trotz_filter(self):
        """Der Filter nimmt Material weg -- der Optimierer muss nachlegen."""
        a = aufgabe(nelx=14, nely=10, nelz=4)
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=30, strafexponent_alle=6, beta_alle=8),
            verfahren="direkt",
        )
        assert lauf.ergebnis.volumenanteil == pytest.approx(a.ziel.verbleibender_anteil, abs=5e-3)


class TestStufeVolumen:
    """Welche Kettenstufe das Volumen liefert, wird hergeleitet statt gezaehlt.

    Hier stand einmal die Konstante 1 -- richtig, solange die Kette aus
    Dichtefilter, Projektion und Zonenmaske bestand. Mit dem Ueberhangfilter
    waere das Volumen auf der Projektion gebildet worden und nicht auf seiner
    Ausgabe; das Konzept fuehrt genau das unter "typische Fehler".

    `stufe_volumen` leitet es ab: die **vorletzte** Stufe, also die letzte
    Dichte vor der Zonenmaske. Bei der Durchsicht nach M5 war das eine
    Herleitung ohne eigenen Test -- geprueft war nur ihre Wirkung.
    """

    def test_es_ist_die_vorletzte_stufe(self):
        kette = baue_entwurfskette(aufgabe())
        assert stufe_volumen(kette) == len(kette.stufen) - 2

    def test_bei_dieser_kette_ist_es_der_ueberhangfilter(self):
        kette = baue_entwurfskette(aufgabe())
        assert isinstance(kette.stufen[stufe_volumen(kette)], Ueberhangfilter)

    def test_ohne_ueberhangfilter_waere_es_die_projektion(self):
        """Die Herleitung muss auch fuer eine andere Kette stimmen.

        Sonst waere sie nur eine andere Schreibweise fuer die Konstante 1.
        """
        a = aufgabe()
        kette = Entwurfskette(
            Dichtefilter(a.gitter, a.zonen, r_xy_mm=1.5),
            HeavisideProjektion(beta=1.0),
            Zonenmaske(a.zonen),
        )
        assert stufe_volumen(kette) == 1
        assert isinstance(kette.stufen[stufe_volumen(kette)], HeavisideProjektion)


class TestFestigkeitDurchDieGanzeKette:
    """Der Pflichttest aus M6: "Gradiententest der Festigkeitsbedingung mit der
    ganzen Dichtekette (Filter, Projektion, Ueberhang und Bruecken)."

    Das ist die Stelle, an der sich zeigt, ob die adjungierte Rechnung stimmt.
    Alles davor ist einzeln geprueft -- die geglaetteten Moden gegen ihre
    Formel, die Ableitung der Moden gegen den Differenzenquotienten, die
    Sensitivitaet nach der **Dichte** gegen den Differenzenquotienten. Hier
    kommt die Kette dazu, und mit ihr der Ueberhangfilter, dessen
    Rueckwaertsrechnung ueber die Schichten laeuft.
    """

    def funktionale(self, a):
        return baue_funktionale(a, verfahren="direkt", mit_festigkeit=True)

    def test_der_gradient_der_bedingung_stimmt(self):
        rng = np.random.default_rng(23)
        a = aufgabe(nelx=6, nely=5, nelz=3, bruecke=3.0)
        f = self.funktionale(a)
        n = a.zonen.n_aktiv
        x = rng.uniform(0.3, 0.7, n)

        # Einmal nachfuehren, damit die Normierung ungleich 1 ist -- sonst
        # prueft der Test den einfachsten Fall.
        f.auswerten(x, strafexponent=3.0)
        for bedingung in f.bedingungen:
            assert bedingung.normierung != 1.0

        # Ab hier darf sich die Normierung nicht mehr aendern, sonst messen
        # Test und Rechnung Verschiedenes. Das Konzept behandelt c_k in der
        # Ableitung ohnehin als Konstante. Der erste Entwurf dieses Tests hat
        # das vergessen -- und die eingebaute Pruefung am Ende hat es gefunden.
        eingefroren = [b.normierung for b in f.bedingungen]

        werte = f.auswerten(x, strafexponent=3.0, nachfuehren=False)
        analytisch = werte.d_festigkeit[0]

        h = 1e-6
        numerisch = np.zeros(n)
        for k in range(n):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = (
                f.auswerten(auf, 3.0, nachfuehren=False).festigkeit[0].wert
                - f.auswerten(ab, 3.0, nachfuehren=False).festigkeit[0].wert
            ) / (2 * h)

        assert [b.normierung for b in f.bedingungen] == eingefroren
        skala = max(np.abs(numerisch).max(), 1e-30)
        assert np.abs(analytisch - numerisch).max() / skala < 2e-4, (
            f"größte Abweichung {np.abs(analytisch - numerisch).max():.3e} bei Skala {skala:.3e}"
        )

    def test_ohne_bedingung_bleibt_alles_wie_vorher(self):
        """Die Voreinstellung schaltet sie ab, solange MMA sie nicht bekommt."""
        a = aufgabe(nelx=6, nely=5, nelz=3)
        f = baue_funktionale(a, verfahren="direkt")
        werte = f.auswerten(np.full(a.zonen.n_aktiv, 0.5), strafexponent=3.0)
        assert werte.festigkeit == ()
        assert werte.hoechste_auslastung == 0.0

    def test_mit_bedingung_kommt_ein_wert_je_lastfall(self):
        a = aufgabe(nelx=6, nely=5, nelz=3)
        f = self.funktionale(a)
        werte = f.auswerten(np.full(a.zonen.n_aktiv, 0.5), strafexponent=3.0)
        assert len(werte.festigkeit) == len(a.lastfaelle)
        assert len(werte.d_festigkeit) == len(a.lastfaelle)
        assert werte.hoechste_auslastung > 0.0


@lru_cache(maxsize=1)
def _abnahmelaeufe():
    """Die beiden Laeufe der Abnahme, einmal je Testlauf.

    Vier Tests fragen dasselbe Paar ab. Ohne den Zwischenspeicher rechnet
    jeder es neu -- gemessen 31,8 Sekunden statt 10,7, bei einer Suite von
    rund sieben Minuten. Zwischengespeichert werden darf es, weil kein Test die
    Ergebnisse veraendert; sie sind nur Lesestoff.
    """
    a = aufgabe(nelx=10, nely=6, nelz=3, d_min=1.5, last_N=TestLaufMitFestigkeitsbedingung.LAST_N)
    k = Konstanten(max_iterationen=150)
    with alte_mindestdicke_regel():  # filterueberlastet, wissentlich (siehe Klasse unten)
        ohne = fuehre_lauf_aus(a, konstanten=k, verfahren="direkt").ergebnis
        mit = fuehre_lauf_aus(a, konstanten=k, verfahren="direkt", mit_festigkeit=True).ergebnis
    return a, ohne, mit


class TestLaufMitFestigkeitsbedingung:
    """Pflichttest aus M6: "Kragbalken: Bedingung im Ergebnis eingehalten."

    Hier laeuft die ganze Kette **mit** der Bedingung in MMA: geglaettete
    Moden, P-Norm mit adaptiver Normierung, adjungierte Loesung, zwei
    Bedingungen im Optimierer.

    **Diese Aufgabe ist filterueberlastet, und zwar wissentlich.** R_xy
    betraegt 42,7 Prozent der Bauteilhoehe; die dokumentierte Grenze liegt bei
    17 (Befund "Konvergenz: wann ein Lauf noch pendelt"). Geprueft wird
    deshalb der **Mechanismus** -- dass die Bedingung bei MMA ankommt, dass
    die Adjungierte mitlaeuft, dass `G` am Ende auf seiner Schranke sitzt und
    die Volumenbedingung daneben bestehen bleibt. Ueber Konvergenzguete sagt
    der Test nichts.

    Eine bemasste Aufgabe ginge nicht: `h <= d_min/3` und
    `R_xy = 1,707 * d_min <= 0,17 * Hoehe` verlangen zusammen mindestens rund
    31 Elemente ueber die Bauteilhoehe -- `h` kuerzt sich heraus, eine feinere
    Voxelgroesse hilft also nicht. Das sind Minuten je Lauf. Die Messung auf
    einer bemassten Aufgabe steht in `spikes/festigkeitsbedingung.py`, die
    Bemassungsregeln rechnet `spikes/_bemassung.py` aus.

    **Das volle Iterationsbudget ist noetig.** Mit 40 Iterationen und
    `beta_alle = 8` erreicht beta seinen Endwert erst bei 32; die acht
    Iterationen danach genuegen nicht. Gemessen sah die Bedingung dort so aus,
    als verschlechtere sie den Entwurf (harte Auslastung 0,544 auf 0,589,
    Nachgiebigkeit plus 47 Prozent). Mit 150 dreht sich das Vorzeichen
    (0,536 auf 0,522, plus 0,3 Prozent). Wer das Budget hier kuerzt, misst
    wieder den Einschwingvorgang.
    """

    # MMA laesst eine Bedingung am Ende knapp verletzt stehen; das ist der
    # Verfahrensfehler, nicht ein Fehler der Bedingung. Gemessen lag `G` bei
    # 1,000 bis 1,002. Ein Prozent ist die Schranke, unter der das als
    # "eingehalten" gilt -- und zugleich eng genug, dass eine wirklich
    # verletzte Bedingung (bei Last 60 gemessen: 1,067) auffaellt.
    TOLERANZ = 0.01

    # Die wahre Hoechstauslastung (`schleifenauslastung`) darf weiter ueber 1 liegen als G: Die
    # P-Norm naehert das Maximum nur an, und wie gut, haengt am Entwurf. Gemessen 10.12.2026 mit
    # dem dualen MMA-Teilproblem: G 1,00056, Hoechstauslastung 1,0103 (anderer, um 12 % steiferer
    # Entwurf: Nachgiebigkeit 30,83 statt 35,05 mit dem Innere-Punkte-Verfahren, dort 0,9989).
    # Zwei Prozent; eine wirklich verletzte Bedingung (Last 60: 1,067) faellt weiter auf.
    TOLERANZ_MAXIMUM = 0.02

    # Bei dieser Last ist die Bedingung aktiv **und** erfuellbar. Darunter
    # (Last 30) ist sie wirkungslos, darueber (Last 60) unerfuellbar -- dann
    # verletzt MMA beide Bedingungen zugleich, und das ist der Fall, den die
    # Volumen-Nachrechnung behandelt (Schritt 5), nicht dieser Test.
    LAST_N = 50.0

    @staticmethod
    def _laeufe():
        return _abnahmelaeufe()

    def test_ein_lauf_haelt_die_bedingung_ein(self):
        """Der eigentliche Pflichttest.

        **Der Pruefkoerper wird mitgeprueft.** Waere die Bedingung schon ohne
        Zutun eingehalten, pruefte der Test nichts -- dann taugt die Last
        nicht, und der Test sagt das, statt gruen zu sein.

        Gemessen wird an `schleifenauslastung`, nicht an `G`: `G` traegt die
        adaptive Normierung `c_k`, die sich in jedem Lauf anders entwickelt,
        und ist zwischen zwei Laeufen nicht vergleichbar. Und nicht an
        `funktionale.auswerten(ergebnis.x, ...)`: Eine frisch gebaute Kette
        steht bei beta = 1, der Lauf endete bei beta = 16 -- das waere ein
        ganz anderes Dichtefeld als das, das der Lauf abgeliefert hat.
        """
        a, ohne, mit = self._laeufe()

        unbeschraenkt = schleifenauslastung(a, ohne.dichte)
        assert unbeschraenkt > 1.0, (
            "Der Pruefkoerper ist zu schwach belastet: Die Bedingung wäre auch "
            f"ohne Zutun eingehalten ({unbeschraenkt:.3f})."
        )

        erreicht = max(w.wert for w in mit.festigkeit)
        assert erreicht <= 1.0 + self.TOLERANZ, (
            f"Die Bedingung ist am Ende verletzt: G = {erreicht:.3f}"
        )
        assert schleifenauslastung(a, mit.dichte) <= 1.0 + self.TOLERANZ_MAXIMUM, (
            "G hält, aber die Größe, die es annaehert, nicht -- dann hat die "
            "P-Norm das Maximum verfehlt."
        )

    def test_die_volumenbedingung_bleibt_daneben_bestehen(self):
        """Zwei Bedingungen, nicht eine statt der anderen.

        Wenn MMA die Festigkeit nicht erreichen kann, verletzt es **beide**
        zugleich -- an diesem Verhalten haengt die Unterscheidung zwischen
        "aktiv" und "unerfuellbar", die Schritt 5 braucht.
        """
        a, _ohne, mit = self._laeufe()
        ziel = 1.0 - a.ziel.gewichtsreduktion_prozent / 100.0
        assert mit.volumenanteil <= ziel + 1e-3, (
            f"Volumen {mit.volumenanteil:.4f} über dem Ziel {ziel:.4f}"
        )

    def test_die_bedingung_kostet_steifigkeit(self):
        """Eine zusaetzliche Bedingung kann das Ergebnis nur verschlechtern --
        und wenn nicht, war sie wirkungslos."""
        _a, ohne, mit = self._laeufe()
        assert mit.nachgiebigkeit >= ohne.nachgiebigkeit

    def test_ohne_bedingung_bleibt_das_ergebnisfeld_leer(self):
        """`Ergebnis.festigkeit` sagt, ob mit Bedingung gerechnet wurde.

        Ein Bericht, der das verwechselt, behauptet eine Optimierung, die
        nicht stattgefunden hat.
        """
        _a, ohne, mit = self._laeufe()
        assert ohne.festigkeit == ()
        assert len(mit.festigkeit) == 1

    def test_oc_weist_festigkeitsbedingungen_ab(self):
        """OC kann nur das Volumen -- das Konzept sieht dafuer MMA vor."""
        a = aufgabe(nelx=6, nely=5, nelz=3)
        with pytest.raises(ValueError, match="OC kann nur die Volumenbedingung"):
            fuehre_lauf_aus(
                a,
                optimierer="oc",
                konstanten=Konstanten(max_iterationen=2),
                verfahren="direkt",
                mit_festigkeit=True,
            )
