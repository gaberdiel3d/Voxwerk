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


def _zylinder_step(ordner: Path, radius_mm: float) -> Path:
    from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCC.Core.IFSelect import IFSelect_RetDone
    from OCC.Core.STEPControl import STEPControl_AsIs, STEPControl_Writer

    form = BRepPrimAPI_MakeCylinder(
        gp_Ax2(gp_Pnt(0.0, 0.0, 0.0), gp_Dir(0.0, 0.0, 1.0)), radius_mm, 20.0
    ).Shape()
    schreiber = STEPControl_Writer()
    schreiber.Transfer(form, STEPControl_AsIs)
    pfad = ordner / "zylinder.step"
    assert schreiber.Write(str(pfad)) == IFSelect_RetDone
    return pfad


def _volumenfehler(pfad: Path, feinheit_mm: float) -> float:
    import trimesh

    from strukturoptimierer.validation.occ_step import lies_occ_step

    punkte, dreiecke, _nummern, cad_volumen, _diagonale = lies_occ_step(pfad, feinheit_mm)
    netz = trimesh.Trimesh(vertices=punkte, faces=dreiecke, process=False)
    netz.merge_vertices()
    return abs(netz.volume) / cad_volumen - 1.0


def test_feinere_netzfeinheit_bildet_grosse_radien_genauer_ab(tmp_path):
    """Gemessen am 31.10.2026 (R = 100 mm): -0,641 / -0,325 / -0,166 % bei 1,0 / 0,5 / 0,25 mm.

    Bei einer Voxelkante von 1 mm ruft `baue_aufgabe` mit 0,5 mm auf; die Grenzen
    unten lassen etwas Luft, halten aber fest, dass die Feinheit wirkt und dass
    die Haut dort nicht gröber als etwa ein Viertel Voxel von der Rundung abweicht.
    """
    pfad = _zylinder_step(tmp_path, 100.0)
    grob, mittel, fein = (_volumenfehler(pfad, f) for f in (1.0, 0.5, 0.25))
    assert abs(grob) > abs(mittel) > abs(fein)
    assert abs(mittel) < 0.004
    assert abs(fein) < 0.002


def test_bei_kleinem_radius_bestimmt_der_winkel_die_haut(tmp_path):
    """R = 10 mm: Die Feinheit ändert nichts, der Fehler bleibt unter einem Prozent."""
    pfad = _zylinder_step(tmp_path, 10.0)
    fehler = {f: _volumenfehler(pfad, f) for f in (2.0, 0.5)}
    assert fehler[2.0] == pytest.approx(fehler[0.5])
    assert abs(fehler[0.5]) < 0.01
