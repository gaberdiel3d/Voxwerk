# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„Öffnen“ nimmt auch STEP und STL an und legt daraus einen neuen Entwurf an (27.11.2026).

Anlass (Nutzer): Wer mit „Öffnen“ ein Bauteil laden wollte, fand im Dialog nur Projekte und
Konfigurationen. Neben jedem Beispiel-STEP liegt die gleichnamige `.sopt`; geöffnet wurde sie, und
mit ihr kamen die alten Lager und Kräfte. Jetzt zeigt der Dialog auch 3D-Modelle, und ein Modell
startet einen leeren Entwurf wie „Neu“ -- nie mit den Werten eines Projekts.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

FDM = "Anisotrop (FDM-3D-Druck)"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f._geaendert = False
    f.close()


@pytest.fixture
def modell(tmp_path: Path) -> Path:
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    return pfad


def _waehle(monkeypatch, datei: Path) -> list[str]:
    """Ersetzt den Dateidialog (merkt sich den Filter) und beantwortet Einheit und Modus."""
    filter_gesehen: list[str] = []

    def oeffnen(_eltern, _titel, _ordner, filtertext, *a, **k):
        filter_gesehen.append(filtertext)
        return str(datei), ""

    def getitem(_eltern, _titel, _text, eintraege, *a, **k):
        return ("mm" if "mm" in eintraege else FDM), True

    monkeypatch.setattr(qt.QFileDialog, "getOpenFileName", staticmethod(oeffnen))
    monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(getitem))

    def meldung(_eltern, titel, text, *a, **k):  # ein modales Fenster hielte den Test an
        raise AssertionError(f"Meldung '{titel}': {text}")

    for art in ("critical", "warning", "information"):
        monkeypatch.setattr(qt.QMessageBox, art, staticmethod(meldung))
    return filter_gesehen


class TestOeffnenMitModell:
    def test_der_dialog_zeigt_projekte_und_modelle(self, fenster, modell, monkeypatch):
        gesehen = _waehle(monkeypatch, modell)
        fenster._oeffnen_waehlen()
        assert len(gesehen) == 1
        text = gesehen[0].lower()
        for endung in ("*.sopt", "*.yaml", "*.step", "*.stp", "*.stl"):
            assert endung in text

    def test_ein_stl_wird_ein_neuer_leerer_entwurf(self, fenster, modell, monkeypatch):
        _waehle(monkeypatch, modell)
        fenster._oeffnen_waehlen()
        k = fenster.konfiguration
        assert k is not None
        assert Path(k.bauraum_datei).name == "bauteil.stl"
        assert not k.lager and not k.kraefte and not k.geschuetzt
        assert fenster._projektdatei is None  # kein Projekt, also nichts von einem Projekt

    def test_ein_step_ebenso(self, fenster, tmp_path, monkeypatch):
        from hilfen import schreibe_step_kuppel

        step = tmp_path / "Kuppel.step"
        schreibe_step_kuppel(step, radius_mm=30.0, stich_mm=8.0)
        _waehle(monkeypatch, step)
        fenster._oeffnen_waehlen()
        k = fenster.konfiguration
        assert k is not None and Path(k.bauraum_datei).name == "Kuppel.step"
        assert not k.lager and not k.kraefte

    def test_oeffne_mit_einem_modell_fragt_nicht_noch_einmal_nach_der_datei(
        self, fenster, modell, monkeypatch
    ):
        """Auch „Zuletzt geöffnet“ und die Befehlszeile gehen über `oeffne`."""
        gesehen = _waehle(monkeypatch, modell)
        fenster.oeffne(modell)
        assert gesehen == []
        assert fenster.konfiguration is not None
        assert Path(fenster.konfiguration.bauraum_datei).name == "bauteil.stl"
