# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Auswahllisten folgen der Sprache (Roadmap: „englische Combo-Einträge“, 21.11.2026).

Der Übersetzer setzte Knöpfe, Beschriftungen und Menüs um, aber keine Einträge von Auswahllisten:
Im englischen Fenster stand dort weiter Deutsch (`Anisotrop (FDM-3D-Druck)`, `(aus dem Projekt)`,
`Entwurfsraum`). Die Kennung, auf die der Ablauf hört, steht in den Daten des Eintrags, nicht im
sichtbaren Text; sonst bräche das Umschalten der Ansicht in der anderen Sprache.
"""

from __future__ import annotations

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

from voxwerk.ui.sprache import setze_sprache  # noqa: E402

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster(BEISPIEL)
    yield f
    setze_sprache("de")
    f.close()


def _texte(auswahl) -> list[str]:
    return [auswahl.itemText(i) for i in range(auswahl.count())]


def _englisch(fenster) -> None:
    setze_sprache("en")
    fenster._uebersetzer.anwenden()


def test_modus_und_platzhalter_sind_zuerst_deutsch(fenster) -> None:
    assert _texte(fenster._modus) == ["Anisotrop (FDM-3D-Druck)", "Isotrop (kein Druckverfahren)"]
    assert fenster._optimierungswahl.itemText(0) == "(aus dem Projekt)"
    assert fenster._ansichtswahl.itemText(0) == "Entwurfsraum"


def test_englisch_setzt_die_eintraege_um(fenster) -> None:
    _englisch(fenster)
    assert _texte(fenster._modus) == [
        "Anisotropic (FDM 3D printing)",
        "Isotropic (no printing process)",
    ]
    assert fenster._optimierungswahl.itemText(0) == "(from the project)"
    assert fenster._druckerprofil.itemText(0) == "(from the file)"
    assert fenster._ansichtswahl.itemText(0) == "Design space"


def test_zurueck_auf_deutsch_stellt_die_urtexte_wieder_her(fenster) -> None:
    _englisch(fenster)
    setze_sprache("de")
    fenster._uebersetzer.anwenden()
    assert _texte(fenster._modus)[0] == "Anisotrop (FDM-3D-Druck)"
    assert fenster._ansichtswahl.itemText(0) == "Entwurfsraum"


def test_die_kennungen_bleiben_in_den_daten(fenster) -> None:
    _englisch(fenster)
    assert [fenster._modus.itemData(i) for i in range(fenster._modus.count())] == [
        "fdm",
        "isotrop",
    ]
    assert fenster._ansichtswahl.itemData(0) == "Entwurfsraum"


def test_die_ansicht_wechselt_auch_im_englischen_fenster(fenster) -> None:
    """Der Ablauf hört auf die Kennung, nicht auf den englischen Text."""
    from voxwerk.ui.qt.bausteine import uebersetzter_eintrag

    gerufen: list[str] = []
    fenster._ansicht_gewaehlt = gerufen.append
    uebersetzter_eintrag(fenster._ansichtswahl, "Ergebnis", "Ergebnis")
    _englisch(fenster)
    fenster._ansichtswahl.setCurrentIndex(1)
    assert gerufen[-1] == "Ergebnis"


def test_profilnamen_des_nutzers_werden_nicht_angefasst(fenster) -> None:
    """Nur Einträge mit Urtext werden übersetzt; ein Name aus der Bibliothek bleibt, wie er ist."""
    fenster._optimierungswahl.addItem("Mein Profil")
    _englisch(fenster)
    assert "Mein Profil" in _texte(fenster._optimierungswahl)
