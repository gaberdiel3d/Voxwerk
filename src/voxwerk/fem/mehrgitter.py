# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Geometrisches Mehrgitter als Vorkonditionierer fuer CG auf dem Voxelgitter.

Konzept, "Austauschbare Schnittstellen": `LinearSolver` mit den
Implementierungen "direkter Sparse-Loeser, vorkonditioniertes CG, Multigrid".
Dies ist die Multigrid-Implementierung. **Seit dem 03.11.2026 ist sie auf dem
Voxelgitter der Standard oberhalb von `GRENZE_DIREKT_NDOF`** (`fem/loeser.py`,
`VERFAHREN`; Aenderung der M0-Entscheidung nach Stufe 3), sofern der Aufrufer
die Skalierung mitgibt (`FEOperator.faktorisieren(..., skalierung=...)`);
ausdruecklich waehlbar mit `verfahren="mehrgitter"`, AMG mit `verfahren="amg"`.
Plan und Abnahme stehen in `docs/plan_multigrid.md`, die Messungen in
`docs/arbeitsstand.md` ("Geometrischer Multigrid, Stufe 0 und 1" bis "Stufe 3").

Das Verfahren, wie es in Stufe 1 gemessen wurde (`spikes/mg_prototyp.py`):

* **Grobstufen durch Vergroebern um den Faktor 2 je Richtung.** Ungerade
  Masse werden aufgerundet; der letzte Grobknoten liegt dann eine Feinkante
  hinter dem Rand (abgeschnittener Rand). Vergroebert wird, bis die Stufe
  hoechstens `GROBSTE_NDOF` Freiheitsgrade hat oder ein Element gross ist.
* **Trilineare Prolongation** P je Stufe, kron(Pz, Py, Px, I3).
* **Galerkin-Grobmatrizen A_c = P^T A P, aber elementweise.** Weil die
  Ansatzraeume geschachtelt sind, ist die Grobelementmatrix die Summe
  sum_c T_c^T K_Kind T_c ueber die acht Kinder c (T_c: trilineare Gewichte
  der Grobknoten an den Kindknoten). An Elementen mit gesperrten
  Freiheitsgraden wird vorher die Sperrmaske angewandt (D_e K_e D_e).
  Das Ergebnis ist **exakt** P^T K P mit den an gesperrten Fein-
  Freiheitsgraden genullten Zeilen von P (Test: `test_mehrgitter.py`,
  1e-16), kostet aber einen Bruchteil des Sparse-Produkts (1,5 s fuer alle
  Stufen gegen 2,0 bis 2,2 s fuer das Produkt allein auf Stufe 1, 1 mm).
* **Gesperrte Freiheitsgrade** kommen ueber die genullten Zeilen von P auf
  den Grobstufen an. Grob-Freiheitsgrade, deren Spalte dadurch ganz null
  wird ("tot"), bekommen 1 auf der Diagonalen, sonst waere die Grobmatrix
  singulaer.
* **Glaetter: Tschebyschow Grad `TSCHEBYSCHOW_GRAD`** auf D^-1 A im
  Intervall [lambda_max / 30, lambda_max], vor und nach der Grobkorrektur.
  lambda_max kommt aus `LANCZOS_SCHRITTE` Lanczos-Schritten mit festem Keim
  `LOESER_KEIM`. Gaussian-Seidel waere in NumPy seriell; Tschebyschow
  braucht nur Matrix-Vektor-Produkte.
* **Groebste Stufe direkt** (SuperLU).
* **V-Zyklus als Vorkonditionierer** (`GROBZYKLEN`; der W-Zyklus ist
  vorhanden, aber aus); geloest wird immer gegen die echte Matrix, mit
  Nachpruefung des echten Residuums.

**Nicht uebernommen** ist die Neudiskretisierung des Spikes: Ihr
Vorkonditionierer war in allen drei 1-mm-Zustaenden indefinit.

Rueckfall: Kommt das CG nicht unter `MEHRGITTER_DECKEL` Schritten an, ist der
Vorkonditionierer indefinit, die groebste Stufe singulaer oder das echte
Residuum zu gross, rechnet derselbe Loeser mit AMG weiter -- gegen dieselbe
Matrix, mit derselben Toleranz und Residuumpruefung. Scheitert auch das,
gibt es einen Fehler.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np
import scipy.sparse as sp

from voxwerk.fem.blockprodukt import Blockmatrix
from voxwerk.fem.hexaeder import LOKALE_KNOTEN
from voxwerk.fem.loeser import (
    LOESER_KEIM,
    RESIDUUM_FAKTOR,
    STANDARD_MAXIT,
    STANDARD_TOLERANZ,
    AmgLoeser,
    starrkoerpermoden,
    zerlege_spd,
)
from voxwerk.fem.parallel import THREAD_SCHWELLE, parallelisiere
from voxwerk.fem.schraeg import projektor, sperrdiagonale

try:
    from numba import njit, prange

    _NUMBA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    _NUMBA = False

# **Parallele Kerne für die elementweisen Schritte von Tschebyschow und CG** (25.11.2026).
# Gemessen am Wandwinkel2 (1,2 mm, 2,6 Mio. Freiheitsgrade): eine NumPy-Zeile wie `x * fm` kostet
# rund 5 ms, weil NumPy elementweise auf einem Kern rechnet und für jedes Zwischenergebnis ein
# Feld anlegt. Die Kerne rechnen **dieselben Ausdrücke in derselben Reihenfolge** (keine
# zusammengezogenen Multiplikationen, Numba ohne fastmath): bitgleich zur NumPy-Fassung, die in
# `tests/test_mehrgitter_kerne.py` als Maßstab steht. Skalarprodukte und Normen bleiben bei NumPy
# (BLAS, schon mehrfädig). Ohne Numba rechnet NumPy wie vorher.
if _NUMBA:

    @njit(parallel=True, cache=True)
    def _tscheb_null(d, x, r, dinv, b, theta):  # pragma: no cover - Numba
        """Der erste Schritt ab null: r = b; d = dinv * r / theta; x = d"""
        for i in prange(d.size):
            r[i] = b[i]
            d[i] = dinv[i] * r[i] / theta
            x[i] = d[i]

    @njit(parallel=True, cache=True)
    def _tscheb_start(d, x, r, dinv, b, x0, q, theta):  # pragma: no cover - Numba
        """Der erste Schritt ab x0, q = A x0: r = b - q; d = dinv * r / theta; x = x0 + d"""
        for i in prange(d.size):
            r[i] = b[i] - q[i]
            d[i] = dinv[i] * r[i] / theta
            x[i] = x0[i] + d[i]

    @njit(parallel=True, cache=True)
    def _tscheb_schritt(d, x, r, dinv, q, c1, c2):  # pragma: no cover - Numba
        """q = A d: r -= q; d = c1 * d + c2 * (dinv * r); x += d"""
        for i in prange(d.size):
            r[i] = r[i] - q[i]
            di = c1 * d[i] + c2 * (dinv[i] * r[i])
            d[i] = di
            x[i] = x[i] + di

    @njit(parallel=True, cache=True)
    def _differenz(aus, b, q):  # pragma: no cover - Numba
        for i in prange(aus.size):
            aus[i] = b[i] - q[i]

    @njit(parallel=True, cache=True)
    def _dazu(x, q):  # pragma: no cover - Numba
        for i in prange(x.size):
            x[i] = x[i] + q[i]

    @njit(parallel=True, cache=True)
    def _wandle(aus, x):  # pragma: no cover - Numba
        """Kopie in den Zahlentyp von `aus`, gerundet wie `astype`"""
        for i in prange(x.size):
            aus[i] = x[i]

    @njit(parallel=True, cache=True)
    def _cg_schritt(x, r, p, q, alpha):  # pragma: no cover - Numba
        """x += alpha * p; r -= alpha * q"""
        for i in prange(x.size):
            x[i] = x[i] + alpha * p[i]
            r[i] = r[i] - alpha * q[i]

    @njit(parallel=True, cache=True)
    def _neue_richtung(p, z, beta):  # pragma: no cover - Numba
        """p = z + beta * p"""
        for i in prange(p.size):
            p[i] = z[i] + beta * p[i]

    # **Galerkin-Kerne** (10.12.2026). Gemessen am Kragarm 1 mm: `galerkin_grobmatrizen` 0,56 s je
    # Iteration, davon 0,31 s die Elemente der zweiten Stufe (Stapelprodukte kleiner Matrizen) und
    # 0,06 s das einfaedige `bincount`.

    @njit(parallel=True, cache=True)
    def _sammle(werte, quellen, zeiger, daten):  # pragma: no cover - Numba
        """daten[k] = Summe werte[quellen[j]] fuer j in zeiger[k]:zeiger[k+1], der Reihe nach.

        `quellen` ist je Platz aufsteigend sortiert: dieselben Summanden in derselben Reihenfolge
        wie `np.bincount`, also bitgleich.
        """
        for k in prange(daten.size):
            s = 0.0
            for j in range(zeiger[k], zeiger[k + 1]):
                s += werte[quellen[j]]
            daten[k] = s

    @njit(parallel=True, cache=True)
    def _erste_stufe_kern(  # pragma: no cover - Numba
        gewichte, vorlagen, zusatz_nr, zusatz, quellen, zeiger, daten
    ):
        """Wie `_sammle`, aber der Elementeintrag entsteht erst hier: Summe_c gewichte[e, c] *
        vorlagen[eintrag, c], dazu `zusatz[zusatz_nr[e]]` bei Grobelementen mit Lagern."""
        for k in prange(daten.size):
            s = 0.0
            for j in range(zeiger[k], zeiger[k + 1]):
                e, eintrag = divmod(quellen[j], 576)
                wert = 0.0
                for c in range(8):
                    wert += gewichte[e, c] * vorlagen[eintrag, c]
                if zusatz_nr[e] >= 0:
                    wert += zusatz[zusatz_nr[e], eintrag]
                s += wert
            daten[k] = s

    @njit(parallel=True, cache=True)
    def _summiere_rand(gewicht, vorlage, folge, grenzen, zusatz):  # pragma: no cover - Numba
        """zusatz[g] = Summe gewicht[f] * vorlage[f] fuer f in folge[grenzen[g]:grenzen[g + 1]]"""
        for g in prange(zusatz.shape[0]):
            for j in range(grenzen[g], grenzen[g + 1]):
                f = folge[j]
                for a in range(24):
                    for b in range(24):
                        zusatz[g, a, b] += gewicht[f] * vorlage[f, a, b]

    @njit(parallel=True, cache=True)
    def _zaehle_zeilen(daten, zeiger, zahl):  # pragma: no cover - Numba
        """zahl[i + 1] = Einträge ungleich null in Zeile i"""
        for i in prange(zeiger.size - 1):
            n = 0
            for k in range(zeiger[i], zeiger[i + 1]):
                if daten[k] != 0.0:
                    n += 1
            zahl[i + 1] = n

    @njit(parallel=True, cache=True)
    def _verdichte(daten, indizes, zeiger, neu_zeiger, neu_daten, neu_indizes):  # pragma: no cover
        for i in prange(zeiger.size - 1):
            n = neu_zeiger[i]
            for k in range(zeiger[i], zeiger[i + 1]):
                if daten[k] != 0.0:
                    neu_daten[n] = daten[k]
                    neu_indizes[n] = indizes[k]
                    n += 1

    @njit(parallel=True, cache=True)
    def _grobe_elemente_kern(fein, tabelle, w):  # pragma: no cover - Numba
        """Je Grobelement Summe ueber die Kinder c von T_c^T E_kind T_c (Form (ng, 24, 24)).

        T_c ist je Richtung dieselbe 8x8-Matrix w[c] (Block-Identitaet, `kinduebertragung`); je
        Richtungspaar (ra, rb) ist der Block also w[c]^T E_blk w[c].
        """
        ng = tabelle.shape[0]
        neu = np.zeros((ng, 24, 24))
        for e in prange(ng):
            hilf = np.empty((8, 8))
            for c in range(8):
                kind = tabelle[e, c]
                if kind < 0:
                    continue
                for ra in range(3):
                    for rb in range(3):
                        # hilf = E_blk w[c]
                        for i in range(8):
                            for n in range(8):
                                s = 0.0
                                for j in range(8):
                                    s += fein[kind, 3 * i + ra, 3 * j + rb] * w[c, j, n]
                                hilf[i, n] = s
                        # neu_blk += w[c]^T hilf
                        for m in range(8):
                            for n in range(8):
                                s = 0.0
                                for i in range(8):
                                    s += w[c, i, m] * hilf[i, n]
                                neu[e, 3 * m + ra, 3 * n + rb] += s
        return neu


# **Bis zu welcher Groesse die groebste Stufe direkt zerlegt wird.** Es wird
# vergroebert, solange eine Stufe mehr Freiheitsgrade hat. Beim Bauteil aus
# `examples` bei 1 mm (153 x 27 x 77) ergibt das 77 x 14 x 39, 39 x 7 x 20
# und 20 x 4 x 10 Elemente; die groebste hat 3.465 Freiheitsgrade, ihre
# Zerlegung kostete 0,07 s (Stufe 1). Eine Stufe mehr (10 x 2 x 5, 594
# Freiheitsgrade) braeche nur noch Bruchteile davon und kostet Glaettung.
GROBSTE_NDOF = 5000

# **Polynomgrad des Tschebyschow-Glaetters**, je Seite des V-Zyklus. Gemessen
# in Stufe 1 an drei 1-mm-Zustaenden: Grad 3 braucht spaet 18/2 CG-Schritte
# (Zustand/Adjungierte, 1e-4 mit Warmstart) bei 13,9 s, Grad 2 22/2 bei
# 12,4 s, Jacobi mit zwei Schritten 26/3 bei 14,2 s. Grad 3 ist der einzige,
# der die vorab festgelegte Abnahme "nicht mehr CG-Schritte als AMG (21)"
# streng erfuellt.
THREAD_SCHWELLE_LOESER = THREAD_SCHWELLE
"""Ab so vielen Zeilen rechnen Stufen mit Threads (`fem/parallel.py`); Tests setzen sie klein."""

TSCHEBYSCHOW_GRAD = 3

# **Grobkorrekturen je Grobstufe** (1 = V-Zyklus, 2 = W-Zyklus). Die feinste Stufe
# korrigiert einmal, jede Grobstufe `GROBZYKLEN`-mal; die Mehrkosten liegen damit nur
# auf den Grobstufen (1/8, 1/64, ... der feinen). Gemessen am Fontblock 0,65 mm
# (11.12.2026, je sechs Iterationen ab Iteration 36 und 52): 118 -> 89 s und
# 115 -> 91 s, CG-Schritte 203 -> 129 und 193 -> 129, Nachgiebigkeit auf fünf
# Stellen gleich. Glaettergrad 4 und 2, Intervall lmax/15 und lmax/10, eine
# groessere groebste Stufe und Lanczos auf der feinsten brachten hoechstens 7 %.
# **Wieder aus (1) seit 11.12.2026, Nutzerentscheid:** In sechs ganzen Produktlaeufen
# je Zyklus kam der W-Zyklus im Mittel auf c 57,30 statt 56,73 N*mm; zwei Laeufe lagen
# bei rund 58,15, zwei verfehlten die Zielmasse um 0,5 und 0,9 % (`docs/arbeitsstand.md`).
# Spaeter erneut pruefen, etwa mit engerer Suchtoleranz.
GROBZYKLEN = 1

# Untere Grenze des Tschebyschow-Intervalls als Anteil von lambda_max. Der
# uebliche Wert, auch die Vorgabe von pyamg; nicht abgestimmt.
TSCHEBYSCHOW_UNTEN = 1.0 / 30.0

# **Lanczos-Schritte fuer lambda_max(D^-1 A) und der Zuschlag darauf.**
# Nur noch fuer die Grobstufen; die feinste nimmt seit 10.12.2026 `elementschranke`.
# Lanczos naehert den groessten Eigenwert von unten; liegt das Intervall des
# Glaetters darunter, verstaerkt er die hoechsten Moden. 1,1 haelt es sicher
# oberhalb. Beide Werte aus dem Spike uebernommen und nicht einzeln
# abgestimmt; was sie kosten, ist gemessen (Spektralradien aller Stufen
# 1,02 s von 2,8 s Aufbau bei 1 mm).
LANCZOS_SCHRITTE = 12
LAMBDA_ZUSCHLAG = 1.1

# **Wie viele CG-Schritte das Mehrgitter hoechstens bekommt, bevor AMG
# uebernimmt.** Muster wie `DECKEL_FAKTOR` in `fem/loeser.py`: das Dreifache
# des Gemessenen. Die hoechste in Stufe 1 gemessene Schrittzahl war 59
# (Spaetzustand, Toleranz 1e-8 kalt; bei 1e-4 mit Warmstart hoechstens 26);
# 3 x 60 = 180. Ein Fehlschlag kostet damit bei 1 mm hoechstens rund 180 x
# 0,5 s, bevor der Rueckfall rechnet -- statt bis zu `STANDARD_MAXIT`
# Schritte. Ein fester Wert und keine Krylov-Zahl nach frischem Aufbau wie
# beim Halten: Die Hierarchie ist hier immer frisch.
#
# **Bis zum 26.11.2026 stand hier 180.** Die Festigkeitsprüfung rechnet kalt mit 1e-8 am
# binarisierten Feld und braucht mehr: am Fontblock (0,65 mm, 3,05 Mio. Unbekannte) 232 / 219 / 142
# Schritte für die drei Materialstufen, stetig konvergent. Mit 180 fielen zwei Stufen nach je 180
# vergeblichen Schritten auf den seriellen AMG zurück (775 und 732 s); die ganze Prüfung kostete
# 1821 s, mit höherem Deckel 821 s bei gleicher Auslastung (0,18271). Jetzt 3 x 232 ~ 700. Ein
# Fehlschlag kostet dort damit bis zu rund 700 x 1,1 s, bevor AMG rechnet; die Optimierung
# (höchstens 59 Schritte) berührt das nicht.
MEHRGITTER_DECKEL = 700

# **Der Zyklus in einfacher Genauigkeit** (13.12.2026). Feinoperator, Grobmatrizen,
# Übertragungen, Glätter und Vektoren des Vorkonditionierers in float32; CG, Residuum,
# Toleranz und die gröbste Zerlegung bleiben in float64. Der Vorkonditionierer liefert nur
# die Näherung M^-1 r, CG gleicht ihren Fehler aus. Gemessen am Fontblock 0,65 mm, je sechs
# Iterationen ab Iteration 36 und 52 (`docs/arbeitsstand.md`, "Vorkonditionierer in einfacher
# Genauigkeit"): 125,9 -> 101,9 s und 123,1 -> 98,4 s, CG-Schritte gleich (203 und 193),
# Nachgiebigkeit auf 1e-11 gleich. Nur mit matrixfreiem Feinoperator (seit 15.12.2026 auch mit
# schrägen Sperren); mit CSR auf der feinsten Stufe rechnet der Zyklus wie vorher in float64.
EINFACHER_ZYKLUS = True


# ---------------------------------------------------------------------------
# Gitter, Prolongation, Uebertragung je Kindelement (fest je Aufgabe)
# ---------------------------------------------------------------------------


def _grob(n: int) -> int:
    """Elementzahl der naechstgroeberen Stufe: aufgerundet."""
    return -(-n // 2)


def elementfreiheitsgrade(nelx: int, nely: int, nelz: int) -> np.ndarray:
    """Die 24 Freiheitsgrade je Element, Form (nel, 24).

    Elemente und Knoten x am schnellsten, dann y, dann z; lokale Knoten in
    der Reihenfolge von `LOKALE_KNOTEN` (wie pyMOTO, geprueft gegen
    `FEOperator.dofzuordnung`).
    """
    nnx, nny = nelx + 1, nely + 1
    k, j, i = np.meshgrid(np.arange(nelz), np.arange(nely), np.arange(nelx), indexing="ij")
    basis = (i + nnx * (j + nny * k)).ravel()
    # int64: LOKALE_KNOTEN ist int8, und nnx * nny laeuft darin ueber.
    lage = ((LOKALE_KNOTEN + 1) // 2).astype(np.int64)  # (8, 3) in {0, 1}
    versatz = lage[:, 0] + nnx * (lage[:, 1] + nny * lage[:, 2])
    knoten = basis[:, None] + versatz[None, :]
    return (3 * knoten[:, :, None] + np.arange(3)[None, None, :]).reshape(-1, 24).astype(np.int64)


def _prolongation_1d(nel_fein: int) -> sp.csr_matrix:
    """Lineare Interpolation von den Grobknoten auf die Feinknoten einer Richtung.

    Feinknoten 2m liegt auf Grobknoten m, Feinknoten 2m + 1 in der Mitte
    zwischen m und m + 1. Bei ungeradem `nel_fein` ist der letzte Feinknoten
    ungerade und bekommt je 1/2 vom letzten Grobknoten innerhalb und dem
    hinter dem Rand.
    """
    i = np.arange(nel_fein + 1)
    links = i // 2
    gerade = (i % 2) == 0
    ungerade = ~gerade
    zeilen = np.concatenate([i[gerade], i[ungerade], i[ungerade]])
    spalten = np.concatenate([links[gerade], links[ungerade], links[ungerade] + 1])
    werte = np.concatenate(
        [np.ones(gerade.sum()), np.full(ungerade.sum(), 0.5), np.full(ungerade.sum(), 0.5)]
    )
    return sp.csr_matrix((werte, (zeilen, spalten)), shape=(nel_fein + 1, _grob(nel_fein) + 1))


def prolongation(nelx: int, nely: int, nelz: int) -> sp.csr_matrix:
    """Trilineare Prolongation auf Freiheitsgraden: kron(Pz, Py, Px, I3)."""
    knoten = sp.kron(
        sp.kron(_prolongation_1d(nelz), _prolongation_1d(nely)), _prolongation_1d(nelx)
    )
    return sp.kron(knoten, sp.identity(3), format="csr")


def kinduebertragung() -> np.ndarray:
    """T_c, Form (8, 24, 24): Grob-Elementfreiheitsgrade auf die des Kindes c.

    Kind c = a + 2 b + 4 g liegt bei (a, b, g) in {0, 1}^3 im Grobelement.
    Sein lokaler Knoten n mit Lage xi_n in {0, 1}^3 sitzt im Grobelement bei
    (pos_c + xi_n) / 2; das trilineare Gewicht des Grobknotens m dort ist
    prod_d (1 - |x_d - xi_m,d|). Je Richtung getrennt (Block-Identitaet).
    """
    lage = ((LOKALE_KNOTEN + 1) // 2).astype(np.float64)  # (8, 3)
    kinder = lage  # Kind c hat dieselbe Lage wie lokaler Knoten c (x am schnellsten)
    x = (kinder[:, None, :] + lage[None, :, :]) / 2.0  # (c, n, 3)
    w = np.prod(1.0 - np.abs(x[:, :, None, :] - lage[None, None, :, :]), axis=3)  # (c, n, m)
    t = np.zeros((8, 24, 24))
    for richtung in range(3):
        t[:, richtung::3, richtung::3] = w
    return t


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
        platz = np.searchsorted(schluessel, zeilen.astype(np.int64) * ndof + spalten)
        del zeilen, spalten, schluessel
        self.indptr = muster.indptr
        self.indices = muster.indices
        self.ndof = ndof
        self.nnz = int(muster.nnz)
        # Platz der Diagonalen je Zeile (jeder Freiheitsgrad liegt in einem Element, die
        # Diagonale ist also immer im Muster): fuer die 1 an toten Freiheitsgraden.
        zeilen_nr = np.repeat(np.arange(ndof), np.diff(muster.indptr))
        self.diagonale = np.flatnonzero(muster.indices == zeilen_nr)
        del zeilen_nr
        self.platz: np.ndarray | None = None
        self.quellen: np.ndarray | None = None
        self.zeiger: np.ndarray | None = None
        if _NUMBA and platz.size < 2**31:
            # **Umgekehrt gespeichert** (10.12.2026): je Platz die Elementeintraege, aufsteigend.
            # Der Kern sammelt parallel und bitgleich zu `bincount`; int32 statt int64 halbiert
            # den groessten Posten der Struktur (Stufe 1: 576 B je feinem Element).
            self.quellen = np.argsort(platz, kind="stable").astype(np.int32)
            zaehler = np.bincount(platz, minlength=self.nnz)
            self.zeiger = np.zeros(self.nnz + 1, dtype=np.int32)
            np.cumsum(zaehler, out=self.zeiger[1:])
        else:
            self.platz = platz

    def matrix(self, elementwerte: np.ndarray) -> sp.csr_matrix:
        """Aus den Elementmatrizen, Form (nel, 24, 24)."""
        werte = np.ascontiguousarray(elementwerte, dtype=np.float64).ravel()
        if self.quellen is not None:
            daten = np.empty(self.nnz)
            _sammle(werte, self.quellen, self.zeiger, daten)
        else:
            daten = np.bincount(self.platz, weights=werte, minlength=self.nnz)
        return sp.csr_matrix((daten, self.indices, self.indptr), shape=(self.ndof, self.ndof))

    def _platz_fuer_test(self) -> np.ndarray:
        """Die Plaetze je Elementeintrag (wie `bincount` sie braucht), auch in der Kernform."""
        if self.platz is not None:
            return self.platz
        platz = np.empty(self.quellen.size, dtype=np.int64)
        platz[self.quellen] = np.repeat(np.arange(self.nnz), np.diff(self.zeiger))
        return platz

    def speicher_bytes(self) -> int:
        index = (
            self.platz.nbytes
            if self.platz is not None
            else (self.quellen.nbytes + self.zeiger.nbytes)
        )
        return int(index + self.indptr.nbytes + self.indices.nbytes + self.diagonale.nbytes)


@dataclass(frozen=True)
class Gitterstufe:
    """Eine Grobstufe mit allem, was je Aufgabe fest ist.

    `p` bildet von dieser Stufe auf die naechstfeinere ab (ungemaskt). `baue_struktur` braucht
    sie nur zum Maskieren und legt die Stufe danach ohne sie ab (None, 10.12.2026); die
    Struktur traegt die gemaskten in `prolongationen`.
    `eltern` und `lage` gehoeren je Element der **feineren** Stufe: Nummer
    des Grobelements und Lage c darin; `kinder[c]` sind die feineren Elemente
    in Lage c.
    """

    abmessungen: tuple[int, int, int]
    muster: Muster
    p: sp.csr_matrix | None
    eltern: np.ndarray
    lage: np.ndarray
    kinder: tuple[np.ndarray, ...]

    @property
    def ndof(self) -> int:
        nx, ny, nz = self.abmessungen
        return 3 * (nx + 1) * (ny + 1) * (nz + 1)

    @property
    def nel(self) -> int:
        nx, ny, nz = self.abmessungen
        return nx * ny * nz


@dataclass(frozen=True)
class Randanteil:
    """Die Feinelemente mit gesperrten (auch schräg gesperrten) Freiheitsgraden.

    Ihr Beitrag zur ersten Grobstufe ist s_e T_c^T (D_e K_e D_e) T_c (bzw. mit Π_e statt D_e).
    Alles außer s_e hängt nur an Gitter, Lagern und Werkstoff; `vorlage` hält es einmal je
    Aufgabe (14.12.2026: am Fontblock 0,65 mm 247 von 614 ms je Iteration, die dasselbe neu
    rechneten).
    """

    elemente: np.ndarray
    """Nummern der Feinelemente, aufsteigend, int64."""
    vorlage: np.ndarray
    """T_c^T (D_e K_e D_e) T_c je Element, Form (b, 24, 24)."""

    def speicher_bytes(self) -> int:
        return int(self.elemente.nbytes + self.vorlage.nbytes)


def randanteil(
    edofs: np.ndarray,
    gesperrt: np.ndarray,
    elementmatrix: np.ndarray,
    lage: np.ndarray,
    aktiv: np.ndarray | None,
    schraeg: tuple[np.ndarray, np.ndarray] | None,
) -> Randanteil:
    """Die Lager-Elemente und ihre festen Beiträge (`Randanteil`), die einzige Herleitung.

    `lage` ist die Lage c jedes Feinelements in seinem Grobelement (`Gitterstufe.lage` der
    ersten Stufe). Leere Elemente zählen nicht: Sie haben Gewicht null.
    """
    unfrei = gesperrt[edofs].any(axis=1)
    sperrknoten = _sperrknoten(gesperrt.size // 3, schraeg)
    if sperrknoten is not None:
        # Elemente an schräg gesperrten Knoten rechnen mit Π_e K_e Π_e (`fem/schraeg.py`).
        unfrei |= (sperrknoten[edofs[:, 0::3] // 3] >= 0).any(axis=1)
    if aktiv is not None:
        unfrei &= aktiv
    elemente = np.flatnonzero(unfrei)
    return Randanteil(
        elemente, _randvorlage(edofs, gesperrt, elementmatrix, lage, elemente, schraeg)
    )


def _sperrknoten(nknoten: int, schraeg: tuple[np.ndarray, np.ndarray] | None) -> np.ndarray | None:
    """Je Knoten die Nummer seiner schrägen Sperre oder -1; None ohne schräge Sperren."""
    if schraeg is None or not np.asarray(schraeg[0]).size:
        return None
    nummer = np.full(nknoten, -1, dtype=np.int64)
    nummer[schraeg[0]] = np.arange(schraeg[0].size)
    return nummer


def _randvorlage(
    edofs: np.ndarray,
    gesperrt: np.ndarray,
    elementmatrix: np.ndarray,
    lage: np.ndarray,
    elemente: np.ndarray,
    schraeg: tuple[np.ndarray, np.ndarray] | None,
) -> np.ndarray:
    """T_c^T (D_e K_e D_e) T_c bzw. mit Π_e je Element von `elemente` (`Randanteil.vorlage`)."""
    if not elemente.size:
        return np.zeros((0, 24, 24))
    d = (~gesperrt[edofs[elemente]]).astype(np.float64)
    sperrknoten = _sperrknoten(gesperrt.size // 3, schraeg)
    if sperrknoten is None:
        kd = d[:, :, None] * elementmatrix * d[:, None, :]
    else:
        pe = np.zeros((elemente.size, 24, 24))
        pe[:, np.arange(24), np.arange(24)] = d
        lagen = sperrknoten[edofs[elemente][:, 0::3] // 3]  # (b, 8)
        pi = np.eye(3)[None] - schraeg[1]
        for lokal in range(8):
            hat = np.flatnonzero(lagen[:, lokal] >= 0)
            sl = slice(3 * lokal, 3 * lokal + 3)
            pe[hat, sl, sl] = pi[lagen[hat, lokal]]
        kd = pe @ elementmatrix @ pe
    tc = kinduebertragung()[lage[elemente]]
    return np.ascontiguousarray(np.matmul(np.matmul(tc.transpose(0, 2, 1), kd), tc))


@dataclass(frozen=True)
class MehrgitterStruktur:
    """Das Feste der Hierarchie: einmal je Aufgabe (Gitter, Lager, Werkstoff).

    `stufen` sind die Grobstufen; die feinste Stufe ist das Gitter selbst mit
    `abmessungen`, `edofs` und `gesperrt`.
    """

    abmessungen: tuple[int, int, int]
    edofs: np.ndarray
    gesperrt: np.ndarray
    elementmatrix: np.ndarray
    stufen: tuple[Gitterstufe, ...]
    feder_stufen: tuple[sp.csr_matrix, ...] = ()
    """Federlager: der Federanteil P^T D P je Grobstufe (gleiche Reihenfolge wie `stufen`), oder
    leer ohne Federn. Er ist wie die Struktur selbst fest je Aufgabe, hängt also nicht von der
    Dichte ab und entsteht nur einmal."""
    prolongationen: tuple[sp.csr_matrix, ...] = ()
    """P_l mit genullten Zeilen gesperrter (Stufe 0) bzw. toter Freiheitsgrade der feineren Stufe,
    je Grobstufe. Sie hängen nur an Gitter und Lagern, nicht an der Dichte, und entstanden früher
    in jeder Iteration neu (gemessen 17 ms bei 2 mm). Leer bei einer von Hand gebauten Struktur;
    dann rechnet `galerkin_grobmatrizen` sie selbst (`gemaskte_prolongationen`)."""
    restriktionen: tuple[sp.csr_matrix, ...] = ()
    """Die Transponierten von `prolongationen` als CSR, gleiche Reihenfolge."""
    diagonalplaetze: np.ndarray | None = None
    """Die Stelle der Diagonale je Freiheitsgrad im Datenfeld der feinsten Matrix (Form (ndof,)),
    oder None. Sie hängt am Nichtnullmuster des Operators; `_diagonale_der_feinsten` prüft vor
    der Benutzung, dass sie zur Matrix passt."""
    aktiv: np.ndarray | None = None
    """Maske der Elemente im FE-System (Form (nel,)), oder None für alle (Testliste S4). Leere
    Elemente tragen zu den Grobmatrizen nichts bei; ihre Freiheitsgrade stehen in `gesperrt`."""
    schraeg: tuple[np.ndarray, np.ndarray] | None = None
    """Schräge Sperren des feinen Gitters (`fem/schraeg.py`) oder None. Die feinste Prolongation
    ist dann Π P, und Elemente an Sperrknoten rechnen mit Π_e K_e Π_e."""
    rand: Randanteil | None = None
    """Die Feinelemente an Lagern und ihre festen Beiträge zur ersten Grobstufe (`randanteil`),
    oder None; dann rechnet `galerkin_grobmatrizen` sie je Aufruf selbst."""
    vorrat: dict = field(default_factory=dict, compare=False, repr=False)
    """Was `mit_sperren` über Kontaktmengen hinweg wiederverwendet: die ungemaskten
    Prolongationen (`"p"`) und die gemaskten der gröberen Stufen zu einer Maske der ersten
    (`"grob"`). Beides hängt nur an Gitter und Lagern; abgeleitete Strukturen teilen den Vorrat."""

    @property
    def ndof(self) -> int:
        nx, ny, nz = self.abmessungen
        return 3 * (nx + 1) * (ny + 1) * (nz + 1)

    @property
    def nel(self) -> int:
        nx, ny, nz = self.abmessungen
        return nx * ny * nz

    def speicher_bytes(self) -> int:
        summe = 0
        if self.rand is not None:
            summe += self.rand.speicher_bytes()
        if self.aktiv is not None:
            summe += int(self.aktiv.nbytes)
        grob = self.vorrat.get("grob", (b"", (), ()))
        vorrat = self.vorrat.get("p", ()) + grob[1] + grob[2]
        for d in self.feder_stufen + self.prolongationen + self.restriktionen + vorrat:
            summe += int(d.data.nbytes + d.indices.nbytes + d.indptr.nbytes)
        if "erste" in self.vorrat:
            *felder, p0_sperr = self.vorrat["erste"]
            summe += sum(int(f.nbytes) for f in felder)
            summe += int(p0_sperr.data.nbytes + p0_sperr.indices.nbytes + p0_sperr.indptr.nbytes)
        if self.diagonalplaetze is not None:
            summe += int(self.diagonalplaetze.nbytes)
        for stufe in self.stufen:
            summe += stufe.muster.speicher_bytes()
            if stufe.p is not None:
                summe += int(stufe.p.data.nbytes + stufe.p.indices.nbytes + stufe.p.indptr.nbytes)
            summe += int(stufe.eltern.nbytes + stufe.lage.nbytes)
            summe += sum(int(k.nbytes) for k in stufe.kinder)
        return summe


def _kinder(nelx: int, nely: int, nelz: int) -> tuple[np.ndarray, np.ndarray]:
    """Je Feinelement: Nummer des Grobelements und Lage c = a + 2 b + 4 g darin."""
    k, j, i = np.meshgrid(np.arange(nelz), np.arange(nely), np.arange(nelx), indexing="ij")
    i, j, k = i.ravel(), j.ravel(), k.ravel()
    gx, gy = _grob(nelx), _grob(nely)
    eltern = i // 2 + gx * (j // 2 + gy * (k // 2))
    lage = (i % 2) + 2 * (j % 2) + 4 * (k % 2)
    return eltern.astype(np.int64), lage.astype(np.int64)


def baue_struktur(
    abmessungen: tuple[int, int, int],
    edofs: np.ndarray,
    gesperrt: np.ndarray,
    elementmatrix: np.ndarray,
    grobste_ndof: int,
    feder_diagonale: np.ndarray | None = None,
    diagonalplaetze: np.ndarray | None = None,
    aktiv: np.ndarray | None = None,
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
) -> MehrgitterStruktur:
    """Gitter, Muster und Prolongationen aller Stufen (einmal je Aufgabe).

    Vergroebert wird, solange die letzte Stufe mehr als `grobste_ndof`
    Freiheitsgrade hat und noch eine Richtung mehr als ein Element. Hat
    schon das feine Gitter wenig Freiheitsgrade, gibt es **keine** Grobstufe;
    der Zyklus ist dann die direkte Loesung.

    Args:
        abmessungen: (nelx, nely, nelz) des feinen Gitters.
        edofs: Die Freiheitsgrade je Element des feinen Gitters, (nel, 24),
            in der Nummerierung von `elementfreiheitsgrade`.
        gesperrt: bool je Freiheitsgrad, die Lager.
        elementmatrix: K_e (24, 24) ohne Dichteskalierung.
        grobste_ndof: Grenze fuer die groebste Stufe, im Produkt `GROBSTE_NDOF`.
        feder_diagonale: Federlager: die Federsteifigkeit je Freiheitsgrad des feinen Gitters
            (Form (ndof,), null ohne Feder), oder None. Sie geht als P^T D P in jede Grobstufe;
            ohne das stuende die Feder nur auf der feinsten Stufe und der Vorkonditionierer
            kennte sie nicht.
        diagonalplaetze: Die Diagonalplätze der feinsten Matrix (Form (ndof,)) oder None, siehe
            `MehrgitterStruktur.diagonalplaetze`.
        aktiv: Maske der Elemente im FE-System oder None, siehe `MehrgitterStruktur.aktiv`. Die
            Freiheitsgrade der Knoten ohne aktives Element gehören dann in `gesperrt`.
        schraeg: Schräge Sperren (Knoten, Projektoren Q) oder None; ihre Knoten dürfen in
            `gesperrt` nicht vorkommen.
    """
    abm = tuple(int(n) for n in abmessungen)
    if len(abm) != 3 or min(abm) < 1:
        raise ValueError(
            f"Das Gitter braucht drei Elementzahlen von mindestens 1, angegeben ist {abmessungen}."
        )
    nel = abm[0] * abm[1] * abm[2]
    ndof = 3 * (abm[0] + 1) * (abm[1] + 1) * (abm[2] + 1)
    # Ganzzahlig wie uebergeben (der Operator haelt int32): eine Wandlung waere eine zweite Kopie.
    edofs = np.asarray(edofs)
    if not np.issubdtype(edofs.dtype, np.integer):
        raise ValueError(
            f"Die Elementfreiheitsgrade müssen ganzzahlig sein, angegeben ist {edofs.dtype}."
        )
    if edofs.shape != (nel, 24):
        raise ValueError(
            f"Die Elementfreiheitsgrade müssen die Form ({nel}, 24) haben, angegeben ist "
            f"{edofs.shape}."
        )
    gesperrt = np.asarray(gesperrt, dtype=bool)
    if gesperrt.shape != (ndof,):
        raise ValueError(
            f"Die Sperrmaske muss die Form ({ndof},) haben, angegeben ist {gesperrt.shape}."
        )
    ke = np.asarray(elementmatrix, dtype=np.float64)
    if ke.shape != (24, 24):
        raise ValueError(
            f"Die Elementmatrix muss die Form (24, 24) haben, angegeben ist {ke.shape}."
        )
    if grobste_ndof < 1:
        raise ValueError(
            f"Die Grenze der gröbsten Stufe muss mindestens 1 sein, angegeben ist {grobste_ndof}."
        )
    if aktiv is not None:
        aktiv = np.asarray(aktiv)
        if aktiv.dtype != bool or aktiv.shape != (nel,):
            raise ValueError(
                f"Die Maske der aktiven Elemente muss ein boolesches Feld der Form ({nel},) sein, "
                f"angegeben ist {aktiv.dtype} {aktiv.shape}."
            )

    stufen: list[Gitterstufe] = []
    fein = abm
    fein_ndof = ndof
    while fein_ndof > grobste_ndof and max(fein) > 1:
        grob = (_grob(fein[0]), _grob(fein[1]), _grob(fein[2]))
        eltern, lage = _kinder(*fein)
        grob_ndof = 3 * (grob[0] + 1) * (grob[1] + 1) * (grob[2] + 1)
        stufen.append(
            Gitterstufe(
                abmessungen=grob,
                muster=Muster(elementfreiheitsgrade(*grob), grob_ndof),
                p=prolongation(*fein),
                eltern=eltern,
                lage=lage,
                kinder=tuple(np.flatnonzero(lage == c) for c in range(8)),
            )
        )
        fein, fein_ndof = grob, grob_ndof
    if diagonalplaetze is not None:
        diagonalplaetze = np.asarray(diagonalplaetze, dtype=np.int64)
        if diagonalplaetze.shape != (ndof,):
            raise ValueError(
                f"Die Diagonalplätze müssen die Form ({ndof},) haben, angegeben ist "
                f"{diagonalplaetze.shape}."
            )
    roh = MehrgitterStruktur(abm, edofs, gesperrt, ke, tuple(stufen), aktiv=aktiv)
    return replace(
        _mit_lagerteil(roh, tuple(stufen), feder_diagonale, schraeg),
        stufen=tuple(replace(stufe, p=None) for stufe in stufen),
        diagonalplaetze=diagonalplaetze,
    )


def _mit_lagerteil(
    struktur: MehrgitterStruktur,
    stufen_mit_p: tuple[Gitterstufe, ...],
    feder_diagonale: np.ndarray | None,
    schraeg: tuple[np.ndarray, np.ndarray] | None,
    vorrat: dict | None = None,
) -> MehrgitterStruktur:
    """Das, was an den schrägen Sperren und Federn hängt, neu: gemaskte Prolongationen,
    Restriktionen, Federanteil je Stufe und Randanteil. Die einzige Herleitung dafür.

    Gitterstufen und ihre Muster (der teure Teil, `Muster`) hängen nur am Gitter und bleiben.
    `stufen_mit_p` sind dieselben Stufen mit ihren ungemaskten Prolongationen. Mit `vorrat`
    (`mit_sperren`) entsteht dasselbe, aber nur aus dem, was an den Sperrknoten hängt.
    """
    gesperrt = struktur.gesperrt
    ndof = gesperrt.size
    if schraeg is not None:
        knoten = np.asarray(schraeg[0], dtype=np.int64)
        if np.any(gesperrt.reshape(-1, 3)[knoten]):
            raise ValueError("Ein schräg gesperrter Knoten hat einen gesperrten Freiheitsgrad.")
    if vorrat is None or not stufen_mit_p:
        prolongationen = gemaskte_prolongationen(gesperrt, stufen_mit_p, schraeg)
        restriktionen = tuple(p.T.tocsr() for p in prolongationen)
    else:
        erste, tot = _erste_gemaskt(
            lambda: prolongation(*struktur.abmessungen),
            gesperrt,
            schraeg,
            struktur.schraeg,
            vorrat,
        )
        schluessel, grobe_p, grobe_r = vorrat.get("grob", (None, (), ()))
        if schluessel != tot.tobytes():
            grobe_p = gemaskte_prolongationen(tot, stufen_mit_p[1:])
            grobe_r = tuple(p.T.tocsr() for p in grobe_p)
            vorrat["grob"] = (tot.tobytes(), grobe_p, grobe_r)
        prolongationen = (erste, *grobe_p)
        restriktionen = (erste.T.tocsr(), *grobe_r)
    feder_stufen: list[sp.csr_matrix] = []
    if feder_diagonale is not None:
        d = np.asarray(feder_diagonale, dtype=np.float64)
        if d.shape != (ndof,) or np.any(d < 0.0) or not np.all(np.isfinite(d)):
            raise ValueError(
                f"Die Federdiagonale muss die Form ({ndof},) und nur Werte ab null haben."
            )
        aktuell = sp.diags(d).tocsr()
        for p in prolongationen:
            aktuell = (p.T @ aktuell @ p).tocsr()
            feder_stufen.append(aktuell)
    rand = None
    if stufen_mit_p and vorrat is not None:
        rand = _rand_aus_der_vorlage(struktur, stufen_mit_p[0].lage, schraeg)
    if stufen_mit_p and rand is None:
        rand = randanteil(
            struktur.edofs,
            gesperrt,
            struktur.elementmatrix,
            stufen_mit_p[0].lage,
            struktur.aktiv,
            schraeg,
        )
    return replace(
        struktur,
        feder_stufen=tuple(feder_stufen),
        prolongationen=prolongationen,
        restriktionen=restriktionen,
        schraeg=schraeg,
        rand=rand,
    )


def mit_sperren(
    struktur: MehrgitterStruktur,
    schraeg: tuple[np.ndarray, np.ndarray] | None,
    feder_diagonale: np.ndarray | None = None,
) -> MehrgitterStruktur:
    """Dieselbe Struktur mit anderen schrägen Sperren (Kontaktmenge, `fem/kontakt.py`).

    Bitgleich zu `baue_struktur` mit diesen Sperren, aber die Gitterstufen samt Mustern werden
    geteilt statt neu gebaut. Gemessen am U-Halter 1,2 mm (15.12.2026): `baue_struktur` 14,1 s,
    davon 12,1 s die Muster der Grobstufen.

    Args:
        feder_diagonale: Wie bei `baue_struktur`; die Struktur hält sie nicht selbst.
    """
    vorrat = struktur.vorrat
    if "p" not in vorrat:
        # Die gröberen; die feinste braucht nur `_erste_gemaskt`, und es hält sie selbst nicht.
        vorrat["p"] = tuple(prolongation(*s.abmessungen) for s in struktur.stufen[:-1])
    stufen_mit_p = tuple(
        replace(s, p=p)
        for s, p in zip(struktur.stufen, (None, *vorrat["p"])[: len(struktur.stufen)], strict=True)
    )
    return _mit_lagerteil(struktur, stufen_mit_p, feder_diagonale, schraeg, vorrat)


def _erste_gemaskt(
    p0_rechnen: Callable[[], sp.csr_matrix],
    gesperrt: np.ndarray,
    schraeg: tuple[np.ndarray, np.ndarray] | None,
    vorlage_schraeg: tuple[np.ndarray, np.ndarray] | None,
    vorrat: dict,
) -> tuple[sp.csr_matrix, np.ndarray]:
    """Die gemaskte feinste Prolongation und ihre toten Grob-Freiheitsgrade, bitgleich zu
    `_maskiere(Π P0, gesperrt)` in `gemaskte_prolongationen`.

    Außerhalb der Sperrknoten der Vorlage ist Π die Einheitsmatrix (1,0 * x ist x); diese Zeilen,
    schon maskiert, hält der Vorrat einmal. Je Kontaktmenge entstehen nur die Zeilen der
    Sperrknoten der Vorlage neu und werden eingefügt (am U-Halter 1,2 mm statt 0,52 s für zwei
    Matrixprodukte über ganz P0). Liegen die neuen Sperrknoten nicht in denen der Vorlage, der
    allgemeine Weg. P0 (`p0_rechnen`) hat sortierte Spaltenindizes; das Ergebnis auch.
    """
    ndof = gesperrt.size
    knoten = np.empty(0, dtype=np.int64) if schraeg is None else np.asarray(schraeg[0])
    alt = np.empty(0, dtype=np.int64) if vorlage_schraeg is None else vorlage_schraeg[0]
    if not np.isin(knoten, alt).all():
        p0 = p0_rechnen()
        roh = (projektor(ndof, schraeg) @ p0).tocsr() if knoten.size else p0
        return _maskiere(roh, gesperrt)
    fest = vorrat.get("erste")
    if fest is None or not np.array_equal(fest[0], alt):
        # Zeilen der Sperrknoten der Vorlage leer, gesperrte Zeilen und Nullen heraus.
        p0 = p0_rechnen()
        zeilen = (3 * alt[:, None] + np.arange(3)).ravel()
        sperr = np.zeros(ndof, dtype=bool)
        sperr[zeilen] = True
        zeile = np.repeat(np.arange(ndof), np.diff(p0.indptr))
        bleibt = ~sperr[zeile] & ~gesperrt[zeile] & (p0.data != 0.0)
        zeiger = np.zeros(ndof + 1, dtype=p0.indptr.dtype)
        np.cumsum(np.bincount(zeile[bleibt], minlength=ndof), out=zeiger[1:])
        indizes = p0.indices[bleibt]
        fest = (
            alt.copy(),
            zeilen,
            zeiger,
            indizes,
            p0.data[bleibt],
            np.bincount(indizes, minlength=p0.shape[1]),
            p0[zeilen],
        )
        vorrat["erste"] = fest
    _, zeilen, zeiger, indizes, daten, zahl, p0_sperr = fest
    # Π in den Zeilen der Sperrknoten der Vorlage, in deren (aufsteigender) Nummerierung:
    # dieselben Werte und dieselbe Spaltenfolge je Zeile wie in `projektor`, also dasselbe Produkt.
    if knoten.size:
        lokal = (np.searchsorted(alt, knoten), schraeg[1])
        teil = (projektor(zeilen.size, lokal) @ p0_sperr).tocsr()
    else:
        teil = p0_sperr.copy()
    teil.sort_indices()
    traegt = teil.data != 0.0
    tot = (zahl + np.bincount(teil.indices[traegt], minlength=zahl.size)) == 0
    teilzeile = np.repeat(np.arange(zeilen.size), np.diff(teil.indptr))
    behalten = traegt & ~tot[teil.indices]
    laenge = np.zeros(ndof, dtype=zeiger.dtype)
    laenge[zeilen] = np.bincount(teilzeile[behalten], minlength=zeilen.size)
    neu_zeiger = zeiger.copy()
    neu_zeiger[1:] += np.cumsum(laenge)
    stelle = zeiger[zeilen[teilzeile[behalten]]]
    q = sp.csr_matrix(
        (
            np.insert(daten, stelle, teil.data[behalten]),
            np.insert(indizes, stelle, teil.indices[behalten]),
            neu_zeiger,
        ),
        shape=(ndof, zahl.size),
    )
    q.has_sorted_indices = True
    return q, tot


def _rand_aus_der_vorlage(
    struktur: MehrgitterStruktur,
    lage: np.ndarray,
    schraeg: tuple[np.ndarray, np.ndarray] | None,
) -> Randanteil | None:
    """Der Randanteil bei neuen Sperren aus dem der Vorlage, oder None, wenn das nicht geht.

    Liegen die neuen Sperrknoten in denen der Vorlage, bleiben die Elemente ohne Sperrknoten der
    Vorlage unverändert; neu gerechnet werden nur die an deren Sperrknoten (dieselbe Formel,
    `_randvorlage`). Am U-Halter 1,2 mm 0,47 s je Kontaktmenge für die ganze Rechnung.
    """
    alt = struktur.rand
    alt_knoten = _sperrknoten(struktur.gesperrt.size // 3, struktur.schraeg)
    if alt is None or alt_knoten is None:
        return None
    neu_knoten = np.empty(0, dtype=np.int64) if schraeg is None else np.asarray(schraeg[0])
    if not np.all(alt_knoten[neu_knoten] >= 0):
        return None
    edofs = struktur.edofs
    an_alten = (alt_knoten[edofs[alt.elemente][:, 0::3] // 3] >= 0).any(axis=1)
    kandidaten = alt.elemente[an_alten]
    unfrei = struktur.gesperrt[edofs[kandidaten]].any(axis=1)
    neue = _sperrknoten(struktur.gesperrt.size // 3, schraeg)
    if neue is not None:
        unfrei |= (neue[edofs[kandidaten][:, 0::3] // 3] >= 0).any(axis=1)
    rechnen = kandidaten[unfrei]
    elemente = np.concatenate([alt.elemente[~an_alten], rechnen])
    vorlage = np.concatenate(
        [
            alt.vorlage[~an_alten],
            _randvorlage(edofs, struktur.gesperrt, struktur.elementmatrix, lage, rechnen, schraeg),
        ]
    )
    folge = np.argsort(elemente, kind="stable")
    return Randanteil(elemente[folge], np.ascontiguousarray(vorlage[folge]))


def mit_elementmatrix(
    struktur: MehrgitterStruktur, elementmatrix: np.ndarray
) -> MehrgitterStruktur:
    """Dieselbe Struktur mit anderer Elementmatrix (Werkstoff); der Randanteil hängt an ihr."""
    neu = replace(struktur, elementmatrix=np.asarray(elementmatrix, dtype=np.float64))
    if struktur.rand is None or not struktur.stufen:
        return neu
    return replace(
        neu,
        rand=randanteil(
            neu.edofs,
            neu.gesperrt,
            neu.elementmatrix,
            neu.stufen[0].lage,
            neu.aktiv,
            neu.schraeg,
        ),
    )


# ---------------------------------------------------------------------------
# Grobmatrizen je Matrix: elementweises Galerkin
# ---------------------------------------------------------------------------


def _maskiere(p: sp.csr_matrix, fein_gesperrt: np.ndarray) -> tuple[sp.csr_matrix, np.ndarray]:
    """P mit genullten Zeilen gesperrter Fein-Freiheitsgrade und die toten Grob-Freiheitsgrade.

    Tot ist ein Grob-Freiheitsgrad, dessen Spalte nach dem Nullen ganz leer ist.
    """
    frei = (~fein_gesperrt).astype(np.float64)
    tot = (abs(p).T @ frei) == 0.0
    q = (sp.diags(frei) @ p @ sp.diags((~tot).astype(np.float64))).tocsr()
    q.eliminate_zeros()
    return q, tot


def gemaskte_prolongationen(
    gesperrt: np.ndarray,
    stufen: tuple[Gitterstufe, ...],
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
) -> tuple[sp.csr_matrix, ...]:
    """Die gemaskten Prolongationen aller Stufen, ausgehend von den Lagern der feinsten.

    Mit schrägen Sperren ist die feinste Π P (`fem/schraeg.py`).
    """
    ergebnis: list[sp.csr_matrix] = []
    for nummer, stufe in enumerate(stufen):
        if stufe.p is None:
            raise ValueError(
                "Die Grobstufe hat keine ungemaskte Prolongation mehr; die gemaskten stehen in "
                "`MehrgitterStruktur.prolongationen`."
            )
        roh = stufe.p
        if nummer == 0 and schraeg is not None and np.asarray(schraeg[0]).size:
            roh = (projektor(roh.shape[0], schraeg) @ roh).tocsr()
        p, gesperrt = _maskiere(roh, gesperrt)
        ergebnis.append(p)
    return tuple(ergebnis)


def _prolongationen_der(struktur: MehrgitterStruktur) -> tuple[sp.csr_matrix, ...]:
    """Die fertigen aus der Struktur, sonst (von Hand gebaut) frisch gerechnet."""
    if len(struktur.prolongationen) == len(struktur.stufen):
        return struktur.prolongationen
    return gemaskte_prolongationen(struktur.gesperrt, struktur.stufen, struktur.schraeg)


def _restriktionen_der(struktur: MehrgitterStruktur) -> tuple[sp.csr_matrix, ...]:
    if len(struktur.restriktionen) == len(struktur.stufen):
        return struktur.restriktionen
    return tuple(p.T.tocsr() for p in _prolongationen_der(struktur))


def ohne_nullen(a: sp.csr_matrix) -> sp.csr_matrix:
    """Dieselbe Matrix ohne gespeicherte Nullen, als neue Felder (`a` und sein Muster bleiben).

    Gleich `a.eliminate_zeros()`, das an Ort und Stelle und auf einem Kern verdichtet; Index und
    Zeiger gehören aber dem festen Muster und müssten dafür vorher kopiert werden.
    """
    if not _NUMBA:
        neu = sp.csr_matrix((a.data, a.indices.copy(), a.indptr.copy()), shape=a.shape)
        neu.eliminate_zeros()
        return neu
    zeiger = np.zeros_like(a.indptr)
    _zaehle_zeilen(a.data, a.indptr, zeiger)
    np.cumsum(zeiger, out=zeiger)
    daten = np.empty(int(zeiger[-1]), dtype=a.data.dtype)
    indizes = np.empty(int(zeiger[-1]), dtype=a.indices.dtype)
    _verdichte(a.data, a.indices, a.indptr, zeiger, daten, indizes)
    return sp.csr_matrix((daten, indizes, zeiger), shape=a.shape)


def _erste_stufen(
    struktur: MehrgitterStruktur, skalierung: np.ndarray, rand: Randanteil
) -> tuple[sp.csr_matrix, np.ndarray | None]:
    """Die Matrix der ersten Grobstufe und die Elementmatrizen der zweiten, unmittelbar aus den
    Skalierungen (28.12.2026).

    Die Elementmatrix eines Grobelements ist Summe_c s_c M_c mit den acht festen Produkten
    M_c = T_c^T K_e T_c, die der zweiten Stufe Summe_{c', c} s_{c', c} T_c'^T M_c T_c' mit 64
    festen Produkten. Die Elementmatrizen der ersten Stufe (4,6 kB je Grobelement, 0,58 GB an
    Halter1 0,7 mm) müssen dafür nicht entstehen. Lager-Elemente gehen als Zusatz ihres
    Grobelements ein (`Randanteil`).
    """
    t = kinduebertragung()
    stufe = struktur.stufen[0]
    m = np.einsum("cia,ij,cjb->cab", t, struktur.elementmatrix, t)
    gewichte = np.zeros((stufe.nel, 8))
    gewichte[stufe.eltern, stufe.lage] = skalierung
    betroffen = rand.elemente
    gewichte[stufe.eltern[betroffen], stufe.lage[betroffen]] = 0.0
    # s_e T_c^T (D K D) T_c: die Vorlage ist fest, je Iteration nur die Skalierung.
    folge = np.argsort(stufe.eltern[betroffen], kind="stable")
    grobe, anfang = np.unique(stufe.eltern[betroffen][folge], return_index=True)
    zusatz = np.zeros((grobe.size, 24, 24))
    grenzen = np.append(anfang, folge.size)
    _summiere_rand(skalierung[betroffen], rand.vorlage, folge, grenzen, zusatz)
    zusatz_nr = np.full(stufe.nel, -1, dtype=np.int64)
    zusatz_nr[grobe] = np.arange(grobe.size)
    muster = stufe.muster
    daten = np.empty(muster.nnz)
    _erste_stufe_kern(
        gewichte,
        np.ascontiguousarray(m.reshape(8, 576).T),
        zusatz_nr,
        zusatz.reshape(-1, 576),
        muster.quellen,
        muster.zeiger,
        daten,
    )
    a = sp.csr_matrix((daten, muster.indices, muster.indptr), shape=(muster.ndof, muster.ndof))
    if len(struktur.stufen) < 2:
        return a, None
    zweite = struktur.stufen[1]
    m2 = np.einsum("dia,cij,djb->dcab", t, m, t, optimize=True).reshape(64, 576)
    gewichte2 = np.zeros((zweite.nel, 8, 8))
    gewichte2[zweite.eltern, zweite.lage] = gewichte
    elemente = (gewichte2.reshape(-1, 64) @ m2).reshape(-1, 24, 24)
    tc = t[zweite.lage[grobe]]
    np.add.at(elemente, zweite.eltern[grobe], tc.transpose(0, 2, 1) @ zusatz @ tc)
    return a, elemente


def galerkin_grobmatrizen(
    struktur: MehrgitterStruktur, k: sp.spmatrix, skalierung: np.ndarray
) -> tuple[list[sp.csr_matrix], list[sp.csr_matrix]]:
    """Die Matrizen aller Stufen und die gemaskten Prolongationen.

    `matrizen[0]` ist `k` selbst; `matrizen[l + 1]` ist P_l^T matrizen[l] P_l
    mit 1 auf der Diagonalen toter Freiheitsgrade, `prolongationen[l]` ist
    P_l mit genullten Zeilen gesperrter (Stufe 0) bzw. toter (darunter)
    Freiheitsgrade der feineren Stufe.

    **Elementweise statt Sparse-Produkt**, siehe Modulkopf. Auf Stufe 1 traegt
    jedes Feinelement s_e T_c^T K_e T_c bei; die acht Produkte M_c = T_c^T
    K_e T_c sind fuer alle ungesperrten Elemente gleich, ihr Beitrag ist also
    eine Matrixmultiplikation (nel_grob, 8) x (8, 576); mit Numba entfallen
    diese Elementmatrizen ganz (`_erste_stufen`). Nur Elemente mit
    gesperrten Freiheitsgraden rechnen einzeln mit D_e K_e D_e. Ab Stufe 2
    traegt jedes Element seine eigene Matrix weiter, je Lage c ein Produkt
    T_c^T K T_c fuer alle Elemente zugleich.

    Voraussetzung: `k` ist aus `skalierung` und `struktur.elementmatrix`
    zusammengebaut (Lager wie pyMOTO: Zeile und Spalte null, 1 auf der
    Diagonalen). Passt beides nicht zusammen, ist der Vorkonditionierer
    schlechter, die Loesung aber nicht falsch: Geloest wird gegen `k`.
    """
    t = kinduebertragung()
    ke = struktur.elementmatrix
    if struktur.aktiv is not None:
        # Leere Elemente tragen nichts bei (Testliste S4): Gewicht null, nie ein Sonderfall.
        skalierung = np.where(struktur.aktiv, skalierung, 0.0)
    matrizen: list[sp.csr_matrix] = [k if _matrixfrei(k) else sp.csr_matrix(k)]
    prolongationen = list(_prolongationen_der(struktur))
    elemente: np.ndarray | None = None
    zweite_elemente: np.ndarray | None = None
    direkt = _NUMBA and bool(struktur.stufen) and struktur.stufen[0].muster.quellen is not None
    for nummer, stufe in enumerate(struktur.stufen):
        if nummer == 0:
            rand = struktur.rand
            if rand is None:
                rand = randanteil(
                    struktur.edofs,
                    struktur.gesperrt,
                    ke,
                    stufe.lage,
                    struktur.aktiv,
                    struktur.schraeg,
                )
            if direkt:
                a, zweite_elemente = _erste_stufen(struktur, skalierung, rand)
                matrizen.append(_mit_diagonale(a, struktur, nummer))
                continue
            betroffen = rand.elemente
            m = np.einsum("cia,ij,cjb->cab", t, ke, t).reshape(8, 576)
            gewichte = np.zeros((stufe.nel, 8))
            gewichte[stufe.eltern, stufe.lage] = skalierung
            gewichte[stufe.eltern[betroffen], stufe.lage[betroffen]] = 0.0
            neu = (gewichte @ m).reshape(-1, 24, 24)
            if betroffen.size:
                # s_e T_c^T (D K D) T_c: die Vorlage ist fest, je Iteration nur die Skalierung.
                beitrag = skalierung[betroffen, None, None] * rand.vorlage
                np.add.at(neu, stufe.eltern[betroffen], beitrag)
        elif nummer == 1 and zweite_elemente is not None:
            neu = zweite_elemente
        else:
            # Tote Freiheitsgrade der feineren Stufe haben in `elemente` schon
            # Zeile und Spalte null (Diagonale null bei positiv semidefiniten
            # Elementmatrizen); die Maske ist dort also bereits erfuellt.
            assert elemente is not None
            neu = grobe_elemente(elemente, stufe)
        elemente = neu
        matrizen.append(_mit_diagonale(stufe.muster.matrix(elemente), struktur, nummer))
    return matrizen, prolongationen


def _mit_diagonale(a: sp.csr_matrix, struktur: MehrgitterStruktur, nummer: int) -> sp.csr_matrix:
    """Die Grobmatrix mit Federanteil, 1 auf der Diagonalen toter Freiheitsgrade, ohne Nullen."""
    if struktur.feder_stufen:
        a = (a + struktur.feder_stufen[nummer]).tocsr()
        diagonale = a.diagonal()
        return (a + sp.diags(np.where(diagonale == 0.0, 1.0, 0.0))).tocsr()
    # Dasselbe wie `a + sp.diags(...)` ohne die zwei Kopien (10.12.2026): Die Addition von scipy
    # verwirft die Nullen ebenfalls. Struktur und Werte bitgleich.
    plaetze = struktur.stufen[nummer].muster.diagonale
    a.data[plaetze[a.data[plaetze] == 0.0]] = 1.0
    return ohne_nullen(a)


def grobe_elemente(fein: np.ndarray, stufe: Gitterstufe) -> np.ndarray:
    """Die Elementmatrizen der Stufe aus denen der feineren: Summe der Kinder T_c^T E T_c.

    Mit Numba ein paralleler Kern (gleich bis auf Rundung), sonst Stapelprodukte je Lage c.
    """
    t = kinduebertragung()
    if _NUMBA:
        tabelle = np.full((stufe.nel, 8), -1, dtype=np.int64)
        tabelle[stufe.eltern, stufe.lage] = np.arange(stufe.eltern.size)
        w = np.ascontiguousarray(t[:, 0::3, 0::3])
        return _grobe_elemente_kern(np.ascontiguousarray(fein), tabelle, w)
    neu = np.zeros((stufe.nel, 24, 24))
    for c, kinder in enumerate(stufe.kinder):
        if kinder.size:
            neu[stufe.eltern[kinder]] += t[c].T @ fein[kinder] @ t[c]
    return neu


# ---------------------------------------------------------------------------
# Hierarchie, Glaetter, V-Zyklus, CG
# ---------------------------------------------------------------------------


class GrobstufeSingulaer(RuntimeError):
    """Die groebste Stufe laesst sich nicht zerlegen."""


@dataclass
class Hierarchie:
    """Was je Matrix neu entsteht: Matrizen, Uebertragungen, Glaetterdaten."""

    matrizen: list[sp.csr_matrix]
    prolongationen: list[sp.csr_matrix]
    restriktionen: list[sp.csr_matrix]
    diagonalen_inv: list[np.ndarray]
    lambda_max: list[float]
    grob_lu: object

    def speicher_bytes(self) -> int:
        """Alle Stufen samt der feinsten Matrix (wie bei `AmgLoeser`) und der Zerlegung."""
        summe = 0
        for a in self.matrizen + self.prolongationen + self.restriktionen:
            summe += _bytes(a)
        summe += sum(int(d.nbytes) for d in self.diagonalen_inv)
        n = int(self.grob_lu.shape[0])  # type: ignore[attr-defined]
        summe += int(self.grob_lu.nnz) * 12 + 4 * n * 4  # type: ignore[attr-defined]
        return summe


def elementschranke(elementmatrix: np.ndarray) -> float:
    """Obere Schranke fuer lambda_max(D^-1 K) der feinsten Stufe: max(lambda_0, 1).

    lambda_0 = lambda_max(diag(K_0)^-1 K_0) der Elementmatrix. Fuer K = Summe s_e K_e gilt
    x^T K x = Summe s_e x_e^T K_e x_e <= lambda_0 Summe s_e x_e^T diag(K_e) x_e = lambda_0 x^T D x,
    denn D ist die Summe der Elementdiagonalen und s_e faellt heraus. Gesperrte und tote
    Freiheitsgrade machen aus K_e eine Hauptuntermatrix (Quotient nach Cauchy hoechstens
    lambda_0); ihre Zeilen tragen nur die Diagonale (Quotient 1), Federn ebenso. Die Schranke
    haengt also nur am Werkstoff.

    **Statt Lanczos auf der feinsten Stufe (Stufe 2, 10.12.2026).** Sie liegt am Kragarm 2 mm um
    das 1,74- bis 1,82-fache ueber dem genauen Wert (Lanczos mal Zuschlag um das 1,09- bis
    1,10-fache); die CG-Schritte blieben trotzdem gleich (Grobkorrektur traegt), und der Lauf
    bei 1 mm mit 100 Iterationen wurde 324 -> 288 s schneller (CG-Schritte 1305 -> 1280).
    """
    k0 = np.asarray(elementmatrix, dtype=np.float64)
    d = np.sqrt(np.diag(k0))
    if np.any(d <= 0.0) or not np.all(np.isfinite(d)):
        raise ValueError("Die Elementmatrix hat Diagonalwerte, die nicht positiv sind.")
    return max(float(np.linalg.eigvalsh(k0 / np.outer(d, d)).max()), 1.0)


def sperrschranke(
    elementmatrix: np.ndarray, sperrdaten: tuple[tuple[np.ndarray, np.ndarray], np.ndarray] | None
) -> float:
    """Obere Schranke für lambda_max(D^-1 A) der feinsten Stufe, auch mit schrägen Sperren.

    Mit Sperren ist A = Π K Π + B Q (`fem/schraeg.py`) und D = diag(A). Mit y = Π x gilt nach
    `elementschranke` x^T Π K Π x = y^T K y <= lambda_0 y^T diag(K) y. Außerhalb der Sperrknoten
    ist y = x und diag(A) = diag(K), der Quotient also höchstens lambda_0. An einem Sperrknoten n
    ist der Beitrag x_n^T M_n x_n mit M_n = lambda_0 Π_n diag(K_nn) Π_n + b_n Q_n; er ist höchstens
    mu_n x_n^T D_n x_n mit mu_n = lambda_max(D_n^-1/2 M_n D_n^-1/2), D_n die Diagonale von
    Π_n K_nn Π_n + b_n Q_n. Also lambda_max(D^-1 A) <= max(lambda_0, 1, max_n mu_n). Ohne Sperren
    ist das `elementschranke`.

    **Statt Lanczos auf der feinsten Stufe mit Bolzenlager (15.12.2026).** An der Lochplatte der
    Tests liegt die Schranke beim 2,0- bis 2,3-fachen des genauen Werts (ohne Sperren 1,7 bis 1,8).

    Args:
        elementmatrix: Die Elementmatrix K_0 (24, 24).
        sperrdaten: Sperren (Knoten, Projektoren Q) und Knotenblöcke K_nn, oder None
            (`MatrixfreieMatrix.sperrdaten`).
    """
    lambda_0 = elementschranke(elementmatrix)
    if sperrdaten is None:
        return lambda_0
    (_, q), bloecke = sperrdaten
    if q.shape[0] == 0:
        return lambda_0
    b = sperrdiagonale(bloecke)
    pi = np.eye(3)[None] - q
    d = np.diagonal(pi @ bloecke @ pi + b[:, None, None] * q, axis1=1, axis2=2)
    if np.any(d <= 0.0):
        raise ValueError("Ein schräg gesperrter Knoten hat keine Steifigkeit.")
    diag_k = np.diagonal(bloecke, axis1=1, axis2=2)
    m = lambda_0 * (pi @ (diag_k[:, :, None] * pi)) + b[:, None, None] * q
    w = 1.0 / np.sqrt(d)
    mu = np.linalg.eigvalsh(w[:, :, None] * m * w[:, None, :]).max(axis=1)
    return max(lambda_0, float(mu.max()))


def lambda_max(a: sp.csr_matrix, dinv: np.ndarray, rng: np.random.Generator) -> float:
    """Groesster Eigenwert von D^-1 A, ueber Lanczos auf D^-1/2 A D^-1/2, mal Zuschlag."""
    s = np.sqrt(dinv)
    v = rng.standard_normal(a.shape[0])
    v /= np.linalg.norm(v)
    alpha: list[float] = []
    beta: list[float] = []
    v_alt = np.zeros_like(v)
    b = 0.0
    for _ in range(min(LANCZOS_SCHRITTE, a.shape[0])):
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


def _matrixfrei(k: object) -> bool:
    """Ob `k` der matrixfreie Feinoperator ist (`fem/matrixfrei.py`) und keine Matrix."""
    return bool(getattr(k, "matrixfrei", False))


def _bytes(a: object) -> int:
    """Speicher einer Matrix der Hierarchie, CSR oder matrixfrei."""
    if _matrixfrei(a):
        return int(a.speicher_bytes())  # type: ignore[attr-defined]
    return int(a.data.nbytes + a.indices.nbytes + a.indptr.nbytes)  # type: ignore[attr-defined]


def _diagonale_der_feinsten(k: sp.csr_matrix, plaetze: np.ndarray | None) -> np.ndarray:
    """Die Diagonale der feinsten Matrix, aus festen Plätzen, wenn die zur Matrix passen.

    `k.diagonal()` kostet bei 1 mm 141 ms, `k.data[plaetze]` 11 ms (gemessen, bitgleich). Die
    Plätze gehören zum Nichtnullmuster des Operators; eine Matrix mit anderem Muster bekäme mit
    ihnen eine falsche Diagonale. Darum wird vorher geprüft (drei Vergleiche über ndof, rund 3 ms),
    dass jeder Platz in seiner Zeile liegt und auf die Spalte der Diagonale zeigt; sonst gilt wie
    früher `k.diagonal()`.
    """
    n = k.shape[0]
    if _matrixfrei(k):
        return k.diagonal()
    if (
        plaetze is not None
        and plaetze.shape == (n,)
        and k.format == "csr"
        and bool(np.all(plaetze >= k.indptr[:-1]))
        and bool(np.all(plaetze < k.indptr[1:]))
        and bool(np.array_equal(k.indices[plaetze], np.arange(n)))
    ):
        return k.data[plaetze]
    return k.diagonal()


def baue_hierarchie(
    struktur: MehrgitterStruktur, k: sp.spmatrix, skalierung: np.ndarray, keim: int
) -> Hierarchie:
    """Grobmatrizen, Diagonalen, Spektralradien und die Zerlegung der groebsten Stufe.

    Raises:
        ValueError: wenn eine Stufe eine Diagonale ohne positiven Wert hat.
        GrobstufeSingulaer: wenn SuperLU die groebste Stufe nicht zerlegt.
    """
    matrizen, prolongationen = galerkin_grobmatrizen(struktur, k, skalierung)
    diagonalen_inv = []
    for nummer, a in enumerate(matrizen[:-1]):
        d = _diagonale_der_feinsten(a, struktur.diagonalplaetze) if nummer == 0 else a.diagonal()
        if np.any(d <= 0.0) or not np.all(np.isfinite(d)):
            raise ValueError(
                f"Stufe {nummer} des Mehrgitters hat Diagonalwerte, die nicht positiv sind. "
                "Die Steifigkeitsmatrix ist dann nicht positiv definit; prüfe Skalierung und Lager."
            )
        diagonalen_inv.append(1.0 / d)
    # Fester Keim wie bei LOESER_KEIM: ein eigener Generator, der globale
    # Zufall bleibt unberuehrt. Ein Generator fuer alle Stufen nacheinander.
    rng = np.random.default_rng(keim)
    # Lanczos rechnet auf den Zeilenblock-Threads (bitgleich, `fem/parallel.py`): Es ist je
    # Stufe ein Matrix-Vektor-Produkt je Schritt (gemessen 1025 -> 653 ms bei 1 mm). Die Huelle
    # ist nur fuer diesen Aufruf; die Matrizen der Hierarchie bleiben scipy-Matrizen.
    # Die feinste Stufe nimmt die Elementschranke (`elementschranke`), die Grobstufen Lanczos.
    # Mit schrägen Sperren mischt Π K Π die Achsen; die Schranke bekommt dann je Sperrknoten
    # einen 3x3-Anteil (`sperrschranke`). Nur ohne die Knotenblöcke (CSR auf der feinsten Stufe,
    # Feder an einem Sperrknoten) rechnet auch die feinste Stufe mit Lanczos.
    schraeg = struktur.schraeg is not None and np.asarray(struktur.schraeg[0]).size > 0
    sperrdaten = matrizen[0].sperrdaten() if schraeg and _matrixfrei(matrizen[0]) else None
    mit_schranke = not schraeg or sperrdaten is not None
    spektral = [
        sperrschranke(struktur.elementmatrix, sperrdaten)
        if nummer == 0 and mit_schranke
        else lambda_max(parallelisiere(a, THREAD_SCHWELLE_LOESER), d, rng)
        for nummer, (a, d) in enumerate(zip(matrizen[:-1], diagonalen_inv, strict=True))
    ]
    grobste = matrizen[-1]
    if not sp.issparse(grobste):
        # Hat die Hierarchie nur eine Stufe, ist die feinste zugleich die groebste; matrixfrei
        # (`MatrixfreieMatrix`) wird sie fuer die Zerlegung einmal gebaut (10.12.2026).
        grobste = grobste.tocsr()
    try:
        grob_lu = zerlege_spd(grobste)
    except RuntimeError as fehler:
        raise GrobstufeSingulaer(
            f"Die gröbste Stufe des Mehrgitters lässt sich nicht zerlegen: {fehler}"
        ) from fehler
    return Hierarchie(
        matrizen=matrizen,
        prolongationen=prolongationen,
        restriktionen=list(_restriktionen_der(struktur)),
        diagonalen_inv=diagonalen_inv,
        lambda_max=spektral,
        grob_lu=grob_lu,
    )


class _GrobLoesungEinfach:
    """Die gröbste Zerlegung (float64) hinter einer float32-Schnittstelle."""

    def __init__(self, lu: object) -> None:
        self.lu = lu
        self.shape = lu.shape  # type: ignore[attr-defined]
        self.nnz = lu.nnz  # type: ignore[attr-defined]

    def solve(self, b: np.ndarray) -> np.ndarray:
        x = self.lu.solve(np.asarray(b, dtype=np.float64))  # type: ignore[attr-defined]
        return np.asarray(x).astype(np.float32)


def _als_csr(a: object) -> sp.csr_matrix:
    """Eine CSR-Matrix der Hierarchie, auch aus der Threadhülle (`fem/parallel.py`)."""
    if sp.issparse(a):
        return a.tocsr()  # type: ignore[union-attr]
    return sp.csr_matrix(
        (a.data, a.indices, a.indptr),  # type: ignore[attr-defined]
        shape=a.shape,  # type: ignore[attr-defined]
    )


def _einfache_matrix(a: object) -> object:
    """Eine Grobmatrix in float32: in 3x3-Blöcken, ohne Numba als CSR-Matrix auf Threads."""
    csr = _als_csr(a)
    if _NUMBA:
        return Blockmatrix(csr)
    return parallelisiere(csr.astype(np.float32), THREAD_SCHWELLE_LOESER)


def einfache_hierarchie(h: Hierarchie) -> Hierarchie | None:
    """Die Hierarchie in float32 (`EINFACHER_ZYKLUS`), oder None, wo das nicht geht.

    Nur mit matrixfreiem Feinoperator, der eine float32-Fassung hat (auch mit schrägen Sperren); mit
    CSR auf der feinsten Stufe bliebe die größte Matrix doppelt im Speicher. Die gröbste Stufe
    bleibt die float64-Zerlegung. Spektralradien und Glätterintervalle bleiben dieselben.
    """
    fein = h.matrizen[0]
    if not _matrixfrei(fein) or len(h.matrizen) < 2:
        return None
    fein32 = fein.einfach()  # type: ignore[attr-defined]
    schwelle = THREAD_SCHWELLE_LOESER

    def f32(a: object) -> object:
        return parallelisiere(_als_csr(a).astype(np.float32), schwelle)

    return Hierarchie(
        matrizen=[fein32, *(_einfache_matrix(a) for a in h.matrizen[1:-1]), h.matrizen[-1]],
        prolongationen=[f32(p) for p in h.prolongationen],  # type: ignore[misc]
        restriktionen=[f32(r) for r in h.restriktionen],  # type: ignore[misc]
        diagonalen_inv=[d.astype(np.float32) for d in h.diagonalen_inv],
        lambda_max=h.lambda_max,
        grob_lu=_GrobLoesungEinfach(h.grob_lu),
    )


@dataclass(frozen=True)
class Felder:
    """Die Zwischenfelder einer Stufe des Zyklus, einmal angelegt statt in jedem Schritt neu.

    Ein neues großes Feld kostet unter Windows je Speicherseite einen Seitenfehler; das und das
    einfädige Rechnen von NumPy war rund ein Viertel eines Lösungsschritts (28.12.2026, Halter1
    0,7 mm und Fontblock 0,65 mm).
    """

    r: np.ndarray
    d: np.ndarray
    q: np.ndarray
    x: np.ndarray

    @classmethod
    def fuer(cls, b: np.ndarray) -> Felder:
        """Vier Felder in Länge und Zahlentyp von `b`."""
        return cls(*(np.empty(b.shape, dtype=b.dtype) for _ in range(4)))


def _mal(a: object, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
    """`a @ x` in `aus`; ohne eigenen Weg dafür (scipy) über ein neues Feld."""
    if hasattr(a, "mal"):
        return a.mal(x, aus)
    aus[:] = a @ x  # type: ignore[operator]
    return aus


def tschebyschow(
    a: sp.csr_matrix,
    dinv: np.ndarray,
    lmax: float,
    b: np.ndarray,
    x: np.ndarray | None,
    grad: int,
    felder: Felder | None = None,
) -> np.ndarray:
    """`grad` Schritte Tschebyschow auf D^-1 A im Intervall [lmax / 30, lmax].

    Saad, *Iterative Methods for Sparse Linear Systems*, Algorithmus 12.1, mit
    D^-1 als Vorkonditionierer. `x = None` heisst Start bei null (spart ein
    Matrix-Vektor-Produkt). Mit `felder` ist das Ergebnis `felder.x` und gilt bis zum nächsten
    Gebrauch; `x` darf dann selbst `felder.x` sein. `b` bleibt immer unberührt, darf aber keines
    der Felder sein.
    """
    lmin = lmax * TSCHEBYSCHOW_UNTEN
    theta, delta = 0.5 * (lmax + lmin), 0.5 * (lmax - lmin)
    sigma = theta / delta
    rho = 1.0 / sigma
    if not _NUMBA:  # pragma: no cover - hängt von der Umgebung ab
        r = b.copy() if x is None else b - a @ x
        d = dinv * r / theta
        x = d.copy() if x is None else x + d
        for _ in range(grad - 1):
            r -= a @ d
            rho_neu = 1.0 / (2.0 * sigma - rho)
            d = rho_neu * rho * d + (2.0 * rho_neu / delta) * (dinv * r)
            x += d
            rho = rho_neu
        return x
    f = Felder.fuer(b) if felder is None else felder
    if x is None:
        _tscheb_null(f.d, f.x, f.r, dinv, b, theta)
    else:
        _tscheb_start(f.d, f.x, f.r, dinv, b, x, _mal(a, x, f.q), theta)
    for _ in range(grad - 1):
        rho_neu = 1.0 / (2.0 * sigma - rho)
        c1, c2 = rho_neu * rho, 2.0 * rho_neu / delta
        _tscheb_schritt(f.d, f.x, f.r, dinv, _mal(a, f.d, f.q), c1, c2)
        rho = rho_neu
    return f.x


def v_zyklus(h: Hierarchie, r: np.ndarray, grad: int) -> np.ndarray:
    """Ein V-Zyklus als Vorkonditionierer: z = M^-1 r (`mehrgitterzyklus` mit einem Grobzyklus)."""
    return mehrgitterzyklus(h, r, grad, 1)


def mehrgitterzyklus(
    h: Hierarchie,
    r: np.ndarray,
    grad: int,
    grobzyklen: int,
    felder: list[Felder] | None = None,
) -> np.ndarray:
    """Ein Mehrgitterzyklus als Vorkonditionierer, `grobzyklen` Grobkorrekturen je Grobstufe.

    1 ist der V-Zyklus, 2 der W-Zyklus. Jede Grobkorrektur ist in der Energienorm
    symmetrisch, und vor und nach ihr glaettet derselbe Tschebyschow-Glaetter; der
    Zyklus bleibt damit symmetrisch und positiv, wie CG es verlangt.

    `felder` (`felder_fuer`) hält die Zwischenfelder über die Aufrufe; das Ergebnis gilt dann nur
    bis zum nächsten Aufruf. Ohne sie ist es ein eigenes Feld.

    Raises:
        ValueError: wenn `grobzyklen` kleiner als 1 ist.
    """
    if grobzyklen < 1:
        raise ValueError(
            f"Die Zahl der Grobzyklen muss mindestens 1 sein, angegeben ist {grobzyklen}."
        )
    return _stufe(h, 0, r, grad, grobzyklen, felder_fuer(h, r) if felder is None else felder)


def felder_fuer(h: Hierarchie, r: np.ndarray) -> list[Felder]:
    """Die Zwischenfelder aller Stufen außer der gröbsten, im Zahlentyp von `r`."""
    return [Felder.fuer(np.empty(d.size, dtype=r.dtype)) for d in h.diagonalen_inv]


def _stufe(
    h: Hierarchie, nummer: int, b: np.ndarray, grad: int, grobzyklen: int, felder: list[Felder]
) -> np.ndarray:
    """Stufe `nummer` des Zyklus, rekursiv bis zur groebsten.

    **Bewusst eine Funktion auf Modulebene und keine innere.** Eine innere
    rekursive Funktion haelt sich selbst ueber ihre Closure-Zelle -- ein
    Referenzzyklus, und die Zelle fuer `h` haengt daran. So blieb nach jedem
    Loeser die ganze Hierarchie (feine Matrix, Grobmatrizen, Uebertragungen;
    bei 1 mm rund 1,2 GB) liegen, bis Pythons Garbage Collector der
    Generation 2 lief: gemessen als Saegezahn der Speicherspitze 6,0 -> 9,5 GB
    ueber die Iterationen (`docs/arbeitsstand.md`, "Speichersägezahn").
    """
    if nummer == len(h.matrizen) - 1:
        return np.asarray(h.grob_lu.solve(b))  # type: ignore[attr-defined]
    a = h.matrizen[nummer]
    dinv = h.diagonalen_inv[nummer]
    lmax = h.lambda_max[nummer]
    f = felder[nummer]
    x = tschebyschow(a, dinv, lmax, b, None, grad, f)
    for _ in range(1 if nummer == 0 else grobzyklen):
        if _NUMBA:
            _differenz(f.r, b, _mal(a, x, f.q))
            rest = f.r
        else:  # pragma: no cover - hängt von der Umgebung ab
            rest = b - a @ x
        grob = _stufe(h, nummer + 1, h.restriktionen[nummer] @ rest, grad, grobzyklen, felder)
        if _NUMBA:
            _dazu(x, _mal(h.prolongationen[nummer], grob, f.q))
        else:  # pragma: no cover - hängt von der Umgebung ab
            x = x + h.prolongationen[nummer] @ grob
    return tschebyschow(a, dinv, lmax, b, x, grad, f)


def pcg(
    a: sp.csr_matrix,
    b: np.ndarray,
    m: Callable[[np.ndarray], np.ndarray],
    x0: np.ndarray | None,
    toleranz: float,
    maxit: int,
) -> tuple[np.ndarray, int, str]:
    """Vorkonditioniertes CG; Abbruch bei ||r|| <= toleranz ||b|| (wie scipy und pyamg).

    Gibt (x, Schritte, Grund) zurueck; Grund ist "konvergiert", "deckel"
    oder "indefinit". Indefinit heisst r^T M r <= 0 oder p^T A p <= 0 oder
    nicht endlich: CG ist dann nicht mehr definiert, und weiterzurechnen
    waere stilles Raten.
    """
    x = np.zeros_like(b) if x0 is None else np.array(x0, dtype=np.float64, copy=True)
    r = b - a @ x
    grenze = toleranz * float(np.linalg.norm(b))
    if float(np.linalg.norm(r)) <= grenze:
        return x, 0, "konvergiert"
    z = m(r)
    rz = float(r @ z)
    if not np.isfinite(rz) or rz <= 0.0:
        return x, 0, "indefinit"
    p = z.copy()
    q = np.empty_like(b)
    for schritt in range(1, maxit + 1):
        _mal(a, p, q)
        pq = float(p @ q)
        if not np.isfinite(pq) or pq <= 0.0:
            return x, schritt - 1, "indefinit"
        alpha = rz / pq
        if _NUMBA:
            _cg_schritt(x, r, p, q, alpha)
        else:  # pragma: no cover - hängt von der Umgebung ab
            x += alpha * p
            r -= alpha * q
        if float(np.linalg.norm(r)) <= grenze:
            return x, schritt, "konvergiert"
        z = m(r)
        rz_neu = float(r @ z)
        if not np.isfinite(rz_neu) or rz_neu <= 0.0:
            return x, schritt, "indefinit"
        if _NUMBA:
            _neue_richtung(p, z, rz_neu / rz)
        else:  # pragma: no cover - hängt von der Umgebung ab
            p = z + (rz_neu / rz) * p
        rz = rz_neu
    return x, maxit, "deckel"


# ---------------------------------------------------------------------------
# Der Loeser hinter der Schnittstelle `Loeser`
# ---------------------------------------------------------------------------


class MehrgitterLoeser:
    """CG mit geometrischem Mehrgitter-V-Zyklus (`GROBZYKLEN`), Rueckfall auf AMG.

    Dieselbe Schnittstelle wie `AmgLoeser`: `solve(rechte_seite, start)`
    mit Warmstart, `speicher_bytes()`, danach `iterationen` und `residuum`.
    Dazu fuer Messungen: `rueckfaelle` (0 oder 1), `rueckfallgrund`
    ("deckel", "indefinit", "residuum", "grobstufe" oder None) und
    `verfahren_zuletzt` ("mehrgitter" oder "amg").

    **Nach einem Rueckfall bleibt dieser Loeser bei AMG**, auch fuer die
    weiteren Loesungen derselben Matrix (Lastfaelle, Adjungierte): Hat der
    Zyklus einmal versagt, taugt er fuer diese Matrix nicht, und die
    AMG-Hierarchie ist dann schon bezahlt.
    """

    def __init__(
        self,
        k: sp.spmatrix,
        skalierung: np.ndarray,
        struktur: MehrgitterStruktur,
        knotenkoordinaten: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
    ) -> None:
        # Der matrixfreie Feinoperator bleibt eine Huelle; zum Rueckfall auf AMG wird er gebaut.
        self._matrix = k if _matrixfrei(k) else sp.csr_matrix(k, dtype=np.float64)
        if self._matrix.shape != (struktur.ndof, struktur.ndof):
            raise ValueError(
                f"Die Matrix hat die Form {self._matrix.shape}, das Gitter des Mehrgitters "
                f"{struktur.ndof} Freiheitsgrade."
            )
        s = np.asarray(skalierung, dtype=np.float64)
        if s.shape != (struktur.nel,):
            raise ValueError(
                f"Die Skalierung muss die Form ({struktur.nel},) haben, angegeben ist {s.shape}."
            )
        if not np.isfinite(toleranz) or toleranz <= 0.0:
            raise ValueError(
                f"Die Toleranz des Lösers muss positiv und endlich sein, angegeben ist {toleranz}."
            )
        if maxit < 1:
            raise ValueError(f"Die Iterationsgrenze muss mindestens 1 sein, angegeben ist {maxit}.")
        self.struktur = struktur
        self._koordinaten = np.asarray(knotenkoordinaten, dtype=np.float64)
        self._toleranz = float(toleranz)
        self._maxit = int(maxit)
        self._amg: AmgLoeser | None = None
        self.iterationen: int | None = None
        self.residuum: float | None = None
        """Das echte Residuum der letzten Lösung, ||K u - b|| / ||b||."""
        self.rueckfaelle = 0
        self.rueckfallgrund: str | None = None
        self.verfahren_zuletzt: str | None = None
        self._hierarchie: Hierarchie | None
        try:
            self._hierarchie = baue_hierarchie(struktur, self._matrix, s, LOESER_KEIM)
        except GrobstufeSingulaer:
            self._hierarchie = None
            self.rueckfallgrund = "grobstufe"
        # Zeilenblock-Threads fuer die grossen Stufen, bitgleich (`fem/parallel.py`).
        # Erst nach dem Aufbau: Galerkin und Lanczos laufen auf den scipy-Matrizen.
        schwelle = THREAD_SCHWELLE_LOESER
        self._matrix_par = parallelisiere(self._matrix, schwelle)
        if self._hierarchie is not None:
            h = self._hierarchie
            self._hierarchie = Hierarchie(
                matrizen=[parallelisiere(a, schwelle) for a in h.matrizen],
                prolongationen=[parallelisiere(p, schwelle) for p in h.prolongationen],
                restriktionen=[parallelisiere(r, schwelle) for r in h.restriktionen],
                diagonalen_inv=h.diagonalen_inv,
                lambda_max=h.lambda_max,
                grob_lu=h.grob_lu,
            )

        self._zyklus = self._hierarchie
        self._zyklus_typ: type = np.float64
        # Zwischenfelder des Zyklus und Rest und Ergebnis im jeweils anderen Zahlentyp; angelegt
        # beim ersten Schritt.
        self._felder: list[Felder] | None = None
        self._r_zyklus: np.ndarray | None = None
        self._z: np.ndarray | None = None
        if EINFACHER_ZYKLUS and self._hierarchie is not None:
            einfach = einfache_hierarchie(self._hierarchie)
            if einfach is not None:
                # Die float64-Hierarchie wird danach nicht mehr gebraucht (CG nimmt
                # `_matrix_par`); sie freizugeben spart ihren Speicher.
                self._hierarchie = self._zyklus = einfach
                self._zyklus_typ = np.float32

    @property
    def stufen_ndof(self) -> tuple[int, ...]:
        """Freiheitsgrade je Stufe, die feinste zuerst."""
        return (self.struktur.ndof,) + tuple(st.ndof for st in self.struktur.stufen)

    def _vorkonditioniere(self, r: np.ndarray) -> np.ndarray:
        assert self._zyklus is not None
        if not _NUMBA:  # pragma: no cover - hängt von der Umgebung ab
            rest = r.astype(self._zyklus_typ, copy=False)
            z = mehrgitterzyklus(self._zyklus, rest, TSCHEBYSCHOW_GRAD, GROBZYKLEN)
            return z.astype(np.float64, copy=False)
        if self._felder is None:
            self._r_zyklus = np.empty(r.size, dtype=self._zyklus_typ)
            self._z = np.empty(r.size)
            self._felder = felder_fuer(self._zyklus, self._r_zyklus)
        _wandle(self._r_zyklus, r)
        z = mehrgitterzyklus(
            self._zyklus, self._r_zyklus, TSCHEBYSCHOW_GRAD, GROBZYKLEN, self._felder
        )
        _wandle(self._z, z)
        return self._z

    def solve(self, rechte_seite: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
        """Loest K u = rechte_seite, wahlweise von `start` aus, und prueft nach.

        Raises:
            ValueError: bei falscher Form des Startvektors.
            RuntimeError: wenn auch der Rueckfall auf AMG das Residuum
                verfehlt (Meldung von `AmgLoeser.solve`).
        """
        b = np.asarray(rechte_seite, dtype=np.float64)
        x0 = None
        if start is not None:
            x0 = np.asarray(start, dtype=np.float64)
            if x0.shape != b.shape:
                raise ValueError(
                    f"Der Startvektor muss die Form {b.shape} haben, angegeben ist {x0.shape}."
                )
        norm_b = float(np.linalg.norm(b))
        if norm_b == 0.0:
            self.iterationen, self.residuum = 0, 0.0
            self.verfahren_zuletzt = "amg" if self._amg is not None else "mehrgitter"
            return np.zeros_like(b)
        if self._amg is not None or self._hierarchie is None:
            return self._rueckfall(b, x0, self.rueckfallgrund or "grobstufe")

        deckel = min(self._maxit, MEHRGITTER_DECKEL)
        u, schritte, grund = pcg(
            self._matrix_par, b, self._vorkonditioniere, x0, self._toleranz, deckel
        )
        if grund == "konvergiert":
            residuum = float(np.linalg.norm(self._matrix_par @ u - b) / norm_b)
            if residuum <= RESIDUUM_FAKTOR * self._toleranz:
                self.iterationen, self.residuum = schritte, residuum
                self.verfahren_zuletzt = "mehrgitter"
                return u
            grund = "residuum"
        return self._rueckfall(b, x0, grund)

    def _rueckfall(self, b: np.ndarray, x0: np.ndarray | None, grund: str) -> np.ndarray:
        """AMG gegen dieselbe Matrix; einmal gebaut, fuer alle weiteren Loesungen."""
        if self._amg is None:
            self._amg = AmgLoeser(
                self._matrix.tocsr() if _matrixfrei(self._matrix) else self._matrix,
                starrkoerpermoden(self._koordinaten),
                toleranz=self._toleranz,
                maxit=self._maxit,
            )
            self.rueckfaelle += 1
            self.rueckfallgrund = grund
        self.verfahren_zuletzt = "amg"
        u = self._amg.solve(b, x0)
        self.iterationen, self.residuum = self._amg.iterationen, self._amg.residuum
        return u

    def speicher_bytes(self) -> int:
        """Hierarchie samt feinster Matrix, die feste Struktur und ein etwaiger AMG.

        Die Struktur gehoert dem Operator und wird von allen Loesern einer
        Aufgabe geteilt; sie ist mitgezaehlt, weil sie ohne das Mehrgitter
        nicht da waere.
        """
        summe = self.struktur.speicher_bytes()
        if self._hierarchie is not None:
            summe += self._hierarchie.speicher_bytes()
        else:
            summe += _bytes(self._matrix)
        if self._felder is not None:
            summe += int(self._r_zyklus.nbytes + self._z.nbytes)
            summe += sum(int(f.nbytes) for s in self._felder for f in (s.r, s.d, s.q, s.x))
        if self._amg is not None:
            summe += self._amg.speicher_bytes()
        return summe
