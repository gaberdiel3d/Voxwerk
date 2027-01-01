# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Befehl, mit dem ein Bauteil aus einer Konfigurationsdatei gerechnet wird.

Bis hierher fuehrte der Weg nur ueber ein eigenes Python-Skript. Der Anlass
ist gemessen: Der Abnahmefall mit echter CAD-Geometrie hat vier Fehler
gefunden, die 800 Einheitentests nicht gefunden haben. Alle vier treten nur
bei echter Geometrie auf, und keiner davon war an einem Baustein zu sehen --
sie lagen zwischen den gepruefen Bausteinen. Wer selbst rechnen kann, findet
mehr davon.

Zwei Unterbefehle:

    python -m voxwerk pruefe lauf.yaml
    python -m voxwerk rechne lauf.yaml
    python -m voxwerk fortsetze lauf.yaml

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
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from voxwerk import ordnernamen
from voxwerk.analyse.ablauf import SICHERHEIT_STANDARD, ZIEL_ELEMENTE, Kurzlaufplan
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.manufacturing.orientation import GROBFAKTOR, HINWEIS_VOLLER_BAUMRAUM, kurzrechnung
from voxwerk.optimize import (
    Checkpoint,
    lies_checkpoint,
)
from voxwerk.projekt import (
    CHECKPOINT_NPZ,
    _ausgabeordner,
    _lies,
    _pruefe_lage,
    _zeige_aufbau,
    rechne_projekt,
)
from voxwerk.step_export import AUFLOESUNG_STANDARD_MM
from voxwerk.urteil import RUECKGABE_PROGRAMMFEHLER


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
    code = rechne_projekt(
        args.konfiguration,
        getattr(args, "ausgabe", None),
        fortsetzung=fortsetzung,
        warmstart_aus=getattr(args, "weiter_ab", None),
        **_laufangaben(args),
    )
    _werte_in_den_lauf(args, [getattr(args, "ausgabe", None)])
    return code


def _laufangaben(args) -> dict[str, Any]:
    """Was ein einzelner Lauf und jede Runde von „So leicht wie möglich“ gemeinsam haben."""
    return dict(
        lage=args.lage,
        iterationen=args.iterationen,
        kein_nachweis=getattr(args, "kein_nachweis", False),
        # Voreinstellung seit dem 24.11.2026: nicht rechnen (wie im Fenster); nur `--mit-original`
        # oder die Einstellung des Projekts schalten es ein.
        kein_original=not getattr(args, "mit_original", False),
        resonanzen=getattr(args, "resonanzen", None) or 0,
        resonanz_bis_Hz=getattr(args, "resonanz_bis_Hz", None) or 0.0,
        knicken=bool(getattr(args, "knicken", False)),
        stuetzmodus=getattr(args, "stuetzmodus", None),
        ueberschreiben=getattr(args, "ueberschreiben", False),
        speicher_ignorieren=getattr(args, "speicher_ignorieren", False),
        melde=print,
        je_iteration=_fortschritt if args.fortschritt else None,
    )


def _werte_in_den_lauf(args, ordner: Sequence[str | Path | None]) -> None:
    """Bei Läufen aus einer Projektdatei: die benutzten Werte in die Laufordner kopieren und die
    Läufe in die Projektdatei übernehmen (sie stecken in der Datei)."""
    projekt = getattr(args, "projektdatei", None)
    vorhanden = [Path(o) for o in ordner if o is not None and Path(o).is_dir()]
    if projekt is None or not vorhanden:
        return
    from voxwerk.config.projektdatei import schreibe_laufwerte, uebernimm_laeufe

    for lauf in vorhanden:
        schreibe_laufwerte(lauf, projekt)
    uebernimm_laeufe(projekt)


def _suche(args) -> int:
    """„So leicht wie möglich“: jede Runde bekommt einen eigenen Ordner, im Projekt einen Lauf."""
    from voxwerk.leichtsuche import suche_leichtestes

    if args.weiter_ab is not None:
        raise ValueError(
            "„So leicht wie möglich“ und '--weiter-ab' gehen nicht zusammen: Die Suche wählt "
            "selbst, ab welcher Runde sie weiterrechnet."
        )
    projekt = getattr(args, "projektdatei", None)
    eigener = args.ausgabe is not None and not getattr(args, "ausgabe_aus_projekt", False)
    ordner: list[Path] = []

    def ordner_fuer(nummer: int) -> Path:
        if projekt is not None and not eigener:
            from voxwerk.config.projektdatei import naechster_lauf

            ziel = naechster_lauf(projekt)
        else:
            wurzel = _ausgabeordner(args.ausgabe, Path(args.konfiguration))
            ziel = wurzel / ordnernamen.runde(nummer)
        ordner.append(ziel)
        return ziel

    try:
        ergebnis = suche_leichtestes(args.konfiguration, ordner_fuer, **_laufangaben(args))
    finally:
        _werte_in_den_lauf(args, ordner)
    print(f"\n{ergebnis.text}")
    if ergebnis.bestes is not None:
        print(f"Ergebnis: {ergebnis.bestes.ordner}")
    return ergebnis.rueckgabewert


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
    PySide6 laufen, und `voxwerk rechne` darf auf einem Rechner
    ohne Bildschirm nicht an einem fehlenden Fenstersystem scheitern.
    """
    try:
        from voxwerk.ui.qt.fenster import starte
    except ImportError as fehler:
        raise RuntimeError(
            "Die Oberfläche braucht PySide6 und pyvistaqt. Nachinstallieren mit "
            'pip install -e ".[gui]" -- die übrigen Befehle laufen ohne.'
        ) from fehler
    pfad = Path(args.konfiguration) if args.konfiguration else None
    if pfad is not None and not pfad.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{pfad}' gibt es nicht.")
    return starte(pfad)


def feinkern_test(args) -> int:
    """Misst den C-Feinkern gegen Numba auf diesem Rechner (fem/feinkern_messung.py)."""
    from voxwerk.fem.feinkern_messung import als_text, messe
    from voxwerk.ui.sprache import setze_sprache, uebersetze

    setze_sprache(args.sprache)
    print(uebersetze("Messe den Feinkern, das dauert einige Sekunden ..."), flush=True)
    for zeile in als_text(messe(wiederholungen=args.wiederholungen)):
        print(zeile)
    return 0


def dateizuordnung(args) -> int:
    """Trägt die Endung `.sopt` ein, zeigt den Stand oder nimmt sie weg."""
    from voxwerk import dateizuordnung as dz

    if args.pruefen:
        status = dz.pruefe()
        if status.eingetragen:
            print(f"{dz.ENDUNG} gehört zu diesem Programm; Öffnen-Befehl:\n  {status.befehl}")
        elif status.progid:
            print(f"{dz.ENDUNG} gehört zu '{status.progid}', nicht zu diesem Programm.")
        else:
            print(f"{dz.ENDUNG} ist nicht eingetragen (Doppelklick öffnet nichts).")
        return 0
    if args.entfernen:
        print(
            f"Die Zuordnung für {dz.ENDUNG} wurde entfernt."
            if dz.entferne()
            else f"Für {dz.ENDUNG} war keine Zuordnung dieses Programms eingetragen."
        )
        return 0
    pythonw = dz.trage_ein()
    print(
        f"{dz.ENDUNG} ist eingetragen (nur dieses Benutzerkonto). Doppelklick öffnet das Projekt "
        f"mit {pythonw}, ohne Konsolenfenster. Wieder wegnehmen: "
        "voxwerk dateizuordnung --entfernen"
    )
    return 0


def export_step(args) -> int:
    """Schreibt das Ergebnis eines Laufs als STEP (exakte Zonen, exakte Außenflächen)."""
    from voxwerk.step_export import exportiere_ergebnis_step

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
    print(f"\nACHTUNG: {HINWEIS_VOLLER_BAUMRAUM}")
    return 0


def rechne(args) -> int:
    if getattr(args, "so_leicht_wie_moeglich", False):
        return _suche(args)
    return _durchlauf(args, None)


def fortsetze(args) -> int:
    """Setzt einen Lauf aus dem Checkpoint fort.

    Mit M6 verdoppelt sich die Zahl der Gleichungsloesungen je Iteration, und
    aus einer halben Stunde werden rund drei Viertel. Dann ist es keine
    Bequemlichkeit mehr, einen Lauf fortsetzen zu koennen.
    """
    pfad = Path(args.konfiguration)
    ausgabe = getattr(args, "ausgabe", None)
    datei = _ausgabeordner(ausgabe, pfad) / CHECKPOINT_NPZ
    if not ausgabe and not datei.is_file():
        # Gerechnet wurde vielleicht im Fenster mit einer anderen Sprache.
        andere = (pfad.parent / n / CHECKPOINT_NPZ for n in ordnernamen.ERGEBNIS.values())
        datei = next((d for d in andere if d.is_file()), datei)
    if not datei.is_file():
        raise FileNotFoundError(
            f"Im Ordner '{datei.parent}' liegt kein '{CHECKPOINT_NPZ}'. Entweder ist dort kein "
            "Lauf gerechnet worden, oder der Ordner stimmt nicht -- er lässt sich mit "
            "--ausgabe angeben."
        )
    stand = lies_checkpoint(datei)
    print(f"Checkpoint aus Iteration {stand.iteration} gelesen.")
    return _durchlauf(args, stand)


def analysiere(args) -> int:
    """Schätzt in Minuten, bis zu welcher Gewichtsreduktion das Teil hält (Schnellanalyse).

    Kurzläufe auf grobem Gitter ohne Festigkeitsbedingung; Entwurf `docs/schnellanalyse_entwurf.md`.
    Der gewählte Sicherheitsfaktor ersetzt den Faktor des Werkstoffprofils.
    """
    from voxwerk.analyse.ablauf import Kurzlaufplan
    from voxwerk.analyse.ablauf import analysiere as analyse
    from voxwerk.analyse.diagramm import zeichne_diagramm
    from voxwerk.analyse.schnell import bestimme_haltegrenze
    from voxwerk.config.lesen import lies_konfiguration

    pfad = Path(args.konfiguration)
    if not pfad.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{pfad}' gibt es nicht.")
    standard = Kurzlaufplan()
    erg = analyse(
        lies_konfiguration(pfad),
        sicherheit=args.sicherheit,
        ziel_elemente=args.elemente,
        plan=Kurzlaufplan(
            iterationen=args.iterationen,
            strafexponent_alle=standard.strafexponent_alle,
            beta_alle=standard.beta_alle,
        ),
        lage=args.lage,
        melde=print,
    )
    # Neben die Konfiguration schreiben: `rechne` nimmt sie für den Bericht (Schätzung, Diagramm,
    # Vergleich mit dem Ergebnis), wenn sie zur Aufgabe passt.
    from voxwerk.analyse.speicher import analyse_pfad, schreibe_analyse

    schreibe_analyse(analyse_pfad(pfad), erg)
    print(
        f"\nSchnellanalyse nach {erg.sekunden:.0f} s (Sicherheitsfaktor {erg.sicherheit:g}, "
        f"Voxelkante {erg.voxelkante_mm:.2f} mm, {erg.elemente} Elemente):"
    )
    print(
        f"  Sicherheitsfaktor des Werkstoffs: {erg.sicherheit_werkstoff:g} (gilt im Lauf; hier "
        "ersetzt ihn der Faktor oben, er kommt nicht dazu)"
    )
    print(
        "  Auslastung des vollen Entwurfsraums (ohne den Werkstofffaktor): "
        f"{erg.auslastung_voll:.4f} (am Gitter {erg.auslastung_voll_gitter_mm:g} mm)"
    )
    for p in erg.stuetzpunkte:
        wert = "Entwurf zerfällt" if p.r is None else f"R = {p.r:.2f}"
        print(f"  Reduktion {p.reduktion_prozent:.0f} %: {wert}")
    print(f"  {erg.haltegrenze.text}")
    if erg.grenzen:
        print("\n  Größte Reduktion je Sicherheitsfaktor:")
        for faktor in (1.0, 1.5, 2.0, 3.0, 4.0, 5.0):
            if faktor > erg.sicherheiten[-1] + 1e-9:
                break
            h = bestimme_haltegrenze(list(erg.stuetzpunkte), erg.auslastung_voll, sicherheit=faktor)
            wert = "—" if h.reduktion_prozent is None else f"{h.reduktion_prozent:.0f} %"
            zusatz = {"mindestens": " (mindestens)", "zerfall": " (mindestens)"}.get(h.urteil, "")
            print(f"    Faktor {faktor:g}: {wert}{zusatz}")
        if args.diagramm:
            zeichne_diagramm(erg, args.diagramm)
            print(f"  Diagramm: {args.diagramm}")
    return 0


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
        prog="voxwerk",
        description="Topologieoptimierung für FDM-Bauteile und isotrope Werkstoffe.",
    )
    unter = zerleger.add_subparsers(dest="befehl", required=True)

    gemeinsam = argparse.ArgumentParser(add_help=False)
    gemeinsam.add_argument(
        "konfiguration", help="Konfigurationsdatei (.yaml) oder Projektdatei (.sopt)"
    )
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
        help="Druckausrichtungen vergleichen und eine Ausrichtung empfehlen",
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

    pa = unter.add_parser(
        "projekt-anlegen",
        help="eine Konfiguration als Projektdatei (.sopt) speichern: Bauteil und Werte eingebettet",
    )
    pa.add_argument("konfiguration", help="YAML-Konfiguration für das neue Projekt")
    pa.add_argument("--ziel", default=None, metavar="DATEI", help="die Projektdatei (.sopt)")
    pa.add_argument("--name", default=None, help="Projektname; ohne Angabe der Dateiname")
    pa.add_argument("--maschine", default=None, metavar="NAME", help="Name des Maschineneintrags")
    pa.add_argument(
        "--optimierung", default=None, metavar="NAME", help="Name des Optimierungseintrags"
    )
    pa.add_argument(
        "--iterationen",
        type=int,
        default=None,
        metavar="N",
        help="maximale Iterationszahl für Läufe dieses Projekts",
    )
    pa.add_argument(
        "--kein-nachweis", action="store_true", help="Nachweis am fertigen Netz überspringen"
    )
    gruppe_pa = pa.add_mutually_exclusive_group()
    gruppe_pa.add_argument(
        "--mit-original",
        dest="mit_original",
        action="store_true",
        help="Spannung am Netz des Originalbauteils berechnen",
    )
    gruppe_pa.add_argument(
        "--kein-original",
        dest="kein_original",
        action="store_true",
        help="Spannungsberechnung am Originalbauteil überspringen (Voreinstellung)",
    )
    pa.add_argument(
        "--resonanzfrequenzen",
        dest="resonanzen",
        type=int,
        default=None,
        metavar="N",
        help="so viele Resonanzfrequenzen des fertigen Bauteils berechnen (0 bis 20); braucht den "
        "Nachweis am fertigen Netz",
    )
    pa.add_argument(
        "--resonanz-bis",
        dest="resonanz_bis_Hz",
        type=float,
        default=None,
        metavar="HZ",
        help="statt einer Anzahl alle Resonanzfrequenzen bis zu dieser Frequenz in Hz berechnen, "
        "höchstens 20",
    )
    pa.add_argument(
        "--knicken",
        action="store_true",
        help="je Lastfall berechnen, beim Wievielfachen der Last das fertige Bauteil knickt; "
        "braucht den Nachweis am fertigen Netz",
    )
    pa.add_argument(
        "--keine-nachrechnung",
        action="store_true",
        help="im Fenster nach einem Lauf, dessen Festigkeit nicht hält, nicht nach einer "
        "geringeren Gewichtsreduktion fragen",
    )
    pa.set_defaults(fkt=projekt_anlegen)

    pi = unter.add_parser(
        "projekt-info", help="Inhalt einer Projektdatei und Vergleich mit den Bibliotheken"
    )
    pi.add_argument("projekt", help="die Projektdatei (.sopt)")
    pi.set_defaults(fkt=projekt_info)

    pl = unter.add_parser("projekt-laeufe", help="die Läufe eines Projekts auflisten")
    pl.add_argument("projekt", help="die Projektdatei (.sopt)")
    pl.set_defaults(fkt=projekt_laeufe)

    pz = unter.add_parser(
        "projekt-archiv", help="Projekt (und Ergebnisse) in ein ZIP zum Weitergeben packen"
    )
    pz.add_argument("projekt", help="die Projektdatei (.sopt)")
    pz.add_argument("--ziel", default=None, metavar="DATEI", help="das Archiv (.zip)")
    pz.add_argument(
        "--ohne-ergebnisse", action="store_true", help="nur die Projektdatei, ohne Ergebnisse"
    )
    pz.set_defaults(fkt=projekt_archiv)

    an = unter.add_parser(
        "analysiere",
        parents=[gemeinsam],
        help="Schätzen, bis zu welcher Gewichtsreduktion das Teil hält (Kurzläufe, Minuten)",
    )
    an.add_argument(
        "--sicherheit",
        type=float,
        default=SICHERHEIT_STANDARD,
        metavar="FAKTOR",
        help=f"Sicherheitsfaktor auf die Last (mindestens 1; Standard {SICHERHEIT_STANDARD:g})",
    )
    an.add_argument(
        "--diagramm",
        default=None,
        metavar="DATEI",
        help="das Diagramm (größte Reduktion je Sicherheitsfaktor) als PNG schreiben",
    )
    an.add_argument(
        "--elemente",
        type=int,
        default=ZIEL_ELEMENTE,
        metavar="N",
        help=f"Elementzahl des groben Gitters (Voreinstellung {ZIEL_ELEMENTE})",
    )
    an.add_argument(
        "--iterationen",
        type=int,
        default=Kurzlaufplan().iterationen,
        metavar="N",
        help=f"Iterationen je Kurzlauf (Voreinstellung {Kurzlaufplan().iterationen})",
    )
    an.set_defaults(fkt=analysiere)

    o = unter.add_parser("oberflaeche", help="grafische Oberfläche öffnen")
    o.add_argument(
        "konfiguration",
        nargs="?",
        default=None,
        help="Projekt- oder Konfigurationsdatei beim Start öffnen",
    )
    o.add_argument(
        "--oberflaeche",
        choices=("modern",),
        help=argparse.SUPPRESS,
    )
    o.set_defaults(fkt=oberflaeche)

    d = unter.add_parser(
        "dateizuordnung",
        help="Doppelklick auf eine .sopt öffnet das Projekt (Windows, nur dieses Benutzerkonto)",
    )
    d.add_argument("--entfernen", action="store_true", help="Dateizuordnung entfernen")
    d.add_argument("--pruefen", action="store_true", help="aktuelle Dateizuordnung anzeigen")
    d.set_defaults(fkt=dateizuordnung)

    ft = unter.add_parser(
        "feinkern-test",
        help="C-Feinkern gegen Numba auf diesem Rechner messen (einige Sekunden)",
    )
    ft.add_argument(
        "--wiederholungen",
        type=int,
        default=20,
        metavar="N",
        help="Produkte je Kern und Zahlentyp, Median (Voreinstellung 20)",
    )
    ft.add_argument(
        "--sprache", choices=("de", "en"), default="de", help="Sprache der Ausgabe (de oder en)"
    )
    ft.set_defaults(fkt=feinkern_test)

    r = unter.add_parser(
        "rechne", parents=[gemeinsam], help="Optimierung ausführen und Ergebnisbericht erstellen"
    )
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
    gruppe_r = r.add_mutually_exclusive_group()
    gruppe_r.add_argument(
        "--mit-original",
        dest="mit_original",
        action="store_true",
        help="die Spannung am Original (zweite Rechnung am Netz, nur für die Ansicht) "
        "mitrechnen; kostet mehr Zeit als der Nachweis selbst (am Wandwinkel 13 gegen 5 Minuten)",
    )
    gruppe_r.add_argument(
        "--kein-original",
        dest="kein_original",
        action="store_true",
        help="die Spannung am Original nicht rechnen (gilt ohnehin; im Projekt überstimmt der "
        "Schalter die Einstellung 'original_spannung')",
    )
    r.add_argument(
        "--resonanzfrequenzen",
        dest="resonanzen",
        type=int,
        default=None,
        metavar="N",
        help="so viele Resonanzfrequenzen des fertigen Bauteils berechnen (0 bis 20); braucht den "
        "Nachweis am fertigen Netz",
    )
    r.add_argument(
        "--resonanz-bis",
        dest="resonanz_bis_Hz",
        type=float,
        default=None,
        metavar="HZ",
        help="statt einer Anzahl alle Resonanzfrequenzen bis zu dieser Frequenz in Hz berechnen, "
        "höchstens 20",
    )
    r.add_argument(
        "--knicken",
        action="store_true",
        help="je Lastfall berechnen, beim Wievielfachen der Last das fertige Bauteil knickt; "
        "braucht den Nachweis am fertigen Netz",
    )
    r.add_argument(
        "--weiter-ab",
        dest="weiter_ab",
        metavar="LAUFORDNER",
        help="ab dem Optimiererstand dieses Laufs weiterrechnen, etwa mit der empfohlenen "
        "geringeren Gewichtsreduktion; geändert haben darf sich nur die Reduktion. Mit mehr "
        "Reduktion besser ohne diesen Schalter rechnen: Der Entwurf kann sonst zerfallen",
    )
    r.add_argument(
        "--so-leicht-wie-moeglich",
        dest="so_leicht_wie_moeglich",
        action="store_true",
        help="die größte Gewichtsreduktion suchen, die alle Grenzen einhält (höchstens vier ganze "
        "Läufe); braucht 'verformung_mm' im Abschnitt 'ziel' und den Nachweis. Die Reduktion der "
        "Datei wird nicht benutzt; je Runde entsteht ein Unterordner runde_N, im Projekt ein Lauf",
    )
    r.add_argument(
        "--ueberschreiben",
        action="store_true",
        help="einen vorhandenen Lauf im Zielordner überschreiben (sonst bricht der Lauf ab)",
    )
    r.add_argument(
        "--stuetzmodus",
        choices=("ohne", "minimieren", "unbeschraenkt"),
        help="FDM: ohne Stützen, möglichst wenig Stützen oder unbeschränkter Stützbedarf",
    )
    r.add_argument(
        "--speicher-ignorieren",
        dest="speicher_ignorieren",
        action="store_true",
        help="trotz zu wenig freiem Speicher rechnen (der Rechner lagert dann aus)",
    )
    r.set_defaults(
        fkt=rechne,
        fortschritt=True,
        weiter_ab=None,
        kein_nachweis=False,
        kein_original=False,
        mit_original=False,
    )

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
        help=(
            "maximale Gesamtzahl der Iterationen einschließlich bereits abgeschlossener Iterationen"
        ),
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
    fs.add_argument(
        "--stuetzmodus",
        choices=("ohne", "minimieren", "unbeschraenkt"),
        help="denselben Stützmodus wie beim Start angeben, wenn dort der Schalter benutzt wurde",
    )
    fs.set_defaults(fkt=fortsetze, fortschritt=True)

    return zerleger, tuple(unter.choices)


def projekt_anlegen(args) -> int:
    """Packt eine bestehende Konfiguration in eine Projektdatei (Bauteil und Werte eingebettet)."""
    from voxwerk.config.projektdatei import ENDUNG, packe_projekt

    quelle = Path(args.konfiguration)
    ziel = Path(args.ziel) if args.ziel else quelle.with_suffix(ENDUNG)
    datei = packe_projekt(
        ziel,
        quelle,
        name=args.name or ziel.stem,
        iterationen=args.iterationen,
        nachrechnung=not args.keine_nachrechnung,
        nachweis=not args.kein_nachweis,
        original_spannung=bool(getattr(args, "mit_original", False)),
        resonanzfrequenzen=args.resonanzen or 0,
        resonanz_bis_Hz=args.resonanz_bis_Hz or 0.0,
        knicken=args.knicken,
        maschine_name=args.maschine,
        optimierung_name=args.optimierung,
    )
    print(f"Projekt geschrieben: {datei} ({datei.stat().st_size / 1e6:.1f} MB)")
    return 0


_STATUSTEXT = {
    "gleich": "stimmt mit dem Bibliothekseintrag überein",
    "geaendert": "weicht von der Bibliothek ab",
    "fehlt": "fehlt in der Bibliothek",
    "ohne_namen": "stammt aus keinem Eintrag",
}


def projekt_info(args) -> int:
    """Zeigt, was in einer Projektdatei steht, und den Vergleich mit den Bibliotheken."""
    from voxwerk.config.projektdatei import (
        art_text,
        ergebnisordner,
        hinweise_zum_vergleich,
        lies_laeufe,
        lies_projekt,
        vergleiche_projekt,
    )

    datei = Path(args.projekt)
    daten = lies_projekt(datei)
    print(f"Projekt '{daten.meta.get('name', datei.stem)}' ({datei.name})")
    print(
        f"  Format {daten.meta.get('format')}, angelegt {daten.meta.get('angelegt')}, "
        f"Programmversion {daten.meta.get('programmversion')}"
    )
    print(f"  Läufe: {len(lies_laeufe(datei))} in der Projektdatei")
    print(f"  Arbeitsordner der Läufe: {ergebnisordner(datei)}")
    print("  Eingebettet:")
    for name in daten.dateien:
        print(f"    {name}")
    print("  Einstellungen:")
    vergleiche = vergleiche_projekt(daten)
    for v in vergleiche:
        eintrag = f"'{v.name}'" if v.name else "(ohne Namen)"
        print(f"    {art_text(v.art)} {eintrag}: {_STATUSTEXT[v.status]}")
    for satz in hinweise_zum_vergleich(vergleiche):
        print(satz)
    return 0


def projekt_laeufe(args) -> int:
    """Listet die Läufe eines Projekts."""
    from voxwerk.config.projektdatei import ergebnisordner, lies_laeufe

    datei = Path(args.projekt)
    if not datei.is_file():
        raise FileNotFoundError(f"Die Projektdatei '{datei}' gibt es nicht.")
    laeufe = lies_laeufe(datei)
    print(f"Läufe in '{datei.name}' (Arbeitsordner: {ergebnisordner(datei)}):")
    if not laeufe:
        print("  Es gibt noch keinen Lauf.")
        return 0
    for lauf in laeufe:
        print(
            f"  lauf_{lauf.nummer:03d}  {lauf.angelegt:%d.%m.%Y %H:%M}  "
            f"{lauf.urteil or 'ohne Urteil':<14}"
            f"{'Ergebnis' if lauf.hat_ergebnis else '-':<9}{'Bericht' if lauf.hat_bericht else '-'}"
        )
    return 0


def projekt_archiv(args) -> int:
    """Packt ein Projekt (mit oder ohne Ergebnisse) in ein ZIP zum Weitergeben."""
    from voxwerk.config.projektdatei import packe_archiv

    datei = Path(args.projekt)
    ziel = Path(args.ziel) if args.ziel else datei.with_suffix(".zip")
    fertig = packe_archiv(datei, ziel, mit_ergebnissen=not args.ohne_ergebnisse)
    print(f"Archiv geschrieben: {fertig} ({fertig.stat().st_size / 1e6:.1f} MB)")
    return 0


def _projekt_oeffnen(args) -> None:
    """Ist die Konfiguration eine Projektdatei, wird sie geöffnet und ihre Werte gelten.

    Entpackt in den Arbeitsordner, sagt Abweichungen von den Bibliotheken (blockiert nicht) und
    setzt für `rechne` den Arbeitsordner des Laufs (`ergebnisordner(...)/lauf_NNN`; der Lauf kommt
    danach in die Projektdatei) und die Einstellungen der Optimierung aus der Datei, soweit auf der
    Kommandozeile nichts anderes steht.
    """
    from voxwerk.config.projektdatei import (
        ENDUNG,
        hinweise_zum_vergleich,
        letzter_lauf,
        naechster_lauf,
        oeffne_projekt,
        vergleiche_projekt,
    )

    pfad = getattr(args, "konfiguration", None)
    if not pfad or Path(pfad).suffix.lower() != ENDUNG:
        return
    if args.fkt is oberflaeche:
        # Die Oberfläche öffnet die Projektdatei selbst (`Hauptfenster.oeffne`): mit Läufeliste und
        # Speichern in die `.sopt`. Bekäme sie die hier entpackte Konfiguration, sähe sie nur eine
        # YAML-Datei (Doppelklick auf eine `.sopt`, 14.11.2026).
        return
    projekt = Path(pfad)
    offen = oeffne_projekt(projekt)
    print(f"Projekt '{projekt.name}' geöffnet.")
    for satz in hinweise_zum_vergleich(vergleiche_projekt(offen.daten)):
        print(satz)
    args.konfiguration = str(offen.konfiguration)
    args.projektdatei = projekt
    if args.fkt in (rechne, fortsetze):
        o = offen.daten.optimierung
        # Ein Schalter der Kommandozeile ersetzt beide Angaben des Projekts.
        if getattr(args, "resonanzen", None) is None and not getattr(args, "resonanz_bis_Hz", None):
            args.resonanzen = o.resonanzfrequenzen
            if getattr(args, "resonanz_bis_Hz", None) is None:
                args.resonanz_bis_Hz = o.resonanz_bis_Hz
        args.knicken = bool(getattr(args, "knicken", False)) or o.knicken
    if args.fkt is rechne:
        o = offen.daten.optimierung
        args.so_leicht_wie_moeglich = (
            bool(getattr(args, "so_leicht_wie_moeglich", False)) or o.so_leicht_wie_moeglich
        )
        if args.ausgabe is None:
            args.ausgabe_aus_projekt = True
            args.ausgabe = str(naechster_lauf(projekt))
        if args.iterationen is None:
            args.iterationen = o.iterationen
        args.kein_nachweis = bool(args.kein_nachweis) or not o.nachweis
        # Ein ausdrückliches `--kein-original` gewinnt; sonst gilt `--mit-original` oder die
        # Einstellung des Projekts.
        args.mit_original = (
            bool(getattr(args, "mit_original", False)) or bool(o.original_spannung)
        ) and not bool(getattr(args, "kein_original", False))
    elif args.fkt is fortsetze and getattr(args, "ausgabe", None) is None:
        letzter = letzter_lauf(projekt)
        if letzter is None:
            raise ValueError(
                f"Im Projekt '{projekt.name}' gibt es noch keinen Lauf zum Fortsetzen."
            )
        args.ausgabe = str(letzter)


def haupt(argumente: list[str] | None = None) -> int:
    """Einstiegspunkt. Gibt den Rueckgabewert zurueck, statt zu beenden."""
    _ausgabe_auf_utf8()
    zerleger, _befehle = baue_zerleger()
    args = zerleger.parse_args(argumente)
    try:
        _projekt_oeffnen(args)
        return int(args.fkt(args))
    except (ValueError, FileNotFoundError, RuntimeError, MemoryError) as fehler:
        # Eine Abbruchspur waere fuer einen Nutzer keine Auskunft. Die Meldungen
        # des Programms nennen die Stelle und sind deutsch; mehr braucht es
        # hier nicht, und weniger waere zu wenig.
        print(f"Fehler: {fehler}", file=sys.stderr)
        return RUECKGABE_PROGRAMMFEHLER


if __name__ == "__main__":
    raise SystemExit(haupt())
