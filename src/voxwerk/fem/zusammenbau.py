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
Freiheitsgrad 3·n + r (Konvention, `CLAUDE.md`). Zwei Knoten teilen genau dann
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

## Speicher

Bleibend: `datamap` nel·576·8 Byte, `indices` nnz·8 Byte (etwa 81 je
Freiheitsgrad), `indptr`. Vorübergehend je Block einige Felder (Block, 24, 24)
in int64; die Blockgrößen stehen unten.
"""

from __future__ import annotations

import copy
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
            Reihenfolge (Element, lokale Zeile, lokale Spalte).
        bcadd: Platz der Diagonale je gesperrtem Freiheitsgrad, oder None
            ohne Lager.
    """

    indices: np.ndarray
    indptr: np.ndarray
    datamap: np.ndarray
    bcadd: np.ndarray | None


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


def _nachbarschaft(nnx: int, nny: int, nnz: int) -> tuple[np.ndarray, np.ndarray]:
    """`gueltig` (nknoten, 27) und `rang` (nknoten, 27, int8), Schritt 2 der Herleitung."""
    nknoten = nnx * nny * nnz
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
"""So viele Elemente gehen auf einmal in den Zusammenbau (Zwischenfeld 38 MB; gemessen bei 1 mm: Spitze 2.003 -> 673 MB, Zeit +3 %)."""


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


def nichtnullmuster(
    abmessungen: tuple[int, int, int],
    dofzuordnung: np.ndarray,
    gesperrte_dofs: np.ndarray | None,
    *,
    block_elemente: int = BLOCK_ELEMENTE,
    block_knoten: int = BLOCK_KNOTEN,
) -> Nichtnullmuster:
    """Baut das Muster nach der Herleitung im Modulkopf.

    Args:
        abmessungen: Elementzahlen (nelx, nely, nelz).
        dofzuordnung: Die 24 Freiheitsgrade je Element, Form (nel, 24), in der
            lokalen Hexaederreihenfolge (identisch zu pyMOTO).
        gesperrte_dofs: Streng aufsteigende, nicht leere Lagerliste, oder None
            für den Zusammenbau ohne Lager.
        block_elemente: Elemente je Block beim Aufbau von `datamap`.
        block_knoten: Knoten je Block beim Aufbau von `indices`.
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

    gueltig, rang = _nachbarschaft(nnx, nny, nnz)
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

    # Schritt 5, erster Teil: Diagonalplaetze der Lager.
    bcadd = None
    istlager = None
    if lager is not None:
        bcadd = indptr[lager] + 3 * rang[lager // 3, _SELBST].astype(np.int64) + lager % 3
        istlager = np.zeros(ndof, dtype=bool)
        istlager[lager] = True

    # Schritt 4: Platz je Elementeintrag.
    nel = zuordnung.shape[0]
    datamap = np.empty(nel * 576, dtype=indexdtype)
    for a in range(0, nel, block_elemente):
        b = min(a + block_elemente, nel)
        dofs = np.asarray(zuordnung[a:b], dtype=np.int64)  # (B, 24)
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
    return Nichtnullmuster(indices=indices, indptr=indptr, datamap=datamap, bcadd=bcadd)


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
    """

    def __init__(
        self,
        abmessungen: tuple[int, int, int],
        dofzuordnung: np.ndarray,
        elementmatrix: np.ndarray,
        gesperrte_dofs: np.ndarray | None,
    ) -> None:
        ke = np.asarray(elementmatrix, dtype=np.float64)
        if ke.shape != (24, 24):
            raise ValueError(
                f"Die Elementmatrix muss die Form (24, 24) haben, angegeben ist {ke.shape}."
            )
        nelx, nely, nelz = (int(a) for a in abmessungen)
        self.nel = nelx * nely * nelz
        self.ndof = 3 * (nelx + 1) * (nely + 1) * (nelz + 1)
        self.muster = nichtnullmuster(abmessungen, dofzuordnung, gesperrte_dofs)
        self._ke_flach = ke.ravel()
        self.bcdiagval = None if self.muster.bcadd is None else np.max(ke)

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
        neu = copy.copy(self)
        neu._ke_flach = ke.ravel()
        neu.bcdiagval = None if self.muster.bcadd is None else np.max(ke)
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
        for anfang in range(0, self.nel, ZUSAMMENBAU_BLOCK):
            ende = min(anfang + ZUSAMMENBAU_BLOCK, self.nel)
            werte = (self._ke_flach[None, :] * s[anfang:ende, None]).ravel()
            np.add.at(daten, self.muster.datamap[anfang * eintraege : ende * eintraege], werte)
        if self.muster.bcadd is not None:
            daten[self.muster.bcadd] = self.bcdiagval
        return sp.csr_matrix(
            (daten, self.muster.indices, self.muster.indptr), shape=(self.ndof, self.ndof)
        )
