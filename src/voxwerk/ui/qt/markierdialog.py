# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from dataclasses import dataclass

from PySide6 import QtWidgets

from voxwerk.ui import einheiten as eh
from voxwerk.ui.flaechen import Ebenenfund, Flaechenstueckfund, Kegelfund, Zylinderfund
from voxwerk.ui.klick import SEITEN
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.sprache import uebersetze
from voxwerk.ui.zahlen import zahl

UNTERARTEN: dict[str, tuple[tuple[str, str], ...]] = {
    "kraft": (("Kraft", "kraft"), ("Druck", "druck"), ("Moment", "moment")),
    "lager": (("Fest", "lager"), ("Federlager", "feder")),
}
"""Was sich aus einer Markierung der Art anlegen lässt: (Anzeige, Schlüssel)."""

TORSION = ("Torsion", "torsion")
"""Kommt bei der Kraft dazu, wenn genau eine Bohrung oder Welle gewählt ist: Die Datei nimmt eine
Torsion nur auf einer einzelnen Zylinderauswahl an (`config/lesen.py`)."""

KRAFT_AUFLOESUNG_N = 0.01
"""Eingabegenauigkeit der Kraft in N (zwei Nachkommastellen, wie bisher)."""

MINDESTBREITE_DREIERFELD_PX = 110
"""Breite eines der drei Felder für Moment und Feder; etwa 12345.678 bleibt lesbar."""

DRUCK_AUFLOESUNG_MPA = 0.001
"""Eingabegenauigkeit des Drucks in MPa, wie in der Lastenliste (`lastendialog.py`)."""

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
    if isinstance(fund, Kegelfund):
        return (
            f"{uebersetze('Gefunden')}: {uebersetze('Senkung')} "
            f"{2.0 * fund.halbwinkel_grad:.0f}°, {uebersetze('Radius')} "
            f"{laenge(fund.radius_anfang_mm, 0.001)} {uebersetze('bis')} "
            f"{laenge(fund.radius_ende_mm, 0.001)}, {uebersetze('Länge')} "
            f"{laenge(fund.laenge_mm, 0.01)}"
        )
    if isinstance(fund, Flaechenstueckfund):
        e = einheiten.einheit("laenge")
        flaeche = f"{zahl(fund.flaeche_mm2 / e.faktor**2, 1)} {e.name}²"
        return (
            f"{uebersetze('Gefunden')}: {uebersetze('gewölbte Fläche')} {flaeche}, "
            f"{uebersetze('Stich')} {laenge(fund.stich_mm, 0.01)}"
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


@dataclass(frozen=True)
class Vorbelegung:
    """Was beim **Bearbeiten** schon feststeht: die gespeicherten Werte einer Definition.

    Mit einer Vorbelegung geht derselbe Dialog auf wie beim Anlegen (Nutzer, 16.11.2026), nur mit
    den Werten von damals und ohne die Wahl der Art (eine Kraft bleibt eine Kraft; Druck, Moment
    und Federlager bearbeitet die Liste).
    """

    betrag_N: float | None
    """Betrag einer Kraft in N; `None` bei Lager und geschütztem Bereich."""
    richtung: tuple[float, float, float] | None
    """Richtung einer Kraft (CAD); `None` bei Lager und geschütztem Bereich."""
    offset_mm: float
    """Offset der zugehörigen Zone; 0 heißt: keine Zone."""
    seite: str = "beidseitig"
    """Einer der Werte aus `SEITEN`; gilt nur bei einer ebenen Fläche."""
    offset_aenderbar: bool = True
    """`False`, wenn der Offset hier nicht änderbar ist (mehrere Zonen, unbekannte Form)."""


FENSTERTITEL = {
    "lager": ("Lager", "Lager bearbeiten"),
    "kraft": ("Kraft", "Kraft bearbeiten"),
    "geschuetzt": ("Geschützter Bereich", "Geschützten Bereich bearbeiten"),
}
"""Je Art der Fenstertitel beim Anlegen und beim Bearbeiten."""


class MarkierDialog(QtWidgets.QDialog):
    """Name, Betrag, Offset und Seite einer Markierung."""

    def __init__(
        self,
        art: str,
        vorschlag: str,
        fund=None,
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        anzahl: int = 1,
        vorbelegung: Vorbelegung | None = None,
    ) -> None:
        super().__init__(eltern)
        self.art = art
        self._einheiten = einheiten
        self.fund = fund
        self.anzahl = anzahl
        self._vor = vorbelegung
        # Ganze Titel statt "Art + bearbeiten": "geschuetzt".capitalize() verlor das ü, und auf
        # Englisch stand "Support edit" (Audit 3.2/3.4, 05.12.2026).
        titel, bearbeiten = FENSTERTITEL[art]
        self.setWindowTitle(uebersetze(bearbeiten if vorbelegung else titel))

        anordnung = QtWidgets.QVBoxLayout(self)
        # Bei mehreren Stellen gilt die Definition für alle; die Beschreibung einer einzelnen
        # Fläche stünde dort falsch.
        kopftext = (
            f"{anzahl} {uebersetze('Stellen gewählt: Die Definition gilt für alle zugleich.')}"
            if anzahl > 1
            else beschreibe(fund, einheiten)
        )
        self._kopf = QtWidgets.QLabel(kopftext)
        self._kopf.setWordWrap(True)
        self._kopf.setProperty("rolle", "hinweis")
        anordnung.addWidget(self._kopf)

        maske = QtWidgets.QFormLayout()
        self._maske = maske
        self._name = QtWidgets.QLineEdit(vorschlag)
        maske.addRow(uebersetze("Name"), self._name)

        # **Die Art der Last bzw. des Lagers.** Druck, Moment und Federlager gab es nur im Knopf
        # „Mehrfach“; ohne ihn bleiben sie als Art hier erreichbar. Ihre Zahlen stehen in eigenen
        # Feldern hier im Dialog; bis zum 20.12.2026 fragte erst nach OK ein Textfenster, und
        # der Dialog zeigte bis dahin nur ausgegraute Felder (vom Nutzer gesehen).
        self._unterart: QtWidgets.QComboBox | None = None
        arten = None if vorbelegung is not None else UNTERARTEN.get(art)
        if arten is not None and art == "kraft" and anzahl == 1 and isinstance(fund, Zylinderfund):
            arten = (*arten, TORSION)
        if arten is not None:
            self._unterart = QtWidgets.QComboBox()
            for anzeige, schluessel in arten:
                self._unterart.addItem(uebersetze(anzeige), schluessel)
            maske.addRow(uebersetze("Art"), self._unterart)

        self._betrag: EinheitenFeld | None = None
        if art == "kraft":
            self._betrag = EinheitenFeld(
                "kraft", einheiten.einheit("kraft"), KRAFT_AUFLOESUNG_N, -1e9, 1e9
            )
            self._betrag.setze_intern(
                BETRAG_VORSCHLAG_N
                if vorbelegung is None or vorbelegung.betrag_N is None
                else vorbelegung.betrag_N
            )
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
            start = (
                _vorschlagsrichtung(fund)
                if vorbelegung is None or vorbelegung.richtung is None
                else vorbelegung.richtung
            )
            for achse, wert in zip("xyz", start, strict=True):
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
            self._richtungszeile = zeile

        # **Die Zahlen der anderen Arten.** Sie stehen auf null: Was gilt, sagt der Nutzer; eine
        # Null lehnt `_annehmen` ab, wie vorher das Textfenster.
        self._druck: EinheitenFeld | None = None
        self._moment: QtWidgets.QWidget | None = None
        self._momentfelder: tuple[QtWidgets.QDoubleSpinBox, ...] = ()
        self._torsion: QtWidgets.QDoubleSpinBox | None = None
        self._feder: QtWidgets.QWidget | None = None
        self._federfelder: tuple[QtWidgets.QDoubleSpinBox, ...] = ()
        schluessel = {s for _a, s in arten} if arten is not None else set()
        if "druck" in schluessel:
            self._druck = EinheitenFeld(
                "spannung", einheiten.einheit("spannung"), DRUCK_AUFLOESUNG_MPA, -1e6, 1e6
            )
            self._druck.setze_intern(0.0)
            self._druck.setToolTip(
                uebersetze(
                    "Flächendruck statt Kraft; positiv drückt ins Bauteil. Er wirkt auf jede "
                    "gewählte Fläche."
                )
            )
            maske.addRow(uebersetze("Druck"), self._druck)
        if "moment" in schluessel:
            self._moment, self._momentfelder = _dreierzeile(" N·mm", -1e9, 1e9)
            self._moment.setToolTip(
                uebersetze(
                    "Moment Mx, My, Mz im CAD-Koordinatensystem, für alle gewählten Stellen "
                    "zusammen; Drehsinn nach der Rechte-Hand-Regel um die jeweilige Achse."
                )
            )
            maske.addRow(uebersetze("Moment"), self._moment)
        if "torsion" in schluessel:
            self._torsion = QtWidgets.QDoubleSpinBox()
            self._torsion.setRange(-1e9, 1e9)
            self._torsion.setDecimals(3)
            self._torsion.setSuffix(" N·mm")
            self._torsion.setToolTip(
                uebersetze(
                    "Moment um die Achse des Zylinders (Rechte-Hand-Regel um die Achsrichtung "
                    "der Auswahl); null heißt: keine Torsion."
                )
            )
            maske.addRow(uebersetze("Torsion"), self._torsion)
        if "feder" in schluessel:
            self._feder, self._federfelder = _dreierzeile(" N/mm", 0.0, 1e9)
            self._feder.setToolTip(
                uebersetze(
                    "Steifigkeit kx, ky, kz in N/mm für alle Stellen zusammen (CAD-Koordinaten); "
                    "null heißt: in der Richtung keine Feder."
                )
            )
            maske.addRow(uebersetze("Steifigkeit"), self._feder)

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
        if vorbelegung is not None:
            self._offset.setze_intern(vorbelegung.offset_mm)
            self._offset.setEnabled(vorbelegung.offset_aenderbar)
        else:
            self._offset.setze_intern(WANDSTAERKE_VORSCHLAG_MM if art == "geschuetzt" else 0.0)
        self._offset.setToolTip(
            uebersetze(
                "Wie weit die geschützte Zone über die Fläche hinausreicht. "
                "Material darin wird nicht optimiert."
            )
        )
        maske.addRow(uebersetze("Offset"), self._offset)

        # **Bei einer Senkung gilt der Offset radial** (Loft um beide Kreise, Entscheidung des
        # Nutzers, 26.11.2026). Senkrecht zur Fläche ist die Wand dünner; das steht hier, damit
        # man für eine bestimmte Wanddicke weiß, welchen Offset man braucht.
        self._wandhinweis: QtWidgets.QLabel | None = None
        if isinstance(fund, Kegelfund):
            self._wandhinweis = QtWidgets.QLabel()
            self._wandhinweis.setProperty("rolle", "hinweis")
            maske.addRow("", self._wandhinweis)
            self._offset.valueChanged.connect(self._zeige_wand)
            self._zeige_wand()

        # Eine Seite gibt es nur bei einer ebenen Flaeche: Der Offset um
        # eine Bohrung geht rundherum, da waere die Frage sinnlos.
        # **Symmetrisch ist die Voreinstellung** (Nutzer, 16.11.2026): Die Zone liegt auf beiden
        # Seiten der Fläche; wo kein Material ist, ist sie ohnehin leer. Wer nur eine Seite will,
        # nimmt den Haken heraus, und ein Knopf kehrt die Richtung um (erneutes Drücken: die
        # andere).
        self._symmetrisch: QtWidgets.QCheckBox | None = None
        self._richtung_knopf: QtWidgets.QPushButton | None = None
        self._nach_innen = True
        if isinstance(fund, Ebenenfund):
            self._symmetrisch = QtWidgets.QCheckBox(uebersetze("symmetrisch (beide Seiten)"))
            if vorbelegung is not None and vorbelegung.seite != SEITEN[0]:
                self._symmetrisch.setChecked(False)
                self._nach_innen = vorbelegung.seite == SEITEN[1]
            else:
                self._symmetrisch.setChecked(True)
            self._richtung_knopf = QtWidgets.QPushButton()
            self._richtung_knopf.setToolTip(
                uebersetze("Kehrt die Richtung um: ins Bauteil oder nach außen.")
            )
            self._richtung_knopf.clicked.connect(self._richtung_umkehren)
            self._symmetrisch.toggled.connect(self._zeige_richtung)
            maske.addRow(uebersetze("Seite"), self._symmetrisch)
            maske.addRow("", self._richtung_knopf)
            self._zeige_richtung()

        if self._unterart is not None:
            self._unterart.currentIndexChanged.connect(self._zeige_art)
        self._zeige_art()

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
        """Der Betrag einer Kraft in N; `None` bei jeder anderen Art."""
        if self._betrag is None or self.unterart() != "kraft":
            return None
        return self._betrag.intern()

    def druck_MPa(self) -> float | None:
        """Der Druck in MPa bei der Art „Druck“, sonst `None`."""
        if self._druck is None or self.unterart() != "druck":
            return None
        return self._druck.intern()

    def moment_Nmm(self):
        """Mx, My, Mz in N·mm (CAD) bei der Art „Moment“, sonst `None`."""
        import numpy as np

        if not self._momentfelder or self.unterart() != "moment":
            return None
        return np.array([f.value() for f in self._momentfelder], dtype=float)

    def torsion_Nmm(self) -> float | None:
        """Das Moment um die Zylinderachse in N·mm bei der Art „Torsion“, sonst `None`."""
        if self._torsion is None or self.unterart() != "torsion":
            return None
        return float(self._torsion.value())

    def steifigkeit_N_mm(self):
        """kx, ky, kz in N/mm beim Federlager, sonst `None`."""
        import numpy as np

        if not self._federfelder or self.unterart() != "feder":
            return None
        return np.array([f.value() for f in self._federfelder], dtype=float)

    def richtung(self):
        """Die Kraftrichtung als Einheitsvektor, oder None ohne Kraft.

        Raises:
            ValueError: wenn alle drei Zahlen null sind -- eine Kraft
                ohne Richtung verschiebt nichts.
        """
        import numpy as np

        if not getattr(self, "_richtung", None) or self.unterart() != "kraft":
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

    def _zeige_wand(self) -> None:
        """Die Wand senkrecht zur Senkung zum eingestellten Offset."""
        if self._wandhinweis is None or not isinstance(self.fund, Kegelfund):
            return
        wand = self.fund.wand_senkrecht_mm(self._offset.intern())
        text = eh.formatiere(wand, self._einheiten.einheit("laenge"), 0.01)
        self._wandhinweis.setText(f"{uebersetze('Wand senkrecht zur Senkung')}: {text}")

    def seite(self) -> str:
        """`beidseitig`, wenn symmetrisch; sonst die gewählte Richtung (Werte aus `SEITEN`)."""
        if self._symmetrisch is None or self._symmetrisch.isChecked():
            return SEITEN[0]
        return SEITEN[1] if self._nach_innen else SEITEN[2]

    def unterart(self) -> str:
        """Was angelegt wird: `kraft`, `druck`, `moment`; `lager`, `feder`; sonst die Art selbst."""
        if self._unterart is None:
            return self.art
        return str(self._unterart.currentData())

    def _richtung_umkehren(self) -> None:
        self._nach_innen = not self._nach_innen
        self._zeige_richtung()

    def _zeige_richtung(self) -> None:
        if self._richtung_knopf is None or self._symmetrisch is None:
            return
        self._richtung_knopf.setText(uebersetze(SEITEN[1] if self._nach_innen else SEITEN[2]))
        self._richtung_knopf.setEnabled(not self._symmetrisch.isChecked())

    def _zeige_art(self) -> None:
        """Nur die Felder der gewählten Art; die übrigen sind ausgeblendet, nicht ausgegraut."""
        art = self.unterart()
        zeilen = (
            (self._betrag, "kraft"),
            (getattr(self, "_richtungszeile", None), "kraft"),
            (self._druck, "druck"),
            (self._moment, "moment"),
            (self._torsion, "torsion"),
            (self._feder, "feder"),
        )
        for feld, zu in zeilen:
            if feld is not None:
                self._maske.setRowVisible(feld, art == zu)
        self.adjustSize()

    def _annehmen(self) -> None:
        """Ein Name gehört dazu -- er steht später in der Datei."""
        if not self.name():
            QtWidgets.QMessageBox.warning(
                self,
                uebersetze("Markieren"),
                uebersetze("Die Markierung braucht einen Namen."),
            )
            return
        try:
            self.richtung()
        except ValueError as fehler:
            # Hier prüfen, nicht erst im Fenster: Dort gingen alle Eingaben verloren (Audit B22).
            QtWidgets.QMessageBox.warning(self, uebersetze("Markieren"), uebersetze(str(fehler)))
            return
        fehler = self._fehlende_zahl()
        if fehler is not None:
            QtWidgets.QMessageBox.warning(self, uebersetze("Markieren"), uebersetze(fehler))
            return
        self.accept()

    def _fehlende_zahl(self) -> str | None:
        """Eine Last oder Feder, die nichts bewirkt, wird gemeldet statt angelegt."""
        art = self.unterart()
        if art == "druck" and self.druck_MPa() == 0.0:
            return "Der Druck muss von null verschieden sein."
        if art == "torsion" and self.torsion_Nmm() == 0.0:
            return "Die Torsion muss von null verschieden sein."
        werte = self.moment_Nmm() if art == "moment" else self.steifigkeit_N_mm()
        if art in ("moment", "feder") and not any(w != 0.0 for w in werte):
            return "Mindestens ein Wert muss von null verschieden sein."
        return None


def _dreierzeile(
    einheit: str, unten: float, oben: float
) -> tuple[QtWidgets.QWidget, tuple[QtWidgets.QDoubleSpinBox, ...]]:
    """Drei Zahlenfelder x, y, z nebeneinander, alle auf null."""
    zeile = QtWidgets.QWidget()
    nebeneinander = QtWidgets.QHBoxLayout(zeile)
    nebeneinander.setContentsMargins(0, 0, 0, 0)
    felder = []
    for achse in "xyz":
        feld = QtWidgets.QDoubleSpinBox()
        feld.setRange(unten, oben)
        feld.setDecimals(3)
        feld.setPrefix(f"{achse} ")
        feld.setSuffix(einheit)
        # Der weite Zahlenbereich soll das Fenster nicht verbreitern (sonst über 1000 px): Die drei
        # Felder teilen sich die Breite der übrigen Zeilen.
        feld.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
        feld.setMinimumWidth(MINDESTBREITE_DREIERFELD_PX)
        felder.append(feld)
        nebeneinander.addWidget(feld)
    return zeile, tuple(felder)
