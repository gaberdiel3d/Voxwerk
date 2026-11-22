# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Torsion: `torsion_Nmm` auf einer Zylinderauswahl (Moment um die Achse des Zylinders).

Wie in NX: Das Programm nimmt die Achse aus der gewählten Bohrung oder Welle. Positiv dreht nach
der Rechte-Hand-Regel um die Achsrichtung der Auswahl. Das Moment wird wie jedes Moment auf die
Knoten verteilt (`fem.lasten.kraeftepaar_feld`).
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
RADIUS = 3.0
VOXEL = 1.0

MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""

ZYLINDER = {
    "zylinder": {
        "mittelpunkt_mm": [LAENGE / 2, BREITE / 2, HOEHE / 2],
        "achse": [0, 0, 1],
        "radius_mm": RADIUS,
        "laenge_mm": HOEHE,
    }
}


def _text(kraft: dict, auswahl: dict | None = None) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "block.stl", "einheit": "mm"},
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
                "auswahl": {
                    "ebene": {"punkt_mm": [0, BREITE / 2, HOEHE / 2], "normale": [-1, 0, 0]}
                },
            }
        ],
        "kraefte": [
            {"name": "welle", "lastfall": 1, "auswahl": auswahl or ZYLINDER, **kraft},
        ],
    }
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("torsion")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    block = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    block.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    loch = trimesh.creation.cylinder(radius=RADIUS, height=HOEHE * 3, sections=64)
    loch.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    trimesh.boolean.difference([block, loch], engine="manifold").export(str(o / "block.stl"))
    return o


def _aufbau(ordner: Path, kraft: dict, auswahl: dict | None = None):
    (ordner / "lauf.yaml").write_text(_text(kraft, auswahl), encoding="utf-8")
    return baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml"))


def _moment_und_kraft(aufbau):
    vektor = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3)
    belegt = np.flatnonzero(np.abs(vektor).sum(axis=1) > 0)
    x = aufbau.aufgabe.gitter.knotenkoordinaten()[belegt]
    f = vektor[belegt]
    return np.cross(x - x.mean(axis=0), f).sum(axis=0), f.sum(axis=0)


class TestDieTorsion:
    def test_das_moment_liegt_um_die_zylinderachse(self, ordner):
        moment, kraft = _moment_und_kraft(_aufbau(ordner, {"torsion_Nmm": 500.0}))
        assert np.allclose(moment, [0.0, 0.0, 500.0], atol=1e-6)
        assert np.allclose(kraft, 0.0, atol=1e-9)

    def test_das_vorzeichen_folgt_der_rechten_hand(self, ordner):
        moment, _ = _moment_und_kraft(_aufbau(ordner, {"torsion_Nmm": -200.0}))
        assert np.allclose(moment, [0.0, 0.0, -200.0], atol=1e-6)

    def test_die_achse_der_auswahl_gibt_die_richtung(self, ordner):
        """Eine umgekehrte Achse dreht die Richtung um."""
        umgekehrt = {"zylinder": {**ZYLINDER["zylinder"], "achse": [0, 0, -1]}}
        moment, _ = _moment_und_kraft(_aufbau(ordner, {"torsion_Nmm": 500.0}, umgekehrt))
        assert np.allclose(moment, [0.0, 0.0, -500.0], atol=1e-6)

    def test_zusammen_mit_einer_kraft(self, ordner):
        moment, kraft = _moment_und_kraft(
            _aufbau(ordner, {"torsion_Nmm": 500.0, "kraft_N": [10.0, 0.0, 0.0]})
        )
        assert np.allclose(kraft, [10.0, 0.0, 0.0], atol=1e-9)
        assert moment[2] == pytest.approx(500.0, abs=1e-6)

    def test_zusammen_mit_einem_weiteren_moment(self, ordner):
        moment, _ = _moment_und_kraft(
            _aufbau(ordner, {"torsion_Nmm": 500.0, "moment_Nmm": [0.0, 0.0, 100.0]})
        )
        assert moment[2] == pytest.approx(600.0, abs=1e-6)


class TestDieEingabe:
    def _lies(self, ordner, kraft, auswahl=None):
        (ordner / "lauf.yaml").write_text(_text(kraft, auswahl), encoding="utf-8")
        return lies_konfiguration(ordner / "lauf.yaml")

    def test_auf_einer_ebene_wird_es_gemeldet(self, ordner):
        ebene = {"ebene": {"punkt_mm": [LAENGE, BREITE / 2, HOEHE / 2], "normale": [1, 0, 0]}}
        with pytest.raises(ValueError, match="torsion_Nmm.*Zylinder|Zylinder.*torsion_Nmm"):
            self._lies(ordner, {"torsion_Nmm": 100.0}, ebene)

    def test_null_wird_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="weder Kraft"):
            self._lies(ordner, {"torsion_Nmm": 0.0})

    def test_ein_text_wird_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="torsion_Nmm"):
            self._lies(ordner, {"torsion_Nmm": "viel"})

    def test_es_wird_gelesen_und_geschrieben(self, ordner, tmp_path):
        from voxwerk.config.schreiben import schreibe_konfiguration

        k = self._lies(ordner, {"torsion_Nmm": 250.0})
        assert k.kraefte[0].torsion_Nmm == 250.0
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert daten["kraefte"][0]["torsion_Nmm"] == 250.0
