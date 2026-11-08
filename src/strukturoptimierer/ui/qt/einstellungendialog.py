"""Die allgemeinen Einstellungen -- Sprache, Zahlenschreibweise und Einheiten.

Die Sprache stand bisher als eigenes Menü in der Leiste. Der Nutzer
wollte sie zusammen mit dem Dezimaltrennzeichen "in einer allgemeinen
Einstellung ..., wo auch die Sprache und andere zukünftige
Einstellungen sein werden, die allgemein sind" -- also ein Ort statt
eines Menüs je Schalter.

**Was hier hinein gehört und was nicht.** Allgemein heißt: Es gilt für
jedes Projekt und beschreibt kein Bauteil. Sprache,
Zahlenschreibweise und Einheiten sind das; Voxelgröße, Material und Lasten nicht --
die stehen in der Konfigurationsdatei. Gespeichert wird deshalb in der
Ablage von Qt, nicht in der Datei des Projekts.
"""

from __future__ import annotations

from PySide6 import QtWidgets

from strukturoptimierer.ui import einheiten as eh
from strukturoptimierer.ui import zahlen
from strukturoptimierer.ui.sprache import NAMEN, SPRACHEN, sprache, uebersetze

EINHEIT_NAMEN: dict[str, str] = {
    "laenge": "Länge",
    "kraft": "Kraft",
    "spannung": "Spannung",
    "masse": "Masse",
}
"""Die Beschriftung der Auswahlfelder je Größe (Schlüssel im Katalog)."""


class EinstellungenDialog(QtWidgets.QDialog):
    """Sprache, Dezimaltrennzeichen und Einheiten.

    Der Dialog **ändert nichts von sich aus**; er gibt zurück, was
    gewählt wurde. Das Fenster stellt um und schreibt es in die Ablage
    -- so bleibt ein Abbruch folgenlos.
    """

    def __init__(self, eltern=None, einheiten: eh.Einheitenwahl = eh.METRISCH) -> None:
        super().__init__(eltern)
        self.setWindowTitle(uebersetze("Einstellungen"))

        anordnung = QtWidgets.QVBoxLayout(self)
        maske = QtWidgets.QFormLayout()

        self._sprache = QtWidgets.QComboBox()
        for kuerzel in SPRACHEN:
            self._sprache.addItem(NAMEN[kuerzel], kuerzel)
        self._sprache.setCurrentIndex(self._sprache.findData(sprache()))
        self._sprache.setToolTip(
            uebersetze(
                "Gilt für Oberfläche und Bericht. Die Meldungen der Rechnung bleiben deutsch."
            )
        )
        maske.addRow(uebersetze("Sprache"), self._sprache)

        self._trenner = QtWidgets.QComboBox()
        for wert in zahlen.TRENNER:
            self._trenner.addItem(uebersetze(zahlen.NAMEN[wert]), wert)
        self._trenner.setCurrentIndex(self._trenner.findData(zahlen.einstellung()))
        self._trenner.setToolTip(
            uebersetze(
                "In Deutschland trennt ein Komma die Nachkommastellen, im "
                "englischen Sprachraum ein Punkt. Wer das verwechselt, liegt um "
                "den Faktor tausend daneben."
            )
        )
        maske.addRow(uebersetze("Dezimaltrennzeichen"), self._trenner)

        # **Einheiten: nur Anzeige und Eingabe der Zahlenfelder.** Die
        # Konfigurationsdatei, der Bericht und die Konsole bleiben in
        # mm, N, MPa; gerechnet wird intern ebenso.
        self._einheiten: dict[str, QtWidgets.QComboBox] = {}
        for groesse, name in EINHEIT_NAMEN.items():
            auswahl = QtWidgets.QComboBox()
            for kurz in eh.namen(groesse):
                auswahl.addItem(kurz, kurz)
            auswahl.setCurrentIndex(auswahl.findData(getattr(einheiten, groesse)))
            auswahl.setToolTip(
                uebersetze(
                    "Wirkt nur auf Anzeige und Eingabe der Zahlenfelder. Die "
                    "Konfigurationsdatei, der Bericht und die Konsole bleiben in "
                    "mm, N und MPa."
                )
            )
            self._einheiten[groesse] = auswahl
            maske.addRow(uebersetze(name), auswahl)

        anordnung.addLayout(maske)

        hinweis = QtWidgets.QLabel(
            uebersetze("Die Einstellungen gelten für jedes Projekt, nicht nur für dieses.")
        )
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet("QLabel { color: #666; }")
        anordnung.addWidget(hinweis)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def gewaehlte_sprache(self) -> str:
        return str(self._sprache.currentData())

    def gewaehltes_trennzeichen(self) -> str:
        return str(self._trenner.currentData())

    def gewaehlte_einheiten(self) -> eh.Einheitenwahl:
        return eh.Einheitenwahl(
            **{g: str(feld.currentData()) for g, feld in self._einheiten.items()}
        )
