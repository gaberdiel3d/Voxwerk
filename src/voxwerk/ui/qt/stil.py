# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Erscheinungsbild des Fensters: ein Farbschema, ein Stylesheet, ein Ansichtshintergrund.

Eine Stelle für alle Farben (Konzept „Oberfläche“, Vorbild Siemens NX): dunkles Grau, ein
Akzent (Orange, wie das optimierte Bauteil), gedämpfte Hinweise. Das Schema gilt unabhängig von
der Einstellung von Windows, damit Fenster und 3D-Ansicht zusammenpassen.
"""

from __future__ import annotations

from PySide6 import QtGui, QtWidgets

FARBEN = {
    "grund": "#23262b",  # Fensterfläche
    "feld": "#1b1d21",  # Eingabefelder, Protokoll
    "erhoben": "#2d3137",  # Knöpfe, Leiste
    "rand": "#3a3f47",
    "text": "#d9dde3",
    "gedaempft": "#8b93a0",
    "akzent": "#f08c2e",  # Orange wie der optimierte Körper
    "akzent_text": "#1b1d21",
    "warnung": "#e0a040",
    "fehler": "#e0605a",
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


def stylesheet() -> str:
    """Das Stylesheet: Knöpfe, Felder, Leisten und Gruppenköpfe im gemeinsamen Schema."""
    f = FARBEN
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
QPushButton#hauptknopf:hover {{ background: #ffa04a; }}
QLineEdit, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background: {f["feld"]}; border: 1px solid {f["rand"]}; border-radius: 3px; padding: 2px 4px;
    selection-background-color: {f["akzent"]}; selection-color: {f["akzent_text"]};
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
QComboBox:hover, QAbstractSpinBox:hover, QLineEdit:hover {{ border-color: {f["gedaempft"]}; }}
QComboBox QAbstractItemView {{
    background: {f["erhoben"]}; selection-background-color: {f["akzent"]};
    selection-color: {f["akzent_text"]};
}}
QSlider::groove:horizontal {{ height: 4px; background: {f["rand"]}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {f["akzent"]}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: {f["text"]};
}}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {f["gedaempft"]};
    border-radius: 3px; background: {f["feld"]}; }}
QCheckBox::indicator:checked {{ background: {f["akzent"]}; border-color: {f["akzent"]}; }}
QToolBar {{ background: {f["grund"]}; border: none; spacing: 2px; }}
QToolButton {{ border: 1px solid transparent; border-radius: 4px; padding: 3px 4px; }}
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
QStatusBar {{ background: {f["feld"]}; color: {f["gedaempft"]}; }}
QScrollBar:vertical {{ background: {f["grund"]}; width: 10px; }}
QScrollBar::handle:vertical {{ background: {f["rand"]}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""


def wende_an(app: QtWidgets.QApplication) -> None:
    """Setzt Stil, Palette und Stylesheet der Anwendung (vor dem ersten Fenster aufrufen)."""
    app.setStyle("Fusion")
    app.setPalette(palette())
    app.setStyleSheet(stylesheet())


def ansichtshintergrund(ansicht) -> None:
    """Der Verlaufshintergrund einer pyvista-Ansicht."""
    ansicht.set_background(ANSICHT_UNTEN, top=ANSICHT_OBEN)


def farbsymbol(farbe: str, kante: int = 16) -> QtGui.QIcon:
    """Ein farbiges Quadrat mit dunklem Rand als Symbol im Menü oder in der Tabelle.

    Eine Bauteillage hat dieselbe Farbe im Bild, im Menü und in der Ergebnistabelle
    (`ui/ausrichtung.py`).
    """
    bild = QtGui.QPixmap(kante, kante)
    bild.fill(QtGui.QColor(farbe))
    maler = QtGui.QPainter(bild)
    try:
        maler.setPen(QtGui.QColor("#23262b"))
        maler.drawRect(0, 0, kante - 1, kante - 1)
    finally:
        maler.end()
    return QtGui.QIcon(bild)
