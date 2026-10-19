"""Den Planer einmal messen lassen, damit der Schieber eine Zeit zeigen kann.

Konzept, "Oberflaeche": "**Voxelgroesse** als Schieber (kleiner heisst
genauer), darunter die geschaetzte Rechenzeit **aus dem Kalibrierlauf des
Planers**."

## Warum ein eigener Knopf und nicht bei jedem Zug

Eine Zeitschaetzung laesst sich nicht ausrechnen, nur messen -- das ist die
Festlegung aus `optimize/planer.py`, und sie ist dort begruendet. Bei jedem
Zug am Schieber zu messen hiesse, bei jedem Zug zu voxelisieren und ein paar
Iterationen zu rechnen; das waere kein Schieber mehr.

Also einmal messen, an zwei Voxelgroessen, und danach fuer jede Stellung
hochrechnen. Genau dafuer gibt es in `planer` das Potenzgesetz -- und genau
deshalb besteht `schaetze` darauf, dass eine **einzelne** Messung nicht auf
eine andere Groesse uebertragen wird.

## Was gemessen wird

Zwei Punkte: die eingestellte Voxelgroesse und eine zweite. Zusammen
spannen sie den Bereich auf, in dem die Schaetzung etwas wert ist. Wer den
Schieber weit darueber hinaus zieht, bekommt die Warnung aus `schaetze` zu
sehen -- sie nennt den Faktor und sagt, dass die Zahl eine untere Schranke
ist.

**Zuerst groeber, und wenn das nicht geht, feiner.** Grob ist billig, aber
nicht immer gueltig: Am Beispielteil hat eine Kante von 7,5 mm die 3 mm
dicke Wandung des grossen Lochs nicht mehr aufgeloest, und der Aufbau
brach richtig ab ("trifft kein Element"). Eine geschuetzte Zone kann eben
duenner sein als ein grobes Voxel. Der Rueckfall misst dann feiner -- das
kostet mehr, loest aber alles auf, was die eingestellte Kante aufloest.

Gefunden hat das der Spike, kein Test: Der Fall haengt an der Geometrie des
Bauteils, und die hat kein Test im Haus.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6 import QtCore

# Die zweite Messung liegt um diesen Faktor groeber. Groeber heisst
# billiger; 1,5 ist gross genug, dass sich die Elementzahl deutlich
# unterscheidet (Faktor rund 3,4 in drei Dimensionen), und klein genug,
# dass die Messung nicht ausserhalb dessen liegt, was der Nutzer einstellen
# wuerde.
GROBFAKTOR = 1.5

# Geht die grobe Kante nicht, wird stattdessen feiner gemessen. 0,8 statt
# 1/1,5: Feiner kostet mehr (Elementzahl mal 1,95 statt geteilt durch 3,4),
# und der zweite Punkt soll den ersten stuetzen, nicht die Kalibrierung
# teurer machen als den Lauf.
FEINFAKTOR = 0.8

# So viele Iterationen je Messpunkt. Vier, weil die erste verworfen wird und
# drei Werte einen Median haben -- dieselbe Begruendung wie im Planer.
ITERATIONEN = 4


class Kalibrierung(QtCore.QThread):
    """Misst an zwei Voxelgroessen und meldet die Messpunkte."""

    meldung = QtCore.Signal(str)
    fertig = QtCore.Signal(object)
    """Die Liste der Messpunkte."""
    gescheitert = QtCore.Signal(str)

    def __init__(
        self,
        konfiguration,
        lage: str,
        voxelgroesse_mm: float,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._konfiguration = konfiguration
        self._lage = lage
        self._h = float(voxelgroesse_mm)

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        punkte = []
        try:
            punkte.append(self._messe(self._h))
            zweite = self._h * GROBFAKTOR
            try:
                punkte.append(self._messe(zweite))
            except ValueError as fehler:
                # **Eine zu grobe Kante loest nicht mehr jede Zone auf.**
                # Das ist kein Fehler des Nutzers und keiner der Messung --
                # also feiner messen statt aufgeben.
                self.meldung.emit(f"    {zweite:.2f} mm geht nicht: {fehler}")
                self.meldung.emit("    Ich messe stattdessen feiner.")
                punkte.append(self._messe(self._h * FEINFAKTOR))
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(f"{type(fehler).__name__}: {fehler}")
            return
        self.fertig.emit(punkte)

    def _messe(self, h: float):
        """Einen Punkt messen: Aufgabe bauen, ein paar Iterationen fahren."""
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.optimize.planer import miss

        self.meldung.emit(f"  Kalibrieren bei {h:.2f} mm ...")
        aufbau = baue_aufgabe(
            replace(self._konfiguration, voxelgroesse_mm=h), bettflaeche=self._lage
        )
        punkt = miss(aufbau.aufgabe, ITERATIONEN)
        self.meldung.emit(
            f"    {punkt.elemente} Elemente, "
            f"{punkt.sekunden_je_iteration:.2f} s je Iteration, "
            f"{punkt.loeserspeicher_mb:.0f} MB Loeser"
        )
        return punkt


def zeitzeile(punkte, aufgabe, iterationen: int, h_mm: float | None = None) -> str:
    """Die Zeile unter dem Schieber -- Zeit, Speicher und was daran unsicher ist.

    Ohne Messpunkte steht da, dass gemessen werden muss. Mit ihnen die
    Schaetzung samt Warnungen; die erste Warnung wird mit ausgegeben, weil
    eine Zahl ohne ihren Gueltigkeitsbereich keine Aussage ist.
    """
    from strukturoptimierer.optimize.planer import (
        dauer_als_text,
        groessen,
        groessen_bei,
        schaetze,
    )

    if not punkte:
        return "Rechenzeit: noch nicht gemessen -- 'Kalibrieren' misst sie."
    # **Die Groessen der eingestellten Kante, nicht der gebauten.** Sonst
    # zeigt der Schieber immer dieselbe Zeit, gleich wohin man ihn zieht.
    ziel = groessen(aufgabe) if h_mm is None else groessen_bei(aufgabe, h_mm)
    try:
        s = schaetze(punkte, ziel=ziel, iterationen=iterationen)
    except ValueError as fehler:
        return f"Rechenzeit: nicht schaetzbar -- {fehler}"
    text = (
        f"{ziel.elemente} Elemente, Rechenzeit rund "
        f"{dauer_als_text(s.sekunden_gesamt)} "
        f"({s.sekunden_je_iteration:.2f} s je Iteration, {iterationen} Iterationen), "
        f"Loeser {s.speicher_mb:.0f} MB"
    )
    if s.warnungen:
        text += f"\n{s.warnungen[0]}"
    return text


def ordner_der_profile(pfad: Path | None) -> Path | None:
    """Wo die Materialprofile liegen -- fuer das Nachbauen der Aufgabe."""
    if pfad is None:
        return None
    neben = Path(pfad).parent / "materials"
    return neben if neben.is_dir() else None
