# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Galerkin-Grobstufen mit Numba-Kernen (Durchsicht Tempo und Speicher, 10.12.2026).

Gemessen vorher (Kragarm 1 mm, 318.087 Elemente): `galerkin_grobmatrizen` 0,56 s je Iteration,
davon 0,31 s für die Elemente der zweiten Stufe (Stapelprodukte über kleine Matrizen), 0,06 s für
das Einsammeln (`bincount`, einfädig) und 0,07 s für Diagonale und `+ sp.diags`.

Hier steht, was die Kerne erfüllen müssen:
- Einsammeln in die Grobmatrix **bitgleich** zu `np.bincount` (gleiche Summanden je Platz in
  derselben Reihenfolge), bei halbem Indexspeicher (int32 statt int64).
- Die Elemente der gröberen Stufen gleich dem Stapelprodukt bis auf Rundung.
- Die fertigen Grobmatrizen gleich der NumPy-Fassung (Struktur gleich, Werte bis auf Rundung).
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from test_mehrgitter import KENNWERTE

import voxwerk.fem.mehrgitter as mg
from voxwerk.core import Gitter
from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem.mehrgitter import elementfreiheitsgrade
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import steifigkeit

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")


@pytest.mark.parametrize("abm", [(2, 2, 2), (5, 3, 4), (8, 6, 7)])
def test_einsammeln_ist_bitgleich_zu_bincount(abm):
    edofs = elementfreiheitsgrade(*abm)
    ndof = 3 * (abm[0] + 1) * (abm[1] + 1) * (abm[2] + 1)
    muster = mg.Muster(edofs, ndof)
    werte = np.random.default_rng(0).standard_normal((edofs.shape[0], 24, 24))
    platz = muster._platz_fuer_test()
    erwartet = np.bincount(platz, weights=werte.ravel(), minlength=muster.nnz)
    assert np.array_equal(muster.matrix(werte).data, erwartet)


def test_der_index_ist_int32():
    abm = (6, 5, 4)
    muster = mg.Muster(elementfreiheitsgrade(*abm), 3 * 7 * 6 * 5)
    assert muster.quellen.dtype == np.int32


def _numpy_stufe(fein, stufe, t):
    neu = np.zeros((stufe.nel, 24, 24))
    for c, kinder in enumerate(stufe.kinder):
        if kinder.size:
            neu[stufe.eltern[kinder]] += t[c].T @ fein[kinder] @ t[c]
    return neu


@pytest.mark.parametrize("abm", [(4, 4, 4), (7, 5, 6), (9, 3, 8)])
def test_grobe_elemente_gleich_dem_stapelprodukt(abm):
    gitter = Gitter(*abm, h_mm=1.0)
    gesperrt = np.zeros(gitter.ndof, dtype=bool)
    struktur = mg.baue_struktur(
        abm,
        elementfreiheitsgrade(*abm),
        gesperrt,
        np.eye(24),
        grobste_ndof=10,
    )
    stufe = struktur.stufen[0]
    fein = np.random.default_rng(1).standard_normal((gitter.nel, 24, 24))
    t = mg.kinduebertragung()
    erwartet = _numpy_stufe(fein, stufe, t)
    neu = mg.grobe_elemente(fein, stufe)
    assert np.allclose(neu, erwartet, rtol=1e-13, atol=1e-13 * np.abs(erwartet).max())


@pytest.mark.parametrize("abm", [(12, 10, 14), (17, 9, 11)])
def test_grobmatrizen_gleich_der_numpy_fassung(abm, monkeypatch):
    monkeypatch.setattr(mg, "GROBSTE_NDOF", 300)  # drei Stufen auch am kleinen Gitter
    gitter = Gitter(*abm, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    op = FEOperator(gitter, steifigkeit(KENNWERTE), gesperrt)
    s = simp_skalierung(np.random.default_rng(2).uniform(0.0, 1.0, gitter.nel) ** 3, e_min=1e-9)
    k = op.zusammenbauen(s)
    struktur = op.mehrgitterstruktur()
    neu, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    monkeypatch.setattr(mg, "_NUMBA", False)
    alt, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    assert len(neu) == len(alt) >= 3
    for a, b in zip(neu[1:], alt[1:], strict=True):
        assert sp.isspmatrix_csr(a) or isinstance(a, sp.csr_array)
        assert np.array_equal(a.indptr, b.indptr)
        assert np.array_equal(a.indices, b.indices)
        assert np.allclose(a.data, b.data, rtol=1e-12, atol=1e-12 * np.abs(b.data).max())


def _rand_wie_vorher(struktur, s):
    """Die Rechnung vor dem 14.12.2026, je Iteration: T_c^T (s_e D K D) T_c der Lager-Elemente."""
    stufe, ke = struktur.stufen[0], struktur.elementmatrix
    frei_e = ~struktur.gesperrt[struktur.edofs]
    unfrei = ~frei_e.all(axis=1)
    sperrknoten = None
    if struktur.schraeg is not None and np.asarray(struktur.schraeg[0]).size:
        sperrknoten = np.full(struktur.ndof // 3, -1, dtype=np.int64)
        sperrknoten[struktur.schraeg[0]] = np.arange(struktur.schraeg[0].size)
        unfrei |= (sperrknoten[struktur.edofs[:, 0::3] // 3] >= 0).any(axis=1)
    if struktur.aktiv is not None:
        unfrei &= struktur.aktiv
    betroffen = np.flatnonzero(unfrei)
    d = frei_e[betroffen].astype(np.float64)
    if sperrknoten is None:
        kd = s[betroffen, None, None] * (d[:, :, None] * ke * d[:, None, :])
    else:
        pe = np.zeros((betroffen.size, 24, 24))
        pe[:, np.arange(24), np.arange(24)] = d
        lagen = sperrknoten[struktur.edofs[betroffen][:, 0::3] // 3]
        pi = np.eye(3)[None] - struktur.schraeg[1]
        for lokal in range(8):
            hat = np.flatnonzero(lagen[:, lokal] >= 0)
            sl = slice(3 * lokal, 3 * lokal + 3)
            pe[hat, sl, sl] = pi[lagen[hat, lokal]]
        kd = s[betroffen, None, None] * (pe @ ke @ pe)
    tc = mg.kinduebertragung()[stufe.lage[betroffen]]
    return betroffen, np.matmul(np.matmul(tc.transpose(0, 2, 1), kd), tc)


def _fall(art):
    if art == "schraeg":
        from test_schraeg import C, Z, _lochplatte

        from voxwerk.fem.schraeg import bolzenprojektoren

        g, aktiv, mitte, wand, xyz = _lochplatte(n=20, dicke=4, radius=4.0)
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial", "axial"), 4.0)
        kante = np.array([int(g.knotennummer(g.nelx, g.nely // 2, 0))])
        return g, FEOperator(g, C, 3 * kante + 1, schraeg=(wand, q), aktiv=aktiv)
    g = Gitter(12, 10, 9, h_mm=1.0)
    gesperrt = g.freiheitsgrade(np.flatnonzero(g.knotenkoordinaten()[:, 0] < 1e-9))
    aktiv = None
    if art == "maske":
        aktiv = np.random.default_rng(5).uniform(size=g.nel) > 0.3
    return g, FEOperator(g, steifigkeit(KENNWERTE), gesperrt, aktiv=aktiv)


@pytest.mark.parametrize("art", ["lager", "maske", "schraeg"])
def test_randanteil_gleich_der_rechnung_je_iteration(art, monkeypatch):
    """Die feste Vorlage mal s_e ist der frühere Beitrag je Iteration, bis auf Rundung."""
    monkeypatch.setattr(mg, "GROBSTE_NDOF", 300)  # Grobstufen auch am kleinen Gitter
    g, op = _fall(art)
    struktur = op.mehrgitterstruktur()
    assert struktur.rand is not None and struktur.rand.elemente.size > 0
    s = np.random.default_rng(6).uniform(0.1, 1.0, g.nel)
    betroffen, erwartet = _rand_wie_vorher(struktur, s)
    assert np.array_equal(struktur.rand.elemente, betroffen)
    jetzt = s[betroffen, None, None] * struktur.rand.vorlage
    assert np.allclose(jetzt, erwartet, rtol=1e-13, atol=1e-13 * np.abs(erwartet).max())
    # Die fertige erste Grobstufe ebenso (der Rest der Rechnung ist unverändert).
    k = op.matrix_zum_loesen(s, "mehrgitter")
    neu, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    stufe, t = struktur.stufen[0], mg.kinduebertragung()
    ke = struktur.elementmatrix
    sk = s if struktur.aktiv is None else np.where(struktur.aktiv, s, 0.0)
    m = np.einsum("cia,ij,cjb->cab", t, ke, t).reshape(8, 576)
    gew = np.zeros((stufe.nel, 8))
    gew[stufe.eltern, stufe.lage] = sk
    gew[stufe.eltern[betroffen], stufe.lage[betroffen]] = 0.0
    el = (gew @ m).reshape(-1, 24, 24)
    np.add.at(el, stufe.eltern[betroffen], _rand_wie_vorher(struktur, sk)[1])
    alt = stufe.muster.matrix(el)
    alt.data[stufe.muster.diagonale[alt.data[stufe.muster.diagonale] == 0.0]] = 1.0
    alt.eliminate_zeros()
    a = neu[1]
    assert np.array_equal(a.indptr, alt.indptr) and np.array_equal(a.indices, alt.indices)
    assert np.allclose(a.data, alt.data, rtol=1e-12, atol=1e-12 * np.abs(alt.data).max())


@pytest.mark.parametrize("art", ["lager", "maske", "schraeg", "feder"])
def test_alle_grobstufen_ohne_elementmatrizen_der_ersten_stufe(art, monkeypatch):
    """Mit Numba entstehen erste und zweite Grobstufe unmittelbar aus den Skalierungen
    (28.12.2026); die Matrizen sind die der elementweisen NumPy-Fassung bis auf Rundung."""
    monkeypatch.setattr(mg, "GROBSTE_NDOF", 60)
    if art == "feder":
        g = Gitter(12, 10, 9, h_mm=1.0)
        xyz = g.knotenkoordinaten()
        fest = g.freiheitsgrade(np.flatnonzero(xyz[:, 0] < 1e-9))
        gefedert = g.freiheitsgrade(np.flatnonzero(xyz[:, 0] > 11.999))
        federn = (gefedert, np.full(gefedert.size, 35.0))
        op = FEOperator(g, steifigkeit(KENNWERTE), fest, federn=federn)
    else:
        g, op = _fall(art)
    s = simp_skalierung(np.random.default_rng(7).uniform(0.0, 1.0, g.nel) ** 3, e_min=1e-9)
    struktur = op.mehrgitterstruktur()
    k = op.matrix_zum_loesen(s, "mehrgitter")
    gerufen = []
    echt = mg.grobe_elemente
    monkeypatch.setattr(
        mg, "grobe_elemente", lambda f, st: gerufen.append(f.shape[0]) or echt(f, st)
    )
    neu, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    assert struktur.stufen[0].nel not in gerufen
    monkeypatch.setattr(mg, "_NUMBA", False)
    alt, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    assert len(neu) == len(alt) >= 4
    for a, b in zip(neu[1:], alt[1:], strict=True):
        assert np.array_equal(a.indptr, b.indptr) and np.array_equal(a.indices, b.indices)
        assert np.allclose(a.data, b.data, rtol=1e-11, atol=1e-12 * np.abs(b.data).max())


def test_verdichten_gleich_eliminate_zeros():
    rng = np.random.default_rng(3)
    a = sp.random(400, 300, density=0.05, random_state=4, format="csr")
    a.data[rng.uniform(size=a.nnz) < 0.4] = 0.0
    a.data[a.indptr[17] : a.indptr[18]] = 0.0
    vorher = a.copy()
    b = mg.ohne_nullen(a)
    erwartet = a.copy()
    erwartet.eliminate_zeros()
    assert np.array_equal(b.indptr, erwartet.indptr) and np.array_equal(b.indices, erwartet.indices)
    assert np.array_equal(b.data, erwartet.data) and b.indices.dtype == a.indices.dtype
    # Das Muster gehört der Struktur und gilt für jede Iteration: es bleibt unberührt.
    assert np.array_equal(a.indices, vorher.indices) and np.array_equal(a.indptr, vorher.indptr)
