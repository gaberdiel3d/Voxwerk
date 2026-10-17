"""Laufzeiten vergleichen, ohne sich selbst hereinzulegen.

**Warum es das gibt.** In der Durchsicht nach M6 wollte ich wissen, was die
Festigkeitsbedingung einen Lauf kostet. Drei Anlaeufe gaben eine Antwort, die
nicht sein kann -- die Bedingung sei **schneller**, obwohl sie je Iteration
zusaetzlich eine adjungierte Loesung rechnet. Drei verschiedene Fehler im
Aufbau, keiner davon am Ergebnis sichtbar:

1. **Gesamtzeiten verglichen**, obwohl die Laeufe an verschiedenen Punkten
   abbrachen. Wer 40 Iterationen gegen 34 haelt, misst die Abbruchbedingung.
2. **Den ersten Lauf des Prozesses gegen den zweiten gemessen.** Aufwaermen
   kostete dort 545 gegen 464 ms je Iteration, also 17 Prozent -- mehr als
   der gesuchte Effekt.
3. **Nur eine Reihenfolge gemessen.** Dass A vor B lief, war Teil des
   Ergebnisses.

Das ist dieselbe Fehlerklasse wie 54, 59 und 61, fuer die es `_bemassung.py`
schon gibt, und Lektion 38 sagt, was daraus folgt: Was dreimal vergessen
wurde, gehoert in eine Funktion, die es von selbst macht, nicht in eine
Lehre, an die man sich erinnern muss.

**Was dieser Helfer erzwingt.**

* Einen **Vorlauf**, der gerechnet und weggeworfen wird.
* **Beide Reihenfolgen** -- vorwaerts und rueckwaerts --, gemittelt.
* Die **Normierung auf die Arbeitsmenge**: Jeder Kandidat gibt zurueck, wie
  viel Arbeit er geleistet hat (Iterationen, Elemente, Aufrufe), und
  verglichen wird die Zeit je Einheit.
* Eine Aussage darueber, ob das Ergebnis ueberhaupt eines ist: Schwankt ein
  Kandidat zwischen den beiden Reihenfolgen staerker, als die Kandidaten sich
  unterscheiden, ist der Vergleich `strittig` -- dann steht da keine Zahl,
  sondern eine Warnung.

**Was er nicht kann.** Er misst, was der Aufrufer ihm gibt. Laeuft nebenher
ein Spiel (Fehler 60), sind alle Zahlen gleichmaessig falsch, und das faellt
hier nicht auf. Und zwei Reihenfolgen sind kein Mittelwert ueber viele
Wiederholungen; sie fangen den Reihenfolgeneffekt, nicht das allgemeine
Rauschen.

**Beispiel.**

    from _messung import vergleiche

    ergebnis = vergleiche({
        "ohne Bedingung": lambda: lauf(mit_festigkeit=False).iterationen,
        "mit Bedingung":  lambda: lauf(mit_festigkeit=True).iterationen,
    })
    print(ergebnis)
    print(f"Aufpreis {100 * ergebnis.aufpreis('ohne Bedingung', 'mit Bedingung'):.1f} %")
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

# Ein Vergleich braucht zwei Seiten. Ein einzelner Kandidat ergibt eine Zahl
# ohne Bezug, und genau solche Zahlen sollen hier nicht entstehen.
MINDESTKANDIDATEN = 2

# **Wie weit zwei Vorlaufrunden auseinanderliegen duerfen, damit "eingelaufen"
# gilt.** Gemessen an fuenf gleichen Laeufen mit 5808 Elementen: 1368,7 --
# 1111,9 -- 930,8 -- 946,1 -- 944,6 ms je Iteration. Ab der dritten Runde
# liegt die Streuung bei 1,6 Prozent; die ersten beiden sind 45 und 18 Prozent
# zu hoch. Fuenf Prozent trennt diese beiden Bereiche deutlich.
EINLAUF_TOLERANZ = 0.05

# Mehr Runden als das sind verschenkte Rechenzeit; laeuft es bis dahin nicht
# ein, stimmt etwas anderes nicht (Fremdlast, thermische Drosselung) und das
# soll berichtet statt weggewartet werden.
EINLAUF_HOECHSTENS = 4


@dataclass(frozen=True)
class Messwert:
    """Was von einem Kandidaten uebrig bleibt."""

    name: str
    je_einheit: float
    """Zeit je Arbeitseinheit, gemittelt ueber beide Reihenfolgen."""

    einheiten: int
    """Die Arbeitsmenge, die der Kandidat gemeldet hat."""

    spanne: float
    """Abstand der beiden Reihenfolgen, als Anteil des Mittels.

    Das Mass dafuer, wie sehr die Reihenfolge mitgeredet hat.
    """


@dataclass(frozen=True)
class Vergleich:
    """Das Ergebnis, samt der Auskunft, ob es eines ist."""

    werte: tuple[Messwert, ...]
    strittig: bool
    """Wahr, wenn ein Kandidat zwischen den Reihenfolgen staerker schwankt,
    als die Kandidaten sich unterscheiden. Dann sagt die Messung nichts ueber
    die Kandidaten."""

    vorlaufrunden: int
    """Wie viele Runden es gebraucht hat, bis sich die Zeiten einliefen."""

    eingelaufen: bool
    """Ob der Vorlauf sich eingelaufen hat, bevor gemessen wurde.

    Falsch heisst: Die Maschine war bis zuletzt nicht in einem stabilen
    Zustand, und alle Zahlen darunter stehen auf Sand.
    """

    @property
    def verlaesslich(self) -> bool:
        """Beides muss stimmen: eingelaufen und nicht strittig."""
        return self.eingelaufen and not self.strittig

    def __getitem__(self, name: str) -> Messwert:
        for wert in self.werte:
            if wert.name == name:
                return wert
        raise KeyError(f"Kein Kandidat namens {name!r}. Gemessen wurden: {self.namen()}.")

    def namen(self) -> list[str]:
        return [w.name for w in self.werte]

    def aufpreis(self, grund: str, gegen: str) -> float:
        """Um welchen Anteil `gegen` teurer ist als `grund`.

        0,36 heisst 36 Prozent teurer. Negativ heisst billiger -- und wenn
        das bei strikt mehr Arbeit herauskommt, ist der Aufbau falsch und
        nicht der Code.
        """
        return self[gegen].je_einheit / self[grund].je_einheit - 1.0

    def __str__(self) -> str:
        zeilen = [
            f"  {w.name:<24}{1000 * w.je_einheit:>10.1f} ms je Einheit "
            f"({w.einheiten} Einheiten, Reihenfolgen {100 * w.spanne:.1f} % auseinander)"
            for w in self.werte
        ]
        kopf = (
            f"Laufzeitvergleich ({self.vorlaufrunden} Vorlaufrunden verworfen, beide Reihenfolgen):"
        )
        if not self.eingelaufen:
            kopf += (
                "\n  NICHT EINGELAUFEN -- die Vorlaufrunden haben sich bis zuletzt nicht "
                "beruhigt. Alles darunter steht auf Sand."
            )
        if self.strittig:
            kopf += (
                "\n  STRITTIG -- die Reihenfolgen schwanken staerker als der Unterschied "
                "zwischen den Kandidaten. Das ist keine Zahl."
            )
        return "\n".join([kopf, *zeilen])


def _einmal(rechne: Callable[[], int], uhr: Callable[[], float]) -> tuple[float, int]:
    """Ein Lauf: Zeit und gemeldete Arbeitsmenge."""
    vorher = uhr()
    einheiten = int(rechne())
    dauer = uhr() - vorher
    if einheiten <= 0:
        raise ValueError(
            f"Der Kandidat meldet eine Arbeitsmenge von {einheiten}. Ohne sie laesst sich "
            "nicht normieren, und ein Vergleich von Gesamtzeiten misst die "
            "Abbruchbedingung statt der Sache."
        )
    return dauer, einheiten


def vergleiche(
    kandidaten: Mapping[str, Callable[[], int]],
    uhr: Callable[[], float] = time.perf_counter,
    einlauf_toleranz: float = EINLAUF_TOLERANZ,
    einlauf_hoechstens: int = EINLAUF_HOECHSTENS,
) -> Vergleich:
    """Vergleicht Laufzeiten mit Vorlauf, beiden Reihenfolgen und Normierung.

    Args:
        kandidaten: Je Name eine Funktion, die rechnet und ihre
            **Arbeitsmenge** zurueckgibt -- Iterationen, Elemente, Aufrufe.
            Welche Einheit, entscheidet der Aufrufer; sie muss nur fuer alle
            Kandidaten dieselbe sein.
        uhr: Die Zeitquelle. Nur fuer Tests anders zu setzen -- mit einer
            gestellten Uhr sind ihre Erwartungen exakt und haengen nicht an
            der Maschinenlast.
        einlauf_toleranz: Wie weit zwei Vorlaufrunden auseinanderliegen
            duerfen, damit als eingelaufen gilt.
        einlauf_hoechstens: Hoechstzahl der Vorlaufrunden.

    Returns:
        Der Vergleich, mit `strittig` und `eingelaufen` als Auskunft darueber,
        ob er etwas sagt.

    Raises:
        ValueError: bei weniger als zwei Kandidaten oder einer Arbeitsmenge
            von null.
    """
    if len(kandidaten) < MINDESTKANDIDATEN:
        raise ValueError(
            f"Ein Vergleich braucht mindestens {MINDESTKANDIDATEN} Kandidaten, angegeben "
            f"sind {len(kandidaten)}. Eine einzelne Zahl ohne Bezug ist kein Ergebnis."
        )

    namen = list(kandidaten)

    runden, eingelaufen = _einlaufen(kandidaten, uhr, einlauf_toleranz, einlauf_hoechstens)

    hin = {name: _einmal(kandidaten[name], uhr) for name in namen}
    zurueck = {name: _einmal(kandidaten[name], uhr) for name in reversed(namen)}

    werte = []
    for name in namen:
        (dauer_hin, einheiten), (dauer_zurueck, _) = hin[name], zurueck[name]
        je_hin = dauer_hin / einheiten
        je_zurueck = dauer_zurueck / einheiten
        mittel = 0.5 * (je_hin + je_zurueck)
        spanne = abs(je_hin - je_zurueck) / mittel if mittel > 0.0 else math.inf
        werte.append(Messwert(name=name, je_einheit=mittel, einheiten=einheiten, spanne=spanne))

    return Vergleich(
        werte=tuple(werte),
        strittig=_strittig(werte),
        vorlaufrunden=runden,
        eingelaufen=eingelaufen,
    )


def _einlaufen(
    kandidaten: Mapping[str, Callable[[], int]],
    uhr: Callable[[], float],
    toleranz: float,
    hoechstens: int,
) -> tuple[int, bool]:
    """Laeuft so lange vor, bis zwei Runden dicht beieinander liegen.

    **Ein einzelner Vorlauf genuegt nicht.** Gemessen an fuenf gleichen
    Laeufen mit 5808 Elementen: 1368,7 -- 1111,9 -- 930,8 -- 946,1 -- 944,6 ms
    je Iteration. Erst ab der dritten Runde ist es stabil. Mit nur einem
    verworfenen Vorlauf fielen die beiden naechsten Messungen in die
    Aufwaermphase, und genau das hat den ersten Einsatz dieses Helfers einen
    Vergleich mit 67 Prozent Streuung liefern lassen.

    **Eine Runde ist je ein Lauf aller Kandidaten**, nicht nur des ersten.
    Die Kandidaten gehen verschiedene Wege durch den Code -- hier etwa mit und
    ohne adjungierte Loesung --, und ein Vorlauf, der nur den einen waermt,
    benachteiligt den anderen.

    Returns:
        Zahl der gelaufenen Runden und ob sie sich eingelaufen haben.
    """
    vorige: float | None = None
    for runde in range(1, hoechstens + 1):
        summe = sum(_einmal(rechne, uhr)[0] for rechne in kandidaten.values())
        if vorige is not None and summe > 0.0:
            if abs(summe - vorige) / max(summe, vorige) <= toleranz:
                return runde, True
        vorige = summe
    return hoechstens, False


def _strittig(werte: list[Messwert]) -> bool:
    """Schwankt ein Kandidat staerker, als die Kandidaten sich unterscheiden?

    Dann steht das Ergebnis nicht fest. Verglichen wird die groesste Spanne
    eines einzelnen Kandidaten mit dem **kleinsten** Abstand zwischen zwei
    Kandidaten -- beides als Anteil, damit die Einheit herausfaellt. Ist die
    Schwankung groesser, waere jede Aussage ueber die Reihenfolge der
    Kandidaten geraten.
    """
    groesste_spanne = max(w.spanne for w in werte)
    je = sorted(w.je_einheit for w in werte)
    abstaende = [(b - a) / a for a, b in zip(je, je[1:], strict=False) if a > 0.0]
    if not abstaende:
        return True
    return groesste_spanne >= min(abstaende)
