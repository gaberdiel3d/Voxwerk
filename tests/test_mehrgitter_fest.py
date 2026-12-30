# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was am Mehrgitter fest ist, entsteht einmal (Optimierungsdurchsicht vom 17.11.2026).

Gemessen (`docs/arbeitsstand.md`, "Optimierungsdurchsicht"): Je Iteration baute `faktorisieren`
die gemaskten Prolongationen und ihre Transponierten neu (fest je Aufgabe), rechnete Lanczos auf
der seriellen statt der parallelen Matrix und suchte die Diagonale der feinsten Matrix mit
`k.diagonal()`. Hier steht, was sich dadurch **nicht** ändern darf:

(a) Prolongationen und Restriktionen liegen in der Struktur und sind dieselben Objekte bei jedem
    Aufbau; ihr Inhalt ist der von `_maskiere` je Stufe (bitgleich);
(b) die Spektralradien sind bitgleich, ob Lanczos seriell oder auf Threads läuft;
(c) die Diagonalplätze der feinsten Matrix geben bitgleich `k.diagonal()`; passen sie nicht zur
    Matrix, bleibt es bei `k.diagonal()` (kein stilles falsches Ergebnis).
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
import scipy.sparse as sp
from test_mehrgitter import _loeser, _modell, _struktur

from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.parallel import ParallelCsr

ABM = (7, 5, 9)


class TestFesteUebertragungen:
    def test_die_struktur_traegt_die_gemaskten_prolongationen_je_stufe(self):
        operator, *_ = _modell(ABM, lager="einzeln")
        struktur = _struktur(operator, grobste_ndof=30)
        assert len(struktur.stufen) >= 3
        assert len(struktur.prolongationen) == len(struktur.stufen)
        gesperrt = struktur.gesperrt
        fein = struktur.abmessungen
        for stufe, p in zip(struktur.stufen, struktur.prolongationen, strict=True):
            erwartet, tot = mg._maskiere(mg.prolongation(*fein), gesperrt)
            assert (mg._als_csr(p) != erwartet).nnz == 0
            gesperrt, fein = tot, stufe.abmessungen

    def test_die_ungemaskten_prolongationen_bleiben_nicht_liegen(self):
        """Nach dem Maskieren braucht sie niemand mehr (10.12.2026, 0,17 GB je Mio. Elemente)."""
        operator, *_ = _modell(ABM, lager="einzeln")
        struktur = _struktur(operator, grobste_ndof=30)
        assert all(stufe.p is None for stufe in struktur.stufen)

    def test_die_restriktionen_sind_die_transponierten(self):
        operator, *_ = _modell(ABM, lager="dick")
        struktur = _struktur(operator, grobste_ndof=30)
        assert len(struktur.restriktionen) == len(struktur.prolongationen)
        for p, r in zip(struktur.prolongationen, struktur.restriktionen, strict=True):
            assert (mg._als_csr(r) != mg._als_csr(p).T.tocsr()).nnz == 0

    def test_galerkin_gibt_bei_jedem_aufruf_dieselben_prolongationen_zurueck(self):
        operator, k, s, _ = _modell(ABM, lager="einzeln")
        struktur = _struktur(operator, grobste_ndof=30)
        _, erste = mg.galerkin_grobmatrizen(struktur, k, s)
        _, zweite = mg.galerkin_grobmatrizen(struktur, k, 0.5 * s)
        assert all(a is b for a, b in zip(erste, zweite, strict=True))

    def test_die_hierarchie_nimmt_die_restriktionen_aus_der_struktur(self):
        operator, k, s, _ = _modell(ABM)
        struktur = _struktur(operator, grobste_ndof=30)
        h = mg.baue_hierarchie(struktur, k, s, keim=0)
        assert all(a is b for a, b in zip(h.restriktionen, struktur.restriktionen, strict=True))
        assert all(a is b for a, b in zip(h.prolongationen, struktur.prolongationen, strict=True))

    def test_die_struktur_zaehlt_sie_im_speicher(self):
        operator, *_ = _modell(ABM)
        struktur = _struktur(operator, grobste_ndof=30)
        mit = struktur.speicher_bytes()
        ohne = type(struktur)(
            struktur.abmessungen,
            struktur.edofs,
            struktur.gesperrt,
            struktur.elementmatrix,
            struktur.stufen,
            struktur.feder_stufen,
        ).speicher_bytes()
        assert mit > ohne

    def test_ohne_vorberechnung_rechnet_galerkin_dasselbe(self):
        """Eine von Hand gebaute Struktur ohne die neuen Felder bleibt gültig."""
        operator, k, s, _ = _modell(ABM, lager="einzeln")
        voll = _struktur(operator, grobste_ndof=30)
        # Von Hand gebaute Stufen tragen ihre ungemaskte Prolongation (die fertige Struktur nicht).
        stufen, fein = [], voll.abmessungen
        for stufe in voll.stufen:
            stufen.append(dataclasses.replace(stufe, p=mg.prolongation(*fein)))
            fein = stufe.abmessungen
        nackt = type(voll)(
            voll.abmessungen,
            voll.edofs,
            voll.gesperrt,
            voll.elementmatrix,
            tuple(stufen),
            voll.feder_stufen,
        )
        a, pa = mg.galerkin_grobmatrizen(voll, k, s)
        b, pb = mg.galerkin_grobmatrizen(nackt, k, s)
        for x, y in zip(a, b, strict=True):
            assert (x != y).nnz == 0
        for x, y in zip(pa, pb, strict=True):
            assert (mg._als_csr(x) != mg._als_csr(y)).nnz == 0


class TestLanczosParallel:
    def test_spektralradien_sind_bitgleich_zum_seriellen_lanczos(self, monkeypatch):
        operator, k, s, _ = _modell((9, 7, 11))
        struktur = _struktur(operator, grobste_ndof=60)
        monkeypatch.setattr(mg, "THREAD_SCHWELLE_LOESER", 10)  # auch kleine Stufen auf Threads
        h = mg.baue_hierarchie(struktur, k, s, keim=3)
        rng = np.random.default_rng(3)
        # Die feinste Stufe nimmt seit 10.12.2026 die Elementschranke, Lanczos nur die Grobstufen.
        seriell = [mg.elementschranke(struktur.elementmatrix)] + [
            mg.lambda_max(a, d, rng)
            for a, d in zip(h.matrizen[1:-1], h.diagonalen_inv[1:], strict=True)
        ]
        assert h.lambda_max == seriell  # bitgleich, kein Toleranzvergleich

    def test_lanczos_bekommt_fuer_grosse_stufen_die_parallele_matrix(self, monkeypatch):
        operator, k, s, _ = _modell((9, 7, 11))
        struktur = _struktur(operator, grobste_ndof=60)
        monkeypatch.setattr(mg, "THREAD_SCHWELLE_LOESER", 10)
        gesehen: list[type] = []
        echt = mg.lambda_max

        def spion(a, dinv, rng):
            gesehen.append(type(a))
            return echt(a, dinv, rng)

        monkeypatch.setattr(mg, "lambda_max", spion)
        mg.baue_hierarchie(struktur, k, s, keim=0)
        assert ParallelCsr in gesehen

    def test_kleine_stufen_bleiben_seriell(self, monkeypatch):
        operator, k, s, _ = _modell((5, 3, 4))
        struktur = _struktur(operator, grobste_ndof=60)
        monkeypatch.setattr(mg, "THREAD_SCHWELLE_LOESER", 10**9)
        gesehen: list[type] = []
        echt = mg.lambda_max

        def spion(a, dinv, rng):
            gesehen.append(type(a))
            return echt(a, dinv, rng)

        monkeypatch.setattr(mg, "lambda_max", spion)
        mg.baue_hierarchie(struktur, k, s, keim=0)
        assert ParallelCsr not in gesehen

    def test_die_matrizen_der_hierarchie_bleiben_scipy_matrizen(self, monkeypatch):
        """Nur Lanczos bekommt die Hülle; `Hierarchie.matrizen` bleibt, wie es war."""
        operator, k, s, _ = _modell((9, 7, 11))
        struktur = _struktur(operator, grobste_ndof=60)
        monkeypatch.setattr(mg, "THREAD_SCHWELLE_LOESER", 10)
        h = mg.baue_hierarchie(struktur, k, s, keim=0)
        assert all(sp.issparse(a) for a in h.matrizen)


class TestDiagonalplaetze:
    """Die festen Plaetze gelten dem CSR-Weg; mit Numba rechnet das Mehrgitter matrixfrei."""

    @pytest.fixture(autouse=True)
    def _csr_weg(self, monkeypatch):
        import voxwerk.fem.operator as op_modul

        monkeypatch.setattr(op_modul, "waehle_kern", lambda _wunsch: "numpy")

    def test_mit_numba_entstehen_keine_plaetze(self, monkeypatch):
        """Sie erzwangen sonst das ganze feine Muster (10.12.2026, rund 1 GB je Mio. Elemente)."""
        import voxwerk.fem.operator as op_modul

        monkeypatch.setattr(op_modul, "waehle_kern", lambda _wunsch: "numba")
        operator, _k, _s, _ = _modell(ABM, lager="einzeln")
        assert operator.mehrgitterstruktur().diagonalplaetze is None

    def test_die_plaetze_des_operators_geben_die_diagonale(self):
        operator, k, s, _ = _modell(ABM, lager="einzeln")
        struktur = operator.mehrgitterstruktur()
        assert struktur.diagonalplaetze is not None
        assert struktur.diagonalplaetze.shape == (operator.ndof,)
        assert np.array_equal(k.data[struktur.diagonalplaetze], k.diagonal())

    def test_die_hierarchie_hat_dieselben_diagonalen_mit_und_ohne_plaetze(self):
        operator, k, s, _ = _modell(ABM, lager="einzeln")
        mit = operator.mehrgitterstruktur()
        ohne = type(mit)(
            mit.abmessungen,
            mit.edofs,
            mit.gesperrt,
            mit.elementmatrix,
            mit.stufen,
            mit.feder_stufen,
        )
        assert ohne.diagonalplaetze is None
        a = mg.baue_hierarchie(mit, k, s, keim=0)
        b = mg.baue_hierarchie(ohne, k, s, keim=0)
        for x, y in zip(a.diagonalen_inv, b.diagonalen_inv, strict=True):
            assert np.array_equal(x, y)
        assert a.lambda_max == b.lambda_max

    def test_falsche_plaetze_fuehren_nicht_zu_einem_falschen_ergebnis(self):
        operator, k, s, _ = _modell(ABM, lager="einzeln")
        mit = operator.mehrgitterstruktur()
        falsch = np.roll(mit.diagonalplaetze, 1)  # zeigt auf die Diagonale der Nachbarzeile
        kaputt = type(mit)(
            mit.abmessungen,
            mit.edofs,
            mit.gesperrt,
            mit.elementmatrix,
            mit.stufen,
            mit.feder_stufen,
            diagonalplaetze=falsch,
        )
        a = mg.baue_hierarchie(mit, k, s, keim=0)
        b = mg.baue_hierarchie(kaputt, k, s, keim=0)
        for x, y in zip(a.diagonalen_inv, b.diagonalen_inv, strict=True):
            assert np.array_equal(x, y)

    def test_plaetze_einer_anderen_matrix_werden_abgelehnt(self):
        """Eine Matrix mit anderem Muster (hier: Zeilen vertauscht gezählt) fällt zurück."""
        operator, k, s, _ = _modell(ABM)
        mit = operator.mehrgitterstruktur()
        andere = sp.csr_matrix(k.T.tocsr() + sp.identity(k.shape[0]))
        d = mg._diagonale_der_feinsten(andere, mit.diagonalplaetze)
        assert np.array_equal(d, andere.diagonal())

    def test_loeser_und_adjungierte_bleiben_gleich(self):
        """Der ganze Löser mit den neuen festen Teilen liefert dieselbe Lösung wie direkt."""
        operator, k, s, f = _modell(ABM, lager="einzeln")
        loeser = _loeser(operator, k, s)
        u = loeser.solve(f)
        u_direkt = sp.linalg.splu(sp.csc_matrix(k)).solve(f)
        assert np.linalg.norm(u - u_direkt) / np.linalg.norm(u_direkt) < 1e-6
        assert loeser.rueckfaelle == 0

    @pytest.mark.parametrize("abm", [(7, 5, 9), (4, 4, 4), (3, 2, 2)])
    def test_wiederholung_ist_bitgleich(self, abm):
        operator, k, s, f = _modell(abm, lager="flaeche" if abm[1] < 3 else "einzeln")
        a = _loeser(operator, k, s).solve(f)
        b = _loeser(operator, k, s).solve(f)
        assert np.array_equal(a, b)


class TestZuordnungInt32:
    """Der Operator haelt `dofzuordnung` in int32; die Struktur teilt das Feld (10.12.2026)."""

    def test_operator_und_struktur_teilen_die_int32_zuordnung(self):
        operator, *_ = _modell(ABM, lager="einzeln")
        assert operator.dofzuordnung.dtype == np.int32
        struktur = operator.mehrgitterstruktur()
        assert struktur.edofs is operator.dofzuordnung

    def test_nicht_ganzzahlige_zuordnung_wird_gemeldet(self):
        operator, *_ = _modell(ABM, lager="einzeln")
        with pytest.raises(ValueError, match="ganzzahlig"):
            mg.baue_struktur(
                ABM,
                operator.dofzuordnung.astype(np.float64),
                np.zeros(operator.ndof, dtype=bool),
                operator.elementmatrix,
                grobste_ndof=30,
            )
