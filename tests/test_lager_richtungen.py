"""Lager mit wählbaren Richtungen: `richtungen: [x, z]` sperrt nur diese Richtungen (CAD).

Ohne Angabe gilt wie bisher: alle drei. Nutzer, 11.11.2026, nach dem FreeCAD-Vergleich: Gleitlager,
Symmetrieränder und nur gestützte Teile brauchen ein Lager, das nicht alles festhält.

Richtungen stehen in CAD-Koordinaten und werden mit dem Bauteil ins Druckkoordinatensystem
gedreht. Das geht nur, wenn die Drehung achsparallel ist (die Achsen werden vertauscht, nicht
schräg gestellt); sonst gäbe es kein Lager "in x" im Druckkoordinatensystem, und das Programm
meldet es.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.5

MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""

LINKS = {"ebene": {"punkt_mm": [0, BREITE / 2, HOEHE / 2], "normale": [-1, 0, 0]}}
UNTEN = {"ebene": {"punkt_mm": [LAENGE / 2, BREITE / 2, 0], "normale": [0, 0, -1]}}


def _text(lager: list[dict], bett_normale=(0, 0, 1), kraft=(0, -10, 0)) -> str:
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
        "lager": lager,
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
                "kraft_N": list(kraft),
            }
        ],
    }
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("lagerr")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _lies(ordner: Path, lager: list[dict], bett=(0, 0, 1), kraft=(0, -10, 0)):
    (ordner / "lauf.yaml").write_text(_text(lager, bett, kraft), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


def _achsen_der_gesperrten(aufbau) -> set[int]:
    return {int(d) % 3 for d in aufbau.aufgabe.gesperrte_dofs}


class TestDieEingabe:
    def test_ohne_angabe_gelten_alle_drei(self, ordner):
        k = _lies(ordner, [{"name": "a", "auswahl": LINKS}])
        assert k.lager[0].richtungen == ("x", "y", "z")

    def test_eine_liste_wird_gelesen(self, ordner):
        k = _lies(ordner, [{"name": "a", "auswahl": LINKS, "richtungen": ["z", "x"]}])
        assert k.lager[0].richtungen == ("x", "z")  # in der Reihenfolge x, y, z

    @pytest.mark.parametrize(
        "richtungen, muster",
        [
            ([], "mindestens"),
            (["x", "x"], "doppelt"),
            (["x", "w"], "'w'"),
            ("x", "Liste"),
            ([1], "'1'"),
        ],
    )
    def test_fehlerhafte_angaben_werden_gemeldet(self, ordner, richtungen, muster):
        with pytest.raises(ValueError, match=muster):
            _lies(ordner, [{"name": "a", "auswahl": LINKS, "richtungen": richtungen}])

    def test_sie_wird_geschrieben_wenn_nicht_alle_drei(self, ordner, tmp_path):
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, [{"name": "a", "auswahl": LINKS, "richtungen": ["y"]}])
        daten = yaml.safe_load(
            Path(schreibe_konfiguration(tmp_path / "aus.yaml", k)).read_text(encoding="utf-8")
        )
        assert daten["lager"][0]["richtungen"] == ["y"]

    def test_alle_drei_stehen_nicht_in_der_datei(self, ordner, tmp_path):
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, [{"name": "a", "auswahl": LINKS}])
        daten = yaml.safe_load(
            Path(schreibe_konfiguration(tmp_path / "aus.yaml", k)).read_text(encoding="utf-8")
        )
        assert "richtungen" not in daten["lager"][0]


class TestImAufbau:
    def test_nur_die_gewaehlten_richtungen_sind_gesperrt(self, ordner):
        k = _lies(
            ordner,
            [
                {"name": "a", "auswahl": LINKS, "richtungen": ["x", "y"]},
                {"name": "b", "auswahl": UNTEN, "richtungen": ["z"]},
            ],
        )
        aufbau = baue_aufgabe(k)
        assert _achsen_der_gesperrten(aufbau) == {0, 1, 2}
        dofs = aufbau.aufgabe.gesperrte_dofs
        knoten = aufbau.aufgabe.gitter.knotenkoordinaten()
        links = (dofs // 3)[(dofs % 3 == 0)]
        assert np.all(knoten[links, 0] <= VOXEL + 1e-9)  # x nur am linken Lager
        unten_z = (dofs // 3)[(dofs % 3 == 2)]
        assert np.all(knoten[unten_z, 2] <= VOXEL + 1e-9)  # z nur am unteren Lager

    def test_ein_lager_sperrt_nur_seine_richtung(self, ordner):
        k = _lies(
            ordner,
            [
                {"name": "a", "auswahl": LINKS},
                {"name": "b", "auswahl": UNTEN, "richtungen": ["z"]},
            ],
        )
        dofs = baue_aufgabe(k).aufgabe.gesperrte_dofs
        n_alle = len(dofs)
        k2 = _lies(
            ordner,
            [
                {"name": "a", "auswahl": LINKS},
                {"name": "b", "auswahl": UNTEN, "richtungen": ["x", "z"]},
            ],
        )
        assert n_alle < len(baue_aufgabe(k2).aufgabe.gesperrte_dofs)

    def test_eine_richtung_ohne_jede_lagerung_wird_gemeldet(self, ordner):
        k = _lies(ordner, [{"name": "a", "auswahl": LINKS, "richtungen": ["x"]}])
        with pytest.raises(ValueError, match="y.*z|z.*y"):
            baue_aufgabe(k)

    def test_im_gedrehten_druckkoordinatensystem_dreht_die_richtung_mit(self, ordner):
        """CAD-y wird Druck-z, wenn der Balken auf der Seite druckt (Bettnormale +y)."""
        k = _lies(
            ordner,
            [
                {"name": "a", "auswahl": LINKS},
                {"name": "b", "auswahl": UNTEN, "richtungen": ["y"]},
            ],
            bett=(0, 1, 0),
            kraft=(0, 0, -10),
        )
        aufbau = baue_aufgabe(k)
        achse = int(np.argmax(np.abs(aufbau.system.richtung_hin([0, 1, 0]))))
        gesperrt_b = _achsen_der_gesperrten(aufbau)
        assert achse in gesperrt_b


class TestAchsparallel:
    def test_eine_schraege_drehung_wird_gemeldet(self):
        from types import SimpleNamespace

        from strukturoptimierer.geometry_in.aufbau import druckachsen

        c, s = np.cos(np.pi / 4), np.sin(np.pi / 4)
        system = SimpleNamespace(drehmatrix=np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]]))
        with pytest.raises(ValueError, match="achsparallel"):
            druckachsen(system, ("x",))

    def test_eine_vertauschung_wird_gefunden(self):
        from types import SimpleNamespace

        from strukturoptimierer.geometry_in.aufbau import druckachsen

        # Druck-z = CAD-y, Druck-y = -CAD-z
        system = SimpleNamespace(drehmatrix=np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]))
        assert druckachsen(system, ("x", "y", "z")) == (0, 2, 1)

    def test_ohne_richtungen_gibt_es_alle_ohne_rechnung(self):
        from types import SimpleNamespace

        from strukturoptimierer.geometry_in.aufbau import druckachsen

        schief = SimpleNamespace(drehmatrix=np.eye(3) * 0.5)
        assert druckachsen(schief, ("x", "y", "z")) == (0, 1, 2)


class TestImNachweisAmNetz:
    def test_das_netz_sperrt_dieselben_richtungen(self, ordner):
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
        from strukturoptimierer.validation.tetraeder_fe import baue_basis, doflagen, quadernetz

        k = _lies(
            ordner,
            [
                {"name": "a", "auswahl": LINKS, "richtungen": ["x", "y"]},
                {"name": "b", "auswahl": UNTEN, "richtungen": ["z"]},
            ],
        )
        aufbau = baue_aufgabe(k)
        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (12, 4, 2))
        basis = baue_basis(knoten, tets, ordnung=2)
        gesperrt, _ = randbedingungen_am_netz(k, aufbau.system, basis, 1.5)
        orte = doflagen(basis)
        gesperrt = np.asarray(gesperrt, dtype=int)
        achse = gesperrt % 3
        assert {int(a) for a in achse} == {0, 1, 2}
        # x und y nur am linken Lager, z nur am unteren Lager.
        assert np.all(orte[gesperrt[achse != 2], 0] <= 1.5 + 1e-9)
        assert np.all(orte[gesperrt[achse == 2], 2] <= 1.5 + 1e-9)
        assert np.any(
            orte[gesperrt[achse == 2], 0] > 5.0
        )  # das untere Lager reicht über den Balken
