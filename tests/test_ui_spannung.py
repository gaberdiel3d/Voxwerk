# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ansichten „Spannung Original" und „Spannung optimiert" (von Mises, MPa), Roadmap 2.2.

Offscreen-Qt wie `test_ui_fenster.py`; die Zeichnung selbst wird ersetzt.
"""

from __future__ import annotations

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

INHALT = b"solid x\nendsolid x\n"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, tmp_path: Path):
    from PySide6.QtCore import QSettings

    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


def _fertig(fenster, ziel: Path, monkeypatch) -> None:
    monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
    monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
    fenster._lauf_fertig(0, str(ziel))


def _eintraege(fenster) -> list[str]:
    return [fenster._ansichtswahl.itemText(i) for i in range(fenster._ansichtswahl.count())]


def test_mit_der_datei_gibt_es_die_optimierte_ansicht(fenster, tmp_path, monkeypatch):
    (tmp_path / "ergebnis.stl").write_bytes(INHALT)
    (tmp_path / "spannungsbild.npz").write_bytes(b"x")
    _fertig(fenster, tmp_path, monkeypatch)
    eintraege = _eintraege(fenster)
    assert "Spannung optimiert" in eintraege
    # Die Ansicht des Originals braucht dessen Netzrechnung (Lauf oder Knopf), nicht nur das Bild
    assert "Spannung Original" not in eintraege
    assert fenster._spannungsdatei == tmp_path / "spannungsbild.npz"


def test_mit_dem_originalfeld_im_lauf_gibt_es_auch_die_originalansicht(
    fenster, tmp_path, monkeypatch
):
    import numpy as np

    from voxwerk.strength.netzspannung import schreibe_netzspannung

    knoten = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    feld = (knoten, np.array([[0, 1, 2, 3]], dtype=np.int64), np.array([1.0]))
    (tmp_path / "ergebnis.stl").write_bytes(INHALT)
    (tmp_path / "spannungsbild.npz").write_bytes(b"x")
    schreibe_netzspannung(tmp_path / "spannung_netz.npz", original=feld, optimiert=feld)
    _fertig(fenster, tmp_path, monkeypatch)
    assert "Spannung Original" in _eintraege(fenster)


def test_ohne_die_datei_gibt_es_sie_nicht(fenster, tmp_path, monkeypatch):
    (tmp_path / "ergebnis.stl").write_bytes(INHALT)
    _fertig(fenster, tmp_path, monkeypatch)
    assert "Spannung Original" not in _eintraege(fenster)
    assert fenster._spannungsdatei is None


def test_ein_zweiter_lauf_doppelt_die_eintraege_nicht(fenster, tmp_path, monkeypatch):
    import numpy as np

    from voxwerk.strength.netzspannung import schreibe_netzspannung

    knoten = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    feld = (knoten, np.array([[0, 1, 2, 3]], dtype=np.int64), np.array([1.0]))
    (tmp_path / "ergebnis.stl").write_bytes(INHALT)
    (tmp_path / "spannungsbild.npz").write_bytes(b"x")
    schreibe_netzspannung(tmp_path / "spannung_netz.npz", original=feld, optimiert=feld)
    _fertig(fenster, tmp_path, monkeypatch)
    _fertig(fenster, tmp_path, monkeypatch)
    assert _eintraege(fenster).count("Spannung Original") == 1
    assert _eintraege(fenster).count("Spannung optimiert") == 1


def test_ein_lauf_ohne_datei_nimmt_die_eintraege_des_vorigen_weg(fenster, tmp_path, monkeypatch):
    (tmp_path / "ergebnis.stl").write_bytes(INHALT)
    (tmp_path / "spannungsbild.npz").write_bytes(b"x")
    _fertig(fenster, tmp_path, monkeypatch)
    (tmp_path / "spannungsbild.npz").unlink()
    _fertig(fenster, tmp_path, monkeypatch)
    assert "Spannung Original" not in _eintraege(fenster)


def test_die_wahl_ruft_die_zeichnung_mit_der_richtigen_seite(fenster, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as modul

    aufrufe: list[str] = []
    netze: list[object] = []
    monkeypatch.setattr(
        modul,
        "zeichne_spannung",
        lambda ansicht, aufbau, datei, welche, netz, netzdatei=None, ergaenzung=None: (
            aufrufe.append(welche) or netze.append(netz) or {"dreiecke": 1}
        ),
    )
    fenster.aufbau = SimpleNamespace(system="s", geometrie="g")
    fenster._spannungsdatei = tmp_path / "spannungsbild.npz"
    fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
    fenster._ansicht_gewaehlt("Spannung Original")
    fenster._ansicht_gewaehlt("Spannung optimiert")
    assert aufrufe == ["original", "optimiert"]
    assert netze[-1] == tmp_path / "ergebnis.stl"


def test_die_skala_erscheint_nur_in_den_spannungsansichten(fenster, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as modul

    monkeypatch.setattr(
        modul,
        "zeichne_spannung",
        lambda ansicht, aufbau, datei, welche, netz, netzdatei=None, ergaenzung=None: {
            "dreiecke": 1,
            "skala_max": 1.6,
        },
    )
    # Der Entwurfsraum zeichnet über `zeichne`; hier kommt es nur auf die ausgeblendete Skala an.
    monkeypatch.setattr(modul, "zeichne", lambda *a, **k: {"bauteil": 1})
    monkeypatch.setattr(
        type(fenster), "aktuelle_konfiguration", lambda self: SimpleNamespace(bettflaechen=())
    )
    fenster.aufbau = SimpleNamespace(system="s", geometrie="g")
    fenster._spannungsdatei = tmp_path / "spannungsbild.npz"
    fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
    assert fenster._farbskala.isHidden()
    fenster._ansicht_gewaehlt("Spannung optimiert")
    assert not fenster._farbskala.isHidden()
    assert fenster._farbskala.maximum == 1.6
    fenster._ansicht_gewaehlt("Entwurfsraum")
    assert fenster._farbskala.isHidden()


def test_die_netzdatei_liegt_neben_dem_spannungsbild_und_die_skala_nennt_die_quelle(
    fenster, tmp_path, monkeypatch
):
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as modul

    gesehen: list[object] = []

    def zeichne(ansicht, aufbau, datei, welche, netz, netzdatei=None, ergaenzung=None):
        gesehen.append(netzdatei)
        return {"dreiecke": 1, "skala_max": 2.0, "netz": 1.0 if netzdatei else 0.0}

    monkeypatch.setattr(modul, "zeichne_spannung", zeichne)
    fenster.aufbau = SimpleNamespace(system="s", geometrie="g")
    fenster._spannungsdatei = tmp_path / "spannungsbild.npz"
    fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
    fenster._ansicht_gewaehlt("Spannung optimiert")
    assert gesehen == [tmp_path / "spannung_netz.npz"]
    assert "Tetraedernetz" in fenster._farbskala.titel


def test_ohne_netzwerte_nennt_die_skala_das_voxelmodell(fenster, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as modul

    monkeypatch.setattr(
        modul,
        "zeichne_spannung",
        lambda ansicht, aufbau, datei, welche, netz, netzdatei=None, ergaenzung=None: {
            "dreiecke": 1,
            "skala_max": 2.0,
            "netz": 0.0,
        },
    )
    fenster.aufbau = SimpleNamespace(system="s", geometrie="g")
    fenster._spannungsdatei = tmp_path / "spannungsbild.npz"
    fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
    fenster._ansicht_gewaehlt("Spannung optimiert")
    assert "Voxelmodell" in fenster._farbskala.titel


def test_liegt_die_skala_unter_der_spitze_steht_die_spitze_im_titel(fenster, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as modul

    monkeypatch.setattr(
        modul,
        "zeichne_spannung",
        lambda ansicht, aufbau, datei, welche, netz, netzdatei=None, ergaenzung=None: {
            "dreiecke": 1,
            "skala_max": 2.3,
            "spitze": 4.8,
            "netz": 1.0,
        },
    )
    fenster.aufbau = SimpleNamespace(system="s", geometrie="g")
    fenster._spannungsdatei = tmp_path / "spannungsbild.npz"
    fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
    fenster._ansicht_gewaehlt("Spannung optimiert")
    assert "4,8" in fenster._farbskala.titel and "Spitze" in fenster._farbskala.titel


def test_ohne_spitze_ueber_der_skala_steht_nichts_im_titel(fenster, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from voxwerk.ui.qt import fenster as modul

    monkeypatch.setattr(
        modul,
        "zeichne_spannung",
        lambda ansicht, aufbau, datei, welche, netz, netzdatei=None, ergaenzung=None: {
            "dreiecke": 1,
            "skala_max": 2.3,
            "spitze": 2.3,
            "netz": 1.0,
        },
    )
    fenster.aufbau = SimpleNamespace(system="s", geometrie="g")
    fenster._spannungsdatei = tmp_path / "spannungsbild.npz"
    fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
    fenster._ansicht_gewaehlt("Spannung optimiert")
    assert "Spitze" not in fenster._farbskala.titel
