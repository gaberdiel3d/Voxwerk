# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„Neu aus 3D-Modell“ fragt den Modus (Roadmap: „Modusfrage beim neuen Projekt“, 22.11.2026).

Vorher begann jedes neue Projekt als FDM; der Wechsel ging nur über das Modusfeld. Wer ein Bauteil
für Fräsen oder Guss anlegt, soll das gleich sagen können.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

FDM = "Anisotrop (FDM-3D-Druck)"
ISOTROP = "Isotrop (kein Druckverfahren)"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


@pytest.fixture
def modell(tmp_path: Path) -> Path:
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    return pfad


def _antworten(monkeypatch, modell: Path, modus: str | None) -> list[list[str]]:
    """Ersetzt die Dateiwahl und die Fragen; `modus=None` bricht die Modusfrage ab."""
    fragen: list[list[str]] = []

    def getitem(_eltern, _titel, _text, eintraege, *a, **k):
        fragen.append(list(eintraege))
        if "mm" in eintraege:
            return "mm", True
        if modus is None:
            return "", False
        return modus, True

    monkeypatch.setattr(
        qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(modell), ""))
    )
    monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(getitem))
    return fragen


def test_die_frage_nennt_beide_modi_nach_der_einheit(fenster, modell, monkeypatch) -> None:
    fragen = _antworten(monkeypatch, modell, FDM)
    fenster._neu_aus_modell()
    assert "mm" in fragen[0]  # zuerst die Einheit (STL)
    assert fragen[1] == [FDM, ISOTROP]


def test_isotrop_gewaehlt_legt_ein_isotropes_projekt_an(fenster, modell, monkeypatch) -> None:
    _antworten(monkeypatch, modell, ISOTROP)
    fenster._neu_aus_modell()
    assert fenster.konfiguration is not None
    assert fenster.konfiguration.modus == "isotrop"
    assert fenster._modus.currentData() == "isotrop"


def test_fdm_gewaehlt_legt_ein_fdm_projekt_an(fenster, modell, monkeypatch) -> None:
    _antworten(monkeypatch, modell, FDM)
    fenster._neu_aus_modell()
    assert fenster.konfiguration is not None
    assert fenster.konfiguration.modus == "fdm"
    assert fenster._modus.currentData() == "fdm"


def test_abbrechen_bei_der_modusfrage_legt_nichts_an(fenster, modell, monkeypatch) -> None:
    _antworten(monkeypatch, modell, None)
    fenster._neu_aus_modell()
    assert fenster.konfiguration is None
