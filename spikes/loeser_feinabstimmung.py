"""Loeser-Feinabstimmung des geometrischen Mehrgitters (Messung, 03.11.2026).

Frage: Lohnt eine Feinabstimmung von `fem/mehrgitter.py` (Tschebyschow-Grad,
float32 im V-Zyklus, Threads im Matrix-Vektor-Produkt), und wie gross ist der
Anteil des Loesers an einer 1-mm-Iteration ueberhaupt?

Spike, kein Produktcode. Das Paket wird benutzt, nicht veraendert; jede
Variante steht nur hier.

Drei Unterbefehle:

* ``mitschneiden`` -- eine Iteration des Produktpfads (`fuehre_lauf_aus` mit
  Festigkeitsbedingung, Standardloeser = Mehrgitter) ab einem Checkpoint. Vom
  **ersten** `MehrgitterLoeser` der Iteration werden Matrix, Skalierung,
  Toleranz, die feste Struktur und alle Systeme (rechte Seite, Warmstart)
  gespeichert, dazu Zeit und CG-Schritte des Produkts.
* ``messen`` -- auf den gespeicherten Systemen eines Zustands die Varianten
  nacheinander im selben Prozess, Reihenfolge je Wiederholung rotiert, erste
  Wiederholung verworfen. Je Variante: Hierarchie bauen + alle Systeme loesen
  (genau das, was eine Iteration davon bezahlt). Dazu einmal die Zerlegung der
  Loeserzeit (instrumentierter V-Zyklus, gleiche Rechnung) und cProfile des
  Hierarchie-Aufbaus.
* ``spmv`` -- Matrix-Vektor-Produkt der feinen Matrix seriell, mit Threads
  (Zeilenbloecke) und in float32.

Varianten:

* ``g3`` -- das Produkt (`MehrgitterLoeser`, Grad 3).
* ``g2`` -- dasselbe mit `TSCHEBYSCHOW_GRAD = 2` (nur in diesem Prozess).
* ``f32`` -- Grad 3, V-Zyklus in float32 (alle Stufenmatrizen, Diagonalen,
  Uebertragungen; groebste Stufe weiter SuperLU in float64); das aeussere CG
  und die Nachpruefung des echten Residuums bleiben float64.
* ``f32g2`` -- float32 und Grad 2.
* ``thr`` -- Grad 3, float64, das Matrix-Vektor-Produkt der Stufen mit mehr
  als `THREAD_SCHWELLE` Zeilen in `THREADS` Zeilenbloecken parallel
  (`concurrent.futures`, scipy gibt die GIL frei). Bitgleich zum Produkt, weil
  jede Zeile von scipy in derselben Reihenfolge summiert wird. Ab Durchgang
  "b" auch das aeussere CG-Produkt und die Residuumpruefung, Bloecke als
  Ansichten (im Durchgang "a" kopiert, ohne aeusseres Produkt).
* ``f32thr`` -- float32 und Threads zusammen.
* ``mm`` -- Galerkin-Beitrag der Elemente mit gesperrten Freiheitsgraden mit
  zwei Matrixprodukten statt der Dreifach-einsum (`_MatmulStattEinsum`), sonst
  wie das Produkt.

Aufruf (PowerShell, aus dem Projektordner; $s ist der Scratchpad-Ordner):

    $py = "C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe"
    & $py -u spikes\\loeser_feinabstimmung.py mitschneiden `
        --checkpoint "$s\\mg\\frueh_checkpoint.npz" --ausgabe "$s\\lf\\frueh"
    & $py -u spikes\\loeser_feinabstimmung.py messen --ausgabe "$s\\lf\\frueh" --wiederholungen 6
    & $py -u spikes\\loeser_feinabstimmung.py spmv --ausgabe "$s\\lf\\frueh"
"""

from __future__ import annotations

import argparse
import cProfile
import gc
import json
import pstats
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import scipy.sparse as sp

import strukturoptimierer.fem.mehrgitter as mg
from strukturoptimierer.fem.loeser import LOESER_KEIM, RESIDUUM_FAKTOR

KONFIG = Path("examples") / ".lauf_claude.yaml"
VARIANTEN = ("g3", "g2", "f32", "f32g2", "thr", "f32thr", "mm")
THREADS = 4
THREAD_SCHWELLE = 100_000


# ---------------------------------------------------------------------------
# mitschneiden
# ---------------------------------------------------------------------------


def _aufgabe():
    """Wie `spikes/mg_prototyp.py`: die Konfiguration des 1-mm-Laufs."""
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    konf = replace(lies_konfiguration(Path.cwd() / KONFIG), voxelgroesse_mm=1.0)
    return baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe


def befehl_mitschneiden(args: argparse.Namespace) -> int:
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import Konstanten, lies_checkpoint

    ausgabe: Path = args.ausgabe
    ausgabe.mkdir(parents=True, exist_ok=True)
    aufgabe = _aufgabe()
    stand = lies_checkpoint(args.checkpoint)
    ab = stand.iteration
    mit: dict[str, Any] = {"erster": None, "systeme": [], "loesungen": [], "aufbau": []}
    echt_init = mg.MehrgitterLoeser.__init__
    echt_solve = mg.MehrgitterLoeser.solve

    def init(self, k, skalierung, struktur, knotenkoordinaten, **kw):
        beginn = time.perf_counter()
        echt_init(self, k, skalierung, struktur, knotenkoordinaten, **kw)
        dauer = time.perf_counter() - beginn
        mit["aufbau"].append(dauer)
        if mit["erster"] is None:
            mit["erster"] = self
            mit["k"] = sp.csr_matrix(k)
            mit["skalierung"] = np.array(skalierung)
            mit["struktur"] = struktur
            mit["koordinaten"] = np.array(knotenkoordinaten)
            mit["toleranz"] = float(kw["toleranz"])

    def solve(self, rechte_seite, start=None):
        beginn = time.perf_counter()
        u = echt_solve(self, rechte_seite, start)
        dauer = time.perf_counter() - beginn
        if self is mit["erster"]:
            mit["systeme"].append(
                (np.array(rechte_seite), None if start is None else np.array(start))
            )
            mit["loesungen"].append(
                {
                    "sekunden": dauer,
                    "cg": self.iterationen,
                    "verfahren": self.verfahren_zuletzt,
                    "residuum": self.residuum,
                    "rhs_mal_u": float(np.asarray(rechte_seite) @ u),
                }
            )
        return u

    mg.MehrgitterLoeser.__init__ = init  # type: ignore[method-assign]
    mg.MehrgitterLoeser.solve = solve  # type: ignore[method-assign]
    zeilen: list[Any] = []
    try:
        konst = Konstanten(max_iterationen=ab + 1)
        fuehre_lauf_aus(
            aufgabe,
            konstanten=konst,
            mit_festigkeit=True,
            kennung={"spike": "loeser_feinabstimmung"},
            rueckmeldung=zeilen.append,
            start=stand.x,
            erste_iteration=ab,
            bezug=stand.bezug,
            optimiererzustand=stand.zustand,
            normierungen=stand.normierungen,
            warmstartvektoren=stand.warmstart,
        )
    finally:
        mg.MehrgitterLoeser.__init__ = echt_init  # type: ignore[method-assign]
        mg.MehrgitterLoeser.solve = echt_solve  # type: ignore[method-assign]

    st = mit["struktur"]
    k = mit["k"]
    sp.save_npz(ausgabe / "k.npz", k, compressed=False)
    felder: dict[str, np.ndarray] = {
        "skalierung": mit["skalierung"],
        "koordinaten": mit["koordinaten"],
        "edofs": st.edofs,
        "gesperrt": st.gesperrt,
        "elementmatrix": st.elementmatrix,
        "abmessungen": np.array(st.abmessungen),
    }
    for i, (b, x0) in enumerate(mit["systeme"]):
        felder[f"b{i}"] = b
        if x0 is not None:
            felder[f"x0_{i}"] = x0
    np.savez(ausgabe / "systeme.npz", **felder)
    info = {
        "checkpoint": str(args.checkpoint),
        "iteration": ab,
        "strafexponent": konst.strafexponent(ab),
        "beta": konst.beta(ab),
        "toleranz": mit["toleranz"],
        "systeme": len(mit["systeme"]),
        "produkt_loesungen": mit["loesungen"],
        "produkt_aufbau_s": mit["aufbau"],
        "iteration_s": [z.sekunden for z in zeilen],
        "ndof": int(k.shape[0]),
        "nnz": int(k.nnz),
    }
    (ausgabe / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info, indent=1), flush=True)
    return 0


# ---------------------------------------------------------------------------
# Laden
# ---------------------------------------------------------------------------


def _lade(ausgabe: Path):
    info = json.loads((ausgabe / "info.json").read_text(encoding="utf-8"))
    k = sp.csr_matrix(sp.load_npz(ausgabe / "k.npz"))
    d = np.load(ausgabe / "systeme.npz")
    struktur = mg.baue_struktur(
        tuple(int(n) for n in d["abmessungen"]),
        d["edofs"],
        d["gesperrt"],
        d["elementmatrix"],
        mg.GROBSTE_NDOF,
    )
    systeme = [
        (d[f"b{i}"], d[f"x0_{i}"] if f"x0_{i}" in d else None) for i in range(info["systeme"])
    ]
    return info, k, np.array(d["skalierung"]), np.array(d["koordinaten"]), struktur, systeme


# ---------------------------------------------------------------------------
# Varianten (nur in diesem Prozess)
# ---------------------------------------------------------------------------


class _Parallel:
    """Zeilenblockweises A @ x mit Threads; je Zeile dieselbe scipy-Rechnung."""

    def __init__(self, a: sp.csr_matrix, pool: ThreadPoolExecutor, teile: int) -> None:
        n = a.shape[0]
        self.grenzen = np.linspace(0, n, teile + 1).astype(int)
        # Ansichten auf data/indices statt Kopien (`a[r0:r1]` kopiert und kostete
        # im ersten Durchgang 0,7 s Aufbau je Iteration).
        self.bloecke = []
        for i in range(teile):
            r0, r1 = int(self.grenzen[i]), int(self.grenzen[i + 1])
            p0, p1 = int(a.indptr[r0]), int(a.indptr[r1])
            self.bloecke.append(
                sp.csr_matrix(
                    (a.data[p0:p1], a.indices[p0:p1], a.indptr[r0 : r1 + 1] - p0),
                    shape=(r1 - r0, a.shape[1]),
                    copy=False,
                )
            )
        self.pool = pool
        self.shape = a.shape
        self.dtype = a.dtype
        self._a = a

    def diagonal(self) -> np.ndarray:
        return self._a.diagonal()

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        y = np.empty(self.shape[0], dtype=np.result_type(self.dtype, x.dtype))

        def arbeit(i: int) -> None:
            y[self.grenzen[i] : self.grenzen[i + 1]] = self.bloecke[i] @ x

        list(self.pool.map(arbeit, range(len(self.bloecke))))
        return y


def _hierarchie_f32(h: mg.Hierarchie) -> mg.Hierarchie:
    """Alle Stufen bis auf die groebste (SuperLU) in float32."""
    return mg.Hierarchie(
        matrizen=[a.astype(np.float32) for a in h.matrizen],
        prolongationen=[p.astype(np.float32) for p in h.prolongationen],
        restriktionen=[r.astype(np.float32) for r in h.restriktionen],
        diagonalen_inv=[d.astype(np.float32) for d in h.diagonalen_inv],
        lambda_max=list(h.lambda_max),
        grob_lu=h.grob_lu,
    )


def _v_zyklus_f32(h: mg.Hierarchie, r: np.ndarray, grad: int) -> np.ndarray:
    """Wie `mg.v_zyklus`, aber in float32; die groebste Stufe rechnet float64."""
    unterste = len(h.matrizen) - 1

    def stufe(nummer: int, b: np.ndarray) -> np.ndarray:
        if nummer == unterste:
            return np.asarray(h.grob_lu.solve(b.astype(np.float64)), dtype=np.float32)  # type: ignore[attr-defined]
        a = h.matrizen[nummer]
        dinv = h.diagonalen_inv[nummer]
        lmax = np.float32(h.lambda_max[nummer])
        x = mg.tschebyschow(a, dinv, lmax, b, None, grad)  # type: ignore[arg-type]
        rest = b - a @ x
        x = x + h.prolongationen[nummer] @ stufe(nummer + 1, h.restriktionen[nummer] @ rest)
        return mg.tschebyschow(a, dinv, lmax, b, x, grad)  # type: ignore[arg-type]

    return stufe(0, r.astype(np.float32)).astype(np.float64)


class _MatmulStattEinsum:
    """NumPy fuer `fem/mehrgitter.py`, nur die Dreifach-einsum der gesperrten Elemente als matmul.

    `np.einsum("eia,eij,ejb->eab", ...)` ohne `optimize` rechnet die Doppelsumme
    naiv (0,78 s fuer 2.578 Elemente bei 1 mm); zwei Matrixprodukte kosten
    0,012 s, Abweichung 7,8e-16 relativ (andere Summationsreihenfolge).
    """

    def __getattr__(self, name: str) -> Any:
        return getattr(np, name)

    @staticmethod
    def einsum(signatur: str, *operanden: np.ndarray, **kw: Any) -> np.ndarray:
        if signatur == "eia,eij,ejb->eab":
            links, mitte, rechts = operanden
            return np.swapaxes(links, 1, 2) @ mitte @ rechts
        return np.einsum(signatur, *operanden, **kw)


def _baue(variante: str, k, skalierung, koordinaten, struktur, toleranz, pool):
    """Der Loeser einer Variante; Grad und Vorkonditionierer nur fuer dieses Objekt."""
    if variante == "mm":
        mg.np = _MatmulStattEinsum()  # type: ignore[assignment]
    try:
        loeser = mg.MehrgitterLoeser(k, skalierung, struktur, koordinaten, toleranz=toleranz)
    finally:
        mg.np = np
    h = loeser._hierarchie
    assert h is not None
    grad = 2 if variante in ("g2", "f32g2") else 3
    if variante in ("f32", "f32g2", "f32thr"):
        h32 = _hierarchie_f32(h)
        if variante == "f32thr":
            h32 = replace_hierarchie_parallel(h32, pool)
            loeser._matrix = _Parallel(loeser._matrix, pool, THREADS)  # type: ignore[assignment]
        loeser._vorkonditioniere = lambda r: _v_zyklus_f32(h32, r, grad)  # type: ignore[method-assign]
    elif variante == "thr":
        hp = replace_hierarchie_parallel(h, pool)
        loeser._matrix = _Parallel(loeser._matrix, pool, THREADS)  # type: ignore[assignment]
        loeser._vorkonditioniere = lambda r: mg.v_zyklus(hp, r, grad)  # type: ignore[method-assign]
    else:
        loeser._vorkonditioniere = lambda r: mg.v_zyklus(h, r, grad)  # type: ignore[method-assign]
    return loeser


def replace_hierarchie_parallel(h: mg.Hierarchie, pool: ThreadPoolExecutor) -> mg.Hierarchie:
    """Stufen ueber `THREAD_SCHWELLE` Zeilen mit parallelem Matrix-Vektor-Produkt."""

    def par(a):
        return _Parallel(a, pool, THREADS) if a.shape[0] > THREAD_SCHWELLE else a

    return mg.Hierarchie(
        matrizen=[par(a) for a in h.matrizen],
        prolongationen=[par(p) for p in h.prolongationen],
        restriktionen=[par(r) for r in h.restriktionen],
        diagonalen_inv=h.diagonalen_inv,
        lambda_max=h.lambda_max,
        grob_lu=h.grob_lu,
    )


def _ein_durchgang(variante, k, skalierung, koordinaten, struktur, systeme, toleranz, pool):
    """Hierarchie + alle Systeme, wie eine Iteration; Zeiten, Schritte, b.u."""
    gc.collect()
    t0 = time.perf_counter()
    loeser = _baue(variante, k, skalierung, koordinaten, struktur, toleranz, pool)
    t1 = time.perf_counter()
    schritte, werte, residuen, verfahren, loes = [], [], [], [], []
    for b, x0 in systeme:
        s0 = time.perf_counter()
        u = loeser.solve(b, x0)
        loes.append(time.perf_counter() - s0)
        schritte.append(loeser.iterationen)
        residuen.append(loeser.residuum)
        verfahren.append(loeser.verfahren_zuletzt)
        werte.append(float(b @ u))
    t2 = time.perf_counter()
    return {
        "variante": variante,
        "aufbau_s": t1 - t0,
        "loesen_s": t2 - t1,
        "gesamt_s": t2 - t0,
        "loesen_je_system_s": loes,
        "cg": schritte,
        "b_mal_u": werte,
        "residuum": residuen,
        "verfahren": verfahren,
        "rueckfaelle": loeser.rueckfaelle,
    }


# ---------------------------------------------------------------------------
# Zerlegung der Loeserzeit (instrumentiert, gleiche Rechnung)
# ---------------------------------------------------------------------------


def _zerlegung(k, skalierung, koordinaten, struktur, systeme, toleranz) -> dict[str, Any]:
    """Aufbau nach Teilen und Loesen nach Glaetter / Grob / Uebertragung / CG-Rest."""
    z: dict[str, float] = {}

    def buche(name: str, t: float) -> None:
        z[name] = z.get(name, 0.0) + t

    s = np.asarray(skalierung, dtype=np.float64)
    t = time.perf_counter()
    matrizen, prolong = mg.galerkin_grobmatrizen(struktur, k, s)
    buche("aufbau galerkin", time.perf_counter() - t)
    t = time.perf_counter()
    dinv = [1.0 / a.diagonal() for a in matrizen[:-1]]
    buche("aufbau diagonalen", time.perf_counter() - t)
    t = time.perf_counter()
    rng = np.random.default_rng(LOESER_KEIM)
    lam = [mg.lambda_max(a, d, rng) for a, d in zip(matrizen[:-1], dinv, strict=True)]
    buche("aufbau lanczos", time.perf_counter() - t)
    t = time.perf_counter()
    lu = mg.splu(sp.csc_matrix(matrizen[-1]))
    buche("aufbau superlu", time.perf_counter() - t)
    t = time.perf_counter()
    restr = [p.T.tocsr() for p in prolong]
    buche("aufbau restriktionen (P^T)", time.perf_counter() - t)
    unterste = len(matrizen) - 1
    grad = mg.TSCHEBYSCHOW_GRAD

    def stufe(nummer: int, b: np.ndarray) -> np.ndarray:
        if nummer == unterste:
            t = time.perf_counter()
            x = np.asarray(lu.solve(b))
            buche("V grobste stufe (SuperLU)", time.perf_counter() - t)
            return x
        a = matrizen[nummer]
        t = time.perf_counter()
        x = mg.tschebyschow(a, dinv[nummer], lam[nummer], b, None, grad)
        buche(f"V glaetter stufe {nummer}", time.perf_counter() - t)
        t = time.perf_counter()
        rest = b - a @ x
        buche(f"V residuum stufe {nummer}", time.perf_counter() - t)
        t = time.perf_counter()
        rc = restr[nummer] @ rest
        buche("V restriktion", time.perf_counter() - t)
        e = stufe(nummer + 1, rc)
        t = time.perf_counter()
        x = x + prolong[nummer] @ e
        buche("V prolongation", time.perf_counter() - t)
        t = time.perf_counter()
        x = mg.tschebyschow(a, dinv[nummer], lam[nummer], b, x, grad)
        buche(f"V glaetter stufe {nummer}", time.perf_counter() - t)
        return x

    zyklen = {"n": 0}

    def m(r: np.ndarray) -> np.ndarray:
        zyklen["n"] += 1
        return stufe(0, r)

    schritte = []
    t_loesen = time.perf_counter()
    for b, x0 in systeme:
        u, n, grund = mg.pcg(k, b, m, x0, toleranz, mg.MEHRGITTER_DECKEL)
        res = float(np.linalg.norm(k @ u - b) / np.linalg.norm(b))
        assert grund == "konvergiert" and res <= RESIDUUM_FAKTOR * toleranz, (grund, res)
        schritte.append(n)
    loesen = time.perf_counter() - t_loesen
    v_summe = sum(v for n, v in z.items() if n.startswith("V "))
    z["CG-Rest (aeusseres Produkt, Vektoren, Residuumpruefung)"] = loesen - v_summe
    # Matrix-Vektor-Produkte je V-Zyklus und Stufe: Glaetter mit Start null
    # grad - 1, mit Start grad, dazu das Residuum.
    z["_loesen_gesamt"] = loesen
    z["_v_zyklen"] = zyklen["n"]
    z["_cg"] = schritte  # type: ignore[assignment]
    z["_stufen_ndof"] = [a.shape[0] for a in matrizen]  # type: ignore[assignment]
    z["_stufen_nnz"] = [a.nnz for a in matrizen]  # type: ignore[assignment]
    z["_matvec_je_zyklus_stufe"] = 2 * grad  # type: ignore[assignment]
    return z


def _profil_aufbau(k, skalierung, struktur) -> str:
    """cProfile von `baue_hierarchie`: numerische Kerne gegen Python-Verwaltung."""
    pr = cProfile.Profile()
    pr.enable()
    mg.baue_hierarchie(struktur, k, np.asarray(skalierung, dtype=np.float64), LOESER_KEIM)
    pr.disable()
    import io

    puffer = io.StringIO()
    pstats.Stats(pr, stream=puffer).sort_stats("tottime").print_stats(25)
    return puffer.getvalue()


# ---------------------------------------------------------------------------
# messen
# ---------------------------------------------------------------------------


def befehl_messen(args: argparse.Namespace) -> int:
    ausgabe: Path = args.ausgabe
    info, k, skalierung, koordinaten, struktur, systeme = _lade(ausgabe)
    toleranz = info["toleranz"]
    print(
        f"Zustand {ausgabe.name}: Iteration {info['iteration']}, p = {info['strafexponent']}, "
        f"beta = {info['beta']}, {info['ndof']} Freiheitsgrade, {len(systeme)} Systeme, "
        f"Toleranz {toleranz}; Produkt im Lauf: "
        f"{[(round(x['sekunden'], 2), x['cg']) for x in info['produkt_loesungen']]}, "
        f"Aufbau {[round(x, 2) for x in info['produkt_aufbau_s']]}",
        flush=True,
    )
    varianten = [v for v in args.varianten.split(",") if v]
    for v in varianten:
        if v not in VARIANTEN:
            raise ValueError(f"Unbekannte Variante '{v}', erlaubt sind {VARIANTEN}.")
    ergebnis: dict[str, Any] = {"info": info, "durchgaenge": []}
    datei = ausgabe / f"messung_{args.markierung}.json"
    with ThreadPoolExecutor(THREADS) as pool:
        for w in range(args.wiederholungen + 1):
            n = len(varianten)
            reihe = [varianten[(w + i) % n] for i in range(n)]
            for v in reihe:
                d = _ein_durchgang(v, k, skalierung, koordinaten, struktur, systeme, toleranz, pool)
                d["wiederholung"] = w
                ergebnis["durchgaenge"].append(d)
                print(
                    f"  w{w} {v:6s} gesamt {d['gesamt_s']:6.2f} s (Aufbau {d['aufbau_s']:5.2f}, "
                    f"Loesen {d['loesen_s']:5.2f}) CG {d['cg']} Verfahren {set(d['verfahren'])} "
                    f"b.u {[f'{x:.10g}' for x in d['b_mal_u']]}",
                    flush=True,
                )
                datei.write_text(json.dumps(ergebnis, indent=1), encoding="utf-8")
        if args.zerlegung:
            gc.collect()
            ergebnis["zerlegung"] = _zerlegung(
                k, skalierung, koordinaten, struktur, systeme, toleranz
            )
            ergebnis["profil_aufbau"] = _profil_aufbau(k, skalierung, struktur)
            datei.write_text(json.dumps(ergebnis, indent=1), encoding="utf-8")
            print(json.dumps(ergebnis["zerlegung"], indent=1), flush=True)
            print(ergebnis["profil_aufbau"], flush=True)
    print(auswerten(ergebnis), flush=True)
    return 0


def auswerten(ergebnis: dict[str, Any]) -> str:
    """Mittel, Streuung, Schritte und Abweichung von b.u gegen g3 je Variante."""
    dg = [d for d in ergebnis["durchgaenge"] if d["wiederholung"] > 0]
    varianten = list(dict.fromkeys(d["variante"] for d in dg))
    bezug = next(d for d in dg if d["variante"] == "g3")
    aus = [
        f"{'Variante':8s} {'gesamt [s]':>18s} {'Aufbau':>7s} {'Loesen':>7s} {'n':>3s} "
        f"{'CG':>12s} {'max |db.u|/b.u':>15s} Rueckf."
    ]
    g3 = np.array([d["gesamt_s"] for d in dg if d["variante"] == "g3"])
    for v in varianten:
        ds = [d for d in dg if d["variante"] == v]
        g = np.array([d["gesamt_s"] for d in ds])
        a = np.mean([d["aufbau_s"] for d in ds])
        lo = np.mean([d["loesen_s"] for d in ds])
        abw = max(
            abs(x - y) / abs(y)
            for d in ds
            for x, y in zip(d["b_mal_u"], bezug["b_mal_u"], strict=True)
        )
        aus.append(
            f"{v:8s} {g.mean():7.3f} +- {g.std(ddof=1):5.3f} "
            f"({100 * (g.mean() / g3.mean() - 1):+5.1f}%) {a:7.3f} {lo:7.3f} {g.size:3d} "
            f"{str(ds[0]['cg']):>12s} {abw:15.2e} {sum(d['rueckfaelle'] for d in ds)}"
        )
    return "\n".join(aus)


# ---------------------------------------------------------------------------
# spmv
# ---------------------------------------------------------------------------


def befehl_spmv(args: argparse.Namespace) -> int:
    k = sp.csr_matrix(sp.load_npz(args.ausgabe / "k.npz"))
    x = np.random.default_rng(0).standard_normal(k.shape[0])

    def miss(f, wiederholungen: int = 20) -> tuple[float, float]:
        f()
        zeiten = []
        for _ in range(wiederholungen):
            t = time.perf_counter()
            f()
            zeiten.append(time.perf_counter() - t)
        z = np.array(zeiten)
        return float(z.mean()), float(z.std(ddof=1))

    ref = k @ x
    m, s = miss(lambda: k @ x)
    print(f"seriell float64: {1000 * m:6.1f} +- {1000 * s:4.1f} ms", flush=True)
    k32, x32 = k.astype(np.float32), x.astype(np.float32)
    m32, s32 = miss(lambda: k32 @ x32)
    print(
        f"seriell float32: {1000 * m32:6.1f} +- {1000 * s32:4.1f} ms ({m / m32:.2f}x)", flush=True
    )
    for teile in (2, 3, 4, 6, 12):
        with ThreadPoolExecutor(teile) as pool:
            par = _Parallel(k, pool, teile)
            gleich = bool(np.array_equal(par @ x, ref))
            mp, sp_ = miss(lambda par=par: par @ x)
            par32 = _Parallel(k32, pool, teile)
            mp32, _ = miss(lambda par32=par32: par32 @ x32)
        print(
            f"{teile:2d} Threads float64: {1000 * mp:6.1f} +- {1000 * sp_:4.1f} ms "
            f"({m / mp:.2f}x, bitgleich {gleich}); float32 {1000 * mp32:6.1f} ms "
            f"({m / mp32:.2f}x)",
            flush=True,
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    p = unter.add_parser("mitschneiden")
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--ausgabe", type=Path, required=True)
    p = unter.add_parser("messen")
    p.add_argument("--ausgabe", type=Path, required=True)
    p.add_argument("--wiederholungen", type=int, required=True)
    p.add_argument("--varianten", default=",".join(VARIANTEN))
    p.add_argument("--markierung", default="a")
    p.add_argument("--zerlegung", action="store_true")
    p = unter.add_parser("spmv")
    p.add_argument("--ausgabe", type=Path, required=True)
    args = parser.parse_args()
    if args.befehl == "mitschneiden":
        return befehl_mitschneiden(args)
    if args.befehl == "messen":
        if args.wiederholungen < 1:
            raise ValueError("Es braucht mindestens eine Wiederholung nach dem Aufwaermen.")
        return befehl_messen(args)
    return befehl_spmv(args)


if __name__ == "__main__":
    raise SystemExit(main())
