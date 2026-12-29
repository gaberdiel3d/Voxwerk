"""Zeit und Speicher einer Lösung: heutiger Löser gegen eine eigene feinste Stufe (Versuch 2).

Aufruf: python spikes/beschleunigung/adaptive_zeit.py ORDNER [NUMMER ...]
ORDNER kommt aus `adaptive_basislauf.py` (`lauf.yaml`, `dichte_NNN.npy`).

Die feinste Stufe rechnet hier wirklich nur das Nötige: der C-Kern des Programms über die Knoten an
feinen Zellen, dazu eine 3x3-Blockmatrix der großen Zellen und die Interpolation an den hängenden
Knoten. Vektoren behalten die Länge des feinen Gitters (null an den weggelassenen Knoten).
Einteilung nach Regel 1g (`adaptive_optimierung.grobe_bloecke`).
"""

import sys
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from adaptive_optimierung import grobe_bloecke, knoten_von, uebertragung
from numba import njit, prange

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.blockprodukt import Blockmatrix
from voxwerk.fem.matrixfrei import MatrixfreieMatrix, lebende_knoten
from voxwerk.fem.operator import erzeuge_operator, simp_skalierung
from voxwerk.fem.parallel import parallelisiere
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.material import steifigkeit

WIEDERHOLUNGEN = 3
TOLERANZ = 1e-4
"""Wie in der Schleife (`SUCHTOLERANZ`)."""


@njit(parallel=True, cache=True)
def _fuelle(x, haengend, meister, gewicht):
    for i in prange(haengend.size):
        for r in range(3):
            summe = 0.0
            for j in range(4):
                summe += gewicht[i, j] * x[3 * meister[i, j] + r]
            x[3 * haengend[i] + r] = summe


@njit(parallel=True, cache=True)
def _sammle(y, ziele, zeiger, quellen, gewicht):
    for i in prange(ziele.size):
        for r in range(3):
            summe = 0.0
            for k in range(zeiger[i], zeiger[i + 1]):
                summe += gewicht[k] * y[3 * quellen[k] + r]
            y[3 * ziele[i] + r] += summe


@njit(parallel=True, cache=True)
def _loesche(x, knoten):
    for i in prange(knoten.size):
        for r in range(3):
            x[3 * knoten[i] + r] = 0.0


@njit(parallel=True, cache=True)
def _hole(x, knoten, aus):
    for i in prange(knoten.size):
        for r in range(3):
            aus[3 * i + r] = x[3 * knoten[i] + r]


@njit(parallel=True, cache=True)
def _lege_dazu(y, knoten, werte):
    for i in prange(knoten.size):
        for r in range(3):
            y[3 * knoten[i] + r] += werte[3 * i + r]


class Einteilung:
    """Alles, was nur an der Einteilung hängt (alle fünf Schritte neu)."""

    def __init__(self, grob: np.ndarray, leer: np.ndarray, p0: sp.csr_matrix) -> None:
        nz, ny, nx = grob.shape
        form = (nz + 1, ny + 1, nx + 1)
        self.fein = (~grob & ~leer).ravel()
        k, j, i = np.indices(form, sparse=True)
        ungerade = (i % 2 == 1) | (j % 2 == 1) | (k % 2 == 1)
        haengt = knoten_von(grob) & ungerade
        self.haengt = haengt.ravel()
        an_fein = knoten_von(self.fein.reshape(grob.shape))
        self.rand = np.flatnonzero((haengt & an_fein).ravel())
        # Hängende Knoten an feinen Zellen liegen auf Flächen (4 Meister) oder Kanten (2).
        c = mg.prolongation(nx, ny, nz)[::3, ::3].tocsr()[self.rand]
        gz, gy, gx = np.unravel_index(c.indices, tuple(mg._grob(n) + 1 for n in (nz, ny, nx)))
        meister = np.ravel_multi_index((2 * gz, 2 * gy, 2 * gx), form)
        zahl = np.diff(c.indptr)
        if zahl.size and zahl.max() > 4:
            raise RuntimeError("Ein hängender Knoten an einer feinen Zelle hat über vier Meister.")
        platz = np.arange(c.indices.size) - np.repeat(c.indptr[:-1], zahl)
        zeile = np.repeat(np.arange(self.rand.size), zahl)
        self.meister = np.zeros((self.rand.size, 4), np.int64)
        self.gewicht = np.zeros((self.rand.size, 4))
        self.meister[zeile, platz] = meister
        self.gewicht[zeile, platz] = c.data
        folge = np.argsort(meister, kind="stable")
        self.ziele, anfang = np.unique(meister[folge], return_index=True)
        self.zeiger = np.append(anfang, folge.size).astype(np.int64)
        self.quellen = self.rand[zeile[folge]]
        self.quellgewicht = c.data[folge]
        # Große Zellen und ihre Knoten auf dem ersten groben Gitter.
        gross = grob[::2, ::2, ::2]
        voll = np.zeros(tuple(mg._grob(n) for n in grob.shape), bool)
        voll[: gross.shape[0], : gross.shape[1], : gross.shape[2]] = gross
        grobknoten = np.flatnonzero(knoten_von(voll))
        gz, gy, gx = np.unravel_index(grobknoten, tuple(n + 1 for n in voll.shape))
        self.grobdofs = (3 * grobknoten[:, None] + np.arange(3)).ravel()
        self.grob_in_fein = np.ravel_multi_index((2 * gz, 2 * gy, 2 * gx), form)
        self.grob = grob.ravel()
        self.liste = lebende_knoten((nx, ny, nz), self.fein)
        if self.liste is None:
            self.liste = np.arange(self.haengt.size)
        bleibt = sp.diags(np.repeat(~self.haengt, 3).astype(np.float32))
        self.p = (bleibt @ p0.astype(np.float32)).tocsr()
        self.p.eliminate_zeros()
        self.pt = self.p.T.tocsr()


class FeinsteStufe:
    """T'KT x in der Genauigkeit von `fein` und `gross`."""

    def __init__(self, e: Einteilung, fein: object, gross: object, typ: type) -> None:
        self.e, self.fein, self.gross = e, fein, gross
        self.gewicht = e.gewicht.astype(typ)
        self.quellgewicht = e.quellgewicht.astype(typ)
        self.xc = np.empty(e.grobdofs.size, typ)
        self.shape = fein.shape

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        e = self.e
        _fuelle(x, e.rand, e.meister, self.gewicht)
        self.fein.mal(x, aus)
        _loesche(x, e.rand)
        _sammle(aus, e.ziele, e.zeiger, e.quellen, self.quellgewicht)
        _loesche(aus, e.rand)
        if self.xc.size:
            _hole(x, e.grob_in_fein, self.xc)
            _lege_dazu(aus, e.grob_in_fein, self.gross @ self.xc)
        return aus

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(x.size, x.dtype))


def grosse_zellen(struktur: mg.MehrgitterStruktur, s: np.ndarray, e: Einteilung) -> sp.csr_matrix:
    """Die Matrix der großen Zellen auf ihren eigenen Knoten (Summe der acht Kinder, genau)."""
    t = mg.kinduebertragung()
    stufe = struktur.stufen[0]
    m = np.einsum("cia,ij,cjb->cab", t, struktur.elementmatrix, t)
    gewichte = np.zeros((stufe.nel, 8))
    gewichte[stufe.eltern, stufe.lage] = np.where(e.grob, s, 0.0)
    daten = np.empty(stufe.muster.nnz)
    mg._erste_stufe_kern(
        gewichte,
        np.ascontiguousarray(m.reshape(8, 576).T),
        np.full(stufe.nel, -1, dtype=np.int64),
        np.zeros((0, 576)),
        stufe.muster.quellen,
        stufe.muster.zeiger,
        daten,
    )
    n = stufe.muster.ndof
    a = sp.csr_matrix((daten, stufe.muster.indices, stufe.muster.indptr), shape=(n, n))
    a = a[e.grobdofs][:, e.grobdofs].tocsr()
    a.eliminate_zeros()
    a.sort_indices()
    return a


def main() -> None:
    ordner = Path(sys.argv[1])
    a = baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml")).aufgabe
    g = a.gitter
    form = (g.nelz, g.nely, g.nelx)
    abmessungen = (g.nelx, g.nely, g.nelz)
    leer = np.asarray(a.zonen.leer)
    op = erzeuge_operator(
        g, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs, a.federn, aktiv=~leer
    )
    gesperrt = np.zeros(op.ndof // 3, bool)
    gesperrt[np.unique(op.gesperrte_dofs // 3)] = True
    struktur = op.mehrgitterstruktur()
    dateien = sorted(ordner.glob("dichte_*.npy"))
    if len(sys.argv) > 2:
        dateien = [d for d in dateien if int(d.stem[-3:]) in {int(w) for w in sys.argv[2:]}]
    dateien = [dateien[0], *dateien]  # der erste Durchgang übersetzt nur die Numba-Kerne
    print(f"{(~leer).sum()} Elemente, {op.ndof} Freiheitsgrade; Zeiten: Median", flush=True)
    for datei in dateien:
        rho = np.load(datei).astype(np.float64)
        s = simp_skalierung(rho)
        f = np.asarray(a.lastfaelle[0].kraft_bei(rho), float)

        t0 = time.perf_counter()
        k = op.zusammenbauen_matrixfrei(s)
        innen = mg.MehrgitterLoeser(k, s, struktur, op.knotenkoordinaten(), TOLERANZ)
        t_auf = time.perf_counter() - t0
        zeiten = []
        for _ in range(WIEDERHOLUNGEN):
            t0 = time.perf_counter()
            u = innen.solve(f)
            zeiten.append(time.perf_counter() - t0)
        t_voll, n_voll = float(np.median(zeiten)), innen.iterationen

        t0 = time.perf_counter()
        grob = grobe_bloecke(
            rho.reshape(form), leer.reshape(form), gesperrt.reshape([n + 1 for n in form]), 1, True
        )
        e = Einteilung(grob, leer.reshape(form), mg._prolongationen_der(struktur)[0])
        t_ein = time.perf_counter() - t0

        t0 = time.perf_counter()
        gross = grosse_zellen(struktur, s, e)
        fm = k._fm.copy()
        ohne = np.ones(op.ndof // 3, bool)
        ohne[e.liste] = False
        fm.reshape(-1, 3)[ohne] = 0.0
        fein = MatrixfreieMatrix(
            abmessungen,
            op.elementmatrix,
            np.where(e.fein, s, 0.0),
            fm,
            0.0,
            k._feder_dofs,
            k._feder_k,
            lambda: None,
            lebende_knoten=e.liste,
        )
        a64 = FeinsteStufe(e, fein, parallelisiere(gross, 1), np.float64)
        a32 = FeinsteStufe(e, fein.einfach(), Blockmatrix(gross), np.float32)
        d = fein.diagonal()
        dr = d.reshape(-1, 3)
        zusatz = np.einsum("ij,ijr->ijr", e.gewicht**2, np.repeat(dr[e.rand][:, None], 4, axis=1))
        np.add.at(dr, e.meister, zusatz)
        dr[e.rand] = 0.0
        dr[e.grob_in_fein] += gross.diagonal().reshape(-1, 3)
        dinv = np.where(d > 0.0, 1.0 / np.where(d > 0.0, d, 1.0), 0.0)
        lmax = mg.lambda_max(a64, dinv, np.random.default_rng(0))
        h = innen._hierarchie
        h2 = mg.Hierarchie(
            [a32, *h.matrizen[1:]],
            [parallelisiere(e.p, 1), *h.prolongationen[1:]],
            [parallelisiere(e.pt, 1), *h.restriktionen[1:]],
            [dinv.astype(np.float32), *h.diagonalen_inv[1:]],
            [lmax, *h.lambda_max[1:]],
            h.grob_lu,
        )
        t_zusatz = time.perf_counter() - t0

        t_mat, bleibt = uebertragung(grob)
        b = np.zeros(op.ndof)
        b[bleibt] = t_mat.T @ np.where(k._fm > 0, f, 0.0)
        felder, r32, z64 = mg.felder_fuer(h2, f.astype(np.float32)), None, np.empty(op.ndof)
        r32 = np.empty(op.ndof, np.float32)

        def vor(r, h2=h2, felder=felder, r32=r32, z64=z64):
            mg._wandle(r32, r)
            mg._wandle(z64, mg.mehrgitterzyklus(h2, r32, mg.TSCHEBYSCHOW_GRAD, 1, felder))
            return z64

        # Probe: dasselbe Produkt wie T'(K (T x)) aus dem vorigen Versuch.
        x = np.zeros(op.ndof)
        x[bleibt] = np.random.default_rng(1).standard_normal(int(bleibt.sum()))
        x *= k._fm
        soll = t_mat.T @ (k @ (t_mat @ x[bleibt]))
        fehler = np.abs((a64 @ x)[bleibt] - soll).max() / np.abs(soll).max()

        zeiten = []
        for _ in range(WIEDERHOLUNGEN):
            t0 = time.perf_counter()
            v, n_mix, grund = mg.pcg(a64, b, vor, None, TOLERANZ, 700)
            zeiten.append(time.perf_counter() - t0)
        t_mix = float(np.median(zeiten))
        c = float(b @ v) / float(f @ u) - 1

        def je_produkt(m, typ):
            y, aus = np.ones(op.ndof, typ), np.empty(op.ndof, typ)
            zeiten = []
            for _ in range(10):
                t0 = time.perf_counter()
                m.mal(y, aus)
                zeiten.append(time.perf_counter() - t0)
            return 1e3 * float(np.median(zeiten))

        lebend = int(np.count_nonzero(k._fm.reshape(-1, 3).any(axis=1)))
        mb = 2.0**20
        neu = gross.data.nbytes + gross.indices.nbytes + gross.indptr.nbytes
        neu += a32.gross.data.nbytes + a32.gross.indices.nbytes
        neu += sum(m.data.nbytes + m.indices.nbytes + m.indptr.nbytes for m in (e.p, e.pt))
        print(
            f"{datei.stem}: Zellen {1 - 0.875 * grob.sum() / (~leer).sum():.2f}  "
            f"Knoten {(~e.haengt & k._fm.reshape(-1, 3).any(axis=1)).sum() / lebend:.2f}  "
            f"am C-Kern {e.liste.size / lebend:.2f}  Probe {fehler:.0e}  c {100 * c:+.2f} %\n"
            f"   Aufbau {t_auf:.2f} s, dazu {t_zusatz:.2f} s, Einteilung {t_ein:.2f} s\n"
            f"   Lösen {t_voll:.2f} s ({n_voll}) -> {t_mix:.2f} s ({n_mix}, {grund}); je Schritt "
            f"{1e3 * t_voll / n_voll:.0f} -> {1e3 * t_mix / n_mix:.0f} ms\n"
            f"   Produkt f32 {je_produkt(h.matrizen[0], np.float32):.1f} -> "
            f"{je_produkt(a32, np.float32):.1f} ms, f64 {je_produkt(k, np.float64):.1f} -> "
            f"{je_produkt(a64, np.float64):.1f} ms\n"
            f"   Löser heute {innen.speicher_bytes() / mb:.0f} MB (davon Struktur "
            f"{struktur.speicher_bytes() / mb:.0f}), neue Matrizen {neu / mb:.0f} MB, "
            f"ein f64-Vektor {8 * op.ndof / mb:.0f} MB",
            flush=True,
        )
        del k, innen, h, h2, a32, a64, fein, gross, e, felder


if __name__ == "__main__":
    main()
