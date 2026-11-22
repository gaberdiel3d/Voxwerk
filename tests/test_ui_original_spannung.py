# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Knopf „Spannung am Original jetzt rechnen“ und die Ansicht „Spannung Original“ (16.11.2026).

Die Ansicht gibt es nur, wenn die Netzspannung des Originals vorliegt: aus einem Lauf, der sie
gerechnet hat, aus dem Zwischenspeicher oder vom Knopf. Der Knopf rechnet das Original direkt,
vor oder nach der Optimierung, und fragt vorher nach.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402
from test_ui_bibliothek import _offen  # noqa: E402

from voxwerk import projekt as projekt_modul  # noqa: E402
from voxwerk.strength.netzspannung import schreibe_netzspannung  # noqa: E402
from voxwerk.ui.qt import fenster as modul  # noqa: E402
from voxwerk.validation import netzspeicher  # noqa: E402

ORIGINAL = "Spannung Original"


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

    f = modul.Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


@pytest.fixture
def konfig(tmp_path: Path) -> Path:
    import shutil

    import trimesh

    from voxwerk.config.lesen import mitgelieferte_profile

    ordner = tmp_path / "alt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (ordner / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    return ordner / "lauf.yaml"


OPTIMIERT = "Spannung optimiert"


def _feld() -> dict:
    return dict(
        knoten=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]], dtype=float),
        tetraeder=np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64),
        werte=np.array([1.0, 2.0]),
    )


def _tripel(feld: dict):
    return feld["knoten"], feld["tetraeder"], feld["werte"]


def _eintraege(fenster) -> list[str]:
    return [fenster._ansichtswahl.itemText(i) for i in range(fenster._ansichtswahl.count())]


class _Werk:
    """Ersatz für `OriginalWerk`: merkt sich den Start, rechnet nicht."""

    gestartet: list[Path] = []

    def __init__(self, datei, parent=None):
        _Werk.gestartet.append(Path(datei))
        sig = type("S", (), {"connect": staticmethod(lambda *a: None)})
        self.meldung, self.fertig, self.gescheitert = sig(), sig(), sig()

    def start(self):
        pass

    def isRunning(self):
        return False


@pytest.fixture(autouse=True)
def _werk(monkeypatch):
    _Werk.gestartet = []
    monkeypatch.setattr(modul, "OriginalWerk", _Werk)


def _fragt(monkeypatch, antwort) -> list[str]:
    gefragt: list[str] = []

    def frage(*a, **k):
        gefragt.append(str(a[2]))
        return antwort

    monkeypatch.setattr(qt.QMessageBox, "question", staticmethod(frage))
    return gefragt


def _lauf_zeigen(fenster, ordner: Path, monkeypatch) -> None:
    monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
    monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
    fenster._lauf_fertig(0, str(ordner))


def _lauf_anlegen(ordner: Path, *, original: bool) -> None:
    (ordner / "ergebnis.stl").write_bytes(b"solid x\nendsolid x\n")
    (ordner / "spannungsbild.npz").write_bytes(b"x")
    schreibe_netzspannung(
        ordner / "spannung_netz.npz",
        original=_tripel(_feld()) if original else None,
        optimiert=_tripel(_feld()),
    )


class TestOhneOriginalFehltDieAnsicht:
    def test_ein_neues_fenster_hat_sie_nicht(self, fenster) -> None:
        assert ORIGINAL not in _eintraege(fenster)

    def test_nach_einem_lauf_ohne_netzfeld_fehlt_sie_und_optimiert_steht_da(
        self, fenster, tmp_path, monkeypatch
    ) -> None:
        _lauf_anlegen(tmp_path, original=False)
        _lauf_zeigen(fenster, tmp_path, monkeypatch)
        assert OPTIMIERT in _eintraege(fenster)
        assert ORIGINAL not in _eintraege(fenster)

    def test_hat_der_lauf_das_originalfeld_gibt_es_sie(
        self, fenster, tmp_path, monkeypatch
    ) -> None:
        _lauf_anlegen(tmp_path, original=True)
        _lauf_zeigen(fenster, tmp_path, monkeypatch)
        assert _eintraege(fenster).count(ORIGINAL) == 1

    def test_ein_lauf_ohne_originalfeld_nimmt_die_ansicht_des_vorigen_weg(
        self, fenster, tmp_path, monkeypatch
    ) -> None:
        _lauf_anlegen(tmp_path, original=True)
        _lauf_zeigen(fenster, tmp_path, monkeypatch)
        _lauf_anlegen(tmp_path, original=False)
        _lauf_zeigen(fenster, tmp_path, monkeypatch)
        assert ORIGINAL not in _eintraege(fenster)


class TestDerKnopf:
    def test_er_ist_da_und_ohne_aufgabe_passiert_nichts(self, fenster, monkeypatch) -> None:
        gefragt = _fragt(monkeypatch, qt.QMessageBox.StandardButton.Yes)
        assert fenster._knopf_original.text().startswith("Spannung am Original")
        fenster._original_jetzt_rechnen()
        assert gefragt == [] and _Werk.gestartet == []

    def test_er_fragt_vorher_und_bei_nein_wird_nicht_gerechnet(
        self, fenster, konfig, tmp_path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        gefragt = _fragt(monkeypatch, qt.QMessageBox.StandardButton.No)
        fenster._original_jetzt_rechnen()
        assert len(gefragt) == 1 and "Spannung am Original" in gefragt[0]
        assert _Werk.gestartet == []

    def test_bei_ja_startet_die_rechnung_ohne_lauf(
        self, fenster, konfig, tmp_path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        _fragt(monkeypatch, qt.QMessageBox.StandardButton.Yes)
        fenster._original_jetzt_rechnen()
        assert len(_Werk.gestartet) == 1
        assert fenster._laufwerk is None  # kein Lauf, nur das Original

    def test_liegt_das_feld_im_zwischenspeicher_wird_nicht_gefragt(
        self, fenster, konfig, tmp_path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        schluessel = projekt_modul.original_schluessel(fenster.konfiguration, fenster.aufbau)
        netzspeicher.speichere_original(schluessel, _feld())
        gefragt = _fragt(monkeypatch, qt.QMessageBox.StandardButton.Yes)
        gezeichnet: list[object] = []
        monkeypatch.setattr(
            modul,
            "zeichne_original_netz",
            lambda ansicht, aufbau, feld, **kw: gezeichnet.append(feld) or {"dreiecke": 1},
        )
        fenster._original_jetzt_rechnen()
        assert gefragt == [] and _Werk.gestartet == []
        assert ORIGINAL in _eintraege(fenster)
        assert len(gezeichnet) == 1


class TestNachDerRechnung:
    def test_die_ansicht_erscheint_wird_gewaehlt_und_zeigt_das_feld(
        self, fenster, konfig, tmp_path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        gezeichnet: list[dict] = []
        monkeypatch.setattr(
            modul,
            "zeichne_original_netz",
            lambda ansicht, aufbau, feld, **kw: (
                gezeichnet.append(feld) or {"dreiecke": 1, "skala_max": 2.0, "netz": 1.0}
            ),
        )
        feld = _feld()
        fenster._original_fertig(feld)
        assert ORIGINAL in _eintraege(fenster)
        assert fenster._ansichtswahl.currentText() == ORIGINAL
        assert gezeichnet and gezeichnet[-1] is feld
        assert fenster._laufwerk is None

    def test_aendert_sich_die_aufgabe_verschwindet_die_ansicht_wieder(
        self, fenster, konfig, tmp_path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        monkeypatch.setattr(
            modul, "zeichne_original_netz", lambda ansicht, aufbau, feld, **kw: {"dreiecke": 1}
        )
        fenster._original_fertig(_feld())
        assert ORIGINAL in _eintraege(fenster)
        monkeypatch.setattr(fenster, "_original_schluessel", lambda: "anders")
        fenster._aktualisiere_original_ansicht()
        assert ORIGINAL not in _eintraege(fenster)

    def test_ein_fehler_wird_in_worten_gemeldet(self, fenster, monkeypatch) -> None:
        texte: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "warning", staticmethod(lambda *a, **k: texte.append(str(a[2])))
        )
        fenster._original_gescheitert("fTetWild ist nicht benutzbar")
        assert texte and "fTetWild ist nicht benutzbar" in texte[0]
        assert ORIGINAL not in _eintraege(fenster)

    def test_waehrend_der_rechnung_sind_die_knoepfe_gesperrt(
        self, fenster, konfig, tmp_path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        _fragt(monkeypatch, qt.QMessageBox.StandardButton.Yes)
        monkeypatch.setattr(qt.QMessageBox, "warning", staticmethod(lambda *a, **k: None))
        fenster._original_jetzt_rechnen()
        assert not fenster._knopf_rechnen.isEnabled()
        assert not fenster._knopf_original.isEnabled()
        fenster._original_gescheitert("Probe")  # beendet die Rechnung, die Knöpfe kommen zurück
        assert fenster._knopf_rechnen.isEnabled() and fenster._knopf_original.isEnabled()
