# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Exakte CAD-Körper für geschützte Bereiche und Offset (STL- und STEP-Weg).

Geprüft wird, was die Messungen der Spikes (`spikes/b2_offsetkoerper.py`,
`spikes/b4_step_ausgabe.py`) zusagen: Die Körper haben das Volumen der Rechnung,
die Zone wird am Bauteil abgeschnitten, das facettierte Netz bleibt dicht, und
der STEP-Körper ist gültig und hat das Volumen des Bauteils.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.postprocess.cad_koerper import (
    EINRUECKUNG_MM,
    eingerueckt,
    formen_aus_konfiguration,
    grund_gegen_kandidat,
    ohne_exakten_koerper,
    zonenform,
)

# Das Beispiel des Nutzers: Senkung 90 Grad von Ø 4 auf Ø 8 mm (2 mm tief), Offset 1 mm.
SENKUNG = {
    "mittelpunkt_mm": [0, 0, -1],
    "achse": [0, 0, 2],
    "innen_radius_anfang_mm": 2.0,
    "innen_radius_ende_mm": 4.0,
    "aussen_radius_anfang_mm": 3.0,
    "aussen_radius_ende_mm": 5.0,
    "laenge_mm": 2.0,
}


def _stumpf(r1: float, r2: float, h: float) -> float:
    return np.pi * h / 3.0 * (r1 * r1 + r1 * r2 + r2 * r2)


# --------------------------------------------------------------------------- #
# Warum ein STEP-Kandidat abgelehnt wird (14.11.2026)
# --------------------------------------------------------------------------- #


class TestGrundGegenKandidat:
    """Der Export sagte nur "ungültig oder im Volumen abweichend": Welche der beiden Bedingungen
    verletzt war und mit welchen Zahlen, stand nirgends. Ohne den Grund ließ sich ein Fehlschlag am
    x-Achse-Ergebnis nicht eingrenzen."""

    def test_ein_guter_kandidat_hat_keinen_grund(self) -> None:
        assert grund_gegen_kandidat(True, 1000.0, 1000.0) is None
        assert grund_gegen_kandidat(True, 960.0, 1000.0) is None  # knapp über 95 %
        assert grund_gegen_kandidat(True, 1009.0, 1000.0) is None  # knapp unter 101 %

    def test_ein_ungueltiger_koerper_wird_als_ungueltig_benannt(self) -> None:
        grund = grund_gegen_kandidat(False, 1000.0, 1000.0)
        assert grund is not None and "ungültig" in grund

    def test_zu_wenig_volumen_nennt_beide_zahlen(self) -> None:
        grund = grund_gegen_kandidat(True, 900.0, 1000.0)
        assert grund is not None
        assert "900" in grund and "1000" in grund and "unter" in grund

    def test_zu_viel_volumen_nennt_beide_zahlen(self) -> None:
        grund = grund_gegen_kandidat(True, 1100.0, 1000.0)
        assert grund is not None
        assert "1100" in grund and "1000" in grund and "über" in grund

    def test_ungueltig_geht_vor_dem_volumen(self) -> None:
        assert "ungültig" in grund_gegen_kandidat(False, 5.0, 1000.0)  # type: ignore[operator]


# --------------------------------------------------------------------------- #
# Ohne OpenCASCADE
# --------------------------------------------------------------------------- #


class TestZonenform:
    def test_hohlzylinder(self) -> None:
        f = zonenform(
            "loch",
            "hohlzylinder",
            {
                "mittelpunkt_mm": [1, 2, 3],
                "achse": [0, 0, 2],
                "innen_radius_mm": 2.5,
                "aussen_radius_mm": 5.5,
                "laenge_mm": 10,
            },
        )
        assert f.art == "hohlzylinder"
        assert np.allclose(f.achse, [0, 0, 1])
        assert f.volumen_mm3() == pytest.approx(np.pi * (5.5**2 - 2.5**2) * 10)

    def test_quader_aus_ecken(self) -> None:
        f = zonenform("kiste", "quader", {"unten_mm": [0, 0, 0], "oben_mm": [2, 3, 4]})
        assert np.allclose(f.mitte, [1, 1.5, 2])
        assert np.allclose(f.kanten_mm, [2, 3, 4])
        assert f.volumen_mm3() == pytest.approx(24.0)

    def test_quader_gedreht(self) -> None:
        achsen = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]
        f = zonenform(
            "k", "quader", {"mittelpunkt_mm": [0, 0, 0], "achsen": achsen, "kanten_mm": [1, 2, 3]}
        )
        assert f.volumen_mm3() == pytest.approx(6.0)

    def test_hohlkegel(self) -> None:
        """Schale um eine Senkung: Kegelstumpf außen minus Kegelstumpf innen."""
        f = zonenform("senkung", "hohlkegel", SENKUNG)
        assert f.art == "hohlkegel"
        assert np.allclose(f.achse, [0, 0, 1])
        assert f.volumen_mm3() == pytest.approx(_stumpf(3, 5, 2) - _stumpf(2, 4, 2))

    @pytest.mark.parametrize("art", ["zylinder", "kegel", "ebene", "markerdatei"])
    def test_flaechenarten_ergeben_keinen_koerper(self, art: str) -> None:
        with pytest.raises(ValueError, match="einem Hohlkegel, einer Vertiefung oder einem Quader"):
            zonenform("x", art, {})


class TestNurExakteArten:
    """Eine Flächenschale hat keinen exakten Körper; die anderen Zonen bleiben exakt (27.11.2026).

    Vorher warf `zonenform` für sie einen Fehler, und damit kamen **alle** Zonen aus den Voxeln.
    """

    @staticmethod
    def _konfiguration():
        from types import SimpleNamespace

        def zone(name, art, werte):
            return SimpleNamespace(name=name, auswahl=SimpleNamespace(art=art, werte=werte))

        schale = {"eckpunkte_mm": [[0, 0, 0], [1, 0, 0], [0, 1, 0]], "dreiecke": [[0, 1, 2]]}
        return SimpleNamespace(
            geschuetzt=[
                zone("senkung", "hohlkegel", SENKUNG),
                zone("woelbung", "flaechenschale", {**schale, "dicke_mm": 1.0}),
                zone("kiste", "quader", {"unten_mm": [0, 0, 0], "oben_mm": [2, 3, 4]}),
            ]
        )

    def test_die_flaechenschale_wird_uebergangen(self) -> None:
        formen = formen_aus_konfiguration(self._konfiguration())
        assert [f.name for f in formen] == ["senkung", "kiste"]

    def test_ihr_name_wird_genannt(self) -> None:
        assert ohne_exakten_koerper(self._konfiguration()) == ["woelbung"]


class TestEinrueckung:
    def test_hohlzylinder_wird_duenner_und_kuerzer(self) -> None:
        f = zonenform(
            "loch",
            "hohlzylinder",
            {
                "mittelpunkt_mm": [0, 0, 0],
                "achse": [0, 1, 0],
                "innen_radius_mm": 2.5,
                "aussen_radius_mm": 5.5,
                "laenge_mm": 25,
            },
        )
        e = eingerueckt(f)
        assert e.innen_mm == pytest.approx(2.5 + EINRUECKUNG_MM)
        assert e.aussen_mm == pytest.approx(5.5 - EINRUECKUNG_MM)
        assert e.laenge_mm == pytest.approx(25 - 2 * EINRUECKUNG_MM)

    def test_hohlkegel_wird_duenner_und_kuerzer(self) -> None:
        """Radial um die Einrückung nach innen, an beiden Enden um sie kürzer; die Radien gelten
        an den neuen Enden (Kegel, nicht Zylinder)."""
        e = eingerueckt(zonenform("senkung", "hohlkegel", SENKUNG))
        s = EINRUECKUNG_MM
        assert e.laenge_mm == pytest.approx(2.0 - 2 * s)
        # Innen 2 -> 4 über 2 mm, also Steigung 1: an den neuen Enden 2 + s und 4 - s
        assert e.innen_mm == pytest.approx(2.0 + s + s)
        assert e.innen_ende_mm == pytest.approx(4.0 - s + s)
        assert e.aussen_mm == pytest.approx(3.0 + s - s)
        assert e.aussen_ende_mm == pytest.approx(5.0 - s - s)

    def test_quader_wird_kleiner(self) -> None:
        f = zonenform("k", "quader", {"unten_mm": [0, 0, 0], "oben_mm": [2, 3, 4]})
        assert np.allclose(eingerueckt(f).kanten_mm, np.array([2, 3, 4]) - 2 * EINRUECKUNG_MM)

    def test_zu_duenne_zone_wird_gemeldet(self) -> None:
        f = zonenform("duenn", "quader", {"unten_mm": [0, 0, 0], "oben_mm": [5, 5, 0.08]})
        with pytest.raises(ValueError, match="zu dünn"):
            eingerueckt(f)


# --------------------------------------------------------------------------- #
# Mit OpenCASCADE
# --------------------------------------------------------------------------- #

pytest.importorskip("OCP", reason="OpenCASCADE (cadquery-ocp-novtk) ist nicht installiert")
trimesh = pytest.importorskip("trimesh")

from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox  # noqa: E402
from OCP.gp import gp_Pnt  # noqa: E402

from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem  # noqa: E402
from voxwerk.postprocess.cad_koerper import (  # noqa: E402
    exakte_zone,
    exportiere_step,
    facettiere,
    facettierter_koerper,
    in_die_bohrung_verlaengert,
    ist_gueltig,
    lies_step_koerper,
    volumen,
    zonen_fuer_netz,
    zonenkoerper,
)


def _kiste_ocp(unten, oben):
    unten, oben = np.asarray(unten, float), np.asarray(oben, float)
    return BRepPrimAPI_MakeBox(gp_Pnt(*unten), gp_Pnt(*oben)).Shape()


def _system() -> Druckkoordinatensystem:
    return Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "probe")


HOHL = {
    "mittelpunkt_mm": [20, 20, 10],
    "achse": [0, 0, 1],
    "innen_radius_mm": 3.0,
    "aussen_radius_mm": 6.0,
    "laenge_mm": 10,
}


class TestKoerper:
    def test_hohlkegel_hat_das_volumen_der_rechnung(self) -> None:
        f = zonenform("s", "hohlkegel", SENKUNG)
        assert volumen(zonenkoerper(f)) == pytest.approx(f.volumen_mm3(), rel=1e-9)

    def test_hohlkegel_liegt_richtig(self) -> None:
        """Der Körper reicht von z = -2 bis 0 und außen bis r = 5 (oberes Ende)."""
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib

        kiste = Bnd_Box()
        BRepBndLib.Add_s(zonenkoerper(zonenform("s", "hohlkegel", SENKUNG)), kiste)
        unten, oben = kiste.CornerMin(), kiste.CornerMax()
        x0, z0, x1, z1 = unten.X(), unten.Z(), oben.X(), oben.Z()
        assert (z0, z1) == (pytest.approx(-2.0, abs=1e-6), pytest.approx(0.0, abs=1e-6))
        assert (x0, x1) == (pytest.approx(-5.0, abs=1e-6), pytest.approx(5.0, abs=1e-6))

    def test_hohlzylinder_hat_das_volumen_der_rechnung(self) -> None:
        f = zonenform("h", "hohlzylinder", HOHL)
        assert volumen(zonenkoerper(f)) == pytest.approx(f.volumen_mm3(), rel=1e-9)

    def test_voller_zylinder(self) -> None:
        f = zonenform("h", "hohlzylinder", {**HOHL, "innen_radius_mm": 0.0})
        assert volumen(zonenkoerper(f)) == pytest.approx(np.pi * 36 * 10, rel=1e-9)

    def test_achsparalleler_quader(self) -> None:
        f = zonenform("k", "quader", {"unten_mm": [1, 2, 3], "oben_mm": [4, 6, 9]})
        assert volumen(zonenkoerper(f)) == pytest.approx(3 * 4 * 6, rel=1e-9)

    def test_gedrehter_quader_und_seine_lage(self) -> None:
        w = np.sqrt(0.5)
        achsen = [[w, w, 0], [-w, w, 0], [0, 0, 1]]
        f = zonenform(
            "k",
            "quader",
            {"mittelpunkt_mm": [10, 10, 10], "achsen": achsen, "kanten_mm": [4, 2, 6]},
        )
        k = zonenkoerper(f)
        assert volumen(k) == pytest.approx(48.0, rel=1e-9)
        netz = facettiere(k)
        assert np.allclose(netz.bounds.mean(axis=0), [10, 10, 10], atol=1e-6)

    def test_linkshaendige_achsen_ergeben_denselben_koerper(self) -> None:
        achsen = [[1, 0, 0], [0, 0, 1], [0, 1, 0]]  # Determinante -1
        f = zonenform(
            "k",
            "quader",
            {"mittelpunkt_mm": [5, 5, 5], "achsen": achsen, "kanten_mm": [2, 3, 4]},
        )
        k = zonenkoerper(f)
        assert volumen(k) == pytest.approx(24.0, rel=1e-9)
        assert np.allclose(facettiere(k).bounds, [[4, 3, 3.5], [6, 7, 6.5]], atol=1e-6)


class TestExakteZone:
    cad = _kiste_ocp([0, 0, 0], [40, 40, 20])

    def test_ganz_im_bauteil(self) -> None:
        f = zonenform("h", "hohlzylinder", HOHL)
        z = exakte_zone(self.cad, f)
        assert volumen(z) == pytest.approx(f.volumen_mm3(), rel=1e-9)

    def test_ragt_aus_dem_bauteil_wird_abgeschnitten(self) -> None:
        f = zonenform("k", "quader", {"unten_mm": [30, 10, 5], "oben_mm": [50, 20, 15]})
        z = exakte_zone(self.cad, f)
        assert volumen(z) == pytest.approx(10 * 10 * 10, rel=1e-9)

    def test_ausserhalb_gibt_none(self) -> None:
        f = zonenform("k", "quader", {"unten_mm": [100, 100, 100], "oben_mm": [110, 110, 110]})
        assert exakte_zone(self.cad, f) is None


class TestFacettieren:
    def test_netz_ist_dicht_und_nahe_am_exakten_volumen(self) -> None:
        f = zonenform("h", "hohlzylinder", HOHL)
        netz = facettiere(zonenkoerper(f))
        assert netz.is_watertight
        assert netz.volume == pytest.approx(f.volumen_mm3(), rel=3e-3)

    def test_facettierter_koerper_mit_hohlraum(self) -> None:
        aussen = trimesh.creation.box(extents=(10, 10, 10))
        hohl = trimesh.creation.box(extents=(2, 2, 2))
        netz = trimesh.boolean.difference([aussen, hohl], engine="manifold")
        k = facettierter_koerper(np.asarray(netz.vertices), np.asarray(netz.faces))
        assert ist_gueltig(k)
        assert volumen(k) == pytest.approx(1000.0 - 8.0, rel=1e-6)


class TestStlWeg:
    def test_zonen_fuer_netz(self) -> None:
        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("h", "hohlzylinder", HOHL)]
        geschuetzt, ausgespart, ersatz, warnungen = zonen_fuer_netz(cad, formen, _system())
        assert geschuetzt.is_watertight and ausgespart.is_watertight
        assert ausgespart.volume < geschuetzt.volume
        assert not warnungen

    @pytest.mark.parametrize("innen_mm", [2.5, 2.6])
    def test_die_bohrungswand_entsteht_nur_einmal(self, innen_mm) -> None:
        """Motorhalter (22.12.2026): Die Zone war schon aus dem STEP geschnitten und wurde am
        zerlegten CAD noch einmal geschnitten. Die Wand lag doppelt da, mit verschiedenen
        Dreiecken, und das Netz war dort undicht."""
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
        from OCP.gp import gp_Ax2, gp_Dir

        from voxwerk.postprocess.boolean import ist_dicht_nach_stl, setze_cad_wieder_ein

        cad, formen = _kiste_ocp([0, -13, 0], [50, 13, 14]), []
        for i, (x, y) in enumerate([(8, 7), (8, -7), (30, 0)]):
            loch = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, 0), gp_Dir(0, 0, 1)), 2.6, 14.0)
            cad = BRepAlgoAPI_Cut(cad, loch.Shape()).Shape()
            werte = HOHL | {
                "mittelpunkt_mm": [x, y, 7],
                "innen_radius_mm": innen_mm,
                "aussen_radius_mm": 4.6,
                "laenge_mm": 14,
            }
            formen.append(zonenform(f"r{i}", "hohlzylinder", werte))
        system = _system()
        cad_netz = system.netz_hin(facettiere(cad))
        zonen, ausgespart, ersatz, _ = zonen_fuer_netz(cad, formen, system)
        # Ein Entwurf, der nur einen Teil füllt und schräg durch die Bohrungen läuft.
        entwurf = trimesh.creation.box(extents=(60, 9, 9))
        entwurf.apply_transform(trimesh.transformations.rotation_matrix(0.3, [1, 2, 3]))
        entwurf.apply_translation(cad_netz.bounds.mean(axis=0))
        fertig = setze_cad_wieder_ein(
            entwurf, cad_netz, zonen, ausgespart=ausgespart, geschuetzt_ersatz=ersatz
        )
        assert ist_dicht_nach_stl(fertig)
        # Alles liegt im CAD, und jeder Ring ist bis zur Bohrungswand voll da.
        assert fertig.difference(cad_netz).volume < 1e-3
        ringe = zonen.intersection(cad_netz)
        assert ringe.volume == pytest.approx(3 * np.pi * (4.6**2 - 2.6**2) * 14, rel=0.005)
        assert ringe.difference(fertig).volume < 1e-3

    def test_die_innenwand_wird_nur_in_eine_leere_bohrung_verlaengert(self) -> None:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
        from OCP.gp import gp_Ax2, gp_Dir

        loch = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 2.6, 14.0)
        voll = _kiste_ocp([-10, -10, 0], [10, 10, 14])
        cad = BRepAlgoAPI_Cut(voll, loch.Shape()).Shape()
        werte = HOHL | {
            "mittelpunkt_mm": [0, 0, 7],
            "innen_radius_mm": 2.6,
            "aussen_radius_mm": 4.6,
            "laenge_mm": 14,
        }
        form = zonenform("r", "hohlzylinder", werte)
        weiter = in_die_bohrung_verlaengert(cad, form)
        assert weiter is not None
        assert weiter.innen_mm == pytest.approx(2.6 - EINRUECKUNG_MM)
        assert (weiter.aussen_mm, weiter.laenge_mm) == (4.6, 14)
        assert in_die_bohrung_verlaengert(voll, form) is None  # dahinter liegt Material
        kegel = {
            "mittelpunkt_mm": [0, 0, 7],
            "achse": [0, 0, 1],
            "innen_radius_anfang_mm": 1.0,
            "innen_radius_ende_mm": 2.6,
            "aussen_radius_anfang_mm": 4.0,
            "aussen_radius_ende_mm": 5.0,
            "laenge_mm": 14,
        }
        weiter = in_die_bohrung_verlaengert(cad, zonenform("k", "hohlkegel", kegel))
        assert weiter is not None
        assert weiter.innen_mm == pytest.approx(1.0 - EINRUECKUNG_MM)
        assert weiter.innen_ende_mm == pytest.approx(2.6 - EINRUECKUNG_MM)
        quader = zonenform("q", "quader", {"unten_mm": [0] * 3, "oben_mm": [5] * 3})
        assert in_die_bohrung_verlaengert(cad, quader) is None

    def test_zone_ausserhalb_wird_gemeldet(self) -> None:
        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("weit", "quader", {"unten_mm": [100] * 3, "oben_mm": [110] * 3})]
        geschuetzt, ausgespart, ersatz, warnungen = zonen_fuer_netz(cad, formen, _system())
        assert geschuetzt is None and ausgespart is None
        assert any("weit" in w for w in warnungen)


class TestStepWeg:
    def _netz(self):
        # Das optimierte Netz: ein Quader, in dem die Zone ein Loch gelassen hat.
        aussen = trimesh.creation.box(extents=(40, 40, 20))
        aussen.apply_translation([20, 20, 10])
        loch = trimesh.creation.cylinder(radius=4.5, height=10, sections=96)
        loch.apply_translation([20, 20, 10])
        return trimesh.boolean.difference([aussen, loch], engine="manifold")

    def test_schreibt_einen_gueltigen_koerper_mit_dem_bauteilvolumen(self, tmp_path) -> None:
        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("h", "hohlzylinder", HOHL)]
        ziel = tmp_path / "ergebnis.step"
        kenn = exportiere_step(self._netz(), cad, formen, _system(), ziel)
        assert ziel.is_file() and kenn["groesse_mb"] > 0.0
        # Loch (r 4,5) ist von der Zone (r 3 bis 6) umschlossen: Das Ergebnis fuellt
        # den Ring wieder, nur die Bohrung (r 3) bleibt frei.
        erwartet = 40 * 40 * 20 - np.pi * 3.0**2 * 10
        assert kenn["volumen_mm3"] == pytest.approx(erwartet, rel=5e-3)
        wieder = lies_step_koerper(ziel)
        assert ist_gueltig(wieder)
        assert volumen(wieder) == pytest.approx(kenn["volumen_mm3"], rel=1e-9)

    def test_ein_netz_das_ueber_das_cad_hinausragt_wird_nicht_abgelehnt(self, tmp_path) -> None:
        """Dünne Platte: Das Netz steht außen über das CAD hinaus, der Schnitt nimmt mehr als 5 %
        weg. Am x-Achse-Bauteil (14.11.2026) waren es 5,8 %, und der Export scheiterte an der
        Volumenprüfung, obwohl der Körper gültig war und mit dem STL auf 0,06 % übereinstimmte.
        Die Erwartung rechnet den Schnitt mit dem CAD seither ein."""
        cad = _kiste_ocp([0, 0, 0], [40, 40, 4])
        netz = trimesh.creation.box(extents=(42, 42, 4.8))  # 1 mm seitlich, 0,4 mm oben/unten über
        netz.apply_translation([20, 20, 2])
        assert netz.volume * 0.95 > 40 * 40 * 4  # nach der alten Erwartung wäre es abgelehnt
        kenn = exportiere_step(netz, cad, [], _system(), tmp_path / "platte.step")
        assert kenn["volumen_mm3"] == pytest.approx(40 * 40 * 4, rel=5e-3)

    def test_die_zonenwand_bleibt_eine_exakte_zylinderflaeche(self, tmp_path) -> None:
        from OCP.BRep import BRep_Tool
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS

        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("h", "hohlzylinder", HOHL)]
        ziel = tmp_path / "ergebnis.step"
        exportiere_step(self._netz(), cad, formen, _system(), ziel)
        arten = []
        explorer = TopExp_Explorer(lies_step_koerper(ziel), TopAbs_FACE)
        while explorer.More():
            flaeche = TopoDS.Face(explorer.Current())
            explorer.Next()
            arten.append(BRep_Tool.Surface_s(flaeche).DynamicType().Name())
        assert "Geom_CylindricalSurface" in arten


class TestReparatur:
    """Die Reparatur des facettierten Körpers (`ShapeFix_Shape`) kostet bei 0,8 mm 53 s.

    Gemessen: Ohne sie ist das Ergebnis gleich (Volumen und Flächenzahl bis auf die
    Stelle). Der Export versucht es deshalb zuerst ohne und wiederholt mit Reparatur,
    wenn der Körper ungültig ist oder das Volumen nicht stimmt.
    """

    def _args(self, tmp_path):
        aussen = trimesh.creation.box(extents=(40, 40, 20))
        aussen.apply_translation([20, 20, 10])
        loch = trimesh.creation.cylinder(radius=4.5, height=10, sections=96)
        loch.apply_translation([20, 20, 10])
        netz = trimesh.boolean.difference([aussen, loch], engine="manifold")
        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("h", "hohlzylinder", HOHL)]
        return netz, cad, formen, _system(), tmp_path / "e.step"

    def test_ohne_und_mit_reparatur_gleiches_volumen(self, tmp_path) -> None:
        netz, cad, formen, system, ziel = self._args(tmp_path)
        ohne = exportiere_step(netz, cad, formen, system, ziel, reparieren=False)
        mit = exportiere_step(netz, cad, formen, system, ziel, reparieren=True)
        assert ohne["volumen_mm3"] == pytest.approx(mit["volumen_mm3"], rel=1e-6)

    def test_ungueltig_wird_mit_reparatur_wiederholt(self, tmp_path, monkeypatch) -> None:
        from voxwerk.postprocess import cad_koerper as modul

        aufrufe: list[bool] = []
        echt = modul.facettierter_koerper

        def merke(knoten, dreiecke, reparieren=True, ebenen=None):
            aufrufe.append(reparieren)
            return echt(knoten, dreiecke, reparieren, ebenen)

        erster_aufruf = [True]
        echt_gueltig = modul.ist_gueltig

        def gueltig(form):
            if erster_aufruf[0]:
                erster_aufruf[0] = False
                return False  # das erste Ergebnis gilt als ungueltig
            return echt_gueltig(form)

        monkeypatch.setattr(modul, "facettierter_koerper", merke)
        monkeypatch.setattr(modul, "ist_gueltig", gueltig)
        netz, cad, formen, system, ziel = self._args(tmp_path)
        meldungen: list[str] = []
        modul.exportiere_step(netz, cad, formen, system, ziel, meldungen.append)
        assert aufrufe == [False, True]
        assert any("Reparatur" in m for m in meldungen)

    def test_erzwungene_reparatur_rechnet_nur_einmal(self, tmp_path, monkeypatch) -> None:
        from voxwerk.postprocess import cad_koerper as modul

        aufrufe: list[bool] = []
        echt = modul.facettierter_koerper

        def merke(knoten, dreiecke, reparieren=True, ebenen=None):
            aufrufe.append(reparieren)
            return echt(knoten, dreiecke, reparieren, ebenen)

        monkeypatch.setattr(modul, "facettierter_koerper", merke)
        netz, cad, formen, system, ziel = self._args(tmp_path)
        modul.exportiere_step(netz, cad, formen, system, ziel, reparieren=True)
        assert aufrufe == [True]


class TestAufloesung:
    """Netzvereinfachung vor dem STEP-Export (`aufloesung_mm`)."""

    def _args(self, tmp_path):
        aussen = trimesh.creation.box(extents=(40, 40, 20)).subdivide().subdivide()
        aussen.apply_translation([20, 20, 10])
        loch = trimesh.creation.cylinder(radius=4.5, height=10, sections=128)
        loch.apply_translation([20, 20, 10])
        netz = trimesh.boolean.difference([aussen, loch], engine="manifold")
        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("h", "hohlzylinder", HOHL)]
        return netz, cad, formen, _system(), tmp_path / "e.step"

    def test_weniger_dreiecke_gleiches_bauteil(self, tmp_path) -> None:
        netz, cad, formen, system, ziel = self._args(tmp_path)
        voll = exportiere_step(netz, cad, formen, system, ziel, aufloesung_mm=0.0, ebenen=False)
        grob = exportiere_step(netz, cad, formen, system, ziel, aufloesung_mm=0.05, ebenen=False)
        assert grob["dreiecke_nachher"] < grob["dreiecke_vorher"]
        assert voll["dreiecke_nachher"] == voll["dreiecke_vorher"]
        assert grob["flaechen"] < voll["flaechen"]
        assert grob["volumen_mm3"] == pytest.approx(voll["volumen_mm3"], rel=2e-3)
        assert grob["abweichung_mm"] <= 0.05 + 1e-9

    def test_ohne_angabe_keine_vereinfachung(self, tmp_path) -> None:
        netz, cad, formen, system, ziel = self._args(tmp_path)
        kenn = exportiere_step(netz, cad, formen, system, ziel)
        assert kenn["dreiecke_nachher"] == kenn["dreiecke_vorher"]


class TestEbenenFlaechen:
    """Dreiecke in einer Ebene werden **eine** CAD-Fläche (Stufe B)."""

    def _flaechen(self, form):
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS

        e = TopExp_Explorer(form, TopAbs_FACE)
        while e.More():
            yield TopoDS.Face(e.Current())
            e.Next()

    def _anzahl(self, form, typ: str) -> int:
        from OCP.BRep import BRep_Tool

        return sum(
            1 for f in self._flaechen(form) if BRep_Tool.Surface_s(f).DynamicType().Name() == typ
        )

    def _loecher(self, flaeche) -> int:
        from OCP.TopAbs import TopAbs_WIRE
        from OCP.TopExp import TopExp_Explorer

        e = TopExp_Explorer(flaeche, TopAbs_WIRE)
        n = 0
        while e.More():
            n += 1
            e.Next()
        return n

    def test_kiste_wird_zu_sechs_flaechen(self) -> None:
        from voxwerk.postprocess.cad_koerper import ebenen_fuer_koerper

        k = trimesh.creation.box(extents=(10, 20, 30)).subdivide().subdivide()
        knoten, ebenen = ebenen_fuer_koerper(np.asarray(k.vertices), k)
        koerper = facettierter_koerper(knoten, np.asarray(k.faces), ebenen=ebenen)
        assert ist_gueltig(koerper)
        assert volumen(koerper) == pytest.approx(6000.0, rel=1e-9)
        assert sum(1 for _ in self._flaechen(koerper)) == 6
        assert self._anzahl(koerper, "Geom_Plane") == 6

    def test_platte_mit_loch_hat_eine_obere_flaeche_mit_loch(self) -> None:
        from voxwerk.postprocess.cad_koerper import ebenen_fuer_koerper

        platte = trimesh.creation.box(extents=(40, 40, 4))
        loch = trimesh.creation.cylinder(radius=6, height=10, sections=48)
        k = trimesh.boolean.difference([platte, loch], engine="manifold")
        knoten, ebenen = ebenen_fuer_koerper(np.asarray(k.vertices), k, mindestflaeche_mm2=1.0)
        koerper = facettierter_koerper(knoten, np.asarray(k.faces), ebenen=ebenen)
        assert ist_gueltig(koerper)
        assert volumen(koerper) == pytest.approx(k.volume, rel=1e-6)
        mit_loch = [f for f in self._flaechen(koerper) if self._loecher(f) == 2]
        assert len(mit_loch) == 2  # oben und unten
        # oben, unten, vier Seiten und je eine ebene Wandfläche je Facette des Lochs
        assert self._anzahl(koerper, "Geom_Plane") == 6 + 48

    def test_ohne_ebenen_bleibt_alles_dreiecke(self) -> None:
        k = trimesh.creation.box(extents=(10, 20, 30)).subdivide()
        koerper = facettierter_koerper(np.asarray(k.vertices), np.asarray(k.faces))
        assert sum(1 for _ in self._flaechen(koerper)) == len(k.faces)

    def test_die_ebenen_aendern_das_volumen_hoechstens_um_die_toleranz(self) -> None:
        from voxwerk.postprocess.cad_koerper import ebenen_fuer_koerper
        from voxwerk.postprocess.ebenen import EBENEN_TOLERANZ_MM

        rng = np.random.default_rng(3)
        k = trimesh.creation.box(extents=(40, 40, 20)).subdivide().subdivide()
        k.vertices += rng.normal(scale=0.004, size=k.vertices.shape)
        knoten, ebenen = ebenen_fuer_koerper(np.asarray(k.vertices), k)
        koerper = facettierter_koerper(knoten, np.asarray(k.faces), ebenen=ebenen)
        assert ist_gueltig(koerper)
        assert (
            abs(volumen(koerper) - k.volume) <= 2.0 * (40 * 40 + 80 * 20 * 2) * EBENEN_TOLERANZ_MM
        )

    def test_export_mit_ebenen_hat_weniger_flaechen_und_gleiches_volumen(self, tmp_path) -> None:
        aussen = trimesh.creation.box(extents=(40, 40, 20)).subdivide().subdivide()
        aussen.apply_translation([20, 20, 10])
        loch = trimesh.creation.cylinder(radius=4.5, height=10, sections=128)
        loch.apply_translation([20, 20, 10])
        netz = trimesh.boolean.difference([aussen, loch], engine="manifold")
        cad = _kiste_ocp([0, 0, 0], [40, 40, 20])
        formen = [zonenform("h", "hohlzylinder", HOHL)]
        ohne = exportiere_step(netz, cad, formen, _system(), tmp_path / "a.step", ebenen=False)
        mit = exportiere_step(netz, cad, formen, _system(), tmp_path / "b.step", ebenen=True)
        assert mit["flaechen"] < ohne["flaechen"]
        assert mit["volumen_mm3"] == pytest.approx(ohne["volumen_mm3"], rel=2e-3)
