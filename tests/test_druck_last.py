# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Druck als Lastart: `druck_MPa` statt `kraft_N` (Nutzer, 11.11.2026, nach Diotopo-Vergleich).

Ein Flächendruck p auf eine Auswahl ergibt die Resultierende F = -p * Summe(A_i * n_i) über die
Dreiecke des Bauteils, die in der Auswahl liegen (n nach außen, A Dreiecksfläche). Das ist für
beliebig geformte Flächen exakt (Vektorfläche). Positiver Druck drückt ins Bauteil. Die
Resultierende wird wie eine Kraft auf die Knoten der Auswahl verteilt.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.5

MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""


def _text(kraft: dict, auswahl: dict | None = None, lager: dict | None = None) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}
            ],
            "richtung_wahl": "flach",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [
            {
                "name": "links",
                "auswahl": lager
                or {"ebene": {"punkt_mm": [0, BREITE / 2, HOEHE / 2], "normale": [-1, 0, 0]}},
            }
        ],
        "kraefte": [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": auswahl
                or {"ebene": {"punkt_mm": [LAENGE, BREITE / 2, HOEHE / 2], "normale": [1, 0, 0]}},
                **kraft,
            }
        ],
    }
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("druck")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _aufbau(ordner: Path, kraft: dict, auswahl: dict | None = None, lager: dict | None = None):
    (ordner / "lauf.yaml").write_text(_text(kraft, auswahl, lager), encoding="utf-8")
    return baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml"))


def _resultierende(aufbau) -> np.ndarray:
    return aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3).sum(axis=0)


class TestDieResultierende:
    def test_druck_auf_die_stirnflaeche(self, ordner):
        """2 MPa auf 20 x 10 mm = 400 N, nach innen (-x)."""
        aufbau = _aufbau(ordner, {"druck_MPa": 2.0})
        assert np.allclose(_resultierende(aufbau), [-400.0, 0.0, 0.0], atol=1e-6)

    def test_negativer_druck_zieht(self, ordner):
        aufbau = _aufbau(ordner, {"druck_MPa": -2.0})
        assert np.allclose(_resultierende(aufbau), [400.0, 0.0, 0.0], atol=1e-6)

    def test_druck_auf_die_oberseite(self, ordner):
        auswahl = {"ebene": {"punkt_mm": [LAENGE / 2, BREITE / 2, HOEHE], "normale": [0, 0, 1]}}
        unterseite = {"ebene": {"punkt_mm": [LAENGE / 2, BREITE / 2, 0], "normale": [0, 0, -1]}}
        aufbau = _aufbau(ordner, {"druck_MPa": 0.5}, auswahl, unterseite)
        assert np.allclose(_resultierende(aufbau), [0.0, 0.0, -0.5 * LAENGE * BREITE], atol=1e-6)

    def test_druck_auf_ein_flaechenstueck(self, ordner):
        """Die Oberseite als Flächenstück (zwei Dreiecke, Normale nach außen): wie die Ebene."""
        oben = {
            "flaechenstueck": {
                "eckpunkte_mm": [
                    [0, 0, HOEHE],
                    [LAENGE, 0, HOEHE],
                    [LAENGE, BREITE, HOEHE],
                    [0, BREITE, HOEHE],
                ],
                "dreiecke": [[0, 1, 2], [0, 2, 3]],
            }
        }
        unterseite = {"ebene": {"punkt_mm": [LAENGE / 2, BREITE / 2, 0], "normale": [0, 0, -1]}}
        aufbau = _aufbau(ordner, {"druck_MPa": 0.5}, oben, unterseite)
        assert np.allclose(_resultierende(aufbau), [0.0, 0.0, -0.5 * LAENGE * BREITE], atol=1e-6)

    def test_ein_moment_kommt_dazu(self, ordner):
        aufbau = _aufbau(ordner, {"druck_MPa": 1.0, "moment_Nmm": [0, 0, 0]})
        assert np.allclose(_resultierende(aufbau), [-200.0, 0.0, 0.0], atol=1e-6)

    def test_die_last_greift_an_der_gewaehlten_flaeche_an(self, ordner):
        aufbau = _aufbau(ordner, {"druck_MPa": 2.0})
        vektor = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3)
        belegt = np.flatnonzero(np.abs(vektor).sum(axis=1) > 0)
        x = aufbau.aufgabe.gitter.knotenkoordinaten()[belegt][:, 0]
        assert np.all(x >= LAENGE - VOXEL - 1e-9)


class TestEinKraftmassOderDruck:
    def test_beides_zugleich_wird_gemeldet(self, ordner):
        (ordner / "lauf.yaml").write_text(
            _text({"druck_MPa": 1.0, "kraft_N": [0, 0, -5]}), encoding="utf-8"
        )
        with pytest.raises(ValueError, match="druck_MPa.*kraft_N|kraft_N.*druck_MPa"):
            lies_konfiguration(ordner / "lauf.yaml")

    def test_keins_von_beiden_wird_gemeldet(self, ordner):
        (ordner / "lauf.yaml").write_text(_text({}), encoding="utf-8")
        with pytest.raises(ValueError, match="kraft_N"):
            lies_konfiguration(ordner / "lauf.yaml")

    def test_druck_null_wird_gemeldet(self, ordner):
        (ordner / "lauf.yaml").write_text(_text({"druck_MPa": 0.0}), encoding="utf-8")
        with pytest.raises(ValueError, match="weder Kraft"):
            lies_konfiguration(ordner / "lauf.yaml")

    def test_bolzenpressung_mit_druck_wird_gemeldet(self, ordner):
        (ordner / "lauf.yaml").write_text(
            _text({"druck_MPa": 1.0, "verteilung": "bolzenpressung"}), encoding="utf-8"
        )
        with pytest.raises(ValueError, match="Bolzenpressung"):
            lies_konfiguration(ordner / "lauf.yaml")

    def test_ein_text_statt_einer_zahl_wird_gemeldet(self, ordner):
        (ordner / "lauf.yaml").write_text(_text({"druck_MPa": "viel"}), encoding="utf-8")
        with pytest.raises(ValueError, match="druck_MPa"):
            lies_konfiguration(ordner / "lauf.yaml")


class TestDieAuswahlPasstZumDruck:
    def test_eine_auswahl_ohne_dreiecke_wird_gemeldet(self, ordner):
        """Druck braucht Bauteilfläche; im Leeren ist keine."""
        auswahl = {"ebene": {"punkt_mm": [LAENGE / 2, BREITE / 2, HOEHE / 2], "normale": [0, 0, 1]}}
        with pytest.raises(ValueError, match="Dreieck|Fläche"):
            _aufbau(ordner, {"druck_MPa": 1.0}, auswahl)

    def test_in_der_datei_bleibt_der_druck_erhalten(self, ordner, tmp_path):
        from voxwerk.config.schreiben import schreibe_konfiguration

        (ordner / "lauf.yaml").write_text(_text({"druck_MPa": 2.0}), encoding="utf-8")
        konfiguration = lies_konfiguration(ordner / "lauf.yaml")
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", konfiguration)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert daten["kraefte"][0]["druck_MPa"] == 2.0
        assert "kraft_N" not in daten["kraefte"][0]


class TestDieVektorflaeche:
    """`fem.lasten.druck_resultierende`: die Rechnung ohne Konfiguration."""

    def _box(self):
        k = trimesh.creation.box(extents=(2.0, 3.0, 4.0))
        return k.triangles, k.face_normals

    def test_eine_seite_ergibt_druck_mal_flaeche(self):
        from voxwerk.fem.lasten import druck_resultierende

        dreiecke, normalen = self._box()
        seite = normalen[:, 2] > 0.9  # Oberseite, Fläche 2 x 3 = 6 mm^2
        kraft = druck_resultierende(dreiecke[seite], 5.0)
        assert np.allclose(kraft, [0.0, 0.0, -30.0])

    def test_ein_geschlossener_koerper_hebt_sich_auf_und_wird_gemeldet(self):
        from voxwerk.fem.lasten import druck_resultierende

        dreiecke, _ = self._box()
        with pytest.raises(ValueError, match="verschiedener Richtung"):
            druck_resultierende(dreiecke, 1.0)

    def test_ohne_dreiecke_wird_es_gemeldet(self):
        from voxwerk.fem.lasten import druck_resultierende

        with pytest.raises(ValueError, match="Dreieck"):
            druck_resultierende(np.zeros((0, 3, 3)), 1.0)

    def test_eine_gewoelbte_flaeche_nimmt_die_vektorflaeche(self):
        """Halbe Zylinderschale: Resultierende = p * Durchmesser * Länge, nicht p * Bogenfläche."""
        from voxwerk.fem.lasten import druck_resultierende

        z = trimesh.creation.cylinder(radius=5.0, height=10.0, sections=720)
        halb = z.face_normals[:, 0] > 0.05  # Mantel auf der +x-Seite, ohne Deckel
        halb &= np.abs(z.face_normals[:, 2]) < 0.1
        kraft = druck_resultierende(z.triangles[halb], 2.0)
        assert kraft[0] == pytest.approx(-2.0 * 10.0 * 10.0, rel=2e-3)
        assert abs(kraft[1]) < 1e-6 * 200.0


def test_bei_einem_duennen_teil_zaehlt_die_rueckseite_eines_flaechenstuecks_nicht():
    """1 mm dick bei 1,5 mm Fangabstand: Die Unterseite liegt nah genug, zeigt aber weg.

    Ohne Blick auf die Normale käme sie dazu, und der Druck höbe sich auf.
    """
    from types import SimpleNamespace

    from voxwerk.geometry_in.aufbau import _druckkraft
    from voxwerk.geometry_in.auswahl import Flaechenstueck
    from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

    platte = trimesh.creation.box(extents=(20.0, 10.0, 1.0))
    platte.apply_translation([10.0, 5.0, 0.5])
    system = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "p")
    oben = system.punkt_hin(np.array([[0, 0, 1.0], [20, 0, 1.0], [20, 10, 1.0], [0, 10, 1.0]]))
    stueck = Flaechenstueck(
        name="oben", eckpunkte_mm=oben, dreiecke=np.array([[0, 1, 2], [0, 2, 3]])
    )
    kraft = _druckkraft(platte, system, [stueck], 1.5, SimpleNamespace(druck_MPa=1.0))
    assert np.allclose(system.richtung_zurueck(kraft), [0.0, 0.0, -200.0], atol=1e-6)
