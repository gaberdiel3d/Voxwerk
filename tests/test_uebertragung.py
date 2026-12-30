# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Übertragung der feinsten Mehrgitterstufe ohne Matrix (`fem/uebertragung.py`).

Maßstab ist die gemaskte Matrix aus `mehrgitter.gemaskte_prolongationen`. Beide Richtungen, die
toten Grob-Freiheitsgrade und die ganze Lösung müssen **bitgleich** dazu sein, auch mit schrägen
Sperren (Bolzenlager) und in beiden Genauigkeiten.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import scipy.sparse as sp
from test_kontakt import _aufbau
from test_mehrgitter import _modell, _struktur

import voxwerk.fem.mehrgitter as mg
from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.fem.uebertragung import Uebertragung

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")


def _sperren(abm, gesperrt, art, rng):
    """Schräge Sperren an zufälligen freien Knoten: eine, zwei oder alle drei Richtungen."""
    if art == "ohne":
        return None
    frei = np.flatnonzero(~gesperrt.reshape(-1, 3).any(axis=1))
    knoten = np.sort(rng.choice(frei, size=max(1, frei.size // 4), replace=False))
    q = np.empty((knoten.size, 3, 3))
    for i in range(knoten.size):
        basis, _ = np.linalg.qr(rng.standard_normal((3, 3)))
        zahl = 1 + i % 3
        q[i] = np.eye(3) if zahl == 3 else basis[:, :zahl] @ basis[:, :zahl].T
    return knoten, q


def _fall(abm, art, keim=0):
    rng = np.random.default_rng(keim)
    ndof = 3 * int(np.prod([n + 1 for n in abm]))
    gesperrt = rng.random(ndof) < 0.15
    gesperrt[: ndof // 4] = True  # zusammenhängend: ergibt tote Grob-Freiheitsgrade
    schraeg = _sperren(abm, gesperrt, art, rng)
    stufe = mg.Gitterstufe(
        tuple(mg._grob(n) for n in abm), None, mg.prolongation(*abm), None, None, ()
    )
    (matrix,) = mg.gemaskte_prolongationen(gesperrt, (stufe,), schraeg)
    matrix.sort_indices()
    tot = np.asarray(abs(matrix).sum(axis=0)).ravel() == 0.0
    return Uebertragung(abm, gesperrt, schraeg), matrix, tot, rng


FAELLE = [(7, 5, 9), (8, 4, 6), (5, 1, 3), (1, 1, 1), (2, 7, 1)]


@pytest.mark.parametrize("abm", FAELLE)
@pytest.mark.parametrize("art", ["ohne", "schraeg"])
class TestGegenDieMatrix:
    @pytest.mark.parametrize("typ", [np.float32, np.float64])
    def test_beide_richtungen_bitgleich(self, abm, art, typ):
        p, matrix, _, rng = _fall(abm, art)
        matrix = matrix.astype(typ)
        assert p.shape == matrix.shape and p.T.shape == matrix.shape[::-1]
        grob = rng.standard_normal(matrix.shape[1]).astype(typ)
        fein = rng.standard_normal(matrix.shape[0]).astype(typ)
        for a, soll, x in ((p, matrix, grob), (p.T, matrix.T.tocsr(), fein)):
            vorher = x.copy()
            aus = np.full(soll.shape[0], np.nan, dtype=typ)
            assert a.mal(x, aus) is aus
            assert np.array_equal(aus, soll @ x)
            assert (a @ x).dtype == typ and np.array_equal(a @ x, aus)
            assert np.array_equal(x, vorher)

    def test_als_matrix_und_zeilenweise(self, abm, art):
        p, matrix, _, rng = _fall(abm, art)
        for a, soll in ((p.tocsr(), matrix), (p.T.tocsr(), matrix.T.tocsr())):
            assert np.array_equal(a.indptr, soll.indptr)
            assert np.array_equal(a.indices, soll.indices)
            assert np.array_equal(a.data, soll.data)
        dofs = np.flatnonzero(rng.random(matrix.shape[0]) < 0.3)
        assert (p.zeilen(dofs) != matrix[dofs]).nnz == 0

    def test_tote_grobfreiheitsgrade(self, abm, art):
        p, _, tot, _ = _fall(abm, art)
        assert np.array_equal(p.tote_grobfreiheitsgrade(), tot)


def test_falsche_laenge_ist_ein_fehler():
    p, *_ = _fall((4, 3, 2), "ohne")
    with pytest.raises(ValueError, match="Werte haben"):
        p @ np.zeros(p.shape[1] + 3)
    with pytest.raises(ValueError, match="Werte haben"):
        p.T.mal(np.zeros(p.shape[0]), np.zeros(p.shape[1] - 3))
    with pytest.raises(ValueError, match="Zahlentyp"):
        p.mal(np.zeros(p.shape[1]), np.zeros(p.shape[0], dtype=np.float32))


def _mit_matrizen(struktur: mg.MehrgitterStruktur) -> mg.MehrgitterStruktur:
    """Dieselbe Struktur, wie sie bis 29.12.2026 war: alle Übertragungen als Matrix."""
    fein = (struktur.abmessungen, *(s.abmessungen for s in struktur.stufen[:-1]))
    stufen = tuple(
        replace(s, p=mg.prolongation(*f)) for s, f in zip(struktur.stufen, fein, strict=True)
    )
    p = mg.gemaskte_prolongationen(struktur.gesperrt, stufen, struktur.schraeg)
    return replace(struktur, prolongationen=p, restriktionen=tuple(q.T.tocsr() for q in p))


def _gleiche_uebertragungen(a: mg.MehrgitterStruktur, b: mg.MehrgitterStruktur) -> None:
    for p, q in zip(
        a.prolongationen + a.restriktionen, b.prolongationen + b.restriktionen, strict=True
    ):
        assert (mg._als_csr(p) != mg._als_csr(q)).nnz == 0


class TestImMehrgitter:
    @pytest.mark.parametrize("einfach", [True, False])
    def test_loesung_mit_lagern_bitgleich(self, einfach, monkeypatch):
        monkeypatch.setattr(mg, "EINFACHER_ZYKLUS", einfach)
        operator, _, s, f = _modell((9, 7, 11), lager="einzeln")
        struktur = _struktur(operator, 60)
        alt = _mit_matrizen(struktur)
        _gleiche_uebertragungen(struktur, alt)
        self._gleiche_loesung(operator, s, f, struktur, alt)

    @pytest.mark.parametrize("teil", [False, True])
    def test_loesung_mit_bolzenlager_bitgleich(self, teil):
        _, op, kontakt, f, s, *_ = _aufbau(n=24, dicke=4, radius=4.0)
        s = simp_skalierung(np.clip(np.random.default_rng(5).random(s.size), 0.2, 1.0))
        if teil:
            op.mehrgitterstruktur()
            menge = kontakt.alle_anliegend()
            menge[::2] = False
            op = op.mit_sperren(kontakt.sperren(menge))
        struktur = op.mehrgitterstruktur()
        assert np.asarray(struktur.schraeg[0]).size
        alt = _mit_matrizen(struktur)
        _gleiche_uebertragungen(struktur, alt)
        self._gleiche_loesung(op, s, op.sperre(f), struktur, alt)

    @staticmethod
    def _gleiche_loesung(op, s, f, struktur, alt):
        k = op.zusammenbauen_matrixfrei(s)
        koordinaten = op.gitter.knotenkoordinaten()
        neu, vorher = (mg.MehrgitterLoeser(k, s, x, koordinaten, 1e-8) for x in (struktur, alt))
        assert isinstance(neu._zyklus.prolongationen[0], Uebertragung)
        assert not isinstance(vorher._zyklus.prolongationen[0], Uebertragung)
        assert np.array_equal(neu.solve(f), vorher.solve(f))
        assert neu.iterationen == vorher.iterationen > 1
        assert neu.rueckfaelle == vorher.rueckfaelle == 0
        assert neu.speicher_bytes() < vorher.speicher_bytes()

    @pytest.mark.parametrize("schraeg", [False, True])
    def test_federanteil_bitgleich(self, schraeg):
        g, op, kontakt, *_ = _aufbau(n=24, dicke=4, radius=4.0)
        links = np.flatnonzero(g.knotenkoordinaten()[:, 0] < 1e-9)
        # Mit schraeg liegt auch an Sperrknoten eine Feder: dort mischt Π die Richtungen.
        knoten = np.unique(np.concatenate([links, kontakt.knoten[::3]])) if schraeg else links
        federn = np.zeros(g.ndof)
        federn[3 * knoten + 1] = 5.0
        federn[op.gesperrte_dofs] = 0.0
        basis = op.mehrgitterstruktur()
        struktur = mg.baue_struktur(
            basis.abmessungen,
            basis.edofs,
            basis.gesperrt,
            basis.elementmatrix,
            grobste_ndof=300,
            feder_diagonale=federn,
            aktiv=basis.aktiv,
            schraeg=basis.schraeg if schraeg else None,
        )
        aktuell = sp.diags(federn).tocsr()
        assert len(struktur.feder_stufen) >= 2
        for p, d in zip(_mit_matrizen(struktur).prolongationen, struktur.feder_stufen, strict=True):
            aktuell = (p.T @ aktuell @ p).tocsr()
            assert (aktuell != d).nnz == 0 and d.nnz > 0

    def test_die_feinste_uebertragung_liegt_nicht_als_matrix_vor(self):
        operator, *_ = _modell((9, 7, 11), lager="einzeln")
        struktur = _struktur(operator, 60)
        assert isinstance(struktur.prolongationen[0], Uebertragung)
        assert all(sp.issparse(p) for p in struktur.prolongationen[1:])
        # Ein Byte je Freiheitsgrad (die Maske); die Matrix und ihre Transponierte brauchten 100.
        assert struktur.prolongationen[0].speicher_bytes() == operator.ndof
        assert struktur.restriktionen[0].speicher_bytes() == 0


def test_operator_im_produkt_benutzt_sie():
    _, op, _, f, s, *_ = _aufbau(n=24, dicke=4, radius=4.0)
    assert isinstance(op, FEOperator)
    assert isinstance(op.mehrgitterstruktur().prolongationen[0], Uebertragung)
