# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Operator teilt sein Festes mit dem nächsten (Optimierungsdurchsicht vom 17.11.2026, F2).

Nach der Schleife entstanden neun weitere `FEOperator` (Nachgiebigkeit vorher, Spannungsbild,
Festigkeitsprüfung in drei Stufen, Auslastung vorher), jeder mit **demselben** Nichtnullmuster
und derselben Mehrgitter-Struktur: Beide hängen nur an Gitter, Lagern und Federn.
Gemessen: 27,6 -> 15,4 s bei 2 mm, bei 1 mm geschätzt 85 s je Lauf.

`FEOperator.mit_werkstoff` baut den Nachbarn mit anderem Werkstoff aus dem Festen des ersten. Hier
steht, was dabei **nicht** passieren darf: eine andere Matrix, eine andere Lösung, ein verändertes
Original, oder ein Operator für ein anderes Gitter, das stillschweigend geteilt wird.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_festigkeitspruefung import zugblock
from test_mehrgitter import KENNWERTE

import voxwerk.fem.zusammenbau as zusammenbau
from voxwerk.core import Gitter
from voxwerk.fem.operator import FEOperator, erzeuge_operator, simp_skalierung
from voxwerk.material import OrthotropeKennwerte, steifigkeit
from voxwerk.strength.pruefung import pruefe_festigkeit
from voxwerk.strength.spannungsbild import spannungsbild

ANDERS = OrthotropeKennwerte(2500.0, 1100.0, 0.30, 0.25, 500.0)


def _beide(abm=(5, 4, 6), federn=False):
    gitter = Gitter(*abm, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    fed = None
    if federn:
        ende = np.flatnonzero(knoten[:, 0] > abm[0] - 1e-9)
        fed = (3 * ende + 1, np.full(ende.size, 7.5))
    alt = FEOperator(gitter, steifigkeit(KENNWERTE), gesperrt, federn=fed)
    neu = alt.mit_werkstoff(steifigkeit(ANDERS))
    frisch = FEOperator(gitter, steifigkeit(ANDERS), gesperrt, federn=fed)
    return alt, neu, frisch, gitter, gesperrt, fed


class TestMitWerkstoff:
    @pytest.mark.parametrize("federn", [False, True])
    def test_die_matrix_ist_bitgleich_zum_frischen_operator(self, federn):
        _, neu, frisch, gitter, *_ = _beide(federn=federn)
        s = np.random.default_rng(0).uniform(1e-9, 1.0, gitter.nel)
        a, b = neu.zusammenbauen(s), frisch.zusammenbauen(s)
        assert np.array_equal(a.data, b.data)
        assert np.array_equal(a.indices, b.indices)
        assert np.array_equal(a.indptr, b.indptr)

    def test_ohne_lager_ist_sie_bitgleich(self):
        alt, neu, frisch, gitter, *_ = _beide()
        alt.zusammenbauen_ohne_lager(np.ones(gitter.nel))  # der Nachbar erbt den Zusammenbauer
        neu = alt.mit_werkstoff(steifigkeit(ANDERS))
        s = np.random.default_rng(1).uniform(1e-9, 1.0, gitter.nel)
        a, b = neu.zusammenbauen_ohne_lager(s), frisch.zusammenbauen_ohne_lager(s)
        assert np.array_equal(a.data, b.data)

    def test_werkstoffgroessen_sind_die_des_neuen(self):
        alt, neu, frisch, *_ = _beide()
        assert np.array_equal(neu.elementmatrix, frisch.elementmatrix)
        assert np.array_equal(neu.konstitutivmatrix, frisch.konstitutivmatrix)
        assert not np.array_equal(neu.elementmatrix, alt.elementmatrix)

    def test_das_original_bleibt_unveraendert(self):
        alt, _, _, gitter, gesperrt, fed = _beide()
        vorher = alt.elementmatrix.copy()
        kvorher = alt.konstitutivmatrix.copy()
        alt.mit_werkstoff(steifigkeit(ANDERS))
        assert np.array_equal(alt.elementmatrix, vorher)
        assert np.array_equal(alt.konstitutivmatrix, kvorher)
        s = np.ones(gitter.nel)
        fruehere = FEOperator(gitter, steifigkeit(KENNWERTE), gesperrt).zusammenbauen(s)
        assert np.array_equal(alt.zusammenbauen(s).data, fruehere.data)

    def test_das_feste_wird_geteilt_nicht_kopiert(self):
        alt, neu, *_ = _beide()
        assert neu._mit_lagern.muster is alt._mit_lagern.muster
        assert neu.dofzuordnung is alt.dofzuordnung

    def test_die_mehrgitterstruktur_teilt_die_uebertragungen_und_hat_die_neue_elementmatrix(self):
        alt, _, frisch, *_ = _beide((9, 7, 11))
        struktur = alt.mehrgitterstruktur()
        neu = alt.mit_werkstoff(steifigkeit(ANDERS))
        geteilt = neu.mehrgitterstruktur()
        assert geteilt.prolongationen is struktur.prolongationen
        assert geteilt.stufen is struktur.stufen
        assert np.array_equal(geteilt.elementmatrix, frisch.elementmatrix)
        assert not np.array_equal(geteilt.elementmatrix, struktur.elementmatrix)
        assert np.array_equal(struktur.elementmatrix, alt.elementmatrix)  # Original unberührt

    def test_ohne_gebaute_struktur_baut_der_nachbar_seine_eigene(self):
        alt, neu, frisch, *_ = _beide((9, 7, 11))
        assert alt._mehrgitter is None
        assert np.array_equal(neu.mehrgitterstruktur().elementmatrix, frisch.elementmatrix)

    def test_die_loesung_mit_dem_mehrgitter_ist_bitgleich_zum_frischen_operator(self):
        alt, neu, frisch, gitter, *_ = _beide((9, 7, 11))
        alt.mehrgitterstruktur()
        neu = alt.mit_werkstoff(steifigkeit(ANDERS))
        rng = np.random.default_rng(3)
        s = simp_skalierung((rng.random(gitter.nel) > 0.3).astype(float), e_min=1e-9)
        f = np.zeros(gitter.ndof)
        f[3 * np.flatnonzero(gitter.knotenkoordinaten()[:, 0] > 4.9) + 1] = -1.0
        f[neu.gesperrte_dofs] = 0.0
        u1 = neu.loese_mehrere(s, [f], verfahren="mehrgitter")[0]
        u2 = frisch.loese_mehrere(s, [f], verfahren="mehrgitter")[0]
        assert np.array_equal(u1, u2)

    def test_das_muster_wird_nicht_neu_gebaut(self, monkeypatch):
        alt, *_ = _beide()
        gezaehlt = []
        echt = zusammenbau.nichtnullmuster
        monkeypatch.setattr(
            zusammenbau, "nichtnullmuster", lambda *a, **k: gezaehlt.append(1) or echt(*a, **k)
        )
        alt.mit_werkstoff(steifigkeit(ANDERS))
        assert gezaehlt == []


class TestPasstZu:
    def test_gleiches_gitter_gleiche_lager_gleiche_federn(self):
        alt, _, _, gitter, gesperrt, fed = _beide(federn=True)
        assert alt.passt_zu(gitter, gesperrt, fed)

    def test_andere_lager(self):
        alt, _, _, gitter, gesperrt, fed = _beide()
        assert not alt.passt_zu(gitter, gesperrt[:-1], fed)

    def test_anderes_gitter(self):
        alt, _, _, _, gesperrt, fed = _beide()
        assert not alt.passt_zu(Gitter(5, 4, 7, h_mm=1.0), gesperrt, fed)
        assert not alt.passt_zu(Gitter(5, 4, 6, h_mm=2.0), gesperrt, fed)

    def test_andere_federn(self):
        alt, _, _, gitter, gesperrt, fed = _beide(federn=True)
        assert not alt.passt_zu(gitter, gesperrt, None)
        assert not alt.passt_zu(gitter, gesperrt, (fed[0], fed[1] * 2.0))

    def test_federn_in_anderer_reihenfolge_sind_dieselben(self):
        alt, _, _, gitter, gesperrt, fed = _beide(federn=True)
        assert alt.passt_zu(gitter, gesperrt[::-1], fed)


class TestErzeugeOperator:
    def test_ohne_vorlage_wird_frisch_gebaut(self):
        alt, _, frisch, gitter, gesperrt, fed = _beide()
        op = erzeuge_operator(gitter, steifigkeit(ANDERS), gesperrt, fed, None)
        assert np.array_equal(op.elementmatrix, frisch.elementmatrix)
        assert op._mit_lagern.muster is not alt._mit_lagern.muster

    def test_mit_passender_vorlage_wird_geteilt(self):
        alt, _, frisch, gitter, gesperrt, fed = _beide()
        op = erzeuge_operator(gitter, steifigkeit(ANDERS), gesperrt, fed, alt)
        assert op._mit_lagern.muster is alt._mit_lagern.muster
        assert np.array_equal(op.elementmatrix, frisch.elementmatrix)

    def test_eine_unpassende_vorlage_wird_nicht_benutzt(self):
        alt, _, frisch, gitter, gesperrt, fed = _beide()
        op = erzeuge_operator(gitter, steifigkeit(ANDERS), gesperrt[:-1], fed, alt)
        assert op._mit_lagern.muster is not alt._mit_lagern.muster
        assert np.array_equal(op.gesperrte_dofs, np.unique(gesperrt[:-1]))


class TestDieNachlaeufe:
    """Mit Vorlage geben Prüfung und Spannungsbild dasselbe wie ohne -- bitgleich."""

    @staticmethod
    def _aufgabe():
        return zugblock(5.0, nelx=3, nely=3, nelz=8)

    @staticmethod
    def _vorlage(aufgabe):
        return FEOperator(
            aufgabe.gitter,
            steifigkeit(aufgabe.material.steifigkeit),
            aufgabe.gesperrte_dofs,
            federn=aufgabe.federn,
            aktiv=~aufgabe.zonen.leer,  # wie der Operator der Optimierung (Testliste S4)
        )

    def test_die_festigkeitspruefung(self):
        aufgabe = self._aufgabe()
        rho = np.ones(aufgabe.gitter.nel)
        ohne = pruefe_festigkeit(aufgabe, rho)
        mit = pruefe_festigkeit(aufgabe, rho, vorlage=self._vorlage(aufgabe))
        assert mit.auslastung() == ohne.auslastung()
        for a, b in zip(mit.befunde, ohne.befunde, strict=True):
            assert a.nachgiebigkeit == b.nachgiebigkeit

    def test_die_festigkeitspruefung_baut_kein_neues_muster(self, monkeypatch):
        aufgabe = self._aufgabe()
        vorlage = self._vorlage(aufgabe)
        # Das Muster der Vorlage entsteht erst bei Bedarf (10.12.2026) und wird dann geteilt; hier
        # liegt es schon vor, gezaehlt wird jedes weitere.
        _ = vorlage._mit_lagern.muster
        gezaehlt = []
        echt = zusammenbau.nichtnullmuster
        monkeypatch.setattr(
            zusammenbau, "nichtnullmuster", lambda *a, **k: gezaehlt.append(1) or echt(*a, **k)
        )
        pruefe_festigkeit(aufgabe, np.ones(aufgabe.gitter.nel), vorlage=vorlage)
        assert gezaehlt == []

    def test_das_spannungsbild(self):
        aufgabe = self._aufgabe()
        rho = np.ones(aufgabe.gitter.nel)
        ohne = spannungsbild(aufgabe, rho)
        mit = spannungsbild(aufgabe, rho, vorlage=self._vorlage(aufgabe))
        assert np.array_equal(mit.original, ohne.original)
        assert np.array_equal(mit.optimiert, ohne.optimiert)

    def test_nachgiebigkeit_und_auslastung_des_vollen_entwurfsraums(self):
        from voxwerk.optimize.nachrechnung import (
            auslastung_vollstaendig_gefuellt,
            nachgiebigkeit_vollstaendig_gefuellt,
        )

        aufgabe = self._aufgabe()
        vorlage = self._vorlage(aufgabe)
        assert nachgiebigkeit_vollstaendig_gefuellt(
            aufgabe, vorlage=vorlage
        ) == nachgiebigkeit_vollstaendig_gefuellt(aufgabe)
        assert auslastung_vollstaendig_gefuellt(
            aufgabe, vorlage=vorlage
        ) == auslastung_vollstaendig_gefuellt(aufgabe)

    def test_eine_vorlage_fuer_ein_anderes_gitter_aendert_nichts_am_ergebnis(self):
        aufgabe = self._aufgabe()
        fremd = self._vorlage(zugblock(5.0, nelx=2, nely=2, nelz=7))
        rho = np.ones(aufgabe.gitter.nel)
        assert (
            pruefe_festigkeit(aufgabe, rho, vorlage=fremd).auslastung()
            == pruefe_festigkeit(aufgabe, rho).auslastung()
        )
