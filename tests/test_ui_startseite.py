# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Startseite ohne Bauteil: öffnen, zuletzt benutzt, fünf Schritte (Nutzer, 27.12.2026)."""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path

import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

from voxwerk.ui import start  # noqa: E402
from voxwerk.ui.sprache import KATALOG, setze_sprache  # noqa: E402

HEUTE = date(2026, 12, 27)


@pytest.fixture(autouse=True)
def deutsch():
    setze_sprache("de")
    yield
    setze_sprache("de")


@pytest.fixture
def fenster():
    from voxwerk.ui.qt.fenster import Hauptfenster

    app = qt.QApplication.instance() or qt.QApplication([])
    f = Hauptfenster()
    yield f
    f._geaendert = False
    f.close()
    app.processEvents()


def _datei(pfad: Path, zeit: datetime) -> str:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("x", encoding="utf-8")
    os.utime(pfad, (zeit.timestamp(), zeit.timestamp()))
    return str(pfad)


def test_tag_in_worten_und_mit_jahr_nur_wenn_noetig() -> None:
    assert start.tag(date(2026, 12, 27), HEUTE) == "heute"
    assert start.tag(date(2026, 12, 26), HEUTE) == "gestern"
    assert start.tag(date(2026, 12, 8), HEUTE) == "8.12."
    assert start.tag(date(2025, 12, 8), HEUTE) == "8.12.2025"
    setze_sprache("en")
    assert start.tag(date(2026, 12, 27), HEUTE) == "today"
    assert start.tag(date(2026, 12, 8), HEUTE) == "8 Dec"
    assert start.tag(date(2025, 12, 8), HEUTE) == "8 Dec 2025"


def test_zuletzt_laesst_fehlende_weg_und_begrenzt(tmp_path: Path) -> None:
    da = [_datei(tmp_path / f"teil{i}.sopt", datetime(2026, 12, 8, 9)) for i in range(7)]
    zeilen = start.zuletzt([str(tmp_path / "weg.sopt"), *da], HEUTE)
    assert [z.name for z in zeilen] == [f"teil{i}" for i in range(start.HOECHSTENS)]
    assert zeilen[0].pfad == da[0]
    assert zeilen[0].tag == "8.12."


def test_gleiche_namen_tragen_ihren_ordner(tmp_path: Path) -> None:
    zeit = datetime(2026, 12, 8, 9)
    a = _datei(tmp_path / "alt" / "Halter.sopt", zeit)
    b = _datei(tmp_path / "neu" / "halter.sopt", zeit)
    c = _datei(tmp_path / "neu" / "Welle.sopt", zeit)
    assert [z.name for z in start.zuletzt([a, b, c], HEUTE)] == [
        "Halter (alt)",
        "halter (neu)",
        "Welle",
    ]


def test_alle_texte_haben_eine_uebersetzung() -> None:
    texte = [start.TITEL, start.BAUTEIL, start.PROJEKT, start.ZULETZT, start.ANLEITUNG]
    texte += [t for schritt in start.SCHRITTE for t in schritt]
    texte += ["heute", "gestern"]
    assert [t for t in texte if t not in KATALOG] == []


def test_ohne_bauteil_steht_die_startseite_da(fenster) -> None:
    a = fenster._arbeitsoberflaeche
    fenster.show()
    assert a.startseite.isVisible()
    assert not a.teilung.isVisible()
    assert not a.zustand.isVisible()
    assert not a.phasen.isTabEnabled(1) and not a.phasen.isTabEnabled(2)
    k = fenster._knoepfe
    for kennung in ("datei.neu", "datei.oeffnen", "programm.hilfe"):
        assert k[kennung].isEnabled(), kennung
    for kennung in (
        "markieren.lager",
        "einwirkung.schwerkraft",
        "symmetrie",
        "symmetrie.mitte",
        "messen.messen",
        "datei.speichern",
    ):
        assert not k[kennung].isEnabled(), kennung
    assert not a.startseite.zuletzt_titel.isVisible()  # noch nichts benutzt


def test_mit_bauteil_kommt_der_arbeitsplatz(fenster, tmp_path: Path, monkeypatch) -> None:
    stl = tmp_path / "bauteil.stl"
    trimesh.creation.box(extents=(60.0, 20.0, 10.0)).export(stl)
    antworten = iter([("mm", True), ("Anisotrop (FDM-3D-Druck)", True)])
    monkeypatch.setattr(qt.QInputDialog, "getItem", lambda *a, **k: next(antworten))
    monkeypatch.setattr(qt.QFileDialog, "getOpenFileName", lambda *a, **k: (str(stl), ""))
    fenster.show()
    a = fenster._arbeitsoberflaeche
    a.startseite.bauteil.click()
    assert fenster.konfiguration is not None
    assert a.teilung.isVisible() and a.ansicht.isVisible()
    assert not a.startseite.isVisible()
    assert a.zustand.isVisible()
    assert a.phasen.isTabEnabled(1) and a.phasen.isTabEnabled(2)
    assert fenster._knoepfe["markieren.lager"].isEnabled()
    assert fenster._knoepfe["messen.messen"].isEnabled()


def test_abgebrochener_dialog_laesst_die_startseite(fenster, monkeypatch) -> None:
    monkeypatch.setattr(qt.QFileDialog, "getOpenFileName", lambda *a, **k: ("", ""))
    fenster.show()
    a = fenster._arbeitsoberflaeche
    a.startseite.bauteil.click()
    a.startseite.projekt.click()
    assert a.startseite.isVisible()


def test_waehrend_eines_laufs_bleibt_der_arbeitsplatz(fenster) -> None:
    fenster.show()
    fenster.konfiguration = object()  # irgendein geöffnetes Bauteil
    fenster._setze_bedienbar(False)  # so sperrt ein Lauf die Bedienung
    a = fenster._arbeitsoberflaeche
    try:
        assert a.teilung.isVisible()
        assert a.phasen.isTabEnabled(1)
    finally:
        fenster.konfiguration = None


def test_klick_auf_zuletzt_oeffnet_und_folgt_der_liste(fenster, tmp_path: Path, monkeypatch):
    pfad = _datei(tmp_path / "Lager.sopt", datetime(2025, 12, 8, 9))
    fenster._merke_zuletzt(Path(pfad))
    fenster.show()
    seite = fenster._arbeitsoberflaeche.startseite
    assert seite.zuletzt_titel.isVisible()
    sichtbar = [z for z in seite.zeilen if z.isVisible()]
    assert [(z.name.text(), z.tag.text()) for z in sichtbar] == [("Lager", "8.12.2025")]
    geoeffnet: list[Path] = []
    monkeypatch.setattr(fenster, "oeffne", geoeffnet.append)
    sichtbar[0].click()
    assert geoeffnet == [Path(pfad)]
    Path(pfad).unlink()
    monkeypatch.setattr(qt.QMessageBox, "information", lambda *a, **k: None)
    sichtbar[0].click()
    assert not sichtbar[0].isVisible()


def test_englisch_laesst_projektnamen_stehen(fenster, tmp_path: Path) -> None:
    fenster._merke_zuletzt(Path(_datei(tmp_path / "Lager.sopt", datetime(2025, 12, 8, 9))))
    seite = fenster._arbeitsoberflaeche.startseite
    setze_sprache("en")
    fenster._uebersetzer.anwenden()
    fenster._beschrifte_neu()
    assert seite.bauteil.text() == KATALOG[start.BAUTEIL]
    assert (seite.zeilen[0].name.text(), seite.zeilen[0].tag.text()) == ("Lager", "8 Dec 2025")
    setze_sprache("de")
    fenster._uebersetzer.anwenden()
    fenster._beschrifte_neu()
    assert seite.titel.text() == start.TITEL
    assert seite.zeilen[0].name.text() == "Lager"
