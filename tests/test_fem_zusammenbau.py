# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zum schlanken Zusammenbauer (`fem/zusammenbau.py`).

Der Zusammenbauer ersetzt pyMOTOs `AssembleGeneral(..., reuse_sparsity=True)`
im FE-Operator. Er muss **bitgleich** sein: dieselben Felder `indices`,
`indptr`, `datamap` und `bcadd` und dieselbe Matrix bis aufs letzte Bit. Die
Gegenprobe ist pyMOTO selbst, hier im Test aufgerufen.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.fem.hexaeder import elementsteifigkeit
from voxwerk.fem.operator import FEOperator
from voxwerk.fem.zusammenbau import Zusammenbauer, nichtnullmuster
from voxwerk.material import OrthotropeKennwerte, steifigkeit
from voxwerk.pymoto_laden import lade

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
ISOTROP = OrthotropeKennwerte(E1_MPa=1.0, E3_MPa=1.0, nu12=0.3, nu13=0.3, G13_MPa=1.0 / 2.6)

ABMESSUNGEN = [(1, 1, 1), (2, 1, 1), (1, 3, 2), (3, 2, 2), (4, 3, 5), (12, 9, 8)]


def _domain_und_dofs(nx: int, ny: int, nz: int, h: float):
    pym = lade()
    dom = pym.VoxelDomain(nx, ny, nz, unitx=h, unity=h, unitz=h)
    return pym, dom, np.asarray(dom.get_dofconnectivity(3), dtype=np.int64)


def _gleiche_matrix(a, b) -> bool:
    return (
        a.shape == b.shape
        and np.array_equal(a.indptr, b.indptr)
        and np.array_equal(a.indices, b.indices)
        and np.array_equal(a.data, b.data)
    )


@pytest.mark.parametrize("abm", ABMESSUNGEN, ids=lambda a: "x".join(map(str, a)))
@pytest.mark.parametrize("mit_lagern", [True, False], ids=["mit_lagern", "ohne_lager"])
@pytest.mark.parametrize("kennwerte,h", [(PLA, 0.7), (ISOTROP, 1.0)], ids=["orthotrop", "isotrop"])
def test_bitgleich_zu_pymoto(
    abm: tuple[int, int, int], mit_lagern: bool, kennwerte: OrthotropeKennwerte, h: float
) -> None:
    """Alle Felder und die Matrix bei zwei Skalierungen `np.array_equal`."""
    pym, dom, dofs = _domain_und_dofs(*abm, h)
    ke = elementsteifigkeit(steifigkeit(kennwerte), h)
    ndof = 3 * dom.nnodes
    rng = np.random.default_rng(sum(abm))
    lager = (
        np.unique(rng.choice(ndof, size=max(1, ndof // 15), replace=False)) if mit_lagern else None
    )

    original = pym.AssembleGeneral(dom, ke, bc=lager, reuse_sparsity=True)
    neu = Zusammenbauer(abm, dofs, ke, lager)

    assert np.array_equal(neu.muster.indices, original.indices)
    assert np.array_equal(neu.muster.indptr, original.indptr)
    assert np.array_equal(neu.muster.datamap, original.datamap)
    if mit_lagern:
        assert np.array_equal(neu.muster.bcadd, original.bcadd)
        assert neu.bcdiagval == original.bcdiagval
    else:
        assert neu.muster.bcadd is None

    for skalierung in (rng.uniform(1e-9, 1.0, dom.nel), np.full(dom.nel, 1e-9)):
        assert _gleiche_matrix(neu(skalierung), original(skalierung))


def test_lager_am_ersten_und_letzten_freiheitsgrad() -> None:
    """Randfaelle der Lagerliste: der allererste und der allerletzte Freiheitsgrad."""
    pym, dom, dofs = _domain_und_dofs(3, 2, 2, 1.0)
    ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
    lager = np.array([0, 3 * dom.nnodes - 1], dtype=np.int64)
    original = pym.AssembleGeneral(dom, ke, bc=lager, reuse_sparsity=True)
    neu = Zusammenbauer((3, 2, 2), dofs, ke, lager)
    assert np.array_equal(neu.muster.datamap, original.datamap)
    assert np.array_equal(neu.muster.bcadd, original.bcadd)
    s = np.linspace(0.1, 1.0, dom.nel)
    assert _gleiche_matrix(neu(s), original(s))


def test_kleine_bloecke_aendern_nichts() -> None:
    """Die Blockgroesse ist nur eine Speicherfrage, das Ergebnis haengt nicht daran."""
    _pym, dom, dofs = _domain_und_dofs(5, 4, 3, 1.0)
    lager = np.arange(0, 30, dtype=np.int64)
    gross = nichtnullmuster((5, 4, 3), dofs, lager)
    klein = nichtnullmuster((5, 4, 3), dofs, lager, block_elemente=7, block_knoten=11)
    for name in ("indices", "indptr", "datamap", "bcadd"):
        assert np.array_equal(getattr(gross, name), getattr(klein, name))


# --------------------------------------------------------------------------- #
# FE-Operator
# --------------------------------------------------------------------------- #


def _einspannung_links(gitter: Gitter) -> np.ndarray:
    j, k = np.meshgrid(np.arange(gitter.nely + 1), np.arange(gitter.nelz + 1), indexing="ij")
    return gitter.freiheitsgrade(gitter.knotennummer(0, j.ravel(), k.ravel()))


@pytest.mark.parametrize("abm", [(3, 2, 2), (7, 5, 4)])
def test_operator_baut_dieselbe_matrix_wie_pymoto(abm: tuple[int, int, int]) -> None:
    """Regressionsvergleich: Operator mit und ohne Lager gegen pyMOTOs Zusammenbau."""
    gitter = Gitter(*abm, h_mm=0.8)
    c = steifigkeit(PLA)
    lager = _einspannung_links(gitter)
    op = FEOperator(gitter, c, lager)

    pym, dom, _dofs = _domain_und_dofs(*abm, 0.8)
    mit = pym.AssembleGeneral(dom, op.elementmatrix, bc=op.gesperrte_dofs, reuse_sparsity=True)
    ohne = pym.AssembleGeneral(dom, op.elementmatrix, reuse_sparsity=True)

    s = np.random.default_rng(3).uniform(1e-9, 1.0, gitter.nel)
    assert _gleiche_matrix(op.zusammenbauen(s), mit(s))
    assert _gleiche_matrix(op.zusammenbauen_ohne_lager(s), ohne(s))


def test_kein_globaler_eingriff_in_pymoto() -> None:
    """Nach Erzeugen und Benutzen des Operators ist pyMOTO unveraendert."""
    pym = lade()
    vorher = pym.AssembleGeneral
    vorher_init = pym.AssembleGeneral.__init__
    vorher_call = pym.AssembleGeneral.__call__

    gitter = Gitter(3, 2, 2, h_mm=1.0)
    op = FEOperator(gitter, steifigkeit(PLA), _einspannung_links(gitter))
    op.zusammenbauen(np.ones(gitter.nel))
    op.zusammenbauen_ohne_lager(np.ones(gitter.nel))

    assert pym.AssembleGeneral is vorher
    assert pym.AssembleGeneral.__init__ is vorher_init
    assert pym.AssembleGeneral.__call__ is vorher_call
    assert pym.modules.assembly.AssembleGeneral is vorher


# --------------------------------------------------------------------------- #
# Fehlermeldungen
# --------------------------------------------------------------------------- #


def test_leere_lagerliste_wird_abgewiesen() -> None:
    _pym, _dom, dofs = _domain_und_dofs(2, 2, 2, 1.0)
    ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
    with pytest.raises(ValueError, match="mindestens einen gesperrten Freiheitsgrad"):
        Zusammenbauer((2, 2, 2), dofs, ke, np.array([], dtype=np.int64))


def test_operator_meldet_die_leere_lagerliste_weiter() -> None:
    with pytest.raises(ValueError, match="mindestens einen gesperrten Freiheitsgrad"):
        FEOperator(Gitter(2, 2, 2, h_mm=1.0), steifigkeit(PLA), np.array([], dtype=np.int64))


def test_lager_ausserhalb_werden_abgewiesen() -> None:
    _pym, _dom, dofs = _domain_und_dofs(2, 2, 2, 1.0)
    ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
    with pytest.raises(ValueError, match="außerhalb"):
        Zusammenbauer((2, 2, 2), dofs, ke, np.array([81], dtype=np.int64))
    with pytest.raises(ValueError, match="außerhalb"):
        Zusammenbauer((2, 2, 2), dofs, ke, np.array([-1], dtype=np.int64))


def test_doppelte_lager_werden_abgewiesen() -> None:
    """Der Operator uebergibt sie eindeutig und sortiert; anders gerufen ist es ein Fehler."""
    _pym, _dom, dofs = _domain_und_dofs(2, 2, 2, 1.0)
    ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
    with pytest.raises(ValueError, match="aufsteigend"):
        Zusammenbauer((2, 2, 2), dofs, ke, np.array([5, 5], dtype=np.int64))


def test_falsche_elementmatrix_wird_abgewiesen() -> None:
    _pym, _dom, dofs = _domain_und_dofs(2, 2, 2, 1.0)
    with pytest.raises(ValueError, match="Elementmatrix"):
        Zusammenbauer((2, 2, 2), dofs, np.eye(12), None)


def test_falsche_zuordnung_wird_abgewiesen() -> None:
    _pym, _dom, dofs = _domain_und_dofs(2, 2, 2, 1.0)
    ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
    with pytest.raises(ValueError, match="Zuordnung"):
        Zusammenbauer((2, 2, 3), dofs, ke, None)


def test_falsche_skalierung_wird_abgewiesen() -> None:
    _pym, _dom, dofs = _domain_und_dofs(2, 2, 2, 1.0)
    ke = elementsteifigkeit(steifigkeit(PLA), 1.0)
    bauer = Zusammenbauer((2, 2, 2), dofs, ke, None)
    with pytest.raises(ValueError, match="Skalierung"):
        bauer(np.ones(7))
