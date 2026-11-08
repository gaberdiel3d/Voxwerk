"""Wandzahl und Wandbreite im Fenster (P5): 2 Wände x 0,45 mm = 1,8 mm Mindestdicke.

Docs: `docs/vorschlag_wandbreite.md`. Offscreen-Qt, Dialoge ersetzt.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from strukturoptimierer.config import projektdatei as pd  # noqa: E402
from strukturoptimierer.config.lesen import mitgelieferte_profile  # noqa: E402
from strukturoptimierer.ui.entwurf import VORGABE_DRUCKER  # noqa: E402


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, tmp_path: Path):
    from PySide6.QtCore import QSettings

    from strukturoptimierer.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    ordner = tmp_path / "alt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (ordner / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    return pd.packe_projekt(
        tmp_path / "Teil.sopt",
        ordner / "lauf.yaml",
        name="Teil",
        iterationen=None,
        nachrechnung=True,
        nachweis=True,
    )


def _dialoge(monkeypatch) -> None:
    for name in ("information", "critical", "warning"):
        monkeypatch.setattr(qt.QMessageBox, name, staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(
        qt.QMessageBox, "question", staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.No)
    )


def test_der_entwurf_faengt_mit_zwei_waenden_zu_045_an() -> None:
    assert VORGABE_DRUCKER.wandzahl == 2
    assert VORGABE_DRUCKER.wandbreite_mm == pytest.approx(0.45)
    assert VORGABE_DRUCKER.min_durchmesser_xy_mm == pytest.approx(1.8)


class TestFelder:
    def test_zwei_waende_045_geben_18_mm(self, fenster, projekt: Path, monkeypatch) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._wandzahl.setValue(3)
        fenster._wandzahl.setValue(2)
        fenster._wandbreite.setze_intern(0.45)
        assert fenster._durchmesser.intern() == pytest.approx(1.8)
        drucker = fenster.aktuelle_konfiguration().drucker
        assert drucker.wandzahl == 2
        assert drucker.wandbreite_mm == pytest.approx(0.45)
        assert drucker.min_durchmesser_xy_mm == pytest.approx(1.8)

    def test_drei_waende_aendern_den_durchmesser(self, fenster, projekt: Path, monkeypatch) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._wandbreite.setze_intern(0.4)
        fenster._wandzahl.setValue(3)
        assert fenster._durchmesser.intern() == pytest.approx(2.4)

    def test_direkte_eingabe_loescht_die_herkunft(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._wandzahl.setValue(2)
        fenster._durchmesser.setze_intern(2.5)
        fenster._durchmesser.valueChanged.emit(2.5)
        drucker = fenster.aktuelle_konfiguration().drucker
        assert drucker.wandzahl is None and drucker.wandbreite_mm is None
        assert drucker.min_durchmesser_xy_mm == pytest.approx(2.5)

    def test_eine_wand_ist_nicht_einstellbar(self, fenster) -> None:
        assert fenster._wandzahl.minimum() == 2

    def test_ein_projekt_mit_wandangabe_fuellt_die_felder(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._wandzahl.setValue(3)
        fenster._wandbreite.setze_intern(0.42)
        fenster._speichern_jetzt()
        zweites = pd.lies_projekt(projekt)
        assert zweites.maschine.wandzahl == 3
        assert zweites.maschine.wandbreite_mm == pytest.approx(0.42)
        fenster._wandzahl.setValue(2)
        fenster.oeffne(projekt)
        assert fenster._wandzahl.value() == 3
        assert fenster._wandbreite.intern() == pytest.approx(0.42)
