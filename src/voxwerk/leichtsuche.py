# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„So leicht wie möglich“: ganze Läufe, bis die größte Gewichtsreduktion gefunden ist, die hält.

Ablauf (Konzept, Abschnitt „So leicht wie möglich“): Die Schnellanalyse schätzt die erste
Reduktion, und der Nachweis am vollen Teil sagt, ob es überhaupt Reserve hat. Dann rechnet jede
Runde einen ganzen Lauf mit Nachweis (`projekt.rechne_projekt`), und `optimize/leichtsuche.py`
wählt aus den Prüfungen die nächste. Jede Runde behält ihren Ordner. Geliefert wird das leichteste
Ergebnis, das gehalten hat, nie eines, das nicht hält.

**Was „hält“ heißt:** Festigkeit am Voxelmodell und am fertigen Netz, die Verformungsgrenze am
fertigen Netz, ein zusammenhängendes Teil, das alle Lager und Lasten erreicht, und das Knicken,
wenn es verlangt ist. Mindestdicke und Brücken gehören zum Drucken; sie stehen im Bericht der Runde
und steuern die Suche nicht.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from voxwerk.config.lesen import ZielAngabe, hat_kraftgrenzen, lies_konfiguration
from voxwerk.config.schreiben import schreibe_konfiguration
from voxwerk.optimize.leichtsuche import (
    RUNDEN_MAX,
    Ende,
    Runde,
    Rundenbefund,
    bestes_ergebnis,
    naechste_runde,
    startreduktion,
)
from voxwerk.optimize.nachrechnung import (
    RUNDUNG_VERDACHT,
    ganze_prozent,
    lies_verformungsempfehlung,
    voll_text,
)
from voxwerk.urteil import (
    BEANSTANDET,
    NICHT_AUSFUEHRBAR,
    RUECKGABE_BEANSTANDET,
    STATUS_JSON,
)

START_OHNE_ANALYSE = 40
"""Die erste Reduktion, wenn die Schnellanalyse keine schätzen kann: ihre kleinste untersuchte."""

RUNDENDATEI = ".leicht_runde.yaml"
"""Die Konfiguration der laufenden Runde, neben der des Nutzers (ihre Pfade sind relativ)."""

_MIT_KENNZAHL = ("festigkeit", "netznachweis", "verformung", "knicken", "frequenzbereich")
"""Schritte des Urteils, deren Beanstandung schon in einer Kennzahl steckt."""

GRUND_TEXT = {
    "eingeschachtelt": "Genauer lässt sich die Grenze nicht eingrenzen, denn die Prüfungen "
    "streuen selbst um einige Prozent.",
    "runden": "Die Suche hört nach vier Runden auf.",
    "obergrenze": "Mehr Gewichtsreduktion ist nicht einstellbar.",
    "rand": "Weniger Gewichtsreduktion ist nicht einstellbar. Ändere Last, Werkstoff, Lager oder "
    "Entwurfsraum.",
    "haengt_nicht_am_material": "Die Auslastung sinkt mit mehr Material kaum. Eine einzelne "
    "Stelle bestimmt die Festigkeit: Schau in der Ansicht „Spannung optimiert“ nach, wo sie "
    "liegt, und verstärke das Bauteil dort oder verteile Last und Lager auf eine größere Fläche.",
    "ungeprueft": "Die Suche hört auf, denn das letzte Ergebnis ließ sich nicht prüfen. Ob es "
    "hält, ist damit offen; mehr Material hilft dagegen nicht.",
    "beendet": "Du hast die Suche beendet.",
}


class SucheBeendet(Exception):
    """Der Nutzer hat die Suche während einer Optimierung beendet."""


@dataclass(frozen=True)
class Suchergebnis:
    """Was die Suche geliefert hat."""

    befunde: tuple[Rundenbefund, ...]
    text: str
    """Der Satz für Konsole und Fenster."""

    rueckgabewert: int
    """Der des besten Laufs; ohne ein Ergebnis, das hält, „beanstandet“."""

    voll_reicht_nicht: bool = False
    """Ob schon das Bauteil ohne Gewichtsreduktion nicht oder nur knapp hält; dann lief keine
    Runde."""

    @property
    def bestes(self) -> Rundenbefund | None:
        return bestes_ergebnis(self.befunde)


def lies_befund(ordner: Path, reduktion: int) -> Rundenbefund:
    """Der Befund einer Runde aus dem `status.json` ihres Laufs.

    Raises:
        ValueError: wenn die Datei fehlt oder keine Messwerte trägt.
    """
    datei = Path(ordner) / STATUS_JSON
    daten: dict[str, Any] = json.loads(datei.read_text(encoding="utf-8")) if datei.is_file() else {}
    werte = daten.get("messwerte")
    if werte is None:
        raise ValueError(f"Der Lauf '{Path(ordner).name}' trägt keine Messwerte für die Suche.")
    kennzahlen: dict[str, float] = {}
    auslastungen = [werte[n] for n in ("auslastung_voxel", "auslastung_netz") if n in werte]
    if auslastungen:
        kennzahlen["festigkeit"] = float(max(auslastungen))
    if "grenzausnutzung" in werte:
        kennzahlen["verformung"] = float(werte["grenzausnutzung"])
    if werte.get("knickfaktor", 0.0) > 0.0:
        kennzahlen["knicken"] = 1.0 / float(werte["knickfaktor"])
    if "frequenzausnutzung" in werte:
        kennzahlen["frequenz"] = float(werte["frequenzausnutzung"])

    schritte: Mapping[str, Mapping[str, Any]] = daten.get("schritte", {})
    maengel = [
        str(schritte[name]["grund"])
        for name in _MIT_KENNZAHL
        if name in schritte and schritte[name]["zustand"] == NICHT_AUSFUEHRBAR
    ]
    erreicht = schritte.get("erreichbarkeit")
    if erreicht is not None and erreicht["zustand"] == BEANSTANDET:
        maengel.append(str(erreicht["grund"]))
    if int(werte["koerper"]) > 1:
        maengel.append(f"Das Bauteil zerfällt in {int(werte['koerper'])} lose Teile.")
    # Nur wenn sonst nichts dagegen spricht: Ist die Festigkeit schon am Voxelmodell überschritten
    # oder zerfällt das Bauteil, hilft mehr Material, auch ohne Nachweis.
    nachweis_fehlt = any(
        name in schritte and schritte[name]["zustand"] == NICHT_AUSFUEHRBAR
        for name in ("netznachweis", "verformung", "knicken", "frequenzbereich")
    )
    ungeprueft = (
        nachweis_fehlt
        and int(werte["koerper"]) == 1
        and (erreicht is None or erreicht["zustand"] != BEANSTANDET)
        and "festigkeit" in kennzahlen
        and all(w <= 1.0 for w in kennzahlen.values())
    )
    empfehlung = lies_verformungsempfehlung(ordner)
    # Ein so großer Unterschied zwischen Netz und Lauf kommt von dünnen Streben, nicht vom
    # Rechenmodell. Am Motorhalter (70 %: 2,31 mm am Netz, 0,19 mm im Lauf) werden daraus 0,039 mm.
    # Kein Lauf erreicht das, trotzdem hilft es: Bei 61 % frisch gerechnet zerfiel das Bauteil ohne
    # diese Grenze in zwei Teile, mit ihr hielt es mit 0,25 mm (30.12.2026, ein Bauteil [A]).
    zu_duenn = empfehlung is not None and empfehlung.strenge * RUNDUNG_VERDACHT < 1.0
    return Rundenbefund(
        reduktion=reduktion,
        kennzahlen=kennzahlen,
        maengel=tuple(maengel),
        ungeprueft=ungeprueft,
        ordner=Path(ordner),
        strenge=None if empfehlung is None else empfehlung.strenge,
        zu_duenn=zu_duenn,
    )


def pruefe_suche(konfiguration, kein_nachweis: bool) -> None:
    """Was die Suche braucht.

    Raises:
        ValueError: ohne Verformungsgrenze oder ohne den Nachweis am fertigen Netz.
    """
    if kein_nachweis:
        raise ValueError(
            "„So leicht wie möglich“ braucht den Nachweis am fertigen Netz: Er entscheidet, ob "
            "das Bauteil hält."
        )
    if konfiguration.ziel.verformung_mm is None and not hat_kraftgrenzen(konfiguration):
        raise ValueError(
            "„So leicht wie möglich“ braucht eine Verformungsgrenze. Ohne sie nähme die Suche "
            "Material weg, bis das Bauteil zerfällt. Setze „Verformung begrenzen“ und trage ein, "
            "wie weit sich das Bauteil unter Last bewegen darf, oder gib einer Kraft eine eigene "
            "Grenze."
        )


def _erste_reduktion(konfiguration, lage: str | None, melde: Callable[[str], None]):
    """(Reduktion der ersten Runde, Kennzahlen des vollen Entwurfsraums, Grund für keinen Lauf)."""
    from voxwerk.analyse.ablauf import analysiere

    faktor = float(konfiguration.material.sicherheitsfaktor)
    try:
        analyse = analysiere(
            konfiguration,
            sicherheit=max(faktor, 1.0),
            lage=lage,
            mit_grenzen=True,
            melde=melde,
        )
    except ValueError as fehler:
        # Eine kaputte Eingabe meldet gleich der erste Lauf; hier geht es nur um den Startwert.
        melde(f"  Die Schnellanalyse liefert keinen Startwert: {fehler}")
        return START_OHNE_ANALYSE, {}, ""
    voll = {"festigkeit": analyse.auslastung_voll * analyse.sicherheit_werkstoff}
    if voll["festigkeit"] > 1.0:
        return START_OHNE_ANALYSE, voll, voll_text(voll["festigkeit"])
    if analyse.grenzanteil_voll is not None:
        voll["verformung"] = analyse.grenzanteil_voll
    punkte: list[tuple[float, dict[str, float] | None]] = []
    for p in analyse.stuetzpunkte:
        if p.r is None:
            punkte.append((p.reduktion_prozent, None))
            continue
        kennzahlen = {"festigkeit": p.r * voll["festigkeit"]}
        if p.grenzanteil is not None:
            kennzahlen["verformung"] = p.grenzanteil
        punkte.append((p.reduktion_prozent, kennzahlen))
    if not any(k is not None for _, k in punkte):
        return START_OHNE_ANALYSE, voll, ""
    return startreduktion(punkte, voll), voll, ""


def _befundtext(b: Rundenbefund) -> str:
    """Eine Zeile je Runde, dazu je Mangel eine; jede für sich übersetzbar."""
    kopf = (
        f"{b.reduktion} % Gewichtsreduktion: hält."
        if b.haelt
        else f"{b.reduktion} % Gewichtsreduktion: nicht geprüft."
        if b.ungeprueft
        else f"{b.reduktion} % Gewichtsreduktion: hält nicht."
    )
    zeilen = [kopf]
    if b.kennzahlen:
        wert = {n: str(ganze_prozent(w)) for n, w in b.kennzahlen.items()}
        fest, weg = wert.get("festigkeit", "–"), wert.get("verformung", "–")
        knick = wert.get("knicken")
        zeilen.append(
            f"Ausgenutzt: Festigkeit {fest} %, Verformung {weg} %."
            if knick is None
            else f"Ausgenutzt: Festigkeit {fest} %, Verformung {weg} %, Knicken {knick} %."
        )
        if b.kennzahlen.get("frequenz", 0.0) > 1.0:
            zeilen.append("Im Frequenzbereich, der frei bleiben soll, schwingt das Bauteil mit.")
    return "\n".join([*zeilen, *b.maengel])


def _schlusstext(befunde: list[Rundenbefund], grund: str) -> str:
    bestes = bestes_ergebnis(befunde)
    if bestes is None and befunde and befunde[-1].ungeprueft:
        return "\n".join([grund, *(_befundtext(b) for b in befunde)])
    if bestes is None:
        kopf = "Kein Ergebnis hält alle Grenzen ein."
    else:
        kopf = f"Das leichteste Ergebnis, das hält, hat {bestes.reduktion} % Gewichtsreduktion."
    return "\n".join([kopf, grund, *(_befundtext(b) for b in befunde)])


def suche_leichtestes(
    konfigurationsdatei: str | Path,
    ordner_fuer: Callable[[int], Path],
    *,
    lage: str | None = None,
    kein_nachweis: bool = False,
    melde: Callable[[str], None] = print,
    je_iteration: Callable[[Any], None] | None = None,
    beendet: Callable[[], bool] = lambda: False,
    **laufangaben: Any,
) -> Suchergebnis:
    """Sucht die größte Gewichtsreduktion, die alle Grenzen einhält.

    Args:
        konfigurationsdatei: Wie bei `rechne_projekt`; ihre Reduktion wird nicht benutzt.
        ordner_fuer: Der Ausgabeordner zur Nummer der Runde (ab 1).
        beendet: Ob der Nutzer aufhören will. Gefragt wird je Iteration und zwischen den Runden;
            ein laufender Nachweis wird noch fertig.
        laufangaben: Alles Weitere für `rechne_projekt`.

    Raises:
        ValueError: ohne Verformungsgrenze oder Nachweis, und was die erste Runde meldet.
    """
    from voxwerk.geometry_in.aufbau import baue_aufgabe
    from voxwerk.projekt import pruefe_volles_teil, rechne_projekt

    pfad = Path(konfigurationsdatei)
    konfiguration = lies_konfiguration(pfad)
    pruefe_suche(konfiguration, kein_nachweis)

    def iteration(zeile) -> None:
        if beendet():
            raise SucheBeendet
        if je_iteration is not None:
            je_iteration(zeile)

    melde("So leicht wie möglich: Die Schnellanalyse schätzt die erste Gewichtsreduktion ...")

    def melde_analyse(text: str) -> None:
        # Die Analyse meldet sich nach jedem Kurzlauf; dort lässt sie sich beenden.
        if beendet():
            raise SucheBeendet
        melde(text)

    try:
        reduktion, voll, hindernis = _erste_reduktion(konfiguration, lage, melde_analyse)
    except SucheBeendet:
        return _ergebnis([], {}, GRUND_TEXT["beendet"])
    if not hindernis:
        if beendet():
            return _ergebnis([], {}, GRUND_TEXT["beendet"])
        aufbau = baue_aufgabe(konfiguration, bettflaeche=lage)
        hindernis = pruefe_volles_teil(konfiguration, aufbau, melde).text
    if hindernis:
        text = "\n".join([hindernis, "Deshalb startet die Suche nicht."])
        return Suchergebnis((), text, RUECKGABE_BEANSTANDET, voll_reicht_nicht=True)
    schritt: Runde | Ende = Runde(reduktion, None)
    befunde: list[Rundenbefund] = []
    codes: dict[int, int] = {}
    rundendatei = pfad.parent / RUNDENDATEI
    try:
        while isinstance(schritt, Runde):
            if beendet():
                schritt = Ende("beendet")
                break
            nummer = len(befunde) + 1
            ziel = ZielAngabe(
                "prozent", float(schritt.reduktion), konfiguration.ziel.verformung_mm
            ).mit_strenge(schritt.strenge, hat_kraftgrenzen(konfiguration))
            schreibe_konfiguration(rundendatei, replace(konfiguration, ziel=ziel))
            ordner = Path(ordner_fuer(nummer))
            melde(
                f"\nRunde {nummer} von höchstens {RUNDEN_MAX}: "
                f"{schritt.reduktion} % Gewichtsreduktion"
            )
            try:
                code = rechne_projekt(
                    rundendatei,
                    ordner,
                    lage=lage,
                    melde=melde,
                    je_iteration=iteration,
                    warmstart_aus=schritt.weiter_ab,
                    voll_pruefen=False,  # schon geschehen
                    **laufangaben,
                )
                befund = lies_befund(ordner, schritt.reduktion)
                codes[schritt.reduktion] = code
            except SucheBeendet:
                schritt = Ende("beendet")
                break
            except RuntimeError as fehler:
                # Der Entwurf trägt eine Last nicht mehr (`LastknotenOhneMaterial`) oder ist nicht
                # mehr zu lösen: zu wenig Material.
                befund = Rundenbefund(schritt.reduktion, {}, (str(fehler),))
            except (ValueError, OSError, MemoryError) as fehler:
                # Ein fertiges Ergebnis geht wegen einer späteren Runde nicht verloren.
                if bestes_ergebnis(befunde) is None:
                    raise
                grund = f"Die nächste Runde ließ sich nicht rechnen: {fehler}"
                return _ergebnis(befunde, codes, grund)
            befunde.append(befund)
            melde(f"\n{_befundtext(befund)}")
            schritt = naechste_runde(befunde, voll)
    finally:
        rundendatei.unlink(missing_ok=True)
    return _ergebnis(befunde, codes, GRUND_TEXT[schritt.art])


def _ergebnis(befunde: list[Rundenbefund], codes: Mapping[int, int], grund: str) -> Suchergebnis:
    bestes = bestes_ergebnis(befunde)
    code = RUECKGABE_BEANSTANDET if bestes is None else codes[bestes.reduktion]
    return Suchergebnis(tuple(befunde), _schlusstext(befunde, grund), code)
