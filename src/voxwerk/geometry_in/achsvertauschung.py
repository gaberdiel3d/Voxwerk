# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Voxelisierung fuer alle achsparallelen Bauteillagen.

Die Voxelisierung kostet Zeit, und je Lage sehr unterschiedlich: trimesh
schiesst seine Strahlen entlang z, und die Kosten wachsen mit dem Weg durch
das Bauteil. Am Testteil des Nutzers gemessen, bei **gleicher** Elementzahl:

| Bettnormale | Abmessung gedreht (x, y, z) | Zeit |
|---|---|---|
| +z | 150, 25, 75 | 51,5 s |
| +y | 150, 75, 25 | 12,5 s |
| +x | 75, 25, 150 | 113,6 s |

Bei achsparalleler Bettnormale ist die Drehung aber eine reine
Vorzeichen-Achsvertauschung. Dann genuegt **eine** Voxelisierung, und zwar in
der Lage, in der das Bauteil in z am kuerzesten ist; jede andere Lage
entsteht daraus durch Umsortieren.

**Exakt, nicht naeherungsweise** -- aber nur, weil das Zielgitter als
vertauschtes Referenzgitter gebaut wird und **nicht** neu auf das h-Raster
gerastet. Beim Rastern verschoeben sich die Abtastpunkte gegenueber der
Geometrie um Bruchteile eines Voxels, und das Ergebnis waere ein anderes.
Dass dem nicht so ist, prueft `tests/test_achsvertauschung.py` gegen die
direkte Rechnung, bitweise und fuer alle sechs Normalen.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from voxwerk.core import Gitter

TOLERANZ = 1e-9
"""Wie weit ein Matrixeintrag von 0 oder +-1 abweichen darf."""


@dataclass(frozen=True)
class Achsenabbildung:
    """Wie ein Druckkoordinatensystem aus einem anderen hervorgeht.

    `quelle[m]` ist die Referenzachse, aus der die Zielachse `m` entsteht, und
    `vorzeichen[m]` sagt, ob sie dabei umgedreht wird. Zusammen mit der
    Verschiebung gilt fuer jeden Punkt `p_ziel = A @ p_ref + verschiebung_mm`.
    """

    quelle: tuple[int, int, int]
    vorzeichen: tuple[int, int, int]
    verschiebung_mm: tuple[float, float, float]

    @property
    def matrix(self) -> np.ndarray:
        """Die Abbildung als Matrix -- zum Pruefen und Zurueckrechnen."""
        a = np.zeros((3, 3))
        for ziel, (quelle, vorzeichen) in enumerate(zip(self.quelle, self.vorzeichen, strict=True)):
            a[ziel, quelle] = vorzeichen
        return a


def _als_vertauschung(matrix) -> tuple[tuple[int, ...], tuple[int, ...]] | None:
    """Zerlegt eine Matrix in Achsvertauschung und Vorzeichen, wenn sie eine ist.

    Geprueft wird jede Zeile einzeln: genau ein Eintrag mit Betrag eins, die
    anderen zwei null. Danach muss jede Quellachse genau einmal vorkommen --
    sonst waere es keine Vertauschung, sondern eine Projektion.
    """
    quelle: list[int] = []
    vorzeichen: list[int] = []
    for zeile in np.asarray(matrix, dtype=np.float64):
        gross = np.flatnonzero(np.abs(np.abs(zeile) - 1.0) <= TOLERANZ)
        klein = np.flatnonzero(np.abs(zeile) <= TOLERANZ)
        if gross.size != 1 or klein.size != 2:
            return None
        quelle.append(int(gross[0]))
        vorzeichen.append(1 if zeile[gross[0]] > 0.0 else -1)
    if sorted(quelle) != [0, 1, 2]:
        return None
    return tuple(quelle), tuple(vorzeichen)


def abbildung_zwischen(von, nach) -> Achsenabbildung | None:
    """Die Abbildung von einem Druckkoordinatensystem in ein anderes.

    Gibt `None` zurueck, wenn sie keine reine Achsvertauschung ist -- dann
    muss direkt voxelisiert werden. Lieber langsam und richtig als schnell
    und geraten.

    Die Verschiebung wird an einem Probepunkt abgelesen statt aus den
    Innereien der beiden Systeme zusammengesetzt: `punkt_hin` ist die
    Schnittstelle, die beide anbieten, und was dahinter steht, soll hier
    niemand wissen muessen.
    """
    a = (
        np.asarray(nach.drehmatrix, dtype=np.float64)
        @ np.asarray(von.drehmatrix, dtype=np.float64).T
    )
    zerlegt = _als_vertauschung(a)
    if zerlegt is None:
        return None
    quelle, vorzeichen = zerlegt

    probe = np.zeros(3)
    p_ref = np.asarray(von.punkt_hin(probe), dtype=np.float64)
    p_ziel = np.asarray(nach.punkt_hin(probe), dtype=np.float64)
    verschiebung = p_ziel - a @ p_ref
    return Achsenabbildung(
        quelle=(quelle[0], quelle[1], quelle[2]),
        vorzeichen=(vorzeichen[0], vorzeichen[1], vorzeichen[2]),
        verschiebung_mm=(float(verschiebung[0]), float(verschiebung[1]), float(verschiebung[2])),
    )


def kuerzeste_achse(netz) -> int:
    """Die CAD-Achse, in der das Bauteil am kuerzesten ist.

    Legt man sie in die Druckrichtung, ist die Voxelisierung am billigsten --
    siehe die Messung im Kopf dieser Datei.
    """
    unten, oben = np.asarray(netz.bounds, dtype=np.float64)
    return int(np.argmin(oben - unten))


def vertausche(
    gitter: Gitter, feld: np.ndarray, abbildung: Achsenabbildung
) -> tuple[Gitter, np.ndarray]:
    """Sortiert Gitter und Elementfeld in das Zielsystem um.

    Das Zielgitter ist das vertauschte Referenzgitter: gleiche Voxelkante,
    gleiche Elementzahl, vertauschte Abmessungen und ein Ursprung, der aus den
    abgebildeten Ecken folgt. Es wird **nicht** neu gerastet -- genau darauf
    beruht die Exaktheit.

    `feld` ist ein Elementfeld der Form `(nel,)` oder `(nelz, nely, nelx)`;
    zurueck kommt es flach, wie es die Zonen und der Entwurf erwarten.
    """
    h = gitter.h_mm
    masse_ref = np.asarray(gitter.abmessungen, dtype=np.int64)  # (nx, ny, nz)
    ursprung_ref = np.asarray(gitter.ursprung_mm, dtype=np.float64)
    verschiebung = np.asarray(abbildung.verschiebung_mm, dtype=np.float64)

    masse_ziel = np.empty(3, dtype=np.int64)
    ursprung_ziel = np.empty(3, dtype=np.float64)
    for ziel in range(3):
        quelle = abbildung.quelle[ziel]
        masse_ziel[ziel] = masse_ref[quelle]
        kante = ursprung_ref[quelle]
        laenge = masse_ref[quelle] * h
        # Wird die Achse umgedreht, wird aus der oberen Kante die untere.
        if abbildung.vorzeichen[ziel] > 0:
            ursprung_ziel[ziel] = verschiebung[ziel] + kante
        else:
            ursprung_ziel[ziel] = verschiebung[ziel] - (kante + laenge)

    neues_gitter = Gitter(
        nelx=int(masse_ziel[0]),
        nely=int(masse_ziel[1]),
        nelz=int(masse_ziel[2]),
        h_mm=h,
        ursprung_mm=(
            float(ursprung_ziel[0]),
            float(ursprung_ziel[1]),
            float(ursprung_ziel[2]),
        ),
    )

    # Die Felder liegen als (nelz, nely, nelx), also ist die Feldachse zur
    # Weltachse m die Achse 2 - m.
    werte = np.asarray(feld)
    if werte.ndim == 1:
        werte = werte.reshape((gitter.nelz, gitter.nely, gitter.nelx))
    ordnung = tuple(2 - abbildung.quelle[2 - achse] for achse in range(3))
    umgestellt = np.transpose(werte, ordnung)
    zu_drehen = tuple(achse for achse in range(3) if abbildung.vorzeichen[2 - achse] < 0)
    if zu_drehen:
        umgestellt = np.flip(umgestellt, axis=zu_drehen)

    erwartet = (neues_gitter.nelz, neues_gitter.nely, neues_gitter.nelx)
    if umgestellt.shape != erwartet:
        raise AssertionError(
            f"Das umsortierte Feld hat die Form {umgestellt.shape}, das Zielgitter erwartet "
            f"{erwartet}. Das ist ein Fehler in der Abbildung, nicht in den Eingaben."
        )
    return neues_gitter, np.ascontiguousarray(umgestellt).ravel()


__all__ = ["Achsenabbildung", "abbildung_zwischen", "kuerzeste_achse", "vertausche"]
