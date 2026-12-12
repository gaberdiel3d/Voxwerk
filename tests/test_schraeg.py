# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schräge Sperren (Bolzenlager, Weg A vom 12.12.2026): A = Π K Π + b Q.

Geprüft wird der Kern: achsparallele Projektoren sind genau gesperrte Freiheitsgrade; CSR-Matrix,
matrixfreies Produkt und Mehrgitter rechnen dasselbe; die gesperrten Anteile der Lösung sind
null; eine radiale Sperre lässt die Drehung um die Achse frei; Gleichgewicht und Ableitung.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.fem.operator import (
    FEOperator,
    erzeuge_operator,
    nachgiebigkeit_und_ableitung,
    simp_skalierung,
)
from voxwerk.fem.schraeg import (
    bolzenprojektoren,
    gesperrter_anteil,
    knotenbloecke,
    projiziere,
    pruefe_sperren,
)
from voxwerk.material import OrthotropeKennwerte, steifigkeit

C = steifigkeit(OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0))
Z = np.array([0.0, 0.0, 1.0])


def _flaeche(g: Gitter, x: int) -> np.ndarray:
    j, k = np.meshgrid(np.arange(g.nely + 1), np.arange(g.nelz + 1), indexing="ij")
    return g.knotennummer(x, j.ravel(), k.ravel())


def _achsprojektoren(knoten: np.ndarray, achsen: tuple[int, ...]) -> np.ndarray:
    q = np.zeros((knoten.size, 3, 3))
    for a in achsen:
        q[:, a, a] = 1.0
    return q


def _lochplatte(n: int = 16, dicke: int = 3, radius: float = 3.5):
    """Platte n x n x dicke (Achse z) mit einer Bohrung in der Mitte; Knoten an der Bohrungswand."""
    g = Gitter(n, n, dicke, h_mm=1.0)
    mitte = np.array([n / 2, n / 2, 0.0])
    ix = np.arange(g.nel) % g.nelx
    iy = (np.arange(g.nel) // g.nelx) % g.nely
    aktiv = np.hypot(ix + 0.5 - mitte[0], iy + 0.5 - mitte[1]) > radius
    xyz = g.knotenkoordinaten()
    r = np.hypot(xyz[:, 0] - mitte[0], xyz[:, 1] - mitte[1])
    zuordnung = FEOperator(g, C, np.array([0, 1, 2]), aktiv=aktiv).dofzuordnung
    am_material = np.zeros(g.ndof // 3, dtype=bool)
    am_material[(zuordnung[aktiv] // 3).ravel()] = True
    wand = np.flatnonzero(am_material & (r < radius + 1.0))
    return g, aktiv, mitte, wand, xyz


class TestPruefung:
    def test_ohne_sperren_ist_es_leer(self):
        k, q = pruefe_sperren(None, 30, np.array([0]))
        assert k.size == 0 and q.shape == (0, 3, 3)

    def test_sortiert(self):
        q = np.stack([np.diag([1.0, 0, 0]), np.diag([0, 0, 1.0])])
        k, qq = pruefe_sperren((np.array([5, 2]), q), 30, np.array([0]))
        assert k.tolist() == [2, 5] and qq[0, 2, 2] == 1.0

    @pytest.mark.parametrize(
        ("q", "muster"),
        [
            (np.diag([2.0, 0, 0])[None], "Projektor"),
            (np.array([[[0.5, 0.5, 0], [0, 0.5, 0], [0, 0, 0]]]), "Projektor"),
            (np.zeros((1, 3, 3)), "keine Richtung"),
            (np.full((1, 3, 3), np.nan), "endlich"),
            (np.eye(3)[None, :2], "3x3"),
        ],
    )
    def test_fehlerhafte_projektoren(self, q, muster):
        with pytest.raises(ValueError, match=muster):
            pruefe_sperren((np.array([1]), q), 30, np.array([0]))

    def test_doppelte_ausserhalb_und_im_lager(self):
        eins = np.diag([1.0, 0, 0])[None]
        with pytest.raises(ValueError, match="zwei"):
            pruefe_sperren((np.array([1, 1]), np.concatenate([eins, eins])), 30, np.array([0]))
        with pytest.raises(ValueError, match="außerhalb"):
            pruefe_sperren((np.array([10]), eins), 30, np.array([0]))
        with pytest.raises(ValueError, match="zugleich in einem Lager"):
            pruefe_sperren((np.array([1]), eins), 30, np.array([4]))


class TestBolzenprojektoren:
    def test_radial_ist_senkrecht_zur_achse(self):
        punkte = np.array([[2.0, 0.0, 5.0], [0.0, -3.0, -1.0]])
        q = bolzenprojektoren(punkte, np.zeros(3), np.array([0, 0, 2.0]), ("radial",), 2.0)
        assert np.allclose(q[0], np.diag([1.0, 0, 0]))
        assert np.allclose(q[1], np.diag([0, 1.0, 0]))

    def test_alle_drei_richtungen_sind_die_volle_sperre(self):
        punkte = np.random.default_rng(0).normal(size=(5, 3)) + 3.0
        q = bolzenprojektoren(
            punkte, np.ones(3), np.array([1.0, 2.0, -0.5]), ("radial", "axial", "tangential"), 1.0
        )
        assert np.allclose(q, np.eye(3))

    def test_radial_und_axial_lassen_die_drehung_um_die_achse_frei(self):
        rng = np.random.default_rng(1)
        achse = np.array([0.3, -0.2, 1.0])
        achse /= np.linalg.norm(achse)
        mitte = np.array([1.0, 2.0, 3.0])
        punkte = rng.normal(size=(20, 3)) * 4.0 + mitte
        drehung = np.cross(achse, punkte - mitte)  # Starrkörperdrehung um die Achse
        for richtungen in (("radial",), ("radial", "axial")):
            q = bolzenprojektoren(punkte, mitte, achse, richtungen, 1.0)
            assert np.abs(np.einsum("mij,mj->mi", q, drehung)).max() < 1e-12
        q = bolzenprojektoren(punkte, mitte, achse, ("radial",), 1.0)
        schub = np.broadcast_to(achse, punkte.shape)
        assert np.abs(np.einsum("mij,mj->mi", q, schub)).max() < 1e-12

    @pytest.mark.parametrize("richtungen", [(), ("radial", "radial"), ("quer",)])
    def test_unbrauchbare_richtungen(self, richtungen):
        with pytest.raises(ValueError, match="Richtungen"):
            bolzenprojektoren(np.ones((1, 3)), np.zeros(3), Z, richtungen, 1.0)

    def test_knoten_auf_der_achse(self):
        with pytest.raises(ValueError, match="auf der Achse"):
            bolzenprojektoren(np.array([[0.0, 0.0, 4.0]]), np.zeros(3), Z, ("radial",), 1.0)


class TestOperator:
    def test_achsparallele_sperren_sind_gesperrte_freiheitsgrade(self):
        """Q = e_x e_x^T + e_z e_z^T an einer Fläche: dieselbe Aufgabe wie Lager in x und z dort.

        Die Matrix ist gleich bis auf die Diagonale der gesperrten Freiheitsgrade (dort steht B
        statt b, `sperrdiagonale`); die Lösung ist gleich.
        """
        g = Gitter(5, 4, 3, h_mm=1.0)
        links = g.freiheitsgrade(_flaeche(g, 0))
        knoten = _flaeche(g, g.nelx)
        gesperrt = np.concatenate([3 * knoten, 3 * knoten + 2])
        fest = FEOperator(g, C, np.concatenate([links, gesperrt]))
        schraeg = FEOperator(g, C, links, schraeg=(knoten, _achsprojektoren(knoten, (0, 2))))
        s = np.linspace(0.1, 1.0, g.nel)
        diff = (fest.zusammenbauen(s) - schraeg.zusammenbauen(s)).tocoo()
        gross = np.abs(diff.data) > 1e-12 * float(np.max(fest.elementmatrix))
        assert np.all(diff.row[gross] == diff.col[gross])
        assert set(diff.row[gross].tolist()) <= set(gesperrt.tolist())
        f = np.zeros(g.ndof)
        f[3 * knoten + 1] = -2.0
        u_fest = fest.loese(s, f, verfahren="direkt")
        u_schraeg = schraeg.loese(s, f, verfahren="direkt")
        assert np.allclose(u_fest, u_schraeg, rtol=1e-10, atol=1e-14)

    def test_matrixfrei_gleich_csr(self):
        pytest.importorskip("numba")
        g, aktiv, mitte, wand, xyz = _lochplatte()
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial",), 3.5)
        op = FEOperator(g, C, g.freiheitsgrade(_flaeche(g, 0)), schraeg=(wand, q), aktiv=aktiv)
        s = simp_skalierung(np.random.default_rng(2).uniform(0.2, 1.0, g.nel))
        x = np.random.default_rng(3).normal(size=g.ndof)
        k = op.zusammenbauen(s)
        mf = op.zusammenbauen_matrixfrei(s)
        vorher = x.copy()
        assert np.abs(mf @ x - k @ x).max() < 1e-10 * np.abs(k @ x).max()
        # Π x entsteht an Ort und Stelle; danach ist x wieder bitgleich das alte
        assert np.array_equal(x, vorher)
        nur_lesen = x.copy()
        nur_lesen.flags.writeable = False
        assert np.array_equal(mf @ nur_lesen, mf @ x)
        assert np.allclose(mf.diagonal(), k.diagonal(), rtol=1e-12, atol=0.0)
        assert abs(k - k.T).max() < 1e-10 * abs(k).max()

    def test_knotenbloecke_sind_die_diagonalbloecke(self):
        g, aktiv, _, wand, _ = _lochplatte(n=8, dicke=2, radius=1.6)
        op = FEOperator(g, C, g.freiheitsgrade(_flaeche(g, 0)), aktiv=aktiv)
        s = np.where(aktiv, np.linspace(0.2, 1.0, g.nel), 0.0)
        k = op.zusammenbauen_ohne_lager(np.where(aktiv, s, 1.0)).toarray()
        b = knotenbloecke(g.abmessungen, op.elementmatrix, s, wand)
        for i, n in enumerate(wand):
            assert np.allclose(b[i], k[3 * n : 3 * n + 3, 3 * n : 3 * n + 3], rtol=1e-12)

    def test_mehrgitter_und_direkt_loesen_dasselbe_nur_am_bolzen(self):
        """Radial + axial an der Bohrung, tangential an einer Kante gehalten."""
        g, aktiv, mitte, wand, xyz = _lochplatte(n=20, dicke=4, radius=4.0)
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial", "axial"), 4.0)
        # Gegen die Drehung um die Achse: y gesperrt an einem Knoten der Kante x = nelx
        kante = np.array([int(g.knotennummer(g.nelx, g.nely // 2, 0))])
        op = FEOperator(g, C, 3 * kante + 1, schraeg=(wand, q), aktiv=aktiv)
        s = simp_skalierung(np.clip(np.random.default_rng(4).uniform(0, 1, g.nel), 0.1, 1.0))
        f = np.zeros(g.ndof)
        last = _flaeche(g, 0)
        f[3 * last + 1] = -20.0 / last.size
        f[3 * last] = 5.0 / last.size
        k = op.zusammenbauen(s)
        u_direkt = op.faktorisieren(k, "direkt").solve(f)
        loeser = op.faktorisieren(
            op.matrix_zum_loesen(s, "mehrgitter"), "mehrgitter", 1e-10, skalierung=s
        )
        u_mg = loeser.solve(f)
        assert np.linalg.norm(u_mg - u_direkt) < 1e-7 * np.linalg.norm(u_direkt)
        # Die gesperrten Anteile der Lösung sind null.
        assert (
            np.abs(gesperrter_anteil(u_direkt, op.schraeg)).max() < 1e-12 * np.abs(u_direkt).max()
        )
        # Gleichgewicht: Der Rest K u - f ist überall null außer am Lager und in den gesperrten
        # Richtungen der Bolzenknoten (dort ist er die Kraft des Bolzens).
        r = op.reaktionskraefte(s, u_direkt) - f
        frei = projiziere(r, op.schraeg)
        frei[3 * kante + 1] = 0.0
        assert np.abs(frei).max() < 1e-8 * np.abs(f).max()
        assert np.abs(gesperrter_anteil(r, op.schraeg)).max() > 1e-3 * np.abs(f).max()

    def test_ohne_lager_nur_mit_schraegen_sperren_genuegt_die_pruefung(self):
        g, aktiv, mitte, wand, xyz = _lochplatte(n=10, dicke=2, radius=2.2)
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial", "axial", "tangential"), 2.2)
        op = FEOperator(g, C, np.array([], dtype=np.int64), schraeg=(wand, q), aktiv=aktiv)
        f = np.zeros(g.ndof)
        f[3 * _flaeche(g, g.nelx) + 1] = -1.0
        u = op.loese(np.ones(g.nel), f, verfahren="direkt")
        fest = FEOperator(g, C, g.freiheitsgrade(wand), aktiv=aktiv)
        assert np.allclose(u, fest.loese(np.ones(g.nel), f, verfahren="direkt"), atol=1e-12)

    def test_kraft_in_gesperrter_richtung_wird_abgewiesen(self):
        g, aktiv, mitte, wand, xyz = _lochplatte(n=10, dicke=2, radius=2.2)
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial",), 2.2)
        op = FEOperator(g, C, g.freiheitsgrade(_flaeche(g, 0)), schraeg=(wand, q), aktiv=aktiv)
        f = np.zeros(g.ndof)
        radial = xyz[wand[0]] - mitte
        radial[2] = 0.0
        f[3 * wand[0] : 3 * wand[0] + 3] = radial
        with pytest.raises(ValueError, match="Bolzenlager in gesperrter Richtung"):
            op.loese(np.ones(g.nel), f, verfahren="direkt")
        f[3 * wand[0] : 3 * wand[0] + 3] = Z  # axial ist frei
        op.loese(np.ones(g.nel), f, verfahren="direkt")

    def test_gradient_gegen_finite_differenzen(self):
        g, aktiv, mitte, wand, xyz = _lochplatte(n=10, dicke=2, radius=2.2)
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial",), 2.2)
        op = FEOperator(g, C, g.freiheitsgrade(_flaeche(g, 0)), schraeg=(wand, q), aktiv=aktiv)
        f = np.zeros(g.ndof)
        f[3 * int(g.knotennummer(g.nelx, 3, 1)) + 1] = -40.0
        rng = np.random.default_rng(5)
        rho = rng.uniform(0.3, 0.9, g.nel)
        _, dc = nachgiebigkeit_und_ableitung(op, rho, [f], verfahren="direkt")
        for e in rng.choice(np.flatnonzero(aktiv), 6, replace=False):
            h = 1e-4
            rp, rm = rho.copy(), rho.copy()
            rp[e] += h
            rm[e] -= h
            cp, _ = nachgiebigkeit_und_ableitung(op, rp, [f], verfahren="direkt")
            cm, _ = nachgiebigkeit_und_ableitung(op, rm, [f], verfahren="direkt")
            assert dc[e] == pytest.approx(
                (cp - cm) / (2 * h), rel=1e-4, abs=1e-6 * np.abs(dc).max()
            )

    def test_sperre_projiziert_und_nullt(self):
        g, aktiv, mitte, wand, xyz = _lochplatte(n=8, dicke=2, radius=1.6)
        q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial",), 1.6)
        unten = g.freiheitsgrade(_flaeche(g, 0))
        op = FEOperator(g, C, unten, schraeg=(wand, q), aktiv=aktiv)
        v = np.random.default_rng(6).normal(size=g.ndof)
        w = op.sperre(v)
        assert np.all(w[unten] == 0.0)
        assert np.abs(gesperrter_anteil(w, op.schraeg)).max() < 1e-14
        assert np.array_equal(
            np.delete(w, np.concatenate([unten, 3 * wand, 3 * wand + 1])),
            np.delete(v, np.concatenate([unten, 3 * wand, 3 * wand + 1])),
        )

    def test_vorlage_nur_bei_gleichen_sperren(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        knoten = _flaeche(g, g.nelx)
        sperren = (knoten, _achsprojektoren(knoten, (1,)))
        unten = g.freiheitsgrade(_flaeche(g, 0))
        op = FEOperator(g, C, unten, schraeg=sperren)
        assert op.passt_zu(g, unten, None, None, sperren)
        assert not op.passt_zu(g, unten, None, None, None)
        anders = (knoten, _achsprojektoren(knoten, (2,)))
        assert not op.passt_zu(g, unten, None, None, anders)
        assert erzeuge_operator(g, C, unten, vorlage=op, schraeg=anders).schraeg[1][0, 2, 2] == 1.0


class TestHilfen:
    def test_vereinige_ist_der_projektor_auf_die_summe(self):
        from voxwerk.fem.schraeg import vereinige

        a = np.diag([1.0, 0.0, 0.0])[None]
        b = np.full((1, 3, 3), 0.5) * np.array([[1, 1, 0], [1, 1, 0], [0, 0, 0]])[None]
        q = vereinige(a, b)[0]
        assert np.allclose(q, np.diag([1.0, 1.0, 0.0]))
        assert np.allclose(vereinige(a, a)[0], a[0])

    def test_starrkoerper_frei_und_gehalten(self):
        from voxwerk.fem.schraeg import freie_starrkoerperbewegung

        g = Gitter(6, 6, 2, h_mm=1.0)
        xyz = g.knotenkoordinaten()
        links = _flaeche(g, 0)
        assert freie_starrkoerperbewegung(xyz, g.freiheitsgrade(links), _leer()) is None
        # Nur x an der linken Fläche: y, z und die Drehung um x sind frei
        frei = freie_starrkoerperbewegung(xyz, 3 * links, _leer())
        assert frei is not None and abs(frei[0]) < 1e-9
        # Bohrung radial + axial allein: die Drehung um die Achse ist frei
        _, aktiv, mitte, wand, xyz2 = _lochplatte(n=12, dicke=2, radius=2.5)
        q = bolzenprojektoren(xyz2[wand], mitte, Z, ("radial", "axial"), 2.5)
        frei = freie_starrkoerperbewegung(xyz2, np.array([], dtype=np.int64), (wand, q))
        assert frei is not None
        assert abs(abs(frei[5]) - 1.0) < 1e-6  # Drehung um z
        q3 = bolzenprojektoren(xyz2[wand], mitte, Z, ("radial", "axial", "tangential"), 2.5)
        assert freie_starrkoerperbewegung(xyz2, np.array([], dtype=np.int64), (wand, q3)) is None


def _leer():
    from voxwerk.fem.schraeg import keine_sperren

    return keine_sperren()


class TestTetraeder:
    """Dieselbe Sperre am Tetraedernetz des Nachweises: gedreht statt projiziert."""

    @staticmethod
    def _netz():
        pytest.importorskip("skfem")
        from voxwerk.validation.tetraeder_fe import baue_basis, doflagen, quadernetz

        knoten, tets = quadernetz((6.0, 3.0, 2.0), (6, 3, 2))
        basis = baue_basis(knoten, tets, ordnung=2)
        return basis, doflagen(basis)[::3]

    def test_drehung_ist_orthogonal_und_sperrt_den_rang(self):
        from voxwerk.validation.tetraeder_fe import drehung_der_sperren

        punkte = np.array([0, 2])
        q = np.stack(
            [
                bolzenprojektoren(np.array([[1.0, 1.0, 0.0]]), np.zeros(3), Z, ("radial",), 1.0)[0],
                np.eye(3),
            ]
        )
        t, gesperrt = drehung_der_sperren(12, (punkte, q))
        tt = (t.T @ t).toarray()
        assert np.allclose(tt, np.eye(12))
        assert gesperrt.tolist() == [0, 6, 7, 8]
        # Die erste gedrehte Richtung des Punktes 0 ist die radiale
        assert np.allclose(np.abs(t.toarray()[0:3, 0]), np.array([1, 1, 0]) / np.sqrt(2))

    def test_achsparallel_wie_gesperrt_und_schraeg_voll_wie_fest(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder

        basis, xyz = self._netz()
        links = np.flatnonzero(xyz[:, 0] < 1e-9)
        rechts = np.flatnonzero(xyz[:, 0] > 6.0 - 1e-9)
        f = np.zeros(basis.N)
        f[3 * rechts + 1] = -1.0
        fest = loese_tetraeder(basis, C, (3 * links[:, None] + np.arange(3)).ravel(), f, "superlu")
        voll = np.broadcast_to(np.eye(3), (links.size, 3, 3))
        schraeg = loese_tetraeder(
            basis, C, np.array([], dtype=np.int64), f, "superlu", schraeg=(links, voll)
        )
        assert np.allclose(schraeg.verschiebung, fest.verschiebung, rtol=1e-9, atol=1e-14)
        # Nur x und z gesperrt (y hält ein fester Punkt): als Sperre wie als Lager
        erster, andere = links[:1], links[1:]
        fest_erster = (3 * erster[:, None] + np.arange(3)).ravel()
        als_sperre = loese_tetraeder(
            basis, C, fest_erster, f, "superlu", schraeg=(andere, _achsprojektoren(andere, (0, 2)))
        )
        als_lager = loese_tetraeder(
            basis, C, np.concatenate([fest_erster, 3 * andere, 3 * andere + 2]), f, "superlu"
        )
        assert np.allclose(als_sperre.verschiebung, als_lager.verschiebung, rtol=1e-9, atol=1e-14)

    def test_radial_am_netz_gleich_am_iterativen_loeser(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder

        basis, xyz = self._netz()
        links = np.flatnonzero(xyz[:, 0] < 1e-9)
        rechts = np.flatnonzero(xyz[:, 0] > 6.0 - 1e-9)
        mitte = np.array([-5.0, 1.5, 1.0])  # gedachte Achse in z links vom Block
        q = bolzenprojektoren(xyz[links], mitte, Z, ("radial", "axial"), 5.0)
        unten = np.flatnonzero((xyz[:, 0] > 6.0 - 1e-9) & (xyz[:, 1] < 1e-9))
        f = np.zeros(basis.N)
        f[3 * rechts + 1] = -1.0
        gesperrt = 3 * unten + 1
        direkt = loese_tetraeder(basis, C, gesperrt, f, "superlu", schraeg=(links, q))
        iterativ = loese_tetraeder(basis, C, gesperrt, f, "iterativ", schraeg=(links, q))
        assert np.allclose(iterativ.verschiebung, direkt.verschiebung, rtol=1e-5, atol=1e-9)
        # Die gesperrten Anteile der Lösung sind null
        u = direkt.verschiebung.reshape(-1, 3)[links]
        assert np.abs(np.einsum("mij,mj->mi", q, u)).max() < 1e-12
