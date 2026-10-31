"""Tetraedernetz aus einem Level-Set auf einem Raumgitter, ohne fremden Vernetzer.

Verfahren ("Snap and Cut" auf dem Kuhn-Gitter):

1. Jede Gitterzelle wird in 6 Kuhn-Tetraeder zerlegt (alle entlang der Raumdiagonale; über
   Zellgrenzen verträglich). Die Kantenlängen sind h, h*sqrt(2), h*sqrt(3).
2. Das Level-Set phi (positiv innen, Abstand zur Haut) liegt auf den Gitterknoten. Liegt der
   Schnitt einer Kante näher als `alpha * h` an einem ihrer Knoten, wird dieser Knoten auf
   den Schnittpunkt gezogen (er liegt dann auf der Haut). So entstehen keine Splitter aus
   Schnitten dicht an einem Knoten.
3. Die übrigen Schnittkanten bekommen einen Knoten am linearen Schnittpunkt. Tetraeder mit
   Knoten innen und außen werden nach festen Tabellen zerlegt; die Diagonalen der Seitenvierecke
   richten sich nach den Knotennummern, damit Nachbarn zusammenpassen.
4. Tetraeder ganz außen entfallen.

Die Haut wird sehr nahe getroffen (Knoten liegen auf ihr, die Schnittpunkte sind linear
interpoliert). Das Gitter ist gegen die Bauteilachsen verschoben (fester Seed), damit ebene
Flächen nicht zufällig auf Gitterebenen fallen.

Aufruf (Umgebung mit trimesh und rtree):
    python spikes/gitter_tetraeder.py <haut.stl> <h_mm> <ausgabe.npz> [alpha]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

# Kuhn: die sechs Reihenfolgen der Achsenschritte von (0,0,0) nach (1,1,1).
_KUHN = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
# Kantenfamilien: Versatz zwischen den beiden Knoten, alle Versätze aus {0,1}^3 ohne (0,0,0).
_FAMILIEN = [(1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]


def tetraeder_aus_levelset(
    phi: np.ndarray, ursprung: np.ndarray, h: float, alpha: float = 0.3
) -> tuple[np.ndarray, np.ndarray, dict[str, float]]:
    """Baut ein Netz aus phi (Form (nx, ny, nz), positiv innen) auf dem Gitter mit Kante h."""
    nx, ny, nz = phi.shape
    n_ges = phi.size
    phi_f = phi.ravel(order="F").astype(np.float64)
    index = np.arange(n_ges).reshape(phi.shape, order="F")
    i_k, j_k, k_k = np.unravel_index(np.arange(n_ges), phi.shape, order="F")
    lage = ursprung + h * np.column_stack([i_k, j_k, k_k]).astype(np.float64)

    # 1. Knoten, die auf die Haut gezogen werden
    kandidaten_knoten, kandidaten_abstand, kandidaten_ort = [], [], []
    for d in _FAMILIEN:
        lo = index[: nx - d[0], : ny - d[1], : nz - d[2]].ravel()
        hi = index[d[0] :, d[1] :, d[2] :].ravel()
        a, b = phi_f[lo], phi_f[hi]
        wechsel = (a > 0.0) != (b > 0.0)
        lo, hi, a, b = lo[wechsel], hi[wechsel], a[wechsel], b[wechsel]
        lo_innen = a > 0.0
        plus = np.where(lo_innen, lo, hi)
        minus = np.where(lo_innen, hi, lo)
        phi_plus = np.where(lo_innen, a, b)
        phi_minus = np.where(lo_innen, b, a)
        anteil = phi_plus / (phi_plus - phi_minus)  # vom Innenknoten aus
        laenge = np.linalg.norm(lage[minus] - lage[plus], axis=1)
        schnitt = lage[plus] + anteil[:, None] * (lage[minus] - lage[plus])
        nah_plus = anteil * laenge < alpha * h
        nah_minus = (1.0 - anteil) * laenge < alpha * h
        kandidaten_knoten += [plus[nah_plus], minus[nah_minus]]
        kandidaten_abstand += [(anteil * laenge)[nah_plus], ((1.0 - anteil) * laenge)[nah_minus]]
        kandidaten_ort += [schnitt[nah_plus], schnitt[nah_minus]]
    zustand = np.where(phi_f > 0.0, 1, -1).astype(np.int8)
    if kandidaten_knoten:
        knoten_k = np.concatenate(kandidaten_knoten)
        abstand_k = np.concatenate(kandidaten_abstand)
        ort_k = np.concatenate(kandidaten_ort)
        reihenfolge = np.lexsort((abstand_k, knoten_k))
        eindeutig, erster = np.unique(knoten_k[reihenfolge], return_index=True)
        lage[eindeutig] = ort_k[reihenfolge][erster]
        zustand[eindeutig] = 0
    gezogen = int(np.count_nonzero(zustand == 0))

    # 2. Schnittknoten auf den übrigen Wechselkanten
    schnitt_id = np.full((len(_FAMILIEN), n_ges), -1, dtype=np.int64)
    neue_orte = []
    naechste = n_ges
    for f, d in enumerate(_FAMILIEN):
        lo = index[: nx - d[0], : ny - d[1], : nz - d[2]].ravel()
        hi = index[d[0] :, d[1] :, d[2] :].ravel()
        wechsel = zustand[lo] * zustand[hi] < 0
        lo, hi = lo[wechsel], hi[wechsel]
        a, b = phi_f[lo], phi_f[hi]
        anteil = a / (a - b)  # vom Knoten lo aus
        # lage[lo], lage[hi] sind hier unverändert (beide nicht gezogen).
        neue_orte.append(lage[lo] + anteil[:, None] * (lage[hi] - lage[lo]))
        schnitt_id[f, lo] = naechste + np.arange(lo.size)
        naechste += lo.size
    alle_orte = np.concatenate([lage] + neue_orte) if neue_orte else lage

    # 3. Tetraeder des Gitters, nur Zellen mit mindestens einem Innenknoten
    basis = index[: nx - 1, : ny - 1, : nz - 1]
    ecke_innen = np.zeros(basis.shape, dtype=bool)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                ecke_innen |= (
                    zustand[index[dx : nx - 1 + dx, dy : ny - 1 + dy, dz : nz - 1 + dz]] >= 0
                )
    basis = basis[ecke_innen]

    def versatz(d: tuple[int, int, int]) -> int:
        return d[0] + nx * (d[1] + ny * d[2])

    bloecke = []
    for p in _KUHN:
        e1 = [0, 0, 0]
        e1[p[0]] = 1
        e2 = list(e1)
        e2[p[1]] = 1
        bloecke.append(
            np.column_stack(
                [
                    basis,
                    basis + versatz(tuple(e1)),
                    basis + versatz(tuple(e2)),
                    basis + versatz((1, 1, 1)),
                ]
            )
        )
    tets = np.concatenate(bloecke)

    st = zustand[tets]
    n_plus, n_null, n_minus = (st > 0).sum(1), (st == 0).sum(1), (st < 0).sum(1)
    teile = [tets[(n_minus == 0) & (n_plus > 0)]]

    reihenfolge = np.argsort(-st, axis=1, kind="stable")
    vs = np.take_along_axis(tets, reihenfolge, axis=1)

    code = {tuple(np.array(d)): f for f, d in enumerate(_FAMILIEN)}
    ix = i_k.astype(np.int64)
    jx = j_k.astype(np.int64)
    kx = k_k.astype(np.int64)
    familie_von = np.full((2, 2, 2), -1, dtype=np.int64)
    for d, f in code.items():
        familie_von[d] = f

    def schnitt(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        lo, hi = np.minimum(u, v), np.maximum(u, v)
        f = familie_von[ix[hi] - ix[lo], jx[hi] - jx[lo], kx[hi] - kx[lo]]
        s = schnitt_id[f, lo]
        if (s < 0).any():
            raise RuntimeError("Interner Fehler: Schnittkante ohne Knoten.")
        return s

    def fall(plus: int, null: int):
        m = (n_plus == plus) & (n_null == null) & (n_minus > 0)
        return vs[m]

    v = fall(1, 0)  # a | b c d
    if len(v):
        a, b, c, d = v.T
        teile.append(np.column_stack([a, schnitt(a, b), schnitt(a, c), schnitt(a, d)]))
    v = fall(3, 0)  # a b c | d
    if len(v):
        a, b, c, d = v.T
        pa, pb, pc = schnitt(a, d), schnitt(b, d), schnitt(c, d)
        teile += [
            np.column_stack([a, b, c, pc]),
            np.column_stack([a, b, pb, pc]),
            np.column_stack([a, pa, pb, pc]),
        ]
    v = fall(2, 0)  # a b | d e
    if len(v):
        a, b, d, e = v.T
        pad, pae, pbd, pbe = schnitt(a, d), schnitt(a, e), schnitt(b, d), schnitt(b, e)
        teile += [
            np.column_stack([a, pad, pae, pbe]),
            np.column_stack([a, pad, pbd, pbe]),
            np.column_stack([a, b, pbd, pbe]),
        ]
    v = fall(1, 1)  # a | c(0) | d e
    if len(v):
        a, c, d, e = v.T
        teile.append(np.column_stack([a, c, schnitt(a, d), schnitt(a, e)]))
    v = fall(1, 2)  # a | b c (0) | d
    if len(v):
        a, b, c, d = v.T
        teile.append(np.column_stack([a, b, c, schnitt(a, d)]))
    v = fall(2, 1)  # a b | c(0) | d
    if len(v):
        a, b, c, d = v.T
        p, q = schnitt(a, d), schnitt(b, d)
        teile += [np.column_stack([c, a, b, q]), np.column_stack([c, a, q, p])]

    alle = np.concatenate(teile)
    # Orientierung und entartete Tetraeder
    p0 = alle_orte[alle[:, 0]]
    vol = (
        np.einsum(
            "ij,ij->i",
            alle_orte[alle[:, 1]] - p0,
            np.cross(alle_orte[alle[:, 2]] - p0, alle_orte[alle[:, 3]] - p0),
        )
        / 6.0
    )
    entartet = np.abs(vol) < 1e-9 * h**3
    negativ = vol < 0.0
    alle[negativ, 1], alle[negativ, 2] = alle[negativ, 2].copy(), alle[negativ, 1].copy()
    alle = alle[~entartet]
    benutzt, neu = np.unique(alle, return_inverse=True)
    stat = {
        "gezogene_knoten": float(gezogen),
        "entartete_tets": float(entartet.sum()),
        "tets": float(len(alle)),
    }
    return alle_orte[benutzt], neu.reshape(alle.shape), stat


def phi_aus_haut(haut, h: float, ursprung: np.ndarray, rand: float = 2.0):
    """Abstand mit Vorzeichen (positiv innen) auf dem Gitter, das die Haut umschließt."""
    import trimesh

    unten, oben = haut.bounds
    n = np.ceil((oben - unten + 2.0 * rand * h) / h).astype(int) + 1
    gitter_start = ursprung - h * np.ceil((ursprung - (unten - rand * h)) / h)
    achsen = [gitter_start[i] + h * np.arange(n[i]) for i in range(3)]
    x, y, z = np.meshgrid(*achsen, indexing="ij")
    punkte = np.column_stack([x.ravel(), y.ravel(), z.ravel()])
    phi = trimesh.proximity.signed_distance(haut, punkte).reshape(x.shape)
    return phi, gitter_start


def qualitaet(knoten: np.ndarray, tets: np.ndarray) -> dict[str, float]:
    a, b, c = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
    volumen = np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0
    quadrate = np.zeros(len(tets))
    for i in range(4):
        for j in range(i + 1, 4):
            quadrate += np.sum((knoten[tets[:, i]] - knoten[tets[:, j]]) ** 2, axis=1)
    q = 12.0 * (3.0 * volumen) ** (2.0 / 3.0) / quadrate
    return {
        "volumen": float(volumen.sum()),
        "q_min": float(q.min()),
        "q_p1": float(np.percentile(q, 1)),
        "q_mittel": float(q.mean()),
        "anteil_unter_0.1": float(np.mean(q < 0.1)),
    }


def vernetze(haut_pfad: Path, h: float, alpha: float = 0.3) -> tuple[np.ndarray, np.ndarray, dict]:
    import trimesh

    haut = trimesh.load(haut_pfad, force="mesh")
    zufall = np.random.default_rng(12345)
    ursprung = zufall.uniform(0.0, h, size=3)
    t0 = time.perf_counter()
    phi, start = phi_aus_haut(haut, h, ursprung)
    t1 = time.perf_counter()
    knoten, tets, stat = tetraeder_aus_levelset(phi, start, h, alpha)
    t2 = time.perf_counter()
    stat |= qualitaet(knoten, tets)
    stat |= {"sekunden_phi": t1 - t0, "sekunden_netz": t2 - t1, "haut_volumen": float(haut.volume)}
    return knoten, tets, stat


def main() -> int:
    pfad, h, ziel = Path(sys.argv[1]), float(sys.argv[2]), Path(sys.argv[3])
    alpha = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3
    knoten, tets, stat = vernetze(pfad, h, alpha)
    np.savez(ziel, knoten=knoten, tets=tets)
    abw = stat["volumen"] / stat["haut_volumen"] - 1.0
    print(
        f"h {h:g}, alpha {alpha:g}: {int(stat['tets'])} Tetraeder, Volumen {stat['volumen']:.1f} "
        f"({abw:+.3%} gegen die Haut), q min {stat['q_min']:.3f}, p1 {stat['q_p1']:.3f}, "
        f"mittel {stat['q_mittel']:.3f}, Anteil q<0,1 {stat['anteil_unter_0.1']:.2%}, "
        f"gezogene Knoten {int(stat['gezogene_knoten'])}, entartet {int(stat['entartete_tets'])}, "
        f"phi {stat['sekunden_phi']:.1f} s, Netz {stat['sekunden_netz']:.1f} s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
