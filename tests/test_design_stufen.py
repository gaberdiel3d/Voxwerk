# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests der Entwurfskette: Dichtefilter, Heaviside-Projektion, Zonenmaske.

Die Pflichttests aus dem Konzept, M2: "Der Filter erhaelt ein konstantes Feld;
die Zeilensumme ist eins; Adjungierten-Test; ein Radius unter der Voxelkante
ergibt die Identitaet; die Projektion in den Grenzfaellen mit Ableitung."

Dazu eine Probe, die das Konzept nicht verlangt, die ich mir aber nach Fehler 4
angewoehnt habe: Der Filter ist als Faltung umgesetzt, geprueft wird er gegen
die **ausgeschriebene Matrix** aus der Konzeptformel. Zwei unabhaengige Wege
zur selben Zahl.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.design import (
    WAND_FAKTOR,
    Dichtefilter,
    Entwurfskette,
    HeavisideProjektion,
    Zonenmaske,
    kegelgewichte,
    radius_aus_mindestdurchmesser,
)

# --------------------------------------------------------------------------- #
# Hilfen
# --------------------------------------------------------------------------- #


def alles_aktiv(gitter: Gitter) -> Zonen:
    """Zonen ohne feste und leere Elemente."""
    nel = gitter.nel
    return Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )


def explizite_filtermatrix(
    gitter: Gitter, zonen: Zonen, r_xy_mm: float, r_z_mm: float
) -> np.ndarray:
    """Die Filtermatrix direkt aus der Konzeptformel, ohne Faltung.

    Konzept: "das Gewicht ist w = max(0, 1 - sqrt((dx^2+dy^2)/R_xy^2 +
    dz^2/R_z^2))" ueber die Mittelpunktsabstaende, zeilenweise normiert, nur
    ueber aktive Elemente.

    Bewusst stumpf ausgeschrieben: Diese Fassung ist der Massstab, nicht die
    schnelle. Sie waechst quadratisch und taugt nur fuer kleine Gitter.
    """
    mitten = gitter.elementmittelpunkte()[zonen.aktiv]
    d = mitten[:, None, :] - mitten[None, :, :]
    abstand = np.sqrt((d[..., 0] ** 2 + d[..., 1] ** 2) / r_xy_mm**2 + d[..., 2] ** 2 / r_z_mm**2)
    w = np.maximum(0.0, 1.0 - abstand)
    return w / w.sum(axis=1, keepdims=True)


# --------------------------------------------------------------------------- #
# Der Kegelkern
# --------------------------------------------------------------------------- #


class TestKegelgewichte:
    """Der Kern selbst, vor jeder Normierung."""

    def test_kern_ist_punktsymmetrisch(self):
        """Darauf beruht, dass die Rueckwaertsableitung dieselbe Faltung ist."""
        gitter = Gitter(6, 6, 6, h_mm=1.0)
        kern = kegelgewichte(gitter, r_xy_mm=2.5, r_z_mm=1.5)
        assert np.allclose(kern, kern[::-1, ::-1, ::-1])

    def test_mitte_traegt_das_gewicht_eins(self):
        """Abstand null, also w = 1 - 0."""
        gitter = Gitter(6, 6, 6, h_mm=1.0)
        kern = kegelgewichte(gitter, r_xy_mm=2.5, r_z_mm=1.5)
        mitte = tuple(n // 2 for n in kern.shape)
        assert kern[mitte] == pytest.approx(1.0)

    def test_gewicht_folgt_der_konzeptformel(self):
        """Stichprobe an einem Nachbarn in x und einem in z."""
        gitter = Gitter(6, 6, 6, h_mm=0.5)
        r_xy, r_z = 2.0, 1.2
        kern = kegelgewichte(gitter, r_xy_mm=r_xy, r_z_mm=r_z)
        mz, my, mx = (n // 2 for n in kern.shape)
        assert kern[mz, my, mx + 1] == pytest.approx(1.0 - 0.5 / r_xy)
        assert kern[mz + 1, my, mx] == pytest.approx(1.0 - 0.5 / r_z)

    def test_kern_ist_in_z_flacher_als_in_der_ebene(self):
        """R_z ist klein (1,5 Voxel), R_xy gross -- das ist die Anisotropie."""
        gitter = Gitter(8, 8, 8, h_mm=1.0)
        kern = kegelgewichte(gitter, r_xy_mm=4.0, r_z_mm=1.5)
        nz, ny, nx = kern.shape
        assert nx == ny == 7  # ceil(4/1) - 1 = 3 Schritte in jede Richtung
        assert nz == 3  # ceil(1,5/1) - 1 = 1 Schritt

    @pytest.mark.parametrize("r_xy", [1.5, 2.0, 2.5, 3.0, 3.7])
    def test_reichweite_schneidet_kein_gewicht_ab(self, r_xy):
        """Eine Schale weiter aussen ist das Gewicht null -- also fehlt nichts."""
        gitter = Gitter(10, 10, 10, h_mm=1.0)
        kern = kegelgewichte(gitter, r_xy_mm=r_xy, r_z_mm=1.5)
        schritte = (kern.shape[2] - 1) // 2
        assert max(0.0, 1.0 - schritte / r_xy) > 0.0
        assert max(0.0, 1.0 - (schritte + 1) / r_xy) == pytest.approx(0.0)

    @pytest.mark.parametrize("r_xy,r_z", [(0.0, 1.0), (-1.0, 1.0), (1.0, 0.0), (1.0, -2.0)])
    def test_unbrauchbare_radien_werden_abgelehnt(self, r_xy, r_z):
        """Kein stiller Ersatzwert -- das Konzept verbietet das."""
        gitter = Gitter(4, 4, 4, h_mm=1.0)
        with pytest.raises(ValueError, match="positiv"):
            kegelgewichte(gitter, r_xy_mm=r_xy, r_z_mm=r_z)


class TestRadiusAusMindestdurchmesser:
    """Konzept: R_xy = d_min / 0,59 ~ 1,7 * d_min."""

    def test_der_faktor_stimmt_mit_der_herleitung(self):
        """0,59 ist (2 - sqrt(2)), nicht eine gerundete Zahl aus dem Text."""
        assert WAND_FAKTOR == pytest.approx(0.5857864, abs=1e-6)
        assert radius_aus_mindestdurchmesser(2.0) == pytest.approx(2.0 / WAND_FAKTOR)
        assert radius_aus_mindestdurchmesser(2.0) == pytest.approx(3.414, abs=1e-3)

    def test_nicht_positiver_durchmesser_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="positiv"):
            radius_aus_mindestdurchmesser(0.0)


# --------------------------------------------------------------------------- #
# Dichtefilter -- die Pflichttests des Konzepts
# --------------------------------------------------------------------------- #


class TestDichtefilter:
    """Konzept M2: konstantes Feld, Zeilensumme eins, Adjungierte, Identitaet."""

    def test_konstantes_feld_bleibt_konstant(self):
        """Folgt aus der Zeilennormierung -- auch am Rand des Entwurfsraums."""
        gitter = Gitter(7, 5, 4, h_mm=0.8)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=2.4)
        for wert in (0.0, 0.3, 1.0):
            x = np.full(f.n_aktiv, wert)
            assert np.allclose(f.forward(x), wert)

    def test_zeilensumme_ist_eins(self):
        """Die Zeilen werden aus Einheitsvektoren zurueckgewonnen."""
        gitter = Gitter(5, 4, 4, h_mm=1.0)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=2.5)
        matrix = np.column_stack([f.forward(e) for e in np.eye(f.n_aktiv)])
        assert np.allclose(matrix.sum(axis=1), 1.0)

    def test_adjungierten_test(self):
        """<W y, z> = <y, W^T z>, mit W^T aus `backward`."""
        rng = np.random.default_rng(20261003)
        gitter = Gitter(6, 5, 4, h_mm=1.0)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=2.2)
        y = rng.random(f.n_aktiv)
        z = rng.random(f.n_aktiv)
        links = float(f.forward(y) @ z)
        rechts = float(y @ f.backward(y, z))
        assert links == pytest.approx(rechts, rel=1e-12)

    def test_radius_unter_der_voxelkante_ergibt_die_identitaet(self):
        """Kein Nachbar liegt naeher als eine Kante -- der Filter tut nichts."""
        rng = np.random.default_rng(7)
        gitter = Gitter(5, 5, 5, h_mm=1.0)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=0.9, r_z_mm=0.9)
        x = rng.random(f.n_aktiv)
        assert np.allclose(f.forward(x), x)

    def test_faltung_stimmt_mit_der_ausgeschriebenen_matrix(self):
        """Die unabhaengige Probe: Faltung gegen die Formel aus dem Konzept."""
        rng = np.random.default_rng(1234)
        gitter = Gitter(7, 6, 5, h_mm=0.6)
        zonen = alles_aktiv(gitter)
        r_xy, r_z = 1.9, 0.9
        f = Dichtefilter(gitter, zonen, r_xy_mm=r_xy, r_z_mm=r_z)
        w = explizite_filtermatrix(gitter, zonen, r_xy, r_z)
        x = rng.random(f.n_aktiv)
        assert np.allclose(f.forward(x), w @ x, atol=1e-12)

    def test_faltung_stimmt_auch_mit_festen_und_leeren_elementen(self):
        """Konzept: feste und leere Elemente zaehlen nicht zum Filter."""
        rng = np.random.default_rng(99)
        gitter = Gitter(8, 6, 4, h_mm=1.0)
        mitten = gitter.elementmittelpunkte()
        fest = mitten[:, 0] < 1.5
        leer = mitten[:, 0] > 6.5
        zonen = Zonen(aktiv=~(fest | leer), fest=fest, leer=leer)
        r_xy, r_z = 2.4, 1.5
        f = Dichtefilter(gitter, zonen, r_xy_mm=r_xy, r_z_mm=r_z)
        w = explizite_filtermatrix(gitter, zonen, r_xy, r_z)
        x = rng.random(f.n_aktiv)
        assert np.allclose(f.forward(x), w @ x, atol=1e-12)

    def test_feste_elemente_bluten_nicht_in_den_filter(self):
        """Ein festes Element hat Dichte 1, darf den Nachbarn aber nicht anheben.

        Probe: Dieselbe aktive Menge einmal mit festem, einmal mit leerem
        Umfeld. Kaeme die Dichte der Nachbarzone in den Filter, muessten sich
        die Ergebnisse unterscheiden.
        """
        rng = np.random.default_rng(5)
        gitter = Gitter(8, 4, 3, h_mm=1.0)
        mitten = gitter.elementmittelpunkte()
        rand = mitten[:, 0] < 1.5
        aktiv = ~rand
        x = rng.random(int(np.count_nonzero(aktiv)))

        mit_fest = Dichtefilter(
            gitter,
            Zonen(aktiv=aktiv, fest=rand, leer=np.zeros(gitter.nel, dtype=bool)),
            r_xy_mm=2.5,
        )
        mit_leer = Dichtefilter(
            gitter,
            Zonen(aktiv=aktiv, fest=np.zeros(gitter.nel, dtype=bool), leer=rand),
            r_xy_mm=2.5,
        )
        assert np.allclose(mit_fest.forward(x), mit_leer.forward(x))

    def test_filter_glaettet_eine_einzelne_spitze(self):
        """Sachprobe: Ein einzelnes volles Element wird verschmiert."""
        gitter = Gitter(9, 9, 3, h_mm=1.0)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=2.5)
        x = np.zeros(f.n_aktiv)
        mitte = gitter.elementnummer(4, 4, 1)
        x[mitte] = 1.0
        y = f.forward(x)
        assert y[mitte] < 1.0
        assert y[gitter.elementnummer(5, 4, 1)] > 0.0
        assert y[gitter.elementnummer(4, 4, 1)] > y[gitter.elementnummer(6, 4, 1)]
        # Masse bleibt nicht exakt erhalten (Zeilen-, nicht Spaltennormierung),
        # aber nichts entsteht und nichts verschwindet gross.
        assert 0.0 < y.sum() < 2.0

    def test_falsche_laenge_wird_abgelehnt(self):
        gitter = Gitter(4, 4, 4, h_mm=1.0)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=2.0)
        with pytest.raises(ValueError, match="Form"):
            f.forward(np.zeros(f.n_aktiv + 1))
        with pytest.raises(ValueError, match="Form"):
            f.backward(np.zeros(f.n_aktiv), np.zeros(3))

    def test_zonen_muessen_zum_gitter_passen(self):
        gitter = Gitter(4, 4, 4, h_mm=1.0)
        anderes = Gitter(3, 3, 3, h_mm=1.0)
        with pytest.raises(ValueError, match="Elemente"):
            Dichtefilter(gitter, alles_aktiv(anderes), r_xy_mm=2.0)

    def test_r_z_ist_standardmaessig_das_eineinhalbfache_der_voxelkante(self):
        """Konzept: R_z ist eine interne Konstante, die 1,5-fache Voxelgroesse."""
        gitter = Gitter(4, 4, 4, h_mm=0.8)
        f = Dichtefilter(gitter, alles_aktiv(gitter), r_xy_mm=2.0)
        assert f.r_z_mm == pytest.approx(1.2)


# --------------------------------------------------------------------------- #
# Heaviside-Projektion
# --------------------------------------------------------------------------- #


class TestHeavisideProjektion:
    """Konzept M2: die Projektion in den Grenzfaellen, mit Ableitung."""

    def test_null_bleibt_null_und_eins_bleibt_eins(self):
        """Die Grenzfaelle. Gilt fuer jedes beta, sonst waere das Volumen falsch."""
        for beta in (0.5, 1.0, 4.0, 8.0, 32.0):
            p = HeavisideProjektion(beta=beta)
            assert p.forward(np.array([0.0]))[0] == pytest.approx(0.0, abs=1e-12)
            assert p.forward(np.array([1.0]))[0] == pytest.approx(1.0, abs=1e-12)

    def test_die_schwelle_wird_auf_ein_halb_abgebildet(self):
        """Bei eta = 0,5 ist das der Fixpunkt."""
        for beta in (0.5, 2.0, 8.0):
            p = HeavisideProjektion(beta=beta)
            assert p.forward(np.array([0.5]))[0] == pytest.approx(0.5)

    def test_beta_null_ist_die_identitaet(self):
        rng = np.random.default_rng(3)
        x = rng.random(50)
        assert np.allclose(HeavisideProjektion(beta=0.0).forward(x), x)

    def test_kleines_beta_geht_stetig_in_die_identitaet_ueber(self):
        """Kein Sprung an der Umschaltschwelle -- sonst stolpert die Fortsetzung."""
        x = np.linspace(0.0, 1.0, 11)
        fast_null = HeavisideProjektion(beta=1e-7).forward(x)
        assert np.allclose(fast_null, x, atol=1e-7)

    def test_grosses_beta_naehert_die_stufe_an(self):
        """Mit beta -> unendlich wird aus der Rampe eine Stufe bei eta.

        Hergeleitet, nicht geschaetzt: Fuer grosses beta geht tanh(beta*eta)
        gegen 1, und die Formel wird zu (1 + tanh(beta*(x - eta))) / 2. Bei
        beta = 64 und x = 0,45 ist das (1 - tanh(3,2)) / 2 = 1,66e-3. Eine
        Schranke von 1e-3 waere also falsch gewesen.
        """
        beta = 64.0
        p = HeavisideProjektion(beta=beta)
        grenzwert = (1.0 - np.tanh(beta * 0.05)) / 2.0
        assert p.forward(np.array([0.45]))[0] == pytest.approx(grenzwert, abs=1e-9)
        assert p.forward(np.array([0.55]))[0] == pytest.approx(1.0 - grenzwert, abs=1e-9)
        assert grenzwert < 2e-3

    def test_projektion_ist_monoton(self):
        x = np.linspace(0.0, 1.0, 201)
        for beta in (0.5, 1.0, 8.0):
            y = HeavisideProjektion(beta=beta).forward(x)
            assert np.all(np.diff(y) > 0.0)

    def test_werte_bleiben_zwischen_null_und_eins(self):
        x = np.linspace(0.0, 1.0, 201)
        for beta in (0.5, 2.0, 8.0):
            y = HeavisideProjektion(beta=beta).forward(x)
            assert y.min() >= -1e-12
            assert y.max() <= 1.0 + 1e-12

    @pytest.mark.parametrize("beta", [0.0, 0.5, 1.0, 4.0, 8.0])
    def test_ableitung_gegen_den_differenzenquotienten(self, beta):
        """Zentraler Differenzenquotient, Schrittweite 1e-6."""
        p = HeavisideProjektion(beta=beta)
        x = np.linspace(0.05, 0.95, 19)
        h = 1e-6
        numerisch = (p.forward(x + h) - p.forward(x - h)) / (2.0 * h)
        assert np.allclose(p.ableitung(x), numerisch, rtol=1e-6, atol=1e-7)

    def test_ableitung_ist_bei_eta_am_groessten(self):
        """Dort ist die Schwelle am steilsten; das treibt die Binarisierung."""
        x = np.linspace(0.0, 1.0, 101)
        d = HeavisideProjektion(beta=8.0).ableitung(x)
        assert np.argmax(d) == 50

    def test_backward_ist_die_kettenregel(self):
        rng = np.random.default_rng(11)
        p = HeavisideProjektion(beta=3.0)
        x = rng.random(20)
        g = rng.random(20)
        assert np.allclose(p.backward(x, g), g * p.ableitung(x))

    def test_eta_verschiebt_die_schwelle(self):
        """eta ist die Stelle der Stufe, nicht eine Stelle mit dem Wert 0,5.

        Beim ersten Anlauf hatte ich hier behauptet, bei x = eta komme 0,5
        heraus. Das gilt nur fuer eta = 0,5. Allgemein ist

            rho_quer(eta) = tanh(beta*eta)
                          / (tanh(beta*eta) + tanh(beta*(1 - eta)))

        was fuer eta < 0,5 unter 0,5 liegt. Was eta wirklich festlegt, ist die
        Stelle der steilsten Flanke -- und damit, ab welcher gefilterten Dichte
        Material entsteht.
        """
        beta, eta = 4.0, 0.3
        p = HeavisideProjektion(beta=beta, eta=eta)
        erwartet = np.tanh(beta * eta) / (np.tanh(beta * eta) + np.tanh(beta * (1.0 - eta)))
        assert p.forward(np.array([eta]))[0] == pytest.approx(erwartet)
        assert erwartet < 0.5

        x = np.linspace(0.0, 1.0, 1001)
        assert x[int(np.argmax(p.ableitung(x)))] == pytest.approx(eta, abs=1e-3)

    def test_beta_laesst_sich_fuer_die_fortsetzung_erhoehen(self):
        p = HeavisideProjektion(beta=1.0)
        vorher = p.forward(np.array([0.7]))[0]
        p.beta = 8.0
        assert p.beta == 8.0
        assert p.forward(np.array([0.7]))[0] > vorher

    @pytest.mark.parametrize("beta", [0.0, 0.5, 1.0, 4.0, 8.0, 32.0])
    def test_umkehrung_macht_die_projektion_rueckgaengig(self, beta):
        """Die Umkehrung liefert das rho~ zu einem gewuenschten rho_quer."""
        p = HeavisideProjektion(beta=beta)
        y = np.linspace(0.01, 0.99, 50)
        assert np.allclose(p.forward(p.umkehrung(y)), y, atol=1e-10)

    def test_umkehrung_zeigt_wie_weit_x_und_rho_quer_auseinanderliegen(self):
        """Der Grund, warum es sie gibt: Bei grossem beta ist der Abstand gross.

        Mit beta = 8 ergibt ein gleichmaessiges x = 0,35 einen Volumenanteil
        von nur 0,083 -- weniger als ein Viertel. Wer bei V* = 0,35 zulaessig
        starten will, muss x deutlich hoeher setzen.
        """
        beta, eta, x = 8.0, 0.5, 0.35
        p = HeavisideProjektion(beta=beta, eta=eta)
        erwartet = (np.tanh(beta * eta) + np.tanh(beta * (x - eta))) / (
            np.tanh(beta * eta) + np.tanh(beta * (1.0 - eta))
        )
        assert p.forward(np.array([x]))[0] == pytest.approx(erwartet)
        assert erwartet == pytest.approx(0.0829, abs=1e-4)
        assert p.umkehrung(np.array([x]))[0] > 0.4

    @pytest.mark.parametrize("wert", [-0.1, 1.5])
    def test_umkehrung_ausserhalb_von_null_bis_eins_wird_abgelehnt(self, wert):
        with pytest.raises(ValueError, match="zwischen 0 und 1"):
            HeavisideProjektion(beta=2.0).umkehrung(np.array([wert]))

    @pytest.mark.parametrize("beta", [-1.0, float("nan")])
    def test_unbrauchbares_beta_wird_abgelehnt(self, beta):
        with pytest.raises(ValueError, match="beta"):
            HeavisideProjektion(beta=beta)

    @pytest.mark.parametrize("eta", [0.0, 1.0, -0.2, 1.5])
    def test_unbrauchbares_eta_wird_abgelehnt(self, eta):
        with pytest.raises(ValueError, match="eta"):
            HeavisideProjektion(beta=1.0, eta=eta)


# --------------------------------------------------------------------------- #
# Zonenmaske
# --------------------------------------------------------------------------- #


class TestZonenmaske:
    """Konzept: geschuetzte Elemente sind keine Variablen."""

    def zonen(self) -> Zonen:
        aktiv = np.array([False, True, True, False, True, False])
        fest = np.array([True, False, False, False, False, False])
        leer = np.array([False, False, False, True, False, True])
        return Zonen(aktiv=aktiv, fest=fest, leer=leer)

    def test_forward_setzt_fest_auf_eins_und_leer_auf_null(self):
        maske = Zonenmaske(self.zonen())
        rho = maske.forward(np.array([0.2, 0.4, 0.6]))
        assert np.allclose(rho, [1.0, 0.2, 0.4, 0.0, 0.6, 0.0])

    def test_backward_nimmt_nur_die_aktiven_mit(self):
        """Feste und leere Elemente sind keine Variablen; ihre Ableitung faellt weg."""
        maske = Zonenmaske(self.zonen())
        g = np.array([10.0, 1.0, 2.0, 20.0, 3.0, 30.0])
        assert np.allclose(maske.backward(np.zeros(3), g), [1.0, 2.0, 3.0])

    def test_adjungierten_test(self):
        rng = np.random.default_rng(42)
        zonen = self.zonen()
        maske = Zonenmaske(zonen)
        y = rng.random(zonen.n_aktiv)
        z = rng.random(zonen.nel)
        # Der feste Anteil ist ein konstanter Versatz und gehoert nicht zur
        # linearen Abbildung; deshalb der Vergleich gegen den Nullpunkt.
        versatz = maske.forward(np.zeros(zonen.n_aktiv))
        links = float((maske.forward(y) - versatz) @ z)
        rechts = float(y @ maske.backward(y, z))
        assert links == pytest.approx(rechts)

    def test_falsche_laenge_wird_abgelehnt(self):
        maske = Zonenmaske(self.zonen())
        with pytest.raises(ValueError, match="Form"):
            maske.backward(np.zeros(3), np.zeros(4))


# --------------------------------------------------------------------------- #
# Die ganze Kette
# --------------------------------------------------------------------------- #


class TestEntwurfskette:
    """Filter, Projektion und Maske hintereinander."""

    def baue(self, beta: float = 4.0) -> tuple[Gitter, Zonen, Entwurfskette]:
        gitter = Gitter(8, 6, 4, h_mm=1.0)
        mitten = gitter.elementmittelpunkte()
        fest = mitten[:, 0] < 1.5
        leer = (mitten[:, 0] > 6.5) & (mitten[:, 1] > 4.5)
        zonen = Zonen(aktiv=~(fest | leer), fest=fest, leer=leer)
        kette = Entwurfskette(
            Dichtefilter(gitter, zonen, r_xy_mm=2.4),
            HeavisideProjektion(beta=beta),
            Zonenmaske(zonen),
        )
        return gitter, zonen, kette

    def test_forward_liefert_das_volle_dichtefeld(self):
        gitter, zonen, kette = self.baue()
        rho = kette.forward(np.full(zonen.n_aktiv, 0.5))
        assert rho.shape == (gitter.nel,)
        assert np.allclose(rho[zonen.fest], 1.0)
        assert np.allclose(rho[zonen.leer], 0.0)

    def test_konstantes_feld_laeuft_unveraendert_durch(self):
        """Filter erhaelt die Konstante, Projektion bildet 0,5 auf 0,5 ab."""
        _, zonen, kette = self.baue()
        rho = kette.forward(np.full(zonen.n_aktiv, 0.5))
        assert np.allclose(rho[zonen.aktiv], 0.5)

    @pytest.mark.parametrize("beta", [1.0, 4.0, 8.0])
    def test_gesamtgradient_gegen_den_differenzenquotienten(self, beta):
        """Die Kettenregel ueber alle drei Stufen, mit festen und leeren Zonen.

        Als Zielfunktion dient eine beliebige glatte Funktion des vollen
        Dichtefelds; es geht hier allein um die Kette, nicht um die Mechanik.
        """
        rng = np.random.default_rng(2026)
        _, zonen, kette = self.baue(beta)
        x = 0.3 + 0.4 * rng.random(zonen.n_aktiv)
        gewichte = rng.random(zonen.nel)

        def ziel(werte: np.ndarray) -> float:
            return float(gewichte @ np.sin(kette.forward(werte)))

        kette.forward(x)
        rho = kette.zwischenwert(2)
        analytisch = kette.backward(gewichte * np.cos(rho))

        h = 1e-6
        numerisch = np.empty_like(x)
        for i in range(x.size):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += h
            zurueck[i] -= h
            numerisch[i] = (ziel(vor) - ziel(zurueck)) / (2.0 * h)

        assert np.allclose(analytisch, numerisch, rtol=1e-5, atol=1e-8)

    def test_backward_ohne_forward_ist_ein_fehler(self):
        """Die Ableitung gilt nur an einer ausgewerteten Stelle."""
        _, zonen, kette = self.baue()
        with pytest.raises(RuntimeError, match="forward"):
            kette.backward(np.zeros(zonen.nel))

    def test_zwischenwert_ohne_forward_ist_ein_fehler(self):
        _, _, kette = self.baue()
        with pytest.raises(RuntimeError, match="forward"):
            kette.zwischenwert(0)

    def test_zwischenwert_gibt_die_dichte_vor_der_maske(self):
        """Darauf wird spaeter das Volumen gebildet."""
        _, zonen, kette = self.baue()
        kette.forward(np.full(zonen.n_aktiv, 0.4))
        vor_der_maske = kette.zwischenwert(1)
        assert vor_der_maske.shape == (zonen.n_aktiv,)

    def test_leere_kette_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="mindestens eine Stufe"):
            Entwurfskette()
