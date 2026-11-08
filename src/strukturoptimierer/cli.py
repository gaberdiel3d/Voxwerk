"""Der Befehl, mit dem ein Bauteil aus einer Konfigurationsdatei gerechnet wird.

Bis hierher fuehrte der Weg nur ueber ein eigenes Python-Skript. Der Anlass
ist gemessen: Der Abnahmefall mit echter CAD-Geometrie hat vier Fehler
gefunden, die 800 Einheitentests nicht gefunden haben. Alle vier treten nur
bei echter Geometrie auf, und keiner davon war an einem Baustein zu sehen --
sie lagen zwischen den gepruefen Bausteinen. Wer selbst rechnen kann, findet
mehr davon.

Zwei Unterbefehle:

    python -m strukturoptimierer pruefe lauf.yaml
    python -m strukturoptimierer rechne lauf.yaml
    python -m strukturoptimierer fortsetze lauf.yaml

`pruefe` liest die Konfiguration und baut die Aufgabe, **ohne** zu rechnen --
Sekunden statt einer halben Stunde, und es faengt Tippfehler, bevor sie
Rechenzeit kosten. `rechne` zieht den ganzen Weg durch. `fortsetze` nimmt
einen abgebrochenen Lauf aus dem Checkpoint wieder auf, und zwar **bitgenau**:
Der Checkpoint traegt den Bezugswert der Normierung und den Zustand des
Optimierers.

**Was dieser Stand nicht kann.** Die Festigkeit wird seit M6 geprueft
und mitoptimiert, und seit dem 24.10.2026 laeuft der unabhaengige
Nachweis am fertigen Tetraedernetz in jedem Lauf mit. Was offen bleibt,
steht in `projekt.FEHLT_NOCH` -- an **einer** Stelle, nicht an dreien
(Lektion 27). Zweimal ist dieser Satz schon auseinandergelaufen, weil
er mehrfach dastand; hier steht deshalb nur noch der Verweis. Der
Befehl gibt ihn auf der Konsole aus: Wer den Bericht nicht oeffnet,
muss es trotzdem erfahren.

**Der Rueckgabewert ist abgestuft**, denn "Rechnung beendet" und "Bauteil
geprueft" sind zwei Zustaende: 0 heisst, alle verlangten Pruefungen sind
gelaufen und haben nichts gefunden; 2 heisst, der Lauf ist fertig, aber am
Bauteil ist etwas zu beanstanden; 3 heisst, der Lauf ist fertig, aber eine
verlangte Pruefung fehlt oder ist gescheitert; 1 ist ein Programmfehler. Die
Einzelheiten stehen in `status.json` neben dem Bericht, die Bedeutung in
`urteil.py`.

Fehler gehen nach stderr und ergeben den Rueckgabewert 1; die Meldungen sind
deutsch und nennen die Stelle. Eine Abbruchspur waere fuer einen Nutzer keine
Auskunft, sondern eine Zumutung.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.manufacturing.orientation import GROBFAKTOR, kurzrechnung
from strukturoptimierer.optimize import (
    Checkpoint,
    lies_checkpoint,
)
from strukturoptimierer.projekt import (
    CHECKPOINT_NPZ,
    _ausgabeordner,
    _lies,
    _pruefe_lage,
    _zeige_aufbau,
    rechne_projekt,
)
from strukturoptimierer.step_export import AUFLOESUNG_STANDARD_MM


def _fortschritt(zeile) -> None:
    """Eine Zeile je Iteration. Ein halbstuendiger Lauf ohne Lebenszeichen
    laesst den Nutzer raten, ob das Programm noch rechnet oder haengt."""
    print(
        f"    {zeile.iteration:4d}  c = {zeile.nachgiebigkeit:12.4f}  "
        f"V = {zeile.volumenanteil:.4f}  grau {zeile.grauanteil:6.2%}  "
        f"dx = {zeile.aenderung:.4f}  p = {zeile.strafexponent:.1f}  "
        f"beta = {zeile.beta:4.1f}  {zeile.sekunden:5.1f} s",
        flush=True,
    )


def _durchlauf(args, fortsetzung: Checkpoint | None) -> int:
    """Reicht die Eingaben an `projekt.rechne_projekt` weiter.

    Der Weg selbst steht dort. Die Kommandozeile uebersetzt nur Argumente in
    Parameter und schreibt die Meldungen auf die Konsole.
    """
    return rechne_projekt(
        args.konfiguration,
        getattr(args, "ausgabe", None),
        lage=args.lage,
        iterationen=args.iterationen,
        keine_nachrechnung=getattr(args, "keine_nachrechnung", False),
        kein_nachweis=getattr(args, "kein_nachweis", False),
        ueberschreiben=getattr(args, "ueberschreiben", False),
        speicher_ignorieren=getattr(args, "speicher_ignorieren", False),
        fortsetzung=fortsetzung,
        melde=print,
        je_iteration=_fortschritt if args.fortschritt else None,
    )


def pruefe(args) -> int:
    pfad = Path(args.konfiguration)
    konfiguration = _lies(pfad)
    print(f"Konfiguration '{pfad.name}' gelesen und geprüft.")
    _pruefe_lage(konfiguration, args.lage)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=args.lage)
    _zeige_aufbau(aufbau, print)
    print("\nGerechnet wurde nichts -- dafür ist 'rechne' da.")
    return 0


def oberflaeche(args) -> int:
    """Oeffnet die Oberflaeche.

    Qt wird **hier** importiert und nicht oben: Die Engine soll ohne
    PySide6 laufen, und `strukturoptimierer rechne` darf auf einem Rechner
    ohne Bildschirm nicht an einem fehlenden Fenstersystem scheitern.
    """
    try:
        from strukturoptimierer.ui.qt.fenster import starte
    except ImportError as fehler:
        raise RuntimeError(
            "Die Oberfläche braucht PySide6 und pyvistaqt. Nachinstallieren mit "
            'pip install -e ".[gui]" -- die übrigen Befehle laufen ohne.'
        ) from fehler
    pfad = Path(args.konfiguration) if args.konfiguration else None
    if pfad is not None and not pfad.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{pfad}' gibt es nicht.")
    return starte(pfad)


def export_step(args) -> int:
    """Schreibt das Ergebnis eines Laufs als STEP (exakte Zonen, exakte Außenflächen)."""
    from strukturoptimierer.step_export import exportiere_ergebnis_step

    exportiere_ergebnis_step(
        args.ergebnisordner,
        args.ziel,
        melde=print,
        aufloesung_mm=args.aufloesung,
        ebenen=args.ebenen,
    )
    return 0


def ausrichtung(args) -> int:
    """Die Kurzrechnung: welche der genannten Druckrichtungen traegt am besten.

    Konzept: "Vorschlag. Mit Zahlen (Kennwert je Ausrichtung, Abstand zur
    zweiten Wahl, Ueberhang-Aufschlag). ... **Der Nutzer bestaetigt oder legt
    die Ausrichtung selbst fest.**"

    Das 10-Prozent-Band des Konzepts ist nach der Abnahme gestrichen -- es
    fand den einen vorliegenden Gleichstand nicht (244 Prozent gemeldet, 0,39
    nach der Optimierung). Ausgewiesen werden jetzt alle drei Kennwerte
    nebeneinander; die Begruendung steht im Kopf von
    `manufacturing/orientation.py`.

    Deshalb schreibt dieser Befehl die Konfiguration **nicht** um. Er rechnet,
    legt die Zahlen vor und sagt, was zu tun ist -- die Wahl bleibt beim
    Nutzer. Ein Programm, das die Druckrichtung still einsetzt, nimmt ihm eine
    Entscheidung ab, die er besser treffen kann: Er kennt die Oberflaechen,
    auf die es ankommt, und die Maschine, auf der gedruckt wird.
    """
    pfad = Path(args.konfiguration)
    konfiguration = _lies(pfad)
    print(f"Konfiguration '{pfad.name}' gelesen und geprüft.")
    namen = [f.name for f in konfiguration.bettflaechen]
    print(f"  Kandidaten:    {', '.join(namen)}")
    print(
        f"  Voxelkante:    {konfiguration.voxelgroesse_mm:.3g} mm, für die Kurzrechnung "
        f"{konfiguration.voxelgroesse_mm * GROBFAKTOR:.3g} mm"
    )

    print("\nKurzrechnung je Ausrichtung ...")
    begonnen = time.perf_counter()
    vorschlag = kurzrechnung(
        konfiguration, rueckmeldung=lambda name: print(f"  {name} ...", flush=True)
    )
    print(f"  {time.perf_counter() - begonnen:.1f} s\n")
    print(vorschlag)

    print(
        f"\nUm damit zu rechnen: 'richtung_wahl: {vorschlag.empfohlen.name}' in "
        f"'{pfad.name}' eintragen, oder 'rechne ... --lage {vorschlag.empfohlen.name}'. "
        "Geändert wurde nichts -- die Wahl bleibt bei dir."
    )
    print(
        "\nACHTUNG: Die Kurzrechnung bewertet den **vollen** Bauraum, nicht das "
        "optimierte Bauteil. Das Konzept hält fest, dass sich die Rangfolge nach der "
        "Optimierung ändern kann."
    )
    return 0


def rechne(args) -> int:
    return _durchlauf(args, None)


def fortsetze(args) -> int:
    """Setzt einen Lauf aus dem Checkpoint fort.

    Mit M6 verdoppelt sich die Zahl der Gleichungsloesungen je Iteration, und
    aus einer halben Stunde werden rund drei Viertel. Dann ist es keine
    Bequemlichkeit mehr, einen Lauf fortsetzen zu koennen.
    """
    pfad = Path(args.konfiguration)
    datei = _ausgabeordner(getattr(args, "ausgabe", None), pfad) / CHECKPOINT_NPZ
    if not datei.is_file():
        raise FileNotFoundError(
            f"Im Ordner '{datei.parent}' liegt kein '{CHECKPOINT_NPZ}'. Entweder ist dort kein "
            "Lauf gerechnet worden, oder der Ordner stimmt nicht -- er lässt sich mit "
            "--ausgabe angeben."
        )
    stand = lies_checkpoint(datei)
    print(f"Checkpoint aus Iteration {stand.iteration} gelesen.")
    return _durchlauf(args, stand)


def _ausgabe_auf_utf8() -> None:
    """Die Ausgabe auf UTF-8 festlegen, damit Umlaute ankommen.

    **Gemessen, nicht vermutet.** Die Konsole steht auf Codepage 65001,
    Python waehlt fuer eine umgeleitete Ausgabe aber die Locale-Kodierung
    cp1252 -- aus "Größe" wurde dann "Gr??e". Stuerzen wuerde es nicht,
    denn cp1252 kennt die Umlaute; es sieht nur falsch aus, und zwar genau
    dort, wo jemand die Ausgabe in eine Datei schreibt.

    `errors="replace"` als Netz: Eine Meldung darf nie daran scheitern,
    dass ein Zeichen nicht darstellbar ist -- schon gar nicht eine
    Fehlermeldung.
    """
    for strom in (sys.stdout, sys.stderr):
        umstellen = getattr(strom, "reconfigure", None)
        if umstellen is not None:
            umstellen(encoding="utf-8", errors="replace")


def baue_zerleger() -> tuple[argparse.ArgumentParser, tuple[str, ...]]:
    """Der Zerleger und die Namen seiner Unterbefehle, Zweitnamen mitgezaehlt.

    **Als eigene Funktion, damit sich der Abgleich mit der Anleitung
    pruefen laesst.** Genau der hat gefehlt: README und
    Moduldokumentation nannten `pruefe`, angemeldet war nur `prüfe` mit
    Umlaut -- der dokumentierte Aufruf scheiterte mit "invalid choice",
    seit es ihn gibt. Aufgefallen ist es keinem Test, weil alle `haupt`
    direkt aufrufen und dabei die Umlautform tippen.
    """
    zerleger = argparse.ArgumentParser(
        prog="strukturoptimierer",
        description="Topologieoptimierung für FDM-Bauteile aus einer Konfigurationsdatei.",
    )
    unter = zerleger.add_subparsers(dest="befehl", required=True)

    gemeinsam = argparse.ArgumentParser(add_help=False)
    gemeinsam.add_argument("konfiguration", help="die YAML-Datei mit der Aufgabe")
    gemeinsam.add_argument(
        "--lage",
        default=None,
        metavar="NAME",
        help="Name der Bauteillage aus der Konfiguration; ohne Angabe gilt 'richtung_wahl'",
    )

    # **ASCII ist der Hauptname.** `oberflaeche` heisst schon ohne
    # Umlaut; `prüfe` war der Ausreisser. Der Umlaut bleibt als
    # Zweitname gueltig -- wer ihn bisher getippt hat, merkt nichts.
    p = unter.add_parser(
        "pruefe",
        aliases=["prüfe"],
        parents=[gemeinsam],
        help="Konfiguration und Aufbau prüfen, ohne zu rechnen",
    )
    p.set_defaults(fkt=pruefe)

    a = unter.add_parser(
        "ausrichtung",
        parents=[gemeinsam],
        help="die genannten Druckrichtungen kurz durchrechnen und eine vorschlagen",
    )
    a.set_defaults(fkt=ausrichtung)

    e = unter.add_parser(
        "export-step",
        help="das Ergebnis eines Laufs als STEP schreiben (exakte Zonen und Außenflächen)",
    )
    e.add_argument("ergebnisordner", help="der Ordner eines abgeschlossenen Laufs")
    e.add_argument(
        "--ziel",
        default=None,
        metavar="DATEI",
        help="die STEP-Datei; ohne Angabe 'ergebnis.step' im Ergebnisordner",
    )
    e.add_argument(
        "--aufloesung",
        type=float,
        default=AUFLOESUNG_STANDARD_MM,
        metavar="MM",
        help="größte Abweichung der Netzvereinfachung in mm (0 = volle Auflösung, "
        f"Voreinstellung {AUFLOESUNG_STANDARD_MM} mm)",
    )
    e.add_argument(
        "--keine-ebenen",
        dest="ebenen",
        action="store_false",
        help="Dreiecke in einer Ebene nicht zu einer CAD-Fläche zusammenfassen",
    )
    e.set_defaults(fkt=export_step, ebenen=True)

    o = unter.add_parser("oberflaeche", help="die Oberfläche oeffnen")
    o.add_argument(
        "konfiguration",
        nargs="?",
        default=None,
        help="Konfigurationsdatei, die gleich geöffnet wird; ohne Angabe leer starten",
    )
    o.set_defaults(fkt=oberflaeche)

    r = unter.add_parser("rechne", parents=[gemeinsam], help="den ganzen Lauf rechnen")
    r.add_argument(
        "--ausgabe",
        default=None,
        metavar="ORDNER",
        help="Ordner für die Ergebnisse; ohne Angabe 'ergebnis' neben der Konfiguration",
    )
    r.add_argument(
        "--iterationen",
        type=int,
        default=None,
        metavar="N",
        help="Obergrenze der Iterationen statt der Voreinstellung",
    )
    r.add_argument(
        "--still",
        dest="fortschritt",
        action="store_false",
        help="keine Zeile je Iteration ausgeben",
    )
    r.add_argument(
        "--kein-nachweis",
        dest="kein_nachweis",
        action="store_true",
        help="den unabhängigen Nachweis am fertigen Netz überspringen "
        "(spart Vernetzen und eine zweite FE-Rechnung)",
    )
    r.add_argument(
        "--keine-nachrechnung",
        dest="keine_nachrechnung",
        action="store_true",
        help="bei überschrittener Festigkeit keine geringere Reduktion vorschlagen "
        "(spart bis zu drei weitere Läufe)",
    )
    r.add_argument(
        "--ueberschreiben",
        action="store_true",
        help="einen vorhandenen Lauf im Zielordner überschreiben (sonst bricht der Lauf ab)",
    )
    r.add_argument(
        "--speicher-ignorieren",
        dest="speicher_ignorieren",
        action="store_true",
        help="trotz zu wenig freiem Speicher rechnen (der Rechner lagert dann aus)",
    )
    r.set_defaults(fkt=rechne, fortschritt=True, keine_nachrechnung=False, kein_nachweis=False)

    fs = unter.add_parser(
        "fortsetze",
        parents=[gemeinsam],
        help="einen abgebrochenen Lauf aus dem Checkpoint fortsetzen",
    )
    fs.add_argument(
        "--ausgabe",
        default=None,
        metavar="ORDNER",
        help="Ordner mit dem Checkpoint; ohne Angabe 'ergebnis' neben der Konfiguration",
    )
    fs.add_argument(
        "--iterationen",
        type=int,
        default=None,
        metavar="N",
        help="Obergrenze der Iterationen, vom Anfang gezählt -- nicht die Zahl der weiteren",
    )
    fs.add_argument(
        "--still",
        dest="fortschritt",
        action="store_false",
        help="keine Zeile je Iteration ausgeben",
    )
    fs.add_argument(
        "--speicher-ignorieren",
        dest="speicher_ignorieren",
        action="store_true",
        help="trotz zu wenig freiem Speicher rechnen (der Rechner lagert dann aus)",
    )
    fs.set_defaults(fkt=fortsetze, fortschritt=True)

    return zerleger, tuple(unter.choices)


def haupt(argumente: list[str] | None = None) -> int:
    """Einstiegspunkt. Gibt den Rueckgabewert zurueck, statt zu beenden."""
    _ausgabe_auf_utf8()
    zerleger, _befehle = baue_zerleger()
    args = zerleger.parse_args(argumente)
    try:
        return int(args.fkt(args))
    except (ValueError, FileNotFoundError, RuntimeError, MemoryError) as fehler:
        # Eine Abbruchspur waere fuer einen Nutzer keine Auskunft. Die Meldungen
        # des Programms nennen die Stelle und sind deutsch; mehr braucht es
        # hier nicht, und weniger waere zu wenig.
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(haupt())
