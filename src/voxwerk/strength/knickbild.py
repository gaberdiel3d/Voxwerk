# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Knickformen des Nachweises für die Ansicht „Knicken“.

Je Lastfall Faktor und Form am Tetraedernetz (`validation/knicken.py`). Die Form hat keine Größe:
Ihr größter Ausschlag ist 1; über „über 100“ ist sie null.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Knickfeld:
    """Knickformen an den Ecken des Tetraedernetzes (Druckkoordinaten)."""

    knoten: np.ndarray
    tetraeder: np.ndarray
    lastfaelle: tuple[str, ...]
    faktoren: tuple[float | None, ...]
    """None: über `validation.knicken.FAKTOR_OFFEN`."""
    formen: np.ndarray
    """``(Lastfälle, Knoten, 3)``, größter Ausschlag 1 oder alles null."""


def schreibe_knickformen(
    datei: Path | str,
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    lastfaelle: Sequence[str],
    faktoren: Sequence[float | None],
    formen: np.ndarray,
) -> None:
    """Legt das Feld ab.

    Raises:
        ValueError: wenn die Zahl der Lastfälle oder Knoten nicht zusammenpasst.
    """
    form = np.asarray(formen)
    if len(faktoren) != len(lastfaelle) or form.shape != (len(lastfaelle), len(knoten), 3):
        raise ValueError(
            "Die Knickformen brauchen je Lastfall einen Faktor und je Knoten drei Werte."
        )
    np.savez_compressed(
        datei,
        knoten=np.asarray(knoten, dtype=np.float32),
        tetraeder=np.asarray(tetraeder, dtype=np.int32),
        lastfaelle=np.asarray(lastfaelle, dtype=np.str_),
        faktoren=np.asarray([np.nan if f is None else f for f in faktoren], dtype=np.float64),
        formen=form.astype(np.float32),
    )


def lies_knickformen(datei: Path | str) -> Knickfeld:
    """Liest `schreibe_knickformen` zurück.

    Raises:
        ValueError: wenn die Datei fehlt oder nicht lesbar ist.
    """
    import zipfile

    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Datei der Knickformen '{pfad}' gibt es nicht.")
    try:
        with np.load(pfad) as d:
            return Knickfeld(
                knoten=np.asarray(d["knoten"], dtype=np.float64),
                tetraeder=np.asarray(d["tetraeder"], dtype=np.int64),
                lastfaelle=tuple(str(n) for n in d["lastfaelle"]),
                faktoren=tuple(None if np.isnan(f) else float(f) for f in d["faktoren"]),
                formen=np.asarray(d["formen"], dtype=np.float64),
            )
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as fehler:
        raise ValueError(
            f"Die Datei der Knickformen '{pfad}' ist nicht lesbar: {fehler}"
        ) from fehler
