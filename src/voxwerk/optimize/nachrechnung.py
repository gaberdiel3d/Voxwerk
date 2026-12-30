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
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from voxwerk.core.bewegung import Kraftgrenze
from voxwerk.core.problem import REDUKTION_MIN_PROZENT, Aufgabe
from voxwerk.strength.pruefung import GRENZE, Festigkeitspruefung
from voxwerk.validation.kraftgrenzen import (
    VERDREHUNG,
    VERSCHIEBUNG,
    Grenzbefund,
    engste,
    pruefe_loesungen,
)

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
VOLL_OHNE_RESERVE = 0.9
"""Ab dieser Auslastung sagt das Programm, dass schon das Bauteil ohne Gewichtsreduktion an der
Grenze ist: Der Nachweis am Netz streut zwischen zwei Vernetzungen um 3 bis 10 %, und weniger
Material macht es nicht fester. Halter1: voll 0,94 bis 1,03 am Netz, mit 55 und 85 % Reduktion 1,22
und 1,18 (30.12.2026) [A]."""

VOLL_NETZPRUEFUNG_AB = 0.6
"""Ab dieser Auslastung am Voxelmodell wird das volle Teil auch am Netz geprüft. Am Netz kam an
Halter1 das 1,16- bis 1,27-Fache heraus (0,81 am Voxelmodell), am Motorhalter das 1,6-Fache bei
kleinen Werten (0,055 und 0,088); darunter bleibt es am Netz unter `VOLL_OHNE_RESERVE` [A]."""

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


RUNDUNG_VERDACHT = 1.5
"""Ab diesem Verhältnis zwischen Grenze und strengerer Grenze nennt der Text die Rundung als
Ursache. [A] -- gemessen nur am Motorhalter bei 1 mm: derselbe Entwurf gibt mit 1,5 Voxeln Rundung
0,69 mm nach, mit 0,5 Voxeln 0,148 mm, im Voxelmodell 0,133 mm (23.12.2026)."""

VOXEL_SPIELRAUM = 1.2
"""Bis zu diesem Vielfachen der Grenze am vollen Voxelmodell bricht der Lauf nicht ab. Das Modell
kann nachgiebiger sein als das Netz des Nachweises: Halter1 bei 1 mm verdreht sich voll um 0,512
gegen 0,457 Grad, also um das 1,12-fache (30.12.2026). [A] für andere Bauteile."""

VOLL_ABSTAND = 1.1
"""So weit über dem Wert des voll gefüllten Bauteils bleibt die Grenze eines weiteren Laufs. [A]"""

VERFORMUNG_SICHERHEIT = 0.98
"""Die strengere Grenze liegt so weit unter dem gemessenen Verhältnis, weil der Lauf seine Grenze
bis auf 2 % genau hält (`schleife.VERFORMUNG_TOLERANZ`)."""


@dataclass(frozen=True)
class Verformungsempfehlung:
    """Was der Nutzer erfährt, wenn das fertige Bauteil seine Verformungsgrenze überschreitet."""

    erreicht_mm: float
    """Die größte Verschiebung an den Lastflächen des fertigen Netzes."""

    grenze_mm: float
    im_lauf_mm: float
    """Womit ein weiterer Lauf rechnen soll, damit das fertige Netz die Grenze trifft."""

    reduktion_bestellt: float
    reduktion_empfohlen: int
    """Die bestellte Reduktion, wenn eine strengere Rechnung reichen kann, sonst weniger."""

    kraft: str = ""
    """Die Kraft, um deren eigene Grenze es geht; leer: die gemeinsame Verformungsgrenze."""

    einheit: str = "mm"
    """„Grad“, wenn es um eine Verdrehung geht; dann stehen auch die drei Längen in Grad."""

    @property
    def strenge(self) -> float:
        """Der Faktor auf alle Grenzen für einen weiteren Lauf."""
        return min(self.im_lauf_mm / self.grenze_mm, 1.0)

    def text(self) -> str:
        """Der Satz für Protokoll, Bericht und Rückfrage."""
        erreicht, grenze = _laenge(self.erreicht_mm), _laenge(self.grenze_mm)
        if not self.kraft:
            kopf = f"Das fertige Bauteil verformt sich um {erreicht} mm, erlaubt sind {grenze} mm."
        elif self.einheit == "Grad":
            kopf = (
                f"'{self.kraft}' verdreht sich am fertigen Bauteil um {erreicht} Grad, erlaubt "
                f"sind {grenze} Grad."
            )
        else:
            kopf = (
                f"'{self.kraft}' verschiebt sich am fertigen Bauteil um {erreicht} mm, erlaubt "
                f"sind {grenze} mm."
            )
        im_lauf = f"{_laenge(self.im_lauf_mm)} {self.einheit}"
        # Die Klammer trennt die Sätze auch für die Übersetzung: Endet dieser wie der Kopf auf
        # „mm.“, hält sie beide für einen.
        if self.reduktion_empfohlen >= math.floor(self.reduktion_bestellt):
            text = (
                f"{kopf} In der Optimierung war die Grenze eingehalten, das fertige Bauteil ist "
                f"nachgiebiger. Ein weiterer Lauf rechnet deshalb strenger (mit {im_lauf})."
            )
        else:
            text = (
                f"{kopf} Mit so wenig Material war die Grenze nicht zu erreichen. Empfohlen sind "
                f"{self.reduktion_empfohlen} % Gewichtsreduktion, das ist eine Schätzung. Ein "
                f"weiterer Lauf rechnet mit der Grenze {im_lauf}."
            )
        if self.im_lauf_mm * RUNDUNG_VERDACHT < self.grenze_mm:
            text += (
                " Der Unterschied ist groß, wahrscheinlich hat die Rundung dünne Streben "
                "geschwächt. Dann hilft auch eine kleinere Rundung mit „Neu fertigstellen“."
            )
        return text

    def nicht_unter(self, voll: float) -> Verformungsempfehlung:
        """Dieselbe Empfehlung, aber nie strenger, als das voll gefüllte Bauteil es kann.

        `voll`: der größte Grenzanteil am vollen Entwurfsraum (`groesster_grenzanteil`). Weniger
        Material kommt nicht darunter; ein Lauf mit strengerer Grenze liefe ihr nur hinterher
        (Motorhalter, 30.12.2026: verlangt wären 0,092 Grad, voll gefüllt sind es 0,114). Dann
        hilft nur mehr Material.
        """
        mindestens = min(VOLL_ABSTAND * voll, 1.0) * self.grenze_mm
        if self.im_lauf_mm >= mindestens:
            return self
        r = self.erreicht_mm / self.grenze_mm
        return replace(
            self,
            im_lauf_mm=mindestens,
            reduktion_empfohlen=min(
                self.reduktion_empfohlen, _weniger_reduktion(self.reduktion_bestellt, r)
            ),
        )

    def als_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def aus_json(cls, daten: dict[str, Any]) -> Verformungsempfehlung:
        return cls(
            erreicht_mm=float(daten["erreicht_mm"]),
            grenze_mm=float(daten["grenze_mm"]),
            im_lauf_mm=float(daten["im_lauf_mm"]),
            reduktion_bestellt=float(daten["reduktion_bestellt"]),
            reduktion_empfohlen=int(daten["reduktion_empfohlen"]),
            kraft=str(daten.get("kraft", "")),
            einheit=str(daten.get("einheit", "mm")),
        )


def _laenge(wert_mm: float) -> str:
    return f"{wert_mm:.3g}".replace(".", ",")


def _weniger_reduktion(bestellt: float, r: float) -> int:
    """Die Reduktion in ganzen Prozent, wenn das Material nicht reicht; `r`: erreicht / Grenze."""
    anteil = 1.0 - bestellt / 100.0
    neu = min(naechster_volumenanteil(anteil, r), 0.5 * (1.0 + anteil))
    empfohlen = min(math.floor(100.0 * (1.0 - neu) + 1e-9), math.ceil(bestellt) - 1)
    return max(empfohlen, int(REDUKTION_MIN_PROZENT))


def empfehle_bei_verformung(
    aufgabe: Aufgabe,
    erreicht_mm: float,
    im_lauf_erreicht_mm: float,
    im_lauf_eingehalten: bool,
    grenze: float | None = None,
    kraft: str = "",
    einheit: str = "mm",
) -> Verformungsempfehlung | None:
    """Wie ein weiterer Lauf die Verformungsgrenze am fertigen Netz trifft; `None`, wenn sie hält.

    Dünne Streben sind am fertigen Netz nachgiebiger als im Voxelmodell (gemessen am Motorhalter
    bei 1 mm: Netz zu Lauf 1,1 bis 1,4). Der nächste Lauf rechnet mit der Grenze geteilt durch
    dieses Verhältnis. Hielt schon der Lauf seine Grenze nicht, reicht das Material nicht; dann
    gibt die Formel von `naechster_volumenanteil` eine geringere Reduktion.

    `grenze`, `kraft`, `einheit`: die eigene Grenze einer Kraft (`Verformungsempfehlung`); ohne sie
    gilt die gemeinsame.
    """
    if grenze is None:
        grenze = aufgabe.ziel.verformung_mm
    if grenze is None or erreicht_mm <= grenze:
        return None
    verhaeltnis = max(erreicht_mm / im_lauf_erreicht_mm, 1.0) if im_lauf_erreicht_mm > 0 else 1.0
    im_lauf = grenze / verhaeltnis
    if verhaeltnis > 1.0:
        im_lauf *= VERFORMUNG_SICHERHEIT
    bestellt = float(aufgabe.ziel.gewichtsreduktion_prozent)
    empfohlen = int(math.floor(bestellt + 1e-9))
    if not im_lauf_eingehalten:
        empfohlen = _weniger_reduktion(bestellt, erreicht_mm / grenze)
    return Verformungsempfehlung(
        erreicht_mm=float(erreicht_mm),
        grenze_mm=float(grenze),
        im_lauf_mm=float(im_lauf),
        reduktion_bestellt=bestellt,
        reduktion_empfohlen=empfohlen,
        kraft=kraft,
        einheit=einheit,
    )


def lies_verformungsempfehlung(ordner: Path | str) -> Verformungsempfehlung | None:
    """Die Verformungsempfehlung aus dem `status.json` eines Laufs, oder `None`."""
    datei = Path(ordner) / STATUS_JSON
    if not datei.is_file():
        return None
    daten = json.loads(datei.read_text(encoding="utf-8")).get("verformungsempfehlung")
    return None if daten is None else Verformungsempfehlung.aus_json(daten)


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


def ganze_prozent(kennzahl: float) -> int:
    """Eine Ausnutzung in ganzen Prozent, aber nie „100 %“ für eine knapp verfehlte Grenze."""
    return math.ceil(100.0 * kennzahl) if kennzahl > 1.0 else round(100.0 * kennzahl)


def voll_text(auslastung: float) -> str:
    """Was gegen das Bauteil ohne Gewichtsreduktion spricht; leer, wenn es Reserve hat.

    Je Zeile ein Satz oder mehrere, die sich einzeln übersetzen lassen.
    """
    if auslastung <= VOLL_OHNE_RESERVE:
        return ""
    if auslastung > GRENZE:
        kopf = "Das Bauteil hält auch ohne Gewichtsreduktion nicht."
    else:
        kopf = "Das Bauteil ist schon ohne Gewichtsreduktion an der Grenze."
    return "\n".join(
        [
            kopf,
            f"Die Festigkeit mit deinem Sicherheitsfaktor ist zu {ganze_prozent(auslastung)} % "
            "ausgenutzt. Mit weniger Material wird es nicht fester.",
            "Ändern kannst du die Last, den Werkstoff, den Sicherheitsfaktor, die Lager oder das "
            "Bauteil selbst.",
        ]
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


def verformung_vollstaendig_gefuellt(aufgabe: Aufgabe, verfahren: str = "automatisch") -> float:
    """Die größte Verschiebung an den Lastflächen, wenn der Entwurfsraum ganz gefüllt ist (mm)."""
    _, loesungen = _loese_vollen_entwurfsraum(aufgabe, verfahren, None)
    return _groesste_verschiebung(aufgabe, loesungen)


def _groesste_verschiebung(aufgabe: Aufgabe, loesungen: Sequence[np.ndarray]) -> float:
    """Die größte Verschiebung an den Lastflächen über alle Lastfälle (mm)."""
    from voxwerk.optimize.verformung import lastknoten

    knoten = lastknoten(aufgabe.lastfaelle)
    return max(
        float(np.linalg.norm(np.asarray(u).reshape(-1, 3)[knoten], axis=1).max()) for u in loesungen
    )


def groesster_grenzanteil(
    aufgabe: Aufgabe,
    grenzen: Sequence[Kraftgrenze],
    gemeinsam_mm: float | None,
    loesungen: Sequence[np.ndarray],
) -> float:
    """Wie weit die engste Grenze für Verschiebung oder Verdrehung ausgenutzt ist (1: ganz).

    `grenzen` leer: Es gibt nur die gemeinsame Verformungsgrenze."""
    if grenzen:
        nummern = [fall.nummer for fall in aufgabe.lastfaelle]
        befund = engste(pruefe_loesungen(grenzen, nummern, loesungen, gemeinsam_mm))
        return 0.0 if befund is None else befund.anteil
    if gemeinsam_mm is None:
        raise ValueError("Es gibt keine Grenze für Verschiebung oder Verdrehung.")
    return _groesste_verschiebung(aufgabe, loesungen) / gemeinsam_mm


def grenzanteil_vollstaendig_gefuellt(
    aufgabe: Aufgabe, grenzen: Sequence[Kraftgrenze], gemeinsam_mm: float | None
) -> float:
    """`groesster_grenzanteil` am vollständig gefüllten Entwurfsraum."""
    _, loesungen = _loese_vollen_entwurfsraum(aufgabe, "automatisch", None)
    return groesster_grenzanteil(aufgabe, grenzen, gemeinsam_mm, loesungen)


def pruefe_verformungsziel(aufgabe: Aufgabe) -> str:
    """Vor dem Lauf: Ist die Verformungsgrenze überhaupt erreichbar?

    Voll gefüllt ist das Bauteil am steifsten. Nur mit Eigengewicht, Beschleunigung oder Fliehkraft
    kann weniger Material auch weniger Last heißen; dann ist es ein Hinweis (Rückgabe), kein
    Abbruch. Ebenso bei knapper Überschreitung (`VOXEL_SPIELRAUM`): Entschieden wird am Netz. Ohne
    Grenze und wenn sie erreichbar ist, kommt ein leerer Text zurück.

    Raises:
        ValueError: wenn die Grenze sicher nicht erreichbar ist.
    """
    if aufgabe.kraftgrenzen:
        befund = engste(_grenzen_voll(aufgabe))
        if befund is None or befund.eingehalten:
            return ""
        return _nicht_erreichbar(aufgabe, befund)
    grenze = aufgabe.ziel.verformung_mm
    if grenze is None:
        return ""
    voll = verformung_vollstaendig_gefuellt(aufgabe)
    if voll <= grenze:
        return ""
    return _nicht_erreichbar(aufgabe, Grenzbefund("", "", VERSCHIEBUNG, "alle", voll, grenze))


def _grenzen_voll(aufgabe: Aufgabe) -> list[Grenzbefund]:
    """Alle Grenzen am vollständig gefüllten Entwurfsraum."""
    _, loesungen = _loese_vollen_entwurfsraum(aufgabe, "automatisch", None)
    nummern = [fall.nummer for fall in aufgabe.lastfaelle]
    return pruefe_loesungen(aufgabe.kraftgrenzen, nummern, loesungen, aufgabe.ziel.verformung_mm)


def _satz_voll(b: Grenzbefund) -> str:
    erreicht, grenze = _laenge(b.erreicht), _laenge(b.grenze)
    if not b.kraft:
        return (
            f"Schon das voll gefüllte Bauteil verformt sich um {erreicht} mm, erlaubt sind "
            f"{grenze} mm."
        )
    if b.art == VERDREHUNG:
        return (
            f"Schon am voll gefüllten Bauteil verdreht sich '{b.kraft}' um {erreicht} Grad, "
            f"erlaubt sind {grenze} Grad."
        )
    return (
        f"Schon am voll gefüllten Bauteil verschiebt sich '{b.kraft}' um {erreicht} mm, erlaubt "
        f"sind {grenze} mm."
    )


def _nicht_erreichbar(aufgabe: Aufgabe, befund: Grenzbefund) -> str:
    satz = _satz_voll(befund)
    unsicher = any(fall.volumenlast is not None for fall in aufgabe.lastfaelle)
    if unsicher or befund.anteil <= VOXEL_SPIELRAUM:
        return f"{satz} Die Verformungsgrenze ist wahrscheinlich nicht erreichbar."
    raise ValueError(
        f"{satz} Die Verformungsgrenze ist damit nicht erreichbar: Erhöhe sie, oder ändere Last, "
        "Werkstoff, Lager oder Entwurfsraum."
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
    kraefte, loesungen = _loese_vollen_entwurfsraum(aufgabe, verfahren, vorlage)
    gesamt = 0.0
    for lastfall, kraft, u in zip(aufgabe.lastfaelle, kraefte, loesungen, strict=True):
        gesamt += float(lastfall.gewicht) * float(kraft @ u)
    return gesamt


def _loese_vollen_entwurfsraum(
    aufgabe: Aufgabe, verfahren: str, vorlage: Any
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Kräfte und Verschiebungen je Lastfall am vollständig gefüllten Entwurfsraum."""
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
    return kraefte, operator.loese_mehrere(skalierung, kraefte, verfahren)
