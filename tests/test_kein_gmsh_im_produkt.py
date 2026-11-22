# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gmsh ist aus dem Produkt entfernt, und OCP ist der einzige STEP-Leser.

**Der Anlass.** Das Programm soll verkauft werden. Gmsh steht unter GPL-2+;
die Ausnahme in seiner Lizenz deckt nur Netgen, METIS, OpenCASCADE und
ParaView. Seit dem 01.11.2026 vernetzt fTetWild den Nachweis, und seit
demselben Tag liest OCP (cadquery-ocp-novtk) die STEP-Dateien. Der
Gmsh-Adapter liegt nur noch als Vergleichswerkzeug unter
`spikes/gmsh_adapter.py` und wird nicht ausgeliefert.

Geprüft wird am Syntaxbaum, nicht am Text: In Docstrings steht "Gmsh" zu
Recht, als Geschichte. Ein Textvergleich würde daran scheitern.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
QUELLE = WURZEL / "src" / "voxwerk"
TEIL = WURZEL / "examples" / "Test 1.step"


def _eingebunden(pfad: Path) -> set[str]:
    """Alle Module, die eine Datei einbindet, voll ausgeschrieben."""
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    namen: set[str] = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            namen.update(a.name for a in knoten.names)
        elif isinstance(knoten, ast.ImportFrom) and knoten.module:
            namen.add(knoten.module)
            # `from voxwerk.validation import gmsh`
            namen.update(f"{knoten.module}.{a.name}" for a in knoten.names)
    return namen


def _dateien() -> list[Path]:
    dateien = sorted(QUELLE.rglob("*.py"))
    assert len(dateien) > 50, "Sonst prüfte dieser Test nichts."
    return dateien


class TestKeinGmshImQuelltext:
    def test_kein_import_gmsh(self):
        verstoesse = [
            f"{p.relative_to(WURZEL)}: {n}"
            for p in _dateien()
            for n in _eingebunden(p)
            if n.split(".")[0] == "gmsh"
        ]
        assert not verstoesse, "\n".join(verstoesse)

    def test_kein_verweis_auf_den_gmsh_adapter(self):
        verstoesse = [
            f"{p.relative_to(WURZEL)}: {n}"
            for p in _dateien()
            for n in _eingebunden(p)
            if n.startswith("voxwerk.validation.gmsh")
        ]
        assert not verstoesse, "\n".join(verstoesse)

    def test_der_adapter_liegt_nicht_mehr_im_paket(self):
        assert not (QUELLE / "validation" / "gmsh.py").exists()
        assert importlib.util.find_spec("voxwerk.validation.gmsh") is None

    def test_kein_pythonocc_mehr(self):
        """pythonocc-core (`OCC.Core`) ist durch OCP ersetzt, nicht daneben gestellt."""
        verstoesse = [
            f"{p.relative_to(WURZEL)}: {n}"
            for p in _dateien()
            for n in _eingebunden(p)
            if n.split(".")[0] == "OCC"
        ]
        assert not verstoesse, "\n".join(verstoesse)


class TestOhneOcpEineKlareMeldung:
    """Kein stiller Rückfall: Fehlt OCP, bricht das STEP-Einlesen mit Abhilfe ab."""

    def test_meldung_nennt_das_paket_und_den_befehl(self, monkeypatch):
        from voxwerk.geometry_in.laden import lade_geometrie

        # Auch schon geladene Untermodule sperren: Sonst fände `from OCP.X
        # import Y` sie im Zwischenspeicher, ohne das Paket zu fragen.
        for name in [n for n in sys.modules if n == "OCP" or n.startswith("OCP.")]:
            monkeypatch.setitem(sys.modules, name, None)
        monkeypatch.setitem(sys.modules, "OCP", None)

        with pytest.raises(RuntimeError) as fehler:
            lade_geometrie(TEIL)
        meldung = str(fehler.value)
        assert "Zum Einlesen von STEP wird cadquery-ocp-novtk gebraucht" in meldung
        assert "pip install cadquery-ocp-novtk" in meldung

    def test_stl_braucht_ocp_nicht(self, monkeypatch, tmp_path):
        """Nur STEP hängt an OCP; ein Dreiecksnetz lädt auch ohne."""
        trimesh = pytest.importorskip("trimesh")
        from voxwerk.geometry_in.laden import lade_geometrie

        for name in [n for n in sys.modules if n == "OCP" or n.startswith("OCP.")]:
            monkeypatch.setitem(sys.modules, name, None)
        monkeypatch.setitem(sys.modules, "OCP", None)

        stl = tmp_path / "wuerfel.stl"
        trimesh.creation.box(extents=(2.0, 2.0, 2.0)).export(str(stl))
        g = lade_geometrie(stl, einheit="mm")
        assert g.netz.volume == pytest.approx(8.0)
