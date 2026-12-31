# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Schwingungen des Nachweises für die Ansicht „Resonanzfrequenzen“.

Abgelegt werden Frequenz, Massenanteile und Form je Schwingung am Tetraedernetz des Nachweises
(`validation/resonanz.py`). Die Form hat keine Größe: Ihr größter Ausschlag ist 1.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from voxwerk.core.frequenz import Frequenzbereich

DAEMPFUNG = 0.02
"""Angenommene Dämpfung je Schwingung (Anteil der kritischen) [A]; sie steht in keinem Datenblatt.
Sie bestimmt nur die Höhe der Spitzen im Diagramm, nicht ihre Lage."""


def verstaerkung(
    anregung_Hz: np.ndarray,
    frequenzen_Hz: Sequence[float] | np.ndarray,
    massenanteile: np.ndarray,
    daempfung: float = DAEMPFUNG,
) -> np.ndarray:
    """Kraft an den Lagern beim Rütteln, bezogen auf ein starres Bauteil; ``(Anregungen, 3)``.

    Rütteln die Lager in Richtung d mit der Frequenz f, ist die Kraft geteilt durch Masse mal
    Beschleunigung

        | Σ a_id (1 + 2iζr) / (1 − r² + 2iζr) + (1 − Σ a_id) |   mit   r = f / f_i,

    a_id ist der Massenanteil der Schwingung i. Der Rest der Masse gehört zu höheren, nicht
    gerechneten Schwingungen und geht starr mit.
    """
    anteile = np.asarray(massenanteile, dtype=np.float64)
    r = np.asarray(anregung_Hz, dtype=np.float64)[:, None] / np.asarray(frequenzen_Hz)[None, :]
    d = 2j * daempfung * r
    return np.abs((1.0 + d) / (1.0 - r**2 + d) @ anteile + 1.0 - anteile.sum(axis=0))


@dataclass(frozen=True)
class Schwingungsfeld:
    """Schwingungen an den Ecken des Tetraedernetzes (Druckkoordinaten)."""

    knoten: np.ndarray
    tetraeder: np.ndarray
    frequenzen_Hz: tuple[float, ...]
    massenanteile: np.ndarray
    """``(Schwingungen, 3)``: Anteil der Gesamtmasse in x, y, z (CAD), 0 bis 1."""
    formen: np.ndarray
    """``(Schwingungen, Knoten, 3)``, größter Ausschlag 1."""
    bereiche: tuple[Frequenzbereich, ...] = ()
    """Die Bereiche, die in diesem Lauf frei bleiben sollten."""


def schreibe_schwingungen(
    datei: Path | str,
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    frequenzen_Hz: Sequence[float],
    massenanteile: np.ndarray,
    formen: np.ndarray,
    bereiche: Sequence[Frequenzbereich] = (),
) -> None:
    """Legt das Feld ab.

    Raises:
        ValueError: wenn die Zahl der Schwingungen oder Knoten nicht zusammenpasst.
    """
    n = len(frequenzen_Hz)
    form = np.asarray(formen)
    anteile = np.asarray(massenanteile, dtype=np.float64)
    if form.shape != (n, len(knoten), 3) or anteile.shape != (n, 3):
        raise ValueError(
            "Die Schwingungen brauchen je Frequenz drei Massenanteile und je Knoten drei Werte."
        )
    np.savez_compressed(
        datei,
        knoten=np.asarray(knoten, dtype=np.float32),
        tetraeder=np.asarray(tetraeder, dtype=np.int32),
        frequenzen_Hz=np.asarray(frequenzen_Hz, dtype=np.float64),
        massenanteile=anteile,
        formen=form.astype(np.float32),
        bereichsnamen=np.asarray([b.name for b in bereiche], dtype=np.str_),
        bereiche_Hz=np.asarray([(b.von_Hz, b.bis_Hz) for b in bereiche]).reshape(-1, 2),
    )


def lies_schwingungen(datei: Path | str) -> Schwingungsfeld:
    """Liest `schreibe_schwingungen` zurück.

    Raises:
        ValueError: wenn die Datei fehlt oder nicht lesbar ist.
    """
    import zipfile

    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Datei der Resonanzfrequenzen '{pfad}' gibt es nicht.")
    try:
        with np.load(pfad) as d:
            # Läufe vor dem 31.12.2026 haben keine Bereiche.
            bereiche = (
                tuple(
                    Frequenzbereich(str(name), float(von), float(bis))
                    for name, (von, bis) in zip(d["bereichsnamen"], d["bereiche_Hz"], strict=True)
                )
                if "bereiche_Hz" in d
                else ()
            )
            return Schwingungsfeld(
                knoten=np.asarray(d["knoten"], dtype=np.float64),
                tetraeder=np.asarray(d["tetraeder"], dtype=np.int64),
                frequenzen_Hz=tuple(float(f) for f in d["frequenzen_Hz"]),
                massenanteile=np.asarray(d["massenanteile"], dtype=np.float64),
                formen=np.asarray(d["formen"], dtype=np.float64),
                bereiche=bereiche,
            )
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as fehler:
        raise ValueError(
            f"Die Datei der Resonanzfrequenzen '{pfad}' ist nicht lesbar: {fehler}"
        ) from fehler
