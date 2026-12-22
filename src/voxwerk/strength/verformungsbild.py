# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Verformung des Nachweises für die Ansicht „Verformung“.

Der Nachweis am Netz (`validation/am_netz.py`) gibt die Verschiebung an den Ecken seines
Tetraedernetzes je Lastfall heraus. Hier wird sie abgelegt und auf die Punkte des feinen
Ergebnisnetzes übertragen, das die Ansicht zeigt.

**Übertragung.** Je Punkt linear im Tetraeder (baryzentrisch), also ohne die Glättung, die bei der
Spannung nötig ist: Die Verschiebung ist stetig. Liegt ein Punkt knapp außerhalb (die Haut des
Netzes weicht um Hundertstel Millimeter ab), gilt der nächste Wert am Rand.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ANTEIL_DIAGONALE = 0.05
"""Automatische Überhöhung: Die größte Verformung erscheint als dieser Anteil der Diagonale des
Bauteils. [A] gewählt: gut sichtbar, ohne die Form zu entstellen."""

NAECHSTE_TETRAEDER = 12
"""Unter so vielen nächsten Tetraedermitten wird das Tetraeder gesucht, in dem ein Punkt liegt."""


@dataclass(frozen=True)
class Verformungsfeld:
    """Verschiebungen je Lastfall an den Ecken des Tetraedernetzes (Druckkoordinaten, mm)."""

    knoten: np.ndarray
    tetraeder: np.ndarray
    lastfaelle: tuple[str, ...]
    verschiebung: np.ndarray
    """``(Lastfälle, Knoten, 3)``."""
    groesste_mm: tuple[float, ...]
    """Der Höchstwert je Lastfall, wie er im Bericht steht (auch über die Kantenmitten)."""


def schreibe_verformung(
    datei: Path | str,
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    lastfaelle: Sequence[str],
    verschiebung: np.ndarray,
    groesste_mm: Sequence[float],
) -> None:
    """Legt das Feld ab.

    Raises:
        ValueError: wenn die Zahl der Lastfälle oder Knoten nicht zusammenpasst.
    """
    u = np.asarray(verschiebung)
    if u.shape != (len(lastfaelle), len(knoten), 3) or len(groesste_mm) != len(lastfaelle):
        raise ValueError(
            "Die Verformung braucht je Lastfall und Knoten drei Werte und je Lastfall einen "
            "Höchstwert."
        )
    np.savez_compressed(
        datei,
        knoten=np.asarray(knoten, dtype=np.float32),
        tetraeder=np.asarray(tetraeder, dtype=np.int32),
        lastfaelle=np.asarray(list(lastfaelle), dtype=np.str_),
        verschiebung=u.astype(np.float32),
        groesste_mm=np.asarray(groesste_mm, dtype=np.float64),
    )


def lies_verformung(datei: Path | str) -> Verformungsfeld:
    """Liest `schreibe_verformung` zurück.

    Raises:
        ValueError: wenn die Datei fehlt oder nicht lesbar ist.
    """
    import zipfile

    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Datei der Verformung '{pfad}' gibt es nicht.")
    try:
        with np.load(pfad) as d:
            return Verformungsfeld(
                knoten=np.asarray(d["knoten"], dtype=np.float64),
                tetraeder=np.asarray(d["tetraeder"], dtype=np.int64),
                lastfaelle=tuple(str(n) for n in d["lastfaelle"]),
                verschiebung=np.asarray(d["verschiebung"], dtype=np.float64),
                groesste_mm=tuple(float(w) for w in d["groesste_mm"]),
            )
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as fehler:
        raise ValueError(
            f"Die Datei der Verformung '{pfad}' ist nicht lesbar: {fehler}"
        ) from fehler


def verschiebung_auf_punkte(
    punkte: np.ndarray, knoten: np.ndarray, tetraeder: np.ndarray, verschiebung: np.ndarray
) -> np.ndarray:
    """Die Verschiebung an beliebigen Punkten der Haut, ``(n, 3)``."""
    from scipy.spatial import cKDTree

    p = np.asarray(punkte, dtype=np.float64).reshape(-1, 3)
    ecken = np.asarray(knoten, dtype=np.float64)[tetraeder]
    baum = cKDTree(ecken.mean(axis=1))
    k = min(NAECHSTE_TETRAEDER, len(ecken))
    _, kandidaten = baum.query(p, k=k)
    kandidaten = np.asarray(kandidaten).reshape(len(p), k)
    kanten = np.swapaxes(ecken[:, 1:] - ecken[:, :1], 1, 2)
    # Entartete Tetraeder haben keine Umkehrung; sie scheiden als Kandidat aus.
    gut = np.abs(np.linalg.det(kanten)) > 1e-12
    umkehr = np.zeros_like(kanten)
    umkehr[gut] = np.linalg.inv(kanten[gut])
    bestes = np.full(len(p), -np.inf)
    wahl = kandidaten[:, 0].copy()
    gewichte = np.full((len(p), 4), 0.25)
    for spalte in kandidaten.T:
        rest = np.einsum("nij,nj->ni", umkehr[spalte], p - ecken[spalte, 0])
        lambdas = np.column_stack([1.0 - rest.sum(axis=1), rest])
        kleinstes = np.where(gut[spalte], lambdas.min(axis=1), -np.inf)
        besser = kleinstes > bestes
        bestes[besser] = kleinstes[besser]
        wahl[besser] = spalte[besser]
        gewichte[besser] = lambdas[besser]
    gewichte = np.clip(gewichte, 0.0, None)
    gewichte /= gewichte.sum(axis=1, keepdims=True)
    werte = np.asarray(verschiebung, dtype=np.float64)[np.asarray(tetraeder)[wahl]]
    return np.einsum("ni,nij->nj", gewichte, werte)


def automatische_ueberhoehung(knoten: np.ndarray, groesste_mm: float) -> float:
    """Der Faktor, mit dem die größte Verformung `ANTEIL_DIAGONALE` der Diagonale wird."""
    if groesste_mm <= 0.0:
        return 1.0
    diagonale = float(np.linalg.norm(np.ptp(np.asarray(knoten), axis=0)))
    return ANTEIL_DIAGONALE * diagonale / groesste_mm
