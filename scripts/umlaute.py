# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Ersatzschreibung im Nutzertext durch echte Umlaute ersetzen.

**Warum ein Skript und keine Suchen-und-Ersetzen-Regel.** `ae` ist nicht
immer `ä`: "Dauer", "Bypass", "Masse", "Messung", "passt", "dass",
"Prozess", "Abmessungen", "Durchmesser" und "Querdehnzahlen" tragen die
Buchstabenpaare, ohne einen Umlaut zu meinen. Und `ss` ist noch
gefaehrlicher: "Masse" (Gewicht) gegen "Maße" (Abmessungen), "muss" gegen
das alte "muß", "Messung" gegen das falsche "Meßung".

Ersetzt wird deshalb **ganzes Wort gegen ganzes Wort**, aus einer Liste,
die Wort fuer Wort angesehen wurde. Was nicht darin steht, bleibt stehen.

**Und was gar nicht angefasst werden darf:** Woerter, die zugleich Felder
oder Werte der Konfigurationsdatei sind -- `gleichmaessig`,
`bolzenpressung`, `bruecken_laenge_mm`, `datenqualitaet`. Sie stehen im
Dateiformat, und ein Umlaut darin wuerde jede bestehende Datei ungueltig
machen. Sie sind unten ausdruecklich ausgenommen, und ein Test haelt das
fest.

Aufruf (zeigt nur, was sich aendern wuerde):

    python scripts/umlaute.py

Aufruf mit Schreiben:

    python scripts/umlaute.py --schreiben
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]

# Woerter, die zugleich im Dateiformat vorkommen. Sie bleiben, wie sie
# sind -- sonst liesse sich keine bestehende Konfigurationsdatei mehr lesen.
TABU = frozenset(
    {
        "gleichmaessig",
        "bolzenpressung",
        "bruecken_laenge_mm",
        "datenqualitaet",
        "lastfaelle",
        "voxelgroesse_mm",
        "min_durchmesser_xy_mm",
        "schichthoehe_mm",
        "ueberhangwinkel_grad",
        "gewichtsreduktion",
        "postprocess",
        # Feldnamen der Konfigurationsdatei, die kein snake_case sind
        # und deshalb nicht von selbst geschuetzt waeren. Umlautet,
        # liess sich keine bestehende Datei mehr lesen: "Unbekannte
        # Felder: geschuetzt".
        "geschuetzt",
        "kraefte",
    }
)

# Wort fuer Wort angesehen. Was hier fehlt, bleibt unveraendert.
UMLAUTE: dict[str, str] = {
    # --- Hauptwoerter ---
    "Aussenradius": "Außenradius",
    "Bettflaeche": "Bettfläche",
    "Bruchstuecken": "Bruchstücken",
    "Bruecken": "Brücken",
    "Brueckenlaenge": "Brückenlänge",
    "Daempfung": "Dämpfung",
    "Datenqualitaet": "Datenqualität",
    "Durchlaeufe": "Durchläufe",
    "Eintraege": "Einträge",
    "Elementgroesse": "Elementgröße",
    "Festigkeitspruefung": "Festigkeitsprüfung",
    "Flaeche": "Fläche",
    "Flaechen": "Flächen",
    "Flaechenauswahl": "Flächenauswahl",
    "Flaechennormale": "Flächennormale",
    "Glaettung": "Glättung",
    "Glaettungsschritte": "Glättungsschritte",
    "Groesse": "Größe",
    "Groessen": "Größen",
    "Haelfte": "Hälfte",
    "Haeufige": "Häufige",
    "Haeufigste": "Häufigste",
    "Kantenlaenge": "Kantenlänge",
    "Kantenlaengen": "Kantenlängen",
    "Knotenkraefte": "Knotenkräfte",
    "Koerper": "Körper",
    "Kraefte": "Kräfte",
    "Kraeftepaar": "Kräftepaar",
    "Kruemel": "Krümel",
    "Kruemelgrenze": "Krümelgrenze",
    "Laenge": "Länge",
    "Laengen": "Längen",
    "Laengeneinheit": "Längeneinheit",
    "Lastfaelle": "Lastfälle",
    "Lastflaeche": "Lastfläche",
    "Loeser": "Löser",
    "Loesers": "Lösers",
    "Loeserverfahren": "Löserverfahren",
    "Loesung": "Lösung",
    "Loesungen": "Lösungen",
    "Massnahme": "Maßnahme",
    "Matrixeintraege": "Matrixeinträge",
    "Mindestflaeche": "Mindestfläche",
    "Mindestgroesse": "Mindestgröße",
    "Netzpruefung": "Netzprüfung",
    "Oberflaeche": "Oberfläche",
    "Oeffnung": "Öffnung",
    "Pruefansicht": "Prüfansicht",
    "Randflaeche": "Randfläche",
    "Rueckgabe": "Rückgabe",
    "Rueckgabewert": "Rückgabewert",
    "Schichthoehe": "Schichthöhe",
    "Starrkoerpermoden": "Starrkörpermoden",
    "Stirnflaeche": "Stirnfläche",
    "Stuetzbedarf": "Stützbedarf",
    "Stuetzen": "Stützen",
    "Stuetzstelle": "Stützstelle",
    "Ueberhaenge": "Überhänge",
    "Ueberhangwinkel": "Überhangwinkel",
    "Ueberschreitung": "Überschreitung",
    "Verhaeltnis": "Verhältnis",
    "Volumenkoerper": "Volumenkörper",
    "Voxelgroesse": "Voxelgröße",
    "Voxelgroessen": "Voxelgrößen",
    "Waende": "Wände",
    "Zeitschaetzung": "Zeitschätzung",
    "Schaerfe": "Schärfe",
    "aendert": "ändert",
    "binaer": "binär",
    "binaerer": "binärer",
    "binaeren": "binären",
    "binaerisierten": "binarisierten",
    "fuehrt": "führt",
    "geloest": "gelöst",
    "geschaetzte": "geschätzte",
    "geschaetzten": "geschätzten",
    "Aenderung": "Änderung",
    "aeussere": "äußere",
    "aeusseren": "äußeren",
    "groesseren": "größeren",
    "hoechstem": "höchstem",
    "moeglich": "möglich",
    "moegliche": "mögliche",
    "muessten": "müssten",
    "naeher": "näher",
    "naechste": "nächste",
    "naechsten": "nächsten",
    "stuetzt": "stützt",
    "ueberhaupt": "überhaupt",
    "zurueck": "zurück",
    # --- Zeitwoerter, Eigenschaftswoerter, kleine Woerter ---
    "Fuer": "Für",
    "Geaendert": "Geändert",
    "Gehoert": "Gehört",
    "Geschuetzte": "Geschützte",
    "Moeglich": "Möglich",
    "Pruefe": "Prüfe",
    "Schliesse": "Schließe",
    "Uebernehmen": "Übernehmen",
    "aeltere": "ältere",
    "aendern": "ändern",
    "ausdruecklich": "ausdrücklich",
    "ausschliessen": "ausschließen",
    "ausschliesst": "ausschließt",
    "aussen": "außen",
    "ausserhalb": "außerhalb",
    "beruehren": "berühren",
    "dafuer": "dafür",
    "darueber": "darüber",
    "druecken": "drücken",
    "duenne": "dünne",
    "duenner": "dünner",
    "duennsten": "dünnsten",
    "duerfen": "dürfen",
    "enthaelt": "enthält",
    "erfuellen": "erfüllen",
    "erklaert": "erklärt",
    "faellt": "fällt",
    "fuehrende": "führende",
    "fuer": "für",
    "gaebe": "gäbe",
    "gefaehrlich": "gefährlich",
    "gefuellt": "gefüllt",
    "gegenueber": "gegenüber",
    "geglaettet": "geglättet",
    "gehoeren": "gehören",
    "gehoert": "gehört",
    "geoeffnet": "geöffnet",
    "geprueft": "geprüft",
    "gepruefte": "geprüfte",
    "geschaetzt": "geschätzt",
    "geschuetzt": "geschützt",
    "geschuetzte": "geschützte",
    "geschuetzten": "geschützten",
    "geschuetzter": "geschützter",
    "gestuetzt": "gestützt",
    "gezaehlt": "gezählt",
    "gezaehlte": "gezählte",
    "gross": "groß",
    "groesser": "größer",
    "groessere": "größere",
    "groesste": "größte",
    "groesster": "größter",
    "gueltiges": "gültiges",
    "haelt": "hält",
    "haengt": "hängt",
    "haette": "hätte",
    "haeufig": "häufig",
    "haeufigste": "häufigste",
    "heisst": "heißt",
    "hiesse": "hieße",
    "hinzufuegen": "hinzufügen",
    "hoechste": "höchste",
    "hoechsten": "höchsten",
    "hoechstens": "höchstens",
    "hoeher": "höher",
    "kaeme": "käme",
    "koennte": "könnte",
    "laenger": "länger",
    "laesst": "lässt",
    "laeuft": "läuft",
    "liess": "ließ",
    "loesbar": "lösbar",
    "loesen": "lösen",
    "mitgezaehlt": "mitgezählt",
    "muessen": "müssen",
    "nachgefuehrt": "nachgeführt",
    "noetig": "nötig",
    "oeffnet": "öffnet",
    "pruefe": "prüfe",
    "pruefen": "prüfen",
    "schliessen": "schließen",
    "singulaer": "singulär",
    "spaeter": "später",
    "traegt": "trägt",
    "ueber": "über",
    "ueberein": "überein",
    "uebergangen": "übergangen",
    "uebergeben": "übergeben",
    "ueberlappen": "überlappen",
    "ueberschreibt": "überschreibt",
    "ueberschritten": "überschritten",
    "uebertragen": "übertragen",
    "uebrig": "übrig",
    "uebrigen": "übrigen",
    "ungestuetzte": "ungestützte",
    "unterstuetzt": "unterstützt",
    "unveraendert": "unverändert",
    "verlaessliches": "verlässliches",
    "vollstaendig": "vollständig",
    "vorwaerts": "vorwärts",
    "waehle": "wähle",
    "waehlt": "wählt",
    "waere": "wäre",
    "wuerde": "würde",
    "wuerden": "würden",
    "zaehlt": "zählt",
    "zulaessige": "zulässige",
    "zulaessigen": "zulässigen",
    "zurueckgegeben": "zurückgegeben",
    "zurueckholt": "zurückholt",
    "zusaetzliche": "zusätzliche",
    "zwangslaeufig": "zwangsläufig",
    "Bruchstuecke": "Bruchstücke",
    "Brueckenterm": "Brückenterm",
    "Darueber": "Darüber",
    "Fuellung": "Füllung",
    "Gezaehlt": "Gezählt",
    "Groessenordnung": "Größenordnung",
    "Hoechster": "Höchster",
    "Hohlraeume": "Hohlräume",
    "Isoflaeche": "Isofläche",
    "Laeufe": "Läufe",
    "Mehrgitterloeser": "Mehrgitterlöser",
    "Oeffnen": "Öffnen",
    "Projektionsschaerfe": "Projektionsschärfe",
    "Pruefung": "Prüfung",
    "Schaerfeparameter": "Schärfeparameter",
    "Stuetzmaterial": "Stützmaterial",
    "Verhaeltnisse": "Verhältnisse",
    "Wuerfelgitter": "Würfelgitter",
    "Zielgroesse": "Zielgröße",
    "Zylinderflaeche": "Zylinderfläche",
    "abwaegen": "abwägen",
    "bestaetigt": "bestätigt",
    "drueckt": "drückt",
    "duenn": "dünn",
    "entfaellt": "entfällt",
    "erfahrungsgemaess": "erfahrungsgemäß",
    "erfuellbar": "erfüllbar",
    "fuenffacher": "fünffacher",
    "geaendert": "geändert",
    "gefuellte": "gefüllte",
    "gefuellten": "gefüllten",
    "geglaetteten": "geglätteten",
    "geglaetteter": "geglätteter",
    "gleichmaessige": "gleichmäßige",
    "groessten": "größten",
    "guenstiger": "günstiger",
    "herbeigefuehrt": "herbeigeführt",
    "hoehere": "höhere",
    "koennen": "können",
    "loest": "löst",
    "muesste": "müsste",
    "schaetzbar": "schätzbar",
    "spaeteren": "späteren",
    "ueberschrittener": "überschrittener",
    "uebliche": "übliche",
    "ungefaehr": "ungefähr",
    "verfuegbar": "verfügbar",
    "verlaengert": "verlängert",
    "waehlen": "wählen",
    "zurueckschreiben": "zurückschreiben",
    "zusammenhaengend": "zusammenhängend",
}

# Woerter, die absichtlich bleiben, obwohl sie `ae`, `oe`, `ue` oder `ss`
# enthalten. Hier zur Erinnerung -- und damit niemand sie "vergisst".
BLEIBEN = frozenset(
    {
        "Abmessungen",
        "Arbeitsspeicher",
        "Ausgangsmasse",
        "Aussparung",
        "Bauteilmasse",
        "Bolzenpressung",
        "Bypass",
        "Dauer",
        "Durchmesser",
        "Ergebnisse",
        "Fassung",
        "Gemessen",
        "Gleichungssystem",
        "Masse",
        "Massen",
        "Massenrechnung",
        "Messpunkt",
        "Messpunkte",
        "Messung",
        "Mindestdurchmesser",
        "Misst",
        "Nachbesserung",
        "Prozess",
        "Querdehnzahlen",
        "Querkontraktionszahlen",
        "Tetraeder",
        "Tetraedernetzes",
        "Zielmasse",
        "Zusammenbauer",
        "dass",
        "dessen",
        "gelassen",
        "gemessen",
        "gemessene",
        "geschlossen",
        "geschlossener",
        "geschlossenes",
        "messbar",
        "messen",
        "muss",
        "neuer",
        "passt",
        "quer",
        "trauen",
        "wasserdicht",
        "zuzulassen",
        # Buchstabenpaare ohne Umlaut dahinter -- "True" und "dauert"
        # tragen ein "ue", "zuerst" auch, und keines meint einen Umlaut.
        "True",
        "Querkontraktion",
        "Tetraedernetz",
        "dauert",
        "genaue",
        "grauen",
        "umgebung_pruefen",
        "zuerst",
    }
)

AUSGEBENDE = {
    "melde",
    "print",
    "Zeile",
    "setText",
    "setWindowTitle",
    "setToolTip",
    "addItem",
    "addItems",
    "setPlaceholderText",
    "showMessage",
    "appendPlainText",
    "setSuffix",
    "zeile",
    "getText",
    "getDouble",
    "warning",
    "critical",
    "question",
    "information",
    "abschnitt",
    # Warnungen und Hinweise werden an Listen gehaengt, nicht ausgegeben.
    # Dass sie fehlten, zeigte der erste Probelauf: Die Meldungen zu den
    # geschuetzten Bereichen standen noch in Ersatzschreibung da.
    "append",
    "extend",
    # `pytest.raises(..., match="Ueberhangwinkel")` prueft genau den Text
    # einer Meldung. Aendert sich die Meldung, muss die Probe mitgehen.
    "raises",
}
FEHLER = {"ValueError", "RuntimeError", "FileNotFoundError", "TypeError", "OSError"}

# **Und alles, was nach Fliesstext aussieht.** Ein Nutzertext steht nicht
# immer in einem Aufruf -- er kann einer Variablen zugewiesen und spaeter
# gezeigt werden. Als Fliesstext gilt, was ein Leerzeichen enthaelt;
# Schluessel und Werte der Konfigurationsdatei sind einzelne Woerter und
# bleiben damit von selbst aussen vor.
MINDESTENS_EIN_LEERZEICHEN = True

_WORT = re.compile(r"[A-Za-zÀ-ÿ_]+")


def _namen_im_quellbaum() -> frozenset[str]:
    """Alle Klassen-, Funktions- und Modulnamen, die im Code vergeben sind.

    **Sie duerfen nie zu Umlauten werden, auch nicht in Anfuehrungszeichen.**
    In `__init__.py` steht jeder ausgefuehrte Name noch einmal als
    Zeichenkette in `__all__`; aus `"Bettflaeche"` wurde dort `"Bettfläche"`,
    und der Name passte zu keinem Import mehr. Dasselbe gilt fuer jedes
    `getattr`, jeden Schluessel und jeden Modulnamen.
    """
    namen: set[str] = set()
    for pfad in (WURZEL / "src").rglob("*.py"):
        namen.add(pfad.stem)
        try:
            baum = ast.parse(pfad.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover -- waere ein eigener Fehler
            continue
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                namen.add(knoten.name)
            elif isinstance(knoten, ast.Name) and isinstance(knoten.ctx, ast.Store):
                namen.add(knoten.id)
            elif isinstance(knoten, ast.arg):
                namen.add(knoten.arg)
            elif isinstance(knoten, ast.Attribute):
                namen.add(knoten.attr)
    return frozenset(namen)


NAMEN = _namen_im_quellbaum()


def ersetze(text: str) -> str:
    """Ganze Woerter aus der Liste ersetzen, alles andere stehen lassen."""

    def eines(treffer: re.Match[str]) -> str:
        wort = treffer.group(0)
        if wort in TABU or wort in NAMEN:
            return wort
        return UMLAUTE.get(wort, wort)

    return _WORT.sub(eines, text)


def _ist_ausgabe(knoten: ast.Call) -> bool:
    f = knoten.func
    name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
    return name in AUSGEBENDE or name in FEHLER


def _versatz(quelle: str) -> list[int]:
    """Zeichenversatz, an dem jede Zeile beginnt (1-basiert indiziert)."""
    orte = [0, 0]
    for zeile in quelle.splitlines(keepends=True):
        orte.append(orte[-1] + len(zeile))
    return orte


def nutzertexte(quelle: str, alle: bool = False) -> list[tuple[int, int, str]]:
    """Die Stellen im Quelltext, deren Zeichenkette sich aendern wuerde.

    Zurueck kommen Anfang, Ende und der **neue Quelltext** dieser Stelle.

    **Gearbeitet wird auf dem Quelltext, nicht auf dem Wert.** Der erste
    Entwurf nahm den geparsten Wert und suchte ihn mit `str.replace` in der
    Datei -- das misslingt still, sobald eine Zeichenkette aus mehreren
    Literalen zusammengesetzt ist oder in einem f-String steckt. Von 330
    gemeldeten Stellen blieben so viele unveraendert, und das Ergebnis sah
    nach Erfolg aus.
    """
    baum = ast.parse(quelle)
    orte = _versatz(quelle)
    gefunden: list[tuple[int, int, str]] = []
    gesehen: set[tuple[int, int]] = set()

    # Docstrings bleiben unangetastet -- sie liest nur, wer den Code oeffnet.
    docstrings: set[int] = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            koerper = getattr(knoten, "body", None)
            if koerper and isinstance(koerper[0], ast.Expr):
                wert = koerper[0].value
                if isinstance(wert, ast.Constant) and isinstance(wert.value, str):
                    docstrings.add(id(wert))

    kandidaten: list[ast.Constant] = []
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Call) and _ist_ausgabe(knoten):
            kandidaten.extend(
                t
                for t in ast.walk(knoten)
                if isinstance(t, ast.Constant) and isinstance(t.value, str)
            )
        elif isinstance(knoten, ast.Constant) and isinstance(knoten.value, str):
            # Fliesstext, auch ausserhalb eines Aufrufs: Eine Meldung kann
            # einer Variablen zugewiesen und erst spaeter gezeigt werden.
            #
            # **In Testdateien zaehlt jede Zeichenkette.** Sie vergleichen
            # einzelne Woerter -- Schluessel einer Berichtszeile, den Wert
            # einer Zelle, den Text einer Meldung. Schluessel der
            # Konfigurationsdatei sind dabei geschuetzt: Sie sind
            # snake_case, und `laenge_mm` gilt als ein Wort, das in der
            # Liste nicht vorkommt.
            if alle or " " in knoten.value:
                kandidaten.append(knoten)

    for teil in kandidaten:
        if id(teil) in docstrings:
            continue
        if teil.end_lineno is None or teil.end_col_offset is None:
            continue
        anfang = orte[teil.lineno] + teil.col_offset
        ende = orte[teil.end_lineno] + teil.end_col_offset
        if (anfang, ende) in gesehen:
            continue
        gesehen.add((anfang, ende))
        roh = quelle[anfang:ende]
        neu = ersetze(roh)
        if neu != roh:
            gefunden.append((anfang, ende, neu))
    return gefunden


def bearbeite(pfad: Path, schreiben: bool, alle: bool = False) -> int:
    """Eine Datei umstellen. Gibt die Zahl der geaenderten Stellen zurueck."""
    quelle = pfad.read_text(encoding="utf-8")
    stellen = nutzertexte(quelle, alle=alle)
    if not stellen:
        return 0
    # **Von hinten nach vorn**, damit die Versatzangaben gueltig bleiben.
    neu = quelle
    for anfang, ende, ersatz in sorted(stellen, reverse=True):
        neu = neu[:anfang] + ersatz + neu[ende:]
    if schreiben and neu != quelle:
        # Die Probe: Es muss weiter gueltiger Python-Quelltext sein.
        ast.parse(neu)
        pfad.write_text(neu, encoding="utf-8")
    return len(stellen)


def main() -> int:
    """Umstellen. Ohne Angabe nur `src/`, mit `--tests` auch die Tests.

    Die Tests pruefen den Nutzertext Wort fuer Wort -- sie muessen
    mitgehen, sonst pruefen sie eine Schreibweise, die es nicht mehr gibt.
    Schluessel der Konfigurationsdatei sind dabei von selbst geschuetzt:
    Sie sind snake_case, und `laenge_mm` gilt als **ein** Wort, das in der
    Liste nicht vorkommt.
    """
    schreiben = "--schreiben" in sys.argv
    ordner = [WURZEL / "src"]
    if "--tests" in sys.argv:
        ordner.append(WURZEL / "tests")
    gesamt = 0
    for wo in ordner:
        for pfad in sorted(wo.rglob("*.py")):
            # **Dieselbe Regel fuer Quelle und Tests.** Erst war src
            # vorsichtig und tests grosszuegig umgestellt -- dann erwartete
            # ein Test "Pruefansicht", waehrend die Quelle "Pruefansicht"
            # liess, und 59 Tests fielen um. Zwei Regeln fuer denselben
            # Text sind zwei Regeln zum Auseinanderlaufen.
            n = bearbeite(pfad, schreiben, alle=True)
            if n:
                print(f"  {pfad.relative_to(WURZEL)}: {n}")
                gesamt += n
    print(f"\n{gesamt} Stellen" + (" geaendert." if schreiben else " wuerden sich aendern."))
    if not schreiben:
        print("Mit --schreiben wird es wirklich getan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
