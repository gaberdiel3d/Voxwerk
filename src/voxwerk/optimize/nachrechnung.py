# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Empfehlung, wenn die Festigkeit nicht hält.

**Nutzerentscheidung 18.12.2026 (Konzeptänderung).** Bis dahin rechnete das Programm bei
überschrittener Festigkeit selbst bis zu dreimal mit geringerer Gewichtsreduktion nach. Gemessen:
am Wandwinkel (0,8 mm) 137 min Nachrechnung neben 88 min Optimierung, ohne Fortschrittsanzeige;
am Kopfhalter bewertete sie jeden Durchlauf am **rohen** Feld mit der Schwelle 0,5, das gelieferte
Bauteil aber am geglätteten Feld mit der Netzschwelle (10,244 gegen 5,099 am selben Entwurf), und
konnte deshalb nie „hält“ melden. Seitdem schätzt das Programm **eine** Reduktion mit der Formel
des Konzepts und legt sie dem Nutzer vor: im Fenster als Rückfrage nach dem Lauf (Schieber auf der
Empfehlung, „Weiter mit neuen Werten“ rechnet ab dem letzten Ergebnis), auf der Kommandozeile als
Hinweis. Das Ziel der Konfiguration wird nie still geändert.

Konzept, "Vorgaben": `V_neu = V * (1 + 0,5 * (r - 1))`, `r` = Index geteilt durch die Grenze.

**Warum gedämpft.** `V * r` wäre ein Newton-Schritt auf eine Größe, die nicht linear vom Volumen
abhängt -- die Auslastung fällt mit mehr Material schneller als `1/V`, weil der Optimierer das
Material auch umverteilt. Mit 0,5 nähert sich die Schätzung von unten an. Sie bleibt eine
Heuristik ohne Garantie; das sagt der Text der Empfehlung.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from voxwerk.core.problem import REDUKTION_MIN_PROZENT, Aufgabe
from voxwerk.strength.pruefung import GRENZE, Festigkeitspruefung

# Konzept: "V_neu = V * (1 + 0,5 * (r - 1))".
ANNAEHERUNG = 0.5

STATUS_JSON = "status.json"
"""Dort steht die Empfehlung eines Laufs (`urteil.schreibe_status`, Schlüssel `empfehlung`)."""

GRUND_FORMEL = (
    "Geschätzt mit der Formel V · (1 + 0,5 · (Auslastung − 1)) aus der Auslastung dieses "
    "Laufs; nicht nachgerechnet."
)
GRUND_EINGESCHACHTELT = (
    "Die Formel verlangte mehr als den ganzen Entwurfsraum. Der volle Entwurfsraum hält, die "
    "bestellte Reduktion nicht; empfohlen ist die Mitte dazwischen. Nicht nachgerechnet."
)
GRUND_VOLL_REICHT_NICHT = (
    "Schon der vollständig gefüllte Entwurfsraum hält die Festigkeit nicht ein. "
    "Mehr Material kann es also nicht richten -- die Last, der Werkstoff, die "
    "Lagerung oder der Entwurfsraum selbst müssen sich ändern."
)
GRUND_AM_RAND = (
    f"Weniger Gewichtsreduktion geht nicht: Die Reduktion steht schon an der Untergrenze von "
    f"{REDUKTION_MIN_PROZENT:.0f} %. Ändern müssen sich Last, Werkstoff, Lagerung, "
    "Druckausrichtung oder Entwurfsraum."
)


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


@dataclass(frozen=True)
class Empfehlung:
    """Was der Nutzer nach einem Lauf erfährt, dessen Festigkeit nicht hält."""

    auslastung: float
    """Die Auslastung des gelieferten Bauteils (mittlerer Materialwert)."""

    auslastung_voll: float | None
    """Die Auslastung des vollständig gefüllten Entwurfsraums, `None` wenn nicht geprüft."""

    reduktion_bestellt: float
    """Die Gewichtsreduktion der Konfiguration, in Prozent."""

    reduktion_empfohlen: int | None
    """Die empfohlene Reduktion in ganzen Prozent (abgerundet, also eher mehr Material), oder
    `None`, wenn mehr Material nicht hilft oder nicht geht (`grund`)."""

    eingeschachtelt: bool
    """Ob die Formel über den Entwurfsraum hinausschoss und die Mitte empfohlen ist."""

    grund: str

    def text(self) -> str:
        """Der Satz für Protokoll, Bericht und Rückfrage."""
        kopf = (
            f"Die Festigkeit hält nicht: Auslastung {_zahl(self.auslastung)} bei "
            f"{_zahl(self.reduktion_bestellt, 0)} % Gewichtsreduktion (Grenze 1,0)."
        )
        if self.reduktion_empfohlen is None:
            return f"{kopf} {self.grund}"
        return (
            f"{kopf} Empfohlen sind {self.reduktion_empfohlen} % Gewichtsreduktion. Das ist eine "
            f"Schätzung: {self.grund}"
        )

    def als_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def aus_json(cls, daten: dict[str, Any]) -> Empfehlung:
        return cls(
            auslastung=float(daten["auslastung"]),
            auslastung_voll=None
            if daten["auslastung_voll"] is None
            else float(daten["auslastung_voll"]),
            reduktion_bestellt=float(daten["reduktion_bestellt"]),
            reduktion_empfohlen=None
            if daten["reduktion_empfohlen"] is None
            else int(daten["reduktion_empfohlen"]),
            eingeschachtelt=bool(daten["eingeschachtelt"]),
            grund=str(daten["grund"]),
        )


def _zahl(wert: float, stellen: int = 3) -> str:
    return f"{wert:.{stellen}f}".replace(".", ",")


def empfehle_reduktion(
    aufgabe: Aufgabe, auslastung: float, auslastung_voll: float | None
) -> Empfehlung | None:
    """Eine geringere Gewichtsreduktion, geschätzt aus der Auslastung -- `None`, wenn es hält.

    **Ein Schritt der Formel, keine Rechnung.** Schießt sie über den Entwurfsraum hinaus, wird
    die Mitte zwischen bestelltem Volumen und vollem Raum empfohlen (der volle Raum hält, das
    bestellte Volumen nicht). Abgerundet auf ganze Prozent, also eher etwas mehr Material, und
    immer unter der bestellten Reduktion, damit "Weiter" nicht dasselbe noch einmal rechnet.

    Raises:
        ValueError: bei einer unbrauchbaren Auslastung.
    """
    if not math.isfinite(auslastung) or auslastung < 0.0:
        raise ValueError(f"Die Auslastung ist keine brauchbare Zahl: {auslastung}.")
    if auslastung <= GRENZE:
        return None
    bestellt = float(aufgabe.ziel.gewichtsreduktion_prozent)

    def ergebnis(empfohlen: int | None, eingeschachtelt: bool, grund: str) -> Empfehlung:
        return Empfehlung(
            auslastung=float(auslastung),
            auslastung_voll=None if auslastung_voll is None else float(auslastung_voll),
            reduktion_bestellt=bestellt,
            reduktion_empfohlen=empfohlen,
            eingeschachtelt=eingeschachtelt,
            grund=grund,
        )

    if auslastung_voll is not None and auslastung_voll > GRENZE:
        return ergebnis(None, False, GRUND_VOLL_REICHT_NICHT)
    if bestellt <= REDUKTION_MIN_PROZENT:
        return ergebnis(None, False, GRUND_AM_RAND)
    anteil = aufgabe.ziel.verbleibender_anteil
    neu = naechster_volumenanteil(anteil, auslastung / GRENZE)
    eingeschachtelt = neu >= 1.0
    if eingeschachtelt:
        neu = 0.5 * (anteil + 1.0)
    empfohlen = math.floor(100.0 * (1.0 - neu) + 1e-9)
    empfohlen = min(empfohlen, math.ceil(bestellt) - 1)
    empfohlen = max(empfohlen, int(REDUKTION_MIN_PROZENT))
    return ergebnis(
        empfohlen, eingeschachtelt, GRUND_EINGESCHACHTELT if eingeschachtelt else GRUND_FORMEL
    )


def lies_empfehlung(ordner: Path | str) -> Empfehlung | None:
    """Die Empfehlung aus dem `status.json` eines Laufordners, `None` ohne Datei oder Eintrag."""
    datei = Path(ordner) / STATUS_JSON
    if not datei.is_file():
        return None
    daten = json.loads(datei.read_text(encoding="utf-8")).get("empfehlung")
    return None if daten is None else Empfehlung.aus_json(daten)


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
    voll geht nicht. Liegt sie ueber der Grenze, hilft keine geringere
    Reduktion, und `empfehle_reduktion` empfiehlt keine.

    Dass die Untergrenze haelt, heisst allerdings **nicht**, dass ein Lauf mit
    der empfohlenen Reduktion haelt: Der Optimierer verteilt das Material anders
    als "voll".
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
