# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""STEP-Export eines Ergebnisses: Lauf mit STEP-Bauteil, dann Export auf Wunsch.

Der Lauf schreibt `ergebnis_optimiert.stl` und `export_info.json`; der Export
braucht nur diese beiden und die Bauteildatei. Geprüft wird der ganze Weg
(kleinstes Bauteil, drei Iterationen): Die exakte Zone kommt als Zylinder-
oder Ebenenfläche in die STEP-Datei, der Körper ist gültig, und das STL ist
trotzdem vorhanden.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("trimesh")
pytest.importorskip("OCP", reason="OpenCASCADE (cadquery-ocp-novtk) ist nicht installiert")

from hilfen import schreibe_step_quader  # noqa: E402

from voxwerk import projekt as modul  # noqa: E402
from voxwerk.cli import haupt  # noqa: E402
from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402
from voxwerk.postprocess.cad_koerper import (  # noqa: E402
    facettiere,
    ist_gueltig,
    lies_step_koerper,
    volumen,
    zonenform,
    zonenkoerper,
)
from voxwerk.step_export import exportiere_ergebnis_step  # noqa: E402

RING = {
    "mittelpunkt_mm": [12, 6, 3],
    "achse": [0, 0, 1],
    "innen_radius_mm": 1.5,
    "aussen_radius_mm": 4.5,
    "laenge_mm": 6,
}

KONFIGURATION = """version: 1
bauraum:
  datei: bauteil.step
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 6
  bruecke_aktiv: true
  support_aktiv: true
  min_durchmesser_xy_mm: 6.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach
material: pla_basic
voxelgroesse_mm: 2.0
ziel:
  gewichtsreduktion: {prozent: 50}
lager:
  - name: links
    auswahl:
      ebene: {punkt_mm: [0, 0, 0], normale: [-1, 0, 0]}
kraefte:
  - name: rechts
    lastfall: 1
    auswahl:
      ebene: {punkt_mm: [24, 0, 0], normale: [1, 0, 0]}
    kraft_N: [0, 0, -50]
geschuetzt:
  - name: ring
    auswahl:
      hohlzylinder: {mittelpunkt_mm: [12, 6, 3], achse: [0, 0, 1], innen_radius_mm: 1.5,
                     aussen_radius_mm: 4.5, laenge_mm: 6}
experte: {}
"""


@pytest.fixture
def lauf(tmp_path: Path) -> Path:
    schreibe_step_quader(tmp_path / "bauteil.step", 24.0, 12.0, 6.0)
    datei = tmp_path / "lauf.yaml"
    datei.write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "materials").mkdir()
    shutil.copy(
        mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials" / "pla_basic.yaml"
    )
    ziel = tmp_path / "ergebnis"
    modul.rechne_projekt(datei, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None)
    return ziel


class TestDerLauf:
    def test_schreibt_netz_vor_dem_cad_und_die_exportangaben(self, lauf: Path) -> None:
        assert (lauf / "ergebnis.stl").is_file()
        assert (lauf / "ergebnis_optimiert.stl").is_file()
        info = json.loads((lauf / "export_info.json").read_text(encoding="utf-8"))
        assert info["lage"] == "flach"
        assert Path(info["bauraum"]).name == "bauteil.step"
        assert [g["name"] for g in info["geschuetzt"]] == ["ring"]
        assert info["geschuetzt"][0]["art"] == "hohlzylinder"
        assert len(info["drehmatrix"]) == 3

    def test_die_zone_kam_als_exakter_koerper_ins_stl(self, lauf: Path) -> None:
        import trimesh

        netz = trimesh.load(str(lauf / "ergebnis.stl"), force="mesh")
        assert netz.is_watertight
        ring = facettiere(zonenkoerper(zonenform("ring", "hohlzylinder", RING)))
        drin = trimesh.boolean.intersection([netz, ring], engine="manifold").volume
        assert drin / ring.volume > 0.99


class TestDerExport:
    def test_schreibt_einen_gueltigen_koerper_mit_zylinderflaechen(self, lauf: Path) -> None:
        from OCP.BRep import BRep_Tool
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS

        meldungen: list[str] = []
        datei = exportiere_ergebnis_step(lauf, melde=meldungen.append)
        assert datei == lauf / "ergebnis.step" and datei.is_file()
        koerper = lies_step_koerper(datei)
        assert ist_gueltig(koerper)
        assert 0.0 < volumen(koerper) <= 24 * 12 * 6
        arten = []
        explorer = TopExp_Explorer(koerper, TopAbs_FACE)
        while explorer.More():
            flaeche = TopoDS.Face(explorer.Current())
            arten.append(BRep_Tool.Surface_s(flaeche).DynamicType().Name())
            explorer.Next()
        assert "Geom_CylindricalSurface" in arten
        assert meldungen

    def test_eigenes_ziel(self, lauf: Path, tmp_path: Path) -> None:
        ziel = tmp_path / "ausgabe" / "teil.step"
        ziel.parent.mkdir()
        assert exportiere_ergebnis_step(lauf, ziel, melde=lambda _t: None) == ziel
        assert ziel.is_file()

    def test_ein_ordner_ohne_ergebnis_wird_gemeldet(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="fehlt das optimierte Netz"):
            exportiere_ergebnis_step(tmp_path, melde=lambda _t: None)

    def test_ein_verschobenes_bauteil_wird_gemeldet(self, lauf: Path) -> None:
        info = json.loads((lauf / "export_info.json").read_text(encoding="utf-8"))
        info["bauraum"] = str(lauf / "gibtsnicht.step")
        (lauf / "export_info.json").write_text(json.dumps(info), encoding="utf-8")
        with pytest.raises(FileNotFoundError, match="gibt es nicht mehr"):
            exportiere_ergebnis_step(lauf, melde=lambda _t: None)

    def test_ueber_die_kommandozeile(self, lauf: Path, capsys: pytest.CaptureFixture) -> None:
        assert haupt(["export-step", str(lauf)]) == 0
        assert (lauf / "ergebnis.step").is_file()
        assert "STEP-Export" in capsys.readouterr().out
