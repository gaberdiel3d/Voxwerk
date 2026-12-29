"""Ganze Optimierung auf einem gemischten Gitter gegen das volle feine (Weg B, Versuch 1).

Aufruf: python spikes/beschleunigung/adaptive_optimierung.py PROJEKT.sopt lauf_001 ART ORDNER [N]
ART: "voll", "kontrolle" (voll, Suchtoleranz 1e-5 statt 1e-4: wie stark streut die Form von
allein?), "stoerung" (voll, Steifigkeit je Bereich zufällig um rund 1 % verändert: wie stark ändert
sich die Form bei einem Modellfehler dieser Größe?) oder der Rand in Zellen ("1", "3"). Mit "g"
dahinter ("1g") bleiben auch alle grauen Zellen fein. N: höchstens so viele Iterationen (zum
Ausprobieren). `--ohne-nachweis` irgendwo dahinter lässt den Netznachweis weg.

Nur die Lösungen **in der Optimierungsschleife** laufen gemischt, u = T (T'KT)^-1 T'f. Dichten,
Filter, Lasten und alle Nachläufe bleiben auf dem feinen Gitter. Die Zeit zählt nicht: Das feine
Produkt K x wird weiter gerechnet.
"""

import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.ndimage import distance_transform_edt, gaussian_filter

from voxwerk.fem import mehrgitter as mg
from voxwerk.optimize.funktionale import Funktionale
from voxwerk.projekt import rechne_projekt

NEU_ALLE = 5
"""So viele Schritte gilt eine Einteilung (Wang u. a.: 5 bis 10)."""
SPANNE = 0.2
"""Ein Block mit größerem Dichteunterschied bleibt fein, auch ohne Oberfläche bei 0,5 [A]."""
ECKEN = [(z, y, x) for z in (0, 1) for y in (0, 1) for x in (0, 1)]


def knoten_von(zellen: np.ndarray) -> np.ndarray:
    """Alle Knoten, die zu einer der Zellen gehören (Felder in der Form z, y, x)."""
    aus = np.zeros(tuple(n + 1 for n in zellen.shape), bool)
    for z, y, x in ECKEN:
        aus[z : z + zellen.shape[0], y : y + zellen.shape[1], x : x + zellen.shape[2]] |= zellen
    return aus


def grobe_bloecke(
    rho: np.ndarray, leer: np.ndarray, gesperrt: np.ndarray, rand: int, grau_fein: bool
) -> np.ndarray:
    """Die feinen Zellen, die zu einem großen 2x2x2-Block zusammengefasst werden."""
    voll = rho > 0.5
    if voll.all() or not voll.any():
        abstand = np.full(rho.shape, np.inf)
    else:
        abstand = np.where(voll, distance_transform_edt(voll), distance_transform_edt(~voll))
    ok = (abstand > rand) & ~leer
    if grau_fein:
        ok &= (rho < 0.1) | (rho > 0.9)
    for z, y, x in ECKEN:
        nz, ny, nx = rho.shape
        ok &= ~gesperrt[z : nz + z, y : ny + y, x : nx + x]
    b = tuple(n // 2 for n in rho.shape)
    innen = tuple(slice(0, 2 * n) for n in b)
    form = (b[0], 2, b[1], 2, b[2], 2)
    grob = ok[innen].reshape(form).all((1, 3, 5))
    teil = rho[innen].reshape(form)
    grob &= teil.max((1, 3, 5)) - teil.min((1, 3, 5)) <= SPANNE
    aus = np.zeros(rho.shape, bool)
    aus[innen] = grob.repeat(2, 0).repeat(2, 1).repeat(2, 2)
    return aus


def uebertragung(grob: np.ndarray) -> tuple[sp.csr_matrix, np.ndarray]:
    """T (gemischt auf fein) je Freiheitsgrad und die Maske der behaltenen Freiheitsgrade."""
    nz, ny, nx = grob.shape
    form = (nz + 1, ny + 1, nx + 1)
    k, j, i = np.indices(form, sparse=True)
    haengt = (knoten_von(grob) & ((i % 2 == 1) | (j % 2 == 1) | (k % 2 == 1))).ravel()
    bleibt = ~haengt
    c = mg.prolongation(nx, ny, nz)[::3, ::3].tocsr()[haengt].tocoo()
    gz, gy, gx = np.unravel_index(c.col, tuple(mg._grob(n) + 1 for n in (nz, ny, nx)))
    ziel = np.ravel_multi_index((2 * gz, 2 * gy, 2 * gx), form)
    if not bleibt[ziel].all():
        raise RuntimeError("Ein hängender Knoten hängt an einem hängenden Knoten.")
    nummer = np.cumsum(bleibt) - 1
    zeilen = np.concatenate([np.flatnonzero(bleibt), np.flatnonzero(haengt)[c.row]])
    spalten = np.concatenate([nummer[bleibt], nummer[ziel]])
    werte = np.concatenate([np.ones(int(bleibt.sum())), c.data])
    t = sp.csr_matrix((werte, (zeilen, spalten)), shape=(bleibt.size, int(bleibt.sum())))
    return sp.kron(t, sp.identity(3), format="csr"), np.repeat(bleibt, 3)


class Gemischt:
    """x -> T'(K (T x))."""

    def __init__(self, k: object, t: sp.csr_matrix, tt: sp.csr_matrix) -> None:
        self.k, self.t, self.tt = k, t, tt
        self.shape = (t.shape[1], t.shape[1])

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.tt @ (self.k @ (self.t @ x))


class GemischterLoeser:
    """Löser der Schleife auf dem gemischten Gitter; Grobstufen des Programms unverändert."""

    def __init__(self, innen: mg.MehrgitterLoeser, t: sp.csr_matrix, bleibt: np.ndarray) -> None:
        h = innen._hierarchie
        if h is None:
            raise RuntimeError("Das Mehrgitter hat keine Hierarchie.")
        self.t, self.tt, self.bleibt = t, t.T.tocsr(), bleibt
        self.a = Gemischt(innen._matrix_par, self.t, self.tt)
        self.toleranz = innen._toleranz
        # Diagonale: genau, wo nichts angehängt ist, sonst angenähert. Sie steht nur im Glätter
        # (0,593 = 2 / 1,5^3: gleichmäßiges Gitter, grobe Diagonale gegen die gewichtete Summe).
        fein = innen._matrix.diagonal()
        d = t.multiply(t).T @ fein
        gemischt = np.asarray((self.tt != 0).sum(axis=1)).ravel() > 1
        dinv = 1.0 / np.where(gemischt, 0.593 * d, d)
        lmax = mg.lambda_max(self.a, dinv, np.random.default_rng(0))
        typ = innen._zyklus_typ
        q = sp.csr_matrix(mg._prolongationen_der(innen.struktur)[0])[bleibt].astype(typ)
        t_typ = t.astype(typ)
        self.typ = typ
        self.h = mg.Hierarchie(
            [Gemischt(h.matrizen[0], t_typ, t_typ.T.tocsr()), *h.matrizen[1:]],
            [q, *h.prolongationen[1:]],
            [q.T.tocsr(), *h.restriktionen[1:]],
            [dinv.astype(typ), *h.diagonalen_inv[1:]],
            [lmax, *h.lambda_max[1:]],
            h.grob_lu,
        )
        self.iterationen: int | None = None
        self.rueckfaelle = 0
        self.rueckfallgrund = None
        self.verfahren_zuletzt = "mehrgitter"

    def _vor(self, r: np.ndarray) -> np.ndarray:
        z = mg.mehrgitterzyklus(self.h, r.astype(self.typ), mg.TSCHEBYSCHOW_GRAD, mg.GROBZYKLEN)
        return z.astype(np.float64)

    def solve(self, rechte_seite: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
        b = self.tt @ np.asarray(rechte_seite, float)
        x0 = None if start is None else np.asarray(start, float)[self.bleibt]
        x, self.iterationen, grund = mg.pcg(self.a, b, self._vor, x0, self.toleranz, 700)
        if grund != "konvergiert":
            raise RuntimeError(f"Gemischtes Gitter: CG endet mit '{grund}'.")
        return self.t @ x


def schalte_um(rand: int, grau_fein: bool, protokoll: list[dict]) -> None:
    """Hängt das gemischte Gitter in `Funktionale` ein (nur in diesem Prozess)."""
    zustand, loeser_fuer = Funktionale._zustand, Funktionale._loeser_fuer
    stand: dict = {"n": 0}

    def neuer_zustand(self, dichte, *args, **kwargs):
        stand["dichte"] = dichte
        return zustand(self, dichte, *args, **kwargs)

    def neuer_loeser(self, operator, skalierung):
        huelle = loeser_fuer(self, operator, skalierung)
        if stand["n"] % NEU_ALLE == 0:
            g = operator.gitter
            form = (g.nelz, g.nely, g.nelx)
            leer = ~np.asarray(operator.aktiv).reshape(form)
            gesperrt = np.zeros(operator.ndof // 3, bool)
            gesperrt[np.unique(operator.gesperrte_dofs // 3)] = True
            grob = grobe_bloecke(
                np.asarray(stand["dichte"]).reshape(form),
                leer,
                gesperrt.reshape([n + 1 for n in form]),
                rand,
                grau_fein,
            )
            stand["t"], stand["bleibt"] = uebertragung(grob)
            zellen = 1 - 0.875 * grob.sum() / (~leer).sum()
            protokoll.append({"loesung": stand["n"], "zellen": round(float(zellen), 3)})
            print("Einteilung", protokoll[-1], flush=True)
        stand["n"] += 1
        huelle.roh = GemischterLoeser(huelle.roh, stand["t"], stand["bleibt"])
        return huelle

    Funktionale._zustand = neuer_zustand
    Funktionale._loeser_fuer = neuer_loeser


def kontrolle() -> None:
    """Volles Gitter, aber zehnmal genauere Suchlösungen."""
    urspruenglich = Funktionale.__init__

    def neu(self, *args, **kwargs):
        urspruenglich(self, *args, **kwargs)
        self.toleranz = 1e-5

    Funktionale.__init__ = neu


def stoerung() -> None:
    """Volles Gitter, Steifigkeit mit einem festen, glatten Zufallsfeld verändert (Streuung 1 %)."""
    zustand = Funktionale._loeser_fuer
    stand: dict = {}

    def neu(self, operator, skalierung):
        if "feld" not in stand:
            g = operator.gitter
            rauschen = np.random.default_rng(0).standard_normal((g.nelz, g.nely, g.nelx))
            feld = gaussian_filter(rauschen, 4.0)
            stand["feld"] = 1.0 + 0.01 * (feld / feld.std()).ravel()
        return zustand(self, operator, skalierung * stand["feld"])

    Funktionale._loeser_fuer = neu


def main() -> None:
    ohne_nachweis = "--ohne-nachweis" in sys.argv
    argumente = [w for w in sys.argv[1:] if w != "--ohne-nachweis"]
    projekt, lauf, art, ordner = argumente[:4]
    iterationen = int(argumente[4]) if len(argumente) > 4 else None
    aus = Path(ordner)
    aus.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(projekt) as z:
        for n in z.namelist():
            if n.startswith(("bauteil/", "einstellungen/")):
                z.extract(n, aus)
        (aus / "lauf.yaml").write_bytes(z.read(f"ergebnisse/{lauf}/konfiguration.yaml"))
    protokoll: list[dict] = []
    if art == "kontrolle":
        kontrolle()
    elif art == "stoerung":
        stoerung()
    elif art != "voll":
        schalte_um(int(art.removesuffix("g")), art.endswith("g"), protokoll)
    beginn = time.perf_counter()
    code = rechne_projekt(
        aus / "lauf.yaml",
        aus / "ergebnis",
        iterationen=iterationen,
        kein_original=True,
        kein_nachweis=ohne_nachweis,
        ueberschreiben=True,
        je_iteration=lambda z: print(
            f"{z.iteration:4d} c={z.nachgiebigkeit:.5f} grau={z.grauanteil:.3f} "
            f"cg={z.cg_zustand} {z.sekunden:.1f}s",
            flush=True,
        ),
    )
    bericht = {"art": art, "code": code, "sekunden": time.perf_counter() - beginn}
    (aus / "versuch.json").write_text(json.dumps({**bericht, "einteilungen": protokoll}))
    print("FERTIG", bericht, flush=True)


if __name__ == "__main__":
    main()
