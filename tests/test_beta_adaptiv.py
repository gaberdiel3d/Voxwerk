# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Adaptive beta-Fortsetzung nach der Umschaltung (Stufe 3, 10.12.2026).

Nach der Umschaltung auf b1n springt beta zur naechsten Stufe, sobald die laufende Stufe steht:
mindestens `beta_adaptiv_mindestens` Iterationen in ihr, und ueber `beta_adaptiv_fenster`
b1n-Iterationen RMS-Aenderung und relative Zielaenderung unter den Schwellen. Der Plan bleibt
derselbe, er laeuft nur um `Umschaltzustand.beta_vorlauf` Iterationen voraus. Vor der Umschaltung
und ohne `beta_adaptiv` aendert sich nichts.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_mindestgroesse_b1n import lauf

from voxwerk.optimize.robust import Umschaltzustand, kennung
from voxwerk.optimize.schleife import (
    Konstanten,
    Protokollzeile,
    konvergiert,
    lies_checkpoint,
    stufe_steht,
)

# p ist ab Iteration 4 bei 3, beta stuft alle 12 Iterationen (1, 2, 4, 8); Umschaltung bei
# beta 2, also bei Iteration 12. Schwellen weit offen: Die Stufe "steht" genau dann, wenn sie
# lang genug laeuft -- so ist der Sprung vorhersagbar.
PLAN = {
    "strafexponent_alle": 2,
    "beta_alle": 12,
    "beta_ende": 8.0,
    "umschalt_beta": 2.0,
    "umschalt_grauanteil": 1.0,
    "umschalt_zusammenhang": 0.01,
    "max_iterationen": 36,
}
OFFEN = {"beta_adaptiv_rms": 1e9, "beta_adaptiv_zielaenderung": 1e9}


def _zeile(i: int, c: float, rms: float, beta: float = 4.0, phase: str = "b1n") -> Protokollzeile:
    return Protokollzeile(
        iteration=i,
        nachgiebigkeit=c,
        volumenanteil=0.4,
        grauanteil=0.1,
        aenderung=rms,
        aenderung_rms=rms,
        strafexponent=3.0,
        beta=beta,
        sekunden=0.0,
        phase=phase,
    )


class TestKonstanten:
    def test_voreinstellung_aus(self):
        assert Konstanten().beta_adaptiv is False

    @pytest.mark.parametrize(
        "falsch",
        [
            {"beta_adaptiv_mindestens": 0},
            {"beta_adaptiv_fenster": 1},
            {"beta_adaptiv_rms": 0.0},
            {"beta_adaptiv_zielaenderung": -1.0},
        ],
    )
    def test_unsinnige_werte_werden_abgewiesen(self, falsch):
        with pytest.raises(ValueError):
            Konstanten(**falsch)

    def test_die_kennung_unterscheidet_an_und_aus(self):
        assert kennung(Konstanten(beta_adaptiv=True)) != kennung(Konstanten())


class TestStufeSteht:
    K = Konstanten(beta_adaptiv=True)

    def test_ruhig_genug(self):
        zeilen = [_zeile(i, 10.0 * (1 - 1e-4 * i), 0.005) for i in range(3)]
        assert stufe_steht(zeilen, self.K)

    def test_zu_unruhig_in_der_dichte(self):
        zeilen = [_zeile(i, 10.0, 0.005) for i in range(2)] + [_zeile(2, 10.0, 0.02)]
        assert not stufe_steht(zeilen, self.K)

    def test_zu_unruhig_im_ziel(self):
        zeilen = [_zeile(0, 10.0, 0.005), _zeile(1, 10.0, 0.005), _zeile(2, 10.1, 0.005)]
        assert not stufe_steht(zeilen, self.K)

    def test_braucht_ein_volles_fenster_in_b1n_und_derselben_stufe(self):
        assert not stufe_steht([_zeile(0, 10.0, 0.0), _zeile(1, 10.0, 0.0)], self.K)
        gemischt = [_zeile(0, 10.0, 0.0, phase="v0")] + [_zeile(i, 10.0, 0.0) for i in (1, 2)]
        assert not stufe_steht(gemischt, self.K)
        beta_wechsel = [_zeile(0, 10.0, 0.0, beta=2.0)] + [_zeile(i, 10.0, 0.0) for i in (1, 2)]
        assert not stufe_steht(beta_wechsel, self.K)


class TestKonvergenzNachDemEndwert:
    def test_entscheidet_der_endwert_nicht_die_iterationsnummer(self):
        k = Konstanten(konvergenz_abbruch=True, **{n: PLAN[n] for n in ("beta_alle", "beta_ende")})
        # Iteration 20 liegt im festen Plan vor beta_ende (ab 36); mit Vorlauf steht beta schon
        # bei 8. Dann gilt der Lauf als fertig fortgesetzt.
        zeilen = [replace(_zeile(i, 10.0, 0.0, beta=8.0), volumenanteil=0.4) for i in (18, 19, 20)]
        assert konvergiert(zeilen, k, 0.4)
        frueh = [replace(z, beta=4.0) for z in zeilen]
        assert not konvergiert(frueh, k, 0.4)


class TestZustand:
    def test_der_vorlauf_geht_durch_den_checkpoint(self):
        z = replace(Umschaltzustand(), iteration=12, beta_vorlauf=7)
        assert Umschaltzustand.aus_feldern(z.als_felder()).beta_vorlauf == 7

    def test_aeltere_checkpoints_haben_keinen_vorlauf(self):
        felder = Umschaltzustand(iteration=12).als_felder()
        del felder["beta_vorlauf"]
        assert Umschaltzustand.aus_feldern(felder).beta_vorlauf == 0


class TestImLauf:
    def test_ohne_adaptiv_bleibt_der_plan(self):
        e = lauf(Konstanten(**PLAN)).ergebnis
        assert [z.beta for z in e.protokoll] == [Konstanten(**PLAN).beta(i) for i in range(36)]
        assert e.umschaltung.beta_vorlauf == 0

    def test_mit_adaptiv_springt_beta_sobald_die_stufe_steht(self):
        k = Konstanten(**PLAN, **OFFEN, beta_adaptiv=True, beta_adaptiv_mindestens=8)
        e = lauf(k).ergebnis
        assert e.umschaltung.iteration == 12
        betas = [z.beta for z in e.protokoll]
        # beta 2 ab 12 (Stufe 12-23 im Plan), nach 8 Iterationen steht sie: Sprung nach 19.
        assert betas[12:20] == [2.0] * 8
        # beta 4: Iteration 20 = Plan 24, wieder 8 Iterationen, dann beta 8 = beta_ende.
        assert betas[20:28] == [4.0] * 8
        assert betas[28:] == [8.0] * 8
        assert e.umschaltung.beta_vorlauf == 8

    def test_vor_der_umschaltung_wie_ohne(self):
        k = Konstanten(**PLAN)
        ohne = lauf(replace(k, max_iterationen=12)).ergebnis
        mit = lauf(replace(k, max_iterationen=12, beta_adaptiv=True, **OFFEN)).ergebnis
        assert np.array_equal(ohne.x, mit.x)

    def test_geteilt_wie_durchgehend(self, tmp_path):
        k = Konstanten(**PLAN, **OFFEN, beta_adaptiv=True, beta_adaptiv_mindestens=8)
        ganz = lauf(k)
        datei = tmp_path / "ck.npz"
        lauf(replace(k, max_iterationen=24), checkpoint_datei=datei)
        ck = lies_checkpoint(datei)
        assert ck.umschaltung.beta_vorlauf == 4
        weiter = lauf(
            k,
            start=ck.x,
            erste_iteration=ck.iteration,
            bezug=ck.bezug,
            optimiererzustand=ck.zustand,
            normierungen=ck.normierungen,
            warmstartvektoren=ck.warmstart,
            rueckfaelle_bisher=ck.rueckfaelle_bisher,
            umschaltung=ck.umschaltung,
        )
        assert np.array_equal(ganz.ergebnis.x, weiter.ergebnis.x)
        assert [z.beta for z in ganz.ergebnis.protokoll[24:]] == [
            z.beta for z in weiter.ergebnis.protokoll
        ]
        assert ganz.ergebnis.umschaltung == weiter.ergebnis.umschaltung
