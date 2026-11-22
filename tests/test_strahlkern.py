# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Ergebnis darf nicht davon abhaengen, welcher Strahlkern installiert ist.

trimesh beantwortet "liegt dieser Punkt im Koerper?" mit einem von zwei
Kernen: dem reinen Python-Rueckfall (`ray_triangle`) oder Intel Embree
(`ray_pyembree`, ueber das Paket `embreex`). Welcher genommen wird,
entscheidet trimesh selbst danach, was installiert ist.

**Das ist die gefaehrlichste Art Abhaengigkeit.** Sie beschleunigt gemessen
um den Faktor 38 (336,24 s auf 8,78 s beim Aufbau des Beispielteils), und
genau deshalb wird sie aufgenommen -- aber sie sitzt mitten in der
Voxelisierung, also in der Stelle, die entscheidet, **welche Elemente es
ueberhaupt gibt**. Waeren die beiden Kerne an Kanten und Ecken uneinig, haette
derselbe Lauf auf zwei Rechnern zwei Ergebnisse, und niemand saehe warum.

Dieser Test vergleicht sie deshalb unmittelbar. Er wird uebersprungen, wenn
Embree fehlt -- dann gibt es nichts zu vergleichen, und der Rueckfall ist
ohnehin der geprueftere.
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh
import trimesh.ray

from voxwerk.core import Gitter
from voxwerk.geometry_in.voxel import volumenanteil, voxelisiere

ohne_embree = pytest.mark.skipif(
    not getattr(trimesh.ray, "has_embree", False),
    reason="Embree ist nicht installiert -- es gibt nichts zu vergleichen",
)


def netze():
    """Koerper mit unterschiedlich heiklen Raendern.

    Der Quader liegt achsparallel: Seine Flaechen fallen mit Voxelgrenzen
    zusammen, und genau dort entscheidet sich, ob ein Punkt als innen gilt.
    Die Kugel hat ueberall schraege Flaechen, der Zylinder beides.
    """
    wuerfel = trimesh.creation.box(extents=(12.0, 8.0, 6.0))
    wuerfel.apply_translation([6.0, 4.0, 3.0])

    kugel = trimesh.creation.icosphere(subdivisions=3, radius=5.0)
    kugel.apply_translation([5.0, 5.0, 5.0])

    zylinder = trimesh.creation.cylinder(radius=4.0, height=10.0, sections=32)
    zylinder.apply_translation([5.0, 5.0, 5.0])
    return {"Quader": wuerfel, "Kugel": kugel, "Zylinder": zylinder}


def mit_kern(an: bool, fkt):
    """Fuehrt `fkt` mit ein- oder ausgeschaltetem Embree aus."""
    vorher = trimesh.ray.has_embree
    trimesh.ray.has_embree = an
    try:
        return fkt()
    finally:
        trimesh.ray.has_embree = vorher


@ohne_embree
@pytest.mark.parametrize("name", sorted(netze()))
def test_beide_kerne_finden_dieselben_elemente(name: str):
    """Die Mittelpunktabfrage -- sie legt fest, welche Elemente es gibt."""
    netz = netze()[name]
    gitter = Gitter(13, 9, 7, h_mm=1.0, ursprung_mm=(-0.5, -0.5, -0.5))

    mit = mit_kern(True, lambda: voxelisiere(netz, gitter).im_koerper)
    ohne = mit_kern(False, lambda: voxelisiere(netz, gitter).im_koerper)

    anders = np.flatnonzero(mit != ohne)
    assert anders.size == 0, (
        f"{name}: {anders.size} von {gitter.nel} Elementen werden von den beiden "
        f"Strahlkernen verschieden beurteilt (Elemente {anders[:10].tolist()})."
    )


@ohne_embree
@pytest.mark.parametrize("name", sorted(netze()))
def test_beide_kerne_finden_denselben_volumenanteil(name: str):
    """Die 27 Stuetzstellen je Randelement -- hier liegt der teure Teil.

    Geprueft auf **Gleichheit**, nicht auf Naehe: Beide Kerne beantworten
    dieselbe Ja-oder-Nein-Frage an denselben Punkten. Eine Toleranz waere
    hier eine Ausrede.
    """
    netz = netze()[name]
    gitter = Gitter(13, 9, 7, h_mm=1.0, ursprung_mm=(-0.5, -0.5, -0.5))

    mit = mit_kern(True, lambda: volumenanteil(netz, gitter))
    ohne = mit_kern(False, lambda: volumenanteil(netz, gitter))

    anders = np.flatnonzero(mit != ohne)
    assert anders.size == 0, (
        f"{name}: {anders.size} Elemente haben verschiedene Volumenanteile, "
        f"größter Unterschied {np.abs(mit - ohne).max():.3g}."
    )


@ohne_embree
def test_der_schnelle_kern_wird_wirklich_benutzt():
    """Sonst waere die gemessene Beschleunigung ein Zufall.

    `has_embree` sagt nur, dass das Paket da ist. Ob trimesh es auch nimmt,
    zeigt erst die Klasse des Strahlobjekts.
    """
    netz = netze()["Kugel"]
    assert "embree" in type(netz.ray).__module__.lower(), type(netz.ray).__module__
