# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Geometrisches Mehrgitter als Vorkonditionierer für CG (Plan Multigrid, Stufe 2).

Gemessen in Stufe 1 (`spikes/mg_prototyp.py`, `docs/arbeitsstand.md`,
"Geometrischer Multigrid, Stufe 0 und 1"): elementweises Galerkin plus
Tschebyschow Grad 3 kommt am späten 1-mm-Zustand mit 18/2 CG-Schritten bei
rund 14 s aus, AMG braucht 40 s. Hier wird geprüft, was der Einbau zusagt:

(a) dieselbe Lösung wie der direkte Löser, auch mit ungeraden Maßen,
    Hohlräumen und einem Lager auf einer Teilfläche;
(b) Gittermaße 1, 2, 3 und flache Gitter ohne Absturz;
(c) gesperrte Freiheitsgrade, feste und leere Zonen;
(d) die Residuumprüfung greift, wenn der Zyklus versagt;
(e) Rückfall auf AMG bei Schrittdeckel oder indefinitem Vorkonditionierer;
(f) elementweises Galerkin ist gleich P^T K P;
(g) bitgleiche Wiederholung;
(h) Zustand und Adjungierte, Warmstart, Gradiententest mit dem neuen Löser.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.loeser import (
    GRENZE_DIREKT_NDOF,
    RESIDUUM_FAKTOR,
    AmgLoeser,
    DirekterLoeser,
    waehle_loeser,
)
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
from voxwerk.material.orthotrop import steifigkeit
from voxwerk.optimize.funktionale import Funktionale
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale

# Transversal isotrop wie im Spike: die Anisotropie gehört zur Aufgabe.
KENNWERTE = OrthotropeKennwerte(2000.0, 1600.0, 0.35, 0.3, 700.0)
E_MIN = 1e-9


def _modell(abm, keim=0, hohlraum=0.35, lager="teilflaeche"):
    """Operator, Matrix, Skalierung, Kraft auf einem Kragbalken mit Löchern.

    Das Lager sitzt nur auf einem Teil der Stirnfläche x = 0 (Facettenregel
    nachgestellt), bei "einzeln" zusätzlich nur in z an der Gegenseite --
    gesperrt werden dann einzelne Richtungen, nicht ganze Knoten. "flaeche"
    sperrt die ganze Stirnfläche (für Gitter mit einem Element in y, wo die
    Teilfläche zu einer Linie würde und K singulär), "dick" zwei Knotenebenen.
    """
    nx, ny, nz = abm
    gitter = Gitter(nx, ny, nz, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    if lager == "flaeche":
        teil = knoten[:, 0] < 1e-9
    elif lager == "dick":
        teil = knoten[:, 0] < 1.0 + 1e-9  # zwei Knotenebenen: tote Grob-Freiheitsgrade
    else:
        teil = (knoten[:, 0] < 1e-9) & (knoten[:, 1] <= ny // 2 + 1e-9)
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(teil))
    if lager == "einzeln":
        gegenseite = np.flatnonzero((knoten[:, 0] > nx - 1e-9) & (knoten[:, 2] < 1e-9))
        gesperrt = np.concatenate([gesperrt, 3 * gegenseite + 2])
    operator = FEOperator(gitter, steifigkeit(KENNWERTE), gesperrt)
    rng = np.random.default_rng(keim)
    rho = np.where(rng.random(gitter.nel) < hohlraum, 0.0, 1.0)
    i, j, k = gitter.elementindizes()
    # Ein durchgehender Steg und die Einspannseite voll, damit die Last ankommt.
    rho[(j == ny // 2) & (k == nz // 2)] = 1.0
    rho[i == 0] = 1.0
    s = simp_skalierung(rho, e_min=E_MIN)
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nx - 1e-9) & (knoten[:, 1] > ny - 1e-9))
    kraft[3 * angriff + 1] = -1.0
    kraft[operator.gesperrte_dofs] = 0.0
    if not np.any(kraft):
        kraft[3 * np.flatnonzero(knoten[:, 0] > nx - 1e-9) + 1] = -1.0
        kraft[operator.gesperrte_dofs] = 0.0
    return operator, operator.zusammenbauen(s), s, kraft


def _struktur(operator, grobste_ndof):
    g = operator.gitter
    gesperrt = np.zeros(g.ndof, dtype=bool)
    gesperrt[operator.gesperrte_dofs] = True
    return mg.baue_struktur(
        (g.nelx, g.nely, g.nelz),
        operator.dofzuordnung,
        gesperrt,
        operator.elementmatrix,
        grobste_ndof=grobste_ndof,
    )


def _loeser(operator, k, s, grobste_ndof=60, toleranz=1e-10, maxit=2000):
    return mg.MehrgitterLoeser(
        k,
        s,
        _struktur(operator, grobste_ndof),
        operator.gitter.knotenkoordinaten(),
        toleranz=toleranz,
        maxit=maxit,
    )


def _direkt(k, f):
    return splu(sp.csc_matrix(k)).solve(f)


class TestGitter:
    def test_eigene_elementnummerierung_ist_die_von_pymoto(self):
        """Die Grobstufen nummerieren selbst; die feinste kommt von pyMOTO."""
        # (60, 3, 2): Knotenversatz nnx * nny = 244 passt nicht in int8 -- die
        # erste Fassung rechnete mit dem int8 von LOKALE_KNOTEN und lief bei 1 mm
        # in negative Indizes; die kleinen Gitter zeigten es nicht.
        for abm in ((3, 2, 4), (7, 5, 9), (1, 1, 1), (60, 3, 2)):
            operator, *_ = _modell(abm)
            assert np.array_equal(mg.elementfreiheitsgrade(*abm), operator.dofzuordnung)

    def test_ungerade_masse_werden_aufgerundet(self):
        operator, *_ = _modell((153 // 9, 27 // 9, 77 // 7))  # 17 x 3 x 11
        struktur = _struktur(operator, grobste_ndof=60)
        abm = [struktur.abmessungen] + [st.abmessungen for st in struktur.stufen]
        assert abm[0] == (17, 3, 11)
        assert abm[1] == (9, 2, 6)
        for fein, grob in zip(abm, abm[1:], strict=False):
            assert grob == tuple(-(-n // 2) for n in fein)

    def test_prolongation_erhaelt_konstante_und_lineare_felder(self):
        """Trilinear: Grob-Knotenwerte einer linearen Funktion ergeben fein dieselbe Funktion."""
        nx, ny, nz = 5, 3, 4
        p = mg.prolongation(nx, ny, nz)
        grob = tuple(-(-n // 2) for n in (nx, ny, nz))
        gz, gy, gx = np.meshgrid(*(2.0 * np.arange(n + 1) for n in grob[::-1]), indexing="ij")
        fz, fy, fx = np.meshgrid(*(np.arange(n + 1.0) for n in (nz, ny, nx)), indexing="ij")
        for funktion in (lambda x, y, z: 1.0 + 0 * x, lambda x, y, z: 2 * x - y + 3 * z):
            werte_grob = np.repeat(funktion(gx, gy, gz).ravel(), 3)
            werte_fein = np.repeat(funktion(fx, fy, fz).ravel(), 3)
            assert p @ werte_grob == pytest.approx(werte_fein, abs=1e-12)


class TestGalerkin:
    """(f) Die elementweise Grobmatrix ist das Sparse-Produkt P^T K P."""

    @pytest.mark.parametrize("abm", [(7, 5, 9), (11, 3, 5), (8, 4, 6), (5, 1, 3)])
    def test_elementweise_gleich_sparse_produkt(self, abm):
        operator, k, s, _ = _modell(abm, keim=abm[0], lager="einzeln")
        struktur = _struktur(operator, grobste_ndof=30)
        assert len(struktur.stufen) >= 3
        matrizen, prolongationen = mg.galerkin_grobmatrizen(struktur, k, s)
        a = sp.csr_matrix(k)
        for nummer, p in enumerate(map(mg._als_csr, prolongationen)):
            produkt = (p.T @ a @ p).tocsr()
            d = produkt.diagonal()
            produkt = (produkt + sp.diags(np.where(d == 0.0, 1.0, 0.0))).tocsr()
            abweichung = abs(produkt - matrizen[nummer + 1]).max() / abs(produkt).max()
            assert abweichung < 1e-13, f"Stufe {nummer + 1}: {abweichung:.2e}"
            a = produkt

    def test_gesperrte_zeilen_von_p_sind_null(self):
        operator, k, s, _ = _modell((7, 5, 9))
        struktur = _struktur(operator, grobste_ndof=30)
        _, prolongationen = mg.galerkin_grobmatrizen(struktur, k, s)
        zeilen = np.asarray(abs(mg._als_csr(prolongationen[0])).sum(axis=1)).ravel()
        assert np.all(zeilen[operator.gesperrte_dofs] == 0.0)

    def test_tote_grobfreiheitsgrade_haben_eins_auf_der_diagonalen(self):
        operator, k, s, _ = _modell((7, 5, 9), lager="dick")
        struktur = _struktur(operator, grobste_ndof=30)
        matrizen, prolongationen = mg.galerkin_grobmatrizen(struktur, k, s)
        tot = np.asarray(abs(mg._als_csr(prolongationen[0])).sum(axis=0)).ravel() == 0.0
        assert tot.any(), "Zwei gesperrte Knotenebenen sollten tote Grob-Freiheitsgrade erzeugen."
        assert np.all(matrizen[1].diagonal()[tot] == 1.0)
        assert np.all(matrizen[1].diagonal() > 0.0)


class TestLoesungGegenDirekt:
    """(a) und (c)."""

    @pytest.mark.parametrize("abm", [(7, 5, 9), (11, 3, 5), (13, 9, 7), (8, 4, 8)])
    def test_hohlraeume_und_teilflaechenlager(self, abm):
        operator, k, s, f = _modell(abm, keim=abm[0])
        loeser = _loeser(operator, k, s)
        assert len(loeser.stufen_ndof) >= 2
        u = loeser.solve(f)
        u_direkt = _direkt(k, f)
        assert loeser.rueckfaelle == 0
        assert np.linalg.norm(u - u_direkt) / np.linalg.norm(u_direkt) < 1e-6
        assert f @ u == pytest.approx(f @ u_direkt, rel=1e-9)
        assert loeser.residuum <= RESIDUUM_FAKTOR * 1e-10

    def test_einzelne_richtungen_gesperrt(self):
        operator, k, s, f = _modell((9, 5, 7), keim=4, lager="einzeln")
        loeser = _loeser(operator, k, s)
        u = loeser.solve(f)
        assert loeser.rueckfaelle == 0
        assert np.all(u[operator.gesperrte_dofs] == 0.0)
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-9)

    def test_feste_und_leere_bereiche(self):
        """Feste Zonen gehen mit s = 1 ein, leere mit E_min: Blöcke statt Rauschen."""
        operator, _, _, f = _modell((11, 5, 7), hohlraum=0.0)
        i, j, kk = operator.gitter.elementindizes()
        rho = np.full(operator.nel, 0.4)
        rho[i <= 1] = 1.0  # fest an der Einspannung
        rho[(i >= 4) & (i <= 6) & (j >= 3)] = 0.0  # leerer Block
        rho[(j == 2) & (kk == 3)] = 1.0  # Steg
        s = simp_skalierung(rho, e_min=E_MIN)
        k = operator.zusammenbauen(s)
        loeser = _loeser(operator, k, s)
        u = loeser.solve(f)
        assert loeser.rueckfaelle == 0
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-9)

    def test_ohne_last_kommt_null(self):
        operator, k, s, f = _modell((5, 3, 3))
        loeser = _loeser(operator, k, s)
        u = loeser.solve(np.zeros_like(f), start=np.ones_like(f))
        assert np.all(u == 0.0)
        assert loeser.iterationen == 0


class TestGittermasse:
    """(b) Kleine, flache und schmale Gitter: nie unter einer Stufe, kein Absturz."""

    @pytest.mark.parametrize(
        "abm",
        [(1, 1, 1), (2, 1, 1), (3, 2, 1), (1, 1, 7), (2, 2, 2), (3, 3, 3), (40, 1, 1), (9, 1, 5)],
    )
    def test_kleine_und_flache_gitter(self, abm):
        operator, k, s, f = _modell(abm, hohlraum=0.0, lager="flaeche")
        loeser = _loeser(operator, k, s, grobste_ndof=20)
        assert len(loeser.stufen_ndof) >= 1
        u = loeser.solve(f)
        if abm == (1, 1, 7):
            # Die groebste Stufe (ein Element, 24 Freiheitsgrade) hat hier nur Rang 12, in der
            # NumPy- wie in der Kernfassung (10.12.2026 nachgerechnet). Die Stapelprodukte kamen
            # durch Rundung zufaellig durch `splu`; der Galerkin-Kern trifft die Singularitaet
            # exakt, und der Loeser faellt richtig auf AMG zurueck.
            assert loeser.rueckfaelle == 0 or loeser.rueckfallgrund == "grobstufe"
        else:
            assert loeser.rueckfaelle == 0, loeser.rueckfallgrund
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-8)

    def test_einstufig_ist_direkt(self):
        """Liegt schon das feine Gitter unter der Grenze, gibt es keine Grobstufe."""
        operator, k, s, f = _modell((3, 2, 2))
        loeser = _loeser(operator, k, s, grobste_ndof=10**6)
        assert loeser.stufen_ndof == (operator.ndof,)
        loeser.solve(f)
        assert loeser.iterationen <= 1

    def test_stufenzahl_folgt_der_grenze(self):
        operator, *_ = _modell((17, 9, 9))
        # 17 x 9 x 9 hat 5.400 Freiheitsgrade, 9 x 5 x 5 nur 1.080: eine Grobstufe.
        assert len(_struktur(operator, grobste_ndof=mg.GROBSTE_NDOF).stufen) == 1
        assert len(_struktur(operator, grobste_ndof=50).stufen) >= 4


class TestRueckfallUndPruefung:
    """(d) und (e)."""

    def test_deckel_faellt_auf_amg_zurueck(self, monkeypatch):
        operator, k, s, f = _modell((9, 5, 7))
        monkeypatch.setattr(mg, "MEHRGITTER_DECKEL", 1)
        loeser = _loeser(operator, k, s, toleranz=1e-10)
        u = loeser.solve(f)
        assert loeser.rueckfaelle == 1
        assert loeser.rueckfallgrund == "deckel"
        assert loeser.verfahren_zuletzt == "amg"
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-8)

    def test_nach_dem_rueckfall_bleibt_amg(self, monkeypatch):
        """Weitere Lösungen desselben Lösers gehen gleich an AMG, ohne neuen Aufbau."""
        operator, k, s, f = _modell((9, 5, 7))
        monkeypatch.setattr(mg, "MEHRGITTER_DECKEL", 1)
        loeser = _loeser(operator, k, s)
        loeser.solve(f)
        amg = loeser._amg
        loeser.solve(2.0 * f)
        assert loeser._amg is amg
        assert loeser.rueckfaelle == 1
        assert loeser.verfahren_zuletzt == "amg"

    def test_indefiniter_vorkonditionierer_faellt_zurueck(self, monkeypatch):
        operator, k, s, f = _modell((9, 5, 7))
        loeser = _loeser(operator, k, s)
        monkeypatch.setattr(loeser, "_vorkonditioniere", lambda r: -r)
        u = loeser.solve(f)
        assert loeser.rueckfallgrund == "indefinit"
        assert loeser.rueckfaelle == 1
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-8)

    def test_nichtendlicher_vorkonditionierer_gilt_als_indefinit(self, monkeypatch):
        operator, k, s, f = _modell((9, 5, 7))
        loeser = _loeser(operator, k, s)
        monkeypatch.setattr(loeser, "_vorkonditioniere", lambda r: np.full_like(r, np.nan))
        loeser.solve(f)
        assert loeser.rueckfallgrund == "indefinit"

    def test_echtes_residuum_wird_nachgeprueft(self, monkeypatch):
        """Meldet das CG 'konvergiert' mit falscher Lösung, fängt es das echte Residuum."""
        operator, k, s, f = _modell((9, 5, 7))
        loeser = _loeser(operator, k, s)

        def luegt(a, b, m, x0, toleranz, maxit):
            return np.zeros_like(b), 3, "konvergiert"

        monkeypatch.setattr(mg, "pcg", luegt)
        u = loeser.solve(f)
        assert loeser.rueckfallgrund == "residuum"
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-8)

    def test_versagt_auch_amg_bricht_es_mit_deutscher_meldung_ab(self, monkeypatch):
        """Kein stilles Weiterrechnen: scheitern Zyklus und Rückfall, gibt es einen Fehler."""
        operator, k, s, f = _modell((9, 5, 7))
        loeser = _loeser(operator, k, s, toleranz=1e-12, maxit=1)
        monkeypatch.setattr(loeser, "_vorkonditioniere", lambda r: r * 0.0 + 1e-300 * r)
        with pytest.raises(RuntimeError, match="Residuum"):
            loeser.solve(f)

    def test_zerstoerter_zyklus_wird_erkannt(self):
        """Spektralradius verfälscht: der Glätter divergiert, der Rückfall rechnet richtig."""
        operator, k, s, f = _modell((9, 5, 7))
        loeser = _loeser(operator, k, s)
        loeser._hierarchie.lambda_max[:] = [1e-6] * len(loeser._hierarchie.lambda_max)
        u = loeser.solve(f)
        assert loeser.rueckfaelle == 1
        assert loeser.rueckfallgrund in ("deckel", "indefinit")
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-8)

    def test_zerstoerter_zyklus_ohne_erfolgreichen_rueckfall(self):
        """Derselbe Zyklus, AMG mit maxit=1 kommt auch nicht an: deutsche Fehlermeldung."""
        operator, k, s, f = _modell((9, 5, 7))
        loeser = _loeser(operator, k, s, toleranz=1e-12, maxit=1)
        loeser._hierarchie.lambda_max[:] = [1e-6] * len(loeser._hierarchie.lambda_max)
        with pytest.raises(RuntimeError, match="unbrauchbar"):
            loeser.solve(f)

    def test_singulaere_grobstufe_geht_an_amg(self, monkeypatch):
        operator, k, s, f = _modell((9, 5, 7))

        def kaputt(_a):
            raise RuntimeError("Factor is exactly singular")

        monkeypatch.setattr(mg, "zerlege_spd", kaputt)
        loeser = _loeser(operator, k, s)
        u = loeser.solve(f)
        assert loeser.rueckfallgrund == "grobstufe"
        assert f @ u == pytest.approx(f @ _direkt(k, f), rel=1e-8)

    def test_startvektor_mit_falscher_form(self):
        operator, k, s, f = _modell((5, 3, 3))
        with pytest.raises(ValueError, match="Startvektor"):
            _loeser(operator, k, s).solve(f, start=np.zeros(5))

    def test_falsche_skalierung(self):
        operator, k, s, _ = _modell((5, 3, 3))
        with pytest.raises(ValueError, match="Skalierung"):
            _loeser(operator, k, s[:-1])

    def test_ungueltige_toleranz(self):
        operator, k, s, _ = _modell((5, 3, 3))
        with pytest.raises(ValueError, match="Toleranz"):
            _loeser(operator, k, s, toleranz=0.0)


class TestWiederholbar:
    """(g) Fester Keim, kein Zufall von außen."""

    def test_bitgleich(self):
        operator, k, s, f = _modell((9, 5, 7))
        erste = _loeser(operator, k, s).solve(f)
        zweite = _loeser(operator, k, s).solve(f)
        assert np.array_equal(erste, zweite)

    def test_globaler_zufall_bleibt_unberuehrt(self):
        operator, k, s, f = _modell((9, 5, 7))
        rng_vorher = np.random.get_state()[1].copy()  # noqa: NPY002
        _loeser(operator, k, s).solve(f)
        assert np.array_equal(np.random.get_state()[1], rng_vorher)  # noqa: NPY002

    def test_spektralradius_haengt_nicht_vom_globalen_zufall_ab(self):
        operator, k, s, _ = _modell((9, 5, 7))
        np.random.seed(1)  # noqa: NPY002
        a = _loeser(operator, k, s)._hierarchie.lambda_max
        np.random.seed(2)  # noqa: NPY002
        b = _loeser(operator, k, s)._hierarchie.lambda_max
        assert a == b


# ---------------------------------------------------------------------------
# Wahl über die Schalterstruktur des Produkts und Einsatz in der Kette
# ---------------------------------------------------------------------------

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def _aufgabe(nelx=17, nely=9, nelz=9, mit_zonen=True) -> Aufgabe:
    """Kragarm über der Grenze GROBSTE_NDOF, damit das Produkt wirklich vergröbert."""
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    i, j, _ = gitter.elementindizes()
    fest = np.zeros(nel, dtype=bool)
    leer = np.zeros(nel, dtype=bool)
    if mit_zonen:
        fest[i == nelx - 1] = True
        leer[(i >= 6) & (i <= 8) & (j >= nely - 3)] = True
    teil = (knoten[:, 0] < 1e-9) & (knoten[:, 2] <= nelz // 2 + 1e-9)
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(aktiv=~(fest | leer), fest=fest, leer=leer),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(teil)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=1.5,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def _ueber_der_grenze() -> FEOperator:
    """Ein Operator knapp über GRENZE_DIREKT_NDOF (12.675 Freiheitsgrade)."""
    gitter = Gitter(24, 12, 12, h_mm=1.0)
    links = np.flatnonzero(gitter.knotenkoordinaten()[:, 0] < 1e-9)
    operator = FEOperator(gitter, steifigkeit(KENNWERTE), gitter.freiheitsgrade(links))
    assert operator.ndof >= GRENZE_DIREKT_NDOF
    return operator


class TestWahl:
    def test_unbekanntes_verfahren_nennt_mehrgitter(self):
        k = sp.identity(30, format="csr")
        with pytest.raises(ValueError, match="'mehrgitter'"):
            waehle_loeser(k, None, "multigrid")

    def test_mehrgitter_ohne_gitterangaben(self):
        k = sp.identity(30, format="csr")
        with pytest.raises(ValueError, match="Mehrgitter"):
            waehle_loeser(k, np.zeros((10, 3)), "mehrgitter")

    def test_operator_verlangt_die_skalierung(self):
        operator, k, _, _ = _modell((5, 3, 3))
        with pytest.raises(ValueError, match="Skalierung"):
            operator.faktorisieren(k, "mehrgitter")

    def test_operator_liefert_mehrgitter_und_haelt_die_struktur(self):
        operator, k, s, f = _modell((17, 9, 9), hohlraum=0.0)
        erster = operator.faktorisieren(k, "mehrgitter", 1e-10, skalierung=s)
        zweiter = operator.faktorisieren(k, "mehrgitter", 1e-10, skalierung=s)
        assert isinstance(erster, mg.MehrgitterLoeser)
        assert erster.struktur is zweiter.struktur
        assert len(erster.stufen_ndof) == 2
        assert f @ erster.solve(f) == pytest.approx(f @ _direkt(k, f), rel=1e-9)

    def test_ohne_skalierung_bleibt_der_standard_amg(self):
        """Wer die Skalierung nicht mitgibt, kann das Mehrgitter nicht bekommen."""
        groesser = _ueber_der_grenze()
        assert isinstance(
            groesser.faktorisieren(groesser.zusammenbauen(np.ones(groesser.nel))), AmgLoeser
        )

    def test_standard_ueber_der_grenze_mit_struktur_ist_mehrgitter(self):
        groesser = _ueber_der_grenze()
        s = np.ones(groesser.nel)
        k = groesser.zusammenbauen(s)
        loeser = waehle_loeser(
            k,
            groesser.gitter.knotenkoordinaten(),
            "automatisch",
            mehrgitter=(groesser.mehrgitterstruktur(), s),
        )
        assert isinstance(loeser, mg.MehrgitterLoeser)

    def test_standard_ueber_der_grenze_ohne_struktur_ist_amg(self):
        groesser = _ueber_der_grenze()
        k = groesser.zusammenbauen(np.ones(groesser.nel))
        loeser = waehle_loeser(k, groesser.gitter.knotenkoordinaten(), "automatisch")
        assert isinstance(loeser, AmgLoeser)

    def test_standard_unter_der_grenze_bleibt_direkt_auch_mit_struktur(self):
        operator, k, s, _ = _modell((9, 5, 5))
        assert operator.ndof < GRENZE_DIREKT_NDOF
        loeser = waehle_loeser(
            k,
            operator.gitter.knotenkoordinaten(),
            "automatisch",
            mehrgitter=(operator.mehrgitterstruktur(), s),
        )
        assert isinstance(loeser, DirekterLoeser)
        assert isinstance(operator.faktorisieren(k, skalierung=s), DirekterLoeser)

    def test_operator_mit_skalierung_waehlt_ueber_der_grenze_das_mehrgitter(self):
        groesser = _ueber_der_grenze()
        s = np.ones(groesser.nel)
        loeser = groesser.faktorisieren(groesser.zusammenbauen(s), skalierung=s)
        assert isinstance(loeser, mg.MehrgitterLoeser)

    def test_amg_erzwingt_weiterhin_amg(self):
        groesser = _ueber_der_grenze()
        s = np.ones(groesser.nel)
        loeser = groesser.faktorisieren(groesser.zusammenbauen(s), "amg", skalierung=s)
        assert isinstance(loeser, AmgLoeser)

    def test_mehrgitter_und_gehaltene_hierarchie_widersprechen_sich(self):
        a = _aufgabe()
        with pytest.raises(ValueError, match="hierarchie_halten"):
            baue_funktionale(a, verfahren="mehrgitter", hierarchie_halten=True)

    def test_standard_und_gehaltene_hierarchie_ueber_der_grenze(self):
        """Keine stille Umschaltung auf AMG: Fehler, der den Ausweg nennt."""
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415

        a = _kragarm()
        assert a.gitter.ndof >= GRENZE_DIREKT_NDOF
        with pytest.raises(ValueError, match="hierarchie_halten") as fehler:
            baue_funktionale(a, hierarchie_halten=True)
        assert "verfahren='amg'" in str(fehler.value)

    def test_gehaltene_hierarchie_mit_amg_bleibt_moeglich(self):
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415

        f = baue_funktionale(_kragarm(), verfahren="amg", hierarchie_halten=True)
        assert f._vorkonditionierer is not None

    def test_gehaltene_hierarchie_unter_der_grenze_bleibt_folgenlos(self):
        """Darunter rechnet der direkte Löser; das Halten wirkt dort nicht."""
        f = baue_funktionale(_aufgabe(), hierarchie_halten=True)
        assert f.operator.ndof < GRENZE_DIREKT_NDOF
        assert f._vorkonditionierer is None


class TestInDerKette:
    """(h) Zustand, Adjungierte, Warmstart und Gradient mit dem neuen Löser."""

    def test_zustand_und_adjungierte_wie_direkt(self):
        a = _aufgabe()
        x = np.random.default_rng(3).uniform(0.3, 0.8, a.zonen.n_aktiv)
        mit = baue_funktionale(a, verfahren="mehrgitter", mit_festigkeit=True)
        ohne = baue_funktionale(a, verfahren="direkt", mit_festigkeit=True)
        w_mg = mit.auswerten(x, strafexponent=3.0, nachfuehren=False)
        w_d = ohne.auswerten(x, strafexponent=3.0, nachfuehren=False)
        assert w_mg.nachgiebigkeit == pytest.approx(w_d.nachgiebigkeit, rel=1e-9)
        assert w_mg.festigkeit[0].wert == pytest.approx(w_d.festigkeit[0].wert, rel=1e-8)
        for g_mg, g_d in (
            (w_mg.d_nachgiebigkeit, w_d.d_nachgiebigkeit),
            (w_mg.d_festigkeit[0], w_d.d_festigkeit[0]),
        ):
            assert np.abs(g_mg - g_d).max() <= 1e-6 * np.abs(g_d).max()

    def test_warmstart_spart_schritte(self):
        a = _aufgabe()
        funktionale = baue_funktionale(
            a, verfahren="mehrgitter", mit_festigkeit=True, warmstart=True, suche_grob=True
        )
        operator = funktionale.operator
        aufrufe: list[tuple[int, bool]] = []
        original = operator.faktorisieren

        def mitschneiden(*args, **kwargs):
            loeser = original(*args, **kwargs)
            echt = loeser.solve

            def solve(b, start=None):
                u = echt(b, start)
                assert loeser.verfahren_zuletzt == "mehrgitter", loeser.rueckfallgrund
                assert len(loeser.stufen_ndof) == 2
                aufrufe.append((loeser.iterationen, start is not None))
                return u

            loeser.solve = solve
            return loeser

        operator.faktorisieren = mitschneiden
        x = np.full(a.zonen.n_aktiv, 0.5)
        funktionale.auswerten(x, strafexponent=3.0)
        funktionale.auswerten(x + 1e-3, strafexponent=3.0)
        # Zustand und Adjungierte je Auswertung, die zweite mit Startvektor.
        assert len(aufrufe) == 4
        assert [mit for _, mit in aufrufe] == [False, False, True, True]
        assert aufrufe[2][0] < aufrufe[0][0]
        assert aufrufe[3][0] < aufrufe[1][0]

    def test_gradient_der_kette_mit_mehrgitter(self):
        """Richtungsableitungen gegen den zentralen Differenzenquotienten.

        Drei zufällige Richtungen statt jeder Komponente: Das Gitter muss über
        GROBSTE_NDOF liegen, damit das Produkt vergröbert, und hat dann gut
        tausend Variablen.
        """
        a = _aufgabe()
        f = baue_funktionale(a, verfahren="mehrgitter", mit_festigkeit=True)
        assert isinstance(f, Funktionale)
        rng = np.random.default_rng(11)
        x = rng.uniform(0.3, 0.7, a.zonen.n_aktiv)
        f.auswerten(x, strafexponent=3.0)
        werte = f.auswerten(x, strafexponent=3.0, nachfuehren=False)
        h = 1e-6
        for _ in range(3):
            d = rng.standard_normal(x.size)
            d /= np.linalg.norm(d)
            auf = f.auswerten(x + h * d, 3.0, nachfuehren=False)
            ab = f.auswerten(x - h * d, 3.0, nachfuehren=False)
            for analytisch, numerisch in (
                (werte.d_nachgiebigkeit @ d, (auf.nachgiebigkeit - ab.nachgiebigkeit) / (2 * h)),
                (
                    werte.d_festigkeit[0] @ d,
                    (auf.festigkeit[0].wert - ab.festigkeit[0].wert) / (2 * h),
                ),
            ):
                assert analytisch == pytest.approx(numerisch, rel=2e-4)

    def test_kette_baut_wie_bisher(self):
        """Nur der Löser wechselt; die Kette ist dieselbe."""
        a = _aufgabe()
        assert len(baue_entwurfskette(a).stufen) == len(
            baue_funktionale(a, verfahren="mehrgitter").kette.stufen
        )


class TestDeckel:
    def test_der_deckel_laesst_der_festigkeitspruefung_platz(self) -> None:
        """Gemessen am Fontblock (26.11.2026, 0,65 mm, 3,05 Mio. Unbekannte): Die
        Festigkeitsprüfung (kalt, 1e-8, binarisiert) braucht 232 / 219 / 142 Mehrgitter-Schritte
        für die drei Stufen. Mit 180 fielen zwei auf AMG zurück: 1821 statt 821 s. Muster wie
        bisher: rund das Dreifache des größten gemessenen Werts; geprüft wird das Doppelte."""
        from voxwerk.fem.mehrgitter import MEHRGITTER_DECKEL

        assert MEHRGITTER_DECKEL >= 2 * 232
