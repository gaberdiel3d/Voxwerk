# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Hauptfenster der Oberflaeche.

Konzept, "Oberflaeche": "Vorbild fuer die Eingabe ist der Dialog 'Generate
Study' in Solid Edge: ein schmaler Dialog mit einem Schieber fuer die
Rechenqualitaet samt ungefaehrer Rechenzeit, einem Schieber fuer die
Massenreduktion von 5 % bis 95 %, den Feldern Ausgangsmasse und Zielmasse
und den Knoepfen Generieren, Schliessen und Hilfe."

## Was hier nicht steht

Keine Umrechnung, keine Grenze, kein Warntext. Die Masse rechnet
`ui.eingabe.massenbild`, die empfohlene Voxelkante `groesste_voxelgroesse_mm`,
die Warnungen `config.lesen.vorgabenwarnungen`, die Pruefansicht
`ui.pruefansicht`. Dieses Modul legt Felder aufs Fenster und verbindet
Signale -- mehr nicht. Wer das aufweicht, bekommt Rechenlogik, die sich nur
noch durch Klicken pruefen laesst.

## Die Aufgabe wird nicht bei jedem Zug neu gebaut

Die Massen haengen am voxelisierten Bauteil, und der Aufbau kostet Zeit
(gemessen 8,8 s am Beispielteil, siehe `befunde.md`). Die
**Gewichtsreduktion** aendert daran nichts -- sie ist reine Arithmetik auf
der Ausgangsmasse und wird sofort angezeigt. Die **Voxelgröße** aendert
die Voxelisierung; dort steht die Anzeige auf "veraltet", bis der Nutzer
'Uebernehmen' drueckt. Lieber eine ehrlich veraltete Zahl als ein Fenster,
das bei jedem Zug am Schieber einfriert.
"""

from __future__ import annotations

import contextlib
import functools
import math
import re
import shutil
import weakref
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk import ordnernamen
from voxwerk.analyse.ablauf import analyse_schluessel
from voxwerk.analyse.schnell import ziel_warnung
from voxwerk.config import bibliothek as bib
from voxwerk.config import projektdatei as pdatei
from voxwerk.config.lesen import (
    FELDER_BEWEGUNGSGRENZE,
    KURZSIMULATION,
    MODELLLAGE,
    DrehsymmetrieAngabe,
    GeschuetztAngabe,
    auswahlen_von,
    bettflaechenhinweis,
    eigene_profile,
    hat_kraftgrenzen,
    lies_konfiguration,
    profilquellen,
    vorgabenwarnungen,
)
from voxwerk.config.material import (
    finde_profil_in_quellen,
    lies_profil,
    profilnamen_aus_quellen,
    schreibe_profil,
)
from voxwerk.config.profile import finde_druckerprofil, liste_profilnamen
from voxwerk.config.pruefung import (
    FELDGLAETTUNG_MAX,
    FELDGLAETTUNG_STANDARD,
    GLAETTUNG_MAX,
    GLAETTUNG_STANDARD,
    RESONANZ_BIS_MAX_HZ,
    RESONANZ_BIS_STANDARD_HZ,
    RESONANZEN_MAX,
    RESONANZEN_STANDARD,
    lies_feldglaettung,
    lies_glaettungsschritte,
)
from voxwerk.config.schreiben import schreibe_konfiguration
from voxwerk.core import DruckerVorgaben
from voxwerk.core.problem import DREH_ODER_EBENE, STUETZMODI, mindestdicke_aus_wand
from voxwerk.geometry_in.aufbau import flaechenauswahl_fuer, volumenauswahl_fuer
from voxwerk.manufacturing.ueberhang import anzeigewinkel
from voxwerk.projekt import SPUREN, original_schluessel
from voxwerk.report import (
    BRUCHGEFAHR_NPZ,
    ERGEBNIS_OPTIMIERT_STL,
    EXPORT_INFO_JSON,
    KNICKEN_NPZ,
    RESONANZ_NPZ,
    SPANNUNG_NETZ_NPZ,
    SPANNUNGSBILD_NPZ,
    VERFORMUNG_NPZ,
)
from voxwerk.report.bericht import als_html
from voxwerk.ressourcen import LINKS, NAME, logo_png
from voxwerk.step_export import AUFLOESUNG_STANDARD_MM
from voxwerk.strength.bruchgefahr import Bruchgefahr, lies_bruchgefahr
from voxwerk.strength.knickbild import Knickfeld, lies_knickformen
from voxwerk.strength.netzspannung import lies_netzspannung
from voxwerk.strength.resonanzbild import Schwingungsfeld, lies_schwingungen
from voxwerk.strength.verformungsbild import Verformungsfeld, lies_verformung
from voxwerk.ui import darstellung as darstellung_modul
from voxwerk.ui import einheiten as eh
from voxwerk.ui import lasten as lasten_modul
from voxwerk.ui import programme as programme_modul
from voxwerk.ui import tastenkuerzel as tk
from voxwerk.ui import zahlen
from voxwerk.ui.ausrichtung import farbe_der_lage, kurzrechnung_geht_nicht, naechster_name
from voxwerk.ui.bearbeiten import (
    Treffer,
    finde_unter_klick,
    flaechen_der_zone,
    neuer_zonenname,
    zonen_zu,
    zonenmass,
    zonenplatz,
)
from voxwerk.ui.bereiche import (
    OHNE,
    Bereichsplan,
    achsname,
    angepasst,
    plane_bereiche,
    verlaengerung_von,
    zone_aus_fund,
)
from voxwerk.ui.bezug import Bezug, achse_unter_klick, punkt_unter_klick, scharfe_kanten
from voxwerk.ui.eingabe import (
    groesste_voxelgroesse_mm,
    massenbild,
    reduktion_aus_zielmasse,
)
from voxwerk.ui.flaechen import (
    Ebenenfund,
    Flaechenstueckfund,
    Kegelfund,
    Zylinderfund,
    finde_ebene,
    finde_flaechenstueck,
    finde_kegel,
    finde_zylinder,
    naechstes_dreieck,
)
from voxwerk.ui.klick import (
    auswahl_aus_klick,
    bettflaeche_aus_klick,
    flaeche_aus_fund,
)
from voxwerk.ui.lagerung import gleitachse
from voxwerk.ui.materialwerte import weicht_ab
from voxwerk.ui.messen import (
    Kanten,
    baue_kanten,
    ecke_unter_klick,
    kante_bei,
    messe_merkmal,
    naechste_kante,
)
from voxwerk.ui.pruefansicht import pruefansicht
from voxwerk.ui.qt import stil
from voxwerk.ui.qt.aktualisieren import Aktualisierer
from voxwerk.ui.qt.analysedialog import AnalyseDialog
from voxwerk.ui.qt.ausrichtungsdialog import AusrichtungsDialog
from voxwerk.ui.qt.bausteine import Klappbereich, Umbruchtext, uebersetzter_eintrag
from voxwerk.ui.qt.bettfenster import NICHT_EBEN, RAGT_DARUNTER, Bettfenster
from voxwerk.ui.qt.bruchkarte import Bruchkarte
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog
from voxwerk.ui.qt.einzelinstanz import Instanzwache
from voxwerk.ui.qt.farbskala import Farbskala
from voxwerk.ui.qt.flaechenwahl import Auswahlfenster
from voxwerk.ui.qt.kalibrieren import Kalibrierung, zeitzeile
from voxwerk.ui.qt.lastdetails import FliehkraftDialog
from voxwerk.ui.qt.lastendialog import LastenDialog
from voxwerk.ui.qt.laufdialog import LaufDialog
from voxwerk.ui.qt.laufwerk import Laufwerk, OriginalWerk, StepWerk, Suchwerk, VollWerk
from voxwerk.ui.qt.markierbild import Gezeigt, Markierbild, lege_neben_bild
from voxwerk.ui.qt.markierdialog import (
    FENSTERTITEL,
    UNTERARTEN,
    MarkierDialog,
    Rahmen,
    Vorbelegung,
    benenne,
)
from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog, MaterialDialog
from voxwerk.ui.qt.messfenster import Messfenster
from voxwerk.ui.qt.programmdialog import ProgrammDialog, programmlogo
from voxwerk.ui.qt.resonanztafel import Bewegungstafel, Knicktafel, Resonanztafel, Schwinger
from voxwerk.ui.qt.schieber import Schieber, menueknopf, nebeneinander
from voxwerk.ui.qt.stil import festbreite
from voxwerk.ui.qt.symmetriefenster import AUSWAHLFELDER, DREH, Klick, Symmetriefenster
from voxwerk.ui.qt.szene import (
    TREFFERANTEIL,
    Schwingungsbild,
    glaette_linien,
    stelle_auf,
    zeichne,
    zeichne_bettflaechen,
    zeichne_bruchgefahr,
    zeichne_drehachse,
    zeichne_ergebnis,
    zeichne_gewaehltes,
    zeichne_original_netz,
    zeichne_spannung,
    zeichne_symmetrien,
    zeichne_verformung,
    zeichne_vorschau,
    zonenfarbe,
)
from voxwerk.ui.qt.uebersetzen import DialogUebersetzer, Uebersetzer, stelle_qt_um
from voxwerk.ui.sprache import (
    SPRACHEN,
    setze_sprache,
    uebersetze,
    vorlage,
)
from voxwerk.ui.uebersichtsnamen import neuer_name
from voxwerk.validation import netzspeicher

FELDGLAETTUNG_JE_VOXEL = 10
"""Schritte des Rundungsschiebers je Voxelkante (Zehntel)."""

ALLE = "(alle)"
"""Der erste Eintrag der beiden Filter -- keine Einschraenkung."""

HILFE = """<h2>Voxwerk</h2>
<ol>
<li>Unter <b>Datei → Öffnen</b> ein Projekt oder eine Konfiguration laden.
Mit <b>Neu aus 3D-Modell</b> einen Entwurf aus einer STEP- oder STL-Datei anlegen.</li>
<li>Im Reiter <b>Vorbereiten</b> Lager und Kräfte am Bauteil markieren.
Für den FDM-Druck die Bettfläche wählen, auf der das Teil beim Druck aufliegt.
Soll eine Definition für mehrere Flächen gelten, die weiteren anklicken, solange
ihr Fenster offen ist.</li>
<li>Gewichtsreduktion oder Zielmasse für den Entwurfsraum einstellen.
Die erwartete Bauteilmasse enthält zusätzlich das Material der geschützten Bereiche.</li>
<li>Geänderte Einstellungen mit <b>Übernehmen</b> anwenden.
Die <b>Prüfansicht</b> zeigt Gitter, Lager, Lasten und Warnungen vor dem Lauf.</li>
<li>Die <b>Schnellanalyse</b> schätzt auf einem groben Gitter, wie viel Material sich
unter der angegebenen Last einsparen lässt. Das Diagramm zeigt die Schätzspanne je
Sicherheitsfaktor. Der hier gewählte Faktor ersetzt den Faktor des Werkstoffprofils.</li>
<li><b>Optimierung starten</b> berechnet und speichert das Ergebnis und den Bericht.
Ist <b>Nachweis am fertigen Netz</b> aktiviert, prüft Voxwerk das fertige Bauteil
auf einem Tetraedernetz. <b>Vorschau</b> überspringt diesen Nachweis.</li>
</ol>
<p>Beim erneuten Speichern einer YAML-Konfiguration gehen Kommentare in der Datei verloren.</p>
"""

# Der Schieber rechnet in Hundertstelmillimetern -- Qt-Schieber koennen nur
# ganze Zahlen, und 0,01 mm ist feiner, als eine Voxelkante je sein wird.
# Die frühere Ansicht „Optimierter Körper" (Netz vor dem Einsetzen der CAD-Zonen) entfällt:
# Der Nutzer sah sie als dieselbe wie „Ergebnis" (09.11.2026). Die Datei bleibt für den
# STEP-Export (`_ergebnisnetz_optimiert`).
ANSICHT_SPANNUNG_ORIGINAL = "Spannung Original"
ANSICHT_SPANNUNG_OPTIMIERT = "Spannung optimiert"
ANSICHT_BRUCHGEFAHR = "Bruchgefahr"
ANSICHT_VERFORMUNG = "Verformung"
ANSICHT_RESONANZ = "Resonanzfrequenzen"
ANSICHT_KNICKEN = "Knicken"
"""Ansicht des optimierten Netzes **vor** dem Einsetzen der CAD-Geometrie."""

SCHIEBER_JE_MM = 100
VERFORMUNG_STANDARD_MM = 0.5
"""Womit das Feld der Verformungsgrenze beginnt; sie gilt erst mit dem Haken."""

MASSE_AUFLOESUNG_T = 0.01 * eh.GRAMM_IN_T
"""Die Eingabegenauigkeit der Zielmasse: 0,01 g, intern in t."""

LAENGE_AUFLOESUNG_MM = 0.01
"""Die Genauigkeit, mit der Längen in Zusammenfassungen und Hinweisen stehen."""


def _als_liste(auswahl) -> list:
    """Eine vorgemerkte Auswahl als Liste: eine einzelne oder die gesammelten Stellen."""
    return list(auswahl) if isinstance(auswahl, list | tuple) else [auswahl]


AUS = "aus"
"""Keine Markierart aktiv -- dann dreht und zoomt man nur."""

GESPERRTE_EREIGNISSE = frozenset(
    {
        QtCore.QEvent.Type.MouseButtonPress,
        QtCore.QEvent.Type.MouseButtonDblClick,
        QtCore.QEvent.Type.Wheel,
        QtCore.QEvent.Type.KeyPress,
        QtCore.QEvent.Type.ContextMenu,
        QtCore.QEvent.Type.Shortcut,
    }
)
"""Was das Hauptfenster außerhalb des Bilds nicht annimmt, solange der Markierdialog offen ist."""

SAMMELNDE_ARTEN: tuple[str, ...] = ("lager", "kraft", "geschuetzt")
"""Die Markierarten, in denen Strg+Klick Flächen sammelt und ein Klick ohne Strg sie anlegt."""

STRG_HINWEIS = (
    "Fläche oder Bohrung anklicken. Weitere Flächen lassen sich danach im Fenster dazuwählen."
)

TORSION_HINWEIS = "Eine Bohrung oder Welle anklicken, die sich um ihre eigene Achse verdrehen soll."


@dataclass
class Stelle:
    """Eine angeklickte Fläche oder Bohrung: was darunter liegt und die Auswahl dazu."""

    ort: tuple[float, float, float] | None
    """Der angeklickte Punkt; `None`: Eine Fläche aus der Datei, die am Bauteil nicht zu finden
    ist."""
    normale: tuple[float, float, float] | None
    fund: object
    """`Zylinderfund`, `Kegelfund`, `Ebenenfund`, `Flaechenstueckfund` (gewölbte CAD-Fläche)
    oder `None` (eine Fläche anderer Form, bei STL)."""

    auswahl: object
    """Die `AuswahlAngabe` für die Konfiguration."""


@dataclass
class OffeneAuswahl:
    """Die Flächen eines offenen Markierdialogs, solange sie sich ändern lassen."""

    art: str
    """Markierart, nach der ein Klick gedeutet wird (`_stelle_aus_klick`)."""
    stellen: list[Stelle]
    pruefe: Callable[[list[Stelle]], None]
    """Wirft `ValueError` mit einem Satz für den Nutzer, wenn diese Flächen nicht gehen."""
    eine: bool = False
    """Genau eine Fläche: Ein weiterer Klick ersetzt sie."""
    wechsle: Callable[[list[Stelle]], None] = lambda _stellen: None
    """Baut den offenen Dialog für andere Flächen um; die Eingaben bleiben."""


BRAUCHT_BAUTEIL = (
    "datei.speichern",
    "markieren.",
    "einwirkung.",
    "symmetrie",
    "lage.",
    "messen.",
    "rechnen.pruef",
)
"""Anfänge der Kennungen aller Knöpfe, die ohne geöffnetes Bauteil gesperrt sind."""

SYMMETRIE_PUNKTMODI = ("symmetrie.senkrecht", "symmetrie.linie")
"""Hier zählen Punkte, nicht Flächen: Die Fläche unter dem Zeiger wird nicht eingefärbt."""

HOVER_RUHE_MS = 90
"""Wie lange der Zeiger stehen muss, bevor die Fläche hervorgehoben wird.

Nicht bei jeder Bewegung: Beim Drehen und Schieben soll nichts
gerechnet werden. Neunzig Millisekunden sind kürzer als eine bewusste
Zeigerbewegung und lang genug, um ein Ziehen auszulassen.
"""

PICKERTOLERANZ_MM = 1e-3
"""Wie nah der getroffene Punkt am Dreieck des Pickers liegen muss.

Beide rechnen denselben Punkt aus, nur in verschiedenen Bibliotheken;
der Unterschied ist Rundung. Ein Mikrometer ist großzügig genug dafür
und klein genug, um ein Dreieck aus einem **anderen** Datensatz
auszuschließen -- dann liegt der Punkt um Größenordnungen weiter weg.
"""
# Nach unten laesst das Konzept nichts verlauten (siehe `ui.eingabe`). Der
# Schieber muss trotzdem irgendwo anfangen; was eine feine Kante kostet,
# sagt die Zeile darunter, nicht eine Sperre.
KLEINSTE_KANTE_MM = 0.1
VOXEL_MAX_MM = 2.0
"""Obere Grenze des Voxelschiebers; darüber kommt keine Auflösung mehr, die ein Bauteil trägt."""


UEBERNEHMEN_RECHNET = "'Übernehmen' rechnet damit weiter."
"""Der Nachsatz, wenn eine Eingabe erst beim nächsten Aufbau wirkt."""

VERALTET = "Einstellungen geändert. Mit „Übernehmen“ die Vorschau aktualisieren."
"""Die Anzeige passt nicht mehr zum Dialog -- Text für die Voxelzeile."""


def _urteilssatz(code: int) -> str:
    """Was der Rueckgabewert eines Laufs in der Statuszeile heisst.

    Die Bedeutung steht in `urteil.py`; hier wird sie nur uebersetzt.
    """
    from voxwerk.urteil import (
        RUECKGABE_BEANSTANDET,
        RUECKGABE_BESTANDEN,
        RUECKGABE_UNVOLLSTAENDIG,
    )

    return {
        RUECKGABE_BESTANDEN: uebersetze("Fertig, alle Prüfungen bestanden."),
        RUECKGABE_BEANSTANDET: uebersetze("Fertig -- das Bauteil ist beanstandet."),
        RUECKGABE_UNVOLLSTAENDIG: uebersetze(
            "Fertig -- eine verlangte Prüfung fehlt, siehe Bericht."
        ),
    }.get(code, uebersetze("Fertig."))


def _mit_beschriftung(zeichnen):
    """Nach jedem Neuzeichnen der Ansicht die Beschriftung wieder aufsetzen, wenn sie an ist.

    Jede Ansicht leert das Bild; ohne dies verschwänden die Namen beim Wechsel der Ansicht.
    """

    @functools.wraps(zeichnen)
    def umhuellt(self, *argumente, **schluessel):
        ergebnis = zeichnen(self, *argumente, **schluessel)
        self._zeichne_beschriftung()
        if self._messfenster is not None:
            self._messfenster.leere()
        return ergebnis

    return umhuellt


class Hauptfenster(QtWidgets.QMainWindow):
    """Dialog links, Modellansicht rechts."""

    _messmodus: str | None = None
    """`Messen`, wenn das Messen an ist, sonst `None`."""
    _messfenster: Messfenster | None = None

    def __init__(self, pfad: Path | None = None) -> None:
        super().__init__()
        # **Als Erstes lauschen**, noch vor dem langen Aufbau des Fensters: Ein zweiter
        # Doppelklick auf dasselbe Projekt soll dieses Fenster finden und kein zweites öffnen
        # (`einzelinstanz.py`).
        self._wache = Instanzwache(self)
        self._wache.angefragt.connect(self._nach_vorne)
        if pfad is not None and Path(pfad).suffix.lower() == pdatei.ENDUNG:
            self._wache.bewache(pfad)
        self.setWindowTitle(NAME)
        self.setWindowIcon(QtGui.QIcon(str(logo_png())))
        self.resize(1200, 760)

        self.pfad: Path | None = None
        self.konfiguration = None
        self.aufbau = None
        # **Welche Markierart gerade gilt**, oder `AUS`. Vorher hielt
        # ein Auswahlmenü diesen Zustand; jetzt sind es Knöpfe, und der
        # Zustand gehört an eine Stelle, nicht in ein Bedienelement.
        self._markierung: str = AUS
        # Was der gedrückte Knopf anlegt: bei „kraft“ auch Druck, Moment oder Torsion, bei „lager“
        # auch ein Federlager; sonst die Art selbst.
        self._unterart: str = AUS
        # Das Bauteil ohne Aufgabe -- gesetzt, solange ein Entwurf noch
        # kein Lager hat und nur angesehen werden kann.
        self.vorschau = None
        # Ein Masseziel aus der Datei, das noch nicht in Prozent umgerechnet ist: Das geht erst mit
        # dem Aufbau (Masse des Entwurfsraums). Bis dahin bleibt es so in der Konfiguration, statt
        # still vom Schieber ersetzt zu werden (Audit B6, 04.12.2026).
        self._ziel_offen = None
        self.gezeigt: dict[str, int] = {}
        self._laufwerk: Laufwerk | None = None
        # Die letzte Schnellanalyse und der Schlüssel der Aufgabe, zu der sie gehört (Warnung vor
        # dem Generieren, `_frage_nach_analyse`).
        self._analyse: tuple[str, object] | None = None
        # Die Angaben des letzten Starts; damit laesst sich ein Lauf, den der Speicherbegrenzer
        # abgelehnt hat, auf ausdruecklichen Wunsch noch einmal ohne Begrenzer starten.
        self._letzter_lauf: dict | None = None
        # Der Lauf, ab dessen Optimiererstand der nächste Start rechnet („Weiter mit neuen Werten“).
        self._warmstart_aus: Path | None = None
        # Der Faktor auf die Grenzen dieses einen Starts (`ZielAngabe.mit_strenge`).
        self._strenge: float | None = None
        # „So leicht wie möglich“: die Verformung des voll gefüllten Bauteils (mm, None: ließ sich
        # nicht rechnen) und der Schlüssel der Aufgabe, zu der sie gehört.
        self._voll_werk: VollWerk | None = None
        self._voll_verformung: tuple[str, float | None] | None = None
        self._voll_gefragt: str | None = None  # der Schlüssel der laufenden Rechnung
        # **Spannung am Original ohne Lauf** (Knopf, 16.11.2026): das Feld und der Schlüssel der
        # Aufgabe, für die es gerechnet ist. Passt der Schlüssel nicht mehr (anderes Bauteil, andere
        # Last), gilt es nicht; der Zwischenspeicher kann es trotzdem noch haben.
        self._original_werk: OriginalWerk | None = None
        self._original_alleine: tuple[str, dict] | None = None
        self._ergebnisnetz: Path | None = None
        self._ergebnisnetz_optimiert: Path | None = None
        self._spannungsdatei: Path | None = None
        self._verformungsfeld: Verformungsfeld | None = None
        self._schwingungsfeld: Schwingungsfeld | None = None
        self._knickfeld: Knickfeld | None = None
        self._bruchgefahr: Bruchgefahr | None = None
        self._schwingungsbild: Schwingungsbild | None = None
        self._schwinger = Schwinger(self._schwingung_weiter, self)
        self._seiten: set[QtWidgets.QDialog] = set()
        self._kalibrierung: Kalibrierung | None = None
        # Was der Planer gemessen hat. Leer heisst: noch nicht kalibriert.
        self._messpunkte: list = []
        # Was angeklickt wurde und noch nicht in der Datei steht.
        self._neue: list[tuple] = []
        # Vorschau und Drehringe, solange der Markierdialog offen ist (`_frage_mit_bild`)
        self._markierbild: Markierbild | None = None
        self._achsdialog: FliehkraftDialog | None = None
        """Das Fenster der Fliehkraft, solange es neben dem Bild auf die Drehachse wartet."""
        # Ringwinkel je Kraft (Name), damit ein zweites Drehen dort weiterzählt, wo man aufhörte
        self._kraftwinkel: dict[str, tuple] = {}
        self._symmetriefenster: Symmetriefenster | None = None
        self._bettfenster: Bettfenster | None = None
        # Wartet im Markiermodus auf die erste Fläche
        self._auswahlfenster: Auswahlfenster | None = None
        # Die Flächen des offenen Markierdialogs
        self._auswahl: OffeneAuswahl | None = None
        self._sammlung: list[Stelle] = []
        # Strg loslassen nach dem Sammeln öffnet das Fenster für die Definition (`eventFilter`)
        _app = QtWidgets.QApplication.instance()
        if _app is not None:
            _app.installEventFilter(self)
        # **Der Materialentwurf.** `None` heisst: Es gilt, was in der
        # Profildatei steht. Alles andere ist ein geaenderter, aber noch
        # **nicht geschriebener** Satz Werte. Gerechnet wird nie mit ihm
        # -- erst 'Profil speichern' macht ihn zur Wahrheit. Sonst haette
        # die Konfigurationsdatei einen Profilnamen genannt und das
        # Fenster mit anderen Zahlen gerechnet.
        self._material_entwurf = None
        # **Das Projekt.** `None`: eine alte Konfigurationsdatei oder ein neuer Entwurf. Sonst die
        # Projektdatei (.sopt) und das, was `oeffne_projekt` entpackt hat; `self.pfad` zeigt dann
        # auf die entpackte Konfiguration im Arbeitsordner.
        self._projektdatei: Path | None = None
        self._projekt: pdatei.Geoeffnet | None = None
        self._lose_laeufe: list[Path] = []
        """Läufe dieses Entwurfs, solange er keine Projektdatei hat; das Speichern nimmt sie mit."""
        self._maschine_name: str | None = None
        self._optimierung_name: str | None = None
        # Ungespeicherte Aenderungen (Stern im Titel, Frage beim Schliessen).
        self._geaendert = False
        self._veraltet_wert = False

        from voxwerk.ui.qt.ablage import oeffne_ablage

        self._einstellungen = oeffne_ablage()
        gemerkt = self._einstellungen.value("sprache", "de")
        # **Gebaut wird auf Deutsch**, umgeschaltet erst danach (unten): Der Übersetzer merkt sich
        # die Texte beim Bauen als Urtexte. Wer auf Englisch startete, bekam sonst englische
        # Urtexte, und zurück auf Deutsch fand der Katalog an diesen Stellen nichts (27.11.2026).
        setze_sprache("de")
        getrennt = self._einstellungen.value("dezimaltrennzeichen", zahlen.WIE_SPRACHE)
        if getrennt in zahlen.TRENNER:
            zahlen.setze_einstellung(str(getrennt))
        self._einheiten = self._gemerkte_einheiten()
        self._darstellung = darstellung_modul.aus_ablage(
            {
                k: self._einstellungen.value(f"darstellung/{k}")
                for k in darstellung_modul.zu_ablage(darstellung_modul.Darstellung())
            }
        )
        gemerkt_fenster = self._einstellungen.value("fenster_geometrie")
        if gemerkt_fenster is not None:
            self.restoreGeometry(gemerkt_fenster)

        self._baue_menue()
        self._baue_arbeitsfelder()
        from voxwerk.ui.qt.varianten import Arbeitsoberflaeche

        self._arbeitsoberflaeche = Arbeitsoberflaeche(self, self._baue_ansicht())
        self.setCentralWidget(self._arbeitsoberflaeche.modern)
        # **Erst bauen, dann uebersetzen.** Der Uebersetzer liest die
        # deutschen Urtexte aus dem fertigen Fenster; vorher gaebe es
        # nichts zu lesen.
        self._uebersetzer = Uebersetzer(self)
        if gemerkt in SPRACHEN:
            setze_sprache(str(gemerkt))
        stelle_qt_um()
        self._uebersetzer.anwenden()
        # Erst nach der Sprache: Vorher blieb sie beim Start auf Englisch deutsch (Audit 3.3).
        self.statusBar().showMessage(uebersetze("Es ist kein Bauteil geladen."))
        anwendung = QtWidgets.QApplication.instance()
        if anwendung is not None:
            self._dialoguebersetzer = DialogUebersetzer(self)
            anwendung.installEventFilter(self._dialoguebersetzer)
        self._uebersetze_meldungen()
        self._trennzeichen_anwenden()
        self._setze_bedienbar(False)
        if pfad is not None:
            self.oeffne(Path(pfad))
        self._arbeitsoberflaeche.beschrifte_neu()

    def _uebersetze_meldungen(self) -> None:
        """Die Statuszeile zeigt jeden Text in der eingestellten Sprache.

        Dorthin gehen Sätze mit Werten (etwa vorgemerkte Markierungen), die an
        über hundert Stellen entstehen. Übersetzt wird hier an der Anzeige, nicht an jeder Stelle
        (`uebersetze` erkennt die Sätze an ihren Vorlagen, Nutzer 27.11.2026: alles auf Englisch).
        """
        # Die Methode der Klasse erst beim Aufruf nachschlagen, nicht beim Start merken: Wer sie
        # später an der Klasse ersetzt (Tests), soll erreicht werden.
        leiste = self.statusBar()

        def zeige_uebersetzt(text: str, dauer: int = 0) -> None:
            type(leiste).showMessage(leiste, uebersetze(text), dauer)

        leiste.showMessage = zeige_uebersetzt  # type: ignore[method-assign]

    @property
    def _veraltet(self) -> bool:
        """Die Voxelisierung ist nicht auf dem Stand des Dialogs.

        Jede Aenderung, die das setzt, ist zugleich eine **ungespeicherte Aenderung** des Projekts.
        """
        return self._veraltet_wert

    @_veraltet.setter
    def _veraltet(self, wert: bool) -> None:
        self._veraltet_wert = bool(wert)
        if wert:
            self._aenderung()

    def _aenderung(self) -> None:
        """Merkt eine ungespeicherte Aenderung und setzt den Stern in den Titel."""
        if self.konfiguration is None or self._geaendert:
            return
        self._geaendert = True
        self._aktualisiere_titel()

    def _aktualisiere_titel(self) -> None:
        if self._projektdatei is not None:
            name = self._projektdatei.stem
        elif self.pfad is not None:
            name = self.pfad.stem
        else:
            name = ""
        stern = "*" if self._geaendert else ""
        im_projekt = self._projektdatei is not None
        self._laeufe_aktion.setEnabled(im_projekt)
        self._archiv_aktion.setEnabled(im_projekt)
        self.setWindowTitle(f"{NAME} - {name}{stern}" if name else NAME)

    # ----------------------------------------------------------------- #
    # Aufbau
    # ----------------------------------------------------------------- #

    def _baue_menue(self) -> None:
        datei = self.menuBar().addMenu("&Datei")

        # **Der Einstieg für ein neues Bauteil.** Bis zum 24.10.2026 gab
        # es ihn nicht: Das Menü kannte nur "Öffnen" mit dem Filter
        # `*.yaml`, und wer anfangen wollte, musste die Konfiguration von
        # Hand schreiben. Gemeldet vom Nutzer beim ersten Durchklicken.
        neu = QtGui.QAction("&Neu aus 3D-Modell ...", self)
        neu.setShortcut(QtGui.QKeySequence.StandardKey.New)
        neu.triggered.connect(self._neu_aus_modell)
        datei.addAction(neu)

        oeffnen = QtGui.QAction("&Öffnen ...", self)
        oeffnen.setShortcut(QtGui.QKeySequence.StandardKey.Open)
        oeffnen.triggered.connect(self._oeffnen_waehlen)
        datei.addAction(oeffnen)

        self._zuletzt_menue = datei.addMenu("&Zuletzt geöffnet")
        self._baue_zuletzt_menue()

        self._speichern = QtGui.QAction("&Speichern", self)
        self._speichern.setShortcut(QtGui.QKeySequence.StandardKey.Save)
        self._speichern.triggered.connect(self._speichern_jetzt)
        datei.addAction(self._speichern)
        self._speichern_unter_aktion = QtGui.QAction("Speichern &unter ...", self)
        self._speichern_unter_aktion.setShortcut(QtGui.QKeySequence.StandardKey.SaveAs)
        self._speichern_unter_aktion.triggered.connect(self._speichern_unter)
        datei.addAction(self._speichern_unter_aktion)
        self._bauteil_ersetzen_aktion = QtGui.QAction("&Bauteil ersetzen ...", self)
        self._bauteil_ersetzen_aktion.setEnabled(False)
        self._bauteil_ersetzen_aktion.triggered.connect(self._bauteil_ersetzen)
        datei.addAction(self._bauteil_ersetzen_aktion)
        self._laeufe_aktion = QtGui.QAction("&Läufe ...", self)
        self._laeufe_aktion.setEnabled(False)
        self._laeufe_aktion.triggered.connect(self._laeufe_zeigen)
        self._archiv_aktion = QtGui.QAction("Als &Archiv exportieren ...", self)
        self._archiv_aktion.setEnabled(False)
        self._archiv_aktion.triggered.connect(self._archiv_exportieren)
        datei.addAction(self._archiv_aktion)

        # Konzept, "Ergebnis": "3D-Ansicht, Kennzahlen vorher und nachher,
        # Warnungen, **STL-Export**". Die Datei schreibt der Lauf ohnehin in
        # seinen Ergebnisordner -- nur findet sie dort niemand, der nicht
        # weiss, wo der liegt.
        self._exportieren = QtGui.QAction("Ergebnis &exportieren ...", self)
        self._exportieren.setEnabled(False)
        self._exportieren.triggered.connect(self._ergebnis_exportieren)
        # STEP nur auf Wunsch: Der Export dauert (etwa eine Minute bei 24.000
        # Dreiecken) und schreibt eine große Datei. Der STL-Export daneben
        # kopiert nur das fertige Netz.
        self._step_exportieren = QtGui.QAction("Ergebnis als &STEP exportieren ...", self)
        self._step_exportieren.setEnabled(False)
        self._step_exportieren.triggered.connect(self._ergebnis_als_step_exportieren)
        self._stepwerk: StepWerk | None = None
        self._step_laeuft = False
        self._step_danach: tuple = ()

        # Updates (Nutzer, 29.11. und 06.12.2026): von Hand hier, still beim Start, wenn das
        # Programm aus dem Setup installiert ist. Arbeit und Gründe: ui/qt/aktualisieren.py.
        datei.addSeparator()
        self._aktualisierer = Aktualisierer(self)
        self._update_aktion = QtGui.QAction("Nach &Updates suchen ...", self)
        self._update_aktion.triggered.connect(lambda: self._aktualisierer.pruefe(still=False))
        datei.addAction(self._update_aktion)
        self._aktualisierer.pruefe_beim_start()

        datei.addSeparator()
        schliessen = QtGui.QAction("Schlie&ssen", self)
        schliessen.triggered.connect(self.close)
        datei.addAction(schliessen)

        # **Sprache und Zahlenschreibweise sind Einstellungen des
        # Nutzers, nicht des Projekts.** Sie gehoeren deshalb nicht in
        # die Konfigurationsdatei -- die beschreibt ein Bauteil --
        # sondern in die Ablage, die Qt dafuer vorsieht, und gelten
        # dann fuer jedes Projekt. Beide stehen in **einem** Dialog;
        # ein Menue je Schalter waere eine Leiste voller Menues.
        menue = self.menuBar().addMenu("&Einstellungen")
        self._einstellungen_oeffnen = QtGui.QAction("&Einstellungen ...", self)
        self._einstellungen_oeffnen.triggered.connect(self._einstellungen_aendern)
        menue.addAction(self._einstellungen_oeffnen)

    def _baue_arbeitsfelder(self) -> None:
        self._bauteil = QtWidgets.QLabel("—")
        self._bauteil.setWordWrap(True)
        # Die Arbeitsoberfläche verteilt die Zeilen dieser Form auf Rechnen und Ergebnis.
        optimierung = self._baue_optimierung()
        optimierung.setParent(self)
        optimierung.hide()
        self._baue_drucker()
        self._baue_material()
        self._warnfeld = QtWidgets.QLabel("")
        self._warnfeld.setWordWrap(True)
        self._warnfeld.setProperty("rolle", "warnung")
        self._hinweisfeld = QtWidgets.QLabel("")
        self._hinweisfeld.setWordWrap(True)
        self._hinweisfeld.setProperty("rolle", "hinweis")
        self._zahl_warnungen = 0
        self._meldungen: tuple[Sequence[str], Sequence[str], bool] = ((), (), False)
        self._balken = QtWidgets.QProgressBar()
        self._balken.hide()
        self._baue_knoepfe()

    def _baue_optimierung(self) -> Klappbereich:
        # Versteckt: Die Arbeitsoberfläche verteilt seine Zeilen, eine Kopfzeile sieht niemand
        # (Audit B39, 05.12.2026: die Zusammenfassung wurde trotzdem bei jeder Änderung gebaut).
        bereich = Klappbereich("Optimierung", lambda: "", offen=True)

        # **Modus** (isotroper Modus, 15.11.2026): anisotrop (FDM-3D-Druck) oder isotrop
        # (Nicht-FDM). Im isotropen Modus gibt es keine Druckeinstellungen; das Material ist ein
        # isotroper Werkstoff. Die Kennung `fdm` bleibt (Dateien, Konfiguration); nur der Menütext
        # sagt mehr.
        self._modus = QtWidgets.QComboBox()
        uebersetzter_eintrag(self._modus, "Anisotrop (FDM-3D-Druck)", "fdm")
        uebersetzter_eintrag(self._modus, "Isotrop (kein Druckverfahren)", "isotrop")
        self._modus.activated.connect(self._modus_gewaehlt)
        bereich.zeile("Modus", self._modus)

        # **Bibliothek:** Voxelgroesse, Ziel und die Einstellungen darunter lassen sich als Eintrag
        # speichern und in jedem Projekt aufrufen.
        self._optimierungswahl = QtWidgets.QComboBox()
        uebersetzter_eintrag(self._optimierungswahl, "(aus dem Projekt)")
        self._optimierungswahl.currentTextChanged.connect(self._optimierung_gewaehlt)
        self._einstellungsbefehle, (self._aktion_opt_speichern, self._aktion_opt_loeschen) = (
            menueknopf(
                "Einstellung speichern oder löschen",
                (
                    ("Einstellung speichern ...", self._optimierung_speichern),
                    ("Einstellung löschen", self._optimierung_loeschen),
                ),
            )
        )
        self._aktion_opt_loeschen.setEnabled(False)
        bereich.zeile(
            "Einstellung", nebeneinander(self._optimierungswahl, self._einstellungsbefehle)
        )

        self._voxel = Schieber(
            EinheitenFeld(
                "laenge",
                self._einheiten.einheit("laenge"),
                1.0 / SCHIEBER_JE_MM,
                KLEINSTE_KANTE_MM,
                VOXEL_MAX_MM,
            ),
            SCHIEBER_JE_MM,
            int(KLEINSTE_KANTE_MM * SCHIEBER_JE_MM),
            200,
        )
        self._voxel.valueChanged.connect(self._voxel_geaendert)
        bereich.zeile("Voxelgröße", self._voxel.zeile)

        self._voxeltext = Umbruchtext("—")
        bereich.zeile("", self._voxeltext)

        # Konzept: "darunter die geschaetzte Rechenzeit aus dem
        # Kalibrierlauf des Planers". Sie laesst sich nicht ausrechnen, nur
        # messen -- deshalb ein Knopf und nicht bei jedem Zug am Schieber.
        self._zeittext = Umbruchtext("Rechenzeit: noch nicht gemessen.")
        self._zeittext.setProperty("rolle", "hinweis")
        bereich.zeile("", self._zeittext)

        self._knopf_kalibrieren = QtWidgets.QPushButton("Kalibrieren")
        self._knopf_kalibrieren.setToolTip(
            "Misst an zwei Voxelgrößen, damit der Schieber eine Rechenzeit zeigen kann."
        )
        self._knopf_kalibrieren.clicked.connect(self._kalibrieren)
        bereich.zeile("", self._knopf_kalibrieren)

        prozentfeld = QtWidgets.QDoubleSpinBox()
        prozentfeld.setDecimals(0)
        prozentfeld.setSuffix(" %")
        # **So leicht wie möglich** (Nutzer, 30.12.2026): Das Programm sucht die Reduktion selbst
        # (`voxwerk/leichtsuche.py`).
        self._zielart = QtWidgets.QComboBox()
        uebersetzter_eintrag(self._zielart, "Gewichtsreduktion festlegen", "fest")
        uebersetzter_eintrag(self._zielart, "So leicht wie möglich", "leicht")
        self._zielart.setToolTip(
            "„So leicht wie möglich“: Das Programm sucht die größte Gewichtsreduktion, bei der das "
            "Bauteil die Festigkeit mit Sicherheitsfaktor und deine Verformungsgrenze einhält. "
            "Dafür rechnet es bis zu vier ganze Läufe hintereinander, das dauert entsprechend "
            "länger. Jede Runde bleibt als eigener Lauf erhalten."
        )
        self._zielart.currentIndexChanged.connect(self._zielart_geaendert)
        bereich.zeile("Ziel", self._zielart)

        self._reduktion = Schieber(prozentfeld, 1, 5, 95)
        self._reduktion.setValue(60)
        self._reduktion.valueChanged.connect(self._reduktion_geaendert)
        bereich.zeile("Gewichtsreduktion", self._reduktion.zeile)

        self._ausgangsmasse = QtWidgets.QLabel("—")
        bereich.zeile("Ausgangsmasse", self._ausgangsmasse)

        # Konzept: "als Eingabe in Gramm oder Kilogramm". Ein Bauteil von
        # 2,4 kg in Gramm zu tippen ist moeglich, aber nicht das, was jemand
        # tut, der die Masse in kg im Kopf hat.
        self._zielmasse = EinheitenFeld(
            "masse",
            self._einheiten.einheit("masse"),
            MASSE_AUFLOESUNG_T,
            0.0001 * eh.GRAMM_IN_T,
            1e7 * eh.GRAMM_IN_T,
        )
        self._zielmasse.valueChanged.connect(self._zielmasse_geaendert)
        self._masseneinheit = QtWidgets.QComboBox()
        self._masseneinheit.addItems(eh.namen("masse"))
        self._masseneinheit.setCurrentText(self._einheiten.masse)
        self._masseneinheit.currentTextChanged.connect(self._einheit_gewechselt)
        reihe = QtWidgets.QHBoxLayout()
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addWidget(self._zielmasse)
        reihe.addWidget(self._masseneinheit)
        huelle = QtWidgets.QWidget()
        huelle.setLayout(reihe)
        bereich.zeile("Zielmasse", huelle)

        self._bauteilmasse = Umbruchtext("—")
        bereich.zeile("erwartetes Bauteil", self._bauteilmasse)

        # **Verformungsgrenze** (Nutzer, 23.12.2026): eine Bedingung der Optimierung, geprüft wird
        # sie am fertigen Netz. Deshalb nur mit dem Nachweis.
        self._verformung_an = QtWidgets.QCheckBox("Verformung begrenzen")
        self._verformung_an.setToolTip(
            "Die Optimierung verteilt das Material so, dass sich die Flächen mit Kräften oder "
            "Punktmassen höchstens so weit verschieben. Das gilt für jeden Lastfall. Geprüft wird "
            "am fertigen Bauteil, das braucht den Nachweis am fertigen Netz. Die Gewichtsreduktion "
            "bleibt, wie du sie einstellst."
        )
        self._verformung_mm = EinheitenFeld(
            "laenge", self._einheiten.einheit("laenge"), 0.001, 0.001, 1000.0
        )
        self._verformung_mm.setze_intern(VERFORMUNG_STANDARD_MM)
        self._verformung_mm.setToolTip(
            "So weit dürfen sich die belasteten Flächen verschieben. Der Bericht eines Laufs nennt "
            "die Verformung deines Bauteils ohne Grenze."
        )
        self._verformung_mm.setEnabled(False)
        self._verformung_an.toggled.connect(self._zeige_original_schalter)
        self._verformung_an.toggled.connect(self._extras_geaendert)
        self._verformung_an.toggled.connect(self._volle_verformung_rechnen)
        self._verformung_mm.valueChanged.connect(self._extras_geaendert)
        reihe = QtWidgets.QHBoxLayout()
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addWidget(self._verformung_an)
        reihe.addWidget(self._verformung_mm, 1)
        huelle = QtWidgets.QWidget()
        huelle.setLayout(reihe)
        bereich.zeile("", huelle)
        self._volltext = Umbruchtext("")
        self._volltext.setProperty("rolle", "hinweis")
        self._verformung_mm.valueChanged.connect(self._zeige_volltext)
        bereich.zeile("", self._volltext)

        # **Was der Lauf ausserdem braucht** (gehoert zur Optimierungseinstellung, nicht
        # zum Bauteil):
        # die Iterationsgrenze (0: Voreinstellung des Programms), ob bei ueberschrittener Festigkeit
        # nachgerechnet wird und ob der Nachweis am Netz laeuft.
        self._iterationen = QtWidgets.QSpinBox()
        self._iterationen.setRange(0, 100000)
        self._iterationen.setSpecialValueText("Voreinstellung")
        self._iterationen.setKeyboardTracking(False)
        self._iterationen.valueChanged.connect(self._extras_geaendert)
        bereich.zeile("Iterationsgrenze", self._iterationen)

        # **Glättung** (Roadmap 1.3): Zahl der Taubin-Schritte am Ende des Laufs. Mehr Schritte
        # runden den Treppeneffekt stärker ab, machen aber dünne Stege dünner. Gespeichert
        # wird sie in `experte.glaettungsschritte` der Konfiguration (und damit im Projekt).
        self._glaettung = QtWidgets.QSpinBox()
        self._glaettung.setRange(0, GLAETTUNG_MAX)
        self._glaettung.setValue(GLAETTUNG_STANDARD)
        self._glaettung.setKeyboardTracking(False)
        self._glaettung.setToolTip(
            "Taubin-Schritte, die das Netz am Ende glätten (0 = keine). Voreinstellung 10."
        )
        self._glaettung.valueChanged.connect(self._glaettung_geaendert)
        bereich.zeile("Glättung (Schritte)", self._glaettung)
        self._glaettungstext = Umbruchtext("")
        bereich.zeile("", self._glaettungstext)
        # **Rundung** (Nutzer, 28.11.2026): Breite der Feldglättung vor der Isofläche, in Zehnteln
        # einer Voxelkante. Gespeichert in `experte.feldglaettung_voxel`.
        self._feldglaettung = self._rundungsschieber()
        self._feldglaettung.setValue(int(round(FELDGLAETTUNG_STANDARD * FELDGLAETTUNG_JE_VOXEL)))
        self._feldglaettung.setPageStep(5)
        self._feldglaettung.setToolTip(
            "Wie stark das Bauteil vor dem Netz gerundet wird. Mehr Rundung wirkt organischer, "
            "kann aber kleine Überhänge an Kanten erzeugen. Voreinstellung 1,5 Voxelkanten."
        )
        self._feldglaettung.feld.setToolTip(self._feldglaettung.toolTip())
        self._feldglaettung.valueChanged.connect(self._feldglaettung_geaendert)
        bereich.zeile("Rundung", self._feldglaettung.zeile)
        self._feldglaettung_anzeige = Umbruchtext("")
        bereich.zeile("", self._feldglaettung_anzeige)
        # Derselbe Schieber noch einmal für den Reiter Rechnen (Nutzer, 05.12.2026): Die Rundung
        # legt man vor dem Lauf fest. Er stellt nur `_feldglaettung`; gespeichert wird von dort.
        self._feldglaettung_rechnen = self._rundungsschieber()
        self._feldglaettung_rechnen.setValue(self._feldglaettung.value())
        self._feldglaettung_rechnen.setPageStep(self._feldglaettung.pageStep())
        self._feldglaettung_rechnen.setToolTip(self._feldglaettung.toolTip())
        self._feldglaettung_rechnen.feld.setToolTip(self._feldglaettung.toolTip())
        self._feldglaettung_rechnen.valueChanged.connect(self._feldglaettung.setValue)
        bereich.zeile("Rundung", self._feldglaettung_rechnen.zeile)
        self._feldglaettung_anzeige_rechnen = Umbruchtext("")
        bereich.zeile("", self._feldglaettung_anzeige_rechnen)
        self._voxel.valueChanged.connect(self._zeige_feldglaettung)
        self._zeige_feldglaettung()
        # **Neu fertigstellen** (28.11.2026): Rundung und Glättung wirken erst nach der
        # Optimierung. Der Knopf macht aus dem gezeigten Lauf einen neuen, ohne neu zu optimieren.
        self._knopf_neu_fertig = QtWidgets.QPushButton("Neu fertigstellen")
        self._knopf_neu_fertig.setToolTip(
            "Macht aus dem gezeigten Lauf einen neuen mit der eingestellten Rundung und Glättung, "
            "ohne neu zu optimieren: Netz, Prüfungen und Bericht werden neu erstellt."
        )
        self._knopf_neu_fertig.setEnabled(False)
        self._knopf_neu_fertig.clicked.connect(self._neu_fertigstellen)
        bereich.zeile("", self._knopf_neu_fertig)
        self._nachrechnung_an = QtWidgets.QCheckBox("Bei überschrittenen Grenzen nachfragen")
        self._nachrechnung_an.setToolTip(
            "Hält die Festigkeit oder deine Verformungsgrenze nicht, fragt das Programm nach dem "
            "Lauf, ob ab diesem Ergebnis weitergerechnet werden soll, wenn nötig mit einer "
            "geringeren Gewichtsreduktion. Die empfohlene Reduktion ist eine Schätzung; du kannst "
            "sie ändern."
        )
        self._nachrechnung_an.setChecked(True)
        self._nachrechnung_an.toggled.connect(self._extras_geaendert)
        bereich.zeile("", self._nachrechnung_an)
        self._nachweis_an = QtWidgets.QCheckBox("Nachweis am fertigen Netz")
        self._nachweis_an.setChecked(True)
        self._nachweis_an.toggled.connect(self._extras_geaendert)
        self._nachweis_an.toggled.connect(self._volle_verformung_rechnen)
        bereich.zeile("", self._nachweis_an)
        # **Resonanzfrequenzen** (Nutzer, 22.12.2026): kosten zusätzliche Lösungen am Netz des
        # Nachweises, deshalb aus, bis man sie will.
        self._resonanz_an = QtWidgets.QCheckBox("Resonanzfrequenzen berechnen")
        self._resonanz_an.setToolTip(
            "Berechnet nach dem Nachweis, in welchen Frequenzen das fertige Bauteil von selbst "
            "schwingt. Lager und Punktmassen zählen mit. Danach gibt es die Ansicht "
            "„Resonanzfrequenzen“, in der du die Bewegung siehst. Braucht den Nachweis am "
            "fertigen Netz und kostet zusätzliche Zeit."
        )
        self._resonanz_anzahl = QtWidgets.QSpinBox()
        self._resonanz_anzahl.setRange(1, RESONANZEN_MAX)
        self._resonanz_anzahl.setValue(RESONANZEN_STANDARD)
        self._resonanz_anzahl.setToolTip(
            "Anzahl der Frequenzen, von der niedrigsten an. Mehr Frequenzen kosten mehr Zeit."
        )
        # Statt der Anzahl eine Frequenz (Nutzer, 22.12.2026): Oft zählt nur, was unter der
        # höchsten Motordrehzahl liegt.
        self._resonanz_art = QtWidgets.QComboBox()
        for text in ("Anzahl", "alle bis"):
            uebersetzter_eintrag(self._resonanz_art, text, text)
        self._resonanz_art.setToolTip(
            "„Anzahl“: so viele, von der niedrigsten an. „alle bis“: alle bis zu dieser Frequenz, "
            "höchstens 20. Für einen Motor ist die Frequenz die Drehzahl geteilt durch 60."
        )
        self._resonanz_bis = QtWidgets.QDoubleSpinBox()
        self._resonanz_bis.setDecimals(0)
        self._resonanz_bis.setRange(1.0, RESONANZ_BIS_MAX_HZ)
        self._resonanz_bis.setSuffix(" Hz")
        self._resonanz_bis.setValue(RESONANZ_BIS_STANDARD_HZ)
        self._resonanz_bis.setToolTip("500 Hz entsprechen einem Motor mit 30.000 U/min.")
        self._resonanz_zeile = QtWidgets.QWidget()
        senkrecht = QtWidgets.QVBoxLayout(self._resonanz_zeile)
        senkrecht.setContentsMargins(0, 0, 0, 0)
        senkrecht.addWidget(self._resonanz_an)
        reihe = QtWidgets.QHBoxLayout()
        senkrecht.addLayout(reihe)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addSpacing(18)
        reihe.addWidget(self._resonanz_art)
        reihe.addWidget(self._resonanz_anzahl, 1)
        reihe.addWidget(self._resonanz_bis, 1)
        self._resonanz_bis.hide()
        self._resonanz_art.currentIndexChanged.connect(self._zeige_original_schalter)
        self._resonanz_art.currentIndexChanged.connect(self._extras_geaendert)
        self._resonanz_bis.valueChanged.connect(self._extras_geaendert)
        self._resonanz_an.toggled.connect(self._extras_geaendert)
        self._resonanz_an.toggled.connect(self._zeige_original_schalter)
        self._resonanz_anzahl.valueChanged.connect(self._extras_geaendert)
        bereich.zeile("", self._resonanz_zeile)
        self._knicken_an = QtWidgets.QCheckBox("Knicken prüfen")
        self._knicken_an.setToolTip(
            "Berechnet nach dem Nachweis je Lastfall, beim Wievielfachen der Last das fertige "
            "Bauteil seitlich wegknickt. Das kann bei dünnen Streben unter Druck passieren, obwohl "
            "die Festigkeit reicht. Danach gibt es die Ansicht „Knicken“. Braucht den Nachweis am "
            "fertigen Netz und kostet zusätzliche Zeit je Lastfall."
        )
        self._knicken_an.toggled.connect(self._extras_geaendert)
        bereich.zeile("", self._knicken_an)
        # **Spannung am Original** (16.11.2026): die zweite Netzrechnung, nur für die Ansicht
        # „Spannung Original“. Sie kostet etwa so viel wie der Nachweis am optimierten Teil.
        self._original_an = QtWidgets.QCheckBox("Originalspannung beim nächsten Lauf prüfen")
        # Aus: Die zweite Netzrechnung kostete am Wandwinkel 13 von 21 Minuten nach der
        # Optimierung (Messung 24.11.2026) und dient nur der Ansicht. Der Knopf darunter rechnet
        # sie auf Wunsch, einmal; danach kommt sie aus dem Zwischenspeicher.
        self._original_an.setChecked(False)
        self._original_an.setToolTip(
            "Rechnet das voll gefüllte Teil am Netz, für die Ansicht „Spannung Original“. "
            "Kostet mehr Zeit als der Nachweis selbst (am Wandwinkel 13 Minuten, der Nachweis "
            "5) und ändert keine Zahl des Nachweises. Abgewählt (Voreinstellung) fehlt die "
            "Ansicht „Spannung Original“, bis man sie mit dem Knopf darunter rechnen lässt."
        )
        self._original_an.toggled.connect(self._extras_geaendert)
        self._nachweis_an.toggled.connect(self._zeige_original_schalter)
        bereich.zeile("", self._original_an)
        self._knopf_original = QtWidgets.QPushButton("Spannung am Original jetzt rechnen ...")
        self._knopf_original.setToolTip(
            "Rechnet das voll gefüllte Teil mit den eingestellten Lagern und Lasten am Netz, "
            "ohne Optimierung, vor oder nach dem Lauf. Danach gibt es die Ansicht "
            "„Spannung Original“."
        )
        self._knopf_original.clicked.connect(self._original_jetzt_rechnen)
        bereich.zeile("", self._knopf_original)
        self._zeige_original_schalter()

        self._optimierung = bereich
        return bereich

    def _baue_drucker(self) -> Klappbereich:
        bereich = Klappbereich("Drucker", self._kurz_drucker)

        # Konzept, M7: "Der Nutzer bestätigt oder legt die Ausrichtung
        # selbst fest." Markieren liess sich eine Bettflaeche schon; womit
        # gerechnet wird, stand aber fest in der Datei.
        self._lage = QtWidgets.QComboBox()
        self._lage.currentIndexChanged.connect(self._lage_gewaehlt)
        bereich.zeile("Bauteillage", self._lage)

        self._druckerprofil = QtWidgets.QComboBox()
        uebersetzter_eintrag(self._druckerprofil, "(aus der Datei)")
        self._druckerprofil.currentTextChanged.connect(self._druckerprofil_gewaehlt)
        self._maschinenbefehle, (self._aktion_masch_speichern, self._aktion_masch_loeschen) = (
            menueknopf(
                "Maschine speichern oder löschen",
                (
                    ("Maschine speichern ...", self._maschine_speichern),
                    ("Maschine löschen", self._maschine_loeschen),
                ),
            )
        )
        self._aktion_masch_loeschen.setEnabled(False)
        bereich.zeile("Maschine", nebeneinander(self._druckerprofil, self._maschinenbefehle))

        self._schichthoehe = self._laenge(0.01, 5.0, 2)
        # Von der Waagerechten wie Bambu Studio, OrcaSlicer, PrusaSlicer (Nutzer, 05.12.2026);
        # intern von der Senkrechten, siehe anzeigewinkel.
        self._winkel = self._zahl(" Grad", 0.0, 90.0, 1)
        self._winkel.setToolTip(
            "Ab welchem Winkel eine Unterseite ohne Stützen druckbar ist, gemessen von der "
            "Waagerechten wie in Bambu Studio, OrcaSlicer und PrusaSlicer (dort "
            "„Schwellenwinkel“). Flachere Unterseiten gelten als Überhang. 0 = aus, 90 = nur "
            "senkrechte Wände. Cura misst von der Senkrechten: dort 90 minus diesen Wert."
        )
        self._bruecke = self._laenge(0.0, 500.0, 1)
        self._durchmesser = self._laenge(0.01, 100.0, 2)
        # **Wände** (docs/archiv/vorschlag_wandbreite.md): Wandzahl je Seite und Wandbreite
        # bestimmen die Mindestdicke 2 * Zahl * Breite. Wer den Durchmesser selbst
        # eintippt, gibt die Herkunft auf (Wand None).
        self._wandzahl = QtWidgets.QSpinBox()
        self._wandzahl.setRange(2, 20)
        self._wandzahl.setValue(2)
        self._wandzahl.setToolTip("Wände je Seite; eine einzelne Wand trägt kaum (mindestens 2).")
        self._wandbreite = self._laenge(0.05, 5.0, 2)
        self._wandbreite.blockSignals(True)
        self._wandbreite.setze_intern(0.45)
        self._wandbreite.blockSignals(False)
        self._wand_gilt = True
        self._wandzahl.valueChanged.connect(self._wand_geaendert)
        self._wandbreite.valueChanged.connect(self._wand_geaendert)
        self._durchmesser.valueChanged.connect(self._durchmesser_getippt)
        bereich.zeile("Schichthöhe", self._schichthoehe)
        # **Haken** (Konzept, "Haken Brücke/Support"): Support aus = der
        # Überhangfilter entfällt (schneller); Brücke aus = die Brückenprüfung am
        # Netz lässt keine Brücke zu. Ohne Haken bei Support hat das Brückenfeld keine Wirkung.
        self._stuetzmodus = QtWidgets.QComboBox()
        for code, name in STUETZMODI.items():
            uebersetzter_eintrag(self._stuetzmodus, name, code)
        self._stuetzmodus.setToolTip(
            uebersetze("Druckvorgabe für diesen Lauf. Stützstrukturen erzeugt der Slicer.")
        )
        self._bruecke_an = QtWidgets.QCheckBox("Brücken berücksichtigen")
        self._bruecke_an.setToolTip("Aus: Brücken zählen nicht als gestützt (Länge 0).")
        self._bruecke_an.setChecked(True)
        self._stuetzmodus.currentIndexChanged.connect(self._vorgaben_geaendert)
        self._bruecke_an.toggled.connect(self._vorgaben_geaendert)
        bereich.zeile("Stützmodus", self._stuetzmodus)
        bereich.zeile("Überhangwinkel", self._winkel)
        bereich.zeile("Brücken", self._bruecke_an)
        bereich.zeile("Brückenlänge", self._bruecke)
        # Haken Mindestdicke (Nutzer, 14.11.2026): aus = keine Forderung, die Messung und die
        # Hinweise entfallen; es gibt dort keinen Dichtefilter und keine Mindestgröße.
        self._dicke_an = QtWidgets.QCheckBox("Mindestdicke berücksichtigen")
        self._dicke_an.setToolTip(
            "Aus: keine Forderung. Messung und Hinweise zur Mindestdicke entfallen; der Filter "
            "rechnet mit der kleinsten Größe, die das Gitter trägt (3 Voxel)."
        )
        self._dicke_an.setChecked(True)
        self._dicke_an.toggled.connect(self._vorgaben_geaendert)
        bereich.zeile("Mindestdicke", self._dicke_an)
        bereich.zeile("Wände je Seite", self._wandzahl)
        bereich.zeile("Wandbreite", self._wandbreite)
        bereich.zeile("kleinster Durchmesser XY", self._durchmesser)
        self._drucker = bereich
        return bereich

    def _baue_material(self) -> Klappbereich:
        bereich = Klappbereich("Material", self._kurz_material)
        self._materialmenue = QtWidgets.QMenu(self)
        self._materialmenue.aboutToShow.connect(self._materialmenue_fuellen)
        self._materialauswahl = QtWidgets.QPushButton()
        self._materialauswahl.setObjectName("materialauswahl")
        self._materialauswahl.setMinimumHeight(34)
        self._materialauswahl.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed
        )
        self._materialauswahl.setMenu(self._materialmenue)
        self._materialauswahl.setText("Material auswählen ...")
        # Konzept: "Profildatei **oder Material-Dialog der GUI**". Die uebrigen fuenfzehn Werte
        # passen nicht in den schmalen Dialog; "Werte ändern" oeffnet die Maske dafuer.
        (
            self._materialbefehle,
            (self._aktion_material_hinzufuegen, self._aktion_material, self._aktion_profil),
        ) = menueknopf(
            "Material hinzufügen, ändern oder speichern",
            (
                ("Material hinzufügen ...", self._material_hinzufuegen),
                ("Werte ändern ...", self._material_aendern),
                ("Profil speichern ...", self._profil_speichern),
            ),
        )
        for aktion in self._materialbefehle.menu().actions():
            aktion.setEnabled(False)
        bereich.zeile("Aktives Profil", nebeneinander(self._materialauswahl, self._materialbefehle))
        # Die Filter verwalten weiterhin die Profilliste für bestehende Aufrufe.
        # Sichtbar ist die gemeinsame Auswahl mit dem Herstellermenü.
        self._hersteller = QtWidgets.QComboBox(bereich)
        self._hersteller.currentTextChanged.connect(self._hersteller_gewaehlt)
        self._hersteller.hide()
        self._materialklasse = QtWidgets.QComboBox(bereich)
        self._materialklasse.currentTextChanged.connect(self._profilliste_filtern)
        self._materialklasse.hide()
        self._materialprofil = QtWidgets.QComboBox(bereich)
        self._materialprofil.setPlaceholderText(uebersetze("Profil wählen"))
        self._materialprofil_verbunden = False  # siehe `_fuelle_felder`
        self._materialprofil.hide()
        # Konzept: "deren Werte sich ueberschreiben lassen (beim Material
        # auch der Sicherheitsfaktor)". Er gehoert aber **ins Profil** und
        # nicht in die Studie ("gehoert nicht zu den Eingaben der Studie");
        # geaendert wird er deshalb ueber "Profil speichern", das die
        # Profildatei schreibt.
        self._sicherheit = self._zahl("", 1.0, 20.0, 2)
        self._sicherheit.valueChanged.connect(self._material_geaendert)
        bereich.zeile("Sicherheitsfaktor", self._sicherheit)
        self._material = bereich
        return bereich

    def _rundungsschieber(self) -> Schieber:
        """Die Rundung in Voxelkanten; steht in den Reitern Rechnen und Ergebnis."""
        feld = QtWidgets.QDoubleSpinBox()
        feld.setDecimals(1)
        feld.setSingleStep(1.0 / FELDGLAETTUNG_JE_VOXEL)
        feld.setSuffix(" Voxel")
        gross = int(round(FELDGLAETTUNG_MAX * FELDGLAETTUNG_JE_VOXEL))
        return Schieber(feld, FELDGLAETTUNG_JE_VOXEL, 0, gross)

    def _zahl(self, einheit: str, klein: float, gross: float, stellen: int):
        feld = QtWidgets.QDoubleSpinBox()
        feld.setSuffix(einheit)
        feld.setDecimals(stellen)
        feld.setRange(klein, gross)
        feld.setKeyboardTracking(False)
        feld.valueChanged.connect(self._vorgaben_geaendert)
        return feld

    def _laenge(self, klein_mm: float, gross_mm: float, stellen_mm: int) -> EinheitenFeld:
        """Ein Längenfeld: intern mm, angezeigt in der eingestellten Einheit."""
        feld = EinheitenFeld(
            "laenge",
            self._einheiten.einheit("laenge"),
            10.0**-stellen_mm,
            klein_mm,
            gross_mm,
        )
        feld.valueChanged.connect(self._vorgaben_geaendert)
        return feld

    def _baue_knoepfe(self) -> None:
        self._knopf_rechnen = QtWidgets.QPushButton("Optimierung starten")
        self._knopf_rechnen.setObjectName("hauptknopf")
        self._knopf_rechnen.setMinimumHeight(34)
        self._knopf_rechnen.clicked.connect(self._generieren)
        self._knopf_analyse = QtWidgets.QPushButton("Schnellanalyse")
        self._knopf_analyse.setMinimumHeight(34)
        self._knopf_analyse.setToolTip(
            "Schätzt in Minuten, bis zu welcher Gewichtsreduktion das Teil unter der angegebenen "
            "Last noch hält (Diagramm: größte Reduktion je Sicherheitsfaktor)."
        )
        self._knopf_analyse.clicked.connect(self._zeige_analyse)
        self._knopf_suche_beenden = QtWidgets.QPushButton("Suche beenden")
        self._knopf_suche_beenden.setToolTip(
            "Bricht die laufende Optimierung ab und behält das leichteste Ergebnis, das bisher "
            "gehalten hat. Läuft gerade der Nachweis, wird er noch fertig."
        )
        self._knopf_suche_beenden.clicked.connect(self._suche_beenden)
        self._knopf_suche_beenden.hide()

    def _baue_ansicht(self) -> QtWidgets.QWidget:
        from pyvistaqt import QtInteractor

        rahmen = QtWidgets.QFrame()
        anordnung = QtWidgets.QVBoxLayout(rahmen)
        anordnung.setContentsMargins(0, 0, 0, 0)

        # **Eine Leiste mit einem Knopf je Funktion.** Vorher stand hier
        # ein Auswahlmenü "Markieren" -- der Nutzer hat es nicht
        # gefunden und fragte, wie man denn Flächen markieren solle. Die
        # Form folgt SolidCraft: Gruppen mit Überschrift, je Gruppe
        # beschriftete Knöpfe (`ui/qt/leiste.py`).
        from voxwerk.ui.qt.leiste import baue_leiste

        self._leiste, self._knoepfe = baue_leiste(self)
        self._programme = programme_modul.aus_ablage(
            self._einstellungen.value(programme_modul.SCHLUESSEL)
        )
        self._programmknoepfe: list[QtWidgets.QToolButton] = []
        self._baue_programmknoepfe()

        kopf = QtWidgets.QHBoxLayout()
        self._ansichtswahl = QtWidgets.QComboBox()
        self._ansichtswahl.setSizeAdjustPolicy(
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents
        )
        self._ansichtswahl.setMinimumWidth(190)
        uebersetzter_eintrag(self._ansichtswahl, "Entwurfsraum", "Entwurfsraum")
        # Die Kennung der Ansicht steht in den Daten, der sichtbare Text folgt der Sprache.
        self._ansichtswahl.currentIndexChanged.connect(
            lambda _nummer: self._ansicht_gewaehlt(str(self._ansichtswahl.currentData() or ""))
        )
        kopf.addWidget(QtWidgets.QLabel("Ansicht"))
        kopf.addWidget(self._ansichtswahl)
        kopf.addWidget(self._baue_verformungswahl())
        kopf.addStretch(1)
        self._beschriftung_haken = QtWidgets.QCheckBox("Beschriftung")
        self._beschriftung_haken.setToolTip("Die Namen der Lager, Kräfte und Bereiche am Körper.")
        self._beschriftung_haken.toggled.connect(lambda _an: self._zeichne_beschriftung())
        kopf.addWidget(self._beschriftung_haken)

        anordnung.addLayout(kopf)
        self._bruchkarte = Bruchkarte()
        anordnung.addWidget(self._bruchkarte)

        senkrecht = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        self.ansicht = QtInteractor(rahmen)
        glaette_linien(self.ansicht)
        # Die Farbskala der Spannungsansichten steht neben dem 3D-Bild, nicht darin: Die
        # Tiefenschattierung verschmierte die Schrift einer Skala im Bild (Nutzer, 09.11.2026).
        flaeche = QtWidgets.QWidget()
        nebeneinander = QtWidgets.QHBoxLayout(flaeche)
        nebeneinander.setContentsMargins(0, 0, 0, 0)
        nebeneinander.addWidget(self.ansicht.interactor, 1)
        self._farbskala = Farbskala()
        nebeneinander.addWidget(self._farbskala, 0)
        self._resonanztafel = Resonanztafel()
        self._knicktafel = Knicktafel()
        for tafel in (self._resonanztafel, self._knicktafel):
            tafel.gewaehlt.connect(self._schwingung_gewaehlt)
            tafel.abspielen.connect(self._schwingung_abspielen)
            tafel.ausschlag.connect(self._schwingung_ausschlag)
            nebeneinander.addWidget(tafel, 0)
        senkrecht.addWidget(flaeche)

        # **Das Protokoll gehoert ins Fenster, nicht auf eine Konsole.** Ein
        # Lauf dauert Minuten; wer nicht sieht, was er tut, weiss nicht, ob
        # er noch rechnet. Dieselben Zeilen wie bei `voxwerk
        # rechne` -- sie kommen aus demselben Ablauf.
        self._protokoll = QtWidgets.QPlainTextEdit()
        festbreite(self._protokoll)
        self._protokoll.setReadOnly(True)
        self._protokoll.setMaximumBlockCount(5000)
        self._protokoll.setPlaceholderText("Hier steht, was der Lauf tut.")
        senkrecht.addWidget(self._protokoll)
        senkrecht.setStretchFactor(0, 3)
        senkrecht.setStretchFactor(1, 1)

        anordnung.addWidget(senkrecht)
        stil.ansichtshintergrund(self.ansicht)
        self.ansicht.add_axes()
        # Erst nach dem Tastendruck: Der Markierdialog wartet in einer eigenen Schleife und lässt
        # das Bild dabei bedienbar; die Ansicht soll mit dem Klick vorher fertig sein.
        klick_ref = weakref.WeakMethod(self._angeklickt)

        def _klick(*_ort) -> None:
            klick = klick_ref()
            if klick is not None:
                QtCore.QTimer.singleShot(0, klick)

        self.ansicht.track_click_position(_klick, side="left")

        # **Gedreht wird mit dem Mausrad, nicht mit der linken Taste.**
        # Vorher lagen Markieren und Drehen beide auf links: Wer eine
        # Fläche anklickte, drehte das Teil mit und musste danebenklicken,
        # damit es aufhörte (gemeldet vom Nutzer am 24.10.2026).
        #
        # Die linke Taste ganz abzuschalten geht nicht -- `None` bedeutet
        # bei pyvista "Vorgabeverhalten", und die Liste kennt nur dolly,
        # environment_rotate, pan, rotate und spin. Schieben ist davon
        # das Harmloseste: Ein Klick zum Markieren verschiebt nichts, und
        # wer mit gedrückter Taste zieht, verschiebt das Bild statt es zu
        # verdrehen.
        # **Die linke Taste fasst die Kamera nicht an.** Siehe
        # `ui/qt/kamera.py` -- pyvistas Belegungen kennen kein
        # "nichts tun", und geschoben wurde das Teil trotzdem.
        from voxwerk.ui.qt.kamera import setze_markierstil

        self._kamerastil = setze_markierstil(self.ansicht)
        # **Maus und Tasten der Ansicht** (Wunsch des Nutzers 15.11.2026): belegbar in den
        # Einstellungen, gemerkt in der Qt-Ablage. Siehe `ui/tastenkuerzel.py`.
        # Schwach, damit Fenster und Stil keinen Kreis bilden (siehe `kamera._schwach`).
        fenster_ref = weakref.ref(self)

        def _doppelklick(aktion: str) -> None:
            fenster = fenster_ref()
            if fenster is not None:
                fenster._kamera_aktion(aktion)

        self._kamerastil.bei_doppelklick = _doppelklick
        self._kamerastil.belegung = tk.maus_aus_ablage(
            {
                p.kennung: self._einstellungen.value(f"maus/{p.kennung}")
                for p in tk.MAUSPLAETZE
                if self._einstellungen.contains(f"maus/{p.kennung}")
            }
        )
        self._kuerzel: dict[str, QtGui.QShortcut] = {}
        self._kuerzel_anwenden()

        # **Die Fläche unter dem Zeiger hervorheben**, aber nicht bei
        # jeder Mausbewegung: Erst wenn der Zeiger kurz stehenbleibt,
        # wird nachgesehen. Beim Drehen und Schieben soll nichts
        # gerechnet werden.
        self._hoverzeit = QtCore.QTimer(self)
        self._hoverzeit.setSingleShot(True)
        self._hoverzeit.setInterval(HOVER_RUHE_MS)
        self._hoverzeit.timeout.connect(self._zeige_flaeche_unter_zeiger)
        self.ansicht.iren.add_observer("MouseMoveEvent", self._maus_bewegt)
        self._hoverflaeche: object = None
        """Was gerade leuchtet: die Nummer der Fläche oder die Lage einer Kante."""
        self._scharfe: Kanten | None = None
        self._scharfe_fuer: object = None
        return rahmen

    def _setze_markierung(self, art: str, unterart: str | None = None) -> None:
        """Schaltet die Markierart um; ein zweiter Druck schaltet sie ab.

        **Genau eine ist aktiv.** Die Knöpfe sind gegenseitig
        ausschließend, und welcher gedrückt ist, zeigt den Zustand --
        das konnte ein Auswahlmenü auch, nur hat es niemand gesehen.
        """
        if self._symmetrie_schliesst_aus(art):
            for kennung, knopf in self._knoepfe.items():
                if kennung == art:
                    knopf.setChecked(False)
            return
        vorher = self._markierung
        unter = art if unterart is None else unterart
        neu = AUS if (art, unter) == (vorher, self._unterart) else art
        self._markierung = neu
        self._zeige_zeiger()
        if neu != AUS and self._messmodus is not None:
            self._setze_messmodus(self._messmodus)  # Markieren und Messen schließen sich aus
        self._schliesse_symmetriefenster()
        self._schliesse_bettfenster()
        if vorher in SAMMELNDE_ARTEN and self._sammlung:
            # Der Knopf noch einmal oder ein anderer Modus: Das Gesammelte wird angelegt.
            self._schliesse_sammlung_ab(vorher)
        self._unterart = (
            AUS if neu == AUS else unter
        )  # erst jetzt: Das Gesammelte war noch vom alten
        aktiv = neu if neu.startswith("symmetrie.") else f"markieren.{self._unterart}"
        for kennung, knopf in self._knoepfe.items():
            if kennung.startswith(("markieren.", "symmetrie.")) and knopf.isCheckable():
                knopf.setChecked(kennung == aktiv)
        if neu == AUS:
            from voxwerk.ui.qt.szene import setze_farben_zurueck

            self._ohne_hervorhebung()
            setze_farben_zurueck(self.ansicht)
            self._zeige_markierungen()
            self.ansicht.render()
        elif neu in AUSWAHLFELDER:
            self.statusBar().clearMessage()  # was zu tun ist, steht im Fenster
            self._oeffne_symmetriefenster(neu)
        elif neu == "bettflaeche":
            self.statusBar().clearMessage()
            self._oeffne_bettfenster()
        elif self._unterart == "torsion":
            self.statusBar().showMessage(uebersetze(TORSION_HINWEIS))
        elif neu in SAMMELNDE_ARTEN:
            self.statusBar().showMessage(uebersetze(STRG_HINWEIS))
        else:
            self.statusBar().showMessage(
                uebersetze(
                    "Fläche im Bauteil anklicken. Gedreht wird mit gedrücktem Mausrad, "
                    "verschoben mit der rechten Maustaste."
                )
            )
        self._zeige_auswahlfenster()

    def _beende_markierung(self) -> None:
        """Schaltet den Markiermodus ab, wenn einer an ist."""
        if self._markierung != AUS:
            self._setze_markierung(self._markierung, self._unterart)

    def _symmetrie_schliesst_aus(self, art: str) -> bool:
        """Drehsymmetrie und Symmetrieebene zugleich gibt es nicht: gleich sagen, nicht am Ende."""
        if not art.startswith("symmetrie.") or self.konfiguration is None:
            return False
        k = self.aktuelle_konfiguration()
        if not (k.symmetrie if art == DREH else k.drehsymmetrie):
            return False
        QtWidgets.QMessageBox.information(
            self, uebersetze("Symmetrie"), uebersetze(DREH_ODER_EBENE)
        )
        return True

    def _markiermodus_symmetrie_dreh(self) -> None:
        self._setze_markierung(DREH)

    def _markiermodus_symmetrie_mitte(self) -> None:
        self._setze_markierung("symmetrie.mitte")

    def _markiermodus_symmetrie_senkrecht(self) -> None:
        self._setze_markierung("symmetrie.senkrecht")

    def _markiermodus_symmetrie_linie(self) -> None:
        self._setze_markierung("symmetrie.linie")

    def _markiermodus_lager(self) -> None:
        self._setze_markierung("lager")

    def _markiermodus_feder(self) -> None:
        self._setze_markierung("lager", "feder")

    def _markiermodus_kraft(self) -> None:
        self._setze_markierung("kraft")

    def _markiermodus_druck(self) -> None:
        self._setze_markierung("kraft", "druck")

    def _markiermodus_moment(self) -> None:
        self._setze_markierung("kraft", "moment")

    def _markiermodus_torsion(self) -> None:
        self._setze_markierung("kraft", "torsion")

    def _markiermodus_punktmasse(self) -> None:
        self._setze_markierung("kraft", "punktmasse")

    # ----------------------------------------------------------------- #
    # Stellen sammeln (Strg+Klick) und auf allen zugleich festlegen
    # ----------------------------------------------------------------- #

    def _strg_gedrueckt(self) -> bool:
        """Ist beim Klick die Strg-Taste gedrückt? Eine Methode, damit Tests sie ersetzen."""
        modus = QtWidgets.QApplication.keyboardModifiers()
        return bool(modus & QtCore.Qt.KeyboardModifier.ControlModifier)

    def _stelle_aus_klick(self, ort, normale, art: str = "lager") -> Stelle:
        """Was unter dem Klick liegt und die Auswahl dazu.

        Eine Bohrung wird zum Zylinder, eine ebene Fläche zur Ebene **begrenzt auf das angeklickte
        Stück**. Eine gekrümmte Fläche fällt nicht mehr auf eine unbegrenzte Ebene zurück (die
        sperrte im M8-Test jede Stelle des Bauteils auf ihr); sie wird mit einer Erklärung
        abgelehnt. Nur der geschützte Bereich meldet seinen eigenen Satz (`_lege_an`).
        """
        fund = self._flaechenfund(ort)
        if isinstance(fund, Zylinderfund | Kegelfund | Flaechenstueckfund):
            auswahl = flaeche_aus_fund(self._system, fund)
        elif art == "geschuetzt" and not isinstance(fund, Ebenenfund):
            auswahl = auswahl_aus_klick(self._system, ort, normale, art="ebene")
        else:
            auswahl = auswahl_aus_klick(
                self._system,
                ort,
                normale,
                art=art if art in ("lager", "kraft") else "ebene",
                fund=fund if isinstance(fund, Ebenenfund) else None,
            )
        return Stelle(
            ort=tuple(float(x) for x in ort),
            normale=tuple(float(x) for x in normale),
            fund=fund,
            auswahl=auswahl,
        )

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802 -- Qt gibt den Namen vor
        """Strg loslassen, nachdem Stellen gesammelt wurden: Das Fenster zur Definition öffnet.

        Der Nutzer hält Strg, wählt Flächen und lässt Strg los (16.11.2026): Dann folgt, was er
        im Modus eingestellt hat (Kraft, Lager, Offset). Es sieht nur nach, ob etwas gesammelt
        ist; verbraucht wird das Ereignis nie.

        **Solange der Markierdialog offen ist, ist nur das Bild bedienbar.** Der Dialog ist nicht
        modal (sonst ließe sich im Bild nichts ziehen); Leiste, Menüs, Felder und Kürzel des
        Hauptfensters sind deshalb hier gesperrt.
        """
        if self._dialog_am_bild() is not None and self._gesperrt(objekt, ereignis):
            return True
        if (
            ereignis.type() == QtCore.QEvent.Type.KeyRelease
            and isinstance(ereignis, QtGui.QKeyEvent)
            and ereignis.key() == QtCore.Qt.Key.Key_Control
            and not ereignis.isAutoRepeat()
            and self._sammlung
            and self._markierung in SAMMELNDE_ARTEN
        ):
            QtCore.QTimer.singleShot(0, self._strg_losgelassen)
        return False

    def _dialog_am_bild(self) -> QtWidgets.QDialog | None:
        """Der Dialog, der neben dem Bild auf OK oder Abbrechen wartet; solange ist nur das Bild
        bedienbar."""
        return self._achsdialog if self._markierbild is None else self._markierbild.dialog

    def _gesperrt(self, objekt, ereignis) -> bool:
        """Ob das Ereignis dem gesperrten Teil des Hauptfensters gilt (siehe `eventFilter`)."""
        art = ereignis.type()
        if art not in GESPERRTE_EREIGNISSE:
            return False
        if isinstance(objekt, QtWidgets.QWidget):
            bild = self.ansicht.interactor
            if objekt.window() is not self or objekt is bild or bild.isAncestorOf(objekt):
                return False
            dialog = self._dialog_am_bild()
            if art == QtCore.QEvent.Type.MouseButtonPress and dialog is not None:
                dialog.raise_()
                dialog.activateWindow()
            return True
        return art == QtCore.QEvent.Type.Shortcut and isinstance(
            objekt, QtGui.QAction | QtGui.QShortcut
        )

    def _strg_losgelassen(self) -> None:
        if not (self._sammlung and self._markierung in SAMMELNDE_ARTEN):
            return
        if self._kamerastil._aktiv is not None:
            # Die Maus dreht oder verschiebt gerade: Der Dialog würde mitten in der Bewegung
            # aufgehen. Kurz warten, bis die Taste los ist.
            QtCore.QTimer.singleShot(120, self._strg_losgelassen)
            return
        if not self._schliesse_sammlung_ab(self._markierung):
            self._beende_markierung()
        self._zeige_auswahlfenster()

    def _farbe_der_art(self, art: str):
        from voxwerk.ui.qt import szene

        return {
            "lager": szene.FARBE_LAGER,
            "kraft": szene.FARBE_KRAFT,
            "geschuetzt": szene.FARBE_GESCHUETZT,
        }[art]

    def _sammle_klick(self, art: str, ort, normale) -> None:
        """Strg+Klick: die Fläche oder Bohrung kommt dazu; war sie schon dabei, geht sie weg."""
        stelle = self._stelle_aus_klick(ort, normale, art)
        self._sammlung_ist(self._umgeschaltet(self._sammlung, stelle), art)

    def _sammlung_ist(self, stellen: list[Stelle], art: str) -> None:
        """Zeigt das Gesammelte im Bild (in der Farbe der Art) und im Auswahlfenster."""
        from voxwerk.ui.qt.szene import faerbe_flaechen, setze_farben_zurueck

        kleiner = len(stellen) < len(self._sammlung)
        self._sammlung = stellen
        try:
            if kleiner:
                setze_farben_zurueck(self.ansicht)
                self._zeige_markierungen()
            punkte, dreiecke = self._gedrehtes_netz()
            wissen = self._flaechenwissen(punkte, dreiecke)
            for s in stellen if kleiner else stellen[-1:]:
                zelle = self._dreieck_zu(punkte, dreiecke, np.asarray(s.ort, dtype=np.float64))
                faerbe_flaechen(self.ansicht, wissen.flaeche_um(zelle), self._farbe_der_art(art))
            self._merke_grundfarben()
            self.ansicht.render()
        except (ValueError, RuntimeError, IndexError) as fehler:
            self._protokolliere(f"Markierung nicht eingefärbt: {fehler}")
        self._zeige_auswahlfenster()

    def _dieselbe_flaeche(self, a: Stelle, b: Stelle) -> bool:
        """Ob beide Klicks auf derselben Fläche liegen. Eine Bohrung ist im CAD oft in zwei Hälften
        geteilt; dort entscheiden Achse, Radius und Lage."""
        rund = ("zylinder", "kegel")
        if a.auswahl.art in rund and a.auswahl.art == b.auswahl.art:
            return all(
                np.allclose(a.auswahl.werte[k], b.auswahl.werte[k], atol=1e-3)
                for k in a.auswahl.werte
            )
        if a.ort is None or b.ort is None:
            return False
        netz = self._gedrehtes_netz()
        marken = self._flaechenwissen(*netz).marken
        zelle_a, zelle_b = (
            self._dreieck_zu(*netz, np.asarray(s.ort, dtype=np.float64)) for s in (a, b)
        )
        return bool(marken[zelle_a] == marken[zelle_b])

    def _umgeschaltet(self, stellen: list[Stelle], stelle: Stelle) -> list[Stelle]:
        """Die Auswahl nach einem Klick: ohne diese Fläche, wenn sie schon dabei war."""
        rest = [s for s in stellen if not self._dieselbe_flaeche(s, stelle)]
        return rest if len(rest) < len(stellen) else [*stellen, stelle]

    def _flaechentext(self, stelle: Stelle) -> str:
        if stelle.fund is None and stelle.ort is None:
            return lasten_modul.beschreibe_auswahl(stelle.auswahl)
        return benenne(stelle.fund, self._einheiten)

    def _zeige_auswahlfenster(self) -> None:
        """Das kleine Fenster vor der ersten Fläche: da, solange ein Modus auf einen Klick wartet
        und kein Fenster zu einer Definition offen ist."""
        noetig = (
            self._markierung in SAMMELNDE_ARTEN
            and self._markierbild is None
            and self._system is not None
        )
        titel = FENSTERTITEL[self._unterart][0] if noetig else ""
        offen = self._auswahlfenster
        if offen is not None and (not noetig or offen.windowTitle() != uebersetze(titel)):
            self._auswahlfenster = None
            offen.close()
            offen.deleteLater()
            offen = None
        if not noetig:
            return
        if offen is None:
            offen = Auswahlfenster(titel, self)
            offen.rejected.connect(self._auswahl_abgebrochen)
            offen.flaechen.entfernt.connect(self._aus_sammlung)
            self._auswahlfenster = offen
            offen.zeige([self._flaechentext(s) for s in self._sammlung])
            offen.adjustSize()
            lege_neben_bild(offen, self)
            offen.show()
        else:
            offen.zeige([self._flaechentext(s) for s in self._sammlung])

    def _aus_sammlung(self, nummer: int) -> None:
        self._sammlung_ist(
            [s for i, s in enumerate(self._sammlung) if i != nummer], self._markierung
        )

    def _auswahl_abgebrochen(self) -> None:
        """Abbrechen im Auswahlfenster: nichts anlegen, Modus aus."""
        if self._auswahlfenster is not None:
            self._sammlung = []
            self._beende_markierung()

    # ----------------------------------------------------------------- #
    # Flächen im offenen Fenster dazuwählen oder wegnehmen
    # ----------------------------------------------------------------- #

    def _flaechenklick(self) -> None:
        """Ein Klick ins Bild, während das Fenster zu einer Definition offen ist."""
        bild, auswahl = self._markierbild, self._auswahl
        if bild is None or auswahl is None or bild.ringe.gefasst:
            return
        if not bild.dialog.waehlt_flaechen():
            return
        treffer = self._picke()
        if treffer is None:
            return
        try:
            stelle = self._stelle_aus_klick(*treffer, auswahl.art)
        except ValueError as fehler:
            bild.dialog.flaechen.sage(str(fehler))
            return
        self._waehle(
            [stelle] if auswahl.eine else self._umgeschaltet(auswahl.stellen, stelle), auswahl
        )

    def _waehle(self, stellen: list[Stelle], auswahl: OffeneAuswahl) -> None:
        """Nimmt eine geänderte Auswahl an, oder sagt im Fenster, warum sie nicht geht."""
        if self._markierbild is None:
            return
        dialog = self._markierbild.dialog
        if not stellen:
            dialog.flaechen.sage("Mindestens eine Fläche muss gewählt bleiben.")
            return
        try:
            auswahl.pruefe(stellen)
        except ValueError as fehler:
            dialog.flaechen.sage(str(fehler))
            return
        auswahl.wechsle(stellen)
        auswahl.stellen = stellen
        self._nummeriere(auswahl)

    def _nummeriere(self, auswahl: OffeneAuswahl) -> None:
        """Die Nummern der Liste ins Bild; bei einer einzelnen Fläche keine."""
        stellen = auswahl.stellen if len(auswahl.stellen) > 1 else []
        zeichne_gewaehltes(
            self.ansicht,
            [
                # an einer Bohrung in ihrer Mitte, nicht am Rand, wo geklickt wurde
                (getattr(s.fund, "mittelpunkt_mm", s.ort), str(i + 1))
                for i, s in enumerate(stellen)
                if s.ort
            ],
            self._farbe_der_art(auswahl.art),
        )
        self.ansicht.render()

    def _bereichsplan_zu(self, stellen: list[Stelle]) -> Bereichsplan:
        return self._bereichsplan([s.fund for s in stellen], [s.ort for s in stellen])

    @staticmethod
    def _gemeinsamer_fund(stellen: list[Stelle], plan: Bereichsplan):
        """Die Fläche, nach der sich das Fenster richtet (Kraftrichtung, Seite des Offsets);
        `None` bei gemischten Flächen."""
        eben = all(isinstance(s.fund, Ebenenfund) for s in stellen) and not plan.gemeinsame
        return stellen[0].fund if len(stellen) == 1 or eben else None

    def _pruefe_stellen(self, art: str, unterart: str, stellen: list[Stelle]) -> None:
        """Ob diese Flächen zu der Definition passen.

        Raises:
            ValueError: mit einem Satz für den Nutzer.
        """
        if art == "geschuetzt" and any(s.fund is None for s in stellen):
            raise ValueError(
                "Unter dem Klick liegt weder eine Bohrung, eine Senkung noch eine ebene "
                "Fläche, aus der sich ein Bereich ableiten ließe. Gewölbte Flächen lassen sich "
                "nur bei einem STEP-Bauteil wählen."
            )
        if unterart == "torsion" and not (
            len(stellen) == 1 and stellen[0].auswahl.art == "zylinder"
        ):
            # Die Datei nimmt eine Torsion nur auf einer einzelnen Zylinderauswahl an.
            raise ValueError(
                "Eine Torsion braucht genau eine Bohrung oder Welle: Sie verdreht um deren Achse. "
                "Für ebene Flächen oder mehrere Stellen nimm ein Moment."
            )
        if unterart == "druck":
            if any(isinstance(s.fund, Zylinderfund | Kegelfund) for s in stellen) or any(
                getattr(s.auswahl, "art", None) in ("zylinder", "kegel") for s in stellen
            ):
                raise ValueError(
                    "Der Druck auf eine ganze Bohrung hebt sich rundherum auf. Nimm für einen "
                    "Bolzen oder eine Schraube eine Kraft."
                )
            self._druckkraft_je_MPa([s.auswahl for s in stellen])

    @staticmethod
    def _drehungen_nach(
        drehungen: dict[int, float], alt: list[Stelle], neu: list[Stelle]
    ) -> dict[int, float]:
        """Die Drehungen der Bereiche unter den neuen Nummern ihrer Flächen."""
        return {
            i: drehungen[j]
            for i, s in enumerate(neu)
            for j, bisher in enumerate(alt)
            if s is bisher and j in drehungen
        }

    def _schliesse_sammlung_ab(self, art: str) -> bool:
        """Legt aus den gesammelten Stellen einen Eintrag der Art `art` an (Knopf, Moduswechsel).

        Returns:
            `False` nach „Abbrechen“.
        """
        stellen, self._sammlung = self._sammlung, []
        angelegt = True
        if not stellen:
            return angelegt
        try:
            angelegt = self._lege_an(art, stellen)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Markieren"), str(fehler))
            self._stelle_grundfarben_her()
        self._zeige_markierungen()
        self.ansicht.render()
        return angelegt

    def _markiermodus_geschuetzt(self) -> None:
        self._setze_markierung("geschuetzt")

    def _markiermodus_bettflaeche(self) -> None:
        if self.konfiguration is not None and self.konfiguration.modus == "isotrop":
            self.statusBar().showMessage(
                uebersetze("Im isotropen Modus gibt es keine Bauteillage und keine Bettfläche."),
                6000,
            )
            return
        self._setze_markierung("bettflaeche")

    def _maus_bewegt(self, *_args) -> None:
        """Startet die Wartezeit neu -- gerechnet wird erst in der Ruhe."""
        if not self._sucht_flaeche():
            return
        if self._markierung in SYMMETRIE_PUNKTMODI:
            return  # Punkte statt Flächen: Das Einfärben der Fläche unter dem Zeiger stört nur.
        self._hoverzeit.start()

    def _ohne_hervorhebung(self) -> None:
        """Unter dem Zeiger ist nichts zum Auswählen."""
        if self._hoverflaeche is not None:
            from voxwerk.ui.qt.szene import zeichne_kante_unter_zeiger

            self._stelle_grundfarben_her()
            zeichne_kante_unter_zeiger(self.ansicht, None)
            self._hoverflaeche = None
            self.ansicht.render()

    def _sucht_flaeche(self) -> bool:
        """Ob der nächste Klick im Bild eine Fläche wählt; dann leuchtet sie unter dem Zeiger."""
        if self._system is None:
            return False
        if self._achsdialog is not None:
            return self._achsdialog.wartet()
        if self._markierbild is not None:
            return self._auswahl is not None and self._markierbild.dialog.waehlt_flaechen()
        return self._markierung != AUS or self._messfenster is not None

    def _zeige_flaeche_unter_zeiger(self) -> None:
        """Färbt die Fläche unter dem Zeiger ein.

        **Erst seit die Flächen aus dem CAD kommen ist das tragbar.**
        Vorher kostete eine Flächensuche 1,25 s; jede Mausbewegung hätte
        das Fenster für über eine Sekunde angehalten. Mit den
        Flächennummern aus dem MSH ist es ein Indexzugriff.
        """
        from voxwerk.ui.qt.szene import (
            FARBE_UNTER_ZEIGER,
            faerbe_flaechen,
            zeichne_kante_unter_zeiger,
        )

        if not self._sucht_flaeche():
            return
        treffer = self._picke()
        if treffer is None:
            self._ohne_hervorhebung()
            return
        wer = self._symmetriefenster if self._achsdialog is None else self._achsdialog
        if self._achsdialog is not None or (self._markierung == DREH and self._markierbild is None):
            # Hier wählt ein Klick auch Kanten und Ecken, und nicht jede Fläche passt.
            offen = wer is not None and wer.wartet()
            bezug = self._bezug_unter(treffer[0]) if offen else None
            if bezug is None:
                self._ohne_hervorhebung()
                return
            if bezug.segmente is not None:
                self._kante_leuchtet(bezug.segmente)
                return

        punkte, dreiecke = self._gedrehtes_netz()
        ort = np.asarray(treffer[0], dtype=np.float64)
        if self._messfenster is not None and self._markierbild is None:
            nah = self._kantennaehe(punkte)
            ecke = ecke_unter_klick(punkte, self._scharfe_kanten(punkte, dreiecke), ort, nah)
            if ecke is not None:
                self._kante_leuchtet(np.repeat(ecke[None], 2, axis=0)[None])
                return
            kanten = self._netzkanten(punkte, dreiecke)
            nummer = naechste_kante(punkte, kanten, ort, nah)
            if nummer is not None:
                self._kante_leuchtet(kante_bei(punkte, kanten, nummer, ort).segmente)
                return
        zelle = self._dreieck_zu(punkte, dreiecke, ort)
        wissen = self._flaechenwissen(punkte, dreiecke)
        marke = int(wissen.marken[zelle])
        if marke == self._hoverflaeche:
            return

        if self._markierung == "bettflaeche" and self._bett_geht_nicht(*treffer) is not None:
            self._ohne_hervorhebung()  # hier kann das Bauteil nicht liegen
            return

        # **Von der Grundfarbgebung aus, nicht von null.** Vorher setzte
        # der Hover alle Farben zurueck -- und loeschte damit die
        # Markierungen, bis etwas anderes sie neu malte.
        self._stelle_grundfarben_her()
        zeichne_kante_unter_zeiger(self.ansicht, None)
        faerbe_flaechen(self.ansicht, wissen.flaeche_um(zelle), FARBE_UNTER_ZEIGER)
        self._hoverflaeche = marke
        self.ansicht.render()

    def _kante_leuchtet(self, segmente: np.ndarray) -> None:
        """Unter dem Zeiger liegt eine Kante oder Ecke, die ein Klick wählt."""
        from voxwerk.ui.qt.szene import zeichne_kante_unter_zeiger

        kennung = segmente.tobytes()
        if kennung == self._hoverflaeche:
            return
        self._ohne_hervorhebung()
        zeichne_kante_unter_zeiger(self.ansicht, segmente)
        self._hoverflaeche = kennung
        self.ansicht.render()

    # ----------------------------------------------------------------- #
    # Zusammenfassungen der eingeklappten Bereiche
    # ----------------------------------------------------------------- #

    def _kurz_drucker(self) -> str:
        if self.konfiguration is None:
            return ""
        winkel = (
            f"{self._winkel.value():.0f}°"
            if self._stuetzmodus.currentData() != "unbeschraenkt"
            else uebersetze("Stützbedarf unbeschränkt")
        )
        return (
            f"{self._laenge_text(self._schichthoehe.intern())}, {winkel}, "
            f"d_min {self._laenge_text(self._durchmesser.intern())}"
        )

    def _kurz_material(self) -> str:
        if self.konfiguration is None:
            return ""
        text = (
            f"{self._materialprofil.currentText()}, S = {zahlen.zahl(self._sicherheit.value(), 2)}"
        )
        # Eingeklappt ist der Bereich die einzige Stelle, an der ein
        # ungespeicherter Entwurf noch zu sehen ist.
        if self._material_entwurf is not None:
            text += f" -- {uebersetze('nicht gespeichert')}"
        return text

    # ----------------------------------------------------------------- #
    # Laden
    # ----------------------------------------------------------------- #

    def _einstellungen_aendern(self) -> None:
        """Wendet bestätigte Einstellungen an und verwirft unbestätigte Vorschauen."""
        gemerkt = self._darstellung

        def anwenden() -> None:
            nonlocal gemerkt
            tk.pruefe(dialog.gewaehlte_kuerzel())
            tk.pruefe_maus(dialog.gewaehlte_maus())
            zahlen.setze_einstellung(dialog.gewaehltes_trennzeichen())
            self._einstellungen.setValue("dezimaltrennzeichen", dialog.gewaehltes_trennzeichen())
            # Erst die Sprache: „wie die Sprache“ nahm sonst das Zeichen der alten (Audit B11).
            self._sprache_umstellen(dialog.gewaehlte_sprache())
            self._trennzeichen_anwenden()
            self._einheiten_umstellen(dialog.gewaehlte_einheiten())
            self._darstellung_setzen(dialog.gewaehlte_darstellung())
            self._kuerzel_setzen(dialog.gewaehlte_kuerzel())
            self._maus_setzen(dialog.gewaehlte_maus())
            gemerkt = self._darstellung

        reserviert = {
            a.shortcut().toString(QtGui.QKeySequence.SequenceFormat.PortableText): a.text().replace(
                "&", ""
            )
            for a in self.findChildren(QtGui.QAction)
            if not a.shortcut().isEmpty()
            and a.shortcutContext()
            in (
                QtCore.Qt.ShortcutContext.WindowShortcut,
                QtCore.Qt.ShortcutContext.ApplicationShortcut,
            )
        }
        dialog = EinstellungenDialog(
            self,
            self._einheiten,
            kuerzel=self._kuerzel_aus_einstellungen(),
            maus=self._kamerastil.belegung,
            darstellung=self._darstellung,
            bei_uebernehmen=anwenden,
            bei_vorschau=lambda neu: self._darstellung_setzen(neu, speichern=False),
            reservierte_kuerzel=reserviert,
        )
        try:
            if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
                anwenden()
        finally:
            self._darstellung_setzen(gemerkt, speichern=False)

    def _darstellung_setzen(
        self, neu: darstellung_modul.Darstellung, *, speichern: bool = True
    ) -> None:
        """Deckkraft und verdeckte Kanten merken und am Bild anwenden, ohne neu aufzubauen."""
        if speichern:
            for schluessel, wert in darstellung_modul.zu_ablage(neu).items():
                self._einstellungen.setValue(f"darstellung/{schluessel}", wert)
        if neu == self._darstellung:
            return
        self._darstellung = neu
        from voxwerk.ui.qt.szene import setze_darstellung

        mit_inhalt = self.aufbau is not None
        if not mit_inhalt and self.konfiguration is not None:
            k = self.aktuelle_konfiguration()
            mit_inhalt = bool(k.lager or k.kraefte or k.geschuetzt or k.federn)
        setze_darstellung(self.ansicht, neu, mit_inhalt)
        self.ansicht.render()

    def _laenge_text(self, mm: float) -> str:
        """Eine Länge (intern mm) in der eingestellten Einheit, mit Einheit."""
        return eh.formatiere(mm, self._einheiten.einheit("laenge"), LAENGE_AUFLOESUNG_MM)

    def _masse_text(self, gramm: float) -> str:
        """Eine Masse (intern g) in der eingestellten Einheit, mit Einheit."""
        return eh.formatiere(
            gramm * eh.GRAMM_IN_T, self._einheiten.einheit("masse"), MASSE_AUFLOESUNG_T
        )

    def _gemerkte_einheiten(self) -> eh.Einheitenwahl:
        """Die Einheiten aus der Qt-Ablage -- global, nicht in der Projektdatei.

        Ein ungültiger oder fehlender Eintrag (etwa von einer älteren
        Fassung) lässt die Voreinstellung metrisch stehen, je Größe.
        """
        gemerkt: dict[str, str] = {}
        for groesse in eh.GROESSEN:
            wert = self._einstellungen.value(f"einheit_{groesse}", getattr(eh.METRISCH, groesse))
            gemerkt[groesse] = (
                str(wert) if str(wert) in eh.namen(groesse) else getattr(eh.METRISCH, groesse)
            )
        return eh.Einheitenwahl.aus_woerterbuch(gemerkt)

    def _einheiten_umstellen(self, wahl: eh.Einheitenwahl) -> None:
        """Zeigt alle Zahlenfelder in den gewählten Einheiten, ohne einen Wert zu ändern.

        Die Felder merken ihren internen Wert (mm, N, MPa, t); Hin- und
        Herschalten rundet deshalb nicht.
        """
        self._einheiten = wahl
        for groesse in eh.GROESSEN:
            self._einstellungen.setValue(f"einheit_{groesse}", getattr(wahl, groesse))
        for feld in self.findChildren(EinheitenFeld):
            if feld is not self._zielmasse:
                feld.setze_einheit(wahl.einheit(feld.groesse))
        # Die Zielmasse folgt dem Auswahlfeld daneben; es springt auf die gewählte Masse.
        self._masseneinheit.setCurrentText(wahl.masse)
        self._beschrifte_neu()
        if self.konfiguration is not None:
            self._zeige_voxel()

    def _trennzeichen_anwenden(self) -> None:
        """Qt dieselbe Schreibweise beibringen wie dem eigenen Code.

        Die Drehfelder sind Qt-Teile; sie schreiben und lesen ihre
        Zahlen nach der eingestellten Landessprache von Qt. Ohne diese
        Zeile stuende im Feld "0,50" und daneben "0.50" -- und genau
        diese Verwechslung soll die Einstellung ja verhindern.
        """
        from PySide6.QtCore import QLocale

        gebiet = QLocale(QLocale.Language.German) if zahlen.dezimal() == "," else QLocale.c()
        QLocale.setDefault(gebiet)
        for feld in self.findChildren(QtWidgets.QAbstractSpinBox):
            feld.setLocale(gebiet)

    def _sprache_umstellen(self, kuerzel: str) -> None:
        """Sprache wechseln und das Fenster neu beschriften.

        Seit 27.11.2026 wechselt alles mit, auch die Meldungen der Rechnung (übersetzt an der
        Anzeige, `ui/sprache.py`). Der frühere Hinweis „Meldungen der Rechnung bleiben deutsch“
        entfällt.
        """
        setze_sprache(kuerzel)
        self._einstellungen.setValue("sprache", kuerzel)
        stelle_qt_um()
        self._uebersetzer.nachtragen()
        self._uebersetzer.anwenden()
        self._arbeitsoberflaeche.passe_breite_an()
        self._beschrifte_neu()
        self._zeige_zusammenfassung()

    def _baue_verformungswahl(self) -> QtWidgets.QWidget:
        """Lastfall und Überhöhung, nur in der Ansicht „Verformung“ zu sehen."""
        self._verformungswahl = QtWidgets.QWidget()
        zeile = QtWidgets.QHBoxLayout(self._verformungswahl)
        zeile.setContentsMargins(8, 0, 0, 0)
        self._verformung_lastfall = QtWidgets.QComboBox()
        self._verformung_lastfall.setToolTip("Die Verformung dieses Lastfalls.")
        self._ueberhoehung_art = QtWidgets.QComboBox()
        self._ueberhoehung_art.setToolTip(
            "Wie stark die Verformung vergrößert gezeichnet wird. Die Farben und die Skala zeigen "
            "immer die berechneten Millimeter."
        )
        for text, kennung in (
            ("automatisch", "auto"),
            ("echte Größe", "echt"),
            ("eigener Wert", "eigen"),
        ):
            uebersetzter_eintrag(self._ueberhoehung_art, text, kennung)
        self._ueberhoehung_wert = QtWidgets.QDoubleSpinBox()
        self._ueberhoehung_wert.setRange(1.0, 100_000.0)
        self._ueberhoehung_wert.setDecimals(1)
        self._ueberhoehung_wert.setValue(10.0)
        self._ueberhoehung_wert.setKeyboardTracking(False)
        self._ueberhoehung_wert.hide()
        zeile.addWidget(QtWidgets.QLabel("Lastfall"))
        zeile.addWidget(self._verformung_lastfall)
        zeile.addWidget(QtWidgets.QLabel("Überhöhung"))
        zeile.addWidget(self._ueberhoehung_art)
        zeile.addWidget(self._ueberhoehung_wert)
        self._verformung_lastfall.currentIndexChanged.connect(lambda _i: self._verformung_neu())
        self._ueberhoehung_art.currentIndexChanged.connect(lambda _i: self._verformung_neu())
        self._ueberhoehung_wert.valueChanged.connect(lambda _w: self._verformung_neu())
        self._verformungswahl.hide()
        return self._verformungswahl

    def _verformung_neu(self) -> None:
        """Lastfall oder Überhöhung geändert: neu zeichnen, die Kamera bleibt stehen."""
        self._ueberhoehung_wert.setVisible(self._ueberhoehung_art.currentData() == "eigen")
        if self._ansichtswahl.currentData() == ANSICHT_VERFORMUNG:
            kamera = self.ansicht.camera_position
            self._zeichne_verformung()
            self.ansicht.camera_position = kamera

    def _zeichne_verformung(self) -> None:
        if self._verformungsfeld is None or self._ergebnisnetz is None:
            return
        faktor = {"auto": None, "echt": 1.0}.get(
            self._ueberhoehung_art.currentData(), self._ueberhoehung_wert.value()
        )
        self.gezeigt = zeichne_verformung(
            self.ansicht,
            self._verformungsfeld,
            self._ergebnisnetz,
            max(0, self._verformung_lastfall.currentIndex()),
            faktor,
        )
        self._setze_verformungsskala(self.gezeigt["skala_max"], self.gezeigt["ueberhoehung"])

    def _setze_verformungsskala(self, groesste_mm: float, faktor: float) -> None:
        self._farbskala_angaben = (groesste_mm, faktor)
        if faktor == 1.0:
            titel = uebersetze("Verformung [mm], in echter Größe gezeichnet")
        else:
            zahl = zahlen.zahl(faktor, 0 if faktor >= 10.0 else 1)
            titel = uebersetze(f"Verformung [mm], {zahl}-fach überhöht gezeichnet")
        self._farbskala.setze(groesste_mm, titel)
        self._farbskala.show()

    def _lade_verformung(self, ziel: Path) -> None:
        """Die Ansicht „Verformung“ gibt es nur, wenn der Lauf ihre Datei hat (ältere nicht)."""
        try:
            self._verformungsfeld = lies_verformung(ziel / VERFORMUNG_NPZ)
        except ValueError:
            self._verformungsfeld = None
        vorhanden = self._ansichtswahl.findData(ANSICHT_VERFORMUNG)
        with QtCore.QSignalBlocker(self._ansichtswahl):
            if self._verformungsfeld is not None and vorhanden < 0:
                uebersetzter_eintrag(self._ansichtswahl, ANSICHT_VERFORMUNG, ANSICHT_VERFORMUNG)
            elif self._verformungsfeld is None and vorhanden >= 0:
                self._ansichtswahl.removeItem(vorhanden)
        if self._verformungsfeld is None:
            return
        with QtCore.QSignalBlocker(self._verformung_lastfall):
            self._verformung_lastfall.clear()
            for name in self._verformungsfeld.lastfaelle:
                uebersetzter_eintrag(self._verformung_lastfall, name, name)
            # Zuerst der Lastfall mit der größten Verformung, der aus dem Kurzbericht.
            werte = self._verformungsfeld.groesste_mm
            self._verformung_lastfall.setCurrentIndex(werte.index(max(werte)))

    def _lade_schwingungen(self, ziel: Path) -> None:
        """„Resonanzfrequenzen“ und „Knicken“ gibt es nur, wenn der Lauf sie gerechnet hat."""
        self._schwingungen_weglegen()
        try:
            self._schwingungsfeld = lies_schwingungen(ziel / RESONANZ_NPZ)
        except ValueError:
            self._schwingungsfeld = None
        try:
            self._knickfeld = lies_knickformen(ziel / KNICKEN_NPZ)
        except ValueError:
            self._knickfeld = None
        with QtCore.QSignalBlocker(self._ansichtswahl):
            for name, feld in (
                (ANSICHT_RESONANZ, self._schwingungsfeld),
                (ANSICHT_KNICKEN, self._knickfeld),
            ):
                vorhanden = self._ansichtswahl.findData(name)
                if feld is not None and vorhanden < 0:
                    uebersetzter_eintrag(self._ansichtswahl, name, name)
                elif feld is None and vorhanden >= 0:
                    self._ansichtswahl.removeItem(vorhanden)
        if self._knickfeld is not None:
            self._knicktafel.fuelle(self._knickfeld.lastfaelle, self._knickfeld.faktoren)
        if self._schwingungsfeld is not None:
            self._resonanztafel.fuelle(
                self._schwingungsfeld.frequenzen_Hz,
                self._schwingungsfeld.massenanteile,
                self._schwingungsfeld.bereiche,
            )

    def _schwingungen_weglegen(self) -> None:
        self._schwinger.halte()
        self._schwingungsfeld = None
        self._knickfeld = None
        self._schwingungsbild = None
        self._resonanztafel.hide()
        self._knicktafel.hide()

    def _zeichne_schwingung(self, feld: Schwingungsfeld | Knickfeld, tafel: Bewegungstafel) -> None:
        """Die Ansicht aufbauen; danach bewegt der `Schwinger` nur noch die Punkte."""
        if self._ergebnisnetz is None:
            return
        self._schwingungsbild = Schwingungsbild(self.ansicht, feld, self._ergebnisnetz)
        self._schwingungsbild.anteil = tafel.anteil
        self._schwingungsbild.waehle(tafel.nummer)
        self.gezeigt = {"schwingungen": len(feld.formen)}
        if tafel.laeuft:
            self._schwinger.starte()

    def _schwingung_weiter(self, faktor: float) -> bool:
        """Ein Bild der Bewegung; False, sobald etwas anderes gezeichnet ist."""
        bild = self._schwingungsbild
        if bild is None or not bild.zu_sehen:
            return False
        if self.isVisible() and not self.isMinimized():
            bild.zeige(faktor)
        return True

    def _schwingung_gewaehlt(self, nummer: int) -> None:
        if self._schwingungsbild is not None and self._schwingungsbild.zu_sehen:
            self._schwingungsbild.waehle(nummer)

    def _schwingung_abspielen(self, laeuft: bool) -> None:
        """Angehalten steht das Bauteil im größten Ausschlag."""
        if self._schwingungsbild is None or not self._schwingungsbild.zu_sehen:
            return
        if laeuft:
            self._schwinger.starte()
        else:
            self._schwinger.halte()
            self._schwingungsbild.zeige(1.0)

    def _schwingung_ausschlag(self, anteil: float) -> None:
        if self._schwingungsbild is not None and self._schwingungsbild.zu_sehen:
            self._schwingungsbild.anteil = anteil
            if not self._schwinger.laeuft:
                self._schwingungsbild.zeige(1.0)

    def _lade_bruchgefahr(self, ziel: Path) -> None:
        """Die Ansicht „Bruchgefahr“ gibt es nur, wenn der Lauf ihre Datei hat (ältere nicht)."""
        try:
            self._bruchgefahr = lies_bruchgefahr(ziel / BRUCHGEFAHR_NPZ)
        except ValueError:
            self._bruchgefahr = None
        vorhanden = self._ansichtswahl.findData(ANSICHT_BRUCHGEFAHR)
        with QtCore.QSignalBlocker(self._ansichtswahl):
            if self._bruchgefahr is not None and vorhanden < 0:
                uebersetzter_eintrag(self._ansichtswahl, ANSICHT_BRUCHGEFAHR, ANSICHT_BRUCHGEFAHR)
            elif self._bruchgefahr is None and vorhanden >= 0:
                self._ansichtswahl.removeItem(vorhanden)

    def _zeichne_bruchgefahr(self) -> None:
        if self._bruchgefahr is None or self._ergebnisnetz is None:
            return
        self.gezeigt = zeichne_bruchgefahr(
            self.ansicht,
            self._bruchgefahr,
            self._ergebnisnetz,
            uebersetze("Bricht hier zuerst"),
        )
        self._bruchkarte.zeige(self._bruchgefahr)
        self._farbskala_angaben = ()
        titel = ("Auslastung [%]", "Rot: Grenze erreicht")
        if self.gezeigt["grau"] > 0.0:
            titel += ("Grau: nicht bewertet, nahe an Lager oder Last",)
        self._farbskala.setze(100.0, "\n".join(uebersetze(t) for t in titel))
        self._farbskala.show()

    def _blicke_auf_bruchstelle(self) -> None:
        """Die Kamera so, dass die schwächste Stelle vorn liegt."""
        if self._ansichtswahl.currentData() == ANSICHT_BRUCHGEFAHR and "blick" in self.gezeigt:
            self.ansicht.view_vector(self.gezeigt["blick"], viewup=(0.0, 0.0, 1.0))
            self.ansicht.reset_camera()
            self.ansicht.render()

    def _setze_farbskala(self, skala: float, quelle: str, spitze: float) -> None:
        """Die Skala neben der Spannungsansicht; `quelle` deutsch ("Tetraedernetz", "Voxelmodell").

        Die Bausteine bleiben gemerkt, damit ein Sprachwechsel den Titel neu bauen kann (Audit 3.3,
        05.12.2026: er blieb in der alten Sprache).
        """
        self._farbskala_angaben = (skala, quelle, spitze)
        titel = f"{uebersetze('von Mises [MPa]')} ({uebersetze(quelle)})"
        if spitze > skala * 1.02:  # die Skala endet unter der Spitze
            titel += f"\n{uebersetze('Spitze')} {zahlen.zahl(spitze, 1)}"
        self._farbskala.setze(skala, titel)
        self._farbskala.show()

    def _beschrifte_neu(self) -> None:
        """Was nicht aus einem festen Text kommt, neu erzeugen.

        Die Zusammenfassungen der Bereiche, die Massenanzeige und die
        Zeile unter dem Voxelschieber entstehen aus Zahlen; sie stehen in
        keinem Katalog und muessen neu gebaut werden.
        """
        self._arbeitsoberflaeche.beschrifte_neu()
        self._baue_programmknoepfe()
        self._resonanztafel.beschrifte_neu()
        self._knicktafel.beschrifte_neu()
        for bereich in (self._drucker, self._material):
            bereich.aktualisiere()
        if self.aufbau is not None:
            self._zeige_massen()
            self._zeige_voxel()
        if self.konfiguration is not None:
            self._bauteil_beschriften()
            self._profilliste_filtern()
        self._setze_warnungen(*self._meldungen)
        # Zeilen aus Zahlen, die der Uebersetzer nicht zurückführen kann (Audit 3.3).
        self._zeige_feldglaettung()
        self._zeige_glaettungshinweis()
        angaben = getattr(self, "_farbskala_angaben", None)
        if angaben is not None and not self._farbskala.isHidden():
            if not angaben:  # Bruchgefahr: auch der Text im Bild wechselt die Sprache
                kamera = self.ansicht.camera_position
                self._zeichne_bruchgefahr()
                self.ansicht.camera_position = kamera
            elif len(angaben) == 2:
                self._setze_verformungsskala(*angaben)
            else:
                self._setze_farbskala(*angaben)

    def _oeffnen_waehlen(self) -> None:
        """Öffnen: ein Projekt, eine Konfiguration oder ein 3D-Modell (Nutzer, 27.11.2026).

        Vorher zeigte der Dialog nur Projekte; wer ein STEP laden wollte, öffnete die gleichnamige
        `.sopt` daneben und bekam deren alte Lager und Kräfte. Ein Modell legt jetzt einen leeren
        Entwurf an wie „Neu“ (siehe `oeffne`).
        """
        from voxwerk.ui.entwurf import MODELLENDUNGEN

        if self._gesperrt_durch_vorgang():
            return

        modelle = " ".join(f"*{e}" for e in MODELLENDUNGEN)
        name, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            uebersetze("Öffnen"),
            "",
            f"{uebersetze('Projekt oder 3D-Modell')} (*{pdatei.ENDUNG} {modelle} *.yaml *.yml);;"
            f"{uebersetze('Projekt')} (*{pdatei.ENDUNG});;"
            f"{uebersetze('3D-Modell, neuer Entwurf')} ({modelle});;"
            f"{uebersetze('Konfiguration')} (*.yaml *.yml)",
        )
        if name:
            self.oeffne(Path(name))

    def _neu_aus_modell(self) -> None:
        """Legt aus einem STEP oder STL einen Entwurf an.

        **Der Entwurf trägt noch kein Lager und keine Kraft.** Eines zu
        erfinden wäre genau der stille Vorgabewert, den das Projekt
        verbietet -- und zwar bei der Angabe, die über das ganze
        Ergebnis entscheidet. Stattdessen steht das Teil in der
        3D-Ansicht, und beides wird angeklickt.
        """
        if self._gesperrt_durch_vorgang():
            return
        from voxwerk.ui.entwurf import MODELLENDUNGEN

        if not self._darf_verlassen():
            return
        muster = " ".join(f"*{e}" for e in MODELLENDUNGEN)
        name, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, uebersetze("3D-Modell öffnen"), "", f"{uebersetze('3D-Modell')} ({muster})"
        )
        if not name:
            return
        self._entwurf_aus(Path(name))

    def _entwurf_aus(self, modell: Path) -> None:
        """Ein neuer, leerer Entwurf aus einem STEP oder STL; fragt Einheit (STL) und Modus.

        Eigene Methode, weil „Neu“ und „Öffnen“ (mit einem Modell statt einem Projekt) beide hier
        ankommen. Ob ungespeicherte Änderungen verlassen werden dürfen, hat der Aufrufer gefragt.
        """
        from voxwerk.ui.entwurf import entwurf_aus_modell

        einheit: str | None = None
        if modell.suffix.lower() == ".stl":
            # **STL trägt keine Einheit.** Millimeter anzunehmen wäre
            # geraten; der Leser lehnt es aus demselben Grund ab.
            einheiten = ("mm", "cm", "m", "inch")
            gewaehlt, ok = QtWidgets.QInputDialog.getItem(
                self,
                uebersetze("Längeneinheit"),
                uebersetze(
                    "STL enthält keine Einheit -- die Datei besteht nur aus Zahlen.\n"
                    "In welcher Einheit ist das Modell gezeichnet?"
                ),
                list(einheiten),
                0,
                False,
            )
            if not ok:
                return
            einheit = gewaehlt

        # **Der Modus gehört zur ersten Frage**, nicht erst in ein Feld nach dem Anlegen: Wer ein
        # Bauteil für Fräsen oder Guss anlegt, soll das gleich sagen (Roadmap, Kleine Reste).
        modi = {
            uebersetze("Anisotrop (FDM-3D-Druck)"): "fdm",
            uebersetze("Isotrop (kein Druckverfahren)"): "isotrop",
        }
        gewaehlt_modus, ok = QtWidgets.QInputDialog.getItem(
            self,
            uebersetze("Modus"),
            uebersetze("Wie wird das Bauteil hergestellt?"),
            list(modi),
            0,
            False,
        )
        if not ok or gewaehlt_modus not in modi:
            return
        modus = modi[gewaehlt_modus]

        from voxwerk.optimize import speichergrenze

        try:
            # Der freie Speicher begrenzt den Startwert der Voxelkante nach unten (nie so fein,
            # dass die Optimierung nicht hineinpasst); unbekannt (None) heißt keine Grenze.
            entwurf = entwurf_aus_modell(
                modell,
                quellen=profilquellen(None),
                einheit=einheit,
                modus=modus,
                verfuegbar_gb=speichergrenze.verfuegbarer_speicher_gb(),
            )
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Neu aus 3D-Modell"), str(fehler))
            return

        # Die Konfiguration gehört neben das Modell; geschrieben wird sie
        # erst beim Speichern, wenn Lager und Kraft stehen.
        self._projektdatei = None
        self._lose_laeufe = []
        self._projekt = None
        self._maschine_name = None
        self._optimierung_name = None
        self.pfad = modell.with_suffix(".yaml")
        self.konfiguration = entwurf
        self._vergiss_vorgemerktes()
        self._fuelle_felder()
        self._setze_bedienbar(True)
        self._baue_oder_zeige()
        self._geaendert = False
        self._aenderung()  # ein neuer Entwurf ist noch nirgends gespeichert
        self._zeige_was_fehlt()
        if entwurf.warnungen:  # etwa: der Startwert der Voxelkante ist wegen des Speichers gröber
            self._setze_warnungen(entwurf.warnungen)

    def _baue_oder_zeige(self) -> None:
        """Nach dem Laden: bauen, wenn eine Bauteillage feststeht, sonst nur das Bauteil zeigen.

        Ohne Lage gibt es nichts zu bauen: Die legt der Nutzer fest. Ein Warnfenster beim Öffnen
        wäre der falsche Empfang (M8-Test, 24.11.2026).
        """
        # Aufbau und Vorschau des vorigen Projekts gelten nicht mehr; scheitert der neue Aufbau,
        # bliebe sonst das alte Bauteil samt System stehen (Audit B5).
        self.aufbau = None
        self.vorschau = None
        self._ergebnis_vergessen()
        self._farbskala.hide()
        k = self.konfiguration
        if k is not None and k.modus != "isotrop" and self._gewaehlte_lage() is None:
            self._zeige_vorschau()
        else:
            self._uebernehmen()

    def _zeige_was_fehlt(self) -> None:
        """Sagt in der Statuszeile, was bis zum Rechnen noch fehlt."""
        from voxwerk.ui.entwurf import was_fehlt

        if self.konfiguration is None:
            return
        if self.konfiguration.modus != "isotrop" and self._gewaehlte_lage() is None:
            self.statusBar().showMessage(
                "Es fehlt die Bauteillage. Wähle im Reiter VORBEREITEN 'Bettfläche' und klicke die "
                "Fläche an, auf der das Bauteil gedruckt wird."
            )
            return
        offen = was_fehlt(self.konfiguration)
        if offen:
            self.statusBar().showMessage(uebersetze(offen[0]))

    def _vergiss_vorgemerktes(self) -> None:
        """Vorgemerkte Markierungen und gesammelte Stellen gehören zum alten Stand und entfallen.

        Wer ein Projekt öffnet oder ein neues Modell anlegt, arbeitet ab hier an der Konfiguration,
        die eben gelesen wurde. Blieben die Markierungen stehen, kämen sie ein zweites Mal dazu:
        nach „Speichern unter“ (das Projekt wird aus der Datei neu geöffnet, die Lage stand schon
        darin) kam „Doppelte Namen in 'druckrichtungen': Bauteillage 1“ (M8-Test, 24.11.2026).
        """
        self._neue.clear()
        self._sammlung = []
        if self._symmetriefenster is not None:
            self._symmetrie_abgebrochen()
        self._bett_abgebrochen()
        if self._auswahlfenster is not None:
            self._auswahlfenster.zeige([])
        # Die Kalibrierung gilt für das Bauteil, an dem gemessen wurde (Audit B25, 04.12.2026).
        self._messpunkte = []

    def oeffne(self, pfad: Path) -> None:
        """Oeffnet ein Projekt (.sopt) oder eine Konfiguration und baut die Aufgabe auf.

        Bei ungespeicherten Aenderungen fragt das Fenster zuerst. Ein STEP oder STL wird kein
        Projekt, sondern ein neuer, leerer Entwurf wie bei „Neu“ (`_entwurf_aus`).
        """
        from voxwerk.ui.entwurf import MODELLENDUNGEN

        if self._gesperrt_durch_vorgang():
            return
        if not self._darf_verlassen():
            return
        pfad = Path(pfad)
        if pfad.suffix.lower() in MODELLENDUNGEN:
            self._entwurf_aus(pfad)
            return
        offen: pdatei.Geoeffnet | None = None
        konfig_pfad = pfad
        if pfad.suffix.lower() == pdatei.ENDUNG:
            # **Ein Projekt, ein Fenster:** Ist es in einem anderen Fenster offen, kommt jenes
            # nach vorn, und hier wird nichts geöffnet (beide teilten sich sonst Arbeitsordner
            # und Läufe).
            if not self._wache.bewacht(pfad) and Instanzwache.melde(pfad):
                QtWidgets.QMessageBox.information(
                    self,
                    uebersetze("Projekt"),
                    uebersetze(
                        "Dieses Projekt ist schon in einem anderen Fenster geöffnet. "
                        "Es wurde nach vorn geholt."
                    ),
                )
                return
            try:
                offen = pdatei.oeffne_projekt(pfad)
            except (OSError, ValueError) as fehler:
                self._wache.bewache(self._projektdatei)
                QtWidgets.QMessageBox.critical(self, uebersetze("Projekt"), str(fehler))
                return
            konfig_pfad = offen.konfiguration
        try:
            konfiguration = lies_konfiguration(konfig_pfad)
        except (OSError, ValueError) as fehler:
            self._wache.bewache(self._projektdatei)
            QtWidgets.QMessageBox.critical(self, "Konfiguration", str(fehler))
            return

        self._projektdatei = pfad if offen is not None else None
        self._lose_laeufe = []
        self._projekt = offen
        self._maschine_name = offen.daten.maschine_name if offen is not None else None
        self._optimierung_name = offen.daten.optimierung_name if offen is not None else None
        self.pfad = konfig_pfad
        self.konfiguration = konfiguration
        self._vergiss_vorgemerktes()
        self._fuelle_felder()
        self._setze_bedienbar(True)
        self._baue_oder_zeige()
        self._geaendert = False
        self._aktualisiere_titel()
        self._merke_zuletzt(pfad)
        self._wache.bewache(self._projektdatei)  # ab jetzt gehört dieses Projekt diesem Fenster
        if offen is not None:
            self._geaendert = False
            self._behandle_abweichungen(offen.daten)
            self._zeige_letztes_ergebnis(pfad)

    def _zeige_letztes_ergebnis(self, projekt: Path) -> None:
        """Zeigt das Ergebnis des letzten Laufs mit `ergebnis.stl` (Nutzer, 09.11.2026).

        Wer ein Projekt mit Läufen öffnet, will meist sehen, was dabei herausgekommen ist, und
        nicht erst den Umweg über „Läufe ..." gehen. Scheitert das Zeigen, bleibt das Projekt
        trotzdem offen; der Lauf ist dann über „Läufe ..." erreichbar.
        """
        # Das Zeigen ändert das Projekt nicht; den Zustand von vorher (etwa nach einer Wahl bei
        # Abweichungen zur Bibliothek) stellen wir danach genau so wieder her.
        geaendert = self._geaendert
        try:
            mit_ergebnis = [x for x in pdatei.lies_laeufe(projekt) if x.hat_ergebnis]
            if mit_ergebnis:
                self._zeige_ergebnis(mit_ergebnis[-1].ordner)
        except (OSError, ValueError, RuntimeError) as fehler:
            self.statusBar().showMessage(f"Das letzte Ergebnis ließ sich nicht zeigen: {fehler}")
        self._geaendert = geaendert
        self._aktualisiere_titel()

    def _fuelle_felder(self) -> None:
        k = self.konfiguration
        assert k is not None
        for feld in (
            self._voxel,
            self._reduktion,
            self._schichthoehe,
            self._winkel,
            self._bruecke,
            self._stuetzmodus,
            self._bruecke_an,
            self._dicke_an,
            self._durchmesser,
            self._wandzahl,
            self._wandbreite,
            self._zielmasse,
            self._verformung_an,
            self._verformung_mm,
        ):
            feld.blockSignals(True)

        d = k.drucker
        self._schichthoehe.setze_intern(d.schichthoehe_mm)
        self._winkel.setValue(anzeigewinkel(d.ueberhangwinkel_grad))
        self._bruecke.setze_intern(d.bruecken_laenge_mm)
        self._stuetzmodus.setCurrentIndex(self._stuetzmodus.findData(d.stuetzmodus_wirksam))
        self._bruecke_an.setChecked(d.bruecke_aktiv)
        self._dicke_an.setChecked(d.mindestdicke_aktiv)
        self._durchmesser.setze_intern(d.min_durchmesser_xy_mm)
        self._setze_wand(d)
        # **Erst die Grenze, dann der Wert.** Andersherum schneidet der
        # Schieber den Wert aus der Datei stillschweigend zurecht -- genau
        # das ist beim ersten Probelauf passiert: Aus h = 2,0 mm wurden
        # 1,0 mm und aus 46.800 Elementen 318.087, ohne ein Wort.
        self._setze_voxelgrenze(d.min_durchmesser_xy_mm, k.voxelgroesse_mm)
        self._setze_glaettung(k.experte)
        self._voxel.setValue(int(round(k.voxelgroesse_mm * SCHIEBER_JE_MM)))
        if k.ziel.einheit == "prozent":
            self._reduktion.setValue(int(round(k.ziel.wert)))
        self._ziel_offen = None if k.ziel.einheit == "prozent" else k.ziel
        self._verformung_an.setChecked(k.ziel.verformung_mm is not None)
        self._verformung_mm.setze_intern(k.ziel.verformung_mm or VERFORMUNG_STANDARD_MM)
        self._zeige_original_schalter()
        self._setze_sicherheitsfaktor(k.material.sicherheitsfaktor)
        self._aktion_profil.setEnabled(False)

        self._profile_einlesen()
        self._profilliste_filtern()
        self._aktion_material.setEnabled(True)
        self._aktion_material_hinzufuegen.setEnabled(True)
        self._knopf_lasten.setEnabled(True)
        self._material_entwurf = None

        iso = k.modus == "isotrop"
        self._modus.blockSignals(True)
        self._modus.setCurrentIndex(max(self._modus.findData(k.modus), 0))
        self._modus.blockSignals(False)
        self._drucker.setVisible(not iso)

        self._lage.blockSignals(True)
        self._lage.clear()
        # **Bei `kurzsimulation` wird nichts geraten.** Das Konzept laesst
        # die Wahl beim Nutzer ("Das Programm waehlt nie eine Richtung, die
        # der Nutzer nicht genannt hat"), und ein stiller Vorgabewert ist
        # ohnehin verboten. Ein Bauteil in der falschen Druckrichtung sieht
        # man dem Ergebnis nicht an.
        if k.richtung_wahl == KURZSIMULATION:
            uebersetzter_eintrag(self._lage, "(noch nicht gewählt)", None)
        self._fuelle_lagen(k.bettflaechen)
        stand = self._lage.findData(k.richtung_wahl)
        self._lage.setCurrentIndex(max(stand, 0))
        self._lage.blockSignals(False)

        self._fuelle_bibliothekslisten()
        self._setze_extras_aus_projekt()
        # Erst nach dem ersten Füllen verbinden, aber nur einmal: Jedes Öffnen verband sonst neu,
        # und der Handler lief mehrfach (Audit B10, 04.12.2026).
        if not self._materialprofil_verbunden:
            self._materialprofil.currentTextChanged.connect(self._materialprofil_gewaehlt)
            self._materialprofil_verbunden = True

        for feld in (
            self._voxel,
            self._reduktion,
            self._schichthoehe,
            self._winkel,
            self._bruecke,
            self._stuetzmodus,
            self._bruecke_an,
            self._dicke_an,
            self._durchmesser,
            self._wandzahl,
            self._wandbreite,
            self._zielmasse,
            self._verformung_an,
            self._verformung_mm,
        ):
            feld.blockSignals(False)
        # Die Signale waren gesperrt; die Freigaben folgen sonst erst der nächsten Änderung
        # (Audit B13, 04.12.2026).
        self._druckfelder_freigeben()

        self._bauteil_beschriften()
        self._arbeitsoberflaeche.aktualisiere()

    def _bauteil_beschriften(self) -> None:
        """Die Kopfzeile ueber dem Dialog -- sie enthaelt Zahlen und Namen."""
        from voxwerk.ui.sprache import uebersetze

        k = self.konfiguration
        if k is None:
            return
        bereiche = _anzahl(
            len(k.geschuetzt),
            uebersetze("geschützter Bereich"),
            uebersetze("geschützte Bereiche"),
        )
        lage = (
            ""
            if k.modus == "isotrop"
            else f"{uebersetze('Lage')}: {lagename_anzeige(k.richtung_wahl)}, "
        )
        self._bauteil.setText(
            f"<b>{k.bauraum_datei.name}</b><br>{lage}"
            f"{lagerzahl(len(k.lager))}, "
            f"{kraftzahl(len(k.kraefte))}, "
            f"{bereiche}"
        )

    def _setze_bedienbar(self, an: bool) -> None:
        for teil in (
            self._knopf_rechnen,
            self._knopf_analyse,
            self._knopf_kalibrieren,
            self._knopf_original,
        ):
            teil.setEnabled(an)
        self._speichern.setEnabled(an)
        self._speichern_unter_aktion.setEnabled(an)
        self._bauteil_ersetzen_aktion.setEnabled(an)
        # Auch Neu, Öffnen, Vorschau und Übernehmen: Ein Projektwechsel mitten im Lauf schrieb
        # dessen Ergebnis ins neue Projekt (Audit B2, 04.12.2026).
        # Ohne Projekt (Programmstart) bleiben Neu und Öffnen frei: Sonst käme man zu keinem.
        frei = an or self.konfiguration is None
        for kennung, wert in (
            ("datei.neu", frei),
            ("datei.oeffnen", frei),
            ("rechnen.vorschau", an),
        ):
            knopf = self._knoepfe.get(kennung)
            if knopf is not None:
                knopf.setEnabled(wert)
        # Ohne Bauteil gibt es nichts zu markieren; ein Lauf (an=False) ändert daran nichts.
        offen = self.konfiguration is not None
        for kennung, knopf in self._knoepfe.items():
            if kennung.startswith(BRAUCHT_BAUTEIL):
                knopf.setEnabled(offen)
        self._arbeitsoberflaeche.zeige_start(not offen)
        self._arbeitsoberflaeche.anwenden.setEnabled(an)
        if an:
            self._neu_fertig_anbieten()
        else:
            self._knopf_neu_fertig.setEnabled(False)

    # ----------------------------------------------------------------- #
    # Reaktionen
    # ----------------------------------------------------------------- #

    def _reduktion_geaendert(self) -> None:
        self._ziel_offen = None  # der Nutzer hat entschieden
        self._aenderung()
        self._zeige_massen()

    def _einheit_gewechselt(self) -> None:
        """Die Zahl im Feld umrechnen, nicht die Masse aendern.

        Wer von g auf kg stellt, meint dieselbe Masse in anderer Schrift.
        Die Zahl stehen zu lassen hiesse, das Bauteil tausendmal schwerer
        zu machen -- und der Schieber spraenge mit.

        **Das Feld merkt sich die Masse in t** (`EinheitenFeld`) und rechnet
        nur zur Anzeige um; die Nachkommastellen folgen aus der Einheit
        (`einheiten.stellen`). Mit zwei Stellen wurden früher aus 125,66 g
        beim Umschalten 0,13 kg: Die Masse war gerundet, und wer danach
        tippte, rechnete mit der gerundeten Zahl weiter.
        """
        self._zielmasse.setze_einheit(eh.einheit("masse", self._masseneinheit.currentText()))

    def _zielmasse_geaendert(self) -> None:
        """Konzept: "eine Eingabe der Zielmasse stellt den Prozentwert um"."""
        if self.aufbau is None:
            return
        self._aenderung()
        ausgang = self.aufbau.aufgabe.entwurfsraum_masse_t() * 1e6
        try:
            prozent = reduktion_aus_zielmasse(self._zielmasse.intern() / eh.GRAMM_IN_T, ausgang)
        except ValueError as fehler:
            self.statusBar().showMessage(str(fehler), 8000)
            self._zeige_massen()
            return
        self._reduktion.blockSignals(True)
        self._reduktion.setValue(int(round(prozent)))
        self._reduktion.blockSignals(False)
        self._zeige_massen()

    def _voxel_geaendert(self) -> None:
        self._veraltet = True
        self._zeige_voxel()
        self._zeige_warnungen()  # über d_min / 4 steht ein Hinweis, sobald der Schieber dort ist

    def _wand_geaendert(self, *_: object) -> None:
        """Wandzahl oder Wandbreite gestellt: der Durchmesser folgt (2 * Zahl * Breite)."""
        self._wand_gilt = True
        self._durchmesser.blockSignals(True)
        self._durchmesser.setze_intern(
            mindestdicke_aus_wand(self._wandzahl.value(), self._wandbreite.intern())
        )
        self._durchmesser.blockSignals(False)
        self._vorgaben_geaendert()

    def _durchmesser_getippt(self, *_: object) -> None:
        self._wand_gilt = False

    def _setze_wand(self, d) -> None:
        """Die Wandfelder aus den Vorgaben; ohne Herkunft bleibt die Wand ungültig."""
        for feld in (self._wandzahl, self._wandbreite):
            feld.blockSignals(True)
        if d.wandzahl is not None and d.wandbreite_mm is not None:
            self._wandzahl.setValue(d.wandzahl)
            self._wandbreite.setze_intern(d.wandbreite_mm)
            self._wand_gilt = True
        else:
            self._wand_gilt = False
        for feld in (self._wandzahl, self._wandbreite):
            feld.blockSignals(False)

    def _drucker_vorgaben(self):
        """Die Druckwerte aus den Feldern; wirft ValueError bei Widerspruch."""
        wand = {}
        d = self._durchmesser.intern()
        if self._wand_gilt:
            d = mindestdicke_aus_wand(self._wandzahl.value(), self._wandbreite.intern())
            wand = {"wandzahl": self._wandzahl.value(), "wandbreite_mm": self._wandbreite.intern()}
        modus = self._stuetzmodus.currentData()
        bisher = self.konfiguration.drucker if self.konfiguration is not None else None
        gespeichert = (
            None
            if bisher is not None
            and bisher.stuetzmodus is None
            and bisher.stuetzmodus_wirksam == modus
            else modus
        )
        return DruckerVorgaben(
            schichthoehe_mm=self._schichthoehe.intern(),
            ueberhangwinkel_grad=anzeigewinkel(self._winkel.value()),
            bruecken_laenge_mm=self._bruecke.intern(),
            min_durchmesser_xy_mm=d,
            bruecke_aktiv=self._bruecke_an.isChecked(),
            support_aktiv=modus != "unbeschraenkt",
            stuetzmodus=gespeichert,
            mindestdicke_aktiv=self._dicke_an.isChecked(),
            **wand,
        )

    def _druckfelder_freigeben(self) -> None:
        """Welche Druckfelder gelten: abhängig von Stützmodus, Brücke und Mindestdicke."""
        bewerten = self._stuetzmodus.currentData() != "unbeschraenkt"
        self._winkel.setEnabled(bewerten)
        self._bruecke_an.setEnabled(bewerten)
        self._bruecke.setEnabled(bewerten and self._bruecke_an.isChecked())
        for feld in (self._wandzahl, self._wandbreite, self._durchmesser):
            feld.setEnabled(self._dicke_an.isChecked())

    def _vorgaben_geaendert(self) -> None:
        self._veraltet = True
        self._druckfelder_freigeben()
        self._setze_voxelgrenze(self._durchmesser.intern(), self._voxel.value() / SCHIEBER_JE_MM)
        self._zeige_voxel()
        self._zeige_warnungen()
        self._drucker.aktualisiere()
        self._material.aktualisiere()

    def _material_geaendert(self) -> None:
        """Der Sicherheitsfaktor im Hauptdialog wurde gestellt."""
        if self.konfiguration is None:
            return
        from dataclasses import replace as _ersetze

        self._setze_material_entwurf(
            _ersetze(self._material_stand(), sicherheitsfaktor=self._sicherheit.value())
        )

    def _material_stand(self):
        """Der Satz Werte, der gerade gilt: der Entwurf, sonst die Datei."""
        if self._material_entwurf is not None:
            return self._material_entwurf
        return self.konfiguration.material

    def _setze_material_entwurf(self, profil) -> None:
        """Einen geaenderten Satz Werte uebernehmen -- oder verwerfen.

        Stimmt er mit der Profildatei ueberein, ist er kein Entwurf mehr;
        dann darf auch nicht weiter "ungespeichert" dastehen. Das ist
        nicht nur Kosmetik: Nach einem Dialog, in dem niemand etwas
        geaendert hat, haette der Knopf sonst zum Schreiben gedraengt.
        """
        if not weicht_ab(profil, self.konfiguration.material):
            self._material_entwurf = None
        else:
            self._material_entwurf = profil

        self._setze_sicherheitsfaktor(self._material_stand().sicherheitsfaktor)

        offen = self._material_entwurf is not None
        self._aktion_profil.setEnabled(offen)
        self._material.aktualisiere()
        if offen:
            self.statusBar().showMessage(
                "Die Materialwerte weichen vom Profil ab. Sie gehören **ins Profil** -- "
                "'Profil speichern' schreibt sie dorthin; sonst wird weiter mit den "
                "Werten aus der Datei gerechnet.",
                10000,
            )

    def _material_aendern(self) -> None:
        """Die Maske mit allen Werten des Profils oeffnen."""
        if self.konfiguration is None:
            return
        stand = self._material_stand()
        klasse = IsotropMaterialDialog if stand.ist_isotrop else MaterialDialog
        dialog = klasse(stand, self, self._einheiten)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self._setze_material_entwurf(dialog.profil)

    def _profile_einlesen(self) -> None:
        """Alle Profile des Ordners lesen und die Filter fuellen.

        Gelesen wird **einmal** beim Oeffnen: Wer ein Profil waehlt,
        soll nicht auf die Platte warten, und vierzehn kleine
        YAML-Dateien kosten nichts.
        """
        # **Aus allen Quellen**, nicht nur aus dem Projektordner: die
        # mitgelieferten, die eigenen und die neben der Konfiguration.
        # Vorher wurde nur neben der Konfiguration gesucht -- eine
        # installierte Fassung fand damit gar nichts.
        self._profile = {}
        quellen = profilquellen(self.pfad)
        isotrop = self.konfiguration is not None and self.konfiguration.modus == "isotrop"
        for name in profilnamen_aus_quellen(quellen, isotrop=isotrop):
            try:
                self._profile[name] = finde_profil_in_quellen(name, quellen)[0]
            except ValueError:
                # Ein unlesbares Profil darf die Liste nicht verhindern;
                # waehlbar ist es dann nicht.
                continue

        self._hersteller.blockSignals(True)
        self._materialklasse.blockSignals(True)
        self._hersteller.clear()
        self._materialklasse.clear()
        uebersetzter_eintrag(self._hersteller, ALLE, None)
        uebersetzter_eintrag(self._materialklasse, ALLE, None)
        for wert in sorted({p.hersteller for p in self._profile.values() if p.hersteller}):
            self._hersteller.addItem(wert, wert)
        for wert in sorted({p.klasse for p in self._profile.values() if p.klasse}):
            self._materialklasse.addItem(wert, wert)
        self._hersteller.blockSignals(False)
        self._materialklasse.blockSignals(False)

    def _profilliste_filtern(self) -> None:
        """Zeigt ausschließlich Profile, die zu den gewählten Filtern passen."""
        if self.konfiguration is None:
            return
        hersteller = self._hersteller.currentData()
        klasse = self._materialklasse.currentData()
        gewaehlt = self.konfiguration.material_name

        passend = [
            name
            for name, profil in sorted(self._profile.items())
            if (hersteller is None or profil.hersteller == hersteller)
            and (klasse is None or profil.klasse == klasse)
        ]

        self._materialprofil.blockSignals(True)
        self._materialprofil.clear()
        self._materialprofil.addItems(passend)
        self._materialprofil.setCurrentIndex(self._materialprofil.findText(gewaehlt))
        self._materialprofil.blockSignals(False)
        name = self.konfiguration.material.name
        anzeige = materialname_anzeige(self._material_anzeigename(name))
        # Qt zeichnet linksbündigen Text bei Menüknöpfen ohne das CSS-Padding.
        self._materialauswahl.setText(f"\u00a0\u00a0{anzeige}")
        self._materialauswahl.setAccessibleName(anzeige)
        self._materialauswahl.setToolTip(
            materialname_anzeige(name) if anzeige != materialname_anzeige(name) else ""
        )

    @staticmethod
    def _material_anzeigename(name: str) -> str:
        """Zeigt den Namen ohne nachgestellte Klammerzusätze."""
        return re.sub(r"(?:\s*\([^()]*\))+\s*$", "", name).strip() or name

    def _hersteller_gewaehlt(self) -> None:
        hersteller = self._hersteller.currentData()
        klasse = self._materialklasse.currentData()
        self._materialklasse.blockSignals(True)
        self._materialklasse.clear()
        uebersetzter_eintrag(self._materialklasse, ALLE, None)
        klassen = {
            p.klasse
            for p in self._profile.values()
            if p.klasse and (hersteller is None or p.hersteller == hersteller)
        }
        for wert in sorted(klassen):
            self._materialklasse.addItem(wert, wert)
        index = self._materialklasse.findData(klasse)
        self._materialklasse.setCurrentIndex(max(0, index))
        self._materialklasse.blockSignals(False)
        self._profilliste_filtern()

    def _materialmenue_fuellen(self) -> None:
        self._materialmenue.clear()
        # `clear` löscht die Untermenüs nicht; jedes Öffnen legte sonst alle neu dazu (Audit B25).
        for alt in getattr(self, "_material_untermenues", []):
            alt.setParent(None)
            alt.deleteLater()
        self._material_untermenues = []
        profile = getattr(self, "_profile", {})
        gewaehlt = self.konfiguration.material_name if self.konfiguration is not None else None
        for hersteller in sorted({p.hersteller for p in profile.values()}):
            menue = QtWidgets.QMenu(
                uebersetze(hersteller or "Ohne Hersteller"), self._materialmenue
            )
            menue.setToolTipsVisible(True)
            self._material_untermenues.append(menue)
            self._materialmenue.addMenu(menue)
            for name, profil in sorted(profile.items(), key=lambda paar: paar[1].name):
                if profil.hersteller != hersteller:
                    continue
                anzeige = self._material_anzeigename(profil.name)
                aktion = menue.addAction(materialname_anzeige(anzeige))
                if anzeige != profil.name:
                    aktion.setToolTip(materialname_anzeige(profil.name))
                aktion.setCheckable(True)
                aktion.setChecked(name == gewaehlt)
                aktion.setData(name)
                aktion.triggered.connect(lambda _an, n=name: self._material_aus_menue(n))
        if profile:
            self._materialmenue.addSeparator()
        self._materialmenue.addAction(
            uebersetze("Materialprofil importieren ..."), self._material_importieren
        )
        export = self._materialmenue.addAction(
            uebersetze("Aktives Profil exportieren ..."), self._material_exportieren
        )
        export.setEnabled(self.konfiguration is not None)

    def _material_exportieren(self) -> None:
        if self.konfiguration is None:
            return
        profil = self._material_stand()
        titel = uebersetze("Aktives Profil exportieren ...")
        dialog = QtWidgets.QFileDialog(self, titel)
        dialog.setAcceptMode(QtWidgets.QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilter(uebersetze("Materialprofil (*.yaml *.yml)"))
        dialog.setDefaultSuffix("yaml")
        try:
            dateiname = bib.pruefe_name(profil.name)
        except ValueError:
            dateiname = "material"
        dialog.selectFile(f"{dateiname}.yaml")
        angenommen = dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
        dateien = dialog.selectedFiles() if angenommen else []
        dialog.deleteLater()
        if not dateien:
            return
        try:
            ziel = schreibe_profil(dateien[0], profil)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, titel, uebersetze(str(fehler)))
            return
        self.statusBar().showMessage(f"{uebersetze('Materialprofil exportiert')}: {ziel}", 8000)

    def _material_importieren(self) -> None:
        titel = uebersetze("Materialprofil importieren ...")
        quelle, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, titel, "", uebersetze("Materialprofil (*.yaml *.yml)")
        )
        if not quelle:
            return
        try:
            profil = lies_profil(quelle)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.warning(self, titel, uebersetze(str(fehler)))
            return

        belegt = {n.casefold() for n in profilnamen_aus_quellen(profilquellen(self.pfad))}
        belegt.update(p.name.casefold() for p in getattr(self, "_profile", {}).values())
        if self.konfiguration is not None:
            belegt.add(self.konfiguration.material.name.casefold())
        name = profil.name
        while True:
            try:
                name = bib.pruefe_name(name)
                if name.casefold() in belegt:
                    raise ValueError(
                        "Dieser Profilname ist bereits vergeben. Wähle einen anderen Namen."
                    )
                break
            except ValueError as fehler:
                name, ok = QtWidgets.QInputDialog.getText(
                    self, titel, uebersetze(str(fehler)), text=name
                )
                if not ok:
                    return

        try:
            schreibe_profil(eigene_profile() / f"{name}.yaml", replace(profil, name=name))
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, titel, uebersetze(str(fehler)))
            return
        self._profile_einlesen()
        self._profilliste_filtern()
        self.statusBar().showMessage(f"{uebersetze('Materialprofil importiert')}: {name}", 8000)

    def _material_aus_menue(self, name: str) -> None:
        profil = self._profile[name]
        index = self._hersteller.findData(profil.hersteller or None)
        self._hersteller.setCurrentIndex(max(0, index))
        self._materialklasse.setCurrentIndex(0)
        self._materialprofil_gewaehlt(name)

    def _materialprofil_gewaehlt(self, name: str) -> None:
        """Ein anderes gespeichertes Profil waehlen.

        Das Menue war gebaut und **nicht verdrahtet**: Wer darin etwas
        anderes auswaehlte, bekam weiter das Profil aus der Datei. Ein
        Auswahlmenue, das nichts auswaehlt, ist schlimmer als keines.
        """
        if not name or self.konfiguration is None or self.pfad is None:
            return
        if name == self.konfiguration.material_name and self._material_entwurf is None:
            return
        try:
            profil = finde_profil_in_quellen(name, profilquellen(self.pfad))[0]
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, "Materialprofil", str(fehler))
            return

        self._setze_material(profil, name)

    def _setze_material(self, profil, name: str) -> None:
        """Ein Profil als das geltende Material setzen."""
        from dataclasses import replace

        # Ein anderes Profil ist eine andere Rechnung, kein Entwurf: Es
        # steht als Datei da, also darf damit gerechnet werden. Der
        # Entwurf faellt weg -- er gehoerte zum alten Profil.
        self.konfiguration = replace(self.konfiguration, material=profil, material_name=name)
        self._material_entwurf = None
        self._setze_sicherheitsfaktor(profil.sicherheitsfaktor)
        self._aktion_profil.setEnabled(False)
        self._veraltet = True
        self._material.aktualisiere()
        self._profilliste_filtern()
        self._zeige_massen()
        self.statusBar().showMessage(
            f"Materialprofil '{name}' geladen. 'Übernehmen' rechnet damit weiter.", 8000
        )

    def _material_hinzufuegen(self) -> None:
        """Legt aus der ausdrücklich benannten Vorlage ein eigenes Profil an."""
        from dataclasses import replace

        from voxwerk.config.material import schreibe_profil

        if self.konfiguration is None:
            return
        titel = uebersetze("Material hinzufügen ...")
        name, ok = QtWidgets.QInputDialog.getText(
            self,
            titel,
            uebersetze(
                "Name des neuen Materials. Als Vorlage dienen die aktuell angezeigten "
                "Materialwerte; diese lassen sich im nächsten Schritt bearbeiten."
            ),
        )
        if not ok:
            return
        try:
            name = bib.pruefe_name(name)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, titel, uebersetze(str(fehler)))
            return
        ziel = eigene_profile() / (name + ".yaml")
        if name in self._profile or ziel.exists():
            QtWidgets.QMessageBox.warning(
                self,
                titel,
                uebersetze("Dieser Profilname ist bereits vergeben. Wähle einen anderen Namen."),
            )
            return
        vorlage = replace(self._material_stand(), name=name)
        klasse = IsotropMaterialDialog if vorlage.ist_isotrop else MaterialDialog
        dialog = klasse(vorlage, self, self._einheiten)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        profil = replace(dialog.profil, name=name)
        try:
            schreibe_profil(ziel, profil)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, titel, uebersetze(str(fehler)))
            return
        self._profile_einlesen()
        self._setze_material(profil, name)

    def _profil_speichern(self) -> None:
        """Den geaenderten Faktor in eine Profildatei schreiben.

        **Mit der Wahl, wohin.** Ein Materialprofil liegt neben dem Projekt
        und wird von jedem Lauf benutzt, der es nennt -- es ohne Frage zu
        ueberschreiben hiesse, fremde Projekte zu aendern. Deshalb zuerst
        die Frage nach dem Namen; der alte ist vorgeschlagen.
        """
        from dataclasses import replace as _ersetze

        from voxwerk.config.material import schreibe_profil

        if self.konfiguration is None or self.pfad is None:
            return
        # **In den eigenen Ordner.** Wer ein Filament einmal vermessen
        # hat, will es in jedem Projekt wiederfinden. Die mitgelieferten
        # Profile liegen seit dem 24.10.2026 im Paket -- dorthin zu
        # schreiben hiesse, in die Installation zu schreiben, und beim
        # naechsten Update waere es weg.
        ordner = eigene_profile()
        name, ok = QtWidgets.QInputDialog.getText(
            self,
            "Profil speichern",
            f"Dateiname des Profils. Gespeichert wird nach\n{ordner}\n"
            "und gilt damit für alle Projekte; ein vorhandener Name wird ersetzt:",
            text=self.konfiguration.material_name,
        )
        if not ok or not name.strip():
            return
        try:
            # Der Name wird ein Dateiname: dieselbe Prüfung wie in der Bibliothek, sonst führte
            # etwa „../x“ aus dem Ordner hinaus (Audit B25, 04.12.2026).
            name = bib.pruefe_name(name)
            neu = _ersetze(self._material_stand(), name=name)
            ziel = schreibe_profil(ordner / f"{name}.yaml", neu)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, "Profil speichern", str(fehler))
            return

        from dataclasses import replace

        self.konfiguration = replace(self.konfiguration, material=neu, material_name=name)
        self._material_entwurf = None
        self._setze_sicherheitsfaktor(neu.sicherheitsfaktor)
        # Neu einlesen: Die Liste und die sichtbare Auswahl zeigen das neue Profil (Audit B25).
        self._profile_einlesen()
        self._profilliste_filtern()
        self._aktion_profil.setEnabled(False)
        self._veraltet = True
        self._material.aktualisiere()
        self.statusBar().showMessage(
            f"Profil geschrieben: {ziel}. 'Übernehmen' rechnet damit weiter.", 10000
        )

    def _druckerprofil_gewaehlt(self, name: str) -> None:
        self._aktualisiere_loeschknoepfe()
        if not name or name.startswith("("):
            return
        if name in bib.liste_eintraege(bib.ART_MASCHINE):
            try:
                self._setze_maschine(bib.lies_maschine(name))
            except ValueError as fehler:
                QtWidgets.QMessageBox.warning(self, uebersetze("Maschine"), str(fehler))
                return
            self._maschine_name = name
            self._aenderung()
            return
        try:
            profil = finde_druckerprofil(name, _druckerordner(self.pfad))
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, "Druckerprofil", str(fehler))
            return
        self._setze_maschine(profil.vorgaben)

    def _setze_maschine(self, v) -> None:
        """Die Maschinenwerte in die Felder schreiben (die Lage bleibt)."""
        self._schichthoehe.setze_intern(v.schichthoehe_mm)
        self._winkel.setValue(anzeigewinkel(v.ueberhangwinkel_grad))
        self._bruecke.setze_intern(v.bruecken_laenge_mm)
        self._stuetzmodus.setCurrentIndex(self._stuetzmodus.findData(v.stuetzmodus_wirksam))
        self._bruecke_an.setChecked(v.bruecke_aktiv)
        self._dicke_an.setChecked(v.mindestdicke_aktiv)
        self._durchmesser.setze_intern(v.min_durchmesser_xy_mm)
        self._setze_wand(v)

    # ----------------------------------------------------------------- #
    # Bibliotheken: Maschine und Optimierung
    # ----------------------------------------------------------------- #

    def _fuelle_bibliothekslisten(self) -> None:
        """Die Auswahllisten aus den Bibliotheken fuellen; wirkt nicht auf die Felder."""
        maschinen = list(bib.liste_eintraege(bib.ART_MASCHINE))
        try:
            alt = [n for n in liste_profilnamen(_druckerordner(self.pfad)) if n not in maschinen]
        except ValueError:
            alt = []
        self._druckerprofil.blockSignals(True)
        self._druckerprofil.clear()
        uebersetzter_eintrag(self._druckerprofil, "(aus der Datei)")
        self._druckerprofil.addItems(maschinen + alt)
        if self._maschine_name in maschinen:
            self._druckerprofil.setCurrentText(self._maschine_name)
        self._druckerprofil.blockSignals(False)

        self._optimierungswahl.blockSignals(True)
        self._optimierungswahl.clear()
        uebersetzter_eintrag(self._optimierungswahl, "(aus dem Projekt)")
        eintraege = list(bib.liste_eintraege(bib.ART_OPTIMIERUNG))
        self._optimierungswahl.addItems(eintraege)
        if self._optimierung_name in eintraege:
            self._optimierungswahl.setCurrentText(self._optimierung_name)
        self._optimierungswahl.blockSignals(False)
        self._aktualisiere_loeschknoepfe()

    def _aktualisiere_loeschknoepfe(self) -> None:
        self._aktion_masch_loeschen.setEnabled(
            self._druckerprofil.currentText() in bib.liste_eintraege(bib.ART_MASCHINE)
        )
        self._aktion_opt_loeschen.setEnabled(
            self._optimierungswahl.currentText() in bib.liste_eintraege(bib.ART_OPTIMIERUNG)
        )

    def _frage_eintragsname(self, titel: str, vorschlag: str, art: str) -> str | None:
        """Fragt nach dem Namen eines Eintrags; ``None`` bei Abbruch oder ungueltigem Namen.

        Ein vorhandener Name wird erst nach Rueckfrage ersetzt.
        """
        name, ok = QtWidgets.QInputDialog.getText(
            self,
            uebersetze(titel),
            uebersetze(
                "Name des Eintrags (gilt für alle Projekte; ein vorhandener Name wird ersetzt):"
            ),
            text=vorschlag,
        )
        if not ok:
            return None
        try:
            name = bib.pruefe_name(name)
        except ValueError as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze(titel), str(fehler))
            return None
        if name in bib.liste_eintraege(art):
            antwort = QtWidgets.QMessageBox.question(
                self,
                uebersetze(titel),
                f"'{name}' {uebersetze('gibt es schon. Ersetzen?')}",
            )
            if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
                return None
        return name

    def _maschine_speichern(self) -> None:
        """Die Maschinenwerte im Fenster als Bibliothekseintrag speichern."""
        if self.konfiguration is None:
            return
        name = self._frage_eintragsname(
            "Maschine speichern", self._maschine_name or "", bib.ART_MASCHINE
        )
        if name is None:
            return
        try:
            bib.schreibe_maschine(name, self.aktuelle_konfiguration().drucker)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Maschine speichern"), str(fehler))
            return
        self._maschine_name = name
        self._fuelle_bibliothekslisten()
        self._aenderung()
        self.statusBar().showMessage(f"{uebersetze('Maschine gespeichert')}: {name}", 6000)

    def _maschine_loeschen(self) -> None:
        name = self._druckerprofil.currentText()
        if name not in bib.liste_eintraege(bib.ART_MASCHINE):
            return
        antwort = QtWidgets.QMessageBox.question(
            self,
            uebersetze("Maschine löschen"),
            f"'{name}' {uebersetze('aus der Bibliothek löschen?')}",
        )
        if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            bib.loesche_eintrag(bib.ART_MASCHINE, name)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Maschine löschen"), str(fehler))
            return
        if self._maschine_name == name:
            self._maschine_name = None
            self._aenderung()
        self._fuelle_bibliothekslisten()

    def _opt_extras(self) -> tuple[int | None, bool, bool]:
        """Einstellungen neben Voxelgroesse und Ziel: Iterationsgrenze, Nachrechnung, Nachweis."""
        n = self._iterationen.value()
        return (
            (n if n > 0 else None),
            self._nachrechnung_an.isChecked(),
            self._nachweis_an.isChecked(),
        )

    def _extras_geaendert(self) -> None:
        self._aenderung()

    def _zeige_original_schalter(self) -> None:
        """Ohne den Nachweis am Netz gibt es weder Original noch Resonanzfrequenzen noch Knicken
        noch eine Verformungsgrenze."""
        nachweis = self._nachweis_an.isChecked()
        self._original_an.setEnabled(nachweis)
        self._resonanz_an.setEnabled(nachweis)
        self._knicken_an.setEnabled(nachweis)
        self._verformung_an.setEnabled(nachweis)
        self._verformung_mm.setEnabled(nachweis and self._verformung_an.isChecked())
        # Die Suche bestimmt Reduktion und Masse selbst und fragt nach den Runden nicht nach.
        leicht = self._leicht()
        for feld in (self._reduktion.zeile, self._zielmasse, self._bauteilmasse):
            feld.setEnabled(not leicht)
        self._nachrechnung_an.setEnabled(not leicht)
        self._zeige_volltext()
        for feld in (self._resonanz_art, self._resonanz_anzahl, self._resonanz_bis):
            feld.setEnabled(nachweis and self._resonanz_an.isChecked())
        bis = self._resonanz_art.currentIndex() == 1
        self._resonanz_anzahl.setVisible(not bis)
        self._resonanz_bis.setVisible(bis)

    def _leicht(self) -> bool:
        """Ob das Programm die Gewichtsreduktion selbst sucht („So leicht wie möglich“)."""
        return self._zielart.currentData() == "leicht"

    def _zielart_geaendert(self) -> None:
        self._zeige_original_schalter()
        self._extras_geaendert()
        self._volle_verformung_rechnen()

    def _braucht_volltext(self) -> bool:
        """Ob die Hilfe zur Verformungsgrenze dasteht: Eine gilt, oder die Suche braucht eine."""
        return self._leicht() or self._verformungsgrenze_mm() is not None

    def _volle_verformung_rechnen(self) -> None:
        """Rechnet die Verformung des voll gefüllten Bauteils: die Hilfe neben der
        Verformungsgrenze. Nur zum aktuellen Aufbau und nur, wenn sie noch fehlt."""
        from voxwerk.ui.entwurf import was_fehlt

        if not self._braucht_volltext():
            return
        if self.aufbau is None or self.pfad is None or self._veraltet:
            return
        if self._laufende_vorgaenge():
            return
        konfiguration = self.aktuelle_konfiguration()
        if was_fehlt(konfiguration):
            return
        schluessel = analyse_schluessel(konfiguration)
        if self._voll_verformung is not None and self._voll_verformung[0] == schluessel:
            self._zeige_volltext()
            return
        datei = self.pfad.parent / ".oberflaeche.yaml"
        schreibe_konfiguration(datei, konfiguration)
        # Gesperrt wie bei jeder Rechnung im eigenen Faden: Zwei zugleich vertragen sich nicht.
        self._balken.setVisible(True)
        self._balken.setRange(0, 0)
        self._setze_bedienbar(False)
        self._voll_werk = VollWerk(datei)
        self._voll_gefragt = schluessel
        self._voll_werk.fertig.connect(self._volle_verformung_da)
        self._voll_werk.gescheitert.connect(self._volle_verformung_fehlt)
        self._voll_werk.start()
        self._zeige_volltext()

    def _volle_verformung_da(self, wert_mm: float | None) -> None:
        self._balken.setVisible(False)
        self._setze_bedienbar(True)
        self._voll_verformung = (self._voll_gefragt or "", wert_mm)
        self._voll_gefragt = None
        self._zeige_volltext()

    def _volle_verformung_fehlt(self, grund: str) -> None:
        """Nur eine Hilfe: Woran es liegt, sagt spätestens der Lauf; hier genügt das Protokoll."""
        self._protokolliere(
            f"Die Verformung des voll gefüllten Bauteils ließ sich nicht rechnen: {grund}"
        )
        self._volle_verformung_da(None)

    def _faktortext(self) -> str:
        """Mit welchem Sicherheitsfaktor gerechnet wird. Ein geänderter Wert im Feld gilt erst, wenn
        er im Profil steht (`_material_entwurf`)."""
        feld = self._sicherheit.value()
        gilt = feld if self.konfiguration is None else self.konfiguration.material.sicherheitsfaktor
        if math.isclose(feld, gilt, abs_tol=0.005):  # das Feld zeigt zwei Nachkommastellen
            return vorlage(
                "Eingehalten wird Sicherheitsfaktor {faktor} (links unter „Material“).",
                faktor=zahlen.kurz(gilt),
            )
        return vorlage(
            "Gerechnet wird mit Sicherheitsfaktor {faktor}. Der geänderte Wert {neu} gilt erst "
            "nach „Profil speichern“ (links unter „Material“).",
            faktor=zahlen.kurz(gilt),
            neu=zahlen.kurz(feld),
        )

    def _setze_sicherheitsfaktor(self, wert: float) -> None:
        """Aus Datei oder Profil, ohne dass es als Eingabe des Nutzers gilt."""
        with QtCore.QSignalBlocker(self._sicherheit):
            self._sicherheit.setValue(wert)
        self._zeige_volltext()

    def _zeige_volltext(self) -> None:
        """Unter der Verformungsgrenze: wie weit sich das volle Bauteil verformt und welcher
        Sicherheitsfaktor gilt (nur bei der Suche: Sie hält ihn ein, sonst wird er nur geprüft)."""
        text = ""
        if self._braucht_volltext():
            text = uebersetze(
                "Trage ein, wie weit sich die belasteten Flächen höchstens verschieben dürfen."
            )
            if self._voll_gefragt is not None:
                text = uebersetze("Die Verformung des voll gefüllten Bauteils wird gerechnet ...")
            elif self._voll_verformung is not None and self._voll_verformung[1] is not None:
                schluessel, voll = self._voll_verformung
                if self.konfiguration is not None and schluessel == analyse_schluessel(
                    self.aktuelle_konfiguration()
                ):
                    laenge = eh.formatiere(voll, self._einheiten.einheit("laenge"), 0.001)
                    text = (
                        vorlage(
                            "Voll gefüllt verformt sich das Bauteil um etwa {laenge}. Deine Grenze "
                            "muss darüber liegen.",
                            laenge=laenge,
                        )
                        if self._verformung_mm.intern() > voll
                        else vorlage(
                            "Voll gefüllt verformt sich das Bauteil schon um etwa {laenge}. Deine "
                            "Grenze ist damit wahrscheinlich nicht erreichbar.",
                            laenge=laenge,
                        )
                    )
            if self._leicht():
                text = f"{text}\n{self._faktortext()}"
        self._volltext.setText(text)
        self._volltext.setVisible(bool(text))

    def _verformungsgrenze_mm(self) -> float | None:
        """Die Verformungsgrenze, wie sie gilt: nur mit Haken und Nachweis."""
        if self._verformung_an.isChecked() and self._nachweis_an.isChecked():
            return self._verformung_mm.intern()
        return None

    def _resonanzen_verlangt(self) -> tuple[int, float]:
        """Anzahl und Frequenzgrenze der Resonanzfrequenzen, eins davon 0; ohne den Haken beide."""
        if not self._resonanz_an.isChecked():
            return 0, 0.0
        if self._resonanz_art.currentIndex() == 1:
            return 0, self._resonanz_bis.value()
        return self._resonanz_anzahl.value(), 0.0

    def _setze_resonanzen(self, anzahl: int, bis_Hz: float) -> None:
        self._resonanz_an.setChecked(anzahl > 0 or bis_Hz > 0.0)
        self._resonanz_art.setCurrentIndex(1 if bis_Hz else 0)
        self._resonanz_anzahl.setValue(anzahl or RESONANZEN_STANDARD)
        self._resonanz_bis.setValue(bis_Hz or RESONANZ_BIS_STANDARD_HZ)

    def _glaettung_geaendert(self) -> None:
        """Über der Voreinstellung steht der Hinweis auf dünne Stege."""
        self._zeige_glaettungshinweis()
        self._aenderung()

    def _zeige_glaettungshinweis(self) -> None:
        mehr = self._glaettung.value() > GLAETTUNG_STANDARD
        self._glaettungstext.setText(
            uebersetze("Stärkere Glättung macht dünne Stege dünner und verschiebt Kanten.")
            if mehr
            else ""
        )

    def _setze_glaettung(self, experte: dict) -> None:
        """Beide Glättungsfelder aus der Konfiguration füllen (ohne die Änderung zu melden)."""
        try:
            schritte, _ = lies_glaettungsschritte(experte)
        except ValueError as fehler:
            # Nicht still ersetzen: Beim Speichern stünde sonst die Voreinstellung in der Datei.
            schritte = GLAETTUNG_STANDARD
            self._protokolliere(f"Warnung: {fehler} Das Feld steht auf der Voreinstellung.")
        try:
            breite, _ = lies_feldglaettung(experte)
        except ValueError as fehler:
            breite = FELDGLAETTUNG_STANDARD
            self._protokolliere(f"Warnung: {fehler} Das Feld steht auf der Voreinstellung.")
        self._glaettung.blockSignals(True)
        self._glaettung.setValue(schritte)
        self._glaettung.blockSignals(False)
        self._feldglaettung.blockSignals(True)
        self._feldglaettung.setValue(int(round(breite * FELDGLAETTUNG_JE_VOXEL)))
        self._feldglaettung.blockSignals(False)
        self._zeige_glaettungshinweis()
        self._zeige_feldglaettung()

    def _feldglaettung_wert(self) -> float:
        """Die eingestellte Rundung in Voxelkanten."""
        return self._feldglaettung.value() / FELDGLAETTUNG_JE_VOXEL

    def _feldglaettung_geaendert(self) -> None:
        self._zeige_feldglaettung()
        self._aenderung()

    def _zeige_feldglaettung(self) -> None:
        """Anzeige unter beiden Rundungsschiebern; der im Reiter Rechnen folgt dem Wert."""
        zweiter = getattr(self, "_feldglaettung_rechnen", None)
        if zweiter is not None and zweiter.value() != self._feldglaettung.value():
            zweiter.blockSignals(True)
            zweiter.setValue(self._feldglaettung.value())
            zweiter.blockSignals(False)
        breite = self._feldglaettung_wert()
        if breite == 0.0:
            text = uebersetze("aus (Netz direkt aus den Voxeln)")
        else:
            mm = breite * self._voxel.value() / SCHIEBER_JE_MM
            text = vorlage("etwa {laenge}", laenge=self._laenge_text(mm))
        self._feldglaettung_anzeige.setText(text)
        anzeige = getattr(self, "_feldglaettung_anzeige_rechnen", None)
        if anzeige is not None:
            anzeige.setText(text)

    def _setze_extras_aus_projekt(self) -> None:
        """Beim Oeffnen: Iterationsgrenze, Nachrechnung, Nachweis aus der Datei (sonst Standard)."""
        o = self._projekt.daten.optimierung if self._projekt is not None else None
        felder = (
            self._iterationen,
            self._nachrechnung_an,
            self._nachweis_an,
            self._original_an,
            self._resonanz_an,
            self._resonanz_art,
            self._resonanz_anzahl,
            self._resonanz_bis,
            self._knicken_an,
        )
        for feld in felder:
            feld.blockSignals(True)
        self._iterationen.setValue(o.iterationen or 0 if o is not None else 0)
        self._nachrechnung_an.setChecked(o.nachrechnung if o is not None else True)
        self._nachweis_an.setChecked(o.nachweis if o is not None else True)
        self._original_an.setChecked(o.original_spannung if o is not None else False)
        self._setze_resonanzen(*((o.resonanzfrequenzen, o.resonanz_bis_Hz) if o else (0, 0.0)))
        self._knicken_an.setChecked(o.knicken if o is not None else False)
        self._setze_zielart(o is not None and o.so_leicht_wie_moeglich)
        for feld in felder:
            feld.blockSignals(False)
        self._zeige_original_schalter()

    def _setze_zielart(self, leicht: bool) -> None:
        """Ohne Signal; das Rechnen der vollen Verformung stößt der Aufrufer an."""
        with QtCore.QSignalBlocker(self._zielart):
            self._zielart.setCurrentIndex(self._zielart.findData("leicht" if leicht else "fest"))

    def _optimierung_aus_fenster(self) -> bib.Optimierungsvorgaben:
        n, nachrechnung, nachweis = self._opt_extras()
        return bib.Optimierungsvorgaben(
            self._voxel.value() / SCHIEBER_JE_MM,
            "prozent",
            float(self._reduktion.value()),
            n,
            nachrechnung,
            nachweis,
            self._glaettung.value(),
            self._original_an.isChecked(),
            self._feldglaettung_wert(),
            *self._resonanzen_verlangt(),
            self._knicken_an.isChecked(),
            self._leicht(),
        )

    def _setze_optimierung(self, o: bib.Optimierungsvorgaben) -> None:
        self._voxel.setValue(int(round(o.voxelgroesse_mm * SCHIEBER_JE_MM)))
        prozent: float | None = None
        if o.einheit == "prozent":
            prozent = o.wert
        elif self.aufbau is not None:
            gramm = o.wert * (1000.0 if o.einheit == "kg" else 1.0)
            ausgang = self.aufbau.aufgabe.entwurfsraum_masse_t() * 1e6
            try:
                prozent = reduktion_aus_zielmasse(gramm, ausgang)
            except ValueError as fehler:
                self.statusBar().showMessage(str(fehler), 8000)
        else:
            self.statusBar().showMessage(
                uebersetze(
                    "Das Ziel steht in Masse; es lässt sich erst nach dem Übernehmen umrechnen."
                ),
                8000,
            )
        if prozent is not None:
            self._reduktion.setValue(int(round(prozent)))
        felder = (
            self._iterationen,
            self._nachrechnung_an,
            self._nachweis_an,
            self._original_an,
            self._resonanz_an,
            self._resonanz_art,
            self._resonanz_anzahl,
            self._resonanz_bis,
            self._knicken_an,
        )
        for feld in felder:
            feld.blockSignals(True)
        self._iterationen.setValue(o.iterationen or 0)
        self._nachrechnung_an.setChecked(o.nachrechnung)
        self._nachweis_an.setChecked(o.nachweis)
        self._original_an.setChecked(o.original_spannung)
        self._setze_resonanzen(o.resonanzfrequenzen, o.resonanz_bis_Hz)
        self._knicken_an.setChecked(o.knicken)
        self._setze_zielart(o.so_leicht_wie_moeglich)
        for feld in felder:
            feld.blockSignals(False)
        self._zeige_original_schalter()
        # Die Glättung steht nicht in jeder Bibliothekszeile; ohne Angabe gilt die Voreinstellung.
        # Gemeldet wird nur, was sich wirklich ändert (das Feld blockiert seine eigenen Signale).
        vorher = (self._glaettung.value(), self._feldglaettung.value())
        angaben: dict = {}
        if o.glaettungsschritte is not None:
            angaben["glaettungsschritte"] = o.glaettungsschritte
        if o.feldglaettung_voxel is not None:
            angaben["feldglaettung_voxel"] = o.feldglaettung_voxel
        self._setze_glaettung(angaben)
        if (self._glaettung.value(), self._feldglaettung.value()) != vorher:
            self._aenderung()

    def _optimierung_gewaehlt(self, name: str) -> None:
        self._aktualisiere_loeschknoepfe()
        if not name or name.startswith("(") or self.konfiguration is None:
            return
        try:
            self._setze_optimierung(bib.lies_optimierung(name))
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Optimierung"), str(fehler))
            return
        self._optimierung_name = name
        self._aenderung()

    def _optimierung_speichern(self) -> None:
        if self.konfiguration is None:
            return
        name = self._frage_eintragsname(
            "Einstellung speichern", self._optimierung_name or "", bib.ART_OPTIMIERUNG
        )
        if name is None:
            return
        try:
            bib.schreibe_optimierung(name, self._optimierung_aus_fenster())
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Einstellung speichern"), str(fehler))
            return
        self._optimierung_name = name
        self._fuelle_bibliothekslisten()
        self._aenderung()
        self.statusBar().showMessage(f"{uebersetze('Einstellung gespeichert')}: {name}", 6000)

    def _optimierung_loeschen(self) -> None:
        name = self._optimierungswahl.currentText()
        if name not in bib.liste_eintraege(bib.ART_OPTIMIERUNG):
            return
        antwort = QtWidgets.QMessageBox.question(
            self,
            uebersetze("Einstellung löschen"),
            f"'{name}' {uebersetze('aus der Bibliothek löschen?')}",
        )
        if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            bib.loesche_eintrag(bib.ART_OPTIMIERUNG, name)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Einstellung löschen"), str(fehler))
            return
        if self._optimierung_name == name:
            self._optimierung_name = None
            self._aenderung()
        self._fuelle_bibliothekslisten()

    # ----------------------------------------------------------------- #
    # Abweichungen von der Bibliothek beim Oeffnen
    # ----------------------------------------------------------------- #

    def _frage_abweichung(self, v) -> str:
        """Fragt bei einer Abweichung, was gilt: ``behalten``, ``bibliothek``, ``speichern``."""
        wer = f"{uebersetze(pdatei.art_text(v.art))} '{v.name}'"
        if v.status == pdatei.GEAENDERT:
            felder = "\n".join(
                f"  {a.feld}: {uebersetze('Projekt')} {a.projekt}, "
                f"{uebersetze('Bibliothek')} {a.bibliothek}"
                for a in v.abweichungen
            )
            text = f"{wer} {uebersetze('weicht von der Bibliothek ab')}:\n{felder}"
        else:
            text = f"{wer} {uebersetze('gibt es in der Bibliothek nicht.')}"
        kasten = QtWidgets.QMessageBox(self)
        kasten.setIcon(QtWidgets.QMessageBox.Icon.Question)
        kasten.setWindowTitle(uebersetze("Projekt"))
        kasten.setText(text + "\n\n" + uebersetze("Welche Werte sollen gelten?"))
        behalten = kasten.addButton(
            uebersetze("Projektwerte behalten"), QtWidgets.QMessageBox.ButtonRole.AcceptRole
        )
        bibliothek = None
        if v.status == pdatei.GEAENDERT:
            bibliothek = kasten.addButton(
                uebersetze("Werte der Bibliothek übernehmen"),
                QtWidgets.QMessageBox.ButtonRole.ActionRole,
            )
        speichern = kasten.addButton(
            uebersetze("Als Eintrag speichern ..."), QtWidgets.QMessageBox.ButtonRole.ActionRole
        )
        kasten.setDefaultButton(behalten)
        kasten.exec()
        if bibliothek is not None and kasten.clickedButton() is bibliothek:
            return "bibliothek"
        if kasten.clickedButton() is speichern:
            return "speichern"
        return "behalten"

    def _behandle_abweichungen(self, daten) -> None:
        for v in pdatei.vergleiche_projekt(daten):
            if v.status not in (pdatei.GEAENDERT, pdatei.FEHLT):
                continue
            wahl = self._frage_abweichung(v)
            if wahl == "bibliothek":
                self._uebernehme_aus_bibliothek(v)
            elif wahl == "speichern":
                self._speichere_als_eintrag(v)

    def _uebernehme_aus_bibliothek(self, v) -> None:
        try:
            if v.art == bib.ART_MASCHINE:
                self._setze_maschine(bib.lies_maschine(v.name))
                self._maschine_name = v.name
            elif v.art == bib.ART_OPTIMIERUNG:
                self._setze_optimierung(bib.lies_optimierung(v.name))
                self._optimierung_name = v.name
            else:
                profil = finde_profil_in_quellen(v.name, profilquellen(None))[0]
                self._setze_material(profil, v.name)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Projekt"), str(fehler))
            return
        self._fuelle_bibliothekslisten()
        self._aenderung()

    def _speichere_als_eintrag(self, v) -> None:
        """Die Projektwerte als Bibliothekseintrag speichern (bei Abweichung unter neuem Namen)."""
        vorschlag = v.name if v.status == pdatei.FEHLT else f"{v.name} ({uebersetze('Projekt')})"
        titel = {
            bib.ART_MASCHINE: "Maschine speichern",
            bib.ART_OPTIMIERUNG: "Einstellung speichern",
            bib.ART_MATERIAL: "Profil speichern",
        }[v.art]
        name = self._frage_eintragsname(titel, vorschlag, v.art)
        if name is None:
            return
        try:
            if v.art == bib.ART_MASCHINE:
                bib.schreibe_maschine(name, self.aktuelle_konfiguration().drucker)
                self._maschine_name = name
            elif v.art == bib.ART_OPTIMIERUNG:
                bib.schreibe_optimierung(name, self._optimierung_aus_fenster())
                self._optimierung_name = name
            else:
                from dataclasses import replace

                schreibe_profil(eigene_profile() / f"{name}.yaml", self._material_stand())
                self.konfiguration = replace(self.konfiguration, material_name=name)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze(titel), str(fehler))
            return
        self._fuelle_bibliothekslisten()
        self._aenderung()

    # ----------------------------------------------------------------- #
    # Bauteil ersetzen
    # ----------------------------------------------------------------- #

    def _bauteil_ersetzen(self) -> None:
        """Tauscht das (eingebettete) Bauteil aus, Lasten und Bereiche bleiben.

        Passt die Aufgabe zum neuen Bauteil nicht mehr (zum Beispiel trifft ein Lager nichts),
        meldet der Aufbau es, und alles bleibt beim Alten.
        """
        from dataclasses import replace

        from voxwerk.ui.entwurf import MODELLENDUNGEN

        if self.konfiguration is None or self.pfad is None:
            return
        muster = " ".join(f"*{e}" for e in MODELLENDUNGEN)
        name, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, uebersetze("Bauteil ersetzen"), "", f"{uebersetze('3D-Modell')} ({muster})"
        )
        if not name:
            return
        neu = Path(name)
        einheit: str | None = None
        if neu.suffix.lower() == ".stl":
            einheit, ok = QtWidgets.QInputDialog.getItem(
                self,
                uebersetze("Längeneinheit"),
                uebersetze(
                    "STL enthält keine Einheit -- die Datei besteht nur aus Zahlen.\n"
                    "In welcher Einheit ist das Modell gezeichnet?"
                ),
                ["mm", "cm", "m", "inch"],
                0,
                False,
            )
            if not ok:
                return

        zuvor = self.aktuelle_konfiguration()
        vorher_aufbau = self.aufbau
        vorher_vorschau = self.vorschau
        angelegt: Path | None = None
        # Der alte Inhalt einer gleichnamigen eingebetteten Datei: Sie wird vor der Prüfung
        # überschrieben und muss bei einem Fehler zurück (Audit B25, 04.12.2026).
        alter_inhalt: bytes | None = None
        ziel = neu
        if self._projektdatei is not None:
            ordner = self.pfad.parent / "bauteil"
            ordner.mkdir(parents=True, exist_ok=True)
            ziel = ordner / neu.name
            if not ziel.exists():
                angelegt = ziel
            if neu.resolve() != ziel.resolve():
                if angelegt is None:
                    alter_inhalt = ziel.read_bytes()
                shutil.copyfile(neu, ziel)
        self._neue.clear()
        self.konfiguration = replace(zuvor, bauraum_datei=ziel, bauraum_einheit=einheit)
        iso = self.konfiguration.modus == "isotrop"
        if not iso and self._gewaehlte_lage() is None:
            self._zeige_vorschau()  # ohne Lage nur zeigen, wie beim Öffnen
        else:
            self._uebernehmen()
        # Geklappt hat es, wenn ein neuer Aufbau oder (ohne Aufbau) eine neue Vorschau steht; auch
        # im Vorschaumodus ging es sonst nicht zurück (Audit B25).
        geklappt = (self.aufbau is not None and self.aufbau is not vorher_aufbau) or (
            self.aufbau is None
            and self.vorschau is not None
            and self.vorschau is not vorher_vorschau
        )
        if not geklappt:
            # Der Aufbau hat gemeldet, dass es nicht passt: zurueck zum alten Stand.
            self.konfiguration = zuvor
            if angelegt is not None:
                angelegt.unlink(missing_ok=True)
            if alter_inhalt is not None:
                ziel.write_bytes(alter_inhalt)
            return
        self._bauteil_beschriften()
        self._aenderung()
        self.statusBar().showMessage(f"{uebersetze('Bauteil ersetzt')}: {ziel.name}", 6000)

    # ----------------------------------------------------------------- #
    # Anzeige
    # ----------------------------------------------------------------- #

    def _setze_voxelgrenze(self, d_min_mm: float, mindestens_mm: float = 0.0) -> None:
        """Stellt den Schieber auf seinen Bereich: immer bis `VOXEL_MAX_MM` (2,0 mm).

        **Keine Sperre aus der Mindestdicke mehr** (Nutzer, 09.11.2026). Vorher war der Höchstwert
        `d_min / 3` -- bei 2 x 0,45 mm = 1,8 mm nur 0,6 mm, und ein Teil brauchte dann 23 GB. Das
        Konzept führt die Regel als Warnung, nicht als Abbruch: Über `d_min / 3` (`VOXELTEILER`)
        zeigt das Fenster den Rechenhinweis und die Rechnung hebt die Mindestdicke auf
        3 x Voxelkante an; zwischen `d_min / 4` und `d_min / 3` den Knappheitshinweis
        (`vorgabenwarnungen`). Nie kleiner als der Wert, der schon eingestellt ist: Ein Schieber,
        der eine gültige Konfiguration nicht darstellen kann, würde sie beim Öffnen verändern.
        `d_min_mm` bleibt als Parameter; die Empfehlung `groesste_voxelgroesse_mm` (`d_min / 4`,
        seit 14.11.2026) steht im Text unter dem Schieber.
        """
        grenze = max(VOXEL_MAX_MM, mindestens_mm)
        oben = max(int(round(grenze * SCHIEBER_JE_MM)), self._voxel.minimum() + 1)
        war = self._voxel.value()
        self._voxel.blockSignals(True)
        self._voxel.setMaximum(oben)
        self._voxel.setValue(min(war, oben))
        self._voxel.blockSignals(False)

    def _kalibrieren(self) -> None:
        """Einmal messen, damit der Schieber eine Zeit zeigen kann."""
        if self.konfiguration is None or self.aufbau is None:
            return
        if self._kalibrierung is not None and self._kalibrierung.isRunning():
            return
        self._setze_bedienbar(False)
        self._knopf_kalibrieren.setEnabled(False)
        self.statusBar().showMessage("Kalibrieren läuft ...")
        self._kalibrierung = Kalibrierung(
            self.aktuelle_konfiguration(),
            self.konfiguration.richtung_wahl,
            self._voxel.value() / SCHIEBER_JE_MM,
        )
        self._kalibrierung.meldung.connect(self._protokolliere)
        self._kalibrierung.fertig.connect(self._kalibrierung_fertig)
        self._kalibrierung.gescheitert.connect(self._kalibrierung_gescheitert)
        self._kalibrierung.start()

    def _kalibrierung_fertig(self, punkte) -> None:
        self._messpunkte = list(punkte)
        self._setze_bedienbar(True)
        self._knopf_kalibrieren.setEnabled(True)
        self._zeige_voxel()
        bereich = sorted(p.elemente for p in self._messpunkte)
        self.statusBar().showMessage(
            f"Kalibriert über {bereich[0]} bis {bereich[-1]} Elemente.", 8000
        )

    def _kalibrierung_gescheitert(self, meldung: str) -> None:
        self._setze_bedienbar(True)
        self._knopf_kalibrieren.setEnabled(True)
        self.statusBar().showMessage("Kalibrieren gescheitert.")
        self._protokolliere(f"FEHLER: {meldung}")

    def _zeige_voxel(self) -> None:
        """Die Zeilen unter dem Voxelschieber; der Wert selbst steht im Feld daneben."""
        h = self._voxel.value() / SCHIEBER_JE_MM
        zeilen = []
        if self._dicke_an.isChecked():  # ohne Forderung gibt es keine Empfehlung dazu
            grenze = groesste_voxelgroesse_mm(self._durchmesser.intern())
            zeilen.append(f"{uebersetze('empfohlen höchstens')} {self._laenge_text(grenze)}")
        if self.aufbau is not None and self._veraltet:
            zeilen.append(uebersetze(VERALTET))
        self._voxeltext.setText("\n".join(zeilen))
        self._voxeltext.setVisible(bool(zeilen))

        if self.aufbau is not None:
            from voxwerk.optimize import Konstanten

            # Die Vorlagen gab es, nur lief die Zeile nie durch `uebersetze` (Audit 3.3).
            self._zeittext.setText(
                uebersetze(
                    zeitzeile(
                        self._messpunkte,
                        self.aufbau.aufgabe,
                        Konstanten().max_iterationen,
                        h_mm=h,
                    )
                )
            )

    def _zeige_massen(self) -> None:
        if self.aufbau is None:
            return
        a = self.aufbau.aufgabe
        bild = massenbild(
            a.entwurfsraum_masse_t(), a.geschuetzte_masse_t(), float(self._reduktion.value())
        )
        self._ausgangsmasse.setText(self._masse_text(bild.entwurfsraum_g))
        self._bauteilmasse.setText(
            uebersetze(
                f"{self._masse_text(bild.bauteil_g)}  "
                f"(davon {self._masse_text(bild.geschuetzt_g)} geschützt)"
            )
        )
        self._zielmasse.blockSignals(True)
        self._zielmasse.setze_intern(bild.ziel_entwurfsraum_g * eh.GRAMM_IN_T)
        self._zielmasse.blockSignals(False)

    def _zeige_warnungen(self) -> None:
        if self.konfiguration is None:
            return

        voxel = self._voxel.value() / SCHIEBER_JE_MM
        try:
            drucker = (
                DruckerVorgaben.ohne_druck(voxel)
                if self.konfiguration.modus == "isotrop"
                else self._drucker_vorgaben()
            )
        except ValueError as fehler:
            self._setze_warnungen([str(fehler)], fehler=True)
            return
        bettflaechen = self.konfiguration.bettflaechen
        bett = bettflaechenhinweis(bettflaechen)
        alle = vorgabenwarnungen(drucker, voxel, bettflaechen)
        self._setze_warnungen([w for w in alle if w != bett], [w for w in alle if w == bett])

    def _setze_warnungen(
        self, warnungen: Sequence[str], hinweise: Sequence[str] = (), fehler: bool = False
    ) -> None:
        """Warnungen und graue Hinweise setzen; ein Eingabefehler zählt nicht als Warnung.

        `_zahl_warnungen` 0 mit Text im Warnfeld heißt: Der Text steht offen da, statt hinter der
        Zeile „1 Warnung“ (`Arbeitsoberflaeche.aktualisiere`).
        """
        self._meldungen = (warnungen, hinweise, fehler)  # deutsch, für den nächsten Sprachwechsel
        for feld, saetze in ((self._warnfeld, warnungen), (self._hinweisfeld, hinweise)):
            feld.setText("\n\n".join(zahlen.mit_trennzeichen(uebersetze(s)) for s in saetze))
        self._zahl_warnungen = 0 if fehler else len(warnungen)

    # ----------------------------------------------------------------- #
    # Tun
    # ----------------------------------------------------------------- #

    def aktuelle_konfiguration(self):
        """Die Konfiguration mit dem, was im Dialog steht."""
        from dataclasses import replace

        from voxwerk.config.lesen import ZielAngabe

        k = self.konfiguration
        assert k is not None
        lager, kraefte, bettflaechen, geschuetzt, federn = self._markierungen(k)
        voxel = self._voxel.value() / SCHIEBER_JE_MM
        iso = k.modus == "isotrop"
        return replace(
            k,
            federn=federn,
            lager=lager,
            kraefte=kraefte,
            bettflaechen=() if iso else bettflaechen,
            geschuetzt=geschuetzt,
            drucker=DruckerVorgaben.ohne_druck(voxel) if iso else self._drucker_vorgaben(),
            voxelgroesse_mm=voxel,
            ziel=replace(
                self._ziel_offen
                or ZielAngabe(einheit="prozent", wert=float(self._reduktion.value())),
                verformung_mm=self._verformungsgrenze_mm(),
                verformung_im_lauf_mm=None,
                grenzen_im_lauf=None,
            ),
            richtung_wahl=MODELLLAGE if iso else (self._gewaehlte_lage() or k.richtung_wahl),
            experte={
                **k.experte,
                "glaettungsschritte": self._glaettung.value(),
                "feldglaettung_voxel": self._feldglaettung_wert(),
            },
        )

    def _modus_gewaehlt(self, _index: int) -> None:
        """Der Nutzer hat im Modusfeld gewählt."""
        self._modus_gewaehlt_programm(self._modus.currentData())

    def _modus_gewaehlt_programm(self, modus: str) -> None:
        """In den anderen Modus wechseln: Lager, Kräfte, Zonen und Ziel bleiben, der Rest nicht.

        Die Druckeinstellungen verschwinden oder kommen mit den Vorgaben des Entwurfs wieder, das
        Material wird das erste Profil des neuen Modus. Danach ist der Aufbau veraltet.
        """
        from voxwerk.ui.entwurf import wechsle_modus

        if self.konfiguration is None or modus == self.konfiguration.modus:
            return
        try:
            neu = wechsle_modus(
                self.aktuelle_konfiguration(), modus, quellen=profilquellen(self.pfad)
            )
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Modus"), str(fehler))
            self._modus.blockSignals(True)
            self._modus.setCurrentIndex(max(self._modus.findData(self.konfiguration.modus), 0))
            self._modus.blockSignals(False)
            return
        self.konfiguration = neu
        self._fuelle_felder()
        self._veraltet = True
        self._aenderung()
        self.statusBar().showMessage(
            uebersetze("Modus gewechselt. 'Übernehmen' rechnet damit weiter."), 8000
        )

    def _lage_menue_auffrischen(self) -> None:
        """Angeklickte Bettflaechen gehoeren ins Menue.

        Ohne das waere eine neu markierte Lage zwar in der Datei, aber
        nicht zu waehlen -- und der Nutzer stuende vor derselben Luecke
        wie vorher.

        **Das Programm wählt dabei nie von sich aus.** Eine schon gewählte Lage bleibt. Gewählt
        wird sonst nur, wenn der Nutzer genau eine angelegt hat: Das hat er mit seinem Klick
        festgelegt. Bei mehreren ohne Wahl steht "(noch nicht gewählt)" da (M8-Test, 24.11.2026:
        „schon eine Ausrichtung ausgewählt, aber man hat keine festgelegt“).
        """
        gewaehlt = self._gewaehlte_lage()
        lagen = self.aktuelle_konfiguration().bettflaechen
        namen = [f.name for f in lagen]
        bleibt = gewaehlt is not None and gewaehlt in namen
        einzige = not bleibt and len(lagen) == 1
        self._lage.blockSignals(True)
        self._lage.clear()
        if not bleibt and not einzige:
            uebersetzter_eintrag(self._lage, "(noch nicht gewählt)", None)
        # Auch die noch nicht übernommenen: Eine neu angeklickte Lage soll sofort wählbar sein.
        self._fuelle_lagen(lagen)
        platz = self._lage.findData(gewaehlt) if bleibt else 0
        self._lage.setCurrentIndex(max(platz, 0))
        self._lage.blockSignals(False)

    def _fuelle_lagen(self, bettflaechen) -> None:
        """Die Bauteillagen ins Menü, jede mit ihrer Farbe (dieselbe wie im Bild)."""
        for stelle, flaeche in enumerate(bettflaechen):
            self._lage.addItem(stil.farbsymbol(farbe_der_lage(stelle)), flaeche.name, flaeche.name)

    def _vorgegebener_lagename(self) -> str:
        """Der Name einer neuen Bettfläche: "Bauteillage N" mit der nächsten freien Nummer."""
        return naechster_name([f.name for f in self.aktuelle_konfiguration().bettflaechen])

    def _gewaehlte_lage(self) -> str | None:
        """Der Name der gewaehlten Bettflaeche, oder None.

        None heisst "noch keine gewaehlt" -- in der Konfiguration steht
        dann weiter `kurzsimulation`, und gebaut wird nicht.
        """
        return self._lage.currentData()

    def _lage_empfehlen(self) -> None:
        """Die beste Bauteillage berechnen lassen und fragen, welche gelten soll.

        Nur ab zwei Lagen mit Lager und Kraft; sonst sagt eine Meldung, was fehlt, und es wird
        nichts gerechnet (Konzept: "bei nur einer Richtung läuft keine Kurzrechnung"). Was der
        Nutzer im Dialog wählt, kommt ins Menü; das Programm entscheidet nie allein.
        """
        if self.konfiguration is None:
            QtWidgets.QMessageBox.information(
                self, uebersetze("Bauteillage"), uebersetze("Es ist kein Bauteil geladen.")
            )
            return
        konfiguration = self.aktuelle_konfiguration()
        grund = kurzrechnung_geht_nicht(konfiguration)
        if grund is not None:
            QtWidgets.QMessageBox.information(self, uebersetze("Bauteillage"), grund)
            return
        dialog = AusrichtungsDialog(konfiguration, self, self._einheiten.einheit("laenge"))
        dialog.starte()
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        name = dialog.gewaehlt()
        if name:
            self._nur_diese_lage(name)

    def _nur_diese_lage(self, name: str) -> None:
        """Nach der Wahl im Dialog bleibt nur diese Bauteillage; die anderen werden gelöscht.

        Wunsch des Nutzers (27.11.2026): Die Kandidaten dienten nur dem Vergleich. Gelöscht wird in
        der Konfiguration und unter den vorgemerkten Klicks; im Projekt bleibt es erst mit dem
        Speichern. Die Wahl trifft weiter der Nutzer im Dialog, das Programm nie allein.
        """
        from dataclasses import replace

        if self.konfiguration is None:
            return
        if name not in [b.name for b in self.aktuelle_konfiguration().bettflaechen]:
            return
        self._neue = [e for e in self._neue if e[0] != "bettflaeche" or e[1].name == name]
        self.konfiguration = replace(
            self.konfiguration,
            bettflaechen=tuple(b for b in self.konfiguration.bettflaechen if b.name == name),
        )
        self._lage.blockSignals(True)
        self._lage.clear()
        self._fuelle_lagen(self.aktuelle_konfiguration().bettflaechen)
        self._lage.setCurrentIndex(0)
        self._lage.blockSignals(False)
        self._lage_gewaehlt()  # neu zeichnen, "veraltet", wenn sich die Lage geändert hat
        self._zeige_modell()  # die gelöschten Flächen aus dem Bild
        self._aenderung()

    def _lage_gewaehlt(self) -> None:
        """Eine andere Lage heisst anders voxelisieren."""
        if self.konfiguration is None or self._gewaehlte_lage() is None:
            return
        if self._gewaehlte_lage() == self.konfiguration.richtung_wahl:
            return
        self._veraltet = True
        self._drucker.aktualisiere()
        self._zeige_voxel()
        self._zeige_markierungen()  # die gewählte Lage ist im Bild deckender
        self.statusBar().showMessage(
            f"{uebersetze('Bauteillage')}: {self._gewaehlte_lage()}. "
            f"{uebersetze(UEBERNEHMEN_RECHNET)}",
            8000,
        )

    def _uebernehmen(self) -> None:
        """Baut die Aufgabe neu -- das Teure, deshalb auf Knopfdruck."""
        from voxwerk.geometry_in import aufbau as aufbau_modul

        iso = self.konfiguration is not None and self.konfiguration.modus == "isotrop"
        if not iso and self._gewaehlte_lage() is None:
            # Keine Lage, kein Aufbau -- und eine Meldung, die sagt, wie
            # man zu einer kommt, statt nur "geht nicht".
            QtWidgets.QMessageBox.warning(
                self,
                "Bauteillage",
                "Es ist keine Bauteillage gewählt. Lege eine fest: Reiter VORBEREITEN, "
                "'Bettfläche', dann die Fläche anklicken, auf der das Bauteil gedruckt wird, "
                "und im Feld 'Bauteillage' wählen. Welche Lage die günstigste ist, rechnet "
                "'Beste Lage' aus -- das ist ein Vorschlag, entschieden wird hier.",
            )
            return

        # **Ein Entwurf ohne Lager laesst sich nicht aufbauen** -- eine
        # Aufgabe verlangt mindestens einen Lastfall, und das schuetzt
        # den Loeser. Sichtbar sein muss das Teil trotzdem: Lager und
        # Kraefte werden ja angeklickt.
        from voxwerk.ui.entwurf import was_fehlt

        if was_fehlt(self.aktuelle_konfiguration()):
            self._zeige_vorschau()
            return

        self.statusBar().showMessage("Bauteil wird voxelisiert ...")
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        QtWidgets.QApplication.processEvents()
        try:
            # Das Modul und nicht die Funktion, damit ein Test das Bauen
            # ersetzen kann, ohne dass hier eine Abkuerzung entsteht.
            self.aufbau = aufbau_modul.baue_aufgabe(
                self.aktuelle_konfiguration(), bettflaeche=self._gewaehlte_lage()
            )
        except (OSError, ValueError, RuntimeError) as fehler:
            self.statusBar().showMessage("Aufbau fehlgeschlagen.")
            QtWidgets.QMessageBox.critical(self, "Aufbau", str(fehler))
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

        self._veraltet = False
        self._ziel_umrechnen()
        # **Die Markierungen stecken jetzt in der Aufgabe.** Sie noch einmal
        # dazuzunehmen hiesse, sie beim naechsten Uebernehmen zu verdoppeln.
        # Die Konfiguration folgt dem Aufbau auch ohne neue Markierungen: Lage, Voxelkante und
        # Drucker aus den Feldern stecken jetzt in der Aufgabe; Kalibrierung, Lagenwahl und
        # Zwischenspeicher des Originals lasen sonst den alten Stand (Audit B12, 04.12.2026).
        self.konfiguration = self.aktuelle_konfiguration()
        if self._neue:
            self._neue.clear()
            self._lage_menue_auffrischen()
        # **Ein altes Ergebnis passt nicht mehr zu einem neuen Gitter.** Es
        # stehen zu lassen hiesse, ein Bauteil zu zeigen, das zu den Zahlen
        # daneben nicht gehoert.
        self._ergebnis_vergessen()
        self._zeige_modell()
        self._zeige_massen()
        self._zeige_voxel()
        self._zeige_warnungen()
        for bereich in (self._drucker, self._material):
            bereich.aktualisiere()
        self._zeige_zusammenfassung()
        self._volle_verformung_rechnen()

    def _ziel_umrechnen(self) -> None:
        """Ein offenes Masseziel nach dem Aufbau in Prozent umrechnen und in den Schieber."""
        if self._ziel_offen is None or self.aufbau is None:
            return
        try:
            vorgabe = self._ziel_offen.zu_zielvorgabe(self.aufbau.aufgabe.entwurfsraum_masse_t())
        except ValueError as fehler:
            self.statusBar().showMessage(str(fehler), 8000)
            return
        self._reduktion.blockSignals(True)
        self._reduktion.setValue(int(round(vorgabe.gewichtsreduktion_prozent)))
        self._reduktion.blockSignals(False)
        self._ziel_offen = None

    def _ergebnis_vergessen(self) -> None:
        """Das angezeigte Ergebnis weglegen: Pfade, Export-Knopf und die Ansichten dazu.

        Gebraucht, wenn es nicht mehr zur Aufgabe passt (neues Gitter) oder nicht mehr da ist (der
        Lauf wurde gelöscht). Zeichnen muss der Aufrufer.
        """
        self._ergebnisnetz = None
        self._ergebnisnetz_optimiert = None
        self._spannungsdatei = None
        self._bruchgefahr = None
        self._bruchkarte.hide()
        self._verformungsfeld = None
        self._verformungswahl.hide()
        self._schwingungen_weglegen()
        self._export_anbieten()
        # Ohne Signal: Fiel die gezeigte Ansicht weg, zeichnete das Umstellen schon einmal, und der
        # Aufrufer zeichnet ohnehin (Audit B25, 04.12.2026).
        with QtCore.QSignalBlocker(self._ansichtswahl):
            for name in (
                "Ergebnis",
                ANSICHT_SPANNUNG_ORIGINAL,
                ANSICHT_SPANNUNG_OPTIMIERT,
                ANSICHT_BRUCHGEFAHR,
                ANSICHT_VERFORMUNG,
                ANSICHT_RESONANZ,
                ANSICHT_KNICKEN,
            ):
                wahl = self._ansichtswahl.findData(name)
                if wahl >= 0:
                    self._ansichtswahl.removeItem(wahl)
            # Das Original ohne Lauf kann weiter gelten (Zwischenspeicher oder Knopf)
            self._aktualisiere_original_ansicht()

    def _zeige_zusammenfassung(self) -> None:
        """Gitter, Volumenabweichung und Zonen in der Statuszeile.

        Steht in einer eigenen Methode, weil die Zeile aus Zahlen und
        festen Stuecken zusammengesetzt ist: Beim Sprachwechsel gibt es
        dafuer keinen Katalogeintrag, sie muss neu gebaut werden.
        """
        if self.aufbau is None:
            return
        g = self.aufbau.aufgabe.gitter
        z = getattr(self, "gezeigt", {})
        abweichung = 100.0 * self.aufbau.volumenabweichung
        self.statusBar().showMessage(
            f"{g.nelx} x {g.nely} x {g.nelz} = {g.nel} {uebersetze('Elemente')}, "
            f"{uebersetze('Voxelvolumen')} "
            f"{'+' if abweichung >= 0 else ''}{zahlen.zahl(abweichung, 2)} % "
            f"{uebersetze('gegen das CAD-Volumen')}  |  "
            f"{z.get('geschuetzt', 0)} {uebersetze('geschützte Elemente')}, "
            f"{z.get('lager', 0)} {uebersetze('gelagerte Knoten')}, "
            f"{_anzahl(z.get('lastfaelle', 0), uebersetze('Lastfall'), uebersetze('Lastfälle'))}"
        )

    def _zeige_vorschau(self) -> None:
        """Zeigt das Bauteil allein -- der Entwurf ist noch nicht vollstaendig."""
        from voxwerk.geometry_in.aufbau import lade_vorschau

        self.statusBar().showMessage(uebersetze("Bauteil wird geladen ..."))
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        QtWidgets.QApplication.processEvents()
        try:
            self.vorschau = lade_vorschau(
                self.aktuelle_konfiguration(), self._gewaehlte_lage(), ohne_lage_zeigen=True
            )
        except (OSError, ValueError, RuntimeError) as fehler:
            self.statusBar().showMessage(uebersetze("Das Bauteil ließ sich nicht laden."))
            QtWidgets.QMessageBox.critical(self, uebersetze("Bauteil"), str(fehler))
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

        self.aufbau = None
        # Ohne Aufbau gibt es kein gezeigtes Ergebnis mehr; Export, Ansichten und Farbskala des
        # vorigen Stands blieben sonst stehen (Audit B7, 04.12.2026).
        self._ergebnis_vergessen()
        self._farbskala.hide()
        self._knopf_lasten.setEnabled(True)
        self.gezeigt = zeichne_vorschau(self.ansicht, self.vorschau, self._darstellung)
        self._zeige_markierungen()
        QtCore.QTimer.singleShot(0, self._kamera_einpassen)
        self._zeige_was_fehlt()

    def _merke_grundfarben(self) -> None:
        """Haelt die Farben fest, wie sie ohne Hover aussehen.

        Der Hover faerbt nur eine Flaeche um und muss danach den
        vorigen Stand wiederherstellen. Ihn jedes Mal neu zu berechnen
        hiesse, alle Markierungen neu zu bestimmen -- gemessen 22,6 ms
        allein fuer das Drehen des Netzes.
        """
        akteur = self.ansicht.actors.get("bauteil")
        if akteur is None:
            self._grundfarben = None
            return
        from voxwerk.ui.qt.szene import FARBFELD

        netz = akteur.mapper.dataset
        if FARBFELD in netz.cell_data:
            self._grundfarben = np.array(netz.cell_data[FARBFELD], copy=True)

    def _stelle_grundfarben_her(self) -> None:
        """Setzt die gemerkten Farben zurueck -- ein Kopiervorgang."""
        from voxwerk.ui.qt.szene import FARBFELD, setze_farben_zurueck

        akteur = self.ansicht.actors.get("bauteil")
        gemerkt = getattr(self, "_grundfarben", None)
        if akteur is None:
            return
        netz = akteur.mapper.dataset
        if gemerkt is None or FARBFELD not in netz.cell_data:
            setze_farben_zurueck(self.ansicht)
            return
        if len(gemerkt) != netz.n_cells:
            setze_farben_zurueck(self.ansicht)
            return
        netz.cell_data[FARBFELD][:] = gemerkt
        netz.Modified()

    def _definitionen_neu_zeigen(self) -> None:
        """Lager, Kräfte und Zonen aus der Konfiguration sofort neu ins Bild, ohne neu zu bauen.

        Nach einem Löschen oder Ändern in der Liste (oder per Klick) zeigte das Bild die alte
        Aufgabe, bis „Übernehmen“ sie neu baute: gelöschte Definitionen blieben sichtbar (M8-Test,
        24.11.2026). Hier wird die Szene neu aufgebaut, mit dem schon geladenen Bauteil: kein
        Neuladen, die Kamera bleibt. Die Aufgabe selbst bleibt, wie sie war, und gilt als veraltet.
        """
        quelle = self.aufbau if self.aufbau is not None else self.vorschau
        if quelle is None or self.konfiguration is None:
            return
        from voxwerk.geometry_in.aufbau import Vorschau

        self.vorschau = Vorschau(
            geometrie=quelle.geometrie, system=quelle.system, bettflaeche=quelle.bettflaeche
        )
        self.gezeigt = zeichne_vorschau(self.ansicht, self.vorschau, self._darstellung)
        self._zeige_markierungen()
        self.ansicht.render()

    @_mit_beschriftung
    def _zeige_markierungen(self) -> None:
        """Die vorgemerkten Lager, Kraefte und Zonen ins Bild.

        **Aus `aktuelle_konfiguration()`**, nicht aus `self._neue`: Dort
        stecken die Markierungen schon als fertige Angaben, und die
        Umrechnung steht damit an einer Stelle (Lektion 27).
        """
        from voxwerk.ui.qt.szene import zeichne_markierungen

        # Nach dem Öffnen eines Projekts gibt es keine Vorschau, nur den Aufbau; beide tragen das
        # Druckkoordinatensystem. Ohne das zeigte sich eine neue Markierung erst nach "Übernehmen".
        # Der Aufbau zuerst wie überall sonst: Eine Vorschau von vorher trägt nach einem neuen
        # Aufbau (andere Lage) das alte System (Audit B5, 04.12.2026).
        quelle = self.aufbau if self.aufbau is not None else self.vorschau
        if quelle is None or self.konfiguration is None:
            return
        # Markierungen ändern den Bildausschnitt nicht: pyvista passt ihn sonst bei jedem neuen
        # Akteur neu ein, bis der Nutzer die Kamera selbst bewegt hat. Mit der Vorschau beim
        # Markieren spränge das Bild bei jeder Eingabe.
        self.ansicht.renderer.camera_set = True
        try:
            self.gezeigt.update(
                zeichne_markierungen(
                    self.ansicht,
                    quelle.system,
                    self.aktuelle_konfiguration(),
                    *self._gedrehtes_netz(),
                    wissen=self._flaechenwissen(*self._gedrehtes_netz()),
                    gewaehlt=self._gewaehlte_lage(),
                    darstellung=self._darstellung,
                )
            )
        except (ValueError, RuntimeError) as fehler:
            # Eine Markierung, die sich nicht zeichnen laesst, darf das
            # Bild nicht wegnehmen -- sie steht trotzdem in der Liste.
            self._protokolliere(f"Markierung nicht darstellbar: {fehler}")
        self._merke_grundfarben()
        self._hoverflaeche = None

    @_mit_beschriftung
    def _zeige_modell(self) -> None:
        """Bauteil, geschützte Bereiche, Lager und Kräfte -- siehe `szene`."""
        if self.aufbau is None:
            return
        self.gezeigt = zeichne(
            self.ansicht,
            self.aufbau,
            self._umrisse(),
            bettflaechen=self.aktuelle_konfiguration().bettflaechen,
            gewaehlt=self._gewaehlte_lage(),
            zonenfarben=self._zonenfarben(),
            darstellung=self._darstellung,
        )
        self.gezeigt.update(
            zeichne_symmetrien(
                self.ansicht,
                self.aufbau.system,
                self._gedrehtes_netz()[0],
                self.aktuelle_konfiguration(),
            )
        )
        # Noch einmal einpassen, wenn das Fenster steht: Beim Oeffnen hat der
        # Teiler seine endgueltige Breite noch nicht.
        QtCore.QTimer.singleShot(0, self._kamera_einpassen)

    def _zonenfarben(self) -> list[str]:
        """Je geschützter Zone die Farbe ihrer Definition (`szene.zonenfarbe`), in Listenfolge."""
        if self.konfiguration is None:
            return []
        k = self.konfiguration
        return [zonenfarbe(k, z.name) for z in k.geschuetzt]

    def _umrisse(self) -> dict:
        """Zonen, Lager und Kräfte als Auswahlen im Druckkoordinatensystem (für die Umrisse).

        Eine Auswahl, die sich nicht bauen lässt, macht ihre Liste leer; die Ansicht bleibt dann
        bei Voxeln und Knotenpunkten.
        """
        if self.aufbau is None or self.konfiguration is None:
            return {}
        k, system = self.konfiguration, self.aufbau.system
        try:
            return {
                "zonen": [volumenauswahl_fuer(a.auswahl, a.name, system) for a in k.geschuetzt],
                "lager": [
                    flaechenauswahl_fuer(roh, a.name, system)
                    for a in k.lager
                    for roh in auswahlen_von(a)
                ],
                "kraefte": [
                    flaechenauswahl_fuer(roh, a.name, system)
                    for a in k.kraefte
                    for roh in auswahlen_von(a)
                ],
            }
        except ValueError:
            return {}

    # ----------------------------------------------------------------- #
    # Tasten und Maus der Ansicht
    # ----------------------------------------------------------------- #

    def _zeichne_beschriftung(self) -> None:
        """Die Namen am Körper zeigen oder wegnehmen, je nach Haken."""
        from voxwerk.ui.qt import szene

        haken = getattr(self, "_beschriftung_haken", None)
        if haken is None or self.konfiguration is None:
            return
        if not haken.isChecked():
            szene.entferne_beschriftung(self.ansicht)
            self.ansicht.render()
            return
        try:
            if self.aufbau is not None:
                aufbau = self.aufbau
                punkte = aufbau.aufgabe.gitter.knotenkoordinaten()
                # Das Vorgemerkte zählt mit, nicht erst das Übernommene (Audit B34).
                szene.zeichne_beschriftung(
                    self.ansicht,
                    aufbau.system,
                    self.aktuelle_konfiguration(),
                    punkte,
                    0.5 * aufbau.aufgabe.gitter.h_mm,
                )
            elif self.vorschau is not None:
                punkte = self._gedrehtes_netz()[0]
                szene.zeichne_beschriftung(
                    self.ansicht,
                    self.vorschau.system,
                    self.aktuelle_konfiguration(),
                    punkte,
                    TREFFERANTEIL * float(self.konfiguration.voxelgroesse_mm),
                )
        except (ValueError, RuntimeError) as fehler:
            self._protokolliere(f"Beschriftung nicht darstellbar: {fehler}")
        self.ansicht.render()

    def _zeige_zeiger(self) -> None:
        """Beim Markieren und Messen ein Fadenkreuz über der Ansicht, sonst der Pfeil.

        Vorher blieb der Pfeil stehen, und nichts an der Ansicht zeigte, dass ein Klick jetzt
        etwas anlegt (Audit Paket C, Punkt 10, 05.12.2026).
        """
        ansicht = getattr(self, "ansicht", None)
        if ansicht is None:
            return
        if self._markierung != AUS or self._messmodus is not None or self._achsdialog is not None:
            ansicht.setCursor(QtCore.Qt.CursorShape.CrossCursor)
        else:
            ansicht.unsetCursor()

    def _messmodus_umschalten(self) -> None:
        self._setze_messmodus("Messen")

    def _setze_messmodus(self, art: str | None) -> None:
        """Schaltet das Messen um; ein zweiter Druck schaltet es ab.

        Messen und Markieren schließen sich aus: Wer misst, markiert nicht.
        """
        neu = None if art == self._messmodus else art
        self._messmodus = neu
        self._zeige_zeiger()
        knopf = self._knoepfe.get("messen.messen")
        if knopf is not None:
            knopf.setChecked(neu is not None)
        alt, self._messfenster = self._messfenster, None
        if alt is not None:
            alt.close()
            alt.deleteLater()
            self._ohne_hervorhebung()
            self._zeichne_messung()
        if neu is None:
            return
        self._beende_markierung()
        self.statusBar().clearMessage()  # was zu tun ist, steht im Fenster
        fenster = Messfenster(self, self._zeichne_messung, self._einheiten.einheit("laenge"))
        fenster.finished.connect(self._messfenster_zu)
        self._messfenster = fenster
        fenster.adjustSize()
        lege_neben_bild(fenster, self)
        fenster.show()

    def _messfenster_zu(self, *_ergebnis) -> None:
        """Der Nutzer hat das Fenster geschlossen: Damit ist auch das Messen aus."""
        if self._messfenster is not None:
            self._setze_messmodus(self._messmodus)

    def _entferne_messung(self) -> None:
        for name in [n for n in list(self.ansicht.renderer.actors) if n.startswith("messung_")]:
            self.ansicht.remove_actor(name, reset_camera=False, render=False)

    def _linien_zeichnen(self, segmente, name: str, farbe: str) -> None:
        import pyvista as pv

        seg = np.asarray(segmente, dtype=np.float64).reshape(-1, 3)
        anzahl = len(seg) // 2
        zellen = np.column_stack(
            [np.full(anzahl, 2), np.arange(0, 2 * anzahl, 2), np.arange(1, 2 * anzahl, 2)]
        ).ravel()
        self.ansicht.add_mesh(
            pv.PolyData(seg, lines=zellen), color=farbe, line_width=4, name=name, pickable=False
        )

    def _zeichne_messung(self) -> None:
        """Zeigt die laufende Messung: Hervorhebung, die gemessene Linie, A und B.

        Die Werte stehen nur im Messfenster (Nutzer, 01.01.2027). A und B sind
        Bildschirmtexte und bleiben beim Zoomen gleich groß; weiß auf dunklem Kasten sind sie auf
        jedem Grund lesbar (Nutzer, 21.11.2026).
        """
        import pyvista as pv

        self._entferne_messung()
        fenster = self._messfenster
        merkmale = [] if fenster is None else fenster.merkmale()
        paar = None if fenster is None else fenster.paar()
        gelb, hell = "#ffd23f", "#38d9ff"

        # Mit B stehen die Buchstaben, wo der Abstand gemessen ist, nicht wo geklickt wurde.
        enden = None if paar is None else paar.von_nach
        for nummer, m in enumerate(merkmale):
            if m.dreiecke:
                punkte, dreiecke = self._gedrehtes_netz()
                teil = np.asarray(m.dreiecke, dtype=np.int64)
                flaechen = np.column_stack([np.full(len(teil), 3), dreiecke[teil]]).ravel()
                self.ansicht.add_mesh(
                    pv.PolyData(punkte, faces=flaechen),
                    color=hell,
                    opacity=0.7,
                    name=f"messung_flaeche_{nummer}",
                    pickable=False,
                )
            if m.segmente is not None:
                self._linien_zeichnen(m.segmente, f"messung_kante_{nummer}", gelb)
            if m.art == "ecke":
                self.ansicht.add_points(
                    m.ort[None],
                    color=gelb,
                    point_size=14,
                    render_points_as_spheres=True,
                    name=f"messung_ecke_{nummer}",
                    pickable=False,
                    reset_camera=False,
                )
            self.ansicht.add_point_labels(
                (m.ort if enden is None else enden[nummer])[None],
                ["AB"[nummer]],
                name=f"messung_text_{nummer}",
                font_size=14,
                text_color="#ffffff",
                shape_color="#101114",
                shape_opacity=0.85,
                show_points=False,
                always_visible=True,
                pickable=False,
                reset_camera=False,
            )
        if paar is not None and paar.segmente is not None:
            self._linien_zeichnen(paar.segmente, "messung_paar", "#ff7a59")
        self.ansicht.render()

    def _messe_klick(self) -> None:
        """Ein Klick im Messmodus: das Merkmal darunter geht ins wartende Feld."""
        fenster = self._messfenster
        if fenster is None:
            return
        if "bauteil" not in self.ansicht.actors or self._system is None:
            fenster.nimm(
                None, "Gemessen wird am Bauteil (Entwurfsraum oder Original), nicht am Ergebnis."
            )
            return
        treffer = self._picke()
        if treffer is None:
            fenster.leere()  # ein Klick neben das Bauteil hebt A und B auf
            return
        ort = np.asarray(treffer[0], dtype=np.float64)
        punkte, dreiecke, zelle = self._flaeche_unter_klick(ort)
        wissen = self._flaechenwissen(punkte, dreiecke)
        try:
            messung = messe_merkmal(
                punkte,
                dreiecke,
                zelle,
                ort,
                wissen,
                self._kantennaehe(punkte),
                self._netzkanten(punkte, dreiecke),
                laenge=self._einheiten.einheit("laenge"),  # Audit B27
                scharfe=self._scharfe_kanten(punkte, dreiecke),
            )
        except ValueError as fehler:
            fenster.nimm(None, f"Nicht messbar: {fehler}")
            return
        fenster.nimm(messung)

    def _kamera_home(self) -> None:
        """Das ganze Bauteil in die Bildmitte, so groß wie es passt; die Blickrichtung bleibt."""
        self.ansicht.reset_camera()
        self.ansicht.render()

    def _ansicht_vorn(self) -> None:
        self._ansicht_ausrichten("view_xz")

    def _ansicht_oben(self) -> None:
        self._ansicht_ausrichten("view_xy")

    def _ansicht_rechts(self) -> None:
        self._ansicht_ausrichten("view_yz")

    def _ansicht_ausrichten(self, name: str) -> None:
        """Blick entlang einer Achse, danach das ganze Bauteil im Bild."""
        getattr(self.ansicht, name)()
        self.ansicht.reset_camera()
        self.ansicht.render()

    def _kamera_aktion(self, aktion: str) -> None:
        """Was ein Doppelklick der Maus auslöst (die Aktion kommt aus der Belegung)."""
        ziel = {
            "einpassen": self._kamera_home,
            "ansicht_vorn": self._ansicht_vorn,
            "ansicht_oben": self._ansicht_oben,
            "ansicht_rechts": self._ansicht_rechts,
        }.get(aktion)
        if ziel is not None:
            ziel()

    def _kuerzel_aus_einstellungen(self) -> dict[str, str]:
        """Die gemerkte Tastenbelegung; Fehlendes nimmt die Vorgabe, Leeres bleibt leer."""
        werte = {
            a.kennung: self._einstellungen.value(f"tastenkuerzel/{a.kennung}")
            for a in tk.AKTIONEN
            if self._einstellungen.contains(f"tastenkuerzel/{a.kennung}")
        }
        return tk.aus_ablage(werte)

    def _kuerzel_anwenden(self) -> None:
        """Legt die Tastenkürzel nach der gemerkten Belegung an (alte werden entfernt)."""
        belegung = self._kuerzel_aus_einstellungen()
        try:
            tk.pruefe(belegung)
        except ValueError:
            belegung = tk.standardbelegung()  # eine kaputte Ablage soll das Fenster nicht sperren
        for alt in self._kuerzel.values():
            alt.setEnabled(False)
            alt.setParent(None)
            alt.deleteLater()
        self._kuerzel = {}
        for aktion in tk.AKTIONEN:
            kuerzel = QtGui.QShortcut(QtGui.QKeySequence(belegung[aktion.kennung].strip()), self)
            kuerzel.setContext(QtCore.Qt.ShortcutContext.WindowShortcut)
            kuerzel.activated.connect(getattr(self, aktion.methode))
            self._kuerzel[aktion.kennung] = kuerzel

    def _kuerzel_setzen(self, belegung: dict[str, str]) -> None:
        """Übernimmt und merkt eine Tastenbelegung.

        Raises:
            ValueError: bei doppelt belegter Taste; dann bleibt alles wie es war.
        """
        tk.pruefe(belegung)
        for kennung, taste in belegung.items():
            self._einstellungen.setValue(f"tastenkuerzel/{kennung}", taste)
        self._kuerzel_anwenden()

    def _maus_setzen(self, belegung: dict[str, str]) -> None:
        """Übernimmt und merkt die Mausbelegung.

        Raises:
            ValueError: bei einer Aktion, die für den Platz nichts bedeutet.
        """
        tk.pruefe_maus(belegung)
        for kennung, aktion in belegung.items():
            self._einstellungen.setValue(f"maus/{kennung}", aktion)
        self._kamerastil.belegung = {**tk.mausbelegung_standard(), **belegung}

    def _kamera_einpassen(self) -> None:
        """Passt die Kamera auf die jetzige Fenstergroesse ein."""
        self.ansicht.view_isometric()
        self.ansicht.reset_camera()
        self.ansicht.render()

    def resizeEvent(self, ereignis) -> None:  # noqa: N802 -- Qt gibt den Namen vor
        """Beim Groesserziehen das Bauteil im Bild halten."""
        super().resizeEvent(ereignis)
        if self.aufbau is not None:
            self.ansicht.reset_camera()

    @property
    def _system(self):
        """Das Druckkoordinatensystem -- aus dem Aufbau oder der Vorschau.

        **Eine Quelle, nicht zwei.** Markiert wird gerade dann, wenn es
        noch keine Aufgabe gibt: Das Lager entsteht ja durch den Klick.
        Vorher stieg `_angeklickt` bei fehlendem Aufbau wortlos aus --
        der Klick verpuffte, und es gab keinen Weg zu einem Lager.
        """
        if self.aufbau is not None:
            return self.aufbau.system
        if self.vorschau is not None:
            return self.vorschau.system
        return None

    def _angeklickt(self, *_args) -> None:
        """Ein Klick in der Modellansicht -- Lager, Kraft oder Bettflaeche.

        Der Treffer kommt von `vtkCellPicker`: Aus der Bildschirmkoordinate
        folgt die getroffene Zelle, aus ihr die Flaechennormale. Die
        Umrechnung ins CAD-System macht `ui.klick` -- hier wird nicht
        gerechnet.
        """
        if self._achsdialog is not None:
            self._achsklick(self._achsdialog)
            return
        if self._markierbild is not None:
            self._flaechenklick()
            return
        art = self._markierung
        if art == AUS and self._messmodus is not None:
            self._messe_klick()
            return
        if art == AUS:
            self._klick_bearbeitet()
            return
        # **Auch in der Vorschau.** Markiert wird gerade dann, wenn es
        # noch keine Aufgabe gibt -- das Lager entsteht ja durch den
        # Klick. Vorher stand hier `self.aufbau is None`, und der Klick
        # verpuffte wortlos.
        if self._system is None:
            self.statusBar().showMessage(uebersetze("Es ist kein Bauteil geladen."), 4000)
            return

        treffer = self._picke()
        if treffer is None:
            self.statusBar().showMessage("Daneben -- es wurde keine Fläche getroffen.", 4000)
            return
        ort, normale = treffer
        vorher = len(self._neue)
        if art in SAMMELNDE_ARTEN and self._strg_gedrueckt():
            try:
                self._sammle_klick(art, ort, normale)
            except ValueError as fehler:
                QtWidgets.QMessageBox.warning(self, "Markieren", str(fehler))
            return
        if art in AUSWAHLFELDER:
            self._symmetrie_klick(ort, normale)
            return
        if art == "bettflaeche":
            self._bett_klick(ort, normale)
            return

        try:
            self._markiere_mit_zone(art, ort, normale)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, "Markieren", str(fehler))
            return

        # **Nur protokollieren, wenn wirklich etwas dazukam.** Wer den
        # Markierdialog abbricht, hat nichts markiert -- hier stand
        # `self._neue[-1]` ohne Prüfung, und bei leerer Liste flog ein
        # IndexError aus dem Klickempfänger heraus. Gesehen beim ersten
        # Markierversuch am 24.10.2026.
        if len(self._neue) <= vorher:
            return
        self._protokolliere(f"Markiert: {self._neue[-1][0]} -- {self.statusBar().currentMessage()}")
        # **Sofort sichtbar.** Vorher erschien eine Markierung erst nach
        # "Übernehmen" -- und das braucht eine vollständige Aufgabe. Im
        # Entwurf setzte man das erste Lager also blind.
        self._zeige_markierungen()

    def _symmetrie_klick(self, ort, normale) -> None:
        """Gibt den Klick an das offene Symmetriefenster weiter, in CAD-Koordinaten."""
        if self._symmetriefenster is None:
            return
        werte = auswahl_aus_klick(self._system, ort, normale, art="ebene").werte
        klick = Klick(np.asarray(werte["punkt_mm"], float), np.asarray(werte["normale"], float))
        bezug = self._bezug_unter(ort) if self._markierung == DREH else None
        if bezug is not None:
            achse = None if bezug.achse is None else self._system.richtung_zurueck(bezug.achse)
            klick = replace(
                klick,
                name=bezug.name,
                mitte_mm=np.asarray(self._system.punkt_zurueck(bezug.punkt_mm), float),
                achse=None if achse is None else np.asarray(achse, float),
            )
        self._symmetriefenster.nimm(klick)
        self._ohne_hervorhebung()

    def _achsklick(self, dialog: FliehkraftDialog) -> None:
        """Ein Klick im Bild, während das Fenster der Fliehkraft offen ist."""
        treffer = self._picke() if dialog.wartet() else None
        if treffer is None or self._system is None:
            return
        bezug = self._bezug_unter(treffer[0])
        if bezug is None or bezug.achse is None:
            dialog.nimm(None, np.zeros(3), None)
            return
        dialog.nimm(
            bezug.name,
            np.asarray(self._system.punkt_zurueck(bezug.punkt_mm), float),
            np.asarray(self._system.richtung_zurueck(bezug.achse), float),
        )
        self._ohne_hervorhebung()

    def _zeige_drehachse(self) -> None:
        """Die Drehachse aus dem offenen Fenster der Fliehkraft; ohne Fenster keine."""
        if self._system is None:
            return
        achse = None if self._achsdialog is None else self._achsdialog.achse()
        if achse is not None:
            achse = (self._system.punkt_hin(achse[0]), self._system.richtung_hin(achse[1]))
        zeichne_drehachse(self.ansicht, self._gedrehtes_netz()[0], achse)
        self.ansicht.render()

    def _bezug_unter(self, ort) -> Bezug | None:
        """Was ein Klick an `ort` als Drehachse oder 0°-Punkt wählt (`ui/bezug.py`); `None`, wenn
        das wartende Feld dort nichts findet."""
        punkte, dreiecke, zelle = self._flaeche_unter_klick(ort)
        wissen = self._flaechenwissen(punkte, dreiecke)
        fenster = self._symmetriefenster
        achse = self._achsdialog is not None or (fenster is not None and fenster.wartet_auf_achse())
        suche = achse_unter_klick if achse else punkt_unter_klick
        return suche(
            punkte,
            dreiecke,
            zelle,
            np.asarray(ort, dtype=np.float64),
            wissen,
            self._scharfe_kanten(punkte, dreiecke),
            self._kantennaehe(punkte),
        )

    def _scharfe_kanten(self, punkte, dreiecke) -> Kanten:
        """Die Kanten mit deutlichem Knick, einmal je Bauteil."""
        wissen = self._flaechenwissen(punkte, dreiecke)
        if self._scharfe is None or self._scharfe_fuer is not wissen:
            self._scharfe = scharfe_kanten(punkte, dreiecke, self._netzkanten(punkte, dreiecke))
            self._scharfe_fuer = wissen
        return self._scharfe

    @staticmethod
    def _kantennaehe(punkte: np.ndarray) -> float:
        """So nah an einer Kante gilt ein Klick ihr und nicht der Fläche daneben."""
        return 0.012 * float(np.linalg.norm(punkte.max(axis=0) - punkte.min(axis=0)))

    def _netzkanten(self, punkte, dreiecke) -> Kanten:
        """Die Bauteilkanten des gezeigten Netzes, einmal je Bauteil."""
        kennung = (id(punkte), len(dreiecke))
        if getattr(self, "_kanten_fuer", None) != kennung:
            self._kanten = baue_kanten(dreiecke, self._flaechenwissen(punkte, dreiecke).marken)
            self._kanten_fuer = kennung
        return self._kanten

    def _drehsymmetrie_festlegen(self) -> None:
        """Aus der Liste: das Fenster mit der vorhandenen Drehsymmetrie."""
        if self._markierung != DREH:
            self._setze_markierung(DREH)

    def _oeffne_symmetriefenster(self, art: str) -> None:
        if self.konfiguration is None or self._system is None:
            return
        k = self.aktuelle_konfiguration()
        fenster = Symmetriefenster(
            art,
            self,
            self._zeige_symmetrie,
            name=self._freier_name("symmetrie"),
            belegt=[e.name for e in k.symmetrie],
            dreh=k.drehsymmetrie if art == DREH else None,
        )
        fenster.accepted.connect(self._symmetrie_uebernehmen)
        fenster.rejected.connect(self._symmetrie_abgebrochen)
        self._symmetriefenster = fenster
        fenster.adjustSize()
        lege_neben_bild(fenster, self)
        fenster.show()
        self._zeige_symmetrie()

    def _schliesse_symmetriefenster(self) -> None:
        """Weg damit, ohne etwas zu übernehmen; das Bild zeigt wieder nur, was festgelegt ist."""
        fenster, self._symmetriefenster = self._symmetriefenster, None
        if fenster is None:
            return
        fenster.close()
        fenster.deleteLater()
        self._zeige_symmetrie()

    def _symmetrie_abgebrochen(self) -> None:
        if self._symmetriefenster is not None:
            self._beende_markierung()

    def _symmetrie_uebernehmen(self) -> None:
        fenster = self._symmetriefenster
        if fenster is None or fenster.ergebnis is None or self.konfiguration is None:
            return
        ergebnis = fenster.ergebnis
        self._vorgemerktes_uebernehmen()
        try:
            if isinstance(ergebnis, DrehsymmetrieAngabe):
                neu = lasten_modul.mit_drehsymmetrie(self.konfiguration, ergebnis)
            else:
                neu = replace(
                    self.konfiguration, symmetrie=(*self.konfiguration.symmetrie, ergebnis)
                )
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Symmetrie"), uebersetze(str(fehler)))
            return
        self.konfiguration = neu
        self._veraltet = True
        self._aenderung()
        self._symmetrie_abgebrochen()  # Fenster zu, Modus aus; übernommen ist schon
        self._definitionen_neu_zeigen()
        self.statusBar().showMessage(
            f"{uebersetze('Symmetrie')} {uebersetze('ist festgelegt')}. "
            f"{uebersetze(UEBERNEHMEN_RECHNET)}",
            8000,
        )

    def _zeige_symmetrie(self) -> None:
        """Die festgelegten Symmetrien und die im offenen Fenster, dazu das schon Gewählte."""
        if self._system is None or self.konfiguration is None:
            return
        k = self.aktuelle_konfiguration()
        fenster = self._symmetriefenster
        beschriftung = [] if fenster is None else fenster.beschriftung()
        neu = None if fenster is None else fenster.ergebnis
        if isinstance(neu, DrehsymmetrieAngabe):
            k = replace(k, drehsymmetrie=neu)
        elif neu is not None:
            k = replace(k, symmetrie=(*k.symmetrie, neu))
        self.ansicht.renderer.camera_set = True  # wie in `_zeige_markierungen`
        zeichne_symmetrien(self.ansicht, self._system, self._gedrehtes_netz()[0], k)
        zeichne_gewaehltes(
            self.ansicht, [(self._system.punkt_hin(ort), text) for ort, text in beschriftung]
        )
        self.ansicht.render()

    # ----------------------------------------------------------------- #
    # Bettfläche auswählen (`bettfenster.py`)
    # ----------------------------------------------------------------- #

    def _oeffne_bettfenster(self) -> None:
        if self.konfiguration is None or self._system is None:
            return
        fenster = Bettfenster(
            self.aktuelle_konfiguration().bettflaechen,
            self._gewaehlte_lage(),
            self._vorgegebener_lagename(),
            self,
            self._zeige_bettwahl,
        )
        fenster.accepted.connect(self._bett_uebernehmen)
        fenster.rejected.connect(self._bett_abgebrochen)
        self._bettfenster = fenster
        fenster.adjustSize()
        lege_neben_bild(fenster, self)
        fenster.show()

    def _schliesse_bettfenster(self) -> None:
        """Weg damit, ohne etwas zu übernehmen; das Bild zeigt wieder nur, was festgelegt ist."""
        fenster, self._bettfenster = self._bettfenster, None
        if fenster is None:
            return
        fenster.close()
        fenster.deleteLater()
        self._zeige_bettwahl()

    def _bett_abgebrochen(self) -> None:
        if self._bettfenster is not None:
            self._beende_markierung()

    def _bett_geht_nicht(self, ort, normale) -> str | None:
        """Warum das Bauteil auf der Fläche unter dem Klick nicht liegen kann, sonst `None`."""
        if not isinstance(self._flaechenfund(ort), Ebenenfund) or self.konfiguration is None:
            return NICHT_EBEN
        tiefe = (self._gedrehtes_netz()[0] - np.asarray(ort, float)) @ np.asarray(normale, float)
        # Dieselbe Toleranz wie beim Aufbau (`pruefe_bettflaeche`).
        if float(tiefe.max()) > 0.5 * self.konfiguration.voxelgroesse_mm:
            return RAGT_DARUNTER
        return None

    def _bett_klick(self, ort, normale) -> None:
        if self._bettfenster is None or self._system is None:
            return
        grund = self._bett_geht_nicht(ort, normale)
        if grund is not None:
            self._bettfenster.nimm(None, grund)
            return
        self._bettfenster.nimm(bettflaeche_aus_klick(self._system, ort, normale, name="neu"))

    def _mit_bettwahl(self, lagen) -> tuple:
        """Die Bauteillagen mit der aus dem offenen Fenster, an der Stelle der ersetzten."""
        fenster = self._bettfenster
        if fenster is None or fenster.ergebnis is None:
            return tuple(lagen)
        alt, neu = fenster.ersetzt(), fenster.ergebnis
        if alt is None:
            return (*lagen, neu)
        return tuple(neu if lage.name == alt else lage for lage in lagen)

    def _zeige_bettwahl(self) -> None:
        """Die Bauteillagen im Bild, auch die im offenen Fenster; sie ist die deckende."""
        if self._system is None or self.konfiguration is None:
            return
        fenster = self._bettfenster
        neu = None if fenster is None else fenster.ergebnis
        self.ansicht.renderer.camera_set = True  # wie in `_zeige_markierungen`
        zeichne_bettflaechen(
            self.ansicht,
            self._system,
            self._gedrehtes_netz()[0],
            self._mit_bettwahl(self.aktuelle_konfiguration().bettflaechen),
            self._gewaehlte_lage() if neu is None else neu.name,
        )
        self.ansicht.render()

    def _bett_uebernehmen(self) -> None:
        fenster = self._bettfenster
        if fenster is None or fenster.ergebnis is None or self.konfiguration is None:
            return
        self._vorgemerktes_uebernehmen()
        alt, neu, gewaehlt = fenster.ersetzt(), fenster.ergebnis, self._gewaehlte_lage()
        k = self.konfiguration
        self.konfiguration = replace(k, bettflaechen=self._mit_bettwahl(k.bettflaechen))
        self._bett_abgebrochen()  # Fenster zu, Modus aus; übernommen ist schon
        self._lage_menue_auffrischen()
        if alt is not None and alt == gewaehlt:
            # Die geltende Lage ist jetzt eine andere, auch wenn sie noch so heißt.
            with QtCore.QSignalBlocker(self._lage):
                self._lage.setCurrentIndex(self._lage.findData(neu.name))
        self._veraltet = True
        self._aenderung()
        self._drucker.aktualisiere()
        self._definitionen_neu_zeigen()
        self.statusBar().showMessage(
            f"{uebersetze('Bettfläche')} {uebersetze('ist festgelegt')}. "
            f"{uebersetze(UEBERNEHMEN_RECHNET)}",
            8000,
        )

    def _freier_name(self, basis: str) -> str:
        """„Kraft 1“, mit der kleinsten Nummer, die noch keinen Eintrag benennt (`neuer_name`).

        Gezählt wurden nur die neuen Markierungen; vorhandene in der Konfiguration bekamen so
        denselben Vorschlag, und erst später kam „Doppelte Namen“ (Audit B19, 04.12.2026).
        """
        belegt: set[str] = set()
        if self.konfiguration is not None:
            k = self.aktuelle_konfiguration()
            for eintraege in (
                k.lager,
                k.kraefte,
                k.federn,
                k.geschuetzt,
                k.bettflaechen,
                k.symmetrie,
                k.beschleunigungen,
                k.frequenzbereiche,
            ):
                belegt.update(e.name for e in eintraege)
        return neuer_name(basis, belegt)

    def _markiere_mit_zone(self, art: str, ort, normale) -> None:
        """Ein Klick ohne Strg: Lager, Kraft oder geschützter Bereich -- samt Offset.

        Gesammelte Stellen (Strg+Klick) gehören dazu: Der Klick schließt die Sammlung ab, und die
        Definition gilt für alle zugleich (`_lege_an`).
        """
        stelle = self._stelle_aus_klick(ort, normale, art)
        if not any(self._dieselbe_flaeche(s, stelle) for s in self._sammlung):
            self._sammlung = [*self._sammlung, stelle]
        stellen, self._sammlung = self._sammlung, []
        try:
            if not self._lege_an(art, stellen):
                self._beende_markierung()
        finally:
            self._zeige_auswahlfenster()  # nach OK wartet der Modus auf die nächste Definition

    def _lege_an(self, art: str, stellen: list[Stelle]) -> bool:
        """Lager, Kraft oder geschützter Bereich auf einer oder mehreren Stellen zugleich.

        **Der Wunsch dahinter:** Wer ein Lager oder eine Kraft setzt, soll gleich sagen können, wie
        viel Material darum herum stehen bleiben muss. Das Ergebnis ist ein ganz gewöhnlicher
        geschützter Bereich; neu ist nur, dass er mit einem Klick entsteht statt mit zwei Einträgen
        in der Datei.

        Welche Zone daraus wird, hängt an der angeklickten Fläche (je Stelle):

        * **Zylinderfläche** -- eine Bohrung. Die Auswahl selbst wird zum Zylinder, die Zone zur
          Wandung darum.
        * **Ebene Fläche** -- die Auswahl bleibt die Ebene, die Zone ist die Fläche, um den Offset
          herausgezogen: symmetrisch auf beiden Seiten (voreingestellt) oder in eine Richtung.
        * **Sonst** (gekrümmte Fläche, Freiform) wird die Stelle **abgelehnt**, mit einer Erklärung.
          Bis zum 24.11.2026 blieb es bei der unbegrenzten Ebene durch den Treffer; die sperrte
          am Wandwinkel jede Stelle des Bauteils auf ihr (siehe `Ebene`).

        **Mehrere Stellen:** Lager und Kraft bekommen eine Auswahlliste (die Last verteilt sich
        nach Fläche, die eingegebene Gesamtkraft bleibt), jede Zone ist ein eigener Eintrag.

        Im offenen Fenster lassen sich Flächen dazuwählen und wegnehmen. Welche Felder es gibt,
        hängt an den Flächen; das Fenster geht deshalb mit den bisherigen Eingaben neu auf.

        Returns:
            `False` nach „Abbrechen“.
        """
        unterart = self._unterart if self._unterart in UNTERARTEN.get(art, {}) else art
        self._pruefe_stellen(art, unterart, stellen)
        hoechster = max(self.aktuelle_konfiguration().lastfaelle, default=0)
        vorher = list(self._neue)
        plan = self._bereichsplan_zu(stellen)

        def rahmen(lastfall: int) -> Rahmen:
            auswahlen = [s.auswahl for s in stellen]
            return Rahmen(
                lastfall=lastfall,
                lastfaelle=hoechster,
                nur_bohrungen=all(a.art == "zylinder" for a in auswahlen),
                gleitachse=gleitachse(auswahlen),
                laengsachse=plan.laengsachse(),
                druckkraft_N_je_MPa=(
                    self._druckkraft_je_MPa(auswahlen) if unterart == "druck" else None
                ),
                flaechen=tuple(self._flaechentext(s) for s in stellen),
                **(self._massenbezug(auswahlen) if unterart == "punktmasse" else {}),
            )

        dialog = MarkierDialog(
            art,
            self._freier_name(unterart),
            self._gemeinsamer_fund(stellen, plan),
            self,
            self._einheiten,
            anzahl=len(stellen),
            nach_cad=self._system.richtung_zurueck,
            unterart=unterart,
            rahmen=rahmen(max(1, hoechster)),
        )

        def setze() -> Gezeigt:
            eintraege, gezeigt = self._eintraege(art, stellen, dialog, plan)
            self._neue[:] = [*vorher, *eintraege]
            return gezeigt

        def wechsle(neue: list[Stelle]) -> None:
            nonlocal stellen, plan
            stand = dialog.stand(all(isinstance(s.fund, Ebenenfund) for s in neue))
            stand = replace(stand, drehungen=self._drehungen_nach(stand.drehungen, stellen, neue))
            stellen, plan = neue, self._bereichsplan_zu(neue)
            neuer_rahmen = rahmen(dialog.lastfall())
            if unterart == "punktmasse":
                punkt = dialog.schwerpunkt_bei(neuer_rahmen.flaechenmitte_mm, neuer_rahmen.normale)
                if punkt is not None:
                    stand = replace(stand, werte=(stand.werte[0], *(float(x) for x in punkt)))
            fund = self._gemeinsamer_fund(stellen, plan)
            dialog.baue_neu(dialog.name(), fund, len(stellen), stand, neuer_rahmen)

        auswahl = OffeneAuswahl(
            art,
            stellen,
            lambda neue: self._pruefe_stellen(art, unterart, neue),
            eine=unterart == "torsion",
            wechsle=wechsle,
        )
        angenommen = self._frage_mit_bild(dialog, setze, auswahl)
        if not angenommen:
            self._markieren_abgebrochen()
            return False
        name = dialog.name()
        offset = dialog.offset_mm()
        eintraege, gezeigt = self._eintraege(art, stellen, dialog, plan)
        self._neue.extend(eintraege)
        self._aenderung()
        anzahl_zonen = len(gezeigt.zonen)

        if len(stellen) == 1:
            s = stellen[0]
            if isinstance(s.fund, Zylinderfund):
                was = uebersetze("Loch" if s.fund.loch else "Zapfen")
                beschreibung = f"{was} r = {self._laenge_text(s.fund.radius_mm)}"
            elif isinstance(s.fund, Kegelfund):
                beschreibung = (
                    f"Senkung {2.0 * s.fund.halbwinkel_grad:.0f}°, r = "
                    f"{self._laenge_text(s.fund.radius_anfang_mm)} bis "
                    f"{self._laenge_text(s.fund.radius_ende_mm)}"
                )
            elif isinstance(s.fund, Flaechenstueckfund):
                flaeche = eh.formatiere_flaeche(
                    s.fund.flaeche_mm2, self._einheiten.einheit("laenge"), 1
                )
                beschreibung = f"gewölbte Fläche {flaeche}"
            else:
                beschreibung = f"Ebene durch {_punkttext(s.auswahl.werte['punkt_mm'])}"
        else:
            beschreibung = f"{len(stellen)} {uebersetze('Stellen')}"

        if art == "geschuetzt":
            self.statusBar().showMessage(
                f"Geschützter Bereich '{name}' vorgemerkt: {beschreibung}, "
                f"Offset {self._laenge_text(offset)}.",
                8000,
            )
            return True
        zusatz = ""
        if anzahl_zonen:
            zusatz = (
                f" -- dazu '{gezeigt.zonen[0][1]}' mit {self._laenge_text(offset)}"
                if anzahl_zonen == 1
                else f" -- dazu {anzahl_zonen} Schutzbereiche mit {self._laenge_text(offset)}"
            )
        self.statusBar().showMessage(
            f"{UNTERARTEN[art][unterart]} '{name}' vorgemerkt: {beschreibung} "
            f"(im CAD-System){zusatz}.",
            8000,
        )
        return True

    def _druckkraft_je_MPa(self, auswahlen) -> float:
        """Die Gesamtkraft von 1 MPa auf den Auswahlen in N.

        Raises:
            ValueError: wenn sich der Druck auf ihnen aufhebt (Vorder- und Rückseite zugleich).
        """
        from voxwerk.geometry_in.aufbau import druckkraft_je_MPa

        quelle = self.aufbau if self.aufbau is not None else self.vorschau
        kraft = druckkraft_je_MPa(
            quelle.geometrie.netz, self._system, auswahlen, self._voxel.value() / SCHIEBER_JE_MM
        )
        return float(np.linalg.norm(kraft))

    def _massenbezug(self, auswahlen) -> dict:
        """Mitte der Flächen und gemeinsame Normale (CAD), auf die sich eine Punktmasse bezieht."""
        from voxwerk.geometry_in.aufbau import _flaechenauswahl
        from voxwerk.ui.qt.szene import TREFFERANTEIL, flaechenmitten

        punkte, dreiecke = self._gedrehtes_netz()
        toleranz = TREFFERANTEIL * self._voxel.value() / SCHIEBER_JE_MM
        wissen = self._flaechenwissen(punkte, dreiecke)
        teile = flaechenmitten(self._system, punkte, dreiecke, auswahlen, "?", toleranz, wissen)
        gewicht = np.array([flaeche for _mitte, flaeche in teile])
        if not gewicht.size:
            return {}
        mitte = np.average([m for m, _ in teile], axis=0, weights=gewicht)
        bezug = {"flaechenmitte_mm": self._system.punkt_zurueck(mitte)}
        normalen = [
            getattr(_flaechenauswahl(a, "?", self._system, "kraft"), "normale", None)
            for a in auswahlen
        ]
        if all(n is not None and np.allclose(n, normalen[0], atol=1e-6) for n in normalen):
            bezug["normale"] = self._system.richtung_zurueck(np.asarray(normalen[0], dtype=float))
        return bezug

    def _eintraege(
        self, art: str, stellen: list[Stelle], dialog, plan: Bereichsplan
    ) -> tuple[list[tuple], Gezeigt]:
        """Was der Markierdialog gerade beschreibt, als Einträge für `_neue`.

        Vorschau und fertige Markierung laufen hier durch: Was man vor OK im Bild sieht, ist genau
        das, was danach dasteht.

        Raises:
            ValueError: bei einem geschützten Bereich ohne Offset oder einer Kraft ohne Richtung.
        """
        name = dialog.name() or "?"  # leer nur während des Tippens; OK verlangt einen Namen
        offset = dialog.offset_mm()
        zonen: list[tuple[int, object]] = []
        if offset > 0.0:
            for i, zone in plan.zonen(offset, dialog.seite(), dialog.verlaengerung()):
                grad = dialog.drehung_grad(i)
                if grad is not None and lasten_modul.drehung_von(zone) is not None:
                    zone = lasten_modul.mit_drehung(zone, grad)
                zonen.append((i, zone))

        gezeigt = Gezeigt()
        eintraege: list[tuple] = []
        if art == "geschuetzt":
            # Hier **ist** die Zone die Markierung; eine Flaechenauswahl daneben waere ein Lager
            # ohne Last.
            if not zonen:
                raise ValueError("Ein geschützter Bereich braucht einen Offset größer als null.")
            namen = {i: name if len(zonen) == 1 else f"{name}.{i + 1}" for i, _ in zonen}
        else:
            eintrag = self._lasteintrag(art, name, [s.auswahl for s in stellen], dialog)
            eintraege.append(eintrag)
            if eintrag[0] == "kraft":
                gezeigt.kraft = name
            namen = {i: neuer_zonenname(name, i, len(zonen)) for i, _ in zonen}
        for i, zone in zonen:
            zname = namen[i]
            eintraege.append(("geschuetzt", zname, zone, None))
            gezeigt.zonen.append((i, zname))
        return eintraege, gezeigt

    @staticmethod
    def _lasteintrag(art: str, name: str, auswahlen: list, dialog) -> tuple:
        """Der Eintrag eines Lagers oder einer Last, je nach der Art im Dialog.

        Die Zahlen sind mit OK im Dialog geprüft (ungleich null, Feder nicht negativ).
        """
        unter = dialog.unterart()
        fall = (dialog.lastfall(), dialog.gegenanteil(), dialog.zusatzfelder())
        if art == "kraft" and unter == "druck":
            return ("druck", name, auswahlen, dialog.druck_MPa(), *fall)
        if art == "kraft" and unter == "moment":
            return ("moment", name, auswahlen, dialog.moment_Nmm(), *fall)
        if art == "kraft" and unter == "torsion":
            return ("torsion", name, auswahlen, dialog.torsion_Nmm(), *fall)
        if art == "kraft" and unter == "punktmasse":
            return (
                "punktmasse",
                name,
                auswahlen,
                (*dialog.punktmasse(), dialog.verbindet_starr()),
                dialog.zusatzfelder(),
            )
        if art == "lager" and unter == "feder":
            return ("feder", name, auswahlen, dialog.steifigkeit_N_mm())
        auswahl = auswahlen[0] if len(auswahlen) == 1 else auswahlen
        if art == "lager":
            return ("lager", name, auswahl, dialog.richtungen())
        return (art, name, auswahl, (dialog.betrag_N(), dialog.richtung()), *fall)

    def _frage_mit_bild(
        self,
        dialog,
        setze,
        auswahl: OffeneAuswahl | None = None,
    ) -> bool:
        """Öffnet den Markierdialog neben dem Bild, mit Vorschau und Drehringen.

        `setze` schreibt den Stand des Dialogs zum Zeigen in das Fenster; danach gilt wieder, was
        vorher galt, und der Aufrufer übernimmt die Werte selbst.

        Args:
            dialog: Der Markierdialog.
            setze: Siehe oben.
            auswahl: Die gewählten Flächen und was geschieht, wenn der Nutzer sie ändert.

        Returns:
            Ob mit OK geschlossen wurde.
        """
        neue, konfiguration = list(self._neue), self.konfiguration
        bild = Markierbild(self, dialog, setze)
        self._markierbild, self._auswahl = bild, auswahl
        dialog.vorschau = bild.zeige
        dialog.lege_hin = bild.lege_hin
        if auswahl is not None and auswahl.stellen and hasattr(dialog, "flaeche_entfernt"):
            dialog.flaeche_entfernt.connect(
                lambda i: self._waehle(
                    [s for j, s in enumerate(auswahl.stellen) if j != i], auswahl
                )
            )
            self._nummeriere(auswahl)
        self._zeige_auswahlfenster()  # das wartende geht zu
        try:
            angenommen = dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
            if angenommen and bild.kraftwinkel is not None:
                self._kraftwinkel[dialog.name()] = bild.kraftwinkel
            return angenommen
        finally:
            dialog.vorschau = dialog.lege_hin = None
            self._markierbild = self._auswahl = None
            bild.schliesse()
            zeichne_gewaehltes(self.ansicht, [])
            self._neue[:] = neue
            self.konfiguration = konfiguration

    def _markieren_abgebrochen(self) -> None:
        """Ein Abbruch beim Anlegen: Das Bild zeigt wieder nur, was wirklich markiert ist.

        Ein Weg für den Dialog und die Zahlenfragen (Druck, Moment, Feder). Die Zahlenfragen
        setzten nur die Grundfarben zurück; nach einer Strg-Sammlung sind die aber schon samt
        Sammelfarbe gemerkt, und die gesammelten Flächen blieben gefärbt (Audit B35, 05.12.2026).
        """
        self._stelle_grundfarben_her()
        self._zeige_markierungen()
        self.ansicht.render()

    def _bereichsplan(self, funde, orte) -> Bereichsplan:
        """Welche der Stellen zusammen einen Bereich ergeben (`ui/bereiche.py`)."""
        if len(funde) < 2 or any(o is None for o in orte):
            return Bereichsplan(self._system, tuple(funde), ())
        punkte, dreiecke = self._gedrehtes_netz()
        wissen = self._flaechenwissen(punkte, dreiecke)
        flaechen = []
        for ort in orte:
            zellen = wissen.flaeche_um(naechstes_dreieck(punkte, dreiecke, ort))
            nummern, neu = np.unique(dreiecke[zellen], return_inverse=True)
            flaechen.append((punkte[nummern], neu.reshape(-1, 3)))
        return plane_bereiche(self._system, funde, flaechen)

    # ----------------------------------------------------------------- #
    # Klick auf Vorhandenes: bearbeiten (Nutzer, 16.11.2026)
    # ----------------------------------------------------------------- #

    def _klick_bearbeitet(self) -> None:
        """Ein Klick ohne Markiermodus auf ein Lager, eine Kraft oder einen geschützten Bereich.

        Es öffnet sich dasselbe Fenster wie beim Anlegen, mit den Werten von damals
        (`ui/bearbeiten.py` sucht die Definition und liest Offset und Seite zurück). Liegen
        mehrere übereinander, fragt ein Auswahlfenster, welche. Vereint ein Eintrag mehrere Lasten
        (aus der Datei), öffnet sich die Liste.
        """
        if self._system is None or self.konfiguration is None:
            return
        treffer = self._picke()
        if treffer is None:
            return
        ort, normale = (np.asarray(x, dtype=float) for x in treffer)
        if self._neue:
            # Vorgemerktes zuerst in die Konfiguration (wie vor der Liste): Sonst fände die
            # Suche nicht, was gerade erst angeklickt wurde.
            self.konfiguration = self.aktuelle_konfiguration()
            self._neue.clear()
            self._lage_menue_auffrischen()
        gefunden = finde_unter_klick(
            self._system, self.konfiguration, ort, normale, self._voxel.value() / SCHIEBER_JE_MM
        )
        if not gefunden:
            return
        wahl = gefunden[0]
        if len(gefunden) > 1:
            namen = {
                "lager": "Lager",
                "feder": "Federlager",
                "kraft": "Kraft",
                "geschuetzt": "Geschützter Bereich",
            }
            zeilen = [f"{uebersetze(namen[t.art])}: {t.name}" for t in gefunden]
            text, ok = QtWidgets.QInputDialog.getItem(
                self,
                uebersetze("Bearbeiten"),
                uebersetze("Hier liegen mehrere Definitionen. Welche soll bearbeitet werden?"),
                zeilen,
                0,
                False,
            )
            if not ok or text not in zeilen:
                return
            wahl = gefunden[zeilen.index(text)]
        try:
            self._bearbeite(wahl, (ort, normale))
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Bearbeiten"), str(fehler))

    def _bearbeite_aus_liste(self, art: str, name: str) -> None:
        """Ein Klick in der Projektübersicht öffnet das Fenster vom Festlegen (Nutzer, 27.12.2026).

        Gezeichnet wird im Entwurfsraum; nach „Abbrechen“ steht wieder die Ansicht von vorher.
        """
        offen = self._markierbild is not None or self._achsdialog is not None
        if self.konfiguration is None or offen:
            return
        self._vorgemerktes_uebernehmen()
        if art == "symmetrie":
            self._symmetrie_umbenennen(name)
            return
        if self._system is None:
            self._lasten_bearbeiten()  # ohne Bauteil im Bild gibt es nichts zu zeigen
            return
        self._beende_markierung()
        ansicht = self._ansichtswahl.currentIndex()
        self._ansichtswahl.setCurrentIndex(max(0, self._ansichtswahl.findData("Entwurfsraum")))
        zonen = (
            ()
            if art == "geschuetzt"
            else zonen_zu(name, (z.name for z in self.konfiguration.geschuetzt))
        )
        vorher = self.konfiguration
        try:
            self._bearbeite(Treffer(art, name, zonen))
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Bearbeiten"), str(fehler))
        if self.konfiguration is vorher:
            self._ansichtswahl.setCurrentIndex(ansicht)

    def _symmetrie_umbenennen(self, name: str) -> None:
        """Eine Symmetrieebene hat nur den Namen; ihre Lage kommt aus den angeklickten Flächen."""
        neu = self._frage_nach_namen("Symmetrie", name)
        if neu is None or neu == name:
            return
        zeilen = lasten_modul.zeilen_aus(self.konfiguration)
        try:
            self.konfiguration = lasten_modul.uebernimm(
                self.konfiguration,
                [
                    replace(z, name=neu) if (z.art, z.name) == ("symmetrie", name) else z
                    for z in zeilen
                ],
            )
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Bearbeiten"), uebersetze(str(fehler)))
            return
        self._veraltet = True
        self._aenderung()
        self._definitionen_neu_zeigen()

    def _stellen_der(self, zeile) -> list[tuple[np.ndarray, np.ndarray] | None]:
        """Je Fläche einer Definition ein Punkt darauf mit Normale, wie ihn ein Klick lieferte."""
        netz = self._gedrehtes_netz()
        wissen = self._flaechenwissen(*netz)
        toleranz = TREFFERANTEIL * self._voxel.value() / SCHIEBER_JE_MM
        flaechen = (
            [flaechen_der_zone(zeile.quelle.auswahl)]
            if zeile.ist_zone
            else [(a,) for a in auswahlen_von(zeile.quelle)]
        )
        stellen = []
        for moegliche in flaechen:
            gefunden = (stelle_auf(self._system, *netz, a, toleranz, wissen) for a in moegliche)
            stellen.append(next((s for s in gefunden if s is not None), None))
        return stellen

    def _bearbeite(self, wahl, geklickt: tuple[np.ndarray, np.ndarray] | None = None) -> None:
        """Das Fenster zu einer gefundenen Definition: vorbelegen, fragen, in die Liste zurück.

        `geklickt` ist der Punkt mit Normale unter dem Mauszeiger. Ohne ihn (aus der
        Projektübersicht) und bei mehreren Flächen kommt je Fläche einer aus `_stellen_der`.

        **Geändert wird über die Liste** (`ui/lasten.py`), nicht an den Angaben vorbei: Was das
        Fenster nicht zeigt (Lastfall, Verteilung, gesperrte Richtungen), bleibt, und die Prüfung
        beim Übernehmen gilt auch hier. Eine Zone wird nur neu gebaut, wenn sich Offset oder Seite
        ändern; sonst bleibt sie, wie sie war.

        Kommen Flächen dazu oder fallen weg, geht das Fenster mit den bisherigen Eingaben neu auf;
        die Zonen entstehen dann neu, wie beim Anlegen.
        """
        zeilen = lasten_modul.zeilen_aus(self.konfiguration)
        zeile = next((z for z in zeilen if z.art == wahl.art and z.name == wahl.name), None)
        if zeile is None:
            return
        unterart = lasten_modul.unterart_von(zeile)
        if unterart is None:
            self.statusBar().showMessage(
                uebersetze("Das hat mehr Angaben als das Fenster zeigt; die Liste öffnet sich."),
                6000,
            )
            self._lasten_bearbeiten()
            return

        zonen = [z for z in zeilen if z.art == "geschuetzt" and z.name in wahl.zonen]
        eigene = [zeile] if wahl.art == "geschuetzt" else zonen
        anzahl = 1 if wahl.art == "geschuetzt" else len(auswahlen_von(zeile.quelle))
        stellen = [geklickt] if geklickt is not None and anzahl == 1 else self._stellen_der(zeile)
        funde = [None if s is None else self._flaechenfund(s[0]) for s in stellen]
        plan = self._bereichsplan(funde, [None if s is None else s[0] for s in stellen])
        gemeinsame = [z.quelle.auswahl for z in eigene if z.quelle.auswahl.art == "vertiefung"]
        laengsachse = (
            achsname([a.werte["achse"] for a in gemeinsame]) if gemeinsame else plan.laengsachse()
        )
        nur_ebenen = all(isinstance(f, Ebenenfund) for f in funde) and not (
            gemeinsame or plan.gemeinsame
        )
        fund = funde[0] if anzahl == 1 or nur_ebenen else None
        # Welche Zone zu welcher Stelle gehört, steht in ihrer Nummer.
        platz = {id(z): 0 if zeile.ist_zone else zonenplatz(wahl.name, z.name) for z in eigene}

        # Ein Offset für alle Zonen lässt sich nur ändern, wenn er heute überall gleich ist und jede
        # Stelle am Bauteil gefunden ist. Sonst öffnet man die Zonen einzeln.
        offset, seite, weiter = 0.0, "beidseitig", OHNE
        aenderbar = all(f is not None for f in funde)
        if eigene:
            offset = lasten_modul.offset_von(eigene[0].quelle.auswahl) or 0.0
            masse = [
                (lasten_modul.offset_von(z.quelle.auswahl), "beidseitig")
                if z.quelle.auswahl.art == "vertiefung"
                else None
                if platz[id(z)] >= len(stellen) or stellen[platz[id(z)]] is None
                else zonenmass(self._system, z.quelle.auswahl, *stellen[platz[id(z)]])
                for z in eigene
            ]
            if masse[0] is not None:
                offset, seite = masse[0]
            weiter = verlaengerung_von(eigene[0].quelle.auswahl)
            # Ein gemeinsamer Bereich trägt seine Form selbst; die Flächen braucht er nicht mehr.
            aenderbar = (aenderbar or len(gemeinsame) == len(eigene)) and all(
                m is not None
                and math.isclose(m[0], offset, abs_tol=1e-6)
                and m[1] == seite
                and verlaengerung_von(z.quelle.auswahl) == weiter
                for m, z in zip(masse, eigene, strict=True)
            )
        betrag = richtung = None
        werte: tuple[float, ...] = ()
        if unterart in ("moment", "feder"):
            roh = zeile.moment_Nmm if unterart == "moment" else zeile.steifigkeit_N_mm
            werte = tuple(float(x) for x in np.asarray(roh, dtype=float))
        elif unterart in ("druck", "torsion"):
            werte = (float((zeile.druck_MPa if unterart == "druck" else zeile.torsion_Nmm) or 0.0),)
        elif unterart == "punktmasse":
            werte = (float(zeile.masse_g), *(float(x) for x in zeile.angriffspunkt_mm))
        if unterart == "kraft":
            kraft = np.asarray(zeile.kraft_N, dtype=float)
            betrag = float(np.linalg.norm(kraft))
            richtung = tuple(float(x) for x in kraft / betrag)
            moment = np.asarray(zeile.moment_Nmm, dtype=float)
            werte = tuple(float(x) for x in moment) if np.any(moment) else ()
        vor = Vorbelegung(
            betrag_N=betrag,
            richtung=richtung,
            offset_mm=offset,
            seite=seite,
            offset_aenderbar=aenderbar,
            verlaengerung=weiter,
            kraftwinkel=self._kraftwinkel.get(zeile.name),
            werte=werte,
            richtungen=zeile.richtungen,
            gegenanteil=zeile.gegenanteil,
            verbindet_starr=zeile.verbindet_starr,
            zusatz=(
                {n: getattr(zeile.quelle, n) for n in (*FELDER_BEWEGUNGSGRENZE, "drehbereich")}
                if zeile.ist_kraft
                else {}
            ),
        )
        # Verschiedene Zonen oder eine unauffindbare Fläche: Sie ließen sich nicht neu bauen.
        flaechen_aenderbar = not eigene or (aenderbar and all(f is not None for f in funde))
        gewaehlt = [
            Stelle(
                *((None, None) if s is None else (tuple(map(float, t)) for t in s)),
                fund=f,
                auswahl=a,
            )
            for s, f, a in zip(stellen, funde, auswahlen_von(zeile.quelle), strict=True)
        ]
        alt, quelle = self.konfiguration, zeile.quelle

        def rahmen(lastfall: int, waehlt: bool) -> Rahmen:
            return replace(
                self._bearbeitungsrahmen(alt, zeile, unterart, quelle),
                lastfall=lastfall,
                laengsachse=laengsachse,
                flaechen=(
                    ()
                    if wahl.art == "geschuetzt"
                    else tuple(self._flaechentext(s) for s in gewaehlt)
                ),
                flaechen_aenderbar=flaechen_aenderbar,
                waehlt=waehlt,
            )

        dialog = MarkierDialog(
            "lager" if wahl.art == "feder" else wahl.art,
            zeile.name,
            fund,
            self,
            self._einheiten,
            anzahl=anzahl,
            vorbelegung=vor,
            nach_cad=self._system.richtung_zurueck,
            unterart=unterart,
            rahmen=rahmen(zeile.lastfall or 1, False),
        )

        def setze() -> Gezeigt:
            self.konfiguration, gezeigt = self._bearbeitet(
                alt, zeilen, zeile, wahl, eigene, platz, plan, vor, dialog
            )
            return gezeigt

        def wechsle(neue: list[Stelle]) -> None:
            """Die Zeile bekommt die Flächen, die alten Zonen fallen weg, und aus dem Offset
            entstehen neue."""
            nonlocal zeilen, zeile, eigene, plan, vor, laengsachse, gewaehlt
            stand = dialog.stand()
            vor = replace(
                stand,
                drehungen=self._drehungen_nach(stand.drehungen, gewaehlt, neue),
                offset_aenderbar=all(s.fund is not None for s in neue),
            )
            erste, *weitere = (s.auswahl for s in neue)
            mit_neuen = replace(
                zeile,
                quelle=replace(zeile.quelle, auswahl=erste, weitere_auswahlen=tuple(weitere)),
            )
            alte_zonen = {id(z) for z in eigene}
            zeilen = [mit_neuen if z is zeile else z for z in zeilen if id(z) not in alte_zonen]
            zeile, eigene, gewaehlt = mit_neuen, [], neue
            plan = self._bereichsplan_zu(neue)
            laengsachse = plan.laengsachse()
            dialog.baue_neu(
                dialog.name(),
                self._gemeinsamer_fund(neue, plan),
                len(neue),
                vor,
                rahmen(dialog.lastfall(), True),
            )

        auswahl = OffeneAuswahl(
            "lager" if zeile.art == "feder" else zeile.art,
            gewaehlt,
            lambda neue: self._pruefe_stellen(zeile.art, unterart, neue),
            eine=unterart == "torsion",
            wechsle=wechsle,
        )
        angenommen = self._frage_mit_bild(dialog, setze, auswahl)
        if not angenommen:
            self._markieren_abgebrochen()
            return
        try:
            ergebnis, _gezeigt = self._bearbeitet(
                alt, zeilen, zeile, wahl, eigene, platz, plan, vor, dialog
            )
        except ValueError as fehler:
            self._markieren_abgebrochen()
            QtWidgets.QMessageBox.warning(self, uebersetze("Bearbeiten"), str(fehler))
            return
        name = dialog.name()
        self.konfiguration = ergebnis
        self._veraltet = True
        self._aenderung()
        self._definitionen_neu_zeigen()
        self.statusBar().showMessage(
            f"'{name}' {uebersetze('geändert')}. {uebersetze(UEBERNEHMEN_RECHNET)}", 8000
        )
        self._protokolliere(f"Bearbeitet: {wahl.art} '{name}'.")

    def _bearbeitungsrahmen(self, konfiguration, zeile, unterart: str, gespeichert) -> Rahmen:
        """Was der Dialog zu den Flächen dieser Zeile wissen muss.

        `konfiguration` ist die vor dem Bearbeiten, `gespeichert` die Last darin; ihr Lastfall
        zählt nicht zu den übrigen.
        """
        auswahlen = auswahlen_von(zeile.quelle)
        druckkraft = None
        if unterart == "druck":
            # Eine Datei kann Flächen enthalten, auf denen sich der Druck aufhebt. Das meldet der
            # Aufbau; hier fehlt dann nur die Gesamtkraft, sonst ließe sich der Druck nicht ändern.
            with contextlib.suppress(ValueError):
                druckkraft = self._druckkraft_je_MPa(auswahlen)
        uebrige = tuple(k for k in konfiguration.kraefte if k is not gespeichert)
        return Rahmen(
            lastfaelle=max(replace(konfiguration, kraefte=uebrige).lastfaelle, default=0),
            nur_bohrungen=zeile.ist_bohrungslager,
            gleitachse=gleitachse(auswahlen),
            druckkraft_N_je_MPa=druckkraft,
            **(self._massenbezug(auswahlen) if unterart == "punktmasse" else {}),
        )

    def _bearbeitet(self, alt, zeilen, zeile, wahl, eigene, platz, plan, vor, dialog):
        """Die Konfiguration nach dem Bearbeiten, so wie der Dialog gerade steht.

        Vorschau und Übernahme laufen hier durch. Die Zeilen selbst bleiben, wie sie sind.

        Returns:
            Die neue Konfiguration und was davon im Bild drehbar ist.
        """
        name = dialog.name() or "?"  # leer nur während des Tippens
        neu = {id(zeile): replace(zeile, name=name)}
        unterart = lasten_modul.unterart_von(zeile)
        werte: dict = {}
        if unterart == "punktmasse":
            werte["masse_g"], werte["angriffspunkt_mm"] = dialog.punktmasse()
            werte["verbindet_starr"] = dialog.verbindet_starr()
        elif wahl.art == "kraft":
            werte["lastfall"] = dialog.lastfall()
            werte["gegenanteil"] = dialog.gegenanteil()
        if zeile.ist_kraft:
            werte["quelle"] = replace(zeile.quelle, **dialog.zusatzfelder())
        if unterart == "kraft":
            werte["kraft_N"] = dialog.betrag_N() * np.asarray(dialog.richtung(), float)
            if vor.werte:  # die Kraft trägt zusätzlich ein Moment
                werte["moment_Nmm"] = dialog.moment_Nmm()
        elif unterart == "druck":
            werte["druck_MPa"] = dialog.druck_MPa()
        elif unterart == "moment":
            werte["moment_Nmm"] = dialog.moment_Nmm()
        elif unterart == "torsion":
            werte["torsion_Nmm"] = dialog.torsion_Nmm()
        elif unterart == "feder":
            werte["steifigkeit_N_mm"] = dialog.steifigkeit_N_mm()
        elif unterart == "lager":
            werte["richtungen"] = dialog.richtungen()
        neu[id(zeile)] = replace(neu[id(zeile)], **werte)

        def umbenannt(bisher: str) -> str:
            return name + bisher[len(wahl.name) :]

        zusatz: list = []
        offset, seite = vor.offset_mm, vor.seite
        if vor.offset_aenderbar:
            neuer_offset, neue_seite = dialog.offset_mm(), dialog.seite()
            weiter = dialog.verlaengerung()
            geaendert = (
                not math.isclose(neuer_offset, offset, abs_tol=1e-9)
                or (
                    all(isinstance(f, Ebenenfund) for f in plan.funde)
                    and not plan.gemeinsame
                    and neue_seite != seite
                )
                or weiter != vor.verlaengerung
            )

            def baue(alte_zone, i: int):
                """Die Zone an Stelle `i` neu; eine gedrehte behält ihre Drehung."""
                if alte_zone.quelle.auswahl.art == "vertiefung":
                    return angepasst(alte_zone.quelle.auswahl, neuer_offset, weiter)
                auswahl = zone_aus_fund(
                    self._system, plan.funde[i], neuer_offset, neue_seite, weiter
                )
                grad = alte_zone.drehung_grad
                if grad is None or lasten_modul.drehung_von(auswahl) is None:
                    return auswahl
                return lasten_modul.mit_drehung(auswahl, grad)

            if wahl.art == "geschuetzt":
                if geaendert:
                    auswahl = baue(zeile, 0)
                    neu[id(zeile)] = replace(
                        neu[id(zeile)],
                        quelle=GeschuetztAngabe(name, auswahl),
                        offset_mm=lasten_modul.offset_von(auswahl),
                        drehung_grad=lasten_modul.drehung_von(auswahl),
                    )
            elif not eigene and neuer_offset > 0.0:
                neue = plan.zonen(neuer_offset, neue_seite, weiter)
                for i, auswahl in neue:
                    zname = neuer_zonenname(name, i, len(neue))
                    zusatz.append(
                        lasten_modul.Zeile(
                            art="geschuetzt",
                            name=zname,
                            beschreibung="",
                            quelle=GeschuetztAngabe(zname, auswahl),
                        )
                    )
            elif eigene and neuer_offset <= 0.0:
                for z in eigene:
                    neu[id(z)] = None
            elif eigene and geaendert:
                for z in eigene:
                    auswahl = baue(z, platz[id(z)])
                    neu[id(z)] = replace(
                        z,
                        name=umbenannt(z.name),
                        quelle=GeschuetztAngabe(umbenannt(z.name), auswahl),
                        offset_mm=lasten_modul.offset_von(auswahl),
                        drehung_grad=lasten_modul.drehung_von(auswahl),
                    )
        if wahl.art != "geschuetzt":
            for z in eigene:
                if id(z) not in neu:
                    neu[id(z)] = replace(z, name=umbenannt(z.name))

        gezeigt = Gezeigt(kraft=name if unterart == "kraft" else None)
        for i, z in enumerate(eigene or zusatz):
            fertig = neu.get(id(z), z)
            if fertig is None:
                continue
            grad = dialog.drehung_grad(i)
            if grad is not None and lasten_modul.drehung_von(fertig.quelle.auswahl) is not None:
                fertig.drehung_grad = grad
            gezeigt.zonen.append((i, fertig.name))

        neue_zeilen = [neu.get(id(z), z) for z in zeilen]
        neue_zeilen = [z for z in neue_zeilen if z is not None] + zusatz
        return lasten_modul.uebernimm(alt, neue_zeilen), gezeigt

    def _vorgemerktes_uebernehmen(self) -> None:
        """Neue Markierungen in die Konfiguration im Fenster; geschrieben wird dadurch nichts."""
        if self._neue:
            self.konfiguration = self.aktuelle_konfiguration()
            self._neue.clear()
            self._lage_menue_auffrischen()

    def _schwerkraft_festlegen(self) -> None:
        """Knopf „Schwerkraft“: das Eigengewicht, ohne Klick ins Bild."""
        from voxwerk.ui.qt.lastdetails import SchwerkraftDialog

        lastfaelle = self._lastfaelle_fuer_allgemeine()
        if lastfaelle is None or self.konfiguration is None:
            return
        dialog = SchwerkraftDialog(
            self.konfiguration.schwerkraft, lastfaelle, self, einschalten=True
        )
        self._allgemeine_uebernehmen(dialog, lasten_modul.mit_schwerkraft, "Schwerkraft")

    def _fliehkraft_festlegen(self) -> None:
        """Knopf „Fliehkraft“: Drehzahl und Drehachse; die Achse wird im Bild angeklickt."""
        if self._dialog_am_bild() is not None:
            return
        self._beende_markierung()
        if self._messmodus is not None:
            self._setze_messmodus(self._messmodus)
        lastfaelle = self._lastfaelle_fuer_allgemeine()
        if lastfaelle is None or self.konfiguration is None:
            return
        dialog = FliehkraftDialog(
            self.konfiguration.fliehkraft,
            lastfaelle,
            self,
            self._einheiten,
            einschalten=True,
            achsen=lasten_modul.bohrungsachsen(self.konfiguration),
            bei_aenderung=self._zeige_drehachse,
            lege_hin=lambda: lege_neben_bild(dialog, self),
        )
        ansicht = self._ansichtswahl.currentIndex()
        self._ansichtswahl.setCurrentIndex(max(0, self._ansichtswahl.findData("Entwurfsraum")))
        self._achsdialog = dialog
        self._zeige_zeiger()
        try:
            angenommen = dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
        finally:
            self._achsdialog = None
            self._ohne_hervorhebung()
            self._zeige_drehachse()
            self._zeige_zeiger()
        if angenommen:
            self._allgemeine_setzen(dialog.ergebnis(), lasten_modul.mit_fliehkraft, "Fliehkraft")
        else:
            self._ansichtswahl.setCurrentIndex(ansicht)

    def _beschleunigung_festlegen(self, name: str | None = None) -> None:
        """Knopf „Beschleunigung“: eine neue, oder mit `name` eine vorhandene ändern."""
        from voxwerk.ui.qt.lastdetails import BeschleunigungDialog

        if self.konfiguration is None:
            self.statusBar().showMessage(uebersetze("Es ist kein Bauteil geladen."), 4000)
            return
        self._vorgemerktes_uebernehmen()
        k = self.konfiguration
        alt = next((b for b in k.beschleunigungen if b.name == name), None)
        uebrige = replace(k, beschleunigungen=tuple(b for b in k.beschleunigungen if b is not alt))
        dialog = BeschleunigungDialog(
            alt,
            max(uebrige.lastfaelle, default=0),
            self,
            vorschlag=self._freier_name("beschleunigung"),
        )
        self._allgemeine_uebernehmen(
            dialog,
            lambda konf, neu: lasten_modul.mit_beschleunigung(
                konf, None if alt is None else alt.name, neu
            ),
            "Beschleunigung",
        )

    def _frequenzbereich_festlegen(self, name: str | None = None) -> None:
        """Knopf „Frequenzbereich“: ein neuer, oder mit `name` einen vorhandenen ändern."""
        from voxwerk.ui.qt.lastdetails import FrequenzbereichDialog

        if self.konfiguration is None:
            self.statusBar().showMessage(uebersetze("Es ist kein Bauteil geladen."), 4000)
            return
        self._vorgemerktes_uebernehmen()
        alt = next((b for b in self.konfiguration.frequenzbereiche if b.name == name), None)
        dialog = FrequenzbereichDialog(alt, self, self._freier_name("frequenzbereich"))
        self._allgemeine_uebernehmen(
            dialog,
            lambda konf, neu: lasten_modul.mit_frequenzbereich(
                konf, None if alt is None else alt.name, neu
            ),
            "Frequenzbereich",
        )

    def _lastfaelle_fuer_allgemeine(self) -> tuple[int, ...] | None:
        """Die Lastfälle, zu denen eine allgemeine Einwirkung gehören kann; `None` nach Meldung.

        Schwerkraft und Fliehkraft gelten in einem Lastfall mit einer direkten Einwirkung, so
        verlangt es auch die Datei (`config/lesen.py`).
        """
        if self.konfiguration is None:
            self.statusBar().showMessage(uebersetze("Es ist kein Bauteil geladen."), 4000)
            return None
        self._vorgemerktes_uebernehmen()
        lastfaelle = self.konfiguration.lastfaelle
        if not lastfaelle and self.konfiguration.kraefte:
            return (1,)  # nur Punktmassen: Die Einwirkung legt den ersten Lastfall an
        if not lastfaelle:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Allgemeine Einwirkungen"),
                uebersetze(
                    "Eine allgemeine Einwirkung wirkt zusammen mit einer direkten. Lege zuerst "
                    "eine Kraft, einen Druck, ein Moment, eine Torsion oder eine Punktmasse fest."
                ),
            )
            return None
        return lastfaelle

    def _allgemeine_uebernehmen(self, dialog, setze, titel: str) -> None:
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self._allgemeine_setzen(dialog.ergebnis(), setze, titel)

    def _allgemeine_setzen(self, angabe, setze, titel: str) -> None:
        """Eine allgemeine Einwirkung in die Konfiguration; `None` schaltet sie aus."""
        try:
            self.konfiguration = setze(self.konfiguration, angabe)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze(titel), uebersetze(str(fehler)))
            return
        self._veraltet = True
        self._aenderung()
        self._definitionen_neu_zeigen()
        zustand = uebersetze("ist aus" if angabe is None else "ist festgelegt")
        self.statusBar().showMessage(
            f"{uebersetze(titel)} {zustand}. {uebersetze(UEBERNEHMEN_RECHNET)}", 8000
        )

    def _lasten_bearbeiten(self) -> None:
        """Die Liste aller Lager und Kräfte; aus einer Zeile heraus auch deren Fenster.

        Nach dem Fenster geht die Liste wieder auf. Ohne Bauteil im Bild gibt es nur die Liste.
        """
        while (wunsch := self._lastenliste()) is not None and self._system is not None:
            self._bearbeite_aus_liste(*wunsch)

    def _lastenliste(self) -> tuple[str, str] | None:
        """Die Liste einmal öffnen; zurück kommt die Zeile, die bearbeitet werden soll.

        **Vorgemerktes kommt zuerst in die Konfiguration.** Sonst zeigte
        die Liste nicht, was gerade angeklickt wurde, und ein Löschen
        darin hätte die Markierung nicht erreicht. Geschrieben wird
        dadurch nichts -- die Datei entsteht erst beim Generieren.
        """
        if self.konfiguration is None:
            return None
        self._vorgemerktes_uebernehmen()

        dialog = LastenDialog(
            self.konfiguration, self, self._einheiten, bearbeitbar=self._system is not None
        )
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return None
        vorher = (len(self.konfiguration.lager), len(self.konfiguration.kraefte))
        self.konfiguration = dialog.konfiguration
        nachher = (len(self.konfiguration.lager), len(self.konfiguration.kraefte))

        # Die Aufgabe steht noch mit den alten Lasten da; das Bild nicht mehr.
        self._veraltet = True
        self._definitionen_neu_zeigen()
        self.statusBar().showMessage(
            f"{uebersetze('Lager und Kräfte')}: "
            f"{lagerzahl(nachher[0])}, {nachher[1]} {uebersetze('Kräfte')} "
            f"({vorher[0]} / {vorher[1]} {uebersetze('vorher')}). "
            f"{uebersetze(UEBERNEHMEN_RECHNET)}",
            8000,
        )
        self._protokolliere(f"Lager und Kräfte geändert: {nachher[0]} Lager, {nachher[1]} Kräfte.")
        return dialog.wunsch

    def _flaechenfund(self, ort):
        """Was unter dem Klick liegt: Zylinder, Kegel (Senkung), Ebene -- oder nichts.

        **Erst der Zylinder.** Eine Bohrungswand ist auch eine Fläche,
        aber keine ebene; die Reihenfolge entscheidet also, was ein Loch
        wird und was eine Kiste. Scheitert beides, ist es keine der
        beiden Formen (eine Verrundung etwa), und dann bleibt es bei der
        Ebene durch den Treffer -- so wie vor dieser Erweiterung.
        """
        netz = self._flaeche_unter_klick(ort)
        wissen = self._flaechenwissen(netz[0], netz[1])
        # Zuletzt das Flächenstück: bei STEP jede andere CAD-Fläche (gewölbt), bei STL nichts.
        # Die Kiste einer fast quadratischen Fläche liegt nach den CAD-Achsen (Discord, 13.12.2026).
        bezug = None if self._system is None else self._system.richtung_hin(np.eye(3))
        for suche in (finde_zylinder, finde_kegel, finde_ebene, finde_flaechenstueck):
            zusatz = {"bezugsachsen": bezug} if suche is finde_ebene else {}
            try:
                return suche(*netz, wissen=wissen, **zusatz)
            except ValueError:
                continue
        return None

    def _flaechenwissen(self, punkte, dreiecke):
        """Nachbarschaft und Flächenmarken des gezeigten Netzes.

        **Einmal je Bauteil, nicht je Klick.** Beides hängt nur am Netz.
        Gemessen am Testteil (329.968 Dreiecke): Der Vorrat kostet
        420 ms, eine Flächensuche danach 70 ms statt 488 ms. Der Nutzer
        hatte das Markieren als "hoprig" gemeldet.
        """
        from voxwerk.ui.flaechen import sammle_flaechenwissen

        kennung = (id(punkte), len(dreiecke))
        if getattr(self, "_wissen_fuer", None) != kennung:
            # **Aus dem CAD, wenn es sie gibt.** Bei STEP kennt der CAD-Kern
            # (OCP) die Flächen; dann ist nichts zu rechnen und nichts zu raten.
            quelle = self.aufbau if self.aufbau is not None else self.vorschau
            self._wissen = sammle_flaechenwissen(
                punkte,
                dreiecke,
                flaechennummer=getattr(quelle.geometrie, "flaechennummer", None),
                flaechenart=getattr(quelle.geometrie, "flaechenart", None),
            )
            self._wissen_fuer = kennung
        return self._wissen

    def _flaeche_unter_klick(self, ort):
        """Netz und Dreieck unter dem Treffer -- im Druckkoordinatensystem.

        **Gesucht wird im gezeigten Bauteilnetz, nicht im Datensatz des
        Pickers.** Der Picker trifft irgendeinen Akteur der Szene -- auch
        einen Lagerpunkt oder einen Wuerfel der geschuetzten Zonen --, und
        seine Zellennummer gilt nur dort. Das Bauteil liegt uns ohnehin
        vor; das naechstliegende Dreieck ist eindeutig.

        Verglichen wird der **echte Abstand zur Flaeche**. Mit dem
        Abstand zur Dreiecksmitte war es am Probezylinder um 3,3 mm
        daneben: Lange Manteldreiecke haben ihre Mitte weit vom
        getroffenen Punkt entfernt, und das naechste Mittel kann zu
        einer ganz anderen Flaeche gehoeren.
        """
        # **Aus Aufbau oder Vorschau.** Angeklickt wird gerade dann, wenn
        # es noch keine Aufgabe gibt -- das Lager entsteht ja erst durch
        # den Klick.
        punkte, dreiecke = self._gedrehtes_netz()
        return punkte, dreiecke, self._dreieck_zu(punkte, dreiecke, ort)

    def _dreieck_zu(self, punkte, dreiecke, ort) -> int:
        """Das getroffene Dreieck -- vom Picker, wenn es stimmt.

        **Erst nachsehen, dann glauben.** Der Picker liefert eine
        Zellennummer umsonst, aber sie gilt in *seinem* Datensatz; das
        kann ein Lagerpunkt oder ein Würfel einer geschützten Zone sein.
        Geprüft wird deshalb, ob der getroffene Punkt wirklich auf
        diesem Dreieck des Bauteilnetzes liegt -- eine Rechnung über ein
        einziges Dreieck. Passt sie nicht, wird gesucht wie bisher.

        Gemessen am Testteil (329.968 Dreiecke): Die Suche kostet
        194 ms, die Prüfung nichts. Das ist der größte Posten, der nach
        dem Vorrat noch übrig war.
        """
        from voxwerk.ui.flaechen import abstand_zu_dreieck

        nummer = getattr(self, "_letzte_zelle", -1)
        if 0 <= nummer < len(dreiecke):
            ecken = punkte[dreiecke[nummer]]
            if abstand_zu_dreieck(ecken, np.asarray(ort, dtype=np.float64)) <= PICKERTOLERANZ_MM:
                return int(nummer)
        return naechstes_dreieck(punkte, dreiecke, ort)

    def _gedrehtes_netz(self):
        """Das Bauteilnetz in Druckkoordinaten, einmal gedreht.

        **Einmal je Bauteil, nicht je Klick.** `netz_hin` legt jedesmal
        neue Felder an; damit traf der Vorrat an Nachbarschaft und
        Flächenmarken nie zu und wurde bei jedem Klick neu gerechnet.
        """
        quelle = self.aufbau if self.aufbau is not None else self.vorschau
        if getattr(self, "_netz_fuer", None) is not quelle:
            gedreht = quelle.system.netz_hin(quelle.geometrie.netz)
            self._gedreht = (
                np.asarray(gedreht.vertices, dtype=np.float64),
                np.asarray(gedreht.faces, dtype=np.int64),
            )
            self._netz_fuer = quelle
        return self._gedreht

    def _picke(self, aktoren: tuple[str, ...] = ("bauteil",)):
        """Die getroffene Stelle, ihre Normale und die Zellennummer.

        Die Zellennummer gilt nur im Datensatz, den der Picker getroffen
        hat -- das kann auch ein Lagerpunkt sein. Ob sie zum Bauteilnetz
        passt, prüft `_flaeche_unter_klick` nach.
        """
        from vtkmodules.vtkRenderingCore import vtkCellPicker

        x, y = self.ansicht.interactor.GetRenderWindow().GetInteractor().GetEventPosition()
        picker = vtkCellPicker()
        picker.SetTolerance(0.0005)

        # **Nur das Bauteil.** Sonst trifft der Picker, was oben liegt --
        # die Konturkanten (Linien, ohne Normalen), einen Lagerpunkt
        # oder einen Kraftpfeil. Beim ersten Markierversuch mit Kanten
        # warf das dreimal einen TypeError aus dem Klickempfänger:
        # "Normals cannot be computed for PolyData containing only
        # vertex cells and/or line cells" (24.10.2026).
        #
        # Nebenbei wird die Zellennummer dadurch verlässlich: Sie zählt
        # jetzt im Bauteilnetz, nicht in irgendeinem Datensatz.
        bauteil = next((self.ansicht.actors[n] for n in aktoren if n in self.ansicht.actors), None)
        if bauteil is None:
            return None
        picker.InitializePickList()
        picker.AddPickList(bauteil)
        picker.SetPickFromList(True)

        if not picker.Pick(float(x), float(y), 0.0, self.ansicht.renderer):
            return None
        zelle = picker.GetCellId()
        netz = picker.GetDataSet()
        if zelle < 0 or netz is None:
            return None
        # **Die Normale rechnen wir selbst.** Vorher wurde das ganze
        # Netz durch `extract_surface().compute_normals()` geschickt --
        # gemessen 22,6 ms am groben Testteil, und zwar bei **jeder**
        # Mausbewegung. Aus einem Dreieck sind es 0,036 ms.
        self._letzte_zelle = int(zelle)
        return picker.GetPickPosition(), self._normale_von(int(zelle))

    def _normale_von(self, zelle: int):
        """Die Flaechennormale eines Dreiecks des Bauteilnetzes."""
        punkte, dreiecke = self._gedrehtes_netz()
        if not 0 <= zelle < len(dreiecke):
            return (0.0, 0.0, 1.0)
        ecken = punkte[dreiecke[zelle]]
        normale = np.cross(ecken[1] - ecken[0], ecken[2] - ecken[0])
        laenge = float(np.linalg.norm(normale))
        return (0.0, 0.0, 1.0) if laenge < 1e-12 else tuple(normale / laenge)

    def _frage_nach_namen(self, was: str, vorschlag: str) -> str | None:
        """Ein Name gehoert dazu -- er steht spaeter in der Datei."""
        name, ok = QtWidgets.QInputDialog.getText(
            self, was, f"Name für diese {was}:", text=vorschlag
        )
        if not ok or not name.strip():
            return None
        return name.strip()

    @_mit_beschriftung
    def _ansicht_gewaehlt(self, name: str) -> None:
        """Zwischen Entwurfsraum und Ergebnis umschalten."""
        if self.aufbau is None:
            return
        self._farbskala.hide()
        self._schwinger.halte()
        self._schwingungsbild = None
        self._verformungswahl.setVisible(name == ANSICHT_VERFORMUNG)
        self._bruchkarte.setVisible(name == ANSICHT_BRUCHGEFAHR)
        self._resonanztafel.setVisible(name == ANSICHT_RESONANZ)
        self._knicktafel.setVisible(name == ANSICHT_KNICKEN)
        if name == ANSICHT_VERFORMUNG and self._verformungsfeld is not None:
            self._zeichne_verformung()
        elif name == ANSICHT_BRUCHGEFAHR and self._bruchgefahr is not None:
            self._zeichne_bruchgefahr()
            QtCore.QTimer.singleShot(0, self, self._blicke_auf_bruchstelle)
            return
        elif name == ANSICHT_RESONANZ and self._schwingungsfeld is not None:
            self._zeichne_schwingung(self._schwingungsfeld, self._resonanztafel)
        elif name == ANSICHT_KNICKEN and self._knickfeld is not None:
            self._zeichne_schwingung(self._knickfeld, self._knicktafel)
        elif name == ANSICHT_SPANNUNG_ORIGINAL and self._original_nur_allein() is not None:
            # Das Original ohne Lauf (Knopf oder Zwischenspeicher), mit der Skala des gezeigten
            # Laufs, wenn es einen gibt.
            try:
                self.gezeigt = zeichne_original_netz(
                    self.ansicht,
                    self.aufbau,
                    self._original_nur_allein(),
                    weiteres=self._optimiert_netzfeld(),
                )
            except ValueError as fehler:
                QtWidgets.QMessageBox.warning(self, uebersetze("Spannung"), str(fehler))
                return
            skala = self.gezeigt.get("skala_max", 0.0)
            self._setze_farbskala(skala, "Tetraedernetz", self.gezeigt.get("spitze", skala))
        elif name in (ANSICHT_SPANNUNG_ORIGINAL, ANSICHT_SPANNUNG_OPTIMIERT) and (
            self._spannungsdatei is not None
        ):
            original = name == ANSICHT_SPANNUNG_ORIGINAL
            try:
                self.gezeigt = zeichne_spannung(
                    self.ansicht,
                    self.aufbau,
                    self._spannungsdatei,
                    "original" if original else "optimiert",
                    self._ergebnisnetz,
                    netzdatei=self._spannungsdatei.parent / SPANNUNG_NETZ_NPZ,
                    ergaenzung=self._original_ergaenzung(),
                )
            except ValueError as fehler:
                QtWidgets.QMessageBox.warning(self, uebersetze("Spannung"), str(fehler))
                return
            # Die Quelle der Werte steht in der Skala: Tetraedernetz (Nachweis) oder Voxelmodell.
            quelle = "Tetraedernetz" if self.gezeigt.get("netz") else "Voxelmodell"
            skala = self.gezeigt.get("skala_max", 0.0)
            self._setze_farbskala(skala, quelle, self.gezeigt.get("spitze", skala))
        elif name == "Ergebnis" and self._ergebnisnetz is not None:
            self.gezeigt = zeichne_ergebnis(
                self.ansicht, self.aufbau, self._ergebnisnetz, self._umrisse()
            )
        else:
            self.gezeigt = zeichne(
                self.ansicht,
                self.aufbau,
                self._umrisse(),
                bettflaechen=self.aktuelle_konfiguration().bettflaechen,
                gewaehlt=self._gewaehlte_lage(),
                zonenfarben=self._zonenfarben(),
                darstellung=self._darstellung,
            )
        QtCore.QTimer.singleShot(0, self._kamera_einpassen)

    # ----------------------------------------------------------------- #
    # Spannung am Original (Knopf, ohne Lauf)
    # ----------------------------------------------------------------- #

    def _original_schluessel(self) -> str | None:
        """Der Zwischenspeicher-Schlüssel der Aufgabe, die gerade im Fenster steht, oder `None`."""
        if self.aufbau is None or self.konfiguration is None:
            return None
        return original_schluessel(self.konfiguration, self.aufbau)

    def _lauf_netzspannung(self):
        """Die Netzspannung des gezeigten Laufs (`spannung_netz.npz`) oder `None`."""
        if self._spannungsdatei is None:
            return None
        try:
            return lies_netzspannung(Path(self._spannungsdatei).parent / SPANNUNG_NETZ_NPZ)
        except (OSError, ValueError):
            return None

    def _optimiert_netzfeld(self):
        """Das Netzfeld des optimierten Teils im gezeigten Lauf (für die gemeinsame Skala)."""
        netz = self._lauf_netzspannung()
        return netz.feld("optimiert") if netz is not None and netz.hat("optimiert") else None

    def _original_ergaenzung(self) -> dict | None:
        """Das eigens gerechnete Original für die gemeinsame Skala (Audit B16), sonst `None`."""
        allein = self._original_nur_allein()
        return None if allein is None else {"original": allein}

    def _original_nur_allein(self):
        """Das Original ohne Lauf (Knopf oder Zwischenspeicher), wenn der gezeigte Lauf keines hat.

        Hat der Lauf die Netzrechnung des Originals selbst, zeichnet `zeichne_spannung` sie; hier
        geht es nur um den Fall davor oder daneben. `None`: nichts da, das gilt.
        """
        netz = self._lauf_netzspannung()
        if netz is not None and netz.hat("original"):
            return None
        schluessel = self._original_schluessel()
        if schluessel is None:
            return None
        if self._original_alleine is not None and self._original_alleine[0] == schluessel:
            return self._original_alleine[1]
        return netzspeicher.lade_original(schluessel)

    def _original_vorhanden(self) -> bool:
        netz = self._lauf_netzspannung()
        if netz is not None and netz.hat("original"):
            return True
        return self._original_nur_allein() is not None

    def _aktualisiere_original_ansicht(self) -> None:
        """Die Ansicht „Spannung Original“ gibt es nur, wenn die Netzrechnung dazu vorliegt."""
        vorhanden = self._ansichtswahl.findData(ANSICHT_SPANNUNG_ORIGINAL)
        gibt_es = self._original_vorhanden()
        if gibt_es and vorhanden < 0:
            uebersetzter_eintrag(
                self._ansichtswahl, ANSICHT_SPANNUNG_ORIGINAL, ANSICHT_SPANNUNG_ORIGINAL
            )
        elif not gibt_es and vorhanden >= 0:
            self._ansichtswahl.removeItem(vorhanden)

    def _original_jetzt_rechnen(self) -> None:
        """Knopf: das Original am Netz rechnen lassen, vor oder nach der Optimierung.

        Fragt vorher nach, weil es Minuten dauert. Liegt das Feld schon im Zwischenspeicher, gibt es
        nichts zu rechnen und nichts zu fragen: Die Ansicht erscheint sofort.
        """
        if self.konfiguration is None or self.pfad is None or self.aufbau is None:
            return
        if self._laufwerk is not None and self._laufwerk.isRunning():
            return
        if self._original_werk is not None and self._original_werk.isRunning():
            return
        self._aktualisiere_original_ansicht()
        if self._original_vorhanden():
            self._zeige_original_ansicht()
            return
        from voxwerk.ui.entwurf import was_fehlt

        offen = was_fehlt(self.aktuelle_konfiguration())
        if offen:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Spannung am Original"),
                uebersetze("Die Aufgabe ist noch nicht vollständig:")
                + "\n\n- "
                + "\n- ".join(uebersetze(satz) for satz in offen),
            )
            return
        if self._veraltet:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Spannung am Original"),
                uebersetze(
                    "Die Voxelisierung ist nicht auf dem Stand des Dialogs. "
                    "Erst 'Übernehmen' drücken."
                ),
            )
            return
        antwort = QtWidgets.QMessageBox.question(
            self,
            uebersetze("Spannung am Original"),
            uebersetze(
                "Wollen Sie die Spannung am Original-Teil berechnen lassen? Das Teil wird voll "
                "gefüllt mit den eingestellten Lagern und Lasten am Tetraedernetz gerechnet, ohne "
                "Optimierung. Das dauert etwa so lange wie der Nachweis am optimierten Teil, bei "
                "größeren Teilen mehrere Minuten."
            ),
        )
        if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        datei = self.pfad.parent / ".oberflaeche.yaml"
        schreibe_konfiguration(datei, self.aktuelle_konfiguration())
        self._protokoll.clear()
        self._balken.setVisible(True)
        self._balken.setRange(0, 0)
        self._setze_bedienbar(False)
        self._original_werk = OriginalWerk(datei)
        self._original_werk.meldung.connect(self._protokolliere)
        self._original_werk.fertig.connect(self._original_fertig)
        self._original_werk.gescheitert.connect(self._original_gescheitert)
        self._original_werk.start()
        self.statusBar().showMessage(uebersetze("Die Spannung am Original wird gerechnet ..."))

    def _original_fertig(self, feld: dict) -> None:
        """Die Rechnung ist durch: Ansicht anbieten und zeigen."""
        self._balken.setVisible(False)
        self._setze_bedienbar(True)
        schluessel = self._original_schluessel()
        if schluessel is not None:
            self._original_alleine = (schluessel, feld)
        self._aktualisiere_original_ansicht()
        if self._original_vorhanden():
            self._zeige_original_ansicht()
        self.statusBar().showMessage(uebersetze("Die Spannung am Original ist gerechnet."), 6000)

    def _zeige_original_ansicht(self) -> None:
        """Auf „Spannung Original“ umschalten und genau einmal zeichnen."""
        if self._ansichtswahl.currentData() == ANSICHT_SPANNUNG_ORIGINAL:
            self._ansicht_gewaehlt(ANSICHT_SPANNUNG_ORIGINAL)  # schon gewählt: kein Signal
        else:
            self._ansichtswahl.setCurrentIndex(  # zeichnet über das Signal
                self._ansichtswahl.findData(ANSICHT_SPANNUNG_ORIGINAL)
            )

    def _original_gescheitert(self, grund: str) -> None:
        self._balken.setVisible(False)
        self._setze_bedienbar(True)
        self.statusBar().showMessage(
            uebersetze("Die Spannung am Original ließ sich nicht rechnen.")
        )
        QtWidgets.QMessageBox.warning(self, uebersetze("Spannung am Original"), uebersetze(grund))

    def _zeige_pruefansicht(self) -> None:
        if self.aufbau is None:
            return
        bericht = pruefansicht(self.aufbau.aufgabe, warnungen=self.aufbau.warnungen)
        self._zeige_seite("Prüfansicht", als_html(bericht))

    def _markierungen(self, k):
        """Die angeklickten Lager, Kräfte, Bettflaechen und Zonen dazunehmen.

        **Dazu, nicht statt.** Was in der Datei steht, bleibt stehen -- ein
        Klick ergaenzt die Aufgabe, er wirft nichts weg. Wer etwas loeschen
        will, tut das in der Datei; das still zu tun waere die
        unangenehmste Art, Arbeit zu verlieren.
        """
        from voxwerk.config.lesen import (
            ALLE_LASTFAELLE,
            FederAngabe,
            GeschuetztAngabe,
            KraftAngabe,
            LagerAngabe,
        )

        federn = list(k.federn)
        lager = list(k.lager)
        kraefte = list(k.kraefte)
        bettflaechen = list(k.bettflaechen)
        geschuetzt = list(k.geschuetzt)

        for eintrag in self._neue:
            art = eintrag[0]
            if art == "bettflaeche":
                bettflaechen.append(eintrag[1])
            elif art == "lager":
                auswahlen = _als_liste(eintrag[2])
                lager.append(
                    LagerAngabe(
                        name=eintrag[1],
                        auswahl=auswahlen[0],
                        richtungen=tuple(eintrag[3] or ("x", "y", "z")),
                        weitere_auswahlen=tuple(auswahlen[1:]),
                    )
                )
            elif art == "feder":
                auswahlen = _als_liste(eintrag[2])
                federn.append(
                    FederAngabe(
                        name=eintrag[1],
                        auswahl=auswahlen[0],
                        steifigkeit_N_mm=np.asarray(eintrag[3], dtype=float),
                        weitere_auswahlen=tuple(auswahlen[1:]),
                    )
                )
            elif art in ("druck", "moment", "torsion"):
                # Druck, Moment und Torsion sind Arten der Last wie die Kraft: dieselbe Vereinigung
                # der Stellen. Eine Torsion lässt `_lege_an` nur auf genau einer Bohrung zu.
                auswahlen = _als_liste(eintrag[2])
                kraefte.append(
                    KraftAngabe(
                        name=eintrag[1],
                        lastfall=eintrag[4],
                        auswahl=auswahlen[0],
                        kraft_N=np.zeros(3),
                        moment_Nmm=(
                            np.asarray(eintrag[3], dtype=float) if art == "moment" else np.zeros(3)
                        ),
                        druck_MPa=float(eintrag[3]) if art == "druck" else None,
                        torsion_Nmm=float(eintrag[3]) if art == "torsion" else None,
                        gegenanteil=eintrag[5],
                        weitere_auswahlen=tuple(auswahlen[1:]),
                        **eintrag[6],
                    )
                )
            elif art == "punktmasse":
                auswahlen = _als_liste(eintrag[2])
                masse_g, schwerpunkt, starr = eintrag[3]
                kraefte.append(
                    KraftAngabe(
                        name=eintrag[1],
                        lastfall=ALLE_LASTFAELLE,
                        auswahl=auswahlen[0],
                        kraft_N=np.zeros(3),
                        moment_Nmm=np.zeros(3),
                        angriffspunkt_mm=np.asarray(schwerpunkt, dtype=float),
                        masse_g=float(masse_g),
                        verbindet_starr=starr,
                        weitere_auswahlen=tuple(auswahlen[1:]),
                        **eintrag[4],
                    )
                )
            elif art == "geschuetzt":
                geschuetzt.append(GeschuetztAngabe(name=eintrag[1], auswahl=eintrag[2]))
            elif art == "kraft":
                _, name, angabe, last, lastfall, gegenanteil, zusatz = eintrag
                # **Die Richtung kommt aus dem Dialog.** Vorher wurde sie
                # aus der Flaechennormalen gebildet -- eine Zylinderauswahl
                # hat keine, und der Ablauf stuerzte mit `KeyError:
                # 'normale'` ab, sobald jemand eine Kraft auf eine Bohrung
                # legte (24.10.2026, vom Nutzer gesehen).
                betrag, richtung = last
                richtung = np.asarray(richtung, dtype=float)
                # Mehrere Stellen (Modus "Kraft auf mehrere Stellen"): eine Liste von Auswahlen
                auswahlen = list(angabe) if isinstance(angabe, list | tuple) else [angabe]
                kraefte.append(
                    KraftAngabe(
                        name=name,
                        lastfall=lastfall,
                        auswahl=auswahlen[0],
                        kraft_N=richtung * float(betrag),
                        moment_Nmm=np.zeros(3),
                        gegenanteil=gegenanteil,
                        weitere_auswahlen=tuple(auswahlen[1:]),
                        **zusatz,
                    )
                )
        return (
            tuple(lager),
            tuple(kraefte),
            tuple(bettflaechen),
            tuple(geschuetzt),
            tuple(federn),
        )

    def _vorschau_rechnen(self) -> None:
        """Wie `_generieren`, aber ohne den unabhaengigen Nachweis.

        Der Nachweis am Tetraedernetz kostet am Bauteil aus `examples`
        bei 3 mm 442 von 827 Sekunden -- mehr als die Haelfte des
        ganzen Ablaufs. Wer eine Topologie ansehen will, braucht ihn
        nicht; wer ein Bauteil abnimmt, sehr wohl. Das Urteil sagt
        danach ausdruecklich, dass er nicht angefordert war.
        """
        self._generieren(kein_nachweis=True)

    def _generieren(self, kein_nachweis: bool = False) -> None:
        """Speichert die Einstellungen und faehrt den Lauf.

        **Erst schreiben, dann rechnen.** Das Konzept sagt: "Die GUI
        schreibt und liest nur die Konfigurationsdatei." Gerechnet wird
        danach ueber genau den Weg, den auch `voxwerk rechne`
        geht -- es gibt nur einen Ablauf, nicht einen zweiten, der ihm
        aehnelt.
        """
        if self.konfiguration is None or self.pfad is None:
            return
        if self._laufwerk is not None and self._laufwerk.isRunning():
            return
        if self._original_werk is not None and self._original_werk.isRunning():
            return

        # **Ein Entwurf ohne Lager und Kraft ist nicht zu rechnen.** Der
        # Leser lehnt ihn ab; hier steht, was zu tun ist, statt einer
        # Abbruchspur.
        from voxwerk.ui.entwurf import was_fehlt

        offen = was_fehlt(self.aktuelle_konfiguration())
        if offen:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Generieren"),
                uebersetze("Die Aufgabe ist noch nicht vollständig:")
                + "\n\n- "
                + "\n- ".join(uebersetze(satz) for satz in offen),
            )
            return
        if self._veraltet:
            antwort = QtWidgets.QMessageBox.question(
                self,
                "Generieren",
                "Die Voxelisierung ist nicht auf dem Stand des Dialogs. Erst 'Übernehmen' drücken?",
            )
            if antwort == QtWidgets.QMessageBox.StandardButton.Yes:
                return

        iterationen, _nachrechnung, nachweis = self._opt_extras()
        if self._leicht():
            from voxwerk.leichtsuche import pruefe_suche

            try:
                pruefe_suche(self.aktuelle_konfiguration(), kein_nachweis or not nachweis)
            except ValueError as fehler:
                QtWidgets.QMessageBox.information(
                    self, uebersetze("So leicht wie möglich"), uebersetze(str(fehler))
                )
                return
        elif not self._frage_nach_analyse():
            return

        # **Im Projekt:** Die Einstellungen werden vor dem Lauf gespeichert (der Lauf kopiert sie
        # ohnehin), der Lauf bekommt einen eigenen Ordner neben der Projektdatei.
        if self._projektdatei is not None:
            if self._geaendert and not self._speichere_projekt(self._projektdatei):
                return
            ziel = pdatei.naechster_lauf(self._projektdatei)
        else:
            ziel = self.pfad.parent / ordnernamen.ergebnis()
            if self._leicht():
                ziel = ziel / ordnernamen.runde(1)
        # **Nicht stillschweigend ueberschreiben.** Der Ablauf bricht
        # sonst ab; hier wird gefragt, weil ein Nutzer am Fenster den
        # vorigen Lauf meist wirklich ersetzen will -- aber eben
        # wissentlich.
        ueberschreiben = False
        if self._projektdatei is None and any((ziel / name).is_file() for name in SPUREN):
            antwort = QtWidgets.QMessageBox.question(
                self,
                uebersetze("Generieren"),
                vorlage(
                    "Im Ordner '{ordner}' liegt schon ein Lauf. Soll er überschrieben werden?",
                    ordner=ordnernamen.ergebnis(),
                ),
            )
            if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            ueberschreiben = True

        gerechnete_datei = self.pfad.parent / ".oberflaeche.yaml"
        konfiguration = self.aktuelle_konfiguration()
        # Nur für diesen Lauf; das Projekt behält die Grenzen des Nutzers.
        konfiguration = replace(
            konfiguration,
            ziel=konfiguration.ziel.mit_strenge(self._strenge, hat_kraftgrenzen(konfiguration)),
        )
        schreibe_konfiguration(gerechnete_datei, konfiguration)

        self._protokoll.clear()
        self._balken.setVisible(True)
        self._balken.setRange(0, 0)  # unbestimmt, bis die erste Iteration da ist
        self._setze_bedienbar(False)

        self._letzter_lauf = {
            "datei": gerechnete_datei,
            "ziel": ziel,
            "suche": self._leicht(),
            "iterationen": iterationen,
            "kein_nachweis": kein_nachweis or not nachweis,
            "kein_original": not self._original_an.isChecked(),
            "resonanzen": self._resonanzen_verlangt()[0],
            "resonanz_bis_Hz": self._resonanzen_verlangt()[1],
            "knicken": self._knicken_an.isChecked(),
            "ueberschreiben": ueberschreiben,
            # Nur gesetzt aus der Rückfrage nach einem Lauf, dessen Festigkeit nicht hielt.
            "warmstart_aus": self._warmstart_aus,
        }
        # Was dieser Lauf überschreibt, gibt es gleich nicht mehr.
        self._lose_laeufe = [
            o
            for o in self._lose_laeufe
            if o != ziel and not (self._leicht() and o.parent == ziel.parent)
        ]
        self._starte_laufwerk(speicher_ignorieren=False)

    def _zeige_analyse(self) -> None:
        """Öffnet die Schnellanalyse (Dialog mit Sicherheitsfaktor und Diagramm).

        Gerechnet wird über `analyse/ablauf.py`, den Weg von `voxwerk analysiere`; das Fenster
        schreibt dafür wie beim Generieren die Konfiguration und liest sie dort wieder.
        """
        if self.konfiguration is None or self.pfad is None:
            return
        if self._laufwerk is not None and self._laufwerk.isRunning():
            return
        from voxwerk.ui.entwurf import was_fehlt

        offen = was_fehlt(self.aktuelle_konfiguration())
        if offen:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Schnellanalyse"),
                uebersetze("Die Aufgabe ist noch nicht vollständig:")
                + "\n\n- "
                + "\n- ".join(uebersetze(satz) for satz in offen),
            )
            return
        datei = self.pfad.parent / ".oberflaeche.yaml"
        schreibe_konfiguration(datei, self.aktuelle_konfiguration())
        schluessel = analyse_schluessel(self.aktuelle_konfiguration())
        dialog = AnalyseDialog(
            datei,
            self,
            werkstoff_faktor=self.aktuelle_konfiguration().material.sicherheitsfaktor,
            laenge=self._einheiten.einheit("laenge"),
        )
        dialog.ergebnis_geaendert.connect(lambda e: self._merke_analyse(schluessel, e))
        dialog.exec()

    def _merke_analyse(self, schluessel: str, ergebnis) -> None:
        """Merkt sich die letzte Schnellanalyse und den Schlüssel der Aufgabe, zu der sie gehört.

        `None` heißt: Die Analyse gilt nicht mehr (Audit B31).
        """
        self._analyse = None if ergebnis is None else (schluessel, ergebnis)

    def _frage_nach_analyse(self) -> bool:
        """Fragt vor dem Generieren nach, wenn das Ziel jenseits der Schnellanalyse liegt.

        Nur mit einer Analyse **zur aktuellen Aufgabe** (Schlüssel) und einem Ziel in Prozent; bei
        Gramm oder Kilogramm entfällt die Frage. Rückgabe: ob der Lauf weitergehen soll.
        """
        if self._analyse is None:
            return True
        schluessel, ergebnis = self._analyse
        k = self.aktuelle_konfiguration()
        if k.ziel.einheit != "prozent" or analyse_schluessel(k) != schluessel:
            return True
        text = ziel_warnung(ergebnis.haltegrenze, float(k.ziel.wert), ergebnis.sicherheit)
        if text is None:
            return True
        antwort = QtWidgets.QMessageBox.question(
            self, uebersetze("Generieren"), text + uebersetze("\n\nTrotzdem generieren?")
        )
        return antwort == QtWidgets.QMessageBox.StandardButton.Yes

    def _starte_laufwerk(self, *, speicher_ignorieren: bool) -> None:
        """Startet den Lauf mit den Angaben des letzten Starts."""
        angaben = dict(self._letzter_lauf or {})
        datei, ziel = angaben.pop("datei"), angaben.pop("ziel")
        angaben["speicher_ignorieren"] = speicher_ignorieren
        if angaben.pop("suche", False):
            suchwerk = Suchwerk(datei, self._ordner_der_runden(Path(ziel)), **angaben)
            suchwerk.runde.connect(self._runde_beginnt)
            suchwerk.gefunden.connect(self._suche_fertig)
            self._laufwerk = suchwerk
            self._knopf_suche_beenden.setEnabled(True)
            self._knopf_suche_beenden.show()
        else:
            self._laufwerk = Laufwerk(datei, ziel, **angaben)
            self._laufwerk.voll_reicht_nicht.connect(self._volles_teil_haelt_nicht)
            self._laufwerk.abgelehnt.connect(self._lauf_abgelehnt)
        self._laufwerk.meldung.connect(self._protokolliere)
        self._laufwerk.fortschritt.connect(self._zeige_fortschritt)
        self._laufwerk.fertig.connect(self._lauf_fertig)
        self._laufwerk.gescheitert.connect(self._lauf_gescheitert)
        self._laufwerk.start()
        self.statusBar().showMessage("Der Lauf rechnet ...")

    def _ordner_der_runden(self, erste: Path) -> Callable[[int], Path]:
        """Der Ordner jeder Runde: im Projekt je ein Lauf, sonst `runde_N` nebeneinander."""
        projekt = self._projektdatei

        def ordner_fuer(nummer: int) -> Path:
            if nummer == 1:
                return erste
            if projekt is not None:
                return pdatei.naechster_lauf(projekt)
            return erste.with_name(ordnernamen.runde(nummer))

        return ordner_fuer

    def _runde_beginnt(self, nummer: int) -> None:
        from voxwerk.optimize.leichtsuche import RUNDEN_MAX

        self._balken.setRange(0, 0)  # unbestimmt, bis die erste Iteration dieser Runde da ist
        self.statusBar().showMessage(
            vorlage(
                "So leicht wie möglich: Runde {n} von höchstens {max} rechnet ...",
                n=nummer,
                max=RUNDEN_MAX,
            )
        )

    def _suche_beenden(self) -> None:
        if isinstance(self._laufwerk, Suchwerk):
            self._laufwerk.beende()
            self._knopf_suche_beenden.setEnabled(False)
            self.statusBar().showMessage(uebersetze("Die Suche wird beendet ..."))

    def _suche_fertig(self, ergebnis) -> None:
        """Die Runden ins Projekt übernehmen, das leichteste haltbare Ergebnis zeigen, berichten."""
        werk = self._laufwerk
        self._balken.setVisible(False)
        self._knopf_suche_beenden.hide()
        self._setze_bedienbar(True)
        ordner = [o for o in werk.ordner if o.is_dir()] if isinstance(werk, Suchwerk) else []
        bestes = ergebnis.bestes
        for befund in ergebnis.befunde:
            if befund.ordner is None or not befund.ordner.is_dir():
                continue
            muster = (
                "So leicht wie möglich: {n} %, Ergebnis"
                if befund is bestes
                else "Suche: {n} %, hält"
                if befund.haelt
                else "Suche: {n} %, hält nicht"
            )
            try:
                pdatei.benenne_lauf(befund.ordner, vorlage(muster, n=befund.reduktion))
            except (OSError, ValueError) as fehler:
                self._protokolliere(f"Der Lauf ließ sich nicht benennen: {fehler}")
        self._uebernimm_in_projekt(ordner)
        text = (
            self._zeige_volles_teil(ergebnis.text)
            if ergebnis.voll_reicht_nicht
            else "\n\n".join(uebersetze(satz) for satz in ergebnis.text.split("\n"))
        )
        self._protokoll.appendPlainText(text)
        gezeigt = bestes
        if bestes is not None:
            self._reduktion.setValue(bestes.reduktion)
            self.statusBar().showMessage(uebersetze("Das leichteste Ergebnis wird gezeigt."))
        else:
            # Zum Nachsehen, wo es hakt; der Text sagt, dass es nicht hält.
            gezeigt = next((b for b in reversed(ergebnis.befunde) if b.ordner is not None), None)
            self.statusBar().showMessage(uebersetze("Kein Ergebnis hält alle Grenzen ein."))
        if gezeigt is not None and gezeigt.ordner is not None:
            self._zeige_ergebnis(gezeigt.ordner)
            self._zeige_bericht(gezeigt.ordner / "bericht.html")
        QtWidgets.QMessageBox.information(self, uebersetze("So leicht wie möglich"), text)

    def _protokolliere(self, zeile: str) -> None:
        self._protokoll.appendPlainText(uebersetze(zeile.rstrip()))

    def _zeige_fortschritt(self, gefahren: int, geplant: int) -> None:
        if self._balken.maximum() == 0:
            self._balken.setRange(0, geplant)
        self._balken.setValue(gefahren)

    def _lauf_fertig(self, code: int, ziel: str) -> None:
        """Der Lauf ist durch -- was das Bauteil angeht, sagt das Urteil.

        **Hier stand bis zum 24.10.2026 pauschal "Fertig".** Auch wenn
        der CAD-Boolean gescheitert war, die Festigkeitspruefung nicht
        lief oder das Lager das gedruckte Teil nicht erreicht. Der
        Bericht sagte es, die Statuszeile nicht -- und gelesen wird die
        Statuszeile.
        """
        self._balken.setVisible(False)
        self._setze_bedienbar(True)
        self.statusBar().showMessage(f"{_urteilssatz(code)} Ergebnisse in '{ziel}'.")
        self._uebernimm_in_projekt([Path(ziel)])
        self._zeige_ergebnis(Path(ziel))
        # **Der Bericht wird immer gezeigt**, auch bei 2 und 3: Dann
        # steht dort, was zu tun ist. Nur ein Programmfehler (`code` 1,
        # ueber `_lauf_gescheitert`) kommt hier gar nicht an.
        self._zeige_bericht(Path(ziel) / "bericht.html")
        self._frage_nach_empfehlung(Path(ziel))

    def _uebernimm_in_projekt(self, ordner: Sequence[Path]) -> None:
        """Fertige Läufe in die Projektdatei übernehmen, jeden mit den Werten, mit denen er
        gerechnet hat: So bleibt er nachvollziehbar, auch wenn sich Projekt oder Bibliotheken
        später ändern."""
        vorhanden = [o for o in ordner if o.is_dir()]
        if self._projektdatei is None:
            self._lose_laeufe = [o for o in self._lose_laeufe if o not in vorhanden] + vorhanden
            return
        if not vorhanden:
            return
        try:
            for lauf in vorhanden:
                pdatei.schreibe_laufwerte(lauf, self._projektdatei)
        except (OSError, ValueError) as fehler:
            self._protokolliere(f"Die Werte ließen sich nicht in den Lauf kopieren: {fehler}")
        try:
            pdatei.uebernimm_laeufe(self._projektdatei)
        except (OSError, ValueError) as fehler:
            self._protokolliere(
                f"Der Lauf ließ sich nicht in die Projektdatei übernehmen: {fehler}. "
                "Er bleibt im Arbeitsordner und kommt beim nächsten Speichern hinein."
            )

    def _frage_nach_empfehlung(self, ziel: Path) -> None:
        """Hält die Festigkeit oder die Verformungsgrenze nicht: fragen, ob weitergerechnet wird.

        Hält beides nicht, geht es um die Festigkeit (sie braucht mehr Material); die strengere
        Verformungsgrenze gilt beim Weiterrechnen trotzdem.

        Nutzerentscheidung 18.12.2026, ersetzt die automatische Nachrechnung. Die Empfehlung
        steht im `status.json` des Laufs; „Weiter“ übernimmt die Reduktion in den Schieber und
        startet einen Lauf ab dem Optimiererstand dieses Laufs.
        """
        if not self._nachrechnung_an.isChecked():
            return
        from voxwerk.optimize.nachrechnung import lies_empfehlung, lies_verformungsempfehlung
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog, Massen

        try:
            empfehlung = lies_empfehlung(ziel)
            verformung = lies_verformungsempfehlung(ziel)
        except (OSError, ValueError, KeyError) as fehler:
            self._protokolliere(f"Die Empfehlung des Laufs ließ sich nicht lesen: {fehler}")
            return
        if empfehlung is None and verformung is None:
            return
        massen = None
        if self.aufbau is not None:
            aufgabe = self.aufbau.aufgabe
            massen = Massen(
                aufgabe.entwurfsraum_masse_t(),
                aufgabe.geschuetzte_masse_t(),
                self._masseneinheit.currentText(),
            )
        dialog = EmpfehlungDialog(empfehlung or verformung, self, massen)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted.value:
            return
        self._reduktion.setValue(dialog.reduktion())
        self._warmstart_aus = Path(ziel) if dialog.ab_letztem_ergebnis() else None
        self._strenge = None if verformung is None else verformung.strenge
        try:
            self._generieren()
        finally:
            self._warmstart_aus = None
            self._strenge = None

    def _zeige_ergebnis(self, ziel: Path) -> None:
        """Zeigt das Ergebnis eines Laufs (frisch gerechnet oder aus der Liste der Laeufe)."""
        netz = Path(ziel) / "ergebnis.stl"
        if netz.is_file():
            # **Das Ergebnis zeigen, nicht nur ablegen.** Wer einen Lauf
            # abwartet, will als Erstes sehen, was dabei herausgekommen ist.
            self._ergebnisnetz = netz
            roh = Path(ziel) / ERGEBNIS_OPTIMIERT_STL
            self._ergebnisnetz_optimiert = roh if roh.is_file() else None
            self._export_anbieten()
            if self._ansichtswahl.findData("Ergebnis") < 0:
                uebersetzter_eintrag(self._ansichtswahl, "Ergebnis", "Ergebnis")
            spannung = Path(ziel) / SPANNUNGSBILD_NPZ
            self._spannungsdatei = spannung if spannung.is_file() else None
            vorhanden = self._ansichtswahl.findData(ANSICHT_SPANNUNG_OPTIMIERT)
            if self._spannungsdatei is not None and vorhanden < 0:
                uebersetzter_eintrag(
                    self._ansichtswahl, ANSICHT_SPANNUNG_OPTIMIERT, ANSICHT_SPANNUNG_OPTIMIERT
                )
            elif self._spannungsdatei is None and vorhanden >= 0:
                self._ansichtswahl.removeItem(vorhanden)
            self._lade_bruchgefahr(Path(ziel))
            self._lade_verformung(Path(ziel))
            self._lade_schwingungen(Path(ziel))
            # „Spannung Original“ gibt es nur mit der Netzrechnung des Originals (Lauf oder Knopf)
            self._aktualisiere_original_ansicht()
            # Ohne Signal umstellen und einmal zeichnen: `setCurrentIndex` zeichnete sonst schon,
            # und der Aufruf danach ein zweites Mal (Audit B25, gemessen: 2 -> 1).
            with QtCore.QSignalBlocker(self._ansichtswahl):
                self._ansichtswahl.setCurrentIndex(self._ansichtswahl.findData("Ergebnis"))
            self._ansicht_gewaehlt("Ergebnis")

    # ----------------------------------------------------------------- #
    # Laeufe und Archiv
    # ----------------------------------------------------------------- #

    def _laeufe_zeigen(self) -> None:
        """Die Liste der Laeufe des Projekts."""
        if self._projektdatei is None:
            return
        while True:
            dialog = LaufDialog(pdatei.lies_laeufe(self._projektdatei), self)
            dialog.ergebnis_oeffnen.connect(self._zeige_ergebnis)
            dialog.bericht_oeffnen.connect(
                lambda ordner: self._zeige_bericht(ordner / "bericht.html")
            )
            dialog.step_exportieren.connect(self._step_exportieren_aus)
            dialog.exec()
            if dialog.umbenannt:
                self._laufnamen_sichern()
            geloescht = dialog.zu_loeschen
            if geloescht is None:
                return
            # Gelöscht wird hier, nicht im Dialog; danach öffnet er sich mit der neuen Liste.
            try:
                pdatei.loesche_lauf(self._projektdatei, int(geloescht.name[5:]))
            except (OSError, ValueError) as fehler:
                QtWidgets.QMessageBox.critical(self, uebersetze("Lauf löschen"), str(fehler))
                return
            gezeigt = [self._ergebnisnetz, self._spannungsdatei]
            if any(p is not None and geloescht in Path(p).parents for p in gezeigt):
                self._ergebnis_vergessen()  # das Ergebnis dieses Laufs steht nicht mehr da
                self._zeige_modell()
            self.statusBar().showMessage(f"{uebersetze('Gelöscht')}: {geloescht.name}", 6000)

    def _laufnamen_sichern(self) -> None:
        """Neue Namen in die Projektdatei übernehmen und in der Übersicht zeigen."""
        self._arbeitsoberflaeche.laeufe_neu_zeigen()
        try:
            pdatei.uebernimm_laeufe(self._projektdatei)
        except (OSError, ValueError) as fehler:
            self._protokolliere(
                f"Der Name ließ sich nicht in die Projektdatei übernehmen: {fehler}. "
                "Er kommt beim nächsten Speichern hinein."
            )

    def _archiv_exportieren(self) -> None:
        """Projekt (und auf Wunsch die Ergebnisse) in ein ZIP zum Weitergeben packen."""
        if self._projektdatei is None:
            return
        if self._geaendert and not self._speichere_projekt(self._projektdatei):
            return
        name, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            uebersetze("Projekt als Archiv exportieren"),
            str(self._projektdatei.with_suffix(".zip")),
            "ZIP (*.zip)",
        )
        if not name:
            return
        mit = False
        if pdatei.lies_laeufe(self._projektdatei):
            mit = (
                QtWidgets.QMessageBox.question(
                    self,
                    uebersetze("Projekt als Archiv exportieren"),
                    uebersetze("Die Ergebnisse der Läufe mit ins Archiv packen?"),
                )
                == QtWidgets.QMessageBox.StandardButton.Yes
            )
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            ziel = pdatei.packe_archiv(self._projektdatei, Path(name), mit_ergebnissen=mit)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Archiv"), str(fehler))
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(f"{uebersetze('Archiv geschrieben')}: {ziel}", 8000)

    def _zeige_volles_teil(self, text: str) -> str:
        """Schaltet auf „Spannung Original“, wenn die Prüfung des vollen Teils sie abgelegt hat, und
        gibt den übersetzten Text für die Meldung zurück."""
        saetze = text.split("\n")
        self._aktualisiere_original_ansicht()
        if self._original_vorhanden():
            self._zeige_original_ansicht()
            saetze.append("Die Ansicht „Spannung Original“ zeigt, wo die Spannung hoch ist.")
        return "\n\n".join(uebersetze(satz) for satz in saetze)

    def _volles_teil_haelt_nicht(self, text: str) -> None:
        """Vor der Optimierung: fragen, ob trotzdem gerechnet wird. Der Rechenfaden wartet."""
        werk = self._laufwerk
        weiter = False
        try:
            weiter = self._frage_volles_teil(self._zeige_volles_teil(text))
        finally:
            if werk is not None:
                werk.antworte(weiter)  # sonst wartete der Faden für immer

    def _frage_volles_teil(self, text: str) -> bool:
        box = QtWidgets.QMessageBox(
            QtWidgets.QMessageBox.Icon.Warning, uebersetze("Lauf"), text, parent=self
        )
        nein = box.addButton(
            uebersetze("Nicht rechnen"), QtWidgets.QMessageBox.ButtonRole.RejectRole
        )
        knopf = box.addButton(
            uebersetze("Trotzdem rechnen"), QtWidgets.QMessageBox.ButtonRole.AcceptRole
        )
        box.setDefaultButton(nein)
        box.setEscapeButton(nein)
        box.exec()
        return box.clickedButton() is knopf

    def _lauf_abgelehnt(self) -> None:
        self._balken.setVisible(False)
        self._setze_bedienbar(True)
        self.statusBar().showMessage(uebersetze("Es wurde nicht gerechnet."))

    def _lauf_gescheitert(self, meldung: str) -> None:
        self._balken.setVisible(False)
        self._knopf_suche_beenden.hide()
        self._setze_bedienbar(True)
        self.statusBar().showMessage("Der Lauf ist gescheitert.")
        self._protokolliere(f"FEHLER: {meldung}")
        # Lehnt der Speicherbegrenzer den Lauf ab, darf der Nutzer ihn trotzdem wollen (wie
        # `--speicher-ignorieren` auf der Kommandozeile), aber erst nach einer Frage, die das
        # Auslagern auf die Festplatte nennt.
        if meldung.startswith("ValueError: Speicher:") and self._letzter_lauf is not None:
            if self._frage_trotzdem_rechnen(meldung):
                self._protokolliere(
                    "Neustart trotz zu wenig Speicher (Windows lagert auf die Festplatte aus)."
                )
                self._letzter_lauf["ueberschreiben"] = True
                self._balken.setVisible(True)
                self._balken.setRange(0, 0)
                self._setze_bedienbar(False)
                self._starte_laufwerk(speicher_ignorieren=True)
            return
        QtWidgets.QMessageBox.critical(self, uebersetze("Lauf"), uebersetze(meldung))

    def _text_trotzdem_rechnen(self, meldung: str) -> str:
        """Die Meldung des Begrenzers und, was „Trotzdem rechnen" bedeutet."""
        return (
            meldung
            + "\n\n"
            + uebersetze(
                "Trotzdem rechnen: Windows lagert dann auf die Festplatte aus; der Lauf kann "
                "sehr langsam werden oder abbrechen."
            )
        )

    def _frage_trotzdem_rechnen(self, meldung: str) -> bool:
        """Zeigt die Speichermeldung mit dem Knopf „Trotzdem rechnen"; `True`, wenn gewählt."""
        box = QtWidgets.QMessageBox(
            QtWidgets.QMessageBox.Icon.Critical,
            "Lauf",
            self._text_trotzdem_rechnen(meldung),
            parent=self,
        )
        box.addButton("OK", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        knopf = box.addButton(
            uebersetze("Trotzdem rechnen"), QtWidgets.QMessageBox.ButtonRole.ActionRole
        )
        box.exec()
        return box.clickedButton() is knopf

    def _export_anbieten(self) -> None:
        """Den Menueeintrag an- oder abschalten, je nach Ergebnis.

        Steht in einer eigenen Methode, weil `_ergebnisnetz` an zwei
        Stellen gesetzt wird: am Ende eines Laufs und beim naechsten
        "Uebernehmen", das es wieder wegnimmt. Ein altes Ergebnis zum
        Export anzubieten hiesse, ein Bauteil auszugeben, das zu den
        Zahlen daneben nicht gehoert.
        """
        self._exportieren.setEnabled(self._ergebnisnetz is not None)
        self._step_anbieten()
        self._neu_fertig_anbieten()

    def _neu_fertig_anbieten(self) -> None:
        """Neu fertigstellen geht mit einem gezeigten Lauf im Projekt (während eines Laufs sperrt
        `_setze_bedienbar` den Knopf)."""
        self._knopf_neu_fertig.setEnabled(
            self._ergebnisnetz is not None and self._projektdatei is not None
        )

    def _mit_grenze_des_laufs(self, konfiguration, quelle: Path):
        """Die strengere Verformungsgrenze, mit der `quelle` gerechnet hat, dazunehmen.

        Sie steht nur im Lauf, nicht im Projekt; ohne sie gälte der Lauf als andere Aufgabe. Ist
        sein übriges Ziel anders als das im Fenster, bleibt es bei der Ablehnung mit Meldung.
        """
        try:
            ziel = lies_konfiguration(quelle / "konfiguration.yaml").ziel
        except (OSError, ValueError):
            return konfiguration
        if ziel.mit_strenge(None, False) != konfiguration.ziel:
            return konfiguration
        return replace(konfiguration, ziel=ziel)

    def _neu_fertigstellen(self) -> None:
        """Den gezeigten Lauf mit der eingestellten Rundung neu fertigstellen (ohne Optimierung).

        Derselbe Weg wie Generieren (`rechne_projekt`), mit `fertigstellen_aus`: Er legt einen
        neuen Lauf an, der alte bleibt zum Vergleich stehen.
        """
        if self._ergebnisnetz is None or self._projektdatei is None or self.pfad is None:
            return
        if self._laufwerk is not None and self._laufwerk.isRunning():
            return
        quelle = Path(self._ergebnisnetz).parent
        if not any((quelle / name).is_file() for name in ("entwurf.npz", "checkpoint.npz")):
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Neu fertigstellen"),
                uebersetze(
                    "Dieser Lauf trägt keinen gespeicherten Entwurf (Läufe von vor dem "
                    "28.11.2026). Er lässt sich nur neu rechnen."
                ),
            )
            return
        if self._geaendert and not self._speichere_projekt(self._projektdatei):
            return
        ziel = pdatei.naechster_lauf(self._projektdatei)
        gerechnete_datei = self.pfad.parent / ".oberflaeche.yaml"
        schreibe_konfiguration(
            gerechnete_datei, self._mit_grenze_des_laufs(self.aktuelle_konfiguration(), quelle)
        )
        self._protokoll.clear()
        self._balken.setVisible(True)
        self._balken.setRange(0, 0)
        self._setze_bedienbar(False)
        _iterationen, _nachrechnung, nachweis = self._opt_extras()
        self._letzter_lauf = {
            "datei": gerechnete_datei,
            "ziel": ziel,
            "iterationen": None,
            "kein_nachweis": not nachweis,
            "kein_original": not self._original_an.isChecked(),
            "resonanzen": self._resonanzen_verlangt()[0],
            "resonanz_bis_Hz": self._resonanzen_verlangt()[1],
            "knicken": self._knicken_an.isChecked(),
            "ueberschreiben": False,
            "fertigstellen_aus": quelle,
        }
        self._starte_laufwerk(speicher_ignorieren=False)

    def _ergebnis_exportieren(self) -> None:
        """Das Ergebnisnetz dorthin legen, wo der Nutzer es braucht."""
        if self._ergebnisnetz is None:
            return
        vorschlag = self._exportname()
        name, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, uebersetze("Ergebnis exportieren"), str(vorschlag), "STL (*.stl)"
        )
        # **Ein leerer Name heisst "abgebrochen".** Nicht "schreib
        # irgendwohin" und auch nicht "nimm den Vorschlag".
        if not name:
            return
        try:
            shutil.copyfile(self._ergebnisnetz, name)
        except OSError as fehler:
            # Die Meldung bleibt deutsch (Projektregel) und sagt, was das
            # Betriebssystem gesagt hat -- "Export fehlgeschlagen" allein
            # hilft niemandem weiter.
            QtWidgets.QMessageBox.critical(
                self,
                uebersetze("Exportieren"),
                f"Das Ergebnis ließ sich nicht nach '{name}' schreiben: {fehler}",
            )
            return
        self.statusBar().showMessage(f"{uebersetze('Ergebnis geschrieben')}: {name}", 8000)
        self._protokolliere(f"Ergebnis exportiert: {name}")

    def _step_export_moeglich(self) -> bool:
        """Der STEP-Export braucht das Netz vor dem CAD und die Exportangaben."""
        if self._ergebnisnetz is None or self._ergebnisnetz_optimiert is None:
            return False
        return (Path(self._ergebnisnetz).parent / EXPORT_INFO_JSON).is_file()

    def _ergebnis_als_step_exportieren(self) -> None:
        """Das gezeigte Ergebnis als STEP schreiben: exakte Zonen und exakte Außenflächen."""
        if not self._step_export_moeglich() or self._ergebnisnetz is None:
            return
        self._step_exportieren_aus(Path(self._ergebnisnetz).parent)

    def _step_exportieren_aus(self, ordner: Path) -> None:
        """Schreibt das Ergebnis eines Laufordners als STEP."""
        if not (
            (ordner / ERGEBNIS_OPTIMIERT_STL).is_file() and (ordner / EXPORT_INFO_JSON).is_file()
        ):
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Ergebnis als STEP exportieren"),
                uebersetze("Dieser Lauf hat keine Daten für den STEP-Export."),
            )
            return
        if self._stepwerk is not None and self._stepwerk.isRunning():
            return
        vorschlag = self._exportname().with_suffix(".step")
        name, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            uebersetze("Ergebnis als STEP exportieren"),
            str(vorschlag),
            "STEP (*.step *.stp)",
        )
        if not name:
            return
        # **Die Auflösung vor dem Export festlegen.** Weniger Dreiecke machen den
        # Export schneller und die Datei kleiner (gemessen: 90 % weniger Dreiecke bei
        # 0,036 mm Abweichung); 0 heißt volle Auflösung.
        aufloesung, ok = QtWidgets.QInputDialog.getDouble(
            self,
            uebersetze("Auflösung des STEP-Exports"),
            uebersetze(
                "Größte Abweichung der Netzvereinfachung in mm (0 = volle Auflösung, "
                "langsamer und größere Datei):"
            ),
            AUFLOESUNG_STANDARD_MM,
            0.0,
            5.0,
            3,
        )
        if not ok:
            return
        self._starte_stepwerk(ordner, Path(name), aufloesung, self._step_fertig)

    def _starte_stepwerk(self, ordner: Path, ziel: Path, aufloesung: float, bei_fertig) -> None:
        """Schreibt das STEP im Hintergrund; zugleich läuft höchstens ein Export."""
        werk = StepWerk(ordner, ziel, aufloesung, self)
        werk.meldung.connect(self._protokolliere)
        werk.fertig.connect(bei_fertig)
        werk.gescheitert.connect(self._step_gescheitert)
        self._stepwerk = werk
        self._step_laeuft = True
        self._step_anbieten()
        self.statusBar().showMessage(uebersetze("STEP-Export läuft ..."))
        werk.start()

    def _step_anbieten(self) -> None:
        """Den STEP-Export und die Knöpfe „Öffnen in“, je nach Ergebnis und laufendem Export."""
        step = self._step_export_moeglich() and not self._step_laeuft
        self._step_exportieren.setEnabled(step)
        for programm, knopf in zip(self._programme, self._programmknoepfe, strict=True):
            knopf.setEnabled(step if programm.format == "STEP" else self._ergebnisnetz is not None)

    # ------------------------------------------------------------------ #
    # Öffnen in: das Ergebnis direkt an Slicer oder CAD (Nutzer, 14.12.2026)
    # ------------------------------------------------------------------ #

    def _baue_programmknoepfe(self) -> None:
        """Je eingetragenem Programm ein Knopf links von „Programm hinzufügen“."""
        from voxwerk.ui.qt.leiste import SYMBOLKANTE, symbol

        reihe = self._leiste.reihen["ÖFFNEN IN"]
        for knopf in self._programmknoepfe:
            reihe.removeWidget(knopf)
            knopf.hide()
            knopf.deleteLater()
        self._programmknoepfe = []
        for nummer, programm in enumerate(self._programme):
            knopf = QtWidgets.QToolButton()
            knopf.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            logo = programmlogo(programm.pfad, SYMBOLKANTE, self.devicePixelRatioF())
            knopf.setIcon(symbol("export", SYMBOLKANTE) if logo.isNull() else logo)
            knopf.setIconSize(QtCore.QSize(SYMBOLKANTE, SYMBOLKANTE))
            knopf.setText(programm.name.replace("&", "&&"))
            knopf.setToolTip(
                vorlage(
                    "Öffnet das gezeigte Ergebnis als {format} in {name}. Rechtsklick: ändern "
                    "oder entfernen.",
                    format=programm.format,
                    name=programm.name,
                )
            )
            knopf.setAutoRaise(True)
            knopf.clicked.connect(functools.partial(self._oeffne_in, programm))
            knopf.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.ActionsContextMenu)
            aendern = QtGui.QAction(uebersetze("Programm ändern ..."), knopf)
            aendern.triggered.connect(functools.partial(self._programm_aendern, nummer))
            entfernen = QtGui.QAction(uebersetze("Programm entfernen"), knopf)
            entfernen.triggered.connect(functools.partial(self._programm_entfernen, nummer))
            knopf.addActions([aendern, entfernen])
            reihe.insertWidget(nummer, knopf)
            self._programmknoepfe.append(knopf)
        self._step_anbieten()

    def _setze_programme(self, programme: list) -> None:
        self._programme = programme
        self._einstellungen.setValue(
            programme_modul.SCHLUESSEL, programme_modul.zu_ablage(programme)
        )
        self._baue_programmknoepfe()

    def _programm_hinzufuegen(self) -> None:
        self._programm_aendern(None)

    def _programm_aendern(self, nummer: int | None, *_gedrueckt) -> None:
        """Der Dialog zum Eintragen (`None`) oder Ändern eines Programms."""
        dialog = ProgrammDialog(None if nummer is None else self._programme[nummer], self)
        while dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            try:
                neu = programme_modul.mit_programm(self._programme, dialog.programm(), nummer)
            except ValueError as fehler:
                QtWidgets.QMessageBox.warning(self, dialog.windowTitle(), uebersetze(str(fehler)))
                continue
            self._setze_programme(neu)
            return

    def _programm_entfernen(self, nummer: int, *_gedrueckt) -> None:
        self._setze_programme([p for i, p in enumerate(self._programme) if i != nummer])

    def _oeffne_in(self, programm, *_gedrueckt) -> None:
        """Legt das gezeigte Ergebnis im Laufordner ab und startet das Programm damit.

        Dieselbe Datei wie beim Export von Hand. Liegt sie vom letzten Klick noch da, wird sie
        wieder benutzt; beim STEP spart das den Export.
        """
        if self._ergebnisnetz is None:
            return
        quelle = Path(self._ergebnisnetz)
        ordner = quelle.parent
        name = self._exportname().stem
        if ordner.name.startswith("lauf_"):  # damit man zwei Läufe im Slicer unterscheidet
            name += f"_{ordner.name}"
        ziel = ordner / pdatei.UEBERGABE_ORDNER / f"{name}.{programm.format.lower()}"
        try:
            ziel.parent.mkdir(exist_ok=True)
            bereit = programme_modul.ist_aktuell(ziel, quelle)
            if not bereit and programm.format == "STL":
                shutil.copyfile(quelle, ziel)
                bereit = True
        except OSError as fehler:
            QtWidgets.QMessageBox.critical(
                self,
                uebersetze("Öffnen in"),
                f"Das Ergebnis ließ sich nicht nach '{ziel}' schreiben: {fehler}",
            )
            return
        if bereit:
            self._starte_programm(programm, ziel)
            return
        if self._step_laeuft or not self._step_export_moeglich():
            return
        # Erst unter anderem Namen: Ein abgebrochener Export darf nicht als fertig gelten.
        halb = ziel.with_name(f"{ziel.stem}.teil.step")
        # Gemerkt statt in einem lambda: Nur eine Methode des Fensters ruft Qt sicher im Faden der
        # Oberfläche auf.
        self._step_danach = (programm, ziel)
        self._starte_stepwerk(ordner, halb, AUFLOESUNG_STANDARD_MM, self._step_uebergeben)

    def _step_uebergeben(self, halb: str) -> None:
        """Das STEP für ein Programm ist fertig: endgültig benennen und übergeben."""
        programm, ziel = self._step_danach
        try:
            Path(halb).replace(ziel)
        except OSError as fehler:
            self._step_gescheitert(str(fehler))
            return
        self._step_fertig(str(ziel))
        self._starte_programm(programm, ziel)

    def _starte_programm(self, programm, datei: Path) -> None:
        try:
            programme_modul.starte(programm, datei)
        except OSError as fehler:
            QtWidgets.QMessageBox.critical(
                self,
                uebersetze("Öffnen in"),
                vorlage("{name} ließ sich nicht starten.", name=programm.name)
                + "\n\n"
                + uebersetze(str(fehler)),
            )
            return
        self.statusBar().showMessage(
            vorlage("Ergebnis an {name} übergeben.", name=programm.name), 8000
        )
        self._protokolliere(f"Geöffnet in {programm.name}: {datei}")

    def _step_fertig(self, name: str) -> None:
        self._step_laeuft = False
        self._step_anbieten()
        self.statusBar().showMessage(f"{uebersetze('Ergebnis geschrieben')}: {name}", 8000)
        self._protokolliere(f"Ergebnis als STEP exportiert: {name}")

    def _step_gescheitert(self, meldung: str) -> None:
        self._step_laeuft = False
        self._step_anbieten()
        self.statusBar().showMessage(uebersetze("Der STEP-Export ist gescheitert."), 8000)
        self._protokolliere(f"FEHLER: {meldung}")
        QtWidgets.QMessageBox.critical(self, uebersetze("STEP-Export"), uebersetze(meldung))

    def _exportname(self) -> Path:
        """Ein Vorschlag fuer den Dateinamen: Bauteil plus "_optimiert".

        Neben der Konfiguration, nicht im Ergebnisordner: Dort liegt die
        Datei schon, und wer exportiert, will sie woanders haben.
        """
        stamm = "ergebnis"
        if self.konfiguration is not None:
            stamm = f"{Path(self.konfiguration.bauraum_datei).stem}_optimiert"
        ordner = self.pfad.parent if self.pfad is not None else Path.cwd()
        return ordner / f"{stamm}.stl"

    def _zeige_bericht(self, datei: Path) -> None:
        """Den fertigen Bericht in einem Fenster zeigen.

        **Zuerst die Kurzfassung** (Nutzer, 02.12.2026), wenn der Lauf eine geschrieben hat; ein
        Knopf und der Verweis unten schalten auf den vollständigen Bericht und zurück. Ältere Läufe
        ohne Kurzfassung zeigen wie bisher den vollen Bericht.
        """
        if not datei.is_file():
            return
        from voxwerk.report.kurzbericht import KURZBERICHT_HTML

        voll = datei.read_text(encoding="utf-8")
        kurz_datei = datei.with_name(KURZBERICHT_HTML)
        if not kurz_datei.is_file():
            self._zeige_seite("Bericht", voll, breite=820, hoehe=700)
            return
        kurz = kurz_datei.read_text(encoding="utf-8")

        fenster = QtWidgets.QDialog(self)
        fenster.setWindowTitle(uebersetze("Bericht"))
        fenster.resize(820, 760)
        fenster.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        anordnung = QtWidgets.QVBoxLayout(fenster)
        text = QtWidgets.QTextBrowser()
        # Der Verweis in der Kurzfassung zeigt auf die Datei daneben; statt ihn zu öffnen, schaltet
        # das Fenster um (ein QTextBrowser lädt sonst die Datei ohne ihre eingebetteten Bilder).
        text.setOpenLinks(False)
        text.setHtml(kurz)
        knopf = QtWidgets.QPushButton(uebersetze("Vollständiger Bericht"))
        zustand = {"voll": False}

        def umschalten(*_args) -> None:
            zustand["voll"] = not zustand["voll"]
            text.setHtml(voll if zustand["voll"] else kurz)
            knopf.setText(uebersetze("Kurzfassung" if zustand["voll"] else "Vollständiger Bericht"))

        knopf.clicked.connect(umschalten)
        text.anchorClicked.connect(umschalten)
        zeile = QtWidgets.QHBoxLayout()
        zeile.addStretch(1)
        zeile.addWidget(knopf)
        anordnung.addLayout(zeile)
        anordnung.addWidget(text)
        fenster.destroyed.connect(lambda *_: self._seiten.discard(fenster))
        self._seiten.add(fenster)
        fenster.show()

    def _zeige_seite(self, titel: str, html: str, breite: int = 760, hoehe: int = 640) -> None:
        """Eine HTML-Seite in einem eigenen, **nicht modalen** Fenster.

        **Nicht modal, und das ist kein Geschmack.** Ein modaler Dialog
        legt das Hauptfenster still: Man koennte den Bericht nicht neben
        dem Ergebnis ansehen, nicht drehen, nicht umschalten -- und nach
        einem Lauf von einer halben Stunde ist das Erste, was aufgeht, ein
        Fenster, das alles andere sperrt.

        Die Fenster werden festgehalten, sonst raeumt Python sie weg,
        sobald die Methode endet, und sie verschwinden sofort wieder.
        """
        fenster = QtWidgets.QDialog(self)
        fenster.setWindowTitle(titel)
        fenster.resize(breite, hoehe)
        fenster.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        anordnung = QtWidgets.QVBoxLayout(fenster)
        text = QtWidgets.QTextBrowser()
        text.setHtml(html)
        anordnung.addWidget(text)
        fenster.destroyed.connect(lambda *_: self._seiten.discard(fenster))
        self._seiten.add(fenster)
        fenster.show()

    def _oeffne_adresse(self, name: str) -> None:
        """Öffnet eine Adresse aus `ressourcen.LINKS` im Browser des Nutzers.

        Nur `https://`-Adressen, und nur die der Tabelle: Das Programm öffnet nichts, was aus einer
        Eingabe oder Datei kommt.
        """
        adresse = LINKS.get(name, "")
        if not adresse.startswith("https://"):
            self.statusBar().showMessage(f"Für '{name}' ist keine Adresse hinterlegt.", 6000)
            return
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(adresse))

    def _oeffne_discord(self) -> None:
        self._oeffne_adresse("discord")

    def _oeffne_spenden(self) -> None:
        self._oeffne_adresse("spenden")

    def _zeige_hilfe(self) -> None:
        """Was das Fenster tut -- in dem Fenster selbst.

        Kein Verweis auf eine Datei: Wer im Dialog steht und nicht
        weiterweiss, soll nicht erst einen Ordner suchen muessen.
        """
        self._zeige_seite("Hilfe", uebersetze(HILFE), breite=680, hoehe=560)

    def _speichern_jetzt(self) -> bool:
        """Speichern (Strg+S): im Projekt ohne Dateidialog, sonst wie `Speichern unter`.

        Returns:
            ``False``, wenn nichts gespeichert wurde (Abbruch oder Fehler).
        """
        if self.konfiguration is None or self.pfad is None:
            return True
        if not self._aufgabe_vollstaendig():
            return False
        if self._projektdatei is not None:
            return self._speichere_projekt(self._projektdatei)
        return self._speichern_unter()

    def _aufgabe_vollstaendig(self) -> bool:
        # **Keine Datei, die der Leser gleich wieder ablehnt.** Ein Entwurf ohne Lager laesst sich
        # schreiben, aber nicht mehr oeffnen -- der Nutzer haette eine Datei und keinen Weg zurueck.
        from voxwerk.ui.entwurf import was_fehlt

        offen = was_fehlt(self.aktuelle_konfiguration())
        if offen:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Speichern"),
                uebersetze("Die Aufgabe ist noch nicht vollständig und wäre nicht lesbar:")
                + "\n\n- "
                + "\n- ".join(uebersetze(satz) for satz in offen),
            )
            return False
        return True

    def _speichern_unter(self) -> bool:
        """Speichern unter: ein Projekt (.sopt) oder eine alte Konfiguration (.yaml)."""
        if self.konfiguration is None or self.pfad is None:
            return True
        if not self._aufgabe_vollstaendig():
            return False
        vorschlag = self._projektdatei or self.pfad.with_suffix(pdatei.ENDUNG)
        name, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            uebersetze("Projekt speichern"),
            str(vorschlag),
            f"{uebersetze('Projekt')} (*.sopt);;{uebersetze('Konfiguration')} (*.yaml)",
        )
        if not name:
            return False
        ziel = Path(name)
        if ziel.suffix.lower() in (".yaml", ".yml"):
            # **Erst sagen, dann tun.** YAML verliert Kommentare beim Lesen.
            antwort = QtWidgets.QMessageBox.question(
                self,
                "Speichern",
                "Kommentare in der Datei gehen beim Speichern verloren -- YAML "
                "verliert sie schon beim Lesen. Trotzdem speichern?",
            )
            if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
                return False
            try:
                gespeichert = schreibe_konfiguration(ziel, self.aktuelle_konfiguration())
            except (OSError, ValueError) as fehler:
                # Wie beim Projekt: melden statt ungefangen durchlaufen (Audit B25, 04.12.2026).
                QtWidgets.QMessageBox.critical(self, uebersetze("Speichern"), str(fehler))
                return False
            # Ohne Projekt ist die YAML die Datei des Fensters: Dann ist jetzt alles gespeichert.
            # Mit Projekt ist sie eine Kopie, und das Projekt bleibt ungespeichert (Audit B25).
            if self._projektdatei is None and ziel.resolve() == self.pfad.resolve():
                self._geaendert = False
                self._aktualisiere_titel()
            self.statusBar().showMessage(f"Gespeichert: {gespeichert}", 6000)
            return True
        if ziel.suffix.lower() != pdatei.ENDUNG:
            ziel = ziel.with_name(ziel.name + pdatei.ENDUNG)
        if not self._speichere_projekt(ziel):
            return False
        if ziel != self._projektdatei:
            self._wechsle_zu_projekt(ziel)
        return True

    def _speichere_projekt(self, ziel: Path) -> bool:
        """Packt die Konfiguration, wie sie im Fenster steht, in die Projektdatei `ziel`."""
        if self.pfad is None:
            return False
        stand = self.pfad.parent / ".sopt_stand.yaml"
        daten = self._projekt.daten if self._projekt is not None else None
        name = (
            str(daten.meta.get("name"))
            if daten is not None and ziel == self._projektdatei
            else ziel.stem
        )
        iterationen, nachrechnung, nachweis = self._opt_extras()
        try:
            schreibe_konfiguration(stand, self.aktuelle_konfiguration())
            pdatei.packe_projekt(
                ziel,
                stand,
                name=name,
                iterationen=iterationen,
                nachrechnung=nachrechnung,
                nachweis=nachweis,
                original_spannung=self._original_an.isChecked(),
                resonanzfrequenzen=self._resonanzen_verlangt()[0],
                resonanz_bis_Hz=self._resonanzen_verlangt()[1],
                knicken=self._knicken_an.isChecked(),
                so_leicht_wie_moeglich=self._leicht(),
                maschine_name=self._maschine_name,
                optimierung_name=self._optimierung_name,
            )
            if self._projektdatei is not None and ziel != self._projektdatei:
                pdatei.kopiere_laeufe(self._projektdatei, ziel)  # Speichern unter: Läufe mit
            elif self._projektdatei is None and self._lose_laeufe:
                # Der gezeigte Lauf zuletzt: Den letzten zeigt das Öffnen gleich wieder.
                gezeigt = None if self._ergebnisnetz is None else Path(self._ergebnisnetz).parent
                lose = [o for o in self._lose_laeufe if o.is_dir()]
                pdatei.nimm_laeufe_auf(ziel, sorted(lose, key=lambda o: o == gezeigt))
                self._lose_laeufe = []
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Speichern"), str(fehler))
            return False
        finally:
            stand.unlink(missing_ok=True)
        self._geaendert = False
        self._aktualisiere_titel()
        self._merke_zuletzt(ziel)
        self.statusBar().showMessage(f"{uebersetze('Gespeichert')}: {ziel}", 6000)
        return True

    def _wechsle_zu_projekt(self, ziel: Path) -> None:
        """Nach dem ersten Speichern als Projekt: aus der Datei weiterarbeiten.

        Ab hier zeigt `self.pfad` auf die entpackte Konfiguration, und ein Lauf geht neben das
        Projekt.
        Die Aufgabe ist eben gespeichert; es gibt nichts zu verlieren, deshalb keine Frage.
        """
        self._geaendert = False
        self.oeffne(ziel)

    # ----------------------------------------------------------------- #
    # Schliessen und Zuletzt geoeffnet
    # ----------------------------------------------------------------- #

    def _frage_ungespeichert(self) -> str:
        """Fragt, was mit ungespeicherten Aenderungen geschieht: speichern, verwerfen, abbrechen."""
        kasten = QtWidgets.QMessageBox(self)
        kasten.setIcon(QtWidgets.QMessageBox.Icon.Question)
        kasten.setWindowTitle(uebersetze("Ungespeicherte Änderungen"))
        kasten.setText(uebersetze("Das Projekt hat Änderungen, die noch nicht gespeichert sind."))
        speichern = kasten.addButton(
            uebersetze("Speichern"), QtWidgets.QMessageBox.ButtonRole.AcceptRole
        )
        verwerfen = kasten.addButton(
            uebersetze("Verwerfen"), QtWidgets.QMessageBox.ButtonRole.DestructiveRole
        )
        kasten.addButton(uebersetze("Abbrechen"), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        kasten.setDefaultButton(speichern)
        kasten.exec()
        if kasten.clickedButton() is speichern:
            return "speichern"
        if kasten.clickedButton() is verwerfen:
            return "verwerfen"
        return "abbrechen"

    def _darf_verlassen(self) -> bool:
        """Ob das Fenster das jetzige Projekt loslassen darf (Schliessen, anderes Projekt oeffnen).

        Ohne Aenderungen oder bei einem Fenster, das gar nicht zu sehen ist, ohne Frage.
        """
        if self.konfiguration is None or not self._geaendert or not self.isVisible():
            return True
        antwort = self._frage_ungespeichert()
        if antwort == "verwerfen":
            return True
        if antwort == "speichern":
            return self._speichern_jetzt() is not False
        return False

    def _nach_vorne(self) -> None:
        """Ein anderer Start wollte dieses Projekt öffnen: das Fenster nach vorn holen."""
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        # Erlaubt Windows das Vordergrundholen nicht, blinkt wenigstens die Taskleiste.
        QtWidgets.QApplication.alert(self, 3000)

    def _laufende_vorgaenge(self) -> list:
        """Die Rechenthreads, die gerade laufen (Lauf, Original, STEP-Export, Kalibrierung)."""
        laufend = []
        for name in ("_laufwerk", "_original_werk", "_voll_werk", "_stepwerk", "_kalibrierung"):
            werk = getattr(self, name, None)
            pruefe = getattr(werk, "isRunning", None)
            if pruefe is not None and pruefe():
                laufend.append(werk)
        return laufend

    def _gesperrt_durch_vorgang(self) -> bool:
        """Läuft gerade etwas, gibt es keinen Projektwechsel; ein Hinweis sagt es."""
        if not self._laufende_vorgaenge():
            return False
        QtWidgets.QMessageBox.information(
            self,
            uebersetze("Berechnung läuft"),
            uebersetze(
                "Eine Berechnung läuft noch. Warte, bis sie fertig ist, bevor du ein anderes "
                "Projekt öffnest oder ein neues anlegst."
            ),
        )
        return True

    def _frage_laufender_vorgang(self) -> bool:
        """Fragt beim Schließen während eines Laufs; True heißt: sofort beenden."""
        frage = QtWidgets.QMessageBox(self)
        frage.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        frage.setWindowTitle(uebersetze("Berechnung läuft"))
        frage.setText(
            uebersetze(
                "Eine Berechnung läuft noch. Sie lässt sich nicht sauber abbrechen. Beim "
                "sofortigen Beenden geht sie verloren."
            )
        )
        warten = frage.addButton(uebersetze("Warten"), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        beenden = frage.addButton(
            uebersetze("Sofort beenden"), QtWidgets.QMessageBox.ButtonRole.DestructiveRole
        )
        frage.setDefaultButton(warten)
        frage.exec()
        return frage.clickedButton() is beenden

    def _sofort_beenden(self) -> None:
        """Beendet das Programm hart, ohne auf den Rechenthread zu warten.

        Qt würde den noch laufenden Thread sonst beim Aufräumen zerstören und abstürzen
        (Audit B2). Vorher wird das Projekt freigegeben und die Fenstergröße gemerkt.
        """
        import os

        self._wache.bewache(None)
        if self.isVisible():
            self._einstellungen.setValue("fenster_geometrie", self.saveGeometry())
        self._einstellungen.sync()
        os._exit(0)

    def closeEvent(self, ereignis) -> None:  # noqa: N802 -- Qt gibt den Namen vor
        dialog = self._dialog_am_bild()
        if dialog is not None:
            ereignis.ignore()  # Der Dialog wartet noch auf OK oder Abbrechen.
            dialog.raise_()
            return
        if self._laufende_vorgaenge():
            # Audit B2: Schließen zerstörte den laufenden Rechenthread („QThread: Destroyed while
            # thread is still running“) und brachte das Programm zum Absturz.
            ereignis.ignore()
            if self._frage_laufender_vorgang():
                self._sofort_beenden()
            return
        if not self._darf_verlassen():
            ereignis.ignore()
            return
        self._arbeitsoberflaeche.timer.stop()
        self._schwinger.halte()
        self._wache.bewache(None)  # das Projekt ist wieder frei
        _app = QtWidgets.QApplication.instance()
        if _app is not None:
            _app.removeEventFilter(self)
        if self.isVisible():
            self._einstellungen.setValue("fenster_geometrie", self.saveGeometry())
        # **Das Renderfenster jetzt beenden, solange Qt seinen Kontext noch hat.** Sonst
        # finalisiert VTK es erst beim Beenden des Programms und ruft dabei eine Qt-Funktion auf,
        # deren Objekt Qt schon gelöscht hat: je Fenster ein Traceback "QOpenGLContext already
        # deleted" (gefunden im Linux-Testlauf, 24.11.2026; auf Windows genauso).
        try:
            self.ansicht.close()
        except (RuntimeError, AttributeError):
            pass  # schon beendet oder nie gebaut: nichts zu tun
        super().closeEvent(ereignis)

    MAX_ZULETZT = 8

    def _zuletzt(self) -> list[str]:
        roh = self._einstellungen.value("zuletzt", [])
        if roh is None:
            return []
        if isinstance(roh, str):
            return [roh] if roh else []
        return [str(p) for p in roh]

    def _merke_zuletzt(self, pfad: Path) -> None:
        liste = [p for p in self._zuletzt() if p != str(pfad)]
        liste.insert(0, str(pfad))
        self._einstellungen.setValue("zuletzt", liste[: self.MAX_ZULETZT])
        self._baue_zuletzt_menue()
        self._arbeitsoberflaeche.startseite.fuelle()

    def _baue_zuletzt_menue(self) -> None:
        self._zuletzt_menue.clear()
        liste = self._zuletzt()
        if not liste:
            leer = self._zuletzt_menue.addAction(uebersetze("(leer)"))
            leer.setEnabled(False)
            return
        for p in liste:
            aktion = self._zuletzt_menue.addAction(Path(p).name)
            aktion.setToolTip(p)
            aktion.triggered.connect(lambda _=False, p=p: self._oeffne_zuletzt(p))

    def _oeffne_zuletzt(self, pfad: str) -> None:
        if not Path(pfad).is_file():
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Zuletzt geöffnet"),
                f"{uebersetze('Die Datei gibt es nicht mehr')}:\n{pfad}",
            )
            self._einstellungen.setValue("zuletzt", [p for p in self._zuletzt() if p != pfad])
            self._baue_zuletzt_menue()
            self._arbeitsoberflaeche.startseite.fuelle()
            return
        self.oeffne(Path(pfad))


def lagename_anzeige(richtung_wahl: str) -> str:
    """Die gewählte Lage als Wort: die beiden festen Schlüssel lesbar, eine Bettfläche mit Namen.

    Vorher stand der interne Schlüssel da ("Lage: kurzsimulation", Audit 3.3, 05.12.2026).
    """
    feste = {KURZSIMULATION: "(noch nicht gewählt)", MODELLLAGE: "wie im Modell"}
    return uebersetze(feste[richtung_wahl]) if richtung_wahl in feste else richtung_wahl


def materialname_anzeige(name: str) -> str:
    """Ein Profilname in der eingestellten Sprache: Grundname und jeder Klammerzusatz für sich.

    Der Name bleibt in Datei und Projekt der Schlüssel; übersetzt wird nur die Anzeige
    ("Baustahl S235 (vorläufig – ν angenommen)", Audit 3.2, 05.12.2026).
    """
    teile = re.split(r"(\s*\([^()]*\))", name)
    return "".join(
        (t[: len(t) - len(t.lstrip())] + uebersetze(t.strip())) if t.strip() else t for t in teile
    )


def _punkttext(werte) -> str:
    """Drei Zahlen kurz und lesbar."""
    return "(" + zahlen.listentrenner().join(zahlen.zahl(float(w), 1) for w in werte) + ")"


def lagerzahl(n: int) -> str:
    """Wie viele Lager: Deutsch hat für "Lager" keine eigene Mehrzahl, Englisch schon.

    Mit `_anzahl` stand dort "2 Support" (Audit 3.4, 05.12.2026).
    """
    return uebersetze("1 Lager") if n == 1 else vorlage("{n} Lager", n=n)


def kraftzahl(n: int) -> str:
    """Wie viele Kräfte, klein wie die übrigen Zählungen ("1 force", nicht "1 Force")."""
    return uebersetze("1 Kraft") if n == 1 else vorlage("{n} Kräfte", n=n)


def _anzahl(n: int, einzahl: str, mehrzahl: str) -> str:
    """ "1 Kraft" statt "1 Kräfte" -- es liest ein Mensch."""
    return f"{n} {einzahl if n == 1 else mehrzahl}"


def _druckerordner(pfad: Path | None) -> Path:
    """`printers/` neben der Konfiguration, sonst im Paketordner."""
    if pfad is not None:
        neben = Path(pfad).parent / "printers"
        if neben.is_dir():
            return neben
    return Path(__file__).resolve().parents[4] / "printers"


def _installiere_fehlerhaken() -> None:
    """Ein unerwarteter Fehler wird protokolliert und in einem Fenster genannt.

    Nach einem Doppelklick auf eine `.sopt` läuft das Programm mit `pythonw`, ohne Konsole: Ohne
    diesen Haken verschwände jeder Fehler spurlos (`dateizuordnung.py`, `fehlerprotokoll.py`).
    """
    import sys

    from voxwerk.fehlerprotokoll import protokoll_hinweis

    ursprung = sys.excepthook

    def haken(art, wert, spur) -> None:
        if issubclass(art, KeyboardInterrupt):
            ursprung(art, wert, spur)
            return
        ort = protokoll_hinweis(wert, immer=True)
        if sys.stderr is not None:
            ursprung(art, wert, spur)
        QtWidgets.QMessageBox.critical(
            None,
            uebersetze("Unerwarteter Fehler"),
            uebersetze(f"{wert}{ort}"),
        )

    sys.excepthook = haken


def starte(pfad: Path | None = None) -> int:
    """Oeffnet das Fenster und laeuft, bis es geschlossen wird."""
    import sys

    from voxwerk.dateizuordnung import setze_programmkennung

    # Vor dem ersten Fenster: Die Taskleiste führt das Fenster unter diesem Namen und Logo statt
    # unter `pythonw.exe`; Fenster ohne Titel heißen sonst wie die Anwendung ("python").
    setze_programmkennung()
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    stil.wende_an(app)
    app.setApplicationName(NAME)
    app.setWindowIcon(QtGui.QIcon(str(logo_png())))
    _installiere_fehlerhaken()
    if pfad is not None and Path(pfad).suffix.lower() == pdatei.ENDUNG and Instanzwache.melde(pfad):
        return 0  # Das Projekt ist schon offen; sein Fenster ist nach vorn geholt, kein zweites.
    fenster = Hauptfenster()
    fenster.show()
    if pfad is not None:
        # Erst das Fenster, dann die Datei: Beim Öffnen kann eine Frage kommen (Herstellung bei
        # STEP). Ohne Hauptfenster lag sie unbemerkt hinter anderen Programmen (01.01.2027).
        QtCore.QTimer.singleShot(0, fenster, lambda: fenster.oeffne(Path(pfad)))
    return app.exec()
