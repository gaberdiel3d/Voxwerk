# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das p-Mehrgitter des Netznachweises (`fem.loeser.PMehrgitterLoeser`, 17.12.2026).

Auf dem P2-Netz wird nur noch geglättet; die Grobkorrektur rechnet auf den linearen Ansätzen der
Ecken (`tetraeder_fe.eckenuebertragung`, Galerkin), und nur dort läuft der AMG-Aufbau.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

pytest.importorskip("pyamg")

import voxwerk.fem.loeser as loeser_modul  # noqa: E402
from voxwerk.fem.loeser import ParallelerAmgLoeser, PMehrgitterLoeser  # noqa: E402
from voxwerk.fem.schraeg import bolzenprojektoren  # noqa: E402
from voxwerk.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    doflagen,
    drehung_der_sperren,
    eckenuebertragung,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder_mehrere,
    quadernetz,
    steifigkeitsmatrix,
    tet_starrkoerpermoden,
)

C = steifigkeit(
    OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
)


def _balken(ordnung: int = 2, schraeg: bool = False):
    """Kragarm 40 x 10 x 10 mm, rechts Querlast; links eingespannt oder, mit `schraeg`, an einem
    gedachten Bolzen radial und axial gehalten, dazu unten rechts in y (gegen die Drehung)."""
    knoten, tets = quadernetz((40.0, 10.0, 10.0), (8, 2, 2))
    basis = baue_basis(knoten, tets, ordnung=ordnung, leicht=True)
    orte = doflagen(basis)
    links = orte[:, 0] < 1e-9
    sperren = None
    if schraeg:
        punkte = np.flatnonzero(links[::3])
        q = bolzenprojektoren(
            orte[::3][punkte],
            np.array([-3.0, 4.0, 5.0]),
            np.array([0.0, 0.0, 1.0]),
            ("radial", "axial"),
            3.0,
        )
        sperren = (punkte, q)
        gesperrt = np.flatnonzero((orte[:, 0] > 40.0 - 1e-9) & (np.arange(basis.N) % 3 == 1))
    else:
        gesperrt = freiheitsgrade_in(basis, links)
    kraft = flaechenlast(basis, lambda x: x[0] > 40.0 - 1e-9, [0.3, 0.0, -1.0])
    return basis, gesperrt, sperren, kraft


def _system(schraeg: bool = False):
    """Kondensierte Matrix, Moden, rechte Seite und Übertragung wie in `_loese_iterativ`."""
    basis, gesperrt, sperren, kraft = _balken(schraeg=schraeg)
    k = steifigkeitsmatrix(basis, C)
    moden, drehung = tet_starrkoerpermoden(basis), None
    if sperren is not None:
        drehung, bolzen = drehung_der_sperren(basis.N, sperren)
        k = (drehung.T @ k @ drehung).tocsr()
        moden, kraft = drehung.T @ moden, drehung.T @ kraft
        gesperrt = np.union1d(gesperrt, bolzen)
    frei = np.setdiff1d(np.arange(basis.N), gesperrt)
    p, ecken = eckenuebertragung(basis, frei, drehung)
    return basis, frei, drehung, k[frei][:, frei].tocsr(), moden[frei], kraft[frei], p, ecken


class TestUebertragung:
    def test_lineare_felder_kommen_genau_an(self) -> None:
        """Ein lineares Feld liegt im Grobraum: Aus seinen Eckwerten entsteht es auf P2 genau."""
        basis, *_ = _balken()
        orte = doflagen(basis)
        feld = np.empty(basis.N)
        for richtung, grad in enumerate([[1.0, -2.0, 0.5], [0.3, 0.0, 4.0], [-1.0, 2.0, 1.0]]):
            feld[richtung::3] = orte[richtung::3] @ np.array(grad) + richtung
        p, ecken = eckenuebertragung(basis, np.arange(basis.N), None)
        assert p.shape == (basis.N, 3 * basis.mesh.p.shape[1])
        assert np.allclose(p @ feld[ecken], feld, rtol=0, atol=1e-11)

    @pytest.mark.parametrize("schraeg", [False, True])
    def test_freie_ecken_tragen_sich_selbst(self, schraeg) -> None:
        """Einheitszeilen an den freien Ecken: P hat vollen Spaltenrang, die Grobmatrix ist
        positiv definit, welche Lager auch immer."""
        *_, a, _, _, p, ecken = _system(schraeg)
        assert 0 < p.shape[1] < p.shape[0]
        einheit = p[ecken]
        assert abs(einheit - sp.identity(ecken.size)).max() < 1e-12
        assert np.linalg.eigvalsh((p.T @ a @ p).toarray()).min() > 0.0

    def test_gedreht_ist_dieselbe_uebertragung_im_anderen_system(self) -> None:
        basis, frei, drehung, *_, p, ecken = _system(schraeg=True)
        alle = np.arange(basis.N)
        grad, alle_ecken = eckenuebertragung(basis, alle, None)
        gedreht, _ = eckenuebertragung(basis, alle, drehung)
        dort = drehung[alle_ecken][:, alle_ecken]
        assert abs(drehung @ gedreht - grad @ dort).max() < 1e-12
        assert abs(gedreht[frei][:, np.isin(alle_ecken, frei[ecken])] - p).max() < 1e-12


class TestLoeser:
    @pytest.mark.parametrize("schraeg", [False, True])
    def test_loest_wie_der_direkte_loeser(self, schraeg) -> None:
        *_, a, moden, f, p, ecken = _system(schraeg)
        loeser = PMehrgitterLoeser(a, p, moden[ecken], toleranz=1e-10, maxit=500)
        u = loeser.solve(f)
        direkt = spsolve(a.tocsc(), f)
        assert np.linalg.norm(u - direkt) <= 1e-8 * np.linalg.norm(direkt)
        assert loeser.residuum <= 1e-10

    @pytest.mark.parametrize("schraeg", [False, True])
    @pytest.mark.parametrize(("genau", "schranke"), [(np.float64, 1e-10), (np.float32, 1e-6)])
    def test_vorkonditionierer_symmetrisch_und_positiv(
        self, monkeypatch, genau, schranke, schraeg
    ) -> None:
        """Die Formel selbst in float64; in float32 bleibt dessen Rundung (gemessen 5e-8)."""
        monkeypatch.setattr(loeser_modul, "NACHWEIS_VORKONDITIONIERER", genau)
        *_, a, moden, _, p, ecken = _system(schraeg)
        loeser = PMehrgitterLoeser(a, p, moden[ecken])
        rng = np.random.default_rng(3)
        v, w = rng.standard_normal((2, a.shape[0]))
        links, rechts = v @ loeser.vorkonditioniere(w), w @ loeser.vorkonditioniere(v)
        assert abs(links - rechts) <= schranke * max(abs(links), abs(rechts))
        assert v @ loeser.vorkonditioniere(v) > 0.0

    def test_nicht_mehr_schritte_als_amg_auf_dem_ganzen_netz(self) -> None:
        """Am U-Halter 86 statt 181 Schritte (2,03 Mio. Unbekannte)."""
        *_, a, moden, f, p, ecken = _system()
        neu = PMehrgitterLoeser(a, p, moden[ecken])
        alt = ParallelerAmgLoeser(a, moden)
        neu.solve(f)
        alt.solve(f)
        assert neu.iterationen <= alt.iterationen

    def test_falsche_formen_werden_abgelehnt(self) -> None:
        *_, a, moden, _, p, ecken = _system()
        with pytest.raises(ValueError, match="Übertragung"):
            PMehrgitterLoeser(a, p[:-1], moden[ecken])
        with pytest.raises(ValueError, match="Starrkörpermoden"):
            PMehrgitterLoeser(a, p, moden)
        with pytest.raises(ValueError, match="Toleranz"):
            PMehrgitterLoeser(a, p, moden[ecken], toleranz=-1.0)


class TestEinfacheGenauigkeit:
    """Der Vorkonditionierer rechnet auf P2 in float32, CG und Residuum in float64."""

    def test_nur_der_vorkonditionierer_ist_einfach(self) -> None:
        *_, a, moden, f, p, ecken = _system()
        loeser = PMehrgitterLoeser(a, p, moden[ecken])
        assert loeser._a_glaetter.dtype == np.float32
        assert loeser._a.dtype == np.float64
        assert loeser.vorkonditioniere(f).dtype == np.float64

    def test_die_indexlisten_sind_geteilt(self) -> None:
        """Nur die Werte liegen doppelt (4 statt 8 Byte mehr je Nichtnull)."""
        *_, a, moden, _, p, ecken = _system()
        loeser = PMehrgitterLoeser(a, p, moden[ecken])
        assert np.shares_memory(loeser._a_glaetter.indices, loeser._matrix.indices)

    def test_gleich_viele_schritte_und_volle_genauigkeit(self, monkeypatch) -> None:
        *_, a, moden, f, p, ecken = _system()
        einfach = PMehrgitterLoeser(a, p, moden[ecken], toleranz=1e-10, maxit=500)
        monkeypatch.setattr(loeser_modul, "NACHWEIS_VORKONDITIONIERER", np.float64)
        doppelt = PMehrgitterLoeser(a, p, moden[ecken], toleranz=1e-10, maxit=500)
        assert doppelt._a_glaetter.dtype == np.float64
        u, v = einfach.solve(f), doppelt.solve(f)
        assert abs(einfach.iterationen - doppelt.iterationen) <= 1
        assert np.linalg.norm(u - v) <= 1e-8 * np.linalg.norm(v)


class TestImNachweis:
    @staticmethod
    def _zaehler(monkeypatch) -> list[int]:
        groessen: list[int] = []
        original = PMehrgitterLoeser.__init__

        def init(self, k, *args, **kwargs):
            groessen.append(k.shape[0])
            original(self, k, *args, **kwargs)

        monkeypatch.setattr(loeser_modul.PMehrgitterLoeser, "__init__", init)
        return groessen

    @pytest.mark.parametrize("schraeg", [False, True])
    def test_p2_rechnet_mit_p_mehrgitter_und_stimmt_mit_superlu(self, monkeypatch, schraeg) -> None:
        groessen = self._zaehler(monkeypatch)
        basis, gesperrt, sperren, kraft = _balken(schraeg=schraeg)
        (iterativ,), (direkt,) = (
            loese_tetraeder_mehrere(basis, C, gesperrt, [kraft], loeser=art, schraeg=sperren)
            for art in ("iterativ", "superlu")
        )
        assert len(groessen) == 1
        fehler = np.linalg.norm(iterativ.verschiebung - direkt.verschiebung)
        assert fehler <= 1e-6 * np.linalg.norm(direkt.verschiebung)

    def test_p1_bleibt_beim_amg(self, monkeypatch) -> None:
        groessen = self._zaehler(monkeypatch)
        basis, gesperrt, _, kraft = _balken(ordnung=1)
        (iterativ,) = loese_tetraeder_mehrere(basis, C, gesperrt, [kraft], loeser="iterativ")
        assert groessen == [] and iterativ.iterationen > 0

    def test_ohne_freie_ecke_bleibt_es_beim_amg(self, monkeypatch) -> None:
        """Ein Tetraeder, alle vier Ecken fest, nur Kantenmitten frei: kein Grobraum."""
        groessen = self._zaehler(monkeypatch)
        basis = baue_basis(
            np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]), np.array([[0, 1, 2, 3]])
        )
        kraft = np.zeros(basis.N)
        kraft[basis.edge_dofs[2]] = 1.0
        (u,) = loese_tetraeder_mehrere(
            basis, C, np.sort(basis.nodal_dofs.ravel()), [kraft], loeser="iterativ"
        )
        assert groessen == [] and u.verschiebung @ kraft > 0.0
