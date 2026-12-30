# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Verschiebung und Verdrehung je Kraft als Bedingung (30.12.2026)."""

from __future__ import annotations

import numpy as np
import pytest
from test_verformungsbedingung import _knoten, _loese
from test_volumenlast_dichte import E_MIN, P, _aufbau

from voxwerk.core.bewegung import Kraftgrenze, drehanteile, drehung, gemeinsame_punkte
from voxwerk.optimize.grenzverbund import Grenzverbund
from voxwerk.optimize.verformung import Verformungsbedingung, verformung_und_ableitung

ORTE = np.random.default_rng(1).normal(size=(12, 3)) * 10.0


def _grenze(knoten=None, orte=ORTE, **felder):
    knoten = np.arange(len(orte)) if knoten is None else knoten
    return Kraftgrenze("k", knoten, orte, np.ones(len(orte)), **felder)


class TestDrehung:
    def test_starre_bewegung_kommt_genau_heraus(self):
        omega = np.array([1e-3, -2e-3, 5e-4])
        u = np.cross(omega, ORTE) + np.array([3.0, -1.0, 2.0])
        gewichte = np.random.default_rng(2).uniform(0.5, 2.0, 12)
        assert np.allclose(drehung(drehanteile(ORTE, gewichte), u), omega, atol=1e-14)

    def test_aufweiten_ist_keine_drehung(self):
        w = np.linspace(0.0, 2 * np.pi, 16, endpoint=False)
        ring = np.array([[np.cos(a), np.sin(a), z] for z in (0.0, 5.0) for a in w])
        u = 0.1 * ring * np.array([1.0, 1.0, 0.0])
        assert np.linalg.norm(drehung(drehanteile(ring, np.ones(32)), u)) < 1e-15

    def test_eine_ebene_flaeche_genuegt(self):
        eben = ORTE * np.array([1.0, 1.0, 0.0])
        u = np.cross([0.0, 0.0, 0.01], eben)
        assert _grenze(orte=eben).verdrehung(u) == pytest.approx(np.degrees(0.01))

    def test_punkte_auf_einer_linie_sind_ein_fehler(self):
        with pytest.raises(ValueError, match="Linie"):
            drehanteile(ORTE * np.array([1.0, 0.0, 0.0]), np.ones(12))


class TestAngabe:
    @pytest.mark.parametrize("wert", [0.0, -1.0, float("nan")])
    @pytest.mark.parametrize("feld", ["verschiebung_mm", "verdrehung_grad"])
    def test_unbrauchbare_grenzen(self, feld, wert):
        with pytest.raises(ValueError, match="positive Zahl"):
            _grenze(**{feld: wert})

    def test_richtung_ohne_vektoren(self):
        with pytest.raises(ValueError, match="Richtung"):
            _grenze(verschiebung_mm=1.0, richtung="x")

    def test_gemeinsam_gilt_nur_ohne_eigene_verschiebung(self):
        a = _grenze(np.arange(12), verschiebung_mm=1.0)
        b = _grenze(np.arange(20, 32), verdrehung_grad=1.0)
        assert np.array_equal(gemeinsame_punkte([a, b]), np.arange(20, 32))


class TestWert:
    def test_eine_grenze_ist_die_gemeinsame_bedingung(self):
        u = np.random.default_rng(3).normal(size=36)
        alt = Verformungsbedingung(np.arange(12), 0.5)
        neu = Grenzverbund(1, [_grenze(verschiebung_mm=0.5)])
        for _ in range(3):
            (wa, da), (wn, dn) = alt.auswerten(u), neu.auswerten(u)
        assert wn.wert == pytest.approx(wa.wert, rel=1e-13)
        assert wn.ausnutzung == pytest.approx(wa.ausnutzung, rel=1e-13)
        assert np.allclose(dn, da, rtol=1e-12)

    def test_die_normierung_laeuft_auf_die_engste_grenze_zu(self):
        u = np.random.default_rng(4).normal(size=36)
        g = _grenze(verschiebung_mm=3.0, verdrehung_grad=0.7)
        b = Grenzverbund(1, [g])
        for _ in range(60):
            wert, _ = b.auswerten(u)
        soll = max(g.verschiebung(1, u).max() / 3.0, g.verdrehung(u) / 0.7)
        assert wert.ausnutzung == pytest.approx(soll)
        assert wert.wert == pytest.approx(soll, rel=1e-12)

    def test_strenge_gilt_fuer_alle_grenzen(self):
        u = np.random.default_rng(4).normal(size=36)
        g = [_grenze(verschiebung_mm=3.0, verdrehung_grad=0.7)]
        locker = Grenzverbund(1, g).auswerten(u)[0].ausnutzung
        streng = Grenzverbund(1, g, strenge=0.8).auswerten(u)[0].ausnutzung
        assert streng == pytest.approx(locker / 0.8)

    def test_nur_die_gewaehlte_richtung_zaehlt(self):
        u = np.zeros(36)
        u[0::3], u[2::3] = 0.4, 5.0
        x = np.array([1.0, 0.0, 0.0])
        g = _grenze(verschiebung_mm=0.5, richtung="x", richtungen={1: x})
        wert, d_u = Grenzverbund(1, [g]).auswerten(u)
        assert wert.ausnutzung == pytest.approx(0.8)
        assert wert.hoechste_mm > 5.0
        assert not np.any(d_u.reshape(-1, 3)[:, 1:])

    def test_in_kraftrichtung_nur_wo_die_kraft_wirkt(self):
        g = _grenze(
            verschiebung_mm=0.5, richtung="kraft", richtungen={1: np.array([0.0, 0.0, 1.0])}
        )
        wert, d_u = Grenzverbund(2, [g]).auswerten(np.ones(36))
        assert wert.wert == 0.0 and not np.any(d_u)

    def test_lose_knoten_zaehlen_nicht(self):
        u = np.cross([0.0, 0.0, 0.01], ORTE).ravel()
        u[:3] = 1e6
        g = _grenze(verschiebung_mm=1.0, verdrehung_grad=1.0)
        wert, d_u = Grenzverbund(1, [g]).auswerten(u, ohne=np.array([0]))
        assert wert.ausnutzung < 2.0
        assert not np.any(d_u[:3])


class TestAbleitung:
    @pytest.mark.parametrize(
        "felder",
        [
            {"verdrehung_grad": 0.05},
            {"verschiebung_mm": 0.1, "richtung": "kraft"},
            {"verschiebung_mm": 0.1, "verdrehung_grad": 0.3},
        ],
    )
    def test_differenzenquotient(self, felder):
        g, op, v, fest, rho = _aufbau()
        # Alle Knoten der belasteten Ebene, damit eine Drehung messbar ist.
        orte = g.knotenkoordinaten()
        knoten = np.flatnonzero(np.isclose(orte[:, 0], orte[_knoten(fest)[0], 0]))
        if felder.get("richtung"):
            d = np.array([1.0, 2.0, -2.0]) / 3.0
            felder = {**felder, "richtungen": {1: d}}
        b = Grenzverbund(1, [_grenze(knoten, orte[knoten], **felder)], gemeinsam_mm=0.2)

        def werte(dichte, nachfuehren=False):
            loeser, u = _loese(op, v, fest, dichte)
            w, a = verformung_und_ableitung(
                op,
                dichte,
                [b],
                loeser,
                [u],
                e_min=E_MIN,
                strafexponent=P,
                nachfuehren=nachfuehren,
                volumen=[v],
            )
            return w[0].wert, a[0]

        werte(rho, nachfuehren=True)
        wert, ableitung = werte(rho)
        assert wert > 0.0
        richtung = np.random.default_rng(8).normal(size=rho.size)
        eps = 1e-5
        quotient = (werte(rho + eps * richtung)[0] - werte(rho - eps * richtung)[0]) / (2 * eps)
        assert quotient == pytest.approx(float(ableitung @ richtung), rel=1e-6)

    def test_vielfaches_nur_bei_gleichen_grenzen(self):
        z = np.array([0.0, 0.0, 1.0])
        g = [_grenze(verschiebung_mm=1.0, richtung="kraft", richtungen={1: z, 2: -z})]
        eins, zwei, drei = (Grenzverbund(n, g) for n in (1, 2, 3))
        assert zwei.gleiche_grenzen(eins)
        assert not drei.gleiche_grenzen(eins)
