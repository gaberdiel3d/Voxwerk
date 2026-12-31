# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Resonanzfrequenzen des fertigen Bauteils am Netz des Nachweises.

Konzept, „Nachweis“, Absatz „Resonanzfrequenzen“ (Nutzer, 22.12.2026). Gelöst wird
K φ = ω² M φ mit f = ω / 2π. K, Lager und Federn sind die des Nachweises, M ist die konsistente
Massenmatrix des Bauteils plus je Punktmasse m Σ D_d D_d^T; D_d verteilt eine Einheitskraft im
Schwerpunkt der Masse auf ihre Flächen, genau wie ihre statische Last.

**Ein Urteil nur mit Frequenzbereich.** Die Frequenzen gehören zum Bauteil; ob eine stört, hängt
davon ab, was es anregt. Das sagt erst ein Bereich, den der Nutzer freihalten will.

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

from voxwerk.config.pruefung import RESONANZEN_MAX, pruefe_resonanz_bis, pruefe_resonanzen
from voxwerk.core.frequenz import Bereichsbefund, Frequenzbereich, pruefe_bereich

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

TEILWEISE_GEHALTEN = (
    "Eine Punktmasse verbindet ihre Fläche starr, und dieselbe Fläche hält ein Lager in einem Teil "
    "der Richtungen. Beides zusammen lässt sich nicht rechnen. Nimm den Haken „Verbindet die "
    "Flächen starr“ weg oder trenne die Flächen."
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
    bis_Hz: float = 0.0
    """Verlangt waren alle Frequenzen bis hier; 0: eine Anzahl."""
    weitere: bool = False
    """Bis `bis_Hz` gibt es mehr als `RESONANZEN_MAX`; gezeigt sind die tiefsten."""
    bolzen_beidseitig: bool = False
    """Ein Bolzen hält in dieser Rechnung ringsum, auch auf Zug."""
    loesungen: int = 0
    sekunden: float = 0.0
    starr: tuple[str, ...] = ()
    """Punktmassen, die ihre Flächen starr verbinden (`KraftAngabe.verbindet_starr`)."""
    nur_gewicht: tuple[str, ...] = ()
    """Die übrigen Punktmassen."""
    hinweis: str = ""
    """Warum es keine Frequenzen gibt; leer: gerechnet."""
    bereiche: tuple[Frequenzbereich, ...] = ()
    """Die Bereiche, die frei bleiben sollen; `bis_Hz` reicht dann bis zu ihrem höchsten Ende."""

    @property
    def bereichsbefunde(self) -> tuple[Bereichsbefund, ...]:
        werte = [s.frequenz_Hz for s in self.schwingungen]
        return tuple(pruefe_bereich(b, werte, not self.weitere) for b in self.bereiche)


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
    loese: Callable[[np.ndarray], np.ndarray],
    masse: Any,
    n: int,
    anzahl: int,
    bis_omega2: float | None = None,
    mindestens: int = 0,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Die `anzahl` kleinsten ω² mit ihren Formen (auf φ^T M φ = 1), dazu die Zahl der Lösungen.

    `loese(f)` gibt K⁻¹ f mit null an den Lagern. Kleine Modelle haben weniger Freiheitsgrade als
    verlangte Schwingungen; dann kommen weniger zurück. Mit `bis_omega2` sind es alle bis dahin und
    die nächste darüber (sie belegt, dass darunter keine fehlt), wenigstens `mindestens` und
    höchstens `anzahl`.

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
        verlangt = anzahl
        if bis_omega2 is not None:
            verlangt = min(anzahl, max(mindestens, int(np.sum(werte * bis_omega2 >= 1.0)) + 1))
        m = min(verlangt, gerechnet)
        # Was der Unterraum noch nicht kennt: der Anteil in den neuen Vektoren.
        residuum = np.linalg.norm(h[gerechnet : len(v), :gerechnet] @ s[:, :m], axis=0)
        fertig = gerechnet >= verlangt and bool(np.all(residuum <= FORMTOLERANZ * werte[:m]))
        if fertig or not neu:
            break
        if gerechnet >= grenze:
            raise RuntimeError(
                f"Die Resonanzfrequenzen standen nach {loesungen} Lösungen noch nicht fest."
            )
        block = neu
    formen = s[:, :m].T @ np.stack(v[:gerechnet])
    return 1.0 / werte[:m], formen, loesungen


def starre_gruppen(knoten: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Fasst Knotenmengen zusammen, die sich berühren: Zwei starre Teile an einem gemeinsamen
    Punkt bewegen sich als eines."""
    gruppen: list[np.ndarray] = []
    for menge in knoten:
        neu = np.unique(np.asarray(menge, dtype=np.int64))
        getrennt = []
        for g in gruppen:
            if np.intersect1d(g, neu).size:
                neu = np.union1d(g, neu)
            else:
                getrennt.append(g)
        gruppen = [*getrennt, neu]
    return gruppen


def _freie_gruppen(
    gruppen: Sequence[np.ndarray], gesperrt: np.ndarray, sperren: tuple[np.ndarray, np.ndarray]
) -> list[np.ndarray]:
    """Die Gruppen ohne die Punkte, die ein Lager hält; das Lager geht vor.

    Raises:
        ValueError: wenn ein Lager mehr als die Hälfte einer Gruppe hält, aber nicht in allen
            Richtungen: Dann ist nicht klar, was sich noch gemeinsam bewegen darf.
    """
    fest, richtungen = np.unique(np.asarray(gesperrt, dtype=np.int64) // 3, return_counts=True)
    ganz_fest = fest[richtungen == 3]
    gehalten = np.union1d(fest, np.asarray(sperren[0], dtype=np.int64))
    frei = []
    for g in gruppen:
        rest = np.setdiff1d(g, gehalten)
        if 2 * rest.size >= g.size:
            frei.append(rest)
        elif 2 * np.intersect1d(g, ganz_fest).size < g.size:
            raise ValueError(TEILWEISE_GEHALTEN)
        # Sonst hält das Lager die Fläche schon fest; die starre Verbindung ändert nichts.
    return frei


def starre_verbindung(
    loese_mehrere: Callable[[list[np.ndarray]], list[np.ndarray]],
    k: Any,
    orte: np.ndarray,
    gruppen: Sequence[np.ndarray],
) -> Callable[[np.ndarray], np.ndarray]:
    """K⁻¹ f, wenn sich jede Gruppe von Punkten nur als starres Stück bewegen kann.

    `loese_mehrere` löst mit **festgehaltenen** Gruppen. Dazu kommen je Gruppe sechs Formen ψ_j: Die
    Gruppe macht eine Starrkörperbewegung r_j, das übrige Bauteil folgt im Gleichgewicht. Sie stehen
    im Sinn von K senkrecht auf allem mit festgehaltenen Gruppen, deshalb ist

        u = K_fest⁻¹ f + Σ ψ_j a_j   mit   S a = ψ^T f,   S = ψ^T K ψ

    die genaue Lösung; keine Straffeder. Es kostet je Gruppe einmal sechs Lösungen.
    """
    bewegungen = []
    for g in gruppen:
        arm = orte[g] - orte[g].mean(axis=0)
        arm = arm / max(float(np.abs(arm).max()), 1e-12)
        for d in range(6):
            r = np.zeros_like(orte)
            r[g] = np.eye(3)[d] if d < 3 else np.cross(np.eye(3)[d - 3], arm)
            bewegungen.append(r.ravel())
    r = np.column_stack(bewegungen)
    kr = np.asarray(k @ r)
    psi = r + np.column_stack(loese_mehrere([-kr[:, j] for j in range(r.shape[1])]))
    # Nicht S = (K r)^T ψ: Darin heben sich große Zahlen auf, und der Fehler der Lösungen ginge
    # voll ein. So geht er nur quadratisch ein (22.12.2026).
    s = psi.T @ (k @ psi)
    s_inv = np.linalg.inv(0.5 * (s + s.T))

    def loese(f: np.ndarray) -> np.ndarray:
        return loese_mehrere([f])[0] + psi @ (s_inv @ (psi.T @ f))

    return loese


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
    starr: Sequence[np.ndarray] = (),
    bis_Hz: float = 0.0,
    mindestens: int = 0,
) -> tuple[tuple[Schwingung, ...], np.ndarray, int]:
    """Die tiefsten Schwingungen, ihre Formen ``(Schwingungen, N)`` und die Zahl der Lösungen.

    Die Formen sind in Druckkoordinaten, auf größten Ausschlag 1 gebracht: Die Rechnung kennt nur
    die Gestalt einer Schwingung, nicht ihre Größe. `vorrat` ist der Aufbau des iterativen Lösers
    aus dem Nachweis (`loese_tetraeder_mehrere`); leer oder None: hier neu gebaut. `starr`: je
    Punktmasse, die ihre Flächen starr verbindet, deren Knoten. Dafür braucht es andere Sperren,
    also einen eigenen Aufbau; `vorrat` wird dann vorher geleert, damit nicht beide im Speicher
    liegen. `bis_Hz` statt `anzahl` (dann 0): alle Schwingungen bis dahin und die nächste darüber,
    höchstens `RESONANZEN_MAX` + 1 und wenigstens `mindestens`.

    Raises:
        ValueError: wenn die Anzahl unbrauchbar ist oder die Lager das Bauteil nicht halten.
        RuntimeError: wenn der Löser oder das Verfahren nicht ankommt.
    """
    import scipy.sparse as sp

    from voxwerk.fem.schraeg import freie_starrkoerperbewegung, keine_sperren
    from voxwerk.validation.tetraeder_fe import (
        doflagen,
        loese_tetraeder_mehrere,
        steifigkeitsmatrix,
    )

    pruefe_resonanz_bis(bis_Hz, pruefe_resonanzen(anzahl))
    if not (anzahl or bis_Hz):
        raise ValueError("Es sind keine Resonanzfrequenzen verlangt.")
    gestuetzt = np.asarray(gesperrt, dtype=np.int64)
    if federn is not None:
        gestuetzt = np.union1d(gestuetzt, np.flatnonzero(sp.csr_matrix(federn).diagonal()))
    sperren = keine_sperren() if schraeg is None else schraeg
    if freie_starrkoerperbewegung(doflagen(basis)[::3], gestuetzt, sperren) is not None:
        raise ValueError(FREI_BEWEGLICH)
    aufbau: dict[str, Any] = {} if vorrat is None else vorrat
    gruppen = _freie_gruppen(starre_gruppen(starr), gesperrt, sperren)
    fest = np.asarray(gesperrt, dtype=np.int64)
    if gruppen:
        aufbau.clear()
        in_gruppen = np.concatenate(gruppen)
        fest = np.union1d(fest, (3 * in_gruppen[:, None] + np.arange(3)).ravel())

    def loese_mehrere(kraefte: list[np.ndarray]) -> list[np.ndarray]:
        ergebnisse = loese_tetraeder_mehrere(
            basis,
            c_matrix,
            fest,
            kraefte,
            loeser="iterativ",
            federn=federn,
            schraeg=schraeg,
            toleranz=LOESERTOLERANZ if len(kraefte) == 1 else None,
            vorrat=aufbau,
        )
        return [e.verschiebung for e in ergebnisse]

    if gruppen:
        k = steifigkeitsmatrix(basis, c_matrix)
        if federn is not None:
            k = k + sp.csr_matrix(federn)
        loese = starre_verbindung(loese_mehrere, k, doflagen(basis)[::3], gruppen)
        del k
    else:

        def loese(f: np.ndarray) -> np.ndarray:
            return loese_mehrere([f])[0]

    omega2, formen, loesungen = kleinste_eigenpaare(
        loese,
        masse,
        int(basis.N),
        anzahl or RESONANZEN_MAX + 1,
        (2.0 * np.pi * bis_Hz) ** 2 if bis_Hz else None,
        mindestens,
    )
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
