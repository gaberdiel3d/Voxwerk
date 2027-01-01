# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehachse und 0°-Punkt an Teilen ohne Bohrung (Nutzer, 01.01.2027).

Testteil: Scheibe r = 20, 10 hoch, Mitte (30, 40), darauf ein Kegelstumpf 10 -> 5, 8 hoch, und am
Rand bei 90° eine eckige Kerbe 6 breit und 4 tief.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("OCP")

from voxwerk.geometry_in.laden import lade_geometrie  # noqa: E402
from voxwerk.ui.bezug import achse_unter_klick, punkt_unter_klick, scharfe_kanten  # noqa: E402
from voxwerk.ui.flaechen import naechstes_dreieck, sammle_flaechenwissen  # noqa: E402
from voxwerk.ui.messen import baue_kanten  # noqa: E402

M = np.array([30.0, 40.0, 0.0])
RAND_KERBE = float(np.sqrt(20.0**2 - 3.0**2))


def baue_knauf(pfad):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from voxwerk.postprocess.cad_koerper import schreibe_step

    hoch = gp_Dir(0, 0, 1)
    scheibe = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(30, 40, 0), hoch), 20, 10).Shape()
    kegel = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(30, 40, 10), hoch), 10, 5, 8).Shape()
    kerbe = BRepPrimAPI_MakeBox(gp_Pnt(27, 56, -1), 6, 20, 30).Shape()
    form = BRepAlgoAPI_Fuse(scheibe, kegel).Shape()
    schreibe_step(BRepAlgoAPI_Cut(form, kerbe).Shape(), pfad)
    return pfad


@pytest.fixture(scope="module", params=["step", "stl"])
def knauf(request, tmp_path_factory):
    g = lade_geometrie(baue_knauf(tmp_path_factory.mktemp("knauf") / "knauf.step"))
    p, d = np.asarray(g.netz.vertices), np.asarray(g.netz.faces)
    cad = {"flaechennummer": g.flaechennummer, "flaechenart": g.flaechenart}
    wissen = sammle_flaechenwissen(p, d, **(cad if request.param == "step" else {}))
    return p, d, wissen, scharfe_kanten(p, d, baue_kanten(d, wissen.marken))


def _suche(suche, knauf, ort):
    p, d, wissen, kanten = knauf
    ort = M + np.asarray(ort, dtype=float)
    return suche(p, d, naechstes_dreieck(p, d, ort), ort, wissen, kanten, 0.5)


def _am_rand(r, grad, z):
    w = np.radians(grad)
    return (r * np.cos(w), r * np.sin(w), z)


class TestAchse:
    @pytest.mark.parametrize(
        ("ort", "name"),
        [
            (_am_rand(20, -60, 5), "Runde Außenfläche"),
            (_am_rand(7.5, 20, 14), "Kegel"),
            (_am_rand(5, 20, 18), "Runde Kante"),  # ganzer Kreis
            (_am_rand(20, -60, 0), "Runde Kante"),  # Kreis mit Lücke an der Kerbe
        ],
    )
    def test_alles_runde_gibt_die_achse(self, knauf, ort, name):
        b = _suche(achse_unter_klick, knauf, ort)
        assert b.name == name
        assert np.allclose(b.punkt_mm[:2], M[:2], atol=0.03)
        assert abs(b.achse[2]) == pytest.approx(1.0, abs=1e-4)
        assert (b.segmente is not None) == (name == "Runde Kante")

    @pytest.mark.parametrize("ort", [(15, 0, 10), (-3, 18, 5), (0, 16, 10), (0, 0, 18)])
    def test_ebene_flaechen_und_gerade_kanten_geben_keine(self, knauf, ort):
        assert _suche(achse_unter_klick, knauf, ort) is None


class TestPunkt:
    @pytest.mark.parametrize(
        ("ort", "name", "punkt"),
        [
            ((-3, 16, 10), "Ecke", (-3, 16, 10)),
            ((-2.8, 16.1, 10), "Ecke", (-3, 16, 10)),  # knapp daneben
            ((1.5, 16, 10), "Kante", (0, 16, 10)),  # ihre Mitte
            ((1.5, 16, 5), "Fläche", (0, 16, 5)),  # ihre Mitte
            (_am_rand(5, 20, 18), "Runde Kante", (0, 0, 18)),
            (_am_rand(20, -60, 5), "Runde Außenfläche", None),
        ],
    )
    def test_ecke_kante_flaeche(self, knauf, ort, name, punkt):
        b = _suche(punkt_unter_klick, knauf, ort)
        assert b.name == name
        if punkt is not None:
            assert np.allclose(b.punkt_mm, M + np.array(punkt), atol=0.03)

    def test_eine_naht_ist_keine_kante(self):
        """Eine Bohrung besteht im CAD oft aus zwei Hälften; ihre Naht wählt niemand aus."""
        import trimesh

        rohr = trimesh.creation.cylinder(10.0, 20.0, sections=32)
        p, d = np.asarray(rohr.vertices), np.asarray(rohr.faces)
        mitte = p[d].mean(axis=1)
        nummer = np.where(np.abs(mitte[:, 2]) > 9.99, np.sign(mitte[:, 2]) + 3, mitte[:, 1] > 0)
        wissen = sammle_flaechenwissen(p, d, flaechennummer=nummer.astype(int))
        kanten = scharfe_kanten(p, d, baue_kanten(d, wissen.marken))
        for ort in ((10.0, 0.0, 0.0), (10.0, 0.0, 9.9)):
            ort = np.array(ort)
            b = punkt_unter_klick(p, d, naechstes_dreieck(p, d, ort), ort, wissen, kanten, 0.5)
            assert b.name not in ("Kante", "Ecke")
