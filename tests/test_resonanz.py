# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Resonanzfrequenzen am Netz gegen Handformeln (`validation/resonanz.py`)."""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.config.pruefung import RESONANZEN_MAX
from voxwerk.material import steifigkeit
from voxwerk.material.profil import OrthotropeKennwerte
from voxwerk.validation import calculix as C
from voxwerk.validation import resonanz as R
from voxwerk.validation import tetraeder_fe as T

E, NU, RHO = 3500.0, 0.3, 1.24e-9
L, A = 100.0, 10.0


class _Gerade:
    """Druck- und CAD-Koordinaten gleich."""

    @staticmethod
    def richtung_zurueck(v):
        return np.asarray(v)


class _Gedreht:
    """CAD (x, y, z) = Druck (y, z, x)."""

    @staticmethod
    def richtung_zurueck(v):
        return np.asarray(v)[[1, 2, 0]]


def _isotrop(e=E, nu=NU):
    return steifigkeit(
        OrthotropeKennwerte(E1_MPa=e, E3_MPa=e, nu12=nu, nu13=nu, G13_MPa=e / 2 / (1 + nu))
    )


def _basis(abmessungen, teilung, leicht=True):
    knoten, tetraeder = T.quadernetz(abmessungen, teilung)
    return T.baue_basis(
        knoten, tetraeder, 2, quadraturgrad=T.exakter_quadraturgrad(2), leicht=leicht
    )


@pytest.fixture(scope="module")
def balken():
    basis = _basis((L, A, A), (20, 2, 2))
    return basis, np.flatnonzero(T.doflagen(basis)[:, 0] < 1e-9)


def _verteilung(basis, punkt):
    stirn = T.randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - L), 1e-6)
    return np.column_stack(
        [
            T.flaechenlast_aus_auswahl(basis, stirn, kraft_N=tuple(e), angriffspunkt=punkt)
            for e in np.eye(3)
        ]
    )


def test_massenmatrix_ist_die_konsistente():
    from skfem import BilinearForm

    voll = _basis((3.0, 2.0, 1.0), (2, 2, 1), leicht=False)
    genau = T.baue_basis(voll.mesh.p.T, voll.mesh.t.T, 2, quadraturgrad=4)

    @BilinearForm
    def m(u, v, _w):
        return RHO * (u[0] * v[0] + u[1] * v[1] + u[2] * v[2])

    x = np.random.default_rng(1).normal(size=voll.N)
    leicht = _basis((3.0, 2.0, 1.0), (2, 2, 1))
    np.testing.assert_allclose(R.Massenmatrix(leicht, RHO) @ x, m.assemble(genau) @ x, rtol=1e-10)


def test_starre_bewegung_traegt_die_ganze_masse(balken):
    basis, _ = balken
    masse = R.Massenmatrix(basis, RHO, [(60e-6, _verteilung(basis, (L + 20.0, 5.0, 5.0)))])
    orte = T.doflagen(basis)[::3]
    schub = np.zeros((len(orte), 3))
    schub[:, 1] = 1.0
    assert schub.ravel() @ (masse @ schub.ravel()) == pytest.approx(RHO * L * A * A + 60e-6)
    assert masse.gesamt_t == pytest.approx(RHO * L * A * A + 60e-6)
    # Drehung um z durch den Ursprung: der Schwerpunkt der Punktmasse liegt 20 mm vor der Fläche.
    drehung = np.column_stack([-orte[:, 1], orte[:, 0], 0.0 * orte[:, 0]]).ravel()
    traegheit = RHO * L * A * A * (L**2 + A**2) / 3 + 60e-6 * (120.0**2 + 5.0**2)
    assert drehung @ (masse @ drehung) == pytest.approx(traegheit, rel=1e-9)


def test_kragbalken_und_seine_doppelte_schwingung(balken):
    """Quadratischer Querschnitt: Jede Biegung gibt es zweimal, beide müssen da sein."""
    basis, fest = balken
    schwingungen, formen, _ = R.rechne_resonanzen(
        basis, _isotrop(), R.Massenmatrix(basis, RHO), fest, 6, _Gerade()
    )
    f = np.array([s.frequenz_Hz for s in schwingungen])
    traegheit = A**4 / 12
    biegung = np.array([1.8751, 4.6941]) ** 2 / (2 * np.pi)
    biegung *= np.sqrt(E * traegheit / (RHO * A * A * L**4))
    assert f[:2] == pytest.approx(biegung[0], rel=0.01)
    assert f[2:4] == pytest.approx(biegung[1], rel=0.05)  # Schub senkt die zweite Biegung
    # Drehung um die Längsachse: f = sqrt(G It / (rho Ip)) / 4L, It = 0,1406 a^4
    drehen = np.sqrt(E / 2.6 * 0.1406 / (RHO / 6)) / (4 * L)
    # Gemessen 2,1 % zu hoch mit zwei, 0,4 % mit vier Elementen in der Dicke (22.12.2026).
    assert f[4] == pytest.approx(drehen, rel=0.03)
    assert np.all(np.diff(f) >= 0.0)
    # Bekannter Massenanteil der ersten Biegung eines Kragbalkens: 61,3 %, auf y und z verteilt.
    assert sum(sum(s.massenanteil) for s in schwingungen[:2]) == pytest.approx(2 * 0.613, rel=0.01)
    assert sum(schwingungen[4].massenanteil) < 1e-6
    assert np.linalg.norm(formen.reshape(6, -1, 3), axis=2).max(axis=1) == pytest.approx(1.0)
    assert np.all(formen[:, fest] == 0.0)


def test_masse_am_ende(balken):
    basis, fest = balken
    masse = R.Massenmatrix(basis, RHO, [(60e-6, _verteilung(basis, (L, 5.0, 5.0)))])
    schwingungen, _, _ = R.rechne_resonanzen(basis, _isotrop(), masse, fest, 2, _Gedreht())
    steif = 3 * E * (A**4 / 12) / L**3
    hand = np.sqrt(steif / (60e-6 + 33 / 140 * RHO * A * A * L)) / (2 * np.pi)
    assert schwingungen[0].frequenz_Hz == pytest.approx(hand, rel=0.01)
    # Druck-y und -z sind hier CAD-x und -y; längs (CAD-z) schwingt nichts mit.
    assert schwingungen[0].massenanteil[2] < 1e-3
    assert sum(schwingungen[0].massenanteil) > 0.8


def test_starrer_block_auf_weicher_feder():
    """f = sqrt(k/m) / 2π in jeder Richtung; ganz ohne festes Lager."""
    basis = _basis((10.0, 10.0, 10.0), (2, 2, 2))
    boden = T.randfacetten_nahe(basis, lambda p: np.abs(p[:, 2]), 1e-6)
    federn = T.federmatrix(basis, boden, (1.0, 1.0, 1.0))
    schwingungen, _, _ = R.rechne_resonanzen(
        basis,
        _isotrop(1e6),
        R.Massenmatrix(basis, RHO),
        np.empty(0, dtype=np.int64),
        6,
        _Gerade(),
        federn=federn,
    )
    k = float(np.sum(federn @ np.tile([0.0, 0.0, 1.0], basis.N // 3)))
    hand = np.sqrt(k / (RHO * 1000.0)) / (2 * np.pi)
    senkrecht = [s for s in schwingungen if s.massenanteil[2] > 0.9]
    assert len(senkrecht) == 1
    assert senkrecht[0].frequenz_Hz == pytest.approx(hand, rel=1e-3)


def test_bolzenlager_als_schraege_sperre(balken):
    """Dieselbe Einspannung als schräge Sperre ergibt dieselben Frequenzen."""
    basis, fest = balken
    punkte = np.unique(fest // 3)
    masse = R.Massenmatrix(basis, RHO)
    schraeg = (punkte, np.tile(np.eye(3), (punkte.size, 1, 1)))
    a, _, _ = R.rechne_resonanzen(basis, _isotrop(), masse, fest, 3, _Gerade())
    b, _, _ = R.rechne_resonanzen(
        basis, _isotrop(), masse, np.empty(0, dtype=np.int64), 3, _Gerade(), schraeg=schraeg
    )
    assert [s.frequenz_Hz for s in b] == pytest.approx([s.frequenz_Hz for s in a], rel=1e-4)


def test_vorrat_des_nachweises_spart_den_aufbau(balken, monkeypatch):
    basis, fest = balken
    vorrat: dict = {}
    f = np.zeros(basis.N)
    f[-1] = 1.0
    T.loese_tetraeder_mehrere(
        basis,
        _isotrop(),
        fest,
        [f],
        loeser="iterativ",
        reaktionspunkte=np.unique(fest // 3),
        vorrat=vorrat,
    )
    masse = R.Massenmatrix(basis, RHO)
    neu, _, _ = R.rechne_resonanzen(basis, _isotrop(), masse, fest, 2, _Gerade())
    monkeypatch.setattr(
        T, "steifigkeitsmatrix", lambda *_a, **_k: pytest.fail("Steifigkeit neu gebaut")
    )
    alt, _, _ = R.rechne_resonanzen(basis, _isotrop(), masse, fest, 2, _Gerade(), vorrat=vorrat)
    assert [s.frequenz_Hz for s in alt] == pytest.approx([s.frequenz_Hz for s in neu], rel=1e-9)


def test_loses_bauteil_und_falsche_anzahl_melden_sich(balken):
    basis, fest = balken
    masse = R.Massenmatrix(basis, RHO)
    nur_x = fest[fest % 3 == 0]
    with pytest.raises(ValueError, match="als Ganzes bewegen"):
        R.rechne_resonanzen(basis, _isotrop(), masse, nur_x, 3, _Gerade())
    for falsch in (0, RESONANZEN_MAX + 1, True):
        with pytest.raises(ValueError, match="Resonanzfrequenzen"):
            R.rechne_resonanzen(basis, _isotrop(), masse, fest, falsch, _Gerade())


def test_eigenpaare_gegen_dichte_loesung():
    """Kleines Modell: gegen `scipy.linalg.eigh`, mit mehr verlangten Paaren als vorhanden."""
    from scipy.linalg import eigh

    zufall = np.random.default_rng(3)
    b = zufall.normal(size=(8, 8))
    k = b @ b.T + np.eye(8)
    m = np.diag(zufall.uniform(1.0, 2.0, 8))
    genau = eigh(k, m, eigvals_only=True)
    werte, formen, _ = R.kleinste_eigenpaare(lambda f: np.linalg.solve(k, f), m, 8, 12)
    assert werte == pytest.approx(genau, rel=1e-8)
    np.testing.assert_allclose(formen @ m @ formen.T, np.eye(8), atol=1e-8)


@pytest.mark.skipif(C.ccx_benutzbar() is not None, reason="CalculiX nicht benutzbar")
def test_orthotrop_gegen_calculix(tmp_path):
    """Dasselbe Netz in CalculiX (`*FREQUENCY`), Werkstoff in Druckrichtung weicher."""
    werte = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2100.0, nu12=0.33, nu13=0.3, G13_MPa=900.0)
    orte, tetraeder = T.quadernetz((40.0, 12.0, 8.0), (10, 3, 2))
    # CalculiX nimmt keine gespiegelten Tetraeder; `quadernetz` liefert auch solche.
    kanten = orte[tetraeder[:, 1:]] - orte[tetraeder[:, :1]]
    gespiegelt = np.linalg.det(kanten) < 0.0
    tetraeder[gespiegelt] = tetraeder[gespiegelt][:, [1, 0, 2, 3]]
    basis = T.baue_basis(orte, tetraeder, 2, quadraturgrad=T.exakter_quadraturgrad(2), leicht=True)
    fest = np.flatnonzero(T.doflagen(basis)[:, 0] < 1e-9)
    knoten, elemente, _ = C.c3d10_aus_basis(basis)
    datei = tmp_path / "schwingung.inp"
    modell = C.CcxModell(
        knoten=knoten,
        elemente=elemente,
        kennwerte=werte,
        dichte_t_mm3=RHO,
        bindungen=(fest // 3, np.eye(3)[fest % 3]),
    )
    C.schreibe_modell(datei, modell, C.CcxLast(), spannungen=False)
    text = datei.read_text(encoding="utf-8")
    assert text.count("*STATIC") == 1
    text = text.replace("*STATIC", "*FREQUENCY\n6").replace("U, RF", "U")
    datei.write_text(text, encoding="utf-8")
    lauf = C.rufe_ccx(datei)
    assert lauf.erfolgreich, lauf.ausgabe[-800:]
    zeilen = lauf.dat.read_text(encoding="utf-8").splitlines()
    anfang = next(i for i, z in enumerate(zeilen) if "E I G E N V A L U E   O U T P U T" in z)
    ccx = []
    for zeile in zeilen[anfang + 1 :]:
        teile = zeile.split()
        if len(teile) == 5 and teile[0].isdigit():
            ccx.append(float(teile[3]))
        elif ccx:
            break
    assert len(ccx) == 6
    schwingungen, _, _ = R.rechne_resonanzen(
        basis, steifigkeit(werte), R.Massenmatrix(basis, RHO), fest, 6, _Gerade()
    )
    assert [s.frequenz_Hz for s in schwingungen] == pytest.approx(ccx, rel=1e-4)  # gemessen 3e-5


# --- Punktmassen, die ihre Flächen starr verbinden -------------------------------------------


def _stirnknoten(basis, laenge):
    return np.flatnonzero(T.doflagen(basis)[::3, 0] > laenge - 1e-9)


@pytest.mark.parametrize("mit_feder", [False, True])
def test_starre_verbindung_gegen_dichte_loesung(mit_feder):
    """Dieselbe Aufgabe mit ausgeschriebener Bindung u = T q, dicht gelöst."""
    import scipy.sparse as sp
    from scipy.linalg import eigh

    basis = _basis((20.0, 6.0, 4.0), (4, 2, 1))
    orte = T.doflagen(basis)[::3]
    fest = np.flatnonzero(T.doflagen(basis)[:, 0] < 1e-9)
    stirn = _stirnknoten(basis, 20.0)
    # Nur die beiden Seiten der Stirnfläche, wie zwei Hülsen
    gruppe = stirn[np.abs(orte[stirn, 1] - 3.0) > 2.0]
    federn = None
    if mit_feder:
        seite = T.randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - 20.0), 1e-6)
        federn = T.federmatrix(basis, seite, (5.0, 9.0, 2.0))
    masse = R.Massenmatrix(basis, RHO)
    gerechnet, formen, _ = R.rechne_resonanzen(
        basis, _isotrop(), masse, fest, 5, _Gerade(), starr=[gruppe], federn=federn
    )

    k = T.steifigkeitsmatrix(basis, _isotrop())
    k = (k if federn is None else k + sp.csr_matrix(federn)).toarray()
    m = np.column_stack([masse @ e for e in np.eye(basis.N)])
    gebunden = (3 * gruppe[:, None] + np.arange(3)).ravel()
    frei = np.setdiff1d(np.arange(basis.N), np.union1d(fest, gebunden))
    t = np.zeros((basis.N, frei.size + 6))
    t[frei, np.arange(frei.size)] = 1.0
    for d in range(3):
        t[3 * gruppe + d, frei.size + d] = 1.0
        t[gebunden, frei.size + 3 + d] = np.cross(np.eye(3)[d], orte[gruppe]).ravel()
    w2 = eigh(t.T @ k @ t, t.T @ m @ t, eigvals_only=True)[:5]
    genau = np.sqrt(w2) / (2 * np.pi)
    assert [s.frequenz_Hz for s in gerechnet] == pytest.approx(genau, rel=1e-6)
    # Die Abstände innerhalb der Gruppe bleiben in erster Ordnung gleich.
    u, x = formen[0].reshape(-1, 3)[gruppe], orte[gruppe]
    dehnung = np.einsum("ij,ij->i", u[1:] - u[0], x[1:] - x[0])
    assert np.abs(dehnung).max() < 1e-9 * np.ptp(x, axis=0).max()


def test_starr_ist_nie_tiefer_und_im_lager_ohne_wirkung(balken):
    basis, fest = balken
    masse = R.Massenmatrix(basis, RHO)
    lose = R.rechne_resonanzen(basis, _isotrop(), masse, fest, 2, _Gerade())[0]
    ende = R.rechne_resonanzen(
        basis, _isotrop(), masse, fest, 2, _Gerade(), starr=[_stirnknoten(basis, L)]
    )[0]
    wand = R.rechne_resonanzen(
        basis, _isotrop(), masse, fest, 2, _Gerade(), starr=[np.unique(fest // 3)]
    )[0]
    assert ende[0].frequenz_Hz >= lose[0].frequenz_Hz * (1 - 1e-6)
    assert ende[0].frequenz_Hz == pytest.approx(lose[0].frequenz_Hz, rel=0.01)
    assert [s.frequenz_Hz for s in wand] == pytest.approx([s.frequenz_Hz for s in lose], rel=1e-6)


def test_teilweise_gelagerte_starre_flaeche_meldet_sich(balken):
    basis, fest = balken
    stirn = _stirnknoten(basis, L)
    gesperrt = np.union1d(fest, 3 * stirn + 2)
    with pytest.raises(ValueError, match="verbindet ihre Fläche starr"):
        R.rechne_resonanzen(
            basis, _isotrop(), R.Massenmatrix(basis, RHO), gesperrt, 2, _Gerade(), starr=[stirn]
        )


def test_beruehrende_flaechen_werden_ein_stueck():
    a, b, c = np.array([1, 2, 3]), np.array([7, 8]), np.array([3, 7])
    (alle,) = R.starre_gruppen([a, b, c])
    assert alle.tolist() == [1, 2, 3, 7, 8]
    assert len(R.starre_gruppen([a, b])) == 2


# --- Alle Frequenzen bis zu einer Grenze ------------------------------------------------------


def test_bis_zu_einer_frequenz_kommen_alle_und_die_naechste(balken):
    basis, fest = balken
    masse = R.Massenmatrix(basis, RHO)
    alle = [
        s.frequenz_Hz for s in R.rechne_resonanzen(basis, _isotrop(), masse, fest, 8, _Gerade())[0]
    ]
    for grenze in (0.5 * alle[0], 1.01 * alle[1], 1.001 * alle[4]):
        erwartet = [f for f in alle if f <= grenze]
        bis = R.rechne_resonanzen(basis, _isotrop(), masse, fest, 0, _Gerade(), bis_Hz=grenze)[0]
        assert [s.frequenz_Hz for s in bis] == pytest.approx(alle[: len(erwartet) + 1], rel=1e-5)


def test_anzahl_und_grenze_zusammen_sind_ein_fehler(balken):
    basis, fest = balken
    masse = R.Massenmatrix(basis, RHO)
    with pytest.raises(ValueError, match="entweder eine Anzahl"):
        R.rechne_resonanzen(basis, _isotrop(), masse, fest, 3, _Gerade(), bis_Hz=100.0)
    with pytest.raises(ValueError, match="keine Resonanzfrequenzen verlangt"):
        R.rechne_resonanzen(basis, _isotrop(), masse, fest, 0, _Gerade())
