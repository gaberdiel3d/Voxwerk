# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests des Brueckenterms im Ueberhangfilter.

Konzept, Abschnitt "Brueckenlaenge": Der Ueberhangfilter allein loescht jede
waagerechte Flaeche, die nicht von unten getragen wird. Beim Metall-Pulverbett,
fuer das Langelaars Filter gedacht ist, stimmt das -- dort gibt es keine
Bruecken, weil das Pulver traegt. Beim FDM schafft ein Drucker eine
freitragende Strecke zwischen zwei Stuetzpunkten sehr wohl, bis zu einer
Laenge, die der Nutzer vorgibt.

Die Formulierung stammt aus dem Konzept und ist dort vollstaendig angegeben:

    Stuetz(p) = smax der gedruckten Dichten der Schicht darunter im Stuetzbereich
    Anker(p)  = smin(rho(p), Stuetz(p))
    Bruecke(p, d) = smax ueber alle (a, b) mit (a+b)*|d|*h <= L von
                    smin(Anker(p - a d), Anker(p + b d), rho dazwischen)
    Bruecke(p)    = smax ueber die vier Richtungen
    xi(p)     = smin(rho(p), smax(Stuetz(p), Bruecke(p)))

**Zwei Dinge sind an der Laengenmessung leicht zu uebersehen** und stehen
deshalb hier:

1. Gemessen wird von **Ankermitte zu Ankermitte**, nicht ueber die freie
   Strecke. `(a+b)*h` ist der Abstand der beiden Anker; frei haengen `a+b-1`
   Elemente.
2. Der Ueberhangfilter selbst reicht schon **ein Element ueber jeden Pfeiler
   hinaus** (die 45-Grad-Regel). Die Anker liegen deshalb nicht auf den
   Pfeilern, sondern einen Schritt weiter innen. Jede Erwartung in diesen
   Tests ist daraus hergeleitet und nicht aus einem Lauf abgelesen.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.design import HeavisideProjektion
from voxwerk.manufacturing import Ueberhangfilter

SCHWELLE = 0.5

# --------------------------------------------------------------------------- #
# Hilfen
# --------------------------------------------------------------------------- #


def aufbau(nelx: int, nely: int, nelz: int, laenge_mm: float = 0.0) -> Ueberhangfilter:
    """Filter auf einem Wuerfelgitter mit Kantenlaenge 1 mm."""
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    return Ueberhangfilter(gitter, zonen, winkel_grad=45.0, bruecken_laenge_mm=laenge_mm)


def drucke(filter_: Ueberhangfilter, feld: np.ndarray) -> np.ndarray:
    """Gedruckte Dichte als Feld in der Form (z, y, x)."""
    form = (filter_.gitter.nelz, filter_.gitter.nely, filter_.gitter.nelx)
    return filter_.gedruckte_dichte(feld.ravel()).reshape(form)


# --------------------------------------------------------------------------- #
# Der Aufbau, an dem sich alles nachrechnen laesst
# --------------------------------------------------------------------------- #

# Zwei Pfeiler in einer Scheibe, darueber eine waagerechte Strebe.
#
#   z=3   . . # # # # # # # . . . . . .     <- die Bruecke, x = 2 bis 8
#   z=2   . . # . . . . . # . . . . . .
#   z=1   . . # . . . . . # . . . . . .
#   z=0   . . # . . . . . # . . . . . .     <- Bett
#         0 1 2 3 4 5 6 7 8 9
#
# In Schicht 3 traegt die 45-Grad-Regel bis ein Element neben jeden Pfeiler.
# Anker sind damit x = 2, 3 (links) und 7, 8 (rechts); frei haengen x = 4, 5, 6.
# Fuer jedes freie Element ist das guenstigste Ankerpaar vier Schritte
# auseinander: x = 4 ueber (a=1, b=3), x = 5 ueber (2, 2), x = 6 ueber (3, 1).
# Die Bruecke braucht also L >= 4 mm und faellt bei L < 4 mm ganz aus.

BREITE, DICKE, HOEHE = 15, 1, 4
LINKS, RECHTS = 2, 8
BRUECKE_Z = 3
FREI = (4, 5, 6)
NOETIGE_LAENGE = 4.0


def muster(luecke_bei: int | None = None, nur_links: bool = False) -> np.ndarray:
    feld = np.zeros((HOEHE, DICKE, BREITE), dtype=np.float64)
    feld[:BRUECKE_Z, 0, LINKS] = 1.0
    if not nur_links:
        feld[:BRUECKE_Z, 0, RECHTS] = 1.0
    feld[BRUECKE_Z, 0, LINKS : RECHTS + 1] = 1.0
    if luecke_bei is not None:
        feld[BRUECKE_Z, 0, luecke_bei] = 0.0
    return feld


# --------------------------------------------------------------------------- #
# Ohne Brueckenterm bleibt alles wie bisher
# --------------------------------------------------------------------------- #


class TestOhneBruecken:
    def test_die_vorgabe_ist_null(self):
        """Wer nichts angibt, bekommt genau Langelaars Filter."""
        f = aufbau(6, 1, 6)
        assert f.bruecken_laenge_mm == 0.0

    def test_mit_laenge_null_haengt_die_strebe_durch(self):
        """Der Ueberhangfilter allein traegt nur ein Element weit."""
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=0.0)
        xi = drucke(f, muster())
        assert xi[BRUECKE_Z, 0, LINKS] >= SCHWELLE
        assert xi[BRUECKE_Z, 0, LINKS + 1] >= SCHWELLE  # 45 Grad, ein Element weit
        for x in FREI:
            assert xi[BRUECKE_Z, 0, x] < SCHWELLE, f"x = {x} hätte wegfallen müssen"

    def test_eine_negative_laenge_wird_abgelehnt(self):
        gitter = Gitter(4, 1, 4, h_mm=1.0)
        nel = gitter.nel
        zonen = Zonen(
            aktiv=np.ones(nel, dtype=bool),
            fest=np.zeros(nel, dtype=bool),
            leer=np.zeros(nel, dtype=bool),
        )
        with pytest.raises(ValueError, match="Brückenlänge"):
            Ueberhangfilter(gitter, zonen, bruecken_laenge_mm=-1.0)


# --------------------------------------------------------------------------- #
# Die Laenge entscheidet
# --------------------------------------------------------------------------- #


class TestLaenge:
    def test_kurz_genug_bleibt_die_bruecke_ganz(self):
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=NOETIGE_LAENGE)
        xi = drucke(f, muster())
        strebe = xi[BRUECKE_Z, 0, LINKS : RECHTS + 1]
        assert np.all(strebe >= SCHWELLE), f"Strebe: {np.round(strebe, 3)}"

    def test_ein_millimeter_zu_kurz_und_sie_faellt_aus(self):
        """Die Schwelle ist hergeleitet: das guenstigste Ankerpaar liegt
        vier Schritte auseinander, also braucht es L >= 4 mm."""
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=NOETIGE_LAENGE - 1.0)
        xi = drucke(f, muster())
        for x in FREI:
            assert xi[BRUECKE_Z, 0, x] < SCHWELLE, f"x = {x} hätte wegfallen müssen"

    def test_eine_sehr_grosse_laenge_traegt_nicht_ins_Nichts(self):
        """Auch mit L = 20 mm entsteht kein Material ausserhalb der Strebe."""
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=20.0)
        xi = drucke(f, muster())
        assert np.all(xi[BRUECKE_Z, 0, RECHTS + 2 :] < SCHWELLE)
        assert np.all(xi[BRUECKE_Z, 0, : LINKS - 1] < SCHWELLE)


# --------------------------------------------------------------------------- #
# Eine Bruecke braucht durchgehend Material und zwei Enden
# --------------------------------------------------------------------------- #


class TestBedingungen:
    def test_eine_unterbrochene_bruecke_faellt_ganz_aus(self):
        """Konzept: "Eine Bruecke muss durchgehend Material haben."

        Fehlt in der Mitte ein Element, enthaelt **jedes** Ankerpaar der freien
        Elemente die Luecke -- es gibt also kein tragendes Paar mehr.
        """
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=10.0)
        xi = drucke(f, muster(luecke_bei=5))
        for x in FREI:
            assert xi[BRUECKE_Z, 0, x] < SCHWELLE, f"x = {x} trotz Luecke bei 5"

    def test_einseitig_verankert_traegt_nicht(self):
        """Konzept: "an beiden Enden auf gestuetztem Material enden"."""
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=10.0)
        xi = drucke(f, muster(nur_links=True))
        for x in FREI:
            assert xi[BRUECKE_Z, 0, x] < SCHWELLE, f"x = {x} ohne rechten Anker"
        assert xi[BRUECKE_Z, 0, LINKS + 1] >= SCHWELLE  # die 45 Grad bleiben

    def test_der_anker_muss_selbst_getragen_sein(self):
        """Zwei schwebende Enden tragen keine Bruecke.

        Dieselbe Strebe, aber die Pfeiler beginnen erst eine Schicht ueber dem
        Bett. Dann ist nichts davon druckbar, auch die Enden nicht -- und ohne
        Anker auch die Bruecke nicht.
        """
        feld = muster()
        feld[0, 0, :] = 0.0  # Bettkontakt wegnehmen
        f = aufbau(BREITE, DICKE, HOEHE, laenge_mm=10.0)
        xi = drucke(f, feld)
        assert np.all(xi[BRUECKE_Z, 0, LINKS : RECHTS + 1] < SCHWELLE)


# --------------------------------------------------------------------------- #
# Alle vier Richtungen
# --------------------------------------------------------------------------- #


class TestRichtungen:
    """Konzept: vier Richtungen in der Schicht -- x, y und die beiden Diagonalen."""

    @staticmethod
    def zwei_pfeiler(richtung: tuple[int, int], abstand: int, kante: int = 11):
        """Zwei Pfeiler, um `abstand` Elemente in `richtung` versetzt."""
        feld = np.zeros((HOEHE, kante, kante), dtype=np.float64)
        mitte = kante // 2
        dy, dx = richtung
        enden = []
        for vorzeichen in (-1, +1):
            y = mitte + vorzeichen * (abstand // 2) * dy
            x = mitte + vorzeichen * (abstand // 2) * dx
            feld[:BRUECKE_Z, y, x] = 1.0
            enden.append((y, x))
        # die Strebe dazwischen, in Schicht BRUECKE_Z
        for schritt in range(-(abstand // 2), abstand // 2 + 1):
            feld[BRUECKE_Z, mitte + schritt * dy, mitte + schritt * dx] = 1.0
        return feld, mitte, enden

    # Wie weit die Anker auseinanderliegen, haengt von der Richtung ab -- und
    # das ist nicht offensichtlich. Der Stuetzbereich bei 45 Grad ist ein
    # **Kreuz** aus fuenf Elementen, kein Block: Er reicht nach x und y, aber
    # nicht in die Diagonale. Ueber einem Pfeiler wandert der Anker in der
    # Schicht darueber deshalb entlang x und y um ein Element nach innen, in
    # der Diagonalen nicht. Bei sechs Elementen Pfeilerabstand sind das:
    #
    #   x und y:   6 - 2 = 4 Schritte, also L >= 4 mm
    #   Diagonale: 6 Schritte, also L >= 6 * sqrt(2) = 8,49 mm
    #
    # Die Asymmetrie verschwindet erst ab 54,7 Grad, wo der Stuetzbereich zum
    # vollen 3x3-Block wird.
    @pytest.mark.parametrize(
        ("name", "richtung", "schritte", "je_schritt"),
        [
            ("x", (0, 1), 4, 1.0),
            ("y", (1, 0), 4, 1.0),
            ("Diagonale", (1, 1), 6, np.sqrt(2.0)),
        ],
    )
    def test_die_bruecke_traegt_in_jeder_richtung(self, name, richtung, schritte, je_schritt):
        kante = 11
        feld, mitte, _ = self.zwei_pfeiler(richtung, abstand=6, kante=kante)
        noetig = schritte * je_schritt

        knapp = aufbau(kante, kante, HOEHE, laenge_mm=noetig - 0.01)
        reicht = aufbau(kante, kante, HOEHE, laenge_mm=noetig + 0.01)
        assert drucke(knapp, feld)[BRUECKE_Z, mitte, mitte] < SCHWELLE, (
            f"{name}: zu kurz, trägt aber"
        )
        assert drucke(reicht, feld)[BRUECKE_Z, mitte, mitte] >= SCHWELLE, (
            f"{name}: lang genug, trägt nicht"
        )

    def test_die_diagonale_wird_mit_wurzel_zwei_gemessen(self):
        """Sechs Schritte diagonal sind 8,49 mm, nicht 6 mm.

        Geprueft wird mit genau der Laenge, die fuer sechs **gerade** Schritte
        reichen wuerde. Faellt der Test, wird die Diagonale wie eine Gerade
        gerechnet -- eine Bruecke waere dann um den Faktor 1,41 zu lang
        zugelassen.
        """
        kante = 11
        feld, mitte, _ = self.zwei_pfeiler((1, 1), abstand=6, kante=kante)
        f = aufbau(kante, kante, HOEHE, laenge_mm=6.0)
        assert drucke(f, feld)[BRUECKE_Z, mitte, mitte] < SCHWELLE


# --------------------------------------------------------------------------- #
# Die Eigenschaften, die das Konzept zusichert
# --------------------------------------------------------------------------- #


class TestEigenschaften:
    def test_mehr_dichte_ergibt_nie_weniger_gedruckte_dichte(self):
        """Konzept: smin und smax sind monoton steigend."""
        rng = np.random.default_rng(17)
        f = aufbau(10, 3, 6, laenge_mm=5.0)
        n = f.n_aktiv
        for _ in range(5):
            x = rng.random(n)
            mehr = np.clip(x + rng.random(n) * 0.3, 0.0, 1.0)
            assert np.all(f.forward(mehr) >= f.forward(x) - 1e-12)

    def test_gradient_stimmt_mit_dem_differenzenquotienten(self):
        """Pflichttest des Konzepts: Gradiententest, auch mit Brueckenterm."""
        rng = np.random.default_rng(19)
        f = aufbau(7, 3, 5, laenge_mm=4.0)
        n = f.n_aktiv
        x = rng.uniform(0.2, 0.8, n)
        w = rng.standard_normal(n)

        analytisch = f.backward(x, w)
        h = 1e-6
        numerisch = np.zeros_like(x)
        for k in range(n):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = float(w @ (f.forward(auf) - f.forward(ab))) / (2 * h)
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)

    def test_der_gradient_ist_nie_negativ(self):
        rng = np.random.default_rng(23)
        f = aufbau(7, 3, 5, laenge_mm=4.0)
        x = rng.uniform(0.2, 0.8, f.n_aktiv)
        assert np.all(f.backward(x, np.ones(f.n_aktiv)) >= -1e-12)

    def test_eine_laengere_bruecke_nimmt_nie_material_weg(self):
        """Mehr erlaubte Laenge darf nur mehr stehen lassen, nie weniger."""
        rng = np.random.default_rng(29)
        gitter_x, gitter_y, gitter_z = 10, 3, 6
        x = rng.random(gitter_x * gitter_y * gitter_z)
        vorher = None
        for laenge in (0.0, 2.0, 4.0, 8.0):
            f = aufbau(gitter_x, gitter_y, gitter_z, laenge_mm=laenge)
            xi = f.forward(x)
            if vorher is not None:
                assert np.all(xi >= vorher - 1e-12), f"L = {laenge} nimmt Material weg"
            vorher = xi

    def test_eine_winzige_bruecke_ergibt_keine_unendliche_ableitung(self):
        """Regression: der Kehrwert von Bruecke^(P-1) lief ueber.

        Der Rueckwaertsgang rechnete d traeger / d Bruecke = Bruecke^(P-1) * vor
        und unmittelbar danach d Bruecke / d Kandidat = Kandidat^(P-1) /
        Bruecke^(P-1). Bei winziger, aber **positiver** Bruecke laeuft
        Bruecke^39 so weit unter, dass der Kehrwert unendlich wird -- die
        Bedingung Bruecke > 0 traf dabei weiter zu und schuetzte nicht. Das
        Unendlich traf den untergelaufenen Faktor daneben, und aus
        unendlich mal null wurde NaN mitten im Gradienten.

        Aufgefallen ist es nicht an einem Test, sondern an RuntimeWarnings in
        einem Messlauf -- die Suite lief gruen, weil ihre Gitter zu flach
        waren, um das schmale Fenster zu treffen.

        Jetzt kuerzt sich Bruecke^(P-1) analytisch heraus und kommt gar nicht
        mehr vor. Geprueft wird mit dem Feld, das gewarnt hat: eine hart
        projizierte Dichte, deren kleine Werte viele Groessenordnungen
        auseinanderliegen.
        """
        f = aufbau(20, 8, 20, laenge_mm=5.0)
        feld = HeavisideProjektion(beta=16.0).forward(np.random.default_rng(0).random(f.n_aktiv))

        # Erst nachweisen, dass das Feld das kritische Fenster trifft --
        # sonst prueft der Test unbemerkt nichts mehr. Ueberlaufen kann der
        # Kehrwert, sobald Bruecke^(P-1) unter die kleinste normale Zahl
        # faellt, also ab etwa 1,25e-8.
        bruecken = f._durchlauf(feld.reshape(f._form)).bruecken[1:]
        kleinste = min(b[b > 0.0].min() for b in bruecken if np.any(b > 0.0))
        assert 0.0 < kleinste < 1.25e-8, (
            f"kleinste positive Bruecke {kleinste:.3e} liegt außerhalb des "
            "kritischen Fensters -- der Test hat seine Zaehne verloren"
        )

        # Unterlauf ist erlaubt und richtig: winzig hoch 39 ist null. Nur NaN,
        # Division durch null und Ueberlauf duerfen nicht vorkommen.
        with np.errstate(invalid="raise", divide="raise", over="raise", under="ignore"):
            ableitung = f.backward(feld, np.ones(f.n_aktiv))
        assert np.all(np.isfinite(ableitung))

    # Die beiden Felder, die nachweisbar je eine Stelle zum Ueberlaufen
    # gebracht haben, dazu drei, die die Raender allgemein abklopfen. Wer hier
    # etwas aendert, soll wissen, was er aufgibt: die ersten beiden sind
    # gesucht und gefunden, nicht geraten. Welche Zeile sie trafen, steht im
    # Namen -- gegen die alte Fassung nachgestellt, nicht vermutet.
    EXTREMFELDER = [
        (
            "Projektion beta=64 -- Nenner im Brückenterm",
            lambda n: HeavisideProjektion(beta=64.0).forward(np.random.default_rng(4).random(n)),
        ),
        (
            "x hoch 256 -- Nenner in Gleichung 14",
            lambda n: np.random.default_rng(2).random(n) ** 256,
        ),
        ("x hoch 64", lambda n: np.random.default_rng(0).random(n) ** 64),
        ("ueberall 1 - 1e-15", lambda n: np.full(n, 1.0 - 1e-15)),
        (
            "nur 1-1e-12 und 1e-12",
            lambda n: np.where(np.random.default_rng(41).random(n) > 0.5, 1.0 - 1e-12, 1e-12),
        ),
    ]

    @pytest.mark.parametrize("name,bauen", EXTREMFELDER, ids=[n for n, _ in EXTREMFELDER])
    def test_kein_nenner_laeuft_ueber(self, name, bauen):
        """Regression: im Rueckwaertsgang stand ein Nenner, der null werden
        konnte, ohne null zu sein.

        Der Ausdruck `t^(P-1) * (Summe t^P)^(1/q - 1)` kommt an drei Stellen
        vor: im Brueckenterm, in jedem Kandidaten und in Gleichung (14).
        Einzeln gerechnet wird `Summe t^P` subnormal, sobald alle Terme klein
        sind -- 1e-8 hoch 40 ist 1e-320 --, und der negative Exponent darauf
        laeuft ueber. Die Bedingung `Summe > 0` sah richtig aus und half
        nicht, denn subnormal ist nicht null. Aus unendlich mal der
        untergelaufenen Null daneben wurde NaN mitten im Gradienten.

        Zwei der drei Stellen sind damit nachweislich uebergelaufen; die
        ersten beiden Faelle unten sind die gefundenen Ausloeser. Fuer die
        dritte -- den Kandidaten -- gibt es keinen: sie braeuchte einen
        groessten Spannenterm im Band von etwa 1e-8,1 bis 1e-7,7, und in 150
        Versuchen kam der nicht vor. Umgebaut ist sie trotzdem, weil alle drei
        jetzt denselben Weg nehmen; eine Stelle, die rechnerisch dieselbe ist,
        soll nicht in einer eigenen Fassung daliegen.

        Gefunden hat das keine Testreihe, sondern RuntimeWarnings in einem
        Messlauf -- und zwar in einem, aus dem ich schon eine Folgerung
        gezogen hatte (Fehler 46 bis 48). Deshalb steht die Suche hier
        dauerhaft.

        Unterlauf ist erlaubt und richtig -- winzig hoch 40 **ist** null. Nur
        NaN, Division durch null und Ueberlauf duerfen nicht vorkommen.
        """
        f = aufbau(20, 8, 20, laenge_mm=5.0)
        feld = bauen(f.n_aktiv)
        with np.errstate(invalid="raise", divide="raise", over="raise", under="ignore"):
            ableitung = f.backward(feld, np.ones(f.n_aktiv))
        assert np.all(np.isfinite(ableitung)), name

    def test_die_normierung_aendert_die_ableitung_nicht(self):
        """Die normierte Fassung ist dieselbe Rechnung, nur tragfaehig.

        Geprueft am Differenzenquotienten bei Dichten, die weit von den
        kritischen Raendern liegen -- dort war die alte Fassung in Ordnung,
        und genau dort muss die neue dasselbe liefern.
        """
        rng = np.random.default_rng(43)
        f = aufbau(8, 4, 6, laenge_mm=5.0)
        n = f.n_aktiv
        x = rng.uniform(0.25, 0.75, n)
        w = rng.standard_normal(n)

        analytisch = f.backward(x, w)
        h = 1e-6
        numerisch = np.zeros_like(x)
        for k in range(n):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = float(w @ (f.forward(auf) - f.forward(ab))) / (2 * h)
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)


# --------------------------------------------------------------------------- #
# Das vielfache glatte Minimum
# --------------------------------------------------------------------------- #


class TestGlattesMinimumUeberViele:
    """Warum die Spanne nicht mit verschachteltem smin gerechnet wird.

    Langelaar erklaert `smin` nur fuer zwei Argumente. Fuer eine Brueckenspanne
    braucht es das Minimum ueber viele. Verschachtelt man den Zweierfall, haengt
    das Ergebnis von der **Reihenfolge** ab -- nachgemessen streuen dieselben
    acht Werte ueber 2,9e-2, je nachdem wie man sie anordnet. Fuer das
    schwaechste Glied einer Bruecke waere das offensichtlich falsch.

    Gerechnet wird deshalb ueber das Komplement des glatten Maximums, das in
    der Stufe ohnehin steckt: `smin(v) = 1 - smax(1 - v)`.
    """

    def test_die_reihenfolge_ist_egal(self):
        rng = np.random.default_rng(31)
        f = aufbau(4, 1, 4, laenge_mm=2.0)
        werte = np.array([0.95, 0.88, 0.62, 0.99, 0.74, 0.91, 0.83, 0.70])
        ergebnisse = {
            float(f.smin_ueber_viele(rng.permutation(werte)[None, :], achse=1)[0])
            for _ in range(50)
        }
        assert max(ergebnisse) - min(ergebnisse) < 1e-12

    def test_lauter_einsen_bleiben_eins(self):
        f = aufbau(4, 1, 4, laenge_mm=2.0)
        for n in (2, 5, 12):
            werte = np.ones((1, n))
            assert float(f.smin_ueber_viele(werte, achse=1)[0]) == pytest.approx(1.0)

    def test_eine_einzige_luecke_bricht_die_spanne(self):
        f = aufbau(4, 1, 4, laenge_mm=2.0)
        werte = np.ones((1, 8))
        werte[0, 3] = 0.0
        assert float(f.smin_ueber_viele(werte, achse=1)[0]) == pytest.approx(0.0, abs=1e-12)


# --------------------------------------------------------------------------- #
# Ein Anker muss selbst druckbar sein
# --------------------------------------------------------------------------- #


class TestAnkerBrauchtSelbstStuetzung:
    """Eine geschuetzte Zone, die schwebt, darf keine Bruecke verankern.

    Das Konzept definiert `Anker = smin(rho, Stuetz)` -- der Anker **ist** die
    stuetzungsbegrenzte Dichte. Der Code setzte danach noch `fest -> 1`, und
    damit wurde ein schwebendes geschuetztes Element zum tragfaehigen Anker.

    Am Testteil des Nutzers hat das zugeschlagen: Der untere Rand des oberen
    Schraubenlochs liegt in der Lage "hochkant" in einer Schicht, unter der
    nichts steht. Der Optimierer hat daran eine Bruecke von genau 10 mm
    aufgehaengt -- 60 Elemente, 217,7 mm^2. Die Gegenprobe ohne Schutz liess
    von den 60 nur 12 uebrig und den Ring selbst auf 0,005 zusammenfallen
    (siehe `befunde.md`, 11.10.2026).

    Dass die geschuetzte Zone die Schicht **ueber** sich weiter stuetzt,
    bleibt richtig und bleibt so: Das Material wird dort stehen, notfalls auf
    Stuetzmaterial gedruckt. Nur als Anker **in derselben Schicht** taugt es
    nicht, denn dort wird es im selben Zug gedruckt wie die Bruecke.
    """

    @staticmethod
    def aufbau_mit_schwebendem_anker(anker_getragen: bool):
        """Ein getragener Rand, eine Luecke, und ein geschuetzter Anker.

        Der geschuetzte Block sitzt in der Pruefschicht am linken Rand. Mit
        `anker_getragen` steht darunter eine Saeule, ohne schwebt er.
        """
        nelx, nely, nelz = 16, 3, 4
        g = Gitter(nelx, nely, nelz, h_mm=1.0)
        fest = np.zeros((nelz, nely, nelx), dtype=bool)
        fest[2, :, 1] = True  # der Anker, in der Pruefschicht
        feld = np.zeros((nelz, nely, nelx))
        feld[0] = 0.0
        feld[1, :, 8:] = 1.0  # getragener Rand rechts, waechst vom Bett
        feld[0, :, 8:] = 1.0
        if anker_getragen:
            feld[0, :, 1] = 1.0
            feld[1, :, 1] = 1.0
        feld[2, :, 1:9] = 1.0  # Anker, Luecke und Anschluss in einer Schicht
        zonen = Zonen(aktiv=~fest.ravel(), fest=fest.ravel(), leer=np.zeros(g.nel, dtype=bool))
        # Brueckenlaenge 8 mm: Anker bei x=1, getragen ab x=8, dazwischen
        # sechs Elemente -- (a+b) = 7 waere zu lang, 8 mm erlauben a+b = 8.
        f = Ueberhangfilter(g, zonen, winkel_grad=45.0, bruecken_laenge_mm=8.0)
        gedruckt = f.gedruckte_dichte(feld.ravel()[zonen.aktiv]).reshape(nelz, nely, nelx)
        return gedruckt

    # Die freie Spanne sind x = 2 bis 6. Nicht bis 7: Das Element bei x = 7
    # ist von Schicht 1 bei x = 8 echt gestuetzt, die 45-Grad-Stuetze reicht
    # ein Element seitwaerts. Es in die Spanne zu nehmen war der erste Anlauf
    # dieses Tests, und er schlug auch nach der Korrektur fehl -- zu Recht.
    SPANNE = slice(2, 7)

    def test_ein_getragener_anker_traegt_die_bruecke(self):
        """Die Gegenprobe: So soll es sein, und so muss es bleiben."""
        gedruckt = self.aufbau_mit_schwebendem_anker(anker_getragen=True)
        spanne = gedruckt[2, :, self.SPANNE]
        assert float(spanne.min()) > 0.5, (
            f"die Bruecke trägt nicht, kleinste Dichte {spanne.min():.4f}"
        )

    def test_ein_schwebender_anker_traegt_nicht(self):
        """Der eigentliche Test. Vorher trug er, weil `fest` auf 1 gesetzt wurde."""
        gedruckt = self.aufbau_mit_schwebendem_anker(anker_getragen=False)
        spanne = gedruckt[2, :, self.SPANNE]
        assert float(spanne.max()) < 0.5, (
            f"die Bruecke hängt an einem schwebenden Anker, größte Dichte {spanne.max():.4f}"
        )

    def test_echt_gestuetztes_material_bleibt_auch_bei_schwebendem_anker(self):
        """Die Korrektur darf nicht ueber ihr Ziel hinausschiessen.

        Bei x = 7 und x = 8 steht Material, das von Schicht 1 bei x = 8
        getragen wird -- mit dem Brueckenterm hat es nichts zu tun. Es muss
        stehen bleiben, sonst waere aus der Korrektur ein neuer Fehler
        geworden.
        """
        gedruckt = self.aufbau_mit_schwebendem_anker(anker_getragen=False)
        assert float(gedruckt[2, :, 7:9].min()) > 0.5

    def test_die_geschuetzte_zone_selbst_bleibt_stehen(self):
        """Der Schutz gilt weiter -- nur als Anker taugt er nicht.

        Sonst waere aus der Korrektur ein zweiter Fehler geworden: Eine
        geschuetzte Zone ist eine Vorgabe des Nutzers und wird nicht entfernt,
        auch wenn sie schwebt. Dass sie dann Stuetzmaterial braucht, sagt die
        Netzpruefung.
        """
        for getragen in (True, False):
            gedruckt = self.aufbau_mit_schwebendem_anker(anker_getragen=getragen)
            assert float(gedruckt[2, :, 1].min()) == pytest.approx(1.0), (
                f"geschützte Zone entfernt (anker_getragen={getragen})"
            )

    def test_gradient_stimmt_weiter(self):
        """Der Vorwaertsweg hat sich geaendert, also neu pruefen."""
        rng = np.random.default_rng(211)
        nelx, nely, nelz = 8, 3, 5
        g = Gitter(nelx, nely, nelz, h_mm=1.0)
        fest = np.zeros((nelz, nely, nelx), dtype=bool)
        fest[2, :, 1] = True
        zonen = Zonen(aktiv=~fest.ravel(), fest=fest.ravel(), leer=np.zeros(g.nel, dtype=bool))
        f = Ueberhangfilter(g, zonen, winkel_grad=45.0, bruecken_laenge_mm=4.0)
        n = f.n_aktiv
        x = rng.uniform(0.3, 0.7, n)
        w = rng.standard_normal(n)

        analytisch = f.backward(x, w)
        h = 1e-6
        numerisch = np.zeros_like(x)
        for k in range(n):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = float(w @ (f.forward(auf) - f.forward(ab))) / (2 * h)
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)
