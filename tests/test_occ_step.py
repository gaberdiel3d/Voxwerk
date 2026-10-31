"""Optionaler STEP-Import mit pythonocc."""

from pathlib import Path

import pytest

from strukturoptimierer.geometry_in.laden import lade_geometrie

pytest.importorskip("OCC.Core")


def test_occ_liefert_cad_volumen_und_flaechen():
    g = lade_geometrie(Path("examples/Test 1.step"), netzfeinheit_mm=1.0)
    assert g.cad_volumen_mm3 == pytest.approx(275850.38762664254)
    assert g.netz.is_watertight
    assert len(set(g.flaechennummer)) == 9
    assert g.einheit == "mm"


def test_occ_braucht_gmsh_nicht(monkeypatch):
    import strukturoptimierer.validation.gmsh as gmsh

    def nicht_aufrufen(*args, **kwargs):
        raise AssertionError("Der Gmsh-Pfad wurde trotz pythonocc aufgerufen.")

    monkeypatch.setattr(gmsh, "vernetze_step_flaechen", nicht_aufrufen)
    g = lade_geometrie(Path("examples/Test 1.step"), netzfeinheit_mm=1.0)
    assert len(g.netz.faces) > 0


def test_eine_flaeche_ohne_dreiecke_haelt_die_schleife_nicht_an(monkeypatch):
    """Eine leere Teilvernetzung darf die Flaechenschleife nicht festhalten.

    Der Zaehler wandelt eine Endlosschleife in einen Fehlschlag um.
    """
    import trimesh

    from strukturoptimierer.validation.occ_step import lies_occ_step

    echt = trimesh.load_mesh
    aufrufe = []

    def leer_beim_ersten(*args, **kwargs):
        aufrufe.append(1)
        if len(aufrufe) > 200:
            raise AssertionError("Die Flaechenschleife dreht sich im Kreis.")
        netz = echt(*args, **kwargs)
        if len(aufrufe) == 1:
            return trimesh.Trimesh()
        return netz

    monkeypatch.setattr(trimesh, "load_mesh", leer_beim_ersten)
    _punkte, _dreiecke, flaechennummer, _volumen, _diagonale = lies_occ_step(
        Path("examples/Test 1.step"), 1.0
    )
    assert len(aufrufe) == 9
    assert len(set(flaechennummer)) == 8
