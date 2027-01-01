# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wo das Bauteil zuerst bricht, für die Ansicht „Bruchgefahr“ (Nutzer, 01.01.2027).

Die Ansicht „Spannung optimiert“ zeigt von Mises und kennt die Schichten nicht. Hier steht die
Auslastung des Nachweises je Netzknoten (`strength/versagen.py`: Zug, Druck und Schub quer zur
Schicht und in ihr, mit Sicherheitsfaktor), Hüllkurve über die Lastfälle. Grenze ist 1.

**Dieselbe Zahl wie im Bericht.** Die schwächste Stelle ist der Randknoten, aus dem die Auslastung
des Nachweises kommt. Um Lager und Lasten wird wie dort nicht bewertet; diese Flächen bleiben grau.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from voxwerk.strength.verformungsbild import verschiebung_auf_punkte
from voxwerk.strength.versagen import MODEN, VON_MISES

BRUCHTEXTE: dict[str, str] = {
    "zug_quer": "Zug quer zu den Schichten (Z)",
    "druck_quer": "Druck quer zu den Schichten (Z)",
    "schub": "Schub zwischen den Schichten (XZ, YZ)",
    "zug_eben": "Zug in der Schichtebene (XY)",
    "druck_eben": "Druck in der Schichtebene (XY)",
    VON_MISES: "Vergleichsspannung nach von Mises",
}
"""Die Beanspruchung an der schwächsten Stelle, je Mode aus `versagen.MODEN`."""


@dataclass(frozen=True)
class Bruchgefahr:
    """Auslastung am Tetraedernetz des Nachweises und die schwächste Stelle (Druckkoordinaten)."""

    knoten: np.ndarray
    tetraeder: np.ndarray
    auslastung: np.ndarray
    """Je Knoten, größter Wert über die Lastfälle, mit Sicherheitsfaktor; Grenze 1."""
    bewertet: np.ndarray
    """Je Knoten: Ob er zählt. Nahe Lagern und Lasten nicht."""
    ort_mm: tuple[float, float, float]
    hoechste: float
    mode: str
    lastfall: str
    """Name des Lastfalls an der schwächsten Stelle; leer, wenn es nur einen gibt."""
    sicherheitsfaktor: float

    @property
    def sicherheit(self) -> float:
        """Der rechnerische Sicherheitsfaktor: das Vielfache der Last bis zur Festigkeit."""
        return float("inf") if self.hoechste <= 0.0 else self.sicherheitsfaktor / self.hoechste


def ergaenze(
    feld: dict,
    je_knoten: np.ndarray,
    zaehlt: np.ndarray,
    moden: np.ndarray,
    lastfall: str,
) -> None:
    """Nimmt einen Lastfall in das Feld auf.

    Args:
        feld: Bekommt `auslastung` und für die schwächste Stelle `stelle`, `hoechste`, `mode`
            und `lastfall`.
        je_knoten: Die Auslastung je Knoten.
        zaehlt: Je Knoten, ob er in die Auslastung des Nachweises eingeht (bewerteter Rand).
        moden: ``(Knoten, Moden)`` aus `versagen.versagensmoden`.
        lastfall: Name des Lastfalls.
    """
    alt = feld.get("auslastung")
    feld["auslastung"] = je_knoten if alt is None else np.maximum(alt, je_knoten)
    stelle = int(np.argmax(np.where(zaehlt, je_knoten, -1.0)))
    if je_knoten[stelle] > feld.get("hoechste", -1.0):
        namen = MODEN if moden.shape[1] == len(MODEN) else (VON_MISES,)
        feld.update(
            stelle=stelle,
            hoechste=float(je_knoten[stelle]),
            mode=namen[int(np.argmax(moden[stelle]))],
            lastfall=lastfall,
        )


def schreibe_bruchgefahr(datei: Path | str, b: Bruchgefahr) -> None:
    """Legt das Feld ab.

    Raises:
        ValueError: wenn nicht je Knoten ein Wert da ist.
    """
    if not len(b.knoten) == len(b.auslastung) == len(b.bewertet):
        raise ValueError("Die Bruchgefahr braucht je Knoten einen Wert.")
    np.savez_compressed(
        datei,
        knoten=np.asarray(b.knoten, dtype=np.float32),
        tetraeder=np.asarray(b.tetraeder, dtype=np.int32),
        auslastung=np.asarray(b.auslastung, dtype=np.float32),
        bewertet=np.asarray(b.bewertet, dtype=bool),
        ort_mm=np.asarray(b.ort_mm, dtype=np.float64),
        hoechste=np.float64(b.hoechste),
        mode=np.str_(b.mode),
        lastfall=np.str_(b.lastfall),
        sicherheitsfaktor=np.float64(b.sicherheitsfaktor),
    )


def lies_bruchgefahr(datei: Path | str) -> Bruchgefahr:
    """Liest `schreibe_bruchgefahr` zurück.

    Raises:
        ValueError: wenn die Datei fehlt oder nicht lesbar ist.
    """
    import zipfile

    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Datei der Bruchgefahr '{pfad}' gibt es nicht.")
    try:
        with np.load(pfad) as d:
            x, y, z = (float(w) for w in d["ort_mm"])
            return Bruchgefahr(
                knoten=np.asarray(d["knoten"], dtype=np.float64),
                tetraeder=np.asarray(d["tetraeder"], dtype=np.int64),
                auslastung=np.asarray(d["auslastung"], dtype=np.float64),
                bewertet=np.asarray(d["bewertet"], dtype=bool),
                ort_mm=(x, y, z),
                hoechste=float(d["hoechste"]),
                mode=str(d["mode"]),
                lastfall=str(d["lastfall"]),
                sicherheitsfaktor=float(d["sicherheitsfaktor"]),
            )
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as fehler:
        raise ValueError(
            f"Die Datei der Bruchgefahr '{pfad}' ist nicht lesbar: {fehler}"
        ) from fehler


def auslastung_auf_punkte(punkte: np.ndarray, b: Bruchgefahr) -> np.ndarray:
    """Die Auslastung an Punkten der Haut; NaN, wo überwiegend nicht bewertet wird.

    Linear im Tetraeder, gemittelt nur über bewertete Ecken: Die Spitzen an Lagern und Lasten
    färben die Nachbarn sonst mit.
    """
    zaehlt = b.bewertet.astype(np.float64)
    spalten = np.column_stack([zaehlt * b.auslastung, zaehlt])
    summe, anteil = verschiebung_auf_punkte(punkte, b.knoten, b.tetraeder, spalten).T
    return np.where(anteil >= 0.5, summe / np.maximum(anteil, 0.5), np.nan)
