# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Knöpfe „Öffnen in“: das Ergebnis direkt an Slicer oder CAD (Nutzer, 14.12.2026)."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from voxwerk.config import projektdatei as pdatei
from voxwerk.ui import programme as pm

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")


class TestListe:
    def test_hin_und_zurueck(self):
        liste = [pm.Programm("Slicer ä", "C:/a b/s.exe"), pm.Programm("CAD", "/usr/cad", "STEP")]
        assert pm.aus_ablage(pm.zu_ablage(liste)) == liste

    @pytest.mark.parametrize("text", [None, "", "kaputt", "3", '[{"name": ""}, 5]'])
    def test_unlesbares_gibt_eine_leere_liste(self, text):
        assert pm.aus_ablage(text) == []

    def test_gleicher_name_nur_mit_anderem_format(self):
        a = pm.Programm("CAD", "x")
        with pytest.raises(ValueError, match="schon eingetragen"):
            pm.mit_programm([a], pm.Programm("cad", "y"), None)
        assert len(pm.mit_programm([a], pm.Programm("CAD", "x", "STEP"), None)) == 2
        assert pm.mit_programm([a], pm.Programm("CAD", "neu"), 0)[0].pfad == "neu"

    def test_die_umgebung_von_voxwerk_geht_nicht_mit(self):
        alt = {"PATH": "p", "QT_PLUGIN_PATH": "q", "PYTHONHOME": "h", "LD_LIBRARY_PATH": "l"}
        assert pm.umgebung(alt) == {"PATH": "p"}

    def test_ein_echtes_programm_bekommt_die_datei(self, tmp_path):
        """Python spielt das fremde Programm und führt die übergebene Datei aus."""
        skript = tmp_path / "mit leer ä.py"
        skript.write_text(
            "import pathlib\npathlib.Path(__file__).with_suffix('.ok').write_text('da')",
            encoding="utf-8",
        )
        pm.starte(pm.Programm("Python", sys.executable), skript)
        ende = time.time() + 20
        while time.time() < ende and not skript.with_suffix(".ok").is_file():
            time.sleep(0.05)
        assert skript.with_suffix(".ok").is_file()

    def test_ein_verschwundenes_programm(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="gibt es nicht mehr"):
            pm.starte(pm.Programm("Weg", str(tmp_path / "weg.exe")), tmp_path / "a.stl")

    def test_die_uebergabe_kommt_nicht_in_die_projektdatei(self, tmp_path):
        assert not pdatei._in_die_datei(tmp_path / pdatei.UEBERGABE_ORDNER / "a.stl")
        assert pdatei._in_die_datei(tmp_path / "ergebnis.stl")


@pytest.fixture
def fenster(monkeypatch):
    _app = qt.QApplication.instance() or qt.QApplication([])
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._setze_programme([])
    f.gestartet = []
    monkeypatch.setattr(pm, "starte", lambda p, d: f.gestartet.append((p.name, Path(d))))
    yield f
    f._einstellungen.remove(pm.SCHLUESSEL)
    f.close()


def _ergebnis(f, tmp_path, step: bool = True) -> Path:
    lauf = tmp_path / "lauf_004"
    lauf.mkdir()
    (lauf / "ergebnis.stl").write_bytes(b"netz")
    f._ergebnisnetz = lauf / "ergebnis.stl"
    if step:
        (lauf / "ergebnis_optimiert.stl").write_bytes(b"netz")
        (lauf / "export_info.json").write_text("{}", encoding="utf-8")
        f._ergebnisnetz_optimiert = lauf / "ergebnis_optimiert.stl"
    f._export_anbieten()
    return lauf


SLICER = pm.Programm("Slicer", "s.exe")
CAD = pm.Programm("CAD", "c.exe", "STEP")


class TestKnoepfe:
    def test_je_programm_ein_knopf_erst_mit_ergebnis_bedienbar(self, fenster, tmp_path):
        fenster._setze_programme([SLICER, CAD])
        assert [k.text() for k in fenster._programmknoepfe] == ["Slicer", "CAD"]
        assert not any(k.isEnabled() for k in fenster._programmknoepfe)
        _ergebnis(fenster, tmp_path, step=False)
        assert [k.isEnabled() for k in fenster._programmknoepfe] == [True, False]

    def test_stl_wird_kopiert_und_uebergeben(self, fenster, tmp_path):
        fenster._setze_programme([SLICER])
        lauf = _ergebnis(fenster, tmp_path)
        fenster._programmknoepfe[0].click()
        ((name, datei),) = fenster.gestartet
        assert name == "Slicer" and datei.read_bytes() == b"netz"
        assert datei.name == "ergebnis_lauf_004.stl" and datei.parent.parent == lauf

    def test_ein_neues_ergebnis_ersetzt_die_alte_kopie(self, fenster, tmp_path):
        fenster._setze_programme([SLICER])
        lauf = _ergebnis(fenster, tmp_path)
        fenster._programmknoepfe[0].click()
        (lauf / "ergebnis.stl").write_bytes(b"neu")
        spaeter = time.time() + 60
        os.utime(lauf / "ergebnis.stl", (spaeter, spaeter))
        fenster._programmknoepfe[0].click()
        assert fenster.gestartet[1][1].read_bytes() == b"neu"

    def test_step_wird_einmal_gerechnet(self, fenster, tmp_path, monkeypatch):
        import voxwerk.step_export as se

        gerechnet = []

        def schreibe(_ordner, ziel, **_k):
            gerechnet.append(ziel)
            Path(ziel).write_bytes(b"step")
            return ziel

        monkeypatch.setattr(se, "exportiere_ergebnis_step", schreibe)
        fenster._setze_programme([CAD])
        _ergebnis(fenster, tmp_path)
        fenster._programmknoepfe[0].click()
        assert not fenster._programmknoepfe[0].isEnabled()  # der Export läuft
        assert not fenster._step_exportieren.isEnabled()
        ende = time.time() + 20
        while time.time() < ende and not fenster.gestartet:
            qt.QApplication.processEvents()
        datei = fenster.gestartet[0][1]
        assert [p.name for p in datei.parent.iterdir()] == ["ergebnis_lauf_004.step"]
        assert fenster._programmknoepfe[0].isEnabled()
        fenster._programmknoepfe[0].click()
        assert len(fenster.gestartet) == 2 and len(gerechnet) == 1

    def test_ein_startfehler_wird_gemeldet(self, fenster, tmp_path, monkeypatch):
        gemeldet = []
        monkeypatch.setattr(
            qt.QMessageBox, "critical", staticmethod(lambda *a, **k: gemeldet.append(a[2]))
        )

        def weg(_p, _d):
            raise FileNotFoundError("Das Programm 's.exe' gibt es nicht mehr.")

        monkeypatch.setattr(pm, "starte", weg)
        fenster._setze_programme([SLICER])
        _ergebnis(fenster, tmp_path)
        fenster._programmknoepfe[0].click()
        assert "gibt es nicht mehr" in gemeldet[0]

    def test_ein_logo_ohne_grosse_fassung_fuellt_den_knopf(self, fenster, monkeypatch):
        """Bambu Studio (Nutzer, 21.12.2026): 256 px waren leer bis auf eine Ecke."""
        from PySide6 import QtCore, QtGui

        from voxwerk.ui.qt.programmdialog import ProgrammDialog, programmlogo

        logo = QtGui.QIcon()
        for groesse in (48, 256):
            bild = QtGui.QPixmap(groesse, groesse)
            bild.fill(QtCore.Qt.GlobalColor.transparent)
            maler = QtGui.QPainter(bild)
            maler.fillRect(0, 0, 48, 48, QtCore.Qt.GlobalColor.green)
            maler.end()
            logo.addPixmap(bild)
        monkeypatch.setattr(qt.QFileIconProvider, "icon", lambda *_a: logo)
        bild = programmlogo(sys.executable, 26, 1.0).pixmap(26, 26).toImage()
        assert bild.pixelColor(24, 24).alpha() == 255
        assert programmlogo("weg.exe", 26, 1.0).isNull()
        assert ProgrammDialog(pm.Programm("P", sys.executable))._logo.isVisible()
        assert not ProgrammDialog()._logo.isVisible()

    def test_hinzufuegen_aendern_entfernen(self, fenster, monkeypatch):
        from voxwerk.ui.qt import programmdialog as pd

        monkeypatch.setattr(
            qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (sys.executable, ""))
        )

        def ausfuellen(dialog):
            dialog._waehle()
            dialog._annehmen()
            return dialog.result()

        monkeypatch.setattr(pd.ProgrammDialog, "exec", ausfuellen)
        fenster._knoepfe["oeffnen.hinzufuegen"].click()
        assert [k.text() for k in fenster._programmknoepfe] == [Path(sys.executable).stem]
        gemerkt = pm.aus_ablage(fenster._einstellungen.value(pm.SCHLUESSEL))
        assert gemerkt == fenster._programme and gemerkt[0].format == "STL"

        def umbenennen(dialog):
            dialog._name.setText("Mein CAD")
            dialog._format.setCurrentText("STEP")
            dialog._annehmen()
            return dialog.result()

        monkeypatch.setattr(pd.ProgrammDialog, "exec", umbenennen)
        fenster._programmknoepfe[0].actions()[0].trigger()
        assert [(p.name, p.format) for p in fenster._programme] == [("Mein CAD", "STEP")]
        fenster._programmknoepfe[0].actions()[1].trigger()
        assert fenster._programmknoepfe == [] and fenster._programme == []
