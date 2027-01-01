# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Befehlsleiste: jede Funktion ein Knopf.

## Woher die Form kommt

Der Nutzer wollte eine Leiste wie in den CAD-Programmen und gab
SolidCraft als Vorlage (24.10.2026). Dessen Leiste ist
**datengetrieben** beschrieben (`crates/ui-egui/src/workspace.rs`):

    Section { tab: "MODEL", panel: "CREATE", promoted: 3,
              ids: &["solid.extrude", "solid.revolve", "solid.hole"] }

Reiter, Gruppe, wie viele Befehle einen eigenen Knopf bekommen, und die
Befehle in ihrer Reihenfolge. Dasselbe steht hier. **Reiter gibt es seit
dem 23.11.2026**: Mit 23 Knoepfen in einer Zeile war die Leiste 1495 px
breit (Segoe UI) und 1688 px mit der Linux-Rueckfallschrift DejaVu Sans
(gemessen mit `QToolButton.sizeHint`); in schmaleren Fenstern kuerzte Qt
die Beschriftungen ("B...e"). DATEI links und PROGRAMM rechts stehen
immer da wie in Fusion, dazwischen waehlt der Reiter die Gruppen
(`REITER`). Die Reihenfolge der Reiter ist die des Arbeitsablaufs.

## Warum die Markierarten Knoepfe sind und kein Menue

Vorher stand dort ein Auswahlmenue "Markieren" mit `aus`, `lager`,
`kraft`, `bettflaeche`, `geschuetzt`. Der Nutzer hat es **nicht
gefunden** -- er fragte, wie man denn Flaechen markieren solle. Ein
Knopf je Art ist sichtbar; dass genau einer gedrueckt ist, zeigt den
Zustand gleich mit.

## Zwei Knöpfe mit Menü

Seit dem 27.12.2026 stehen die drei Wege zur Symmetrie unter einem Knopf, und Discord und Spenden
unter „Hilfe“: Die Leiste passte bei 1280 Bildpunkten nicht ins Fenster. Lager und Lasten behalten
je einen eigenen Knopf (Wunsch des Nutzers).

## Einwirkungen: direkt und allgemein

Jede Last hat ihren eigenen Knopf (Nutzer, 21.12.2026); bis dahin war „Kraft“ der Knopf, und Druck,
Moment und Torsion waehlte man erst im Dialog. **Direkt** wirkt auf eine angeklickte Flaeche oder
Bohrung, **allgemein** auf das ganze Bauteil, ohne Klick. Schwerkraft und Fliehkraft standen vorher
nur in der Lastenliste.

## Die Symbole sind gezeichnet, nicht geladen

Ein Symbolsatz waere eine neue Abhaengigkeit, und seine Symbole passen
selten zu "Lager" und "Kraft". Die hier sind mit `QPainter`
hingezeichnet, tragen die Farben der Szene (ein Lager ist blau, eine
Kraft rot) und wachsen mit der Schriftgroesse.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6 import QtCore, QtGui

from voxwerk.ressourcen import LINKS
from voxwerk.ui.qt.resonanzdiagramm import BEREICHSFARBE
from voxwerk.ui.qt.stil import FARBEN
from voxwerk.ui.qt.szene import (
    FARBE_GESCHUETZT,
    FARBE_KRAFT,
    FARBE_LAGER,
    FARBE_SYMMETRIE,
)

FARBE_MESSEN = "#d9a400"
"""Die Farbe der Messknöpfe (gelb wie die Hervorhebung beim Messen)."""

STRICH = FARBEN["text"]  # hell auf der dunklen Leiste (bis 05.12.2026 dunkel aus dem hellen Schema)
"""Die Grundfarbe der Symbole: dunkelgrau, nicht schwarz."""


@dataclass(frozen=True)
class Befehl:
    """Ein Knopf in der Leiste.

    Args:
        kennung: Eindeutiger Name, etwa `markieren.lager`.
        beschriftung: Was auf dem Knopf steht.
        hinweis: Der Satz, der beim Verweilen erscheint. **Ein ganzer
            Satz**, nicht die Beschriftung noch einmal: Wer den Hinweis
            liest, weiss noch nicht, was der Knopf tut.
        symbol: Schluessel in `SYMBOLE`.
        ruft: Name der Methode des Hauptfensters. Die Leiste ruft
            nichts selbst -- sie zeigt nur darauf. Leer bei einem Knopf mit Menü.
        schaltet: Ob der Knopf einrastet (die Markierarten).
        farbe: Eigene Farbe des Symbols, sonst `STRICH`.
        menue: Die Befehle, die der Knopf aufklappt, statt selbst etwas zu rufen.
    """

    kennung: str
    beschriftung: str
    hinweis: str
    symbol: str
    ruft: str
    schaltet: bool = False
    farbe: str = STRICH
    menue: tuple[Befehl, ...] = ()


@dataclass(frozen=True)
class Gruppe:
    """Eine beschriftete Gruppe von Knoepfen, wie ein Panel bei SolidCraft."""

    name: str
    befehle: tuple[Befehl, ...] = field(default_factory=tuple)


GRUPPEN: tuple[Gruppe, ...] = (
    Gruppe(
        "DATEI",
        (
            Befehl(
                "datei.neu",
                "Neu",
                "Legt aus einem STEP oder STL eine neue Aufgabe an. Das Bauteil "
                "erscheint sofort; Lager und Kräfte werden danach angeklickt.",
                "neu",
                "_neu_aus_modell",
            ),
            Befehl(
                "datei.oeffnen",
                "Öffnen",
                "Öffnet ein Projekt mit seinen Werten. Ein STEP oder STL wird ein neuer, "
                "leerer Entwurf wie bei „Neu“.",
                "oeffnen",
                "_oeffnen_waehlen",
            ),
            Befehl(
                "datei.speichern",
                "Speichern",
                "Schreibt die Aufgabe als YAML. Geht erst, wenn Lager und Kraft stehen -- "
                "eine unvollständige Datei ließe sich nicht wieder öffnen.",
                "speichern",
                "_speichern_jetzt",
            ),
        ),
    ),
    Gruppe(
        "MARKIEREN",
        (
            Befehl(
                "markieren.lager",
                "Lager",
                "Hält das Bauteil fest. Nach dem Drücken die Fläche oder Bohrung "
                "anklicken (mit Strg mehrere zugleich); ohne Lager ist das Gleichungssystem "
                "nicht lösbar.",
                "lager",
                "_markiermodus_lager",
                schaltet=True,
                farbe=FARBE_LAGER,
            ),
            Befehl(
                "markieren.feder",
                "Federlager",
                "Hält das Bauteil federnd fest, mit einer Steifigkeit je Richtung. Danach die "
                "Fläche oder Bohrung anklicken, mit Strg mehrere zugleich.",
                "feder",
                "_markiermodus_feder",
                schaltet=True,
                farbe=FARBE_LAGER,
            ),
            Befehl(
                "markieren.geschuetzt",
                "Geschützt",
                "Material, das die Optimierung nicht anfassen darf -- etwa eine "
                "Schraubenauflage, mit Strg auf mehreren Flächen zugleich. Braucht einen Offset "
                "größer als null.",
                "geschuetzt",
                "_markiermodus_geschuetzt",
                schaltet=True,
                farbe=FARBE_GESCHUETZT,
            ),
            Befehl(
                "markieren.bettflaeche",
                "Bettfläche",
                "Die Fläche, auf der das Bauteil gedruckt wird. Sie legt die "
                "Druckrichtung fest und damit die Richtung der Anisotropie.",
                "bettflaeche",
                "_markiermodus_bettflaeche",
                schaltet=True,
            ),
        ),
    ),
    Gruppe(
        "DIREKTE EINWIRKUNGEN",
        (
            Befehl(
                "markieren.kraft",
                "Kraft",
                "Legt eine Kraft auf eine Fläche oder in eine Bohrung, mit Strg auf mehrere "
                "zugleich (die Gesamtkraft verteilt sich). Betrag und Richtung fragt der Dialog "
                "nach dem Klick.",
                "kraft",
                "_markiermodus_kraft",
                schaltet=True,
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "markieren.druck",
                "Druck",
                "Legt einen Flächendruck auf eine Fläche, mit Strg auf mehrere. Er wirkt "
                "senkrecht zur Fläche, und positiv drückt ins Bauteil.",
                "druck",
                "_markiermodus_druck",
                schaltet=True,
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "markieren.moment",
                "Moment",
                "Legt ein Drehmoment Mx, My, Mz auf eine Fläche oder in eine Bohrung, mit Strg "
                "auf mehrere zugleich.",
                "moment",
                "_markiermodus_moment",
                schaltet=True,
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "markieren.torsion",
                "Torsion",
                "Verdreht eine Bohrung oder Welle um ihre eigene Achse. Danach genau eine "
                "Zylinderfläche anklicken.",
                "torsion",
                "_markiermodus_torsion",
                schaltet=True,
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "markieren.punktmasse",
                "Punktmasse",
                "Ein Teil mit Gewicht, das am Bauteil hängt, zum Beispiel ein Motor oder Akku. "
                "Danach die Fläche oder die Bohrungen anklicken, an denen es befestigt ist.",
                "punktmasse",
                "_markiermodus_punktmasse",
                schaltet=True,
                farbe=FARBE_KRAFT,
            ),
        ),
    ),
    Gruppe(
        "ALLGEMEINE EINWIRKUNGEN",
        (
            Befehl(
                "einwirkung.beschleunigung",
                "Beschleunigung",
                "Das Bauteil und alle Punktmassen werden beschleunigt, zum Beispiel mit 10 g beim "
                "Abfangen. Angeklickt wird nichts.",
                "beschleunigung",
                "_beschleunigung_festlegen",
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "einwirkung.schwerkraft",
                "Schwerkraft",
                "Das Eigengewicht des Bauteils als Last. Es wirkt auf das ganze Bauteil, "
                "angeklickt wird nichts.",
                "schwerkraft",
                "_schwerkraft_festlegen",
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "einwirkung.fliehkraft",
                "Fliehkraft",
                "Das Bauteil dreht sich um eine Achse. Die Fliehkraft wirkt auf das ganze "
                "Bauteil; angeklickt wird nur die Drehachse.",
                "fliehkraft",
                "_fliehkraft_festlegen",
                farbe=FARBE_KRAFT,
            ),
            Befehl(
                "einwirkung.frequenzbereich",
                "Frequenzbereich",
                "In diesem Bereich soll das Bauteil nicht mitschwingen, zum Beispiel weil dort ein "
                "Motor rüttelt. Ohne Eintrag wird nichts davon gerechnet.",
                "frequenzbereich",
                "_frequenzbereich_festlegen",
                farbe=BEREICHSFARBE,
            ),
        ),
    ),
    Gruppe(
        "WERKZEUGE",
        (
            Befehl(
                "symmetrie",
                "Symmetrie",
                "Der Entwurf wird auf beiden Seiten einer Ebene gleich oder wiederholt sich rund "
                "um eine Achse. Das Menü zeigt die Wege dorthin.",
                "symmetrie_mitte",
                "",
                farbe=FARBE_SYMMETRIE,
                menue=(
                    Befehl(
                        "symmetrie.mitte",
                        "Mitte",
                        "Zwei Flächen anklicken: Die Symmetrieebene liegt genau in der Mitte "
                        "dazwischen. Die Flächen müssen parallel sein.",
                        "symmetrie_mitte",
                        "_markiermodus_symmetrie_mitte",
                        schaltet=True,
                        farbe=FARBE_SYMMETRIE,
                    ),
                    Befehl(
                        "symmetrie.senkrecht",
                        "Senkrecht",
                        "Zwei Punkte auf dem Bauteil anklicken: Die Symmetrieebene steht in der "
                        "Mitte der Verbindungslinie, senkrecht zu ihr.",
                        "symmetrie_senkrecht",
                        "_markiermodus_symmetrie_senkrecht",
                        schaltet=True,
                        farbe=FARBE_SYMMETRIE,
                    ),
                    Befehl(
                        "symmetrie.linie",
                        "Durch Linie",
                        "Zwei Punkte anklicken: Die Symmetrieebene enthält die Verbindungslinie. "
                        "Den Winkel um die Linie stellst du im Fenster ein.",
                        "symmetrie_linie",
                        "_markiermodus_symmetrie_linie",
                        schaltet=True,
                        farbe=FARBE_SYMMETRIE,
                    ),
                    Befehl(
                        "symmetrie.dreh",
                        "Drehsymmetrie",
                        "Für runde Teile: Bohrung oder etwas anderes Rundes anklicken, danach den "
                        "0°-Punkt. "
                        "Der Entwurf wiederholt sich so oft um die Achse, wie du angibst.",
                        "symmetrie_dreh",
                        "_markiermodus_symmetrie_dreh",
                        schaltet=True,
                        farbe=FARBE_SYMMETRIE,
                    ),
                ),
            ),
            Befehl(
                "lage.empfehlen",
                "Beste Lage",
                "Rechnet ab zwei markierten Bauteillagen, in welcher die Schichten unter deiner "
                "Last am wenigsten beansprucht werden, und fragt danach, welche gelten soll. Bei "
                "nur einer Lage gibt es nichts zu vergleichen.",
                "lage",
                "_lage_empfehlen",
            ),
            Befehl(
                "messen.messen",
                "Messen",
                "Misst, was du anklickst: Fläche (A), Kante (l), Bohrung oder Zapfen (d, l). "
                "Ein zweites Merkmal ergibt den Abstand, bei zwei Bohrungen l1 (Mitten) und "
                "l2 (Kante zu Kante).",
                "messen",
                "_messmodus_umschalten",
                schaltet=True,
                farbe=FARBE_MESSEN,
            ),
        ),
    ),
    Gruppe(
        "RECHNEN",
        (
            Befehl(
                "rechnen.vorschau",
                "Vorschau",
                "Rechnet die Optimierung und schreibt das Netz, lässt aber den "
                "unabhängigen Nachweis am Tetraedernetz weg. Der kostet mehr als "
                "die Hälfte der Zeit; zum Ansehen einer Topologie braucht man ihn "
                "nicht. Das Ergebnis gilt dann als nicht nachgewiesen.",
                "generieren",
                "_vorschau_rechnen",
            ),
            Befehl(
                "rechnen.pruefansicht",
                "Prüfansicht",
                "Zeigt, womit gerechnet wird: Gitter, Zonen, Lager, Lasten und die "
                "Annahmen des Modells -- vor dem Lauf, nicht danach.",
                "pruefansicht",
                "_zeige_pruefansicht",
            ),
        ),
    ),
    Gruppe(
        "ÖFFNEN IN",
        (
            Befehl(
                "oeffnen.hinzufuegen",
                "Programm hinzufügen",
                "Trägt einen Slicer oder ein CAD-Programm ein. Jedes bekommt hier einen eigenen "
                "Knopf, der das Ergebnis direkt darin öffnet.",
                "neu",
                "_programm_hinzufuegen",
            ),
        ),
    ),
    Gruppe(
        "PROGRAMM",
        (
            Befehl(
                "programm.hilfe",
                "Hilfe",
                "Anleitung, Discord-Server und Spendenseite.",
                "hilfe",
                "",
                menue=(
                    Befehl(
                        "programm.anleitung",
                        "Anleitung",
                        "Erklärt die Felder und sagt, in welcher Reihenfolge man vorgeht.",
                        "hilfe",
                        "_zeige_hilfe",
                    ),
                    Befehl(
                        "programm.discord",
                        "Discord",
                        "Öffnet den Discord-Server von Voxwerk im Browser: Fragen stellen, "
                        "Ergebnisse zeigen, Fehler melden.",
                        "discord",
                        "_oeffne_discord",
                        farbe="#5865f2",
                    ),
                    *(
                        [
                            Befehl(
                                "programm.spenden",
                                "Spenden",
                                "Öffnet die Spendenseite im Browser. Voxwerk ist kostenlos und "
                                "Open Source; eine Spende hilft der Weiterentwicklung.",
                                "spenden",
                                "_oeffne_spenden",
                                farbe="#d6336c",
                            )
                        ]
                        if "spenden" in LINKS
                        else []
                    ),
                ),
            ),
        ),
    ),
)


def alle_befehle() -> tuple[Befehl, ...]:
    """Jeder Befehl der Leiste samt denen in Menüs, in der Reihenfolge der Gruppen."""
    return tuple(b for g in GRUPPEN for oben in g.befehle for b in (oben, *oben.menue))


ANORDNUNG_FEST_LINKS: tuple[str, ...] = ("DATEI",)
"""Gruppen, die links immer sichtbar sind (Namen aus `GRUPPEN`)."""

REITER: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "VORBEREITEN",
        (
            "MARKIEREN",
            "DIREKTE EINWIRKUNGEN",
            "ALLGEMEINE EINWIRKUNGEN",
            "WERKZEUGE",
        ),
    ),
    ("RECHNEN", ("RECHNEN",)),
    ("ERGEBNIS", ("ÖFFNEN IN",)),
)
"""Die Reiter in der Reihenfolge des Arbeitsablaufs: Name und die Gruppen, die er zeigt."""

ANORDNUNG_FEST_RECHTS: tuple[str, ...] = ("PROGRAMM",)
"""Gruppen, die rechts immer sichtbar sind."""


# --------------------------------------------------------------------------- #
# Die Symbole
# --------------------------------------------------------------------------- #


def _neu(m: QtGui.QPainter, k: float) -> None:
    """Ein Blatt mit einem Pluszeichen."""
    m.drawRect(QtCore.QRectF(0.22 * k, 0.12 * k, 0.5 * k, 0.68 * k))
    m.drawLine(QtCore.QPointF(0.62 * k, 0.72 * k), QtCore.QPointF(0.90 * k, 0.72 * k))
    m.drawLine(QtCore.QPointF(0.76 * k, 0.58 * k), QtCore.QPointF(0.76 * k, 0.86 * k))


def _oeffnen(m: QtGui.QPainter, k: float) -> None:
    """Eine Mappe."""
    m.drawRect(QtCore.QRectF(0.12 * k, 0.28 * k, 0.72 * k, 0.5 * k))
    m.drawLine(QtCore.QPointF(0.12 * k, 0.28 * k), QtCore.QPointF(0.40 * k, 0.16 * k))
    m.drawLine(QtCore.QPointF(0.40 * k, 0.16 * k), QtCore.QPointF(0.56 * k, 0.28 * k))


def _speichern(m: QtGui.QPainter, k: float) -> None:
    """Eine Diskette."""
    m.drawRect(QtCore.QRectF(0.15 * k, 0.15 * k, 0.7 * k, 0.7 * k))
    m.drawRect(QtCore.QRectF(0.32 * k, 0.15 * k, 0.36 * k, 0.25 * k))
    m.drawRect(QtCore.QRectF(0.28 * k, 0.55 * k, 0.44 * k, 0.3 * k))


def _lager(m: QtGui.QPainter, k: float) -> None:
    """Das Lagerdreieck mit Schraffur -- wie in der Statik."""
    weg = QtGui.QPainterPath()
    weg.moveTo(0.5 * k, 0.22 * k)
    weg.lineTo(0.18 * k, 0.70 * k)
    weg.lineTo(0.82 * k, 0.70 * k)
    weg.closeSubpath()
    m.drawPath(weg)
    for i in range(4):
        x = (0.20 + 0.18 * i) * k
        m.drawLine(QtCore.QPointF(x, 0.70 * k), QtCore.QPointF(x - 0.08 * k, 0.86 * k))


def _kraft(m: QtGui.QPainter, k: float) -> None:
    """Ein Pfeil nach unten."""
    m.drawLine(QtCore.QPointF(0.5 * k, 0.14 * k), QtCore.QPointF(0.5 * k, 0.72 * k))
    weg = QtGui.QPainterPath()
    weg.moveTo(0.5 * k, 0.88 * k)
    weg.lineTo(0.30 * k, 0.58 * k)
    weg.lineTo(0.70 * k, 0.58 * k)
    weg.closeSubpath()
    m.fillPath(weg, m.pen().color())


def _spitze(m: QtGui.QPainter, k: float, x: float, y: float, dx: float, dy: float) -> None:
    """Eine Pfeilspitze bei (x, y) in Richtung (dx, dy), in Anteilen von `k`."""
    laenge = math.hypot(dx, dy)
    ux, uy = dx / laenge, dy / laenge
    weg = QtGui.QPainterPath()
    weg.moveTo(x * k, y * k)
    for seite in (1.0, -1.0):
        weg.lineTo((x - 0.18 * ux - seite * 0.10 * uy) * k, (y - 0.18 * uy + seite * 0.10 * ux) * k)
    weg.closeSubpath()
    m.fillPath(weg, m.pen().color())


def _druck(m: QtGui.QPainter, k: float) -> None:
    """Drei Pfeile nebeneinander auf eine Fläche."""
    for x in (0.22, 0.50, 0.78):
        m.drawLine(QtCore.QPointF(x * k, 0.18 * k), QtCore.QPointF(x * k, 0.56 * k))
        _spitze(m, k, x, 0.70, 0.0, 1.0)
    m.drawLine(QtCore.QPointF(0.12 * k, 0.18 * k), QtCore.QPointF(0.88 * k, 0.18 * k))
    m.drawLine(QtCore.QPointF(0.12 * k, 0.80 * k), QtCore.QPointF(0.88 * k, 0.80 * k))


def _moment(m: QtGui.QPainter, k: float) -> None:
    """Ein Drehpfeil um einen Punkt."""
    feld = QtCore.QRectF(0.20 * k, 0.20 * k, 0.60 * k, 0.60 * k)
    m.drawArc(feld, 0, 270 * 16)
    _spitze(m, k, 0.64, 0.80, 1.0, 0.0)
    m.drawEllipse(QtCore.QRectF(0.46 * k, 0.46 * k, 0.08 * k, 0.08 * k))


def _torsion(m: QtGui.QPainter, k: float) -> None:
    """Eine Welle mit einem Drehpfeil um ihre Achse."""
    m.drawEllipse(QtCore.QRectF(0.08 * k, 0.40 * k, 0.16 * k, 0.40 * k))
    m.drawLine(QtCore.QPointF(0.16 * k, 0.40 * k), QtCore.QPointF(0.90 * k, 0.40 * k))
    m.drawLine(QtCore.QPointF(0.16 * k, 0.80 * k), QtCore.QPointF(0.90 * k, 0.80 * k))
    m.drawArc(QtCore.QRectF(0.44 * k, 0.16 * k, 0.24 * k, 0.76 * k), -80 * 16, 200 * 16)
    _spitze(m, k, 0.46, 0.30, -0.5, 1.0)


def _feder(m: QtGui.QPainter, k: float) -> None:
    """Eine Zickzackfeder auf dem Boden."""
    punkte = [(0.50, 0.12), (0.50, 0.22)]
    punkte += [(0.68 if i % 2 else 0.32, 0.28 + 0.09 * i) for i in range(5)]
    punkte += [(0.50, 0.70), (0.50, 0.78)]
    m.drawPolyline(QtGui.QPolygonF([QtCore.QPointF(x * k, y * k) for x, y in punkte]))
    m.drawLine(QtCore.QPointF(0.20 * k, 0.78 * k), QtCore.QPointF(0.80 * k, 0.78 * k))
    for i in range(4):
        x = (0.26 + 0.16 * i) * k
        m.drawLine(QtCore.QPointF(x, 0.78 * k), QtCore.QPointF(x - 0.07 * k, 0.90 * k))


def _schwerkraft(m: QtGui.QPainter, k: float) -> None:
    """Ein Körper, der nach unten gezogen wird."""
    m.drawRect(QtCore.QRectF(0.24 * k, 0.12 * k, 0.52 * k, 0.34 * k))
    m.drawLine(QtCore.QPointF(0.5 * k, 0.46 * k), QtCore.QPointF(0.5 * k, 0.76 * k))
    _spitze(m, k, 0.5, 0.90, 0.0, 1.0)


def _punktmasse(m: QtGui.QPainter, k: float) -> None:
    """Eine Kugel über einer Fläche, mit ihr verbunden."""
    m.drawEllipse(QtCore.QRectF(0.32 * k, 0.12 * k, 0.36 * k, 0.36 * k))
    m.drawLine(QtCore.QPointF(0.38 * k, 0.44 * k), QtCore.QPointF(0.20 * k, 0.80 * k))
    m.drawLine(QtCore.QPointF(0.62 * k, 0.44 * k), QtCore.QPointF(0.80 * k, 0.80 * k))
    m.drawLine(QtCore.QPointF(0.10 * k, 0.80 * k), QtCore.QPointF(0.90 * k, 0.80 * k))


def _beschleunigung(m: QtGui.QPainter, k: float) -> None:
    """Ein Körper mit Fahrtlinien, der nach rechts beschleunigt wird."""
    m.drawRect(QtCore.QRectF(0.34 * k, 0.30 * k, 0.26 * k, 0.40 * k))
    for y in (0.36, 0.50, 0.64):
        m.drawLine(QtCore.QPointF(0.08 * k, y * k), QtCore.QPointF(0.26 * k, y * k))
    m.drawLine(QtCore.QPointF(0.60 * k, 0.50 * k), QtCore.QPointF(0.80 * k, 0.50 * k))
    _spitze(m, k, 0.94, 0.50, 1.0, 0.0)


def _fliehkraft(m: QtGui.QPainter, k: float) -> None:
    """Eine Drehachse mit Pfeilen nach außen."""
    m.drawEllipse(QtCore.QRectF(0.34 * k, 0.34 * k, 0.32 * k, 0.32 * k))
    for dx, dy in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
        m.drawLine(
            QtCore.QPointF((0.5 + 0.16 * dx) * k, (0.5 + 0.16 * dy) * k),
            QtCore.QPointF((0.5 + 0.28 * dx) * k, (0.5 + 0.28 * dy) * k),
        )
        _spitze(m, k, 0.5 + 0.44 * dx, 0.5 + 0.44 * dy, dx, dy)


def _frequenzbereich(m: QtGui.QPainter, k: float) -> None:
    """Eine Welle, davon ein Stück zwischen zwei Grenzen."""
    welle = QtGui.QPainterPath(QtCore.QPointF(0.08 * k, 0.5 * k))
    for i in range(3):
        x = 0.08 + 0.28 * i
        welle.cubicTo((x + 0.09) * k, 0.12 * k, (x + 0.19) * k, 0.88 * k, (x + 0.28) * k, 0.5 * k)
    m.drawPath(welle)
    for x in (0.36, 0.64):
        m.drawLine(QtCore.QPointF(x * k, 0.14 * k), QtCore.QPointF(x * k, 0.86 * k))


def _geschuetzt(m: QtGui.QPainter, k: float) -> None:
    """Ein schraffierter Block -- Material, das bleibt."""
    m.drawRect(QtCore.QRectF(0.18 * k, 0.25 * k, 0.64 * k, 0.5 * k))
    for i in range(4):
        x = (0.24 + 0.16 * i) * k
        m.drawLine(QtCore.QPointF(x, 0.73 * k), QtCore.QPointF(x + 0.12 * k, 0.27 * k))


def _bettflaeche(m: QtGui.QPainter, k: float) -> None:
    """Ein Koerper auf einer Grundlinie."""
    m.drawRect(QtCore.QRectF(0.26 * k, 0.26 * k, 0.48 * k, 0.4 * k))
    m.drawLine(QtCore.QPointF(0.10 * k, 0.72 * k), QtCore.QPointF(0.90 * k, 0.72 * k))
    for i in range(5):
        x = (0.14 + 0.17 * i) * k
        m.drawLine(QtCore.QPointF(x, 0.72 * k), QtCore.QPointF(x - 0.07 * k, 0.86 * k))


def _symmetrie_mitte(m: QtGui.QPainter, k: float) -> None:
    """Zwei Flächen und die gestrichelte Mitte dazwischen."""
    m.drawLine(QtCore.QPointF(0.14 * k, 0.16 * k), QtCore.QPointF(0.14 * k, 0.84 * k))
    m.drawLine(QtCore.QPointF(0.86 * k, 0.16 * k), QtCore.QPointF(0.86 * k, 0.84 * k))
    for i in range(4):
        y = (0.14 + 0.20 * i) * k
        m.drawLine(QtCore.QPointF(0.5 * k, y), QtCore.QPointF(0.5 * k, y + 0.11 * k))


def _symmetrie_senkrecht(m: QtGui.QPainter, k: float) -> None:
    """Zwei Punkte, die Linie und die Ebene quer dazu in der Mitte."""
    m.drawLine(QtCore.QPointF(0.14 * k, 0.5 * k), QtCore.QPointF(0.86 * k, 0.5 * k))
    m.drawEllipse(QtCore.QRectF(0.10 * k, 0.46 * k, 0.08 * k, 0.08 * k))
    m.drawEllipse(QtCore.QRectF(0.82 * k, 0.46 * k, 0.08 * k, 0.08 * k))
    for i in range(4):
        y = (0.12 + 0.20 * i) * k
        m.drawLine(QtCore.QPointF(0.5 * k, y), QtCore.QPointF(0.5 * k, y + 0.11 * k))


def _symmetrie_dreh(m: QtGui.QPainter, k: float) -> None:
    """Ein Rad mit fünf Speichen, die erste nach oben."""
    m.drawEllipse(QtCore.QRectF(0.12 * k, 0.12 * k, 0.76 * k, 0.76 * k))
    for i in range(5):
        w = math.radians(72 * i - 90)
        m.drawLine(
            QtCore.QPointF(0.5 * k, 0.5 * k),
            QtCore.QPointF((0.5 + 0.38 * math.cos(w)) * k, (0.5 + 0.38 * math.sin(w)) * k),
        )


def _symmetrie_linie(m: QtGui.QPainter, k: float) -> None:
    """Eine Linie zwischen zwei Punkten, darüber eine schräge Ebene."""
    m.drawLine(QtCore.QPointF(0.14 * k, 0.70 * k), QtCore.QPointF(0.86 * k, 0.70 * k))
    m.drawEllipse(QtCore.QRectF(0.10 * k, 0.66 * k, 0.08 * k, 0.08 * k))
    m.drawEllipse(QtCore.QRectF(0.82 * k, 0.66 * k, 0.08 * k, 0.08 * k))
    ebene = QtGui.QPolygonF(
        [
            QtCore.QPointF(0.14 * k, 0.70 * k),
            QtCore.QPointF(0.86 * k, 0.70 * k),
            QtCore.QPointF(0.74 * k, 0.20 * k),
            QtCore.QPointF(0.26 * k, 0.20 * k),
        ]
    )
    m.drawPolygon(ebene)


def _messen(m: QtGui.QPainter, k: float) -> None:
    """Eine Maßlinie mit Pfeilspitzen zwischen zwei Hilfslinien."""
    y = 0.5 * k
    m.drawLine(QtCore.QPointF(0.14 * k, 0.28 * k), QtCore.QPointF(0.14 * k, 0.72 * k))
    m.drawLine(QtCore.QPointF(0.86 * k, 0.28 * k), QtCore.QPointF(0.86 * k, 0.72 * k))
    m.drawLine(QtCore.QPointF(0.14 * k, y), QtCore.QPointF(0.86 * k, y))
    for seite in (0.14, 0.86):
        richtung = 1.0 if seite < 0.5 else -1.0
        x = seite * k
        m.drawLine(QtCore.QPointF(x, y), QtCore.QPointF(x + richtung * 0.12 * k, y - 0.07 * k))
        m.drawLine(QtCore.QPointF(x, y), QtCore.QPointF(x + richtung * 0.12 * k, y + 0.07 * k))


def _liste(m: QtGui.QPainter, k: float) -> None:
    """Drei Zeilen mit Punkten."""
    for i in range(3):
        y = (0.28 + 0.22 * i) * k
        m.drawEllipse(QtCore.QRectF(0.18 * k, y - 0.045 * k, 0.09 * k, 0.09 * k))
        m.drawLine(QtCore.QPointF(0.36 * k, y), QtCore.QPointF(0.84 * k, y))


def _lage(m: QtGui.QPainter, k: float) -> None:
    """Ein Bauteil auf einer gerasterten Bettfläche."""
    m.drawRect(QtCore.QRectF(0.30 * k, 0.22 * k, 0.40 * k, 0.40 * k))
    m.drawLine(QtCore.QPointF(0.10 * k, 0.72 * k), QtCore.QPointF(0.90 * k, 0.72 * k))
    for x in (0.18, 0.34, 0.50, 0.66, 0.82):
        m.drawLine(QtCore.QPointF(x * k, 0.72 * k), QtCore.QPointF((x - 0.06) * k, 0.84 * k))


def _uebernehmen(m: QtGui.QPainter, k: float) -> None:
    """Ein Wuerfelgitter -- die Voxelisierung."""
    for i in range(3):
        x = (0.18 + 0.22 * i) * k
        m.drawLine(QtCore.QPointF(x, 0.20 * k), QtCore.QPointF(x, 0.80 * k))
        y = (0.20 + 0.22 * i) * k
        m.drawLine(QtCore.QPointF(0.18 * k, y), QtCore.QPointF(0.84 * k, y))
    m.drawRect(QtCore.QRectF(0.18 * k, 0.20 * k, 0.66 * k, 0.60 * k))


def _generieren(m: QtGui.QPainter, k: float) -> None:
    """Ein Dreieck wie bei einer Wiedergabe."""
    weg = QtGui.QPainterPath()
    weg.moveTo(0.26 * k, 0.16 * k)
    weg.lineTo(0.84 * k, 0.5 * k)
    weg.lineTo(0.26 * k, 0.84 * k)
    weg.closeSubpath()
    m.fillPath(weg, m.pen().color())


def _pruefansicht(m: QtGui.QPainter, k: float) -> None:
    """Eine Lupe."""
    m.drawEllipse(QtCore.QRectF(0.16 * k, 0.16 * k, 0.48 * k, 0.48 * k))
    m.drawLine(QtCore.QPointF(0.60 * k, 0.60 * k), QtCore.QPointF(0.86 * k, 0.86 * k))


def _export(m: QtGui.QPainter, k: float) -> None:
    """Ein Pfeil aus einer Kiste heraus."""
    m.drawLine(QtCore.QPointF(0.16 * k, 0.60 * k), QtCore.QPointF(0.16 * k, 0.84 * k))
    m.drawLine(QtCore.QPointF(0.16 * k, 0.84 * k), QtCore.QPointF(0.84 * k, 0.84 * k))
    m.drawLine(QtCore.QPointF(0.84 * k, 0.84 * k), QtCore.QPointF(0.84 * k, 0.60 * k))
    m.drawLine(QtCore.QPointF(0.5 * k, 0.68 * k), QtCore.QPointF(0.5 * k, 0.14 * k))
    weg = QtGui.QPainterPath()
    weg.moveTo(0.5 * k, 0.10 * k)
    weg.lineTo(0.32 * k, 0.36 * k)
    weg.lineTo(0.68 * k, 0.36 * k)
    weg.closeSubpath()
    m.fillPath(weg, m.pen().color())


def _einstellungen(m: QtGui.QPainter, k: float) -> None:
    """Drei Schieberegler."""
    for i in range(3):
        y = (0.26 + 0.24 * i) * k
        m.drawLine(QtCore.QPointF(0.14 * k, y), QtCore.QPointF(0.86 * k, y))
        x = (0.30 + 0.22 * i) * k
        m.drawEllipse(QtCore.QRectF(x - 0.08 * k, y - 0.08 * k, 0.16 * k, 0.16 * k))


def _hilfe(m: QtGui.QPainter, k: float) -> None:
    """Ein Fragezeichen im Kreis."""
    m.drawEllipse(QtCore.QRectF(0.14 * k, 0.14 * k, 0.72 * k, 0.72 * k))
    schrift = m.font()
    # In Bildpunkten, nicht in Punkt: Punkt hängen an der Skalierung von Windows, und bei 150 %
    # sprengte das Fragezeichen seinen Kreis (Audit Paket C, Punkt 4).
    schrift.setPixelSize(max(1, round(0.46 * k)))
    schrift.setBold(True)
    m.setFont(schrift)
    m.drawText(QtCore.QRectF(0, 0, k, k), QtCore.Qt.AlignmentFlag.AlignCenter, "?")


def _discord(m: QtGui.QPainter, k: float) -> None:
    """Eine Sprechblase mit zwei Punkten."""
    blase = QtGui.QPainterPath()
    blase.addRoundedRect(QtCore.QRectF(0.14 * k, 0.20 * k, 0.72 * k, 0.50 * k), 0.14 * k, 0.14 * k)
    blase.moveTo(0.34 * k, 0.70 * k)
    blase.lineTo(0.28 * k, 0.86 * k)
    blase.lineTo(0.48 * k, 0.70 * k)
    m.drawPath(blase)
    for x in (0.36, 0.64):
        m.drawEllipse(QtCore.QRectF((x - 0.04) * k, 0.40 * k, 0.08 * k, 0.08 * k))


def _spenden(m: QtGui.QPainter, k: float) -> None:
    """Ein Herz."""
    herz = QtGui.QPainterPath()
    herz.moveTo(0.5 * k, 0.82 * k)
    herz.cubicTo(0.06 * k, 0.52 * k, 0.16 * k, 0.16 * k, 0.5 * k, 0.34 * k)
    herz.cubicTo(0.84 * k, 0.16 * k, 0.94 * k, 0.52 * k, 0.5 * k, 0.82 * k)
    m.drawPath(herz)


SYMBOLE: dict[str, object] = {
    "neu": _neu,
    "oeffnen": _oeffnen,
    "speichern": _speichern,
    "lager": _lager,
    "kraft": _kraft,
    "druck": _druck,
    "moment": _moment,
    "torsion": _torsion,
    "feder": _feder,
    "punktmasse": _punktmasse,
    "beschleunigung": _beschleunigung,
    "schwerkraft": _schwerkraft,
    "fliehkraft": _fliehkraft,
    "geschuetzt": _geschuetzt,
    "bettflaeche": _bettflaeche,
    "symmetrie_mitte": _symmetrie_mitte,
    "symmetrie_senkrecht": _symmetrie_senkrecht,
    "symmetrie_linie": _symmetrie_linie,
    "symmetrie_dreh": _symmetrie_dreh,
    "frequenzbereich": _frequenzbereich,
    "messen": _messen,
    "liste": _liste,
    "lage": _lage,
    "uebernehmen": _uebernehmen,
    "generieren": _generieren,
    "pruefansicht": _pruefansicht,
    "export": _export,
    "einstellungen": _einstellungen,
    "hilfe": _hilfe,
    "discord": _discord,
    "spenden": _spenden,
}
"""Die Zeichenvorschriften, jeweils in einem Quadrat der Kantenlänge `k`."""


def male_symbol(name: str, kante: int, farbe: str = STRICH, skala: float = 1.0) -> QtGui.QPixmap:
    """Zeichnet ein Symbol in ein quadratisches Bild.

    Args:
        name: Schluessel aus `SYMBOLE`.
        kante: Kantenlänge in Bildpunkten (logisch, bei `skala` 1).
        farbe: Strichfarbe.
        skala: Wie viele Gerätepunkte je Bildpunkt; 2 ist scharf bei 200 % Skalierung.

    Raises:
        KeyError: bei unbekanntem Namen.
    """
    if name not in SYMBOLE:
        raise KeyError(f"Es gibt kein Symbol '{name}'.")
    bild = QtGui.QPixmap(round(kante * skala), round(kante * skala))
    bild.setDevicePixelRatio(skala)
    bild.fill(QtCore.Qt.GlobalColor.transparent)
    maler = QtGui.QPainter(bild)
    try:
        maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        stift = QtGui.QPen(QtGui.QColor(farbe))
        stift.setWidthF(max(1.2, kante / 16.0))
        stift.setJoinStyle(QtCore.Qt.PenJoinStyle.RoundJoin)
        stift.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        maler.setPen(stift)
        maler.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        SYMBOLE[name](maler, float(kante))  # type: ignore[operator]
    finally:
        maler.end()
    return bild


# --------------------------------------------------------------------------- #
# Die Leiste als Widget
# --------------------------------------------------------------------------- #


def symbol(name: str, kante: int, farbe: str = STRICH) -> QtGui.QIcon:
    """Ein Symbol in einfacher und doppelter Auflösung; Qt nimmt das passende.

    Mit nur einem Bild in einfacher Auflösung wirkten alle Symbole bei 125 % bis 200 %
    Skalierung verwaschen (Audit Paket C, Punkt 4, 05.12.2026).
    """
    icon = QtGui.QIcon()
    for skala in (1.0, 2.0):
        icon.addPixmap(male_symbol(name, kante, farbe, skala))
    return icon


SYMBOLKANTE = 26
"""Kantenlänge der Symbole in Bildpunkten."""

MENUEKNOPF_MIN = 56
"""Kleinste Breite eines Knopfes mit Menü: Symbol und Pfeil stehen sonst übereinander."""


def baue_leiste(fenster) -> tuple[object, dict[str, object]]:
    """Baut die Befehlsleiste fuer ein Hauptfenster.

    Links stehen die Gruppen aus `ANORDNUNG_FEST_LINKS`, in der Mitte ein Reiter
    je Eintrag von `REITER`, rechts die aus `ANORDNUNG_FEST_RECHTS`. Jeder Knopf
    ruft die Methode, die sein `Befehl` nennt -- die Leiste rechnet nichts und
    weiss nichts ueber den Zustand des Fensters.

    Returns:
        Das Widget (mit den Attributen `reiterleiste`, der `QTabBar`, und `reihen`, der
        Knopfreihe je Gruppe) und die Knoepfe nach Kennung, damit das Fenster sie ein- und
        ausschalten kann. Befehle in einem Menü sind `QAction`, alle anderen `QToolButton`.

    Raises:
        KeyError: wenn die Anordnung eine Gruppe nennt, die es nicht gibt.
    """
    from PySide6 import QtWidgets

    from voxwerk.ui.qt.uebersetzen import uebersetze

    nach_name = {g.name: g for g in GRUPPEN}
    knoepfe: dict[str, object] = {}
    reihen: dict[str, QtWidgets.QHBoxLayout] = {}

    def gruppen_spalte(name: str) -> QtWidgets.QVBoxLayout:
        if name not in nach_name:
            raise KeyError(f"Die Leiste nennt die Gruppe '{name}', die es nicht gibt.")
        gruppe = nach_name[name]
        spalte = QtWidgets.QVBoxLayout()
        spalte.setSpacing(0)
        reihe = QtWidgets.QHBoxLayout()
        reihe.setSpacing(1)
        reihen[name] = reihe
        for befehl in gruppe.befehle:
            knopf = _knopf(befehl, fenster)
            knoepfe[befehl.kennung] = knopf
            if befehl.menue:
                knoepfe.update(_menue(befehl, knopf, fenster))
            reihe.addWidget(knopf)
        spalte.addLayout(reihe)

        # **Die Ueberschrift steht unter der Gruppe**, wie im Vorbild:
        # Sie ordnet, ohne sich vorzudraengen.
        schild = QtWidgets.QLabel(uebersetze(gruppe.name))
        schild.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        schild.setProperty("rolle", "hinweis")
        spalte.addWidget(schild)
        return spalte

    def strich() -> QtWidgets.QFrame:
        s = QtWidgets.QFrame()
        s.setFrameShape(QtWidgets.QFrame.Shape.VLine)
        s.setFrameShadow(QtWidgets.QFrame.Shadow.Plain)
        s.setStyleSheet(f"color: {FARBEN['rand']};")  # flacher Trenner statt 3D-Kerbe
        return s

    leiste = QtWidgets.QWidget()
    leiste.setObjectName("befehlsleiste")
    waagerecht = QtWidgets.QHBoxLayout(leiste)
    waagerecht.setContentsMargins(6, 2, 6, 2)
    waagerecht.setSpacing(2)

    for name in ANORDNUNG_FEST_LINKS:
        waagerecht.addLayout(gruppen_spalte(name))
    waagerecht.addWidget(strich())

    # Die Mitte: Reiterleiste ueber den Gruppen des gewaehlten Reiters.
    mitte = QtWidgets.QVBoxLayout()
    mitte.setSpacing(0)
    reiterleiste = QtWidgets.QTabBar()
    reiterleiste.setDrawBase(False)
    reiterleiste.setExpanding(False)
    reiterleiste.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
    seiten = QtWidgets.QStackedWidget()
    for reiter, gruppen in REITER:
        reiterleiste.addTab(uebersetze(reiter))
        seite = QtWidgets.QWidget()
        zeile = QtWidgets.QHBoxLayout(seite)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(2)
        for nummer, name in enumerate(gruppen):
            if nummer:
                zeile.addWidget(strich())
            zeile.addLayout(gruppen_spalte(name))
        zeile.addStretch(1)
        seiten.addWidget(seite)

    def zeige_seite(index: int) -> None:
        # Ein Stapel ist so breit wie seine breiteste Seite: Im Reiter Rechnen erschien der
        # Rollbalken, weil Vorbereiten nicht passte. Verdeckte Seiten zählen nur zur Höhe.
        art = QtWidgets.QSizePolicy.Policy
        for i in range(seiten.count()):
            waagrecht = art.Preferred if i == index else art.Ignored
            seiten.widget(i).setSizePolicy(waagrecht, art.Preferred)
        seiten.setCurrentIndex(index)

    reiterleiste.currentChanged.connect(zeige_seite)
    zeige_seite(reiterleiste.currentIndex())
    mitte.addWidget(reiterleiste, 0, QtCore.Qt.AlignmentFlag.AlignLeft)
    mitte.addWidget(seiten)
    waagerecht.addLayout(mitte)

    waagerecht.addStretch(1)
    waagerecht.addWidget(strich())
    for name in ANORDNUNG_FEST_RECHTS:
        waagerecht.addLayout(gruppen_spalte(name))

    # **Die Hoehe ist fest.** Ohne diese Zeile teilte das Fenster den freien Platz
    # zwischen Leiste und 3D-Ansicht auf: Mit dem Reiter-Stapel wurde die Leiste
    # 447 px hoch statt 86 px (Nutzer, 23.11.2026).
    leiste.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)
    leiste.reiterleiste = reiterleiste  # type: ignore[attr-defined]
    leiste.reihen = reihen  # type: ignore[attr-defined]
    return leiste, knoepfe


def _knopf(befehl: Befehl, fenster):
    """Ein Knopf mit Symbol oben und Beschriftung darunter."""
    from PySide6 import QtWidgets

    from voxwerk.ui.qt.uebersetzen import uebersetze

    knopf = QtWidgets.QToolButton()
    knopf.setObjectName(befehl.kennung)
    knopf.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    knopf.setIcon(symbol(befehl.symbol, SYMBOLKANTE, befehl.farbe))
    knopf.setIconSize(QtCore.QSize(SYMBOLKANTE, SYMBOLKANTE))
    knopf.setText(uebersetze(befehl.beschriftung))
    knopf.setToolTip(uebersetze(befehl.hinweis))
    knopf.setAutoRaise(True)
    knopf.setCheckable(befehl.schaltet)
    if befehl.menue:
        knopf.setMinimumWidth(MENUEKNOPF_MIN)
    else:
        knopf.clicked.connect(_ziel(befehl, fenster))
    return knopf


def _ziel(befehl: Befehl, fenster):
    """Die Methode des Fensters, die der Befehl nennt."""
    ziel = getattr(fenster, befehl.ruft, None)
    if ziel is None:
        raise AttributeError(
            f"Der Befehl '{befehl.kennung}' nennt die Methode '{befehl.ruft}', "
            "die es am Fenster nicht gibt."
        )
    return ziel


def _menue(befehl: Befehl, knopf, fenster) -> dict[str, QtGui.QAction]:
    """Hängt das Menü an den Knopf; rasten Einträge ein, zeigt der Knopf es mit an."""
    from PySide6 import QtWidgets

    from voxwerk.ui.qt.uebersetzen import uebersetze

    menue = QtWidgets.QMenu(knopf)
    menue.setToolTipsVisible(True)
    aktionen: dict[str, QtGui.QAction] = {}
    for eintrag in befehl.menue:
        aktion = QtGui.QAction(
            symbol(eintrag.symbol, SYMBOLKANTE, eintrag.farbe),
            uebersetze(eintrag.beschriftung),
            menue,
        )
        aktion.setToolTip(uebersetze(eintrag.hinweis))
        aktion.setCheckable(eintrag.schaltet)
        aktion.triggered.connect(_ziel(eintrag, fenster))
        menue.addAction(aktion)
        aktionen[eintrag.kennung] = aktion
    knopf.setMenu(menue)
    knopf.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
    if any(eintrag.schaltet for eintrag in befehl.menue):
        knopf.setCheckable(True)

        def zeige_stand(*_args) -> None:
            knopf.setChecked(any(a.isChecked() for a in aktionen.values()))

        for aktion in aktionen.values():
            aktion.toggled.connect(zeige_stand)
        # Die Leertaste schaltet einen einrastenden Knopf um, ohne dass etwas gewählt ist.
        knopf.clicked.connect(zeige_stand)
    return aktionen
