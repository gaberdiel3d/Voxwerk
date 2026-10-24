"""Materialprofile aus YAML lesen.

Bildet `materials/pla_basic.yaml` ab (Konzept, "Materialprofil (Entwurf)").

Grundsatz aus dem Konzept: "Keine stillen Annahmen bei Nutzereingaben:
Fehlende oder widersprüchliche Angaben fuehren zu einer klaren Meldung und zu
Abbruch, nicht zu einem Standardwert." Nur Felder, die das Konzept selbst als
Voreinstellung fuehrt (Sicherheitsfaktor, Streuung, Datenqualitaet,
Probenprofil), haben hier einen Standardwert.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from strukturoptimierer.config.pruefung import (
    abschnitt,
    lies_yaml,
    pruefe_felder,
    zahl,
)
from strukturoptimierer.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)

PFLICHTFELDER = ("name", "steifigkeit", "festigkeit", "dichte_t_mm3")
BEKANNTE_FELDER = (
    *PFLICHTFELDER,
    "sicherheitsfaktor",
    "streuung",
    "datenqualitaet",
    "probenprofil",
    "hersteller",
    "klasse",
)
STEIFIGKEIT_FELDER = ("E1_MPa", "E3_MPa", "nu12", "nu13", "G13_MPa")
FESTIGKEIT_FELDER = ("Xt_MPa", "Xc_MPa", "Zt_MPa", "Zc_MPa", "S_MPa")
STREUUNG_FELDER = ("Zt", "S", "G13")


def profil_aus_daten(daten: dict[str, Any], wo: str = "dem Materialprofil") -> Werkstoffprofil:
    """Baut ein geprueftes Werkstoffprofil aus bereits gelesenen Daten."""
    pruefe_felder(daten, BEKANNTE_FELDER, wo)
    for feld in PFLICHTFELDER:
        if feld not in daten:
            raise ValueError(f"Das Feld '{feld}' fehlt in {wo}.")

    name = daten["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Das Feld 'name' in {wo} muss ein nicht leerer Text sein.")

    steif = abschnitt(daten, "steifigkeit", wo)
    pruefe_felder(steif, STEIFIGKEIT_FELDER, f"{wo}, Abschnitt 'steifigkeit'")
    kennwerte = OrthotropeKennwerte(
        E1_MPa=zahl(steif, "E1_MPa", wo),
        E3_MPa=zahl(steif, "E3_MPa", wo),
        nu12=zahl(steif, "nu12", wo),
        nu13=zahl(steif, "nu13", wo),
        G13_MPa=zahl(steif, "G13_MPa", wo),
    )

    fest = abschnitt(daten, "festigkeit", wo)
    pruefe_felder(fest, FESTIGKEIT_FELDER, f"{wo}, Abschnitt 'festigkeit'")
    festigkeiten = Festigkeiten(
        Xt_MPa=zahl(fest, "Xt_MPa", wo),
        Xc_MPa=zahl(fest, "Xc_MPa", wo),
        Zt_MPa=zahl(fest, "Zt_MPa", wo),
        Zc_MPa=zahl(fest, "Zc_MPa", wo),
        S_MPa=zahl(fest, "S_MPa", wo),
    )

    streuung = Streuung()
    if "streuung" in daten:
        roh = abschnitt(daten, "streuung", wo)
        pruefe_felder(roh, STREUUNG_FELDER, f"{wo}, Abschnitt 'streuung'")
        streuung = Streuung(
            Zt=float(roh.get("Zt", 0.0)),
            S=float(roh.get("S", 0.0)),
            G13=float(roh.get("G13", 0.0)),
        )

    datenqualitaet = daten.get("datenqualitaet", 1)
    if isinstance(datenqualitaet, bool) or not isinstance(datenqualitaet, int):
        raise ValueError(
            f"Das Feld 'datenqualitaet' in {wo} muss 1, 2 oder 3 sein, angegeben ist "
            f"{datenqualitaet!r}."
        )
    probenprofil = daten.get("probenprofil", "")
    if not isinstance(probenprofil, str):
        raise ValueError(f"Das Feld 'probenprofil' in {wo} muss ein Text sein.")

    # **Hersteller und Klasse sind freiwillig.** Ein Profil, das ein
    # Nutzer von Hand angelegt hat, soll nicht ungueltig werden, nur
    # weil es sie nicht nennt; sortiert wird es dann unter "(ohne)".
    texte = {}
    for feld in ("hersteller", "klasse"):
        wert = daten.get(feld, "")
        if not isinstance(wert, str):
            raise ValueError(f"Das Feld '{feld}' in {wo} muss ein Text sein.")
        texte[feld] = wert.strip()

    return Werkstoffprofil(
        name=name,
        steifigkeit=kennwerte,
        festigkeit=festigkeiten,
        dichte_t_mm3=zahl(daten, "dichte_t_mm3", wo),
        sicherheitsfaktor=zahl(daten, "sicherheitsfaktor", wo)
        if "sicherheitsfaktor" in daten
        else 2.0,
        streuung=streuung,
        datenqualitaet=datenqualitaet,
        probenprofil=probenprofil,
        hersteller=texte["hersteller"],
        klasse=texte["klasse"],
    )


def lies_profil(pfad: str | Path) -> Werkstoffprofil:
    """Liest ein Materialprofil aus einer YAML-Datei."""
    pfad = Path(pfad)
    return profil_aus_daten(lies_yaml(pfad), f"'{pfad}'")


def schreibe_profil(pfad: str | Path, profil: Werkstoffprofil) -> Path:
    """Schreibt ein Materialprofil als YAML und gibt den Pfad zurueck.

    Konzept, "Sicherheitsfaktor": Er "wird im Materialprofil eingestellt
    (Profildatei **oder Material-Dialog der GUI**)". Damit die Oberflaeche
    mehr sein kann als ein Anzeigefenster, muss sie das Profil schreiben
    koennen -- in die Konfigurationsdatei gehoert der Wert ausdruecklich
    nicht ("gehoert nicht zu den Eingaben der Studie").

    **Geprueft wird vor dem Schreiben**, nicht erst beim naechsten Lesen:
    Eine Datei, die das Programm selbst nicht mehr oeffnet, waere die
    unangenehmste Art, eine Eingabe abzulehnen.

    Kommentare gehen verloren -- YAML verliert sie schon beim Lesen. Wer
    eine von Hand gepflegte Profildatei ueberschreibt, verliert seine
    Anmerkungen; das mitgelieferte Beispielprofil lebt davon.

    Raises:
        ValueError: wenn das Profil so nicht wieder gelesen werden koennte.
    """
    import yaml

    if profil.sicherheitsfaktor < 1.0:
        raise ValueError(
            f"Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist "
            f"{profil.sicherheitsfaktor:g}. Ein Wert darunter hieße, mehr Spannung "
            "zuzulassen als der Werkstoff trägt."
        )

    daten = {
        "name": profil.name,
        "steifigkeit": {
            "E1_MPa": profil.steifigkeit.E1_MPa,
            "E3_MPa": profil.steifigkeit.E3_MPa,
            "nu12": profil.steifigkeit.nu12,
            "nu13": profil.steifigkeit.nu13,
            "G13_MPa": profil.steifigkeit.G13_MPa,
        },
        "festigkeit": {
            "Xt_MPa": profil.festigkeit.Xt_MPa,
            "Xc_MPa": profil.festigkeit.Xc_MPa,
            "Zt_MPa": profil.festigkeit.Zt_MPa,
            "Zc_MPa": profil.festigkeit.Zc_MPa,
            "S_MPa": profil.festigkeit.S_MPa,
        },
        "streuung": {
            "Zt": profil.streuung.Zt,
            "S": profil.streuung.S,
            "G13": profil.streuung.G13,
        },
        "dichte_t_mm3": profil.dichte_t_mm3,
        "sicherheitsfaktor": profil.sicherheitsfaktor,
        "datenqualitaet": profil.datenqualitaet,
        "probenprofil": profil.probenprofil,
        "hersteller": profil.hersteller,
        "klasse": profil.klasse,
    }
    # Die Probe, bevor etwas auf die Platte geht.
    profil_aus_daten(daten, "dem zu schreibenden Profil")

    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(
        yaml.safe_dump(daten, allow_unicode=True, sort_keys=False, default_flow_style=False),
        encoding="utf-8",
    )
    return ziel


def finde_profil_in_quellen(name: str, quellen) -> tuple[Werkstoffprofil, Path]:
    """Sucht ein Profil der Reihe nach in mehreren Ordnern.

    Die Rangfolge steckt in der Reihenfolge der Quellen (siehe
    `config.lesen.profilquellen`): Der erste Treffer gewinnt.

    Returns:
        Das Profil und der Ordner, aus dem es kam. Der Ordner gehoert
        in den Bericht -- bei gleichnamigen Profilen in zwei Ordnern ist
        sonst nicht zu sagen, welches gerechnet wurde.

    Raises:
        ValueError: wenn kein Ordner es hat. Die Meldung nennt alle
            durchsuchten Orte und was dort liegt.
    """
    orte = [Path(q) for q in quellen]
    for ordner in orte:
        for endung in (".yaml", ".yml"):
            kandidat = ordner / f"{name}{endung}"
            if kandidat.is_file():
                return lies_profil(kandidat), ordner
    vorhanden = sorted({p.stem for ordner in orte for p in ordner.glob("*.y*ml")})
    raise ValueError(
        f"Das Materialprofil '{name}' gibt es in keinem der durchsuchten Ordner: "
        + ", ".join(str(o) for o in orte)
        + ". "
        + (f"Vorhanden sind: {', '.join(vorhanden)}." if vorhanden else "Alle sind leer.")
    )


def profilnamen_aus_quellen(quellen) -> list[str]:
    """Alle Profilnamen aus allen Quellen, sortiert und ohne doppelte.

    Fuer das Auswahlmenue. Liegt derselbe Name in zwei Ordnern, steht er
    einmal da -- gerechnet wird der aus dem naechsten Ordner, und genau
    den liefert `finde_profil_in_quellen`.
    """
    namen: set[str] = set()
    for ordner in quellen:
        namen.update(p.stem for p in Path(ordner).glob("*.y*ml"))
    return sorted(namen)


def finde_profil(name: str, ordner: str | Path) -> Werkstoffprofil:
    """Sucht ein Materialprofil nach Namen im Materialordner.

    Konzept, Konfigurationsdatei: `material: pla_basic  # Profil aus materials/`.

    Raises:
        ValueError: wenn es die Datei nicht gibt. Die Meldung nennt, was da ist.
    """
    ordner = Path(ordner)
    if not ordner.is_dir():
        raise ValueError(f"Den Materialordner '{ordner}' gibt es nicht.")
    for endung in (".yaml", ".yml"):
        kandidat = ordner / f"{name}{endung}"
        if kandidat.is_file():
            return lies_profil(kandidat)
    vorhanden = sorted(p.stem for p in ordner.glob("*.y*ml"))
    raise ValueError(
        f"Das Materialprofil '{name}' gibt es in '{ordner}' nicht. "
        + (f"Vorhanden sind: {', '.join(vorhanden)}." if vorhanden else "Der Ordner ist leer.")
    )
