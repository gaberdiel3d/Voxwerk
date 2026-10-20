"""Lager, Kräfte und geschützte Bereiche als Liste.

Markieren konnte die Oberfläche; was einmal markiert war, blieb aber
stehen. Wer einen Betrag korrigieren oder eine Kraft wieder loswerden
wollte, musste die Konfigurationsdatei öffnen. Das war die Lücke: Die
GUI legte an und nahm nie etwas zurück.

**Was hier qt-frei entschieden wird:** welche Angaben eine Zeile trägt,
was beim Übernehmen geprüft wird und was dabei **erhalten** bleiben
muss. Die Tabelle darüber zeichnet das nur ab.

## Was sich ändern lässt und was nicht

Bei einer Kraft die Richtung, der Betrag und der Lastfall; bei allem
der Name. **Die Auswahlgeometrie nicht** -- wer das Loch wechseln will,
markiert neu; eine Mitte in Zahlen zu verstellen, ohne sie zu sehen,
wäre Raten. Bei einem geschützten Bereich ist deshalb nur der
**Offset** änderbar (siehe `OFFSET_BEDEUTUNG`): Er ist die eine Zahl,
die nicht aus der Geometrie kommt, sondern vom Nutzer.

## Was eine Zeile nicht zeigt und trotzdem behält

Eine Kraft trägt mehr, als in der Liste steht: ein Moment, eine
Verteilung (`gleichmaessig` oder `bolzenpressung`) und ihre
Auswahlgeometrie. Nichts davon lässt sich in der Liste ändern -- aber
alles davon **bleibt**. Eine Oberfläche, die beim Ändern des Betrags
stillschweigend ein Moment auf null setzt, wäre schlimmer als eine, die
das Ändern gar nicht erst anbietet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from strukturoptimierer.config.lesen import (
    GeschuetztAngabe,
    Konfiguration,
    KraftAngabe,
    LagerAngabe,
)

ARTEN: tuple[str, ...] = ("lager", "kraft", "geschuetzt")

OFFSET_BEDEUTUNG: dict[str, str] = {
    "hohlzylinder": "Wandstärke: außen minus innen",
    "zylinder": "Radius",
    "quader": "Dicke quer zur Fläche",
}
"""Was der **Offset** je Auswahlart bedeutet.

Ein geschützter Bereich entsteht aus einer Fläche plus einer Zahl, und
in der Liste soll genau diese Zahl zu ändern sein. Welche Größe sie
betrifft, hängt an der Form: Beim Loch wächst der äußere Radius, beim
Zapfen der Radius selbst, bei einer Fläche die Dicke quer dazu. Die
Geometrie darunter -- Mitte, Achse, Ausdehnung -- bleibt, wie sie
angeklickt wurde; wer die ändern will, markiert neu.
"""


@dataclass
class Zeile:
    """Ein Lager oder eine Kraft, wie die Liste sie zeigt.

    `quelle` ist der ursprüngliche Eintrag. Er wird beim Übernehmen
    abgewandelt und nicht neu gebaut -- so bleibt erhalten, was die
    Liste nicht zeigt (Auswahl, Moment, Verteilung).
    """

    art: str
    name: str
    beschreibung: str
    quelle: LagerAngabe | KraftAngabe | GeschuetztAngabe
    lastfall: int | None = None
    kraft_N: np.ndarray | None = None
    offset_mm: float | None = None
    """Nur bei geschützten Bereichen, und nur bei den Formen aus
    `OFFSET_BEDEUTUNG`. `None` heißt: nicht aenderbar."""

    @property
    def ist_kraft(self) -> bool:
        return self.art == "kraft"

    @property
    def ist_zone(self) -> bool:
        return self.art == "geschuetzt"


def _zahl(wert: float, stellen: int = 2) -> str:
    """Eine Zahl so, wie die Drehfelder daneben sie schreiben.

    Qt setzt in seinen Feldern das Dezimalzeichen der Sprache; ein
    "2.50 mm" neben "0,00 N" sieht aus wie ein Fehler.
    """
    from strukturoptimierer.ui.sprache import sprache

    text = f"{wert:.{stellen}f}"
    return text.replace(".", ",") if sprache() == "de" else text


def beschreibe_auswahl(angabe) -> str:
    """Die Auswahlgeometrie in einem kurzen Satz.

    Sie steht in der Liste nur zum Wiedererkennen: Welches Loch, welche
    Fläche. Geändert wird sie dort nicht -- dafür klickt man neu.
    """
    w = angabe.werte

    def punkt(schluessel: str) -> str:
        p = np.asarray(w[schluessel], dtype=float)
        return "(" + ", ".join(_zahl(x, 1) for x in p) + ")"

    if angabe.art == "zylinder":
        return f"Zylinder r = {_zahl(w['radius_mm'])} mm um {punkt('mittelpunkt_mm')}"
    if angabe.art == "hohlzylinder":
        return (
            f"Hohlzylinder {_zahl(w['innen_radius_mm'])} bis {_zahl(w['aussen_radius_mm'])} mm "
            f"um {punkt('mittelpunkt_mm')}"
        )
    if angabe.art == "quader":
        if "kanten_mm" in w:
            kanten = np.asarray(w["kanten_mm"], dtype=float)
            masse = " x ".join(_zahl(k, 1) for k in kanten)
            return f"Quader {masse} mm um {punkt('mittelpunkt_mm')}"
        return f"Quader {punkt('unten_mm')} bis {punkt('oben_mm')}"
    if angabe.art == "ebene":
        return f"Ebene durch {punkt('punkt_mm')}, Normale {punkt('normale')}"
    if angabe.art == "markerdatei":
        return f"Markerdatei {w['datei']}"
    return angabe.art


def offset_von(angabe) -> float | None:
    """Die Zahl, die beim Anlegen der Offset war -- oder None.

    Siehe `OFFSET_BEDEUTUNG`. Formen ohne eine solche Zahl (eine
    Markerdatei etwa) geben None zurück; sie lassen sich löschen, aber
    nicht verstellen.
    """
    if angabe.art == "hohlzylinder":
        return float(angabe.werte["aussen_radius_mm"]) - float(angabe.werte["innen_radius_mm"])
    if angabe.art == "zylinder":
        return float(angabe.werte["radius_mm"])
    if angabe.art == "quader" and "kanten_mm" in angabe.werte:
        return float(np.asarray(angabe.werte["kanten_mm"], dtype=float)[2])
    return None


def mit_offset(angabe, offset_mm: float):
    """Dieselbe Auswahl mit geändertem Offset.

    Geändert wird **genau eine** Zahl; Mitte, Achse und Ausdehnung
    bleiben. Ein neuer Wert, der die Form unmöglich machte (ein äußerer
    Radius unter dem inneren), wird abgelehnt statt stillschweigend
    gerade gebogen.

    Raises:
        ValueError: bei einem Offset, der keiner ist, oder einer Form
            ohne Offset.
    """
    if not math.isfinite(offset_mm) or offset_mm <= 0.0:
        raise ValueError(
            f"Der Offset muss größer als null sein, angegeben ist {offset_mm}. "
            "Eine Zone ohne Dicke umschließt kein einziges Element."
        )
    werte = dict(angabe.werte)
    if angabe.art == "hohlzylinder":
        werte["aussen_radius_mm"] = float(werte["innen_radius_mm"]) + float(offset_mm)
    elif angabe.art == "zylinder":
        werte["radius_mm"] = float(offset_mm)
    elif angabe.art == "quader" and "kanten_mm" in werte:
        kanten = np.asarray(werte["kanten_mm"], dtype=float).copy()
        kanten[2] = float(offset_mm)
        werte["kanten_mm"] = kanten
    else:
        raise ValueError(
            f"Eine Auswahl der Art '{angabe.art}' hat keinen Offset, der sich in der "
            "Liste ändern ließe. Lösche sie und markiere neu."
        )
    return replace(angabe, werte=werte)


def zeilen_aus(konfiguration: Konfiguration) -> list[Zeile]:
    """Alle Lager und Kräfte, in der Reihenfolge der Datei."""
    liste = [
        Zeile(
            art="lager",
            name=lager.name,
            beschreibung=beschreibe_auswahl(lager.auswahl),
            quelle=lager,
        )
        for lager in konfiguration.lager
    ]
    liste.extend(
        Zeile(
            art="kraft",
            name=kraft.name,
            beschreibung=beschreibe_auswahl(kraft.auswahl),
            quelle=kraft,
            lastfall=kraft.lastfall,
            kraft_N=np.asarray(kraft.kraft_N, dtype=float).copy(),
        )
        for kraft in konfiguration.kraefte
    )
    liste.extend(
        Zeile(
            art="geschuetzt",
            name=zone.name,
            beschreibung=beschreibe_auswahl(zone.auswahl),
            quelle=zone,
            offset_mm=offset_von(zone.auswahl),
        )
        for zone in konfiguration.geschuetzt
    )
    return liste


def uebernimm(konfiguration: Konfiguration, zeilen: list[Zeile]) -> Konfiguration:
    """Baut die Konfiguration aus den Zeilen neu.

    Was nicht in der Liste steht, ist gelöscht. Alles andere behält,
    was die Liste nicht zeigt.

    Raises:
        ValueError: bei einem leeren oder doppelten Namen, einem
            Lastfall unter 1, einer Lücke in der Nummerierung oder einer
            Kraft ohne Betrag. Die Prüfung läuft **hier** und nicht erst
            beim Schreiben der Datei: Eine Oberfläche, die eine
            unlesbare Datei erzeugt, wäre die unangenehmste Art,
            Eingaben abzulehnen.
    """
    lager: list[LagerAngabe] = []
    kraefte: list[KraftAngabe] = []
    zonen: list[GeschuetztAngabe] = []

    for zeile in zeilen:
        name = zeile.name.strip()
        if not name:
            raise ValueError("Jede Zeile braucht einen Namen; eine ist leer.")
        if zeile.art not in ARTEN:
            raise ValueError(f"Unbekannte Art '{zeile.art}'. Möglich sind: {', '.join(ARTEN)}.")

        if zeile.ist_zone:
            auswahl = zeile.quelle.auswahl
            alt = offset_von(auswahl)
            if zeile.offset_mm is not None and alt is not None and zeile.offset_mm != alt:
                auswahl = mit_offset(auswahl, zeile.offset_mm)
            zonen.append(replace(zeile.quelle, name=name, auswahl=auswahl))
            continue

        if not zeile.ist_kraft:
            lager.append(replace(zeile.quelle, name=name))
            continue

        if zeile.lastfall is None or zeile.lastfall < 1:
            raise ValueError(
                f"Die Kraft '{name}' braucht einen Lastfall ab 1, angegeben ist {zeile.lastfall}."
            )
        kraft = np.asarray(zeile.kraft_N, dtype=float)
        if kraft.shape != (3,) or not np.all(np.isfinite(kraft)):
            raise ValueError(f"Die Kraft '{name}' braucht drei endliche Zahlen in N.")
        if not np.any(kraft):
            raise ValueError(
                f"Die Kraft '{name}' ist null. Ein Lastfall ohne Last verschiebt nichts "
                "und macht den Festigkeitsnachweis wertlos -- lösche die Zeile, wenn sie "
                "nicht mehr gebraucht wird."
            )
        kraefte.append(
            replace(zeile.quelle, name=name, lastfall=int(zeile.lastfall), kraft_N=kraft)
        )

    _pruefe_namen([x.name for x in lager], "Lager")
    _pruefe_namen([x.name for x in kraefte], "Kräfte")
    _pruefe_namen([x.name for x in zonen], "geschützte Bereiche")

    # Konzept: "Lastfaelle sind fortlaufend nummeriert". Der Leser lehnt
    # eine Luecke ab; sie hier durchzulassen hiesse, eine Datei zu
    # schreiben, die das eigene Programm nicht mehr oeffnet.
    nummern = sorted({k.lastfall for k in kraefte})
    if nummern and nummern != list(range(1, len(nummern) + 1)):
        raise ValueError(
            f"Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, angegeben sind "
            f"{nummern}. Es fehlt mindestens eine Nummer dazwischen."
        )

    return replace(
        konfiguration,
        lager=tuple(lager),
        kraefte=tuple(kraefte),
        geschuetzt=tuple(zonen),
    )


def _pruefe_namen(namen: list[str], was: str) -> None:
    doppelt = sorted({name for name in namen if namen.count(name) > 1})
    if doppelt:
        raise ValueError(
            f"Zwei {was} tragen denselben Namen: {', '.join(doppelt)}. "
            "Die Namen stehen in der Datei und im Bericht; doppelt wäre nicht "
            "zu unterscheiden, welcher gemeint ist."
        )
