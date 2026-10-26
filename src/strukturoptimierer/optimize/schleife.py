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
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from strukturoptimierer.design.stufen import HeavisideProjektion
from strukturoptimierer.fem.loeser import Warmstart
from strukturoptimierer.optimize.funktionale import Funktionale, Iterationswerte
from strukturoptimierer.optimize.optimierer import (
    BEWEGUNGSGRENZE,
    OC_DAEMPFUNG,
    X_MAX,
    X_MIN,
    MmaOptimierer,
    OcOptimierer,
    Optimierer,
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

    **`abbruch_aenderung` gilt fuer die Wurzel aus dem Mittel der Quadrate von
    `|dx|`, nicht fuer das Maximum.** Das Konzept nennt die **Groesse**
    ("Abbruchtoleranz 1e-3 fuer die Aenderung der Entwurfsvariablen", mit [A]
    als Annahme gekennzeichnet und "M2 stimmt sie ab"), nicht das **Mass**.
    Dass daraus das Maximum wurde, war eine Entscheidung der Umsetzung -- und
    genau sie machte die Schwelle unerreichbar: Einzelne Randelemente springen
    immer (Fehler 26), am Testteil stand bei Iteration 149 `max|dx| = 0,1696`,
    waehrend die Nachgiebigkeit ueber sechs Iterationen nur um 0,034 Prozent
    schwankte. Jeder Lauf fuhr deshalb die vollen 150 Iterationen, und
    `abbruchgrund` sagte immer dasselbe.

    Gemessen an den beiden Faellen aus `beta_ende.py`, Iteration fuer Iteration
    (`spikes/aenderungsmass.py`):

    | Mass, Schwelle | feuert (fein / aufgeloest) | Bauteil anders | dc |
    |---|---|---|---|
    | max <= 0,1 | **100** / 135 | 0,20 % / 0,12 % | 0,48 % / 0,03 % |
    | **rms <= 5e-3** | **137 / 128** | **0,00 % / 0,21 %** | 0,01 % / 0,05 % |
    | q99 <= 2e-2 | 137 / 128 | 0,00 % / 0,21 % | 0,01 % / 0,05 % |

    Drei Gruende fuer dieses Mass und diese Schwelle:

    1. **Der Maszstab ist nicht null**, sondern das, was ohnehin hingenommen
       wird: Der 150-Iterationen-Lauf unterscheidet sich selbst um 0,36 Prozent
       vom 250er. Ein Halt bei 128 weicht um 0,21 Prozent ab, also weniger.
    2. **Ein x-Mass kann den beta-Sprung nicht mit Konvergenz verwechseln.**
       Beim letzten Sprung (Iteration 100) springt `rms` auf 0,039 bzw. 0,040,
       weit ueber jede Schwelle. Ein Fenster ueber die **Nachgiebigkeit** sah
       dort die Ebene **vor** dem Sprung und feuerte bei 100 -- mit 11 bis 19
       Prozent Abweichung im Entwurf. Das Maximum feuert dort ebenfalls.
    3. **Die Fehlerrichtungen sind nicht gleich teuer.** Ein zu strenges
       Kriterium kostet nichts -- der Lauf geht bis zur Grenze, wie bisher. Ein
       zu lockeres kostet Qualität. Deshalb die strengere von zwei
       gleichwertigen Schwellen.

    Das Maximum bleibt im Protokoll (`aenderung`), weil das Konzept es dort
    ausdruecklich nennt; der Abbruch sieht auf `aenderung_rms`.

    `abbruch_grauanteil` ist nachgemessen und nicht geschaetzt. Zu Beginn liegt
    der Grauanteil bei rund 0,9 und in der Mitte des Laufs bei 0,6 bis 0,75.
    Ein auskonvergierter Entwurf erreichte mit beta = 8 noch 0,10 bis 0,17; mit
    beta = 16 sind es 0,027 bis 0,045. Die Schwelle 0,25 trennt den
    auskonvergierten Fall also weiterhin sauber vom noch breiigen ab, nur mit
    groesserem Abstand als frueher.
    """

    max_iterationen: int = 150
    abbruch_aenderung: float = 5e-3
    abbruch_grauanteil: float = 0.25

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

    def __post_init__(self) -> None:
        if self.max_iterationen < 1:
            raise ValueError(
                f"Es braucht mindestens eine Iteration, angegeben sind {self.max_iterationen}."
            )
        if self.abbruch_aenderung <= 0.0 or self.abbruch_grauanteil <= 0.0:
            raise ValueError("Die Abbruchschwellen müssen positiv sein.")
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

    def als_json(self) -> str:
        """Die Zeile als JSON, wie sie in `verlauf.jsonl` steht."""
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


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


# Vorsilbe fuer die Felder des Optimiererzustands in der Datei. Ohne sie waere
# ein Feld namens "x" oder "bezug" im Zustand nicht von den eigenen Feldern zu
# unterscheiden.
ZUSTAND_VORSILBE = "opt_"

# Die Warmstartvektoren im Checkpoint. Eigene Vorsilbe, damit sie sich nicht
# mit dem Optimiererzustand mischen -- der haengt an den Entwurfsvariablen,
# diese an den Freiheitsgraden.
WARMSTART_VORSILBE = "warm_"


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
    Normierungen der Festigkeitsbedingung oder ohne Warmstartvektoren
    ebenfalls `None`. Der Lauf bildet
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
        return Checkpoint(
            x=np.array(daten["x"], dtype=np.float64),
            iteration=int(daten["iteration"]),
            bezug=None if math.isnan(roh) else roh,
            zustand=zustand,
            kennung=kennung,
            warmstart=Warmstart.aus_feldern(warm) if warm else None,
            normierungen=normierungen,
        )


def _setze_normierungen(funktionale: Funktionale, normierungen: np.ndarray) -> None:
    """Setzt `c_k` je Festigkeitsbedingung aus einem Checkpoint.

    Die Laengen muessen stimmen: Eine Datei mit zwei Normierungen und eine
    Aufgabe mit einem Lastfall gehoeren nicht zusammen, und stillschweigend
    die erste zu nehmen waere ein falsch skalierter Lauf nach halbstuendigem
    Rechnen.
    """
    werte = np.asarray(normierungen, dtype=np.float64).ravel()
    if werte.size != len(funktionale.bedingungen):
        raise ValueError(
            f"Der Checkpoint trägt {werte.size} Normierungen, die Aufgabe hat aber "
            f"{len(funktionale.bedingungen)} Festigkeitsbedingungen. Der Checkpoint "
            "gehört zu einer anderen Aufgabe -- oder die Bedingung war damals "
            "abgeschaltet."
        )
    if np.any(~np.isfinite(werte)) or np.any(werte <= 0.0):
        raise ValueError(
            f"Die Normierungen im Checkpoint sind unbrauchbar: {werte}. Jede muss eine "
            "positive Zahl sein."
        )
    for bedingung, wert in zip(funktionale.bedingungen, werte, strict=True):
        bedingung.normierung = float(wert)


def _normierungen_von(funktionale: Funktionale) -> np.ndarray | None:
    """Die aktuellen `c_k`, oder `None` ohne Festigkeitsbedingung."""
    if not funktionale.bedingungen:
        return None
    return np.array([b.normierung for b in funktionale.bedingungen], dtype=np.float64)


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

    Als eigene Funktion und nicht in der Schleife, aus demselben Grund wie bei
    `darf_abbrechen`: In der Schleife waere sie nur ueber einen ganzen Lauf
    pruefbar, hier in Millisekunden.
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
    g = [werte.volumenanteil / ziel_volumenanteil - 1.0]
    dg = [werte.d_volumenanteil / ziel_volumenanteil]
    for bedingung, ableitung in zip(werte.festigkeit, werte.d_festigkeit, strict=True):
        g.append(bedingung.wert - 1.0)
        dg.append(ableitung)
    return np.array(g, dtype=np.float64), np.vstack(dg)


def _baue_optimierer(
    name: str, funktionale: Funktionale, ziel: float, konstanten: Konstanten
) -> Optimierer:
    kurz = name.strip().lower()
    # Eine Bedingung fuer das Volumen, dazu eine je Lastfall fuer die
    # Festigkeit -- dieselbe Reihenfolge wie in `nebenbedingungen`.
    anzahl = 1 + len(funktionale.bedingungen)
    if kurz == "mma":
        return MmaOptimierer(
            anzahl_variablen=funktionale.n_aktiv,
            anzahl_bedingungen=anzahl,
            bewegungsgrenze=konstanten.bewegungsgrenze,
            x_min=konstanten.x_min,
            x_max=konstanten.x_max,
        )
    if kurz == "oc":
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


# Wie viele aufeinanderfolgende Iterationen die Abbruchbedingung halten muss.
#
# **Warum nicht eine.** `rms|dx|` endet bei 0,004 bis 0,005, die Schwelle
# liegt bei 5e-3 -- also innerhalb der eigenen Schwankung. Der Abbruchpunkt
# war damit Zufall: Dieselbe Aufgabe brach bei 3 mm zwischen 100 und 135
# Iterationen ab, je nach Einstellung und Rundung. Das sind 35 Prozent
# Laufzeit, und bei 73 s je Iteration bei 1 mm rund 43 Minuten.
#
# Fehler 62 hat gezeigt, was daran haengt: Ein Rundungsunterschied von
# 1e-16 im Loeser entschied ueber 113 oder 114 Iterationen und damit ueber
# zwei Prozent im Ergebnis.
#
# **Das spart keine Zeit, es macht sie vorhersagbar** -- und erst dann
# laesst sich eine Aenderung gegen einen Bezugslauf messen. Solange die
# Streuung groesser ist als der Unterschied, den man pruefen will, misst
# der Vergleich nichts.
#
# Drei und nicht fuenf: Jede Iteration im Fenster kostet bei 1 mm 73 s,
# und drei reichen, um einen einzelnen Ausreisser nach unten abzufangen.
# Der Eintrag stand seit dem 13.10.2026 in der Vormerkliste.
ABBRUCH_FENSTER = 3

# Fenster, ueber das der Lauf am Ende auf Pendeln geprueft wird.
PRUEFFENSTER = 20
# Darueber gilt die Nachgiebigkeit als noch pendelnd.
PENDELGRENZE = 0.01


def darf_abbrechen(protokoll: Sequence[Protokollzeile], k: Konstanten) -> bool:
    """Ist der Lauf fertig? Die Abbruchregel an einer Stelle, nicht in der Schleife.

    Konzept: "Abbruch bei kleiner Aenderung von x und kleinem Grauanteil, dazu
    ein Iterationslimit."

    **Geprueft werden die letzten `ABBRUCH_FENSTER` Iterationen**, nicht
    nur die letzte: Die Schwelle liegt im Bereich der eigenen Schwankung
    der Groesse, und eine einzelne Unterschreitung war deshalb Zufall.
    Die Begruendung samt Zahlen steht bei `ABBRUCH_FENSTER`.

    Drei Bedingungen, alle noetig, und alle in jeder Iteration des
    Fensters:

    1. **Die Fortsetzung ist durch** (`fortsetzung_fertig_ab`). Vorher stehen p
       und beta noch nicht auf ihren Endwerten; ein Abbruch liesse den Lauf bei
       weichem Material und flacher Projektion stehen.
    2. **Die Aenderung der Entwurfsvariablen ist klein** -- gemessen an der
       Wurzel aus dem Mittel der Quadrate, nicht am Maximum. Warum, steht bei
       `Konstanten.abbruch_aenderung`.
    3. **Der Grauanteil ist klein.** Ein Entwurf, der noch breiig ist, ist
       nicht fertig, auch wenn er sich kaum noch bewegt.

    Als eigene Funktion, weil eine Regel, die in einer Schleife steht, nur
    ueber einen ganzen Lauf pruefbar ist -- und ein Lauf, der wirklich
    konvergiert, braucht ueber hundert Iterationen.
    """
    if len(protokoll) < ABBRUCH_FENSTER:
        return False
    return all(
        zeile.iteration + 1 >= k.fortsetzung_fertig_ab
        and zeile.aenderung_rms <= k.abbruch_aenderung
        and zeile.grauanteil <= k.abbruch_grauanteil
        for zeile in protokoll[-ABBRUCH_FENSTER:]
    )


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

GRENZE_BEDINGUNG = 1.0
"""Die Festigkeitsbedingung haelt bei `G_k <= 1`; siehe `Bedingungswert.haelt`."""


@dataclass(frozen=True)
class Zulaessigkeit:
    """Ob Volumen- und Festigkeitsbedingung beim Abbruch eingehalten waren.

    **Eine Auskunft, kein Kriterium.** `darf_abbrechen` sieht auf
    Fortsetzung, Aenderung und Grauanteil -- so nennt es das Konzept.
    Ein Lauf kann damit "konvergiert" melden und die Bedingung reissen.
    Das zu aendern waere eine Konzeptabweichung; es sichtbar zu machen
    ist keine.
    """

    massenabweichung: float
    masse_eingehalten: bool
    hoechste_bedingung: float | None
    abbruchgrund: str

    @property
    def festigkeit_eingehalten(self) -> bool | None:
        """`None`, wenn ohne Festigkeitsbedingung gerechnet wurde."""
        if self.hoechste_bedingung is None:
            return None
        return self.hoechste_bedingung <= GRENZE_BEDINGUNG

    @property
    def zulaessig(self) -> bool:
        return self.masse_eingehalten and self.festigkeit_eingehalten is not False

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
        vorne = "Beim Abbruch eingehalten: " if self.zulaessig else "Beim Abbruch: "
        return vorne + "; ".join(teile)

    @property
    def warnungen(self) -> tuple[str, ...]:
        """Gewarnt wird nur im eigentlich gemeinten Fall.

        An der Iterationsgrenze sagt `pruefe_konvergenz` schon, was los
        ist; zwei Warnungen zu derselben Sache sind eine zu viel.
        """
        if self.zulaessig or self.abbruchgrund == "iterationsgrenze":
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
    return Zulaessigkeit(
        massenabweichung=float(lauf.massenabweichung),
        masse_eingehalten=abs(float(lauf.massenabweichung)) <= MASSE_TOLERANZ,
        hoechste_bedingung=max(werte) if werte else None,
        abbruchgrund=str(lauf.ergebnis.abbruchgrund),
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
) -> Ergebnis:
    """Faehrt die SIMP-Schleife, bis sie konvergiert oder die Grenze erreicht.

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
    """
    k = konstanten if konstanten is not None else Konstanten()
    if not 0.0 < ziel_volumenanteil <= 1.0:
        raise ValueError(
            f"Der Zielvolumenanteil muss zwischen 0 und 1 liegen, angegeben ist "
            f"{ziel_volumenanteil}."
        )
    treiber = _baue_optimierer(optimierer, funktionale, ziel_volumenanteil, k)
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

    if erste_iteration >= k.max_iterationen:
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
            projektion.beta = k.beta(erste_iteration)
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
        # dieser Verlauf ist der Grund, warum es die Datei gibt.
        schreiber = pfad.open("a" if erste_iteration > 0 else "w", encoding="utf-8")

    werte = None
    abbruchgrund = "iterationsgrenze"
    geschafft = 0
    try:
        for iteration in range(erste_iteration, k.max_iterationen):
            beginn = time.perf_counter()

            p = k.strafexponent(iteration)
            if projektion is not None:
                projektion.beta = k.beta(iteration)

            werte = funktionale.auswerten(x, strafexponent=p)
            if bezug is None:
                # Konzept: "Zielfunktion auf den Startwert normiert (c/c0)".
                bezug = werte.nachgiebigkeit if werte.nachgiebigkeit > 0.0 else 1.0

            g, dg = nebenbedingungen(werte, ziel_volumenanteil)
            neu = treiber.schritt(
                x,
                werte.nachgiebigkeit / bezug,
                werte.d_nachgiebigkeit / bezug,
                g,
                dg,
            )
            abstand = np.abs(neu - x)
            aenderung = float(abstand.max())
            # Die Wurzel aus dem Mittel der Quadrate: Sie faellt mit dem ganzen
            # Feld und nicht mit dem lautesten Element darin.
            aenderung_rms = float(np.sqrt(np.mean(abstand**2)))
            x = neu
            geschafft = iteration - erste_iteration + 1

            zeile = Protokollzeile(
                iteration=iteration,
                nachgiebigkeit=werte.nachgiebigkeit,
                volumenanteil=werte.volumenanteil,
                grauanteil=werte.grauanteil,
                aenderung=aenderung,
                aenderung_rms=aenderung_rms,
                strafexponent=p,
                beta=k.beta(iteration),
                sekunden=time.perf_counter() - beginn,
            )
            protokoll.append(zeile)
            if schreiber is not None:
                schreiber.write(zeile.als_json() + "\n")
                schreiber.flush()
            if rueckmeldung is not None:
                rueckmeldung(zeile)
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
                )

            if darf_abbrechen(protokoll, k):
                abbruchgrund = "konvergiert"
                break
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
    if projektion is not None:
        projektion.beta = k.beta(letzte)
    werte = funktionale.auswerten(x, strafexponent=k.strafexponent(letzte), nachfuehren=False)

    return Ergebnis(
        x=x,
        dichte=werte.dichte,
        nachgiebigkeit=werte.nachgiebigkeit,
        volumenanteil=werte.volumenanteil,
        grauanteil=werte.grauanteil,
        iterationen=geschafft,
        abbruchgrund=abbruchgrund,
        protokoll=protokoll,
        warnungen=pruefe_konvergenz(protokoll, abbruchgrund),
        bezug=bezug,
        optimiererzustand=treiber.zustand(),
        festigkeit=werte.festigkeit,
    )
