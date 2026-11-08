"""Was zu einer Markierung gehört, in einem Dialog.

Vorher fragte jeder Klick nacheinander: Name, bei einer Kraft der
Betrag, beim geschützten Bereich die Wandstärke -- drei Fenster
hintereinander, und beim Abbrechen des dritten war die Eingabe der
ersten beiden weg.

**Was hier gefragt wird, hängt von zwei Dingen ab:** von der Art der
Markierung und davon, was unter dem Klick liegt. Eine Kraft braucht
einen Betrag, ein Lager nicht. Ein Offset um eine Zylinderfläche geht
nach außen (eine Wandung), einer um eine ebene Fläche kann auf beide
Seiten oder auf eine -- dort gibt es die Auswahl, bei der Bohrung wäre
sie sinnlos.

Der Dialog entscheidet nichts über Geometrie; er sammelt Zahlen. Was
daraus wird, steht in `ui/klick.py`.
"""

from __future__ import annotations

from PySide6 import QtWidgets

from strukturoptimierer.ui import einheiten as eh
from strukturoptimierer.ui.flaechen import Ebenenfund, Zylinderfund
from strukturoptimierer.ui.klick import SEITEN
from strukturoptimierer.ui.qt.einheitenfeld import EinheitenFeld
from strukturoptimierer.ui.sprache import uebersetze

KRAFT_AUFLOESUNG_N = 0.01
"""Eingabegenauigkeit der Kraft in N (zwei Nachkommastellen, wie bisher)."""

LAENGE_AUFLOESUNG_MM = 0.01
"""Eingabegenauigkeit des Offsets in mm (zwei Nachkommastellen, wie bisher)."""

BETRAG_VORSCHLAG_N = 100.0
"""Was im Feld "Betrag" steht, wenn der Dialog aufgeht.

Ein **Vorschlag**, den der Nutzer sieht und bestätigt. Die Richtung
folgt aus der angeklickten Fläche, die Größe nicht -- und sie zu raten
wäre ein stiller Vorgabewert in genau der Zahl, an der der
Festigkeitsnachweis hängt.
"""

WANDSTAERKE_VORSCHLAG_MM = 3.0
"""Vorschlag für die Dicke eines geschützten Bereichs.

Drei Millimeter sind die Wandung der Testteile in
`examples/test1_kragarm.yaml`. Auch das ist ein Vorschlag im Feld und
kein Wert, der ungesehen gilt.
"""


def beschreibe(fund, einheiten: eh.Einheitenwahl = eh.METRISCH) -> str:
    """Was unter dem Klick liegt, in einem Satz, in den eingestellten Längeneinheiten."""

    def laenge(mm: float, aufloesung_mm: float) -> str:
        return eh.formatiere(mm, einheiten.einheit("laenge"), aufloesung_mm)

    if isinstance(fund, Zylinderfund):
        was = uebersetze("Loch") if fund.loch else uebersetze("Zapfen")
        return (
            f"{uebersetze('Gefunden')}: {was}, {uebersetze('Radius')} "
            f"{laenge(fund.radius_mm, 0.001)}, {uebersetze('Länge')} {laenge(fund.laenge_mm, 0.01)}"
        )
    if isinstance(fund, Ebenenfund):
        kanten = 2.0 * fund.halbe_kanten_mm
        return (
            f"{uebersetze('Gefunden')}: {uebersetze('ebene Fläche')} "
            f"{laenge(kanten[0], 0.01)} x {laenge(kanten[1], 0.01)}"
        )
    return uebersetze("Keine Fläche erkannt -- markiert wird eine Ebene durch den Treffer.")


def _vorschlagsrichtung(fund):
    """Ein Vorschlag für die Kraftrichtung, aus der angeklickten Fläche.

    Bei einer ebenen Fläche die **Gegennormale**: Die Last drückt in das
    Bauteil hinein, und das ist der häufige Fall. Bei einer Bohrung gibt
    die Geometrie nichts her -- dort steht nach unten, und der Nutzer
    sagt, was gilt.
    """
    normale = getattr(fund, "normale", None)
    if normale is None:
        return (0.0, 0.0, -1.0)
    import numpy as np

    n = np.asarray(normale, dtype=float)
    laenge = float(np.linalg.norm(n))
    if laenge < 1e-12:
        return (0.0, 0.0, -1.0)
    return tuple(-n / laenge)


class MarkierDialog(QtWidgets.QDialog):
    """Name, Betrag, Offset und Seite einer Markierung."""

    def __init__(
        self,
        art: str,
        vorschlag: str,
        fund=None,
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
    ) -> None:
        super().__init__(eltern)
        self.art = art
        self._einheiten = einheiten
        self.fund = fund
        self.setWindowTitle(uebersetze(art.capitalize()))

        anordnung = QtWidgets.QVBoxLayout(self)
        kopf = QtWidgets.QLabel(beschreibe(fund, einheiten))
        kopf.setWordWrap(True)
        kopf.setStyleSheet("QLabel { color: #666; }")
        anordnung.addWidget(kopf)

        maske = QtWidgets.QFormLayout()
        self._name = QtWidgets.QLineEdit(vorschlag)
        maske.addRow(uebersetze("Name"), self._name)

        self._betrag: EinheitenFeld | None = None
        if art == "kraft":
            self._betrag = EinheitenFeld(
                "kraft", einheiten.einheit("kraft"), KRAFT_AUFLOESUNG_N, -1e9, 1e9
            )
            self._betrag.setze_intern(BETRAG_VORSCHLAG_N)
            self._betrag.setToolTip(uebersetze("positiv drückt in das Bauteil hinein"))
            maske.addRow(uebersetze("Betrag"), self._betrag)

            # **Die Richtung gehört dazu, und sie ist nicht immer
            # abzulesen.** Bei einer ebenen Fläche ist die Normale ein
            # brauchbarer Vorschlag -- die Last drückt hinein. Eine
            # Bohrung hat keine: Ein Bolzen kann in jede Richtung quer
            # zur Achse ziehen. Vorher nahm der Ablauf stillschweigend
            # die Normale an und stürzte an einer Zylinderauswahl mit
            # `KeyError: 'normale'` ab (24.10.2026, vom Nutzer gesehen).
            self._richtung = []
            zeile = QtWidgets.QWidget()
            nebeneinander = QtWidgets.QHBoxLayout(zeile)
            nebeneinander.setContentsMargins(0, 0, 0, 0)
            for achse, wert in zip("xyz", _vorschlagsrichtung(fund), strict=True):
                feld = QtWidgets.QDoubleSpinBox()
                feld.setDecimals(3)
                feld.setRange(-1.0, 1.0)
                feld.setSingleStep(0.1)
                feld.setValue(float(wert))
                feld.setPrefix(f"{achse} ")
                self._richtung.append(feld)
                nebeneinander.addWidget(feld)
            zeile.setToolTip(
                uebersetze(
                    "Im CAD-Koordinatensystem. Der Betrag oben sagt, wie stark; "
                    "diese drei sagen, wohin."
                )
            )
            maske.addRow(uebersetze("Richtung"), zeile)

        # **Der Offset.** Bei einem geschuetzten Bereich ist er die Sache
        # selbst und muss groesser als null sein; bei Lager und Kraft ist
        # er eine Zugabe, und null heisst "keine Zone".
        self._offset = EinheitenFeld(
            "laenge",
            einheiten.einheit("laenge"),
            LAENGE_AUFLOESUNG_MM,
            0.0 if art != "geschuetzt" else 0.01,
            1e4,
        )
        self._offset.setze_intern(WANDSTAERKE_VORSCHLAG_MM if art == "geschuetzt" else 0.0)
        self._offset.setToolTip(
            uebersetze(
                "Wie weit die geschützte Zone über die Fläche hinausreicht. "
                "Material darin wird nicht optimiert."
            )
        )
        maske.addRow(uebersetze("Offset"), self._offset)

        # Eine Seite gibt es nur bei einer ebenen Flaeche: Der Offset um
        # eine Bohrung geht rundherum, da waere die Frage sinnlos.
        self._seite: QtWidgets.QComboBox | None = None
        if isinstance(fund, Ebenenfund):
            self._seite = QtWidgets.QComboBox()
            for seite in SEITEN:
                self._seite.addItem(uebersetze(seite), seite)
            maske.addRow(uebersetze("Seite"), self._seite)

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

    # ----------------------------------------------------------------- #
    # Was der Dialog hergibt
    # ----------------------------------------------------------------- #

    def name(self) -> str:
        return self._name.text().strip()

    def betrag_N(self) -> float | None:
        return None if self._betrag is None else self._betrag.intern()

    def richtung(self):
        """Die Kraftrichtung als Einheitsvektor, oder None ohne Kraft.

        Raises:
            ValueError: wenn alle drei Zahlen null sind -- eine Kraft
                ohne Richtung verschiebt nichts.
        """
        import numpy as np

        if not getattr(self, "_richtung", None):
            return None
        werte = np.array([f.value() for f in self._richtung], dtype=float)
        laenge = float(np.linalg.norm(werte))
        if laenge < 1e-12:
            raise ValueError(
                "Die Kraftrichtung ist der Nullvektor. Gib an, wohin die Last wirken soll."
            )
        return werte / laenge

    def offset_mm(self) -> float:
        return self._offset.intern()

    def seite(self) -> str:
        return SEITEN[0] if self._seite is None else str(self._seite.currentData())

    def _annehmen(self) -> None:
        """Ein Name gehört dazu -- er steht später in der Datei."""
        if not self.name():
            QtWidgets.QMessageBox.warning(
                self,
                uebersetze("Markieren"),
                uebersetze("Die Markierung braucht einen Namen."),
            )
            return
        self.accept()
