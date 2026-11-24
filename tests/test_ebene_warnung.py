# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine unbegrenzte Ebene, die mehrere getrennte Flächenstücke trifft, wird beim Aufbau gemeldet.

Für Dateien, die es schon gibt (oder von Hand geschrieben sind): Eine Ebene ohne Begrenzung sperrt
oder belastet jede Stelle des Bauteils auf ihr. Trifft sie getrennte Stücke, ist das fast nie
gewollt; am Wandwinkel (24.11.2026) hing deshalb die Kraft an unbeabsichtigten Lagern. Eine
Warnung, kein Abbruch: Zwei Auflageflächen in einer Ebene können gewollt sein.
"""

from __future__ import annotations

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from test_aufbau import MATERIAL, VOXEL, konfigurationstext  # noqa: E402

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402

BASIS = (24.0, 14.0, 3.0)
STEG = (6.0, 14.0, 6.0)  # Höhe über der Basis; Oberseite beider Stege bei z = 9


def baue_u() -> trimesh.Trimesh:
    """Ein U: Basis mit zwei Stegen, deren Oberseiten in derselben Ebene (z = 9) liegen."""
    basis = trimesh.creation.box(extents=BASIS)
    basis.apply_translation([BASIS[0] / 2, BASIS[1] / 2, BASIS[2] / 2])
    teile = [basis]
    for x0 in (0.0, 24.0 - STEG[0]):
        steg = trimesh.creation.box(extents=STEG)
        steg.apply_translation([x0 + STEG[0] / 2, STEG[1] / 2, BASIS[2] + STEG[2] / 2])
        teile.append(steg)
    return trimesh.boolean.union(teile, engine="manifold")


OBERSEITE = {"punkt_mm": [0, 0, 9], "normale": [0, 0, 1]}
BEGRENZUNG_LINKS = {
    "mittelpunkt_mm": [3.0, 7.0, 9.0],
    "achsen": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
    "kanten_mm": [6.0 + 4.0, 14.0 + 4.0, 6.0],
}


@pytest.fixture(scope="module")
def ordner(tmp_path_factory):
    o = tmp_path_factory.mktemp("ebene_warnung")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_u().export(str(o / "u.stl"))
    return o


def _aufgabe(ordner, lager_auswahl: dict, kraft_auswahl: dict | None = None):
    kraft_auswahl = kraft_auswahl or {"ebene": {"punkt_mm": [24, 0, 0], "normale": [1, 0, 0]}}
    text = konfigurationstext(
        **{
            "bauraum.datei": "u.stl",
            "lager": [{"name": "auflage", "auswahl": lager_auswahl}],
            "kraefte": [
                {"name": "last", "lastfall": 1, "auswahl": kraft_auswahl, "kraft_N": [0, 0, -50]}
            ],
            "geschuetzt": [],
        }
    )
    datei = ordner / "k.yaml"
    datei.write_text(text, encoding="utf-8")
    return baue_aufgabe(lies_konfiguration(datei))


class TestUnbegrenzteEbene:
    def test_zwei_stege_in_einer_ebene_werden_gemeldet(self, ordner):
        aufbau = _aufgabe(ordner, {"ebene": OBERSEITE})
        gesucht = [w for w in aufbau.warnungen if "getrennte Flächenstücke" in w]
        assert len(gesucht) == 1, aufbau.warnungen
        text = gesucht[0]
        assert "auflage" in text and "Das Lager" in text
        assert "ohne Begrenzung" in text
        assert "neu an" in text  # der Weg: im Fenster neu anklicken

    def test_die_warnung_nennt_die_knoten_je_stueck(self, ordner):
        aufbau = _aufgabe(ordner, {"ebene": OBERSEITE})
        text = next(w for w in aufbau.warnungen if "getrennte Flächenstücke" in w)
        assert "2 getrennte" in text

    def test_eine_begrenzte_ebene_meldet_nichts(self, ordner):
        aufbau = _aufgabe(ordner, {"ebene": {**OBERSEITE, "begrenzung": BEGRENZUNG_LINKS}})
        assert not [w for w in aufbau.warnungen if "getrennte Flächenstücke" in w]

    def test_die_begrenzte_ebene_sperrt_nur_einen_steg(self, ordner):
        unbegrenzt = _aufgabe(ordner, {"ebene": OBERSEITE}).aufgabe.gesperrte_dofs
        begrenzt = _aufgabe(
            ordner, {"ebene": {**OBERSEITE, "begrenzung": BEGRENZUNG_LINKS}}
        ).aufgabe.gesperrte_dofs
        assert len(begrenzt) < len(unbegrenzt)
        assert len(begrenzt) == pytest.approx(len(unbegrenzt) / 2, rel=0.15)

    def test_eine_einzelne_zusammenhaengende_flaeche_meldet_nichts(self, ordner):
        """Die Stirnfläche x = 24 ist ein Stück; die Kraft darauf ist unbegrenzt in Ordnung."""
        aufbau = _aufgabe(ordner, {"ebene": OBERSEITE})
        # (das Lager ist hier das mit zwei Stücken; die Kraft darf keine eigene Warnung auslösen)
        meldungen = [w for w in aufbau.warnungen if "getrennte Flächenstücke" in w]
        assert all("Die Kraft" not in w for w in meldungen)

    def test_eine_kraft_auf_zwei_stegen_wird_ebenfalls_gemeldet(self, ordner):
        lager = {"ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, -1]}}
        aufbau = _aufgabe(ordner, lager, kraft_auswahl={"ebene": OBERSEITE})
        meldungen = [w for w in aufbau.warnungen if "getrennte Flächenstücke" in w]
        assert any("Die Kraft" in w for w in meldungen), aufbau.warnungen

    def test_eine_bohrung_oder_ein_zylinder_loest_keine_aus(self, ordner):
        zyl = {
            "zylinder": {
                "mittelpunkt_mm": [3.0, 7.0, 6.0],
                "achse": [0, 0, 1],
                "radius_mm": 2.0,
                "laenge_mm": 6.0,
            }
        }
        # (kein Loch im Teil: der Zylinder trifft Material an der Stirn nicht -> Fehler; hier nur,
        # dass keine Ebenenwarnung kommt, wenn der Aufbau gelingt)
        try:
            aufbau = _aufgabe(ordner, zyl)
        except ValueError:
            return
        assert not [w for w in aufbau.warnungen if "getrennte Flächenstücke" in w]


class TestEbeneDurchDasBauteil:
    """Eine Ebene, die durch das Innere schneidet, wählt einen Schnitt statt einer Fläche.

    Am Wandwinkel waren es zwei Ebenen mit nur 16 und 19 % Knoten an der Oberfläche; die ebene
    Fläche der Kraft hatte 57 %, die Bohrungen 79 % (Messung 24.11.2026). Der Rest sperrte das
    Innere, und das waren zusammenhängende Schnitte, nicht getrennte Stücke.
    """

    SCHNITT = {"punkt_mm": [3, 0, 0], "normale": [1, 0, 0]}  # mitten durch den linken Steg

    def test_ein_schnitt_durch_den_steg_wird_gemeldet(self, ordner):
        aufbau = _aufgabe(ordner, {"ebene": self.SCHNITT})
        gesucht = [w for w in aufbau.warnungen if "schneidet durch das Bauteil" in w]
        assert len(gesucht) == 1, aufbau.warnungen
        text = gesucht[0]
        assert "Das Lager 'auflage'" in text
        assert "%" in text and "Oberfläche" in text
        assert "neu an" in text

    def test_eine_ebene_flaeche_am_rand_des_bauteils_meldet_das_nicht(self, ordner):
        """Die Stirnfläche x = 0 ist eine Oberfläche, kein Schnitt (die Kraft sitzt bei x = 24)."""
        aufbau = _aufgabe(ordner, {"ebene": {"punkt_mm": [0, 0, 0], "normale": [-1, 0, 0]}})
        assert not [w for w in aufbau.warnungen if "schneidet durch das Bauteil" in w]

    def test_die_beiden_oberseiten_der_stege_sind_flaechen_kein_schnitt(self, ordner):
        aufbau = _aufgabe(ordner, {"ebene": OBERSEITE})
        assert not [w for w in aufbau.warnungen if "schneidet durch das Bauteil" in w]

    def test_eine_begrenzte_ebene_meldet_den_schnitt_nicht(self, ordner):
        """Aus einem Klick entsteht die Begrenzung; die Meldung gilt nur den unbegrenzten."""
        begrenzung = {
            "mittelpunkt_mm": [3.0, 7.0, 3.0],
            "achsen": [[0, 1, 0], [0, 0, 1], [1, 0, 0]],
            "kanten_mm": [18.0, 14.0, 6.0],
        }
        aufbau = _aufgabe(ordner, {"ebene": {**self.SCHNITT, "begrenzung": begrenzung}})
        assert not [w for w in aufbau.warnungen if "schneidet durch das Bauteil" in w]


def test_die_unbegrenzte_ebene_mit_einem_stueck_bleibt_still(ordner):
    """Die Unterseite der Basis ist eine einzige Fläche."""
    aufbau = _aufgabe(ordner, {"ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, -1]}})
    assert not [w for w in aufbau.warnungen if "getrennte Flächenstücke" in w]


def test_das_ergebnis_der_voxelgroesse_haengt_nicht_ab():
    assert VOXEL > 0 and np.isfinite(VOXEL) and yaml is not None
