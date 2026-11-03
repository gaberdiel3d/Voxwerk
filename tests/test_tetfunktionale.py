"""Die Optimierung mit Entwurf auf Voxeln und FE auf Tetraedern.

Versuchszweig `versuch/tetraeder`, Variante B. Geprüft wird, was die
Variante von der Voxelfassung unterscheidet -- die ganze Kette vom
Entwurfsvektor bis zur Nachgiebigkeit, mit Gradiententest:

    x -> Dichtefilter -> Projektion -> Überhangfilter -> Zonenmaske
      -> Abbildung auf Stützpunkte -> SIMP -> Mittel -> FE -> c
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.optimize.lauf import baue_entwurfskette
from strukturoptimierer.optimize.tetfunktionale import TetFunktionale, baue_tetfunktionale
from strukturoptimierer.validation.tetraeder_fe import baue_basis, doflagen
from tests.test_warmstart_fortsetzen import _kragarm


def _fall(nelx=8, nely=4, nelz=4, ordnung=2):
    """Dieselbe Box als Voxelaufgabe und als Tetraedernetz."""
    from skfem import MeshTet

    aufgabe = _kragarm(nelx=nelx, nely=nely, nelz=nelz)
    netz = MeshTet.init_tensor(
        np.linspace(0.0, nelx, nelx + 1),
        np.linspace(0.0, nely, nely + 1),
        np.linspace(0.0, nelz, nelz + 1),
    )
    knoten, tet = netz.p.T.copy(), netz.t.T.copy()
    orte = doflagen(baue_basis(knoten, tet, ordnung))
    gesperrt = np.flatnonzero(orte[:, 0] <= 1e-9)
    kraft = np.zeros(len(orte))
    angriff = np.flatnonzero(
        (orte[:, 0] >= nelx - 1e-9) & (orte[:, 1] <= 1e-9) & (np.arange(len(orte)) % 3 == 1)
    )
    kraft[angriff] = -100.0 / angriff.size
    kette = baue_entwurfskette(aufgabe)
    f = baue_tetfunktionale(aufgabe, kette, knoten, tet, gesperrt, {1: kraft}, ordnung=ordnung)
    return aufgabe, f


@pytest.fixture(scope="module")
def fall():
    return _fall()


class TestAufbau:
    def test_es_ist_eine_funktionale(self, fall):
        from strukturoptimierer.optimize.funktionale import Funktionale

        assert isinstance(fall[1], TetFunktionale)
        assert isinstance(fall[1], Funktionale)

    def test_die_entwurfsvariablen_bleiben_auf_dem_voxelgitter(self, fall):
        aufgabe, f = fall
        assert f.n_aktiv == aufgabe.zonen.n_aktiv

    def test_die_lasten_stehen_auf_den_tetraederdofs(self, fall):
        _, f = fall
        assert f.lastfaelle[0].kraft_N.shape == (f.tetoperator.ndof,)

    def test_fehlende_last_wird_gemeldet(self):
        from skfem import MeshTet

        aufgabe = _kragarm(nelx=4, nely=2, nelz=2)
        netz = MeshTet.init_tensor(np.linspace(0, 4, 5), np.linspace(0, 2, 3), np.linspace(0, 2, 3))
        with pytest.raises(ValueError, match="Lastfall 1"):
            baue_tetfunktionale(
                aufgabe,
                baue_entwurfskette(aufgabe),
                netz.p.T.copy(),
                netz.t.T.copy(),
                np.array([0, 1, 2]),
                {},
            )


class TestDerLoeserBleibtAmg:
    def test_ueber_der_grenze_rechnet_der_tetraederpfad_mit_amg(self):
        """Der Mehrgitter-Standard gilt nur für das Voxelgitter.

        Das Tetraedernetz hat kein geschachteltes Gitter; es behält seinen
        eigenen AMG-Vorkonditionierer, auch oberhalb der Lösergrenze.
        """
        from strukturoptimierer.fem.loeser import GRENZE_DIREKT_NDOF  # noqa: PLC0415

        _, f = _fall(nelx=12, nely=6, nelz=6)
        assert f.tetoperator.ndof >= GRENZE_DIREKT_NDOF
        assert f.verfahren == "automatisch"
        w = f.auswerten(np.full(f.n_aktiv, 0.5), strafexponent=3.0)
        assert [(e.art, e.verfahren, e.rueckfall) for e in w.loesungen] == [
            ("zustand", "amg", None)
        ]
        assert f._vorkonditionierer is None


class TestDieAuswertung:
    def test_liefert_alle_werte(self, fall):
        _, f = fall
        x = np.full(f.n_aktiv, 0.5)
        w = f.auswerten(x, strafexponent=3.0)
        assert w.nachgiebigkeit > 0.0
        assert w.d_nachgiebigkeit.shape == (f.n_aktiv,)
        assert w.d_volumenanteil.shape == (f.n_aktiv,)

    def test_mehr_material_macht_steifer(self, fall):
        _, f = fall
        weich = f.auswerten(np.full(f.n_aktiv, 0.4), strafexponent=3.0).nachgiebigkeit
        steif = f.auswerten(np.full(f.n_aktiv, 0.9), strafexponent=3.0).nachgiebigkeit
        assert steif < weich

    def test_mehr_material_macht_nie_weicher(self, fall):
        """Die Ableitung der Nachgiebigkeit nach der Dichte ist nirgends positiv."""
        _, f = fall
        rng = np.random.default_rng(0)
        w = f.auswerten(rng.uniform(0.3, 0.9, f.n_aktiv), strafexponent=3.0)
        # Über die Kette gerechnet kann ein einzelner Eintrag das Vorzeichen
        # wechseln (der Filter verteilt), die Summe nicht.
        assert w.d_nachgiebigkeit.sum() < 0.0


class TestDerGradientDerGanzenKette:
    def test_differenzenquotient(self, fall):
        _, f = fall
        rng = np.random.default_rng(1)
        x = rng.uniform(0.3, 0.8, f.n_aktiv)
        analytisch = f.auswerten(x, strafexponent=3.0, nachfuehren=False).d_nachgiebigkeit

        def c(y):
            return f.auswerten(y, strafexponent=3.0, nachfuehren=False).nachgiebigkeit

        for i in rng.choice(f.n_aktiv, 6, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            numerisch = (c(vor) - c(zurueck)) / 2e-6
            assert numerisch == pytest.approx(analytisch[i], rel=2e-4, abs=1e-8), (
                f"Variable {i}: analytisch {analytisch[i]:.6e}, numerisch {numerisch:.6e}"
            )

    def test_auch_mit_leeren_und_festen_zonen(self):
        """Die Zonen laufen durch Maske und Abbildung -- hier eigens geprüft."""
        from dataclasses import replace

        from skfem import MeshTet

        aufgabe = _kragarm(nelx=8, nely=4, nelz=4)
        nel = aufgabe.gitter.nel
        leer = np.zeros(nel, dtype=bool)
        fest = np.zeros(nel, dtype=bool)
        leer[nel - 20 : nel - 10] = True
        fest[3:8] = True
        from strukturoptimierer.core.problem import Zonen

        aufgabe = replace(aufgabe, zonen=Zonen(aktiv=~(leer | fest), fest=fest, leer=leer))
        netz = MeshTet.init_tensor(np.linspace(0, 8, 9), np.linspace(0, 4, 5), np.linspace(0, 4, 5))
        knoten, tet = netz.p.T.copy(), netz.t.T.copy()
        orte = doflagen(baue_basis(knoten, tet, 2))
        gesperrt = np.flatnonzero(orte[:, 0] <= 1e-9)
        kraft = np.zeros(len(orte))
        kraft[np.flatnonzero((orte[:, 0] >= 8 - 1e-9) & (np.arange(len(orte)) % 3 == 1))] = -1.0
        f = baue_tetfunktionale(
            aufgabe, baue_entwurfskette(aufgabe), knoten, tet, gesperrt, {1: kraft}
        )

        rng = np.random.default_rng(2)
        x = rng.uniform(0.3, 0.8, f.n_aktiv)
        analytisch = f.auswerten(x, strafexponent=3.0, nachfuehren=False).d_nachgiebigkeit
        for i in rng.choice(f.n_aktiv, 5, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            numerisch = (
                f.auswerten(vor, 3.0, nachfuehren=False).nachgiebigkeit
                - f.auswerten(zurueck, 3.0, nachfuehren=False).nachgiebigkeit
            ) / 2e-6
            assert numerisch == pytest.approx(analytisch[i], rel=2e-4, abs=1e-8)


class TestDieSchleifeLaeuft:
    def test_ein_kurzer_lauf_senkt_die_nachgiebigkeit(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.schleife import optimiere

        aufgabe, f = _fall()
        ergebnis = optimiere(
            f,
            ziel_volumenanteil=aufgabe.ziel.verbleibender_anteil,
            konstanten=Konstanten(max_iterationen=8),
        )
        zeilen = ergebnis.protokoll
        assert zeilen[-1].nachgiebigkeit < zeilen[0].nachgiebigkeit
        assert abs(zeilen[-1].volumenanteil - aufgabe.ziel.verbleibender_anteil) < 0.05
