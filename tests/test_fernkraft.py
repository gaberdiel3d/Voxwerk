# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fernkraft: eine Kraft mit Angriffspunkt außerhalb der Auswahl (`angriffspunkt_mm`).

Die Kraft wirkt am Punkt p, die Last wird auf die Knoten der Auswahl verteilt. Statisch gleichwertig
ist dieselbe Kraft im Schwerpunkt c der Auswahlknoten plus das Moment (p - c) x F. Das ist die
RBE3-artige Verteilung, die das Konzept ohnehin für Kräfte und Momente beschreibt; eine starre
Kopplung gibt es nicht (sie versteift die Fläche künstlich).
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


def _text(kraft: dict, bett_normale=(0, 0, 1)) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "lage", "ebene": {"punkt_mm": [0, 0, 0], "normale": list(bett_normale)}}
            ],
            "richtung_wahl": "lage",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [
            {
                "name": "links",
                "auswahl": {
                    "ebene": {"punkt_mm": [0, BREITE / 2, HOEHE / 2], "normale": [-1, 0, 0]}
                },
            }
        ],
        "kraefte": [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": {
                    "ebene": {
                        "punkt_mm": [LAENGE, BREITE / 2, HOEHE / 2],
                        "normale": [1, 0, 0],
                    }
                },
                **kraft,
            }
        ],
    }
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("fern")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _aufbau(ordner: Path, kraft: dict, bett_normale=(0, 0, 1)):
    (ordner / "lauf.yaml").write_text(_text(kraft, bett_normale), encoding="utf-8")
    return baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml"))


def _kraefte_und_orte(aufbau):
    vektor = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3)
    belegt = np.flatnonzero(np.abs(vektor).sum(axis=1) > 0)
    orte = aufbau.aufgabe.gitter.knotenkoordinaten()[belegt]
    return vektor[belegt], orte


def _moment_um_den_schwerpunkt(aufbau) -> np.ndarray:
    f, x = _kraefte_und_orte(aufbau)
    c = x.mean(axis=0)
    return np.cross(x - c, f).sum(axis=0)


class TestDieFernkraft:
    def test_die_resultierende_bleibt_die_kraft(self, ordner):
        aufbau = _aufbau(ordner, {"kraft_N": [0, 0, -100], "angriffspunkt_mm": [80, 10, 5]})
        f, _ = _kraefte_und_orte(aufbau)
        assert np.allclose(f.sum(axis=0), [0, 0, -100], atol=1e-9)

    def test_der_hebelarm_wird_zum_moment(self, ordner):
        """20 mm Hebelarm in x, Kraft -100 N in z: M = (20,0,0) x (0,0,-100) = (0, 2000, 0) N mm."""
        aufbau = _aufbau(ordner, {"kraft_N": [0, 0, -100], "angriffspunkt_mm": [80, 10, 5]})
        _, x = _kraefte_und_orte(aufbau)
        c = x.mean(axis=0)
        erwartet = np.cross(np.array([80.0, 10.0, 5.0]) - c, [0, 0, -100.0])
        assert np.allclose(_moment_um_den_schwerpunkt(aufbau), erwartet, atol=1e-6)

    def test_ein_punkt_im_schwerpunkt_gibt_kein_zusatzmoment(self, ordner):
        aufbau = _aufbau(ordner, {"kraft_N": [0, 0, -100]})
        _, x = _kraefte_und_orte(aufbau)
        c = x.mean(axis=0)
        mit = _aufbau(ordner, {"kraft_N": [0, 0, -100], "angriffspunkt_mm": c.tolist()})
        assert np.allclose(_moment_um_den_schwerpunkt(mit), 0.0, atol=1e-6)

    def test_ein_gegebenes_moment_kommt_dazu(self, ordner):
        aufbau = _aufbau(
            ordner,
            {"kraft_N": [0, 0, -100], "angriffspunkt_mm": [80, 10, 5], "moment_Nmm": [0, 500, 0]},
        )
        _, x = _kraefte_und_orte(aufbau)
        c = x.mean(axis=0)
        erwartet = np.cross(np.array([80.0, 10.0, 5.0]) - c, [0, 0, -100.0]) + [0, 500, 0]
        assert np.allclose(_moment_um_den_schwerpunkt(aufbau), erwartet, atol=1e-6)

    def test_im_gedrehten_druckkoordinatensystem(self, ordner):
        """Punkt und Kraft stehen in CAD-Koordinaten und werden zusammen gedreht."""
        kraft = [0, 0, -100]
        punkt = [80.0, 10.0, 5.0]
        aufbau = _aufbau(
            ordner, {"kraft_N": kraft, "angriffspunkt_mm": punkt}, bett_normale=(0, 1, 0)
        )
        system = aufbau.system
        f, x = _kraefte_und_orte(aufbau)
        c = x.mean(axis=0)
        erwartet = np.cross(system.punkt_hin(np.array(punkt)) - c, system.richtung_hin(kraft))
        assert np.allclose(f.sum(axis=0), system.richtung_hin(kraft), atol=1e-9)
        assert np.allclose(_moment_um_den_schwerpunkt(aufbau), erwartet, atol=1e-6)


class TestDieEingabe:
    def _lies(self, ordner, kraft):
        (ordner / "lauf.yaml").write_text(_text(kraft), encoding="utf-8")
        return lies_konfiguration(ordner / "lauf.yaml")

    def test_mit_druck_wird_es_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="angriffspunkt_mm.*kraft_N|kraft_N.*angriffspunkt_mm"):
            self._lies(ordner, {"druck_MPa": 1.0, "angriffspunkt_mm": [80, 10, 5]})

    def test_ohne_kraft_wird_es_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="kraft_N"):
            self._lies(ordner, {"moment_Nmm": [0, 1, 0], "angriffspunkt_mm": [80, 10, 5]})

    def test_mit_kraft_null_wird_es_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="angriffspunkt_mm"):
            self._lies(
                ordner,
                {"kraft_N": [0, 0, 0], "moment_Nmm": [0, 1, 0], "angriffspunkt_mm": [80, 10, 5]},
            )

    def test_mit_zwei_zahlen_wird_es_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="angriffspunkt_mm"):
            self._lies(ordner, {"kraft_N": [0, 0, -1], "angriffspunkt_mm": [80, 10]})

    def test_es_wird_gelesen_und_geschrieben(self, ordner, tmp_path):
        from voxwerk.config.schreiben import schreibe_konfiguration

        k = self._lies(ordner, {"kraft_N": [0, 0, -1], "angriffspunkt_mm": [80, 10, 5]})
        assert np.allclose(k.kraefte[0].angriffspunkt_mm, [80, 10, 5])
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert daten["kraefte"][0]["angriffspunkt_mm"] == [80.0, 10.0, 5.0]

    def test_ohne_angriffspunkt_ist_er_leer(self, ordner):
        k = self._lies(ordner, {"kraft_N": [0, 0, -1]})
        assert k.kraefte[0].angriffspunkt_mm is None
