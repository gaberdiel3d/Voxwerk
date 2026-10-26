"""Voxeldichten auf Tetraeder abbilden -- und die Ableitung zurück.

Versuchszweig `versuch/tetraeder`, Variante B: Die Entwurfsvariablen und der
Überhangfilter bleiben auf dem Voxelgitter, weil der Filter Schichten
braucht. Die FE-Rechnung läuft auf einem körperangepassten Tetraedernetz.
Diese Abbildung steht dazwischen.

**Stützpunkte statt Mittelpunkt.** Ein Tetraeder deckt je nach Größe zwei bis
sechs Voxel ab (am Bauteil aus `examples`: 318.087 Voxel gegen 161.994
Tetraeder bei 2 mm und 53.802 bei 3 mm). Mit dem Mittelpunkt allein ginge ein
dünner Steg verloren, der nur eines dieser Voxel füllt. Darum vier Stützpunkte
je Tetraeder (die symmetrische Vier-Punkte-Regel, exakt bis zum Grad 2).

**Gemittelt wird die Steifigkeit, nicht die Dichte.** Die Reihenfolge ist
Dichte an den Stützpunkten, dann SIMP, dann Mittel über die vier Punkte. Das
ist eine Voigt-Mittelung: Ein halb gefülltes Element behält mit p = 3 die
Hälfte seiner Steifigkeit und nicht ein Achtel, wie es bei Mittelung der
Dichte vor der Potenz herauskäme. Die Abbildung selbst liefert deshalb die
Dichte je Stützpunkt, `mittel` mittelt die danach bestimmte Steifigkeit.

**Das Netz ist die wahre Geometrie.** Das Voxelgitter ist nur ihre
Treppen-Näherung. Ein Stützpunkt kann im Körper liegen und trotzdem in einem
Voxel, dessen Mittelpunkt außerhalb liegt und das deshalb als leer gilt. Dort
Dichte 0 abzulesen schnitte dem Bauteil eine Haut weg. Solche Stützpunkte
lesen vom nächsten nicht leeren Voxel.

**Die Rückrichtung ist exakt.** Die Abbildung ist ein Nachschlagen, ihre
Adjungierte ein Aufsummieren (`np.bincount`). Es gibt keine Näherung, die ein
Gradiententest aufdecken müsste -- er prüft nur, dass kein Index vertauscht
ist.
"""

from __future__ import annotations

import numpy as np

from strukturoptimierer.core.problem import Gitter

ANZAHL_STUETZPUNKTE = 4

# Die symmetrische Vier-Punkte-Regel für den Tetraeder: Schwerpunktkoordinaten
# (a, b, b, b) und ihre Permutationen, gleiche Gewichte. Exakt für Polynome
# bis zum Grad 2.
_A = (5.0 + 3.0 * np.sqrt(5.0)) / 20.0
_B = (5.0 - np.sqrt(5.0)) / 20.0
_BARYZENTRISCH = np.array(
    [
        [_A, _B, _B, _B],
        [_B, _A, _B, _B],
        [_B, _B, _A, _B],
        [_B, _B, _B, _A],
    ]
)


def _pruefe_tetraeder(knoten: np.ndarray, tetraeder: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    punkte = np.asarray(knoten, dtype=np.float64)
    elemente = np.asarray(tetraeder, dtype=np.int64)
    if punkte.ndim != 2 or punkte.shape[1] != 3:
        raise ValueError(f"Die Knoten müssen die Form (n, 3) haben, angegeben ist {punkte.shape}.")
    if elemente.ndim != 2 or elemente.shape[1] != 4:
        raise ValueError(
            f"Die Tetraeder müssen die Form (m, 4) haben, angegeben ist {elemente.shape}."
        )
    return punkte, elemente


def stuetzpunkte(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    """Die Stützpunkte jedes Tetraeders in mm, Form (m, 4, 3)."""
    punkte, elemente = _pruefe_tetraeder(knoten, tetraeder)
    ecken = punkte[elemente]  # (m, 4, 3)
    return np.einsum("pk,mkd->mpd", _BARYZENTRISCH, ecken)


class Tetabbildung:
    """Die Abbildung von Voxeldichten auf die Stützpunkte eines Tetraedernetzes.

    Args:
        gitter: Das Voxelgitter der Entwurfsvariablen.
        leer: Welche Voxel als leer gelten, Form (nel,). Diese Voxel tragen
            keine Dichte; Stützpunkte darin lesen vom nächsten nicht leeren.
        knoten: Knoten des Tetraedernetzes in mm, im selben Koordinatensystem
            wie das Gitter (Druckkoordinaten).
        tetraeder: Elementverweise, Form (m, 4), nullbasiert.

    Raises:
        ValueError: bei falschen Formen oder wenn alle Voxel leer sind.
    """

    def __init__(
        self,
        gitter: Gitter,
        leer: np.ndarray,
        knoten: np.ndarray,
        tetraeder: np.ndarray,
    ) -> None:
        from scipy.ndimage import distance_transform_edt

        maske = np.asarray(leer, dtype=bool).ravel()
        if maske.size != gitter.nel:
            raise ValueError(
                f"Die Maske der leeren Voxel muss {gitter.nel} Elemente haben, "
                f"angegeben sind {maske.size}."
            )
        if maske.all():
            raise ValueError(
                "Alle Voxel sind leer; es gibt keine Dichte, aus der die Tetraeder ablesen könnten."
            )

        self.gitter = gitter
        self.anzahl_tetraeder = int(np.asarray(tetraeder).shape[0])
        orte = stuetzpunkte(knoten, tetraeder).reshape(-1, 3)

        index = []
        for achse, anzahl in enumerate((gitter.nelx, gitter.nely, gitter.nelz)):
            roh = np.floor((orte[:, achse] - gitter.ursprung_mm[achse]) / gitter.h_mm)
            index.append(np.clip(roh.astype(np.int64), 0, anzahl - 1))
        i, j, k = index
        flach = i + gitter.nelx * (j + gitter.nely * k)

        # Zum nächsten nicht leeren Voxel. `distance_transform_edt` rechnet
        # den Abstand jedes von null verschiedenen Eintrags zum nächsten
        # Nulleintrag; Nulleinträge sind hier die gefüllten Voxel.
        form = (gitter.nelz, gitter.nely, gitter.nelx)
        naechster = np.arange(gitter.nel)
        if maske.any():
            _, nach = distance_transform_edt(maske.reshape(form), return_indices=True)
            naechster = (
                (nach[2] + gitter.nelx * (nach[1] + gitter.nely * nach[0])).ravel().astype(np.int64)
            )

        self._voxel = naechster[flach].reshape(-1, ANZAHL_STUETZPUNKTE)

    def vorwaerts(self, dichte: np.ndarray) -> np.ndarray:
        """Die Dichte an den Stützpunkten, Form (m, 4).

        Raises:
            ValueError: wenn das Feld nicht zum Gitter passt.
        """
        werte = np.asarray(dichte, dtype=np.float64).ravel()
        if werte.size != self.gitter.nel:
            raise ValueError(
                f"Das Dichtefeld muss {self.gitter.nel} Elemente haben, "
                f"angegeben sind {werte.size}."
            )
        return werte[self._voxel]

    def rueckwaerts(self, ableitung: np.ndarray) -> np.ndarray:
        """Die Adjungierte von `vorwaerts`, Form (nel,).

        Aufsummiert wird in jedes Voxel, aus dem gelesen wurde; mehrere
        Stützpunkte desselben Voxels addieren sich.

        Raises:
            ValueError: wenn die Form nicht (m, 4) ist.
        """
        g = np.asarray(ableitung, dtype=np.float64)
        if g.shape != self._voxel.shape:
            raise ValueError(
                f"Die Ableitung muss die Form der Stützpunkte {self._voxel.shape} haben, "
                f"angegeben ist {g.shape}."
            )
        return np.bincount(self._voxel.ravel(), weights=g.ravel(), minlength=self.gitter.nel)

    @staticmethod
    def mittel(steifigkeit: np.ndarray) -> np.ndarray:
        """Das Mittel über die vier Stützpunkte, Form (m,). Gleiche Gewichte."""
        return np.asarray(steifigkeit, dtype=np.float64).mean(axis=1)

    @staticmethod
    def mittel_rueckwaerts(ableitung: np.ndarray) -> np.ndarray:
        """Die Adjungierte von `mittel`, Form (m, 4)."""
        g = np.asarray(ableitung, dtype=np.float64)
        return np.repeat(g[:, None] / ANZAHL_STUETZPUNKTE, ANZAHL_STUETZPUNKTE, axis=1)
