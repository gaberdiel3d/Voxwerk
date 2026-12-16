# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Volumen-Nachrechnung: ein Vorschlag, wenn die Festigkeit nicht haelt.

Konzept, "Ablauf" Schritt 5: "Liegt der bewertete Index ... ueber der Grenze
oder war die Bedingung nicht erfuellbar, rechnet das Programm bis zu dreimal
mit geringerer Gewichtsreduktion neu (Warmstart) und schlaegt dem Nutzer die
hoechste Reduktion vor, die haelt. Der erste Lauf bleibt gespeichert, das Ziel
wird nie still geaendert."

Konzept, "Vorgaben": "Neuberechnung mit `V_neu = V * (1 + 0,5 * (r - 1))`,
`r` = Index geteilt durch die Grenze, mit Warmstart, hoechstens drei
Durchlaeufe. Das Ergebnis ist ein **Vorschlag** an den Nutzer, das Ziel wird
nicht still geaendert. Heuristik ohne Konvergenzgarantie."

**Das Ziel des Nutzers wird nicht angefasst.** Jeder Durchlauf bekommt eine
**abgeleitete** Aufgabe mit eigener `Zielvorgabe`; `aufgabe.ziel` bleibt, wie
der Nutzer es gesetzt hat. Das ist nicht bloss Hoeflichkeit: Der erste Lauf
bleibt damit das, was der Nutzer bestellt hat, und der Vorschlag ist klar als
etwas anderes erkennbar.

**Warum gedaempft.** `V * r` waere ein Newton-Schritt auf eine Groesse, die
nicht linear vom Volumen abhaengt -- die Auslastung faellt mit mehr Material
schneller als `1/V`, weil der Optimierer das Material auch noch umverteilt.
Ein ungedaempfter Schritt schoesse deshalb ueber und schlueg eine groessere
Masse vor als noetig. Mit 0,5 naehert sich die Folge von unten an: eher ein
Durchlauf mehr als eine zu kleine Reduktion. Das Konzept nennt es
ausdruecklich eine Heuristik ohne Konvergenzgarantie.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Protocol

import numpy as np

from voxwerk.core.problem import (
    REDUKTION_MAX_PROZENT,
    REDUKTION_MIN_PROZENT,
    Aufgabe,
    Zielvorgabe,
)
from voxwerk.strength.pruefung import GRENZE, Festigkeitspruefung

if TYPE_CHECKING:  # pragma: no cover
    pass

# Konzept: "hoechstens drei Durchlaeufe".
HOECHSTENS_DURCHLAEUFE = 3

# Konzept: "V_neu = V * (1 + 0,5 * (r - 1))".
ANNAEHERUNG = 0.5


def verhaeltnis(pruefung: Festigkeitspruefung) -> float:
    """`r` -- um welchen Faktor der **Nachweis** die Grenze ueberschreitet.

    Konzept: "r = Index geteilt durch die Grenze". Die Grenze ist 1, weil der
    Sicherheitsfaktor in der Auslastung schon steckt.

    **Warum allein der Nachweis und nicht auch `G`.** Das Konzept nennt zwei
    Ausloeser -- "Index ueber der Grenze **oder** die Bedingung war nicht
    erfuellbar" -- aber nur eine Annahmebedingung: "die hoechste Reduktion,
    die **haelt**". Was haelt, entscheidet der Nachweisschritt; das Konzept
    sagt es an derselben Stelle ("Die Pruefung bestaetigt die Bedingung aus
    der Schleife"). Ein unerfuelltes `G` ist deshalb eine **Warnung** und kein
    Suchziel -- siehe `Durchlauf.bedingung_erfuellt`.

    Gemessen war der erste Entwurf, der `max(Nachweis, G)` nahm, nachweislich
    falsch: Am Kragarm bei Last 80 N liegt der Nachweis durchgehend bei 0,85
    (haelt also), `G` aber bei 1,07 bis 1,12 -- und `G` **steigt** mit mehr
    Volumen, statt zu fallen. Die Nachrechnung haette drei Durchlaeufe
    verbraucht und am Ende "haelt nicht" gemeldet, fuer ein Bauteil, das
    haelt. Der Grund dafuer ist bekannt: `G` rechnet am grauen Feld mit
    `rho^q` und `q - p < 0`, also kann ein graues Feld schlechter aussehen als
    dasselbe Feld voll (siehe `schleifenauslastung`).

    Raises:
        ValueError: wenn die Auslastung keine brauchbare Zahl ist.
    """
    index = float(pruefung.auslastung())
    if not math.isfinite(index) or index < 0.0:
        raise ValueError(
            f"Die Auslastung des Nachweises ist keine brauchbare Zahl: {index}. "
            "Ohne sie lässt sich nicht entscheiden, ob nachgerechnet werden muss."
        )
    return index / GRENZE


def naechster_volumenanteil(aktuell: float, r: float) -> float:
    """`V_neu = V * (1 + 0,5 * (r - 1))`.

    **Die Formel rechnet, sie urteilt nicht.** Ein Ergebnis ueber 1 heisst
    "der ganze Entwurfsraum reicht nicht" -- eine Aussage, die der Aufrufer
    dem Nutzer weitergeben muss, und keine, die hier stillschweigend gekappt
    werden darf. Wer kappt, schlaegt ein Volumen vor, das die Festigkeit nicht
    traegt, und sagt dazu nichts.

    Raises:
        ValueError: bei einem unbrauchbaren Anteil oder bei `r <= 1`. Kein
            stiller Rueckgabewert: Wer die Formel bei `r <= 1` aufruft, hat
            die Abbruchbedingung vergessen, und das soll auffallen.
    """
    if not math.isfinite(aktuell) or not 0.0 < aktuell <= 1.0:
        raise ValueError(
            f"Der Volumenanteil muss zwischen 0 und 1 liegen, angegeben ist {aktuell}."
        )
    if not math.isfinite(r) or r <= 1.0:
        raise ValueError(
            f"Nachgerechnet wird nur bei einer Überschreitung, also r > 1; angegeben ist r = {r}."
        )
    return aktuell * (1.0 + ANNAEHERUNG * (r - 1.0))


def naechster_schritt(aktuell: float, r: float, unten: float, oben: float) -> tuple[float, bool]:
    """Das naechste Zielvolumen -- nach Formel, oder eingeschachtelt.

    **Warum es zwei Spuren gibt.** Die Formel des Konzepts nimmt den
    Nachweisindex als Mass dafuer, wie viel Material fehlt. Das stimmt,
    solange der Entwurf vernuenftig ist. Ein Lauf, dessen
    Festigkeitsbedingung unerfuellbar war, liefert aber einen zerstoerten
    Entwurf -- gemessen am bemassten Kragarm bei 75,3 N einen Nachweisindex
    von **14,655**, wo derselbe Fall ohne Bedingung bei 1,224 liegt. Die
    Formel rechnet daraus `V_neu = 3,131`, also das Dreifache des
    Entwurfsraums, und die Nachrechnung gaebe auf -- obwohl die
    Vorabpruefung weiss, dass der volle Raum haelt (0,941). Das Programm
    widerspraeche sich selbst.

    In diesem Fall wird deshalb **eingeschachtelt**: Bekannt ist, dass
    `unten` nicht haelt und `oben` haelt; die Antwort liegt dazwischen, und
    die Mitte ist der beste naechste Versuch. Drei Durchlaeufe engen das
    Intervall auf ein Achtel ein.

    Args:
        aktuell: Das Volumen des letzten Durchlaufs.
        r: Sein Verhaeltnis `Nachweis / Grenze`.
        unten: Das groesste Volumen, von dem bekannt ist, dass es **nicht**
            haelt.
        oben: Das kleinste Volumen, von dem bekannt ist, dass es **haelt**.
            Zu Beginn der volle Entwurfsraum, den die Vorabpruefung
            bestaetigt hat.

    Returns:
        Das naechste Ziel und ob eingeschachtelt wurde.

    Raises:
        ValueError: wenn `unten` nicht unter `oben` liegt -- dann ist das
            Intervall leer und es gibt nichts einzuschachteln.
    """
    if not math.isfinite(unten) or not math.isfinite(oben) or unten >= oben:
        raise ValueError(
            f"Das Intervall ist leer: Es hält nichts unter {oben} und nichts über "
            f"{unten}. Ohne ein Intervall lässt sich nicht einschachteln."
        )
    # **Aus einem haltenden Lauf laesst sich nichts extrapolieren.** Die
    # Formel sagt, wie viel Material *fehlt*; bei `r <= 1` fehlt keines, und
    # gesucht wird in der anderen Richtung -- nach einer hoeheren Reduktion.
    # Dann bleibt nur die Mitte. (Hierher kommt man nur in der
    # Einschachtelung: In der Formelspur ist beim ersten Treffer Schluss.)
    if r > 1.0:
        nach_formel = naechster_volumenanteil(aktuell, r)
        if nach_formel < oben:
            return nach_formel, False
    return 0.5 * (unten + oben), True


def aufgabe_mit_volumenanteil(aufgabe: Aufgabe, anteil: float) -> Aufgabe:
    """Dieselbe Aufgabe mit einem anderen Zielvolumen -- als **Kopie**.

    `Aufgabe` ist eingefroren, `dataclasses.replace` legt also eine neue an.
    Das Ziel des Nutzers in der urspruenglichen Aufgabe bleibt unberuehrt;
    genau das verlangt das Konzept ("das Ziel wird nie still geaendert").

    Raises:
        ValueError: wenn der Anteil ausserhalb dessen liegt, was eine
            Gewichtsreduktion sein kann. `Zielvorgabe` prueft das selbst --
            hier steht nur eine Meldung davor, die sagt, **warum** dieser
            Anteil zustande kam.
    """
    reduktion = 100.0 * (1.0 - anteil)
    if not REDUKTION_MIN_PROZENT <= reduktion <= REDUKTION_MAX_PROZENT:
        raise ValueError(
            f"Die Nachrechnung käme auf einen Volumenanteil von {anteil:.3f}, also "
            f"{reduktion:.1f} Prozent Gewichtsreduktion. Erlaubt sind "
            f"{REDUKTION_MIN_PROZENT:.0f} bis {REDUKTION_MAX_PROZENT:.0f} Prozent."
        )
    return replace(aufgabe, ziel=Zielvorgabe(reduktion, herkunft=aufgabe.ziel.herkunft))


@dataclass(frozen=True)
class Durchlauf:
    """Ein Lauf samt seiner Bewertung."""

    volumenanteil: float
    """Das Ziel, mit dem **gerechnet** wurde."""

    ergebnis: object
    """Das `Ergebnis` des Laufs."""

    pruefung: Festigkeitspruefung

    auslastung: float
    """Der harte Index des Nachweisschritts, mittlere Materialstufe."""

    g_max: float | None
    """Der größte Bedingungswert `G_k` am Laufende, oder `None`, wenn ohne
    Festigkeitsbedingung gerechnet wurde."""

    r: float
    """`Auslastung / Grenze` -- die Schrittweite der Nachrechnung."""

    def __post_init__(self) -> None:
        if self.g_max is not None:
            g = float(self.g_max)
            if not math.isfinite(g) or g < 0.0:
                raise ValueError(f"Der Bedingungswert G ist keine brauchbare Zahl: {g}.")

    @property
    def haelt(self) -> bool:
        """Ob der **Nachweis** haelt -- das ist die Annahmebedingung.

        Nicht `G`: Das Konzept sagt "die hoechste Reduktion, die haelt", und
        was haelt, entscheidet die Pruefung am binarisierten Ergebnis. Siehe
        `verhaeltnis` fuer die Messung, die den ersten Entwurf widerlegt hat.
        """
        return self.auslastung <= GRENZE

    @property
    def bedingung_erfuellt(self) -> bool:
        """Ob die Festigkeitsbedingung der Schleife erfuellt war.

        Hat **keinen** Einfluss darauf, ob der Durchlauf angenommen wird --
        aber der Nutzer erfaehrt es, weil ein Entwurf aus einem Lauf mit
        unerfuellbarer Bedingung weit vom Erreichbaren entfernt sein kann
        (gemessen bis zum Zwoelffachen der Nachgiebigkeit).
        """
        return self.g_max is None or self.g_max <= 1.0

    @property
    def gewichtsreduktion_prozent(self) -> float:
        return 100.0 * (1.0 - self.volumenanteil)


class Durchlaeufer(Protocol):
    """Was die Nachrechnung zum Rechnen braucht -- und sonst nichts.

    **Der Name sagt, was zurueckkommt:** ein `Durchlauf`, also ein Lauf samt
    Nachweis und Bewertung. `optimize/ablauf.py` hat ein anderes Protokoll,
    das einen rohen Lauf liefert und einen Schalter nimmt; beide hiessen
    zuerst `Laeufer`, und zwei gleiche Namen fuer Verschiedenes sind eine
    Einladung zum Verwechseln.

    Als Protokoll und nicht als fester Aufruf von `fuehre_lauf_aus`, damit die
    Entscheidungslogik ohne 150 Iterationen pruefbar ist. Ein Durchlauf kostet
    sonst Minuten, und dann waere jede Regel darin nur am ganzen Lauf
    nachweisbar -- dieselbe Falle wie bei `nebenbedingungen`.
    """

    def __call__(self, aufgabe: Aufgabe, warmstart: object) -> Durchlauf: ...


# Warum die Nachrechnung geendet hat. Als benannte Werte und nicht als freier
# Text, weil der Bericht und die Tests dieselbe Auskunft brauchen -- und ein
# Tippfehler in einem Vergleichstext faellt sonst niemandem auf.
GRUND_ERSTER_HAELT = "Der erste Lauf hält die Festigkeit ein."
GRUND_GEFUNDEN = "Eine geringere Gewichtsreduktion hält die Festigkeit ein."
GRUND_DURCHLAEUFE_ERSCHOEPFT = (
    "Der volle Entwurfsraum besteht die Festigkeitsprüfung. "
    "Unter den gewählten Einstellungen wurde keine optimierte Variante gefunden, "
    "die die Festigkeitsanforderung erfüllt."
)
HINWEIS_UEBERHANG = (
    "Prüfen Sie eine andere Druckausrichtung oder erlauben Sie Stützstrukturen "
    "und rechnen Sie erneut."
)
GRUND_VOLUMEN_UNMOEGLICH = (
    "Die Nachrechnung müsste mehr Material vorschlagen, als der Entwurfsraum "
    "hergibt, oder weniger, als eine Gewichtsreduktion sein kann."
)
GRUND_EINGESCHACHTELT = (
    "Eine geringere Gewichtsreduktion hält die Festigkeit ein. Gefunden wurde sie "
    "durch Einschachteln, weil die Schrittformel über den Entwurfsraum "
    "hinausgeschossen ist -- der Vorschlag ist deshalb auf das erreichte Intervall "
    "genau und nicht feiner."
)
GRUND_VOLL_REICHT_NICHT = (
    "Schon der vollständig gefüllte Entwurfsraum hält die Festigkeit nicht ein. "
    "Mehr Material kann es also nicht richten -- die Last, der Werkstoff, die "
    "Lagerung oder der Entwurfsraum selbst müssen sich ändern."
)


@dataclass(frozen=True)
class Vorschlag:
    """Was die Nachrechnung dem Nutzer vorlegt.

    **Ein Vorschlag, keine Entscheidung.** Das Konzept sagt es zweimal: "Das
    Ergebnis ist ein Vorschlag an den Nutzer, das Ziel wird nicht still
    geaendert" und "Der erste Lauf bleibt gespeichert". Beides steht hier
    nebeneinander -- `erster` ist immer das, was der Nutzer bestellt hat,
    `empfohlen` das, was halten wuerde.
    """

    durchlaeufe: tuple[Durchlauf, ...]
    grund: str

    def __post_init__(self) -> None:
        if not self.durchlaeufe:
            raise ValueError(
                "Ein Vorschlag braucht mindestens den ersten Lauf. Ohne ihn gäbe es "
                "nichts zu beurteilen."
            )

    @property
    def erster(self) -> Durchlauf:
        """Der Lauf mit dem Ziel des Nutzers."""
        return self.durchlaeufe[0]

    @property
    def empfohlen(self) -> Durchlauf | None:
        """Die hoechste Reduktion, die haelt -- oder `None`.

        Konzept: "schlaegt dem Nutzer die hoechste Reduktion vor, die haelt".
        Hoechste Reduktion heisst **kleinstes** Volumen. Die Durchlaeufe
        stehen zwar ohnehin nach wachsendem Volumen, aber darauf verlaesst
        sich das hier nicht: Wer spaeter eine andere Suchrichtung einbaut,
        soll nicht stillschweigend den falschen Durchlauf empfohlen bekommen.
        """
        haltende = [d for d in self.durchlaeufe if d.haelt]
        return min(haltende, key=lambda d: d.volumenanteil) if haltende else None

    @property
    def haelt(self) -> bool:
        return self.empfohlen is not None

    @property
    def nachgerechnet(self) -> int:
        """Wie oft zusaetzlich gerechnet wurde."""
        return len(self.durchlaeufe) - 1

    @property
    def warnungen(self) -> tuple[str, ...]:
        """Was der Nutzer wissen muss, obwohl es die Annahme nicht aendert.

        Der zweite Ausloeser des Konzepts ("oder war die Bedingung nicht
        erfuellbar") landet hier und nicht in der Annahmebedingung: Ein
        Entwurf, dessen Festigkeitsbedingung die Schleife nicht erfuellen
        konnte, kann den Nachweis trotzdem halten -- aber er ist dann
        womoeglich weit vom Erreichbaren entfernt. Gemessen am bemassten
        Kragarm bei 75 N: Nachgiebigkeit 46,7 ohne gegen 91,5 mit Bedingung,
        und der Nachweisindex des abgelieferten Bauteils 1,22 gegen 14,66.
        """
        gewaehlt = self.empfohlen
        if gewaehlt is None or gewaehlt.bedingung_erfuellt:
            return ()
        return (
            f"Die Festigkeitsbedingung in der Schleife war nicht erfüllbar "
            f"(G = {gewaehlt.g_max:.3f} bei einer Grenze von 1). Der Nachweis hält "
            f"({gewaehlt.auslastung:.3f}), aber der Entwurf kann deutlich schlechter "
            "sein als der beste erreichbare -- der Optimierer hat Steifigkeit gegen "
            "eine Bedingung getauscht, die er nicht einhalten konnte.",
        )


def rechne_nach(
    aufgabe: Aufgabe,
    erster: Durchlauf,
    laeufer: Durchlaeufer,
    hoechstens: int = HOECHSTENS_DURCHLAEUFE,
    auslastung_voll: float | None = None,
) -> Vorschlag:
    """Bis zu dreimal mit geringerer Gewichtsreduktion neu rechnen.

    Args:
        aufgabe: Die Aufgabe des Nutzers. Sie wird **nicht** veraendert; jeder
            Durchlauf bekommt eine abgeleitete Kopie mit eigenem Ziel.
        erster: Der bereits gerechnete und bewertete Lauf mit dem Ziel des
            Nutzers.
        laeufer: Rechnet eine abgeleitete Aufgabe mit Warmstart und gibt den
            bewerteten Durchlauf zurueck.
        hoechstens: Wie viele zusaetzliche Durchlaeufe hoechstens. Das Konzept
            nennt drei.
        auslastung_voll: Der Nachweisindex des vollstaendig gefuellten
            Entwurfsraums -- die Untergrenze dessen, was mehr Material
            erreichen kann. `None` heisst "selbst ausrechnen", und zwar
            **erst dann**, wenn der erste Lauf nicht haelt: Haelt er, waere
            die Loesung verschenkt.

    Returns:
        Der Vorschlag, mit allen Durchlaeufen und dem Grund fuer das Ende.

    Raises:
        ValueError: wenn `hoechstens` negativ ist.
    """
    if hoechstens < 0:
        raise ValueError(f"Die Zahl der Nachrechnungen kann nicht negativ sein: {hoechstens}.")

    durchlaeufe = [erster]
    if erster.haelt:
        return Vorschlag(tuple(durchlaeufe), GRUND_ERSTER_HAELT)

    # **Erst nachsehen, ob mehr Material ueberhaupt helfen kann.** Eine
    # Loesung gegen bis zu drei vollstaendige Laeufe. Gemessen am Kragarm bei
    # 120 N: voll gefuellt 1,189 -- die drei Durchlaeufe haetten das Volumen
    # von 0,40 auf 0,78 getrieben und am Ende dasselbe gesagt.
    grenze_voll = (
        auslastung_vollstaendig_gefuellt(aufgabe) if auslastung_voll is None else auslastung_voll
    )
    if grenze_voll > GRENZE:
        return Vorschlag(tuple(durchlaeufe), GRUND_VOLL_REICHT_NICHT)

    # Das Intervall, in dem die Antwort liegt. `oben` ist der volle
    # Entwurfsraum: Die Vorabpruefung hat gerade gezeigt, dass er haelt.
    unten = erster.volumenanteil
    oben = 1.0

    letzter = erster
    eingeschachtelt = False
    for _ in range(hoechstens):
        anteil, per_einschachtelung = naechster_schritt(
            letzter.volumenanteil, letzter.r, unten, oben
        )
        eingeschachtelt = eingeschachtelt or per_einschachtelung
        try:
            abgeleitet = aufgabe_mit_volumenanteil(aufgabe, anteil)
        except ValueError:
            # Kein Weiterrechnen mit einem Volumen, das es nicht gibt. Die
            # Meldung von `aufgabe_mit_volumenanteil` sagt dem Entwickler,
            # **welcher** Anteil herauskam; dem Nutzer sagt der Grund, was es
            # fuer sein Bauteil heisst.
            return Vorschlag(tuple(durchlaeufe), GRUND_VOLUMEN_UNMOEGLICH)

        letzter = laeufer(abgeleitet, letzter.ergebnis)
        durchlaeufe.append(letzter)

        if letzter.haelt:
            # **Hier trennen sich die beiden Spuren.** Die Formel naehert
            # sich gedaempft von unten an, der erste Treffer ist also schon
            # nahe am kleinsten haltenden Volumen -- weiterzurechnen braechte
            # kaum etwas. Beim Einschachteln liegt der Treffer dagegen
            # irgendwo in der oberen Haelfte eines breiten Intervalls; dort
            # ist "die hoechste Reduktion, die haelt" noch nicht gefunden,
            # und die restlichen Durchlaeufe engen weiter ein.
            if not eingeschachtelt:
                return Vorschlag(tuple(durchlaeufe), GRUND_GEFUNDEN)
            oben = min(oben, anteil)
        else:
            unten = max(unten, anteil)

        # **Durch Konstruktion unerreichbar, und bleibt trotzdem stehen.**
        # Die Mitte zweier verschiedener Zahlen liegt echt zwischen ihnen,
        # also kann das Intervall nicht auf null fallen -- ausser durch
        # Rundung bei sehr engen Grenzen. Ohne diese Zeile wuerde
        # `naechster_schritt` im naechsten Durchgang mit "Das Intervall ist
        # leer" abbrechen, und aus einer Rundung wuerde ein Absturz statt
        # eines Ergebnisses. Kein `pragma`: Die Zeile ist nicht vom Messen
        # ausgenommen, sie ist nur nicht ausloesbar.
        if oben - unten <= 0.0:
            break

    if eingeschachtelt and any(d.haelt for d in durchlaeufe):
        return Vorschlag(tuple(durchlaeufe), GRUND_EINGESCHACHTELT)
    grund = GRUND_DURCHLAEUFE_ERSCHOEPFT
    if aufgabe.drucker.ueberhangfilter_aktiv:
        grund += f" {HINWEIS_UEBERHANG}"
    return Vorschlag(tuple(durchlaeufe), grund)


def volles_dichtefeld(aufgabe: Aufgabe) -> np.ndarray:
    """Der vollstaendig gefuellte Entwurfsraum -- leere Zonen bleiben leer.

    **Nicht `np.ones`.** Leere Zonen sind eine Vorgabe des Nutzers; sie zu
    fuellen hiesse, eine Aufgabe nachzuweisen, die niemand gestellt hat, und
    das Ergebnis waere zu guenstig. Feste Zonen tragen ohnehin Material.
    """
    import numpy as np

    return np.where(aufgabe.zonen.leer, 0.0, 1.0)


def auslastung_vollstaendig_gefuellt(
    aufgabe: Aufgabe, verfahren: str = "automatisch", vorlage: Any = None
) -> float:
    """Der Nachweisindex des vollstaendig gefuellten Entwurfsraums.

    Die **Untergrenze** dessen, was mit mehr Material erreichbar ist: Mehr als
    voll geht nicht. Liegt sie ueber der Grenze, kann keine Nachrechnung
    helfen, und drei Durchlaeufe waeren verschenkt -- gemessen 299 s je Lauf
    auf einer bemassten Aufgabe gegen eine einzige Loesung hier.

    Dass die Untergrenze haelt, heisst allerdings **nicht**, dass die
    Nachrechnung ein Volumen findet: Sie darf hoechstens dreimal rechnen, und
    der Optimierer verteilt das Material anders als "voll".
    """
    return pruefe_vollen_entwurfsraum(aufgabe, verfahren, vorlage).auslastung()


def pruefe_vollen_entwurfsraum(
    aufgabe: Aufgabe,
    verfahren: str = "automatisch",
    vorlage: Any = None,
    *,
    mit_spannungsbild: bool = False,
) -> Festigkeitspruefung:
    """Festigkeit und optional das Spannungsbild des vollen Entwurfsraums.

    **Nur die entscheidende Stufe** (16.12.2026): Gebraucht werden die Auslastung „vorher“ und
    das Spannungsbild, beide von „mittel“; die anderen beiden Rechnungen las niemand.
    """
    from voxwerk.strength.pruefung import ENTSCHEIDENDE_STUFE, pruefe_festigkeit

    return pruefe_festigkeit(
        aufgabe,
        volles_dichtefeld(aufgabe),
        verfahren=verfahren,
        vorlage=vorlage,
        mit_spannungsbild=mit_spannungsbild,
        stufen=(ENTSCHEIDENDE_STUFE,),
    )


def nachgiebigkeit_vollstaendig_gefuellt(
    aufgabe: Aufgabe, verfahren: str = "automatisch", vorlage: Any = None
) -> float:
    """Die Nachgiebigkeit des vollstaendig gefuellten Entwurfsraums.

    Das Bauteil, das der Nutzer haette, wenn er gar nicht optimiert haette
    -- der Bezug fuer "vorher und nachher" im Bericht. **Voll ist das
    Steifeste, was geht:** Eine Nachgiebigkeit unter diesem Wert waere ein
    Rechenfehler, kein guter Entwurf.

    Leere Zonen bleiben leer, aus demselben Grund wie bei
    `auslastung_vollstaendig_gefuellt`: Sie zu fuellen hiesse, ein anderes
    Bauteil zu vergleichen.

    Kostet **eine** Loesung je Lastfall -- neben 150 Iterationen faellt das
    nicht ins Gewicht.
    """
    import numpy as np

    from voxwerk.fem.operator import erzeuge_operator, simp_skalierung
    from voxwerk.material import steifigkeit

    gitter = aufgabe.gitter
    operator = erzeuge_operator(
        gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        aufgabe.federn,
        vorlage,
        aktiv=~aufgabe.zonen.leer,
        schraeg=aufgabe.schraeg,
        kontakt=aufgabe.bolzenkontakt,
    )
    dichte = volles_dichtefeld(aufgabe)
    skalierung = simp_skalierung(dichte, e_min=1e-9, strafexponent=1.0)
    # `loese_mehrere`: ein Zusammenbau für alle Lastfälle, mit Bolzenkontakt je Lastfall die
    # eigene Kontaktmenge (`fem/kontakt.py`).
    kraefte = [np.asarray(lastfall.kraft_N, dtype=np.float64) for lastfall in aufgabe.lastfaelle]
    loesungen = operator.loese_mehrere(skalierung, kraefte, verfahren)
    gesamt = 0.0
    for lastfall, kraft, u in zip(aufgabe.lastfaelle, kraefte, loesungen, strict=True):
        gesamt += float(lastfall.gewicht) * float(kraft @ u)
    return gesamt


def beurteile(
    aufgabe: Aufgabe, ergebnis: Any, pruefung: Any = None, vorlage: Any = None
) -> Durchlauf:
    """Einen fertigen Lauf nachweisen und bewerten.

    Beide Groessen kommen hier zusammen, weil beide Ausloeser der
    Nachrechnung sind: der Nachweis am binarisierten Ergebnis und der
    Bedingungswert aus der Schleife. Wurde ohne Festigkeitsbedingung
    gerechnet, ist `ergebnis.festigkeit` leer und `g_max` bleibt `None`.

    Args:
        pruefung: Eine schon gerechnete `Festigkeitspruefung` desselben Ergebnisses. Der erste
            Durchlauf der Nachrechnung ist das **gelieferte** Bauteil; seine Pruefung ist die mit
            der Schwelle des exportierten Netzes (`projekt`). Ohne Angabe wird mit dem Vorgabewert
            der Schwelle (0,5) geprueft -- so bewerten die weiteren Durchlaeufe, bei denen die
            Netzschwelle noch nicht feststeht, alle gleich.
        vorlage: Ein Operator derselben Aufgabe, dessen Festes (Muster, Mehrgitter-Struktur) die
            Pruefung teilt, statt es neu zu bauen (bitgleich, `test_operator_teilen.py`).
    """
    from voxwerk.strength.pruefung import pruefe_festigkeit

    if pruefung is None:
        pruefung = pruefe_festigkeit(aufgabe, ergebnis.dichte, vorlage=vorlage)
    werte = [float(w.wert) for w in ergebnis.festigkeit]
    g_max = max(werte) if werte else None
    return Durchlauf(
        volumenanteil=aufgabe.ziel.verbleibender_anteil,
        ergebnis=ergebnis,
        pruefung=pruefung,
        auslastung=pruefung.auslastung(),
        g_max=g_max,
        r=verhaeltnis(pruefung),
    )


def baue_laeufer(
    konstanten=None,
    verfahren: str = "automatisch",
    mit_festigkeit: bool = True,
    iterationen_je_durchlauf: int | None = None,
    mindestgroesse_robust: bool = True,
) -> Durchlaeufer:
    """Ein Laeufer, der wirklich rechnet -- mit Warmstart.

    **Zum Iterationsbudget.** `Konstanten.max_iterationen` ist eine
    **absolute** Grenze: Die Schleife laeuft `range(erste_iteration,
    max_iterationen)`. Ein Warmstart bei Iteration 150 mit der Grenze 150
    liefe also keine einzige Iteration. Jeder Durchlauf bekommt deshalb sein
    eigenes Budget obendrauf.

    **Die Hoehe dieses Budgets ist nicht gemessen.** Voreingestellt ist das
    volle Budget eines frischen Laufs -- bewusst grosszuegig, weil der Fehler
    in dieser Richtung nur Rechenzeit kostet, in der anderen aber einen
    Vorschlag liefert, der bloss nicht auskonvergiert ist. Ein Warmstart
    startet von einem fertigen Entwurf und duerfte deutlich weniger brauchen;
    beziffert ist das nicht (siehe `arbeitsstand.md`).

    Args:
        konstanten: Die Laufkonstanten. `None` nimmt die Voreinstellungen.
        verfahren: Loeserwahl, wie bei `FEOperator.loese`.
        mit_festigkeit: Ob die Festigkeitsbedingung mitlaeuft. Hier
            voreingestellt **an**: Wer nachrechnet, will die Festigkeit
            einhalten, und ohne die Bedingung haengt das allein am Volumen.
        iterationen_je_durchlauf: Wie viele Iterationen ein Durchlauf
            zusaetzlich bekommt. `None` nimmt `konstanten.max_iterationen`.
        mindestgroesse_robust: Ob die Durchlaeufe auf b1n umschalten koennen,
            wie der Lauf in `rechne_projekt`. Voreingestellt **an**: Die
            Nachrechnung gehoert zum Produkt.
    """
    from dataclasses import replace as _replace

    from voxwerk.optimize.lauf import fuehre_lauf_aus
    from voxwerk.optimize.schleife import Konstanten

    k = konstanten if konstanten is not None else Konstanten()
    zusatz = k.max_iterationen if iterationen_je_durchlauf is None else iterationen_je_durchlauf
    if zusatz < 1:
        raise ValueError(
            f"Ein Durchlauf braucht mindestens eine Iteration, angegeben sind {zusatz}."
        )

    def laeufer(aufgabe: Aufgabe, warmstart: Any) -> Durchlauf:
        # Absolut, nicht `warmstart.iterationen`: Das zaehlt nur den letzten Durchlauf.
        ab = int(warmstart.naechste_iteration)
        # **Die Umschaltung auf b1n wandert mit**, damit ein umgeschalteter
        # Lauf nicht still in die Kette ohne b1n zurueckfaellt. Die Schranke
        # V*_dil gehoert aber zum alten Ziel; sie wird beim ersten Aufruf nach
        # Gl. 13 mit dem neuen gesetzt (`Umschaltzustand.neue_schranke`).
        umschaltung = getattr(warmstart, "umschaltung", None)
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=_replace(k, max_iterationen=ab + zusatz),
            verfahren=verfahren,
            mit_festigkeit=mit_festigkeit,
            start=warmstart.x,
            erste_iteration=ab,
            bezug=warmstart.bezug,
            optimiererzustand=warmstart.optimiererzustand,
            mindestgroesse_robust=mindestgroesse_robust,
            umschaltung=None if umschaltung is None else umschaltung.neue_schranke(),
        )
        # **Speicher (10.12.2026):** Nur der Operator wird fuer die Pruefung gebraucht, als
        # Vorlage; Kette, Optimierer und das uebrige Funktional werden vorher freigegeben. Vorher
        # lebten der ganze Durchlauf und ein frisch gebauter Pruefoperator zugleich (gemessen:
        # Nachrechnung 17,7 GB je Million Elemente gegen 4,8 in der Schleife).
        vorlage = lauf.funktionale.operator
        ergebnis = lauf.ergebnis
        del lauf
        return beurteile(aufgabe, ergebnis, vorlage=vorlage)

    return laeufer
