# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Voxelisierung: vom Netz zum Gitter mit Elementklassen.

Konzept, "Voxelisierung und Auswahlobjekte":

- "Das Gitter ist ein Quader um den Entwurfsraum mit Kantenlaenge h und
  Gitterebenen bei Vielfachen von h ab der Bettebene."
- "Klassifizieren: Ein Element gehoert zum Entwurfsraum, wenn mindestens die
  Haelfte seines Volumens im Koerper liegt (Startwert, gegen die exakten Werte
  von Quader und Zylinder geprueft [A])."
- "Das Voxelvolumen weicht vom CAD-Volumen ab; die Abweichung steht im Bericht."

Umgesetzt wird die Regel in zwei Schritten (siehe OP-6 in docs/befunde.md):

1. Ein **Mittelpunkttest** fuer alle Elemente. Billig, eine Strahlabfrage je
   Element.
2. Fuer die **Randelemente** -- nur dort koennen sich Mittelpunkttest und Regel
   unterscheiden -- der tatsaechliche Volumenanteil ueber Stuetzstellen.

Warum nicht nur Schritt 1: Bei gut aufgeloester Geometrie stimmen beide Wege
ueberein, bei grober nicht. Nachgemessen an einem Zylinder mit 3,3 mm Radius
bei 1 mm Voxelkante: 12 von 567 Elementen unterschiedlich, alle mit Fuellgrad
zwischen 0,37 und 0,44. Der Mittelpunkttest ueberschaetzt dort systematisch
(+15,1 % Volumenfehler statt +7,6 % nach der Regel).

Warum nicht nur Schritt 2: Fuer alle Elemente kostet das rund das 27-fache.
Beschraenkt auf den Rand bleibt davon ein Bruchteil, denn der Rand waechst nur
mit der Oberflaeche, nicht mit dem Volumen.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from voxwerk.core.problem import Gitter

# Stuetzstellen je Achse fuer `volumenanteil`. 3 ergibt 27 Punkte je Voxel.
STUETZSTELLEN_JE_ACHSE = 3


@dataclass(frozen=True)
class Voxelisierung:
    """Ergebnis der Voxelisierung: das Gitter und die Zugehoerigkeit je Element."""

    gitter: Gitter
    im_koerper: np.ndarray
    """Boolesche Maske (nel,): Element gehört zum Bauteil."""

    netzvolumen_mm3: float
    """Volumen des Eingabenetzes, zum Vergleich."""

    def __post_init__(self) -> None:
        maske = np.asarray(self.im_koerper)
        if maske.dtype != bool or maske.shape != (self.gitter.nel,):
            raise ValueError(
                f"Die Maske muss ein boolesches Feld der Form ({self.gitter.nel},) sein, "
                f"angegeben ist {maske.dtype} mit Form {maske.shape}."
            )
        if not np.any(maske):
            raise ValueError(
                "Kein einziges Voxel liegt im Bauteil. Prüfe die Voxelgröße -- sie ist "
                "vermutlich größer als das Bauteil."
            )
        kopie = np.array(maske, copy=True)
        kopie.flags.writeable = False
        object.__setattr__(self, "im_koerper", kopie)

    @property
    def voxelvolumen_mm3(self) -> float:
        """Volumen der belegten Voxel."""
        return int(np.count_nonzero(self.im_koerper)) * self.gitter.elementvolumen_mm3

    @property
    def volumenabweichung(self) -> float:
        """Relative Abweichung des Voxelvolumens vom Netzvolumen.

        Konzept: "Das Voxelvolumen weicht vom CAD-Volumen ab; die Abweichung
        steht im Bericht."
        """
        if self.netzvolumen_mm3 <= 0.0:
            return float("nan")
        return self.voxelvolumen_mm3 / self.netzvolumen_mm3 - 1.0


def baue_gitter(
    netz,
    voxelgroesse_mm: float,
    rand_voxel: int = 1,
    ebene_mm: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Gitter:
    """Legt das Gitter um ein Netz, mit Gitterebenen bei Vielfachen von h.

    Konzept: "Das Gitter ist ein Quader um den Entwurfsraum mit Kantenlaenge h
    und Gitterebenen bei Vielfachen von h ab der Bettebene."

    Das Netz muss bereits im Druckkoordinatensystem liegen, die Bettebene also
    bei z = 0. Dann liegen die Gitterebenen in z von selbst bei Vielfachen von h
    ab dem Bett.

    Args:
        netz: trimesh-Netz im Druckkoordinatensystem.
        voxelgroesse_mm: Kantenlaenge h.
        rand_voxel: Zusaetzliche Lagen ringsum. Eine Lage ist die Vorgabe,
            damit die Nachbearbeitung spaeter ein Polster hat (Konzept,
            "Typische Fehler": "Netz ohne Polster am Rand").
        ebene_mm: Je Achse eine Stelle, durch die eine Gitterebene geht. Null ist die Bettebene;
            die Voxelisierung in einer anderen Lage legt hier die Bettebene des Ziels fest.
    """
    if not math.isfinite(voxelgroesse_mm) or voxelgroesse_mm <= 0.0:
        raise ValueError(f"Die Voxelgröße muss positiv sein, angegeben ist {voxelgroesse_mm}.")
    if rand_voxel < 0:
        raise ValueError(f"Die Randlagen dürfen nicht negativ sein, angegeben ist {rand_voxel}.")

    h = float(voxelgroesse_mm)
    unten = np.asarray(netz.bounds[0], dtype=np.float64)
    oben = np.asarray(netz.bounds[1], dtype=np.float64)
    if not np.all(np.isfinite(unten)) or not np.all(np.isfinite(oben)):
        raise ValueError("Das Netz hat keine endlichen Abmessungen.")

    # Auf Vielfache von h ausrichten, dann die Randlagen dazu.
    bezug = np.asarray(ebene_mm, dtype=np.float64)
    start = np.floor((unten - bezug) / h).astype(int) - rand_voxel
    ende = np.ceil((oben - bezug) / h).astype(int) + rand_voxel
    anzahl = np.maximum(ende - start, 1)

    groesse_mm = anzahl * h
    if float(np.prod(groesse_mm)) / h**3 > 5e7:
        raise ValueError(
            f"Das Gitter hätte {int(np.prod(anzahl)):,} Elemente. Das sprengt den "
            "Arbeitsspeicher -- wähle eine größere Voxelgröße. (Gemessen in Spike A: "
            "bei 153.600 Elementen sind bereits 7,5 GB belegt.)"
        )

    return Gitter(
        nelx=int(anzahl[0]),
        nely=int(anzahl[1]),
        nelz=int(anzahl[2]),
        h_mm=h,
        ursprung_mm=tuple(float(w) for w in bezug + start * h),
    )


# Speicherbudget fuer einen Block der Punkt-in-Koerper-Abfrage. trimesh legt
# dafuer intern je Strahl-Dreieck-Paar ein (2, 3)-Feld aus float64 ab.
PAARBUDGET_BYTE = 256 * 1024 * 1024
BYTE_JE_PAAR = 2 * 3 * 8


def blockgroesse(netz) -> int:
    """Wie viele Punkte die Punkt-in-Koerper-Abfrage auf einmal nehmen darf.

    Die Zahl folgt aus dem Dreiecksnetz, nicht aus einer Faustregel. Man
    koennte annehmen, der rtree-Vorfilter von trimesh siebe die Dreiecke
    weitgehend aus, und mit wenigen Dreiecken je Strahl rechnen. Am Testteil
    nachgemessen stimmt das nicht: Dort kreuzte jeder Strahl 6.776 von 8.486
    Dreiecken -- bei einem langen, flachen Bauteil liegen fast alle
    Dreiecksquader auf der Strahlrichtung. Gerechnet wird deshalb mit der
    Dreieckszahl als oberer Schranke.
    """
    je_punkt = max(1, len(netz.faces)) * BYTE_JE_PAAR
    return max(1, PAARBUDGET_BYTE // je_punkt)


def _im_netz(netz, punkte: np.ndarray) -> np.ndarray:
    """Punkt-in-Koerper-Abfrage mit trimesh, blockweise. Braucht rtree (OP-6).

    Alles auf einmal abzufragen ist der naheliegende Weg und sprengt den
    Arbeitsspeicher: Bei der Lage "hochkant" des Testteils wollte trimesh
    **11,2 GiB in einem Stueck** -- 250.722.310 Strahl-Dreieck-Paare. Dass die
    Lage "flach" desselben Teils durchlief, macht es noch tueckischer: Es
    haengt daran, wie das Gitter zur Vernetzung liegt, also an einer Angabe
    in der Konfiguration.

    Die Blockgroesse begrenzt das, **ohne das Ergebnis zu aendern** -- es ist
    dieselbe Abfrage, nur portionsweise. Geht eine Schaetzung trotzdem
    daneben, wird der Block kleiner und derselbe Abschnitt erneut versucht;
    `numpy` meldet zu grosse Felder als `MemoryError`.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    ergebnis = np.zeros(len(punkte), dtype=bool)
    block = min(blockgroesse(netz), max(1, len(punkte)))
    anfang = 0
    while anfang < len(punkte):
        ende = min(anfang + block, len(punkte))
        try:
            ergebnis[anfang:ende] = np.asarray(netz.contains(punkte[anfang:ende]), dtype=bool)
        except ModuleNotFoundError as fehler:  # pragma: no cover - haengt an der Umgebung
            raise RuntimeError(
                "Die Punkt-in-Körper-Abfrage von trimesh braucht das Paket 'rtree'. "
                "Umgebung neu einrichten: "
                "powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1"
            ) from fehler
        except MemoryError:
            if block == 1:
                raise
            block = max(1, block // 4)
            continue
        anfang = ende
    return ergebnis


def randelemente(maske: np.ndarray, gitter: Gitter) -> np.ndarray:
    """Elemente an der Grenze zwischen innen und aussen, samt ihrer Nachbarn.

    Nur hier koennen Mittelpunkttest und Volumenregel auseinandergehen: Ein
    Element, dessen Mittelpunkt innen liegt, das aber weniger als halb gefuellt
    ist, grenzt zwangslaeufig an ein Element, dessen Mittelpunkt aussen liegt.

    Genommen wird die 26er-Nachbarschaft, also eine Lage mehr als noetig. Das
    kostet wenig und faengt Schraegen ab.
    """
    feld = maske.reshape(gitter.nelz, gitter.nely, gitter.nelx)
    rand = np.zeros_like(feld)
    for dz in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dz == dy == dx == 0:
                    continue
                verschoben = np.roll(feld, shift=(dz, dy, dx), axis=(0, 1, 2))
                # Ueber den Rand hinaus gilt "aussen", nicht die Gegenseite.
                if dz:
                    verschoben[(slice(None, 1) if dz > 0 else slice(-1, None)), :, :] = False
                if dy:
                    verschoben[:, (slice(None, 1) if dy > 0 else slice(-1, None)), :] = False
                if dx:
                    verschoben[:, :, (slice(None, 1) if dx > 0 else slice(-1, None))] = False
                rand |= verschoben != feld
    return rand.ravel()


def voxelisiere(netz, gitter: Gitter, genau: bool = True) -> Voxelisierung:
    """Klassifiziert die Elemente nach der Regel "mindestens halbes Volumen".

    Args:
        netz: Wasserdichtes trimesh-Netz im Druckkoordinatensystem.
        gitter: Das Voxelgitter.
        genau: Wenn wahr (Vorgabe), wird fuer die Randelemente der tatsaechliche
            Volumenanteil bestimmt. Wenn falsch, bleibt es beim Mittelpunkttest
            -- schneller, aber bei grober Voxelkante zu grosszuegig.

    Das Netz muss wasserdicht sein; sonst ist "innen" nicht definiert und die
    Abfrage liefert stillschweigend Unsinn.
    """
    if not netz.is_watertight:
        raise ValueError(
            "Das Netz ist nicht wasserdicht. Dann ist nicht festgelegt, was innen und was "
            "außen ist, und die Voxelisierung wäre Raten. Netz im CAD oder mit pymeshfix "
            "schließen."
        )
    im_koerper = _im_netz(netz, gitter.elementmittelpunkte())

    if genau:
        rand = randelemente(im_koerper, gitter)
        if np.any(rand):
            anteil = volumenanteil(netz, gitter, nur=rand)
            im_koerper = im_koerper.copy()
            im_koerper[rand] = anteil[rand] >= 0.5

    return Voxelisierung(
        gitter=gitter,
        im_koerper=im_koerper,
        netzvolumen_mm3=float(netz.volume),
    )


def volumenanteil(
    netz,
    gitter: Gitter,
    stuetzstellen: int = STUETZSTELLEN_JE_ACHSE,
    nur: np.ndarray | None = None,
) -> np.ndarray:
    """Anteil des Voxelvolumens, der im Koerper liegt, genaehert ueber Stuetzstellen.

    Die wortgetreue Umsetzung der Konzeptregel.

    Args:
        netz: Wasserdichtes trimesh-Netz.
        gitter: Das Voxelgitter.
        stuetzstellen: Stuetzstellen je Achse; 3 ergibt 27 Punkte je Element.
        nur: Boolesche Maske (nel,). Ist sie angegeben, wird nur fuer diese
            Elemente gerechnet, der Rest bleibt 0. So laesst sich der teure
            Teil auf die Randelemente beschraenken.
    """
    if stuetzstellen < 1:
        raise ValueError(f"Es braucht mindestens eine Stützstelle, angegeben sind {stuetzstellen}.")
    if not netz.is_watertight:
        raise ValueError(
            "Das Netz ist nicht wasserdicht. Für die Voxelisierung ist eine geschlossene"
            " Oberfläche erforderlich."
        )

    h = gitter.h_mm
    i, j, k = gitter.elementindizes()
    if nur is None:
        auswahl = slice(None)
        anzahl = gitter.nel
    else:
        maske = np.asarray(nur, dtype=bool)
        if maske.shape != (gitter.nel,):
            raise ValueError(
                f"Die Maske 'nur' muss die Form ({gitter.nel},) haben, angegeben ist {maske.shape}."
            )
        auswahl = np.flatnonzero(maske)
        anzahl = auswahl.size

    ecke = np.stack(
        [
            gitter.ursprung_mm[0] + i[auswahl] * h,
            gitter.ursprung_mm[1] + j[auswahl] * h,
            gitter.ursprung_mm[2] + k[auswahl] * h,
        ],
        axis=1,
    )
    versatz = (np.arange(stuetzstellen) + 0.5) / stuetzstellen * h

    treffer = np.zeros(anzahl, dtype=np.float64)
    for dx in versatz:
        for dy in versatz:
            for dz in versatz:
                treffer += _im_netz(netz, ecke + np.array([dx, dy, dz]))
    treffer /= stuetzstellen**3

    if nur is None:
        return treffer
    anteil = np.zeros(gitter.nel, dtype=np.float64)
    anteil[auswahl] = treffer
    return anteil
