"""Lager und Kräfte als Liste -- ändern und löschen.

Markieren konnte die Oberfläche; was einmal markiert war, blieb aber
stehen. Wer einen Betrag korrigieren oder eine Kraft wieder loswerden
wollte, musste die Konfigurationsdatei öffnen. Das war die Lücke: Die
GUI legte an und nahm nie etwas zurück.

**Was hier qt-frei entschieden wird:** welche Angaben eine Zeile trägt,
was beim Übernehmen geprüft wird und was dabei **erhalten** bleiben
muss. Die Tabelle darüber zeichnet das nur ab.

## Was eine Zeile nicht zeigt und trotzdem behält

Eine Kraft trägt mehr, als in der Liste steht: ein Moment, eine
Verteilung (`gleichmaessig` oder `bolzenpressung`) und ihre
Auswahlgeometrie. Nichts davon lässt sich in der Liste ändern -- aber
alles davon **bleibt**. Eine Oberfläche, die beim Ändern des Betrags
stillschweigend ein Moment auf null setzt, wäre schlimmer als eine, die
das Ändern gar nicht erst anbietet.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from strukturoptimierer.config.lesen import Konfiguration, KraftAngabe, LagerAngabe

ARTEN: tuple[str, ...] = ("lager", "kraft")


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
    quelle: LagerAngabe | KraftAngabe
    lastfall: int | None = None
    kraft_N: np.ndarray | None = None

    @property
    def ist_kraft(self) -> bool:
        return self.art == "kraft"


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

    for zeile in zeilen:
        name = zeile.name.strip()
        if not name:
            raise ValueError("Jede Zeile braucht einen Namen; eine ist leer.")
        if zeile.art not in ARTEN:
            raise ValueError(f"Unbekannte Art '{zeile.art}'. Möglich sind: {', '.join(ARTEN)}.")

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

    # Konzept: "Lastfaelle sind fortlaufend nummeriert". Der Leser lehnt
    # eine Luecke ab; sie hier durchzulassen hiesse, eine Datei zu
    # schreiben, die das eigene Programm nicht mehr oeffnet.
    nummern = sorted({k.lastfall for k in kraefte})
    if nummern and nummern != list(range(1, len(nummern) + 1)):
        raise ValueError(
            f"Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, angegeben sind "
            f"{nummern}. Es fehlt mindestens eine Nummer dazwischen."
        )

    return replace(konfiguration, lager=tuple(lager), kraefte=tuple(kraefte))


def _pruefe_namen(namen: list[str], was: str) -> None:
    doppelt = sorted({name for name in namen if namen.count(name) > 1})
    if doppelt:
        raise ValueError(
            f"Zwei {was} tragen denselben Namen: {', '.join(doppelt)}. "
            "Die Namen stehen in der Datei und im Bericht; doppelt wäre nicht "
            "zu unterscheiden, welcher gemeint ist."
        )
