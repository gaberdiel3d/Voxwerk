# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""STEP-Einlesen mit OCP (cadquery-ocp-novtk), dem einzigen STEP-Leser.

Seit dem 01.11.2026 liest OCP jede STEP-Datei; der pythonocc-Pfad und der
Gmsh-Rückfall sind entfallen (Gmsh steht unter GPL-2+ und sperrte den
Verkauf, siehe docs/stueckliste.md).

**Die Referenzwerte des Testteils** stammen aus dem Prüfauftrag vom
01.11.2026: pythonocc und OCP lieferten auf vier STEP-Dateien dieselben
Zahlen, für `examples/Test 1.step` mit der Vorgabefeinheit (Diagonale / 50)
Volumen 275850.38762664254 mm³, Diagonale 169.5582498730156 mm, 336 Dreiecke
auf 9 Flächen.

**Die Dreiecke kommen unmittelbar aus der Triangulation** des CAD-Kerns, nicht
über eine STL-Datei je Fläche. Der Umweg schrieb und las für jede Fläche eine
Datei; gemessen am 01.11.2026 dauerte das ganze Einlesen des Testteils so
42 ms, auf dem kurzen Weg 17 ms. Dass der kurze Weg dasselbe
Netz liefert -- dieselben Dreiecke je Fläche, dieselbe Umlaufrichtung, dasselbe
Volumen --, prüft `TestDieTriangulationGleichtDemStlWeg` gegen den alten Weg,
der dafür im Test nachgebaut ist.
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("OCP")
trimesh = pytest.importorskip("trimesh")

from hilfen import schreibe_step_quader, schreibe_step_zylinder  # noqa: E402

from voxwerk.geometry_in.laden import lade_geometrie  # noqa: E402
from voxwerk.validation import occ_step  # noqa: E402
from voxwerk.validation.occ_step import lies_occ_step  # noqa: E402

WURZEL = Path(__file__).resolve().parents[1]
TEIL = WURZEL / "examples" / "Test 1.step"


# --------------------------------------------------------------------------- #
# Referenzwerte
# --------------------------------------------------------------------------- #


class TestReferenzwerteDesTestteils:
    def test_volumen_und_diagonale_aus_dem_cad_kern(self):
        _p, _d, _f, volumen, diagonale = lies_occ_step(TEIL, None)
        assert volumen == pytest.approx(275850.38762664254, rel=1e-12)
        assert diagonale == pytest.approx(169.5582498730156, rel=1e-12)

    def test_dreiecke_und_flaechen(self):
        _p, dreiecke, flaechennummer, _v, _diag = lies_occ_step(TEIL, None)
        assert len(dreiecke) == 336
        assert len(flaechennummer) == len(dreiecke)

    def test_flaechennummern_laufen_luecklos_ab_null(self):
        """Wie früher beim Gmsh-Pfad: 0, 1, 2 ... -- als Index verwendbar."""
        _p, _d, flaechennummer, _v, _diag = lies_occ_step(TEIL, None)
        assert np.array_equal(np.unique(flaechennummer), np.arange(9))

    def test_ueber_lade_geometrie(self):
        g = lade_geometrie(TEIL, netzfeinheit_mm=1.0)
        assert g.cad_volumen_mm3 == pytest.approx(275850.38762664254, rel=1e-12)
        assert g.netz.is_watertight
        assert g.netz.volume > 0.0
        assert g.netz.volume == pytest.approx(g.cad_volumen_mm3, rel=0.01)
        assert len(g.flaechennummer) == len(g.netz.faces)
        assert len(set(g.flaechennummer.tolist())) == 9
        assert g.einheit == "mm"
        assert g.einheit_quelle == "aus der Datei gelesen"


# --------------------------------------------------------------------------- #
# Selbst erzeugte Körper mit exaktem Volumen
# --------------------------------------------------------------------------- #


class TestSelbstErzeugteKoerper:
    def test_quader_exakt(self, tmp_path):
        """Ebene Flächen: Auch das Dreiecksnetz trifft das Volumen exakt."""
        g = lade_geometrie(schreibe_step_quader(tmp_path / "quader.step", 10, 6, 4), None, 1.0)
        assert g.cad_volumen_mm3 == pytest.approx(240.0, rel=1e-12)
        assert g.netz.volume == pytest.approx(240.0, rel=1e-9)
        assert np.allclose(g.abmessungen_mm, [10.0, 6.0, 4.0], atol=1e-9)
        assert np.array_equal(np.unique(g.flaechennummer), np.arange(6))
        assert g.netz.is_watertight

    def test_zylinder_exakt(self, tmp_path):
        """Das CAD-Volumen ist exakt; das Netz liegt als Vieleck innen, also darunter."""
        pfad = schreibe_step_zylinder(tmp_path / "zylinder.step", 5.0, 20.0)
        g = lade_geometrie(pfad, netzfeinheit_mm=0.5)
        soll = math.pi * 5.0**2 * 20.0
        assert g.cad_volumen_mm3 == pytest.approx(soll, rel=1e-9)
        assert g.netz.volume < soll
        assert g.netz.volume == pytest.approx(soll, rel=0.01)
        assert len(set(g.flaechennummer.tolist())) == 3
        assert g.netz.is_watertight


# --------------------------------------------------------------------------- #
# Der kurze Weg gegen den alten STL-Weg
# --------------------------------------------------------------------------- #


def _kenngroessen(punkte, dreiecke, flaechennummer, anzahl):
    """Je Fläche: Dreiecke, vorzeichenbehafteter Volumenbeitrag, Inhalt."""
    a, b, c = (punkte[dreiecke[:, i]] for i in range(3))
    beitrag = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0
    inhalt = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    return (
        np.bincount(flaechennummer, minlength=anzahl),
        np.bincount(flaechennummer, weights=beitrag, minlength=anzahl),
        np.bincount(flaechennummer, weights=inhalt, minlength=anzahl),
    )


def _stl_weg(pfad: Path, feinheit_mm: float, ordner: Path):
    """Der Weg bis zum 01.11.2026, nachgebaut: je Fläche eine STL, mit trimesh gelesen."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.STEPControl import STEPControl_Reader
    from OCP.StlAPI import StlAPI_Writer
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer

    leser = STEPControl_Reader()
    assert int(leser.ReadFile(str(pfad))) == 1
    leser.TransferRoots()
    form = leser.OneShape()
    punkte, dreiecke, nummern = [], [], []
    explorer = TopExp_Explorer(form, TopAbs_FACE)
    nummer = 0
    while explorer.More():
        flaeche = explorer.Current()
        explorer.Next()
        BRepMesh_IncrementalMesh(flaeche, feinheit_mm, False, 0.5, False)
        datei = ordner / f"stl_weg_{nummer}.stl"
        schreiber = StlAPI_Writer()
        schreiber.ASCIIMode = False
        assert schreiber.Write(flaeche, str(datei))
        teil = trimesh.load_mesh(datei, process=False)
        versatz = sum(len(p) for p in punkte)
        punkte.append(np.asarray(teil.vertices, dtype=np.float64))
        dreiecke.append(np.asarray(teil.faces, dtype=np.int64) + versatz)
        nummern.append(np.full(len(teil.faces), nummer, dtype=np.int64))
        nummer += 1
    return np.vstack(punkte), np.vstack(dreiecke), np.concatenate(nummern), nummer


@pytest.fixture(params=["testteil", "zylinder"])
def fall(request, tmp_path):
    if request.param == "testteil":
        return TEIL, 1.0
    return schreibe_step_zylinder(tmp_path / "zylinder.step", 10.0, 20.0), 0.5


class TestDieTriangulationGleichtDemStlWeg:
    """Belegt, dass der kurze Weg dasselbe Netz liefert wie der alte."""

    def test_dreiecke_volumen_und_inhalt_je_flaeche(self, fall, tmp_path):
        pfad, feinheit = fall
        alt_p, alt_d, alt_f, anzahl = _stl_weg(pfad, feinheit, tmp_path)
        neu_p, neu_d, neu_f, cad_volumen, _diag = lies_occ_step(pfad, feinheit)

        alt = _kenngroessen(alt_p, alt_d, alt_f, anzahl)
        neu = _kenngroessen(neu_p, neu_d, neu_f, anzahl)
        assert np.array_equal(neu[0], alt[0]), "Dreiecke je Fläche"
        # Die STL speichert float32; daher keine Gleichheit bis aufs letzte Bit.
        # Ein umgedrehtes Flächenstück fiele im Volumenbeitrag um das Doppelte auf.
        assert np.allclose(neu[1], alt[1], rtol=0.0, atol=1e-6 * cad_volumen), "Umlaufrichtung"
        assert np.allclose(neu[2], alt[2], rtol=1e-5), "Inhalt je Fläche"

    def test_umlaufrichtung_nach_aussen(self, fall):
        """Positives Volumen schon roh, ohne dass `_lade_step` umdrehen muss."""
        pfad, feinheit = fall
        punkte, dreiecke, _f, cad_volumen, _diag = lies_occ_step(pfad, feinheit)
        netz = trimesh.Trimesh(vertices=punkte, faces=dreiecke, process=False)
        netz.merge_vertices()
        assert netz.is_watertight
        assert netz.volume > 0.0
        assert netz.volume == pytest.approx(cad_volumen, rel=0.01)


# --------------------------------------------------------------------------- #
# Randfälle
# --------------------------------------------------------------------------- #


def test_eine_flaeche_ohne_dreiecke_haelt_die_schleife_nicht_an(monkeypatch):
    """Eine leere Teilvernetzung darf die Flächenschleife nicht festhalten.

    Der Zähler wandelt eine Endlosschleife in einen Fehlschlag um.
    """
    echt = occ_step._dreiecke_der_flaeche
    aufrufe = []

    def leer_beim_ersten(flaeche):
        aufrufe.append(1)
        if len(aufrufe) > 200:
            raise AssertionError("Die Flächenschleife dreht sich im Kreis.")
        punkte, dreiecke = echt(flaeche)
        if len(aufrufe) == 1:
            return punkte[:0], dreiecke[:0]
        return punkte, dreiecke

    monkeypatch.setattr(occ_step, "_dreiecke_der_flaeche", leer_beim_ersten)
    _punkte, _dreiecke, flaechennummer, _volumen, _diagonale = lies_occ_step(TEIL, 1.0)
    assert len(aufrufe) == 9
    assert np.array_equal(np.unique(flaechennummer), np.arange(8))


def test_unlesbare_datei_wird_gemeldet(tmp_path):
    pfad = tmp_path / "kaputt.step"
    pfad.write_text("das ist kein STEP\n", encoding="utf-8")
    with pytest.raises(ValueError, match="nicht lesen"):
        lies_occ_step(pfad, 1.0)


def test_laedt_ohne_gmsh(monkeypatch):
    """Weder das Gmsh-Modul noch irgendein Fremdprogramm wird gebraucht."""

    def verboten(*_a, **_k):
        raise AssertionError("Beim STEP-Einlesen wurde ein Fremdprogramm gestartet.")

    monkeypatch.setitem(sys.modules, "gmsh", None)
    monkeypatch.setitem(sys.modules, "voxwerk.validation.gmsh", None)
    monkeypatch.setattr(subprocess, "run", verboten)
    monkeypatch.setattr(subprocess, "Popen", verboten)
    g = lade_geometrie(TEIL, netzfeinheit_mm=1.0)
    assert len(g.netz.faces) > 0
    assert len(set(g.flaechennummer.tolist())) == 9


def test_der_leser_schreibt_nichts_auf_die_konsole(capfd):
    """Das Einlesen bleibt still; in der Kommandozeile stünde Rauschen mitten im Fortschritt.

    Gemessen am 01.11.2026 mit OCP 8.0.1.1: Der STEP-*Writer* schreibt seine
    Statistik auf stdout (sichtbar in diesen Tests), der *Reader* nichts. Eine
    Unterdrückung ist deshalb nicht eingebaut; dieser Test schlägt an, wenn
    eine andere Fassung das ändert. `capfd`, nicht `capsys`: Die Ausgabe käme
    aus C++, nicht aus Python.
    """
    lies_occ_step(TEIL, None)
    ausgabe = capfd.readouterr()
    assert ausgabe.out == ""


# --------------------------------------------------------------------------- #
# Netzfeinheit
# --------------------------------------------------------------------------- #


def _volumenfehler(pfad: Path, feinheit_mm: float) -> float:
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
    pfad = schreibe_step_zylinder(tmp_path / "zylinder.step", 100.0, 20.0)
    grob, mittel, fein = (_volumenfehler(pfad, f) for f in (1.0, 0.5, 0.25))
    assert abs(grob) > abs(mittel) > abs(fein)
    assert abs(mittel) < 0.004
    assert abs(fein) < 0.002


def test_bei_kleinem_radius_bestimmt_der_winkel_die_haut(tmp_path):
    """R = 10 mm: Die Feinheit ändert nichts, der Fehler bleibt unter einem Prozent."""
    pfad = schreibe_step_zylinder(tmp_path / "zylinder.step", 10.0, 20.0)
    fehler = {f: _volumenfehler(pfad, f) for f in (2.0, 0.5)}
    assert fehler[2.0] == pytest.approx(fehler[0.5])
    assert abs(fehler[0.5]) < 0.01


class TestKugelflaechenMitPol:
    """Eine Kugelfläche hat einen Pol; dort setzt OpenCASCADE ein Dreieck mit doppeltem Eckpunkt.

    Gefunden am 27.11.2026 an einer Kugelkappe auf einem Block (Probekörper für gewölbte
    Flächen): Nach dem Zusammenführen der Knoten trug eine Kante vier Dreiecke, eine andere
    eines, und das Bauteil wurde als "nicht wasserdicht" abgelehnt. Jede CAD-Datei mit einer
    Kugelfläche, deren Pol im Bauteil liegt, war damit nicht ladbar.
    """

    @pytest.mark.parametrize("radius, stich", [(200.0, 1.0), (30.0, 8.0)])
    def test_eine_kugelkappe_wird_dicht_geladen(self, tmp_path, radius, stich):
        from hilfen import schreibe_step_kuppel

        from voxwerk.geometry_in.laden import lade_geometrie

        geladen = lade_geometrie(schreibe_step_kuppel(tmp_path / "kuppel.step", radius, stich))
        assert geladen.netz.is_watertight
        assert len(geladen.flaechennummer) == len(geladen.netz.faces)
        assert len(np.unique(geladen.flaechennummer)) == 7  # 6 Seiten (oben mit Loch) und Kappe
        kappe = np.pi * stich**2 * (3.0 * radius - stich) / 3.0
        assert geladen.cad_volumen_mm3 == pytest.approx(25000.0 + kappe, rel=1e-9)
        assert geladen.netz.volume == pytest.approx(geladen.cad_volumen_mm3, rel=0.01)


class TestFlaechenarten:
    """Je CAD-Fläche ihre Art aus OpenCASCADE (27.11.2026).

    Damit erkennt das Fenster eine Kugelkappe nicht mehr als flachen Kegel: Eine Fläche, deren
    Art bekannt ist, kann keine andere sein.
    """

    def test_die_kuppel_hat_sechs_ebenen_und_eine_kugel(self, tmp_path):
        from hilfen import schreibe_step_kuppel

        geladen = lade_geometrie(schreibe_step_kuppel(tmp_path / "k.step", 200.0, 1.0))
        arten = list(geladen.flaechenart)
        assert len(arten) == len(np.unique(geladen.flaechennummer))
        assert sorted(arten) == ["ebene"] * 6 + ["kugel"]

    def test_der_zylinder_hat_einen_mantel_und_zwei_deckel(self, tmp_path):
        geladen = lade_geometrie(schreibe_step_zylinder(tmp_path / "z.step", 5.0, 10.0))
        assert sorted(geladen.flaechenart) == ["ebene", "ebene", "zylinder"]

    def test_die_alte_schnittstelle_bleibt(self):
        assert len(lies_occ_step(TEIL, None)) == 5
