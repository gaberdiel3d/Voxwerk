# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zusammenbau K = Summe s_e K_e auf dem Voxelgitter mit festem Nichtnullmuster.

## Wozu, und was es ersetzt

Der FE-Operator hat die Matrix bis zum 08.11.2026 über pyMOTOs
`AssembleGeneral(..., reuse_sparsity=True)` gebaut (pyMOTO 2.0.1,
`modules/assembly.py`, Methode "manual"). Deren Aufbau des Nichtnullmusters
sortiert alle Elementzeilen und füllt dazu Felder der Form (ndof, 192) und
(nel·24, 24) in int64, von denen rund sieben gleichzeitig leben. Gemessen bei
1 mm Voxelkante (318.087 Elemente): 14,18 GB Spitze, bei 0,8 mm Abbruch
(`docs/arbeitsstand.md`, "Feinste Voxelgröße der Optimierung").

Hier entstehen **dieselben** Felder -- `indices`, `indptr`, `datamap`,
`bcadd` --, aber geschlossen aus der Gitterstruktur und blockweise, ohne
Sortieren. Der Zusammenbau je Iteration (`Zusammenbauer.__call__`) rechnet
genau wie pyMOTOs `__call__`: Werte je Elementeintrag, `np.add.at` über
`datamap`, Lagerdiagonale setzen. Damit ist das Ergebnis bitgleich; geprüft in
`tests/test_fem_zusammenbau.py` gegen pyMOTO selbst. pyMOTO wird dabei nicht
verändert (kein globaler Zustand).

## Herleitung (die einzige Stelle)

Gitter mit nnx = nelx+1, nny, nnz Knoten, Knoten n = ix + nnx·(iy + nny·iz),
Freiheitsgrad 3·n + r (Konvention, `CONTRIBUTING.md`). Zwei Knoten teilen genau dann
ein Element, wenn sie sich in jeder Richtung um höchstens 1 unterscheiden.

1. **Nachbarcode.** Für einen Versatz (dx, dy, dz) aus {-1, 0, 1}^3 sei
   k = 9·(dz+1) + 3·(dy+1) + (dx+1), also 0 bis 26, k = 13 ist der Knoten
   selbst. Der Nummernversatz dx + nnx·dy + nnx·nny·dz steigt mit k streng
   (weil nnx >= 2 und nny >= 2), also liegen die Nachbarn eines Knotens in
   der Reihenfolge von k auch nach Knotennummer sortiert -- so, wie CSR die
   Spalten einer Zeile verlangt.
2. **Gültige Nachbarn.** `gueltig[n, k]` ist falsch, wenn der Versatz aus
   dem Gitter führt (dx = -1 bei ix = 0, dx = +1 bei ix = nnx-1, ebenso y, z).
   `rang[n, k]` = Zahl der gültigen Nachbarn mit kleinerem Code.
3. **Zeilen.** Jede der drei Zeilen eines Knotens n hat 3·(Zahl gültiger
   Nachbarn) Einträge: je Nachbar m die Spalten 3m, 3m+1, 3m+2. Daraus folgt
   `indptr` als kumulierte Summe, `indices` als Aufzählung.
4. **Platz eines Elementeintrags.** Zeile z (Knoten nz), Spalte s (Knoten ns,
   Code k aus der Koordinatendifferenz): Platz = indptr[z] + 3·rang[nz, k] +
   (s mod 3). `datamap` reiht diese Plätze für alle Elemente in der
   Reihenfolge (Element, lokale Zeile, lokale Spalte), wie pyMOTO.
5. **Lager.** Für jeden gesperrten Freiheitsgrad b ist `bcadd` der Platz der
   Diagonale, indptr[b] + 3·rang[b // 3, 13] + (b mod 3). Jeder Elementeintrag
   in einer gesperrten Zeile oder Spalte wird -- wie bei pyMOTO -- auf
   `bcadd[0]` umgelenkt; dieser Platz wird nach dem Aufsummieren ohnehin mit
   dem Diagonalwert überschrieben. So bleiben Zeile und Spalte null, ohne den
   Wertevektor je Iteration zu zerschneiden.

6. **Leere Elemente (S4, 18.11.2026).** Mit einer Elementmaske `aktiv` kommen nur aktive
   Elemente ins System. Ein Nachbar-Paar (Knoten n, Versatz k) bleibt im Muster, wenn **mindestens
   ein aktives Element beide Knoten enthält**: Die Elemente an einem Knoten sind die acht Ecken
   c = cx + 2·cy + 4·cz (cx = 1: das Element liegt auf der +x-Seite des Knotens, sonst auf der
   -x-Seite). Der Versatz d in einer Achse lässt für diese Achse nur die Ecke cx = 1 (d = +1),
   cx = 0 (d = -1) oder beide (d = 0) zu. Die Nummerierung bleibt die des vollen Gitters; die Zeile
   eines **toten** Knotens (kein aktives Element) enthält nur ihren eigenen 3×3-Block. Tote
   Freiheitsgrade werden wie Lager behandelt (Zeile und Spalte null, Diagonale `bcdiagval`) und
   gehen in `bcadd` ein. `datamap` reiht nur die aktiven Elemente (`muster.elemente`).

## Speicher

Bleibend: `datamap` nel·576·8 Byte, `indices` nnz·8 Byte (etwa 81 je
Freiheitsgrad), `indptr`. Vorübergehend je Block einige Felder (Block, 24, 24)
in int64; die Blockgrößen stehen unten.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp

# Blockgrößen des Aufbaus. Nur eine Speicherfrage, das Ergebnis hängt nicht
# daran (`test_kleine_bloecke_aendern_nichts`). 50.000 Elemente kosten je
# Feld (Block, 24, 24) in int64 rund 230 MB; mit diesen Werten gemessen im
# Spike `spikes/feinste_voxel.py` (Variante "schlank").
BLOCK_ELEMENTE = 50_000
BLOCK_KNOTEN = 200_000

# Versätze (dx, dy, dz) der 27 Nachbarn in der Reihenfolge des Codes k.
_VERSATZ = np.array(
    [(dx, dy, dz) for dz in (-1, 0, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)],
    dtype=np.int64,
)
_SELBST = 13


@dataclass(frozen=True)
class Nichtnullmuster:
    """Das feste CSR-Muster und die Abbildung der Elementeinträge darauf.

    Attributes:
        indices: Spaltenindex je Eintrag, Form (nnz,).
        indptr: Zeilenzeiger, Form (ndof + 1,).
        datamap: Platz im Wertevektor je Elementeintrag, Form (nel·576,),
            Reihenfolge (Element, lokale Zeile, lokale Spalte). **Entsteht auf Wunsch erst beim
            ersten Zugriff** (`datamap_sofort=False`, 22.11.2026): Nur der CSR-Zusammenbau braucht
            sie, der matrixfreie Feinoperator nie, und sie ist der größte Teil des bleibenden
            Musters (`winkel_test` 0,6 mm: 0,32 von 0,47 GB). `datamap_gebaut` sagt, ob sie schon
            da ist.
        bcadd: Platz der Diagonale je gesperrtem Freiheitsgrad (Lager und tote Freiheitsgrade),
            oder None ohne beide.
        elemente: Nummern der aktiven Elemente, deren Einträge `datamap` der Reihe nach führt,
            oder None (alle Elemente).
        tote_dofs: Freiheitsgrade der Knoten ohne aktives Element, aufsteigend (leer ohne Maske).
    """

    indices: np.ndarray
    indptr: np.ndarray
    datamap_quelle: np.ndarray | Callable[[], np.ndarray]
    bcadd: np.ndarray | None
    elemente: np.ndarray | None = None
    tote_dofs: np.ndarray | None = None

    @property
    def datamap_gebaut(self) -> bool:
        """Ob `datamap` schon als Feld vorliegt."""
        return not callable(self.datamap_quelle)

    @property
    def datamap(self) -> np.ndarray:
        """Die Platzabbildung; beim ersten Zugriff gebaut und danach gemerkt (geteilt)."""
        quelle = self.datamap_quelle
        if callable(quelle):
            quelle = quelle()
            # Das Muster ist eingefroren; das gebaute Feld ersetzt die Bauvorschrift (und gibt
            # deren Verweise frei).
            object.__setattr__(self, "datamap_quelle", quelle)
        return quelle


def _pruefe_lager(gesperrte_dofs: np.ndarray | None, ndof: int) -> np.ndarray | None:
    if gesperrte_dofs is None:
        return None
    lager = np.asarray(gesperrte_dofs)
    if lager.ndim != 1 or not np.issubdtype(lager.dtype, np.integer):
        raise ValueError(
            "Die gesperrten Freiheitsgrade müssen eine eindimensionale Liste ganzer Zahlen sein."
        )
    if lager.size == 0:
        raise ValueError(
            "Der Zusammenbau mit Lagern braucht mindestens einen gesperrten Freiheitsgrad; "
            "die Liste ist leer."
        )
    if lager.min() < 0 or lager.max() >= ndof:
        raise ValueError(f"Gesperrte Freiheitsgrade liegen außerhalb von 0 bis {ndof - 1}.")
    if np.any(np.diff(lager) <= 0):
        raise ValueError(
            "Die gesperrten Freiheitsgrade müssen streng aufsteigend sortiert sein (ohne Doppelte)."
        )
    return lager.astype(np.int64, copy=False)


def _pruefe_zuordnung(
    abmessungen: tuple[int, int, int], dofzuordnung: np.ndarray
) -> tuple[np.ndarray, int, int, int]:
    nelx, nely, nelz = (int(a) for a in abmessungen)
    if min(nelx, nely, nelz) < 1:
        raise ValueError(
            f"Die Gitterabmessungen müssen mindestens 1 sein, angegeben {abmessungen}."
        )
    nel = nelx * nely * nelz
    zuordnung = np.asarray(dofzuordnung)
    if zuordnung.shape != (nel, 24) or not np.issubdtype(zuordnung.dtype, np.integer):
        raise ValueError(
            f"Die Zuordnung der Freiheitsgrade muss ganzzahlig mit Form ({nel}, 24) sein, "
            f"angegeben ist {zuordnung.dtype} {zuordnung.shape}."
        )
    return zuordnung, nelx + 1, nely + 1, nelz + 1


def _gueltig_aktiv(nnx: int, nny: int, nnz: int, aktiv: np.ndarray) -> np.ndarray:
    """`gueltig` (nknoten, 27) mit Maske: Paare, die ein aktives Element teilen (Schritt 6).

    Der eigene Eintrag (Code 13) bleibt bei jedem Knoten gueltig, auch bei toten.
    """
    maske = np.asarray(aktiv, dtype=bool).reshape(nnz - 1, nny - 1, nnx - 1)
    rand = np.zeros((nnz + 1, nny + 1, nnx + 1), dtype=bool)
    rand[1:-1, 1:-1, 1:-1] = maske
    ecken = [
        rand[cz : cz + nnz, cy : cy + nny, cx : cx + nnx].ravel()
        for cz in (0, 1)
        for cy in (0, 1)
        for cx in (0, 1)
    ]  # Index cx + 2 cy + 4 cz

    def erlaubt(d: int) -> tuple[int, ...]:
        return (0, 1) if d == 0 else ((1,) if d == 1 else (0,))

    gueltig = np.zeros((nnx * nny * nnz, 27), dtype=bool)
    for k, (dx, dy, dz) in enumerate(_VERSATZ):
        spalte = gueltig[:, k]
        for cz in erlaubt(int(dz)):
            for cy in erlaubt(int(dy)):
                for cx in erlaubt(int(dx)):
                    spalte |= ecken[cx + 2 * cy + 4 * cz]
    gueltig[:, _SELBST] = True
    return gueltig


def _nachbarschaft(
    nnx: int, nny: int, nnz: int, aktiv: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """`gueltig` (nknoten, 27) und `rang` (nknoten, 27, int8), Schritt 2 der Herleitung.

    Mit der Maske `aktiv` (Schritt 6) nur die Paare, die ein aktives Element teilen.
    """
    nknoten = nnx * nny * nnz
    if aktiv is not None:
        gueltig = _gueltig_aktiv(nnx, nny, nnz, aktiv)
        rang = (np.cumsum(gueltig, axis=1, dtype=np.int8) - gueltig).astype(np.int8)
        return gueltig, rang
    n = np.arange(nknoten, dtype=np.int64)
    koordinaten = (n % nnx, (n // nnx) % nny, n // (nnx * nny))
    gueltig = np.ones((nknoten, 27), dtype=bool)
    for achse, (koord, anzahl) in enumerate(zip(koordinaten, (nnx, nny, nnz), strict=True)):
        gueltig &= ~((_VERSATZ[None, :, achse] == -1) & (koord[:, None] == 0))
        gueltig &= ~((_VERSATZ[None, :, achse] == 1) & (koord[:, None] == anzahl - 1))
    # Hoechstens 27 gueltige Nachbarn: int8 reicht und haelt das Feld klein.
    rang = (np.cumsum(gueltig, axis=1, dtype=np.int8) - gueltig).astype(np.int8)
    return gueltig, rang


INT32_MAX_NICHTNULL: int = int(np.iinfo(np.int32).max)
"""Bis zu dieser Zahl von Nichtnullen reicht int32 fuer `indices` und `datamap`.

`datamap` enthaelt Positionen im Datenfeld (kleiner als die Zahl der Nichtnullen), `indices`
Spaltennummern (kleiner als `ndof`, also auch kleiner). Bei test1 mit 1 mm sind es 77 Millionen
Nichtnullen, die Grenze liegt bei rund 0,45 mm. SciPy rechnet ohnehin mit int32, wenn es passt
(`indptr` bleibt int64 und wird von SciPy samt Inhalt geprueft)."""

ZUSAMMENBAU_BLOCK: int = 8_192
"""Elemente je Block (Zwischenfeld 38 MB). Bei 1 mm: Spitze 2.003 -> 673 MB, Zeit +3 %."""


def indexdtyp(nichtnull: int) -> type[np.signedinteger]:
    """int32, solange die Zahl der Nichtnullen hineinpasst, sonst int64.

    Gemessen bei 1 mm: 1,05 GB weniger bleibender Speicher (`datamap` 1.466 -> 733 MB, `indices`
    630 -> 315 MB), bitgleiche Matrix; keine Zeitaenderung. Mit int32-`indices` muss SciPy sie beim
    Bau der CSR-Matrix nicht umwandeln (vorher: ein Umwandlungslauf je Aufbau).

    Raises:
        ValueError: bei einer negativen Zahl von Nichtnullen.
    """
    if nichtnull < 0:
        raise ValueError(
            f"Die Zahl der Nichtnullen kann nicht negativ sein, angegeben {nichtnull}."
        )
    return np.int32 if nichtnull <= INT32_MAX_NICHTNULL else np.int64


def pruefe_maske(aktiv: np.ndarray | None, nel: int) -> np.ndarray | None:
    """Die Elementmaske als boolesches Feld der Form (nel,), oder None.

    Raises:
        ValueError: bei falscher Form oder Art, oder wenn kein Element aktiv ist.
    """
    if aktiv is None:
        return None
    maske = np.asarray(aktiv)
    if maske.dtype != bool or maske.shape != (nel,):
        raise ValueError(
            f"Die Maske der aktiven Elemente muss ein boolesches Feld der Form ({nel},) sein, "
            f"angegeben ist {maske.dtype} {maske.shape}."
        )
    if not maske.any():
        raise ValueError("Die Maske hat kein aktives Element; das FE-System wäre leer.")
    return maske


def nichtnullmuster(
    abmessungen: tuple[int, int, int],
    dofzuordnung: np.ndarray,
    gesperrte_dofs: np.ndarray | None,
    *,
    aktiv: np.ndarray | None = None,
    block_elemente: int = BLOCK_ELEMENTE,
    block_knoten: int = BLOCK_KNOTEN,
    datamap_sofort: bool = True,
) -> Nichtnullmuster:
    """Baut das Muster nach der Herleitung im Modulkopf.

    Args:
        abmessungen: Elementzahlen (nelx, nely, nelz).
        dofzuordnung: Die 24 Freiheitsgrade je Element, Form (nel, 24), in der
            lokalen Hexaederreihenfolge (identisch zu pyMOTO).
        gesperrte_dofs: Streng aufsteigende, nicht leere Lagerliste, oder None
            für den Zusammenbau ohne Lager.
        aktiv: Maske der Elemente im FE-System (Schritt 6 der Herleitung), oder None für alle.
        block_elemente: Elemente je Block beim Aufbau von `datamap`.
        block_knoten: Knoten je Block beim Aufbau von `indices`.
        datamap_sofort: True (Standard) baut `datamap` gleich, False erst beim ersten Zugriff auf
            `Nichtnullmuster.datamap`. Das Ergebnis ist dasselbe; die Fehlermeldungen zur Form der
            Zuordnung (3·Knoten + Richtung, benachbarte Knoten) kommen dann erst dort.
    """
    zuordnung, nnx, nny, nnz = _pruefe_zuordnung(abmessungen, dofzuordnung)
    if block_elemente < 1 or block_knoten < 1:
        raise ValueError("Die Blockgrößen müssen mindestens 1 sein.")
    nknoten = nnx * nny * nnz
    ndof = 3 * nknoten
    lager = _pruefe_lager(gesperrte_dofs, ndof)
    if zuordnung.min() < 0 or zuordnung.max() >= ndof:
        raise ValueError(
            f"Die Zuordnung der Freiheitsgrade enthält Werte außerhalb von 0 bis {ndof - 1}."
        )

    aktiv = pruefe_maske(aktiv, zuordnung.shape[0])
    gueltig, rang = _nachbarschaft(nnx, nny, nnz, aktiv)
    versatz = _VERSATZ[:, 0] + _VERSATZ[:, 1] * nnx + _VERSATZ[:, 2] * nnx * nny

    # Schritt 3: Zeilen.
    anzahl = gueltig.sum(axis=1).astype(np.int64)
    indptr = np.zeros(ndof + 1, dtype=np.int64)
    np.cumsum(np.repeat(3 * anzahl, 3), out=indptr[1:])
    indexdtype = indexdtyp(int(indptr[-1]))
    indices = np.empty(int(indptr[-1]), dtype=indexdtype)
    richtung = np.arange(3, dtype=np.int64)
    for a in range(0, nknoten, block_knoten):
        b = min(a + block_knoten, nknoten)
        nachbar = np.arange(a, b, dtype=np.int64)[:, None] + versatz[None, :]  # (B, 27)
        spalten = 3 * nachbar[:, None, :, None] + richtung[None, None, None, :]  # (B, 1, 27, 3)
        form = (b - a, 3, 27, 3)
        maske = np.broadcast_to(gueltig[a:b, None, :, None], form)
        indices[indptr[3 * a] : indptr[3 * b]] = np.broadcast_to(spalten, form)[maske]

    # Schritt 5, erster Teil: Diagonalplaetze der Lager und (Schritt 6) der toten Freiheitsgrade.
    elemente = None if aktiv is None else np.flatnonzero(aktiv)
    tote = None
    if aktiv is not None:
        beruehrt = np.zeros(ndof, dtype=bool)
        for a in range(0, elemente.size, block_elemente):
            beruehrt[zuordnung[elemente[a : a + block_elemente]].ravel()] = True
        tote = np.flatnonzero(~beruehrt).astype(np.int64)
    sperr = lager
    if tote is not None and tote.size:
        sperr = tote if lager is None else np.union1d(lager, tote)
    bcadd = None
    istlager = None
    if sperr is not None:
        bcadd = indptr[sperr] + 3 * rang[sperr // 3, _SELBST].astype(np.int64) + sperr % 3
        istlager = np.zeros(ndof, dtype=bool)
        istlager[sperr] = True

    # Schritt 4: Platz je Elementeintrag (bei einer Maske nur die aktiven Elemente).
    nel = zuordnung.shape[0] if elemente is None else int(elemente.size)

    def baue_datamap() -> np.ndarray:
        datamap = np.empty(nel * 576, dtype=indexdtype)
        for a in range(0, nel, block_elemente):
            b = min(a + block_elemente, nel)
            auswahl = slice(a, b) if elemente is None else elemente[a:b]
            dofs = np.asarray(zuordnung[auswahl], dtype=np.int64)  # (B, 24)
            knoten = dofs // 3
            if (
                np.any(dofs % 3 != np.tile(richtung, 8))
                or np.any(knoten[:, 1::3] != knoten[:, 0::3])
                or np.any(knoten[:, 2::3] != knoten[:, 0::3])
            ):
                raise ValueError(
                    "Die Zuordnung der Freiheitsgrade hat nicht die Form 3·Knoten + Richtung "
                    "je Elementknoten."
                )
            kx, ky, kz = knoten % nnx, (knoten // nnx) % nny, knoten // (nnx * nny)
            for koord in (kx, ky, kz):
                if np.any(koord.max(axis=1) - koord.min(axis=1) > 1):
                    raise ValueError(
                        "Die Zuordnung der Freiheitsgrade verbindet Knoten, die nicht "
                        "benachbart sind; sie passt nicht zum Gitter."
                    )
            code = (
                (kx[:, None, :] - kx[:, :, None] + 1)
                + 3 * (ky[:, None, :] - ky[:, :, None] + 1)
                + 9 * (kz[:, None, :] - kz[:, :, None] + 1)
            )  # (B, 24, 24): Zeile, Spalte
            platz = (
                indptr[dofs][:, :, None]
                + 3 * rang[knoten[:, :, None], code].astype(np.int64)
                + (dofs % 3)[:, None, :]
            )
            if istlager is not None:
                assert bcadd is not None
                platz[istlager[dofs][:, :, None] | istlager[dofs][:, None, :]] = bcadd[0]
            datamap[a * 576 : b * 576] = platz.ravel()
        return datamap

    return Nichtnullmuster(
        indices=indices,
        indptr=indptr,
        datamap_quelle=baue_datamap() if datamap_sofort else baue_datamap,
        bcadd=bcadd,
        elemente=elemente,
        tote_dofs=tote,
    )


class _SpaetesMuster:
    """Haelt das Nichtnullmuster oder seine Bauvorschrift; einmal gebaut, danach gemerkt."""

    def __init__(self, bauen: Callable[[], Nichtnullmuster]) -> None:
        self._bauen: Callable[[], Nichtnullmuster] | None = bauen
        self._wert: Nichtnullmuster | None = None

    @property
    def gebaut(self) -> bool:
        return self._wert is not None

    @property
    def wert(self) -> Nichtnullmuster:
        if self._wert is None:
            assert self._bauen is not None
            self._wert = self._bauen()
            self._bauen = None  # gibt die Verweise der Bauvorschrift frei
        return self._wert


class Zusammenbauer:
    """K = Summe s_e K_e als CSR-Matrix, Muster einmal, je Aufruf nur die Werte.

    Gleiches Ergebnis wie pyMOTOs `AssembleGeneral(domain, ke, bc=...,
    reuse_sparsity=True)` -- bitgleich, siehe Modulkopf. Mit Lagern sind Zeile
    und Spalte der gesperrten Freiheitsgrade null und die Diagonale trägt den
    größten Eintrag der Elementmatrix (pyMOTOs Vorgabe für `bcdiagval`).

    Args:
        abmessungen: Elementzahlen (nelx, nely, nelz).
        dofzuordnung: Die 24 Freiheitsgrade je Element, Form (nel, 24).
        elementmatrix: K_e,0, Form (24, 24).
        gesperrte_dofs: Streng aufsteigende, nicht leere Lagerliste, oder None.
        aktiv: Maske der Elemente im FE-System, oder None für alle (Schritt 6 der Herleitung).
            Leere Elemente tragen nichts bei; tote Freiheitsgrade stehen wie Lager.
        datamap_sofort: False baut die Platzabbildung `datamap` erst beim ersten Aufruf des
            Zusammenbauers (siehe `Nichtnullmuster`).
        muster_sofort: False baut das ganze Nichtnullmuster erst beim ersten Zugriff auf `muster`
            (10.12.2026). Der matrixfreie Weg braucht es nie; Kopien aus `mit_elementmatrix`
            teilen es auch dann, wenn es erst nach dem Kopieren entsteht. Fehler in den Eingaben
            des Musters zeigen sich dann erst dort.
    """

    def __init__(
        self,
        abmessungen: tuple[int, int, int],
        dofzuordnung: np.ndarray,
        elementmatrix: np.ndarray,
        gesperrte_dofs: np.ndarray | None,
        aktiv: np.ndarray | None = None,
        datamap_sofort: bool = True,
        muster_sofort: bool = True,
    ) -> None:
        ke = np.asarray(elementmatrix, dtype=np.float64)
        if ke.shape != (24, 24):
            raise ValueError(
                f"Die Elementmatrix muss die Form (24, 24) haben, angegeben ist {ke.shape}."
            )
        nelx, nely, nelz = (int(a) for a in abmessungen)
        self.nel = nelx * nely * nelz
        self.ndof = 3 * (nelx + 1) * (nely + 1) * (nelz + 1)
        self._muster = _SpaetesMuster(
            lambda: nichtnullmuster(
                abmessungen,
                dofzuordnung,
                gesperrte_dofs,
                aktiv=aktiv,
                datamap_sofort=datamap_sofort,
            )
        )
        if muster_sofort:
            _ = self._muster.wert
        self._ke_flach = ke.ravel()

    @property
    def muster(self) -> Nichtnullmuster:
        """Das Nichtnullmuster; bei `muster_sofort=False` beim ersten Zugriff gebaut (geteilt)."""
        return self._muster.wert

    @property
    def muster_gebaut(self) -> bool:
        """Ob das Nichtnullmuster schon vorliegt."""
        return self._muster.gebaut

    @property
    def bcdiagval(self) -> float | None:
        """Der Diagonalwert gesperrter Freiheitsgrade (groesster Eintrag von K_e), oder None."""
        return None if self.muster.bcadd is None else float(np.max(self._ke_flach))

    def mit_elementmatrix(self, elementmatrix: np.ndarray) -> Zusammenbauer:
        """Derselbe Zusammenbau mit anderer Elementmatrix; das Muster wird **geteilt**.

        Das Nichtnullmuster haengt nur an Gitter und Lagern. Ein anderer Werkstoff aendert nur die
        Werte (Durchsicht 17.11.2026, F2: Das Muster kostete bei 1 mm 7,4 s je Operator).

        Raises:
            ValueError: bei einer Elementmatrix, die nicht (24, 24) ist.
        """
        ke = np.asarray(elementmatrix, dtype=np.float64)
        if ke.shape != (24, 24):
            raise ValueError(
                f"Die Elementmatrix muss die Form (24, 24) haben, angegeben ist {ke.shape}."
            )
        neu = copy.copy(self)  # teilt `_muster`, auch wenn es noch nicht gebaut ist
        neu._ke_flach = ke.ravel()
        return neu

    def __call__(self, skalierung: np.ndarray) -> sp.csr_matrix:
        """Die Matrix zur Skalierung je Element, Form (nel,)."""
        s = np.asarray(skalierung, dtype=np.float64)
        if s.shape != (self.nel,):
            raise ValueError(
                f"Die Skalierung muss die Form ({self.nel},) haben, angegeben ist {s.shape}."
            )
        # Rechenart wie pyMOTO 2.0.1 (`AssembleGeneral.__call__`): Elementeintraege, dann
        # `np.add.at` -- so stimmt jede Summe bitweise. **Blockweise** (Testliste S1, 17.11.2026):
        # Alle `nel * 576` Eintraege auf einmal waren bei 318.087 Elementen 1,47 GB Zwischenfeld.
        # Die Bloecke gehen in Elementreihenfolge ein, jede Summe im Datenfeld bekommt ihre
        # Beitraege also in derselben Folge wie vorher: bitgleich.
        if ZUSAMMENBAU_BLOCK < 1:
            raise ValueError(
                f"Der Block des Zusammenbaus muss mindestens ein Element haben, angegeben sind "
                f"{ZUSAMMENBAU_BLOCK}."
            )
        daten = np.zeros(self.muster.indices.size, dtype=np.float64)
        eintraege = self._ke_flach.size
        elemente = self.muster.elemente
        if elemente is not None:
            s = s[elemente]  # nur die aktiven Elemente, in ihrer Reihenfolge
        anzahl = s.size
        for anfang in range(0, anzahl, ZUSAMMENBAU_BLOCK):
            ende = min(anfang + ZUSAMMENBAU_BLOCK, anzahl)
            werte = (self._ke_flach[None, :] * s[anfang:ende, None]).ravel()
            np.add.at(daten, self.muster.datamap[anfang * eintraege : ende * eintraege], werte)
        if self.muster.bcadd is not None:
            daten[self.muster.bcadd] = np.max(self._ke_flach)
        return sp.csr_matrix(
            (daten, self.muster.indices, self.muster.indptr), shape=(self.ndof, self.ndof)
        )
