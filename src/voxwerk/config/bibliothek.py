# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bibliotheken für Maschine und Optimierung: je eine Datei je Eintrag, für alle Projekte.

Die Projektdatei (`docs/archiv/vorschlag_projekt.md`, wie eine 3MF beim Drucker) trägt die **Werte**
von Material, Maschine und Optimierung selbst und dazu den **Namen** ihres Bibliothekseintrags.
Die Bibliotheken liegen getrennt im Benutzerverzeichnis; neue Einträge speichert man einmal und
ruft sie in jedem Projekt auf. Beim Öffnen eines Projekts werden die Werte der Datei mit dem
Eintrag gleichen Namens **verglichen** (`vergleiche_*`); Abweichungen werden gesagt, nicht still
behoben.

* **Material:** seit M4 in `config/material.py` (`eigene_profile`); hier nur der Ordner.
* **Maschine:** `DruckerVorgaben` ohne die Lage (Schichthöhe, Überhangwinkel, Brückenlänge,
  Haken Brücke, Support und Mindestdicke, Mindestdurchmesser oder Wandzahl und Wandbreite).
* **Optimierung:** `Optimierungsvorgaben` (Voxelgröße, Ziel, Iterationsgrenze, Nachrechnung,
  Nachweis); **nicht** Lage, Lager, Kräfte (die gehören zum Bauteil).

Ordner: `%APPDATA%\\voxwerk\\maschinen` und `...\\optimierung` (sonst `~/.config`);
`VOXWERK_BIBLIOTHEK` setzt die Wurzel woandershin. Geschrieben wird atomar
(Hilfsdatei, dann umbenannt), damit ein Absturz keinen halben Eintrag hinterlässt.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from voxwerk.config.pruefung import (
    FELDGLAETTUNG_STANDARD,
    GLAETTUNG_STANDARD,
    lies_feldglaettung,
    lies_glaettungsschritte,
    lies_haken_mindestdicke,
    lies_stuetzvorgaben,
    lies_yaml,
    ohne_mindestdicke,
    pruefe_felder,
    pruefe_resonanz_bis,
    pruefe_resonanzen,
    zahl,
)
from voxwerk.core import DruckerVorgaben
from voxwerk.core.problem import mindestdicke_aus_wand
from voxwerk.manufacturing.ueberhang import anzeigewinkel

ART_MATERIAL = "material"
ART_MASCHINE = "maschine"
ART_OPTIMIERUNG = "optimierung"
ARTEN = (ART_MATERIAL, ART_MASCHINE, ART_OPTIMIERUNG)
_UNTERORDNER = {ART_MASCHINE: "maschinen", ART_OPTIMIERUNG: "optimierung"}
_BEZEICHNUNG = {
    ART_MATERIAL: "Das Material",
    ART_MASCHINE: "Die Maschine",
    ART_OPTIMIERUNG: "Die Optimierung",
}

BIBLIOTHEK_UMGEBUNG = "VOXWERK_BIBLIOTHEK"
MAX_NAME = 100
_VERBOTEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVIERT = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


def bibliotheksordner(art: str) -> Path:
    """Der Ordner einer Bibliothek (muss nicht existieren).

    Raises:
        ValueError: bei einer unbekannten Art.
    """
    if art not in ARTEN:
        raise ValueError(f"Die Art '{art}' gibt es nicht. Möglich sind: {', '.join(ARTEN)}.")
    if art == ART_MATERIAL:
        from voxwerk.config.lesen import eigene_profile

        return eigene_profile()
    gesetzt = os.environ.get(BIBLIOTHEK_UMGEBUNG)
    if gesetzt:
        wurzel = Path(gesetzt)
    else:
        from voxwerk.ordner import programmordner

        basis = os.environ.get("APPDATA")
        wurzel = programmordner(Path(basis) if basis else Path.home() / ".config")
    return wurzel / _UNTERORDNER[art]


def pruefe_name(name: str) -> str:
    """Ein Eintragsname als Dateiname: kein Ausbrechen aus dem Ordner, nichts Verbotenes.

    Raises:
        ValueError: wenn der Name leer, zu lang oder als Dateiname nicht erlaubt ist.
    """
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Der Name darf nicht leer sein.")
    sauber = name.strip()
    if len(sauber) > MAX_NAME:
        raise ValueError(f"Der Name ist zu lang (höchstens {MAX_NAME} Zeichen).")
    if _VERBOTEN.search(sauber) or sauber.startswith(".") or sauber.endswith((".", " ")):
        raise ValueError(
            f"Der Name '{sauber}' ist als Dateiname nicht erlaubt (keine Zeichen aus "
            '< > : " / \\ | ? *, kein Punkt am Anfang oder Ende).'
        )
    if sauber.split(".")[0].lower() in _RESERVIERT:
        raise ValueError(f"Der Name '{sauber}' ist unter Windows für das System reserviert.")
    return sauber


def _datei(art: str, name: str) -> Path:
    return bibliotheksordner(art) / f"{pruefe_name(name)}.yaml"


def schreibe_atomar(pfad: Path, text: str) -> None:
    """Schreibt erst in eine Hilfsdatei neben dem Ziel und benennt sie dann um."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    hilfe = pfad.with_name(pfad.name + ".tmp")
    try:
        hilfe.write_text(text, encoding="utf-8")
        os.replace(hilfe, pfad)
    finally:
        if hilfe.exists():
            hilfe.unlink()


def liste_eintraege(art: str) -> tuple[str, ...]:
    """Die Namen der vorhandenen Einträge, sortiert; ein fehlender Ordner ist eine leere Liste."""
    ordner = bibliotheksordner(art)
    if not ordner.is_dir():
        return ()
    return tuple(sorted(p.stem for p in ordner.glob("*.y*ml")))


def loesche_eintrag(art: str, name: str) -> None:
    """Löscht einen Eintrag.

    Raises:
        ValueError: wenn es ihn nicht gibt oder der Name nicht erlaubt ist.
    """
    for endung in (".yaml", ".yml"):
        datei = bibliotheksordner(art) / f"{pruefe_name(name)}{endung}"
        if datei.is_file():
            datei.unlink()
            return
    raise ValueError(f"{_BEZEICHNUNG[art]} '{name}' gibt es nicht; es gibt nichts zu löschen.")


def _finde(art: str, name: str) -> Path:
    ordner = bibliotheksordner(art)
    for endung in (".yaml", ".yml"):
        datei = ordner / f"{pruefe_name(name)}{endung}"
        if datei.is_file():
            return datei
    vorhanden = liste_eintraege(art)
    raise ValueError(
        f"{_BEZEICHNUNG[art]} '{name}' gibt es nicht in '{ordner}'. "
        + (f"Vorhanden sind: {', '.join(vorhanden)}." if vorhanden else "Der Ordner ist leer.")
    )


# --------------------------------------------------------------------------- #
# Maschine
# --------------------------------------------------------------------------- #

_FELDER_MASCHINE = (
    "schichthoehe_mm",
    "ueberhangwinkel_grad",
    "bruecken_laenge_mm",
    "bruecke_aktiv",
    "support_aktiv",
    "stuetzmodus",
    "mindestdicke_aktiv",
    "min_durchmesser_xy_mm",
    "wandzahl",
    "wandbreite_mm",
)


def maschine_als_daten(m: DruckerVorgaben) -> dict[str, Any]:
    """Die Maschinenwerte als YAML-Daten (ohne Lage)."""
    daten: dict[str, Any] = {
        "schichthoehe_mm": float(m.schichthoehe_mm),
        "ueberhangwinkel_grad": float(m.ueberhangwinkel_grad),
        "bruecken_laenge_mm": float(m.bruecken_laenge_mm),
        "bruecke_aktiv": bool(m.bruecke_aktiv),
        "support_aktiv": m.ueberhangfilter_aktiv,
        "mindestdicke_aktiv": bool(m.mindestdicke_aktiv),
    }
    if m.stuetzmodus is not None:
        daten["stuetzmodus"] = m.stuetzmodus
    if not m.mindestdicke_angegeben:
        pass  # Haken aus ohne Angabe: keines der Felder
    elif m.wandzahl is not None and m.wandbreite_mm is not None:
        daten["wandzahl"] = int(m.wandzahl)
        daten["wandbreite_mm"] = float(m.wandbreite_mm)
    else:
        daten["min_durchmesser_xy_mm"] = float(m.min_durchmesser_xy_mm)
    return daten


def maschine_aus_daten(daten: dict[str, Any], wo: str) -> DruckerVorgaben:
    """Baut die Maschinenwerte aus gelesenen Daten.

    Raises:
        ValueError: bei unbekannten oder fehlenden Feldern oder ungültigen Werten, mit dem Ort.
    """
    pruefe_felder(daten, _FELDER_MASCHINE, wo)
    bruecke, support, fehlten, stuetzmodus = lies_stuetzvorgaben(daten, wo)
    mindestdicke_aktiv, mindestdicke_fehlte = lies_haken_mindestdicke(daten, wo)
    wand = ("wandzahl" in daten) or ("wandbreite_mm" in daten)
    if wand and "min_durchmesser_xy_mm" in daten:
        raise ValueError(
            f"In {wo} stehen Wandzahl und Wandbreite **und** der Mindestdurchmesser; es gilt nur "
            "eines von beiden."
        )
    wandzahl = wandbreite = None
    if ohne_mindestdicke(daten, mindestdicke_aktiv):
        mindest = 0.0
    elif wand:
        roh = daten.get("wandzahl")
        if isinstance(roh, bool) or not isinstance(roh, int | float) or float(roh) != int(roh):
            raise ValueError(
                f"Das Feld 'wandzahl' in {wo} muss eine ganze Zahl sein, angegeben ist {roh!r}."
            )
        wandzahl = int(roh)
        wandbreite = zahl(daten, "wandbreite_mm", wo)
        mindest = mindestdicke_aus_wand(wandzahl, wandbreite)
    else:
        mindest = zahl(daten, "min_durchmesser_xy_mm", wo)
    return DruckerVorgaben(
        schichthoehe_mm=zahl(daten, "schichthoehe_mm", wo),
        ueberhangwinkel_grad=zahl(daten, "ueberhangwinkel_grad", wo),
        bruecken_laenge_mm=zahl(daten, "bruecken_laenge_mm", wo),
        min_durchmesser_xy_mm=mindest,
        wandzahl=wandzahl,
        wandbreite_mm=wandbreite,
        bruecke_aktiv=bruecke,
        support_aktiv=support,
        stuetzmodus=stuetzmodus,
        haken_fehlten=fehlten,
        mindestdicke_aktiv=mindestdicke_aktiv,
        mindestdicke_haken_fehlte=mindestdicke_fehlte,
    )


def schreibe_maschine(name: str, maschine: DruckerVorgaben) -> Path:
    """Speichert (oder ersetzt) einen Maschineneintrag."""
    datei = _datei(ART_MASCHINE, name)
    schreibe_atomar(
        datei, yaml.safe_dump(maschine_als_daten(maschine), sort_keys=False, allow_unicode=True)
    )
    return datei


def lies_maschine(name: str) -> DruckerVorgaben:
    """Liest einen Maschineneintrag.

    Raises:
        ValueError: wenn es ihn nicht gibt oder die Datei ungültig ist (die Meldung nennt
            die Datei).
    """
    datei = _finde(ART_MASCHINE, name)
    return maschine_aus_daten(lies_yaml(datei), f"'{datei}'")


# --------------------------------------------------------------------------- #
# Optimierung
# --------------------------------------------------------------------------- #

_EINHEITEN = ("prozent", "g", "kg")


@dataclass(frozen=True)
class Optimierungsvorgaben:
    """Die Einstellungen der Optimierung, die nicht zum Bauteil gehören."""

    voxelgroesse_mm: float
    einheit: str
    wert: float
    iterationen: int | None
    """Obergrenze der Iterationen; ``None``: Voreinstellung des Programms."""

    nachrechnung: bool
    nachweis: bool
    glaettungsschritte: int | None = None
    """Taubin-Schritte der Glättung (0 bis `GLAETTUNG_MAX`); ``None``: Voreinstellung (10).

    Wie `iterationen` optional, damit Bibliothekszeilen und Projekte von vor dem 09.11.2026 weiter
    lesbar sind. Im Projekt steht die Zahl in `experte.glaettungsschritte` der Konfiguration."""

    original_spannung: bool = False
    """Ob der Lauf die Spannung am Original (voller Bauraum) zusätzlich am Netz rechnet.

    Das ist eine zweite Nachweisrechnung und kostet etwa so viel Zeit wie der Nachweis am
    optimierten Teil (isotropes Beispiel: 255 bis 270 von 801 s, `docs/arbeitsstand.md`). Sie
    ändert keine Zahl des Nachweises, sie liefert nur die Netzansicht „Spannung Original“;
    abgewählt fehlt sie, bis der Knopf im Fenster das Original rechnet. Fehlt die Angabe (Dateien
    von vor dem
    16.11.2026), gilt `True` wie bisher. Ohne den Nachweis am Netz (`nachweis=False`) gibt es kein
    Original; der Wert bleibt dann ohne Wirkung."""

    feldglaettung_voxel: float | None = None
    """Breite der Feldglättung in Voxelkanten (0 bis `FELDGLAETTUNG_MAX`); ``None``:
    Voreinstellung (1,5). Seit 28.11.2026; im Projekt in `experte.feldglaettung_voxel`."""

    resonanzfrequenzen: int = 0
    """So viele Resonanzfrequenzen rechnet der Lauf nach dem Nachweis (`validation/resonanz.py`),
    0: keine. Ohne den Nachweis am Netz ohne Wirkung. In der Datei steht die Angabe nur, wenn sie
    nicht 0 ist; ältere Programme lesen Projekte ohne sie weiter."""

    resonanz_bis_Hz: float = 0.0
    """Statt der Anzahl: alle Resonanzfrequenzen bis hier, 0: keine Grenze. In der Datei wie
    `resonanzfrequenzen` nur, wenn gesetzt."""

    knicken: bool = False
    """Ob der Lauf nach dem Nachweis je Lastfall den Knickfaktor rechnet (`validation/knicken.py`);
    in der Datei nur, wenn ja."""

    so_leicht_wie_moeglich: bool = False
    """Ob das Programm die größte Gewichtsreduktion sucht, die hält, statt die eingestellte zu
    rechnen (`voxwerk/leichtsuche.py`); in der Datei nur, wenn ja."""

    def __post_init__(self) -> None:
        if not math.isfinite(self.voxelgroesse_mm) or self.voxelgroesse_mm <= 0.0:
            raise ValueError(
                f"Die Voxelgröße muss positiv sein, angegeben ist {self.voxelgroesse_mm}."
            )
        if self.einheit not in _EINHEITEN:
            raise ValueError(
                f"Die Einheit des Ziels '{self.einheit}' gibt es nicht. Möglich sind: "
                f"{', '.join(_EINHEITEN)}."
            )
        if not math.isfinite(self.wert) or self.wert <= 0.0:
            raise ValueError(f"Der Zielwert muss positiv sein, angegeben ist {self.wert}.")
        if self.iterationen is not None and (
            isinstance(self.iterationen, bool)
            or not isinstance(self.iterationen, int)
            or self.iterationen < 1
        ):
            raise ValueError(
                "Die Iterationsgrenze muss eine ganze Zahl ab 1 sein, angegeben ist "
                f"{self.iterationen!r}."
            )
        for name, wert in (("nachrechnung", self.nachrechnung), ("nachweis", self.nachweis)):
            if not isinstance(wert, bool):
                raise ValueError(f"'{name}' muss true oder false sein, angegeben ist {wert!r}.")
        if self.glaettungsschritte is not None:
            lies_glaettungsschritte({"glaettungsschritte": self.glaettungsschritte})
        if self.feldglaettung_voxel is not None:
            lies_feldglaettung({"feldglaettung_voxel": self.feldglaettung_voxel})
        if not isinstance(self.original_spannung, bool):
            raise ValueError(
                "'original_spannung' muss true oder false sein, angegeben ist "
                f"{self.original_spannung!r}."
            )
        pruefe_resonanz_bis(self.resonanz_bis_Hz, pruefe_resonanzen(self.resonanzfrequenzen))
        if not isinstance(self.knicken, bool):
            raise ValueError(
                f"'knicken' muss true oder false sein, angegeben ist {self.knicken!r}."
            )
        if not isinstance(self.so_leicht_wie_moeglich, bool):
            raise ValueError(
                "'so_leicht_wie_moeglich' muss true oder false sein, angegeben ist "
                f"{self.so_leicht_wie_moeglich!r}."
            )


_FELDER_OPTIMIERUNG = (
    "voxelgroesse_mm",
    "ziel",
    "iterationen",
    "nachrechnung",
    "nachweis",
    "glaettungsschritte",
    "original_spannung",
    "feldglaettung_voxel",
    "resonanzfrequenzen",
    "resonanz_bis_Hz",
    "knicken",
    "so_leicht_wie_moeglich",
)


def optimierung_als_daten(o: Optimierungsvorgaben) -> dict[str, Any]:
    daten: dict[str, Any] = {
        "voxelgroesse_mm": float(o.voxelgroesse_mm),
        "ziel": {o.einheit: float(o.wert)},
    }
    if o.iterationen is not None:
        daten["iterationen"] = int(o.iterationen)
    daten["nachrechnung"] = bool(o.nachrechnung)
    daten["nachweis"] = bool(o.nachweis)
    if o.glaettungsschritte is not None:
        daten["glaettungsschritte"] = int(o.glaettungsschritte)
    daten["original_spannung"] = bool(o.original_spannung)
    if o.feldglaettung_voxel is not None:
        daten["feldglaettung_voxel"] = float(o.feldglaettung_voxel)
    if o.resonanzfrequenzen:
        daten["resonanzfrequenzen"] = int(o.resonanzfrequenzen)
    if o.resonanz_bis_Hz:
        daten["resonanz_bis_Hz"] = float(o.resonanz_bis_Hz)
    if o.knicken:
        daten["knicken"] = True
    if o.so_leicht_wie_moeglich:
        daten["so_leicht_wie_moeglich"] = True
    return daten


def optimierung_aus_daten(daten: dict[str, Any], wo: str) -> Optimierungsvorgaben:
    pruefe_felder(daten, _FELDER_OPTIMIERUNG, wo)
    ziel = daten.get("ziel")
    if not isinstance(ziel, dict) or len(ziel) != 1:
        raise ValueError(
            f"Das Feld 'ziel' in {wo} braucht genau eine Angabe, zum Beispiel {{prozent: 50}}."
        )
    ((einheit, roh),) = ziel.items()
    if isinstance(roh, bool) or not isinstance(roh, int | float):
        raise ValueError(f"Der Zielwert in {wo} muss eine Zahl sein, angegeben ist {roh!r}.")
    for name in ("nachrechnung", "nachweis"):
        if name not in daten:
            raise ValueError(f"Das Feld '{name}' fehlt in {wo}.")
        if not isinstance(daten[name], bool):
            raise ValueError(
                f"Das Feld '{name}' in {wo} muss true oder false sein, angegeben ist "
                f"{daten[name]!r}."
            )
    original = daten.get("original_spannung", False)
    if not isinstance(original, bool):
        raise ValueError(
            f"Das Feld 'original_spannung' in {wo} muss true oder false sein, angegeben ist "
            f"{original!r}."
        )
    try:
        return Optimierungsvorgaben(
            zahl(daten, "voxelgroesse_mm", wo),
            str(einheit),
            float(roh),
            daten.get("iterationen"),
            daten["nachrechnung"],
            daten["nachweis"],
            daten.get("glaettungsschritte"),
            original,
            daten.get("feldglaettung_voxel"),
            daten.get("resonanzfrequenzen", 0),
            daten.get("resonanz_bis_Hz", 0.0),
            daten.get("knicken", False),
            daten.get("so_leicht_wie_moeglich", False),
        )
    except ValueError as fehler:
        raise ValueError(f"{fehler} (in {wo})") from fehler


def schreibe_optimierung(name: str, o: Optimierungsvorgaben) -> Path:
    datei = _datei(ART_OPTIMIERUNG, name)
    schreibe_atomar(
        datei, yaml.safe_dump(optimierung_als_daten(o), sort_keys=False, allow_unicode=True)
    )
    return datei


def lies_optimierung(name: str) -> Optimierungsvorgaben:
    datei = _finde(ART_OPTIMIERUNG, name)
    return optimierung_aus_daten(lies_yaml(datei), f"'{datei}'")


# --------------------------------------------------------------------------- #
# Vergleich Projekt gegen Bibliothek
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Abweichung:
    """Ein Wert, der im Projekt anders ist als im Bibliothekseintrag gleichen Namens."""

    feld: str
    projekt: str
    bibliothek: str


def _text(wert: object) -> str:
    if isinstance(wert, bool):
        return "ja" if wert else "nein"
    if isinstance(wert, float):
        return f"{wert:g}".replace(".", ",")
    return "-" if wert is None else str(wert)


def _vergleiche(paare: list[tuple[str, object, object]]) -> list[Abweichung]:
    return [Abweichung(f, _text(a), _text(b)) for f, a, b in paare if a != b]


def vergleiche_maschine(projekt: DruckerVorgaben, bibliothek: DruckerVorgaben) -> list[Abweichung]:
    """Die Abweichungen der Maschinenwerte des Projekts gegen den Eintrag (leer: gleich)."""
    return _vergleiche(
        [
            ("Schichthöhe", projekt.schichthoehe_mm, bibliothek.schichthoehe_mm),
            # von der Waagerechten wie im Feld (Nutzer, 05.12.2026)
            (
                "Überhangwinkel",
                anzeigewinkel(projekt.ueberhangwinkel_grad),
                anzeigewinkel(bibliothek.ueberhangwinkel_grad),
            ),
            ("Brückenlänge", projekt.bruecken_laenge_mm, bibliothek.bruecken_laenge_mm),
            ("Brücke", projekt.bruecke_aktiv, bibliothek.bruecke_aktiv),
            ("Stützmodus", projekt.stuetzmodus_wirksam, bibliothek.stuetzmodus_wirksam),
            ("Mindestdicke", projekt.mindestdicke_aktiv, bibliothek.mindestdicke_aktiv),
            ("Mindestdurchmesser", projekt.min_durchmesser_xy_mm, bibliothek.min_durchmesser_xy_mm),
            ("Wandzahl", projekt.wandzahl, bibliothek.wandzahl),
            ("Wandbreite", projekt.wandbreite_mm, bibliothek.wandbreite_mm),
        ]
    )


def vergleiche_optimierung(
    projekt: Optimierungsvorgaben, bibliothek: Optimierungsvorgaben
) -> list[Abweichung]:
    return _vergleiche(
        [
            ("Voxelgröße", projekt.voxelgroesse_mm, bibliothek.voxelgroesse_mm),
            (
                "Ziel",
                f"{_text(projekt.wert)} {projekt.einheit}",
                f"{_text(bibliothek.wert)} {bibliothek.einheit}",
            ),
            ("Iterationsgrenze", projekt.iterationen, bibliothek.iterationen),
            ("Nachrechnung", projekt.nachrechnung, bibliothek.nachrechnung),
            ("Nachweis", projekt.nachweis, bibliothek.nachweis),
            ("Spannung am Original", projekt.original_spannung, bibliothek.original_spannung),
            ("Resonanzfrequenzen", projekt.resonanzfrequenzen, bibliothek.resonanzfrequenzen),
            ("Resonanzfrequenzen bis", projekt.resonanz_bis_Hz, bibliothek.resonanz_bis_Hz),
            ("Knicken", projekt.knicken, bibliothek.knicken),
            (
                "So leicht wie möglich",
                projekt.so_leicht_wie_moeglich,
                bibliothek.so_leicht_wie_moeglich,
            ),
            # Fehlt die Angabe, gilt die Voreinstellung wie im Lauf; sonst meldete jede alte
            # Bibliothekszeile eine Abweichung zu einem Projekt mit den üblichen 10 Schritten.
            (
                "Glättung",
                _glaettung_oder_standard(projekt.glaettungsschritte),
                _glaettung_oder_standard(bibliothek.glaettungsschritte),
            ),
            (
                "Feldglättung",
                _feldglaettung_oder_standard(projekt.feldglaettung_voxel),
                _feldglaettung_oder_standard(bibliothek.feldglaettung_voxel),
            ),
        ]
    )


def _feldglaettung_oder_standard(breite: float | None) -> float:
    return FELDGLAETTUNG_STANDARD if breite is None else float(breite)


def _glaettung_oder_standard(schritte: int | None) -> int:
    return GLAETTUNG_STANDARD if schritte is None else schritte
