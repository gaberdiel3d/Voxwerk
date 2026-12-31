# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Voxelisierung fuer alle achsparallelen Bauteillagen.

Die Voxelisierung kostet Zeit, und zwar je Lage sehr unterschiedlich: trimesh
schiesst seine Strahlen entlang z, und die Kosten wachsen mit der
Bauteilausdehnung in dieser Richtung. Am Testteil des Nutzers gemessen, bei
gleicher Elementzahl:

| Bettnormale | Abmessung gedreht (x, y, z) | Zeit |
|---|---|---|
| +z | 150, 25, 75 | 51,5 s |
| +y | 150, 75, 25 | 12,5 s |
| +x | 75, 25, 150 | 113,6 s |

Bei achsparalleler Bettnormale ist die Drehung aber eine reine
Vorzeichen-Achsvertauschung. Dann genuegt **eine** Voxelisierung, und zwar in
der Lage, in der das Bauteil in z am kuerzesten ist; alle anderen Lagen
entstehen daraus durch Umsortieren.

**Das ist exakt und nicht naeherungsweise** -- aber nur, weil das Zielgitter
als **vertauschtes** Referenzgitter gebaut wird und nicht neu auf das
h-Raster gerastet. Rasterte man neu, verschoeben sich die Abtastpunkte
gegenueber der Geometrie um Bruchteile eines Voxels, und das Ergebnis waere
ein anderes. Genau das pruefen die Tests hier nach.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.geometry_in.achsvertauschung import (  # noqa: E402
    abbildung_zwischen,
    kuerzeste_achse,
    vertausche,
)
from voxwerk.geometry_in.druckkoordinaten import (  # noqa: E402
    Druckkoordinatensystem,
    pruefe_bettflaeche,
)
from voxwerk.geometry_in.voxel import baue_gitter, voxelisiere  # noqa: E402

H = 2.0

# Achsparallele Bettnormalen, alle sechs.
NORMALEN = ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0))


def pruefkoerper():
    """Ein Koerper mit drei verschiedenen Kantenlaengen und einem Loch.

    Verschiedene Kanten, damit eine Achsvertauschung auffaellt. Das Loch,
    damit nicht nur der umschliessende Quader geprueft wird -- bei einem
    vollen Quader waere jede falsche Vertauschung unsichtbar, solange die
    Abmessungen stimmen. Und leicht gegen das Gitter verschoben, damit sich
    Randfehler nicht symmetrisch aufheben.
    """
    quader = trimesh.creation.box(extents=(24.0, 10.0, 16.0))
    loch = trimesh.creation.cylinder(radius=3.0, height=40.0, sections=48)
    loch.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    loch.apply_translation([5.0, 0.0, 2.0])
    koerper = trimesh.boolean.difference([quader, loch])
    koerper.apply_translation([0.37, 0.21, 0.13])
    return koerper


def bettpunkt(netz, normale):
    """Ein Punkt der Bettebene: die Flaeche, von der aus die Normale ins Teil zeigt."""
    unten, oben = netz.bounds
    n = np.asarray(normale, dtype=np.float64)
    mitte = (unten + oben) / 2.0
    # Die Bettebene liegt an der Seite, die der Normalen entgegengesetzt ist.
    punkt = mitte.copy()
    achse = int(np.argmax(np.abs(n)))
    punkt[achse] = unten[achse] if n[achse] > 0 else oben[achse]
    return punkt


def direkt(netz, normale, name):
    """Gitter und Zugehoerigkeit, wie der Aufbau sie heute rechnet."""
    system = pruefe_bettflaeche(netz, bettpunkt(netz, normale), normale, H, name)
    gedreht = system.netz_hin(netz)
    gitter = baue_gitter(gedreht, H, rand_voxel=1)
    return system, gitter, voxelisiere(gedreht, gitter).im_koerper


# --------------------------------------------------------------------------- #
# Die Abbildung selbst
# --------------------------------------------------------------------------- #


class TestAbbildung:
    def test_gleiches_system_gibt_die_einsabbildung(self):
        netz = pruefkoerper()
        system = pruefe_bettflaeche(netz, bettpunkt(netz, (0, 0, 1)), (0, 0, 1), H, "z")
        a = abbildung_zwischen(system, system)
        assert a is not None
        assert a.quelle == (0, 1, 2)
        assert a.vorzeichen == (1, 1, 1)
        assert np.allclose(a.verschiebung_mm, 0.0)

    @pytest.mark.parametrize("normale", NORMALEN)
    def test_achsparallele_normalen_ergeben_eine_vertauschung(self, normale):
        netz = pruefkoerper()
        ref = pruefe_bettflaeche(netz, bettpunkt(netz, (0, 0, 1)), (0, 0, 1), H, "ref")
        ziel = pruefe_bettflaeche(netz, bettpunkt(netz, normale), normale, H, "ziel")
        a = abbildung_zwischen(ref, ziel)
        assert a is not None, f"Normale {normale} sollte eine Vertauschung sein"
        assert sorted(a.quelle) == [0, 1, 2], "jede Quellachse genau einmal"
        assert all(v in (-1, 1) for v in a.vorzeichen)

    def test_eine_schraege_normale_ergibt_keine_vertauschung(self):
        """Dann muss direkt voxelisiert werden -- kein stilles falsches Ergebnis."""
        netz = pruefkoerper()
        ref = pruefe_bettflaeche(netz, bettpunkt(netz, (0, 0, 1)), (0, 0, 1), H, "ref")
        schraeg = Druckkoordinatensystem.aus_bettflaeche((0.0, 0.0, -8.0), (0.3, 0.4, 0.866), "s")
        assert abbildung_zwischen(ref, schraeg) is None

    def test_die_kuerzeste_achse_ist_die_mit_der_kleinsten_ausdehnung(self):
        netz = pruefkoerper()
        # 24 x 10 x 16 -- die y-Achse ist die kuerzeste.
        assert kuerzeste_achse(netz) == 1


# --------------------------------------------------------------------------- #
# Das Umsortieren
# --------------------------------------------------------------------------- #


class TestVertauschen:
    """Der Kern: umsortiert muss dasselbe herauskommen wie direkt gerechnet."""

    @pytest.mark.parametrize("normale", NORMALEN)
    def test_dieselbe_zugehoerigkeit_wie_direkt_voxelisiert(self, normale):
        netz = pruefkoerper()
        name = f"n{normale}"
        ref_system, ref_gitter, ref_feld = direkt(netz, (0, 1, 0), "referenz")
        ziel_system, _, _ = direkt(netz, normale, name)

        abbildung = abbildung_zwischen(ref_system, ziel_system)
        assert abbildung is not None
        gitter, feld = vertausche(ref_gitter, ref_feld, abbildung)

        # Direkt auf **demselben** Gitter voxelisiert: Das ist der Vergleich,
        # auf den es ankommt. Ein neu gerastetes Gitter waere um Bruchteile
        # eines Voxels verschoben und ergaebe etwas anderes -- das ist keine
        # Abweichung des Umsortierens, sondern eine andere Frage.
        gedreht = ziel_system.netz_hin(netz)
        erwartet = voxelisiere(gedreht, gitter).im_koerper
        assert np.array_equal(feld, erwartet), (
            f"{int(np.count_nonzero(feld != erwartet))} Elemente weichen ab"
        )

    @pytest.mark.parametrize("normale", NORMALEN)
    def test_die_mittelpunkte_sind_die_abgebildeten_referenzmittelpunkte(self, normale):
        """Die Grundlage der Exaktheit, einzeln geprueft.

        Stimmen die Abtastpunkte, muss auch die Zugehoerigkeit stimmen --
        und wenn der Test oben einmal scheitert, sagt dieser, ob es am Gitter
        oder am Umsortieren lag.
        """
        netz = pruefkoerper()
        ref_system, ref_gitter, ref_feld = direkt(netz, (0, 1, 0), "referenz")
        ziel_system, _, _ = direkt(netz, normale, f"n{normale}")
        abbildung = abbildung_zwischen(ref_system, ziel_system)
        gitter, _ = vertausche(ref_gitter, ref_feld, abbildung)

        # Die Referenzmittelpunkte durch die Abbildung geschickt ...
        punkte_ref = ref_gitter.elementmittelpunkte()
        matrix = np.zeros((3, 3))
        for ziel, (quelle, vorzeichen) in enumerate(
            zip(abbildung.quelle, abbildung.vorzeichen, strict=True)
        ):
            matrix[ziel, quelle] = vorzeichen
        abgebildet = punkte_ref @ matrix.T + np.asarray(abbildung.verschiebung_mm)

        # ... muessen als Menge die Zielmittelpunkte sein.
        punkte_ziel = gitter.elementmittelpunkte()
        assert punkte_ziel.shape == abgebildet.shape
        ordnung_a = np.lexsort(abgebildet.T)
        ordnung_z = np.lexsort(punkte_ziel.T)
        assert np.allclose(abgebildet[ordnung_a], punkte_ziel[ordnung_z], atol=1e-9)

    def test_die_elementzahl_bleibt_gleich(self):
        netz = pruefkoerper()
        ref_system, ref_gitter, ref_feld = direkt(netz, (0, 1, 0), "referenz")
        ziel_system, _, _ = direkt(netz, (1, 0, 0), "x")
        abbildung = abbildung_zwischen(ref_system, ziel_system)
        gitter, feld = vertausche(ref_gitter, ref_feld, abbildung)
        assert gitter.nel == ref_gitter.nel
        assert int(np.count_nonzero(feld)) == int(np.count_nonzero(ref_feld))

    def test_zweimal_vertauschen_kommt_zurueck(self):
        """Hin und zurueck muss die Einsabbildung sein -- eine billige Probe."""
        netz = pruefkoerper()
        ref_system, ref_gitter, ref_feld = direkt(netz, (0, 1, 0), "referenz")
        ziel_system, _, _ = direkt(netz, (0, 0, -1), "zmin")

        hin = abbildung_zwischen(ref_system, ziel_system)
        gitter_ziel, feld_ziel = vertausche(ref_gitter, ref_feld, hin)
        zurueck = abbildung_zwischen(ziel_system, ref_system)
        gitter_zurueck, feld_zurueck = vertausche(gitter_ziel, feld_ziel, zurueck)

        assert gitter_zurueck.abmessungen == ref_gitter.abmessungen
        assert np.allclose(gitter_zurueck.ursprung_mm, ref_gitter.ursprung_mm, atol=1e-9)
        assert np.array_equal(feld_zurueck, ref_feld)


# --------------------------------------------------------------------------- #
# Das Druckbett ist eine Gitterebene
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("mit_referenz", (False, True))
@pytest.mark.parametrize("normale", NORMALEN)
def test_das_druckbett_ist_in_jeder_lage_eine_gitterebene(normale, mit_referenz):
    """Component7 (30.12.2026): 24,5 mm hoch bei 1-mm-Voxeln, Bett an der oberen CAD-Seite.

    Das Gitter begann an der anderen Seite; das Bett lag mitten in einem Voxel, die unterste
    halbe Schicht fehlte, und das Teil stand 0,5 mm über dem Bett. Konzept: Gitterebenen bei
    Vielfachen von h ab der Bettebene."""
    from voxwerk.geometry_in.aufbau import _voxelisiere_guenstig, referenzvoxelisierung

    netz = trimesh.creation.box(extents=(31.3, 24.5, 40.7))
    netz.apply_translation([3.2, 26.75, 7.7])
    system = pruefe_bettflaeche(netz, bettpunkt(netz, normale), normale, 1.0, "lage")
    referenz = referenzvoxelisierung(netz, 1.0) if mit_referenz else None
    gitter, voxel = _voxelisiere_guenstig(netz, system, 1.0, referenz)

    ebene = gitter.ursprung_mm[2] / gitter.h_mm
    assert ebene == pytest.approx(round(ebene), abs=1e-9)
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    schicht = int(np.flatnonzero(voxel.im_koerper.reshape(form).any(axis=(1, 2)))[0])
    assert gitter.ursprung_mm[2] + schicht * gitter.h_mm == pytest.approx(0.0, abs=1e-9)
