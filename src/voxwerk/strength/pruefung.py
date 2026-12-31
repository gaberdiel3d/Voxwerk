# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Festigkeitspruefung am binarisierten Ergebnis.

Konzept, "Festigkeit": "Im Nachweisschritt gilt das binarisierte Ergebnis
(Dichte ueber der Schwelle gleich 1). Zwischendichten werden dort nicht
bewertet. Bewertet wird das Maximum des Index aus geglaetteten Spannungen
(Mittel ueber das Element und seine Nachbarn) ausserhalb der
Lasteinleitungszonen ... Entschieden wird mit dem mittleren Materialwert und
dem Sicherheitsfaktor; ueberschreitet der Index mit dem niedrigen Wert die
Grenze, erscheint eine Warnung."

**Wozu die Pruefung, wenn die Schleife die Bedingung schon haelt.** Weil die
Schleife mit der P-Norm rechnet, und die naehert das Maximum nur an. Das
Konzept sagt es ausdruecklich: "Die Pruefung bestaetigt die Bedingung aus der
Schleife, weil die P-Norm das Maximum nur annaehert." Dazu rechnet die
Schleife mit Zwischendichten und `rho^q`, die Pruefung am binarisierten
Ergebnis -- das ist nicht dasselbe Bauteil.

**Warum drei Rechnungen und nicht eine Division.** Die Streuung im Profil
betrifft Zt, S **und G13** -- und G13 ist ein Steifigkeitswert. Ein anderes
G13 ergibt ein anderes Verschiebungsfeld und damit andere Spannungen. Wer nur
die Festigkeiten tauscht, bekommt als Unterschied genau deren Verhaeltnis und
verfehlt den Teil, der aus der Steifigkeit kommt. Jede Stufe ist deshalb eine
vollstaendige Rechnung.

**Was ausgenommen wird, und warum zweierlei.** Die Lasteinleitungszone, weil
die Spannung dort ein Ergebnis der Modellannahme ist und nicht des Bauteils
(Begruendung bei `auswertung.lasteinleitungszone`). Und die geschuetzten
Zonen, weil sie eine Vorgabe des Nutzers sind: "Der Index in geschuetzten
Zonen loest keine Nachbesserung aus und wird nur als Hinweis auf die
Lasteinleitung berichtet." Berichtet wird er trotzdem -- ein ueberlasteter
Bohrungsrand ist eine Auskunft, auch wenn der Optimierer nichts dagegen tun
kann.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from voxwerk.core.problem import Aufgabe, gegenname
from voxwerk.fem.operator import FEOperator, erzeuge_operator, simp_skalierung
from voxwerk.material import steifigkeit
from voxwerk.strength.auswertung import (
    Spitzenbefund,
    bewerte_spitzen,
    glaette_elementwerte,
    lasteinleitungszone_der_aufgabe,
)
from voxwerk.strength.bedingung import Festigkeitsbedingung
from voxwerk.strength.spannung import elementspannungen, spannungsskalierung
from voxwerk.strength.spannungsbild import von_mises
from voxwerk.strength.versagen import (
    auslastung,
    auslastung_mit_wechselwirkung,
    fuehrende_mode,
    moden_von,
)
from voxwerk.strength.zusammenhang import (
    belastete_knoten_der_aufgabe,
    fehler_der_lastanbindung,
    tragende_elemente,
    verteile_unangebundene_lasten,
)

# Die drei Materialstufen aus der Streuung im Profil. Entschieden wird mit
# "mittel", gewarnt wird mit "niedrig" -- so steht es im Konzept.
STUFEN: tuple[str, ...] = ("niedrig", "mittel", "hoch")
ENTSCHEIDENDE_STUFE = "mittel"
WARNSTUFE = "niedrig"

# Die Grenze der Auslastung. Sie ist 1, weil der Sicherheitsfaktor in der
# Auslastung schon steckt (siehe `versagen.auslastung`).
GRENZE = 1.0

SCHWELLE = 0.5

PRUEFTOLERANZ = 1e-6
"""Lösertoleranz der Festigkeitsprüfung am Voxelmodell (relatives Residuum).

Bis zum 29.11.2026 `STANDARD_TOLERANZ` = 1e-8 (Freigabe des Nutzers). Gemessen am Fontblock
(0,65 mm, drei Materialwerte): 264 -> 218 s; Auslastung je Stufe auf sechs Stellen gleich
(mittel 0,348741), Spannungsbild höchstens 1,0e-6 MPa anders bei 7,56 MPa Spitze. Der Nachweis am
Tetraedernetz bleibt bei 1e-8. [A] -- ein Bauteil gemessen."""


@dataclass(frozen=True)
class Stufenbefund:
    """Die Auslastung einer Materialstufe unter einem Lastfall."""

    stufe: str
    lastfall: int
    spitze: Spitzenbefund
    mode: str
    in_geschuetzt: float
    nachgiebigkeit: float = 0.0
    """Die Nachgiebigkeit des **binarisierten** Voxelmodells unter diesem
    Lastfall, in N*mm.

    Sie fällt hier ohnehin an: Die Prüfung löst genau dieses Modell.
    Gebraucht wird sie als Vergleichswert für den Nachweis am fertigen
    Netz -- vorher wurde dort die Nachgiebigkeit des **grauen**
    Optimierungsentwurfs mit Strafexponent gegen das binarisierte,
    geglättete, geschnittene Netz gestellt. Diese Prozentzahl vermischte
    drei Unterschiede zu einem.
    """
    gewicht: float = 1.0
    """Das Gewicht des Lastfalls. Konzept: in Version 1 immer 1."""
    gegen_zu: int | None = None
    """Bei einem Gegenlastfall die Nummer des ursprünglichen (`Lastfall.gegen_zu`)."""
    bezeichnung: str = ""
    """Der Name einer Stellung (`Lastfall.bezeichnung`)."""
    mit_wechselwirkung: float = 0.0
    """Querzug und Schub quadratisch ueberlagert, an derselben Stelle.

    **Keine Entscheidung, eine Auskunft.** Das Konzept legt das
    Maximalspannungs-Kriterium fest und lässt Tsai-Wu oder Hoffman erst
    zu, "wenn Messungen des Nutzers eine Wechselwirkung zeigen". Bis
    dahin zeigt diese Zahl, wie viel die Vereinfachung ausmacht -- und
    sie kostet nichts, weil sie aus denselben Spannungen kommt.
    """

    @property
    def lastfallname(self) -> str:
        """`2`, beim Gegenlastfall `2 (Gegenrichtung)`, bei einer Stellung `2 (30°)`."""
        if self.bezeichnung:
            return self.bezeichnung
        return str(self.lastfall) if self.gegen_zu is None else gegenname(self.gegen_zu)

    @property
    def wert(self) -> float:
        """Die hoechste geglaettete Auslastung ausserhalb der ausgenommenen Zonen."""
        return self.spitze.wert

    @property
    def haelt(self) -> bool:
        return self.wert <= GRENZE


@dataclass(frozen=True)
class Festigkeitspruefung:
    """Was die Pruefung ueber das ganze Bauteil sagt."""

    befunde: tuple[Stufenbefund, ...]
    schwelle: float
    lose_elemente: int = 0
    """Wie viele Elemente des Materials nicht am Lager hingen und vor dem Lösen entfielen."""
    umverteilte_lastknoten: int = 0
    """Lastknoten ohne Material (über alle Lastfälle), deren Last umgelegt wurde."""
    von_mises_mpa: np.ndarray | None = field(default=None, repr=False, compare=False)
    """Optionale Hüllkurve der mittleren Materialstufe für das Voxel-Spannungsbild."""
    kontaktmengen: dict[int, np.ndarray] | None = field(default=None, repr=False, compare=False)
    """Mit Bolzenkontakt (Weg B): je Lastfallnummer die stillstehende Kontaktmenge der
    entscheidenden Stufe, sonst None. Der Anfang für den Kontakt am Netz (16.12.2026)."""
    kontakt_zugrest: float = 0.0
    """Der größte Zug in N, der über alle Stufen am Bolzen stehen blieb (`kontakt_zugrest`)."""
    stufen: tuple[str, ...] = STUFEN
    """Welche Stufen gerechnet sind; nach einer anderen zu fragen ist ein Fehler, keine Null."""

    def auslastung(self, stufe: str = ENTSCHEIDENDE_STUFE) -> float:
        """Die hoechste Auslastung dieser Stufe ueber alle Lastfaelle.

        Raises:
            ValueError: bei unbekannter Stufe. Ein Tippfehler darf nicht
                stillschweigend 0 ergeben.
        """
        if stufe not in STUFEN:
            raise ValueError(
                f"Die Stufe muss eine von {', '.join(STUFEN)} sein, angegeben ist '{stufe}'."
            )
        if stufe not in self.stufen:
            raise ValueError(
                f"Die Stufe '{stufe}' wurde nicht gerechnet, nur {', '.join(self.stufen)}."
            )
        werte = [b.wert for b in self.befunde if b.stufe == stufe]
        return max(werte) if werte else 0.0

    @property
    def nachgiebigkeit(self) -> float:
        """Die gewichtete Summe der Nachgiebigkeiten, binarisiertes Voxelmodell.

        Konzept: "Mehrere Lastfaelle: gewichtete Summe der Nachgiebigkeiten
        Summe w_k c_k." Gerechnet mit der **entscheidenden** Materialstufe,
        damit der Wert zu dem passt, was im Bericht als Auslastung steht.
        """
        return sum(
            b.gewicht * b.nachgiebigkeit for b in self.befunde if b.stufe == ENTSCHEIDENDE_STUFE
        )

    @property
    def mit_wechselwirkung(self) -> float:
        """Die hoechste Auslastung mit ueberlagerten Moden, alle Stufen.

        Zum Vergleich mit `auslastung()`. Liegt sie darueber, haette eine
        Wechselwirkung Folgen -- das ist der Fall, in dem sich Messungen
        lohnen.
        """
        werte = [b.mit_wechselwirkung for b in self.befunde]
        return max(werte) if werte else 0.0

    @property
    def bereich(self) -> tuple[float, float, float]:
        """Die Auslastung als Bereich: niedrig, mittel, hoch.

        Konzept: "die Auslastung erscheint als Bereich".
        """
        return tuple(self.auslastung(s) for s in STUFEN)  # type: ignore[return-value]

    @property
    def in_ordnung(self) -> bool:
        """Entschieden wird mit dem **mittleren** Materialwert."""
        return self.auslastung(ENTSCHEIDENDE_STUFE) <= GRENZE

    @property
    def schlimmster(self) -> Stufenbefund:
        """Der Befund der entscheidenden Stufe mit der hoechsten Auslastung."""
        kandidaten = [b for b in self.befunde if b.stufe == ENTSCHEIDENDE_STUFE]
        return max(kandidaten, key=lambda b: b.wert)

    @property
    def warnungen(self) -> tuple[str, ...]:
        """Was dem Nutzer gesagt werden muss, auch wenn die Pruefung haelt."""
        meldungen: list[str] = []
        schlimm = self.schlimmster
        if not self.in_ordnung:
            x, y, z = schlimm.spitze.ort_mm
            meldungen.append(
                f"Die Festigkeit ist überschritten: Auslastung {schlimm.wert:.3f} im "
                f"Lastfall {schlimm.lastfall} bei ({x:.2f}, {y:.2f}, {z:.2f}) mm, "
                f"führende Mode {schlimm.mode}. Die Grenze ist 1,0 (Sicherheitsfaktor "
                "bereits eingerechnet)."
            )
        niedrig = self.auslastung(WARNSTUFE)
        if niedrig > GRENZE >= self.auslastung(ENTSCHEIDENDE_STUFE):
            meldungen.append(
                f"Mit dem niedrigen Materialwert liegt die Auslastung bei {niedrig:.3f} und "
                "damit über der Grenze; mit dem mittleren hält sie. Entschieden wird nach "
                "dem Konzept mit dem mittleren Wert -- die Streuung des Werkstoffs ist hier "
                "aber entscheidend, und die Festigkeitswerte sollten gemessen sein."
            )
        for b in self.befunde:
            if b.stufe == ENTSCHEIDENDE_STUFE and b.in_geschuetzt > GRENZE:
                meldungen.append(
                    f"In einer geschützten Zone liegt die Auslastung bei "
                    f"{b.in_geschuetzt:.3f} (Lastfall {b.lastfall}). Das löst keine "
                    "Nachbesserung aus -- geschützte Zonen sind eine Vorgabe, und die "
                    "Spannung dort hängt an der Lasteinleitung. Ein Hinweis ist es "
                    "trotzdem: Die Wandung könnte zu dünn sein."
                )
        return tuple(meldungen)


def schleifenauslastung(
    aufgabe: Aufgabe,
    dichte: np.ndarray,
    e_min: float = 1e-9,
    verfahren: str = "automatisch",
) -> float:
    """Die hoechste geglaettete Auslastung, so wie die Schleife sie sieht.

    **Nicht zu verwechseln mit `pruefe_festigkeit`.** Die beiden messen
    verschiedene Dinge, und das ist Absicht:

    | | `schleifenauslastung` | `pruefe_festigkeit` |
    |---|---|---|
    | Dichtefeld | grau, wie es ist | binarisiert bei 0,5, Material mit 1 |
    | Spannung | mit `rho^q` relaxiert | ohne Relaxation |
    | Werkstoff | mittlerer Wert | niedrig, mittel **und** hoch |
    | Index | geglaettet | hart (`max`) |

    Das Konzept trennt sie ausdruecklich: Die Schleife rechnet mit dem
    "mittleren Materialwert geteilt durch den Sicherheitsfaktor", der Nachweis
    "mit niedrigem, mittlerem und hohem Wert". Und: "Die Pruefung bestaetigt
    die Bedingung aus der Schleife, weil die P-Norm das Maximum nur annaehert."
    Beide Zahlen duerfen auseinanderliegen; liegt der Nachweis darueber, ist
    das der Fall, den die Volumen-Nachrechnung behandelt.

    **Wozu es sie gibt.** `G_k` taugt nicht zum Vergleich zweier Laeufe: Es
    traegt die adaptive Normierung `c_k`, die sich in jedem Lauf anders
    entwickelt. `hoechste` haengt nur am Entwurf. Zwei Fehlmessungen sind
    daraus entstanden, dass "G ohne Bedingung" (mit `c = 1`) gegen "G mit
    Bedingung" (mit angepasstem `c`) gehalten wurde.

    Nur der erste Lastfall wird ausgewertet, wenn nichts anderes gesagt ist --
    fuer mehrere gibt es `Funktionale`, das sie ohnehin alle rechnet.

    Args:
        aufgabe: Die Aufgabe mit Gitter, Zonen, Lastfaellen und Werkstoff.
        dichte: Das Dichtefeld, Form (nel,) -- **nicht** binarisiert.
        e_min: Reststeifigkeit leerer Elemente.
        verfahren: Loeserwahl, wie bei `FEOperator.loese`.

    Returns:
        Die hoechste geglaettete Auslastung ueber die bewerteten Elemente.

    Raises:
        ValueError: bei falscher Feldlaenge.
    """
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.size != aufgabe.gitter.nel:
        raise ValueError(
            f"Das Dichtefeld braucht {aufgabe.gitter.nel} Elemente, angegeben sind {rho.size}."
        )
    operator = FEOperator(
        aufgabe.gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        federn=aufgabe.federn,
        aktiv=~aufgabe.zonen.leer,
        schraeg=aufgabe.schraeg,
        kontakt=aufgabe.bolzenkontakt,
    )
    u = operator.loese(
        simp_skalierung(rho, e_min=e_min),
        aufgabe.lastfaelle[0].kraft_bei(rho),
        verfahren=verfahren,
    )
    spannungen = elementspannungen(operator, u, spannungsskalierung(rho))
    bedingung = Festigkeitsbedingung(
        zonen=aufgabe.zonen,
        ausgenommen=lasteinleitungszone_der_aufgabe(aufgabe),
        profil=aufgabe.material,
    )
    # `nachfuehren=False`: Eine Messung soll nichts veraendern. Fuer
    # `hoechste` ist `c_k` ohnehin gleichgueltig.
    return bedingung.auswerten(spannungen, nachfuehren=False).hoechste


def pruefe_festigkeit(
    aufgabe: Aufgabe,
    dichte: np.ndarray,
    schwelle: float = SCHWELLE,
    e_min: float = 1e-9,
    verfahren: str = "automatisch",
    vorlage: FEOperator | None = None,
    *,
    mit_spannungsbild: bool = False,
    stufen: tuple[str, ...] = STUFEN,
) -> Festigkeitspruefung:
    """Prueft das binarisierte Ergebnis auf Festigkeit, je Lastfall und Stufe.

    `stufen`: welche Materialstufen gerechnet werden, in der Reihenfolge von `STUFEN`; die
    entscheidende muss dabei sein. Der volle Entwurfsraum braucht nur sie (16.12.2026).

    Args:
        aufgabe: Die Aufgabe mit Gitter, Zonen, Lastfaellen und Werkstoff.
        dichte: Das volle Dichtefeld, Form (nel,).
        schwelle: Ab welcher Dichte ein Element als Material gilt.
        e_min: Reststeifigkeit leerer Elemente, damit die Matrix nicht
            singulaer wird.
        verfahren: Loeserwahl, wie bei `FEOperator.loese`.
        vorlage: Ein Operator derselben Aufgabe (der der Optimierung): Mit ihm entsteht der
            Operator hier ohne neues Nichtnullmuster (`erzeuge_operator`). Passt er nicht zu
            Gitter, Lagern und Federn, wird er nicht benutzt; das Ergebnis aendert er nie.

    Returns:
        Die Pruefung mit einem Befund je Stufe und Lastfall.

    Raises:
        ValueError: bei falscher Feldlaenge, unbrauchbarer Schwelle, leerem
            Bauteil oder wenn nach dem Ausnehmen der Zonen nichts zu bewerten
            bleibt.
        RuntimeError: wenn Material oder Lasteinleitung keine Anbindung haben oder die
            FE-Lösung scheitert.
    """
    gitter = aufgabe.gitter
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.size != gitter.nel:
        raise ValueError(
            f"Das Dichtefeld braucht {gitter.nel} Elemente, angegeben sind {rho.size}."
        )
    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Schwelle muss zwischen 0 und 1 liegen, angegeben ist {schwelle}.")
    unbekannt = [s for s in stufen if s not in STUFEN]
    if unbekannt or ENTSCHEIDENDE_STUFE not in stufen:
        raise ValueError(
            f"Die Stufen müssen aus {', '.join(STUFEN)} sein und '{ENTSCHEIDENDE_STUFE}' "
            f"enthalten, angegeben ist {', '.join(stufen) or 'keine'}."
        )
    stufen = tuple(s for s in STUFEN if s in stufen)

    # **Binarisiert, nicht grau.** Die geschuetzten Zonen tragen immer
    # Material -- sie stehen im Dichtefeld mit 1, aber ein graues Feld aus
    # einem abgebrochenen Lauf koennte sie verfehlen.
    materiell = ((rho > schwelle) | aufgabe.zonen.fest) & ~aufgabe.zonen.leer
    if not np.any(materiell):
        raise ValueError(
            f"Nach der Binarisierung bei {schwelle:g} ist kein Material übrig. "
            "Da ist nichts zu prüfen."
        )

    # **Lose Teile entfallen vor dem Lösen.** Material, das nicht am Lager hängt, trägt nichts und
    # macht das System singulär (bei einem Lauf mit zwei losen Teilen: 547 s Rückfall des Lösers).
    # Last an einem losen Teil lässt sich nicht lösen und wird gemeldet.
    tragend = tragende_elemente(
        gitter,
        materiell,
        aufgabe.gestuetzte_dofs,
        belastete_knoten_der_aufgabe(aufgabe),
        geschuetzt=aufgabe.zonen.fest,
        schraeg=aufgabe.schraeg,
    )
    if not np.any(tragend):
        raise RuntimeError(
            "Kein Material des Ergebnisses hängt am Lager (lose Teile). Da ist nichts zu prüfen; "
            "meist ist die Gewichtsreduktion zu hoch."
        )
    aufgabe, umgelegt = verteile_unangebundene_lasten(aufgabe, materiell, tragend)
    fehler = fehler_der_lastanbindung(aufgabe, materiell, tragend)
    if fehler is not None:
        raise fehler
    lose = int(np.count_nonzero(materiell & ~tragend))
    materiell = tragend

    ausgenommen = lasteinleitungszone_der_aufgabe(aufgabe)
    # Geschuetzte Zonen kommen dazu: Sie sind eine Vorgabe und loesen keine
    # Nachbesserung aus. Berichtet werden sie trotzdem, weiter unten.
    nicht_bewerten = ausgenommen | aufgabe.zonen.fest
    skalierung = simp_skalierung(materiell.astype(np.float64), e_min=e_min)

    befunde: list[Stufenbefund] = []
    huellkurve = np.zeros(gitter.nel) if mit_spannungsbild else None
    # **Warmstart** (27.11.2026): Die Stufen unterscheiden sich nur in Z-, Schubfestigkeit und
    # G13, ihre Verschiebungen liegen dicht beieinander. Jede Stufe nach der ersten beginnt bei
    # der Lösung der vorigen; das Ergebnis ändert sich nur im Rahmen der Lösertoleranz.
    vorige: list[np.ndarray] | None = None
    vorige_mengen: list[np.ndarray | None] | None = None
    kontaktmengen: dict[int, np.ndarray] | None = None
    zugrest = 0.0
    for stufe in stufen:
        werkstoff = aufgabe.material.mit_streuung(stufe)
        # Eigener Operator je Stufe: G13 streut mit, also ist die
        # Konstitutivmatrix -- und damit das Verschiebungsfeld -- anders.
        operator = erzeuge_operator(
            gitter,
            steifigkeit(werkstoff.steifigkeit),
            aufgabe.gesperrte_dofs,
            aufgabe.federn,
            vorlage,
            aktiv=~aufgabe.zonen.leer,
            schraeg=aufgabe.schraeg,
            kontakt=aufgabe.bolzenkontakt,
        )
        # Eine Matrix und eine Zerlegung je Stufe, alle Lastfaelle darin geloest.
        # Volumenlasten (Fliehkraft, Schwerkraft) wirken nur auf das tragende Material.
        lasten = [
            lastfall.kraft_bei(materiell.astype(np.float64)) for lastfall in aufgabe.lastfaelle
        ]
        # **Kontaktmenge der vorigen Stufe als Anfang** (16.12.2026), wie der Warmstart: Der
        # Operator kommt aus der Vorlage und begänne bei deren Menge. Am U-Halter 1,2 mm brauchte
        # so jede Stufe 10 Lösungen. Die Lösung hängt vom Anfang nur im Rahmen der Toleranz ab.
        if vorige_mengen is not None:
            for i, menge in enumerate(vorige_mengen):
                if menge is not None:
                    operator.merke_kontaktmenge(i, menge)
        verschiebungen = operator.loese_mehrere(
            skalierung, lasten, verfahren=verfahren, starts=vorige, toleranz=PRUEFTOLERANZ
        )
        vorige = verschiebungen
        if operator.kontakt is not None:
            vorige_mengen = [operator.kontaktmenge(i) for i in range(len(aufgabe.lastfaelle))]
            zugrest = max(zugrest, operator.kontakt_zugrest())
            if stufe == ENTSCHEIDENDE_STUFE:
                kontaktmengen = {
                    lastfall.nummer: operator.kontaktmenge(i)
                    for i, lastfall in enumerate(aufgabe.lastfaelle)
                }
        for lastfall, last, u in zip(aufgabe.lastfaelle, lasten, verschiebungen, strict=True):
            nachgiebigkeit = float(last @ u)
            # Kein `rho^q`: Das binarisierte Bauteil hat Dichte 1 im Material.
            spannungen = elementspannungen(operator, u)
            if huellkurve is not None and stufe == ENTSCHEIDENDE_STUFE:
                np.maximum(huellkurve, von_mises(spannungen), out=huellkurve)
            g = auslastung(spannungen, werkstoff) * materiell
            spitze = bewerte_spitzen(g, gitter, materiell, nicht_bewerten)
            moden = fuehrende_mode(spannungen, werkstoff.festigkeit)

            geglaettet = glaette_elementwerte(g, gitter, materiell)
            geschuetzt = aufgabe.zonen.fest & materiell

            # Dieselbe Stelle, dieselbe Glaettung -- nur die Moden anders
            # verrechnet. So sind die beiden Zahlen vergleichbar.
            mit_ww = glaette_elementwerte(
                auslastung_mit_wechselwirkung(spannungen, werkstoff) * materiell,
                gitter,
                materiell,
            )
            bewertbar = materiell & ~nicht_bewerten
            befunde.append(
                Stufenbefund(
                    stufe=stufe,
                    lastfall=lastfall.nummer,
                    nachgiebigkeit=nachgiebigkeit,
                    gewicht=float(lastfall.gewicht),
                    gegen_zu=lastfall.gegen_zu,
                    bezeichnung=lastfall.bezeichnung,
                    spitze=spitze,
                    mode=moden_von(werkstoff.festigkeit)[int(moden[spitze.element])],
                    in_geschuetzt=(
                        float(geglaettet[geschuetzt].max()) if np.any(geschuetzt) else 0.0
                    ),
                    mit_wechselwirkung=(
                        float(mit_ww[bewertbar].max()) if np.any(bewertbar) else 0.0
                    ),
                )
            )
    return Festigkeitspruefung(
        befunde=tuple(befunde),
        schwelle=float(schwelle),
        lose_elemente=lose,
        umverteilte_lastknoten=sum(umgelegt),
        von_mises_mpa=None if huellkurve is None else huellkurve * materiell,
        kontaktmengen=kontaktmengen,
        kontakt_zugrest=zugrest,
        stufen=stufen,
    )
