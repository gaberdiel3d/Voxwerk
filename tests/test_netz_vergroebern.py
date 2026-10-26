"""Das fertige Netz für den Nachweis vergröbern.

**Der Befund.** Beim 1-mm-Lauf am Bauteil aus `examples` scheiterte der
unabhängige Nachweis mit "netz.msh enthält keine Tetraeder". Gmsh meldete:

    Found two nearly self-intersecting facets (dihedral angle 4.99e-4)
    Error: Invalid boundary mesh (overlapping facets) on surface 1

Das STL war in Ordnung (wasserdicht, mannigfaltig, ein Körper, positives
Volumen). Aber `vernetze_tetraeder` übernimmt die Oberfläche **unverändert
als Haut**, und bei 243.626 Dreiecken von 0,64 mm Kantenlänge ist ein
Dreieckspaar, das fast aufeinanderliegt, kaum zu vermeiden. Die Toleranz zu
lockern (`Mesh.AngleToleranceFacetOverlap`) verschob das Problem: Gmsh
brauchte danach über 25 Minuten. Die Oberfläche neu zu vernetzen
(`ClassifySurfaces`) scheiterte an Sliver-Dreiecken (kleinster Gütewert
1e-11).

Die Haut gibt außerdem vor, wie fein das Tetraedernetz wirklich wird: Die
Elementgröße von 2 mm gilt nur im Inneren. Damit war die Entkopplung des
Nachweisnetzes von der Voxelkante (b002a96) nur die halbe Behebung.

**Gemessen** (quadrische Vergröberung mit VTK, Volumenerhaltung an):

| Dreiecke | wasserdicht | Volumen | Gmsh |
|---|---|---|---|
| 243.626 | ja | 140.082,2 | scheitert |
| 24.362 | ja | 140.067,1 (-0,011 %) | 101.455 Tetraeder, 8 s |
| 12.180 | ja | 140.077,9 (-0,003 %) | 74.877 Tetraeder, 6 s |

**Die Zielzahl** folgt aus der Fläche und der Nachweiskante: Ein Dreieck der
Kantenlänge L hat die Fläche (wurzel(3)/4) L^2. Für den 1-mm-Entwurf bei
L = 2 mm sind das 24.867 -- die getestete Größenordnung. Der 3-mm-Entwurf
liegt mit 23.646 darunter und bleibt unberührt, sein Nachweis verhält sich
also wie bisher.
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh

from strukturoptimierer.validation.netz_vergroebern import (
    ZIELZAHL_TOLERANZ,
    VergroebertesNetz,
    vergroebere_fuer_nachweis,
    zieldreiecke,
)


def _kugel(unterteilungen=5, radius=10.0) -> trimesh.Trimesh:
    return trimesh.creation.icosphere(subdivisions=unterteilungen, radius=radius)


def _schreibe(netz: trimesh.Trimesh, ordner) -> str:
    pfad = ordner / "fein.stl"
    netz.export(str(pfad))
    return pfad


class TestDieZielzahl:
    def test_ein_gleichseitiges_dreieck_der_kantenlaenge(self):
        flaeche = np.sqrt(3) / 4 * 2.0**2  # genau ein Dreieck mit L = 2
        assert zieldreiecke(flaeche, 2.0) == 1

    def test_wachst_mit_der_flaeche(self):
        assert zieldreiecke(2000.0, 2.0) > zieldreiecke(1000.0, 2.0)

    def test_sinkt_mit_groeberer_kante(self):
        assert zieldreiecke(1000.0, 3.0) < zieldreiecke(1000.0, 2.0)

    def test_der_1mm_entwurf_aus_examples(self):
        """43.070 mm^2 bei 2 mm: die getestete Größenordnung."""
        assert zieldreiecke(43070.0, 2.0) == pytest.approx(24867, abs=2)

    @pytest.mark.parametrize("kante", [0.0, -1.0, float("nan"), float("inf")])
    def test_unbrauchbare_kante_wird_abgelehnt(self, kante):
        with pytest.raises(ValueError, match="Kante"):
            zieldreiecke(1000.0, kante)

    def test_unbrauchbare_flaeche_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Fläche"):
            zieldreiecke(0.0, 2.0)


class TestVergroebern:
    def test_ein_feines_netz_wird_deutlich_kleiner(self, tmp_path):
        netz = _kugel()
        stl = _schreibe(netz, tmp_path)
        ziel = zieldreiecke(netz.area, 2.0)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert ergebnis.vergroebert
        assert ergebnis.dreiecke_vorher == len(netz.faces)
        assert ergebnis.dreiecke_nachher < 0.2 * ergebnis.dreiecke_vorher
        assert ergebnis.dreiecke_nachher == pytest.approx(ziel, rel=0.2)

    def test_das_ergebnis_ist_wasserdicht(self, tmp_path):
        stl = _schreibe(_kugel(), tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        neu = trimesh.load(str(ergebnis.pfad), force="mesh")
        neu.merge_vertices()
        assert neu.is_watertight
        assert neu.is_volume

    def test_das_volumen_bleibt_fast_gleich(self, tmp_path):
        netz = _kugel()
        stl = _schreibe(netz, tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert (
            abs(ergebnis.volumen_nachher - ergebnis.volumen_vorher) / ergebnis.volumen_vorher < 0.01
        )

    def test_die_eingabe_bleibt_unberuehrt(self, tmp_path):
        """Das ergebnis.stl des Nutzers darf nie angefasst werden."""
        stl = _schreibe(_kugel(), tmp_path)
        vorher = stl.read_bytes()
        vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert stl.read_bytes() == vorher

    def test_ein_loch_bleibt_ein_loch(self, tmp_path):
        """Ein Torus muss ein Torus bleiben -- sonst ginge eine Bohrung verloren.

        Das Rohr muss im Verhältnis zur Kante fein genug sein: Bei 3 mm
        Rohrradius und 2,5 mm Kante wird der Querschnitt ein grobes Vieleck, und
        die Volumenschranke schlägt zu Recht an (gemessen 1,33 Prozent).
        """
        torus = trimesh.creation.torus(
            major_radius=30.0, minor_radius=10.0, major_sections=120, minor_sections=48
        )
        stl = _schreibe(torus, tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 3.0)
        assert ergebnis.vergroebert
        neu = trimesh.load(str(ergebnis.pfad), force="mesh")
        neu.merge_vertices()
        assert neu.euler_number == 0, "Das Loch des Torus ist verschwunden."


class TestWasUnberuehrtBleibt:
    def test_ein_schon_grobes_netz_wird_nicht_angefasst(self, tmp_path):
        """Der 3-mm-Entwurf: Sein Nachweis soll sich nicht ändern."""
        netz = _kugel(unterteilungen=2)
        stl = _schreibe(netz, tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert not ergebnis.vergroebert
        assert ergebnis.pfad == stl, "Ohne Vergröberung bleibt der Pfad der des Originals."
        assert not (tmp_path / "grob.stl").exists()

    def test_leichter_ueberschuss_bleibt_unter_der_toleranz(self, tmp_path):
        netz = _kugel(unterteilungen=3)  # 1280 Dreiecke
        stl = _schreibe(netz, tmp_path)
        kante = float(
            np.sqrt(netz.area / (len(netz.faces) / (ZIELZAHL_TOLERANZ * 0.9)) / (np.sqrt(3) / 4))
        )
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", kante)
        assert not ergebnis.vergroebert

    def test_knapp_ueber_der_toleranz_wird_vergroebert(self, tmp_path):
        netz = _kugel(unterteilungen=3)
        stl = _schreibe(netz, tmp_path)
        kante = float(
            np.sqrt(netz.area / (len(netz.faces) / (ZIELZAHL_TOLERANZ * 1.1)) / (np.sqrt(3) / 4))
        )
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", kante)
        assert ergebnis.vergroebert


class TestFehler:
    def test_fehlende_datei(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="nicht vorhanden"):
            vergroebere_fuer_nachweis(tmp_path / "gibtsnicht.stl", tmp_path / "x.stl", 2.0)

    def test_offenes_netz_wird_abgelehnt(self, tmp_path):
        """Ein Nachweis an einem offenen Netz waere keiner."""
        netz = _kugel()
        offen = trimesh.Trimesh(netz.vertices, netz.faces[: len(netz.faces) // 2])
        stl = _schreibe(offen, tmp_path)
        with pytest.raises(ValueError, match="wasserdicht"):
            vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)

    def test_das_ergebnis_hat_eine_beschreibung(self, tmp_path):
        stl = _schreibe(_kugel(), tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert isinstance(ergebnis, VergroebertesNetz)
        text = ergebnis.als_text()
        assert "Dreiecke" in text
        assert "Volumen" in text


class TestDerNachweisBenutztEs:
    def test_nachweis_am_netz_ruft_die_vergroeberung(self):
        import inspect

        from strukturoptimierer.validation import am_netz

        quelle = inspect.getsource(am_netz.nachweis_am_netz)
        assert "vergroebere_fuer_nachweis(" in quelle
