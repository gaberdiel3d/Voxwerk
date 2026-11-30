# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests des Ueberhangfilters, der Stufe zwischen Projektion und Zonenmaske.

Die Pflichttests aus dem Konzept, M5: "Gradiententest, auch mit Brueckenterm;
Monotonie (mehr rho ergibt nie weniger xi); Material auf einer geschuetzten
Zone gilt als gestuetzt; [...] Vergleich mit dem Ueberhangfilter von pyMOTO bei
gleichen Parametern; Winkel 30, 45 und 60 Grad am Testkoerper (wirksamer Winkel
richtig gerundet und angezeigt)."

Der Brueckenterm und die Pruefung am Netz stehen in eigenen Dateien; hier geht
es um den Ueberhangfilter allein.

Zwei Dinge sind hier bewusst **hergeleitet statt hingeschrieben**:

* Die darstellbaren Winkel werden aus den Nachbarabstaenden gerechnet, nicht
  als Zahlenliste erwartet. Sonst prueft der Test die Liste und nicht die
  Rechnung.
* Die Schranke fuer den Rest, den der Filter stehen laesst, ist `sqrt(eps)/2`
  und kommt aus der Formel des glatten Minimums. Nach den Fehlern 17, 18 und 24
  steht in einem Test keine abgelesene Zahl mehr.

Langelaar (2017), Gleichungen (3), (5) und (6). Die Arbeit liegt vor; die
Abweichungen der Referenzimplementierung sind in `befunde.md` festgehalten.
"""

from __future__ import annotations

import numpy as np
import pytest
from hilfen import rest_nach_schichten
from hilfen_pymoto import pymoto_oder_ueberspringen

from voxwerk.core import Gitter, Zonen
from voxwerk.design import Zonenmaske
from voxwerk.manufacturing import (
    Ueberhangfilter,
    darstellbare_winkel,
    unerreichbare_elemente,
    wirksamer_winkel,
)

# --------------------------------------------------------------------------- #
# Hilfen
# --------------------------------------------------------------------------- #


def gitter(nelx: int = 5, nely: int = 5, nelz: int = 5) -> Gitter:
    """Wuerfelgitter mit Kantenlaenge 1 mm."""
    return Gitter(nelx, nely, nelz, h_mm=1.0)


def zonen_aus(g: Gitter, fest: np.ndarray | None = None, leer: np.ndarray | None = None) -> Zonen:
    """Zonen zu einem Gitter; was nicht fest oder leer ist, ist aktiv."""
    nel = g.nel
    f = np.zeros(nel, dtype=bool) if fest is None else fest.ravel().astype(bool)
    e = np.zeros(nel, dtype=bool) if leer is None else leer.ravel().astype(bool)
    return Zonen(aktiv=~(f | e), fest=f, leer=e)


def leeres_feld(g: Gitter) -> np.ndarray:
    """Dreidimensionales Feld in der Form, die die Stufen benutzen: (z, y, x)."""
    return np.zeros((g.nelz, g.nely, g.nelx), dtype=np.float64)


def aktive_werte(feld: np.ndarray, z: Zonen) -> np.ndarray:
    """Aus einem (z, y, x)-Feld die Entwurfsvariablen herausgreifen."""
    return feld.ravel()[z.aktiv]


def als_feld(werte: np.ndarray, g: Gitter, z: Zonen) -> np.ndarray:
    """Aktive Werte zurueck in ein (z, y, x)-Feld, der Rest bleibt null."""
    voll = np.zeros(g.nel, dtype=np.float64)
    voll[z.aktiv] = werte
    return voll.reshape((g.nelz, g.nely, g.nelx))


def rest(eps: float) -> float:
    """Was das glatte Minimum bei ungleichen Eingaben stehen laesst.

    Aus Gleichung (3): `smin(x, X) = (x + X - sqrt((x-X)^2 + eps) + sqrt(eps))/2`.
    Fuer `|x - X|` gross gegen `sqrt(eps)` bleibt davon `sqrt(eps)/2` uebrig.
    Langelaar nennt das "the true minimum is slightly overestimated".
    """
    return float(np.sqrt(eps) / 2.0)


# --------------------------------------------------------------------------- #
# Der wirksame Winkel
# --------------------------------------------------------------------------- #


class TestWirksamerWinkel:
    """Das Konzept: nach unten runden, auf die sichere Seite, und anzeigen."""

    def test_darstellbar_sind_die_arkustangens_der_brueche(self):
        """Hergeleitet, nicht abgeschrieben (Konzept, 30.11.2026).

        Die Steigung wird auf einen Bruch p/q mit q <= Q_MAX gerundet; darstellbar sind damit
        genau die Winkel atan(p/q). Bis zum 30.11.2026 waren es nur die Nachbarabstaende
        atan(sqrt(dx^2 + dy^2)) in der Schicht darunter.
        """
        from fractions import Fraction

        from voxwerk.manufacturing.ueberhang import Q_MAX

        brueche = {Fraction(p, q) for q in range(1, Q_MAX + 1) for p in range(0, 3 * q + 1)}
        erwartet = [float(np.degrees(np.arctan(float(b)))) for b in sorted(brueche)]
        gemessen = darstellbare_winkel(bis_grad=float(np.degrees(np.arctan(3.0))))
        assert gemessen == pytest.approx(erwartet)

    def test_die_ersten_werte(self):
        """Gegenprobe zur Formel: 0, atan(1/6), atan(1/5) ... und 45 Grad ist dabei."""
        werte = darstellbare_winkel(bis_grad=70.0)
        assert werte[0] == pytest.approx(0.0)
        assert werte[1] == pytest.approx(np.degrees(np.arctan(1.0 / 6.0)))
        assert werte[2] == pytest.approx(np.degrees(np.arctan(1.0 / 5.0)))
        assert 45.0 in werte

    @pytest.mark.parametrize(
        ("eingabe", "erwartet"),
        [
            (0.0, 0.0),
            (30.0, np.degrees(np.arctan(1.0 / 2.0))),  # bis 30.11.2026: 0 Grad
            (44.9, np.degrees(np.arctan(5.0 / 6.0))),
            (45.0, 45.0),
            (50.0, np.degrees(np.arctan(7.0 / 6.0))),
            (60.0, np.degrees(np.arctan(5.0 / 3.0))),
            (70.0, np.degrees(np.arctan(8.0 / 3.0))),
        ],
    )
    def test_wird_nach_unten_gerundet(self, eingabe, erwartet):
        assert wirksamer_winkel(eingabe) == pytest.approx(erwartet)
        assert wirksamer_winkel(eingabe) <= eingabe + 1e-9

    def test_der_filter_zeigt_den_wirksamen_winkel(self):
        """Das Konzept verlangt, dass der wirksame Winkel sichtbar ist -- axial und diagonal."""
        g = gitter()
        f = Ueberhangfilter(g, zonen_aus(g), winkel_grad=60.0)
        assert f.winkel_grad == pytest.approx(60.0)
        assert f.wirksamer_winkel_grad == pytest.approx(np.degrees(np.arctan(5.0 / 3.0)))
        assert f.diagonaler_winkel_grad == pytest.approx(np.degrees(np.arctan(np.sqrt(2.0))))

    def test_ein_negativer_winkel_wird_abgelehnt(self):
        g = gitter()
        with pytest.raises(ValueError, match="Überhangwinkel"):
            Ueberhangfilter(g, zonen_aus(g), winkel_grad=-1.0)

    def test_ein_winkel_ab_90_grad_wird_abgelehnt(self):
        """Ab 90 Grad waere jede Lage gestuetzt, der Filter also wirkungslos."""
        g = gitter()
        with pytest.raises(ValueError, match="Überhangwinkel"):
            Ueberhangfilter(g, zonen_aus(g), winkel_grad=90.0)


# --------------------------------------------------------------------------- #
# Der Stuetzbereich
# --------------------------------------------------------------------------- #


class TestStuetzbereich:
    """Langelaar: "the element directly below the element, and the direct
    neighbours thereof"; in 3D "a support region of 5 or 9 elements"."""

    @pytest.mark.parametrize(
        ("winkel", "anzahl"),
        # Erstes Fenster; 54,8 Grad ist seit dem 30.11.2026 7/5 mit Radius 2 (bis dahin 9).
        [(0.0, 1), (45.0, 5), (54.8, 13), (63.5, 13)],
    )
    def test_die_anzahl_waechst_mit_dem_winkel(self, winkel, anzahl):
        g = gitter()
        f = Ueberhangfilter(g, zonen_aus(g), winkel_grad=winkel)
        assert len(f.stuetzversaetze) == anzahl

    def test_bei_45_grad_sind_es_das_element_darunter_und_vier_nachbarn(self):
        g = gitter()
        f = Ueberhangfilter(g, zonen_aus(g), winkel_grad=45.0)
        erwartet = {(0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)}
        assert {tuple(v) for v in f.stuetzversaetze} == erwartet

    def test_der_bereich_ist_punktsymmetrisch(self):
        """Sonst haette der Filter eine Vorzugsrichtung in der Ebene."""
        g = gitter()
        for winkel in (45.0, 54.8, 63.5):
            f = Ueberhangfilter(g, zonen_aus(g), winkel_grad=winkel)
            versaetze = {tuple(v) for v in f.stuetzversaetze}
            assert {(-dy, -dx) for dy, dx in versaetze} == versaetze


# --------------------------------------------------------------------------- #
# Was der Filter mit Material macht
# --------------------------------------------------------------------------- #


class TestDruckbarkeit:
    def test_das_bett_stuetzt_die_unterste_schicht(self):
        """Langelaar: "all elements supported by the base plate can be printed"."""
        g = gitter()
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        feld = leeres_feld(g)
        feld[0, 2, 2] = 1.0
        xi = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        assert xi[0, 2, 2] == pytest.approx(1.0)

    def test_schwebendes_material_verschwindet(self):
        """Ein Block ohne irgendetwas darunter ist nicht druckbar."""
        g = gitter()
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        feld = leeres_feld(g)
        feld[3, 2, 2] = 1.0
        xi = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        assert xi[3, 2, 2] <= rest(f.eps) + 1e-9

    def test_eine_senkrechte_saeule_bleibt_stehen(self):
        g = gitter()
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        feld = leeres_feld(g)
        feld[:, 2, 2] = 1.0
        xi = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        assert np.all(xi[:, 2, 2] >= 1.0 - rest(f.eps) - 1e-9)

    def test_ein_versatz_um_ein_element_je_schicht_bleibt(self):
        """Genau 45 Grad -- der Grenzfall, der erhalten bleiben muss."""
        g = gitter()
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z, winkel_grad=45.0)
        feld = leeres_feld(g)
        for schicht in range(g.nelz):
            feld[schicht, 2, schicht] = 1.0
        xi = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        for schicht in range(g.nelz):
            assert xi[schicht, 2, schicht] >= 1.0 - rest(f.eps) - 1e-9

    def test_ein_versatz_um_zwei_elemente_je_schicht_verschwindet(self):
        """Steiler als 45 Grad, also nicht mehr gestuetzt."""
        g = gitter(nelx=9, nely=3, nelz=4)
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z, winkel_grad=45.0)
        feld = leeres_feld(g)
        for schicht in range(g.nelz):
            feld[schicht, 1, 2 * schicht] = 1.0
        xi = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        assert xi[0, 1, 0] == pytest.approx(1.0)
        assert np.all(xi[1:, 1, :] <= rest(f.eps) + 1e-9)

    def test_bei_54_grad_traegt_auch_die_diagonale(self):
        """Der Unterschied zwischen fuenf und neun Stuetzelementen, sichtbar."""
        g = gitter()
        feld = leeres_feld(g)
        for schicht in range(g.nelz):
            feld[schicht, schicht, schicht] = 1.0
        z = zonen_aus(g)
        x = aktive_werte(feld, z)

        eng = Ueberhangfilter(g, z, winkel_grad=45.0)
        weit = Ueberhangfilter(g, z, winkel_grad=54.8)
        xi_eng = als_feld(eng.forward(x), g, z)
        xi_weit = als_feld(weit.forward(x), g, z)

        assert xi_eng[2, 2, 2] <= rest(eng.eps) + 1e-9
        assert xi_weit[2, 2, 2] >= 1.0 - rest(weit.eps) - 1e-9

    def test_vollmaterial_bleibt_voll(self):
        """Langelaar nennt fuer eps = 1e-4 einen Ueberschwinger unter 0,5 %."""
        g = gitter()
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        xi = f.forward(np.ones(z.n_aktiv))
        assert np.all(xi >= 1.0 - 1e-12)
        assert np.all(xi <= 1.0 + rest(f.eps) + 1e-9)

    def test_der_ueberschwinger_folgt_der_formel(self):
        """Nicht nur klein, sondern genau so gross wie die Formel sagt.

        `sqrt(eps)/2` ist nur die **Asymptote** fuer `|x - Xi| >> sqrt(eps)`.
        Beim Vollmaterialblock ist `Xi = n_S^(1/Q) = 1,0436`, der Abstand also
        0,0437 -- gegen `sqrt(eps) = 0,01` nur Faktor 4,4. Exakt sind es 0,00443
        statt 0,005, also 11 Prozent weniger. Geprueft wird deshalb gegen die
        ausgeschriebene Gleichung (3), nicht gegen die Asymptote.
        """
        # Nur **eine** gerechnete Schicht ueber dem Bett. Bei mehreren wuerde
        # sich der Rest von Schicht zu Schicht aufschaukeln (siehe den Test
        # darunter), und die Einzelschichtformel traefe nicht mehr.
        g = gitter(nelz=2)
        z = zonen_aus(g)
        for eps in (1e-4, 1e-6, 1e-8):
            f = Ueberhangfilter(g, z, eps=eps)
            n_s = len(f.stuetzversaetze)
            q = f.p + np.log(n_s) / np.log(f.xi_0)
            r = 1.0 - n_s ** (1.0 / q)  # x - Xi bei lauter Einsen, im Inneren
            erwartet = (np.sqrt(eps) - (np.sqrt(r * r + eps) - abs(r))) / 2.0
            xi = f.forward(np.ones(z.n_aktiv))
            assert float(xi.max() - 1.0) == pytest.approx(erwartet, rel=1e-9)

    def test_die_dichte_steigt_in_aufbaurichtung_an(self):
        """Die bekannte Schwaeche der Formulierung, hier nachgewiesen.

        Langelaar: "the employed numerical approximations allow for a small but
        gradual increase of density in the build direction, which sometimes
        shows in converged results". Der Rest einer Schicht geht als Stuetzwert
        in die naechste ein und waechst dabei weiter. Das Gegenmittel der
        Arbeit -- Fortsetzung auf xi_0 -- ist in `arbeitsstand.md` vorgemerkt;
        hier wird erst einmal belegt, dass es den Effekt wirklich gibt.
        """
        g = gitter(nelz=8)
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        xi = als_feld(f.forward(np.ones(z.n_aktiv)), g, z)
        je_schicht = [float(xi[s].max()) for s in range(g.nelz)]
        assert je_schicht[0] == pytest.approx(1.0)
        assert all(b >= o - 1e-15 for o, b in zip(je_schicht[1:], je_schicht[2:], strict=False))
        assert je_schicht[-1] > je_schicht[1]

    def test_die_asymptote_wird_bei_kleinem_eps_erreicht(self):
        """Gegenprobe zur vorigen Begruendung: Mit kleinerem eps greift sie."""
        g = gitter()
        z = zonen_aus(g)
        for eps in (1e-8, 1e-10):
            f = Ueberhangfilter(g, z, eps=eps)
            xi = f.forward(np.ones(z.n_aktiv))
            assert float(xi.max() - 1.0) == pytest.approx(rest(eps), rel=0.01)


# --------------------------------------------------------------------------- #
# Zonen
# --------------------------------------------------------------------------- #


class TestZonen:
    """Konzept: "feste Elemente gehen als gedruckt und stuetzend (xi = 1),
    leere als nicht stuetzend (xi = 0) in die Stuetzung ein"."""

    def test_material_auf_einer_geschuetzten_zone_gilt_als_gestuetzt(self):
        """Der Fehler, den das Konzept unter "Typische Fehler" auffuehrt."""
        g = gitter()
        fest = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        fest[0:2, 2, 2] = True
        z = zonen_aus(g, fest=fest)
        f = Ueberhangfilter(g, z)

        feld = leeres_feld(g)
        feld[2, 2, 2] = 1.0
        xi_voll = f.gedruckte_dichte(aktive_werte(feld, z))
        assert xi_voll.reshape((g.nelz, g.nely, g.nelx))[2, 2, 2] >= 1.0 - rest(f.eps) - 1e-9

    def test_feste_elemente_bleiben_eins(self):
        g = gitter()
        fest = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        fest[3, 2, 2] = True  # schwebend, waere ohne Sonderbehandlung weg
        z = zonen_aus(g, fest=fest)
        f = Ueberhangfilter(g, z)
        xi = f.gedruckte_dichte(np.zeros(z.n_aktiv)).reshape((g.nelz, g.nely, g.nelx))
        assert xi[3, 2, 2] == pytest.approx(1.0)

    def test_leere_elemente_stuetzen_nicht(self):
        """Geprueft wird der Gegensatz, nicht eine absolute Schranke.

        Ein absoluter Grenzwert waere hier falsch: Die vier Seitennachbarn der
        Luecke tragen selbst einen Rest von etwa `sqrt(eps)/2`, und das glatte
        Maximum sammelt ihn auf. Was zaehlt, ist, dass die Saeule oberhalb der
        Luecke abreisst -- also unter die Entscheidungsschwelle 0,5 faellt, mit
        der ueberall im Projekt binarisiert wird.
        """
        g = gitter()
        feld = leeres_feld(g)
        feld[0:3, 2, 2] = 1.0

        ohne_luecke = zonen_aus(g)
        voll = Ueberhangfilter(g, ohne_luecke)
        xi_voll = als_feld(voll.forward(aktive_werte(feld, ohne_luecke)), g, ohne_luecke)
        assert xi_voll[2, 2, 2] >= 1.0 - rest(voll.eps)

        leer = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        leer[1, 2, 2] = True
        mit_luecke = zonen_aus(g, leer=leer)
        f = Ueberhangfilter(g, mit_luecke)
        xi = f.gedruckte_dichte(aktive_werte(feld, mit_luecke)).reshape((g.nelz, g.nely, g.nelx))
        assert xi[1, 2, 2] == pytest.approx(0.0)
        assert xi[2, 2, 2] < 0.5

    def test_die_zonenmaske_danach_aendert_nichts(self):
        """Langelaar: der AM-Filter soll die letzte Stufe der Kette sein.

        Unsere Kette setzt danach noch feste Elemente auf 1 und leere auf 0.
        Das ist nur zulaessig, wenn es nichts mehr aendert -- sonst entstuende
        nach dem Filter wieder eine undruckbare Geometrie. Weil der Filter die
        Zonen waehrend des Schichtdurchlaufs schon kennt, muss das Setzen
        wirkungslos sein. Genau das wird hier zugesichert.
        """
        rng = np.random.default_rng(5)
        g = gitter()
        fest = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        fest[0:2, 1, 1] = True
        leer = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        leer[3, 3, 3] = True
        z = zonen_aus(g, fest=fest, leer=leer)

        f = Ueberhangfilter(g, z)
        maske = Zonenmaske(z)
        x = rng.random(z.n_aktiv)
        assert maske.forward(f.forward(x)) == pytest.approx(f.gedruckte_dichte(x))


# --------------------------------------------------------------------------- #
# Monotonie und Ableitung
# --------------------------------------------------------------------------- #


class TestMonotonieUndAbleitung:
    def test_mehr_dichte_ergibt_nie_weniger_gedruckte_dichte(self):
        """Pflichttest des Konzepts."""
        rng = np.random.default_rng(11)
        g = gitter()
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        for _ in range(5):
            x = rng.random(z.n_aktiv)
            mehr = np.clip(x + rng.random(z.n_aktiv) * 0.3, 0.0, 1.0)
            assert np.all(f.forward(mehr) >= f.forward(x) - 1e-12)

    def test_gradient_stimmt_mit_dem_differenzenquotienten(self):
        """Pflichttest des Konzepts.

        Geprueft wird die Ableitung eines Skalars L = Summe(w * xi) nach den
        Entwurfsvariablen, einmal rueckwaerts durch die Stufe und einmal als
        zentraler Differenzenquotient.
        """
        rng = np.random.default_rng(23)
        g = gitter(4, 4, 4)
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        x = rng.uniform(0.2, 0.8, z.n_aktiv)
        w = rng.standard_normal(z.n_aktiv)

        analytisch = f.backward(x, w)

        h = 1e-6
        numerisch = np.zeros_like(x)
        for k in range(x.size):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            numerisch[k] = float(w @ (f.forward(auf) - f.forward(ab))) / (2 * h)

        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)

    def test_der_gradient_ist_nie_negativ(self):
        """Folgt aus der Monotonie: mehr x kann xi nur erhoehen."""
        rng = np.random.default_rng(29)
        g = gitter(4, 4, 4)
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        x = rng.uniform(0.2, 0.8, z.n_aktiv)
        assert np.all(f.backward(x, np.ones(z.n_aktiv)) >= -1e-12)


# --------------------------------------------------------------------------- #
# Vergleich mit der Referenz
# --------------------------------------------------------------------------- #


class TestGegenPyMOTO:
    """Konzept: "Vergleich mit dem Ueberhangfilter von pyMOTO bei gleichen
    Parametern; in pyMOTO direction = (0, 0, 1) setzen."

    Der Vergleich laeuft gegen den reinen Fuenf-Element-Stuetzbereich, also
    gegen die Formulierung der Arbeit. pyMOTO kommt da nicht von selbst hin:
    `nsampling = 0` laesst `log(0)` in die Berechnung von q laufen, womit q
    unendlich wird und ein Vollmaterialblock als 0,055 herauskommt (siehe
    `befunde.md`). Deshalb werden hier q und backshift nach Gleichung (6) mit
    n_S = 5 von Hand gesetzt. Verglichen wird damit die **Schichtrekursion**
    zweier unabhaengiger Umsetzungen, und das ist der Zweck des Tests.

    Der zweite Eingriff betrifft `shift`: In der Arbeit kommt er nicht vor,
    pyMOTO braucht ihn als Schutz gegen die Division durch null in Gleichung
    (14). Er ist klein (2,03e-6), geht aber mit der 40. Potenz ein und
    verschiebt Xi um rund 4e-6 relativ -- zu viel, um ihn beim Vergleich zu
    uebergehen. Unser Filter rechnet deshalb papiergenau mit `shift = 0` und
    bekommt den Wert der Referenz hier ausdruecklich mitgegeben.
    """

    @staticmethod
    def referenz(g: Gitter, feld: np.ndarray, p: float, xi_0: float, eps: float):
        """Gedruckte Dichte der Referenz und der von ihr benutzte shift."""
        pymoto = pymoto_oder_ueberspringen()
        import io  # noqa: PLC0415
        from contextlib import redirect_stdout  # noqa: PLC0415

        dom = pymoto.VoxelDomain(g.nelx, g.nely, g.nelz, unitx=g.h_mm, unity=g.h_mm, unitz=g.h_mm)
        f = pymoto.OverhangFilter(
            dom, direction=(0, 0, 1), overhang_angle=45.0, p=p, xi_0=xi_0, eps=eps, nsampling=0
        )
        f.set_parameters(np.float64)
        n_s = 5
        f.q = f.p + np.log(n_s) / np.log(f.xi_0)
        f.backshift = n_s ** (1 / f.q) * f.shift ** (f.p / f.q) * 0.95

        ei, ej, ek = np.indices((g.nelx, g.nely, g.nelz))
        nummer = dom.get_elemnumber(ei, ej, ek)
        x = np.zeros(dom.nel)
        x[nummer] = feld.transpose(2, 1, 0)
        with redirect_stdout(io.StringIO()):  # pyMOTO schreibt beim Aufbau auf stdout
            y = f(x)
        return y[nummer].transpose(2, 1, 0), float(f.shift)

    def test_dieselbe_gedruckte_dichte_wie_die_referenz(self):
        rng = np.random.default_rng(37)
        g = gitter(4, 4, 5)
        z = zonen_aus(g)
        feld = rng.random((g.nelz, g.nely, g.nelx))

        vorgabe = Ueberhangfilter(g, z)
        fremd, shift = self.referenz(g, feld, p=vorgabe.p, xi_0=vorgabe.xi_0, eps=vorgabe.eps)
        f = Ueberhangfilter(g, z, winkel_grad=45.0, shift=shift, bett_als_schicht=True)
        eigen = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        assert eigen == pytest.approx(fremd, rel=1e-9, abs=1e-12)

    def test_die_arbeit_und_die_referenz_behandeln_das_bett_verschieden(self):
        """Der dritte Unterschied, gemessen statt behauptet.

        Die Arbeit laesst die unterste Schicht unveraendert durch. pyMOTO legt
        eine gedachte Schicht der Dichte 1 darunter und wendet auch dort das
        glatte Minimum an. Der Unterschied ist genau der Ueberschwinger des
        glatten Minimums und steckt **nur** in Schicht 0 -- darueber bleibt es
        beim kleinen Beitrag des shift.
        """
        rng = np.random.default_rng(41)
        g = gitter(4, 4, 5)
        z = zonen_aus(g)
        feld = rng.random((g.nelz, g.nely, g.nelx))

        f = Ueberhangfilter(g, z, winkel_grad=45.0)  # wie in der Arbeit
        eigen = als_feld(f.forward(aktive_werte(feld, z)), g, z)
        fremd, _ = self.referenz(g, feld, p=f.p, xi_0=f.xi_0, eps=f.eps)
        unterschied = np.abs(eigen - fremd)
        assert unterschied[0].min() > 0.9 * rest(f.eps)
        assert unterschied[0].max() <= rest(f.eps) + 1e-12


# --------------------------------------------------------------------------- #
# Welche Gitterschicht auf dem Bett liegt
# --------------------------------------------------------------------------- #


class TestBettschicht:
    """Das Bett ist die unterste Schicht mit Entwurfsraum, nicht Schicht 0.

    `baue_gitter` legt rings um das Bauteil eine Randlage, auch **darunter**.
    Schicht 0 als Bett zu nehmen hiess, das Bauteil schwebe eine Voxellage
    ueber der Druckplatte: Die unterste echte Schicht bekam eine Stuetzschicht
    aus Nullen, `smin(rho, 0)` ergab sqrt(eps)/2, und alles darueber erbte den
    Rest. Am Testteil des Nutzers blieben von 40 Prozent Zielvolumen 7 uebrig.

    Gefunden hat das keiner der 780 Tests, und der Grund ist lehrreich: Alle
    Filtertests und alle Spikes bauen ihr Gitter **direkt**, dort fuellt das
    Bauteil die Schicht 0. Nur der Weg ueber echte CAD-Geometrie legt eine
    Randlage darunter. Die Luecke war nicht im Filter, sondern zwischen zwei
    Bausteinen, die jeder fuer sich geprueft waren.
    """

    @staticmethod
    def mit_randlagen(unten: int, oben: int, hoch: int = 5, breit: int = 6):
        """Ein voller Block mit `unten` leeren Lagen darunter und `oben` darueber."""
        g = gitter(breit, breit, unten + hoch + oben)
        leer = leeres_feld(g).astype(bool)
        if unten:
            leer[:unten] = True
        if oben:
            leer[-oben:] = True
        z = zonen_aus(g, leer=leer)
        return g, z, Ueberhangfilter(g, z, winkel_grad=45.0)

    def test_ohne_randlage_ist_es_die_nullte(self):
        _, _, f = self.mit_randlagen(unten=0, oben=0)
        assert f.bettschicht == 0

    @pytest.mark.parametrize("unten", [1, 2, 3])
    def test_mit_randlagen_ist_es_die_erste_mit_entwurfsraum(self, unten):
        _, _, f = self.mit_randlagen(unten=unten, oben=2)
        assert f.bettschicht == unten

    def test_ein_block_auf_einer_randlage_bleibt_vollstaendig(self):
        """Der Kern der Sache: Die Randlage darf nichts kosten.

        Geprueft wird gegen dasselbe Bauteil **ohne** Randlage. Beide muessen
        dieselbe gedruckte Dichte liefern -- eine Rechenhilfe am Gitterrand
        darf das Ergebnis nicht veraendern.
        """
        _, z_ohne, f_ohne = self.mit_randlagen(unten=0, oben=0)
        g_mit, z_mit, f_mit = self.mit_randlagen(unten=2, oben=2)

        ohne = f_ohne.forward(np.ones(f_ohne.n_aktiv))
        mit = f_mit.forward(np.ones(f_mit.n_aktiv))
        assert mit == pytest.approx(ohne, abs=1e-12)
        assert float(mit.min()) > 0.99, "die Randlage kostet Dichte"

    def test_ohne_die_korrektur_waere_die_unterste_schicht_leer(self):
        """Was der Fehler angerichtet hat, als Behauptung festgehalten.

        Setzt man das Bett auf Schicht 0 zurueck, bleibt von der untersten
        echten Schicht genau `sqrt(eps)/2` -- und das ist weit unter der
        Entscheidungsschwelle. Der Test haelt die Groessenordnung fest, damit
        klar bleibt, wovon hier die Rede ist.
        """
        g, z, f = self.mit_randlagen(unten=2, oben=0)
        f.bettschicht = 0  # der alte, falsche Zustand
        gedruckt = f.gedruckte_dichte(np.ones(f.n_aktiv)).reshape((g.nelz, g.nely, g.nelx))
        # Eine getragene Schicht ueber dem (falsch angenommenen) Bett.
        erwartet = rest_nach_schichten(f, n_stuetzen=5, schichten=1)
        assert float(gedruckt[2].max()) == pytest.approx(erwartet, rel=1e-9)
        assert erwartet < 0.05, "weit unter der Entscheidungsschwelle -- das war der Schaden"

    def test_eine_leere_schicht_im_bauteil_bleibt_eine_luecke(self):
        """Die Unterscheidung, auf der die Korrektur beruht.

        Gesucht ist die unterste Schicht mit Entwurfsraum, **nicht** die
        unterste mit Material. Eine ganz leere Schicht mitten im Bauteil ist
        eine echte Luecke; was darueber liegt, schwebt wirklich, und der
        Filter soll es weiter entfernen. Waere stattdessen "die unterste
        Schicht mit Material" gesucht, wuerde der schwebende Teil zu einem
        zweiten Bett und bliebe stehen.
        """
        g = gitter(6, 6, 7)
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z, winkel_grad=45.0)
        assert f.bettschicht == 0

        feld = leeres_feld(g)
        feld[0] = 1.0  # auf dem Bett
        feld[1] = 0.0  # die Luecke
        feld[2:] = 1.0  # schwebt
        gedruckt = f.gedruckte_dichte(aktive_werte(feld, z)).reshape((g.nelz, g.nely, g.nelx))
        assert float(gedruckt[0].min()) > 0.99, "das Bett trägt nicht mehr"

        # Geprueft wird, was dieser Test behauptet: Was ueber der Luecke
        # liegt, bleibt weit unter der Entscheidungsschwelle, und der Rest
        # pflanzt sich nach oben fort statt zu verschwinden. Die **exakte**
        # Zahl steht hier bewusst nicht: Die Luecke liegt ueber vollem
        # Material, ihr Stuetzwert ist also 5^(1/Q) = 1,0433 und nicht null,
        # und damit ist es eine andere Folge als die in
        # `rest_nach_schichten`. Festgenagelt ist die Folge in
        # `TestGesaettigterRest`; hier waere dieselbe Zahl ein zweites Mal
        # hingeschrieben -- genau das war Fehler 49.
        assert float(gedruckt[1].max()) < 0.05
        assert float(gedruckt[2].max()) < 0.05
        assert float(gedruckt[2].max()) > float(gedruckt[1].max())

    def test_gradient_stimmt_auch_mit_randlagen(self):
        """Pflichttest: Die Rekursion endet jetzt woanders, also neu pruefen."""
        rng = np.random.default_rng(101)
        g, z, f = self.mit_randlagen(unten=2, oben=1, hoch=4, breit=4)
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


# --------------------------------------------------------------------------- #
# Die Eichung von Q
# --------------------------------------------------------------------------- #


class TestEichung:
    """`Q = P + ln(n_S)/ln(xi_0)` stimmt nur, wenn n_S Stuetzen beitragen.

    Die Eichung ist so gewaehlt, dass eine gleichmaessige Schicht der Dichte
    `xi_0` **exakt** reproduziert wird -- das ist ihr ganzer Zweck, und
    Langelaar begruendet damit, warum `xi_0 = 0,5` poroese Scheinstuetzen
    unterdrueckt.

    Sie setzt aber voraus, dass wirklich `n_S` Stuetzen beitragen. In einer
    Scheibe von **einem** Element Dicke liegen nur drei der fuenf Versaetze
    im Gebiet, und dann bricht ein graues Feld zusammen: gemessen 0,108 nach
    60 Schichten und 0,029 nach 180, statt 0,5 zu bleiben.

    Langelaar nennt den Randeffekt und laesst ihn liegen -- zu Recht, denn in
    seinen Gebieten ist der Rand ein kleiner Anteil. In einer Scheibe ist
    **jedes** Element Rand. pyMOTO rechnet Q uebrigens genauso aus einer
    nominellen Zahl; es ist also eine Eigenschaft des veroeffentlichten
    Verfahrens und keine Abweichung.

    Der Stellknopf sagt der Eichung, wie viele Stuetzen wirklich beitragen.
    Er aendert die **Schablone nicht** -- nur die Zahl, mit der Q gerechnet
    wird. Gebraucht wird er, um Langelaars ebene Rechnungen nachzustellen.
    """

    def test_ohne_angabe_kommt_q_aus_der_schablone(self):
        g = gitter(5, 5, 5)
        f = Ueberhangfilter(g, zonen_aus(g))
        n_s = len(f.stuetzversaetze)
        assert n_s == 5
        assert f.q == pytest.approx(f.p + np.log(n_s) / np.log(f.xi_0))

    def test_mit_angabe_kommt_q_aus_der_angabe(self):
        g = gitter(5, 5, 5)
        f = Ueberhangfilter(g, zonen_aus(g), n_stuetzen=3)
        assert f.q == pytest.approx(f.p + np.log(3) / np.log(f.xi_0))

    def test_die_schablone_bleibt_unberuehrt(self):
        """Der Knopf eicht, er schneidet nicht. Sonst waere es ein anderer Filter."""
        g = gitter(5, 5, 5)
        ohne = Ueberhangfilter(g, zonen_aus(g))
        mit = Ueberhangfilter(g, zonen_aus(g), n_stuetzen=3)
        assert np.array_equal(mit.stuetzversaetze, ohne.stuetzversaetze)
        assert mit.n_stuetzen == 3
        assert ohne.n_stuetzen == len(ohne.stuetzversaetze)

    @pytest.mark.parametrize("schichten", [10, 60, 180])
    def test_in_der_scheibe_bleibt_ein_graues_feld_mit_drei_stehen(self, schichten):
        """Der Zweck der Sache, und die Gegenprobe zum Fehler.

        Eine Scheibe von einem Element Dicke hat drei wirksame Stuetzen. Mit
        der Eichung auf drei bleibt ein gleichmaessiges Feld der Dichte 0,5
        dort; mit der Eichung auf fuenf bricht es ein -- gemessen 0,4665
        (10 Schichten), 0,1081 (60) und 0,0286 (180).

        Die Schranke ist 1e-4 und nicht null: Am **seitlichen** Gebietsrand
        wirken nur zwei der drei Stuetzen, und dieser Einfluss reicht nach
        innen. Er saettigt aber -- gemessen bleibt die Mitte einer nur zwoelf
        Elemente breiten Scheibe bei 0,499996, und zwar unabhaengig von der
        Schichtzahl. Das ist ein eigener Randeffekt, kein Rest des hier
        geprueften.
        """
        g = gitter(12, 1, schichten)
        z = zonen_aus(g)
        feld = np.full(g.nel, 0.5)
        mitte = (schichten - 1, 0, 6)

        richtig = Ueberhangfilter(g, z, n_stuetzen=3)
        oben = float(richtig.gedruckte_dichte(feld).reshape((schichten, 1, 12))[mitte])
        assert oben == pytest.approx(0.5, abs=1e-4), f"{oben:.6f} statt 0,5"

        falsch = Ueberhangfilter(g, z)
        eingebrochen = float(falsch.gedruckte_dichte(feld).reshape((schichten, 1, 12))[mitte])
        assert eingebrochen < oben - 1e-3, "die Gegenprobe zeigt keinen Unterschied"
        if schichten >= 60:
            assert eingebrochen < 0.2, f"erwartet war ein Einbruch, gemessen {eingebrochen:.6f}"

    def test_in_einer_breiten_scheibe_bleibt_es_exakt(self):
        """Ohne den seitlichen Randeinfluss ist es die exakte Null.

        Vierhundert Elemente breit: Dann erreicht der Rand die Mitte nicht
        mehr, und die Eichung auf drei reproduziert 0,5 auf die letzte
        Stelle. Damit ist belegt, dass die 1e-4 im Test darueber wirklich
        vom Seitenrand kommen und nicht von der Eichung.
        """
        g = gitter(400, 1, 180)
        z = zonen_aus(g)
        feld = np.full(g.nel, 0.5)
        f = Ueberhangfilter(g, z, n_stuetzen=3)
        oben = float(f.gedruckte_dichte(feld).reshape((180, 1, 400))[179, 0, 200])
        assert oben == pytest.approx(0.5, abs=1e-12)

    def test_im_vollen_gitter_aendert_die_eichung_auf_fuenf_nichts(self):
        """Gegenprobe: Wo fuenf Stuetzen wirken, war die Vorgabe schon richtig."""
        g = gitter(41, 41, 20)
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z)
        oben = float(f.gedruckte_dichte(np.full(g.nel, 0.5)).reshape((20, 41, 41))[19, 20, 20])
        assert oben == pytest.approx(0.5, abs=1e-9)

    @pytest.mark.parametrize("falsch", [0, -1, 2.5])
    def test_unsinnige_angaben_werden_abgelehnt(self, falsch):
        g = gitter(4, 4, 4)
        with pytest.raises(ValueError, match="Stützen"):
            Ueberhangfilter(g, zonen_aus(g), n_stuetzen=falsch)


class TestUnerreichbareElemente:
    """Was vom Bett aus nicht gestuetzt werden kann, steht vor dem Lauf fest.

    Gerechnet wird auf dem **vollen** Entwurfsraum: Mehr Material als das kann
    die Optimierung nicht aufbringen, also ist das Ergebnis eine Eigenschaft
    von Geometrie und Bauteillage und kein Ergebnis eines Laufs.
    """

    def test_ein_voller_quader_ist_ueberall_erreichbar(self):
        g = gitter(3, 3, 4)
        assert not unerreichbare_elemente(g, np.ones(g.nel, dtype=bool), 45.0).any()

    def test_leere_elemente_sind_nie_unerreichbar(self):
        """Dort ist nichts zu stuetzen -- eine Meldung waere ein Fehlalarm."""
        g = gitter(3, 3, 3)
        koerper = np.zeros((3, 3, 3), dtype=bool)
        koerper[0, 1, 1] = True
        assert int(unerreichbare_elemente(g, koerper, 45.0).sum()) == 0

    def test_eine_insel_ueber_einer_luecke_ist_unerreichbar(self):
        """Der Fall, um den es geht: oben Material, darunter nichts."""
        g = gitter(3, 3, 4)
        koerper = np.zeros((4, 3, 3), dtype=bool)
        koerper[0] = True  # Sockel auf dem Bett
        koerper[3, 1, 1] = True  # schwebt zwei Schichten darueber
        unerreichbar = unerreichbare_elemente(g, koerper, 45.0).reshape(4, 3, 3)
        assert unerreichbar[3, 1, 1]
        assert not unerreichbar[0].any()
        assert int(unerreichbar.sum()) == 1

    def test_eine_treppe_von_45_grad_bleibt_erreichbar(self):
        """Genau der Versatz, den ein Wuerfelgitter darstellen kann."""
        g = gitter(3, 1, 3)
        koerper = np.zeros((3, 1, 3), dtype=bool)
        for schicht in range(3):
            koerper[schicht, 0, schicht] = True
        assert not unerreichbare_elemente(g, koerper, 45.0).any()

    def test_zwei_elemente_versatz_braucht_den_groesseren_winkel(self):
        """Der Winkel geht ueber `stuetzversaetze` ein und ist nicht nachgebildet.

        Zwei Elemente Versatz je Schicht sind `atan(2) = 63,4` Grad. Bei 45
        Grad ist das nicht gestuetzt, bei 63,5 Grad schon -- und dazwischen
        gibt es auf einem Wuerfelgitter nichts.
        """
        g = gitter(3, 1, 2)
        koerper = np.zeros((2, 1, 3), dtype=bool)
        koerper[0, 0, 0] = True
        koerper[1, 0, 2] = True
        assert unerreichbare_elemente(g, koerper, 45.0).reshape(2, 1, 3)[1, 0, 2]
        assert not unerreichbare_elemente(g, koerper, 63.5).any()

    def test_das_bett_ist_die_unterste_schicht_mit_material(self):
        """Nicht Schicht 0 -- die ist bei voxelisierter CAD-Geometrie leer.

        Dieselbe Festlegung wie `Ueberhangfilter.bettschicht`. Ohne sie waere
        jedes voxelisierte Bauteil schwebend, denn der Aufbau legt ringsum eine
        Voxelschicht Rand.
        """
        g = gitter(3, 3, 3)
        koerper = np.zeros((3, 3, 3), dtype=bool)
        koerper[1:] = True
        assert not unerreichbare_elemente(g, koerper, 45.0).any()

    def test_eine_falsche_form_wird_abgelehnt(self):
        g = gitter(3, 3, 3)
        with pytest.raises(ValueError, match="Form"):
            unerreichbare_elemente(g, np.ones(5, dtype=bool), 45.0)
