# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Knicken am Netz gegen Euler, eine dichte Lösung und CalculiX (`validation/knicken.py`)."""

from __future__ import annotations

import numpy as np
import pytest
from test_resonanz import E, _basis, _isotrop

from voxwerk.material import steifigkeit
from voxwerk.material.profil import OrthotropeKennwerte
from voxwerk.validation import calculix as C
from voxwerk.validation import knicken as K
from voxwerk.validation import tetraeder_fe as T

L, B, H = 100.0, 10.0, 4.0


def _stab(teilung=(20, 2, 1), kraft=(-1.0, 0.0, 0.0), masse=(L, B, H), c=None):
    """Einseitig eingespannt, Last an der Stirn: Basis, Sperren, Last, Verschiebung."""
    c = _isotrop() if c is None else c
    basis = _basis(masse, teilung)
    fest = np.flatnonzero(T.doflagen(basis)[:, 0] < 1e-9)
    stirn = T.randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - masse[0]), 1e-6)
    f = T.flaechenlast_aus_auswahl(basis, stirn, kraft_N=kraft)
    u = T.loese_tetraeder_mehrere(basis, c, fest, [f], loeser="iterativ")[0].verschiebung
    return basis, fest, f, u


def _euler(breite, hoehe, laenge=L):
    """Kragstab nach Euler mit Schubnachgiebigkeit (Engesser)."""
    p = np.pi**2 * E * breite * hoehe**3 / 12 / (4 * laenge**2)
    return p / (1 + p / (5 / 6 * E / 2.6 * breite * hoehe))


def test_spannungssteifigkeit_gegen_scikit_fem():
    from skfem import BilinearForm

    voll = _basis((3.0, 2.0, 1.0), (2, 2, 1), leicht=False)
    genau = T.baue_basis(voll.mesh.p.T, voll.mesh.t.T, 2, quadraturgrad=4)
    zufall = np.random.default_rng(1)
    u, x = zufall.normal(size=(2, voll.N))
    c = steifigkeit(
        OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2100.0, nu12=0.33, nu13=0.3, G13_MPa=900.0)
    )

    @BilinearForm
    def form(a, b, w):
        du = w["u"].grad
        eps = [du[0, 0], du[1, 1], du[2, 2]]
        eps += [du[1, 2] + du[2, 1], du[0, 2] + du[2, 0], du[0, 1] + du[1, 0]]
        s = [sum(c[i, j] * eps[j] for j in range(6)) for i in range(6)]
        sigma = [[s[0], s[5], s[4]], [s[5], s[1], s[3]], [s[4], s[3], s[2]]]
        return sum(
            sigma[i][j] * a.grad[k, i] * b.grad[k, j]
            for i in range(3)
            for j in range(3)
            for k in range(3)
        )

    ks = form.assemble(genau, u=genau.interpolate(u))
    np.testing.assert_allclose(K.Spannungssteifigkeit(voll, u, c) @ x, ks @ x, rtol=1e-9)


def test_kragstab_gegen_euler():
    basis, fest, _, u = _stab((40, 4, 2))
    faktor, form, _ = K.rechne_knicken(basis, _isotrop(), 10.0 * u, fest)
    assert 10.0 * faktor == pytest.approx(_euler(B, H), rel=0.01)
    # Er weicht über die dünne Seite aus, am freien Ende am stärksten.
    form = form.reshape(-1, 3)
    orte = T.doflagen(basis)[::3]
    staerkster = np.linalg.norm(form, axis=1).argmax()
    assert orte[staerkster, 0] == pytest.approx(L) and abs(form[staerkster, 2]) > 0.99


def test_quadratischer_stab_hat_zwei_gleiche_formen():
    basis, fest, _, u = _stab((20, 2, 2), masse=(L, 6.0, 6.0))
    faktor, _, _ = K.rechne_knicken(basis, _isotrop(), 10.0 * u, fest)
    assert 10.0 * faktor == pytest.approx(_euler(6.0, 6.0), rel=0.02)


def test_zug_knickt_nicht():
    basis, fest, _, u = _stab(kraft=(1.0, 0.0, 0.0))
    faktor, form, loesungen = K.rechne_knicken(basis, _isotrop(), 10.0 * u, fest)
    assert faktor is None and form is None and loesungen < 40


@pytest.mark.parametrize("last", [(-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (-0.5, 0.3, 0.2)])
def test_gegen_dichte_loesung(last):
    from scipy.linalg import eigh

    basis, fest, _, u = _stab((6, 1, 1), kraft=last, masse=(40.0, 10.0, 2.0))
    u = 20.0 * u
    frei = np.setdiff1d(np.arange(basis.N), fest)
    k = T.steifigkeitsmatrix(basis, _isotrop()).toarray()[np.ix_(frei, frei)]
    s = K.Spannungssteifigkeit(basis, u, _isotrop())
    ks = np.column_stack([s @ e for e in np.eye(basis.N)])[np.ix_(frei, frei)]
    mu = eigh(-0.5 * (ks + ks.T), k, eigvals_only=True)[-1]
    faktor, _, _ = K.rechne_knicken(basis, _isotrop(), u, fest)
    assert faktor == pytest.approx(1.0 / mu, rel=1e-5)


def test_der_faktor_faellt_mit_der_last():
    basis, fest, _, u = _stab()
    einfach, doppelt = (K.rechne_knicken(basis, _isotrop(), w * u, fest)[0] for w in (5.0, 10.0))
    assert einfach == pytest.approx(2.0 * doppelt, rel=1e-5)


@pytest.mark.skipif(C.ccx_benutzbar() is not None, reason="CalculiX nicht benutzbar")
def test_orthotrop_gegen_calculix(tmp_path):
    """Dasselbe Netz in CalculiX (`*BUCKLE`), Werkstoff in Druckrichtung weicher, schräge Last."""
    werte = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2100.0, nu12=0.33, nu13=0.3, G13_MPa=900.0)
    orte, tetraeder = T.quadernetz((60.0, 10.0, 4.0), (15, 3, 2))
    kanten = orte[tetraeder[:, 1:]] - orte[tetraeder[:, :1]]
    gespiegelt = np.linalg.det(kanten) < 0.0
    tetraeder[gespiegelt] = tetraeder[gespiegelt][:, [1, 0, 2, 3]]
    basis = T.baue_basis(orte, tetraeder, 2, quadraturgrad=T.exakter_quadraturgrad(2), leicht=True)
    fest = np.flatnonzero(T.doflagen(basis)[:, 0] < 1e-9)
    stirn = T.randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - 60.0), 1e-6)
    f = T.flaechenlast_aus_auswahl(basis, stirn, kraft_N=(-10.0, 1.0, 0.0))
    knoten, elemente, _ = C.c3d10_aus_basis(basis)
    datei = tmp_path / "knicken.inp"
    modell = C.CcxModell(
        knoten=knoten,
        elemente=elemente,
        kennwerte=werte,
        bindungen=(fest // 3, np.eye(3)[fest % 3]),
    )
    C.schreibe_modell(datei, modell, C.CcxLast(knotenkraft=f.reshape(-1, 3)), spannungen=False)
    text = datei.read_text(encoding="utf-8")
    assert text.count("*STATIC") == 1
    text = text.replace("*STATIC", "*BUCKLE\n2,1e-6").replace("U, RF", "U")
    datei.write_text(text, encoding="utf-8")
    lauf = C.rufe_ccx(datei)
    assert lauf.erfolgreich, lauf.ausgabe[-800:]
    ccx = None
    zeilen = lauf.dat.read_text(encoding="utf-8").splitlines()
    anfang = next(i for i, z in enumerate(zeilen) if "B U C K L I N G" in z)
    for zeile in zeilen[anfang + 1 :]:
        teile = zeile.split()
        if len(teile) == 2 and teile[0] == "1":
            ccx = float(teile[1])
            break
    c = steifigkeit(werte)
    u = T.loese_tetraeder_mehrere(basis, c, fest, [f], loeser="iterativ")[0].verschiebung
    faktor, _, _ = K.rechne_knicken(basis, c, u, fest)
    assert faktor == pytest.approx(ccx, rel=1e-3)
