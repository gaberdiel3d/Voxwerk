# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Spannungsbild am Tetraedernetz: Werte des Nachweises auf Punkte des feinen Ergebnisnetzes.

Nutzerwunsch (09.11.2026): die Spannungsansicht genauer, am Tetraedernetz. Der Nachweis am Netz
(`validation/am_netz.py`) rechnet das geglättete, geschnittene Bauteil mit quadratischen
Tetraedern (fTetWild, nicht mit dem Voxelmodell). Seine von-Mises-Werte je Tetraeder werden hier
abgelegt und auf die Punkte des Ergebnisnetzes übertragen, das die Ansicht zeigt: Das
Tetraedernetz hat die Nachweiskante (zwei Millimeter und mehr), das Ergebnisnetz die feine
Oberfläche mit runden Löchern.

**Übertragung.** Je Punkt der inverse-Abstands-gewichtete Mittelwert der `k` nächsten
Tetraedermitten. Das ist eine Glättung über etwa eine Tetraederkante, kein Wert an einer Kante
oder Ecke; Spitzen an scharfen Ecken sind damit gedämpft. [A] `k` = 4 ist gewählt, nicht gemessen.

**Wie bei der Voxelansicht:** von Mises zum Ansehen, Hüllkurve über die Lastfälle, eine Farbskala
für Original und optimiert. Das Material ist orthotrop; von Mises ist keine Festigkeitsaussage.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

NAECHSTE_TETRAEDER = 4
"""Wie viele Tetraedermitten je Punkt in den Mittelwert eingehen. [A] gewählt."""

SEITEN = ("original", "optimiert")

SKALA_QUANTIL = 0.999
"""Die Farbskala reicht bis zu diesem Anteil des Volumens (nicht bis zur Spitze). [A] gewählt, nicht
gemessen: An „Winkel test" lag der 99,9-%-Wert bei 2,3 MPa gegen eine Spitze von 4,8 MPa."""


def gewichtetes_quantil(werte: np.ndarray, gewichte: np.ndarray, quantil: float) -> float:
    """Der Wert, unter dem der Anteil `quantil` der Gewichte liegt (0 bei leerem Feld).

    Raises:
        ValueError: wenn das Quantil nicht in (0, 1] liegt.
    """
    if not 0.0 < quantil <= 1.0:
        raise ValueError(f"Das Quantil muss in (0, 1] liegen, angegeben ist {quantil}.")
    w = np.asarray(werte, dtype=np.float64).ravel()
    if w.size == 0:
        return 0.0
    g = np.asarray(gewichte, dtype=np.float64).ravel()
    ordnung = np.argsort(w)
    kumuliert = np.cumsum(g[ordnung]) / g.sum()
    stelle = min(int(np.searchsorted(kumuliert, quantil - 1e-12)), w.size - 1)
    return float(w[ordnung][stelle])


def werte_auf_punkte(
    punkte: np.ndarray,
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    werte_je_tetraeder: np.ndarray,
    k: int = NAECHSTE_TETRAEDER,
) -> np.ndarray:
    """Überträgt Tetraederwerte auf Punkte.

    Je Punkt das inverse-Abstands-gewichtete Mittel der `k` nächsten Tetraedermitten.

    Args:
        punkte: ``(n, 3)`` Punkte, an denen die Werte gebraucht werden (Knoten des Ergebnisnetzes).
        knoten: ``(m, 3)`` Ecken des Tetraedernetzes.
        tetraeder: ``(t, 4)`` Eckindizes.
        werte_je_tetraeder: ``(t,)`` ein Wert je Tetraeder.
        k: Anzahl der Nachbarn.

    Raises:
        ValueError: bei falscher Zahl von Werten oder nicht positivem `k`.
    """
    from scipy.spatial import cKDTree

    if k < 1:
        raise ValueError(f"Die Zahl der Nachbarn muss positiv sein, angegeben ist {k}.")
    t = np.asarray(tetraeder, dtype=np.int64)
    w = np.asarray(werte_je_tetraeder, dtype=np.float64).ravel()
    if w.size != len(t):
        raise ValueError(f"Es braucht einen Wert je Tetraeder ({len(t)}), angegeben sind {w.size}.")
    mitten = np.asarray(knoten, dtype=np.float64)[t].mean(axis=1)
    baum = cKDTree(mitten)
    k_eff = min(k, len(t))
    abstand, index = baum.query(np.asarray(punkte, dtype=np.float64).reshape(-1, 3), k=k_eff)
    if k_eff == 1:
        return w[np.asarray(index).reshape(-1)]
    gewicht = 1.0 / np.maximum(abstand, 1e-9)
    return (w[index] * gewicht).sum(axis=1) / gewicht.sum(axis=1)


@dataclass(frozen=True)
class Netzspannung:
    """Von-Mises-Werte je Tetraeder für Original und optimiertes Teil (eine Seite darf fehlen)."""

    _felder: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]

    def hat(self, seite: str) -> bool:
        return seite in self._felder

    def feld(self, seite: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """``(Knoten, Tetraeder, Werte)`` einer Seite.

        Raises:
            ValueError: bei unbekannter oder fehlender Seite.
        """
        if seite not in SEITEN:
            raise ValueError(f"Unbekannte Seite '{seite}'; möglich sind {', '.join(SEITEN)}.")
        if seite not in self._felder:
            raise ValueError(f"Für die Seite '{seite}' gibt es kein Spannungsfeld am Netz.")
        return self._felder[seite]

    @property
    def spitze(self) -> float:
        """Der größte Wert über alle Tetraeder und beide Seiten."""
        return float(max(float(f[2].max(initial=0.0)) for f in self._felder.values()))

    @property
    def skala_max(self) -> float:
        """Der Höchstwert (gleich `spitze`); die Farbskala nimmt `skala`."""
        return self.spitze

    @property
    def skala(self) -> float:
        """Obere Grenze der gemeinsamen Farbskala: das `SKALA_QUANTIL` des Volumens (größere Seite).

        Einzelne Spitzen an Kanten und Lasteinleitungen würden sonst die Skala so weit dehnen, dass
        der Rest des Teils blau bleibt; sie sättigen stattdessen in der Farbe (`spitze` nennt sie).
        """
        grenzen = []
        for knoten, tetraeder, werte in self._felder.values():
            ecken = knoten[tetraeder]
            volumen = np.abs(
                np.einsum(
                    "ij,ij->i",
                    np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0]),
                    ecken[:, 3] - ecken[:, 0],
                )
            )
            grenzen.append(gewichtetes_quantil(werte, volumen, SKALA_QUANTIL))
        return float(max(grenzen))


def schreibe_netzspannung(datei: Path | str, original, optimiert) -> None:
    """Legt die Felder ab. Jedes Feld ist ``(Knoten, Tetraeder, Werte)`` oder ``None``.

    Raises:
        ValueError: wenn beide fehlen.
    """
    if original is None and optimiert is None:
        raise ValueError("Es gibt nichts zu schreiben: weder Original noch optimiert hat Werte.")
    daten: dict[str, np.ndarray] = {}
    for seite, feld in (("original", original), ("optimiert", optimiert)):
        if feld is None:
            continue
        knoten, tetraeder, werte = feld
        daten[f"{seite}_knoten"] = np.asarray(knoten, dtype=np.float32)
        daten[f"{seite}_tetraeder"] = np.asarray(tetraeder, dtype=np.int32)
        daten[f"{seite}_werte"] = np.asarray(werte, dtype=np.float32)
    np.savez_compressed(datei, **daten)


def lies_netzspannung(datei: Path | str) -> Netzspannung:
    """Liest `schreibe_netzspannung` zurück.

    Raises:
        ValueError: wenn die Datei fehlt oder nicht lesbar ist.
    """
    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Spannungsdatei am Netz '{pfad}' gibt es nicht.")
    try:
        with np.load(pfad) as d:
            felder = {
                seite: (
                    np.asarray(d[f"{seite}_knoten"], dtype=np.float64),
                    np.asarray(d[f"{seite}_tetraeder"], dtype=np.int64),
                    np.asarray(d[f"{seite}_werte"], dtype=np.float64),
                )
                for seite in SEITEN
                if f"{seite}_werte" in d.files
            }
    except (OSError, KeyError, ValueError) as fehler:
        raise ValueError(
            f"Die Spannungsdatei am Netz '{pfad}' ist nicht lesbar: {fehler}"
        ) from fehler
    if not felder:
        raise ValueError(f"Die Spannungsdatei am Netz '{pfad}' enthält kein Feld.")
    return Netzspannung(felder)
