# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Resonanzfrequenzen des fertigen Bauteils am Netz des Nachweises.

Konzept, „Nachweis“, Absatz „Resonanzfrequenzen“ (Nutzer, 22.12.2026). Gelöst wird
K φ = ω² M φ mit f = ω / 2π. K, Lager und Federn sind die des Nachweises, M ist die konsistente
Massenmatrix des Bauteils plus je Punktmasse m Σ D_d D_d^T; D_d verteilt eine Einheitskraft im
Schwerpunkt der Masse auf ihre Flächen, genau wie ihre statische Last.

**Kein Urteil.** Die Frequenzen gehören zum Bauteil; ob eine stört, hängt davon ab, was es anregt.

**Verfahren.** Block-Lanczos mit K⁻¹ M im Skalarprodukt von M und voller Orthogonalisierung. Ein
Schritt ist eine Lösung mit dem Mehrgitter, das der Nachweis schon aufgebaut hat. Zwei Vektoren je
Block, weil ein symmetrisches Bauteil je Frequenz zwei Schwingungen haben kann (ein quadratischer
Balken schwingt nach oben und zur Seite gleich schnell); mit einem Startvektor findet Lanczos davon
in exakter Rechnung nur eine.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np

from voxwerk.config.pruefung import pruefe_resonanzen

LOESERTOLERANZ = 1e-4
"""CG-Toleranz je Lösung, gröber als im Nachweis. Gemessen am Motorhalter mit Punktmasse (206.925
Unbekannte, 22.12.2026): Mit 1e-4 sind die sechs Frequenzen auf sieben Stellen dieselben wie mit
1e-6, mit 1e-2 auf 5e-6 relativ."""

FORMTOLERANZ = 1e-3
"""Eine Schwingung gilt als gefunden, wenn ihr Residuum höchstens dieser Anteil ihres Eigenwerts
ist. Der relative Fehler der Frequenz ist dann etwa das Quadrat davon."""

BLOCK = 2
KEIM = 0

FREI_BEWEGLICH = (
    "Das Bauteil lässt sich mit diesen Lagern noch als Ganzes bewegen; dann gibt es keine "
    "eindeutigen Resonanzfrequenzen. Sperre an den Lagern alle Richtungen oder ergänze ein Lager."
)

Dreier = tuple[float, float, float]


@dataclass(frozen=True)
class Schwingung:
    """Eine Schwingung des Bauteils."""

    frequenz_Hz: float
    massenanteil: Dreier
    """Anteil der Gesamtmasse (mit Punktmassen), der in x, y, z mitschwingt (CAD, 0 bis 1)."""


@dataclass(frozen=True)
class Resonanzbefund:
    """Was der Bericht über die Resonanzfrequenzen sagt."""

    schwingungen: tuple[Schwingung, ...] = ()
    bauteilmasse_g: float = 0.0
    punktmasse_g: float = 0.0
    bolzen_beidseitig: bool = False
    """Ein Bolzen hält in dieser Rechnung ringsum, auch auf Zug."""
    loesungen: int = 0
    sekunden: float = 0.0
    hinweis: str = ""
    """Warum es keine Frequenzen gibt; leer: gerechnet."""


@lru_cache(maxsize=2)
def _einheitsmasse(ordnung: int) -> np.ndarray:
    """∫ N_i N_j dV / V eines Tetraeders; für gerade Kanten gilt sie für jedes."""
    from skfem import Basis, ElementTetP1, ElementTetP2, MeshTet

    element = ElementTetP1() if ordnung == 1 else ElementTetP2()
    b = Basis(MeshTet.init_refdom(), element, intorder=2 * ordnung)
    werte = np.stack([np.asarray(phi[0]).reshape(-1) for phi in b.basis])
    gewichte = np.asarray(b.dx).reshape(-1)
    return np.einsum("iq,jq,q->ij", werte, werte, gewichte) / gewichte.sum()


class Massenmatrix:
    """M x ohne gespeicherte Matrix: Bauteil (je Tetraeder) plus Punktmassen.

    `punktmassen`: je Masse (Masse in t, D der Form (N, 3)).
    """

    def __init__(
        self, basis: Any, dichte_t_mm3: float, punktmassen: Sequence[tuple[float, np.ndarray]] = ()
    ) -> None:
        from voxwerk.validation.tetraeder_fe import tetraedervolumen

        dofs = np.asarray(basis.dofs.element_dofs)
        self._punkte = np.ascontiguousarray(dofs[::3].T // 3)
        self._masse = _einheitsmasse(1 if self._punkte.shape[1] == 4 else 2)
        self._gewicht = dichte_t_mm3 * tetraedervolumen(basis.mesh.p.T, basis.mesh.t.T)
        self._anzahl = basis.N // 3
        self.punktmassen = tuple(punktmassen)
        self.bauteil_t = float(self._gewicht.sum())

    @property
    def gesamt_t(self) -> float:
        return self.bauteil_t + sum(m for m, _ in self.punktmassen)

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        feld = np.asarray(x, dtype=np.float64).reshape(-1, 3)
        y = np.empty_like(feld)
        stellen = self._punkte.ravel()
        for d in range(3):
            anteil = (feld[self._punkte, d] @ self._masse) * self._gewicht[:, None]
            y[:, d] = np.bincount(stellen, weights=anteil.ravel(), minlength=self._anzahl)
        y = y.ravel()
        for m, verteilung in self.punktmassen:
            y += verteilung @ (m * (verteilung.T @ x))
        return y


def _orthonormiere(
    w: np.ndarray, v: list[np.ndarray], masse: Any
) -> tuple[np.ndarray, np.ndarray | None, float]:
    """w gegen alle v (im Skalarprodukt von M): Anteile, normierter Rest oder None, Restlänge."""
    anteile = np.zeros(len(v))
    laenge = float(np.sqrt(max(w @ (masse @ w), 0.0)))
    for _ in range(2):  # zweimal genügt, um den Verlust an Orthogonalität aufzuheben
        mw = masse @ w
        for i, q in enumerate(v):
            a = float(q @ mw)
            anteile[i] += a
            w = w - a * q
    rest = float(np.sqrt(max(w @ (masse @ w), 0.0)))
    if rest <= 1e-9 * laenge or rest == 0.0:
        return anteile, None, 0.0
    return anteile, w / rest, rest


def kleinste_eigenpaare(
    loese: Callable[[np.ndarray], np.ndarray], masse: Any, n: int, anzahl: int
) -> tuple[np.ndarray, np.ndarray, int]:
    """Die `anzahl` kleinsten ω² mit ihren Formen (auf φ^T M φ = 1), dazu die Zahl der Lösungen.

    `loese(f)` gibt K⁻¹ f mit null an den Lagern. Kleine Modelle haben weniger Freiheitsgrade als
    verlangte Schwingungen; dann kommen weniger zurück.

    Raises:
        RuntimeError: wenn die Schwingungen nach der Höchstzahl an Lösungen nicht feststehen.
    """
    zufall = np.random.default_rng(KEIM)
    v: list[np.ndarray] = []
    block: list[int] = []
    for _ in range(BLOCK):
        _, q, _ = _orthonormiere(loese(masse @ zufall.normal(size=n)), v, masse)
        if q is not None:
            block.append(len(v))
            v.append(q)
    loesungen = BLOCK
    if not v:
        raise RuntimeError("Für die Resonanzfrequenzen ist kein freier Punkt da.")
    grenze = 4 * anzahl + 40
    h = np.zeros((grenze + 2 * BLOCK, grenze + 2 * BLOCK))
    gerechnet = 0
    while True:
        neu: list[int] = []
        for j in block:
            w = loese(masse @ v[j])
            loesungen += 1
            anteile, q, rest = _orthonormiere(w, v, masse)
            h[: len(v), j] = anteile
            if q is not None:
                h[len(v), j] = rest
                neu.append(len(v))
                v.append(q)
        gerechnet += len(block)
        t = h[:gerechnet, :gerechnet]
        werte, s = np.linalg.eigh(0.5 * (t + t.T))
        werte, s = werte[::-1], s[:, ::-1]
        m = min(anzahl, gerechnet)
        # Was der Unterraum noch nicht kennt: der Anteil in den neuen Vektoren.
        residuum = np.linalg.norm(h[gerechnet : len(v), :gerechnet] @ s[:, :m], axis=0)
        fertig = gerechnet >= anzahl and bool(np.all(residuum <= FORMTOLERANZ * werte[:m]))
        if fertig or not neu:
            break
        if gerechnet >= grenze:
            raise RuntimeError(
                f"Die Resonanzfrequenzen standen nach {loesungen} Lösungen noch nicht fest."
            )
        block = neu
    formen = s[:, :m].T @ np.stack(v[:gerechnet])
    return 1.0 / werte[:m], formen, loesungen


def rechne_resonanzen(
    basis: Any,
    c_matrix: np.ndarray,
    masse: Massenmatrix,
    gesperrt: np.ndarray,
    anzahl: int,
    system: Any,
    *,
    federn: Any | None = None,
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
    vorrat: dict[str, Any] | None = None,
) -> tuple[tuple[Schwingung, ...], np.ndarray, int]:
    """Die tiefsten Schwingungen, ihre Formen ``(Schwingungen, N)`` und die Zahl der Lösungen.

    Die Formen sind in Druckkoordinaten, auf größten Ausschlag 1 gebracht: Die Rechnung kennt nur
    die Gestalt einer Schwingung, nicht ihre Größe. `vorrat` ist der Aufbau des iterativen Lösers
    aus dem Nachweis (`loese_tetraeder_mehrere`); leer oder None: hier neu gebaut.

    Raises:
        ValueError: wenn die Anzahl unbrauchbar ist oder die Lager das Bauteil nicht halten.
        RuntimeError: wenn der Löser oder das Verfahren nicht ankommt.
    """
    import scipy.sparse as sp

    from voxwerk.fem.schraeg import freie_starrkoerperbewegung, keine_sperren
    from voxwerk.validation.tetraeder_fe import doflagen, loese_tetraeder_mehrere

    if pruefe_resonanzen(anzahl) == 0:
        raise ValueError("Es sind keine Resonanzfrequenzen verlangt.")
    gestuetzt = np.asarray(gesperrt, dtype=np.int64)
    if federn is not None:
        gestuetzt = np.union1d(gestuetzt, np.flatnonzero(sp.csr_matrix(federn).diagonal()))
    sperren = keine_sperren() if schraeg is None else schraeg
    if freie_starrkoerperbewegung(doflagen(basis)[::3], gestuetzt, sperren) is not None:
        raise ValueError(FREI_BEWEGLICH)
    aufbau: dict[str, Any] = {} if vorrat is None else vorrat

    def loese(f: np.ndarray) -> np.ndarray:
        return loese_tetraeder_mehrere(
            basis,
            c_matrix,
            gesperrt,
            [f],
            loeser="iterativ",
            federn=federn,
            schraeg=schraeg,
            toleranz=LOESERTOLERANZ,
            vorrat=aufbau,
        )[0].verschiebung

    omega2, formen, loesungen = kleinste_eigenpaare(loese, masse, int(basis.N), anzahl)
    schwingungen = []
    for w2, phi in zip(omega2, formen, strict=True):
        # Impuls der Schwingung: φ^T M r_d mit der Starrkörperbewegung r_d in Richtung d.
        impuls = system.richtung_zurueck((masse @ phi).reshape(-1, 3).sum(axis=0))
        anteil = np.asarray(impuls, dtype=np.float64) ** 2 / masse.gesamt_t
        schwingungen.append(
            Schwingung(
                float(np.sqrt(w2) / (2.0 * np.pi)),
                (float(anteil[0]), float(anteil[1]), float(anteil[2])),
            )
        )
        phi /= np.linalg.norm(phi.reshape(-1, 3), axis=1).max()
    return tuple(schwingungen), formen, loesungen
