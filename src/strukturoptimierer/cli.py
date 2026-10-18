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

**Was dieser Stand nicht kann.** Ohne M6 gibt es keinen
Festigkeitsnachweis. Ein Ergebnis, das steif ist und die Zielmasse trifft,
sieht fertig aus und ist es nicht. Der Bericht weist den Abschnitt als offen
aus, und dieser Befehl sagt es zusaetzlich auf der Konsole -- wer den Bericht
nicht oeffnet, muss es trotzdem erfahren.

Fehler gehen nach stderr und ergeben einen Rueckgabewert ungleich null; die
Meldungen sind deutsch und nennen die Stelle. Eine Abbruchspur waere fuer
einen Nutzer keine Auskunft, sondern eine Zumutung.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from strukturoptimierer.config.lesen import (
    KURZSIMULATION,
    lies_konfiguration,
    schreibe_konfiguration_hash,
)
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.manufacturing.brueckenpruefung import pruefe_bruecken
from strukturoptimierer.manufacturing.mindestdurchmesser import (
    finde_duenne_stellen,
    miss_am_netz,
)
from strukturoptimierer.manufacturing.orientation import GROBFAKTOR, kurzrechnung
from strukturoptimierer.optimize import (
    Checkpoint,
    Konstanten,
    fuehre_lauf_aus,
    groessen,
    lies_checkpoint,
    schaetze,
)
from strukturoptimierer.optimize.ablauf import fuehre_festigkeitslauf_aus
from strukturoptimierer.optimize.nachrechnung import (
    baue_laeufer,
    beurteile,
    rechne_nach,
)
from strukturoptimierer.optimize.planer import aus_zeiten, dauer_als_text, zahl_als_text
from strukturoptimierer.postprocess.netz import zu_netz
from strukturoptimierer.report import (
    BERICHT_HTML,
    DICHTEFELD_NPZ,
    ERGEBNIS_STL,
    KONFIGURATION_YAML,
    PRUEFANSICHT_HTML,
    VERLAUF_JSONL,
    baue_bericht,
    kopiere_konfiguration,
    schreibe_bericht,
    schreibe_dichtefeld,
    schreibe_stl,
)
from strukturoptimierer.strength import MODENNAMEN, pruefe_festigkeit
from strukturoptimierer.ui.pruefansicht import pruefansicht

# Vier Voxel in einer Schicht sind bei dieser Aufloesung kein Bauteil, sondern
# ein Bruchstueck der Binarisierung. Begruendung in `design.mindestgroesse`.
#
# Dass eine *Flaeche* die Breite nicht begrenzt, ist bekannt und gemessen: Ein
# Band von einer Voxelkante Breite und vier Laenge kommt damit als "tragend"
# durch. Vorgemerkt in `docs/arbeitsstand.md`; das richtige Mass waere die
# Dicke. Die beiden Zahlen hier zu verschweigen waere schlimmer -- die
# Kruemelgrenze trennt richtig, *was* ein Merkmal ist, nur nicht, *ob es dick
# genug ist*. Dafuer ist `finde_duenne_stellen` da.
KRUEMEL_VOXEL = 4.0

CHECKPOINT_NPZ = "checkpoint.npz"

# **Was am Ende eines Laufs noch nicht gesagt werden kann.** M6 ist beisammen
# -- Bedingung, Nachweis und Nachrechnung laufen --, und der unabhaengige
# Nachweis auf dem Tetraedernetz gibt es seit M3. Er vergleicht aber nur
# **Nachgiebigkeit und Volumen**. Die Festigkeit auf diesem Netz verlangt das
# Konzept ebenfalls ("Dieselbe Festigkeitsformel wie in der Optimierung, aus
# dem Spannungstensor je Element"), und sie fehlt. Solange steht fuer die
# Festigkeit das eigene Voxel-FE gegen sich selbst: Treppenraender und
# Glaettung sind in Pruefung und Optimierung dieselben, ein Fehler darin
# faellt also in beiden gleich aus.
FEHLT_NOCH = (
    "Der Nachweis am geglaetteten Tetraedernetz laeuft nicht aus diesem Programm "
    "heraus. Gebaut und gemessen ist er -- Nachgiebigkeit, Volumen und seit dem "
    "18.10.2026 auch die Festigkeit --, aber als Bibliotheksfunktion fuer Tests und "
    "Spikes, nicht als Schritt dieses Ablaufs. Was Sie hier sehen, ist also mit "
    "demselben Verfahren geprueft, mit dem gerechnet wurde; Diskretisierung und "
    "Glaettung sind damit nicht bestaetigt. Zur Groessenordnung: Am Zugstab lag die "
    "Auslastung auf dem Netz 12,5 Prozent **hoeher** als auf dem Voxelmodell."
)


def _lies(pfad: Path):
    """Konfiguration lesen, mit einer klaren Meldung statt einer Spur."""
    if not pfad.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{pfad}' gibt es nicht.")
    return lies_konfiguration(pfad)


def _pruefe_lage(konfiguration, gewaehlt: str | None) -> None:
    """Prueft die Lage, **bevor** die Geometrie geladen wird.

    `baue_aufgabe` prueft denselben Namen noch einmal -- aber erst, nachdem es
    die CAD-Datei geladen und vernetzt hat. Bei einem echten Bauteil ist das
    eine Minute, die ein Tippfehler nicht kosten muss. Die Pruefung hier
    ersetzt die dortige nicht, sie kommt ihr nur zuvor.
    """
    namen = [flaeche.name for flaeche in konfiguration.bettflaechen]
    if gewaehlt is not None:
        if gewaehlt not in namen:
            raise ValueError(
                f"Die Bauteillage '{gewaehlt}' steht nicht in der Konfiguration. "
                f"Angegeben sind: {', '.join(namen)}."
            )
        return
    if konfiguration.richtung_wahl == KURZSIMULATION:
        raise ValueError(
            "In der Konfiguration steht 'richtung_wahl: kurzsimulation'. Welche Lage das "
            "ist, sagt der Befehl 'ausrichtung' -- er rechnet die Kandidaten durch und "
            "legt die Zahlen vor. Danach die Lage mit --lage angeben "
            f"({', '.join(namen)}) oder 'richtung_wahl' auf einen dieser Namen setzen. "
            "Die Wahl bleibt beim Nutzer; das Programm setzt sie nicht selbst ein."
        )


def _zeige_aufbau(aufbau) -> None:
    """Was ein Nutzer sehen muss, um zu erkennen, ob er das Richtige rechnet."""
    gitter = aufbau.aufgabe.gitter
    zonen = aufbau.aufgabe.zonen
    print(f"  Bauteillage:   {aufbau.bettflaeche.name}")
    print(
        f"  Gitter:        {gitter.nelx} x {gitter.nely} x {gitter.nelz} "
        f"= {gitter.nel} Elemente, Voxelkante {gitter.h_mm:.3g} mm"
    )
    print(
        f"  Zonen:         {zonen.n_aktiv} aktiv, {int(zonen.fest.sum())} geschuetzt, "
        f"{int(zonen.leer.sum())} leer"
    )
    # **Was ohne Rechnung feststeht, steht hier.** Konzept, "Regeln fuer die
    # Numerik": Der Planer nennt vor jedem Lauf Elementzahl, Freiheitsgrade,
    # Speicher und Zeit. Die ersten drei kosten nichts -- die Zeit braucht
    # eine Messung und kommt deshalb erst waehrend des Laufs (siehe
    # `_fortschritt_mit_hochrechnung`).
    g = groessen(aufbau.aufgabe)
    print(
        f"  Gleichungen:   {zahl_als_text(g.freie_freiheitsgrade)} freie Freiheitsgrade "
        f"von {zahl_als_text(g.freiheitsgrade)}, Matrix "
        f"{zahl_als_text(g.matrixeintraege)} Eintraege ({g.matrixspeicher_mb:.1f} MB)"
    )
    print(f"  Zielmasse:     {aufbau.aufgabe.zielmasse_t() * 1e6:.3f} g")
    print(f"  Voxelvolumen:  {aufbau.volumenabweichung:+.2%} gegen das CAD-Volumen")
    for warnung in aufbau.warnungen:
        print(f"  Warnung:       {warnung}")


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


# Nach so vielen Iterationen steht die erste Hochrechnung. Vier, weil die
# erste verworfen wird (einmaliger Aufbau) und drei Werte einen Median haben,
# der sich von einem Ausreisser nicht ziehen laesst.
HOCHRECHNUNG_AB = 4

# Und danach alle so viele Iterationen wieder. **Nachfuehren ist noetig, nicht
# nur huebsch:** Gemessen am Kragarm mit 9.920 Elementen
# (`spikes/planer_abweichung.py`) kostete der Anlauf 1,225 s je Iteration, der
# ganze Lauf im Median 1,638 s -- 34 Prozent mehr. Eine einmal gemeldete Zahl
# bliebe also dauerhaft zu niedrig stehen. Mit jedem Nachfuehren deckt die
# Messung mehr vom Lauf ab und die Schaetzung wird von selbst richtig.
HOCHRECHNUNG_ALLE = 25


def _fortschritt_mit_hochrechnung(aufgabe, konstanten, ab: int, zeigen: bool):
    """Sammelt die Iterationszeiten und fuehrt die Hochrechnung nach.

    **Der Lauf zahlt dafuer nichts.** Die Schleife stoppt jede Iteration
    ohnehin; ein eigener Kalibrierlauf waere bei 150 Iterationen rund drei
    Prozent Rechenzeit fuer eine Zahl, die schon da ist. Das Konzept
    verlangt die Schaetzung "vor jedem Lauf" -- wer sie **vor** dem Start
    braucht, etwa fuer einen Schieber in der Oberflaeche, nimmt
    `planer.plane`.
    """
    zeiten: list[float] = []
    gross = groessen(aufgabe)
    geplant = max(konstanten.max_iterationen - ab, 1)

    def rueckmeldung(zeile) -> None:
        if zeigen:
            _fortschritt(zeile)
        zeiten.append(float(zeile.sekunden))
        gefahren = len(zeiten)
        if gefahren < HOCHRECHNUNG_AB or (gefahren - HOCHRECHNUNG_AB) % HOCHRECHNUNG_ALLE:
            return
        offen = geplant - gefahren
        if offen < 1:
            return

        # **Die letzten Iterationen, nicht alle.** Gemessen stieg die Zeit je
        # Iteration von 1,314 s (1-25) auf 1,794 s (51-75) und fiel dann auf
        # 1,614 s. Ein Median ueber den ganzen Verlauf laeuft dem hinterher;
        # ein Fenster folgt ihm. Die erste Zahl des Fensters faellt in
        # `aus_zeiten` weg -- beim ersten Mal ist das genau der einmalige
        # Aufbau, spaeter einer von 26 Messwerten, also ohne Gewicht.
        punkt = aus_zeiten(zeiten[-(HOCHRECHNUNG_ALLE + 1) :], gross)
        schaetzung = schaetze([punkt], ziel=gross, iterationen=offen)
        hinweis = (
            f" Die erste Iteration kostete das {punkt.aufschlag_der_ersten:.1f}-fache "
            "(einmaliger Aufbau); der Anlauf ist billiger als der Lauf, die Zahl ist "
            "also eine untere Schranke."
            if gefahren == HOCHRECHNUNG_AB
            else ""
        )
        print(
            f"    Hochrechnung nach {gefahren} Iterationen: "
            f"{schaetzung.sekunden_je_iteration:.2f} s je Iteration, noch rund "
            f"{dauer_als_text(schaetzung.sekunden_gesamt)} fuer {offen} Iterationen."
            f"{hinweis}",
            flush=True,
        )

    return rueckmeldung


def pruefe(args) -> int:
    pfad = Path(args.konfiguration)
    konfiguration = _lies(pfad)
    print(f"Konfiguration '{pfad.name}' gelesen und geprueft.")
    _pruefe_lage(konfiguration, args.lage)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=args.lage)
    _zeige_aufbau(aufbau)
    print("\nGerechnet wurde nichts -- dafuer ist 'rechne' da.")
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
            "Die Oberflaeche braucht PySide6 und pyvistaqt. Nachinstallieren mit "
            'pip install -e ".[gui]" -- die uebrigen Befehle laufen ohne.'
        ) from fehler
    pfad = Path(args.konfiguration) if args.konfiguration else None
    if pfad is not None and not pfad.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{pfad}' gibt es nicht.")
    return starte(pfad)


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
    print(f"Konfiguration '{pfad.name}' gelesen und geprueft.")
    namen = [f.name for f in konfiguration.bettflaechen]
    print(f"  Kandidaten:    {', '.join(namen)}")
    print(
        f"  Voxelkante:    {konfiguration.voxelgroesse_mm:.3g} mm, fuer die Kurzrechnung "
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
        "Geaendert wurde nichts -- die Wahl bleibt bei dir."
    )
    print(
        "\nACHTUNG: Die Kurzrechnung bewertet den **vollen** Bauraum, nicht das "
        "optimierte Bauteil. Das Konzept haelt fest, dass sich die Rangfolge nach der "
        "Optimierung aendern kann."
    )
    return 0


def _ausgabeordner(args, pfad: Path) -> Path:
    return Path(args.ausgabe) if args.ausgabe else pfad.parent / "ergebnis"


def _kennung(pfad: Path, aufbau) -> dict[str, str]:
    """Woran ein Checkpoint erkennt, ob er zu dieser Aufgabe gehoert.

    Die Elementzahl allein genuegt nicht: Dasselbe Bauteil in zwei
    Bauteillagen hat dieselbe -- am Testteil 46 800 Elemente, davon 31 668
    aktiv, in beiden Lagen. Deshalb stehen hier Lage und Konfigurations-Hash
    mit drin.
    """
    gitter = aufbau.aufgabe.gitter
    return {
        "konfiguration": schreibe_konfiguration_hash(pfad),
        "bauteillage": aufbau.bettflaeche.name,
        "gitter": f"{gitter.nelx}x{gitter.nely}x{gitter.nelz}",
        "aktive_elemente": str(aufbau.aufgabe.zonen.n_aktiv),
    }


def rechne(args) -> int:
    return _durchlauf(args, None)


def fortsetze(args) -> int:
    """Setzt einen Lauf aus dem Checkpoint fort.

    Mit M6 verdoppelt sich die Zahl der Gleichungsloesungen je Iteration, und
    aus einer halben Stunde werden rund drei Viertel. Dann ist es keine
    Bequemlichkeit mehr, einen Lauf fortsetzen zu koennen.
    """
    pfad = Path(args.konfiguration)
    datei = _ausgabeordner(args, pfad) / CHECKPOINT_NPZ
    if not datei.is_file():
        raise FileNotFoundError(
            f"Im Ordner '{datei.parent}' liegt kein '{CHECKPOINT_NPZ}'. Entweder ist dort kein "
            "Lauf gerechnet worden, oder der Ordner stimmt nicht -- er laesst sich mit "
            "--ausgabe angeben."
        )
    stand = lies_checkpoint(datei)
    print(f"Checkpoint aus Iteration {stand.iteration} gelesen.")
    return _durchlauf(args, stand)


def _durchlauf(args, fortsetzung: Checkpoint | None) -> int:
    pfad = Path(args.konfiguration)
    konfiguration = _lies(pfad)
    print(f"Konfiguration '{pfad.name}' gelesen und geprueft.")
    _pruefe_lage(konfiguration, args.lage)

    ziel = _ausgabeordner(args, pfad)
    ziel.mkdir(parents=True, exist_ok=True)

    aufbau = baue_aufgabe(konfiguration, bettflaeche=args.lage)
    _zeige_aufbau(aufbau)
    aufgabe = aufbau.aufgabe
    kennung = _kennung(pfad, aufbau)

    if fortsetzung is not None:
        # **Lieber abbrechen als still weiterrechnen.** Ein Checkpoint aus
        # einer anderen Lage passt zahlenmaessig, und das Ergebnis waere nach
        # einer halben Stunde falsch, ohne dass es jemand merkt.
        abweichungen = fortsetzung.passt_zu(kennung)
        if abweichungen:
            raise ValueError(
                "Der Checkpoint gehoert nicht zu dieser Aufgabe: "
                + "; ".join(abweichungen)
                + ". Fortsetzen wuerde ein falsches Ergebnis liefern."
            )
        if not fortsetzung.zustand:
            print(
                "  Hinweis:       Der Checkpoint traegt keinen Optimiererzustand (aeltere "
                "Datei). Der Lauf setzt fort, aber nicht bitgenau."
            )

    konstanten = (
        Konstanten() if args.iterationen is None else Konstanten(max_iterationen=args.iterationen)
    )

    # **Vor dem Lauf, nicht danach.** Das Konzept verlangt, dass die
    # Pruefansicht mit dem Ergebnis gespeichert wird. Geschrieben wird sie
    # hier, damit sie auch dann da ist, wenn der Lauf abbricht -- dann sagt
    # sie wenigstens, womit gerechnet wurde.
    schreibe_bericht(
        ziel / PRUEFANSICHT_HTML,
        pruefansicht(aufgabe, warnungen=aufbau.warnungen, konstanten=konstanten),
    )
    print(f"  Pruefansicht:  {ziel / PRUEFANSICHT_HTML}")
    ab = 0 if fortsetzung is None else fortsetzung.iteration
    if ab >= konstanten.max_iterationen:
        raise ValueError(
            f"Der Checkpoint steht bei Iteration {ab}, die Obergrenze ist "
            f"{konstanten.max_iterationen}. Es ist nichts mehr zu rechnen -- setze die "
            "Obergrenze mit --iterationen hoeher; sie zaehlt vom Anfang, nicht ab hier."
        )
    print(
        f"\nLauf, Iteration {ab} bis hoechstens {konstanten.max_iterationen}:"
        if ab
        else f"\nLauf, hoechstens {konstanten.max_iterationen} Iterationen:"
    )
    begonnen = time.perf_counter()

    # Der Verlauf wird waehrend des Laufs geschrieben, nicht danach: Bricht ein
    # langer Lauf ab, ist er dann trotzdem da. Dasselbe gilt fuer den
    # Checkpoint -- ohne ihn waere die Rechenzeit verloren. Wird ein Lauf
    # verworfen, ueberschreibt der zweite diese Dateien; sie beschreiben also
    # immer den **abgelieferten** Lauf.
    def _laufe(mit_festigkeit: bool):
        if not mit_festigkeit:
            print("  Lauf verworfen, rechne ohne Festigkeitsbedingung neu ...")
        return fuehre_lauf_aus(
            aufgabe,
            konstanten=konstanten,
            protokoll_datei=ziel / VERLAUF_JSONL,
            checkpoint_datei=ziel / CHECKPOINT_NPZ,
            kennung=kennung,
            rueckmeldung=_fortschritt_mit_hochrechnung(aufgabe, konstanten, ab, args.fortschritt),
            start=None if fortsetzung is None else fortsetzung.x,
            erste_iteration=ab,
            bezug=None if fortsetzung is None else fortsetzung.bezug,
            optimiererzustand=None if fortsetzung is None else fortsetzung.zustand,
            # Nur mit Bedingung: Ein unbeschraenkter Lauf hat keine, und die
            # Normierungen eines Checkpoints wuerden dann nicht passen.
            normierungen=(
                fortsetzung.normierungen if mit_festigkeit and fortsetzung is not None else None
            ),
            mit_festigkeit=mit_festigkeit,
        )

    ablauf = fuehre_festigkeitslauf_aus(_laufe)
    lauf = ablauf.lauf
    dauer = time.perf_counter() - begonnen
    ergebnis = lauf.ergebnis
    if ablauf.verworfen is not None:
        print(
            f"  Die Festigkeitsbedingung war beim bestellten Volumen nicht einzuhalten "
            f"(G = {ablauf.verworfenes_g:.3f}, Grenze 1,0). Abgeliefert ist der Entwurf "
            "ohne Bedingung."
        )
    # **Die Zeit gilt fuer alles, was gerechnet wurde.** Wurde ein Lauf
    # verworfen, stecken zwei darin, die Iterationszahl gehoert aber zum
    # abgelieferten. Ohne den Zusatz saehe es aus, als haette dieser Lauf
    # doppelt so lange gebraucht.
    umfang = " (beide Laeufe)" if ablauf.verworfen is not None else ""
    print(
        f"  {ergebnis.abbruchgrund} nach {ergebnis.iterationen} Iterationen, "
        f"{dauer / 60:.1f} min{umfang}"
    )
    print(
        f"  Nachgiebigkeit {ergebnis.nachgiebigkeit:.4f} N*mm, Grauanteil "
        f"{ergebnis.grauanteil:.2%}, Masse {lauf.erreichte_masse_t * 1e6:.3f} g "
        f"({lauf.massenabweichung:+.2%} gegen das Ziel)"
    )

    # --- Ausgaben ------------------------------------------------------- #
    warnungen = list(lauf.warnungen)
    netz = zu_netz(ergebnis.dichte, aufgabe.gitter)
    netzbefund = schreibe_stl(netz, ziel / ERGEBNIS_STL)
    schreibe_dichtefeld(ziel / DICHTEFELD_NPZ, ergebnis.dichte, aufgabe.gitter)
    _, hash_ = kopiere_konfiguration(pfad, ziel / KONFIGURATION_YAML)

    brueckenbefund = pruefe_bruecken(
        netz,
        schichthoehe_mm=aufgabe.drucker.schichthoehe_mm,
        winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
        bruecken_laenge_mm=aufgabe.drucker.bruecken_laenge_mm,
    )

    # **Am binarisierten Ergebnis, mit drei Materialwerten.** Das kostet drei
    # Faktorisierungen je Lastfall -- am Testteil rund eine Minute gegen 24
    # Minuten Optimierung. Dafuer erfaehrt der Nutzer, ob sein Teil haelt;
    # ohne die Pruefung saehe ein steifes Ergebnis fertig aus und waere es
    # nicht.
    print("\nFestigkeitspruefung am binarisierten Ergebnis ...")
    festigkeit = pruefe_festigkeit(aufgabe, ergebnis.dichte)
    niedrig, mittel, hoch = festigkeit.bereich
    print(
        f"  Auslastung {mittel:.3f} ({'haelt' if festigkeit.in_ordnung else 'UEBERSCHRITTEN'}), "
        f"Bereich {niedrig:.3f} bis {hoch:.3f} ueber die drei Materialwerte"
    )
    print(
        f"  hoechste Auslastung im Lastfall {festigkeit.schlimmster.lastfall}, "
        f"fuehrende Mode: {MODENNAMEN.get(festigkeit.schlimmster.mode, '?')}"
    )
    warnungen.extend(festigkeit.warnungen)

    # **Die Nachrechnung.** Konzept: "Liegt der bewertete Index trotzdem ueber
    # der Grenze ..., rechnet das Programm bis zu dreimal mit geringerer
    # Gewichtsreduktion neu (Warmstart) und schlaegt dem Nutzer die hoechste
    # Reduktion vor, die haelt." Sie kostet im schlimmsten Fall drei weitere
    # Laeufe; `--keine-nachrechnung` schaltet sie ab, damit ein langer Lauf
    # nicht unversehens vervierfacht wird.
    vorschlag = None
    if not festigkeit.in_ordnung and not args.keine_nachrechnung:
        print("\nDie Festigkeit haelt nicht. Nachrechnung mit geringerer Reduktion ...")
        erster = beurteile(aufgabe, ergebnis)
        vorschlag = rechne_nach(
            aufgabe,
            erster,
            baue_laeufer(konstanten=konstanten, verfahren="automatisch"),
        )
        print(f"  {vorschlag.grund}")
        for nummer, d in enumerate(vorschlag.durchlaeufe[1:], start=1):
            print(
                f"  Durchlauf {nummer}: {d.gewichtsreduktion_prozent:.1f} % Reduktion, "
                f"Auslastung {d.auslastung:.3f} -- {'haelt' if d.haelt else 'ueberschritten'}"
            )
        if vorschlag.empfohlen is not None:
            print(
                f"  Vorschlag: {vorschlag.empfohlen.gewichtsreduktion_prozent:.1f} % "
                f"Gewichtsreduktion statt der bestellten "
                f"{aufgabe.ziel.gewichtsreduktion_prozent:.1f} %. Das Ziel der "
                "Konfiguration bleibt unveraendert."
            )
    elif not festigkeit.in_ordnung:
        print("  Nachrechnung abgeschaltet (--keine-nachrechnung).")

    # Gemessen wird am **fertigen Netz**, nicht am Voxelfeld: Das Netz ist, was
    # der Nutzer druckt. Zwei verschiedene Messungen, beide noetig --
    # `miss_am_netz` gibt die Groesse eines Merkmals, `finde_duenne_stellen`
    # findet eine duenne Stelle *an* einem dicken Koerper. Genau so sehen
    # Optimierungsergebnisse aus: duenne Streben an dicken Knoten, alles ein
    # Zusammenhangsgebiet. Die Begruendung steht bei `finde_duenne_stellen`.
    gefordert = aufgabe.drucker.min_durchmesser_xy_mm
    duennebefund = finde_duenne_stellen(
        netz,
        schichthoehe_mm=aufgabe.drucker.schichthoehe_mm,
        min_durchmesser_mm=gefordert,
    )
    mindestmessung = miss_am_netz(
        netz,
        schichthoehe_mm=aufgabe.drucker.schichthoehe_mm,
        kruemelgrenze_mm2=KRUEMEL_VOXEL * aufgabe.gitter.h_mm**2,
    )

    bericht = baue_bericht(
        eingaben={
            "Konfiguration": pfad.name,
            "Konfigurations-Hash": hash_,
            "Bauteil": konfiguration.bauraum_datei.name,
            "Bauteillage": aufbau.bettflaeche.name,
            "Voxelkante": f"{aufgabe.gitter.h_mm:.3g} mm",
            "Elemente": f"{aufgabe.gitter.nel} ({aufgabe.zonen.n_aktiv} aktiv)",
            "Werkstoff": aufgabe.material.name,
        },
        konstanten={
            "Iterationen (hoechstens)": str(konstanten.max_iterationen),
            "gerechnete Iterationen": str(ergebnis.iterationen),
            "Bewegungsgrenze": f"{konstanten.bewegungsgrenze:.3g}",
            "Strafexponent p": f"{konstanten.strafexponent_start:.3g} bis "
            f"{konstanten.strafexponent_ende:.3g}",
            "Projektionsschaerfe beta": f"{konstanten.beta_start:.3g} bis "
            f"{konstanten.beta_ende:.3g}",
            "Filterradius R_xy": f"{lauf.r_xy_mm:.3g} mm",
            "Abbruchgrund": ergebnis.abbruchgrund,
        },
        massen={
            "Zielmasse": aufgabe.zielmasse_t(),
            "erreichte Masse": lauf.erreichte_masse_t,
            "mit geschuetzten Zonen": lauf.gesamtmasse_t,
        },
        netzbefund=netzbefund,
        mindestmessung=mindestmessung,
        duennebefund=duennebefund,
        mindestdurchmesser_mm=gefordert,
        brueckenbefund=brueckenbefund,
        festigkeitspruefung=festigkeit,
        vorschlag=vorschlag,
        verworfenes_g=ablauf.verworfenes_g,
        warnungen=warnungen,
    )
    schreibe_bericht(ziel / BERICHT_HTML, bericht)

    print(f"\nGeschrieben nach '{ziel}':")
    for name in (
        BERICHT_HTML,
        ERGEBNIS_STL,
        DICHTEFELD_NPZ,
        VERLAUF_JSONL,
        KONFIGURATION_YAML,
        CHECKPOINT_NPZ,
    ):
        print(f"  {name}")

    print(f"\nACHTUNG: {FEHLT_NOCH}")
    if not brueckenbefund.in_ordnung:
        print(
            f"Die Netzpruefung beanstandet {len(brueckenbefund.meldungen)} Stelle(n) -- "
            "Einzelheiten im Bericht."
        )
    if not duennebefund.in_ordnung:
        # Der Anteil zuerst, die Anzahl danach: Die Anzahl waechst mit der Zahl
        # der Schnitte und sagt damit etwas ueber die Abtastung, nicht ueber
        # das Bauteil. Begruendung bei `Duennebefund`.
        print(
            f"{duennebefund.anteil:.2%} der geschnittenen Flaeche ist duenner als die "
            f"geforderten {gefordert:.3g} mm ({len(duennebefund.stellen)} Stellen in "
            f"{duennebefund.schichten} Schichten) -- Einzelheiten im Bericht."
        )
    return 0


def haupt(argumente: list[str] | None = None) -> int:
    """Einstiegspunkt. Gibt den Rueckgabewert zurueck, statt zu beenden."""
    zerleger = argparse.ArgumentParser(
        prog="strukturoptimierer",
        description="Topologieoptimierung fuer FDM-Bauteile aus einer Konfigurationsdatei.",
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

    p = unter.add_parser(
        "pruefe",
        parents=[gemeinsam],
        help="Konfiguration und Aufbau pruefen, ohne zu rechnen",
    )
    p.set_defaults(fkt=pruefe)

    a = unter.add_parser(
        "ausrichtung",
        parents=[gemeinsam],
        help="die genannten Druckrichtungen kurz durchrechnen und eine vorschlagen",
    )
    a.set_defaults(fkt=ausrichtung)

    o = unter.add_parser("oberflaeche", help="die Oberflaeche oeffnen")
    o.add_argument(
        "konfiguration",
        nargs="?",
        default=None,
        help="Konfigurationsdatei, die gleich geoeffnet wird; ohne Angabe leer starten",
    )
    o.set_defaults(fkt=oberflaeche)

    r = unter.add_parser("rechne", parents=[gemeinsam], help="den ganzen Lauf rechnen")
    r.add_argument(
        "--ausgabe",
        default=None,
        metavar="ORDNER",
        help="Ordner fuer die Ergebnisse; ohne Angabe 'ergebnis' neben der Konfiguration",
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
        "--keine-nachrechnung",
        dest="keine_nachrechnung",
        action="store_true",
        help="bei ueberschrittener Festigkeit keine geringere Reduktion vorschlagen "
        "(spart bis zu drei weitere Laeufe)",
    )
    r.set_defaults(fkt=rechne, fortschritt=True, keine_nachrechnung=False)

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
        help="Obergrenze der Iterationen, vom Anfang gezaehlt -- nicht die Zahl der weiteren",
    )
    fs.add_argument(
        "--still",
        dest="fortschritt",
        action="store_false",
        help="keine Zeile je Iteration ausgeben",
    )
    fs.set_defaults(fkt=fortsetze, fortschritt=True)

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
