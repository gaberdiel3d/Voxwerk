# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Optimierungsschleife samt Fortsetzung, Abbruch, Protokoll und Checkpoint.

Konzept, M2, Schritt 8: "MMA aus pyMOTO (Normierung und Bewegungsgrenze nach
Abschnitt 'Optimierer'); OC-Update mit Bisektion auf V (Bewegungsgrenze 0,2,
Daempfung 0,5) als Vergleich; Fortsetzung von beta; Abbruch; Protokoll;
Checkpoint."
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from voxwerk.core.frequenz import oberes_ende_Hz
from voxwerk.design.stufen import HeavisideProjektion
from voxwerk.fem.loeser import Loesungsbericht, Warmstart
from voxwerk.manufacturing.ueberhang import ZONENSTUETZE_TOLERANZ
from voxwerk.optimize.funktionale import Funktionale, Iterationswerte
from voxwerk.optimize.optimierer import (
    BEWEGUNGSGRENZE,
    OC_DAEMPFUNG,
    X_MAX,
    X_MIN,
    MmaOptimierer,
    OcOptimierer,
    Optimierer,
)
from voxwerk.optimize.robust import (
    PHASE_ROBUST,
    PHASE_VOR,
    RobusteFormulierung,
    RobusterAbschluss,
    Umschaltzustand,
)


@dataclass(frozen=True)
class Konstanten:
    """Die internen Konstanten der Schleife.

    Konzept, "Rechengenauigkeit": "Die Voxelgroesse ist die einzige
    Genauigkeitsangabe ... Iterationsgrenze, Abbruchtoleranz, Stufen der
    beta-Fortsetzung und Loeser-Toleranz sind interne Konstanten und stehen im
    Bericht. Startwerte [A], M2 stimmt sie ab: hoechstens 150 Iterationen,
    beta bis 8, Abbruchtoleranz 1e-3 fuer die Aenderung der
    Entwurfsvariablen."

    **`beta_ende` steht auf 16, nicht auf 8.** Das Konzept nennt 8 als
    Startwert mit Belegstufe [A] und traegt M2 auf, ihn abzustimmen -- fuer den
    Filterradius und die Grauanteilsschwelle ist das dort geschehen, fuer beta
    nicht. Nachgeholt mit `spikes/beta_ende.py` und `spikes/beta_fahrplan.py`:

    Unser `grauanteil` ist der Mittelwert von 4 rho (1 - rho) und damit genau
    das Mass, das Langelaar (2017) unter jedem Entwurf angibt. Mit beta = 8
    lagen wir bei 9,8 bis 12,9 Prozent -- dort, wo er **ohne**
    Heaviside-Projektion landet, waehrend er mit ihr 1,1 bis 3,3 erreicht. Mit
    beta = 16 sind es 2,8 bis 4,5 Prozent, und die Nachgiebigkeit sinkt dabei
    **mit**, an zwei Aufgaben um dieselben 4,4 bis 5,0 Prozent. Schaerfer ist
    hier also nicht teurer, sondern besser: Graues Material kostet mit p = 3
    volles Gewicht und traegt wenig.

    Beide Vorbehalte sind gemessen und ausgeraeumt. Konvergenz: neun Laeufe
    ohne eine Warnung, Restschwankung der Nachgiebigkeit zwischen 0,003 und
    0,056 Prozent. Mindestdurchmesser: unveraendert, weil die Projektion mit
    eta = 0,5 den Wert 0,5 auf 0,5 abbildet und die Binarisierungsschwelle
    damit gar nicht verschieben kann -- das taete nur ein veraendertes eta.

    Die Stufenweite der Fortsetzung steht nicht im Konzept und ist hier
    festgelegt: p steigt alle 10 Iterationen um 0,5 und ist nach 40
    Iterationen bei 3; beta verdoppelt sich alle 25 Iterationen und ist nach
    100 bei 16. Danach bleiben 50 der 150 Iterationen, um mit den Endwerten
    auszukonvergieren. **Das genuegt**: Mit 200 Iterationen statt 150 aendert
    sich die Nachgiebigkeit um 0,047 Prozent.

    Die Fortsetzung zu beschleunigen, um mehr Einschwingzeit zu gewinnen, waere
    ein Fehler gewesen. Alle 15 Iterationen zu verdoppeln sah auf der kleinen
    Aufgabe am besten aus, war auf der groesseren aber in jeder Hinsicht
    schlechter -- 4,4 Prozent weichere Nachgiebigkeit, mehr Graubereich, und
    der kleinste tragende Durchmesser fiel von 4,75 auf 3,66 mm. Das Konzept
    warnt unter "typische Fehler" genau davor.

    **Vom 29.10. bis 25.11.2026 endete jeder Lauf an der festen Iterationsgrenze.** Seit dem
    25.11.2026 gibt es wieder einen Abbruch bei Konvergenz (`konvergenz_abbruch`, im Produkt an).
    Der fruehere Text dazu:
    Der automatische Konvergenzabbruch ueber Aenderung und Grauanteil ist auf
    Entscheidung des Nutzers entfernt. Ein manuell verworfener Lauf wird nach
    einer Aenderung ohnehin neu gerechnet. Die feste Grenze macht Laufzeit und
    Methodenvergleiche vorhersagbar; sie behauptet nicht, dass jeder Entwurf
    damit auskonvergiert ist. Dafuer bleibt die Warnung in `pruefe_konvergenz`.

    `aenderung_rms` und `grauanteil` bleiben im Protokoll. Sie sind Diagnose-
    groessen, aber keine Stoppbedingung mehr.
    """

    max_iterationen: int = 150

    bewegungsgrenze: float = BEWEGUNGSGRENZE
    oc_daempfung: float = OC_DAEMPFUNG
    x_min: float = X_MIN
    x_max: float = X_MAX

    strafexponent_start: float = 1.0
    strafexponent_ende: float = 3.0
    strafexponent_schritt: float = 0.5
    strafexponent_alle: int = 10

    beta_start: float = 1.0
    beta_ende: float = 16.0
    beta_faktor: float = 2.0
    beta_alle: int = 25

    # **Reduziert robuste Formulierung b1n** (Konzept, "Mindestgroesse";
    # Entscheidungen des Nutzers vom 03., 04. und 07.11.2026). Die Schleife
    # schaltet um, sobald p und beta diese Stufe erreicht haben und der
    # Grauanteil der vorigen Iteration (wie in `verlauf.jsonl`) hoechstens
    # `umschalt_grauanteil` betraegt [A]: gestuetzt auf einen Messpunkt am
    # Beispielbauteil bei 1 mm (Umschaltung bei Iteration 50, Grauanteil
    # 0,283). Danach c und Versagensindex am erodierten Entwurf
    # (`eta_erodiert`), Volumen am dilatierten ohne Ueberhangfilter
    # (`eta_dilatiert`) gegen V*_dil nach Fernandez u. a. 2020, Gl. 13, alle
    # `schranke_alle` Iterationen nachgefuehrt. Herleitung und Ablauf in
    # `optimize/robust.py`.
    # `umschalt_zusammenhang` (17.11.2026): Umgeschaltet wird erst, wenn im erodierten Entwurf
    # jedes belastete Material ueber Flaechennachbarn mit Dichte ueber dieser Schwelle (der
    # Binarisierungsschwelle) an ein Lager anschliesst -- sonst ist das System nicht loesbar.
    umschalt_strafexponent: float = 3.0
    umschalt_beta: float = 4.0
    umschalt_grauanteil: float = 0.30
    umschalt_zusammenhang: float = 0.5
    # `umschalt_lose_anteil` (25.11.2026): Hoechstanteil der belasteten Knoten, die im erodierten
    # Entwurf an keinem Material haengen duerfen. Gemessen am Wandwinkel2: 22 von 4.040 (0,54 %) an
    # einer Kante der Kraftflaeche blockierten b1n in allen 100 Pruefungen, das System war loesbar.
    # Ihre Last wird auf die uebrigen verteilt. Der Kopfhalter-Fall (595 Knoten) bleibt darueber.
    umschalt_lose_anteil: float = 0.02
    eta_erodiert: float = 0.75
    eta_dilatiert: float = 0.25
    # `b1n_gedruckt_erodieren` (Nutzer, 28.11.2026): Die erodierte Kette prueft das **gedruckte**
    # Teil -- mittlerer Entwurf durch den Ueberhangfilter, dann noch einmal Dichtefilter und
    # erodierende Projektion. Vorher lief der erodierte Entwurf selbst durch den Filter; am
    # Fontblock riss dabei der ganze Lastweg (Kaskade ueber die Schichten, alle 2.095 Lastknoten
    # lose), und b1n schaltete nie ein (`spikes/b1n_lastweg_untersuchen.py`). `False`: die alte
    # Reihenfolge, nur zum Vergleich.
    b1n_gedruckt_erodieren: bool = True
    # **Jede Iteration** (29.11.2026, Freigabe des Nutzers; vorher alle 10): Gesetzt kurz nach dem
    # beta-Sprung lag das gedruckte Volumen bei 0,17 statt 0,20, V*_dil damit rund 1,5-fach zu
    # hoch; zehn Iterationen lang wuchs das gedruckte Volumen auf 0,31, dann folgte ein harter
    # Rueckschnitt (Fontblock 0,65 mm: c bis 5.725 N*mm, gedrucktes Teil am Ende 122,6 N*mm).
    # Jede Iteration nachgefuehrt: Volumen ab Iteration 57 bei 0,199 bis 0,201, c 62,8 N*mm.
    schranke_alle: int = 1
    stuetzgewicht: float = 1.0

    # **Abbruch bei Konvergenz** (wieder eingefuehrt am 25.11.2026, Freigabe des Nutzers). Am
    # Wandwinkel2 (1,2 mm) ergaben 110 statt 150 Iterationen Nachgiebigkeit +0,2 %, Auslastung
    # 0,157 gegen 0,156, dasselbe Urteil, 25,2 statt 33,5 min. Kriterium nach Abaqus (Ziel-
    # aenderung unter 0,1 % und mittlere Dichteaenderung unter 0,005), hier ueber
    # `konvergenz_fenster` Iterationen, erst nach der Fortsetzung, Masse eingehalten, gleiche
    # Phase. Voreinstellung aus, damit die Pruefaufgaben der Tests ihre feste Laenge behalten;
    # `projekt.rechne_projekt` schaltet ihn ein. 150 bleibt Obergrenze.
    konvergenz_abbruch: bool = False
    konvergenz_fenster: int = 3
    konvergenz_aenderung_rms: float = 0.005
    konvergenz_zielaenderung: float = 0.001

    # **Adaptive beta-Fortsetzung nach der Umschaltung** (Stufe 3 der Beschleunigung, 10.12.2026,
    # Freigabe des Nutzers). Nach der Umschaltung auf b1n springt beta zur naechsten Stufe des
    # Plans, sobald die laufende Stufe steht: mindestens `beta_adaptiv_mindestens` Iterationen in
    # ihr und ueber `beta_adaptiv_fenster` b1n-Iterationen RMS-Aenderung hoechstens
    # `beta_adaptiv_rms` und relative Zielaenderung je Schritt hoechstens
    # `beta_adaptiv_zielaenderung` (`stufe_steht`). Der Plan selbst bleibt; er laeuft um
    # `Umschaltzustand.beta_vorlauf` Iterationen voraus. Vor der Umschaltung aendert sich nichts,
    # damit die Umschaltung dieselbe bleibt. Gewonnen wird ueber den Konvergenzabbruch. Schwellen
    # nach dem Vorschlag der Teamanalyse [A]; verworfen ist dagegen der **feste** schnellere Plan
    # (siehe oben, alle 15 Iterationen). Voreinstellung aus wie `konvergenz_abbruch`;
    # `projekt.rechne_projekt` schaltet sie ein.
    beta_adaptiv: bool = False
    beta_adaptiv_mindestens: int = 8
    beta_adaptiv_fenster: int = 3
    beta_adaptiv_rms: float = 0.01
    beta_adaptiv_zielaenderung: float = 0.002

    def __post_init__(self) -> None:
        if self.beta_adaptiv_mindestens < 1 or self.beta_adaptiv_fenster < 2:
            raise ValueError(
                "Die adaptive beta-Fortsetzung braucht mindestens eine Iteration je Stufe und ein "
                f"Fenster von mindestens zwei, angegeben sind {self.beta_adaptiv_mindestens} und "
                f"{self.beta_adaptiv_fenster}."
            )
        if not self.beta_adaptiv_rms > 0.0 or not self.beta_adaptiv_zielaenderung > 0.0:
            raise ValueError(
                "Die Schwellen der adaptiven beta-Fortsetzung müssen positiv sein, angegeben sind "
                f"{self.beta_adaptiv_rms} und {self.beta_adaptiv_zielaenderung}."
            )
        if self.konvergenz_fenster < 2:
            raise ValueError(
                "Das Konvergenzfenster braucht mindestens zwei Iterationen, angegeben sind "
                f"{self.konvergenz_fenster}."
            )
        if not self.konvergenz_aenderung_rms > 0.0 or not self.konvergenz_zielaenderung > 0.0:
            raise ValueError(
                "Die Konvergenzschwellen müssen positiv sein, angegeben sind "
                f"{self.konvergenz_aenderung_rms} und {self.konvergenz_zielaenderung}."
            )
        if not math.isfinite(self.stuetzgewicht) or self.stuetzgewicht < 0:
            raise ValueError("Das Gewicht des Stützbedarfs muss endlich und nichtnegativ sein.")
        if self.max_iterationen < 1:
            raise ValueError(
                f"Es braucht mindestens eine Iteration, angegeben sind {self.max_iterationen}."
            )
        if not 0.0 < self.strafexponent_start <= self.strafexponent_ende:
            raise ValueError(
                f"Der Strafexponent muss von klein nach groß laufen, angegeben sind "
                f"{self.strafexponent_start} bis {self.strafexponent_ende}."
            )
        if self.strafexponent_schritt <= 0.0 or self.strafexponent_alle < 1:
            raise ValueError("Die Stufen des Strafexponenten müssen positiv sein.")
        if not 0.0 < self.beta_start <= self.beta_ende:
            raise ValueError(
                f"beta muss von klein nach groß laufen, angegeben sind {self.beta_start} "
                f"bis {self.beta_ende}."
            )
        if self.beta_faktor <= 1.0 or self.beta_alle < 1:
            raise ValueError("Die Stufen von beta müssen größer als eins sein.")
        if not 0.0 < self.umschalt_grauanteil <= 1.0:
            raise ValueError(
                "Die Grauanteilsschwelle der Umschaltung muss in (0, 1] liegen, angegeben ist "
                f"{self.umschalt_grauanteil}."
            )
        if not 0.0 < self.umschalt_zusammenhang < 1.0:
            raise ValueError(
                "Die Dichteschwelle des Zusammenhangs vor der Umschaltung muss in (0, 1) liegen, "
                f"angegeben ist {self.umschalt_zusammenhang}."
            )
        if not 0.0 <= self.umschalt_lose_anteil < 1.0:
            raise ValueError(
                "Der erlaubte Anteil loser Lastknoten vor der Umschaltung muss in [0, 1) liegen, "
                f"angegeben ist {self.umschalt_lose_anteil}."
            )
        if not self.umschalt_strafexponent > 0.0 or not self.umschalt_beta > 0.0:
            raise ValueError(
                "Strafexponent und beta der Umschaltung müssen positiv sein, angegeben sind "
                f"{self.umschalt_strafexponent} und {self.umschalt_beta}."
            )
        if not 0.0 < self.eta_dilatiert < 0.5 < self.eta_erodiert < 1.0:
            raise ValueError(
                "Für die robuste Formulierung muss 0 < eta_dilatiert < 0,5 < eta_erodiert < 1 "
                f"gelten, angegeben sind {self.eta_dilatiert} und {self.eta_erodiert}."
            )
        if self.schranke_alle < 1:
            raise ValueError(
                "Die Schranke V*_dil muss mindestens jede Iteration nachgeführt werden, "
                f"angegeben ist alle {self.schranke_alle}."
            )

    def strafexponent(self, iteration: int) -> float:
        """p in dieser Iteration."""
        stufen = iteration // self.strafexponent_alle
        return min(
            self.strafexponent_ende,
            self.strafexponent_start + self.strafexponent_schritt * stufen,
        )

    def beta(self, iteration: int) -> float:
        """beta in dieser Iteration."""
        stufen = iteration // self.beta_alle
        return min(self.beta_ende, self.beta_start * self.beta_faktor**stufen)

    @property
    def fortsetzung_fertig_ab(self) -> int:
        """Ab welcher Iteration p und beta ihre Endwerte haben.

        Vorher wird nicht abgebrochen -- sonst bliebe der Lauf bei weichem p
        und flachem beta stehen und das Ergebnis waere grau.
        """
        fertig = 0
        for grenze, schritte in (
            (self.strafexponent_ende, self.strafexponent),
            (self.beta_ende, self.beta),
        ):
            i = 0
            while schritte(i) < grenze and i <= 100_000:
                i += 1
            fertig = max(fertig, i)
        return fertig


@dataclass(frozen=True)
class Protokollzeile:
    """Eine Zeile des Verlaufs.

    Konzept: "Je Iteration werden Nachgiebigkeit, Volumen, Festigkeitswert G_k
    je Lastfall, Grauanteil und maximale Aenderung protokolliert." G_k kommt
    mit M6 dazu.

    **Zwei Masse fuer die Aenderung, und beide gehoeren hierher.** Das Konzept
    verlangt die **maximale** Aenderung im Protokoll -- die steht in
    `aenderung`. Der Abbruch sieht dagegen auf `aenderung_rms`, weil das
    Maximum von einzelnen springenden Randelementen bestimmt wird und nie
    klein wird (Begruendung bei `Konstanten`). Wer den Verlauf liest, soll
    beides sehen: woran abgebrochen wird und was das Konzept nennt.
    """

    iteration: int
    nachgiebigkeit: float
    volumenanteil: float
    grauanteil: float
    aenderung: float
    aenderung_rms: float
    strafexponent: float
    beta: float
    sekunden: float

    # **Der Loeser dieser Iteration** (Plan Multigrid, vor Stufe 3): Rueckfaelle
    # des Mehrgitters auf AMG standen sonst nur am Loeser, der nach der
    # Iteration verschwindet. Die Voreinstellungen gelten nur fuer Zeilen, die
    # ohne Auswertung entstehen (Tests, Berichte aelterer Laeufe); die
    # Schleife setzt alle Felder. Bedeutung:
    #
    # * `verfahren`: womit die letzte Loesung der Iteration rechnete
    #   ("direkt", "amg", "mehrgitter").
    # * `cg_zustand`, `cg_adjungiert`: CG-Schritte je Lastfall, `None` beim
    #   direkten Loeser; leer ohne Festigkeitsbedingung (keine Adjungierte).
    # * `rueckfaelle_zustand`, `rueckfaelle_adjungiert`: Loesungen dieser
    #   Iteration, die den Rueckfall ausgeloest haben; `rueckfallgrund` dazu.
    # * `..._bisher`: aufsummiert seit Iteration 0, einschliesslich dieser.
    #   `None` heisst **unbekannt** -- ein Lauf, der aus einem Checkpoint
    #   ohne diese Angabe fortsetzt; dann bleiben nur die Zahlen je Iteration.
    verfahren: str | None = None
    cg_zustand: tuple[int | None, ...] = ()
    cg_adjungiert: tuple[int | None, ...] = ()
    rueckfaelle_zustand: int = 0
    rueckfaelle_adjungiert: int = 0
    rueckfallgrund: str | None = None
    rueckfaelle_zustand_bisher: int | None = None
    rueckfaelle_adjungiert_bisher: int | None = None

    # **Die reduziert robuste Formulierung** (`optimize/robust.py`). Nur in
    # Laeufen, die umschalten koennen; sonst `None` und nicht im JSON, damit
    # ein Lauf ohne sie dieselbe Datei schreibt wie vorher. Bedeutung:
    #
    # * `phase`: "v0" vor der Umschaltung, "b1n" danach.
    # * `v_dil`: Volumen am dilatierten Entwurf ohne Ueberhangfilter, das
    #   die Volumenbedingung haelt (nur b1n); `volumenanteil` bleibt das
    #   Volumen des gedruckten Entwurfs, `nachgiebigkeit` ist ab b1n die am
    #   **erodierten** Entwurf.
    # * `schranke_dil`: die Schranke V*_dil dieser Iteration (nur b1n).
    phase: str | None = None
    v_dil: float | None = None
    schranke_dil: float | None = None
    stuetzbedarf: float | None = None
    zonenstuetze: float | None = None
    """Stützdefizit der Zonen-Unterseiten (Modus „Ohne Stützen“); `None` ohne diese Bedingung."""
    verformung_mm: tuple[float, ...] | None = None
    """Größte Verschiebung an den Lastflächen je Lastfall; `None` ohne Verformungsgrenze."""
    frequenz_Hz: float | None = None
    """Niedrigste Resonanzfrequenz am Entwurf der Bedingungen; `None` ohne Frequenzbereich."""

    def als_json(self) -> str:
        """Die Zeile als JSON, wie sie in `verlauf.jsonl` steht."""
        daten = asdict(self)
        for name in (
            "phase",
            "v_dil",
            "schranke_dil",
            "stuetzbedarf",
            "zonenstuetze",
            "verformung_mm",
            "frequenz_Hz",
        ):
            if daten[name] is None:
                del daten[name]
        return json.dumps(daten, ensure_ascii=False, sort_keys=True)


def lies_protokoll(datei: Path | str) -> list[Protokollzeile]:
    """Liest `verlauf.jsonl` zurück in Protokollzeilen (Gegenstück zu `Protokollzeile.als_json`).

    Raises:
        FileNotFoundError: wenn die Datei fehlt.
        ValueError: bei einer Zeile, die keine Protokollzeile ist.
    """
    pfad = Path(datei)
    if not pfad.is_file():
        raise FileNotFoundError(f"Der Verlauf {pfad} ist nicht vorhanden.")
    zeilen: list[Protokollzeile] = []
    for nummer, text in enumerate(pfad.read_text(encoding="utf-8").splitlines(), start=1):
        if not text.strip():
            continue
        try:
            daten = json.loads(text)
            for name in ("cg_zustand", "cg_adjungiert"):
                if name in daten:
                    daten[name] = tuple(daten[name])
            zeilen.append(Protokollzeile(**daten))
        except (json.JSONDecodeError, TypeError) as fehler:
            raise ValueError(
                f"Zeile {nummer} im Verlauf {pfad} ist keine Protokollzeile: {fehler}"
            ) from fehler
    return zeilen


def loeserfelder(loesungen: Sequence[Loesungsbericht]) -> dict[str, Any]:
    """Die Loeserfelder einer Protokollzeile aus den Loesungen einer Auswertung.

    Ohne die Summen "bisher": Die fuehrt die Schleife, weil sie ueber die
    Iterationen reichen.
    """
    zustand = [b for b in loesungen if b.art == "zustand"]
    adjungiert = [b for b in loesungen if b.art == "adjungiert"]
    gruende = [b.rueckfall for b in loesungen if b.rueckfall is not None]
    return {
        "verfahren": loesungen[-1].verfahren if loesungen else None,
        "cg_zustand": tuple(b.iterationen for b in zustand),
        "cg_adjungiert": tuple(b.iterationen for b in adjungiert),
        "rueckfaelle_zustand": sum(b.rueckfall is not None for b in zustand),
        "rueckfaelle_adjungiert": sum(b.rueckfall is not None for b in adjungiert),
        # Hoechstens einer je Iteration: Der Loeser bleibt nach dem Rueckfall
        # bei AMG. Stehen doch mehrere da, werden alle genannt.
        "rueckfallgrund": "; ".join(gruende) if gruende else None,
    }


def _pruefe_rueckfaelle_bisher(
    rueckfaelle_bisher: tuple[int, int] | None, erste_iteration: int
) -> tuple[int, int] | None:
    """Der Startwert der Summen: (0, 0) frisch, aus dem Checkpoint, oder unbekannt."""
    if rueckfaelle_bisher is None:
        return (0, 0) if erste_iteration == 0 else None
    werte = tuple(rueckfaelle_bisher)
    if len(werte) != 2 or not all(
        isinstance(w, (int, np.integer)) and not isinstance(w, bool) and w >= 0 for w in werte
    ):
        raise ValueError(
            "Die bisherigen Rückfälle des Lösers müssen zwei ganze Zahlen ab 0 sein "
            f"(Zustand, Adjungierte), angegeben ist {rueckfaelle_bisher}."
        )
    if erste_iteration == 0:
        raise ValueError(
            f"Ein Lauf ab Iteration 0 hat keine bisherigen Rückfälle, angegeben sind "
            f"{rueckfaelle_bisher}. Die Angabe gehört zu einer Fortsetzung."
        )
    return (int(werte[0]), int(werte[1]))


@dataclass
class Ergebnis:
    """Was ein Lauf hinterlaesst."""

    x: np.ndarray
    dichte: np.ndarray
    nachgiebigkeit: float
    volumenanteil: float
    grauanteil: float
    iterationen: int
    abbruchgrund: str
    protokoll: list[Protokollzeile] = field(default_factory=list)
    warnungen: tuple[str, ...] = ()

    # **Damit sich ein Lauf auch ohne Datei fortsetzen laesst.** Der Checkpoint
    # legt genau diese beiden Groessen ab; wer im selben Prozess weiterrechnet,
    # braucht sie ohne den Umweg ueber die Platte. Mit M6 ist das der
    # Normalfall: Die Neuberechnung mit `V_neu` setzt den Lauf als Warmstart
    # fort, hoechstens dreimal.
    bezug: float | None = None
    optimiererzustand: dict[str, np.ndarray] = field(default_factory=dict)

    # Eine je Lastfall, leer wenn ohne Festigkeitsbedingung gerechnet wurde.
    festigkeit: tuple = ()

    # Rueckfaelle des Loesers seit Iteration 0 (Zustand, Adjungierte), wie
    # in der letzten Protokollzeile; `None` heisst unbekannt.
    rueckfaelle_bisher: tuple[int, int] | None = None

    # **Die reduziert robuste Formulierung**, `None` in einem Lauf ohne sie.
    # `umschaltung` ist der Zustand am Ende (ob, wann, womit umgeschaltet
    # wurde); `robust` die Zahlen nach b1n, `None` ohne Umschaltung. Nach der
    # Umschaltung gilt: `nachgiebigkeit` ist die des **gedruckten** (mittleren)
    # Entwurfs, eigens am Ende geloest; `festigkeit` die am erodierten Entwurf,
    # die die Schleife gehalten hat; `volumenanteil` das gedruckte Volumen.
    umschaltung: Umschaltzustand | None = None
    robust: RobusterAbschluss | None = None
    stuetzbedarf: float | None = None
    stuetzgewicht: float | None = None
    zonenstuetze: float | None = None
    """Mittleres Stuetzdefizit² der Zonen-Unterseiten am Ende, `None` ohne diese Bedingung."""
    verformung_mm: tuple[float, ...] | None = None
    """Größte Verschiebung an den Lastflächen je Lastfall am Entwurf, an dem die Bedingung gehalten
    wurde (nach der Umschaltung der erodierte); `None` ohne Verformungsgrenze."""
    grenzausnutzung: float | None = None
    """Größter Anteil einer Grenze für Verschiebung oder Verdrehung, mit der der Lauf rechnete, am
    selben Entwurf; 1 heißt genau an der Grenze. `None` ohne solche Grenze."""
    frequenz_Hz: float | None = None
    """Niedrigste Resonanzfrequenz am selben Entwurf; `None` ohne Frequenzbereich."""

    erste_iteration: int = 0
    """Die Nummer der ersten Iteration dieses Laufs (`optimiere(erste_iteration=...)`)."""

    @property
    def naechste_iteration(self) -> int:
        """Die **absolute** Nummer, mit der ein Warmstart fortsetzt.

        `iterationen` zaehlt nur die Iterationen dieses Laufs. Ein Warmstart braucht die absolute
        Nummer, sonst beginnen die Fortsetzungen von p und beta von vorn (Durchsicht vom
        29.11.2026: der zweite Durchlauf der Nachrechnung begann bei Iteration 20 statt 60).
        """
        if self.protokoll:
            return self.protokoll[-1].iteration + 1
        return self.erste_iteration + self.iterationen


# Vorsilbe fuer die Felder des Optimiererzustands in der Datei. Ohne sie waere
# ein Feld namens "x" oder "bezug" im Zustand nicht von den eigenen Feldern zu
# unterscheiden.
ZUSTAND_VORSILBE = "opt_"

# Die Warmstartvektoren im Checkpoint. Eigene Vorsilbe, damit sie sich nicht
# mit dem Optimiererzustand mischen -- der haengt an den Entwurfsvariablen,
# diese an den Freiheitsgraden.
WARMSTART_VORSILBE = "warm_"

# Der Zustand der Umschaltung auf b1n im Checkpoint (`Umschaltzustand`).
UMSCHALTUNG_VORSILBE = "umschaltung_"


class Checkpoint(NamedTuple):
    """Der abgelegte Zustand eines Laufs.

    Als benannter Verbund und nicht als Tupel, weil er wachsen wird -- und das
    ist mit M6 eingetreten: Der Zustand der Festigkeitsbedingung ist
    dazugekommen, ohne dass ein Aufrufer bricht.
    """

    x: np.ndarray
    iteration: int
    bezug: float | None
    zustand: dict[str, np.ndarray]
    kennung: dict[str, str]
    warmstart: Warmstart | None = None
    """Die letzten Lösungen als Startvektoren, oder `None`.

    `None` heißt "nicht abgelegt" -- bei einer älteren Datei oder bei
    einem Lauf ohne Warmstart. Die Fortsetzung beginnt dann kalt und folgt
    dem durchgehenden Lauf nicht bitgenau.
    """

    normierungen: np.ndarray | None = None
    """Je Festigkeitsbedingung ihr `c_k`, oder `None` ohne Bedingung.

    `None` und nicht ein leeres Feld: Der Unterschied zwischen "ohne
    Festigkeitsbedingung gerechnet" und "mit Bedingung, aber Zustand
    unbekannt" (ältere Datei) muss erkennbar bleiben.
    """

    rueckfaelle_bisher: tuple[int, int] | None = None
    """Rückfälle des Lösers seit Iteration 0 (Zustand, Adjungierte), oder `None`.

    `None` bei einer älteren Datei: Die Fortsetzung schreibt die Summen dann
    als unbekannt ins Protokoll, statt still bei null anzufangen.
    """

    umschaltung: Umschaltzustand | None = None
    """Der Zustand der Umschaltung auf b1n (`optimize/robust.py`), oder `None`.

    `None` bei einem Lauf ohne die robuste Formulierung oder einer älteren
    Datei. Er gehört aus demselben Grund hierher wie die Normierungen: Ohne
    ihn wüsste die Fortsetzung weder, ob umgeschaltet ist, noch den
    Grauanteil der letzten Iteration, die Schranke V*_dil oder ihren Takt.
    """

    def passt_zu(self, kennung: dict[str, str]) -> list[str]:
        """Welche Angaben der Kennung nicht uebereinstimmen.

        Leer heisst: Der Checkpoint gehoert zu dieser Aufgabe, soweit die
        Kennung reicht. Angaben, die der Checkpoint nicht traegt (aeltere
        Dateien), gelten nicht als Abweichung -- sonst waere jede alte Datei
        unbrauchbar.
        """
        return [
            f"{name}: im Checkpoint '{self.kennung[name]}', jetzt '{wert}'"
            for name, wert in kennung.items()
            if name in self.kennung and self.kennung[name] != wert
        ]


def schreibe_checkpoint(
    datei: Path | str,
    x: np.ndarray,
    iteration: int,
    bezug: float | None = None,
    zustand: dict[str, np.ndarray] | None = None,
    kennung: dict[str, str] | None = None,
    normierungen: np.ndarray | None = None,
    warmstart: Warmstart | None = None,
    rueckfaelle_bisher: tuple[int, int] | None = None,
    umschaltung: Umschaltzustand | None = None,
) -> None:
    """Legt den Zustand ab, aus dem ein Lauf fortgesetzt werden kann.

    **Der Bezugswert gehoert dazu.** Die Schleife normiert die Zielfunktion auf
    ihren Startwert (Konzept: "Zielfunktion auf den Startwert normiert,
    c/c0"). Wird er beim Fortsetzen aus dem **fortgesetzten** Entwurf neu
    gebildet, sieht MMA eine anders skalierte Aufgabe als vorher. Der Hinweis
    kam aus einer Durchsicht von aussen.

    **Der Optimiererzustand gehoert ebenfalls dazu**, und er war der zweite
    Teil der Erklaerung fuer die gemessene Abweichung von 0,034. MMA merkt sich
    die beiden vorigen Entwuerfe und einen Asymptoten-Faktor je Variable; ohne
    sie beginnt es wieder wie beim ersten Schritt. Welche Felder noetig sind,
    ist gemessen -- siehe `MmaOptimierer.ZUSTANDSFELDER`. OC merkt sich nichts.

    **Die Kennung ist kein Beiwerk.** Sie beschreibt die Aufgabe, zu der der
    Checkpoint gehoert; was darin steht, legt der Aufrufer fest. Der Grund ist
    handfest: Dasselbe Bauteil in zwei Bauteillagen hat dieselbe Elementzahl --
    am Testteil 46 800 Elemente, davon 31 668 aktiv, in **beiden** Lagen. Eine
    Pruefung ueber die Laengen der Felder merkt davon nichts. Ohne Kennung
    waere Fortsetzen mit der falschen Lage ein stilles, falsches Ergebnis nach
    einer halben Stunde Rechnen.

    **Die Normierungen der Festigkeitsbedingung gehoeren dazu**, und zwar aus
    demselben Grund wie der Bezugswert: `c_k` ist gedaempft nachgefuehrt, also
    ein Mittel ueber die bisherigen Iterationen. Beginnt es beim Fortsetzen
    wieder bei 1, sieht MMA eine anders skalierte Bedingung als vorher.
    Gefunden hat die Luecke der Fortsetzungstest der Kommandozeile: Nachdem
    `rechne` die Bedingung einschaltete, wichen ein durchgehender und ein
    geteilter Lauf um 9,55e-11 voneinander ab.

    **Die Warmstartvektoren gehoeren aus demselben Grund dazu.** Seit der
    Loeser mit der vorigen Loesung startet, haengt der Pfad an der
    Vorgeschichte der Verschiebungsfelder. Die vorhandenen
    Fortsetzungstests haben das nicht gezeigt: Sie rechnen unterhalb von
    `GRENZE_DIREKT_NDOF`, und der direkte Loeser ignoriert Startvektoren.
    Sie kosten Platz -- je Lastfall und je Bedingung ein Feld ueber alle
    Freiheitsgrade, bei 318 000 Elementen rund 8 MB das Stueck.

    **Die Summe der Loeser-Rueckfaelle** gehoert nicht zur Rechnung, aber zum
    Verlaufsprotokoll: Ohne sie finge die Fortsetzung dort wieder bei null an.

    **Der Zustand der Umschaltung auf b1n** gehoert zur Rechnung: ob und wann
    umgeschaltet ist, der Grauanteil der letzten Iteration (das Kriterium der
    naechsten), V*_dil und der Zaehler ihres Takts.
    """
    pfad = Path(datei)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    felder = {
        f"{ZUSTAND_VORSILBE}{name}": np.asarray(wert, dtype=np.float64)
        for name, wert in (zustand or {}).items()
    }
    if normierungen is not None:
        felder["normierungen"] = np.asarray(normierungen, dtype=np.float64)
    if warmstart is not None:
        felder.update(
            {f"{WARMSTART_VORSILBE}{name}": feld for name, feld in warmstart.felder().items()}
        )
    if rueckfaelle_bisher is not None:
        felder["rueckfaelle_bisher"] = np.asarray(rueckfaelle_bisher, dtype=np.int64)
    if umschaltung is not None:
        felder.update(
            {f"{UMSCHALTUNG_VORSILBE}{name}": w for name, w in umschaltung.als_felder().items()}
        )
    np.savez(
        pfad,
        x=np.asarray(x, dtype=np.float64),
        iteration=np.int64(iteration),
        bezug=np.float64(np.nan if bezug is None else bezug),
        kennung=np.array(json.dumps(kennung or {}, ensure_ascii=False, sort_keys=True)),
        **felder,
    )


def lies_checkpoint(datei: Path | str) -> Checkpoint:
    """Liest einen Checkpoint zurueck.

    Aeltere Dateien ohne Bezugswert liefern `None`, solche ohne
    Optimiererzustand oder Kennung ein leeres Verzeichnis, solche ohne die
    Normierungen der Festigkeitsbedingung, ohne Warmstartvektoren oder ohne
    die Summe der Loeser-Rueckfaelle ebenfalls `None`. Der Lauf bildet
    das dann neu, wie bisher -- nur eben nicht bitgenau, und ohne Pruefung der
    Aufgabe.
    """
    pfad = Path(datei)
    if not pfad.exists():
        raise FileNotFoundError(f"Der Checkpoint {pfad} ist nicht vorhanden.")
    with np.load(pfad) as daten:
        roh = float(daten["bezug"]) if "bezug" in daten.files else float("nan")
        zustand = {
            name[len(ZUSTAND_VORSILBE) :]: np.array(daten[name], dtype=np.float64)
            for name in daten.files
            if name.startswith(ZUSTAND_VORSILBE)
        }
        kennung = json.loads(str(daten["kennung"])) if "kennung" in daten.files else {}
        normierungen = (
            np.array(daten["normierungen"], dtype=np.float64)
            if "normierungen" in daten.files
            else None
        )
        warm = {
            name[len(WARMSTART_VORSILBE) :]: np.array(daten[name], dtype=np.float64)
            for name in daten.files
            if name.startswith(WARMSTART_VORSILBE)
        }
        rueckfaelle = (
            tuple(int(n) for n in daten["rueckfaelle_bisher"])
            if "rueckfaelle_bisher" in daten.files
            else None
        )
        umschaltung = {
            name[len(UMSCHALTUNG_VORSILBE) :]: np.array(daten[name])
            for name in daten.files
            if name.startswith(UMSCHALTUNG_VORSILBE)
        }
        return Checkpoint(
            x=np.array(daten["x"], dtype=np.float64),
            iteration=int(daten["iteration"]),
            bezug=None if math.isnan(roh) else roh,
            zustand=zustand,
            kennung=kennung,
            warmstart=Warmstart.aus_feldern(warm) if warm else None,
            normierungen=normierungen,
            rueckfaelle_bisher=rueckfaelle,  # type: ignore[arg-type]
            umschaltung=Umschaltzustand.aus_feldern(umschaltung) if umschaltung else None,
        )


def _setze_normierungen(funktionale: Funktionale, normierungen: np.ndarray) -> None:
    """Setzt `c_k` je Festigkeitsbedingung aus einem Checkpoint.

    Die Laengen muessen stimmen: Eine Datei mit zwei Normierungen und eine
    Aufgabe mit einem Lastfall gehoeren nicht zusammen, und stillschweigend
    die erste zu nehmen waere ein falsch skalierter Lauf nach halbstuendigem
    Rechnen.
    """
    werte = np.asarray(normierungen, dtype=np.float64).ravel()
    if werte.size != len(funktionale.normierte):
        raise ValueError(
            f"Der Checkpoint trägt {werte.size} Normierungen, die Aufgabe hat aber "
            f"{len(funktionale.normierte)} Bedingungen. Der Checkpoint "
            "gehört zu einer anderen Aufgabe -- oder die Bedingung war damals "
            "abgeschaltet."
        )
    if np.any(~np.isfinite(werte)) or np.any(werte <= 0.0):
        raise ValueError(
            f"Die Normierungen im Checkpoint sind unbrauchbar: {werte}. Jede muss eine "
            "positive Zahl sein."
        )
    for bedingung, wert in zip(funktionale.normierte, werte, strict=True):
        bedingung.normierung = float(wert)


def _normierungen_von(funktionale: Funktionale) -> np.ndarray | None:
    """Die aktuellen `c_k`, oder `None` ohne Festigkeits- und Verformungsbedingung."""
    if not funktionale.normierte:
        return None
    return np.array([b.normierung for b in funktionale.normierte], dtype=np.float64)


def _finde_projektion(funktionale: Funktionale) -> HeavisideProjektion | None:
    """Die Projektionsstufe der Kette, deren beta fortgesetzt wird."""
    for stufe in funktionale.kette.stufen:
        if isinstance(stufe, HeavisideProjektion):
            return stufe
    return None


def nebenbedingungen(
    werte: Iterationswerte, ziel_volumenanteil: float
) -> tuple[np.ndarray, np.ndarray]:
    """Alle Nebenbedingungen in Negativ-Null-Form, samt Ableitungen nach x.

    Konzept: "Optimierer ist MMA mit Volumen- und Festigkeitsbedingungen."
    Erfuellt heisst `<= 0`.

    Die Reihenfolge ist **Volumen, dann ein Lastfall nach dem anderen**. Sie
    steht hier fest, weil MMA die Zeilen nur als Zahlen sieht: Wer sie
    vertauscht, normiert die falsche.

    Zwei Dinge, die leicht verwechselt werden:

    * Das **Volumen** wird auf den Zielanteil normiert (`V/V* - 1`), damit die
      Bedingung dimensionslos und von der Groesse der Aufgabe unabhaengig ist.
    * Die **Festigkeit** wird **nicht** normiert. `G_k` ist bereits
      dimensionslos und auf 1 bezogen -- der Sicherheitsfaktor steckt in der
      Auslastung. Wer hier noch einmal teilt, skaliert die Bedingung weg.

    Als eigene Funktion und nicht in der Schleife: Dort waere sie nur ueber
    einen ganzen Lauf pruefbar, hier in Millisekunden.

    **Nach der Umschaltung auf b1n** traegt `werte.volumenschranke` die
    Schranke V*_dil des dilatierten Volumens; normiert wird dann auf sie
    statt auf den Zielanteil (`V_dil/V*_dil - 1`).
    """
    if not np.isfinite(ziel_volumenanteil) or not 0.0 < ziel_volumenanteil <= 1.0:
        raise ValueError(
            f"Der Zielvolumenanteil muss zwischen 0 und 1 liegen, angegeben ist "
            f"{ziel_volumenanteil}."
        )
    if len(werte.festigkeit) != len(werte.d_festigkeit):
        raise ValueError(
            f"Es gibt {len(werte.festigkeit)} Festigkeitswerte, aber "
            f"{len(werte.d_festigkeit)} Ableitungen."
        )
    schranke = ziel_volumenanteil
    if werte.volumenschranke is not None:
        schranke = float(werte.volumenschranke)
        if not math.isfinite(schranke) or not schranke > 0.0:
            raise ValueError(f"Die Volumenschranke muss positiv sein, angegeben ist {schranke}.")
    g = [werte.volumenanteil / schranke - 1.0]
    dg = [werte.d_volumenanteil / schranke]
    for bedingung, ableitung in zip(werte.festigkeit, werte.d_festigkeit, strict=True):
        g.append(bedingung.wert - 1.0)
        dg.append(ableitung)
    for bedingung, ableitung in zip(werte.verformung, werte.d_verformung, strict=True):
        g.append(VERFORMUNG_GEWICHT * (bedingung.wert - 1.0))
        dg.append(VERFORMUNG_GEWICHT * ableitung)
    if werte.frequenz is not None:
        assert werte.d_frequenz is not None
        g.append(FREQUENZ_GEWICHT * (werte.frequenz.wert - 1.0))
        dg.append(FREQUENZ_GEWICHT * werte.d_frequenz)
    if werte.zonenstuetze is not None:
        # Zuletzt: Stützdefizit der Zonen-Unterseiten (Modus „Ohne Stützen“), auf die Toleranz
        # normiert wie das Volumen auf seine Schranke.
        assert werte.d_zonenstuetze is not None
        g.append(werte.zonenstuetze / ZONENSTUETZE_TOLERANZ - 1.0)
        dg.append(werte.d_zonenstuetze / ZONENSTUETZE_TOLERANZ)
    return np.array(g, dtype=np.float64), np.vstack(dg)


def _baue_optimierer(
    name: str, funktionale: Funktionale, ziel: float, konstanten: Konstanten
) -> Optimierer:
    kurz = name.strip().lower()
    # Eine Bedingung fuer das Volumen, dazu eine je Lastfall fuer die
    # Festigkeit -- dieselbe Reihenfolge wie in `nebenbedingungen`.
    # Dazu eine je Lastfall fuer die Verformungsgrenze.
    # Danach die Frequenz und die Stütze unter Zonen.
    anzahl = 1 + len(funktionale.normierte)
    anzahl += (funktionale.frequenz is not None) + (funktionale.zonenstuetze is not None)
    if kurz == "mma":
        return MmaOptimierer(
            anzahl_variablen=funktionale.n_aktiv,
            anzahl_bedingungen=anzahl,
            bewegungsgrenze=konstanten.bewegungsgrenze,
            x_min=konstanten.x_min,
            x_max=konstanten.x_max,
        )
    if kurz == "oc":
        if funktionale.verformungen:
            raise ValueError("Die Verformungsgrenze ist eine eigene Bedingung und braucht MMA.")
        if funktionale.frequenz is not None:
            raise ValueError("Der Frequenzbereich ist eine eigene Bedingung und braucht MMA.")
        if funktionale.zonenstuetze is not None:
            raise ValueError(
                "Die Stütze unter geschützten Zonen ist eine eigene Bedingung und braucht MMA."
            )
        if funktionale.stuetzbewertung is not None:
            raise ValueError(
                "Der Stützbedarf hat Sensitivitäten beider Vorzeichen und braucht MMA."
            )
        if funktionale.bedingungen:
            raise ValueError(
                "OC kann nur die Volumenbedingung. Es wurden aber "
                f"{len(funktionale.bedingungen)} Festigkeitsbedingungen gestellt -- das "
                "Konzept sieht dafür MMA vor ('Optimierer ist MMA mit Volumen- und "
                "Festigkeitsbedingungen'). OC bleibt der Vergleichsoptimierer für die "
                "reine Volumenaufgabe."
            )
        return OcOptimierer(
            ziel_volumenanteil=ziel,
            volumen=funktionale.volumenanteil,
            bewegungsgrenze=konstanten.bewegungsgrenze,
            daempfung=konstanten.oc_daempfung,
            x_min=konstanten.x_min,
            x_max=konstanten.x_max,
        )
    raise ValueError(f"Unbekannter Optimierer '{name}'. Zur Wahl stehen 'mma' und 'oc'.")


# Fenster, ueber das der Lauf am Ende auf Pendeln geprueft wird.
PRUEFFENSTER = 20
# Darueber gilt die Nachgiebigkeit als noch pendelnd.
PENDELGRENZE = 0.01


def konvergiert(protokoll: Sequence[Any], k: Konstanten, ziel_volumenanteil: float) -> bool:
    """Ob der Lauf nach dem Kriterium von `Konstanten.konvergenz_abbruch` fertig ist.

    Ueber die letzten `konvergenz_fenster` Zeilen: alle nach dem Ende der Fortsetzung, alle in
    derselben Phase (eine ausgesetzte b1n-Iteration hat eine andere Nachgiebigkeit), mittlere
    Dichteaenderung (`aenderung_rms`) und relative Zielaenderung je Schritt unter den Schwellen,
    Masse innerhalb `MASSE_TOLERANZ`.

    **Die Nebenbedingungen (Festigkeit, Zonenstuetze) entscheiden hier nicht:** MMA haelt eine
    aktive Bedingung knapp an oder ueber ihrer Grenze (Fontblock 29.11.2026: Zonenstuetze ab
    Iteration 120 bei 0,00104 bis 0,00109 gegen 0,001). Verlangt, haette der Lauf nie
    konvergiert (sonst bei 131). Ob sie eingehalten sind, sagt `Zulaessigkeit`, und sie warnt,
    wenn ein konvergierter Lauf eine verletzt.
    """
    n = k.konvergenz_fenster
    if not k.konvergenz_abbruch or len(protokoll) < n:
        return False
    fenster = list(protokoll[-n:])
    # Nach dem Ende der Fortsetzung, an den Werten der Zeile statt an der Iterationsnummer: Mit der
    # adaptiven beta-Fortsetzung (`beta_adaptiv`) ist beta frueher am Ende als im festen Plan; ohne
    # sie ist es dasselbe wie `fenster[0].iteration >= k.fortsetzung_fertig_ab`.
    if fenster[0].strafexponent < k.strafexponent_ende or fenster[0].beta < k.beta_ende:
        return False
    if len({getattr(z, "phase", None) for z in fenster}) != 1:
        return False
    if any(z.aenderung_rms > k.konvergenz_aenderung_rms for z in fenster):
        return False
    for vorher, jetzt in zip(fenster, fenster[1:], strict=False):
        bezug = abs(vorher.nachgiebigkeit)
        if bezug <= 0.0 or abs(jetzt.nachgiebigkeit - vorher.nachgiebigkeit) / bezug > (
            k.konvergenz_zielaenderung
        ):
            return False
    v = fenster[-1].volumenanteil
    return abs(v - ziel_volumenanteil) <= MASSE_TOLERANZ * ziel_volumenanteil


def stufe_steht(protokoll: Sequence[Any], k: Konstanten) -> bool:
    """Ob die laufende beta-Stufe steht (`Konstanten.beta_adaptiv`).

    Ueber die letzten `beta_adaptiv_fenster` Zeilen: alle in b1n und mit demselben beta,
    RMS-Aenderung je Zeile hoechstens `beta_adaptiv_rms`, relative Zielaenderung je Schritt
    hoechstens `beta_adaptiv_zielaenderung`. Die Mindestlaenge der Stufe prueft die Schleife.
    """
    n = k.beta_adaptiv_fenster
    if len(protokoll) < n:
        return False
    fenster = list(protokoll[-n:])
    if any(getattr(z, "phase", None) != PHASE_ROBUST for z in fenster):
        return False
    if len({z.beta for z in fenster}) != 1:
        return False
    if any(z.aenderung_rms > k.beta_adaptiv_rms for z in fenster):
        return False
    for vorher, jetzt in zip(fenster, fenster[1:], strict=False):
        bezug = abs(vorher.nachgiebigkeit)
        if bezug <= 0.0 or abs(jetzt.nachgiebigkeit - vorher.nachgiebigkeit) / bezug > (
            k.beta_adaptiv_zielaenderung
        ):
            return False
    return True


def pruefe_konvergenz(protokoll: list[Protokollzeile], abbruchgrund: str) -> tuple[str, ...]:
    """Sucht nach Anzeichen, dass der Lauf nicht auskonvergiert ist.

    Ein Lauf, der an der Iterationsgrenze endet, kann trotzdem fertig sein --
    oder er pendelt. Das stillschweigend zurueckzugeben waere genau die Art
    stiller Annahme, die das Konzept verbietet. Geprueft werden zwei Dinge
    ueber die letzten Iterationen:

    Geprueft wird, ob die **Nachgiebigkeit noch pendelt**. An einem Kragarm
    mit Volumenanteil 0,35 gemessen: Bei einem Filterradius bis etwa 17 % der
    Bauteilhoehe schwankt sie ueber die letzten 20 Iterationen um 0,0 bis
    0,3 %, bei 34 % um 5,7 % (MMA) bis 22,4 % (OC). Die Grenze liegt
    dazwischen bei 1 %.

    Ein grosser Filterradius gegenueber dem Entwurfsraum ist die haeufigste
    Ursache -- dann bleiben zu wenige unabhaengige Freiheitsgrade uebrig.
    Deshalb steht er in der Meldung. **Er ist aber nicht die einzige:** Bei
    niedrigem Volumenanteil pendeln Laeufe schon bei deutlich kleinerem
    Radius (gemessen: Volumenanteil 0,2 und 6,7 % der Hoehe). Die Meldung
    nennt die Ursache deshalb als haeufigste, nicht als einzige.

    **Nicht** geprueft wird, ob die Bewegungsgrenze noch ausgeschoepft wird.
    Das war der erste Versuch und erzeugte Fehlalarme: Auch in einem sauber
    auskonvergierten Lauf springen einzelne Elemente am Rand des Bauteils
    weiter hin und her und schoepfen dabei die volle Schrittweite aus, ohne
    dass sich an der Nachgiebigkeit noch etwas aendert. Am MBB-Balken trat das
    in fuenf von sechs ansonsten einwandfreien Laeufen auf.
    """
    if abbruchgrund != "iterationsgrenze" or len(protokoll) < PRUEFFENSTER:
        return ()
    fenster = protokoll[-PRUEFFENSTER:]
    werte = [z.nachgiebigkeit for z in fenster]
    kleinste = min(werte)
    warnungen: list[str] = []
    if kleinste > 0.0 and max(werte) / kleinste - 1.0 > PENDELGRENZE:
        warnungen.append(
            f"Der Lauf hat die Iterationsgrenze erreicht und pendelt noch: Die "
            f"Nachgiebigkeit schwankt über die letzten {PRUEFFENSTER} Iterationen um "
            f"{max(werte) / kleinste - 1.0:.1%}. Das Ergebnis ist nicht auskonvergiert. "
            "Häufigste Ursache ist ein Mindestdurchmesser, der gegenüber dem "
            "Entwurfsraum zu groß ist; sonst hilft eine höhere Iterationsgrenze."
        )
    return tuple(warnungen)


# --------------------------------------------------------------------------- #
# War der Entwurf beim Abbruch zulaessig?
# --------------------------------------------------------------------------- #

MASSE_TOLERANZ = 0.01
"""Ab welcher relativen Massenabweichung die Volumenbedingung als verletzt gilt.

Nicht geraten: Gemessen liegt ein durchgelaufener Lauf bei 0,01 Prozent
neben der Zielmasse (Testteil, 150 Iterationen, Meldung
"-0,01 % gegen das Ziel"). Ein Prozent ist das Hundertfache davon und
trennt damit sicher zwischen "getroffen" und "nicht eingehalten", ohne
bei jedem Rundungsrest zu melden.
"""

FREQUENZ_GEWICHT = 0.05
"""Faktor vor der Frequenzbedingung in MMA, aus demselben Grund wie `VERFORMUNG_GEWICHT`: Ist die
Frequenz nicht erreichbar, geht die bestellte Reduktion vor. Gemessen am Motorhalter (31.12.2026):
200 Hz verlangt, 147 Hz erreicht, Masse auf 0,00 %."""

VERFORMUNG_GEWICHT = 0.05
"""Faktor vor der Verformungsbedingung in MMA. Erfüllbar ändert er nichts (`g <= 0` bleibt
dasselbe). Lassen sich Volumen und Verformung nicht zugleich einhalten, verletzt MMA beide nach
ihrer Strafe (für alle Bedingungen gleich); der Faktor lässt die bestellte Reduktion vorgehen.
Gemessen am Kragarm (100 Iterationen, unerreichbare Grenze): mit 1 bis +41 % Masse, mit 0,2 bis
+19 %, mit 0,05 und 0,02 höchstens 0,3 % daneben."""

VERFORMUNG_TOLERANZ = 0.02
"""So weit darf die Verformung im Lauf über ihrer Grenze liegen: MMA hält eine aktive Bedingung
knapp an oder über ihrer Grenze (gemessen am Motorhalter 0,2002 bei 0,2 mm)."""

GRENZE_BEDINGUNG = 1.0
"""Die Festigkeitsbedingung haelt bei `G_k <= 1`; siehe `Bedingungswert.haelt`."""


@dataclass(frozen=True)
class Zulaessigkeit:
    """Ob Volumen- und Festigkeitsbedingung beim Abbruch eingehalten waren.

    **Eine Auskunft, kein Kriterium.** Seit dem 25.11.2026 kann ein Lauf wieder
    mit "konvergiert" enden (`konvergiert`); das Kriterium verlangt die Masse.
    """

    massenabweichung: float
    masse_eingehalten: bool
    hoechste_bedingung: float | None
    abbruchgrund: str
    zonenstuetze: float | None = None
    """Mittleres Stuetzdefizit² der Zonen-Unterseiten am Ende; `None` ohne diese Bedingung."""
    verformung_mm: float | None = None
    """Größte Verschiebung an den Lastflächen im Lauf; `None` ohne Verformungsgrenze."""
    verformung_grenze_mm: float | None = None
    """Die Grenze, mit der der Lauf gerechnet hat."""
    grenzausnutzung: float | None = None
    """Nur mit Grenzen je Kraft: der größte Anteil einer Grenze des Laufs."""
    frequenz_Hz: float | None = None
    """Niedrigste Resonanzfrequenz im Lauf; `None` ohne Frequenzbereich."""
    frequenz_verlangt_Hz: float | None = None

    @property
    def frequenz_eingehalten(self) -> bool | None:
        """`None` ohne Frequenzbereich."""
        if self.frequenz_Hz is None or self.frequenz_verlangt_Hz is None:
            return None
        return self.frequenz_Hz >= self.frequenz_verlangt_Hz

    @property
    def verformung_eingehalten(self) -> bool | None:
        """`None` ohne Verformungsgrenze."""
        if self.grenzausnutzung is not None:
            return self.grenzausnutzung <= 1.0 + VERFORMUNG_TOLERANZ
        if self.verformung_mm is None or self.verformung_grenze_mm is None:
            return None
        return self.verformung_mm <= (1.0 + VERFORMUNG_TOLERANZ) * self.verformung_grenze_mm

    @property
    def zonenstuetze_eingehalten(self) -> bool | None:
        """`None`, wenn die Stuetze unter geschuetzten Zonen nicht gestellt war."""
        if self.zonenstuetze is None:
            return None
        return self.zonenstuetze <= ZONENSTUETZE_TOLERANZ

    @property
    def festigkeit_eingehalten(self) -> bool | None:
        """`None`, wenn ohne Festigkeitsbedingung gerechnet wurde."""
        if self.hoechste_bedingung is None:
            return None
        return self.hoechste_bedingung <= GRENZE_BEDINGUNG

    @property
    def zulaessig(self) -> bool:
        return (
            self.masse_eingehalten
            and self.festigkeit_eingehalten is not False
            and self.zonenstuetze_eingehalten is not False
            and self.verformung_eingehalten is not False
            and self.frequenz_eingehalten is not False
        )

    def als_text(self) -> str:
        teile = [
            f"Masse {self.massenabweichung:+.2%} gegen das Ziel"
            + ("" if self.masse_eingehalten else " -- nicht eingehalten")
        ]
        if self.hoechste_bedingung is not None:
            teile.append(
                f"Festigkeitsbedingung {self.hoechste_bedingung:.3f} (Grenze "
                f"{GRENZE_BEDINGUNG:g})"
                + ("" if self.festigkeit_eingehalten else " -- nicht eingehalten")
            )
        if self.zonenstuetze is not None:
            teile.append(
                f"Stütze unter geschützten Zonen {self.zonenstuetze:.4f} (Grenze "
                f"{ZONENSTUETZE_TOLERANZ:g})"
                + ("" if self.zonenstuetze_eingehalten else " -- nicht eingehalten")
            )
        if self.grenzausnutzung is not None:
            teile.append(
                f"Grenzen an den Kräften im Lauf zu {100 * self.grenzausnutzung:.0f} % ausgenutzt"
                + ("" if self.verformung_eingehalten else " -- nicht eingehalten")
            )
        elif self.verformung_mm is not None and self.verformung_grenze_mm is not None:
            teile.append(
                f"Verformung im Lauf {self.verformung_mm:.3g} mm (Grenze "
                f"{self.verformung_grenze_mm:.3g} mm)"
                + ("" if self.verformung_eingehalten else " -- nicht eingehalten")
            )
        if self.frequenz_Hz is not None and self.frequenz_verlangt_Hz is not None:
            teile.append(
                f"niedrigste Resonanzfrequenz im Lauf {self.frequenz_Hz:.0f} Hz (verlangt über "
                f"{self.frequenz_verlangt_Hz:g} Hz)"
                + ("" if self.frequenz_eingehalten else " -- nicht eingehalten")
            )
        vorne = "Beim Abbruch eingehalten: " if self.zulaessig else "Beim Abbruch: "
        return vorne + "; ".join(teile)

    @property
    def warnungen(self) -> tuple[str, ...]:
        """Gewarnt wird nur im eigentlich gemeinten Fall.

        An der Iterationsgrenze sagt `pruefe_konvergenz` schon, was los
        ist; zwei Warnungen zu derselben Sache sind eine zu viel. Verformungsgrenze und
        Frequenzbereich warnen hier nicht: Für sie zählt das fertige Netz, und dort stehen sie im
        Urteil.
        """
        ohne = replace(self, verformung_mm=None, grenzausnutzung=None, frequenz_Hz=None)
        if ohne.zulaessig or self.abbruchgrund == "iterationsgrenze":
            return ()
        return (
            "Der Lauf hat als konvergiert abgebrochen, obwohl eine Nebenbedingung "
            f"verletzt ist. {self.als_text()} Das Abbruchkriterium sieht nach dem "
            "Konzept nur auf Änderung und Grauanteil, nicht auf die Zulässigkeit -- "
            "das Ergebnis ist deshalb kein zulässiger Entwurf.",
        )


def zulaessigkeit(lauf: Any) -> Zulaessigkeit:
    """Liest die Zulaessigkeit aus einem fertigen Lauf ab.

    Args:
        lauf: Das Laufergebnis -- gebraucht werden `massenabweichung`
            und `ergebnis` mit `festigkeit` und `abbruchgrund`.
    """
    werte = [float(w.wert) for w in lauf.ergebnis.festigkeit]
    aufgabe = getattr(lauf, "aufgabe", None)
    return Zulaessigkeit(
        massenabweichung=float(lauf.massenabweichung),
        masse_eingehalten=abs(float(lauf.massenabweichung)) <= MASSE_TOLERANZ,
        hoechste_bedingung=max(werte) if werte else None,
        abbruchgrund=str(lauf.ergebnis.abbruchgrund),
        zonenstuetze=getattr(lauf.ergebnis, "zonenstuetze", None),
        verformung_mm=max(getattr(lauf.ergebnis, "verformung_mm", None) or (), default=None),
        verformung_grenze_mm=None if aufgabe is None else aufgabe.ziel.verformung_rechenwert_mm,
        grenzausnutzung=(
            getattr(lauf.ergebnis, "grenzausnutzung", None)
            if getattr(aufgabe, "kraftgrenzen", ())
            else None
        ),
        frequenz_Hz=getattr(lauf.ergebnis, "frequenz_Hz", None),
        frequenz_verlangt_Hz=oberes_ende_Hz(getattr(aufgabe, "frequenzbereiche", ())),
    )


def optimiere(
    funktionale: Funktionale,
    ziel_volumenanteil: float,
    *,
    optimierer: str = "mma",
    konstanten: Konstanten | None = None,
    start: np.ndarray | None = None,
    erste_iteration: int = 0,
    bezug: float | None = None,
    optimiererzustand: dict[str, np.ndarray] | None = None,
    normierungen: np.ndarray | None = None,
    protokoll_datei: Path | str | None = None,
    checkpoint_datei: Path | str | None = None,
    checkpoint_alle: int = 10,
    kennung: dict[str, str] | None = None,
    rueckmeldung: Callable[[Protokollzeile], None] | None = None,
    rueckfaelle_bisher: tuple[int, int] | None = None,
    umschaltung: RobusteFormulierung | None = None,
    abschluss_verlauf: Sequence[Protokollzeile] | None = None,
) -> Ergebnis:
    """Faehrt die SIMP-Schleife bis zur festen Iterationsgrenze.

    Args:
        funktionale: Entwurfskette und FE-Modell.
        ziel_volumenanteil: V*, der Anteil der aktiven Elemente, der stehen
            bleiben soll. Entspricht `Zielvorgabe.verbleibender_anteil`.
        optimierer: "mma" (Engine) oder "oc" (Vergleich in M2).
        konstanten: Die internen Konstanten.
        start: Startentwurf. Ohne Angabe gleichmaessig `ziel_volumenanteil` --
            dann ist die Volumenbedingung von Beginn an erfuellt.
        erste_iteration: Zaehlerstand beim Fortsetzen aus einem Checkpoint.
            Steuert, wo die Fortsetzung von p und beta wieder einsetzt.
        normierungen: Je Festigkeitsbedingung ihr `c_k` beim Fortsetzen. Ohne
            Angabe beginnt jede Bedingung bei 1 -- dann ist der fortgesetzte
            Lauf **nicht** bitgenau, weil `c_k` ein gedaempftes Mittel ueber
            die bisherigen Iterationen ist.
        protokoll_datei: Ziel fuer `verlauf.jsonl`, eine JSON-Zeile je Iteration.
        checkpoint_datei: Ziel fuer den Zustand.
        checkpoint_alle: Wie oft der Checkpoint geschrieben wird.
        rueckmeldung: Wird nach jeder Iteration mit der Protokollzeile gerufen
            -- fuer Fortschrittsanzeigen.
        rueckfaelle_bisher: Beim Fortsetzen die Summe der Loeser-Rueckfaelle
            (Zustand, Adjungierte) aus dem Checkpoint. Ohne Angabe beginnt ein
            frischer Lauf bei (0, 0); eine Fortsetzung schreibt die Summen dann
            als unbekannt (`null`) ins Protokoll.
        umschaltung: Die reduziert robuste Formulierung b1n samt Zustand der
            Umschaltung (`optimize/robust.py`), gebaut zu **diesen**
            Funktionalen, diesem Ziel und diesen Konstanten. Ohne Angabe
            rechnet die Schleife wie vor ihrem Einbau. Vor jeder Iteration
            wird das Kriterium geprueft; ab der Umschaltung wertet sie
            `umschaltung.auswerten` statt `funktionale.auswerten` aus.
        abschluss_verlauf: **Nur abschließen** (Neu fertigstellen, 28.11.2026): Der Lauf ist
            fertig; `start` ist sein letzter Entwurf, `erste_iteration` die Zahl seiner
            Iterationen, dies sein Verlauf. Es wird keine Iteration gerechnet, nur die
            Auswertung am Ende wie nach der letzten Iteration des alten Laufs; Verlauf,
            Iterationszahl und Abbruchgrund kommen aus dem alten Lauf. Das Dichtefeld ist damit
            bitgleich mit dem alten.
    """
    k = konstanten if konstanten is not None else Konstanten()
    if abschluss_verlauf is not None:
        abschluss_verlauf = list(abschluss_verlauf)
        if start is None:
            raise ValueError(
                "Zum Abschließen eines fertigen Laufs fehlt sein Entwurf (Startentwurf x)."
            )
        if not abschluss_verlauf or abschluss_verlauf[-1].iteration + 1 != erste_iteration:
            letzte_zeile = abschluss_verlauf[-1].iteration if abschluss_verlauf else None
            raise ValueError(
                f"Der Verlauf passt nicht zum Entwurf: Der Entwurf steht nach {erste_iteration} "
                f"Iterationen, die letzte Zeile des Verlaufs ist Iteration {letzte_zeile}."
            )
    bisher = _pruefe_rueckfaelle_bisher(rueckfaelle_bisher, erste_iteration)
    if not 0.0 < ziel_volumenanteil <= 1.0:
        raise ValueError(
            f"Der Zielvolumenanteil muss zwischen 0 und 1 liegen, angegeben ist "
            f"{ziel_volumenanteil}."
        )
    treiber = _baue_optimierer(optimierer, funktionale, ziel_volumenanteil, k)
    if umschaltung is not None:
        _pruefe_umschaltung_passt(umschaltung, treiber, funktionale, ziel_volumenanteil, k)
    if optimiererzustand:
        # **Vor dem ersten Schritt, nicht danach.** Der Zustand ist die
        # Vorgeschichte, aus der MMA seine Asymptoten bildet; spaeter
        # gesetzt haette der erste Schritt sie schon ohne sie gebildet.
        treiber.zustand_setzen(optimiererzustand)
    if normierungen is not None:
        # Aus demselben Grund vor dem ersten Schritt: `c_k` geht in die erste
        # Auswertung der Bedingung ein.
        _setze_normierungen(funktionale, normierungen)
    projektion = _finde_projektion(funktionale)

    if abschluss_verlauf is None and erste_iteration >= k.max_iterationen:
        raise ValueError(
            f"Der Lauf setzt bei Iteration {erste_iteration} ein, die Grenze liegt aber bei "
            f"{k.max_iterationen}. Es bliebe nichts zu rechnen."
        )

    if start is None:
        # Der Lauf soll zulaessig beginnen, also muss **rho_quer** den
        # Zielvolumenanteil treffen, nicht x. Der Filter erhaelt konstante
        # Felder, die Projektion nicht -- deshalb wird sie umgekehrt.
        x = np.full(funktionale.n_aktiv, float(ziel_volumenanteil))
        if projektion is not None:
            projektion.beta = k.beta(erste_iteration + _vorlauf(umschaltung))
            x = np.full(
                funktionale.n_aktiv,
                float(projektion.umkehrung(np.array([ziel_volumenanteil]))[0]),
            )
    else:
        x = np.asarray(start, dtype=np.float64).copy()
        if x.shape != (funktionale.n_aktiv,):
            raise ValueError(
                f"Der Startentwurf muss die Form ({funktionale.n_aktiv},) haben, angegeben "
                f"ist {x.shape}."
            )
    x = np.clip(x, k.x_min, k.x_max)

    protokoll: list[Protokollzeile] = []
    schreiber = None
    if protokoll_datei is not None:
        pfad = Path(protokoll_datei)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        # Ein fortgesetzter Lauf **haengt an**. Mit "w" waere der Verlauf der
        # Iterationen vor dem Checkpoint beim Fortsetzen verloren -- und genau
        # dieser Verlauf ist der Grund, warum es die Datei gibt. Beim Abschliessen
        # steht der alte Verlauf im neuen Ordner.
        modus = "a" if erste_iteration > 0 and abschluss_verlauf is None else "w"
        schreiber = pfad.open(modus, encoding="utf-8")

    werte = None
    abbruchgrund = "iterationsgrenze"
    geschafft = 0
    bis = k.max_iterationen if abschluss_verlauf is None else erste_iteration
    if abschluss_verlauf is not None:
        protokoll = list(abschluss_verlauf)
        if schreiber is not None:
            schreiber.writelines(zeile.als_json() + "\n" for zeile in protokoll)
        if konvergiert(protokoll, k, ziel_volumenanteil):
            abbruchgrund = "konvergiert"
    try:
        for iteration in range(erste_iteration, bis):
            beginn = time.perf_counter()

            p = k.strafexponent(iteration)
            # beta nach dem Plan, um den Vorlauf der adaptiven Fortsetzung verschoben (0 ohne sie).
            beta_jetzt = k.beta(iteration + _vorlauf(umschaltung))
            if projektion is not None:
                projektion.beta = beta_jetzt

            # Die Umschaltung entscheidet **vor** der Auswertung, mit dem
            # Grauanteil der vorigen Iteration: eine FE-Loesung je Iteration.
            robust = umschaltung is not None and umschaltung.pruefe_umschaltung(iteration, x)
            if robust:
                assert umschaltung is not None
                werte = umschaltung.auswerten(x, strafexponent=p)
            else:
                werte = funktionale.auswerten(x, strafexponent=p)
            if umschaltung is not None:
                umschaltung.merke_grauanteil(werte.grauanteil)
            if bezug is None:
                # Konzept: "Zielfunktion auf den Startwert normiert (c/c0)".
                bezug = werte.nachgiebigkeit if werte.nachgiebigkeit > 0.0 else 1.0

            g, dg = nebenbedingungen(werte, ziel_volumenanteil)
            zielwert, d_zielwert = werte.zielfunktion(bezug, k.stuetzgewicht)
            neu = treiber.schritt(x, zielwert, d_zielwert, g, dg)
            abstand = np.abs(neu - x)
            aenderung = float(abstand.max())
            # Die Wurzel aus dem Mittel der Quadrate: Sie faellt mit dem ganzen
            # Feld und nicht mit dem lautesten Element darin.
            aenderung_rms = float(np.sqrt(np.mean(abstand**2)))
            x = neu
            geschafft = iteration - erste_iteration + 1

            angaben = loeserfelder(werte.loesungen)
            if bisher is not None:
                bisher = (
                    bisher[0] + angaben["rueckfaelle_zustand"],
                    bisher[1] + angaben["rueckfaelle_adjungiert"],
                )
            if umschaltung is not None:
                angaben["phase"] = PHASE_ROBUST if robust else PHASE_VOR
                if robust:
                    angaben["v_dil"] = werte.volumenanteil
                    angaben["schranke_dil"] = werte.volumenschranke
            zeile = Protokollzeile(
                iteration=iteration,
                nachgiebigkeit=werte.nachgiebigkeit,
                stuetzbedarf=werte.stuetzbedarf,
                zonenstuetze=werte.zonenstuetze,
                verformung_mm=_verformung_mm(werte),
                frequenz_Hz=None if werte.frequenz is None else werte.frequenz.niedrigste_Hz,
                volumenanteil=werte.gedrucktes_volumen,
                grauanteil=werte.grauanteil,
                aenderung=aenderung,
                aenderung_rms=aenderung_rms,
                strafexponent=p,
                beta=beta_jetzt,
                sekunden=time.perf_counter() - beginn,
                rueckfaelle_zustand_bisher=None if bisher is None else bisher[0],
                rueckfaelle_adjungiert_bisher=None if bisher is None else bisher[1],
                **angaben,
            )
            protokoll.append(zeile)
            if schreiber is not None:
                schreiber.write(zeile.als_json() + "\n")
                schreiber.flush()
            if rueckmeldung is not None:
                rueckmeldung(zeile)
            if konvergiert(protokoll, k, ziel_volumenanteil):
                abbruchgrund = "konvergiert"
                break
            if k.beta_adaptiv and robust and beta_jetzt < k.beta_ende:
                assert umschaltung is not None
                plan = iteration + _vorlauf(umschaltung)
                stufenbeginn = (plan // k.beta_alle) * k.beta_alle
                if plan - stufenbeginn + 1 >= k.beta_adaptiv_mindestens and stufe_steht(
                    protokoll, k
                ):
                    # Die naechste Iteration beginnt die naechste Stufe des Plans.
                    sprung = stufenbeginn + k.beta_alle - (plan + 1)
                    umschaltung.zustand = replace(
                        umschaltung.zustand,
                        beta_vorlauf=umschaltung.zustand.beta_vorlauf + sprung,
                    )
            if checkpoint_datei is not None and geschafft % checkpoint_alle == 0:
                schreibe_checkpoint(
                    checkpoint_datei,
                    x,
                    iteration + 1,
                    bezug,
                    treiber.zustand(),
                    kennung,
                    _normierungen_von(funktionale),
                    funktionale.warmstart,
                    bisher,
                    None if umschaltung is None else umschaltung.zustand,
                )

    finally:
        if schreiber is not None:
            schreiber.close()

    if checkpoint_datei is not None:
        schreibe_checkpoint(
            checkpoint_datei,
            x,
            erste_iteration + geschafft,
            bezug,
            treiber.zustand(),
            kennung,
            _normierungen_von(funktionale),
            funktionale.warmstart,
            bisher,
            None if umschaltung is None else umschaltung.zustand,
        )

    # Der zurueckgegebene Zustand gehoert zum letzten Entwurf, nicht zum
    # vorletzten: einmal mit den Endwerten nachrechnen.
    #
    # **`nachfuehren=False`, und das ist keine Feinheit.** Diese Auswertung
    # dient dem Berichten, nicht dem Rechnen. Mit Nachfuehrung bekaeme `c_k`
    # eine weitere gedaempfte Stufe, und das berichtete `G` gehoerte damit zu
    # einem Zustand, den keine Iteration je benutzt hat -- gemessen 0,791
    # gegen 0,786. Auf diesem `G` beruht aber die Entscheidung, ob der Lauf
    # verworfen wird (`optimize/ablauf.py`), und der Checkpoint traegt den
    # Zustand der letzten Iteration. Berichtet wird deshalb, was die Schleife
    # wirklich gerechnet hat.
    letzte = erste_iteration + max(geschafft - 1, 0)
    if abschluss_verlauf is not None:
        # Wie nach der letzten Iteration des alten Laufs: mit deren p und beta.
        letzte = erste_iteration - 1
    if projektion is not None:
        projektion.beta = (
            protokoll[-1].beta if protokoll else k.beta(letzte + _vorlauf(umschaltung))
        )
    #
    # **Nach der Umschaltung** ist das die Auswertung nach b1n: `G` am
    # erodierten Entwurf ist das, was MMA gehalten hat, und daran entscheidet
    # `optimize/ablauf.py`. Die Nachgiebigkeit des Ergebnisses ist dagegen die
    # des gedruckten Entwurfs -- mit ihr rechnen Bericht und Nachweis --, und
    # dafuer kostet `abschluss` eine FE-Loesung mehr.
    p_letzte = k.strafexponent(letzte)
    abschluss = None
    # Ob b1n am **letzten** x auswertbar ist, wurde nur fuer das davor geprueft: Der letzte Schritt
    # kann den Lastweg im erodierten Entwurf gerissen haben, dann rechnet der Abschluss ohne b1n.
    if umschaltung is not None and umschaltung.zustand.umgeschaltet and umschaltung.lastweg_ok(x):
        werte = umschaltung.auswerten(
            x, strafexponent=p_letzte, nachfuehren=False, mit_ableitung=False
        )
        abschluss = umschaltung.abschluss(x, p_letzte, werte)
        nachgiebigkeit = abschluss.nachgiebigkeit_gedruckt
    else:
        werte = funktionale.auswerten(
            x, strafexponent=p_letzte, nachfuehren=False, mit_ableitung=False
        )
        nachgiebigkeit = werte.nachgiebigkeit

    return Ergebnis(
        x=x,
        dichte=werte.dichte,
        nachgiebigkeit=nachgiebigkeit,
        volumenanteil=werte.gedrucktes_volumen,
        grauanteil=werte.grauanteil,
        iterationen=geschafft if abschluss_verlauf is None else len(protokoll),
        abbruchgrund=abbruchgrund,
        protokoll=protokoll,
        warnungen=pruefe_konvergenz(protokoll, abbruchgrund),
        bezug=bezug,
        optimiererzustand=treiber.zustand(),
        festigkeit=werte.festigkeit,
        rueckfaelle_bisher=bisher,
        umschaltung=None if umschaltung is None else umschaltung.zustand,
        robust=abschluss,
        stuetzbedarf=werte.stuetzbedarf,
        stuetzgewicht=k.stuetzgewicht if werte.stuetzbedarf is not None else None,
        zonenstuetze=werte.zonenstuetze,
        verformung_mm=_verformung_mm(werte),
        grenzausnutzung=max((v.ausnutzung for v in werte.verformung), default=None),
        frequenz_Hz=None if werte.frequenz is None else werte.frequenz.niedrigste_Hz,
        erste_iteration=erste_iteration,
    )


def _verformung_mm(werte: Iterationswerte) -> tuple[float, ...] | None:
    return tuple(v.hoechste_mm for v in werte.verformung) or None


def _vorlauf(umschaltung: RobusteFormulierung | None) -> int:
    """Um wie viele Iterationen der beta-Plan vorauslaeuft (`Konstanten.beta_adaptiv`)."""
    return 0 if umschaltung is None else umschaltung.zustand.beta_vorlauf


def _pruefe_umschaltung_passt(
    umschaltung: RobusteFormulierung,
    treiber: Optimierer,
    funktionale: Funktionale,
    ziel: float,
    k: Konstanten,
) -> None:
    """Die robuste Formulierung muss zu diesem Lauf gehoeren.

    Sie teilt Kette, Operator und Bedingungen mit den Funktionalen und
    rechnet Gl. 13 mit ihrem Ziel und ihren Konstanten. Gehoert sie zu einem
    anderen Lauf, waere das ein still falsches Ergebnis.
    """
    if isinstance(treiber, OcOptimierer):
        raise ValueError(
            "Die reduziert robuste Formulierung (b1n) braucht MMA: Ihre Volumenbedingung "
            "hängt am dilatierten Entwurf und an der Schranke V*_dil, die OC-Bisektion "
            "kennt nur das Volumen der Kette."
        )
    if umschaltung.funktionale is not funktionale:
        raise ValueError("Die robuste Formulierung gehört zu anderen Funktionalen als der Lauf.")
    if umschaltung.ziel != float(ziel):
        raise ValueError(
            f"Die robuste Formulierung rechnet mit dem Ziel {umschaltung.ziel}, der Lauf mit "
            f"{ziel}."
        )
    if umschaltung.konstanten != k:
        raise ValueError(
            "Die robuste Formulierung wurde mit anderen Konstanten gebaut als der Lauf; "
            "Umschaltstufe, Schwellen und Takt müssen dieselben sein."
        )
