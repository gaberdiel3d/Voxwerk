# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie viele Zellen braucht ein Gitter, das nur am Rand der Struktur fein ist?

Zählung an fertigen Entwürfen, nichts wird gerechnet (docs/vorschlag_adaptive_voxel.md).

    python spikes/beschleunigung/adaptive_zaehlung.py examples/Fontblock.sopt lauf_004
"""

from __future__ import annotations

import io
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_erosion
from scipy.ndimage import distance_transform_edt as abstand

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe


def lade(projekt: Path, lauf: str) -> tuple[np.ndarray, np.ndarray]:
    """Dichte und leere Elemente eines Laufs, beide als (z, y, x)."""
    with zipfile.ZipFile(projekt) as z, tempfile.TemporaryDirectory() as ordner:
        for name in z.namelist():
            if name.startswith(("bauteil/", "einstellungen/")):
                z.extract(name, ordner)
        datei = Path(ordner) / "lauf.yaml"
        datei.write_bytes(z.read(f"ergebnisse/{lauf}/konfiguration.yaml"))
        feld = np.load(io.BytesIO(z.read(f"ergebnisse/{lauf}/dichtefeld.npz")))
        leer = np.asarray(baue_aufgabe(lies_konfiguration(datei)).aufgabe.zonen.leer)
        form = tuple(int(feld[n]) for n in ("nelz", "nely", "nelx"))
        return feld["dichte"].reshape(form), leer.reshape(form)


def zellen(dichte: np.ndarray, leer: np.ndarray, rand: int, stufen: int) -> int:
    """Zahl der Zellen im FE-Modell, wenn 2x2x2-Blöcke zusammengefasst werden.

    Zusammengefasst wird, was ganz im FE-Modell liegt und weiter als `rand` Zellen von der
    Strukturoberfläche entfernt ist; Nachbarn unterscheiden sich höchstens um eine Stufe.
    """
    voll = dichte > 0.5
    grob = (np.where(voll, abstand(voll), abstand(~voll)) > rand) & ~leer
    grob = np.pad(grob, [(0, -s % 2**stufen) for s in grob.shape])
    anzahl = int((~leer).sum())
    for _ in range(stufen):
        a, b, c = (s // 2 for s in grob.shape)
        block = grob.reshape(a, 2, b, 2, c, 2).all(axis=(1, 3, 5))
        anzahl -= 7 * int(block.sum())
        grob = binary_erosion(block, np.ones((3, 3, 3)), border_value=1)
    return anzahl


def band(dichte: np.ndarray, leer: np.ndarray, rand: int) -> int:
    """Zahl der Elemente im Abstand von höchstens `rand` Zellen vom Material."""
    return int(((abstand(dichte <= 0.5) <= rand) & ~leer).sum())


def main() -> None:
    dichte, leer = lade(Path(sys.argv[1]), sys.argv[2])
    heute = int((~leer).sum())
    print(f"{sys.argv[1]}: {heute} Elemente, Material {(dichte > 0.5)[~leer].mean():.2f}")
    fein = [f.repeat(2, 0).repeat(2, 1).repeat(2, 2) for f in (dichte, leer)]
    for was, felder, raender in (
        ("gleiche Kante", (dichte, leer), (1, 3)),
        ("halbe Kante (gleichmäßig 8)", fein, (2, 6)),
    ):
        for rand in raender:
            zwei, drei = (zellen(*felder, rand, n) / heute for n in (1, 2))
            weg = band(*felder, rand) / heute
            print(f"  {was}, Rand {rand}: {zwei:.2f} / 3 Größen {drei:.2f} / nur Band {weg:.2f}")


if __name__ == "__main__":
    main()
