# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Linke Seite: Zahlenfeld am Schieber, kleine Menüs, „Übernehmen“ (Nutzer, 27.12.2026)."""

from __future__ import annotations

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

from voxwerk.ui import einheiten as eh  # noqa: E402
from voxwerk.ui.sprache import setze_sprache  # noqa: E402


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


def test_getippter_wert_stellt_den_schieber(fenster) -> None:
    fenster._reduktion.feld.setValue(42)
    assert fenster._reduktion.value() == 42
    fenster._voxel.feld.setValue(0.8)
    assert fenster._voxel.value() == 80
    fenster._feldglaettung_rechnen.feld.setValue(2.5)
    assert fenster._feldglaettung_wert() == 2.5
    assert fenster._feldglaettung.feld.value() == 2.5


def test_getippter_wert_meldet_sich_genau_einmal(fenster) -> None:
    werte: list[int] = []
    fenster._reduktion.valueChanged.connect(werte.append)
    fenster._reduktion.feld.setValue(42)
    assert werte == [42]


def test_das_feld_folgt_auch_bei_gesperrten_signalen(fenster) -> None:
    """Beim Öffnen und beim Eintippen der Zielmasse sind die Signale des Schiebers gesperrt."""
    fenster._reduktion.blockSignals(True)
    fenster._reduktion.setValue(33)
    fenster._reduktion.blockSignals(False)
    assert fenster._reduktion.feld.text() == "33 %"


def test_das_feld_hat_die_grenzen_des_schiebers(fenster) -> None:
    fenster._reduktion.feld.setValue(99)
    assert fenster._reduktion.value() == fenster._reduktion.maximum() == 95
    fenster._voxel.setMaximum(300)
    fenster._voxel.feld.setValue(2.9)
    assert fenster._voxel.value() == 290


def test_voxelfeld_in_zoll_laesst_den_wert_stehen(fenster) -> None:
    fenster._voxel.setValue(100)
    feld = fenster._voxel.feld
    feld.setze_einheit(eh.einheit("laenge", "in"))
    assert fenster._voxel.value() == 100
    assert feld.value() == pytest.approx(1.0 / 25.4, abs=1e-3)
    feld.setValue(0.05)
    assert fenster._voxel.value() == 127


def test_rundungsfeld_auf_englisch(fenster) -> None:
    assert fenster._feldglaettung.feld.suffix() == " Voxel"
    setze_sprache("en")
    fenster._uebersetzer.anwenden()
    assert fenster._feldglaettung.feld.suffix() == " voxels"


@pytest.mark.parametrize(
    ("menue", "eintraege"),
    [
        (
            "_materialbefehle",
            ["Material hinzufügen ...", "Werte ändern ...", "Profil speichern ..."],
        ),
        ("_maschinenbefehle", ["Maschine speichern ...", "Maschine löschen"]),
        ("_einstellungsbefehle", ["Einstellung speichern ...", "Einstellung löschen"]),
    ],
)
def test_menue_neben_der_auswahl(fenster, menue: str, eintraege: list[str]) -> None:
    knopf = getattr(fenster, menue)
    assert [a.text() for a in knopf.menu().actions()] == eintraege
    assert knopf.toolTip() and knopf.accessibleName()
    sichtbar = [k.text() for k in fenster.findChildren(qt.QPushButton)]
    assert not set(eintraege) & set(sichtbar)


def test_menueeintraege_rufen_ihren_befehl(fenster, monkeypatch) -> None:
    from voxwerk.config import bibliothek as bib

    gefragt: list[str] = []
    monkeypatch.setattr(
        fenster, "_frage_eintragsname", lambda titel, vorschlag, art: gefragt.append(art)
    )
    fenster.konfiguration = object()  # ohne Bauteil fragen die Befehle nicht nach einem Namen
    fenster._aktion_masch_speichern.trigger()
    fenster._aktion_opt_speichern.trigger()
    fenster.konfiguration = None
    assert gefragt == [bib.ART_MASCHINE, bib.ART_OPTIMIERUNG]
    assert not fenster._aktion_masch_loeschen.isEnabled()
    assert not fenster._aktion_opt_loeschen.isEnabled()


def test_uebernehmen_ist_nur_nach_einer_aenderung_hervorgehoben(fenster) -> None:
    oberflaeche = fenster._arbeitsoberflaeche
    fenster._veraltet = False
    oberflaeche.aktualisiere()
    assert oberflaeche.anwenden.property("offen") is False
    fenster._veraltet = True
    oberflaeche.aktualisiere()
    assert oberflaeche.anwenden.property("offen") is True


def test_text_unter_dem_schieber_wiederholt_den_wert_nicht(fenster) -> None:
    fenster._voxel.setValue(100)
    fenster._zeige_voxel()
    assert fenster._voxeltext.text().startswith("empfohlen höchstens")
    fenster._feldglaettung.setValue(15)
    assert fenster._feldglaettung_anzeige.text() == "etwa 1,50 mm"
