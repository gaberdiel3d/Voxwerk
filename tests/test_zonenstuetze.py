# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Geschützte Zonen brauchen im Modus „Ohne Stützen“ eine Stütze von unten (27.11.2026).

Der Anlass (gemessen an den gespeicherten Läufen, alle im Modus „Ohne Stützen“): Beim Fontblock
schwebten im Ergebnis 2.702 von 2.730 Elementen einer Kraftzone, obwohl bei vollem Entwurfsraum
nur 55 nicht stützbar sind; bei der Wippe ebenso. Der Überhangfilter setzte die Zonen als
„gedruckt und stützend“ (ξ = 1) und fragte nie, ob sie selbst getragen werden. Die Netzprüfung
meldete danach Brücken an genau diesen Zonen.

Die Zonen bleiben fest (Dichte 1 im FE-Modell, keine Variable). Neu ist eine Nebenbedingung für
MMA: das mittlere quadrierte Stützdefizit der Zonen-Unterseiten, gemessen gegen den vollen
Entwurfsraum, höchstens `ZONENSTUETZE_TOLERANZ`. Was schon bei vollem Entwurfsraum nicht stützbar
ist, zählt nicht -- sonst wäre die Bedingung unerfüllbar.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_mindestgroesse_b1n import aufgabe, robust_zu, umgeschaltet

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.manufacturing.ueberhang import ZONENSTUETZE_TOLERANZ
from voxwerk.optimize import Konstanten
from voxwerk.optimize.schleife import _baue_optimierer, nebenbedingungen


def _filter(nz, ny, nx, fest, leer=None, winkel=45.0):
    fest = fest.ravel()
    leer = np.zeros_like(fest) if leer is None else leer.ravel()
    zonen = Zonen(aktiv=~(fest | leer), fest=fest, leer=leer)
    return Ueberhangfilter(Gitter(nx, ny, nz, h_mm=1.0), zonen, winkel_grad=winkel), zonen


def _zone_oben(nz=4, ny=1, nx=5):
    """Ein Streifen oben als Zone; darunter aktives Material, das fehlen kann."""
    fest = np.zeros((nz, ny, nx), dtype=bool)
    fest[nz - 1, :, 1:4] = True
    return fest


class TestDerKennwert:
    def test_mit_vollem_material_darunter_ist_er_null(self):
        """Mit der gedruckten Dichte des vollen Raums, wie sie in der Optimierung ankommt."""
        f, zonen = _filter(4, 1, 5, _zone_oben())
        gedruckt = f.gedruckte_dichte(np.ones(zonen.n_aktiv))[zonen.aktiv]
        wert, _ = f.zonenstuetze(gedruckt)
        assert wert == pytest.approx(0.0, abs=1e-12)

    def test_eine_volle_stuetze_je_element_reicht(self):
        """Nur senkrecht darunter Material, nichts schräg daneben: druckbar, also null."""
        f, zonen = _filter(4, 1, 5, _zone_oben())
        feld = np.zeros((4, 1, 5))
        feld[:3, :, 1:4] = 1.0
        wert, _ = f.zonenstuetze(feld.ravel()[zonen.aktiv])
        assert wert == pytest.approx(0.0, abs=1e-12)

    def test_ohne_material_darunter_ist_er_gross(self):
        f, zonen = _filter(4, 1, 5, _zone_oben())
        wert, _ = f.zonenstuetze(np.zeros(zonen.n_aktiv))
        assert wert > 0.5

    def test_nur_die_unterseite_zaehlt(self):
        """Eine dicke Zone ist nicht besser gestützt als eine dünne: Ihr Inneres zählt nicht mit."""
        duenn = _zone_oben(nz=5)
        dick = duenn.copy()
        dick[3, :, 1:4] = True
        f1, z1 = _filter(5, 1, 5, duenn)
        f2, z2 = _filter(5, 1, 5, dick)
        assert f1.zonenstuetze(np.zeros(z1.n_aktiv))[0] == pytest.approx(
            f2.zonenstuetze(np.zeros(z2.n_aktiv))[0], rel=1e-9
        )

    def test_was_nie_stuetzbar_ist_zaehlt_nicht(self):
        """Eine Zone über einem leeren Bereich: auch bei vollem Entwurfsraum nicht stützbar."""
        fest = _zone_oben()
        leer = np.zeros_like(fest)
        leer[:3, :, :] = True  # alles darunter leer
        leer[0, :, 0] = False  # irgendwo muss das Bauteil auf dem Bett stehen
        f, zonen = _filter(4, 1, 5, fest, leer)
        assert not f.zonenstuetze_noetig
        wert, grad = f.zonenstuetze(np.zeros(zonen.n_aktiv))
        assert wert == 0.0 and not grad.any()

    def test_eine_zone_auf_dem_bett_braucht_nichts(self):
        fest = np.zeros((3, 1, 4), dtype=bool)
        fest[0, :, :] = True
        f, zonen = _filter(3, 1, 4, fest)
        assert not f.zonenstuetze_noetig

    def test_die_ableitung_stimmt(self):
        f, zonen = _filter(4, 2, 5, _zone_oben(4, 2, 5))
        rng = np.random.default_rng(5)
        rho = rng.uniform(0.05, 0.95, zonen.n_aktiv)
        wert, grad = f.zonenstuetze(rho)
        assert wert > 0.0
        for _ in range(3):
            richtung = rng.normal(size=rho.size)
            h = 1e-6
            plus = f.zonenstuetze(rho + h * richtung)[0]
            minus = f.zonenstuetze(rho - h * richtung)[0]
            assert (plus - minus) / (2 * h) == pytest.approx(grad @ richtung, rel=1e-5, abs=1e-10)


def _aufgabe_mit_schwebender_zone():
    """Kragarm (8 x 5 x 4), oben rechts eine Zone; Modus „Ohne Stützen“."""
    a = aufgabe()
    g = a.gitter
    mitten = g.elementmittelpunkte()
    fest = (mitten[:, 2] > g.nelz - 1) & (mitten[:, 0] > 4.0) & (mitten[:, 0] < 7.0)
    return replace(
        a,
        zonen=Zonen(aktiv=~fest, fest=fest, leer=np.zeros(g.nel, dtype=bool)),
        drucker=replace(a.drucker, stuetzmodus="ohne"),
    )


class TestInDerOptimierung:
    @pytest.mark.parametrize("b1n", [False, True])
    def test_die_ableitung_bis_zur_entwurfsvariablen(self, b1n):
        a = _aufgabe_mit_schwebender_zone()
        f, r = robust_zu(a, Konstanten(), beta=4.0)
        umgeschaltet(r)
        auswertung = r if b1n else f
        rng = np.random.default_rng(17)
        x = rng.uniform(0.1, 0.9, a.zonen.n_aktiv)
        w = auswertung.auswerten(x, 3, nachfuehren=False)
        assert w.zonenstuetze is not None and w.zonenstuetze > 0.0
        for _ in range(2):
            richtung = rng.normal(size=x.size)
            h = 1e-6
            plus = auswertung.auswerten(x + h * richtung, 3, nachfuehren=False).zonenstuetze
            minus = auswertung.auswerten(x - h * richtung, 3, nachfuehren=False).zonenstuetze
            assert (plus - minus) / (2 * h) == pytest.approx(
                w.d_zonenstuetze @ richtung, rel=1e-4, abs=1e-9
            )

    def test_b1n_nimmt_die_ableitung_im_selben_gang_mit_und_rechnet_dasselbe(self):
        """Durchsicht 29.11.2026: Einstieg an der gedruckten Dichte der erodierten Kette.

        Dasselbe Ergebnis wie der fruehere eigene Gang durch die mittlere Kette.
        """
        a = _aufgabe_mit_schwebender_zone()
        f, r = robust_zu(a, Konstanten(), beta=4.0)
        umgeschaltet(r)
        assert r._stufe_gedruckt_ero is not None
        x = np.random.default_rng(23).uniform(0.1, 0.9, a.zonen.n_aktiv)
        w = r.auswerten(x, 3, nachfuehren=False)
        f.kette.forward(x)
        rho = f.kette.zwischenwert(f._stufe_volumen)
        wert, d_rho = f.zonenstuetze(rho)
        einzeln = f.kette.backward(d_rho, von_stufe=f._stufe_volumen)
        assert w.zonenstuetze == wert
        np.testing.assert_allclose(w.d_zonenstuetze, einzeln, rtol=1e-12, atol=1e-15)

    def test_mma_bekommt_eine_bedingung_mehr(self):
        a = _aufgabe_mit_schwebender_zone()
        f, _ = robust_zu(a, Konstanten(), beta=4.0)
        assert f.zonenstuetze is not None
        optimierer = _baue_optimierer("mma", f, 0.4, Konstanten())
        assert optimierer.anzahl_bedingungen == 2
        w = f.auswerten(np.full(a.zonen.n_aktiv, 0.4), 3, nachfuehren=False)
        g, dg = nebenbedingungen(w, 0.4)
        assert g.shape == (2,) and dg.shape == (2, a.zonen.n_aktiv)
        assert g[1] == pytest.approx(w.zonenstuetze / ZONENSTUETZE_TOLERANZ - 1.0)

    def test_in_den_anderen_modi_nicht(self):
        a = _aufgabe_mit_schwebender_zone()
        for modus in ("minimieren", "unbeschraenkt"):
            b = replace(a, drucker=replace(a.drucker, stuetzmodus=modus))
            f, _ = robust_zu(b, Konstanten(), beta=4.0)
            assert f.zonenstuetze is None

    def test_ohne_zonen_keine_bedingung(self):
        a = replace(aufgabe(), drucker=replace(aufgabe().drucker, stuetzmodus="ohne"))
        f, _ = robust_zu(a, Konstanten(), beta=4.0)
        assert f.zonenstuetze is None


@pytest.mark.parametrize("b1n", [False, True])
def test_der_abschluss_rechnet_werte_ohne_ableitung(b1n):
    """29.11.2026: Die letzte Auswertung braucht keine Ableitung; dieselben Werte, d_* None."""
    a = _aufgabe_mit_schwebender_zone()
    f, r = robust_zu(a, Konstanten(), beta=4.0)
    umgeschaltet(r)
    auswertung = r if b1n else f
    x = np.random.default_rng(29).uniform(0.1, 0.9, a.zonen.n_aktiv)
    mit = auswertung.auswerten(x, 3, nachfuehren=False)
    ohne = auswertung.auswerten(x, 3, nachfuehren=False, mit_ableitung=False)
    assert ohne.nachgiebigkeit == pytest.approx(mit.nachgiebigkeit, rel=1e-12)
    assert ohne.volumenanteil == mit.volumenanteil
    assert ohne.zonenstuetze == mit.zonenstuetze
    np.testing.assert_array_equal(ohne.dichte, mit.dichte)
    assert ohne.d_nachgiebigkeit is None and ohne.d_volumenanteil is None
    assert ohne.d_zonenstuetze is None
