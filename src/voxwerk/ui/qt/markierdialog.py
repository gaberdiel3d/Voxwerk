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

**Er steht neben dem Bild, nicht davor** (Nutzer, 21.12.2026): Solange er offen ist, zeigt das Bild
die Markierung schon, und an Ringen dreht man Offset-Bereich und Kraft. Das macht
`ui/qt/markierbild.py`; der Dialog meldet jede Eingabe (`vorschau`) und nimmt Gezogenes an
(`setze_gezogenes`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from PySide6 import QtCore, QtWidgets

from voxwerk.ui import drehgriff as dg
from voxwerk.ui import einheiten as eh
from voxwerk.ui.bereiche import ENDNAMEN
from voxwerk.ui.flaechen import Ebenenfund, Flaechenstueckfund, Kegelfund, Zylinderfund
from voxwerk.ui.klick import SEITEN
from voxwerk.ui.qt.bausteine import Klappbereich, Umbruchtext
from voxwerk.ui.qt.drehfelder import Drehfelder
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.qt.flaechenwahl import Flaechenwahl
from voxwerk.ui.qt.grenzfelder import Grenzfelder
from voxwerk.ui.qt.lagerwahl import Lagerwahl
from voxwerk.ui.sprache import uebersetze
from voxwerk.ui.zahlen import zahl

UNTERARTEN: dict[str, dict[str, str]] = {
    "kraft": {
        "kraft": "Kraft",
        "druck": "Druck",
        "moment": "Moment",
        "torsion": "Torsion",
        "punktmasse": "Punktmasse",
    },
    "lager": {"lager": "Lager", "feder": "Federlager"},
}
"""Was sich aus einer Markierung der Art anlegen lässt: Schlüssel und Anzeige. Welche es wird, sagt
der Knopf der Leiste (Nutzer, 21.12.2026); bis dahin stand die Wahl als Feld „Art“ im Dialog."""

KRAFT_AUFLOESUNG_N = 0.01
"""Eingabegenauigkeit der Kraft in N (zwei Nachkommastellen, wie bisher)."""

MOMENT_AUFLOESUNG_NMM = 0.001
"""Eingabegenauigkeit von Moment und Torsion in N·mm."""

DRUCK_AUFLOESUNG_MPA = 0.001
"""Eingabegenauigkeit des Drucks in MPa, wie in der Lastenliste (`lastendialog.py`)."""

MASSE_AUFLOESUNG_G = 0.001
"""Eingabegenauigkeit einer Punktmasse in g."""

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
    if fund is None:
        return uebersetze("Keine Fläche erkannt -- markiert wird eine Ebene durch den Treffer.")
    return f"{uebersetze('Gefunden')}: {benenne(fund, einheiten)}"


def benenne(fund, einheiten: eh.Einheitenwahl = eh.METRISCH) -> str:
    """Eine Fläche mit ihren Maßen, für die Liste der gewählten Flächen."""

    def laenge(mm: float, aufloesung_mm: float) -> str:
        return eh.formatiere(mm, einheiten.einheit("laenge"), aufloesung_mm)

    if isinstance(fund, Zylinderfund):
        was = uebersetze("Loch") if fund.loch else uebersetze("Zapfen")
        return (
            f"{was}, {uebersetze('Radius')} "
            f"{laenge(fund.radius_mm, 0.001)}, {uebersetze('Länge')} {laenge(fund.laenge_mm, 0.01)}"
        )
    if isinstance(fund, Kegelfund):
        return (
            f"{uebersetze('Senkung')} "
            f"{2.0 * fund.halbwinkel_grad:.0f}°, {uebersetze('Radius')} "
            f"{laenge(fund.radius_anfang_mm, 0.001)} {uebersetze('bis')} "
            f"{laenge(fund.radius_ende_mm, 0.001)}, {uebersetze('Länge')} "
            f"{laenge(fund.laenge_mm, 0.01)}"
        )
    if isinstance(fund, Flaechenstueckfund):
        e = einheiten.einheit("laenge")
        flaeche = f"{zahl(fund.flaeche_mm2 / e.faktor**2, 1)} {e.name}²"
        return (
            f"{uebersetze('gewölbte Fläche')} {flaeche}, "
            f"{uebersetze('Stich')} {laenge(fund.stich_mm, 0.01)}"
        )
    if isinstance(fund, Ebenenfund):
        kanten = 2.0 * fund.halbe_kanten_mm
        return f"{uebersetze('ebene Fläche')} {laenge(kanten[0], 0.01)} x {laenge(kanten[1], 0.01)}"
    return uebersetze("Fläche")


def _vorschlagsrichtung(fund, nach_cad=None) -> tuple[float, float, float]:
    """Ein Vorschlag für die Kraftrichtung, aus der angeklickten Fläche.

    Bei einer ebenen Fläche die **Gegennormale**: Die Last drückt in das
    Bauteil hinein, und das ist der häufige Fall. Bei einer Bohrung gibt
    die Geometrie nichts her -- dort steht nach unten, und der Nutzer
    sagt, was gilt.

    Der Fund steht im Bild, also im Druckkoordinatensystem; `nach_cad` dreht die Richtung ins CAD
    zurück. Ohne das stand bei gekippter Bauteillage eine falsche Richtung im Feld (21.12.2026).
    """
    normale = getattr(fund, "normale", None)
    if normale is None:
        return (0.0, 0.0, -1.0)
    n = np.asarray(normale, dtype=float)
    laenge = float(np.linalg.norm(n))
    if laenge < 1e-12:
        return (0.0, 0.0, -1.0)
    hinein = -n / laenge
    if nach_cad is not None:
        hinein = np.asarray(nach_cad(hinein), dtype=float)
    x, y, z = np.round(hinein, 12) + 0.0
    return (float(x), float(y), float(z))


TIPP_STARR = (
    "Für ein steifes Teil wie einen Motor, das an allen gewählten Flächen festgeschraubt ist: Es "
    "hält sie zusammen, keine kann für sich allein schwingen. Gilt nur für die "
    "Resonanzfrequenzen; Optimierung, Festigkeit und Verformung ändern sich nicht. Hängt eine "
    "Bohrung nur an einer dünnen Strebe, bleibt diese Strebe dünn."
)


@dataclass(frozen=True)
class Vorbelegung:
    """Was beim **Bearbeiten** schon feststeht: die gespeicherten Werte einer Definition.

    Mit einer Vorbelegung geht derselbe Dialog auf wie beim Anlegen (Nutzer, 16.11.2026), nur mit
    den Werten von damals. Dasselbe trägt die Eingaben weiter, wenn sich beim Anlegen oder
    Bearbeiten die Flächen ändern (`MarkierDialog.stand`).
    """

    betrag_N: float | None
    """Betrag einer Kraft in N; `None` bei Lager und geschütztem Bereich."""
    richtung: tuple[float, float, float] | None
    """Richtung einer Kraft (CAD); `None` bei Lager und geschütztem Bereich, und wenn eine Kraft
    der angeklickten Fläche folgen soll."""
    offset_mm: float
    """Offset der zugehörigen Zone; 0 heißt: keine Zone."""
    seite: str = "beidseitig"
    """Einer der Werte aus `SEITEN`; gilt nur bei einer ebenen Fläche."""
    kraftwinkel: tuple | None = None
    """Bezug und Ringwinkel vom letzten Mal in dieser Sitzung; sie gelten, wenn sie noch zur
    Richtung passen, sonst werden die Winkel aus der Richtung bestimmt."""
    werte: tuple[float, ...] = ()
    """Druck in MPa oder Torsion in N·mm (eine Zahl), Moment in N·mm oder Steifigkeit in N/mm
    (drei Zahlen), bei einer Kraft ihr zusätzliches Moment (leer: keines); Punktmasse: Masse in g
    und Schwerpunkt in mm (vier Zahlen)."""
    verbindet_starr: bool = False
    """Nur bei einer Punktmasse: Sie hält ihre Flächen starr zusammen."""
    richtungen: tuple[str, ...] = ("x", "y", "z")
    """Nur bei einem Lager: die gesperrten Richtungen."""
    gegenanteil: float | None = None
    """Nur bei einer Last: ihre Größe in Gegenrichtung als Anteil; `None`: nur eine Richtung."""
    zusatz: dict[str, Any] = field(default_factory=dict)
    """Nur bei einer Last: ihre eigenen Grenzen (`grenzfelder.Grenzfelder.werte`) und ihr
    Drehbereich, unter den Feldnamen von `KraftAngabe`."""
    verlaengerung: tuple[float, float] = (0.0, 0.0)
    """Um wie viel mm der Bereich an beiden Enden länger ist als seine Flächen."""
    offset_aenderbar: bool = True
    """`False`, wenn der Offset hier nicht änderbar ist (verschiedene Zonen, unbekannte Form)."""
    neu: bool = False
    """Es wird noch angelegt; die Werte sind die Eingaben vor dem Ändern der Flächen."""
    drehungen: dict[int, float] = field(default_factory=dict)
    """Schon gedrehte Bereiche je Fläche, in Grad."""


@dataclass(frozen=True)
class Rahmen:
    """Was der Dialog vom Fenster über die Stellen und die Aufgabe wissen muss."""

    lastfall: int = 1
    """Der Lastfall, der zuerst im Feld steht."""
    lastfaelle: int = 0
    """Der höchste Lastfall der übrigen Lasten (0: keine); wählbar ist auch der nächste. Weiter
    nicht, denn die Nummern müssen fortlaufend sein."""
    nur_bohrungen: bool = False
    """Alle Stellen sind Bohrungen oder Wellen: Ein Lager kann auch radial und axial sperren."""
    gleitachse: str | None = None
    """Die CAD-Achse quer zu den Flächen, wenn ein Lager darauf gleiten kann (`lagerung`)."""
    laengsachse: str | None = None
    """Die CAD-Achse, längs der sich der geschützte Bereich verlängern lässt; `None`: gar nicht."""
    druckkraft_N_je_MPa: float | None = None
    """Die Gesamtkraft von 1 MPa auf den gewählten Flächen."""
    flaechenmitte_mm: np.ndarray | None = None
    """Punktmasse: die Mitte der gewählten Flächen (CAD), zugleich der erste Schwerpunkt."""
    normale: np.ndarray | None = None
    """Punktmasse: nach außen (CAD), wenn alle Stellen eben und gleich gerichtet sind."""
    flaechen: tuple[str, ...] = ()
    """Die gewählten Flächen für das Auswahlfeld; leer: kein Auswahlfeld."""
    flaechen_aenderbar: bool = True
    waehlt: bool = True
    """Ob das Auswahlfeld gleich auf Klicks im Bild wartet."""


FENSTERTITEL = {
    "lager": ("Lager", "Lager bearbeiten"),
    "feder": ("Federlager", "Federlager bearbeiten"),
    "kraft": ("Kraft", "Kraft bearbeiten"),
    "druck": ("Druck", "Druck bearbeiten"),
    "moment": ("Moment", "Moment bearbeiten"),
    "torsion": ("Torsion", "Torsion bearbeiten"),
    "punktmasse": ("Punktmasse", "Punktmasse bearbeiten"),
    "geschuetzt": ("Geschützter Bereich", "Geschützten Bereich bearbeiten"),
}
"""Je Unterart der Fenstertitel beim Anlegen und beim Bearbeiten."""

TIPP_RINGE = (
    "Zeigt Ringe um den Pfeil im Bild; daran ziehen dreht die Kraft, Fx, Fy und Fz laufen mit. "
    "Der Ring des geschützten Bereichs ist so lange weg."
)


class MarkierDialog(QtWidgets.QDialog):
    """Name, Betrag, Offset und Seite einer Markierung."""

    flaeche_entfernt = QtCore.Signal(int)
    """Das ✕ an dieser Stelle der Flächenliste."""

    def __init__(
        self,
        art: str,
        vorschlag: str,
        fund=None,
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        anzahl: int = 1,
        vorbelegung: Vorbelegung | None = None,
        nach_cad: Callable[[np.ndarray], np.ndarray] | None = None,
        unterart: str | None = None,
        rahmen: Rahmen | None = None,
    ) -> None:
        super().__init__(eltern)
        self.art = art
        self._einheiten = einheiten
        self._nach_cad = nach_cad
        self._unterart = art if unterart is None else unterart
        self.vorschau: Callable[[], None] | None = None
        """Wird bei jeder Eingabe gerufen, solange der Dialog neben dem Bild steht."""
        self.lege_hin: Callable[[], None] | None = None
        """Rückt den Dialog an seinen Platz, bevor er zu sehen ist."""
        self._aussen = QtWidgets.QVBoxLayout(self)
        self._aussen.setContentsMargins(0, 0, 0, 0)
        self._inhalt: QtWidgets.QWidget | None = None
        self._baue(vorschlag, fund, anzahl, vorbelegung, Rahmen() if rahmen is None else rahmen)

    def baue_neu(
        self, name: str, fund, anzahl: int, vorbelegung: Vorbelegung, rahmen: Rahmen
    ) -> None:
        """Andere Flächen: Der Inhalt wechselt, das Fenster bleibt stehen (Nutzer, 01.01.2027).

        Welche Felder es gibt, hängt an den Flächen. Bis dahin ging das Fenster dafür zu und neu
        auf; das flackerte mitten auf dem Bildschirm.
        """
        offen = [b.ist_offen() for b in self._bereiche]
        self.setUpdatesEnabled(False)
        try:
            self._baue(name, fund, anzahl, vorbelegung, rahmen)
            for bereich, war_offen in zip(self._bereiche, offen, strict=True):
                bereich.klappe(war_offen)
            self._aussen.activate()
            self.adjustSize()
        finally:
            self.setUpdatesEnabled(True)
        self._melde()

    def _baue(
        self, vorschlag: str, fund, anzahl: int, vorbelegung: Vorbelegung | None, rahmen: Rahmen
    ) -> None:
        """Alle Felder in einen neuen Behälter; der bisherige verschwindet."""
        art, einheiten, nach_cad = self.art, self._einheiten, self._nach_cad
        alt, self._inhalt = self._inhalt, QtWidgets.QWidget(self)
        if alt is not None:
            self._aussen.removeWidget(alt)
            alt.hide()
            alt.deleteLater()
        self._im_bau = True
        self.fund = fund
        self.anzahl = anzahl
        self._vor = vorbelegung
        self._drehungen = {} if vorbelegung is None else dict(vorbelegung.drehungen)
        self._komponenten: list[EinheitenFeld] = []
        self._ringknopf: QtWidgets.QPushButton | None = None
        self._bezug: np.ndarray | None = None
        """Die Richtung bei Ringwinkeln null (CAD): hinein in die Fläche."""
        self._kraftwinkel: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._richtung: np.ndarray | None = None
        """Einheitsvektor der Kraft (CAD), ungerundet; die Felder zeigen nur ihre Stellen."""
        # Ganze Titel statt "Art + bearbeiten": "geschuetzt".capitalize() verlor das ü, und auf
        # Englisch stand "Support edit" (Audit 3.2/3.4, 05.12.2026).
        werte = () if vorbelegung is None else vorbelegung.werte
        titel, bearbeiten = FENSTERTITEL[self._unterart]
        neu = vorbelegung is None or vorbelegung.neu
        self.setWindowTitle(uebersetze(titel if neu else bearbeiten))

        anordnung = QtWidgets.QVBoxLayout(self._inhalt)
        # Bei mehreren Stellen gilt die Definition für alle; die Beschreibung einer einzelnen
        # Fläche stünde dort falsch.
        mehrere = (
            uebersetze("Stellen gewählt: Die Masse verteilt sich auf alle zusammen.")
            if self._unterart == "punktmasse"
            else uebersetze("Stellen gewählt: Die Definition gilt für alle zugleich.")
        )
        kopftext = f"{anzahl} {mehrere}" if anzahl > 1 else beschreibe(fund, einheiten)
        self._kopf = QtWidgets.QLabel(kopftext)
        self._kopf.setWordWrap(True)
        self._kopf.setProperty("rolle", "hinweis")
        # Bei einer einzelnen Fläche steht dasselbe schon im Auswahlfeld.
        self._kopf.setVisible(anzahl > 1 or not rahmen.flaechen)
        anordnung.addWidget(self._kopf)

        # **Vier Bereiche statt einer langen Liste** (Nutzer, 31.12.2026): die Last selbst, ob sie
        # sich bewegt, der geschützte Bereich, die erlaubte Verformung.
        oben = QtWidgets.QFormLayout()
        self.flaechen: Flaechenwahl | None = None
        if rahmen.flaechen:
            self.flaechen = Flaechenwahl(
                rahmen.flaechen,
                wartet=rahmen.waehlt,
                aenderbar=rahmen.flaechen_aenderbar,
                eine=self._unterart == "torsion",
            )
            self.flaechen.umgestellt.connect(self._groesse_anpassen)
            self.flaechen.entfernt.connect(self.flaeche_entfernt)
            beschriftung = "Bohrung" if self._unterart == "torsion" else "Flächen"
            oben.addRow(uebersetze(beschriftung), self.flaechen)
        self._name = QtWidgets.QLineEdit(vorschlag)
        oben.addRow(uebersetze("Name"), self._name)
        anordnung.addLayout(oben)
        self._bereiche: list[Klappbereich] = []
        self._bewegung: Klappbereich | None = None
        self._grenzbereich: Klappbereich | None = None
        maske = oben if art == "geschuetzt" else self._neuer_bereich(titel).innen

        self._betrag: EinheitenFeld | None = None
        if self._unterart == "kraft":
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

            # **Die Kraft steht als Fx, Fy, Fz da** (Nutzer, 21.12.2026: wie in anderen
            # Programmen), gekoppelt mit dem Betrag: Der Betrag skaliert die drei, die drei geben
            # Betrag und Richtung. Beim Anlegen steht ein Vorschlag darin, den man sieht: bei einer
            # ebenen Fläche hinein; eine Bohrung hat keine Richtung, dort nach unten.
            self._bezug = np.asarray(_vorschlagsrichtung(fund, nach_cad), dtype=float)
            self._bezug /= float(np.linalg.norm(self._bezug))
            self._richtung = self._bezug.copy()
            if vorbelegung is not None and vorbelegung.richtung is not None:
                start = np.asarray(vorbelegung.richtung, dtype=float)
                self._richtung = start / float(np.linalg.norm(start))
                gemerkt = vorbelegung.kraftwinkel
                if gemerkt is not None and np.allclose(
                    dg.kraftrichtung(*gemerkt), self._richtung, atol=1e-6
                ):
                    self._bezug, self._kraftwinkel = np.asarray(gemerkt[0], dtype=float), gemerkt[1]
                else:
                    self._kraftwinkel = dg.kraftwinkel(self._bezug, self._richtung)
            for k, achse in enumerate("xyz"):
                feld = EinheitenFeld(
                    "kraft", einheiten.einheit("kraft"), KRAFT_AUFLOESUNG_N, -1e9, 1e9
                )
                feld.setToolTip(
                    uebersetze(
                        "Anteil der Kraft in dieser Richtung, im CAD-Koordinatensystem. Der "
                        "Betrag oben rechnet sich daraus; änderst du ihn, bleibt die Richtung."
                    )
                )
                self._komponenten.append(feld)
                maske.addRow(f"F{achse}", feld)
                feld.valueChanged.connect(lambda _wert, k=k: self._komponente_getippt(k))
            self._zeige_komponenten()
            self._ringknopf = QtWidgets.QPushButton(uebersetze("Kraft im Bild drehen"))
            self._ringknopf.setCheckable(True)
            self._ringknopf.setAutoDefault(False)
            self._ringknopf.setToolTip(uebersetze(TIPP_RINGE))
            maske.addRow("", self._ringknopf)

        # **Die Zahlen der anderen Arten.** Beim Anlegen stehen sie auf null: Was gilt, sagt der
        # Nutzer; eine Null lehnt `_annehmen` ab.
        self._druck: EinheitenFeld | None = None
        self._druckkraft: QtWidgets.QLabel | None = None
        self._je_MPa = rahmen.druckkraft_N_je_MPa
        self._momentfelder: list[EinheitenFeld] = []
        self._torsion: EinheitenFeld | None = None
        self._federfelder: list[QtWidgets.QDoubleSpinBox] = []
        self._masse: EinheitenFeld | None = None
        self._starr: QtWidgets.QCheckBox | None = None
        self._schwerpunkt: list[EinheitenFeld] = []
        self._abstand: EinheitenFeld | None = None
        self._rahmen = rahmen
        self._lagerwahl: Lagerwahl | None = None
        self._gegen: QtWidgets.QToolButton | None = None
        self._gegenwert: EinheitenFeld | None = None
        self._gegenprozent: QtWidgets.QDoubleSpinBox | None = None
        self._gegenanteil = 1.0
        self._drehfelder: Drehfelder | None = None
        """Größe in Gegenrichtung als Anteil, ungerundet; die Felder zeigen nur ihre Stellen."""
        if self._unterart == "druck":
            self._druck = EinheitenFeld(
                "spannung", einheiten.einheit("spannung"), DRUCK_AUFLOESUNG_MPA, -1e6, 1e6
            )
            self._druck.setze_intern(werte[0] if werte else 0.0)
            self._druck.setToolTip(
                uebersetze(
                    "Flächendruck statt Kraft; positiv drückt ins Bauteil. Er wirkt auf jede "
                    "gewählte Fläche."
                )
            )
            maske.addRow(uebersetze("Druck"), self._druck)
            if self._je_MPa is not None:
                # Zur Kontrolle: Druck mal Fläche verschätzt man leicht um eine Zehnerpotenz.
                self._druckkraft = QtWidgets.QLabel()
                maske.addRow(uebersetze("ergibt zusammen"), self._druckkraft)
                self._druck.valueChanged.connect(self._zeige_druckkraft)
                self._zeige_druckkraft()
        if self._unterart == "moment" or (self._unterart == "kraft" and werte):
            for k, achse in enumerate("xyz"):
                feld = self._momentfeld(werte[k] if werte else 0.0)
                feld.setToolTip(
                    uebersetze(
                        "Moment um diese Achse im CAD-Koordinatensystem, für alle gewählten "
                        "Stellen zusammen. Der Drehpfeil im Bild zeigt den Drehsinn."
                    )
                )
                self._momentfelder.append(feld)
                maske.addRow(f"M{achse}", feld)
        if self._unterart == "torsion":
            self._torsion = self._momentfeld(werte[0] if werte else 0.0)
            self._torsion.setToolTip(
                uebersetze(
                    "Moment um die Achse der Bohrung oder Welle. Der Drehpfeil im Bild zeigt den "
                    "Drehsinn; ein Minus kehrt ihn um."
                )
            )
            maske.addRow(uebersetze("Torsion"), self._torsion)
        if self._unterart == "punktmasse":
            self._baue_punktmasse(maske, werte)
        if self._unterart == "feder":
            for k, achse in enumerate("xyz"):
                kasten = QtWidgets.QDoubleSpinBox()
                kasten.setRange(0.0, 1e9)
                kasten.setDecimals(3)
                kasten.setSuffix(" N/mm")
                kasten.setKeyboardTracking(False)
                kasten.setValue(werte[k] if werte else 0.0)
                kasten.setToolTip(
                    uebersetze(
                        "Steifigkeit in dieser Richtung (CAD), für alle Stellen zusammen: so viel "
                        "Kraft je mm Weg. Null heißt: in der Richtung frei beweglich."
                    )
                )
                self._federfelder.append(kasten)
                maske.addRow(f"k{achse}", kasten)
        if self._unterart == "lager":
            self._lagerwahl = Lagerwahl()
            gesperrt = ("x", "y", "z") if vorbelegung is None else vorbelegung.richtungen
            self._lagerwahl.setze(gesperrt, rahmen.nur_bohrungen, rahmen.gleitachse)
            self._lagerwahl.umgestellt.connect(self._groesse_anpassen)
            maske.addRow(uebersetze("Lagerung"), self._lagerwahl)

        # **Der Lastfall** (Nutzer, 21.12.2026: wechselnde Kräfte): Er war nur in der Liste und in
        # der Projektübersicht zu ändern.
        self._lastfall: QtWidgets.QSpinBox | None = None
        if art == "kraft" and self._unterart != "punktmasse":  # sie wirkt in jedem Lastfall
            self._lastfall = QtWidgets.QSpinBox()
            self._lastfall.setRange(1, max(rahmen.lastfaelle + 1, rahmen.lastfall))
            self._lastfall.setValue(rahmen.lastfall)
            self._lastfall.setToolTip(
                uebersetze(
                    "Lasten mit derselben Nummer wirken gleichzeitig. Eine andere Nummer ist ein "
                    "eigener Fall, zum Beispiel eine Kraft von der Seite; das Bauteil muss "
                    "jeden Fall für sich aushalten."
                )
            )
            maske.addRow(uebersetze("Lastfall"), self._lastfall)
            hinweis = QtWidgets.QLabel(
                uebersetze("Gleiche Nummer: wirkt gleichzeitig. Andere Nummer: wirkt allein.")
            )
            hinweis.setWordWrap(True)
            hinweis.setProperty("rolle", "hinweis")
            maske.addRow("", hinweis)
            self._baue_bewegung()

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
            gesperrt = not vorbelegung.offset_aenderbar
        else:
            self._offset.setze_intern(WANDSTAERKE_VORSCHLAG_MM if art == "geschuetzt" else 0.0)
            gesperrt = False
        if art != "geschuetzt":
            maske = self._neuer_bereich("Geschützter Bereich").innen
            hinweis = Umbruchtext(
                uebersetze("Material, das immer stehen bleibt. 0 heißt: kein eigener Bereich.")
            )
            hinweis.setProperty("rolle", "hinweis")
            maske.addRow(hinweis)
        self._bereichsmaske = maske
        self._offset.setToolTip(
            uebersetze(
                "Wie weit die geschützte Zone über die Fläche hinausreicht. "
                "Material darin wird nicht optimiert."
            )
            if not gesperrt
            else uebersetze(
                "Hier nicht änderbar: Die Schutzbereiche sind verschieden groß oder passen zu "
                "keiner Fläche. Klicke sie in der Projektübersicht einzeln an."
            )
        )
        # An einer Bohrung ist der Offset die Wand um das Loch.
        loch = isinstance(fund, Zylinderfund) and fund.loch
        maske.addRow(uebersetze("Wandstärke" if loch else "Offset"), self._offset)
        self._baue_verlaengerung(maske, rahmen.laengsachse, vorbelegung)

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

        # **Die Drehung um die Dicke**, nur bei genau einem Bereich auf einer ebenen Fläche; bei
        # mehreren hat jeder seinen Ring im Bild. Sichtbar macht das Feld `zeige_griffe`.
        self._drehung = QtWidgets.QDoubleSpinBox()
        self._drehung.setRange(-90.0, 90.0)
        self._drehung.setDecimals(1)
        self._drehung.setSingleStep(1.0)
        self._drehung.setSuffix(" °")
        self._drehung.setToolTip(
            uebersetze(
                "Drehung des Quaders um seine Dickenrichtung, gemessen von der "
                "CAD-x-Achse (steht die Dicke in x: von der y-Achse). 0 stellt ihn "
                "gerade; Mitte, Kanten und Dicke bleiben."
            )
        )
        maske.addRow(uebersetze("Bereich drehen"), self._drehung)
        maske.setRowVisible(self._drehung, False)

        self._grenzfelder: Grenzfelder | None = None
        if art == "kraft":
            zusatz = {} if vorbelegung is None else vorbelegung.zusatz
            self._grenzbereich = self._neuer_bereich(
                "Erlaubte Verformung",
                offen=any(
                    zusatz.get(n) is not None for n in ("verschiebung_mm", "verdrehung_grad")
                ),
                zusammenfassung=lambda: (
                    "" if self._grenzfelder is None else self._grenzfelder.zusammenfassung()
                ),
            )
            self._grenzfelder = Grenzfelder(
                self._grenzbereich.innen,
                einheiten,
                zusatz,
                mit_kraftrichtung=self._unterart in ("kraft", "druck", "punktmasse"),
                eltern=self,
            )
            self._grenzfelder.umgestellt.connect(self._groesse_anpassen)
            self._grenzbereich.aktualisiere()

        for bereich in self._bereiche:
            anordnung.addWidget(bereich)
        self._richte_beschriftungen_aus([oben, *(b.innen for b in self._bereiche)])

        self._griffhinweis = QtWidgets.QLabel()
        self._griffhinweis.setWordWrap(True)
        self._griffhinweis.setProperty("rolle", "hinweis")
        self._griffhinweis.setVisible(False)
        anordnung.addWidget(self._griffhinweis)
        self._verbinde_vorschau()

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        # Ausdrücklich: In einem schon offenen Fenster (`baue_neu`) setzt Qt das nicht selbst.
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setDefault(True)
        knoepfe.accepted.connect(self._annehmen)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)
        self._aussen.addWidget(self._inhalt)
        self._inhalt.show()
        self._im_bau = False

    def _neuer_bereich(self, titel: str, *, offen: bool = True, zusammenfassung=None):
        """Ein aufklappbarer Bereich; das Fenster passt sich beim Klappen an."""
        bereich = Klappbereich(titel, zusammenfassung, offen, betont=True)
        bereich.umgeklappt.connect(self._groesse_anpassen)
        self._bereiche.append(bereich)
        return bereich

    @staticmethod
    def _richte_beschriftungen_aus(masken: list[QtWidgets.QFormLayout]) -> None:
        """Gleiche Breite für die Beschriftungen aller Bereiche; so stehen die Felder in einer
        Spalte. Der oberste Teil hat keinen Einzug und gleicht ihn aus."""
        rolle = QtWidgets.QFormLayout.ItemRole.LabelRole
        spalten = [
            [
                teil.widget()
                for i in range(maske.rowCount())
                if (teil := maske.itemAt(i, rolle)) is not None and teil.widget() is not None
            ]
            for maske in masken
        ]
        breite = max((w.sizeHint().width() for s in spalten for w in s), default=0)
        for maske, spalte in zip(masken, spalten, strict=True):
            einzug = masken[-1].contentsMargins().left() - maske.contentsMargins().left()
            for beschriftung in spalte:
                beschriftung.setMinimumWidth(breite + einzug)

    # ----------------------------------------------------------------- #
    # Was der Dialog hergibt
    # ----------------------------------------------------------------- #

    def name(self) -> str:
        return self._name.text().strip()

    def betrag_N(self) -> float | None:
        """Der Betrag einer Kraft in N; `None` bei jeder anderen Art."""
        if self._betrag is None:
            return None
        return self._betrag.intern()

    def druck_MPa(self) -> float | None:
        """Der Druck in MPa bei der Art „Druck“, sonst `None`."""
        if self._druck is None:
            return None
        return self._druck.intern()

    def moment_Nmm(self):
        """Mx, My, Mz in N·mm (CAD) bei „Moment“ und einer Kraft mit Moment, sonst `None`."""
        if not self._momentfelder:
            return None
        return np.array([f.intern() for f in self._momentfelder], dtype=float)

    def torsion_Nmm(self) -> float | None:
        """Das Moment um die Zylinderachse in N·mm bei der Art „Torsion“, sonst `None`."""
        if self._torsion is None:
            return None
        return self._torsion.intern()

    def punktmasse(self) -> tuple[float, np.ndarray] | None:
        """Masse in g und Schwerpunkt in mm (CAD) bei der Art „Punktmasse“, sonst `None`."""
        if self._masse is None:
            return None
        punkt = np.array([f.intern() for f in self._schwerpunkt], dtype=float)
        return round(self._masse.intern() / eh.GRAMM_IN_T, 9), punkt

    def verbindet_starr(self) -> bool:
        """Ob die Punktmasse ihre Flächen starr verbindet (nur Art „Punktmasse“)."""
        return self._starr is not None and self._starr.isChecked()

    def zusatzfelder(self) -> dict[str, Any]:
        """Eigene Grenzen und Drehbereich einer Last als Felder von `KraftAngabe`, sonst leer.

        Unbrauchbare Winkel (nur während des Tippens; OK verlangt gültige) heißen: kein Drehbereich.
        """
        felder = {} if self._grenzfelder is None else self._grenzfelder.werte()
        if self._drehfelder is not None:
            ungueltig = self._drehfelder.fehler() is not None
            felder["drehbereich"] = None if ungueltig else self._drehfelder.wert()
        return felder

    def waehlt_flaechen(self) -> bool:
        """Ob ein Klick im Bild eine Fläche wählt."""
        return self.flaechen is not None and self.flaechen.wartet()

    def stand(self, nur_ebene_flaechen: bool = False) -> Vorbelegung:
        """Alle Eingaben, um das Fenster mit anderen Flächen neu zu öffnen.

        Args:
            nur_ebene_flaechen: Die neuen Flächen sind eben. Beim Anlegen folgt eine noch nicht
                gedrehte Kraft dann der ersten von ihnen; sonst bleibt die Richtung, wie sie steht.
        """
        vor = Vorbelegung(None, None, 0.0, neu=True) if self._vor is None else self._vor
        werte: tuple[float, ...] = ()
        if self._druck is not None:
            werte = (self._druck.intern(),)
        elif self._torsion is not None:
            werte = (self._torsion.intern(),)
        elif self._masse is not None:
            masse, punkt = self.punktmasse()
            werte = (masse, *(float(x) for x in punkt))
        elif self._momentfelder or self._federfelder:
            zahlen = self.moment_Nmm() if self._momentfelder else self.steifigkeit_N_mm()
            werte = tuple(float(x) for x in zahlen)
        richtung = winkel = None
        if self._richtung is not None:
            folgt = vor.neu and nur_ebene_flaechen and not any(self._kraftwinkel)
            if not folgt:
                x, y, z = (float(w) for w in self._richtung)
                richtung, winkel = (x, y, z), self.kraftwinkel()
        return replace(
            vor,
            betrag_N=self.betrag_N(),
            richtung=richtung,
            kraftwinkel=winkel,
            offset_mm=self.offset_mm(),
            seite=vor.seite if self._symmetrisch is None else self.seite(),
            werte=werte,
            verbindet_starr=self.verbindet_starr(),
            richtungen=self.richtungen() or vor.richtungen,
            gegenanteil=self.gegenanteil(),
            zusatz=self.zusatzfelder(),
            verlaengerung=self.verlaengerung() if self._laengsfelder else vor.verlaengerung,
            drehungen=dict(self._drehungen),
        )

    def _baue_punktmasse(self, maske: QtWidgets.QFormLayout, werte: tuple[float, ...]) -> None:
        """Masse und Schwerpunkt; bei ebenen Flächen dazu der Abstand (Nutzer, 21.12.2026)."""
        self._masse = EinheitenFeld(
            "masse",
            self._einheiten.einheit("masse"),
            MASSE_AUFLOESUNG_G * eh.GRAMM_IN_T,
            0.0,
            1e9 * eh.GRAMM_IN_T,
        )
        self._masse.setze_intern(werte[0] * eh.GRAMM_IN_T if werte else 0.0)
        self._masse.setToolTip(
            uebersetze(
                "Gewicht des Teils, das hier befestigt ist, zum Beispiel Motor, Akku oder Kamera. "
                "Daraus wird eine Last, sobald es eine Beschleunigung oder die Schwerkraft gibt."
            )
        )
        maske.addRow(uebersetze("Masse"), self._masse)

        mitte = self._rahmen.flaechenmitte_mm
        if werte:
            punkt = np.asarray(werte[1:], dtype=float)
        else:
            punkt = np.zeros(3) if mitte is None else np.asarray(mitte, dtype=float)

        def laenge() -> EinheitenFeld:
            return EinheitenFeld(
                "laenge", self._einheiten.einheit("laenge"), LAENGE_AUFLOESUNG_MM, -1e6, 1e6
            )

        if self._rahmen.normale is not None and mitte is not None:
            self._abstand = laenge()
            self._abstand.setToolTip(
                uebersetze(
                    "Wie weit der Schwerpunkt vor der Fläche liegt. Bei einem Motor von 40 mm Höhe "
                    "sind das etwa 20 mm."
                )
            )
            maske.addRow(uebersetze("Abstand zur Fläche"), self._abstand)
            self._abstand.valueChanged.connect(self._abstand_getippt)
        for achse, wert in zip("xyz", punkt, strict=True):
            feld = laenge()
            feld.setze_intern(float(wert))
            feld.setToolTip(
                uebersetze(
                    "Schwerpunkt der Masse im CAD-Koordinatensystem; im Bild die Kugel. Je weiter "
                    "er von der Fläche weg liegt, desto stärker kippt die Masse am Bauteil."
                )
            )
            feld.valueChanged.connect(self._schwerpunkt_getippt)
            self._schwerpunkt.append(feld)
            maske.addRow(f"{uebersetze('Schwerpunkt')} {achse}", feld)
        self._starr = QtWidgets.QCheckBox(uebersetze("Verbindet die Flächen starr"))
        self._starr.setToolTip(uebersetze(TIPP_STARR))
        self._starr.setChecked(self._vor is not None and self._vor.verbindet_starr)
        maske.addRow(self._starr)
        self._zeige_abstand()

    def _abstand_zur_flaeche(self) -> float:
        punkt = np.array([f.intern() for f in self._schwerpunkt], dtype=float)
        return float((punkt - self._rahmen.flaechenmitte_mm) @ self._rahmen.normale)

    def _zeige_abstand(self) -> None:
        if self._abstand is not None:
            self._abstand.blockSignals(True)
            self._abstand.setze_intern(self._abstand_zur_flaeche())
            self._abstand.blockSignals(False)

    def _abstand_getippt(self, *_wert) -> None:
        """Verschiebt den Schwerpunkt senkrecht zur Fläche; seitlich bleibt er, wo er ist."""
        assert self._abstand is not None and self._rahmen.normale is not None
        weg = self._abstand.intern() - self._abstand_zur_flaeche()
        for feld, n in zip(self._schwerpunkt, self._rahmen.normale, strict=True):
            feld.blockSignals(True)
            feld.setze_intern(feld.intern() + weg * float(n))
            feld.blockSignals(False)
        self._melde()

    def _schwerpunkt_getippt(self, *_wert) -> None:
        self._zeige_abstand()
        self._melde()

    def steifigkeit_N_mm(self):
        """kx, ky, kz in N/mm beim Federlager, sonst `None`."""
        if not self._federfelder:
            return None
        return np.array([f.value() for f in self._federfelder], dtype=float)

    def richtungen(self) -> tuple[str, ...]:
        """Die gesperrten Richtungen eines Lagers."""
        return () if self._lagerwahl is None else self._lagerwahl.richtungen()

    def schwerpunkt_bei(self, mitte_mm, normale) -> np.ndarray | None:
        """Der Schwerpunkt einer neuen Punktmasse, wenn ihre Flächen jetzt diese Mitte haben.

        Liegt er senkrecht vor der bisherigen Mitte, wandert er mit und behält seinen Abstand;
        einen woanders eingetippten lässt das Ändern der Flächen stehen (`None`).
        """
        mitte = self._rahmen.flaechenmitte_mm
        if self._masse is None or mitte is None or mitte_mm is None:
            return None
        weg = np.array([f.intern() for f in self._schwerpunkt], dtype=float) - mitte
        alt = self._rahmen.normale
        abstand = 0.0 if alt is None else float(weg @ alt)
        seitlich = weg if alt is None else weg - abstand * np.asarray(alt)
        if np.linalg.norm(seitlich) > LAENGE_AUFLOESUNG_MM:
            return None
        if abs(abstand) <= LAENGE_AUFLOESUNG_MM:
            return np.asarray(mitte_mm, dtype=float)
        if normale is None:
            return None
        return np.asarray(mitte_mm, dtype=float) + abstand * np.asarray(normale, dtype=float)

    def _groesse_anpassen(self) -> None:
        """Erst nach dem Umstellen: Dann kennt das Layout die ein- oder ausgeblendeten Haken."""
        QtCore.QTimer.singleShot(0, self, self.adjustSize)

    def lastfall(self) -> int:
        """Der Lastfall einer Last (1 bei allem anderen)."""
        return 1 if self._lastfall is None else self._lastfall.value()

    def gegenanteil(self) -> float | None:
        """Die Größe der Last in Gegenrichtung als Anteil; `None`: keine."""
        if self._gegen is None or not self._gegen.isChecked():
            return None
        return self._gegenanteil

    def _baue_bewegung(self) -> None:
        """Eine Richtung, beide Richtungen oder (nur eine Kraft) ein Winkelbereich: genau eines."""
        kraft = self._unterart == "kraft"
        self._bewegung = self._neuer_bereich("Richtung der Kraft" if kraft else "Richtung der Last")
        maske = self._bewegung.innen
        zeile = QtWidgets.QWidget()
        reihe = QtWidgets.QHBoxLayout(zeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.setSpacing(4)
        self._bewegungsart = QtWidgets.QButtonGroup(self)
        self._bewegungsart.setExclusive(True)
        knoepfe = []
        for text in ("Eine Richtung", "Beide Richtungen", "Winkelbereich")[: 3 if kraft else 2]:
            knopf = QtWidgets.QToolButton()
            knopf.setText(uebersetze(text))
            knopf.setCheckable(True)
            self._bewegungsart.addButton(knopf)
            reihe.addWidget(knopf)
            knoepfe.append(knopf)
        reihe.addStretch(1)
        maske.addRow(zeile)
        self._fest, self._gegen = knoepfe[:2]
        self._fest.setChecked(True)
        self._baue_gegenrichtung(maske)
        if kraft:
            self._baue_drehbereich(maske, knoepfe[2])

    def _baue_gegenrichtung(self, maske: QtWidgets.QFormLayout) -> None:
        """Die Größe einer Last, die in beide Richtungen wirkt (Nutzer, 21.12.2026).

        Wert und Prozent sind gekoppelt; der Anteil bleibt, wenn sich die Last ändert.
        """
        assert self._gegen is not None
        vor = None if self._vor is None else self._vor.gegenanteil
        self._gegen.setToolTip(
            uebersetze(
                "Für Lasten, die mal drücken und mal ziehen. Voxwerk rechnet die umgekehrte Last "
                "als eigenen Lastfall; das Bauteil muss beide aushalten. Alle anderen Lasten "
                "und das Eigengewicht bleiben darin, wie sie sind."
            )
        )

        groesse, aufloesung = {
            "kraft": ("kraft", KRAFT_AUFLOESUNG_N),
            "druck": ("spannung", DRUCK_AUFLOESUNG_MPA),
        }.get(self._unterart, ("moment", MOMENT_AUFLOESUNG_NMM))
        self._gegenwert = EinheitenFeld(
            groesse, self._einheiten.einheit(groesse), aufloesung, 0.0, 1e9
        )
        self._gegenprozent = QtWidgets.QDoubleSpinBox()
        self._gegenprozent.setRange(0.0, 1e6)
        self._gegenprozent.setDecimals(1)
        self._gegenprozent.setSuffix(" %")
        self._gegenprozent.setKeyboardTracking(False)
        zeile = QtWidgets.QWidget()
        reihe = QtWidgets.QHBoxLayout(zeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        for feld in (self._gegenwert, self._gegenprozent):
            feld.setToolTip(
                uebersetze(
                    "Wie groß die Last in Gegenrichtung ist. 100 % heißt gleich groß; drückt sie "
                    "zum Beispiel mit 100 N und zieht nur mit 40 N, trage 40 N ein."
                )
            )
            reihe.addWidget(feld)
        maske.addRow(uebersetze("Gegenrichtung"), zeile)
        self._gegenzeile = zeile

        if vor is not None:
            self._gegen.setChecked(True)
        self._gegenanteil = 1.0 if vor is None else float(vor)
        maske.setRowVisible(zeile, vor is not None)
        self._zeige_gegenrichtung()
        self._gegen.toggled.connect(self._gegen_geschaltet)
        self._gegenwert.valueChanged.connect(self._gegenwert_getippt)
        self._gegenprozent.valueChanged.connect(self._gegenprozent_getippt)

    def _baue_drehbereich(
        self, maske: QtWidgets.QFormLayout, knopf: QtWidgets.QAbstractButton
    ) -> None:
        vor = None if self._vor is None else self._vor.zusatz.get("drehbereich")
        if vor is not None:
            knopf.setChecked(True)
        self._drehfelder = Drehfelder(maske, knopf, vor, self)
        self._drehfelder.umgestellt.connect(self._groesse_anpassen)
        self._drehfelder.geaendert.connect(self._melde)

    def _lastgroesse(self) -> float:
        """Der Betrag der Last, auf den sich die Prozente beziehen (interne Einheit)."""
        werte = {
            "kraft": self.betrag_N,
            "druck": self.druck_MPa,
            "moment": self.moment_Nmm,
            "torsion": self.torsion_Nmm,
        }[self._unterart]()
        return float(np.linalg.norm(np.atleast_1d(np.asarray(werte, dtype=float))))

    def _zeige_gegenrichtung(self) -> None:
        if self._gegenwert is None or self._gegenprozent is None:
            return
        groesse = self._lastgroesse()
        self._gegenwert.setEnabled(groesse > 0.0)
        self._setze_still(self._gegenprozent, 100.0 * self._gegenanteil)
        self._gegenwert.blockSignals(True)
        self._gegenwert.setze_intern(self._gegenanteil * groesse)
        self._gegenwert.blockSignals(False)

    def _gegen_geschaltet(self, an: bool) -> None:
        assert self._bewegung is not None
        self._bewegung.innen.setRowVisible(self._gegenzeile, an)
        self._groesse_anpassen()
        self._melde()

    def _gegenwert_getippt(self, *_wert) -> None:
        assert self._gegenwert is not None
        groesse = self._lastgroesse()
        if groesse > 0.0:
            self._gegenanteil = self._gegenwert.intern() / groesse
        self._melde()

    def _gegenprozent_getippt(self, prozent: float) -> None:
        self._gegenanteil = float(prozent) / 100.0
        self._melde()

    def _momentfeld(self, wert: float) -> EinheitenFeld:
        feld = EinheitenFeld(
            "moment", self._einheiten.einheit("moment"), MOMENT_AUFLOESUNG_NMM, -1e9, 1e9
        )
        feld.setze_intern(wert)
        return feld

    def _zeige_druckkraft(self, *_wert) -> None:
        if self._druckkraft is not None and self._druck is not None and self._je_MPa is not None:
            self._druckkraft.setText(
                eh.formatiere(
                    self._druck.intern() * self._je_MPa, self._einheiten.einheit("kraft"), 0.1
                )
            )

    def richtung(self) -> np.ndarray | None:
        """Die Kraftrichtung als Einheitsvektor (CAD), oder None ohne Kraft."""
        if self._richtung is None:
            return None
        return self._richtung.copy()

    def kraftwinkel(self) -> tuple[np.ndarray, tuple[float, float, float]]:
        """Die Richtung bei null (CAD) und die drei Ringwinkel; nur bei einer Kraft."""
        assert self._bezug is not None
        return self._bezug.copy(), self._kraftwinkel

    def offset_mm(self) -> float:
        return self._offset.intern()

    def _baue_verlaengerung(self, maske, achse: str | None, vor: Vorbelegung | None) -> None:
        """Zwei Felder: wie weit der Bereich über die Enden der Bohrung hinausgeht."""
        self._laengsfelder: list[EinheitenFeld] = []
        self._laengszeile = QtWidgets.QWidget(self._inhalt)
        self._laengszeile.hide()
        if achse is None:
            return
        werte = (0.0, 0.0) if vor is None else vor.verlaengerung
        reihe = QtWidgets.QHBoxLayout(self._laengszeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        for ende, wert in zip(ENDNAMEN, werte, strict=True):
            feld = EinheitenFeld(
                "laenge", self._einheiten.einheit("laenge"), LAENGE_AUFLOESUNG_MM, 0.0, 1e4
            )
            feld.setze_intern(wert)
            feld.setEnabled(vor is None or vor.offset_aenderbar)
            feld.setToolTip(
                uebersetze(
                    "So weit geht der geschützte Bereich auf dieser Seite über die gewählten "
                    "Flächen hinaus. Seite 1 und Seite 2 sind im Bild beschriftet. Wo kein "
                    "Material ist, zählt er nicht."
                )
            )
            feld.valueChanged.connect(self._melde)
            reihe.addWidget(QtWidgets.QLabel(uebersetze(ende)))
            reihe.addWidget(feld, 1)
            self._laengsfelder.append(feld)
        maske.addRow(uebersetze("Verlängern"), self._laengszeile)
        self._offset.valueChanged.connect(self._zeige_verlaengerung)
        self._zeige_verlaengerung()

    def kann_verlaengern(self) -> bool:
        """Ob die Felder „Verlängern“ zu sehen sind; dann braucht das Bild ihre Namen."""
        return bool(self._laengsfelder) and self._offset.intern() > 0.0

    def _zeige_verlaengerung(self) -> None:
        """Ohne Offset gibt es keinen Bereich, also auch nichts zu verlängern."""
        an = self._offset.intern() > 0.0
        if self._laengsfelder and (self._im_bau or self._laengszeile.isHidden() == an):
            self._bereichsmaske.setRowVisible(self._laengszeile, an)
            self._groesse_anpassen()

    def verlaengerung(self) -> tuple[float, float]:
        """Um wie viel mm der Bereich länger ist, in Richtung der CAD-Achse und dagegen."""
        if not self._laengsfelder:
            return (0.0, 0.0)
        vor, zurueck = (f.intern() for f in self._laengsfelder)
        return (vor, zurueck)

    def drehung_grad(self, stelle: int = 0) -> float | None:
        """Die Drehung des Bereichs an einer Stelle in Grad; `None`: nicht gedreht."""
        return self._drehungen.get(stelle)

    # ----------------------------------------------------------------- #
    # Zusammenspiel mit dem Bild (`ui/qt/markierbild.py`)
    # ----------------------------------------------------------------- #

    def exec(self) -> int:
        """Zeigt den Dialog neben dem Bild und wartet auf OK oder Abbrechen.

        Ein modaler Dialog sperrte das ganze Hauptfenster, auch das Bild. Hier wartet eine eigene
        Ereignisschleife, und das Hauptfenster sperrt selbst alles außer dem Bild
        (`fenster.eventFilter`). Ohne `vorschau` ist es ein gewöhnlicher modaler Dialog.
        """
        if self.vorschau is None:
            return super().exec()
        self.setWindowFlag(QtCore.Qt.WindowType.Tool, True)
        self.setModal(False)
        schleife = QtCore.QEventLoop()
        self.finished.connect(schleife.quit)
        if self.lege_hin is not None:
            self.adjustSize()
            self.lege_hin()
        self.show()
        self._melde()
        schleife.exec()
        return self.result()

    def kraftringe_an(self) -> bool:
        """Ob im Bild die Ringe der Kraft stehen statt der des Bereichs (Nutzer, 31.12.2026)."""
        return self._ringknopf is not None and self._ringknopf.isChecked()

    def zeige_griffe(self, drehungen: dict[int, float], kraft: bool) -> None:
        """Welche Ringe im Bild stehen: Drehung je Stelle und ob sich die Kraft drehen lässt."""
        eine = self.anzahl == 1 and len(drehungen) == 1
        if eine:
            self._setze_still(self._drehung, next(iter(drehungen.values())))
        teile = []
        if drehungen and not self.kraftringe_an():
            teile.append(uebersetze("Am orangen Ring im Bild ziehen dreht den Bereich."))
        if kraft and self.kraftringe_an():
            teile.append(uebersetze("An den Ringen um den Pfeil ziehen dreht die Kraft."))
        if teile:
            teile.append(uebersetze("Mit Strg in 15°-Schritten, Doppelklick zum Eintippen."))
        text = " ".join(teile)
        if text == self._griffhinweis.text() and eine == self._bereichsmaske.isRowVisible(
            self._drehung
        ):
            return
        self._bereichsmaske.setRowVisible(self._drehung, eine)
        self._griffhinweis.setText(text)
        self._griffhinweis.setVisible(bool(teile))
        self.adjustSize()

    def fuehre_mit(self, kennung: tuple[str, int], wert: float) -> None:
        """Während des Ziehens laufen die Felder mit, ohne dass etwas neu gebaut wird."""
        art, nummer = kennung
        if art == "zone":
            self._drehungen[nummer] = float(wert)
            self._setze_still(self._drehung, float(wert))
            return
        x, y, z = (float(wert) if k == nummer else w for k, w in enumerate(self._kraftwinkel))
        self._kraftwinkel = (x, y, z)
        self._richtung = dg.kraftrichtung(self._bezug, self._kraftwinkel)
        self._zeige_komponenten()

    def setze_gezogenes(self, kennung: tuple[str, int], wert: float) -> None:
        """Beim Loslassen: Der Wert gilt, und das Bild wird neu gezeichnet."""
        self.fuehre_mit(kennung, wert)
        self._melde()

    @staticmethod
    def _setze_still(feld: QtWidgets.QDoubleSpinBox, wert: float) -> None:
        feld.blockSignals(True)
        feld.setValue(wert)
        feld.blockSignals(False)

    def _verbinde_vorschau(self) -> None:
        self._name.textChanged.connect(self._melde)
        if self._ringknopf is not None:
            self._ringknopf.toggled.connect(self._melde)
        if self._betrag is not None:
            self._betrag.valueChanged.connect(self._betrag_getippt)
        for feld in (self._druck, self._torsion, *self._momentfelder, self._masse, self._offset):
            if feld is not None:
                feld.valueChanged.connect(self._melde)
        if self._symmetrisch is not None and self._richtung_knopf is not None:
            self._symmetrisch.toggled.connect(self._melde)
            self._richtung_knopf.clicked.connect(self._melde)
        self._drehung.valueChanged.connect(self._drehung_getippt)

    def _melde(self, *_wert) -> None:
        self._zeige_gegenrichtung()
        if self.vorschau is not None:
            self.vorschau()

    def _drehung_getippt(self, grad: float) -> None:
        self._drehungen[0] = float(grad)
        self._melde()

    def _betrag_getippt(self, *_wert) -> None:
        self._zeige_komponenten()
        self._melde()

    def _komponente_getippt(self, k: int) -> None:
        """Aus Fx, Fy, Fz folgen Betrag und Richtung; die beiden anderen Anteile bleiben genau."""
        assert self._betrag is not None and self._richtung is not None
        kraft = self._betrag.intern() * self._richtung
        kraft[k] = self._komponenten[k].intern()
        betrag = float(np.linalg.norm(kraft))
        if betrag > 0.0:
            self._richtung = kraft / betrag  # bei null bleibt die alte Richtung für den Betrag
            self._kraftwinkel = dg.kraftwinkel(self._bezug, self._richtung)
        self._betrag.blockSignals(True)
        self._betrag.setze_intern(betrag)
        self._betrag.blockSignals(False)
        self._melde()

    def _zeige_komponenten(self) -> None:
        assert self._betrag is not None and self._richtung is not None
        anteile = self._betrag.intern() * self._richtung + 0.0
        for feld, anteil in zip(self._komponenten, anteile, strict=True):
            feld.blockSignals(True)
            feld.setze_intern(float(anteil))
            feld.blockSignals(False)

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
        """Was angelegt wird: `kraft`, `druck`, `moment`, `torsion`, `lager`, `feder` ..."""
        return self._unterart

    def _richtung_umkehren(self) -> None:
        self._nach_innen = not self._nach_innen
        self._zeige_richtung()

    def _zeige_richtung(self) -> None:
        if self._richtung_knopf is None or self._symmetrisch is None:
            return
        self._richtung_knopf.setText(uebersetze(SEITEN[1] if self._nach_innen else SEITEN[2]))
        self._richtung_knopf.setEnabled(not self._symmetrisch.isChecked())

    def _annehmen(self) -> None:
        """Ein Name gehört dazu -- er steht später in der Datei."""
        if not self.name():
            QtWidgets.QMessageBox.warning(
                self,
                uebersetze("Markieren"),
                uebersetze("Die Markierung braucht einen Namen."),
            )
            return
        fehler = self._fehlende_zahl()
        if fehler is not None:
            QtWidgets.QMessageBox.warning(self, uebersetze("Markieren"), uebersetze(fehler))
            return
        self.accept()

    def _fehlende_zahl(self) -> str | None:
        """Eine Last oder Feder, die nichts bewirkt, wird gemeldet statt angelegt."""
        art = self.unterart()
        if art == "kraft" and self.betrag_N() == 0.0:
            return "Die Kraft muss von null verschieden sein."
        if art == "druck" and self.druck_MPa() == 0.0:
            return "Der Druck muss von null verschieden sein."
        if art == "torsion" and self.torsion_Nmm() == 0.0:
            return "Die Torsion muss von null verschieden sein."
        if self._masse is not None and self._masse.intern() <= 0.0:
            return "Die Masse muss größer als null sein."
        if self.gegenanteil() == 0.0:
            return "Die Größe in Gegenrichtung muss größer als null sein."
        if self._drehfelder is not None and (fehler := self._drehfelder.fehler()) is not None:
            return fehler
        werte = self.moment_Nmm() if art == "moment" else self.steifigkeit_N_mm()
        if art == "lager" and not self.richtungen():
            return "Ein Lager muss mindestens eine Richtung sperren."
        if art in ("moment", "feder") and not any(w != 0.0 for w in werte):
            return "Mindestens ein Wert muss von null verschieden sein."
        return None
