"""Die Flächen kommen aus dem CAD, nicht aus einem Knickwinkel.

**Woher die Idee kam.** Der Nutzer gab zwei offene CAD-Programme als
Anregung (24.10.2026). Extrudo führt vom Geometriekern bis in den
Viewer `faceRanges` -- je CAD-Fläche einen Bereich von Dreiecken, mit
bleibender Kennung. "Welche Fläche liegt unter dem Zeiger" ist dort ein
Indexzugriff.

**Wir hatten diese Information und warfen sie weg.** Gmsh vernetzt das
STEP und kennt dabei seine Flächen; geschrieben wurde aber ein STL, und
das kennt nur Dreiecke. Die Oberfläche suchte die Flächen danach wieder
zusammen -- über den Winkel zwischen Nachbardreiecken, mit einer
Schwelle von 25 Grad.

Gemessen am Testteil: Das MSH derselben Rechnung trägt **9 Flächen**,
und es sind genau die des Bauteils.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from strukturoptimierer.ui.flaechen import sammle_flaechenwissen

WURZEL = Path(__file__).resolve().parents[1]
TEIL = WURZEL / "examples" / "Test 1.step"

gmsh_da = pytest.importorskip("trimesh") and TEIL.is_file()
pytestmark = pytest.mark.skipif(not TEIL.is_file(), reason="Das Testteil fehlt.")


@pytest.fixture(scope="module")
def geladen():
    """Einmal je Modul -- das Vernetzen kostet Sekunden."""
    from strukturoptimierer.geometry_in.laden import lade_geometrie

    grund = _gmsh_grund()
    if grund:
        pytest.skip(grund)
    return lade_geometrie(TEIL)


def _gmsh_grund() -> str | None:
    from strukturoptimierer.validation.gmsh import gmsh_benutzbar

    return gmsh_benutzbar()


class TestDasSTEPBringtSeineFlaechenMit:
    def test_je_dreieck_eine_flaechennummer(self, geladen):
        assert geladen.flaechennummer is not None
        assert len(geladen.flaechennummer) == len(geladen.netz.faces)

    def test_es_sind_die_neun_flaechen_des_bauteils(self, geladen):
        """Drei Bohrungen, zwei Seiten, zwei Stirnflächen, oben und unten."""
        assert int(geladen.flaechennummer.max()) + 1 == 9

    def test_das_netz_bleibt_brauchbar(self, geladen):
        """`process=False` darf die Dreiecke nicht verschieben -- sonst
        passten die Nummern nicht mehr --, das Netz muss aber trotzdem
        geschlossen sein."""
        assert geladen.netz.is_watertight
        assert geladen.netz.volume > 0.0

    def test_das_volumen_stimmt_mit_dem_cad_kern(self, geladen):
        assert geladen.netz.volume == pytest.approx(geladen.cad_volumen_mm3, rel=0.01)


class TestDieBohrungenSindEigeneFlaechen:
    def test_die_kleinen_loecher_haben_den_richtigen_radius(self, geladen):
        """Die Wahrheit steht in `examples/test1_kragarm.yaml`, von Hand
        aus der STEP-Datei abgelesen: zwei Löcher r = 2,5, Länge 25."""
        from strukturoptimierer.ui.flaechen import finde_zylinder, naechstes_dreieck

        punkte = np.asarray(geladen.netz.vertices, dtype=np.float64)
        dreiecke = np.asarray(geladen.netz.faces, dtype=np.int64)
        wissen = sammle_flaechenwissen(punkte, dreiecke, flaechennummer=geladen.flaechennummer)
        # Die Wandung des unteren Schraubenlochs.
        zelle = naechstes_dreieck(punkte, dreiecke, np.array([12.5, 12.5, 15.0]))
        fund = finde_zylinder(punkte, dreiecke, zelle, wissen=wissen)
        assert fund.radius_mm == pytest.approx(2.5, abs=0.05)
        assert fund.laenge_mm == pytest.approx(25.0, abs=0.5)


class TestDerVorratKostetNichtsMehr:
    def test_mit_cad_flaechen_wird_nichts_gerechnet(self, geladen):
        punkte = np.asarray(geladen.netz.vertices, dtype=np.float64)
        dreiecke = np.asarray(geladen.netz.faces, dtype=np.int64)
        wissen = sammle_flaechenwissen(punkte, dreiecke, flaechennummer=geladen.flaechennummer)
        assert wissen.aus_dem_cad
        assert np.array_equal(wissen.marken, geladen.flaechennummer)

    def test_ohne_sie_wird_der_knickwinkel_genommen(self, geladen):
        punkte = np.asarray(geladen.netz.vertices, dtype=np.float64)
        dreiecke = np.asarray(geladen.netz.faces, dtype=np.int64)
        wissen = sammle_flaechenwissen(punkte, dreiecke)
        assert not wissen.aus_dem_cad


class TestWasNichtPassenDarf:
    def test_falsch_viele_nummern_werden_abgelehnt(self):
        """Still danebenliegende Nummern wären schlimmer als ein Abbruch:
        Jeder Klick träfe dann die falsche Fläche."""
        punkte = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
        dreiecke = np.array([[0, 1, 2]], dtype=np.int64)
        with pytest.raises(ValueError, match="Flächennummern"):
            sammle_flaechenwissen(punkte, dreiecke, flaechennummer=np.array([0, 1]))

class TestEineAuswahlNimmtNurIhreFlaeche:
    """Der Rand einer Bohrung berührt die Flächen daneben.

    **Gemeldet vom Nutzer am 25.10.2026** mit einem Bild: "es hat
    wieder die große Fläche auf der Seite rot gemacht, obwohl sie
    nicht ausgewählt wurde". Die Regel war "ein getroffenes Dreieck
    genügt, dann die ganze Fläche" -- und der Bohrungsrand liefert ein
    paar Dreiecke der Nachbarflächen gleich mit.

    Nachgemessen: Bohrungswand 3.760 von 3.760 Dreiecken (100 %), die
    beiden Seitenflächen 66 von 103.303 und 63 von 103.455 (je 0,1 %).
    """

    def _netz(self, geladen):
        punkte = np.asarray(geladen.netz.vertices, dtype=np.float64)
        dreiecke = np.asarray(geladen.netz.faces, dtype=np.int64)
        wissen = sammle_flaechenwissen(
            punkte, dreiecke, flaechennummer=geladen.flaechennummer
        )
        return punkte, dreiecke, wissen

    def _dreiecke(self, geladen, angabe, art):
        from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl
        from strukturoptimierer.geometry_in.druckkoordinaten import (
            Druckkoordinatensystem,
        )
        from strukturoptimierer.ui.qt.szene import _dreiecke_der_auswahl

        system = Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 0.0, 1.0]), "flach"
        )
        punkte, dreiecke, wissen = self._netz(geladen)
        auswahl = _flaechenauswahl(angabe, "probe", system, art)
        return _dreiecke_der_auswahl(punkte, dreiecke, auswahl, 0.5, wissen), wissen

    def test_eine_bohrung_bleibt_bei_ihrer_wandung(self, geladen):
        from strukturoptimierer.config.lesen import AuswahlAngabe

        getroffen, wissen = self._dreiecke(
            geladen,
            AuswahlAngabe(
                art="zylinder",
                werte={
                    "mittelpunkt_mm": np.array([10.0, 12.5, 15.0]),
                    "achse": np.array([0.0, 1.0, 0.0]),
                    "radius_mm": 2.5,
                    "laenge_mm": 25.0,
                },
            ),
            "kraft",
        )
        flaechen = np.unique(wissen.marken[getroffen])
        assert len(flaechen) == 1, f"Genau eine Fläche, nicht {flaechen.tolist()}"

    def test_eine_ebene_nimmt_ihre_ganze_flaeche(self, geladen):
        """Die Gegenprobe: Hier **soll** die ganze Fläche kommen."""
        from strukturoptimierer.config.lesen import AuswahlAngabe

        getroffen, wissen = self._dreiecke(
            geladen,
            AuswahlAngabe(
                art="ebene",
                werte={
                    "punkt_mm": np.zeros(3),
                    "normale": np.array([-1.0, 0.0, 0.0]),
                },
            ),
            "lager",
        )
        flaechen = np.unique(wissen.marken[getroffen])
        assert len(flaechen) == 1
        # Und zwar ganz, nicht nur ein Streifen davon.
        assert getroffen.size == int((wissen.marken == flaechen[0]).sum())
