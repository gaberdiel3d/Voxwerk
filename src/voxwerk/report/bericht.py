# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Bericht als HTML.

Konzept, "Ausgabe": Der Bericht enthält Eingaben, Massen, Steifigkeit,
Festigkeit, Fertigung, Nachweis und Warnungen.

**Jeder Abschnitt erscheint, auch ohne Daten** -- ein Bericht, in dem ein
Abschnitt fehlt, sieht aus wie ein Bericht ohne Befund. Wer etwas nicht
uebergibt, bekommt den Abschnitt als offen ausgewiesen, und zwar **mit dem
Grund, der wirklich gilt**: "keine Netzpruefung uebergeben" und nicht "kommt
mit M5". Ein Hinweis auf einen fertigen Meilenstein schickt den Leser auf eine
falsche Spur; genau das stand hier, bis die Durchsicht nach M5 es fand.

**Der Festigkeitsabschnitt sagt, womit er zustande kam.** Er traegt die
Pruefung am binarisierten Ergebnis -- Auslastung als Bereich ueber die drei
Materialwerte, Ort und führende Mode -- und, wenn sie nicht hält, die
empfohlene geringere Reduktion. Es steht ausdruecklich da, dass die Bedingung
**nicht Teil der Optimierung** war: Sonst laese sich ein "hält" wie ein
Ergebnis, auf das hin optimiert wurde.

Dieser Absatz nannte bis zum 18.10.2026 einen Meilensteinstand ("Stand M6,
erste Haelfte") und war damit falsch, seit M6 fertig war. Ein Stand im
Fliesstext veraltet still -- deshalb steht hier jetzt, was der Code tut, und
keine Nummer (Lektion 43).

Der Bericht ist eine einzelne Datei ohne Verweise nach aussen. Er soll sich
weitergeben lassen, ohne dass ein Ordner mitwandert.
"""

from __future__ import annotations

import base64
import html
import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from voxwerk.manufacturing.ueberhang import ZONENSTUETZE_TOLERANZ
from voxwerk.postprocess.abdeckung import GRENZE_ANTEIL
from voxwerk.report.annahmen import annahmen_in_bericht
from voxwerk.ressourcen import NAME, logo_daten_uri

# Was ein Abschnitt sagt, der auf einen spaeteren Meilenstein wartet.
NOCH_NICHT = "noch nicht gerechnet"

PRUEFUNGEN = {
    "nachbearbeitung": "Nachbearbeitung",
    "netzpruefung": "Netzprüfung",
    "erreichbarkeit": "Lager und Kräfte am Netz",
    "bruecken": "Überhänge und Brücken",
    "mindestdicke": "Mindestdicke",
    "festigkeit": "Festigkeit am Voxelmodell",
    "netznachweis": "Festigkeit am fertigen Netz",
    "knicken": "Knicken",
    "verformung": "Verformungsgrenze",
    "frequenzbereich": "Frequenzbereich",
}

ZUSTAENDE = {"nicht_ausfuehrbar": "nicht ausführbar", "nicht_angefordert": "nicht angefordert"}


@dataclass(frozen=True)
class Zeile:
    """Eine Zeile im Bericht: Bezeichnung, Wert, Anmerkung."""

    name: str
    wert: str
    anmerkung: str = ""


@dataclass
class Abschnitt:
    """Ein Abschnitt des Berichts."""

    titel: str
    zeilen: list[Zeile] = field(default_factory=list)
    hinweis: str = ""
    offen: bool = False
    """True heißt: Dieser Abschnitt braucht einen späteren Meilenstein."""
    bild_png: bytes | None = None
    """Ein Bild, das als Daten-URI in die Seite kommt (der Bericht bleibt eine Datei)."""


@dataclass
class Bericht:
    """Der ganze Bericht."""

    titel: str
    abschnitte: list[Abschnitt] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)
    erzeugt: str = ""

    def abschnitt(self, titel: str) -> Abschnitt:
        """Gibt den Abschnitt mit diesem Titel, oder legt ihn an."""
        for vorhanden in self.abschnitte:
            if vorhanden.titel == titel:
                return vorhanden
        neu = Abschnitt(titel=titel)
        self.abschnitte.append(neu)
        return neu


_STIL = """
:root { color-scheme: light dark; }
body { font-family: system-ui, sans-serif; line-height: 1.5; margin: 0 auto;
       max-width: 52rem; padding: 2rem 1rem; }
h1 { font-size: 1.6rem; margin-bottom: 0.2rem; }
table.kopf { width: auto; margin-top: 0; }
table.kopf td { border-bottom: 0; padding: 0 0.8rem 0 0; vertical-align: middle; }
h2 { font-size: 1.15rem; margin-top: 2rem; border-bottom: 1px solid rgba(136, 136, 136, 0.27);
     padding-bottom: 0.3rem; }
.erzeugt { color: #7a7a7a; font-size: 0.9rem; margin-top: 0; }
table { border-collapse: collapse; width: 100%; margin-top: 0.5rem; }
td, th { text-align: left; padding: 0.35rem 0.6rem; vertical-align: top;
         border-bottom: 1px solid rgba(136, 136, 136, 0.13); }
th { font-weight: 600; width: 34%; }
td.wert { font-variant-numeric: tabular-nums; width: 26%; }
td.anmerkung { color: #7a7a7a; }
.offen { color: #7a7a7a; font-style: italic; }
.warnung { background: rgba(255, 255, 187, 0.2); border-left: 4px solid #e8a33d;
           padding: 0.6rem 0.9rem; margin: 0.5rem 0; }
.hinweis { color: #7a7a7a; margin: 0.3rem 0 0; }
"""


def _tabelle(zeilen: list[Zeile]) -> str:
    """Die Tabelle eines Abschnitts.

    **Alle drei Spalten gehen durch den Katalog.** Bei Name und
    Anmerkung ist das selbstverständlich. Beim Wert war es zuerst
    nicht vorgesehen -- "125,66 g" heißt in jeder Sprache dasselbe.
    Es stehen dort aber auch ganze Sätze ("nicht angegeben", "wird
    im Lauf gemessen"), und die blieben sonst als einzige deutsch
    mitten im englischen Bericht stehen. Eine Zahl kann dabei nicht
    verloren gehen: `uebersetze` ersetzt nur, was wörtlich im
    Katalog steht, und Zahlen stehen dort nicht.
    """
    from voxwerk.ui.sprache import uebersetze

    if not zeilen:
        return ""
    # **Breiten und Abstände als Attribute**, nicht nur im Stil: Das Berichtsfenster des Programms
    # (`QTextBrowser`) übergeht `width` und `padding` aus CSS bei Tabellenzellen; jede Tabelle
    # bekam dort eigene Spalten, und die Texte klebten aneinander (Nutzer, 02.12.2026). Die
    # Attribute versteht es, und der Browser zeigt sie gleich an.
    teile = ['<table width="100%" cellspacing="0" cellpadding="5">']
    for zeile in zeilen:
        anmerkung = (
            f'<td class="anmerkung" width="40%">{html.escape(uebersetze(zeile.anmerkung))}</td>'
            if zeile.anmerkung
            else '<td width="40%"></td>'
        )
        teile.append(
            f'<tr><th width="34%" align="left">{html.escape(uebersetze(zeile.name))}</th>'
            f'<td class="wert" width="26%">{html.escape(uebersetze(zeile.wert))}</td>'
            f"{anmerkung}</tr>"
        )
    teile.append("</table>")
    return "\n".join(teile)


def als_html(bericht: Bericht) -> str:
    """Baut den Bericht als eigenstaendige HTML-Seite.

    **Uebersetzt wird hier, nicht beim Bauen des Berichts.** Ein
    `Abschnitt` traegt deutschen Text; welche Sprache ein Leser sieht,
    entscheidet sich erst beim Anzeigen. So bleibt der Bericht dieselbe
    Sache, gleich in welcher Sprache er herauskommt -- und die Engine
    muss von Sprachen nichts wissen.

    Ohne Eintrag im Katalog bleibt der deutsche Satz stehen; die
    Begruendung steht in `ui/sprache.py`.
    """
    from voxwerk.ui.sprache import sprache, uebersetze

    erzeugt = bericht.erzeugt or datetime.now().strftime("%d.%m.%Y %H:%M")
    titel = uebersetze(bericht.titel)
    teile = [
        "<!doctype html>",
        f'<html lang="{sprache()}">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{html.escape(titel)}</title>",
        f"<style>{_STIL}</style>",
        "</head>",
        "<body>",
        # Kopf: Logo (eingebettet, `ressourcen`) links, Überschrift rechts. Eine Tabelle statt
        # float/flex: So sieht es im Browser und im `QTextBrowser` des Programms gleich aus.
        '<table class="kopf"><tr>',
        f'<td class="logo"><img src="{logo_daten_uri()}" alt="{NAME}" width="48" height="48"></td>',
        "<td>",
        f"<h1>{html.escape(titel)}</h1>",
        f'<p class="erzeugt">{html.escape(uebersetze("Erzeugt am"))} {html.escape(erzeugt)}</p>',
        "</td></tr></table>",
    ]

    if bericht.warnungen:
        teile.append(f"<h2>{html.escape(uebersetze('Warnungen'))}</h2>")
        for warnung in bericht.warnungen:
            teile.append(f'<div class="warnung">{html.escape(uebersetze(warnung))}</div>')

    for abschnitt in bericht.abschnitte:
        teile.append(f"<h2>{html.escape(uebersetze(abschnitt.titel))}</h2>")
        if abschnitt.offen:
            hinweis = uebersetze(abschnitt.hinweis or NOCH_NICHT)
            teile.append(f'<p class="offen">{html.escape(hinweis)}</p>')
        elif abschnitt.hinweis:
            teile.append(f'<p class="hinweis">{html.escape(uebersetze(abschnitt.hinweis))}</p>')
        teile.append(_tabelle(abschnitt.zeilen))
        if abschnitt.bild_png is not None:
            daten = base64.b64encode(abschnitt.bild_png).decode("ascii")
            teile.append(
                f'<p><img src="data:image/png;base64,{daten}" alt="" style="max-width: 100%"></p>'
            )

    teile.extend(["</body>", "</html>", ""])
    return "\n".join(teile)


def schreibe_bericht(pfad: Path | str, bericht: Bericht) -> Path:
    """Schreibt den Bericht als HTML-Datei."""
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(als_html(bericht), encoding="utf-8")
    return ziel


# --------------------------------------------------------------------------- #
# Die Abschnitte, die es im Stand von M3 gibt
# --------------------------------------------------------------------------- #


def _zahl(wert: float, stellen: int = 3, einheit: str = "") -> str:
    """Eine Zahl mit dem eingestellten Trennzeichen.

    Sie stand hier fest auf deutschem Komma. Seit es die Einstellung
    gibt (`ui/zahlen.py`), folgt auch der Bericht ihr -- ein Bericht
    mit Kommas neben einer Oberflaeche mit Punkten waere derselbe
    Zahlendreher, vor dem die Einstellung schuetzen soll.
    """
    from voxwerk.ui.zahlen import zahl

    return zahl(wert, stellen, einheit)


def _anteil(wert: float) -> str:
    """Eine Abweichung in Prozent, mit dem **eingestellten** Dezimalzeichen.

    Hier stand bis zum 24.10.2026 ein hartes Komma. Das ging an der
    Einstellung vorbei, die es genau dafür gibt: In einem englischen
    Bericht stand dann "+58,12 %" neben "22.48 N*mm" -- derselbe
    Zahlendreher, vor dem die Einstellung schützen soll.

    Nicht über `zahl()`, weil das Vorzeichen stehen bleiben muss: Eine
    Abweichung ohne "+" oder "-" ist keine Abweichung.
    """
    from voxwerk.ui.zahlen import dezimal

    return f"{wert * 100:+.2f} %".replace(".", dezimal())


def _anteil_text(anteil: float) -> str:
    """Ein Flächenanteil (0..1) in Prozent, ohne eine echte Menge als "0,00 %" zu verstecken
    (Halter1, 02.12.2026: 10,4 mm2 zu dünne Fläche stand als "0,00 %" da)."""
    from voxwerk.ui.zahlen import dezimal

    if anteil <= 0.0:
        return "0 %"
    if anteil < 1e-4:
        return f"< 0{dezimal()}01 %"
    return f"{anteil * 100.0:.2f} %".replace(".", dezimal())


def _anteil_oder(wert: float | None, ersatz: str) -> str:
    """Eine fehlende Abweichung bleibt ein Satz, keine Null."""
    return ersatz if wert is None else _anteil(wert)


def _wert_oder(wert: float | None, stellen: int, ersatz: str) -> str:
    return ersatz if wert is None else _zahl(wert, stellen)


def _erreichbarkeit_in_bericht(bericht: Bericht, befunde) -> None:
    """Erreicht die Aufgabe das fertige Netz noch?

    **Die Frage entscheidet ueber alles andere.** Liegt die
    Lasteinleitung neben dem gedruckten Teil, gilt die ganze Rechnung
    fuer ein anderes Bauteil -- und das Voxelmodell sieht es nicht, weil
    dort die Lastknoten im Gitter weiterleben.
    """
    abschnitt = bericht.abschnitt("Lager und Kräfte am Netz")
    if not befunde:
        abschnitt.offen = True
        abschnitt.hinweis = f"{NOCH_NICHT} -- es wurde kein fertiges Netz geprüft."
        return

    abschnitt.hinweis = (
        "Abstand jeder Auswahl zum fertigen Bauteil. Die Optimierung rechnet "
        "auf dem Voxelgitter; ob das geglättete Netz die Lasteinleitung noch "
        "berührt, steht dort nicht."
    )
    for befund in befunde:
        abschnitt.zeilen.append(
            Zeile(
                f"{befund.art} '{befund.name}'",
                _zahl(befund.abstand_mm, 3, "mm"),
                "am Netz" if befund.erreicht else "**liegt neben dem Bauteil**",
            )
        )


def _abdeckung_in_bericht(bericht: Bericht, abdeckungen) -> None:
    """Wie viel jeder Lager- und Kraftfläche im Ergebnis noch an Material hängt.

    Nutzer (09.11.2026): Der Bericht soll ausweisen, wie viel der gewählten Fläche erhalten ist
    (nur Anzeige, kein automatischer Schutzring). Gemessen am Voxelmodell des Ergebnisses.
    """
    abschnitt = bericht.abschnitt("Lager und Kräfte im Ergebnis")
    if not abdeckungen:
        abschnitt.offen = True
        abschnitt.hinweis = f"{NOCH_NICHT} -- es wurde keine Abdeckung berechnet."
        return
    abschnitt.hinweis = (
        "Anteil der Knoten jeder Fläche, die im fertigen Teil an Material hängen "
        "(Voxelmodell, Dichte über der Schwelle oder geschützte Zone)."
    )
    for a in abdeckungen:
        anmerkung = f"{a.mit_material} von {a.knoten} Knoten"
        if a.anteil < GRENZE_ANTEIL:
            anmerkung += " -- **die Fläche liegt zum Teil frei**"
        abschnitt.zeilen.append(
            Zeile(f"{a.art} '{a.name}'", f"{a.anteil * 100.0:.0f} %", anmerkung)
        )


def _netznachweis_in_bericht(bericht: Bericht, nachweis) -> None:
    """Die unabhaengige Rechnung am fertigen Netz.

    Konzept, Ebene 3: "Nachweis am tatsaechlichen Bauteil". Sie ist die
    einzige Zahl im Bericht, die **nicht** mit dem Verfahren entstanden
    ist, mit dem optimiert wurde.
    """
    abschnitt = bericht.abschnitt("Nachweis am fertigen Netz")
    if nachweis is None:
        abschnitt.offen = True
        abschnitt.hinweis = f"{NOCH_NICHT} -- es wurde kein Nachweis übergeben."
        return
    if not nachweis.gelaufen:
        abschnitt.offen = True
        abschnitt.hinweis = f"Für das fertige Netz liegt kein Nachweis vor. Grund: {nachweis.grund}"
        return

    from voxwerk.validation.am_netz import VORSCHRIFT_UNGEEICHT

    abschnitt.hinweis = (
        "Quadratische Tetraeder auf dem geglätteten, geschnittenen Netz -- "
        "andere Diskretisierung und andere Geometrie als die Optimierung, "
        "derselbe Werkstoff und dieselben Auswahlobjekte. " + VORSCHRIFT_UNGEEICHT
    )
    from voxwerk.validation.am_netz import OHNE_VERGLEICH

    # **Drei Modelle, drei Zeilen.** Eine einzige Prozentzahl zwischen
    # grauem Entwurf und fertigem Netz vermischte Strafexponent,
    # Binarisierung, Glättung und CAD-Schnitt zu einem Wert.
    abschnitt.zeilen.append(
        Zeile(
            "Nachgiebigkeit Entwurf",
            _wert_oder(nachweis.nachgiebigkeit_entwurf, 4, OHNE_VERGLEICH),
            "das graue Optimierungsmodell mit Strafexponent -- **kein "
            "Vergleichswert**, nur zur Einordnung",
        )
    )
    abschnitt.zeilen.append(
        Zeile(
            "Nachgiebigkeit",
            f"{_wert_oder(nachweis.nachgiebigkeit_voxel, 4, OHNE_VERGLEICH)} -> "
            f"{_zahl(nachweis.nachgiebigkeit_netz, 4, 'N*mm')}",
            f"{_anteil_oder(nachweis.abweichung_nachgiebigkeit, OHNE_VERGLEICH)} gegenüber "
            "dem binarisierten Voxelmodell. Ein positiver Wert bedeutet, dass das fertige "
            "Netz unter denselben Lasten stärker nachgibt.",
        )
    )
    abschnitt.zeilen.append(
        Zeile(
            "Auslastung",
            f"{_wert_oder(nachweis.auslastung_voxel, 4, OHNE_VERGLEICH)} -> "
            f"{_zahl(nachweis.auslastung_netz, 4)}",
            f"{_anteil_oder(nachweis.abweichung_auslastung, OHNE_VERGLEICH)} gegen das "
            "Voxelmodell; **entschieden wird am Netz** -- das ist, was gefertigt wird",
        )
    )
    je_lastfall = nachweis.auslastung_je_lastfall
    if any(name.endswith(")") for name, _ in je_lastfall):
        abschnitt.zeilen.extend(
            Zeile(f"Auslastung im Lastfall {name}", _zahl(wert, 4), "")
            for name, wert in je_lastfall
        )
    abschnitt.zeilen.append(
        Zeile(
            "Netz",
            f"{_zahl(nachweis.tetraeder, 0)} Tetraeder",
            f"{_zahl(nachweis.freiheitsgrade, 0)} Freiheitsgrade, Elementgröße "
            f"{_zahl(nachweis.elementgroesse_mm, 2, 'mm')}, "
            f"{_zahl(nachweis.sekunden, 1, 's')}",
        )
    )
    abschnitt.zeilen.append(
        Zeile(
            "Löser",
            nachweis.loeser or "nicht angegeben",
            nachweis.loeser_text,
        )
    )


def _geltend(wert: float) -> str:
    """Drei geltende Ziffern ohne Exponent: Verformungen reichen von Mikrometern bis Zentimetern."""
    betrag = abs(wert)
    if betrag < 5e-7:
        return _zahl(0.0, 0)
    stellen = min(6, max(0, 2 - math.floor(math.log10(betrag))))
    return _zahl(wert, stellen)


def laenge_text(wert_mm: float) -> str:
    return f"{_geltend(wert_mm)} mm"


def lagerkraft_text(wert_N: float) -> str:
    return f"{_geltend(wert_N)} N"


def _dreier(werte, einheit: str) -> str:
    """Drei Komponenten; was gegen die größte verschwindet, steht als 0 da (Rundung des Lösers)."""
    groesste = max(abs(w) for w in werte)
    texte = [_geltend(w if abs(w) > 1e-4 * groesste else 0.0) for w in werte]
    return f"x {texte[0]}, y {texte[1]}, z {texte[2]} {einheit}"


def ort_text(ort_mm) -> str:
    werte = ", ".join(f"{a} {_zahl(w, 1)}" for a, w in zip("xyz", ort_mm, strict=True))
    return f"Ort {werte} mm"


SCHIEF_HINWEIS = (
    "Klemmt dadurch der Bolzen oder trägt nur noch ein Ende, ein Moment quer zur Bohrung als "
    "eigenen Lastfall angeben oder weniger Gewicht einsparen."
)


def winkel_text(wert_grad: float) -> str:
    return f"{_geltend(wert_grad)}°"


def schiefstellung_text(s) -> str:
    """Was der Winkel an den Enden der Bohrung ausmacht, mit Hinweis, wenn er deutlich ist."""
    text = (
        f"Die Enden verschieben sich um {laenge_text(s.versatz_mm)} gegeneinander, bei "
        f"{laenge_text(s.laenge_mm)} Länge"
    )
    return f"{text}. {SCHIEF_HINWEIS}" if s.deutlich else text


GRENZEN_VERFORMUNG = (
    "Aus dem Nachweis am fertigen Netz, in CAD-Koordinaten. Gilt für kurze Belastung bei "
    "Raumtemperatur; unter Dauerlast oder Wärme gibt Kunststoff weiter nach. Die Lager sind starr "
    "angenommen und die Vorspannung von Schrauben ist nicht enthalten: Geben Schrauben oder "
    "Gegenstück nach, ist die Verformung größer, und die Kräfte verteilen sich anders."
)


RICHTUNGSTEXT = {
    "alle": "in allen Richtungen",
    "kraft": "in Kraftrichtung",
    "x": "in X-Richtung",
    "y": "in Y-Richtung",
    "z": "in Z-Richtung",
}
"""Wie die Wahl der Richtung einer Verschiebungsgrenze heißt (`core.bewegung`)."""


def grenzwert_text(b, wert: float) -> str:
    """Ein Wert in der Einheit einer Grenze je Kraft (`validation.kraftgrenzen.Grenzbefund`)."""
    return laenge_text(wert) if b.einheit == "mm" else winkel_text(wert)


def kraftgrenze_zeile(b) -> Zeile:
    """Was eine Kraft gegen ihre eigene Grenze erreicht."""
    urteil = "eingehalten" if b.eingehalten else "nicht eingehalten"
    text = f"Grenze {grenzwert_text(b, b.grenze)}: {urteil}; im Lastfall {b.lastfall}"
    if b.einheit != "mm":
        return Zeile(f"Verdrehung von '{b.kraft}'", grenzwert_text(b, b.erreicht), text)
    return Zeile(
        f"Verschiebung von '{b.kraft}'",
        grenzwert_text(b, b.erreicht),
        f"{text}, gemessen {RICHTUNGSTEXT[b.richtung]}",
    )


def verformungsgrenze_text(v, grenze_mm: float) -> str:
    """Ob die größte Verschiebung an den Lastflächen die Grenze des Nutzers einhält."""
    urteil = "eingehalten" if v.an_lasten_mm <= grenze_mm else "nicht eingehalten"
    return f"Grenze {laenge_text(grenze_mm)}: {urteil}"


def _verformung_in_bericht(bericht: Bericht, nachweis, grenze_mm: float | None = None) -> None:
    """Größte Verformung je Lastfall, Schiefstellung je Bohrung und Kraft je Lagerstelle.

    Ein Urteil gibt es nur mit der Verformungsgrenze des Nutzers. Ohne Nachweis fehlt der
    Abschnitt; warum es keinen gibt, steht schon beim Nachweis.
    """
    if nachweis is None or not nachweis.gelaufen or not nachweis.verformungen:
        return
    from voxwerk.validation.kraftgrenzen import schlimmste_je_grenze

    abschnitt = bericht.abschnitt("Verformung und Lagerkräfte")
    abschnitt.hinweis = GRENZEN_VERFORMUNG
    for v in nachweis.verformungen:
        abschnitt.zeilen.append(
            Zeile(
                f"Größte Verformung im Lastfall {v.lastfall}",
                laenge_text(v.groesste_mm),
                ort_text(v.ort_mm),
            )
        )
    v = nachweis.verformung_an_lasten
    if grenze_mm is not None and v is not None:
        abschnitt.zeilen.append(
            Zeile(
                "Größte Verformung an den Lastflächen",
                laenge_text(v.an_lasten_mm),
                f"{verformungsgrenze_text(v, grenze_mm)}; {ort_text(v.ort_lasten_mm)}",
            )
        )
    abschnitt.zeilen.extend(
        kraftgrenze_zeile(b) for b in schlimmste_je_grenze(nachweis.grenzbefunde)
    )
    for s in nachweis.schiefstellungen:
        abschnitt.zeilen.append(
            Zeile(
                f"Schiefstellung der Bohrung '{s.stelle}' im Lastfall {s.lastfall}",
                winkel_text(s.winkel_grad),
                schiefstellung_text(s),
            )
        )
    if nachweis.lagerkraft_hinweis:
        abschnitt.zeilen.append(
            Zeile("Lagerkräfte", "nicht gerechnet", nachweis.lagerkraft_hinweis)
        )
        return
    for k in nachweis.lagerkraefte:
        richtung = _dreier(k.kraft_N, "N")
        if k.laengs_N is not None and k.quer_N is not None:
            richtung = (
                f"{richtung}; längs der Bohrung {lagerkraft_text(k.laengs_N)}, "
                f"quer dazu {lagerkraft_text(k.quer_N)}"
            )
        abschnitt.zeilen.append(
            Zeile(
                f"Kraft auf das Lager '{k.stelle}' im Lastfall {k.lastfall}",
                lagerkraft_text(k.betrag_N),
                richtung,
            )
        )
        abschnitt.zeilen.append(
            Zeile(
                "Moment um die Mitte der Lagerstelle",
                f"{_geltend(k.betrag_Nmm)} N*mm",
                _dreier(k.moment_Nmm, "N*mm"),
            )
        )
    if nachweis.lagerkraft_geteilt:
        abschnitt.zeilen.append(
            Zeile(
                "Hinweis",
                "Lagerstellen berühren sich",
                "Gemeinsame Punkte zählen bei der ersten Stelle. Die Summe stimmt, die Aufteilung "
                "zwischen diesen Stellen ist willkürlich.",
            )
        )


GRENZEN_RESONANZ = (
    "Frequenzen, in denen das fertige Bauteil mit seinen Lagern und Punktmassen von selbst "
    "schwingt. Regt etwas das Bauteil nahe einer dieser Frequenzen an, kann es sich aufschaukeln; "
    "wie stark, sagt diese Rechnung nicht, dafür braucht es die Dämpfung aus eigenen Tests. Die "
    "Lager sind starr angenommen: Geben Schrauben oder Gegenstück nach, liegen die echten "
    "Frequenzen tiefer. Der Massenanteil sagt, wie viel der Masse in einer Richtung mitschwingt."
)


def frequenz_text(wert_Hz: float) -> str:
    return f"{_zahl(wert_Hz, 1)} Hz"


def _bereichszeile(b) -> Zeile:
    """Ein Frequenzbereich (`core.frequenz.Bereichsbefund`) mit dem, was darin oder darunter
    liegt."""
    wert = "frei" if b.frei else "nicht frei" if b.darin_Hz else "nicht geprüft"
    if b.darin_Hz:
        text = "Darin schwingt das Bauteil mit: " + ", ".join(map(frequenz_text, b.darin_Hz))
    elif not b.vollstaendig:
        text = "Darunter liegen mehr Resonanzfrequenzen, als das Programm rechnet."
    elif b.darunter_Hz:
        text = (
            f"Darunter liegt eine Resonanzfrequenz bei {frequenz_text(b.darunter_Hz[-1])}. Ein "
            "Motor läuft beim Hochdrehen kurz durch sie hindurch."
        )
    else:
        text = ""
    from voxwerk.ui.zahlen import kurz as zahl_kurz

    von, bis = zahl_kurz(b.bereich.von_Hz), zahl_kurz(b.bereich.bis_Hz)
    return Zeile(f"{b.bereich.name}: {von} bis {bis} Hz", wert, text)


def _resonanz_in_bericht(bericht: Bericht, nachweis) -> None:
    """Die Resonanzfrequenzen (`validation/resonanz.py`), nur wenn sie verlangt waren.

    Ein Urteil gibt es nur über die Bereiche, die frei bleiben sollen.
    """
    if nachweis is None or not nachweis.gelaufen or nachweis.resonanz is None:
        return
    r = nachweis.resonanz
    abschnitt = bericht.abschnitt("Resonanzfrequenzen")
    if r.hinweis:
        abschnitt.zeilen.append(Zeile("Resonanzfrequenzen", "nicht gerechnet", r.hinweis))
        return
    abschnitt.hinweis = GRENZEN_RESONANZ
    abschnitt.zeilen.extend(_bereichszeile(b) for b in r.bereichsbefunde)
    for nummer, s in enumerate(r.schwingungen, start=1):
        anteile = ", ".join(
            f"{a} {_zahl(100.0 * w, 0)} %" for a, w in zip("xyz", s.massenanteil, strict=True)
        )
        abschnitt.zeilen.append(
            Zeile(f"Schwingung {nummer}", frequenz_text(s.frequenz_Hz), f"Massenanteil {anteile}")
        )
    abschnitt.zeilen.append(
        Zeile(
            "Schwingende Masse",
            f"{_zahl(r.bauteilmasse_g + r.punktmasse_g, 1)} g",
            f"Bauteil {_zahl(r.bauteilmasse_g, 1)} g, Punktmassen {_zahl(r.punktmasse_g, 1)} g",
        )
    )
    if r.bis_Hz:
        grenze = frequenz_text(r.bis_Hz)
        if r.schwingungen[0].frequenz_Hz > r.bis_Hz:
            wert, text = "keine", "Bis zur gewählten Grenze gibt es keine; gezeigt ist die nächste."
            if len(r.schwingungen) > 1:
                text = "Bis zur gewählten Grenze gibt es keine; gezeigt sind die nächsten."
        elif r.weitere:
            wert = "nicht alle gezeigt"
            text = "Gezeigt sind die 20 niedrigsten; darüber gibt es bis zur Grenze noch weitere."
        else:
            wert, text = "alle gezeigt", "Bis zur gewählten Grenze gibt es keine weiteren."
        abschnitt.zeilen.append(Zeile(f"Frequenzen bis {grenze}", wert, text))
    if r.starr:
        abschnitt.zeilen.append(
            Zeile(
                "Punktmasse verbindet starr",
                ", ".join(r.starr),
                "Das angeschraubte Teil hält hier alle seine Flächen zusammen. Gibt es nach, "
                "liegen die echten Frequenzen tiefer. Dünne Streben im Bauteil bleiben dünn.",
            )
        )
    if r.nur_gewicht:
        abschnitt.zeilen.append(
            Zeile(
                "Punktmasse wiegt nur",
                ", ".join(r.nur_gewicht),
                "Sie versteift das Bauteil nicht. Hält das angeschraubte Teil seine Flächen starr "
                "zusammen, liegen die echten Frequenzen höher; dafür gibt es bei der Punktmasse "
                "den Haken „Verbindet die Flächen starr“.",
            )
        )
    if r.bolzen_beidseitig:
        abschnitt.zeilen.append(
            Zeile(
                "Bolzenlager",
                "liegt ringsum an",
                "Für die Schwingungen hält der Bolzen auch auf Zug; mit Spiel liegen die echten "
                "Frequenzen tiefer.",
            )
        )


GRENZEN_KNICKEN = (
    "Der Knickfaktor sagt, beim Wievielfachen aller Lasten eines Lastfalls das fertige Bauteil "
    "seitlich wegknickt. Die Rechnung gilt für ein perfekt gerades Bauteil und kurze Belastung; "
    "gedruckte Teile sind nie ganz gerade und knicken früher, unter Dauerlast oder Wärme noch "
    "früher. Die Lager sind starr angenommen."
)


def knickfaktor_text(faktor: float | None) -> str:
    from voxwerk.validation.knicken import OFFEN_TEXT

    return OFFEN_TEXT if faktor is None else _geltend(faktor)


def knickhinweis(faktor: float | None) -> str:
    """Was der Faktor heißt; leer, wenn er unauffällig ist."""
    from voxwerk.validation.knicken import FAKTOR_GRENZE, FAKTOR_HINWEIS

    if faktor is None or faktor >= FAKTOR_HINWEIS:
        return ""
    if faktor < FAKTOR_GRENZE:
        return "Das Bauteil knickt schon unter der angegebenen Last."
    return "Wenig Abstand: Ein nicht ganz gerades Bauteil kann schon früher knicken."


def _knicken_in_bericht(bericht: Bericht, nachweis) -> None:
    """Knickfaktor je Lastfall (`validation/knicken.py`), nur wenn verlangt."""
    if nachweis is None or not nachweis.gelaufen or nachweis.knicken is None:
        return
    k = nachweis.knicken
    abschnitt = bericht.abschnitt("Knicken")
    if k.hinweis:
        abschnitt.zeilen.append(Zeile("Knicken", "nicht gerechnet", k.hinweis))
        return
    abschnitt.hinweis = GRENZEN_KNICKEN
    for fall in k.faelle:
        abschnitt.zeilen.append(
            Zeile(
                f"Knickfaktor im Lastfall {fall.lastfall}",
                knickfaktor_text(fall.faktor),
                knickhinweis(fall.faktor),
            )
        )
        if fall.ort_mm is not None:
            abschnitt.zeilen.append(
                Zeile("Weicht am stärksten aus", ort_text(fall.ort_mm), "siehe Ansicht „Knicken“")
            )


def _vorher_nachher_in_bericht(bericht: Bericht, werte: dict[str, float] | None) -> None:
    """Konzept, "Oberfläche": "Kennzahlen vorher und nachher".

    **Das Verhältnis ist die Aussage, nicht die beiden Zahlen.** Wer
    "2,5 g" und "1,1 g" nebeneinander sieht, teilt im Kopf; "44 % der
    Ausgangsmasse" sagt es. Und die Richtung gehoert dazu: Eine
    Nachgiebigkeit, die von 10 auf 30 steigt, liest sich wie eine
    Verschlechterung -- sie ist eine, nur eine gewollte, und ohne den
    Hinweis, dass weniger steifer heisst, kann das niemand einordnen.

    Bezug ist der **vollstaendig gefuellte Entwurfsraum ohne die leeren
    Zonen**: das Bauteil, das der Nutzer ohne Optimierung haette.

    Erwartete Schluessel: `masse_vorher_t`, `masse_nachher_t`,
    `nachgiebigkeit_vorher`, `nachgiebigkeit_nachher`,
    `auslastung_vorher`, `auslastung_nachher`. Jedes Paar steht fuer
    sich: Fehlt eines, faellt seine Zeile aus, und die anderen bleiben.
    Das ist kein Schoenheitsfehler -- die Festigkeitspruefung darf
    scheitern, ohne den Lauf mitzunehmen, und dann gibt es kein
    "nachher" fuer die Auslastung.
    """
    abschnitt = bericht.abschnitt("Vorher und nachher")
    if not werte:
        abschnitt.offen = True
        abschnitt.hinweis = (
            f"{NOCH_NICHT} -- die Vergleichswerte des vollständig gefüllten "
            "Entwurfsraums wurden nicht übergeben."
        )
        return

    abschnitt.hinweis = (
        "Bezug ist der **vollständig gefüllte Entwurfsraum ohne die leeren Zonen** "
        "-- das Bauteil, das ohne Optimierung entstanden wäre."
    )
    vorher_m = werte.get("masse_vorher_t")
    nachher_m = werte.get("masse_nachher_t")
    if vorher_m and nachher_m:
        anteil = 100.0 * nachher_m / vorher_m
        abschnitt.zeilen.append(
            Zeile(
                "Masse",
                f"{_zahl(vorher_m * 1e6, 3, 'g')} -> {_zahl(nachher_m * 1e6, 3, 'g')} "
                f"({_zahl(anteil, 1)} %)",
                "Anteil der Ausgangsmasse, die stehen geblieben ist",
            )
        )
    vorher_c = werte.get("nachgiebigkeit_vorher")
    nachher_c = werte.get("nachgiebigkeit_nachher")
    if vorher_c and nachher_c:
        faktor = nachher_c / vorher_c
        abschnitt.zeilen.append(
            Zeile(
                "Nachgiebigkeit",
                f"{_zahl(vorher_c, 4, 'N*mm')} -> {_zahl(nachher_c, 4, 'N*mm')} "
                f"({_zahl(faktor, 2)}-fach)",
                "Bei gleichen Lasten bedeutet eine geringere Nachgiebigkeit ein steiferes Bauteil.",
            )
        )
    # **Die dritte Kennzahl des Konzepts.** Sie hat keine Richtung wie die
    # Nachgiebigkeit, sondern eine **Grenze**: 1,0. Ohne sie ist "0,87"
    # keine Auskunft -- es kann beruhigend oder knapp heissen. Der Bereich
    # ueber die drei Materialwerte steht im Festigkeitsabschnitt; hier
    # stehen sechs Zahlen in einer Zeile nicht, das liest niemand.
    vorher_a = werte.get("auslastung_vorher")
    nachher_a = werte.get("auslastung_nachher")
    if vorher_a is not None and nachher_a is not None:
        abschnitt.zeilen.append(
            Zeile(
                "Auslastung",
                f"{_zahl(vorher_a, 3)} -> {_zahl(nachher_a, 3)}",
                "Die Grenze ist 1,0. Der erste Wert gilt für den vollständig gefüllten "
                "Entwurfsraum, der zweite für das optimierte Bauteil.",
            )
        )
    abschnitt.offen = not abschnitt.zeilen


def _urteil_in_bericht(bericht: Bericht, urteil) -> None:
    """Der Gesamtstatus, ganz oben.

    **"Fertig gerechnet" und "geprueft" sind zwei Dinge.** Der Bericht
    entsteht auch dann, wenn eine Pruefung gescheitert ist -- nach
    einem langen Lauf waere alles andere die schlechteste Antwort --,
    und genau deshalb muss dastehen, was davon wirklich geprueft wurde.
    """
    abschnitt = bericht.abschnitt("Urteil")
    if urteil is None:
        abschnitt.offen = True
        abschnitt.hinweis = f"{NOCH_NICHT} -- kein Urteil übergeben"
        return

    from voxwerk.urteil import BESTANDEN, NICHT_ANGEFORDERT

    abschnitt.hinweis = (
        f"**{urteil.urteil}.** Das sagt, was die Prüfungen dieses Programms gefunden "
        "haben -- nicht, ob das Bauteil hält. Die Modellannahmen weiter unten gelten "
        "für jede Zahl in diesem Bericht."
    )
    abschnitt.offen = urteil.rueckgabewert != 0
    for schritt in urteil.schritte:
        anmerkung = schritt.grund
        if schritt.zustand == NICHT_ANGEFORDERT:
            anmerkung = "abgewählt -- kein Mangel, aber auch keine Auskunft"
        elif schritt.zustand == BESTANDEN:
            anmerkung = "gelaufen, nichts gefunden"
        abschnitt.zeilen.append(
            Zeile(
                PRUEFUNGEN.get(schritt.name, schritt.name),
                ZUSTAENDE.get(schritt.zustand, schritt.zustand),
                anmerkung,
            )
        )


def _zulaessigkeit_in_bericht(bericht: Bericht, befund) -> None:
    """War der Entwurf beim Abbruch zulaessig?

    **Die feste Iterationsgrenze fragt nicht danach.** Volumen- und
    Festigkeitsbedingung werden deshalb gesondert ausgewiesen.
    """
    abschnitt = bericht.abschnitt("Zulässigkeit beim Abbruch")
    if befund is None:
        abschnitt.offen = True
        abschnitt.hinweis = f"{NOCH_NICHT} -- kein Befund übergeben"
        return

    abschnitt.hinweis = (
        "Die Tabelle zeigt, welche Nebenbedingungen bei der letzten Iteration eingehalten waren."
    )
    abschnitt.offen = not befund.zulaessig
    abschnitt.zeilen.append(
        Zeile(
            "Masse",
            _anteil(befund.massenabweichung),
            "gegen das Ziel" + ("" if befund.masse_eingehalten else " -- **nicht eingehalten**"),
        )
    )
    if befund.hoechste_bedingung is None:
        abschnitt.zeilen.append(
            Zeile("Festigkeitsbedingung", "nicht gestellt", "ohne Festigkeit optimiert")
        )
    else:
        abschnitt.zeilen.append(
            Zeile(
                "Festigkeitsbedingung",
                _zahl(befund.hoechste_bedingung, 3),
                "höchster Wert über die Lastfälle, Grenze 1,0"
                + ("" if befund.festigkeit_eingehalten else " -- **nicht eingehalten**"),
            )
        )
    zone = getattr(befund, "zonenstuetze", None)
    if zone is not None:
        abschnitt.zeilen.append(
            Zeile(
                "Stütze unter geschützten Zonen",
                _zahl(zone, 4),
                f"mittleres Defizit² höchstens {ZONENSTUETZE_TOLERANZ:g}"
                + ("" if befund.zonenstuetze_eingehalten else " -- **nicht eingehalten**"),
            )
        )
    abschnitt.zeilen.append(Zeile("Abbruchgrund", befund.abbruchgrund))


def _mindestgroesse_in_bericht(bericht: Bericht, umschaltung, text, robust) -> None:
    """Ob, wann und womit auf b1n umgeschaltet wurde, und die Volumina danach.

    **Auch ohne Umschaltung steht hier ein Satz** (Konzept: "Wird sie bis zum
    Ende nicht erreicht, ..., und der Bericht sagt es").
    """
    abschnitt = bericht.abschnitt("Mindestgröße (reduziert robuste Formulierung b1n)")
    if umschaltung is None:
        abschnitt.offen = True
        abschnitt.hinweis = "ohne die reduziert robuste Formulierung gerechnet"
        return
    abschnitt.hinweis = text or ""
    if umschaltung.zurueckgenommen is not None:
        abschnitt.zeilen.append(
            Zeile(
                "Umschaltung",
                f"Iteration {umschaltung.iteration}, zurückgenommen in Iteration "
                f"{umschaltung.zurueckgenommen}",
                "Lastweg im erodierten Entwurf gerissen; danach Kette ohne b1n",
            )
        )
        return
    if not umschaltung.umgeschaltet:
        abschnitt.zeilen.append(Zeile("Umschaltung", "nicht erreicht", "Kette ohne b1n"))
        return
    abschnitt.zeilen.extend(
        [
            Zeile("Umschaltung", f"Iteration {umschaltung.iteration}", "erste Iteration mit b1n"),
            Zeile(
                "Grauanteil bei der Umschaltung",
                _zahl(umschaltung.grauanteil, 3),
                "der Iteration davor, gedruckte Dichte vor der Zonenmaske",
            ),
        ]
    )
    if umschaltung.ausgesetzt:
        abschnitt.zeilen.append(
            Zeile(
                "Ohne b1n nach der Umschaltung",
                f"{umschaltung.ausgesetzt} Iterationen",
                "Lastweg im erodierten Entwurf gerissen; danach jeweils neu versucht",
            )
        )
    if robust is None:
        return
    abschnitt.zeilen.extend(
        [
            Zeile("Schranke V*_dil", _zahl(robust.schranke_dil, 4), "letzte Iteration"),
            Zeile(
                "V_dil ohne Überhangfilter",
                _zahl(robust.v_dil, 4),
                "dilatierter Entwurf, wie in der Schleife gehalten",
            ),
            Zeile(
                "V_dil mit Überhangfilter",
                _zahl(robust.v_dil_exakt, 4),
                "genaues Volumen des dilatierten Entwurfs, nur ausgewiesen",
            ),
            Zeile(
                "Abweichung der Näherung",
                _anteil(robust.abweichung_v_dil),
                "ohne gegen mit Überhangfilter [A]",
            ),
            Zeile("V gedruckter Entwurf", _zahl(robust.v_int, 4), "mittlerer Entwurf, eta 0,5"),
            Zeile(
                "Nachgiebigkeit erodierter Entwurf",
                _zahl(robust.nachgiebigkeit_erodiert, 4, "N*mm"),
                "Zielfunktion von b1n",
            ),
            Zeile(
                "Nachgiebigkeit gedruckter Entwurf",
                _zahl(robust.nachgiebigkeit_gedruckt, 4, "N*mm"),
                (
                    "eine FE-Lösung am Ende der Optimierung; mit Streben unter Startinseln "
                    "steht unter Vorher und nachher der Wert danach"
                ),
            ),
        ]
    )


def _schnellanalyse_in_bericht(bericht: Bericht, befund) -> None:
    """Schätzung der Schnellanalyse, Diagramm und der Vergleich mit dem Ergebnis des Laufs.

    Ohne passende Analyse steht ein Hinweis mit dem Grund (keine, andere Aufgabe, unlesbar).
    Eine Analyse einer anderen Aufgabe wird nicht ausgewertet: Ihre Zahlen gehörten zu einem
    anderen Teil.
    """
    from voxwerk.analyse.diagramm import diagramm_png
    from voxwerk.analyse.schnell import ziel_warnung
    from voxwerk.analyse.vergleich import vergleiche_mit_ergebnis

    abschnitt = bericht.abschnitt("Schnellanalyse (Schätzung vor dem Lauf)")
    status = "keine" if befund is None else befund.status
    if status == "keine":
        abschnitt.offen = True
        abschnitt.hinweis = (
            "Es gibt keine Schnellanalyse zu dieser Aufgabe; sie wird über den Knopf "
            "Schnellanalyse oder den Befehl analysiere erzeugt."
        )
        return
    if status == "veraltet":
        abschnitt.offen = True
        abschnitt.hinweis = (
            "Die vorhandene Schnellanalyse gehört zu einer anderen Aufgabe (Form, Lager, Lasten, "
            "Material oder Voxelkante haben sich geändert) und wird nicht ausgewertet."
        )
        return
    if status == "unlesbar" or befund.ergebnis is None:
        abschnitt.offen = True
        abschnitt.hinweis = f"Die Schnellanalyse konnte nicht gelesen werden: {befund.hinweis}"
        return

    e = befund.ergebnis
    g = e.haltegrenze
    abschnitt.zeilen.append(
        Zeile(
            "Sicherheitsfaktor (Lastreserve)",
            _zahl(e.sicherheit, 1),
            f"Der Werkstoff bringt den Faktor {_zahl(e.sicherheit_werkstoff, 1)} schon in der "
            "Auslastung mit; er wird nicht noch einmal aufgeschlagen.",
        )
    )
    if g.reduktion_prozent is not None:
        abschnitt.zeilen.append(
            Zeile("Geschätzte Haltegrenze", _zahl(g.reduktion_prozent, 1, "%"), g.text)
        )
    else:
        abschnitt.zeilen.append(Zeile("Geschätzte Haltegrenze", g.urteil, g.text))
    if g.spanne_prozent is not None:
        unten, oben = g.spanne_prozent
        abschnitt.zeilen.append(
            Zeile(
                "Spanne der Schätzung",
                f"{_zahl(unten, 1)} bis {_zahl(oben, 1, '%')}",
                "vorläufig [A]: gemessene Abweichungen an drei Teilen",
            )
        )
    ziel = befund.ziel_prozent
    if ziel is not None:
        warnung = ziel_warnung(g, ziel, e.sicherheit) if 0.0 < ziel < 100.0 else None
        if warnung is None:
            lage = "im geschätzten Bereich"
        elif "darüber" in warnung:
            lage = "darüber"
        else:
            lage = "in der Spanne"
        abschnitt.zeilen.append(
            Zeile("Ziel dieses Laufs", f"{_zahl(ziel, 1, '%')} -- {lage}", warnung or "")
        )
        vergleich = vergleiche_mit_ergebnis(
            e, ziel, befund.auslastung_gemessen, befund.sicherheit_werkstoff
        )
        if vergleich is not None:
            name = f"{ziel:.0f} %"
            if vergleich.faktor_vorhergesagt is None:
                abschnitt.zeilen.append(
                    Zeile(
                        f"Vorhergesagt bei {name}",
                        "keine Vorhersage",
                        "Das Ziel liegt über dem untersuchten Bereich.",
                    )
                )
            else:
                abschnitt.zeilen.append(
                    Zeile(
                        f"Vorhergesagt bei {name}",
                        _zahl(vergleich.faktor_vorhergesagt, 2, "x Last"),
                        "wie oft die angegebene Last das Teil nach der Schnellanalyse hält",
                    )
                )
            abschnitt.zeilen.append(
                Zeile(
                    "Gemessen am Ergebnis",
                    _zahl(vergleich.faktor_gemessen, 2, "x Last"),
                    "aus der Festigkeitsprüfung am fertigen Entwurf",
                )
            )
            if vergleich.abweichung is not None:
                abschnitt.zeilen.append(
                    Zeile(
                        "Abweichung",
                        _anteil(vergleich.abweichung),
                        "positiv heißt: die Schätzung war zu optimistisch",
                    )
                )
    abschnitt.zeilen.append(
        Zeile(
            "Auslastung des vollen Raums",
            _zahl(e.auslastung_voll, 3),
            "ohne Werkstofffaktor, am Gitter des Nutzers",
        )
    )
    punkte = "; ".join(
        f"{p.reduktion_prozent:.0f} %: " + ("zerfallen" if p.r is None else f"R {_zahl(p.r, 2)}")
        for p in e.stuetzpunkte
    )
    abschnitt.zeilen.append(
        Zeile("Stützpunkte", punkte, "R = Auslastung gegen die des vollen Raums")
    )
    abschnitt.zeilen.append(
        Zeile(
            "Grundlage",
            f"Voxelkante {_zahl(e.voxelkante_mm, 2, 'mm')}, {e.elemente} Elemente",
            f"{_zahl(e.sekunden, 0, 's')} Rechenzeit, erstellt {e.erstellt or 'unbekannt'}",
        )
    )
    try:
        abschnitt.bild_png = diagramm_png(e)
    except ValueError:
        abschnitt.bild_png = None


def baue_bericht(
    titel: str = "Voxwerk -- Bericht",
    eingaben: dict[str, str] | None = None,
    konstanten: dict[str, str | tuple[str, str]] | None = None,
    massen: dict[str, float] | None = None,
    vorher_nachher: dict[str, float] | None = None,
    zulaessigkeit=None,
    netzbefund=None,
    erreichbarkeit=(),
    netznachweis=None,
    vergleich=None,
    mindestmessung=None,
    duennebefund=None,
    mindestdurchmesser_mm: float | None = None,
    brueckenbefund=None,
    stuetzen_erlaubt: bool = False,
    stuetzbedarf: float | None = None,
    festigkeitspruefung=None,
    festigkeit_gescheitert: str = "",
    werkstoff=None,
    empfehlung=None,
    verformungsgrenze_mm: float | None = None,
    verworfenes_g: float | None = None,
    warnungen=(),
    urteil=None,
    umschaltung=None,
    umschalttext: str | None = None,
    robust=None,
    abdeckung=(),
    isotrop: bool = False,
    schnellanalyse=None,
) -> Bericht:
    """Stellt den Bericht aus dem zusammen, was dieser Stand liefert.

    Abschnitte, die einen spaeteren Meilenstein brauchen, werden als offen
    ausgewiesen statt weggelassen.

    `konstanten` bildet den Namen auf den Wert ab, oder auf das Paar aus
    Wert und Bedeutung; die Bedeutung steht dann in der Anmerkung.

    `umschaltung`, `umschalttext` und `robust` beschreiben die reduziert
    robuste Formulierung b1n (`optimize/robust.py`): den Zustand der
    Umschaltung am Ende, den Satz dazu und die Zahlen danach (`None` ohne
    Umschaltung).
    """
    bericht = Bericht(titel=titel, warnungen=list(warnungen))

    # **Das Urteil zuerst.** Wer einen Bericht oeffnet, will als Erstes
    # wissen, ob er dem Ergebnis trauen kann. Steht es am Ende, liest es
    # niemand, der nur kurz nachsieht.
    _urteil_in_bericht(bericht, urteil)

    # Jeder Abschnitt, den das Konzept nennt, erscheint -- auch ohne Daten.
    # Ein fehlender Abschnitt saehe aus wie ein Abschnitt ohne Befund.
    eingabe = bericht.abschnitt("Eingaben")
    for name, wert in (eingaben or {}).items():
        eingabe.zeilen.append(Zeile(name, str(wert)))
    eingabe.offen = not eingabe.zeilen

    intern = bericht.abschnitt("Interne Konstanten")
    intern.hinweis = (
        "Konzept: Interne Programmkonstanten stehen im Bericht, damit ein Ergebnis "
        "nachvollziehbar bleibt."
    )
    # Ein Wert allein, oder Wert und Bedeutung als Paar: Eine Zahl ohne
    # Erklaerung ist eine Beruhigung und keine Auskunft.
    for name, angabe in (konstanten or {}).items():
        if isinstance(angabe, tuple):
            wert, bedeutung = angabe
            intern.zeilen.append(Zeile(name, str(wert), str(bedeutung)))
        else:
            intern.zeilen.append(Zeile(name, str(angabe)))
    if not intern.zeilen:
        intern.offen = True
        intern.hinweis = f"{NOCH_NICHT} -- keine Konstanten übergeben"

    abschnitt = bericht.abschnitt("Massen")
    # Eigene Namen, nicht noch einmal `name, wert`: Die Schleife darueber
    # traegt Text, diese Zahlen. Zweimal dieselben Namen fuer zweierlei
    # ist beim Lesen eine Falle -- und mypy liest den Typ aus der ersten.
    for masse, tonnen in (massen or {}).items():
        # Intern wird in Tonnen gerechnet; im Bericht sind Gramm lesbarer.
        abschnitt.zeilen.append(Zeile(masse, _zahl(tonnen * 1e6, 3, "g")))
    abschnitt.offen = not abschnitt.zeilen

    _vorher_nachher_in_bericht(bericht, vorher_nachher)
    _schnellanalyse_in_bericht(bericht, schnellanalyse)
    _zulaessigkeit_in_bericht(bericht, zulaessigkeit)
    if not isotrop:
        _mindestgroesse_in_bericht(bericht, umschaltung, umschalttext, robust)

    # **Was die Rechnung voraussetzt**, gleich nach den Kennzahlen: Ein
    # Bericht, der nur Zahlen zeigt, laesst den Leser glauben, sie seien
    # voraussetzungslos.
    annahmen_in_bericht(bericht, isotrop=isotrop)
    _erreichbarkeit_in_bericht(bericht, erreichbarkeit)
    _abdeckung_in_bericht(bericht, abdeckung)
    _netznachweis_in_bericht(bericht, netznachweis)
    _verformung_in_bericht(bericht, netznachweis, verformungsgrenze_mm)
    _resonanz_in_bericht(bericht, netznachweis)
    _knicken_in_bericht(bericht, netznachweis)

    steifigkeit = bericht.abschnitt("Steifigkeit")
    if vergleich is not None:
        steifigkeit.zeilen.extend(
            [
                Zeile(
                    "Nachgiebigkeit Voxelmodell",
                    _zahl(vergleich.nachgiebigkeit_voxel, 4, "N*mm"),
                ),
                Zeile(
                    "Nachgiebigkeit fertiges Netz",
                    _zahl(vergleich.nachgiebigkeit_netz, 4, "N*mm"),
                    "positiv heißt: das fertige Netz ist weicher",
                ),
                Zeile("Abweichung", _anteil(vergleich.abweichung)),
                Zeile("Volumenabweichung", _anteil(vergleich.volumenabweichung)),
                Zeile(
                    "Freiheitsgrade",
                    f"{vergleich.ndof_voxel} / {vergleich.ndof_netz}",
                    f"Voxel / Netz, {vergleich.anzahl_tetraeder} Tetraeder",
                ),
            ]
        )
        steifigkeit.hinweis = (
            "Der Unterschied fällt ungefähr linear mit der Voxelkante; er stammt aus der "
            "Treppenform der Voxelisierung, der Kantenfase der Isofläche und der Glättung."
        )
    else:
        steifigkeit.offen = True
        steifigkeit.hinweis = (
            "kein gesonderter Steifigkeitsvergleich gerechnet -- die Nachgiebigkeit am "
            "fertigen Netz steht unter „Nachweis am fertigen Netz“"
        )

    netz = bericht.abschnitt("Netz")
    if netzbefund is not None:
        netz.zeilen.extend(
            [
                Zeile("wasserdicht", "ja" if netzbefund.wasserdicht else "nein"),
                Zeile("Teile", str(netzbefund.anzahl_koerper)),
                Zeile("Dreiecke", str(netzbefund.anzahl_dreiecke)),
                Zeile("Volumen", _zahl(netzbefund.volumen_mm3, 3, "mm3")),
                Zeile("Oberfläche", _zahl(netzbefund.flaeche_mm2, 3, "mm2")),
            ]
        )
        bericht.warnungen.extend(netzbefund.maengel)
    else:
        netz.offen = True

    # Isotroper Modus: Fertigung (Mindestdicke) und Brücken gehören zum Drucken und fehlen ganz.
    fertigung = bericht.abschnitt("Fertigung") if not isotrop else Abschnitt("Fertigung")
    if mindestmessung is None and duennebefund is None and mindestdurchmesser_mm is None:
        fertigung.offen = True
        fertigung.hinweis = f"{NOCH_NICHT} -- keine Messung am Netz übergeben"
    else:
        if mindestdurchmesser_mm is not None:
            fertigung.zeilen.append(Zeile("gefordert", _zahl(mindestdurchmesser_mm, 3, "mm")))

        # **Die Einordnung gehoert dazu, nicht nur der kleinste Wert.** Am
        # Testteil stand "1,727 mm" neben "gefordert 6,000 mm" -- beides
        # richtig, und zusammen irrefuehrend: 169 der 178 Merkmale hielten die
        # Vorgabe ein, der Median lag bei 22,8 mm, und die beiden kleinsten
        # Werte kamen aus den obersten Schichten, wo die geglaettete
        # Isoflaeche auslaeuft. Ein Einzelwert ohne Verteilung laedt zu einem
        # falschen Schluss ein.
        if mindestmessung is not None:
            tragend = mindestmessung.tragend
            if tragend:
                masse = sorted(m.durchmesser_mm for m in tragend)
                # Bei gerader Anzahl das Mittel der beiden mittleren Werte --
                # sonst steht "Median" ueber dem oberen von beiden, und das ist
                # keiner. Am Testteil waere der Unterschied 22,765 statt
                # 22,758 mm: belanglos in der Sache, falsch in der Beschriftung.
                mitte = 0.5 * (masse[(len(masse) - 1) // 2] + masse[len(masse) // 2])
                fertigung.zeilen.append(
                    Zeile(
                        "kleinster Durchmesser in XY",
                        _zahl(masse[0], 3, "mm"),
                        "größter Innenkreis des dünnsten Merkmals",
                    )
                )
                fertigung.zeilen.append(
                    Zeile("Median der Merkmale", _zahl(mitte, 3, "mm"), f"{len(tragend)} Merkmale")
                )
                if mindestdurchmesser_mm is not None:
                    darunter = sum(1 for m in tragend if m.durchmesser_mm < mindestdurchmesser_mm)
                    fertigung.zeilen.append(
                        Zeile(
                            "unter der Vorgabe",
                            f"{darunter} von {len(tragend)}",
                            "je Druckschicht und Zusammenhangsgebiet gezählt",
                        )
                    )
            else:
                fertigung.zeilen.append(
                    Zeile(
                        "kleinster Durchmesser in XY",
                        "nicht messbar",
                        "kein Merkmal liegt über der Krümelgrenze",
                    )
                )
            if mindestmessung.kruemel:
                fertigung.zeilen.append(
                    Zeile(
                        "Krümel",
                        str(len(mindestmessung.kruemel)),
                        "unter der Krümelgrenze, als loses Zeug nicht mitgezählt",
                    )
                )

        # **Der Anteil steht vor der Anzahl.** Die Anzahl waechst wie die Zahl
        # der Schnitte -- am Testteil 932 Meldungen bei 0,2 mm Schichthoehe,
        # 177 bei 1,0 mm, 85 bei 2,0 mm. Sie sagt damit etwas ueber die
        # Abtastung und nichts ueber das Bauteil; der Flaechenanteil haengt
        # nicht an der Schichthoehe.
        if duennebefund is not None:
            stellen = duennebefund.stellen
            fertigung.zeilen.append(
                Zeile(
                    "zu dünne Fläche",
                    _anteil_text(duennebefund.anteil),
                    f"{_zahl(duennebefund.flaeche_mm2, 1, 'mm2')} von "
                    f"{_zahl(duennebefund.schnitt_flaeche_mm2, 1, 'mm2')} geschnitten",
                )
            )
            fertigung.zeilen.append(
                Zeile(
                    "zu dünne Stellen",
                    str(len(stellen)),
                    f"über die morphologische Öffnung in {duennebefund.schichten} "
                    "Schichten; die Anzahl hängt an der Schichthöhe",
                )
            )
            for stelle in list(stellen)[:10]:
                x, y, z = stelle.ort_mm
                fertigung.zeilen.append(
                    Zeile(
                        f"  Schicht {stelle.schicht}",
                        _zahl(stelle.flaeche_mm2, 3, "mm2"),
                        f"bei ({x:.2f}, {y:.2f}, {z:.2f}) mm",
                    )
                )
            if len(stellen) > 10:
                fertigung.zeilen.append(Zeile("  ...", f"{len(stellen) - 10} weitere", ""))
            if duennebefund.stellen_geschuetzt:
                fertigung.zeilen.append(
                    Zeile(
                        "dünn, aber geschützt",
                        str(len(duennebefund.stellen_geschuetzt)),
                        f"{_zahl(duennebefund.flaeche_geschuetzt_mm2, 1, 'mm2')} in geschützten "
                        "Zonen (vom Nutzer gewählt); zählen nicht als Mangel",
                    )
                )
            if duennebefund.stellen_kante:
                fertigung.zeilen.append(
                    Zeile(
                        "dünn an Anfangs- und Endkanten",
                        str(len(duennebefund.stellen_kante)),
                        f"{_zahl(duennebefund.flaeche_kante_mm2, 1, 'mm2')}: erste Schichten "
                        "einer Unterseite unter dem Überhangwinkel oder letzte einer Oberseite, "
                        "innerhalb d_min / tan(Winkel) breit; Hinweis, kein Mangel",
                    )
                )

    bruecken = bericht.abschnitt("Brücken und Überhänge") if not isotrop else Abschnitt("Brücken")
    if brueckenbefund is None:
        bruecken.offen = True
        bruecken.hinweis = f"{NOCH_NICHT} -- keine Netzprüfung übergeben"
    else:
        if stuetzen_erlaubt:
            bruecken.hinweis = (
                "Diese Stellen zeigen geschätzten Stützbedarf. "
                "Stützstrukturen werden im Slicer erzeugt."
            )
            if stuetzbedarf is not None:
                bruecken.zeilen.append(
                    Zeile(
                        "Stützkennwert der Optimierung",
                        f"{100.0 * stuetzbedarf:.2f} %",
                        "geschätzte Kontaktfläche relativ zur Grundfläche des Bauraums",
                    )
                )
        bruecken.zeilen.extend(
            [
                Zeile(
                    "Stützbedarf" if stuetzen_erlaubt else "Urteil",
                    "in Ordnung"
                    if brueckenbefund.in_ordnung
                    else "Stützstrukturen einplanen"
                    if stuetzen_erlaubt
                    else "beanstandet",
                    "keine Meldung" if brueckenbefund.in_ordnung else "siehe unten",
                ),
                Zeile("geprüfte Druckschichten", str(brueckenbefund.schichten)),
                Zeile(
                    "ungestützte Fläche",
                    _zahl(brueckenbefund.ungestuetzte_flaeche_mm2, 1, "mm2"),
                    "Auskunft, kein Urteil -- kurze Spannen werden nicht gemeldet",
                ),
                Zeile("Meldungen", str(len(brueckenbefund.meldungen))),
            ]
        )
        # Zehn und dann eine Zahl, wie bei den duennen Stellen. Ein Bericht
        # mit tausend Zeilen wird nicht gelesen -- und genau das kam am
        # Testteil heraus, bevor die Mindestbreite da war (1001 Meldungen).
        for meldung in list(brueckenbefund.meldungen)[:10]:
            x, y = meldung.ort_mm
            bruecken.zeilen.append(
                Zeile(
                    f"  Schicht {meldung.schicht}",
                    f"{meldung.art}, Spanne {_zahl(meldung.laenge_mm, 2, 'mm')}",
                    f"{_zahl(meldung.flaeche_mm2, 1, 'mm2')} bei "
                    f"({x:.1f}, {y:.1f}) mm, z = {meldung.hoehe_mm:.2f} mm",
                )
            )
        if len(brueckenbefund.meldungen) > 10:
            bruecken.zeilen.append(
                Zeile("  ...", f"{len(brueckenbefund.meldungen) - 10} weitere", "")
            )
        if brueckenbefund.vorgegeben:
            hoehen = sorted({f"{m.hoehe_mm:.1f}" for m in brueckenbefund.vorgegeben}, key=float)
            bruecken.zeilen.append(
                Zeile(
                    "schon im Originalteil",
                    str(len(brueckenbefund.vorgegeben)),
                    "Überhänge, die das Bauteil in dieser Lage vorgibt; Hinweis, kein Mangel. "
                    f"Höhen in mm: {', '.join(hoehen)}",
                )
            )
        if brueckenbefund.meldungen and not stuetzen_erlaubt:
            arten = sorted({m.art for m in brueckenbefund.meldungen})
            bericht.warnungen.append(
                f"Die Netzprüfung beanstandet {len(brueckenbefund.meldungen)} Stelle(n): "
                f"{', '.join(arten)}. Das Bauteil braucht dort Stützmaterial, oder es wird "
                "anders herum gedruckt."
            )

    festigkeit = bericht.abschnitt("Festigkeit")
    if festigkeitspruefung is None and festigkeit_gescheitert:
        # **Gescheitert ist etwas anderes als nicht gerechnet.** Wer liest,
        # dass keine Pruefung uebergeben wurde, denkt an einen vergessenen
        # Schritt -- und nicht daran, dass sein Entwurf das Gleichungssystem
        # gesprengt hat. Der Grund gehoert hin, der wirklich gilt.
        festigkeit.offen = True
        festigkeit.hinweis = (
            "Die Festigkeitsprüfung ist **gescheitert**, der Lauf selbst ist in "
            f"Ordnung. Grund: {festigkeit_gescheitert} -- Ob das Ergebnis hält, ist "
            "damit **unbekannt**; es ist nicht geprüft und nicht widerlegt."
        )
    elif festigkeitspruefung is None:
        festigkeit.offen = True
        festigkeit.hinweis = f"{NOCH_NICHT} -- keine Festigkeitsprüfung übergeben"
    else:
        from voxwerk.strength.versagen import MODENNAMEN

        schlimm = festigkeitspruefung.schlimmster
        niedrig, mittel, hoch = festigkeitspruefung.bereich
        # **Kein nacktes "hält".** Entschieden wird weiter mit dem
        # mittleren Materialwert (so verlangt es das Konzept), aber das
        # Wort sagt jetzt, wie weit die Aussage trägt -- bei
        # angesetzten Kennwerten naemlich nicht weit. Siehe
        # `strength/urteil.py`.
        from voxwerk.strength.urteil import festigkeitsurteil

        if werkstoff is None:
            raise ValueError(
                "Für das Festigkeitsurteil wird das Werkstoffprofil gebraucht: Ob "
                "'hält' etwas wert ist, hängt an der Datenqualität der Kennwerte."
            )
        wort, begruendung = festigkeitsurteil(festigkeitspruefung, werkstoff)
        # **Am Voxelmodell**, nicht das Urteil: Entschieden wird am fertigen Netz (Nachweis), das
        # gedruckt wird (Nutzer, 02.12.2026; vorher standen hier und beim Nachweis zwei Urteile).
        festigkeit.zeilen.append(Zeile("Voxelmodell", wort, begruendung))
        # **Die Grenze ist 1 und nicht 1/SF.** Der Sicherheitsfaktor steckt in
        # der Auslastung; wer ihn hier noch einmal anwendet, rechnet ihn
        # zweimal (siehe `strength/versagen.py`).
        festigkeit.zeilen.append(
            Zeile(
                "Auslastung",
                _zahl(mittel, 3),
                f"Bereich {_zahl(niedrig, 3)} (niedriger Materialwert) bis "
                f"{_zahl(hoch, 3)} (hoher); Sicherheitsfaktor eingerechnet",
            )
        )
        from voxwerk.strength.pruefung import ENTSCHEIDENDE_STUFE

        mittlere = [b for b in festigkeitspruefung.befunde if b.stufe == ENTSCHEIDENDE_STUFE]
        if any(b.gegen_zu is not None or b.bezeichnung for b in mittlere):
            # Eine Last in beide Richtungen oder mit Drehbereich: Alle müssen halten.
            festigkeit.zeilen.extend(
                Zeile(f"Auslastung im Lastfall {b.lastfallname}", _zahl(b.wert, 3), "")
                for b in mittlere
            )
        x, y, z = schlimm.spitze.ort_mm
        # **Eine Auskunft, keine Entscheidung.** Das Konzept laesst eine
        # Wechselwirkung erst zu, "wenn Messungen des Nutzers eine
        # Wechselwirkung zeigen".
        von_mises = bool(getattr(werkstoff, "ist_isotrop", False))
        if not von_mises:
            festigkeit.zeilen.append(
                Zeile(
                    "mit Wechselwirkung",
                    _zahl(festigkeitspruefung.mit_wechselwirkung, 3),
                    "Querzug und Zwischenschichtschub quadratisch überlagert -- "
                    "**nicht Teil des Kriteriums**. Liegt der Wert über der Auslastung "
                    "darüber, wäre eine Wechselwirkung spürbar; das Konzept verlangt "
                    "dafür Messungen am eigenen Werkstoff",
                )
            )
        festigkeit.zeilen.append(
            Zeile(
                "höchste Auslastung",
                f"Lastfall {schlimm.lastfallname}, Element {schlimm.spitze.element}",
                f"bei ({x:.2f}, {y:.2f}, {z:.2f}) mm",
            )
        )
        festigkeit.zeilen.append(
            Zeile(
                "Kriterium" if von_mises else "Maßgebende Versagensart",
                MODENNAMEN.get(schlimm.mode, schlimm.mode),
                "Vergleichsspannung gegen die Streckgrenze, geteilt durch den Sicherheitsfaktor"
                if von_mises
                else "danach richtet sich die Maßnahme: anders ausrichten oder mehr Material",
            )
        )
        festigkeit.zeilen.append(
            Zeile(
                "bewertete Elemente",
                str(schlimm.spitze.anzahl_bewertet),
                f"{schlimm.spitze.anzahl_ausgenommen} lagen in der Lasteinleitungszone "
                "oder in einer geschützten Zone",
            )
        )
        if schlimm.in_geschuetzt > 0.0:
            festigkeit.zeilen.append(
                Zeile(
                    "in geschützten Zonen",
                    _zahl(schlimm.in_geschuetzt, 3),
                    "Auskunft, kein Urteil -- geschützte Zonen sind eine Vorgabe und "
                    "lösen keine Nachbesserung aus",
                )
            )
        # **Der wichtigste Satz des Abschnitts.** Ein Bericht, der "hält" sagt, liest sich wie
        # ein Ergebnis, auf das hin optimiert wurde. Ohne Bedingung im Lauf war es das nicht:
        # Die Pruefung sagt nur, ob es ohne ihr Zutun hält.
        festigkeit.hinweis = (
            "Die Festigkeitsbedingung war **nicht Teil der Optimierung**. Gerechnet "
            "ist die Prüfung am binarisierten Voxelmodell; sie prüft die Auslastung, "
            "hat sie aber nicht herbeigeführt. Entschieden wird am fertigen Netz "
            "(Nachweis am fertigen Netz)."
        )
        if empfehlung is not None:
            _empfehlung_in_abschnitt(bericht, festigkeit, empfehlung)
        if verworfenes_g is not None:
            _verworfen_in_abschnitt(bericht, festigkeit, verworfenes_g)
        bericht.warnungen.extend(festigkeitspruefung.warnungen)

    return bericht


def _empfehlung_in_abschnitt(bericht, festigkeit, empfehlung) -> None:
    """Die empfohlene Reduktion in den Festigkeitsabschnitt (Nutzerentscheidung 18.12.2026).

    **Berichtet wird die Reduktion, nicht der Volumenanteil.** Die Reduktion ist die Größe, die
    der Nutzer eingegeben hat. Sie ist eine Schätzung aus einem Schritt der Formel des Konzepts,
    nicht nachgerechnet; das steht in der Zeile.
    """
    festigkeit.zeilen.append(
        Zeile(
            "empfohlene Reduktion",
            f"{empfehlung.reduktion_empfohlen} %"
            if empfehlung.reduktion_empfohlen is not None
            else "keine",
            f"statt der bestellten {_zahl(empfehlung.reduktion_bestellt, 0)} %. "
            f"{empfehlung.grund} Das Ziel der Konfiguration bleibt unverändert."
            if empfehlung.reduktion_empfohlen is not None
            else empfehlung.grund,
        )
    )
    bericht.warnungen.append(empfehlung.text())


def _verworfen_in_abschnitt(bericht, festigkeit, verworfenes_g: float) -> None:
    """Der verworfene Lauf mit Festigkeitsbedingung (nur mit `FESTIGKEIT_IN_SCHLEIFE`).

    **Ohne diese Zeile sieht ein Lauf mit eingeschalteter Bedingung aus wie einer ohne.** Der
    Nutzer erführe nicht, dass die Bedingung bei seinem Zielvolumen nicht einzuhalten war -- und
    dass der abgelieferte Entwurf deshalb aus einem unbeschränkten Lauf stammt.
    """
    festigkeit.zeilen.append(
        Zeile(
            "verworfener Lauf",
            "einer",
            f"Die Festigkeitsbedingung war beim bestellten Volumen nicht einzuhalten "
            f"(G = {_zahl(verworfenes_g, 3)}, Grenze 1,0). Der Entwurf eines solchen "
            "Laufs ist unbrauchbar -- gemessen bis zum Zehnfachen der Auslastung --, "
            "deshalb wurde einmal ohne Bedingung nachgerechnet und dieser Entwurf "
            "abgeliefert.",
        )
    )
    bericht.warnungen.append(
        f"Der Lauf mit Festigkeitsbedingung wurde verworfen (G = "
        f"{_zahl(verworfenes_g, 3)} bei einer Grenze von 1,0): Beim bestellten "
        "Volumen war die Bedingung nicht einzuhalten. Abgeliefert ist ein Entwurf "
        "ohne Bedingung."
    )
