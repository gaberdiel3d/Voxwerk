# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus einer geprueften Aufgabe einen Optimierungslauf machen.

Bis hierher gab es beide Enden: `geometry_in.baue_aufgabe` liefert eine
vollstaendige, geprueefte `Aufgabe`, und `optimize.optimiere` faehrt eine
SIMP-Schleife. Dazwischen fehlte das Stueck, das aus der Aufgabe die
Entwurfskette und die Funktionale baut -- und damit das Materialprofil des
Nutzers ueberhaupt erst in die Rechnung bringt. Das ist der Inhalt von M4.

Konzept, M4: "Materialprofil lesen, C aus dem Profil, sonst unveraendert (die
Konstitutivmatrix ist je Element konstant, weil das Modell ins
Druckkoordinatensystem gedreht ist)."

Der Klammersatz ist der Grund, warum M4 so klein ausfaellt: Weil das Bauteil
schon in `geometry_in` ins Druckkoordinatensystem gedreht wurde, zeigt die
Werkstoffachse 3 ueberall in dieselbe Richtung. Es braucht also **keine**
Drehung je Element und keine zweite Konstitutivmatrix -- dieselbe 6x6-Matrix
gilt fuer jedes Element. Haette man das Bauteil stattdessen im
CAD-Koordinatensystem gelassen, waere an dieser Stelle eine Drehung je
Element noetig geworden, mit allen Folgen fuer Speicher und Ableitungen.

Hier werden drei Dinge zusammengefuehrt, die bisher einzeln dastanden:

* **Das Material.** C kommt aus dem Profil des Nutzers, nicht aus einer
  Annahme im Code.
* **Der Filterradius.** Er folgt aus dem Mindestdurchmesser des Druckers,
  R_xy = d_min / 0,59, wie in M2 nachgemessen.
* **Das Ziel.** Der Volumenanteil folgt aus der Gewichtsreduktion.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from voxwerk.core.frequenz import oberes_ende_Hz
from voxwerk.core.problem import Aufgabe
from voxwerk.design.drehsymmetrie import Drehstufe, auf_alle_abschnitte
from voxwerk.design.stufen import (
    Dichtefilter,
    Entwurfskette,
    Entwurfsstufe,
    HeavisideProjektion,
    Zonenmaske,
    filterradien,
    r_xy_der_aufgabe,
)
from voxwerk.design.symmetrie import Symmetriestufe, spiegelpartner
from voxwerk.fem.loeser import SUCHTOLERANZ, Warmstart
from voxwerk.fem.operator import FEOperator
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.material import steifigkeit
from voxwerk.optimize.frequenz import Frequenzbedingung
from voxwerk.optimize.funktionale import Funktionale
from voxwerk.optimize.grenzverbund import Grenzverbund
from voxwerk.optimize.robust import RobusteFormulierung, Umschaltzustand
from voxwerk.optimize.schleife import Ergebnis, Konstanten, Protokollzeile, optimiere
from voxwerk.optimize.verformung import Verformungsbedingung, lastknoten
from voxwerk.strength.auswertung import (
    lasteinleitungszone,
    lasteinleitungszone_der_aufgabe,
)
from voxwerk.strength.bedingung import Festigkeitsbedingung


@dataclass(frozen=True)
class Laufergebnis:
    """Was ein vollstaendiger Lauf hinterlaesst -- mit Bezug auf die Aufgabe."""

    aufgabe: Aufgabe
    ergebnis: Ergebnis
    kette: Entwurfskette
    funktionale: Funktionale
    r_xy_mm: float
    vorabwarnungen: tuple[str, ...] = ()

    @property
    def dichte(self) -> np.ndarray:
        """Das volle Dichtefeld, feste Elemente mit 1 und leere mit 0."""
        return self.ergebnis.dichte

    @property
    def erreichte_masse_t(self) -> float:
        """Masse des Entwurfsraums nach der Optimierung, ohne geschuetzte Zonen.

        Gerechnet auf dem Voxelmodell. Die Masse des fertigen Netzes weicht
        davon ab; das Konzept verlangt, beides im Bericht auszuweisen.
        """
        anteil = float(self.ergebnis.dichte[self.aufgabe.zonen.aktiv].sum())
        return self.aufgabe.material.masse_t(anteil * self.aufgabe.gitter.elementvolumen_mm3)

    @property
    def gesamtmasse_t(self) -> float:
        """Erreichte Masse des Entwurfsraums plus die der geschuetzten Zonen."""
        return self.erreichte_masse_t + self.aufgabe.geschuetzte_masse_t()

    @property
    def massenabweichung(self) -> float:
        """Relative Abweichung der erreichten Masse von der Zielmasse."""
        ziel = self.aufgabe.zielmasse_t()
        return self.erreichte_masse_t / ziel - 1.0

    @property
    def bezug(self) -> float | None:
        """Der Bezugswert der Normierung -- fuer eine Fortsetzung."""
        return self.ergebnis.bezug

    @property
    def optimiererzustand(self) -> dict[str, np.ndarray]:
        """Der Zustand des Optimierers -- fuer eine bitgenaue Fortsetzung."""
        return self.ergebnis.optimiererzustand

    @property
    def warnungen(self) -> tuple[str, ...]:
        """Warnungen der Aufgabe und des Laufs zusammen."""
        return tuple(self.aufgabe.warnungen) + self.vorabwarnungen + tuple(self.ergebnis.warnungen)


def baue_entwurfskette(aufgabe: Aufgabe, beta_start: float | None = None) -> Entwurfskette:
    """Die Entwurfskette zu einer Aufgabe.

    Konzept, "Dichtekette": "Dichtefilter, Heaviside-Projektion, Ueberhang-
    und Brueckenfilter (ab M5; er kennt feste Elemente bereits als stuetzend
    und leere als Luecke), Setzen der festen und der leeren Elemente,
    SIMP-Interpolation."

    Der Filterradius folgt aus dem Mindestdurchmesser des Druckers. In M2
    wurde nachgemessen, dass R_xy = d_min / 0,59 den Mindestdurchmesser
    einhaelt, und zwar mit Faktor 2,5 Sicherheitsabstand; der Wert des
    Konzepts bleibt deshalb stehen.

    **Der Ueberhangfilter steht vor der Zonenmaske, nicht danach.** Langelaar
    verlangt, dass der AM-Filter die letzte Stufe ist, "otherwise subsequent
    filtering operations could result in unprintable geometries". Das Setzen
    der Zonen danach ist trotzdem zulaessig, weil der Filter sie waehrend des
    Schichtdurchlaufs schon beruecksichtigt -- es aendert nichts mehr, und
    genau das sichert ein Test zu.

    **Die Elemente an den Lastknoten sind vom Ueberhangfilter ausgenommen**
    (Schutz der Lasteinleitung, `lastschutz_der_aufgabe`).
    """
    r_xy, r_z = filterradien(aufgabe.drucker, aufgabe.gitter.h_mm)
    anfang = Konstanten().beta_start if beta_start is None else beta_start
    # Die Symmetrie steht ganz vorn: Sie mittelt die Variablen selbst (linear, volumentreu), alles
    # danach sieht einen symmetrischen Entwurf. Das Volumen bleibt "vorletzte Stufe".
    symmetrie: tuple[Entwurfsstufe, ...] = tuple(
        Symmetriestufe(aufgabe.gitter, aufgabe.zonen, e.achse, e.lage_mm) for e in aufgabe.symmetrie
    )
    if aufgabe.drehsymmetrie is not None:
        symmetrie = (Drehstufe(aufgabe.gitter, aufgabe.zonen, aufgabe.drehsymmetrie),)
    # **Der Dichtefilter gehört in jeden Modus.** Im isotropen Modus (kein Druckverfahren) hat er
    # keine Einstellung und keine Anzeige: Er ist dort reine Numerik gegen Schachbrettmuster und
    # Gitterabhängigkeit, keine Fertigungsregel (Nutzer, 22.11.2026, nach der Messung).
    vorn = (
        *symmetrie,
        Dichtefilter(aufgabe.gitter, aufgabe.zonen, r_xy_mm=r_xy, r_z_mm=r_z),
        HeavisideProjektion(beta=anfang),
    )
    if not aufgabe.drucker.ueberhang_erzwungen or aufgabe.drucker.ueberhangwinkel_grad >= 90:
        return Entwurfskette(*vorn, Zonenmaske(aufgabe.zonen))
    return Entwurfskette(
        *vorn,
        Ueberhangfilter(
            aufgabe.gitter,
            aufgabe.zonen,
            winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
            lastschutz=lastschutz_der_aufgabe(aufgabe),
        ),
        Zonenmaske(aufgabe.zonen),
    )


def lastschutz_der_aufgabe(aufgabe: Aufgabe) -> np.ndarray:
    """Die aktiven Elemente an mindestens einem Lastknoten irgendeines Lastfalls.

    Lastknoten ist jeder Knoten mit einer Kraftkomponente ungleich null. Die
    Elemente an diesen Knoten nimmt der Ueberhangfilter aus (siehe
    `Ueberhangfilter._pruefe_lastschutz`): Am Beispielbauteil trennte er sonst
    bei h = 1,5 und 1,75 mm die Lasteinleitung vom tragenden Material.

    Welche Elemente an den Knoten haengen, rechnet `lasteinleitungszone` mit
    null Lagen -- dieselbe Herleitung wie fuer die Festigkeit, nur ohne Lager
    und ohne Nachbarlagen. Feste und leere Elemente zaehlen nicht: Sie sind
    keine Entwurfsvariablen und werden nicht gefiltert.

    Returns:
        Aufsteigende Elementnummern, int64; leer, wenn kein Lastfall eine Kraft traegt.
    """
    mengen = [fall.angriffsknoten for fall in aufgabe.lastfaelle]
    mengen = [m for m in mengen if m.size]
    if not mengen:
        return np.zeros(0, dtype=np.int64)
    an_lastknoten = lasteinleitungszone(aufgabe.gitter, mengen, lagen=0) & aufgabe.zonen.aktiv
    # Bei Symmetrie gilt der Schutz auch fuer die Spiegelbilder: Sonst waere die Ausnahme vom
    # Ueberhangfilter einseitig und der gefilterte Entwurf nicht mehr symmetrisch.
    for ebene in aufgabe.symmetrie:
        partner, _ = spiegelpartner(aufgabe.gitter, aufgabe.zonen, ebene.achse, ebene.lage_mm)
        an_lastknoten = an_lastknoten | an_lastknoten[partner]
    if aufgabe.drehsymmetrie is not None:
        an_lastknoten = auf_alle_abschnitte(
            aufgabe.gitter, aufgabe.zonen, aufgabe.drehsymmetrie, an_lastknoten
        )
    return np.flatnonzero(an_lastknoten).astype(np.int64)


def baue_festigkeitsbedingungen(aufgabe: Aufgabe) -> list[Festigkeitsbedingung]:
    """Eine Bedingung je Lastfall, mit der Lasteinleitungszone der Aufgabe.

    Je Lastfall eine eigene, weil jede ihre adaptive Normierung ueber die
    Iterationen traegt -- eine gemeinsame waere die Normierung des
    schlimmsten Lastfalls fuer alle.
    """
    ausgenommen = lasteinleitungszone_der_aufgabe(aufgabe)
    return [
        Festigkeitsbedingung(zonen=aufgabe.zonen, ausgenommen=ausgenommen, profil=aufgabe.material)
        for _ in aufgabe.lastfaelle
    ]


def baue_verformungsbedingungen(
    aufgabe: Aufgabe,
) -> list[Verformungsbedingung | Grenzverbund] | None:
    """Je Lastfall eine Bedingung für Verschiebung und Verdrehung, oder None ohne Grenze."""
    if aufgabe.kraftgrenzen:
        return [
            Grenzverbund(
                fall.nummer, aufgabe.kraftgrenzen, aufgabe.ziel.verformung_mm, aufgabe.ziel.strenge
            )
            for fall in aufgabe.lastfaelle
        ]
    grenze = aufgabe.ziel.verformung_rechenwert_mm
    if grenze is None:
        return None
    knoten = lastknoten(aufgabe.lastfaelle)
    return [Verformungsbedingung(knoten, grenze) for _ in aufgabe.lastfaelle]


def baue_frequenzbedingung(aufgabe: Aufgabe) -> Frequenzbedingung | None:
    """Die niedrigste Frequenz über das obere Ende aller Bereiche; None ohne Bereich.

    Auch bei mehreren Bereichen das oberste Ende: Eine Schwingung zwischen zwei Bereiche zu setzen
    hieße, das Bauteil dort gezielt weicher zu machen, gegen das Ziel der Optimierung.
    """
    ende = oberes_ende_Hz(aufgabe.frequenzbereiche)
    if ende is None:
        return None
    return Frequenzbedingung(
        ende,
        aufgabe.material.dichte_t_mm3,
        aufgabe.gitter.elementvolumen_mm3,
        aufgabe.punktmassen,
    )


def _ohne_winkelgrenze(rho: np.ndarray) -> tuple[float, np.ndarray]:
    """Am Grenzfall 90° lässt das Winkelkriterium jede Unterseite zu."""
    return 0.0, np.zeros_like(rho)


def baue_funktionale(
    aufgabe: Aufgabe,
    kette: Entwurfskette | None = None,
    verfahren: str = "automatisch",
    e_min: float = 1e-9,
    mit_festigkeit: bool = False,
    suche_grob: bool = False,
    warmstart: bool = False,
    warmstartvektoren: Warmstart | None = None,
    hierarchie_halten: bool = False,
    feinoperator: str = "automatisch",
) -> Funktionale:
    """Entwurfskette und FE-Modell zu den Groessen der Optimierung verbinden.

    **Hier kommt das Materialprofil des Nutzers in die Rechnung.** Die
    Konstitutivmatrix entsteht aus seinen Kennwerten und gilt unveraendert
    fuer jedes Element -- das Bauteil ist bereits ins Druckkoordinatensystem
    gedreht.
    """
    c = steifigkeit(aufgabe.material.steifigkeit)
    # **Leere Zonen liegen nicht im FE-System** (Testliste S4): Sie tragen nichts, kosten aber
    # Nichtnullen, Zusammenbau und Galerkin (Kopfhalter: 63 % des Gitters).
    operator = FEOperator(
        aufgabe.gitter,
        c,
        aufgabe.gesperrte_dofs,
        federn=aufgabe.federn,
        aktiv=~aufgabe.zonen.leer,
        schraeg=aufgabe.schraeg,
        kontakt=aufgabe.bolzenkontakt,
    )
    stuetzbewertung = None
    if aufgabe.drucker.stuetzmodus_wirksam == "minimieren":
        if aufgabe.drucker.ueberhangwinkel_grad >= 90:
            stuetzbewertung = _ohne_winkelgrenze
        else:
            stuetzbewertung = Ueberhangfilter(
                aufgabe.gitter,
                aufgabe.zonen,
                winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
            ).stuetzbedarf
    # **Ohne Stützen: auch die geschützten Zonen brauchen eine Stütze von unten** (27.11.2026).
    # Der Überhangfilter setzt sie als gedruckt und stützend; ob sie selbst getragen werden,
    # fragte niemand (Fontblock: 2.702 von 2.730 Elementen einer Kraftzone schwebten).
    zonenstuetze = None
    if aufgabe.drucker.ueberhang_erzwungen and aufgabe.drucker.ueberhangwinkel_grad < 90:
        zonenfilter = Ueberhangfilter(
            aufgabe.gitter, aufgabe.zonen, winkel_grad=aufgabe.drucker.ueberhangwinkel_grad
        )
        if zonenfilter.zonenstuetze_noetig:
            zonenstuetze = zonenfilter.zonenstuetze
    return Funktionale(
        aufgabe.zonen,
        kette if kette is not None else baue_entwurfskette(aufgabe),
        operator,
        list(aufgabe.lastfaelle),
        e_min=e_min,
        verfahren=verfahren,
        # **Mit `mit_festigkeit` bekommt MMA die Bedingung wirklich.** Hier
        # stand bis zum 24.10.2026 noch "vorerst abgeschaltet" -- aus dem
        # Zwischenstand von M6, als die Bedingung gerechnet, aber nicht
        # uebergeben wurde. Der Satz stand direkt ueber der Zeile, die das
        # Gegenteil tut, und hat einen Leser in die Irre gefuehrt.
        bedingungen=baue_festigkeitsbedingungen(aufgabe) if mit_festigkeit else None,
        # **Grob suchen ist nicht die Voreinstellung dieser Funktion.** Wer
        # sie unmittelbar aufruft, prueft meist etwas -- und ein
        # Differenzenquotient braucht die scharfe Loesung. Die Schleife in
        # `fuehre_lauf_aus` schaltet es ein; siehe `SUCHTOLERANZ`.
        toleranz=SUCHTOLERANZ if suche_grob else None,
        # Ebenfalls nicht die Voreinstellung dieser Funktion, und aus
        # demselben Grund wie `suche_grob`: Wer sie unmittelbar aufruft,
        # prueft meist etwas und will keine Vorgeschichte im Loeser.
        warmstart=(warmstartvektoren or Warmstart()) if warmstart else None,
        # Ebenfalls nicht die Voreinstellung dieser Funktion: Wer sie
        # unmittelbar aufruft, will meist eine einzelne, frische Rechnung.
        hierarchie_halten=hierarchie_halten,
        feinoperator=feinoperator,
        stuetzbewertung=stuetzbewertung,
        zonenstuetze=zonenstuetze,
        verformungen=baue_verformungsbedingungen(aufgabe),
        frequenz=baue_frequenzbedingung(aufgabe),
    )


def lastknoten_ohne_tragendes_material(
    aufgabe: Aufgabe,
    kette: Entwurfskette,
    schwelle: float = 0.1,
) -> dict[int, list[int]]:
    """Lastknoten, die im vollen Entwurfsraum nur noch an weichen Elementen hängen.

    Die Kette wird mit x = 1 ausgewertet, also ohne FE-Lösung. Für jeden Lastknoten
    zählt die größte Dichte der angrenzenden Elemente; leere Nachbarn allein sind
    kein Fehler. Die Schwelle 0,1 trennt den gemessenen Filterrest 0,004975 deutlich
    vom vollen Material (Dichte 1).

    Seit dem Schutz der Lasteinleitung (`lastschutz_der_aufgabe`) ist das eine
    Sicherung: Mit der Kette aus `baue_entwurfskette` bleibt ein Treffer nur, wenn
    ein Lastknoten an keinem aktiven oder festen Element haengt.
    """
    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Dichteschwelle muss in (0, 1) liegen, angegeben ist {schwelle}.")
    gitter = aufgabe.gitter
    dichte = np.asarray(kette.forward(np.ones(aufgabe.zonen.n_aktiv)), dtype=np.float64)
    if dichte.shape != (gitter.nel,):
        raise ValueError(f"Die Kette liefert {dichte.shape}, erwartet wird ({gitter.nel},).")

    maxima = np.zeros(gitter.nknoten, dtype=np.float64)
    np.maximum.at(maxima, gitter.elementknoten().ravel(), np.repeat(dichte, 8))
    ergebnis: dict[int, list[int]] = {}
    for fall in aufgabe.lastfaelle:
        knoten = fall.angriffsknoten
        betroffen = knoten[maxima[knoten] < schwelle]
        if betroffen.size:
            ergebnis[fall.nummer] = [int(knoten) for knoten in betroffen]
    return ergebnis


def fuehre_lauf_aus(
    aufgabe: Aufgabe,
    optimierer: str = "mma",
    konstanten: Konstanten | None = None,
    verfahren: str = "automatisch",
    start: np.ndarray | None = None,
    erste_iteration: int = 0,
    bezug: float | None = None,
    optimiererzustand: dict[str, np.ndarray] | None = None,
    normierungen: np.ndarray | None = None,
    protokoll_datei: Path | str | None = None,
    checkpoint_datei: Path | str | None = None,
    checkpoint_alle: int = 10,
    kennung: dict[str, str] | None = None,
    rueckmeldung: Callable | None = None,
    mit_festigkeit: bool = False,
    suche_grob: bool = True,
    warmstart: bool = True,
    warmstartvektoren: Warmstart | None = None,
    hierarchie_halten: bool = False,
    rueckfaelle_bisher: tuple[int, int] | None = None,
    mindestgroesse_robust: bool = False,
    umschaltung: Umschaltzustand | None = None,
    abschluss_verlauf: Sequence[Protokollzeile] | None = None,
) -> Laufergebnis:
    """Faehrt den ganzen Lauf: Aufgabe hinein, Dichtefeld heraus.

    Der Zielvolumenanteil folgt aus der Gewichtsreduktion des Nutzers; er
    wird hier **nicht** noch einmal frei gesetzt. Das Konzept verlangt, dass
    das Ziel des Nutzers nicht still geaendert wird.

    Args:
        mit_festigkeit: Ob MMA je Lastfall eine Festigkeitsbedingung
            bekommt. Voreinstellung `False`, weil dieser Aufruf ein
            **einzelner** Lauf ist und die Bedingung einen Rahmen braucht:
            Ist sie beim gewaehlten Zielvolumen unerfuellbar, liefert sie
            einen unbrauchbaren Entwurf (gemessen Nachweisindex 14,655 gegen
            1,224 ohne Bedingung). Wer die Bedingung will, geht ueber
            `optimize/ablauf.py` -- dort wird ein solcher Lauf erkannt und
            verworfen -- und ueber `optimize/nachrechnung.py` fuer den
            Vorschlag. Siehe `befunde.md`, "Nachtrag: dieselbe Messung auf
            einer bemassten Aufgabe".
        normierungen: Je Festigkeitsbedingung ihr `c_k` beim Fortsetzen; ohne
            Angabe beginnt jede bei 1 und der Lauf ist nicht bitgenau.
        suche_grob: Ob die Zustandsgleichung mit `SUCHTOLERANZ` statt
            `STANDARD_TOLERANZ` geloest wird. Voreinstellung `True`: Das ist
            der Lauf, nicht die Pruefung. Gemessen 1,62-mal schneller bei
            einem um 0,02 Prozent abweichenden Entwurf; die Zahlen stehen
            bei `SUCHTOLERANZ`. Zum Nachrechnen eines Laufs auf acht Stellen
            `False` setzen.
        warmstart: Ob der Loeser mit der vorigen Loesung beginnt.
            **Getrennt von `suche_grob`**, weil beides getrennt wirkt: Die
            Toleranz bestimmt, wie genau geloest wird, der Startvektor nur,
            von wo aus. Wer den Weg von vor dem 25.10.2026 will, setzt
            beide auf `False`.
        hierarchie_halten: Ob die AMG-Hierarchie ueber mehrere
            Entwurfsschritte gehalten wird. Voreinstellung `False`: Der
            volle 150-Iterationen-Lauf bei 1 mm wurde damit 34,56 % langsamer,
            und das unabhaengig nachgewiesene Endmodell wies eine deutlich
            andere Auslastung auf. Kurze und kleine Vergleiche waren schneller;
            deshalb bleibt die Option ausdruecklich aktivierbar. Geloest wird
            immer gegen die aktuelle Matrix und mit Residuumpruefung.
            **Nur zusammen mit `verfahren="amg"`**: Oberhalb der Loesergrenze
            ist seit dem 03.11.2026 das Mehrgitter der Standard, und das
            Halten zusammen mit dem Mehrgitter ergibt einen Fehler.
        verfahren: Loeserwahl, siehe `waehle_loeser`. "automatisch" heisst
            direkt unterhalb von `GRENZE_DIREKT_NDOF`, darueber Mehrgitter.
        warmstartvektoren: Die Startvektoren aus einem Checkpoint. Ohne sie
            beginnt eine Fortsetzung kalt und folgt dem durchgehenden Lauf
            **nicht** bitgenau -- der Pfad haengt mit dem Warmstart an der
            Vorgeschichte der Verschiebungsfelder, nicht nur an `x`.
        rueckfaelle_bisher: Die Summe der Loeser-Rueckfaelle aus einem
            Checkpoint, nur fuer das Verlaufsprotokoll (siehe `optimiere`).
        mindestgroesse_robust: Ob der Lauf auf die reduziert robuste
            Formulierung b1n umschalten kann (Konzept, "Mindestgroesse";
            `optimize/robust.py`). **Das Produkt schaltet sie ein**
            (`projekt.rechne_projekt`).
            Voreinstellung dieser Funktion ist `False`, also der Lauf wie vor
            ihrem Einbau: Die kleinen, filterueberlasteten Pruefaufgaben der
            Tests erodieren bei der Umschaltung fast leer (gemessen c am
            erodierten Entwurf 6,9e6 an einem 14 x 10 x 4-Kragarm), und ihre
            Zusagen (Zielvolumen nach 60 Iterationen) gelten fuer die Kette
            ohne b1n. OC kann b1n nicht.
        umschaltung: Der Zustand der Umschaltung aus einem Checkpoint oder
            einem vorigen Lauf. Ohne Angabe beginnt sie frisch; bei einer
            Fortsetzung ab Iteration > 0 fehlt dann der Grauanteil der
            letzten Iteration, und die erste Iteration kann nicht umschalten.
        abschluss_verlauf: Nur abschließen, keine Iteration (Neu fertigstellen); siehe
            `schleife.optimiere`.

        Die uebrigen Argumente stehen bei den Funktionen, an die sie
        durchgereicht werden.
    """
    k = konstanten if konstanten is not None else Konstanten()
    kette = baue_entwurfskette(aufgabe, beta_start=k.beta(erste_iteration))
    funktionale = baue_funktionale(
        aufgabe,
        kette,
        verfahren=verfahren,
        mit_festigkeit=mit_festigkeit,
        suche_grob=suche_grob,
        warmstart=warmstart,
        warmstartvektoren=warmstartvektoren,
        hierarchie_halten=hierarchie_halten,
    )
    robust = None
    if mindestgroesse_robust:
        robust = RobusteFormulierung(
            funktionale, aufgabe.ziel.verbleibender_anteil, k, zustand=umschaltung
        )
    elif umschaltung is not None and umschaltung.umgeschaltet:
        raise ValueError(
            f"Der Lauf war ab Iteration {umschaltung.iteration} auf die reduziert robuste "
            "Formulierung (b1n) umgeschaltet; ohne sie fortzusetzen hieße, still "
            "zurückzuschalten."
        )
    betroffen = lastknoten_ohne_tragendes_material(aufgabe, kette)
    vorabwarnungen = tuple(
        f"Im Volldesign hängen {len(knoten)} Lastknoten in Lastfall {nummer} trotz Schutz "
        "der Lasteinleitung nur an Elementen mit Dichte < 0,1. Dort ist die Last von "
        "tragendem Material getrennt; die Aufgabe kann entarten. Lastflächen und Zonen "
        "prüfen oder eine andere Voxelkante wählen."
        for nummer, knoten in betroffen.items()
    )
    ergebnis = optimiere(
        funktionale,
        ziel_volumenanteil=aufgabe.ziel.verbleibender_anteil,
        optimierer=optimierer,
        konstanten=k,
        start=start,
        erste_iteration=erste_iteration,
        bezug=bezug,
        optimiererzustand=optimiererzustand,
        normierungen=normierungen,
        protokoll_datei=protokoll_datei,
        checkpoint_datei=checkpoint_datei,
        checkpoint_alle=checkpoint_alle,
        kennung=kennung,
        rueckmeldung=rueckmeldung,
        rueckfaelle_bisher=rueckfaelle_bisher,
        umschaltung=robust,
        abschluss_verlauf=abschluss_verlauf,
    )
    return Laufergebnis(
        aufgabe=aufgabe,
        ergebnis=ergebnis,
        kette=kette,
        funktionale=funktionale,
        r_xy_mm=r_xy_der_aufgabe(aufgabe.drucker, aufgabe.gitter.h_mm),
        vorabwarnungen=vorabwarnungen,
    )
