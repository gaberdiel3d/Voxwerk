# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der schnelle Zusammenbau der Steifigkeit gibt dieselbe Matrix wie scikit-fem (15.11.2026).

Gemessen am 15.11.2026 (141.120 Tetraeder, P2, 4 Punkte, 595.593 Freiheitsgrade): `form.assemble`
58 s, davon
54 s für die Elementmatrizen (`coo_data`) und 4 s für die Umwandlung in die Matrix. Die
Elementmatrizen sind
`K_e = Summe_q w_q |J| B^T C B` und lassen sich je Tetraeder-Block mit einem Matrixprodukt rechnen
statt mit 900
Auswertungen der Bilinearform. Geprüft wird, dass dabei **dieselbe Matrix** herauskommt: auf
geraden und auf
verzerrten Tetraedern, für P1 und P2, für isotropes und orthotropes Material.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("skfem")

from voxwerk.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from voxwerk.validation import tetraeder_fe as tf  # noqa: E402

ORTHOTROP = OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.34, 1250.0)
ISOTROP = OrthotropeKennwerte(210000.0, 210000.0, 0.3, 0.3, 210000.0 / 2.6)


def _basis(ordnung: int, verzerrt: bool = False, teilung=(3, 2, 2), grad: int | None = None):
    knoten, tet = tf.quadernetz((3.0, 2.0, 2.0), teilung)
    if verzerrt:
        rng = np.random.default_rng(5)
        knoten = knoten + rng.normal(scale=0.08, size=knoten.shape)
    if grad is None:
        grad = tf.exakter_quadraturgrad(ordnung)
    return tf.baue_basis(knoten, tet, ordnung, quadraturgrad=grad)


def _unterschied(a, b) -> float:
    d = (a - b).tocsr()
    return float(abs(d).max() / abs(b).max())


@pytest.mark.parametrize("ordnung", [1, 2])
@pytest.mark.parametrize("werkstoff", [ORTHOTROP, ISOTROP], ids=["orthotrop", "isotrop"])
@pytest.mark.parametrize("verzerrt", [False, True], ids=["gerade", "verzerrt"])
def test_gleiche_matrix_wie_scikit_fem(ordnung, werkstoff, verzerrt) -> None:
    basis = _basis(ordnung, verzerrt)
    c = steifigkeit(werkstoff)
    neu = tf.steifigkeitsmatrix(basis, c)
    alt = tf.steifigkeitsmatrix_skfem(basis, c)
    assert neu.shape == alt.shape == (basis.N, basis.N)
    assert _unterschied(neu, alt) < 1e-12


def test_die_matrix_ist_symmetrisch() -> None:
    basis = _basis(2, verzerrt=True)
    k = tf.steifigkeitsmatrix(basis, steifigkeit(ORTHOTROP))
    assert abs(k - k.T).max() / abs(k).max() < 1e-13


def test_starrkoerperbewegungen_kosten_keine_energie() -> None:
    basis = _basis(2, verzerrt=True)
    k = tf.steifigkeitsmatrix(basis, steifigkeit(ORTHOTROP))
    moden = tf.tet_starrkoerpermoden(basis)
    assert np.abs(k @ moden).max() / abs(k).max() < 1e-10


def test_ein_block_ueber_mehrere_stuecke_gibt_dieselbe_matrix(monkeypatch) -> None:
    """Der Zusammenbau arbeitet in Blöcken (Speicher); die Blockgröße darf nichts ändern."""
    basis = _basis(2, verzerrt=True, teilung=(4, 3, 3))
    c = steifigkeit(ORTHOTROP)
    ganz = tf.steifigkeitsmatrix(basis, c)
    monkeypatch.setattr(tf, "ZUSAMMENBAU_BLOCK", 7)
    stueckweise = tf.steifigkeitsmatrix(basis, c)
    assert _unterschied(stueckweise, ganz) < 1e-13


def test_eine_falsche_konstitutivmatrix_wird_gemeldet() -> None:
    with pytest.raises(ValueError, match="6x6"):
        tf.steifigkeitsmatrix(_basis(1), np.eye(5))


def test_das_ergebnis_der_rechnung_bleibt_gleich() -> None:
    """Dasselbe Gleichgewicht, einmal mit jedem Zusammenbau: gleiche Verschiebung."""
    import scipy.sparse.linalg as spl

    knoten, tet = tf.quadernetz((6.0, 2.0, 2.0), (6, 2, 2))
    basis = tf.baue_basis(knoten, tet, 2, quadraturgrad=tf.exakter_quadraturgrad(2))
    c = steifigkeit(ORTHOTROP)
    gesperrt = basis.get_dofs(lambda x: x[0] < 1e-9).all()
    kraft = np.zeros(basis.N)
    kraft[basis.get_dofs(lambda x: x[0] > 6.0 - 1e-9).all()] = 1.0
    frei = np.setdiff1d(np.arange(basis.N), gesperrt)

    ka = tf.steifigkeitsmatrix(basis, c)[frei][:, frei].tocsc()
    kb = tf.steifigkeitsmatrix_skfem(basis, c)[frei][:, frei].tocsc()
    ua = spl.spsolve(ka, kraft[frei])
    ub = spl.spsolve(kb, kraft[frei])
    assert np.abs(ua - ub).max() / np.abs(ub).max() < 1e-9


def _drehungen(npunkte: int, anzahl: int, saat: int = 7):
    """Zufällige Punkte mit zufälligen orthonormalen 3x3-Systemen (Spalten = neue Achsen)."""
    rng = np.random.default_rng(saat)
    punkte = np.sort(rng.choice(npunkte, anzahl, replace=False)).astype(np.int64)
    vektoren = np.linalg.qr(rng.normal(size=(anzahl, 3, 3)))[0]
    return punkte, vektoren


def _volle_drehung(n: int, punkte, vektoren):
    import scipy.sparse as sp

    t = sp.lil_matrix((n, n))
    t.setdiag(1.0)
    for p, v in zip(punkte, vektoren, strict=True):
        t[3 * p : 3 * p + 3, 3 * p : 3 * p + 3] = v
    return t.tocsr()


@pytest.mark.parametrize("block", [None, 7])
def test_gedreht_zusammengebaut_ist_t_k_t(monkeypatch, block) -> None:
    """16.12.2026: Die Drehung der Bolzenpunkte geht in den Zusammenbau statt `T^T K T` danach
    (am Original 5,9 Mio. Freiheitsgrade rund 25 s je Kontaktmenge)."""
    basis = _basis(2, verzerrt=True, teilung=(4, 3, 3))
    c = steifigkeit(ORTHOTROP)
    if block is not None:
        monkeypatch.setattr(tf, "ZUSAMMENBAU_BLOCK", block)
    punkte, vektoren = _drehungen(basis.N // 3, 40)
    t = _volle_drehung(basis.N, punkte, vektoren)
    erwartet = (t.T @ tf.steifigkeitsmatrix(basis, c) @ t).tocsr()
    gedreht = tf.steifigkeitsmatrix(basis, c, drehung=(punkte, vektoren))
    assert _unterschied(gedreht, erwartet) < 1e-12
    assert abs(gedreht - gedreht.T).max() / abs(gedreht).max() < 1e-13


def test_gedreht_auch_ohne_numba(monkeypatch) -> None:
    basis = _basis(2, verzerrt=True)
    c = steifigkeit(ORTHOTROP)
    punkte, vektoren = _drehungen(basis.N // 3, 12)
    t = _volle_drehung(basis.N, punkte, vektoren)
    erwartet = (t.T @ tf.steifigkeitsmatrix(basis, c) @ t).tocsr()
    monkeypatch.setattr(tf, "_NUMBA_DA", False)
    gedreht = tf.steifigkeitsmatrix(basis, c, drehung=(punkte, vektoren))
    assert _unterschied(gedreht, erwartet) < 1e-12


def test_eine_falsche_drehung_wird_gemeldet() -> None:
    basis = _basis(1)
    with pytest.raises(ValueError, match="Drehung"):
        tf.steifigkeitsmatrix(
            basis, steifigkeit(ORTHOTROP), drehung=(np.array([0, 1]), np.eye(3)[None])
        )
