# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Audit 3.1-3.4 (05.12.2026): Stellen, die der Vollständigkeitstest nicht sah.

Der Vollständigkeitstest sucht Sätze mit typisch deutschen Wörtern im Quelltext. Kurze
Beschriftungen, Füllwörter in Vorlagen und Texte, die nie durch `uebersetze` liefen, fielen erst
im englischen Fenster auf. Hier stehen sie einzeln, mit dem, was auf Englisch erscheinen muss.
"""

from __future__ import annotations

import pytest

from voxwerk.ui import sprache


@pytest.fixture
def englisch():
    alt = sprache.sprache()
    sprache.setze_sprache("en")
    yield
    sprache.setze_sprache(alt)


def test_maus_anleitung_dreht_mit_dem_rad(englisch) -> None:
    """3.1: Drehen und Verschieben waren im Englischen vertauscht (Rad dreht, rechts schiebt)."""
    text = sprache.uebersetze(
        "Fläche im Bauteil anklicken. Gedreht wird mit gedrücktem Mausrad, "
        "verschoben mit der rechten Maustaste."
    )
    assert "Rotate with the pressed wheel" in text
    assert "pan with the right mouse button" in text


@pytest.mark.parametrize(
    "deutsch",
    [
        "Darstellung",
        "Rang",
        "Empfehlung",
        "Brücken",
        "Wandbreite",
        "Querkontraktion nu",
        "Streckgrenze Re",
        "bis",
        "ja",
        "\n\nTrotzdem generieren?",
        "Exportieren",
        "STEP-Export",
        " U/min",
        "    Ich messe stattdessen feiner.",
        "aus (Support)",
        "Rechenuntergrenze d_rechnen",
        "Mindestdicke Druck d_druck",
        "wirksamer Mindestdurchmesser",
        "Generisch",
        "Baustahl S235",
        "3D-Modell",
        "Lager bearbeiten",
        "Geschützten Bereich bearbeiten",
    ],
)
def test_kurze_texte_haben_eine_englische_fassung(englisch, deutsch: str) -> None:
    assert sprache.uebersetze(deutsch) != deutsch


@pytest.mark.parametrize(
    ("deutsch", "englisch_teil"),
    [
        (
            "Zwei Symmetrieebenen tragen denselben Namen: a. Die Namen stehen in der Datei und "
            "im Bericht; doppelt wäre nicht zu unterscheiden, welcher gemeint ist.",
            "symmetry planes",
        ),
        ("Die Deckkraft muss zwischen 0.1 und 1 liegen, angegeben ist 3.", "The opacity"),
        ("Die Feder 'F1' braucht drei Steifigkeiten (x, y, z) in N/mm.", "spring 'F1'"),
        (
            "Es ist kein isotropes Werkstoffprofil zu finden. Durchsucht wurden: keine Ordner.",
            "No isotropic material profile",
        ),
    ],
)
def test_fuellwoerter_in_vorlagen_werden_mit_uebersetzt(englisch, deutsch, englisch_teil) -> None:
    assert englisch_teil in sprache.uebersetze(deutsch)


def test_materialnamen_mit_klammerzusatz(englisch) -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.fenster import materialname_anzeige

    assert materialname_anzeige("Polymaker Fiberon PA6-CF20 (trocken)") == (
        "Polymaker Fiberon PA6-CF20 (dry)"
    )
    assert materialname_anzeige("Baustahl S235") == "Structural steel S235"


def test_materialnamen_auf_deutsch_unveraendert() -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.fenster import materialname_anzeige

    name = "Bambu PPA-CF (vorläufig – ν angenommen)"
    assert materialname_anzeige(name) == name


def test_titel_des_markierdialogs(englisch) -> None:
    qt = pytest.importorskip("PySide6.QtWidgets")
    qt.QApplication.instance() or qt.QApplication([])
    from voxwerk.ui.qt.markierdialog import FENSTERTITEL

    assert FENSTERTITEL["geschuetzt"][0] == "Geschützter Bereich"
    assert sprache.uebersetze(FENSTERTITEL["lager"][1]) == "Edit fixture"


@pytest.fixture
def qt_anwendung():
    qt = pytest.importorskip("PySide6.QtWidgets")
    return qt.QApplication.instance() or qt.QApplication([])


def _fenster_mit(*teile):
    from PySide6 import QtWidgets

    fenster = QtWidgets.QWidget()
    anordnung = QtWidgets.QVBoxLayout(fenster)
    for teil in teile:
        anordnung.addWidget(teil)
    return fenster


class TestUebersetzer:
    """3.3: Eigenschaften, die der Uebersetzer nicht kannte, und Texte, die er überschrieb."""

    def test_sondertext_und_suffix_eines_zahlenfelds(self, qt_anwendung) -> None:
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.uebersetzen import Uebersetzer

        feld = QtWidgets.QSpinBox()
        feld.setSpecialValueText("Voreinstellung")
        winkel = QtWidgets.QDoubleSpinBox()
        winkel.setSuffix(" Grad")
        fenster = _fenster_mit(feld, winkel)
        u = Uebersetzer(fenster)
        alt = sprache.sprache()
        try:
            sprache.setze_sprache("en")
            u.anwenden()
            assert feld.specialValueText() == "Default"
            assert winkel.suffix() == " deg"
            sprache.setze_sprache("de")
            u.anwenden()
            assert feld.specialValueText() == "Voreinstellung"
        finally:
            sprache.setze_sprache(alt)

    def test_einheitenfeld_behaelt_seine_einheit(self, qt_anwendung) -> None:
        from voxwerk.ui import einheiten as eh
        from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
        from voxwerk.ui.qt.uebersetzen import Uebersetzer

        feld = EinheitenFeld("laenge", eh.einheit("laenge", "mm"), 0.01, 0.0, 100.0)
        u = Uebersetzer(_fenster_mit(feld))
        feld.setze_einheit(eh.einheit("laenge", "in"))
        u.anwenden()
        assert feld.suffix().strip() == "in"

    def test_vom_code_gesetzter_text_bleibt(self, qt_anwendung, englisch) -> None:
        """Der Titel mit Dateiname und eine Zahlenzeile wurden auf den Starttext zurückgesetzt."""
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.uebersetzen import Uebersetzer

        zeile = QtWidgets.QLabel("Darstellung")
        fenster = _fenster_mit(zeile)
        fenster.setWindowTitle("Voxwerk")
        u = Uebersetzer(fenster)
        fenster.setWindowTitle("Voxwerk - teil.sopt*")
        zeile.setText("42 %")
        u.anwenden()
        assert fenster.windowTitle() == "Voxwerk - teil.sopt*"
        assert zeile.text() == "42 %"

    def test_nachgetragen_im_englischen_fenster_kommt_deutsch_zurueck(self, qt_anwendung) -> None:
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.uebersetzen import Uebersetzer

        fenster = _fenster_mit()
        u = Uebersetzer(fenster)
        alt = sprache.sprache()
        try:
            sprache.setze_sprache("en")
            neu = QtWidgets.QLabel(sprache.uebersetze("Darstellung"), fenster)
            u.nachtragen()
            sprache.setze_sprache("de")
            u.anwenden()
            assert neu.text() == "Darstellung"
        finally:
            sprache.setze_sprache(alt)


def test_lage_zeigt_keinen_internen_schluessel(englisch) -> None:
    """3.3: "Orientation: kurzsimulation" zeigte den Schlüssel aus der Datei."""
    pytest.importorskip("PySide6")
    from voxwerk.config.lesen import KURZSIMULATION, MODELLLAGE
    from voxwerk.ui.qt.fenster import lagename_anzeige

    assert lagename_anzeige(KURZSIMULATION) != KURZSIMULATION
    assert lagename_anzeige(MODELLLAGE) == "as in the model"
    assert lagename_anzeige("Unterseite") == "Unterseite"


def test_messung_schneiden_sich(englisch) -> None:
    assert sprache.uebersetze(" (schneiden sich)") == " (intersect)"


def test_ausnahmename_vor_der_meldung(englisch) -> None:
    """3.3: Die Rechenfäden schreiben `Typ: Meldung`; der Satz dahinter blieb deutsch."""
    text = sprache.uebersetze("ValueError: Keine Konfiguration geöffnet.")
    assert text == "ValueError: No configuration opened."


def test_aufzaehlung_mit_gewoelbter_flaeche(englisch) -> None:
    """3.3: Traf ein Stück der Aufzählung keine Vorlage, blieb der ganze Satz deutsch."""
    text = sprache.uebersetze(
        "2 Auswahlen, verteilt nach Fläche: gewölbte Fläche 12.5 mm², 12 Dreiecke; "
        "Ebene durch (4, 5, 6)"
    )
    assert "curved face" in text and "Plane through" in text


def test_lagerzahl_mit_englischer_mehrzahl(englisch) -> None:
    """3.4: "2 Support" -- Deutsch hat für Lager keine eigene Mehrzahl."""
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.fenster import lagerzahl

    assert lagerzahl(1) == "1 fixture"
    assert lagerzahl(2) == "2 fixtures"


def test_lagerzahl_auf_deutsch() -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.fenster import lagerzahl

    assert lagerzahl(2) == "2 Lager"


def test_kraftzahl_klein_wie_die_anderen(englisch) -> None:
    pytest.importorskip("PySide6")
    from voxwerk.ui.qt.fenster import kraftzahl

    assert kraftzahl(1) == "1 force"
    assert kraftzahl(3) == "3 forces"


def test_lager_heisst_englisch_fixture_nicht_support(englisch) -> None:
    """Ein Lager hält das Bauteil fest; "support" hieße im 3D-Druck Stütze (Wunsch 05.12.2026).

    Druckstützen bleiben "supports", deshalb prüft der Test nur Einträge, deren deutscher
    Text ein Lager meint.
    """
    import re

    from voxwerk.ui.sprache import KATALOG
    from voxwerk.ui.sprache_vorlagen import VORLAGEN

    falsch = [
        (de, en)
        for quelle in (KATALOG, VORLAGEN)
        for de, en in quelle.items()
        if (re.search(r"[Ll]ager", de) or de == "feder")
        and re.search(r"\b[Ss]upport(s|ed)?\b", en.replace("bolt supports", ""))
    ]
    assert falsch == []
    assert sprache.uebersetze("Lager") == "Fixture"
    assert sprache.uebersetze("Lager und Kräfte") == "Fixtures and forces"
    assert sprache.uebersetze("Stützmodus") == "Print support mode"
