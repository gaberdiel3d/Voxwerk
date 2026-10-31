"""Tests des Gmsh-Adapters.

Konzept, "Externe Bausteine hinter Adaptern": "Gmsh (Netz) ... Jeder Adapter
bekommt einen Test mit einer Beispieldatei. Ohne diese Bausteine laeuft der
Kern weiter."

Gmsh wird **als eigenes Programm** aufgerufen, nicht als Python-Modul
eingebunden. Der Grund ist die Lizenz: Gmsh steht unter GPL-2+, und ein
Einbinden im selben Prozess wuerde auf das ganze Programm abfaerben. Zwei
getrennte Programme, die Dateien austauschen, tun das nicht. Diese Tests
pruefen deshalb auch, dass der Adapter ohne `import gmsh` auskommt.

Tests, die Gmsh brauchen, werden uebersprungen, wenn es nicht **antwortet** --
nicht wenn die Datei fehlt. Auf diesem Rechner blockiert Smart App Control
zeitweise Programme, die vorhanden sind.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from strukturoptimierer.validation.gmsh import (
    GmshFehlt,
    StepKenndaten,
    finde_gmsh,
    gmsh_benutzbar,
    lies_msh_tetraeder,
    lies_step_kenndaten,
    ohne_farbcodes,
    tetraedervolumen,
    vernetze_step_oberflaeche,
    vernetze_tetraeder,
)

braucht_gmsh = pytest.mark.skipif(
    gmsh_benutzbar() is not None, reason=f"Gmsh antwortet nicht: {gmsh_benutzbar()}"
)

# Quader 20 x 4 x 3 mm mit einer durchgehenden Bohrung r = 1 mm.
SOLL_VOLUMEN = 20.0 * 4.0 * 3.0 - np.pi * 1.0**2 * 3.0


@pytest.fixture(scope="module")
def beispielteil(tmp_path_factory) -> Path:
    """Eine STEP-Datei, erzeugt mit Gmsh selbst -- ganz ohne das Python-Modul."""
    if gmsh_benutzbar() is not None:
        pytest.skip("Gmsh antwortet nicht")
    ordner = tmp_path_factory.mktemp("gmsh")
    ziel = ordner / "teil.step"
    from strukturoptimierer.validation.gmsh import rufe_gmsh

    skript = ordner / "bau.geo"
    skript.write_text(
        'SetFactory("OpenCASCADE");\n'
        "Box(1) = {0,0,0, 20,4,3};\n"
        "Cylinder(2) = {5,2,-1, 0,0,5, 1.0};\n"
        "BooleanDifference{ Volume{1}; Delete; }{ Volume{2}; Delete; }\n"
        f'Save "{ziel.as_posix()}";\n',
        encoding="utf-8",
    )
    rufe_gmsh([str(skript), "-0"], ordner)
    if not ziel.is_file():
        pytest.skip("Die Beispiel-STEP ließ sich nicht erzeugen")
    return ziel


class TestFarbcodes:
    """Gmsh faerbt seine Meldungen ein. Wer das nicht abstreift, parst Muell."""

    def test_escape_folgen_werden_entfernt(self):
        roh = "\x1b[34mCAD_VOLUMEN 240\x1b[0m"
        assert ohne_farbcodes(roh) == "CAD_VOLUMEN 240"

    def test_gewoehnlicher_text_bleibt_unveraendert(self):
        assert ohne_farbcodes("Info : fertig") == "Info : fertig"

    def test_mehrere_zeilen(self):
        roh = "\x1b[1m\x1b[31mError\x1b[0m\n\x1b[34mWert 1.5\x1b[0m\n"
        assert ohne_farbcodes(roh) == "Error\nWert 1.5\n"


class TestFinden:
    def test_gmsh_wird_gefunden(self):
        """Der Starter liegt dem PyPI-Paket bei; ohne ihn gibt es None."""
        pfad = finde_gmsh()
        assert pfad is None or pfad.is_file()

    @braucht_gmsh
    def test_benutzbar_meldet_keinen_grund(self):
        assert gmsh_benutzbar() is None


class TestStepKenndaten:
    """Das exakte CAD-Volumen muss auch ueber die Kommandozeile erreichbar sein."""

    @braucht_gmsh
    def test_volumen_und_koerperzahl(self, beispielteil: Path):
        kenndaten = lies_step_kenndaten(beispielteil)
        assert isinstance(kenndaten, StepKenndaten)
        assert kenndaten.anzahl_koerper == 1
        # Das ist der exakte Wert des CAD-Kerns, nicht der eines Netzes.
        assert kenndaten.volumen_mm3 == pytest.approx(SOLL_VOLUMEN, rel=1e-9)

    @braucht_gmsh
    def test_begrenzungsquader(self, beispielteil: Path):
        kenndaten = lies_step_kenndaten(beispielteil)
        assert kenndaten.bbox_min_mm == pytest.approx((0.0, 0.0, 0.0), abs=1e-5)
        assert kenndaten.bbox_max_mm == pytest.approx((20.0, 4.0, 3.0), abs=1e-5)
        assert kenndaten.diagonale_mm == pytest.approx(np.sqrt(400 + 16 + 9), rel=1e-5)

    @braucht_gmsh
    def test_fehlende_datei_wird_gemeldet(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError, match="nicht vorhanden"):
            lies_step_kenndaten(tmp_path / "gibtsnicht.step")


class TestOberflaeche:
    """STEP zu Dreiecksnetz."""

    @braucht_gmsh
    def test_netz_ist_wasserdicht_und_trifft_das_volumen(self, beispielteil: Path, tmp_path: Path):
        trimesh = pytest.importorskip("trimesh")
        ziel = tmp_path / "teil.stl"
        vernetze_step_oberflaeche(beispielteil, ziel, elementgroesse_mm=0.8)
        assert ziel.is_file()

        netz = trimesh.load_mesh(str(ziel))
        assert netz.is_watertight
        # Die Facettierung macht das Teil leicht groesser: Das Vieleck in der
        # Bohrung liegt innerhalb des Kreises, also fehlt dort weniger Material.
        assert netz.volume == pytest.approx(SOLL_VOLUMEN, rel=5e-3)
        assert netz.volume > SOLL_VOLUMEN

    @braucht_gmsh
    def test_feineres_netz_kommt_dem_cad_naeher(self, beispielteil: Path, tmp_path: Path):
        trimesh = pytest.importorskip("trimesh")
        abweichungen = []
        for groesse in (1.6, 0.4):
            ziel = tmp_path / f"teil_{groesse}.stl"
            vernetze_step_oberflaeche(beispielteil, ziel, elementgroesse_mm=groesse)
            netz = trimesh.load_mesh(str(ziel))
            abweichungen.append(abs(netz.volume / SOLL_VOLUMEN - 1.0))
        assert abweichungen[1] < abweichungen[0]

    @braucht_gmsh
    def test_unbrauchbare_elementgroesse_wird_abgelehnt(self, beispielteil: Path, tmp_path: Path):
        with pytest.raises(ValueError, match="positiv"):
            vernetze_step_oberflaeche(beispielteil, tmp_path / "x.stl", elementgroesse_mm=0.0)


class TestTetraeder:
    """Dreiecksnetz zu Tetraedern -- die Grundlage des Nachweises."""

    @braucht_gmsh
    def test_tetraedernetz_trifft_das_volumen_der_oberflaeche(
        self, beispielteil: Path, tmp_path: Path
    ):
        trimesh = pytest.importorskip("trimesh")
        stl = tmp_path / "teil.stl"
        vernetze_step_oberflaeche(beispielteil, stl, elementgroesse_mm=0.8)
        msh = tmp_path / "teil.msh"
        vernetze_tetraeder(stl, msh, elementgroesse_mm=1.2)

        knoten, tetraeder = lies_msh_tetraeder(msh)
        assert knoten.ndim == 2 and knoten.shape[1] == 3
        assert tetraeder.ndim == 2 and tetraeder.shape[1] == 4
        assert len(tetraeder) > 100

        oberflaeche = trimesh.load_mesh(str(stl))
        # Die Tetraeder fuellen genau den Koerper aus, den die Oberflaeche
        # umschliesst -- der Vernetzer fuegt keine Knoten auf der Haut hinzu,
        # die ihre Form aendern wuerden.
        volumen = tetraedervolumen(knoten, tetraeder).sum()
        assert volumen == pytest.approx(oberflaeche.volume, rel=1e-9)

    @braucht_gmsh
    def test_alle_tetraeder_haben_positives_volumen(self, beispielteil: Path, tmp_path: Path):
        """Umgedrehte Elemente wuerden die FE-Rechnung unbrauchbar machen."""
        stl = tmp_path / "teil.stl"
        vernetze_step_oberflaeche(beispielteil, stl, elementgroesse_mm=0.8)
        msh = tmp_path / "teil.msh"
        vernetze_tetraeder(stl, msh, elementgroesse_mm=1.2)
        knoten, tetraeder = lies_msh_tetraeder(msh)
        assert tetraedervolumen(knoten, tetraeder).min() > 0.0

    @braucht_gmsh
    def test_knotennummern_sind_lueckenlos_umgesetzt(self, beispielteil: Path, tmp_path: Path):
        """Gmsh nummeriert nicht fortlaufend; der Leser muss das abfangen."""
        stl = tmp_path / "teil.stl"
        vernetze_step_oberflaeche(beispielteil, stl, elementgroesse_mm=0.8)
        msh = tmp_path / "teil.msh"
        vernetze_tetraeder(stl, msh, elementgroesse_mm=1.2)
        knoten, tetraeder = lies_msh_tetraeder(msh)
        assert tetraeder.min() >= 0
        assert tetraeder.max() < len(knoten)

    @braucht_gmsh
    def test_adaptives_feld_verfeinert_lokal_und_spart_knoten(
        self, beispielteil: Path, tmp_path: Path
    ):
        from strukturoptimierer.validation.adaptive_netz import schreibe_gmsh_pos
        from strukturoptimierer.validation.gmsh import vernetze_tetraeder_adaptiv

        stl = tmp_path / "teil.stl"
        vernetze_step_oberflaeche(beispielteil, stl, elementgroesse_mm=0.8)
        pos = schreibe_gmsh_pos(
            tmp_path / "feld.pos",
            np.array([[5.0, 2.0, 1.5], [18.0, 2.0, 1.5]]),
            np.array([0.4, 1.6]),
        )
        adaptiv = tmp_path / "adaptiv.msh"
        vernetze_tetraeder_adaptiv(stl, adaptiv, pos, 0.4, 1.6)
        knoten, tetraeder = lies_msh_tetraeder(adaptiv)
        assert tetraedervolumen(knoten, tetraeder).min() > 0.0

        mitten = knoten[tetraeder].mean(axis=1)
        kanten = []
        for a in range(4):
            for b in range(a + 1, 4):
                kanten.append(
                    np.linalg.norm(knoten[tetraeder[:, a]] - knoten[tetraeder[:, b]], axis=1)
                )
        laengen = np.max(kanten, axis=0)
        nah = np.linalg.norm(mitten - np.array([5.0, 2.0, 1.5]), axis=1) < 1.5
        fern = np.linalg.norm(mitten - np.array([18.0, 2.0, 1.5]), axis=1) < 1.5
        assert np.median(laengen[nah]) < np.median(laengen[fern])

        gleich = tmp_path / "gleich.msh"
        vernetze_tetraeder(stl, gleich, elementgroesse_mm=0.4)
        knoten_gleich, _ = lies_msh_tetraeder(gleich)
        assert len(knoten) < len(knoten_gleich)


class TestTetraedervolumen:
    """Die Volumenformel, an einem Tetraeder mit bekanntem Inhalt."""

    def test_einheitstetraeder(self):
        knoten = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        tetraeder = np.array([[0, 1, 2, 3]])
        assert tetraedervolumen(knoten, tetraeder)[0] == pytest.approx(1.0 / 6.0)

    def test_volumen_ist_unabhaengig_von_der_knotenreihenfolge(self):
        """Der Betrag zaehlt; eine umgedrehte Nummerierung ergibt dasselbe."""
        knoten = np.array([[0.0, 0, 0], [2, 0, 0], [0, 3, 0], [0, 0, 4]])
        vorwaerts = tetraedervolumen(knoten, np.array([[0, 1, 2, 3]]))[0]
        rueckwaerts = tetraedervolumen(knoten, np.array([[0, 2, 1, 3]]))[0]
        assert vorwaerts == pytest.approx(rueckwaerts)
        assert vorwaerts == pytest.approx(2 * 3 * 4 / 6.0)


class TestOhneGmsh:
    """Was passiert, wenn Gmsh nicht da ist."""

    def test_klare_meldung_statt_stillem_scheitern(self, tmp_path: Path, monkeypatch):
        import strukturoptimierer.validation.gmsh as adapter

        monkeypatch.setattr(adapter, "finde_gmsh", lambda: None)
        adapter.gmsh_benutzbar.cache_clear()
        monkeypatch.setattr(adapter, "gmsh_benutzbar", lambda: "Gmsh wurde nicht gefunden")
        with pytest.raises(GmshFehlt, match="Gmsh"):
            adapter.rufe_gmsh(["-version"], tmp_path)

    def test_der_adapter_bindet_gmsh_nicht_als_modul_ein(self):
        """Die Lizenzentscheidung steht im Quelltext, nicht nur im Dokument.

        Geprueft wird am Syntaxbaum, nicht am Text: Im Dokumentationsteil
        dieses Moduls steht die Zeichenfolge "import gmsh" voellig zu Recht,
        naemlich als Beschreibung dessen, was hier gerade **nicht** getan
        wird. Ein Textvergleich wuerde daran scheitern.
        """
        import ast

        import strukturoptimierer.validation.gmsh as adapter

        baum = ast.parse(Path(adapter.__file__).read_text(encoding="utf-8"))
        eingebunden: set[str] = set()
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Import):
                eingebunden.update(a.name.split(".")[0] for a in knoten.names)
            elif isinstance(knoten, ast.ImportFrom) and knoten.module:
                eingebunden.add(knoten.module.split(".")[0])
        assert "gmsh" not in eingebunden, (
            "Der Adapter bindet Gmsh als Modul ein. Das faerbt die GPL auf das ganze "
            "Programm ab; Gmsh gehört als eigener Prozess aufgerufen."
        )
        assert "subprocess" in eingebunden
