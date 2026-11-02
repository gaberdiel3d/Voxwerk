"""Stufe 1 des Multigrid-Plans: geometrisches Mehrgitter als CG-Vorkonditionierer.

**Historischer Messstand (02.11.2026).** Seit Stufe 2 steht das Verfahren
(elementweises Galerkin, Tschebyschow Grad 3) als Produktcode in
`src/strukturoptimierer/fem/mehrgitter.py`; **dort** ist die gueltige
Herleitung, und dort wird weiterentwickelt. Dieser Spike bleibt unveraendert,
damit die Zahlen in `docs/arbeitsstand.md` ("Geometrischer Multigrid, Stufe 0
und 1") nachrechenbar bleiben, und weil er die verworfene Neudiskretisierung und
den Jacobi-Glaetter als Gegenprobe enthaelt. Nicht als Vorlage benutzen.

Spike, kein Produktcode (`docs/plan_multigrid.md`, Abschnitt 4). Alles hier steht
nur in diesem Spike; das Paket wird benutzt, aber nicht veraendert.

Drei Teile, je ein Unterbefehl:

* ``zustaende`` -- erzeugt die Checkpoints des frueh- und Mittelzustands ueber
  den Produktpfad (`fuehre_lauf_aus`, dieselben Einstellungen wie der frische
  150-Iterationen-Lauf `ergebnisse/amg_150_frisch_*`). Der Spaetzustand ist der
  Checkpoint jenes Laufs selbst (Iteration 150, p = 3, beta = 16).
* ``klein`` -- Korrektheit auf kleinen Gittern mit ungeraden Massen und
  Hohlraeumen: elementweiser Galerkin-Aufbau gegen das Sparse-Produkt
  P^T K P, Neudiskretisierung gegen Galerkin bei homogenem Feld, und die
  PCG-Loesung jeder Variante gegen eine direkte Loesung.
* ``messen`` -- je Zustand eine Iteration des Produktpfads fortsetzen, dabei
  Matrix, rechte Seite und Startvektor von Zustand und Adjungierter
  mitschneiden, und auf **denselben** Systemen AMG und die Mehrgittervarianten
  nacheinander im selben Prozess messen.

Aufruf (PowerShell, aus dem Projektordner):

    & C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe -u spikes\\mg_prototyp.py `
        zustaende --ausgabe <ordner>
    & C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe -u spikes\\mg_prototyp.py klein
    & C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe -u spikes\\mg_prototyp.py `
        messen --ausgabe <ordner> --checkpoint <datei.npz> --name spaet
"""

from __future__ import annotations

import argparse
import gc
import json
import shutil
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from strukturoptimierer.fem.hexaeder import LOKALE_KNOTEN

KONFIG = Path("examples") / ".lauf_claude.yaml"
SPAET_CHECKPOINT = Path("ergebnisse") / "amg_150_frisch_checkpoint.npz"

# Grenze fuer die gröbste Stufe: Es wird vergroebert, bis die Zahl der
# Freiheitsgrade darunter liegt. Beim Bauteil (153 x 27 x 77) ergibt das vier
# Grobstufen (20 x 4 x 10 Elemente, 3.465 Freiheitsgrade).
GROBSTE_NDOF = 5000


# ---------------------------------------------------------------------------
# Gitter, Prolongation, Uebertragung je Kindelement
# ---------------------------------------------------------------------------


def _elementdofs(nelx: int, nely: int, nelz: int) -> np.ndarray:
    """Die 24 Freiheitsgrade je Element (x am schnellsten, wie pyMOTO)."""
    nnx, nny = nelx + 1, nely + 1
    i, j, k = np.meshgrid(np.arange(nelx), np.arange(nely), np.arange(nelz), indexing="ij")
    basis = (i + nnx * (j + nny * k)).transpose(2, 1, 0).ravel()  # Elemente x am schnellsten
    versatz = np.array(
        [a + nnx * (b + nny * c) for a, b, c in ((LOKALE_KNOTEN + 1) // 2).tolist()],
        dtype=np.int64,
    )
    knoten = basis[:, None] + versatz[None, :]  # (nel, 8)
    return (3 * knoten[:, :, None] + np.arange(3)[None, None, :]).reshape(-1, 24)


def _p1d(nel_fein: int) -> sp.csr_matrix:
    """1D-Interpolation von den Grobknoten auf die Feinknoten.

    **Ungerade Masse: aufrunden.** Das Grobgitter hat ceil(n/2) Elemente; bei
    ungeradem n liegt sein letzter Knoten eine Feinkante hinter dem Rand
    (abgeschnittener Rand). Der letzte Feinknoten sitzt dann in der Mitte der
    letzten Grobkante und bekommt je 1/2 von beiden Enden.
    """
    nel_grob = -(-nel_fein // 2)
    i = np.arange(nel_fein + 1)
    links = i // 2
    gerade = (i % 2) == 0
    zeilen = np.concatenate([i[gerade], i[~gerade], i[~gerade]])
    spalten = np.concatenate([links[gerade], links[~gerade], links[~gerade] + 1])
    werte = np.concatenate(
        [np.ones(gerade.sum()), np.full((~gerade).sum(), 0.5), np.full((~gerade).sum(), 0.5)]
    )
    return sp.csr_matrix((werte, (zeilen, spalten)), shape=(nel_fein + 1, nel_grob + 1))


def _prolongation(nelx: int, nely: int, nelz: int) -> sp.csr_matrix:
    """Trilineare Prolongation auf Freiheitsgraden: kron(Pz, Py, Px, I3)."""
    knoten = sp.kron(sp.kron(_p1d(nelz), _p1d(nely)), _p1d(nelx))
    return sp.kron(knoten, sp.identity(3), format="csr")


def _kinduebertragung() -> np.ndarray:
    """T_c (8, 24, 24): Grob-Elementfreiheitsgrade auf die des Kindes c.

    Kind c = a + 2 b + 4 g liegt bei (a, b, g) in {0, 1}^3 im Grobelement.
    Sein lokaler Knoten n mit Lage xi_n in {0, 1}^3 sitzt im Grobelement bei
    (pos + xi_n) / 2; die trilinearen Gewichte der Grobknoten m sind
    prod_d (1 - |x_d - xi_m,d|).
    """
    lage = ((LOKALE_KNOTEN + 1) // 2).astype(np.float64)  # (8, 3)
    t = np.zeros((8, 24, 24))
    for c in range(8):
        pos = lage[c]
        x = (pos[None, :] + lage) / 2.0  # (8 Kindknoten, 3)
        w = np.prod(1.0 - np.abs(x[:, None, :] - lage[None, :, :]), axis=2)  # (n, m)
        for d in range(3):
            t[c, d::3, d::3] = w
    return t


def _kinder(nelx: int, nely: int, nelz: int) -> tuple[np.ndarray, np.ndarray, tuple[int, ...]]:
    """Je Feinelement: Nummer des Grobelements und Lage c darin."""
    i, j, k = np.meshgrid(np.arange(nelx), np.arange(nely), np.arange(nelz), indexing="ij")
    i, j, k = (a.transpose(2, 1, 0).ravel() for a in (i, j, k))
    grob = tuple(-(-n // 2) for n in (nelx, nely, nelz))
    eltern = i // 2 + grob[0] * (j // 2 + grob[1] * (k // 2))
    lage = (i % 2) + 2 * (j % 2) + 4 * (k % 2)
    return eltern, lage, grob


class Muster:
    """Festes Nichtnullmuster eines Gitters; je Aufbau nur der Wertevektor.

    Die Zuordnung jedes Elementeintrags auf seinen Platz in der CSR-Matrix
    entsteht einmal (Sortierschluessel, `searchsorted`); ein Aufbau ist danach
    ein `bincount` ueber die Elementwerte.
    """

    def __init__(self, edofs: np.ndarray, ndof: int) -> None:
        zeilen = np.repeat(edofs, 24, axis=1).ravel()
        spalten = np.tile(edofs, (1, 24)).ravel()
        muster = sp.csr_matrix(
            (np.ones(zeilen.size, dtype=np.int8), (zeilen, spalten)), shape=(ndof, ndof)
        )
        muster.sum_duplicates()
        muster.sort_indices()
        schluessel = np.repeat(np.arange(ndof, dtype=np.int64), np.diff(muster.indptr))
        schluessel = schluessel * ndof + muster.indices
        self.platz = np.searchsorted(schluessel, zeilen.astype(np.int64) * ndof + spalten)
        self.indptr = muster.indptr
        self.indices = muster.indices
        self.ndof = ndof
        self.nnz = int(muster.nnz)

    def matrix(self, elementwerte: np.ndarray) -> sp.csr_matrix:
        """elementwerte: (nel, 24, 24) oder (nel, 576)."""
        daten = np.bincount(self.platz, weights=elementwerte.ravel(), minlength=self.nnz)
        return sp.csr_matrix((daten, self.indices, self.indptr), shape=(self.ndof, self.ndof))


@dataclass
class Gitterstufe:
    """Eine Stufe der Hierarchie mit allem, was fest ist (je Aufgabe einmal)."""

    abmessungen: tuple[int, int, int]
    edofs: np.ndarray
    muster: Muster | None
    # Uebertragung zur naechstfeineren Stufe (None auf der feinsten).
    p: sp.csr_matrix | None = None
    eltern: np.ndarray | None = None  # je Element der feineren Stufe
    lage: np.ndarray | None = None
    gesperrt: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=bool))

    @property
    def ndof(self) -> int:
        nx, ny, nz = self.abmessungen
        return 3 * (nx + 1) * (ny + 1) * (nz + 1)

    @property
    def nel(self) -> int:
        nx, ny, nz = self.abmessungen
        return nx * ny * nz


def _koinzident(fein: tuple[int, int, int], gesperrt_fein: np.ndarray) -> np.ndarray:
    """Sperrung der Grobknoten fuer die Neudiskretisierung.

    Ein Grob-Freiheitsgrad ist gesperrt, wenn der Feinknoten an derselben Stelle
    es ist; Grobknoten hinter dem Rand nehmen den naechsten Feinknoten.
    """
    nx, ny, nz = fein
    grob = tuple(-(-n // 2) for n in fein)
    ix = np.minimum(2 * np.arange(grob[0] + 1), nx)
    iy = np.minimum(2 * np.arange(grob[1] + 1), ny)
    iz = np.minimum(2 * np.arange(grob[2] + 1), nz)
    kz, ky, kx = np.meshgrid(iz, iy, ix, indexing="ij")
    knoten = (kx + (nx + 1) * (ky + (ny + 1) * kz)).ravel()
    maske = gesperrt_fein.reshape(-1, 3)
    return maske[knoten].ravel()


def baue_stufen(
    abmessungen: tuple[int, int, int],
    edofs_fein: np.ndarray,
    gesperrt: np.ndarray,
    grobste_ndof: int = GROBSTE_NDOF,
) -> list[Gitterstufe]:
    """Die feste Hierarchie: Gitter, Muster, Prolongationen (einmal je Aufgabe).

    `gesperrt` ist die Feinsperrung (bool je Freiheitsgrad). Die Zeilen der
    Prolongation an gesperrten Fein-Freiheitsgraden werden genullt: Die
    Korrektur darf dort nichts aendern. Welche Grob-Freiheitsgrade gesperrt
    sind, haengt an der Variante und wird beim Aufbau entschieden.
    """
    stufen = [Gitterstufe(abmessungen, edofs_fein, None, gesperrt=gesperrt)]
    while stufen[-1].ndof > grobste_ndof and max(stufen[-1].abmessungen) > 1:
        fein = stufen[-1]
        eltern, lage, grob = _kinder(*fein.abmessungen)
        edofs = _elementdofs(*grob)
        ndof = 3 * (grob[0] + 1) * (grob[1] + 1) * (grob[2] + 1)
        p = _prolongation(*fein.abmessungen)
        stufen.append(Gitterstufe(grob, edofs, Muster(edofs, ndof), p=p, eltern=eltern, lage=lage))
    return stufen


# ---------------------------------------------------------------------------
# Grobmatrizen je Iteration: Galerkin elementweise oder Neudiskretisierung
# ---------------------------------------------------------------------------


@dataclass
class Hierarchie:
    """Was je Iteration neu entsteht: Matrizen, Diagonalen, Glaetterdaten."""

    matrizen: list[sp.csr_matrix]
    prolongationen: list[sp.csr_matrix]  # p[l] bildet Stufe l+1 auf Stufe l ab
    restriktionen: list[sp.csr_matrix]
    diagonalen_inv: list[np.ndarray]
    grob_lu: Any
    lambda_max: list[float]
    zeiten: dict[str, float]

    def speicher_bytes(self) -> int:
        summe = 0
        for a in self.matrizen[1:] + self.prolongationen + self.restriktionen:
            summe += int(a.data.nbytes + a.indices.nbytes + a.indptr.nbytes)
        summe += sum(int(d.nbytes) for d in self.diagonalen_inv)
        return summe


def _maske_p(p: sp.csr_matrix, fein_gesperrt: np.ndarray, grob_tot: np.ndarray) -> sp.csr_matrix:
    """Nullt Zeilen gesperrter Fein- und Spalten toter Grob-Freiheitsgrade."""
    zeilen = sp.diags((~fein_gesperrt).astype(np.float64))
    spalten = sp.diags((~grob_tot).astype(np.float64))
    q = (zeilen @ p @ spalten).tocsr()
    q.eliminate_zeros()
    return q


def _sperren(a: sp.csr_matrix, gesperrt: np.ndarray) -> sp.csr_matrix:
    """Zeile und Spalte null, 1 auf der Diagonalen -- wie pyMOTO es fein tut."""
    frei = sp.diags((~gesperrt).astype(np.float64))
    return (frei @ a @ frei + sp.diags(gesperrt.astype(np.float64))).tocsr()


def baue_hierarchie(
    stufen: list[Gitterstufe],
    k_fein: sp.csr_matrix,
    skalierung: np.ndarray,
    ke: np.ndarray,
    variante: str,
    glaetter: str,
    keim: int,
) -> Hierarchie:
    """Grobmatrizen, Diagonalen, Spektralradien und die Zerlegung der Grobstufe.

    variante "galerkin": exakt P^T K P, aber elementweise -- weil die
    Feinraeume geschachtelt sind, ist die Grobelementmatrix
    sum_c T_c^T K_kind T_c; an Elementen mit gesperrten Freiheitsgraden wird
    die Sperrmaske D_e vorher angewandt (dort D_e K_e D_e). Gegen das
    Sparse-Produkt geprueft im Unterbefehl ``klein``.

    variante "neu": Neudiskretisierung. Der Steifigkeitsfaktor s = E_min +
    rho^p (1 - E_min) wird ueber die acht Kinder gemittelt (fehlende Kinder
    hinter dem abgeschnittenen Rand zaehlen 0, das Mittel ist also der
    Volumenanteil), die Elementmatrix waechst mit der Kante (K_e ~ h).
    Sperrung der Grobknoten: koinzidenter Feinknoten (`_koinzident`).
    """
    zeiten: dict[str, float] = {}
    t = _kinduebertragung()
    matrizen = [k_fein]
    prolong: list[sp.csr_matrix] = []
    restr: list[sp.csr_matrix] = []
    gesperrt = [stufen[0].gesperrt]
    beginn = time.perf_counter()

    if variante == "galerkin":
        # Elementmatrizen der feinsten Stufe mit Sperrmaske, nur wo noetig.
        edofs = stufen[0].edofs
        frei_e = ~stufen[0].gesperrt[edofs]  # (nel, 24)
        betroffen = np.flatnonzero(~frei_e.all(axis=1))
        # Kinduebertragungen mit K_e: M_c = T_c^T K_e T_c, fuer alle ungesperrten.
        m = np.einsum("cia,ij,cjb->cab", t, ke, t).reshape(8, 576)
        elemente = None  # (nel_stufe, 24, 24) der aktuellen Stufe, ab Stufe 1
        for nummer in range(1, len(stufen)):
            stufe = stufen[nummer]
            if nummer == 1:
                gewichte = np.zeros((stufe.nel, 8))
                gewichte[stufe.eltern, stufe.lage] = skalierung
                gewichte[stufe.eltern[betroffen], stufe.lage[betroffen]] = 0.0
                neu = (gewichte @ m).reshape(-1, 24, 24)
                # Elemente mit gesperrten Freiheitsgraden: T^T (D K_e D) T.
                if betroffen.size:
                    d = frei_e[betroffen].astype(np.float64)
                    kd = skalierung[betroffen, None, None] * (d[:, :, None] * ke * d[:, None, :])
                    tc = t[stufe.lage[betroffen]]
                    beitrag = np.einsum("eia,eij,ejb->eab", tc, kd, tc)
                    np.add.at(neu, stufe.eltern[betroffen], beitrag)
            else:
                neu = np.zeros((stufe.nel, 24, 24))
                for c in range(8):
                    kinder = np.flatnonzero(stufe.lage == c)
                    if kinder.size == 0:
                        continue
                    tc = t[c]
                    beitrag = tc.T @ elemente[kinder] @ tc
                    neu[stufe.eltern[kinder]] += beitrag  # Eltern je Lage eindeutig
            elemente = neu
            a = stufe.muster.matrix(elemente)
            # Tote Grob-Freiheitsgrade: Spalte von D P ist null.
            p_roh = _maske_p(stufe.p, gesperrt[-1], np.zeros(stufe.ndof, dtype=bool))
            tot = np.asarray(abs(p_roh).sum(axis=0)).ravel() == 0.0
            p = _maske_p(stufe.p, gesperrt[-1], tot)
            diagonale = a.diagonal()
            a = (a + sp.diags(np.where(diagonale == 0.0, 1.0, 0.0))).tocsr()
            gesperrt.append(tot)
            matrizen.append(a)
            prolong.append(p)
            restr.append(p.T.tocsr())
    elif variante == "neu":
        faktor = skalierung
        for nummer in range(1, len(stufen)):
            stufe = stufen[nummer]
            fein = stufen[nummer - 1]
            summe = np.zeros(stufe.nel)
            np.add.at(summe, stufe.eltern, faktor)
            faktor = summe / 8.0
            kante = 2.0**nummer
            a = stufe.muster.matrix(faktor[:, None] * (kante * ke).ravel()[None, :])
            gesperrt_grob = _koinzident(fein.abmessungen, gesperrt[-1])
            a = _sperren(a, gesperrt_grob)
            p = _maske_p(stufe.p, gesperrt[-1], gesperrt_grob)
            gesperrt.append(gesperrt_grob)
            matrizen.append(a)
            prolong.append(p)
            restr.append(p.T.tocsr())
    else:
        raise ValueError(f"Unbekannte Variante '{variante}'.")
    zeiten["grobmatrizen_s"] = time.perf_counter() - beginn

    beginn = time.perf_counter()
    diagonalen_inv = []
    for a in matrizen[:-1]:
        d = a.diagonal()
        if np.any(d <= 0.0):
            raise ValueError("Eine Stufe hat eine Diagonale ohne positive Werte.")
        diagonalen_inv.append(1.0 / d)
    zeiten["diagonalen_s"] = time.perf_counter() - beginn

    beginn = time.perf_counter()
    # Fuer beide Glaetter: Tschebyschow braucht das Intervall, Jacobi die
    # Daempfung (siehe JACOBI_OMEGA_FAKTOR). Fester Keim wie LOESER_KEIM.
    lambda_max = []
    rng = np.random.default_rng(keim)
    for a, dinv in zip(matrizen[:-1], diagonalen_inv, strict=True):
        lambda_max.append(_lambda_max(a, dinv, rng))
    zeiten["spektralradius_s"] = time.perf_counter() - beginn

    beginn = time.perf_counter()
    grob = matrizen[-1].tocsc()
    grob_lu = splu(grob)
    zeiten["grobzerlegung_s"] = time.perf_counter() - beginn
    return Hierarchie(matrizen, prolong, restr, diagonalen_inv, grob_lu, lambda_max, zeiten)


# Lanczos-Schritte fuer den groessten Eigenwert von D^-1 A und der Zuschlag
# darauf. Lanczos naehert lambda_max von unten; 1,1 haelt den Tschebyschow-
# Glaetter sicher oberhalb.
LANCZOS_SCHRITTE = 12
LAMBDA_ZUSCHLAG = 1.1
# Daempfung des Jacobi-Glaetters: omega = 4 / (3 lambda_max), der uebliche
# glaettungsoptimale Wert. **Nicht** fest 0,6 wie bei Amir, Aage und Lazarov
# (2014): Im Vortest (halbiertes Spaetfeld, transversal isotroper
# Testwerkstoff) lag lambda_max(D^-1 A) auf der feinsten Stufe bei rund 3,8;
# mit omega = 0,6 ist omega lambda > 2, Jacobi verstaerkt die hohen Moden, und
# die Neudiskretisierung kam mit 2000 CG-Schritten nicht an.
JACOBI_OMEGA_FAKTOR = 4.0 / 3.0
# Untere Grenze des Tschebyschow-Intervalls als Anteil von lambda_max (der
# uebliche Wert, auch die Vorgabe von pyamg).
CHEBY_UNTEN = 1.0 / 30.0


def _lambda_max(a: sp.csr_matrix, dinv: np.ndarray, rng: np.random.Generator) -> float:
    """Groesster Eigenwert von D^-1 A ueber Lanczos auf D^-1/2 A D^-1/2."""
    s = np.sqrt(dinv)
    v = rng.standard_normal(a.shape[0])
    v /= np.linalg.norm(v)
    alpha, beta = [], []
    v_alt = np.zeros_like(v)
    b = 0.0
    for _ in range(LANCZOS_SCHRITTE):
        w = s * (a @ (s * v)) - b * v_alt
        al = float(w @ v)
        w -= al * v
        alpha.append(al)
        b = float(np.linalg.norm(w))
        if b == 0.0:
            break
        beta.append(b)
        v_alt, v = v, w / b
    n = len(alpha)
    tri = np.diag(alpha) + np.diag(beta[: n - 1], 1) + np.diag(beta[: n - 1], -1)
    return float(np.linalg.eigvalsh(tri).max()) * LAMBDA_ZUSCHLAG


# ---------------------------------------------------------------------------
# Glaetter und V-Zyklus
# ---------------------------------------------------------------------------


@dataclass
class Zyklus:
    """Der V-Zyklus als Vorkonditionierer; zaehlt Anwendungen und Zeit."""

    h: Hierarchie
    glaetter: str
    schritte: int  # Jacobi: Glaettungsschritte je Seite; cheby: Polynomgrad
    anwendungen: int = 0
    sekunden: float = 0.0

    def _glaette(self, stufe: int, x: np.ndarray | None, b: np.ndarray) -> np.ndarray:
        a = self.h.matrizen[stufe]
        dinv = self.h.diagonalen_inv[stufe]
        if self.glaetter == "jacobi":
            omega = JACOBI_OMEGA_FAKTOR / self.h.lambda_max[stufe]
            for _ in range(self.schritte):
                if x is None:
                    x = omega * dinv * b
                else:
                    x = x + omega * dinv * (b - a @ x)
            return x
        # Tschebyschow auf D^-1 A im Intervall [lmax/30, lmax] (Saad, Alg. 12.1).
        lmax = self.h.lambda_max[stufe]
        lmin = lmax * CHEBY_UNTEN
        theta, delta = 0.5 * (lmax + lmin), 0.5 * (lmax - lmin)
        sigma = theta / delta
        rho = 1.0 / sigma
        r = b.copy() if x is None else b - a @ x
        d = dinv * r / theta
        x = d.copy() if x is None else x + d
        for _ in range(self.schritte - 1):
            r -= a @ d
            rho_neu = 1.0 / (2.0 * sigma - rho)
            d = rho_neu * rho * d + (2.0 * rho_neu / delta) * (dinv * r)
            x += d
            rho = rho_neu
        return x

    def _v(self, stufe: int, b: np.ndarray) -> np.ndarray:
        if stufe == len(self.h.matrizen) - 1:
            return self.h.grob_lu.solve(b)
        a = self.h.matrizen[stufe]
        x = self._glaette(stufe, None, b)
        r = b - a @ x
        x = x + self.h.prolongationen[stufe] @ self._v(stufe + 1, self.h.restriktionen[stufe] @ r)
        return self._glaette(stufe, x, b)

    def __call__(self, r: np.ndarray) -> np.ndarray:
        beginn = time.perf_counter()
        z = self._v(0, r)
        self.sekunden += time.perf_counter() - beginn
        self.anwendungen += 1
        return z


# Schrittdeckel fuer das Mehrgitter-CG im Spike. AMG braucht bei 1e-8 kalt
# rund 50 bis 60 Schritte; wer das Fuenffache braucht, ist als Variante erledigt.
MG_MAXIT = 300


def pcg(
    a: sp.csr_matrix,
    b: np.ndarray,
    m: Callable[[np.ndarray], np.ndarray],
    x0: np.ndarray | None,
    toleranz: float,
    maxit: int = MG_MAXIT,
) -> tuple[np.ndarray, int, str]:
    """Vorkonditioniertes CG; Abbruch bei ||r|| <= tol ||b|| (wie scipy, pyamg).

    Gibt (x, Schritte, Grund) zurueck; Grund ist "konvergiert", "deckel" oder
    "indefinit" (r^T M r <= 0: der Vorkonditionierer ist nicht positiv
    definit, CG ist dann nicht mehr definiert).
    """
    x = np.zeros_like(b) if x0 is None else x0.astype(np.float64, copy=True)
    r = b - a @ x
    norm_b = float(np.linalg.norm(b))
    grenze = toleranz * norm_b
    if float(np.linalg.norm(r)) <= grenze:
        return x, 0, "konvergiert"
    z = m(r)
    p = z.copy()
    rz = float(r @ z)
    if rz <= 0.0:
        return x, 0, "indefinit"
    for k in range(1, maxit + 1):
        q = a @ p
        alpha = rz / float(p @ q)
        x += alpha * p
        r -= alpha * q
        if float(np.linalg.norm(r)) <= grenze:
            return x, k, "konvergiert"
        z = m(r)
        rz_neu = float(r @ z)
        if rz_neu <= 0.0:
            return x, k, "indefinit"
        p = z + (rz_neu / rz) * p
        rz = rz_neu
    return x, maxit, "deckel"


# ---------------------------------------------------------------------------
# Unterbefehl "klein": Korrektheit
# ---------------------------------------------------------------------------


def _ke_klein() -> np.ndarray:
    """Elementmatrix eines transversal isotropen Testwerkstoffs, Kante 1 mm."""
    from strukturoptimierer.fem.hexaeder import elementsteifigkeit
    from strukturoptimierer.material.orthotrop import OrthotropeKennwerte, steifigkeit

    return elementsteifigkeit(steifigkeit(OrthotropeKennwerte(2000.0, 1600.0, 0.35, 0.3, 700.0)), 1)


def _kleine_aufgabe(abm: tuple[int, int, int], keim: int):
    """Kragbalken mit Hohlraeumen; links eingespannt nur auf einem Teil der Flaeche."""
    nx, ny, nz = abm
    ke = _ke_klein()
    edofs = _elementdofs(nx, ny, nz)
    rng = np.random.default_rng(keim)
    rho = np.where(rng.random(nx * ny * nz) < 0.35, 0.0, 1.0)
    # ein durchgehender Steg, damit die Last ankommt; der Rest hat Loecher
    i, j, k = np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing="ij")
    i, j, k = (q.transpose(2, 1, 0).ravel() for q in (i, j, k))
    rho[(j == ny // 2) & (k == nz // 2)] = 1.0
    rho[i == 0] = 1.0
    s = 1e-9 + rho**3 * (1 - 1e-9)
    ndof = 3 * (nx + 1) * (ny + 1) * (nz + 1)
    muster = Muster(edofs, ndof)
    k0 = muster.matrix(s[:, None] * ke.ravel()[None, :])
    knoten_i = np.arange(ndof // 3) % (nx + 1)
    knoten_j = (np.arange(ndof // 3) // (nx + 1)) % (ny + 1)
    # Facettenregel nachgestellt: nur ein Teil der Stirnflaeche, nicht die Ebene.
    lager = (knoten_i == 0) & (knoten_j <= ny // 2)
    gesperrt = np.repeat(lager, 3)
    f = np.zeros(ndof)
    last = np.flatnonzero(knoten_i == nx)[::3]
    f[3 * last + 2] = -1.0
    f[gesperrt] = 0.0
    k = _sperren(k0, gesperrt)
    return k, f, s, ke, edofs, gesperrt


def befehl_klein(_args: argparse.Namespace) -> int:
    ergebnisse: dict[str, Any] = {}
    for abm in ((7, 5, 9), (11, 3, 5), (13, 9, 7)):
        k, f, s, ke, edofs, gesperrt = _kleine_aufgabe(abm, keim=abm[0])
        stufen = baue_stufen(abm, edofs, gesperrt, grobste_ndof=200)
        # 1) Elementweiser Galerkin gegen das Sparse-Produkt P^T K P.
        h = baue_hierarchie(stufen, k, s, ke, "galerkin", "jacobi", keim=0)
        a = k
        abw = []
        for nummer, p in enumerate(h.prolongationen):
            produkt = (p.T @ a @ p).tocsr()
            d = produkt.diagonal()
            produkt = (produkt + sp.diags(np.where(d == 0.0, 1.0, 0.0))).tocsr()
            unterschied = abs(produkt - h.matrizen[nummer + 1]).max()
            abw.append(float(unterschied / abs(produkt).max()))
            a = produkt
        # 2) Neudiskretisierung gegen Galerkin bei homogenem Feld, ohne Sperrung.
        stufen_frei = baue_stufen(abm, edofs, np.zeros_like(gesperrt), grobste_ndof=200)
        eins = np.ones_like(s)
        k_eins = Muster(edofs, k.shape[0]).matrix(eins[:, None] * ke.ravel()[None, :])
        hg = baue_hierarchie(stufen_frei, k_eins, eins, ke, "galerkin", "jacobi", keim=0)
        hn = baue_hierarchie(stufen_frei, k_eins, eins, ke, "neu", "jacobi", keim=0)
        homogen = [
            float(abs(g - n).max() / abs(g).max())
            for g, n in zip(hg.matrizen[1:], hn.matrizen[1:], strict=True)
        ]
        # Hinweis: Grobknoten hinter dem abgeschnittenen Rand sehen bei
        # Galerkin nur halbe Elemente, bei der Neudiskretisierung mit s = 1/2
        # gemittelt -- bei ungeraden Massen sind die Matrizen deshalb nur im
        # Inneren gleich. Verglichen wird daher zusaetzlich ein gerades Gitter.
        # 3) PCG jeder Variante gegen die direkte Loesung.
        u_direkt = splu(k.tocsc()).solve(f)
        loesungen = {}
        for variante in ("galerkin", "neu"):
            for glaetter, schritte in (("jacobi", 2), ("cheby", 3)):
                h = baue_hierarchie(stufen, k, s, ke, variante, glaetter, keim=0)
                zyk = Zyklus(h, glaetter, schritte)
                u, it, _ = pcg(k, f, zyk, None, 1e-10)
                fehler = float(np.linalg.norm(u - u_direkt) / np.linalg.norm(u_direkt))
                rest = float(np.linalg.norm(k @ u - f) / np.linalg.norm(f))
                loesungen[f"{variante}_{glaetter}"] = {
                    "cg_schritte": it,
                    "fehler_gegen_direkt": fehler,
                    "residuum": rest,
                    "c_rel": float(f @ u / (f @ u_direkt) - 1.0),
                }
        ergebnisse[str(abm)] = {
            "stufen": [st.abmessungen for st in stufen],
            "galerkin_elementweise_gegen_produkt": abw,
            "neu_gegen_galerkin_homogen": homogen,
            "loesungen": loesungen,
        }
        print(abm, json.dumps(ergebnisse[str(abm)], indent=1), flush=True)
    # Gerades Gitter: dort muessen Neudiskretisierung und Galerkin homogen gleich sein.
    abm = (8, 4, 8)
    edofs = _elementdofs(*abm)
    ndof = 3 * 9 * 5 * 9
    ke = _ke_klein()
    stufen = baue_stufen(abm, edofs, np.zeros(ndof, dtype=bool), grobste_ndof=50)
    eins = np.ones(edofs.shape[0])
    k_eins = Muster(edofs, ndof).matrix(eins[:, None] * ke.ravel()[None, :])
    hg = baue_hierarchie(stufen, k_eins, eins, ke, "galerkin", "jacobi", keim=0)
    hn = baue_hierarchie(stufen, k_eins, eins, ke, "neu", "jacobi", keim=0)
    gerade = [
        float(abs(g - n).max() / abs(g).max())
        for g, n in zip(hg.matrizen[1:], hn.matrizen[1:], strict=True)
    ]
    ergebnisse["gerade_8x4x8_neu_gegen_galerkin"] = gerade
    print("gerade 8x4x8, neu gegen galerkin:", gerade, flush=True)
    return 0


# ---------------------------------------------------------------------------
# Unterbefehl "zustaende": Checkpoints frueh und Mitte ueber den Produktpfad
# ---------------------------------------------------------------------------


def _aufgabe():
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    konf = replace(lies_konfiguration(Path.cwd() / KONFIG), voxelgroesse_mm=1.0)
    return baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe


def _fortsetzen(checkpoint: Path | None) -> dict[str, Any]:
    from strukturoptimierer.optimize.schleife import lies_checkpoint

    if checkpoint is None:
        return {}
    stand = lies_checkpoint(checkpoint)
    return {
        "start": stand.x,
        "erste_iteration": stand.iteration,
        "bezug": stand.bezug,
        "optimiererzustand": stand.zustand,
        "normierungen": stand.normierungen,
        "warmstartvektoren": stand.warmstart,
    }


# Iterationen der Zustaende: frueh p = 1, beta = 1; Mitte p = 3, beta = 4
# (zehn Iterationen nach dem beta-Sprung bei 50, nicht direkt danach).
FRUEH = 3
MITTE = 60


def befehl_zustaende(args: argparse.Namespace) -> int:
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import Konstanten

    ausgabe: Path = args.ausgabe
    ausgabe.mkdir(parents=True, exist_ok=True)
    aufgabe = _aufgabe()
    vorher = None
    for name, bis in (("frueh", FRUEH), ("mitte", MITTE)):
        ziel = ausgabe / f"{name}_checkpoint.npz"
        if ziel.exists():
            print(f"{ziel} liegt schon vor.", flush=True)
            vorher = ziel
            continue
        arbeit = ausgabe / "lauf_checkpoint.npz"
        if vorher is not None:
            shutil.copyfile(vorher, arbeit)
        beginn = time.perf_counter()
        fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=bis),
            mit_festigkeit=True,
            protokoll_datei=ausgabe / "lauf_verlauf.jsonl",
            checkpoint_datei=arbeit,
            checkpoint_alle=10,
            kennung={"spike": "mg_prototyp"},
            **_fortsetzen(vorher),
        )
        shutil.move(arbeit, ziel)
        print(f"{name}: bis Iteration {bis} in {time.perf_counter() - beginn:.0f} s", flush=True)
        vorher = ziel
        gc.collect()
    return 0


# ---------------------------------------------------------------------------
# Unterbefehl "messen"
# ---------------------------------------------------------------------------


@dataclass
class System:
    name: str
    b: np.ndarray
    x0: np.ndarray | None


def _mitschneiden(checkpoint: Path) -> tuple[Any, sp.csr_matrix, list[System], dict[str, Any]]:
    """Eine Iteration des Produktpfads ab `checkpoint`; Systeme mitschneiden."""
    from strukturoptimierer.fem import loeser as loeser_modul
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import Konstanten

    aufgabe = _aufgabe()
    fortsetzung = _fortsetzen(checkpoint)
    ab = fortsetzung["erste_iteration"]
    mitschnitt: dict[str, Any] = {
        "matrix": None,
        "erster": None,
        "systeme": [],
        "amg_produkt": [],
        "amg_schluss": [],
    }
    original_init = loeser_modul.AmgLoeser.__init__
    original_solve = loeser_modul.AmgLoeser.solve

    def init(self, k, *a, **kw):
        if mitschnitt["matrix"] is None:
            mitschnitt["matrix"] = k
            mitschnitt["erster"] = self
        original_init(self, k, *a, **kw)

    def solve(self, rechte_seite, start=None):
        u = original_solve(self, rechte_seite, start)
        # **Nur der erste Loeser.** Nach der letzten Iteration wertet die
        # Schleife den Entwurf nach dem MMA-Schritt noch einmal aus
        # (`schleife.py`, Schlussauswertung) -- mit einer anderen Matrix. Im
        # ersten Versuch landeten diese Loesungen mit in der Liste.
        if self is not mitschnitt["erster"]:
            mitschnitt["amg_schluss"].append({"krylov": self.iterationen})
            return u
        nummer = len(mitschnitt["systeme"])
        name = "zustand" if nummer == 0 else "adjungiert"
        mitschnitt["systeme"].append(
            System(name, np.array(rechte_seite), None if start is None else np.array(start))
        )
        mitschnitt["amg_produkt"].append({"krylov": self.iterationen, "residuum": self.residuum})
        return u

    loeser_modul.AmgLoeser.__init__ = init
    loeser_modul.AmgLoeser.solve = solve
    try:
        konst = Konstanten(max_iterationen=ab + 1)
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=konst,
            mit_festigkeit=True,
            kennung={"spike": "mg_prototyp"},
            **fortsetzung,
        )
    finally:
        loeser_modul.AmgLoeser.__init__ = original_init
        loeser_modul.AmgLoeser.solve = original_solve
    zeile = lauf.ergebnis.protokoll[-1]
    info = {
        "iteration": ab,
        "strafexponent": konst.strafexponent(ab),
        "beta": konst.beta(ab),
        "grauanteil": zeile.grauanteil,
        "nachgiebigkeit": zeile.nachgiebigkeit,
        "amg_im_produktpfad": mitschnitt["amg_produkt"],
        "amg_schlussauswertung": mitschnitt["amg_schluss"],
    }
    # Dieselbe Dichte, aus der die Matrix stammt: die der Kette nach forward.
    skalierung = None
    dichte = lauf.funktionale.kette.forward(fortsetzung["start"])
    from strukturoptimierer.fem.operator import simp_skalierung

    skalierung = simp_skalierung(dichte, strafexponent=konst.strafexponent(ab))
    k_neu = lauf.funktionale.operator.zusammenbauen(skalierung)
    diff = abs(k_neu - mitschnitt["matrix"]).max()
    info["matrix_nachgebaut_abweichung"] = float(diff)
    operator = lauf.funktionale.operator
    del lauf
    gc.collect()
    return (aufgabe, operator, skalierung), mitschnitt["matrix"], mitschnitt["systeme"], info


def _marken(wiederholung: int, system: System) -> list[tuple[float, np.ndarray | None, str]]:
    """Was je Wiederholung geloest wird.

    Jede Wiederholung: Suchtoleranz 1e-4 mit dem Warmstart des Produktpfads (das
    ist die Abnahmegroesse). Nur in der ersten zusaetzlich 1e-8 kalt -- die
    Schrittzahl ist deterministisch, die Zeit dafuer zaehlt nicht zur Abnahme.
    """
    marken = [(1e-4, system.x0, "1e-4_warm")]
    if wiederholung == 0:
        marken.append((1e-8, None, "1e-8_kalt"))
    return marken


def _residuum(k: sp.csr_matrix, u: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(k @ u - b) / np.linalg.norm(b))


def _messe_amg(k, moden, systeme, wiederholungen):
    import pyamg

    from strukturoptimierer.fem.loeser import LOESER_KEIM

    laeufe = []
    for wiederholung in range(wiederholungen):
        gc.collect()
        zustand = np.random.get_state()  # noqa: NPY002
        try:
            np.random.seed(LOESER_KEIM)  # noqa: NPY002
            beginn = time.perf_counter()
            hier = pyamg.smoothed_aggregation_solver(k, B=moden)
            aufbau = time.perf_counter() - beginn
        finally:
            np.random.set_state(zustand)  # noqa: NPY002
        lauf: dict[str, Any] = {"aufbau_s": aufbau, "systeme": {}}
        for system in systeme:
            werte: dict[str, Any] = {}
            for tol, x0, marke in _marken(wiederholung, system):
                verlauf: list[float] = []
                beginn = time.perf_counter()
                u = hier.solve(
                    system.b, x0=x0, tol=tol, accel="cg", residuals=verlauf, maxiter=2000
                )
                sek = time.perf_counter() - beginn
                werte[marke] = {
                    "cg": len(verlauf) - 1,
                    "loesen_s": sek,
                    "residuum": _residuum(k, u, system.b),
                    "c": float(system.b @ u),
                }
            if wiederholung == 0:
                # Zeit je V-Zyklus: fuenf Anwendungen des Vorkonditionierers.
                m = hier.aspreconditioner(cycle="V")
                beginn = time.perf_counter()
                for _ in range(5):
                    m @ system.b
                werte["anwendung_s"] = (time.perf_counter() - beginn) / 5
            lauf["systeme"][system.name] = werte
        lauf["speicher_bytes"] = _amg_speicher(hier)
        laeufe.append(lauf)
        del hier
    return laeufe


def _amg_speicher(hier) -> int:
    summe = 0
    for ebene in hier.levels[1:]:
        for name in ("A", "P", "R"):
            feld = getattr(ebene, name, None)
            if feld is not None and hasattr(feld, "data"):
                summe += int(feld.data.nbytes + feld.indices.nbytes + feld.indptr.nbytes)
    for ebene in hier.levels[:1]:
        for name in ("P", "R"):
            feld = getattr(ebene, name, None)
            if feld is not None and hasattr(feld, "data"):
                summe += int(feld.data.nbytes + feld.indices.nbytes + feld.indptr.nbytes)
    return summe


VARIANTEN = (
    ("galerkin", "jacobi", 2),
    ("galerkin", "cheby", 2),
    ("galerkin", "cheby", 3),
    ("neu", "jacobi", 2),
    ("neu", "cheby", 3),
)


def _messe_mg(k, stufen, skalierung, ke, systeme, variante, glaetter, schritte, wiederholungen):
    from strukturoptimierer.fem.loeser import LOESER_KEIM

    laeufe = []
    for wiederholung in range(wiederholungen):
        gc.collect()
        beginn = time.perf_counter()
        h = baue_hierarchie(stufen, k, skalierung, ke, variante, glaetter, keim=LOESER_KEIM)
        aufbau = time.perf_counter() - beginn
        lauf: dict[str, Any] = {
            "aufbau_s": aufbau,
            "aufbau_teile_s": h.zeiten,
            "lambda_max": h.lambda_max,
            "speicher_bytes": h.speicher_bytes(),
            "stufen_ndof": [a.shape[0] for a in h.matrizen],
            "systeme": {},
        }
        for system in systeme:
            werte: dict[str, Any] = {}
            for tol, x0, marke in _marken(wiederholung, system):
                zyk = Zyklus(h, glaetter, schritte)
                beginn = time.perf_counter()
                u, it, grund = pcg(k, system.b, zyk, x0, tol)
                sek = time.perf_counter() - beginn
                werte[marke] = {
                    "cg": it,
                    "grund": grund,
                    "loesen_s": sek,
                    "anwendung_s": zyk.sekunden / max(zyk.anwendungen, 1),
                    "residuum": _residuum(k, u, system.b),
                    "c": float(system.b @ u),
                }
            lauf["systeme"][system.name] = werte
        laeufe.append(lauf)
        del h
    return laeufe


def _spitzenspeicher(funktion: Callable[[], Any]) -> int:
    """Spitze der Python/NumPy-Allokationen waehrend `funktion` (tracemalloc)."""
    gc.collect()
    tracemalloc.start()
    try:
        ergebnis = funktion()
        _, spitze = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    del ergebnis
    return int(spitze)


def befehl_messen(args: argparse.Namespace) -> int:
    import pyamg

    from strukturoptimierer.fem.loeser import LOESER_KEIM, starrkoerpermoden

    ausgabe: Path = args.ausgabe
    ausgabe.mkdir(parents=True, exist_ok=True)
    ziel = ausgabe / f"messung_{args.name}.json"
    beginn = time.perf_counter()
    (aufgabe, operator, skalierung), k, systeme, info = _mitschneiden(args.checkpoint)
    print(f"Mitschnitt in {time.perf_counter() - beginn:.0f} s: {info}", flush=True)
    gitter = aufgabe.gitter
    abm = (gitter.nelx, gitter.nely, gitter.nelz)
    gesperrt = np.zeros(gitter.ndof, dtype=bool)
    gesperrt[operator.gesperrte_dofs] = True
    beginn = time.perf_counter()
    stufen = baue_stufen(abm, operator.dofzuordnung, gesperrt)
    info["muster_einmalig_s"] = time.perf_counter() - beginn
    info["stufen"] = [s.abmessungen for s in stufen]
    # Eigene Elementnummerierung (fuer die Grobstufen) gegen die von pyMOTO.
    info["elementdofs_wie_pymoto"] = bool(np.array_equal(_elementdofs(*abm), operator.dofzuordnung))
    ke = operator.elementmatrix
    moden = starrkoerpermoden(gitter.knotenkoordinaten())
    ergebnisse: dict[str, Any] = {"info": info, "varianten": {}}

    def sichern() -> None:
        ziel.write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")

    # Reihenfolge: AMG, alle MG-Varianten, AMG noch einmal (Drift der Last).
    ergebnisse["varianten"]["amg_1"] = _messe_amg(k, moden, systeme, args.wiederholungen)
    sichern()
    print("amg", json.dumps(ergebnisse["varianten"]["amg_1"], indent=1), flush=True)
    for variante, glaetter, schritte in VARIANTEN:
        name = f"{variante}_{glaetter}{schritte}"
        # Die Neudiskretisierung kam im Vortest nicht an (CG indefinit bzw.
        # Deckel); sie wird je Zustand nur einmal gemessen.
        wiederholungen = args.wiederholungen if variante == "galerkin" else 1
        try:
            ergebnisse["varianten"][name] = _messe_mg(
                k,
                stufen,
                skalierung,
                ke,
                systeme,
                variante,
                glaetter,
                schritte,
                wiederholungen,
            )
        except (ValueError, RuntimeError) as fehler:
            ergebnisse["varianten"][name] = {"fehler": str(fehler)}
        sichern()
        print(name, json.dumps(ergebnisse["varianten"][name], indent=1), flush=True)
    ergebnisse["varianten"]["amg_2"] = _messe_amg(k, moden, systeme, 1)
    sichern()

    # Spitzenspeicher des Aufbaus, getrennt und ungezeitet (tracemalloc bremst).
    spitzen = {}

    def amg_aufbau():
        zustand = np.random.get_state()  # noqa: NPY002
        try:
            np.random.seed(LOESER_KEIM)  # noqa: NPY002
            return pyamg.smoothed_aggregation_solver(k, B=moden)
        finally:
            np.random.set_state(zustand)  # noqa: NPY002

    spitzen["amg"] = _spitzenspeicher(amg_aufbau)
    for variante, glaetter, _ in (("galerkin", "cheby", 0), ("neu", "cheby", 0)):
        spitzen[f"{variante}_{glaetter}"] = _spitzenspeicher(
            lambda v=variante, g=glaetter: baue_hierarchie(
                stufen, k, skalierung, ke, v, g, keim=LOESER_KEIM
            )
        )
    ergebnisse["spitzenspeicher_aufbau_bytes"] = spitzen
    # Galerkin als Sparse-Produkt auf der feinsten Stufe, einmal, zum Vergleich.
    p = _maske_p(stufen[1].p, gesperrt, np.zeros(stufen[1].ndof, dtype=bool))
    beginn = time.perf_counter()
    produkt = (p.T @ k @ p).tocsr()
    ergebnisse["galerkin_sparseprodukt_stufe1_s"] = time.perf_counter() - beginn
    h = baue_hierarchie(stufen, k, skalierung, ke, "galerkin", "jacobi", keim=LOESER_KEIM)
    d = produkt.diagonal()
    produkt = (produkt + sp.diags(np.where(d == 0.0, 1.0, 0.0))).tocsr()
    ergebnisse["galerkin_elementweise_gegen_produkt_stufe1"] = float(
        abs(produkt - h.matrizen[1]).max() / abs(produkt).max()
    )
    sichern()
    print(f"fertig: {ziel}", flush=True)
    return 0


# ---------------------------------------------------------------------------
# Unterbefehl "auswerten": Tabelle aus den Messdateien
# ---------------------------------------------------------------------------


def _mittel(werte: list[float]) -> str:
    a = np.asarray(werte, dtype=np.float64)
    if a.size == 1:
        return f"{a[0]:.2f}"
    return f"{a.mean():.2f} +- {a.std(ddof=1):.2f}"


def _schritte(loesung: dict[str, Any]) -> str:
    grund = loesung.get("grund", "konvergiert")
    return f"{loesung['cg']}" + ("" if grund == "konvergiert" else f" ({grund})")


def befehl_auswerten(args: argparse.Namespace) -> int:
    """Je Zustand und Variante: Aufbau, CG-Schritte, Zeiten, Residuen, Speicher.

    "gesamt" ist Aufbau plus beide Loesungen (Zustand und Adjungierte) bei
    1e-4 mit Warmstart -- die Groesse der Abnahme (AMG: rund 41 s).
    """
    zeilen = []
    for datei in sorted(args.ausgabe.glob("messung_*.json")):
        daten = json.loads(datei.read_text(encoding="utf-8"))
        info = daten["info"]
        zeilen.append(
            f"\n## {datei.stem}: Iteration {info['iteration']}, p = {info['strafexponent']}, "
            f"beta = {info['beta']}, Grauanteil {info['grauanteil']:.3f}"
        )
        zeilen.append(
            "| Variante | Aufbau s | CG 1e-4 warm Z/A | Loesen 1e-4 s | gesamt s | "
            "CG 1e-8 kalt Z/A | je Anwendung s | Residuum 1e-4 Z/A | Speicher MB |"
        )
        zeilen.append("|---|---|---|---|---|---|---|---|---|")
        for name, laeufe in daten["varianten"].items():
            if isinstance(laeufe, dict):
                zeilen.append(f"| {name} | Fehler: {laeufe['fehler']} |")
                continue
            aufbau = [lauf["aufbau_s"] for lauf in laeufe]
            loesen = [
                sum(s["1e-4_warm"]["loesen_s"] for s in lauf["systeme"].values()) for lauf in laeufe
            ]
            gesamt = [a + b for a, b in zip(aufbau, loesen, strict=True)]
            erst = laeufe[0]["systeme"]
            cg4 = "/".join(_schritte(s["1e-4_warm"]) for s in erst.values())
            cg8 = "/".join(_schritte(s["1e-8_kalt"]) for s in erst.values())
            anwendung = np.mean(
                [
                    s.get("anwendung_s", s["1e-4_warm"].get("anwendung_s", np.nan))
                    for s in erst.values()
                ]
            )
            rest = "/".join(f"{s['1e-4_warm']['residuum']:.1e}" for s in erst.values())
            speicher = laeufe[0]["speicher_bytes"] / 1e6
            zeilen.append(
                f"| {name} | {_mittel(aufbau)} | {cg4} | {_mittel(loesen)} | {_mittel(gesamt)} | "
                f"{cg8} | {anwendung:.3f} | {rest} | {speicher:.0f} |"
            )
        if "spitzenspeicher_aufbau_bytes" in daten:
            spitzen = {k: round(v / 1e6) for k, v in daten["spitzenspeicher_aufbau_bytes"].items()}
            zeilen.append(f"\nSpitzenspeicher Aufbau (tracemalloc, MB): {spitzen}")
        for schluessel in (
            "galerkin_sparseprodukt_stufe1_s",
            "galerkin_elementweise_gegen_produkt_stufe1",
        ):
            if schluessel in daten:
                zeilen.append(f"{schluessel}: {daten[schluessel]:.3g}")
        zeilen.append(
            f"AMG im Produktpfad: {info['amg_im_produktpfad']}; Matrix nachgebaut: "
            f"{info['matrix_nachgebaut_abweichung']:.2e}; Elementdofs wie pyMOTO: "
            f"{info.get('elementdofs_wie_pymoto')}"
        )
    text = "\n".join(zeilen)
    print(text, flush=True)
    (args.ausgabe / "tabelle.md").write_text(text, encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    z = unter.add_parser("zustaende")
    z.add_argument("--ausgabe", type=Path, required=True)
    unter.add_parser("klein")
    w = unter.add_parser("auswerten")
    w.add_argument("--ausgabe", type=Path, required=True)
    m = unter.add_parser("messen")
    m.add_argument("--ausgabe", type=Path, required=True)
    m.add_argument("--checkpoint", type=Path, required=True)
    m.add_argument("--name", required=True)
    m.add_argument("--wiederholungen", type=int, default=3)
    args = parser.parse_args()
    if args.befehl == "messen" and not args.checkpoint.is_file():
        raise FileNotFoundError(f"Den Checkpoint '{args.checkpoint}' gibt es nicht.")
    if args.befehl == "messen" and args.wiederholungen < 1:
        raise ValueError("Es braucht mindestens eine Wiederholung.")
    befehle = {
        "zustaende": befehl_zustaende,
        "klein": befehl_klein,
        "messen": befehl_messen,
        "auswerten": befehl_auswerten,
    }
    return befehle[args.befehl](args)


if __name__ == "__main__":
    raise SystemExit(main())
