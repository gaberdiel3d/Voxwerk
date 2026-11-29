# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from voxwerk.validation.netz_vergroebern import (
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

        from voxwerk.validation import am_netz

        # Seit dem 29.11.2026 vernetzt `vernetze_fuer_nachweis` (auch vorab im eigenen Prozess);
        # `nachweis_am_netz` ruft sie, wenn kein Netz vorab kommt.
        assert "vernetze_fuer_nachweis(" in inspect.getsource(am_netz.nachweis_am_netz)
        assert "vergroebere_fuer_nachweis(" in inspect.getsource(am_netz.vernetze_fuer_nachweis)


class TestWennDieVergroeberungDasNetzOeffnet:
    """Gemessen (09.11.2026) am echten 1-mm-Ergebnis von „Test 1": 73 % weniger Dreiecke ließen
    drei kaputte Kanten zurück (zwei offene, eine mit drei Dreiecken); bei 60 % weniger war das Netz
    noch dicht. Der Nachweis entstand deshalb gar nicht. Jetzt: sanfter wiederholen, zuletzt das
    unveränderte Netz nehmen (für fTetWild gemessen nicht nötig zu vergröbern).
    """

    @staticmethod
    def _kaputt_machen(monkeypatch, wann):
        """`_vtk_vergroebern` liefert für bestimmte Reduktionen ein offenes Netz."""
        from voxwerk.validation import netz_vergroebern as nv

        echt = nv._vtk_vergroebern
        aufrufe: list[float] = []

        def spion(quelle, ziel, reduktion):
            aufrufe.append(reduktion)
            echt(quelle, ziel, reduktion)
            if wann(len(aufrufe)):
                netz = trimesh.load(str(ziel), force="mesh")
                offen = trimesh.Trimesh(netz.vertices, netz.faces[: len(netz.faces) - 3])
                offen.export(str(ziel))

        monkeypatch.setattr(nv, "_vtk_vergroebern", spion)
        return aufrufe

    def test_ein_zweiter_versuch_mit_weniger_reduktion_rettet_es(self, tmp_path, monkeypatch):
        aufrufe = self._kaputt_machen(monkeypatch, lambda n: n == 1)
        stl = _schreibe(_kugel(), tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert ergebnis.vergroebert
        assert len(aufrufe) == 2 and aufrufe[1] < aufrufe[0]
        neu = trimesh.load(str(ergebnis.pfad), force="mesh")
        assert neu.is_watertight

    def test_scheitern_alle_versuche_gilt_das_unveraenderte_netz(self, tmp_path, monkeypatch):
        self._kaputt_machen(monkeypatch, lambda n: True)
        stl = _schreibe(_kugel(), tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert not ergebnis.vergroebert
        assert ergebnis.pfad == stl
        assert ergebnis.dreiecke_nachher == ergebnis.dreiecke_vorher
        assert "unverändert" in ergebnis.als_text()
        assert "geöffnet" in ergebnis.als_text()

    def test_ohne_probleme_bleibt_es_bei_einem_versuch(self, tmp_path, monkeypatch):
        aufrufe = self._kaputt_machen(monkeypatch, lambda n: False)
        vergroebere_fuer_nachweis(_schreibe(_kugel(), tmp_path), tmp_path / "grob.stl", 2.0)
        assert len(aufrufe) == 1


class TestEinDegeneriertesDreieckZaehltNurUngeheiltAlsDefekt:
    """Gemessen (09.11.2026): Die Vergröberung ließ im 1-mm-Ergebnis ein degeneriertes Dreieck
    (drei Punkte auf einer Geraden) zurück. Das Netz galt als dicht, das Lesen der Haut für fTetWild
    (`_lies_haut`) strich das Dreieck und fand eine Kante mit vier Dreiecken. Damals verlangte die
    Prüfung deshalb: kein degeneriertes Dreieck.

    **Seitdem heilt `_lies_haut` solche Splitter** (`_schliesse_slivernaehte`), und die strenge
    Prüfung verwarf mehr als nötig: An der Wippe (26.11.2026) hatte schon das Original 16
    degenerierte Dreiecke, VTK behielt 10 davon auf jeder Stufe, alle vier Versuche galten als
    defekt, und fTetWild bekam still die unvergröberte Haut (132.046 statt 28.736 Dreiecke, 462,6
    statt 111,4 s). Die Prüfung fragt jetzt dasselbe wie das Lesen: dicht **nach** der Heilung.
    """

    @staticmethod
    def _box_mit_sliver():
        """Ein geschlossener Quader mit einem Sliver, der das Netz dicht lässt.

        Zwei Dreiecke A und B teilen die Kante a-b. A wird am Mittelpunkt m der Kante geteilt, und
        der Sliver S = (a, b, m) (drei Punkte auf einer Geraden) schließt die Naht: Jede Kante
        gehört weiter zu genau zwei Dreiecken.
        """
        box = trimesh.creation.box(extents=(4.0, 4.0, 4.0))
        v, f = np.asarray(box.vertices), np.asarray(box.faces)
        kanten: dict[tuple[int, int], list[int]] = {}
        for i, dreieck in enumerate(f):
            for j in range(3):
                u, w = int(dreieck[j]), int(dreieck[(j + 1) % 3])
                kanten.setdefault((min(u, w), max(u, w)), []).append(i)
        (u, w), (ia, ib) = next((k, t) for k, t in kanten.items() if len(t) == 2)

        # A = das Dreieck, das die Kante als u->w durchläuft
        def laeuft(dreieck, x, y):
            return any((int(dreieck[j]), int(dreieck[(j + 1) % 3])) == (x, y) for j in range(3))

        ia, ib = (ia, ib) if laeuft(f[ia], u, w) else (ib, ia)
        a, b = u, w
        c = next(int(x) for x in f[ia] if int(x) not in (a, b))
        m = len(v)
        punkte = np.vstack([v, 0.5 * (v[a] + v[b])])
        rest = [f[i].tolist() for i in range(len(f)) if i != ia]
        flaechen = np.array(rest + [[a, m, c], [m, b, c], [a, b, m]])
        return trimesh.Trimesh(punkte, flaechen, process=False)

    def test_der_testkoerper_ist_dicht_und_hat_einen_sliver(self):
        netz = self._box_mit_sliver()
        assert netz.is_watertight
        assert not bool(np.all(netz.nondegenerate_faces()))

    def test_ein_heilbarer_sliver_ist_kein_defekt(self):
        from voxwerk.validation.netz_vergroebern import _defekt

        assert _defekt(self._box_mit_sliver()) == ""
        assert _defekt(trimesh.creation.box(extents=(4.0, 4.0, 4.0))) == ""

    def test_ein_offenes_netz_bleibt_ein_defekt(self):
        from voxwerk.validation.netz_vergroebern import _defekt

        box = trimesh.creation.box(extents=(4.0, 4.0, 4.0))
        offen = trimesh.Trimesh(box.vertices, box.faces[:-1], process=False)
        assert "geöffnet" in _defekt(offen)

    def test_ein_heilbarer_sliver_loest_keinen_zweiten_versuch_aus(self, tmp_path, monkeypatch):
        from voxwerk.validation import netz_vergroebern as nv
        from voxwerk.validation.am_netz import _lies_haut

        echt = nv._vtk_vergroebern
        aufrufe: list[float] = []

        def spion(quelle, ziel, reduktion):
            aufrufe.append(reduktion)
            echt(quelle, ziel, reduktion)
            # Der Sliver liegt auf einer achsparallelen Kante: Er bleibt im STL (float32) exakt
            # degeneriert, und das Volumen gleicht dem fein unterteilten Quader unten.
            self._box_mit_sliver().export(str(ziel))

        monkeypatch.setattr(nv, "_vtk_vergroebern", spion)
        fein = trimesh.creation.box(extents=(4.0, 4.0, 4.0)).subdivide_to_size(0.25)
        stl = _schreibe(fein, tmp_path)
        ergebnis = vergroebere_fuer_nachweis(stl, tmp_path / "grob.stl", 2.0)
        assert len(aufrufe) == 1
        assert ergebnis.vergroebert
        knoten, flaechen = _lies_haut(ergebnis.pfad)
        assert trimesh.Trimesh(knoten, flaechen, process=False).is_watertight


class TestDerRueckfallWirdGemeldet:
    """An der Wippe fiel die Vergröberung still aus: `nachweis_am_netz` meldete nur, wenn sie
    gelang. Ein Rückfall auf die unvergröberte Haut kostet Minuten und gehört in den Bericht."""

    def test_gelungen_und_rueckfall_ergeben_einen_text(self):
        from voxwerk.validation.am_netz import _vergroeberungshinweis

        gelungen = VergroebertesNetz("a.stl", True, 1000, 100, 10.0, 10.0)
        rueckfall = VergroebertesNetz("a.stl", False, 1000, 1000, 10.0, 10.0, "Grund X")
        assert "vergröbert" in _vergroeberungshinweis(gelungen)
        text = _vergroeberungshinweis(rueckfall)
        assert "unverändert" in text and "Grund X" in text

    def test_ein_schon_grobes_netz_bleibt_still(self):
        from voxwerk.validation.am_netz import _vergroeberungshinweis

        assert _vergroeberungshinweis(VergroebertesNetz("a.stl", False, 90, 90, 1.0, 1.0)) == ""
