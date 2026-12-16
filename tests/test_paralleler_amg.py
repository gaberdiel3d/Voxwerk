# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der parallele V-Zyklus des Netznachweises (`fem.loeser.ParallelerAmgLoeser`, 26.11.2026).

Anlass: Am Wandwinkel2 (1,13 Mio. freie Freiheitsgrade) kostete das CG mit pyamg 1,14 s je
Schritt, weil Gauss-Seidel und CG dort auf einem Kern laufen. Der neue Loeser behaelt die
pyamg-Hierarchie (gleicher Aufbau, gleicher Keim), glaettet das feinste Niveau aber mit einem
Jacobi-Polynom (Tschebyschow) ueber das parallele Matrixprodukt. Geprueft wird hier, dass er
dasselbe Gleichgewicht loest, symmetrisch vorkonditioniert (sonst waere CG nicht definiert) und
ein Verfehlen der Toleranz meldet statt eine schlechte Loesung zurueckzugeben.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

pytest.importorskip("pyamg")

from voxwerk.fem.loeser import AmgLoeser, ParallelerAmgLoeser  # noqa: E402
from voxwerk.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    doflagen,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder_mehrere,
    quadernetz,
    steifigkeitsmatrix,
    tet_starrkoerpermoden,
)

_PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)


def _kragarm():
    """Ein P2-Kragarm 40 x 10 x 10 mm, links eingespannt, rechts Querlast."""
    knoten, tets = quadernetz((40.0, 10.0, 10.0), (8, 2, 2))
    basis = baue_basis(knoten, tets, ordnung=2)
    punkte = doflagen(basis)
    gesperrt = freiheitsgrade_in(basis, punkte[:, 0] < 1e-9)
    kraft = flaechenlast(basis, lambda x: x[0] > 40.0 - 1e-9, [0.0, 0.0, -1.0])
    c = steifigkeit(_PLA)
    k = steifigkeitsmatrix(basis, c)
    frei = np.setdiff1d(np.arange(basis.N), gesperrt)
    a = k[frei][:, frei].tocsr()
    moden = np.ascontiguousarray(tet_starrkoerpermoden(basis)[frei])
    return basis, c, gesperrt, kraft, a, moden, kraft[frei]


class TestLoesung:
    def test_loest_dasselbe_gleichgewicht_wie_der_direkte_loeser(self) -> None:
        _, _, _, _, a, moden, f = _kragarm()
        loeser = ParallelerAmgLoeser(a, moden, toleranz=1e-10, maxit=500)
        u = loeser.solve(f)
        u_direkt = spsolve(a.tocsc(), f)
        assert np.linalg.norm(u - u_direkt) / np.linalg.norm(u_direkt) < 1e-8
        assert loeser.residuum is not None and loeser.residuum <= 1e-10
        assert loeser.iterationen is not None and loeser.iterationen > 0

    def test_hat_mehrere_niveaus(self) -> None:
        """Sonst prueft der Kragarm den Weg ueber die groeberen Niveaus gar nicht."""
        _, _, _, _, a, moden, _ = _kragarm()
        assert ParallelerAmgLoeser(a, moden).niveaus >= 2

    def test_braucht_nicht_wesentlich_mehr_schritte_als_pyamg(self) -> None:
        """Gemessen am Wandwinkel2: 182 statt 171 Schritte; hier dieselbe Groessenordnung."""
        _, _, _, _, a, moden, f = _kragarm()
        parallel = ParallelerAmgLoeser(a, moden, toleranz=1e-8, maxit=500)
        parallel.solve(f)
        seriell = AmgLoeser(a, moden, toleranz=1e-8, maxit=500)
        seriell.solve(f)
        assert parallel.iterationen <= 2 * seriell.iterationen

    def test_eine_einzige_stufe_wird_ebenfalls_geloest(self) -> None:
        """Ist die Matrix kleiner als die Grobstufe von pyamg, gibt es kein feineres Niveau."""
        n = 8
        a = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n), format="csr")
        loeser = ParallelerAmgLoeser(a, np.ones((n, 1)), toleranz=1e-10, maxit=50)
        assert loeser.niveaus == 1
        u = loeser.solve(np.ones(n))
        assert np.linalg.norm(a @ u - np.ones(n)) <= 1e-9 * np.sqrt(n)


class TestSymmetrie:
    def test_der_vorkonditionierer_ist_symmetrisch(self) -> None:
        """v^T M w = w^T M v; ein unsymmetrischer Vorkonditionierer machte CG ungueltig."""
        _, _, _, _, a, moden, _ = _kragarm()
        loeser = ParallelerAmgLoeser(a, moden)
        rng = np.random.default_rng(3)
        v, w = rng.standard_normal(a.shape[0]), rng.standard_normal(a.shape[0])
        links = float(v @ loeser.vorkonditioniere(w))
        rechts = float(w @ loeser.vorkonditioniere(v))
        assert abs(links - rechts) <= 1e-10 * max(abs(links), abs(rechts))

    def test_der_vorkonditionierer_ist_positiv(self) -> None:
        _, _, _, _, a, moden, _ = _kragarm()
        loeser = ParallelerAmgLoeser(a, moden)
        rng = np.random.default_rng(4)
        for _ in range(5):
            v = rng.standard_normal(a.shape[0])
            assert float(v @ loeser.vorkonditioniere(v)) > 0.0


class TestFehler:
    def test_zu_wenige_schritte_ergeben_einen_fehler(self) -> None:
        _, _, _, _, a, moden, f = _kragarm()
        loeser = ParallelerAmgLoeser(a, moden, toleranz=1e-12, maxit=1)
        with pytest.raises(RuntimeError, match="Residuum"):
            loeser.solve(f)
        assert loeser.iterationen is not None and loeser.residuum is not None

    def test_es_entscheidet_das_echte_residuum_nicht_die_schrittgrenze(self, monkeypatch) -> None:
        """Wie beim `AmgLoeser`: Angenommen wird, was höchstens `RESIDUUM_FAKTOR` mal die Toleranz
        verfehlt, auch wenn CG an der Schrittgrenze endet.

        Gemessen am Fontblock (26.11.2026, 0,65 mm): 500 Schritte, echtes Residuum 2,1e-8 bei
        Toleranz 1e-8 (Grenze 1e-7). Der parallele Löser verlangte zusätzlich „konvergiert“ und
        verwarf die brauchbare Lösung; der Nachweis fiel aus.
        """
        from voxwerk.fem import mehrgitter

        _, _, _, _, a, moden, f = _kragarm()
        genau = spsolve(a.tocsc(), f)
        monkeypatch.setattr(
            mehrgitter, "pcg", lambda *args, **kwargs: (genau.copy(), 500, "Schrittgrenze")
        )
        loeser = ParallelerAmgLoeser(a, moden, toleranz=1e-8, maxit=500)
        u = loeser.solve(f)
        assert np.allclose(u, genau)
        assert loeser.iterationen == 500

    def test_an_der_schrittgrenze_mit_zu_grossem_residuum_bleibt_es_ein_fehler(
        self, monkeypatch
    ) -> None:
        from voxwerk.fem import mehrgitter

        _, _, _, _, a, moden, f = _kragarm()
        schlecht = 0.9 * spsolve(a.tocsc(), f)
        monkeypatch.setattr(
            mehrgitter, "pcg", lambda *args, **kwargs: (schlecht.copy(), 500, "Schrittgrenze")
        )
        loeser = ParallelerAmgLoeser(a, moden, toleranz=1e-8, maxit=500)
        with pytest.raises(RuntimeError, match="Schrittgrenze"):
            loeser.solve(f)

    def test_falsche_moden_werden_abgelehnt(self) -> None:
        _, _, _, _, a, moden, _ = _kragarm()
        with pytest.raises(ValueError, match="Starrkörpermoden"):
            ParallelerAmgLoeser(a, moden[:-1])

    def test_falsche_toleranz_wird_abgelehnt(self) -> None:
        _, _, _, _, a, moden, _ = _kragarm()
        with pytest.raises(ValueError, match="Toleranz"):
            ParallelerAmgLoeser(a, moden, toleranz=0.0)


class TestImNachweis:
    def test_der_iterative_nachweis_stimmt_mit_superlu_ueberein(self) -> None:
        basis, c, gesperrt, kraft, *_ = _kragarm()
        (iterativ,) = loese_tetraeder_mehrere(basis, c, gesperrt, [kraft], loeser="iterativ")
        (direkt,) = loese_tetraeder_mehrere(basis, c, gesperrt, [kraft], loeser="superlu")
        fehler = np.linalg.norm(iterativ.verschiebung - direkt.verschiebung)
        assert fehler / np.linalg.norm(direkt.verschiebung) < 1e-6
        assert iterativ.iterationen is not None and iterativ.iterationen > 0

    def test_der_nachweis_nutzt_den_parallelen_loeser(self, monkeypatch) -> None:
        import voxwerk.fem.loeser as loeser_modul

        gebaut: list[str] = []
        echt = loeser_modul.ParallelerAmgLoeser

        class Zaehler(echt):  # type: ignore[misc, valid-type]
            def __init__(self, *args, **kwargs) -> None:
                gebaut.append("parallel")
                super().__init__(*args, **kwargs)

        monkeypatch.setattr(loeser_modul, "ParallelerAmgLoeser", Zaehler)
        basis, c, gesperrt, kraft, *_ = _kragarm()
        loese_tetraeder_mehrere(basis, c, gesperrt, [kraft], loeser="iterativ")
        assert gebaut == ["parallel"]


class TestSchrittgrenze:
    def test_die_schrittgrenze_laesst_dem_gemessenen_reichlich_platz(self) -> None:
        """Gemessen am Fontblock (26.11.2026, 0,65 mm, 140.671 Tetraeder): CG fällt stetig, eine
        Größenordnung je rund 100 Schritte, und erreicht 1e-8 nach 676 Schritten (104 s). Nach 500
        stand es bei 5e-7 und damit über der Abnahmegrenze; der Nachweis fiel aus. Muster der
        Grenze wie bisher: rund das Dreifache des größten gemessenen Werts; geprüft wird das
        Doppelte."""
        from voxwerk.validation.tetraeder_fe import ITERATIV_MAXIT

        assert ITERATIV_MAXIT >= 2 * 676


class TestKandidaten:
    """Die Starrkoerpermoden gehen im Nachweis ohne Gauss-Seidel-Nachglaettung ein (16.12.2026).

    Gemessen am U-Halter (2,0 Mio. freie Freiheitsgrade): Aufbau 50,0 -> 34,3 s, CG-Schritte
    149 -> 149, Loesung um 6e-10 anders (Toleranz 1e-8). Der einkernige `AmgLoeser` der
    Voxel-Grobstufe bleibt bei der Vorgabe von pyamg.
    """

    @staticmethod
    def _mitschreiben(monkeypatch) -> list[dict]:
        import pyamg

        aufrufe: list[dict] = []
        original = pyamg.smoothed_aggregation_solver

        def spion(*args, **kwargs):
            aufrufe.append(kwargs)
            return original(*args, **kwargs)

        monkeypatch.setattr(pyamg, "smoothed_aggregation_solver", spion)
        return aufrufe

    def test_nachweis_ohne_nachglaettung(self, monkeypatch) -> None:
        aufrufe = self._mitschreiben(monkeypatch)
        _, _, _, _, a, moden, _ = _kragarm()
        ParallelerAmgLoeser(a, moden)
        assert len(aufrufe) == 1
        assert aufrufe[0].get("improve_candidates", "fehlt") is None

    def test_voxel_amg_mit_vorgabe(self, monkeypatch) -> None:
        aufrufe = self._mitschreiben(monkeypatch)
        _, _, _, _, a, moden, _ = _kragarm()
        AmgLoeser(a, moden)
        assert len(aufrufe) == 1
        assert "improve_candidates" not in aufrufe[0]


class TestToleranzJeLoesung:
    def test_grobe_toleranz_braucht_weniger_schritte(self) -> None:
        _, _, _, _, a, moden, f = _kragarm()
        loeser = ParallelerAmgLoeser(a, moden, toleranz=1e-10, maxit=500)
        loeser.solve(f, toleranz=1e-4)
        grob = loeser.iterationen
        assert loeser.residuum <= 1e-3
        loeser.solve(f)
        assert loeser.residuum <= 1e-9 and loeser.iterationen > grob

    def test_falsche_toleranz_je_loesung_wird_abgelehnt(self) -> None:
        _, _, _, _, a, moden, f = _kragarm()
        loeser = ParallelerAmgLoeser(a, moden)
        with pytest.raises(ValueError, match="Toleranz"):
            loeser.solve(f, toleranz=0.0)
