# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Erscheinungsbild des Fensters: ein Farbschema, ein Stylesheet, ein Ansichtshintergrund.

Eine Stelle für alle Farben (Konzept „Oberfläche“, Vorbild Siemens NX): dunkles Grau, ein
Akzent (Orange, wie das optimierte Bauteil), gedämpfte Hinweise. Das Schema gilt unabhängig von
der Einstellung von Windows, damit Fenster und 3D-Ansicht zusammenpassen.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

FARBEN = {
    "grund": "#23262b",  # Fensterfläche
    "feld": "#1b1d21",  # Eingabefelder, Protokoll
    "erhoben": "#2d3137",  # Knöpfe, Leiste
    "rand": "#3a3f47",
    "text": "#d9dde3",
    "gedaempft": "#8b93a0",
    "akzent": "#f08c2e",  # Orange wie der optimierte Körper
    "akzent_hell": "#ffa04a",  # Hauptknopf unter der Maus
    "akzent_dunkel": "#c8711f",  # Hauptknopf gedrückt
    "akzent_text": "#1b1d21",
    "warnung": "#e0a040",
    "fehler": "#e0605a",
    "gut": "#7cc47f",
}
"""Alle Farben der Oberfläche. Andere Module lesen sie hier, statt eigene Werte zu schreiben."""

ANSICHT_OBEN = "#dcdfe4"
ANSICHT_UNTEN = "#b4bac2"
"""Verlauf des Hintergrunds der 3D-Ansicht (oben heller, unten dunkler, wie in NX): leicht grau,
nicht weiß (Nutzer, 02.12.2026)."""


def palette() -> QtGui.QPalette:
    """Die Palette aus `FARBEN`."""
    p = QtGui.QPalette()
    rollen = QtGui.QPalette.ColorRole
    zuordnung = {
        rollen.Window: "grund",
        rollen.WindowText: "text",
        rollen.Base: "feld",
        rollen.AlternateBase: "erhoben",
        rollen.Text: "text",
        rollen.Button: "erhoben",
        rollen.ButtonText: "text",
        rollen.ToolTipBase: "erhoben",
        rollen.ToolTipText: "text",
        rollen.Highlight: "akzent",
        rollen.HighlightedText: "akzent_text",
        rollen.PlaceholderText: "gedaempft",
        rollen.Link: "akzent",
    }
    for rolle, name in zuordnung.items():
        p.setColor(rolle, QtGui.QColor(FARBEN[name]))
    gruppe = QtGui.QPalette.ColorGroup.Disabled
    for rolle in (rollen.WindowText, rollen.Text, rollen.ButtonText):
        p.setColor(gruppe, rolle, QtGui.QColor(FARBEN["gedaempft"]))
    return p


def stylesheet(haken: str | None = None, pfeil: str | None = None) -> str:
    """Das Stylesheet: Knöpfe, Felder, Leisten und Gruppenköpfe im gemeinsamen Schema.

    Args:
        haken: Pfad zum Bild des Häkchens (`haken_bild`). Ohne Bild zeigt ein abgehakter Kasten
            nur die Akzentfarbe -- so war es bis 05.12.2026 immer (Audit Paket C, Punkt 1: Qt
            zeichnet den eigenen Haken nicht mehr, sobald der Hintergrund gesetzt ist).
        pfeil: Pfad zum Pfeil der Auswahlfelder (`pfeil_bild`). Ohne ihn sieht ein Auswahlfeld aus
            wie ein Textfeld: Qt zeichnet auch den Pfeil nicht mehr selbst.
    """
    f = FARBEN
    haken_regel = f'image: url("{haken}");' if haken else ""
    pfeil_regel = (
        f'QComboBox::down-arrow {{ image: url("{pfeil}"); width: 10px; height: 10px; }}'
        if pfeil
        else ""
    )
    return f"""
QLabel[rolle="hinweis"] {{ color: {f["gedaempft"]}; }}
QLabel[rolle="warnung"] {{
    color: {f["warnung"]}; background: {f["feld"]}; border-left: 3px solid {f["warnung"]};
    padding: 6px 8px; border-radius: 2px;
}}
QLabel[rolle="fehler"] {{ color: {f["fehler"]}; }}
QToolTip {{ background: {f["erhoben"]}; color: {f["text"]}; border: 1px solid {f["rand"]}; }}
QMenuBar {{ background: {f["grund"]}; }}
QMenuBar::item:selected, QMenu::item:selected {{
    background: {f["akzent"]}; color: {f["akzent_text"]};
}}
QMenu {{ background: {f["erhoben"]}; border: 1px solid {f["rand"]}; }}
QPushButton {{
    background: {f["erhoben"]}; border: 1px solid {f["rand"]}; border-radius: 4px;
    padding: 4px 10px;
}}
QPushButton:hover {{ border-color: {f["akzent"]}; }}
QPushButton:pressed {{ background: {f["rand"]}; }}
QPushButton:disabled {{ color: {f["gedaempft"]}; background: {f["grund"]}; }}
QPushButton#hauptknopf {{
    background: {f["akzent"]}; color: {f["akzent_text"]}; border: none; font-weight: bold;
}}
QPushButton#hauptknopf:hover {{ background: {f["akzent_hell"]}; }}
QPushButton#hauptknopf:pressed {{ background: {f["akzent_dunkel"]}; }}
QPushButton#hauptknopf:disabled {{
    background: {f["erhoben"]}; color: {f["gedaempft"]}; border: 1px solid {f["rand"]};
    font-weight: bold;
}}
QPushButton#uebernehmen[offen="true"]:enabled {{
    border: 2px solid {f["akzent"]}; color: {f["akzent"]}; font-weight: bold;
}}
QPushButton:focus, QToolButton:focus {{ outline: none; }}
QPushButton:focus {{ border-color: {f["akzent"]}; }}
QLineEdit, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background: {f["feld"]}; border: 1px solid {f["rand"]}; border-radius: 3px; padding: 2px 4px;
    selection-background-color: {f["akzent"]}; selection-color: {f["akzent_text"]};
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
QComboBox:hover, QAbstractSpinBox:hover, QLineEdit:hover {{ border-color: {f["gedaempft"]}; }}
QComboBox:focus, QAbstractSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus,
QTextEdit:focus {{ border-color: {f["akzent"]}; }}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {{
    color: {f["gedaempft"]}; background: {f["grund"]};
}}
QComboBox::drop-down {{ border: none; width: 20px; }}
{pfeil_regel}
QComboBox QAbstractItemView {{
    background: {f["erhoben"]}; selection-background-color: {f["akzent"]};
    selection-color: {f["akzent_text"]};
}}
QSlider::groove:horizontal {{ height: 4px; background: {f["rand"]}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {f["akzent"]}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: {f["text"]};
}}
QCheckBox::indicator, QGroupBox::indicator {{
    width: 14px; height: 14px; border: 1px solid {f["gedaempft"]}; border-radius: 3px;
    background: {f["feld"]};
}}
QCheckBox::indicator:hover, QGroupBox::indicator:hover {{ border-color: {f["akzent"]}; }}
QCheckBox::indicator:checked, QGroupBox::indicator:checked {{
    background: {f["akzent"]}; border-color: {f["akzent"]}; {haken_regel}
}}
QCheckBox::indicator:disabled, QGroupBox::indicator:disabled {{
    border-color: {f["rand"]}; background: {f["grund"]};
}}
QCheckBox::indicator:checked:disabled {{ background: {f["rand"]}; }}
QCheckBox:disabled {{ color: {f["gedaempft"]}; }}
QGroupBox {{
    border: 1px solid {f["rand"]}; border-radius: 6px; margin-top: 14px; padding: 8px 6px 6px 6px;
}}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left; left: 8px; padding: 0 4px;
    color: {f["text"]};
}}
QTabWidget::pane {{ border: 1px solid {f["rand"]}; border-radius: 4px; top: -1px; }}
QTabBar::tab {{
    background: {f["grund"]}; color: {f["gedaempft"]}; padding: 6px 14px;
    border: none; border-bottom: 2px solid transparent;
}}
QTabBar::tab:hover {{ color: {f["text"]}; }}
QTabBar::tab:selected {{
    background: {f["erhoben"]}; color: {f["text"]}; border-bottom-color: {f["akzent"]};
}}
QTableView, QTreeView, QListView {{
    background: {f["feld"]}; alternate-background-color: {f["grund"]};
    border: 1px solid {f["rand"]}; gridline-color: {f["rand"]};
    selection-background-color: {f["erhoben"]}; selection-color: {f["text"]};
}}
QTableView::item:selected, QTreeView::item:selected, QListView::item:selected {{
    background: {f["erhoben"]}; color: {f["text"]}; border-left: 2px solid {f["akzent"]};
}}
QHeaderView::section {{
    background: {f["erhoben"]}; color: {f["text"]}; border: none;
    border-right: 1px solid {f["rand"]}; border-bottom: 1px solid {f["rand"]}; padding: 4px 6px;
}}
QTableCornerButton::section {{ background: {f["erhoben"]}; border: none; }}
QProgressBar {{
    background: {f["feld"]}; border: 1px solid {f["rand"]}; border-radius: 4px;
    color: {f["text"]}; text-align: center; min-height: 14px;
}}
QProgressBar::chunk {{ background: {f["akzent"]}; border-radius: 3px; }}
QToolButton#warnknopf {{ color: {f["warnung"]}; font-weight: bold; border: none; }}
QFrame#ergebniskarte {{
    background: {f["feld"]}; border: 1px solid {f["rand"]}; border-radius: 6px;
}}
QMenu {{ padding: 4px 0; }}
QMenu::item {{ padding: 5px 24px 5px 20px; }}
QMenu::icon {{ padding-left: 8px; }}
QMenu::item:checked {{ background: {f["rand"]}; }}
QMenu::item:checked:selected {{ background: {f["akzent"]}; }}
QMenu::separator {{ height: 1px; background: {f["rand"]}; margin: 4px 8px; }}
QToolBar {{ background: {f["grund"]}; border: none; spacing: 2px; }}
QToolButton {{ border: 1px solid transparent; border-radius: 4px; padding: 3px 4px; }}
QWidget#befehlsleiste QToolButton {{ padding: 3px 1px; }}
QWidget#befehlsleiste QToolButton::menu-indicator {{
    subcontrol-origin: padding; subcontrol-position: top right; top: 6px; right: 3px;
}}
QToolButton#menuepunkte {{ background: {f["erhoben"]}; border-color: {f["rand"]}; }}
QToolButton#menuepunkte::menu-indicator {{ image: none; }}
QToolButton#menuepunkte:hover, QToolButton#menuepunkte:focus {{ border-color: {f["akzent"]}; }}
QToolButton:hover {{ background: {f["erhoben"]}; border-color: {f["rand"]}; }}
QToolButton:checked {{ background: {f["rand"]}; border-color: {f["akzent"]}; }}
QPushButton#materialauswahl {{
    background: {f["feld"]}; color: {f["text"]}; border: 1px solid {f["gedaempft"]};
    border-radius: 4px; padding: 6px 28px 6px 10px; text-align: left;
}}
QPushButton#materialauswahl:hover, QPushButton#materialauswahl:pressed {{
    background: {f["erhoben"]}; border-color: {f["akzent"]};
}}
QPushButton#materialauswahl::menu-indicator {{
    subcontrol-origin: padding; subcontrol-position: center right;
    right: 10px; width: 12px;
}}
QSplitter::handle {{ background: {f["grund"]}; }}
QSplitter::handle:hover {{ background: {f["rand"]}; }}
QStatusBar {{ background: {f["feld"]}; color: {f["gedaempft"]}; }}
QScrollBar:vertical {{ background: {f["grund"]}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {f["rand"]}; border-radius: 4px; min-height: 24px; }}
QScrollBar:horizontal {{ background: {f["grund"]}; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {f["rand"]}; border-radius: 4px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {f["gedaempft"]}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QWidget#modernerArbeitsplatz QTreeWidget {{
    background: {f["feld"]}; border: none; border-radius: 6px; padding: 6px;
}}
QWidget#modernerArbeitsplatz QTreeWidget::item {{ padding: 7px 4px; }}
QWidget#modernerArbeitsplatz QTabBar::tab {{ padding: 9px 18px; margin-right: 6px; }}
"""


def haken_bild(ordner: Path | None = None) -> str:
    """Zeichnet das Häkchen der Checkboxen einmal als Bild und gibt den Pfad zurück.

    Ein Stylesheet nimmt nur Dateien, keine Bilder im Speicher; das Häkchen entsteht deshalb beim
    Start im Ordner für Zwischendateien, in doppelter Auflösung (scharf bei 200 % Skalierung).
    """
    return _linienbild(
        ordner,
        "voxwerk_haken_v1.png",
        FARBEN["akzent_text"],
        ((6.5, 14.5), (11.5, 19.5), (21.5, 8.5)),
    )


def pfeil_bild(ordner: Path | None = None) -> str:
    """Zeichnet den Pfeil der Auswahlfelder, auf demselben Weg wie `haken_bild`."""
    return _linienbild(
        ordner, "voxwerk_pfeil_v1.png", FARBEN["text"], ((5.0, 9.5), (14.0, 18.5), (23.0, 9.5))
    )


def _linienbild(
    ordner: Path | None, name: str, farbe: str, punkte: tuple[tuple[float, float], ...]
) -> str:
    ordner = Path(tempfile.gettempdir()) if ordner is None else Path(ordner)
    pfad = ordner / name
    if not pfad.exists():
        bild = QtGui.QImage(28, 28, QtGui.QImage.Format.Format_ARGB32)
        bild.fill(QtCore.Qt.GlobalColor.transparent)
        maler = QtGui.QPainter(bild)
        try:
            maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            stift = QtGui.QPen(QtGui.QColor(farbe), 4.0)
            stift.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
            stift.setJoinStyle(QtCore.Qt.PenJoinStyle.RoundJoin)
            maler.setPen(stift)
            maler.drawPolyline([QtCore.QPointF(x, y) for x, y in punkte])
        finally:
            maler.end()
        bild.save(str(pfad), "PNG")
    return pfad.as_posix()


def wende_an(app: QtWidgets.QApplication) -> None:
    """Setzt Stil, Palette und Stylesheet der Anwendung (vor dem ersten Fenster aufrufen)."""
    app.setStyle("Fusion")
    app.setPalette(palette())
    try:
        haken, pfeil = haken_bild(), pfeil_bild()
    except OSError:
        haken = pfeil = None  # ohne Schreibrecht im Temp-Ordner: Kasten in Akzentfarbe wie bisher
    app.setStyleSheet(stylesheet(haken, pfeil))


def festbreite(feld: QtWidgets.QWidget) -> None:
    """Festbreitenschrift für ein Protokoll: Die Spalten der Iterationen fluchten dann.

    Audit Paket C, Punkt 12 (05.12.2026): Mit Proportionalschrift standen sie versetzt.
    """
    schrift = QtGui.QFont()
    schrift.setFamilies(["Consolas", "Cascadia Mono", "Courier New", "monospace"])
    schrift.setStyleHint(QtGui.QFont.StyleHint.TypeWriter)
    schrift.setFixedPitch(True)
    if feld.font().pointSizeF() > 0:
        schrift.setPointSizeF(feld.font().pointSizeF())
    feld.setFont(schrift)


def ansichtshintergrund(ansicht) -> None:
    """Der Verlaufshintergrund einer pyvista-Ansicht."""
    ansicht.set_background(ANSICHT_UNTEN, top=ANSICHT_OBEN)


def farbsymbol(farbe: str, kante: int = 16) -> QtGui.QIcon:
    """Ein farbiges Quadrat mit dunklem Rand als Symbol im Menü oder in der Tabelle.

    Eine Bauteillage hat dieselbe Farbe im Bild, im Menü und in der Ergebnistabelle
    (`ui/ausrichtung.py`).
    """
    # In doppelter Auflösung: scharf bei 150 % und 200 % Skalierung (Audit Paket C, Punkt 4).
    bild = QtGui.QPixmap(2 * kante, 2 * kante)
    bild.setDevicePixelRatio(2.0)
    bild.fill(QtGui.QColor(farbe))
    maler = QtGui.QPainter(bild)
    try:
        maler.setPen(QtGui.QColor(FARBEN["grund"]))
        maler.drawRect(QtCore.QRectF(0.25, 0.25, kante - 0.5, kante - 0.5))
    finally:
        maler.end()
    return QtGui.QIcon(bild)
