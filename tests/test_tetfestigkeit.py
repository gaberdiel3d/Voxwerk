"""Festigkeit und adjungierte Ableitung auf dem Tetraedernetz.

Variante B: Entwurfsvariablen und Dichtekette liegen auf Voxeln, die
Spannungen entstehen an denselben vier Stützpunkten, an denen auch die
Steifigkeit gemittelt wird. Die Tests decken die Rückrichtung bis auf die
Voxel-Entwurfsvariablen ab.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from strukturoptimierer.core import Lastfall
from strukturoptimierer.optimize.lauf import baue_entwurfskette
from strukturoptimierer.optimize.tetfunktionale import baue_tetfunktionale
from strukturoptimierer.validation.tetraeder_fe import baue_basis, doflagen, tetspannungen
from tests.test_warmstart_fortsetzen import _kragarm


def _fall(nelx=8, nely=4, nelz=4, zwei_lastfaelle=False, mit_zonen=False):
    from skfem import MeshTet

    aufgabe = _kragarm(nelx=nelx, nely=nely, nelz=nelz)
    if mit_zonen:
        from strukturoptimierer.core.problem import Zonen

        leer = np.zeros(aufgabe.gitter.nel, dtype=bool)
        fest = np.zeros(aufgabe.gitter.nel, dtype=bool)
        leer[-20:-10] = True
        fest[3:8] = True
        aufgabe = replace(aufgabe, zonen=Zonen(aktiv=~(leer | fest), fest=fest, leer=leer))
    netz = MeshTet.init_tensor(
        np.linspace(0.0, nelx, nelx + 1),
        np.linspace(0.0, nely, nely + 1),
        np.linspace(0.0, nelz, nelz + 1),
    )
    knoten, tet = netz.p.T.copy(), netz.t.T.copy()
    orte = doflagen(baue_basis(knoten, tet, 2))
    gesperrt = np.flatnonzero(orte[:, 0] <= 1e-9)
    kraft = np.zeros(len(orte))
    angriff = np.flatnonzero(
        (orte[:, 0] >= nelx - 1e-9) & (orte[:, 1] <= 1e-9) & (np.arange(len(orte)) % 3 == 1)
    )
    kraft[angriff] = -100.0 / angriff.size
    lasten = {1: kraft}
    if zwei_lastfaelle:
        aufgabe = replace(
            aufgabe,
            lastfaelle=(aufgabe.lastfaelle[0], Lastfall(2, 0.5 * aufgabe.lastfaelle[0].kraft_N)),
        )
        lasten[2] = 0.5 * kraft
    f = baue_tetfunktionale(
        aufgabe,
        baue_entwurfskette(aufgabe),
        knoten,
        tet,
        gesperrt,
        lasten,
        mit_festigkeit=True,
    )
    return aufgabe, f, kraft


def _loesung(f, x, kraft):
    dichte = f.kette.forward(x)
    return f._zustand(dichte, [kraft], np.ones(1), 3.0)[1][0]


class TestSpannungenAnStuetzpunkten:
    def test_mittel_entspricht_der_bisherigen_elementspannung(self):
        _, f, kraft = _fall()
        x = np.full(f.n_aktiv, 0.65)
        u = _loesung(f, x, kraft)
        punkte = f.tetoperator.spannungen(u)
        bisher = tetspannungen(f.tetoperator.basis, u, f.tetoperator.konstitutivmatrix)
        assert punkte.shape == (f.tetoperator.anzahl_tetraeder, 4, 6)
        assert np.allclose(punkte.mean(axis=1), bisher, rtol=1e-10, atol=1e-10)

    def test_rueckwaerts_ist_adjungiert_zur_spannungsabbildung(self):
        _, f, kraft = _fall()
        x = np.full(f.n_aktiv, 0.65)
        u = _loesung(f, x, kraft)
        rng = np.random.default_rng(4)
        d_sigma = rng.standard_normal((f.tetoperator.anzahl_tetraeder, 6))
        s_q = rng.uniform(0.1, 0.9, (f.tetoperator.anzahl_tetraeder, 4))
        du = f.tetoperator.spannungen_rueckwaerts(d_sigma, s_q)

        links = float(np.einsum("mk,mp,mpk->", d_sigma, s_q, f.tetoperator.spannungen(u))) / 4.0
        rechts = float(du @ u)
        assert links == pytest.approx(rechts, rel=1e-9, abs=1e-9)


class TestFestigkeitDerGanzenKette:
    def test_gradient_stimmt_mit_differenzenquotient(self):
        _, f, _ = _fall()
        rng = np.random.default_rng(11)
        x = rng.uniform(0.3, 0.8, f.n_aktiv)
        w = f.auswerten(x, 3.0, nachfuehren=False)
        assert len(w.festigkeit) == 1
        assert len(w.d_festigkeit) == 1

        def g(y):
            return f.auswerten(y, 3.0, nachfuehren=False).festigkeit[0].wert

        for i in rng.choice(f.n_aktiv, 6, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            numerisch = (g(vor) - g(zurueck)) / 2e-6
            assert numerisch == pytest.approx(w.d_festigkeit[0][i], rel=3e-4, abs=2e-7), (
                f"Variable {i}: analytisch {w.d_festigkeit[0][i]:.6e}, numerisch {numerisch:.6e}"
            )

    @pytest.mark.parametrize("nur", ["unmittelbar", "mittelbar"])
    def test_direkter_und_adjungierter_anteil_einzeln(self, nur):
        from strukturoptimierer.optimize.tetfestigkeit import tetfestigkeit_und_ableitung

        _, f, kraft = _fall()
        rng = np.random.default_rng(14)
        dichte = f.kette.forward(rng.uniform(0.3, 0.8, f.n_aktiv))

        def wert(rho):
            loeser, loesungen, _, _ = f._zustand(rho, [kraft], np.ones(1), 3.0)
            werte, _ = tetfestigkeit_und_ableitung(
                f.tetoperator,
                f.abbildung,
                rho,
                [kraft],
                f.bedingungen,
                nachfuehren=False,
                loeser=loeser,
                loesungen=loesungen,
            )
            return werte[0].wert

        def direkter_wert(rho, u):
            from strukturoptimierer.strength.spannung import SPANNUNGSEXPONENT

            rho_punkte = f.abbildung.vorwaerts(rho)
            s_q = np.clip(rho_punkte, 0.0, 1.0) ** SPANNUNGSEXPONENT
            sigma = (s_q[..., None] * f.tetoperator.spannungen(u)).mean(axis=1)
            return f.bedingungen[0].auswerten(sigma, nachfuehren=False).wert

        loeser, loesungen, _, _ = f._zustand(dichte, [kraft], np.ones(1), 3.0)
        _, ableitungen = tetfestigkeit_und_ableitung(
            f.tetoperator,
            f.abbildung,
            dichte,
            [kraft],
            f.bedingungen,
            nachfuehren=False,
            loeser=loeser,
            loesungen=loesungen,
            nur=nur,
        )
        for i in rng.choice(dichte.size, 3, replace=False):
            vor, zurueck = dichte.copy(), dichte.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            direkt = (
                direkter_wert(vor, loesungen[0]) - direkter_wert(zurueck, loesungen[0])
            ) / 2e-6
            numerisch = direkt
            if nur == "mittelbar":
                numerisch = (wert(vor) - wert(zurueck)) / 2e-6 - direkt
            assert numerisch == pytest.approx(ableitungen[0][i], rel=3e-4, abs=2e-7)

    def test_zwei_lastfaelle_haben_eigene_werte_und_ableitungen(self):
        _, f, _ = _fall(zwei_lastfaelle=True)
        rng = np.random.default_rng(12)
        x = rng.uniform(0.3, 0.8, f.n_aktiv)
        w = f.auswerten(x, 3.0, nachfuehren=False)
        assert len(w.festigkeit) == 2
        assert len(w.d_festigkeit) == 2
        for lastfall in range(2):
            for i in rng.choice(f.n_aktiv, 3, replace=False):
                vor, zurueck = x.copy(), x.copy()
                vor[i] += 1e-6
                zurueck[i] -= 1e-6
                numerisch = (
                    f.auswerten(vor, 3.0, nachfuehren=False).festigkeit[lastfall].wert
                    - f.auswerten(zurueck, 3.0, nachfuehren=False).festigkeit[lastfall].wert
                ) / 2e-6
                assert numerisch == pytest.approx(w.d_festigkeit[lastfall][i], rel=3e-4, abs=2e-7)

    def test_gradient_mit_festen_und_leeren_zonen(self):
        _, f, _ = _fall(mit_zonen=True)
        rng = np.random.default_rng(13)
        x = rng.uniform(0.3, 0.8, f.n_aktiv)
        w = f.auswerten(x, 3.0, nachfuehren=False)
        for i in rng.choice(f.n_aktiv, 4, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            numerisch = (
                f.auswerten(vor, 3.0, nachfuehren=False).festigkeit[0].wert
                - f.auswerten(zurueck, 3.0, nachfuehren=False).festigkeit[0].wert
            ) / 2e-6
            assert numerisch == pytest.approx(w.d_festigkeit[0][i], rel=3e-4, abs=2e-7)

    def test_ausnahmemaske_und_normierung_bleiben_wirksam(self):
        _, f, _ = _fall()
        x = np.full(f.n_aktiv, 0.6)
        w = f.auswerten(x, 3.0, nachfuehren=False)
        assert any(b.anzahl < f.tetoperator.anzahl_tetraeder for b in w.festigkeit)
        c_vorher = [b.normierung for b in f.bedingungen]
        assert [b.normierung for b in f.bedingungen] == c_vorher
        f.auswerten(x, 3.0, nachfuehren=True)
        assert any(b.normierung != c for b, c in zip(f.bedingungen, c_vorher, strict=True))

    def test_mma_laeuft_mit_volumen_und_festigkeit(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.schleife import optimiere

        aufgabe, f, _ = _fall()
        ergebnis = optimiere(
            f,
            ziel_volumenanteil=aufgabe.ziel.verbleibender_anteil,
            konstanten=Konstanten(max_iterationen=4),
        )
        assert ergebnis.iterationen == 4
        assert len(ergebnis.festigkeit) == 1
        assert np.isfinite(ergebnis.festigkeit[0].wert)
        assert abs(ergebnis.volumenanteil - aufgabe.ziel.verbleibender_anteil) < 0.05
        assert any(b.normierung != 1.0 for b in f.bedingungen)
