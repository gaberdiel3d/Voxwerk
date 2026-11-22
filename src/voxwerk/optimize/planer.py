# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was ein Lauf kosten wird, bevor er laeuft.

Konzept, "Regeln fuer die Numerik": "Vor jedem Lauf schaetzt ein Planer
Elementzahl, Freiheitsgrade, Speicher und Zeit; die Zeitschaetzung wird aus
einem kurzen Kalibrierlauf auf dem Rechner abgeleitet, nicht aus Annahmen."

Der Satz trennt zwei Arten von Zahlen, und dieses Modul haelt die Trennung
durch.

**Ausrechenbar** sind Elementzahl, Knoten, Freiheitsgrade und die Zahl der
Nichtnullen der Systemmatrix. Dafuer gibt es geschlossene Formeln; sie
kosten nichts und sind exakt. `groessen` liefert sie.

**Gemessen** sind Zeit und Speicher. `miss` faehrt dafuer ein paar
Iterationen der **echten** Schleife auf der **echten** Aufgabe und liest die
Zeiten aus dem Protokoll, das die Schleife ohnehin schreibt.

## Warum am echten Teil und nicht an einem Stellvertreter

Weil die andere Reihenfolge schon einmal schiefgegangen ist. Fehler 40 in
`docs/arbeitsstand.md`: Ein Kostenmodell, angepasst auf 2.250 bis 11.532
Elemente, wurde auf 58.000 Elemente angewandt. Gemessen lagen die Kosten je
Element und Iteration dort bei 0,23 bis 0,34 ms statt der angepassten 0,17 --
35 bis 100 Prozent daneben. Aus geschaetzten 3,6 Stunden wurden 5,2.

Wer an der Zielgroesse selbst misst, streckt nichts und kann sich dabei
nicht irren. Der Preis sind ein paar Iterationen Rechenzeit, also wenige
Prozent des Laufs. Das faehrt `plane`.

## Drei Wege, und wann welcher

* `aus_zeiten` -- **der Normalfall.** Ein Lauf, der schon rechnet, stoppt
  seine Iterationen ohnehin; daraus zu schaetzen kostet nichts. So macht es
  die Kommandozeile, und sie fuehrt die Zahl im Lauf nach.
* `plane` -- fuer eine Schaetzung **vor** dem Start, wenn noch nichts
  rechnet. Kostet die gemessenen Iterationen.
* `schaetze` mit mehreren Messpunkten -- fuer die Oberflaeche (M8): Der
  Schieber fuer die Voxelgroesse soll die Zeit zeigen, bevor man sich
  entscheidet. Dann wird ein Potenzgesetz angepasst, und die Schaetzung
  traegt Gueltigkeitsbereich und Streckung sichtbar mit sich. Eine
  Schaetzung ohne ihren Gueltigkeitsbereich ist eine Zahl ohne Aussage.

## Was eine Messung aus dem Anlauf nicht kann

Der Anfang eines Laufs ist billiger als der Lauf -- siehe
`ANLAUF_UNTERSCHAETZUNG`, gemessen 34 Prozent. Jede Schaetzung, die nur den
Anlauf kennt, ist deshalb eine untere Schranke und sagt das auch.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from voxwerk.fem.operator import simp_skalierung
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale
from voxwerk.optimize.schleife import Konstanten, Protokollzeile, optimiere

if TYPE_CHECKING:
    from voxwerk.core import Aufgabe, Gitter

# Ein Wert (float64) und ein Index (int32) je Nichtnull. SciPy waehlt int64
# erst oberhalb von 2^31 Eintraegen; so weit kommt diese Aufgabe nicht.
BYTES_JE_EINTRAG = 12

# Ab welchem Vielfachen des gemessenen Bereichs die Schaetzung gewarnt wird.
# Zwei, weil Fehler 40 bei Faktor fuenf schon 35 bis 100 Prozent danebenlag
# und der Fehler mit der Streckung waechst -- die Grenze soll greifen,
# bevor er gross wird, nicht wenn er es schon ist.
STRECKUNG_WARNUNG = 2.0

# **Wie weit der Anlauf eines Laufs unter dessen Median liegt.** Gemessen,
# nicht geschaetzt: `spikes/planer_abweichung.py` am Kragarm mit 9.920
# Elementen (bemasst nach `_bemassung`, 150 Iterationen angesetzt, 137
# gefahren). Die ersten vier Iterationen ergaben 1,225 s, der Median ueber
# den ganzen Lauf 1,638 s. Je Block von 25 Iterationen: 1,314 -- 1,666 --
# 1,794 -- 1,753 -- 1,585 -- 1,614 s.
#
# Der Grund steht im Konzept: Die Loesungszeit "verschlechtert sich durch
# Hohlraeume (E_min)", und Hohlraeume entstehen erst im Lauf. Dazu steigt
# beta in Stufen und der Entwurf wird schwarz-weiss.
#
# **Der Wert wird nicht als Korrektur verrechnet.** Eine Messung an einer
# Aufgabe ist kein Gesetz; aus 34 Prozent einen Faktor zu machen hiesse,
# denselben Fehler wie in Fehler 40 nur mit anderem Vorzeichen zu begehen.
# Er steht in der Warnung, damit der Nutzer die Groessenordnung kennt.
ANLAUF_UNTERSCHAETZUNG = 0.34

# Weniger Iterationen lassen sich nicht messen: Die erste traegt den
# einmaligen Aufbau (Nichtnullmuster, erste Faktorisierung, Vorbereitung des
# Optimierers) und ist kein Mass fuer die folgenden.
MINDESTITERATIONEN = 2


# --------------------------------------------------------------------------- #
# Die ausrechenbare Haelfte
# --------------------------------------------------------------------------- #


def matrixeintraege(gitter: Gitter) -> int:
    """Die Zahl der Nichtnullen der Systemmatrix, geschlossen gerechnet.

    Ein Knoten koppelt an jeden Knoten, mit dem er sich ein Element teilt --
    im Quadergitter an die Nachbarn mit Indexabstand hoechstens eins in jeder
    Richtung. Je Richtung hat ein innerer Knoten drei solche Nachbarn
    (einschliesslich seiner selbst), ein Randknoten zwei. Die Zahl der
    Knotenpaare ist damit das Produkt ueber die Richtungen von
    `3 * (n_d + 1) - 2`, und je Paar stehen `3 x 3` Eintraege in der Matrix.

    Gilt fuer das volle Gitter. Leere Zonen aendern nichts daran: SIMP laesst
    sie mit `E_min` in der Matrix stehen, damit sie loesbar bleibt.
    """
    paare = 1
    for n in gitter.abmessungen:
        paare *= 3 * (n + 1) - 2
    return 9 * paare


@dataclass(frozen=True)
class Groessen:
    """Was ohne jede Messung feststeht."""

    elemente: int
    aktive_elemente: int
    knoten: int
    freiheitsgrade: int
    freie_freiheitsgrade: int
    matrixeintraege: int
    lastfaelle: int

    @property
    def matrixspeicher_mb(self) -> float:
        """Was allein die Systemmatrix belegt, in MB."""
        return self.matrixeintraege * BYTES_JE_EINTRAG / 1024**2


def groessen(aufgabe: Aufgabe) -> Groessen:
    """Die ausrechenbaren Groessen einer Aufgabe.

    Kostet nichts -- keine Matrix wird gebaut, kein System geloest.
    """
    gitter = aufgabe.gitter
    return Groessen(
        elemente=gitter.nel,
        aktive_elemente=int(np.count_nonzero(aufgabe.zonen.aktiv)),
        knoten=gitter.nknoten,
        freiheitsgrade=gitter.ndof,
        freie_freiheitsgrade=int(aufgabe.freie_dofs.size),
        matrixeintraege=matrixeintraege(gitter),
        lastfaelle=len(aufgabe.lastfaelle),
    )


def groessen_bei(aufgabe: Aufgabe, h_mm: float) -> Groessen:
    """Die Groessen, die dieselbe Aufgabe bei einer anderen Voxelkante haette.

    **Ohne zu voxelisieren.** Das Bauteil ist dasselbe; nur das Raster
    aendert sich. Aus der Ausdehnung des bestehenden Gitters folgen die
    neuen Elementzahlen je Achse, daraus Knoten, Freiheitsgrade und die
    Zahl der Matrixeintraege -- alles geschlossen.

    Gebraucht wird das vom Schieber der Oberflaeche: Er soll die Rechenzeit
    fuer eine Kante zeigen, **bevor** das Bauteil damit voxelisiert wurde.
    Ohne diese Funktion zeigte er immer die Zeit des zuletzt gebauten
    Gitters -- gleich, wohin man ihn schiebt. Genau das ist beim ersten
    Probelauf passiert.

    **Eine Naeherung, und zwar in zwei Punkten:** Die Elementzahl je Achse
    kann sich beim wirklichen Voxelisieren um ein Voxel unterscheiden (Rand
    und Rundung), und der Anteil der aktiven Elemente wird als gleich
    angenommen. Fuer eine Zeitschaetzung, die ohnehin eine untere Schranke
    ist, faellt beides nicht ins Gewicht.

    Raises:
        ValueError: bei unbrauchbarer Voxelkante.
    """
    from voxwerk.core import Gitter

    if not math.isfinite(h_mm) or h_mm <= 0.0:
        raise ValueError(f"Die Voxelkante muss positiv sein, angegeben ist {h_mm}.")

    alt_gitter = aufgabe.gitter
    verhaeltnis = alt_gitter.h_mm / h_mm
    neu_gitter = Gitter(
        max(int(round(alt_gitter.nelx * verhaeltnis)), 1),
        max(int(round(alt_gitter.nely * verhaeltnis)), 1),
        max(int(round(alt_gitter.nelz * verhaeltnis)), 1),
        h_mm=h_mm,
    )
    jetzt = groessen(aufgabe)
    anteil_aktiv = jetzt.aktive_elemente / max(jetzt.elemente, 1)
    anteil_frei = jetzt.freie_freiheitsgrade / max(jetzt.freiheitsgrade, 1)
    return Groessen(
        elemente=neu_gitter.nel,
        aktive_elemente=int(round(neu_gitter.nel * anteil_aktiv)),
        knoten=neu_gitter.nknoten,
        freiheitsgrade=neu_gitter.ndof,
        freie_freiheitsgrade=int(round(neu_gitter.ndof * anteil_frei)),
        matrixeintraege=matrixeintraege(neu_gitter),
        lastfaelle=jetzt.lastfaelle,
    )


# --------------------------------------------------------------------------- #
# Die gemessene Haelfte
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Messpunkt:
    """Eine Messung auf diesem Rechner, bei einer bestimmten Groesse."""

    elemente: int
    freiheitsgrade: int
    sekunden_je_iteration: float
    loeserspeicher_mb: float | None
    """Was der Löser hält, gezählt. `None`, wenn nur die Zeiten eines
    laufenden Laufs vorliegen und keine Faktorisierung dafür gebaut wurde."""
    sekunden_je_iteration_einzeln: tuple[float, ...]
    erste_iteration_sekunden: float
    aus_dem_anlauf: bool = True
    """Ob die Zeiten vom **Anfang** eines Laufs stammen. Dann sind sie eine
    untere Schranke für den ganzen Lauf -- siehe `ANLAUF_UNTERSCHAETZUNG`."""

    @property
    def aufschlag_der_ersten(self) -> float:
        """Um welchen Faktor die erste Iteration ueber den uebrigen liegt.

        Sie traegt den einmaligen Aufbau. Der Faktor steht hier, damit man
        sieht, wie gross der Posten war, der verworfen wurde -- nicht, damit
        man ihn glaubt.
        """
        return self.erste_iteration_sekunden / self.sekunden_je_iteration


def aus_zeiten(
    zeiten: Sequence[float],
    ziel: Groessen,
    loeserspeicher_mb: float | None = None,
    aus_dem_anlauf: bool = True,
) -> Messpunkt:
    """Macht aus gestoppten Iterationszeiten einen Messpunkt.

    Die **erste** Iteration geht nicht in den Wert ein: Sie traegt den
    einmaligen Aufbau -- Nichtnullmuster, erste Faktorisierung, Vorbereitung
    des Optimierers -- und sagt nichts ueber die Dauer der folgenden. Aus den
    uebrigen wird der **Median** genommen, nicht der Mittelwert; eine fremde
    Last auf dem Rechner soll einen einzelnen Ausreisser erzeugen duerfen,
    ohne die Schaetzung zu verschieben.

    Getrennt von `miss`, weil ein laufender Lauf dieselben Zeiten umsonst
    liefert: Wer schon rechnet, braucht keinen eigenen Kalibrierlauf.

    Raises:
        ValueError: bei weniger als zwei Zeiten oder nicht positiven Werten.
    """
    werte = [float(s) for s in zeiten]
    if len(werte) < MINDESTITERATIONEN:
        raise ValueError(
            f"Es liegen {len(werte)} Iterationszeiten vor, gebraucht werden mindestens "
            "zwei. Die erste trägt den einmaligen Aufbau und sagt nichts über die "
            "Dauer der folgenden."
        )
    if any(s <= 0.0 for s in werte):
        raise ValueError(
            "Eine Iterationszeit ist null oder negativ. Entweder wurde nicht gemessen, "
            "oder die Uhr hat zu grobe Schritte für diese Aufgabe."
        )
    return Messpunkt(
        elemente=ziel.elemente,
        freiheitsgrade=ziel.freiheitsgrade,
        sekunden_je_iteration=float(np.median(werte[1:])),
        loeserspeicher_mb=loeserspeicher_mb,
        sekunden_je_iteration_einzeln=tuple(werte),
        erste_iteration_sekunden=werte[0],
        aus_dem_anlauf=aus_dem_anlauf,
    )


def miss(
    aufgabe: Aufgabe,
    iterationen: int = 4,
    *,
    verfahren: str = "automatisch",
    optimierer: str = "mma",
) -> Messpunkt:
    """Faehrt ein paar Iterationen der echten Schleife und misst sie.

    Gemessen wird, was die Schleife ohnehin protokolliert: `sekunden` je
    Iteration. Die **erste** Iteration geht nicht in den Wert ein, weil sie
    den einmaligen Aufbau traegt; aus den uebrigen wird der **Median**
    genommen, nicht der Mittelwert -- ein einzelner Ausreisser durch eine
    fremde Last auf dem Rechner soll die Schaetzung nicht verschieben.

    Der Speicher wird nicht gemessen, sondern gezaehlt: Die Matrix wird
    einmal gebaut und faktorisiert, und der Loeser sagt, was er haelt (siehe
    `fem/loeser.py`).

    Args:
        aufgabe: Die echte Aufgabe, in der Groesse, die gerechnet werden soll.
        iterationen: Wie viele Iterationen gefahren werden, mindestens zwei.
        verfahren: Loeserwahl, siehe `waehle_loeser`.
        optimierer: "mma" oder "oc".

    Raises:
        ValueError: bei zu wenigen Iterationen, oder wenn die Schleife
            frueher abbricht als verlangt.
    """
    if iterationen < MINDESTITERATIONEN:
        raise ValueError(
            f"Der Kalibrierlauf braucht mindestens zwei Iterationen, angegeben sind "
            f"{iterationen}. Die erste trägt den einmaligen Aufbau und sagt nichts "
            "über die Dauer der folgenden."
        )

    kette = baue_entwurfskette(aufgabe)
    funktionale = baue_funktionale(aufgabe, kette, verfahren=verfahren)

    zeilen: list[Protokollzeile] = []
    optimiere(
        funktionale,
        ziel_volumenanteil=aufgabe.ziel.verbleibender_anteil,
        optimierer=optimierer,
        konstanten=Konstanten(max_iterationen=iterationen),
        rueckmeldung=zeilen.append,
    )

    zeiten = tuple(float(z.sekunden) for z in zeilen)
    if len(zeiten) < MINDESTITERATIONEN:
        raise ValueError(
            f"Die Schleife hat nur {len(zeiten)} Iterationen gefahren, verlangt waren "
            f"{iterationen}. Ohne eine zweite Iteration lässt sich die Dauer nicht "
            "vom einmaligen Aufbau trennen."
        )

    # Den Speicher zaehlt eine eigene Faktorisierung, weil die Schleife ihren
    # Loeser je Iteration wegwirft. Gerechnet wird mit dem Startentwurf und
    # `p = 1`, also genau der Matrix der ersten Iteration; das Nichtnullmuster
    # und damit der Speicher haengen ohnehin nicht an den Dichtewerten.
    dichte = funktionale.kette.forward(
        np.full(funktionale.n_aktiv, aufgabe.ziel.verbleibender_anteil)
    )
    skalierung = simp_skalierung(dichte, e_min=funktionale.e_min, strafexponent=1.0)
    matrix = funktionale.operator.zusammenbauen(skalierung)
    loeser = funktionale.operator.faktorisieren(matrix, verfahren, skalierung=skalierung)

    return aus_zeiten(zeiten, groessen(aufgabe), loeser.speicher_bytes() / 1024**2)


def potenzgesetz(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Passt `y = a * x^b` an und gibt `(a, b)` zurueck.

    Gerade Ausgleichsrechnung im doppelt logarithmischen Mass. Ein
    Potenzgesetz, weil der Aufwand eines Mehrgitterloesers naeherungsweise
    linear in den Freiheitsgraden waechst und der Rest der Kette ebenfalls --
    der Exponent liegt also nahe bei eins, wird aber **gemessen** und nicht
    gesetzt.

    Raises:
        ValueError: bei weniger als zwei Punkten, bei nicht positiven Werten
            oder wenn alle Punkte dieselbe Groesse haben.
    """
    groesse = np.asarray(x, dtype=np.float64).ravel()
    wert = np.asarray(y, dtype=np.float64).ravel()
    if groesse.size != wert.size:
        raise ValueError(
            f"Es wurden {groesse.size} Größen und {wert.size} Werte übergeben; "
            "zu jeder Größe gehört genau ein Wert."
        )
    if groesse.size < 2:
        raise ValueError(
            "Ein Potenzgesetz braucht mindestens zwei Messpunkte; durch einen einzelnen "
            "gehen unendlich viele."
        )
    if np.any(groesse <= 0.0) or np.any(wert <= 0.0):
        raise ValueError(
            "Größen und Werte müssen positiv sein -- der Logarithmus ist sonst nicht "
            "erklärt. Eine gemessene Zeit von null bedeutet, dass die Messung zu kurz war."
        )
    if np.unique(groesse).size < 2:
        raise ValueError(
            "Alle Messpunkte haben dieselbe Größe. Für einen Exponenten braucht es "
            "mindestens zwei verschiedene Größen."
        )
    steigung, achsenabschnitt = np.polyfit(np.log(groesse), np.log(wert), 1)
    return float(math.exp(achsenabschnitt)), float(steigung)


# --------------------------------------------------------------------------- #
# Die Schaetzung
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Schaetzung:
    """Was der Lauf kosten wird -- samt dem, worauf die Zahl beruht."""

    groessen: Groessen
    iterationen: int
    sekunden_je_iteration: float
    sekunden_gesamt: float
    speicher_mb: float
    messbereich: tuple[int, int]
    streckung: float
    exponent: float | None
    warnungen: tuple[str, ...]

    def als_text(self) -> str:
        """Die Schaetzung als Block fuer Bericht, Pruefansicht und GUI."""
        g = self.groessen
        zeilen = [
            "Planung des Laufs",
            f"  Elemente:          {zahl_als_text(g.elemente)} "
            f"(davon {zahl_als_text(g.aktive_elemente)} im Entwurfsraum)",
            f"  Freiheitsgrade:    {zahl_als_text(g.freiheitsgrade)} "
            f"(frei: {zahl_als_text(g.freie_freiheitsgrade)})",
            f"  Matrixeinträge:   {zahl_als_text(g.matrixeintraege)} "
            f"({g.matrixspeicher_mb:.1f} MB)",
            f"  Lastfälle:        {g.lastfaelle}",
            f"  Speicher (Löser): {self.speicher_mb:.1f} MB",
            f"  Zeit je Iteration: {self.sekunden_je_iteration:.3g} s",
            f"  Zeit gesamt:       {dauer_als_text(self.sekunden_gesamt)} "
            f"bei {self.iterationen} Iterationen",
        ]
        unten, oben = self.messbereich
        zeilen.append(
            f"  Messbereich:       {zahl_als_text(unten)} bis {zahl_als_text(oben)} Elemente, "
            f"Streckung {self.streckung:.1f}x"
        )
        if self.exponent is not None:
            zeilen.append(f"  Exponent:          {self.exponent:.2f}")
        zeilen.extend(f"  Warnung: {w}" for w in self.warnungen)
        return "\n".join(zeilen)


def zahl_als_text(n: int) -> str:
    """Eine ganze Zahl mit dem eingestellten Tausendertrenner.

    Deutsch trennt mit Punkt, Englisch mit Komma, und einstellen laesst
    es sich auch gegen die Sprache (`ui/zahlen.py`). Das ist keine
    Schoenheitsfrage: "12.000" liest ein englischer Leser als zwoelf.

    Der Import steht in der Funktion und nicht am Modulkopf: `ui`
    holt sich `optimize`, ein Import oben waere ein Ring.
    """
    from voxwerk.ui.zahlen import ganzzahl

    return ganzzahl(n)


def dauer_als_text(sekunden: float) -> str:
    """Sekunden lesbar: unter einer Minute Sekunden, darueber h und min."""
    if sekunden < 60.0:
        return f"{sekunden:.1f} s"
    minuten = sekunden / 60.0
    if minuten < 60.0:
        return f"{minuten:.0f} min"
    return f"{minuten // 60:.0f} h {minuten % 60:.0f} min"


def schaetze(
    messpunkte: list[Messpunkt] | tuple[Messpunkt, ...],
    ziel: Groessen,
    iterationen: int,
) -> Schaetzung:
    """Rechnet die Messpunkte auf die Zielgroesse hoch.

    Mit einem einzelnen Messpunkt geht das nur, wenn er **an der
    Zielgroesse** genommen wurde -- dann ist nichts hochzurechnen. Eine
    einzelne Messung auf eine andere Groesse zu uebertragen ist genau der
    Fehler, der in `docs/arbeitsstand.md` unter Nummer 40 steht, und das
    Modul laesst ihn nicht zu.

    Mit mehreren Punkten wird ein Potenzgesetz angepasst. Die Schaetzung
    traegt dann ihren Messbereich und ihre Streckung mit sich, und sobald
    das Ziel mehr als `STRECKUNG_WARNUNG`-fach ueber dem groessten Messpunkt
    liegt, sagt sie das.

    Raises:
        ValueError: ohne Messpunkt, ohne Iteration, oder wenn ein einzelner
            Messpunkt nicht zur Zielgroesse passt.
    """
    punkte = list(messpunkte)
    if not punkte:
        raise ValueError(
            "Es wurde kein Messpunkt übergeben. Ohne Messung gibt es keine "
            "Zeitschätzung -- das Konzept verlangt sie ausdrücklich aus einem "
            "Kalibrierlauf und nicht aus Annahmen."
        )
    if iterationen < 1:
        raise ValueError(f"Ein Lauf hat mindestens eine Iteration, angegeben sind {iterationen}.")

    groessen_gemessen = [p.elemente for p in punkte]
    unten, oben = min(groessen_gemessen), max(groessen_gemessen)
    streckung = ziel.elemente / oben
    warnungen: list[str] = []
    exponent: float | None = None

    if len(punkte) == 1:
        punkt = punkte[0]
        if punkt.elemente != ziel.elemente:
            raise ValueError(
                f"Die einzelne Messung stammt von {zahl_als_text(punkt.elemente)} Elementen, "
                f"geschätzt werden sollen {zahl_als_text(ziel.elemente)}. Eine einzelne Messung "
                "lässt sich nicht auf eine andere Größe übertragen; dafür braucht es "
                "mindestens zwei Messpunkte, aus denen ein Exponent folgt."
            )
        je_iteration = punkt.sekunden_je_iteration
        speicher = punkt.loeserspeicher_mb
    else:
        elemente = np.array(groessen_gemessen, dtype=np.float64)
        a_zeit, exponent = potenzgesetz(
            elemente, np.array([p.sekunden_je_iteration for p in punkte])
        )
        je_iteration = a_zeit * ziel.elemente**exponent
        gemessener_speicher = [p.loeserspeicher_mb for p in punkte]
        if any(s is None for s in gemessener_speicher):
            speicher = None
        else:
            a_speicher, b_speicher = potenzgesetz(
                elemente, np.array(gemessener_speicher, dtype=np.float64)
            )
            speicher = a_speicher * ziel.elemente**b_speicher

    if speicher is None:
        # **Keine stille Ersatzzahl.** Ohne gebaute Faktorisierung ist nur die
        # Systemmatrix bekannt; sie ist eine untere Schranke, und das steht
        # dann auch da.
        speicher = ziel.matrixspeicher_mb
        warnungen.append(
            "Der Speicher ist nur die Systemmatrix. Der Löser kommt hinzu -- beim "
            "Mehrgitterlöser die ganze Hierarchie, beim direkten die Füllung von L "
            "und U. Gezählt wird er erst, wenn eine Faktorisierung gebaut wurde."
        )

    if ziel.elemente < unten:
        # Auch nach unten ist es eine Streckung, nur die unbedenkliche
        # Richtung: Ein zu hoch angesetzter Aufwand laesst den Nutzer
        # warten, ein zu niedriger laesst ihn falsch planen. Gesagt wird es
        # trotzdem -- ausserhalb des Messbereichs ist ausserhalb.
        warnungen.append(
            f"Das Ziel liegt mit {zahl_als_text(ziel.elemente)} Elementen **unter** dem "
            f"kleinsten Messpunkt ({zahl_als_text(unten)}). Das Potenzgesetz wird nach "
            "unten verlängert; der Aufwand je Element ist dort erfahrungsgemäß "
            "günstiger, die Schaetzung also eher zu hoch. Das ist die harmlose "
            "Richtung, aber gemessen ist es nicht."
        )

    gemessene_iterationen = max(len(p.sekunden_je_iteration_einzeln) for p in punkte)
    if any(p.aus_dem_anlauf for p in punkte) and iterationen > gemessene_iterationen:
        warnungen.append(
            f"Gemessen wurden {gemessene_iterationen} Iterationen vom **Anfang** des "
            f"Laufs, hochgerechnet wird auf {iterationen}. Der Anlauf ist billiger als "
            "der Lauf: Hohlräume und der steigende Schärfeparameter verschlechtern "
            "die Kondition erst mit der Zeit. Einmal gemessen (Kragarm, 9.920 Elemente) "
            f"lag der Anlauf {100 * ANLAUF_UNTERSCHAETZUNG:.0f} Prozent unter dem Median "
            "des ganzen Laufs. Die Zahl ist also eine untere Schranke."
        )

    if streckung > STRECKUNG_WARNUNG:
        warnungen.append(
            f"Das Ziel liegt {streckung:.1f}x über dem größten Messpunkt "
            f"({zahl_als_text(oben)} Elemente). Die Schaetzung ist eine **untere** Schranke: "
            "Gemessen wurde einmal (Fehler 40), dass der Aufwand je Element bei "
            "fünffacher Streckung um 35 bis 100 Prozent höher lag als angepasst. "
            "Wer die Zahl braucht, misst bei der Zielgröße nach."
        )

    return Schaetzung(
        groessen=ziel,
        iterationen=iterationen,
        sekunden_je_iteration=je_iteration,
        sekunden_gesamt=je_iteration * iterationen,
        speicher_mb=speicher,
        messbereich=(unten, oben),
        streckung=streckung,
        exponent=exponent,
        warnungen=tuple(warnungen),
    )


def plane(
    aufgabe: Aufgabe,
    *,
    konstanten: Konstanten | None = None,
    kalibrier_iterationen: int = 4,
    verfahren: str = "automatisch",
    optimierer: str = "mma",
) -> Schaetzung:
    """Der Weg, den das Konzept mit "vor jedem Lauf" meint.

    Misst an der Zielgroesse selbst und rechnet nur noch auf die Zahl der
    Iterationen hoch. Damit gibt es keine Streckung ueber Größen und keine
    Anpassung, die danebenliegen koennte.

    Der Preis sind `kalibrier_iterationen` Iterationen Rechenzeit, bei den
    voreingestellten 150 Iterationen eines Laufs also rund drei Prozent.
    """
    k = konstanten if konstanten is not None else Konstanten()
    punkt = miss(
        aufgabe,
        kalibrier_iterationen,
        verfahren=verfahren,
        optimierer=optimierer,
    )
    return schaetze([punkt], ziel=groessen(aufgabe), iterationen=k.max_iterationen)
