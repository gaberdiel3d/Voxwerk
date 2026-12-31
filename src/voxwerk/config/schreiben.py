# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Konfigurationsdatei schreiben.

Konzept, gleich zu Anfang: "Die Konfigurationsdatei mit Versionsnummer ist
das Dateiformat, die spaetere GUI schreibt und liest sie nur." Und im
Abschnitt "Oberflaeche": "Die GUI schreibt und liest nur die
Konfigurationsdatei."

Gelesen wurde sie seit M1, **geschrieben nie** -- die Dateien sind von Hand
entstanden. Fuer die Oberflaeche ist der Schreiber die einzige Art, wie sie
ueberhaupt etwas festhaelt.

## Die Probe ist das Hin und Zurueck

Schreiben und wieder lesen muss dieselben Werte ergeben. Das faengt den
Fehler, den ein Schreiber macht: ein Feld zu vergessen. Dass die Datei
gueltiges YAML ist, sagt nichts -- das waere sie auch ohne die Haelfte der
Lager.

## Der Pfad der Geometriedatei

Der Leser loest ihn gegen den Ordner der Konfiguration auf; gespeichert ist
er danach absolut. Zurueckgeschrieben wird er **relativ** zum Ziel, damit
ein Projektordner umziehen kann, ohne dass die Datei nicht mehr gefunden
wird. Liegt das Ziel auf einem anderen Laufwerk, bleibt nur der absolute
Pfad -- dann steht er eben drin.

## Was nicht mitkommt

Kommentare. YAML-Kommentare gehen beim Lesen verloren, und ein Schreiber
kann sie nicht erfinden. Wer eine von Hand geschriebene Datei ueber die
Oberflaeche speichert, verliert seine Anmerkungen -- das ist unvermeidlich,
aber es sollte jemandem gesagt werden, bevor es passiert.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import yaml

if TYPE_CHECKING:
    from voxwerk.config.lesen import (
        AuswahlAngabe,
        Bettflaeche,
        Konfiguration,
    )
    from voxwerk.core.problem import DruckerVorgaben

# Die Reihenfolge der Abschnitte, wie das Konzept sie fuehrt. Eine Datei, die
# jedes Mal anders sortiert ist, laesst sich nicht vergleichen.
REIHENFOLGE = (
    "version",
    "modus",
    "bauraum",
    "druck",
    "material",
    "voxelgroesse_mm",
    "ziel",
    "lager",
    "federn",
    "symmetrie",
    "drehsymmetrie",
    "kraefte",
    "punktmassen",
    "geschuetzt",
    "beschleunigungen",
    "schwerkraft",
    "fliehkraft",
    "frequenzbereiche",
    "experte",
)


def _zahl(wert: Any) -> Any:
    """numpy-Zahlen in gewoehnliche, damit kein `!!python/object` entsteht."""
    if isinstance(wert, np.generic):
        return wert.item()
    if isinstance(wert, np.ndarray):
        return [_zahl(x) for x in wert.tolist()]
    if isinstance(wert, (list, tuple)):
        return [_zahl(x) for x in wert]
    if isinstance(wert, dict):
        return {k: _zahl(v) for k, v in wert.items()}
    if isinstance(wert, float) and wert.is_integer():
        # 45.0 statt 45.0 -- der Leser nimmt beides, aber 45 liest sich besser.
        return int(wert)
    return wert


def _auswahl(angabe: AuswahlAngabe) -> dict[str, Any]:
    """Eine Auswahl zurueck in die Form `{art: werte}`."""
    return {angabe.art: _zahl(angabe.werte)}


def _bettflaeche(flaeche: Bettflaeche) -> dict[str, Any]:
    return {
        "name": flaeche.name,
        "ebene": {
            "punkt_mm": _zahl(flaeche.punkt_mm),
            "normale": _zahl(flaeche.normale),
        },
    }


def _mindestdicke(d: DruckerVorgaben) -> dict[str, Any]:
    """Die Quelle der Mindestdicke, wie sie eingegeben wurde -- nie beide.

    Haken aus ohne Angabe: keines der Felder (beim Lesen gilt dann wieder 0, "nicht angegeben").
    """
    if not d.mindestdicke_angegeben:
        return {}
    if d.wandzahl is not None and d.wandbreite_mm is not None:
        return {"wandzahl": int(d.wandzahl), "wandbreite_mm": _zahl(d.wandbreite_mm)}
    return {"min_durchmesser_xy_mm": _zahl(d.min_durchmesser_xy_mm)}


def als_daten(konfiguration: Konfiguration, bezug: Path | None = None) -> dict[str, Any]:
    """Die Konfiguration als gewoehnliche Python-Daten.

    Args:
        konfiguration: Was geschrieben werden soll.
        bezug: Der Ordner, in dem die Datei liegen wird. Der Pfad zur
            Geometriedatei wird dagegen relativ gemacht. Ohne Angabe steht
            nur ihr Dateiname da.
    """
    from voxwerk.config.lesen import ALLE_LASTFAELLE

    bauraum: dict[str, Any] = {"datei": _geometriepfad(konfiguration.bauraum_datei, bezug)}
    if konfiguration.bauraum_einheit is not None:
        bauraum["einheit"] = konfiguration.bauraum_einheit

    d = konfiguration.drucker
    if konfiguration.modus == "isotrop" and konfiguration.version < 2:
        raise ValueError(
            "Eine isotrope Konfiguration braucht 'version: 2' (das Feld 'modus' gibt es erst dort)."
        )
    druck: dict[str, Any] = {
        "schichthoehe_mm": _zahl(d.schichthoehe_mm),
        "ueberhangwinkel_grad": _zahl(d.ueberhangwinkel_grad),
        "bruecken_laenge_mm": _zahl(d.bruecken_laenge_mm),
        "bruecke_aktiv": bool(d.bruecke_aktiv),
        "support_aktiv": d.ueberhangfilter_aktiv,
        "mindestdicke_aktiv": bool(d.mindestdicke_aktiv),
        **_mindestdicke(d),
        "druckrichtungen": [_bettflaeche(f) for f in konfiguration.bettflaechen],
        "richtung_wahl": konfiguration.richtung_wahl,
    }
    if d.stuetzmodus is not None:
        druck["stuetzmodus"] = d.stuetzmodus

    kraefte = []
    punktmassen = []
    for k in konfiguration.kraefte:
        if k.masse_g is not None:
            punktmassen.append(
                {
                    "name": k.name,
                    "masse_g": _zahl(float(k.masse_g)),
                    "schwerpunkt_mm": _zahl(k.angriffspunkt_mm),
                    "auswahl": _auswahlen(k),
                    # Nur wenn gesetzt: Sonst bleibt die Datei für ältere Programme lesbar.
                    **({"verbindet_starr": True} if k.verbindet_starr else {}),
                    **_bewegungsgrenzen(k),
                }
            )
            continue
        eintrag: dict[str, Any] = {
            "name": k.name,
            "lastfall": int(k.lastfall),
            "auswahl": _auswahlen(k),
        }
        if k.druck_MPa is not None:
            eintrag["druck_MPa"] = float(k.druck_MPa)
        else:
            eintrag["kraft_N"] = _zahl(k.kraft_N)
        if k.angriffspunkt_mm is not None:
            eintrag["angriffspunkt_mm"] = _zahl(k.angriffspunkt_mm)
        if k.torsion_Nmm is not None:
            eintrag["torsion_Nmm"] = float(k.torsion_Nmm)
        eintrag["moment_Nmm"] = _zahl(k.moment_Nmm)
        # Nur schreiben, was vom Vorgabewert abweicht -- sonst waechst die
        # Datei mit Zeilen, die nichts sagen.
        if k.verteilung != "gleichmaessig":
            eintrag["verteilung"] = k.verteilung
        if k.gegenanteil is not None:
            eintrag["gegenanteil"] = float(k.gegenanteil)
        if k.drehbereich is not None:
            eintrag["drehbereich"] = {
                "von_grad": float(k.drehbereich.von_grad),
                "bis_grad": float(k.drehbereich.bis_grad),
                "achse": k.drehbereich.achse,
            }
        eintrag.update(_bewegungsgrenzen(k))
        kraefte.append(eintrag)

    ergebnis = {
        "version": int(konfiguration.version),
        "bauraum": bauraum,
        "material": konfiguration.material_name,
        "voxelgroesse_mm": _zahl(konfiguration.voxelgroesse_mm),
        "ziel": {
            "gewichtsreduktion": {konfiguration.ziel.einheit: _zahl(konfiguration.ziel.wert)},
            # Nur wenn gesetzt: Ohne Grenze bleibt die Datei wie vorher.
            **{
                feld: float(wert)
                for feld in ("verformung_mm", "verformung_im_lauf_mm", "grenzen_im_lauf")
                if (wert := getattr(konfiguration.ziel, feld)) is not None
            },
        },
        "lager": [_lager(g) for g in konfiguration.lager],
        "kraefte": kraefte,
        "geschuetzt": [
            {"name": g.name, "auswahl": _auswahl(g.auswahl)} for g in konfiguration.geschuetzt
        ],
        "experte": _zahl(dict(konfiguration.experte)),
    }
    if konfiguration.version >= 2:
        ergebnis["modus"] = konfiguration.modus
    if konfiguration.modus != "isotrop":
        ergebnis["druck"] = druck
    if konfiguration.federn:
        ergebnis["federn"] = [
            {
                "name": f.name,
                "auswahl": _auswahlen(f),
                "steifigkeit_N_mm": _zahl(f.steifigkeit_N_mm),
            }
            for f in konfiguration.federn
        ]
    if konfiguration.symmetrie:
        ergebnis["symmetrie"] = [
            {
                "name": s.name,
                "ebene": {"punkt_mm": _zahl(s.punkt_mm), "normale": _zahl(s.normale)},
            }
            for s in konfiguration.symmetrie
        ]
    dreh = konfiguration.drehsymmetrie
    if dreh is not None:
        ergebnis["drehsymmetrie"] = {
            "achse_punkt_mm": _zahl(dreh.achse_punkt_mm),
            "achse_richtung": _zahl(dreh.achse_richtung),
            "nullpunkt_mm": _zahl(dreh.nullpunkt_mm),
            "anzahl": int(dreh.anzahl),
            "gespiegelt": bool(dreh.gespiegelt),
        }
    if punktmassen:
        ergebnis["punktmassen"] = punktmassen
    if konfiguration.beschleunigungen:
        ergebnis["beschleunigungen"] = [_beschleunigung(b) for b in konfiguration.beschleunigungen]
    sw = konfiguration.schwerkraft
    if sw is not None:
        eintrag_sw: dict[str, Any] = {
            "lastfall": "alle" if sw.lastfall == ALLE_LASTFAELLE else int(sw.lastfall),
            "richtung": _zahl(sw.richtung),
        }
        if sw.beschleunigung_m_s2 != 9.80665:
            eintrag_sw["beschleunigung_m_s2"] = float(sw.beschleunigung_m_s2)
        ergebnis["schwerkraft"] = eintrag_sw
    fl = konfiguration.fliehkraft
    if fl is not None:
        ergebnis["fliehkraft"] = {
            "lastfall": int(fl.lastfall),
            "achse_punkt_mm": _zahl(fl.achse_punkt_mm),
            "achse_richtung": _zahl(fl.achse_richtung),
            "drehzahl_U_min": float(fl.drehzahl_U_min),
        }
    if konfiguration.frequenzbereiche:
        ergebnis["frequenzbereiche"] = [
            {"name": b.name, "von_Hz": _zahl(float(b.von_Hz)), "bis_Hz": _zahl(float(b.bis_Hz))}
            for b in konfiguration.frequenzbereiche
        ]
    return ergebnis


def _bewegungsgrenzen(k) -> dict[str, Any]:
    """Die eigenen Grenzen einer Kraft; ohne sie bleibt die Datei wie vorher."""
    aus: dict[str, Any] = {}
    if k.verschiebung_mm is not None:
        aus["verschiebung_mm"] = float(k.verschiebung_mm)
        aus["verschiebung_richtung"] = k.verschiebung_richtung
    if k.verdrehung_grad is not None:
        aus["verdrehung_grad"] = float(k.verdrehung_grad)
    return aus


def _beschleunigung(b) -> dict[str, Any]:
    eintrag: dict[str, Any] = {
        "name": b.name,
        "lastfall": int(b.lastfall),
        "richtung": _zahl(b.richtung),
        "wert_g": _zahl(float(b.wert_g)),
    }
    if b.gegenanteil is not None:
        eintrag["gegenanteil"] = float(b.gegenanteil)
    return eintrag


def _auswahlen(eintrag) -> Any:
    """Die Auswahl eines Eintrags: eine Zuordnung, bei mehreren eine Liste von Zuordnungen."""
    if not getattr(eintrag, "weitere_auswahlen", ()):
        return _auswahl(eintrag.auswahl)
    return [_auswahl(a) for a in eintrag.auswahlen]


def _lager(g) -> dict[str, Any]:
    """Ein Lager; die Richtungen stehen nur in der Datei, wenn es nicht alle drei sind."""
    eintrag: dict[str, Any] = {"name": g.name, "auswahl": _auswahlen(g)}
    if tuple(g.richtungen) != ("x", "y", "z"):
        eintrag["richtungen"] = list(g.richtungen)
    return eintrag


def _geometriepfad(datei: Path, bezug: Path | None) -> str:
    """Der Pfad zur Geometriedatei, relativ zum Ziel, wenn es geht."""
    if bezug is None:
        return datei.name
    try:
        return os.path.relpath(datei, bezug).replace("\\", "/")
    except ValueError:
        # Anderes Laufwerk -- dann bleibt nur der ganze Pfad.
        return str(datei)


def als_yaml(konfiguration: Konfiguration, bezug: Path | None = None) -> str:
    """Die Konfiguration als YAML-Text, in der Reihenfolge des Konzepts."""
    daten = als_daten(konfiguration, bezug)
    teile = []
    for schluessel in REIHENFOLGE:
        if schluessel not in daten:
            continue
        teile.append(
            yaml.safe_dump(
                {schluessel: daten[schluessel]},
                allow_unicode=True,
                sort_keys=False,
                default_flow_style=False,
            )
        )
    uebrig = [s for s in daten if s not in REIHENFOLGE]
    if uebrig:
        raise ValueError(
            "Beim Schreiben blieben Felder übrig, für die es keine Reihenfolge gibt: "
            f"{', '.join(uebrig)}. Sie würden sonst still fehlen."
        )
    return "".join(teile)


def schreibe_konfiguration(pfad: str | Path, konfiguration: Konfiguration) -> Path:
    """Schreibt die Konfiguration als YAML-Datei und gibt den Pfad zurueck."""
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(als_yaml(konfiguration, ziel.parent), encoding="utf-8")
    return ziel
