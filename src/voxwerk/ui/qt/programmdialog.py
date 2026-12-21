# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Programm für die Knöpfe „Öffnen in“ eintragen oder ändern."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui.programme import FORMATE, Programm
from voxwerk.ui.sprache import uebersetze

LOGOQUELLE_PX = 48
"""Diese Größe hat jedes Programmsymbol unter Windows. Größer nicht fragen: Hat ein Programm kein
großes Symbol (Bambu Studio), liefert Windows 256 px, auf denen das kleine in einer Ecke sitzt."""


def programmlogo(pfad: str, kante: int, skala: float) -> QtGui.QIcon:
    """Das Symbol eines Programms mit `kante` Bildpunkten; leer, wenn es die Datei nicht gibt."""
    if not Path(pfad).is_file():
        return QtGui.QIcon()
    logo = QtWidgets.QFileIconProvider().icon(QtCore.QFileInfo(pfad))
    if logo.isNull():
        return logo
    # `setIconSize` verkleinert Programmsymbole nicht zuverlässig; die Beschriftung des Knopfs säße
    # dann tiefer als bei den Nachbarn.
    ziel = round(kante * skala)
    bild = logo.pixmap(LOGOQUELLE_PX, LOGOQUELLE_PX).scaled(
        ziel,
        ziel,
        QtCore.Qt.AspectRatioMode.KeepAspectRatio,
        QtCore.Qt.TransformationMode.SmoothTransformation,
    )
    bild.setDevicePixelRatio(skala)
    return QtGui.QIcon(bild)


class ProgrammDialog(QtWidgets.QDialog):
    """Programm wählen, Name und Format festlegen."""

    def __init__(self, programm: Programm | None = None, eltern=None) -> None:
        super().__init__(eltern)
        self.setWindowTitle(
            uebersetze("Programm hinzufügen") if programm is None else uebersetze("Programm ändern")
        )
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "Wähle deinen Slicer oder dein CAD-Programm. Danach gibt es dafür einen Knopf, "
                "der das Ergebnis direkt darin öffnet."
            )
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)

        maske = QtWidgets.QFormLayout()
        zeile = QtWidgets.QHBoxLayout()
        self._pfad = QtWidgets.QLineEdit("" if programm is None else programm.pfad)
        self._pfad.setMinimumWidth(320)
        waehlen = QtWidgets.QPushButton(uebersetze("Auswählen ..."))
        waehlen.clicked.connect(self._waehle)
        zeile.addWidget(self._pfad, 1)
        zeile.addWidget(waehlen)
        maske.addRow(uebersetze("Programm"), zeile)
        self._logo = QtGui.QAction(self)
        self._pfad.addAction(self._logo, QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
        self._pfad.textChanged.connect(self._zeige_logo)
        self._zeige_logo()

        self._name = QtWidgets.QLineEdit("" if programm is None else programm.name)
        self._name.setToolTip(uebersetze("Steht unter dem Knopf."))
        maske.addRow(uebersetze("Name"), self._name)

        self._format = QtWidgets.QComboBox()
        self._format.addItems(list(FORMATE))
        self._format.setCurrentText(FORMATE[0] if programm is None else programm.format)
        self._format.setToolTip(
            uebersetze(
                "STL für Slicer. STEP für CAD-Programme; der erste Klick rechnet die Datei und "
                "kann einige Minuten dauern."
            )
        )
        maske.addRow(uebersetze("Format"), self._format)
        anordnung.addLayout(maske)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self._annehmen)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def _zeige_logo(self, *_text) -> None:
        """Das Logo vor dem Pfad: So sieht man, dass es das richtige Programm ist."""
        logo = programmlogo(self._pfad.text().strip().strip('"'), 16, self.devicePixelRatioF())
        self._logo.setIcon(logo)
        self._logo.setVisible(not logo.isNull())

    def _waehle(self) -> None:
        windows = sys.platform == "win32"
        start = os.environ.get("PROGRAMFILES", "") if windows else "/usr/bin"
        # Eine Verknüpfung (.lnk) löst der Dialog von selbst zu ihrem Programm auf.
        name, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            uebersetze("Programm auswählen"),
            self._pfad.text() or start,
            f"{uebersetze('Programme')} (*.exe)" if windows else "",
        )
        if not name:
            return
        alt = Path(self._pfad.text()).stem
        self._pfad.setText(str(Path(name)))
        if self._name.text().strip() in ("", alt):  # einen eigenen Namen nicht überschreiben
            self._name.setText(Path(name).stem)

    def programm(self) -> Programm:
        """Der Eintrag.

        Raises:
            ValueError: wenn Name oder Programm fehlen oder es die Datei nicht gibt.
        """
        pfad = self._pfad.text().strip().strip('"')
        eintrag = Programm(self._name.text().strip(), pfad, self._format.currentText())
        if not Path(pfad).is_file():
            raise ValueError(f"Die Datei '{pfad}' gibt es nicht.")
        return eintrag

    def _annehmen(self) -> None:
        try:
            self.programm()
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, self.windowTitle(), uebersetze(str(fehler)))
            return
        self.accept()
