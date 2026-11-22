# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Materialprofile aus YAML lesen.

Bildet `materials/pla_basic.yaml` ab (Konzept, "Materialprofil (Entwurf)").

Grundsatz aus dem Konzept: "Keine stillen Annahmen bei Nutzereingaben:
Fehlende oder widersprüchliche Angaben fuehren zu einer klaren Meldung und zu
Abbruch, nicht zu einem Standardwert." Nur Felder, die das Konzept selbst als
Voreinstellung fuehrt (Sicherheitsfaktor, Streuung, Datenqualitaet,
Probenprofil), haben hier einen Standardwert.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from voxwerk.config.pruefung import (
    abschnitt,
    lies_yaml,
    pruefe_felder,
    zahl,
)
from voxwerk.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)
from voxwerk.material.profil import Datenblattwerte
from voxwerk.material.schaetzung import STREUUNG, ergaenze_profilwerte

PFLICHTFELDER = ("name", "steifigkeit", "festigkeit", "dichte_t_mm3")
TYPEN = ("fdm", "isotrop")
ISOTROP_PFLICHTFELDER = ("name", "E_MPa", "nu", "streckgrenze_MPa", "dichte_t_mm3")
ISOTROP_FELDER = (
    "typ",
    *ISOTROP_PFLICHTFELDER,
    "sicherheitsfaktor",
    "datenqualitaet",
    "probenprofil",
    "hersteller",
    "klasse",
)
BEKANNTE_FELDER = (
    "typ",
    *PFLICHTFELDER,
    "sicherheitsfaktor",
    "streuung",
    "datenqualitaet",
    "probenprofil",
    "hersteller",
    "klasse",
    "datenblatt",
)
STEIFIGKEIT_FELDER = ("E1_MPa", "E3_MPa", "nu12", "nu13", "G13_MPa")
FESTIGKEIT_FELDER = ("Xt_MPa", "Xc_MPa", "Zt_MPa", "Zc_MPa", "S_MPa")
STREUUNG_FELDER = ("Zt", "S", "G13")
DATENBLATT_FELDER = (
    "bruchdehnung_xy_prozent",
    "bruchdehnung_z_prozent",
    "biegemodul_xy_MPa",
    "biegemodul_z_MPa",
    "biegefestigkeit_xy_MPa",
    "biegefestigkeit_z_MPa",
    "charpy_gekerbt_xy_kJ_m2",
    "charpy_ungekerbt_xy_kJ_m2",
    "charpy_ungekerbt_z_kJ_m2",
)


def _isotropes_profil(daten: dict[str, Any], wo: str) -> Werkstoffprofil:
    """Ein isotroper Werkstoff: E, nu, Streckgrenze, Dichte (isotroper Modus, Stufe 1)."""
    pruefe_felder(daten, ISOTROP_FELDER, f"{wo} (typ: isotrop)")
    for feld in ISOTROP_PFLICHTFELDER:
        if feld not in daten:
            raise ValueError(f"Das Feld '{feld}' fehlt in {wo} (typ: isotrop).")
    name = daten["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Das Feld 'name' in {wo} muss ein nicht leerer Text sein.")
    E = zahl(daten, "E_MPa", wo)
    nu = zahl(daten, "nu", wo)
    re = zahl(daten, "streckgrenze_MPa", wo)
    assert E is not None and nu is not None and re is not None
    if not (-1.0 < nu < 0.5):
        raise ValueError(
            f"Die Querkontraktion 'nu' in {wo} muss zwischen -1 und 0,5 liegen "
            f"(isotrop, positiv definit), angegeben ist {nu}."
        )
    texte = {}
    for feld in ("hersteller", "klasse"):
        wert = daten.get(feld, "")
        if not isinstance(wert, str):
            raise ValueError(f"Das Feld '{feld}' in {wo} muss ein Text sein.")
        texte[feld] = wert.strip()
    probenprofil = daten.get("probenprofil", "")
    if not isinstance(probenprofil, str):
        raise ValueError(f"Das Feld 'probenprofil' in {wo} muss ein Text sein.")
    datenqualitaet = daten.get("datenqualitaet", 1)
    if isinstance(datenqualitaet, bool) or not isinstance(datenqualitaet, int):
        raise ValueError(
            f"Das Feld 'datenqualitaet' in {wo} muss 1, 2 oder 3 sein, angegeben ist "
            f"{datenqualitaet!r}."
        )
    try:
        return Werkstoffprofil(
            name=name,
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=E, E3_MPa=E, nu12=nu, nu13=nu, G13_MPa=E / (2.0 * (1.0 + nu))
            ),
            festigkeit=Festigkeiten(
                Xt_MPa=re, Xc_MPa=re, Zt_MPa=re, Zc_MPa=re, S_MPa=re / 3.0**0.5, von_mises=True
            ),
            dichte_t_mm3=zahl(daten, "dichte_t_mm3", wo),
            sicherheitsfaktor=zahl(daten, "sicherheitsfaktor", wo)
            if "sicherheitsfaktor" in daten
            else 2.0,
            datenqualitaet=datenqualitaet,
            probenprofil=probenprofil,
            hersteller=texte["hersteller"],
            klasse=texte["klasse"],
            streckgrenze_MPa=re,
        )
    except ValueError as fehler:
        raise ValueError(f"In {wo} (typ: isotrop): {fehler}") from fehler


def profil_aus_daten(daten: dict[str, Any], wo: str = "dem Materialprofil") -> Werkstoffprofil:
    """Baut ein geprueftes Werkstoffprofil aus bereits gelesenen Daten."""
    typ = daten.get("typ", "fdm")
    if typ not in TYPEN:
        raise ValueError(f"Das Feld 'typ' in {wo} ist {typ!r}. Möglich sind: {', '.join(TYPEN)}.")
    if typ == "isotrop":
        return _isotropes_profil(daten, wo)
    pruefe_felder(daten, BEKANNTE_FELDER, wo)
    for feld in PFLICHTFELDER:
        if feld not in daten:
            raise ValueError(f"Das Feld '{feld}' fehlt in {wo}.")

    name = daten["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Das Feld 'name' in {wo} muss ein nicht leerer Text sein.")

    steif = abschnitt(daten, "steifigkeit", wo)
    pruefe_felder(steif, STEIFIGKEIT_FELDER, f"{wo}, Abschnitt 'steifigkeit'")
    fest = abschnitt(daten, "festigkeit", wo)
    pruefe_felder(fest, FESTIGKEIT_FELDER, f"{wo}, Abschnitt 'festigkeit'")

    # **Datenblatt-Modus:** Pflicht sind Dichte, E1, E3, Xt, Zt. nu12, nu13, G13, Xc, Zc, S sind
    # Experten-Werte; fehlen sie, werden sie geschaetzt und als angenommen vermerkt.
    E1 = zahl(steif, "E1_MPa", wo)
    E3 = zahl(steif, "E3_MPa", wo)
    Xt = zahl(fest, "Xt_MPa", wo)
    Zt = zahl(fest, "Zt_MPa", wo)
    gegeben = {
        "nu12": zahl(steif, "nu12", wo, pflicht=False),
        "nu13": zahl(steif, "nu13", wo, pflicht=False),
        "G13_MPa": zahl(steif, "G13_MPa", wo, pflicht=False),
        "Xc_MPa": zahl(fest, "Xc_MPa", wo, pflicht=False),
        "Zc_MPa": zahl(fest, "Zc_MPa", wo, pflicht=False),
        "S_MPa": zahl(fest, "S_MPa", wo, pflicht=False),
    }
    sechs, angenommen = ergaenze_profilwerte(
        E1_MPa=E1, E3_MPa=E3, Xt_MPa=Xt, Zt_MPa=Zt, gegeben=gegeben
    )
    kennwerte = OrthotropeKennwerte(
        E1_MPa=E1,
        E3_MPa=E3,
        nu12=sechs["nu12"],
        nu13=sechs["nu13"],
        G13_MPa=sechs["G13_MPa"],
    )
    festigkeiten = Festigkeiten(
        Xt_MPa=Xt,
        Xc_MPa=sechs["Xc_MPa"],
        Zt_MPa=Zt,
        Zc_MPa=sechs["Zc_MPa"],
        S_MPa=sechs["S_MPa"],
    )

    # Ohne eigene Streuung: bei geschaetzten Werten die angesetzte, sonst keine (wie bisher).
    streuung = Streuung(**STREUUNG) if angenommen else Streuung()
    if "streuung" in daten:
        roh = abschnitt(daten, "streuung", wo)
        pruefe_felder(roh, STREUUNG_FELDER, f"{wo}, Abschnitt 'streuung'")
        streuung = Streuung(
            Zt=float(roh.get("Zt", 0.0)),
            S=float(roh.get("S", 0.0)),
            G13=float(roh.get("G13", 0.0)),
        )

    datenblatt = Datenblattwerte()
    if "datenblatt" in daten:
        roh = abschnitt(daten, "datenblatt", wo)
        pruefe_felder(roh, DATENBLATT_FELDER, f"{wo}, Abschnitt 'datenblatt'")
        datenblatt = Datenblattwerte(**{k: zahl(roh, k, wo, pflicht=False) for k in roh})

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
        datenblatt=datenblatt,
        angenommen=angenommen,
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

    if profil.ist_isotrop:
        daten_iso: dict[str, Any] = {
            "typ": "isotrop",
            "name": profil.name,
            "E_MPa": profil.steifigkeit.E1_MPa,
            "nu": profil.steifigkeit.nu12,
            "streckgrenze_MPa": profil.streckgrenze_MPa,
            "dichte_t_mm3": profil.dichte_t_mm3,
            "sicherheitsfaktor": profil.sicherheitsfaktor,
            "datenqualitaet": profil.datenqualitaet,
            "probenprofil": profil.probenprofil,
            "hersteller": profil.hersteller,
            "klasse": profil.klasse,
        }
        profil_aus_daten(daten_iso, "dem zu schreibenden Profil")
        ziel = Path(pfad)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(
            yaml.safe_dump(
                daten_iso, allow_unicode=True, sort_keys=False, default_flow_style=False
            ),
            encoding="utf-8",
        )
        return ziel

    st, fe = profil.steifigkeit, profil.festigkeit
    gesch = set(profil.angenommen)
    steifigkeit = {"E1_MPa": st.E1_MPa, "E3_MPa": st.E3_MPa}
    for name, wert in (("nu12", st.nu12), ("nu13", st.nu13), ("G13_MPa", st.G13_MPa)):
        if name not in gesch:
            steifigkeit[name] = wert
    festigkeit = {"Xt_MPa": fe.Xt_MPa}
    for name, wert in (("Xc_MPa", fe.Xc_MPa),):
        if name not in gesch:
            festigkeit[name] = wert
    festigkeit["Zt_MPa"] = fe.Zt_MPa
    for name, wert in (("Zc_MPa", fe.Zc_MPa), ("S_MPa", fe.S_MPa)):
        if name not in gesch:
            festigkeit[name] = wert

    daten = {
        "name": profil.name,
        "steifigkeit": steifigkeit,
        "festigkeit": festigkeit,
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
    vorhanden = {k: v for k, v in asdict(profil.datenblatt).items() if v is not None}
    if vorhanden:
        daten["datenblatt"] = vorhanden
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


def ist_isotropes_profil(pfad: str | Path) -> bool:
    """Ob die Profildatei `typ: isotrop` trägt (liest nur die Datei, prüft sie nicht ganz)."""
    try:
        daten = lies_yaml(Path(pfad))
    except (OSError, ValueError):
        return False
    return isinstance(daten, dict) and daten.get("typ") == "isotrop"


def profilnamen_aus_quellen(quellen, isotrop: bool | None = None) -> list[str]:
    """Alle Profilnamen aus allen Quellen, sortiert und ohne doppelte.

    Fuer das Auswahlmenue. Liegt derselbe Name in zwei Ordnern, steht er
    einmal da -- gerechnet wird der aus dem naechsten Ordner, und genau
    den liefert `finde_profil_in_quellen`.

    Args:
        isotrop: `None` alle; `True` nur isotrope Profile (`typ: isotrop`); `False` nur FDM-Profile.
            Das Menü zeigt je Modus nur, was dort gilt (ein falsches Profil bricht beim Lesen ab).
    """
    namen: set[str] = set()
    ausgeschlossen: set[str] = set()
    for ordner in quellen:
        for p in Path(ordner).glob("*.y*ml"):
            if isotrop is None or ist_isotropes_profil(p) == isotrop:
                # Der erste Ordner gewinnt: liegt der Name dort mit dem anderen Typ, zählt er nicht.
                if p.stem not in ausgeschlossen:
                    namen.add(p.stem)
            else:
                ausgeschlossen.add(p.stem)
    return sorted(namen - ausgeschlossen)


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
