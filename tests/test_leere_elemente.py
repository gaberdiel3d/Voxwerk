# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Leere Elemente aus dem FE-System nehmen (Testliste S4, 18.11.2026).

Leere Zonen (Dichte 0, keine Variable) bekamen bisher die Steifigkeit E_min wie jedes graue
Element: Sie standen im Nichtnullmuster, im Zusammenbau und im Galerkin-Produkt. Beim Kopfhalter
sind 63 % des Gitters leer (Nichtnullen 147,6 Mio. gegen 55,0 Mio. ohne sie). Jetzt kennt der
Operator eine Elementmaske `aktiv`: Nur diese Elemente liegen im FE-System. Die Nummerierung bleibt
die des vollen Gitters, Vektoren behalten ihre Form. Knoten ohne aktives Nachbarelement sind **tot**
und werden wie Lager behandelt (Zeile und Spalte null, Diagonale gesetzt).

Geprueft wird: (a) das Muster mit Maske gegen eine dichte Referenz, (b) bitgleich zu vorher bei
voller Maske, (c) Operator, Loeser und Mehrgitter mit Maske gegen das Modell mit E_min-Elementen,
(d) das Galerkin-Produkt mit Maske, (e) getrennte Teile ohne Lager und Lasten an toten Knoten.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from voxwerk.core import Gitter
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.hexaeder import elementsteifigkeit
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.fem.zusammenbau import Zusammenbauer, nichtnullmuster
from voxwerk.material import OrthotropeKennwerte, steifigkeit
from voxwerk.pymoto_laden import lade

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
E_MIN = 1e-9


def _dofs(abm, h=1.0):
    pym = lade()
    dom = pym.VoxelDomain(*abm, unitx=h, unity=h, unitz=h)
    return np.asarray(dom.get_dofconnectivity(3), dtype=np.int64), dom.nel, dom.nnodes


def _maske(abm, anteil_leer, keim):
    rng = np.random.default_rng(keim)
    aktiv = rng.random(abm[0] * abm[1] * abm[2]) >= anteil_leer
    aktiv[0] = True
    return aktiv


def _tote_dofs(dofs, aktiv, nnodes):
    """Freiheitsgrade der Knoten ohne aktives Nachbarelement (unabhaengig bestimmt)."""
    beruehrt = np.zeros(3 * nnodes, dtype=bool)
    beruehrt[dofs[aktiv].ravel()] = True
    return np.flatnonzero(~beruehrt)


def _dichte_referenz(dofs, aktiv, ke, s, lager, nnodes):
    """K dicht aus den aktiven Elementen; Lager und tote Freiheitsgrade: Null, Diagonale max(ke)."""
    n = 3 * nnodes
    k = np.zeros((n, n))
    for e in np.flatnonzero(aktiv):
        k[np.ix_(dofs[e], dofs[e])] += s[e] * ke
    gesperrt = np.union1d(
        lager if lager is not None else np.empty(0, int), _tote_dofs(dofs, aktiv, nnodes)
    )
    k[gesperrt, :] = 0.0
    k[:, gesperrt] = 0.0
    k[gesperrt, gesperrt] = np.max(ke)
    return k


ABMESSUNGEN = [(1, 1, 1), (2, 1, 1), (3, 2, 2), (4, 3, 5), (7, 5, 6)]


class TestMuster:
    @pytest.mark.parametrize("abm", ABMESSUNGEN, ids=lambda a: "x".join(map(str, a)))
    @pytest.mark.parametrize("mit_lagern", [True, False], ids=["mit_lagern", "ohne_lager"])
    @pytest.mark.parametrize("leer", [0.3, 0.7])
    def test_matrix_gleich_dichter_referenz(self, abm, mit_lagern, leer):
        dofs, nel, nnodes = _dofs(abm)
        aktiv = _maske(abm, leer, sum(abm))
        ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
        rng = np.random.default_rng(1)
        lager = None
        if mit_lagern:
            lager = np.unique(rng.choice(3 * nnodes, size=max(1, nnodes // 4), replace=False))
        s = rng.uniform(0.1, 1.0, nel)
        bauer = Zusammenbauer(abm, dofs, ke, lager, aktiv=aktiv)
        k = bauer(s)
        referenz = _dichte_referenz(dofs, aktiv, ke, s, lager, nnodes)
        assert k.shape == referenz.shape
        np.testing.assert_allclose(k.toarray(), referenz, rtol=1e-12, atol=1e-12)
        # sortierte Spalten, wie CSR sie verlangt, und kein Eintrag doppelt
        for z in range(0, k.shape[0], max(1, k.shape[0] // 40)):
            spalten = k.indices[k.indptr[z] : k.indptr[z + 1]]
            assert np.all(np.diff(spalten) > 0)

    def test_das_muster_ist_kleiner(self):
        abm = (8, 6, 7)
        dofs, nel, nnodes = _dofs(abm)
        ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
        aktiv = _maske(abm, 0.6, 3)
        voll = Zusammenbauer(abm, dofs, ke, np.array([0, 1, 2]))
        schlank = Zusammenbauer(abm, dofs, ke, np.array([0, 1, 2]), aktiv=aktiv)
        assert schlank.muster.indices.size < 0.7 * voll.muster.indices.size
        assert schlank.muster.datamap.size == int(aktiv.sum()) * 576

    @pytest.mark.parametrize("mit_lagern", [True, False])
    def test_volle_maske_ist_bitgleich_zu_keiner(self, mit_lagern):
        abm = (5, 4, 6)
        dofs, nel, nnodes = _dofs(abm)
        ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
        lager = np.array([0, 4, 9, 30]) if mit_lagern else None
        ohne = Zusammenbauer(abm, dofs, ke, lager)
        mit = Zusammenbauer(abm, dofs, ke, lager, aktiv=np.ones(nel, dtype=bool))
        s = np.random.default_rng(2).uniform(0.1, 1, nel)
        a, b = ohne(s), mit(s)
        assert np.array_equal(a.indptr, b.indptr)
        assert np.array_equal(a.indices, b.indices)
        assert np.array_equal(a.data, b.data)

    def test_falsche_maske(self):
        abm = (3, 2, 2)
        dofs, nel, _ = _dofs(abm)
        ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
        with pytest.raises(ValueError, match="Maske"):
            Zusammenbauer(abm, dofs, ke, np.array([0]), aktiv=np.ones(nel + 1, dtype=bool))
        with pytest.raises(ValueError, match="Maske"):
            Zusammenbauer(abm, dofs, ke, np.array([0]), aktiv=np.ones(nel))  # nicht boolesch
        with pytest.raises(ValueError, match="aktives Element"):
            Zusammenbauer(abm, dofs, ke, np.array([0]), aktiv=np.zeros(nel, dtype=bool))

    def test_kleine_bloecke_aendern_nichts(self):
        abm = (6, 5, 4)
        dofs, nel, _ = _dofs(abm)
        aktiv = _maske(abm, 0.4, 5)
        gross = nichtnullmuster(abm, dofs, np.array([0, 1, 2]), aktiv=aktiv)
        klein = nichtnullmuster(
            abm, dofs, np.array([0, 1, 2]), aktiv=aktiv, block_elemente=3, block_knoten=7
        )
        assert np.array_equal(gross.indices, klein.indices)
        assert np.array_equal(gross.datamap, klein.datamap)
        assert np.array_equal(gross.indptr, klein.indptr)


def _platte(abm=(9, 6, 5), keim=0, leer_anteil=0.4):
    """Operator mit und ohne Maske auf derselben Platte; leere Bereiche sind Bloecke."""
    gitter = Gitter(*abm, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    i, j, k = gitter.elementindizes()
    aktiv = np.ones(gitter.nel, dtype=bool)
    aktiv[(i >= 3) & (i <= 6) & (j >= 2) & (k >= 1)] = False  # Hohlraum
    rng = np.random.default_rng(keim)
    rho = np.where(rng.random(gitter.nel) < 0.2, 0.3, 1.0)
    rho[~aktiv] = 0.0
    s = simp_skalierung(rho, e_min=E_MIN)
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > abm[0] - 1e-9) & (knoten[:, 2] < 1e-9))
    kraft[3 * angriff + 2] = -1.0
    c = steifigkeit(PLA)
    return (
        FEOperator(gitter, c, lager, aktiv=aktiv),
        FEOperator(gitter, c, lager),
        s,
        kraft,
        aktiv,
    )


class TestOperator:
    def test_loesung_gleich_dem_modell_mit_emin_elementen(self):
        mit, ohne, s, f, aktiv = _platte()
        u_mit = mit.loese(s, f)
        u_ohne = ohne.loese(s, f)
        beruehrt = np.zeros(mit.ndof, dtype=bool)
        beruehrt[mit.dofzuordnung[aktiv].ravel()] = True
        # Das E_min-Modell (1e-9) und das ohne die leeren Elemente stimmen bis auf diese Groesse.
        abweichung = np.linalg.norm(u_mit[beruehrt] - u_ohne[beruehrt]) / np.linalg.norm(u_ohne)
        assert abweichung < 1e-7, f"{abweichung:.2e}"
        assert np.all(u_mit[~beruehrt] == 0.0)
        assert f @ u_mit == pytest.approx(f @ u_ohne, rel=1e-6)

    def test_matrix_hat_weniger_nichtnullen(self):
        mit, ohne, s, _, _ = _platte()
        assert mit.zusammenbauen(s).nnz < ohne.zusammenbauen(s).nnz

    def test_tote_freiheitsgrade(self):
        mit, ohne, _, _, aktiv = _platte()
        assert ohne.tote_dofs.size == 0
        beruehrt = np.zeros(mit.ndof, dtype=bool)
        beruehrt[mit.dofzuordnung[aktiv].ravel()] = True
        assert np.array_equal(mit.tote_dofs, np.flatnonzero(~beruehrt))
        assert mit.tote_dofs.size > 0

    def test_die_skalierung_leerer_elemente_zaehlt_nicht(self):
        mit, _, s, f, aktiv = _platte()
        s2 = s.copy()
        s2[~aktiv] = 123.0  # beliebiger, aber gueltiger Wert an leeren Elementen
        a, b = mit.zusammenbauen(s), mit.zusammenbauen(s2)
        assert np.array_equal(a.data, b.data)

    def test_passt_zu_unterscheidet_die_maske(self):
        mit, ohne, _, _, aktiv = _platte()
        gitter = mit.gitter
        lager = mit.gesperrte_dofs
        assert mit.passt_zu(gitter, lager, None, aktiv=aktiv)
        assert not mit.passt_zu(gitter, lager, None, aktiv=None)
        assert not ohne.passt_zu(gitter, lager, None, aktiv=aktiv)
        andere = aktiv.copy()
        andere[0] = not andere[0]
        assert not mit.passt_zu(gitter, lager, None, aktiv=andere)

    def test_mit_werkstoff_behaelt_die_maske(self):
        mit, _, s, f, _ = _platte()
        anders = mit.mit_werkstoff(
            steifigkeit(OrthotropeKennwerte(2000.0, 1600.0, 0.35, 0.3, 700.0))
        )
        assert np.array_equal(anders.tote_dofs, mit.tote_dofs)
        assert anders.zusammenbauen(s).nnz == mit.zusammenbauen(s).nnz

    def test_kraft_an_totem_knoten_wird_abgelehnt(self):
        mit, _, _, f, _ = _platte()
        f2 = f.copy()
        f2[mit.tote_dofs[0]] = 1.0
        s = np.full(mit.nel, 1.0)
        with pytest.raises(ValueError, match="ohne Material"):
            mit.loese(s, f2)

    def test_falsche_maske(self):
        gitter = Gitter(3, 2, 2, h_mm=1.0)
        lager = np.array([0, 1, 2])
        c = steifigkeit(PLA)
        with pytest.raises(ValueError, match="Maske"):
            FEOperator(gitter, c, lager, aktiv=np.ones(5, dtype=bool))

    def test_bauteil_ohne_lager_im_aktiven_teil(self):
        """Ein getrennter aktiver Teil ohne Lager und ohne Last wird wie leer behandelt."""
        gitter = Gitter(9, 2, 2, h_mm=1.0)
        knoten = gitter.knotenkoordinaten()
        lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
        i, _, _ = gitter.elementindizes()
        aktiv = (i <= 2) | (i >= 6)  # zwei Teile mit Luecke dazwischen
        op = FEOperator(gitter, steifigkeit(PLA), lager, aktiv=aktiv)
        assert op.lose_elemente == int((i >= 6).sum())
        f = np.zeros(gitter.ndof)
        f[3 * np.flatnonzero((knoten[:, 0] > 2 - 1e-9) & (knoten[:, 0] < 3 + 1e-9)) + 2] = -1.0
        f[lager] = 0.0
        u = op.loese(np.full(gitter.nel, 1.0), f)
        assert np.all(np.isfinite(u))
        zweiter_teil = np.unique(op.dofzuordnung[i >= 6].ravel())
        zweiter_teil = np.setdiff1d(zweiter_teil, np.unique(op.dofzuordnung[i <= 2].ravel()))
        assert np.all(u[zweiter_teil] == 0.0)

    def test_last_auf_dem_losen_teil_wird_abgelehnt(self):
        gitter = Gitter(9, 2, 2, h_mm=1.0)
        knoten = gitter.knotenkoordinaten()
        lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
        i, _, _ = gitter.elementindizes()
        aktiv = (i <= 2) | (i >= 6)
        op = FEOperator(gitter, steifigkeit(PLA), lager, aktiv=aktiv)
        f = np.zeros(gitter.ndof)
        f[3 * np.flatnonzero(knoten[:, 0] > 9 - 1e-9) + 2] = -1.0
        with pytest.raises(ValueError, match="lose"):
            op.loese(np.full(gitter.nel, 1.0), f)


def _struktur(operator, grobste_ndof=60):
    return (
        operator.mehrgitterstruktur()
    )  # nutzt GROBSTE_NDOF; fuer kleine Gitter nur die Stufenzahl


class TestMehrgitter:
    def _mit_maske(self, abm=(13, 9, 7)):
        gitter = Gitter(*abm, h_mm=1.0)
        knoten = gitter.knotenkoordinaten()
        lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
        i, j, k = gitter.elementindizes()
        aktiv = np.ones(gitter.nel, dtype=bool)
        aktiv[(i >= 4) & (i <= 9) & (j >= 3) & (k >= 2)] = False
        aktiv[(i >= 10) & (j <= 2)] = False
        rho = np.where(aktiv, 1.0, 0.0)
        rho[(i == 6) & (j == 1)] = 0.5
        s = simp_skalierung(rho, e_min=E_MIN)
        f = np.zeros(gitter.ndof)
        ziel = np.flatnonzero((knoten[:, 0] > abm[0] - 1e-9) & (knoten[:, 1] > abm[1] - 1e-9))
        f[3 * ziel + 1] = -1.0
        op = FEOperator(gitter, steifigkeit(PLA), lager, aktiv=aktiv)
        f[op.stuetz_dofs] = 0.0
        return op, s, f, aktiv

    def test_galerkin_gleich_sparse_produkt_mit_maske(self):
        op, s, f, aktiv = self._mit_maske()
        k = op.zusammenbauen(s)
        gesperrt = np.zeros(op.ndof, dtype=bool)
        gesperrt[op.gesperrte_dofs] = True
        gesperrt[op.tote_dofs] = True
        struktur = mg.baue_struktur(
            (op.gitter.nelx, op.gitter.nely, op.gitter.nelz),
            op.dofzuordnung,
            gesperrt,
            op.elementmatrix,
            grobste_ndof=30,
            aktiv=aktiv,
        )
        assert len(struktur.stufen) >= 2
        matrizen, prolongationen = mg.galerkin_grobmatrizen(struktur, k, s)
        a = sp.csr_matrix(k)
        for nummer, p in enumerate(map(mg._als_csr, prolongationen)):
            produkt = (p.T @ a @ p).tocsr()
            d = produkt.diagonal()
            produkt = (produkt + sp.diags(np.where(d == 0.0, 1.0, 0.0))).tocsr()
            abweichung = abs(produkt - matrizen[nummer + 1]).max() / abs(produkt).max()
            assert abweichung < 1e-13, f"Stufe {nummer + 1}: {abweichung:.2e}"
            a = produkt

    def test_mehrgitter_loest_mit_maske(self):
        op, s, f, aktiv = self._mit_maske()
        k = op.zusammenbauen(s)
        loeser = op.faktorisieren(k, "mehrgitter", toleranz=1e-10, skalierung=s)
        u = loeser.solve(f)
        assert getattr(loeser, "rueckfaelle", 0) == 0
        u_direkt = splu(sp.csc_matrix(k)).solve(f)
        assert np.linalg.norm(u - u_direkt) / np.linalg.norm(u_direkt) < 1e-6
        assert np.all(u[op.tote_dofs] == 0.0)

    def test_mehrgitter_mit_maske_gleich_ohne_maske_bis_emin(self):
        op, s, f, aktiv = self._mit_maske()
        ohne = FEOperator(op.gitter, steifigkeit(PLA), op.gesperrte_dofs)
        u_mit = op.faktorisieren(op.zusammenbauen(s), "mehrgitter", 1e-10, s).solve(f)
        u_ohne = ohne.faktorisieren(ohne.zusammenbauen(s), "mehrgitter", 1e-10, s).solve(f)
        beruehrt = np.zeros(op.ndof, dtype=bool)
        beruehrt[op.dofzuordnung[aktiv].ravel()] = True
        np.testing.assert_allclose(u_mit[beruehrt], u_ohne[beruehrt], rtol=1e-5, atol=1e-10)
