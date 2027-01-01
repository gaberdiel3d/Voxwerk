# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Projektdatei: ein ZIP mit eingebettetem Bauteil und eingebetteten Einstellungen.

So macht es ein Slicer mit der 3MF-Datei (`docs/archiv/vorschlag_projekt.md`): **eine** Datei,
das Bauteil steckt darin, die Einstellungen stecken als vollständiger Satz von Werten darin,
dazu der Name des Bibliothekseintrags, aus dem sie stammen. Die Bibliotheken
(`config/bibliothek.py`) liegen getrennt; beim Öffnen vergleicht `vergleiche_projekt` die Werte
der Datei mit dem Eintrag gleichen Namens und **sagt** Abweichungen, es behebt sie nicht still.

Inhalt (Endung `.sopt`, Format-Version `FORMAT_VERSION`)::

    meta.yaml                      Format, Name, Anlagedatum, Programmversion
    projekt.yaml                   die Konfiguration im bekannten Format; Pfade nur nach bauteil/
    einstellungen/material.yaml    das Werkstoffprofil (alle Werte)
    einstellungen/maschine.yaml    {name, werte}
    einstellungen/optimierung.yaml {name, werte}
    bauteil/...                    das Bauteil, Markerdateien unter bauteil/marker/
    vorschau.png                   optional
    ergebnisse/lauf_NNN/...        die Läufe (ohne Checkpoint und STEP-Exporte)

**Öffnen** entpackt in einen Arbeitsordner; daraus ist `projekt.yaml` mit dem vorhandenen
`lies_konfiguration` lesbar (das Material liegt als `materials/<name>.yaml` daneben). Der
Arbeitsordner trägt eine Markerdatei; nur solche Ordner werden ersetzt, nie ein fremder.

**Läufe (14.11.2026).** Wie bei einer 3MF steckt **alles in der einen Datei**, auch alle Läufe.
Die Läufe arbeiten in einem Arbeitsordner (`ergebnisordner`, im Arbeitsordner des Programms,
nicht neben der Datei). Beim Öffnen kommen sie aus der Datei dorthin (`bereite_laeufe_vor`), nach
jedem Lauf und beim Speichern gehen sie in die Datei (`uebernimm_laeufe`). Die Datei ist die
Wahrheit; nie wird ein Lauf gelöscht, nur ersetzt oder ergänzt. Nicht in die Datei kommen der
Checkpoint (nur zum Fortsetzen) und STEP-Exporte (groß, jederzeit neu erzeugbar). Ein Ordner
`<Name>_ergebnisse` neben der Datei (alter Stil) wird beim ersten Öffnen übernommen.

**Sicherheit:** Eine Projektdatei kann von Dritten kommen. Jeder Pfad im Archiv wird geprüft (kein
Ausbrechen aus dem Arbeitsordner: weder `..` noch absolute Pfade noch Laufwerke), die entpackte
Größe ist begrenzt (`MAX_ENTPACKT_BYTES`), und beim Entpacken wird mitgezählt, was wirklich
ankommt, nicht nur, was der Kopf des Archivs behauptet.

**Haltbarkeit:** Geschrieben wird atomar (Hilfsdatei, dann umbenannt); ein Fehler lässt die alte
Datei heil.
"""

from __future__ import annotations

import dataclasses
import datetime
import hashlib
import os
import shutil
import time
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from voxwerk import ordnernamen
from voxwerk.config import bibliothek as bib
from voxwerk.core import DruckerVorgaben

FORMAT_VERSION = 1
ENDUNG = ".sopt"
MAX_ENTPACKT_BYTES = 4 * 1024**3
"""Obergrenze der entpackten Größe; eine STEP-Datei mit mehreren hundert MB passt hinein."""

ARBEIT_UMGEBUNG = "VOXWERK_ARBEIT"
ARBEIT_MARKE = ".sopt-arbeit"
LAEUFE_IM_ARCHIV = "ergebnisse/"
"""Ordner der Läufe in der Projektdatei."""
STAND_MARKE = ".sopt-stand.json"
"""Im Arbeitsordner der Läufe: Größe und Zeit der Datei beim letzten Abgleich."""

GLEICH = "gleich"
GEAENDERT = "geaendert"
FEHLT = "fehlt"
OHNE_NAMEN = "ohne_namen"

_PFLICHT = (
    "meta.yaml",
    "projekt.yaml",
    "einstellungen/material.yaml",
    "einstellungen/maschine.yaml",
    "einstellungen/optimierung.yaml",
)


@dataclass(frozen=True)
class Projektdaten:
    """Was in einer Projektdatei steht, gelesen und geprüft."""

    pfad: Path
    meta: dict[str, Any]
    konfiguration_text: str
    material: dict[str, Any]
    material_name: str
    maschine: DruckerVorgaben
    maschine_name: str | None
    optimierung: bib.Optimierungsvorgaben
    optimierung_name: str | None
    dateien: tuple[str, ...] = field(default_factory=tuple)
    vorschau: bytes | None = None
    modus: str = "fdm"
    """`fdm` oder `isotrop`, aus `projekt.yaml` (Version 1 hat das Feld nicht und ist FDM)."""


@dataclass(frozen=True)
class Geoeffnet:
    """Ein entpacktes Projekt: die Konfiguration im Arbeitsordner und die gelesenen Daten."""

    konfiguration: Path
    daten: Projektdaten
    arbeitsordner: Path


@dataclass(frozen=True)
class Vergleich:
    """Ergebnis des Vergleichs eines Einstellungssatzes mit seinem Bibliothekseintrag."""

    art: str
    name: str | None
    status: str
    abweichungen: tuple[bib.Abweichung, ...] = ()


# --------------------------------------------------------------------------- #
# Pfade
# --------------------------------------------------------------------------- #


def _kennung(projekt: Path) -> str:
    return hashlib.sha1(str(projekt.resolve()).encode("utf-8")).hexdigest()[:12]


def ergebnisordner(projekt: Path | str) -> Path:
    """Der Arbeitsordner der Läufe: `<Arbeitsordner des Programms>/<Kennung>_ergebnisse`.

    **Nicht mehr neben der Projektdatei** (14.11.2026): Die Läufe stecken in der Datei, dieser
    Ordner ist ihre entpackte Arbeitskopie (`bereite_laeufe_vor`, `uebernimm_laeufe`).
    """
    return _arbeitswurzel() / f"{_kennung(Path(projekt))}_ergebnisse"


def alte_ergebnisordner(projekt: Path | str) -> tuple[Path, ...]:
    """Ordner mit Läufen neben der Projektdatei: `<Name>_ergebnisse` im alten Stil oder aus einem
    ausgepackten Archiv, in jeder Sprache."""
    p = Path(projekt)
    return tuple(p.with_name(f"{p.stem}_{n}") for n in ordnernamen.ARCHIV.values())


def _arbeitswurzel() -> Path:
    gesetzt = os.environ.get(ARBEIT_UMGEBUNG)
    if gesetzt:
        return Path(gesetzt)
    basis = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    from voxwerk.ordner import programmordner

    wurzel = Path(basis) if basis else Path.home() / ".cache"
    return programmordner(wurzel) / "arbeit"


def _arbeitsordner(projekt: Path) -> Path:
    return _arbeitswurzel() / _kennung(projekt)


def _programmversion() -> str:
    try:
        from importlib.metadata import version

        return version("voxwerk")
    except Exception:  # noqa: BLE001 -- nicht installiert, etwa im Quellbaum
        return "unbekannt"


# --------------------------------------------------------------------------- #
# Packen
# --------------------------------------------------------------------------- #


def packe_projekt(
    ziel: Path | str,
    konfigurationsdatei: Path | str,
    *,
    name: str,
    iterationen: int | None,
    nachrechnung: bool,
    nachweis: bool,
    original_spannung: bool = False,
    resonanzfrequenzen: int = 0,
    resonanz_bis_Hz: float = 0.0,
    knicken: bool = False,
    so_leicht_wie_moeglich: bool = False,
    maschine_name: str | None = None,
    optimierung_name: str | None = None,
    vorschau: bytes | None = None,
) -> Path:
    """Legt eine Projektdatei aus einer bestehenden Konfiguration an (Migration alter Dateien).

    Args:
        ziel: Die Projektdatei (Endung `.sopt`).
        konfigurationsdatei: Die Konfiguration, aus der gepackt wird; Bauteil, Markerdateien und
            Material werden eingebettet.
        name: Der Projektname.
        iterationen, nachrechnung, nachweis: Einstellungen der Optimierung, die die Konfiguration
            nicht trägt (ausdrücklich, ohne stille Voreinstellung; ``iterationen=None`` heißt die
            Programmvorgabe).
        original_spannung: ob der Lauf die Spannung am Original am Netz zusätzlich rechnet
            (Voreinstellung `False` seit dem 24.11.2026: Die zweite Rechnung kostete am Wandwinkel
            13 von 21 Minuten nach der Optimierung und dient nur der Ansicht; der Knopf im Fenster
            rechnet sie auf Wunsch).
        resonanzfrequenzen: so viele Resonanzfrequenzen rechnet der Lauf nach dem Nachweis (0:
            keine).
        resonanz_bis_Hz: statt der Anzahl alle bis zu dieser Frequenz.
        knicken: ob der Lauf je Lastfall den Knickfaktor rechnet.
        so_leicht_wie_moeglich: ob das Programm die größte Reduktion sucht, die hält.
        maschine_name, optimierung_name: Namen der Bibliothekseinträge, aus denen die Werte
            stammen, oder
            ``None`` (dann gibt es beim Öffnen nichts zu vergleichen).
        vorschau: Ein PNG der 3D-Ansicht, oder ``None``.

    Returns:
        Der Pfad der Projektdatei.

    Raises:
        ValueError: wenn die Konfiguration nicht lesbar oder das Bauteil nicht da ist.
        OSError: wenn das Schreiben scheitert (die alte Datei bleibt dann heil).
    """
    import tempfile

    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.config.material import schreibe_profil

    quelle = Path(konfigurationsdatei)
    konf = lies_konfiguration(quelle)
    daten = yaml.safe_load(quelle.read_text(encoding="utf-8"))
    if not konf.bauraum_datei.is_file():
        raise ValueError(
            f"Das Bauteil '{konf.bauraum_datei}' gibt es nicht; es lässt sich nicht einbetten."
        )

    belegt: dict[Path, str] = {}

    def archivname(pfad: Path, ordner: str) -> str:
        pfad = pfad.resolve()
        if pfad in belegt:
            return belegt[pfad]
        kandidat, n = f"{ordner}/{pfad.name}", 1
        while kandidat in belegt.values():
            n += 1
            kandidat = f"{ordner}/{pfad.stem}_{n}{pfad.suffix}"
        belegt[pfad] = kandidat
        return kandidat

    bauteil = archivname(konf.bauraum_datei, "bauteil")
    daten.setdefault("bauraum", {})["datei"] = bauteil
    for abschnitt in ("lager", "federn", "kraefte", "punktmassen", "geschuetzt"):
        for eintrag in daten.get(abschnitt) or []:
            # `auswahl` ist eine Zuordnung oder eine Liste von Zuordnungen (mehrere Auswahlen).
            roh_auswahl = eintrag.get("auswahl") or {}
            auswahlen = roh_auswahl if isinstance(roh_auswahl, list) else [roh_auswahl]
            markers = [a.get("markerdatei") for a in auswahlen]
            for marker in markers:
                if not (marker and "datei" in marker):
                    continue
                roh = Path(marker["datei"])
                pfad = roh if roh.is_absolute() else quelle.parent / roh
                if not pfad.is_file():
                    raise ValueError(
                        f"Die Markerdatei '{pfad}' gibt es nicht; sie lässt sich nicht einbetten."
                    )
                marker["datei"] = archivname(pfad, "bauteil/marker")

    with tempfile.TemporaryDirectory(prefix="sopt_material_") as tmp:
        profil_datei = schreibe_profil(Path(tmp) / "material.yaml", konf.material)
        material_text = profil_datei.read_text(encoding="utf-8")

    optimierung = bib.Optimierungsvorgaben(
        konf.voxelgroesse_mm,
        konf.ziel.einheit,
        konf.ziel.wert,
        iterationen,
        nachrechnung,
        nachweis,
        # Die Zahl steht in der Konfiguration (`experte`); ohne Angabe die Voreinstellung.
        konf.experte.get("glaettungsschritte"),
        original_spannung,
        konf.experte.get("feldglaettung_voxel"),
        resonanzfrequenzen,
        resonanz_bis_Hz,
        knicken,
        so_leicht_wie_moeglich,
    )
    meta = {
        "format": FORMAT_VERSION,
        "name": str(name),
        "angelegt": datetime.datetime.now(datetime.UTC).replace(microsecond=0).isoformat(),
        "programmversion": _programmversion(),
    }

    def text(d: Any) -> str:
        return yaml.safe_dump(d, sort_keys=False, allow_unicode=True)

    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    if ziel.is_file():
        # Eine vorhandene Datei trägt Läufe: erst in den Arbeitsordner holen, damit das Neupacken
        # (Speichern im Fenster) sie nicht verliert; danach werden sie wieder hineingeschrieben.
        try:
            bereite_laeufe_vor(ziel)
        except (zipfile.BadZipFile, ValueError, OSError):
            pass  # eine unlesbare alte Datei wurde schon immer einfach überschrieben
    hilfe = ziel.with_name(ziel.name + ".tmp")
    try:
        with zipfile.ZipFile(hilfe, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("meta.yaml", text(meta))
            z.writestr("projekt.yaml", text(daten))
            z.writestr("einstellungen/material.yaml", material_text)
            z.writestr(
                "einstellungen/maschine.yaml",
                text({"name": maschine_name, "werte": bib.maschine_als_daten(konf.drucker)}),
            )
            z.writestr(
                "einstellungen/optimierung.yaml",
                text({"name": optimierung_name, "werte": bib.optimierung_als_daten(optimierung)}),
            )
            for pfad, im_archiv in belegt.items():
                z.write(pfad, im_archiv)
            if vorschau is not None:
                z.writestr("vorschau.png", vorschau)
        os.replace(hilfe, ziel)
    finally:
        if hilfe.exists():
            hilfe.unlink()
    bereite_laeufe_vor(ziel)  # die Läufe aus dem Arbeitsordner in die neue Datei zurück
    return ziel


# --------------------------------------------------------------------------- #
# Lesen
# --------------------------------------------------------------------------- #


def _pruefe_pfad(name: str, datei: Path) -> None:
    """Lehnt Pfade im Archiv ab, die aus dem Arbeitsordner ausbrechen könnten."""
    teile = name.split("/")
    if (
        not name
        or "\\" in name
        or name.startswith("/")
        or ":" in name
        or ".." in teile
        or "" in teile[:-1]
    ):
        raise ValueError(
            f"Die Projektdatei '{datei.name}' enthält einen unzulässigen Pfad ('{name}'). "
            "Sie wird nicht geöffnet."
        )


def _lade_yaml(z: zipfile.ZipFile, name: str, datei: Path) -> Any:
    try:
        return yaml.safe_load(z.read(name).decode("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as fehler:
        raise ValueError(f"'{name}' in '{datei.name}' ist nicht lesbar: {fehler}") from fehler


def lies_projekt(pfad: Path | str) -> Projektdaten:
    """Liest und prüft eine Projektdatei, ohne etwas zu entpacken.

    Raises:
        ValueError: wenn sie fehlt, kein gültiges Archiv ist, von einer neueren Version stammt,
            Pflichtteile fehlen, ein Pfad ausbricht oder die Größe zu groß ist.
    """
    datei = Path(pfad)
    if not datei.is_file():
        raise ValueError(f"Die Projektdatei '{datei}' gibt es nicht.")
    try:
        z = zipfile.ZipFile(datei)
    except (zipfile.BadZipFile, OSError) as fehler:
        raise ValueError(f"'{datei.name}' ist keine gültige Projektdatei: {fehler}") from fehler
    with z:
        infos = z.infolist()
        for info in infos:
            _pruefe_pfad(info.filename, datei)
        if sum(i.file_size for i in infos) > MAX_ENTPACKT_BYTES:
            raise ValueError(
                f"'{datei.name}' ist entpackt zu groß "
                f"(mehr als {MAX_ENTPACKT_BYTES / 1024**3:g} GB)."
            )
        namen = {i.filename for i in infos}
        if "meta.yaml" not in namen:
            raise ValueError(f"In '{datei.name}' fehlt 'meta.yaml'; es ist keine Projektdatei.")
        meta = _lade_yaml(z, "meta.yaml", datei)
        version = meta.get("format") if isinstance(meta, dict) else None
        if not isinstance(version, int):
            raise ValueError(f"In '{datei.name}' steht keine Format-Version.")
        if version > FORMAT_VERSION:
            raise ValueError(
                f"'{datei.name}' hat die Format-Version {version} und stammt von einer neueren "
                f"Programmversion; dieses Programm kennt nur bis Version {FORMAT_VERSION}."
            )
        for pflicht in _PFLICHT:
            if pflicht not in namen:
                raise ValueError(f"In '{datei.name}' fehlt '{pflicht}'.")
        konfiguration_text = z.read("projekt.yaml").decode("utf-8")
        konf = yaml.safe_load(konfiguration_text)
        material = _lade_yaml(z, "einstellungen/material.yaml", datei)
        masch = _lade_yaml(z, "einstellungen/maschine.yaml", datei)
        opt = _lade_yaml(z, "einstellungen/optimierung.yaml", datei)
        for teil, inhalt in (("maschine", masch), ("optimierung", opt)):
            if not isinstance(inhalt, dict) or "werte" not in inhalt:
                raise ValueError(f"'einstellungen/{teil}.yaml' in '{datei.name}' hat keine Werte.")
        material_name = (konf or {}).get("material")
        if not isinstance(material_name, str) or not material_name:
            raise ValueError(f"In 'projekt.yaml' von '{datei.name}' fehlt das Feld 'material'.")
        vorschau = z.read("vorschau.png") if "vorschau.png" in namen else None
        dateien = tuple(
            sorted(n for n in namen if n.startswith("bauteil/") and not n.endswith("/"))
        )
        return Projektdaten(
            pfad=datei,
            meta=meta,
            konfiguration_text=konfiguration_text,
            material=material,
            material_name=material_name,
            maschine=bib.maschine_aus_daten(
                masch["werte"], f"'einstellungen/maschine.yaml' in '{datei.name}'"
            ),
            maschine_name=masch.get("name"),
            optimierung=bib.optimierung_aus_daten(
                opt["werte"], f"'einstellungen/optimierung.yaml' in '{datei.name}'"
            ),
            optimierung_name=opt.get("name"),
            dateien=dateien,
            vorschau=vorschau,
            modus=str((konf or {}).get("modus", "fdm")),
        )


def entpacke_projekt(pfad: Path | str, ziel: Path | str) -> Path:
    """Entpackt eine Projektdatei in einen **leeren oder neuen** Ordner; gibt `projekt.yaml` zurück.

    Das Material wird als `materials/<name>.yaml` daneben gelegt, damit `lies_konfiguration` es dort
    findet. Der Ordner bekommt eine Markerdatei (`ARBEIT_MARKE`).

    Raises:
        ValueError: wenn der Zielordner nicht leer ist, die Datei ungültig ist oder beim
            Entpacken mehr Daten ankommen als erlaubt.
    """
    daten = lies_projekt(pfad)
    ordner = Path(ziel)
    if ordner.exists() and any(ordner.iterdir()):
        raise ValueError(f"Der Ordner '{ordner}' ist nicht leer; es wird nichts hineinentpackt.")
    ordner.mkdir(parents=True, exist_ok=True)
    wurzel = ordner.resolve()
    gesamt = 0
    with zipfile.ZipFile(daten.pfad) as z:
        for info in z.infolist():
            if info.is_dir() or info.filename.startswith(LAEUFE_IM_ARCHIV):
                continue  # die Läufe haben ihren eigenen Arbeitsordner (`ergebnisordner`)
            ziel_datei = (ordner / info.filename).resolve()
            if wurzel not in ziel_datei.parents:
                raise ValueError(f"Der Pfad '{info.filename}' bricht aus dem Arbeitsordner aus.")
            ziel_datei.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as quelle, open(ziel_datei, "wb") as ausgabe:
                while True:
                    block = quelle.read(1024 * 1024)
                    if not block:
                        break
                    gesamt += len(block)
                    if gesamt > MAX_ENTPACKT_BYTES:
                        raise ValueError(f"'{daten.pfad.name}' ist entpackt zu groß.")
                    ausgabe.write(block)
    material = ordner / "materials" / f"{bib.pruefe_name(daten.material_name)}.yaml"
    material.parent.mkdir(parents=True, exist_ok=True)
    material.write_text(
        yaml.safe_dump(daten.material, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    (ordner / ARBEIT_MARKE).write_text("von voxwerk angelegt; wird ersetzt\n", encoding="utf-8")
    return ordner / "projekt.yaml"


def oeffne_projekt(pfad: Path | str) -> Geoeffnet:
    """Öffnet ein Projekt: entpackt in den Arbeitsordner (ein früherer Stand wird ersetzt).

    Raises:
        ValueError: wenn der Arbeitsordner existiert, aber nicht von diesem Programm angelegt wurde.
    """
    datei = Path(pfad)
    daten = lies_projekt(datei)
    ordner = _arbeitsordner(datei)
    if ordner.exists():
        if not (ordner / ARBEIT_MARKE).is_file():
            raise ValueError(
                f"Der Arbeitsordner '{ordner}' stammt nicht von diesem Programm und bleibt "
                "unberührt."
            )
        shutil.rmtree(ordner)
    konfiguration = entpacke_projekt(datei, ordner)
    bereite_laeufe_vor(datei)
    return Geoeffnet(konfiguration=konfiguration, daten=daten, arbeitsordner=ordner)


# --------------------------------------------------------------------------- #
# Vergleich mit den Bibliotheken
# --------------------------------------------------------------------------- #


def _flach(wert: Any, vorn: str = "") -> dict[str, Any]:
    """Verschachtelte Werte als flache Zuordnung `a.b.c -> Wert` (für den Vergleich)."""
    if dataclasses.is_dataclass(wert) and not isinstance(wert, type):
        wert = dataclasses.asdict(wert)
    if isinstance(wert, dict):
        aus: dict[str, Any] = {}
        for k, v in wert.items():
            aus.update(_flach(v, f"{vorn}{k}."))
        return aus
    return {vorn.rstrip("."): wert}


def vergleiche_projekt(daten: Projektdaten) -> list[Vergleich]:
    """Vergleicht Material, Maschine und Optimierung des Projekts mit den Bibliotheken.

    Je Einstellungssatz: gleich, geändert (mit den abweichenden Feldern), fehlt (es gibt keinen
    Eintrag dieses Namens) oder ohne Namen (die Werte stammen aus keinem Eintrag).
    """
    from voxwerk.config.lesen import profilquellen
    from voxwerk.config.material import finde_profil_in_quellen, profil_aus_daten

    ergebnis: list[Vergleich] = []

    # Material
    try:
        projekt_profil = profil_aus_daten(daten.material, "dem Material im Projekt")
        bibliothek, _ = finde_profil_in_quellen(daten.material_name, profilquellen(None))
    except ValueError:
        ergebnis.append(Vergleich(bib.ART_MATERIAL, daten.material_name, FEHLT))
    else:
        a, b = _flach(projekt_profil), _flach(bibliothek)
        abw = tuple(
            bib.Abweichung(k, bib._text(a[k]), bib._text(b.get(k))) for k in a if a[k] != b.get(k)
        )
        ergebnis.append(
            Vergleich(bib.ART_MATERIAL, daten.material_name, GEAENDERT if abw else GLEICH, abw)
        )

    # Maschine und Optimierung. Im isotropen Modus gibt es keine Maschine (kein Druckverfahren).
    for art, name, projekt_wert, lesen, vergleichen in (
        *(
            ()
            if daten.modus == "isotrop"
            else (
                (
                    bib.ART_MASCHINE,
                    daten.maschine_name,
                    daten.maschine,
                    bib.lies_maschine,
                    bib.vergleiche_maschine,
                ),
            )
        ),
        (
            bib.ART_OPTIMIERUNG,
            daten.optimierung_name,
            daten.optimierung,
            bib.lies_optimierung,
            bib.vergleiche_optimierung,
        ),
    ):
        if not name:
            ergebnis.append(Vergleich(art, None, OHNE_NAMEN))
            continue
        try:
            eintrag = lesen(name)
        except ValueError:
            ergebnis.append(Vergleich(art, name, FEHLT))
            continue
        abw = tuple(vergleichen(projekt_wert, eintrag))
        ergebnis.append(Vergleich(art, name, GEAENDERT if abw else GLEICH, abw))
    return ergebnis


_ART = {
    bib.ART_MATERIAL: "Material",
    bib.ART_MASCHINE: "Maschine",
    bib.ART_OPTIMIERUNG: "Optimierung",
}


def art_text(art: str) -> str:
    """Die Art eines Einstellungssatzes als Wort für Meldungen."""
    return _ART.get(art, art)


def hinweise_zum_vergleich(vergleiche: list[Vergleich]) -> list[str]:
    """Sätze für den Nutzer: Was weicht von der Bibliothek ab, was fehlt dort.

    Es gelten immer die Werte des Projekts; die Sätze sagen es.
    """
    saetze: list[str] = []
    for v in vergleiche:
        wer = f"{art_text(v.art)} '{v.name}'"
        if v.status == GEAENDERT:
            felder = "; ".join(f"{a.feld} {a.projekt} gegen {a.bibliothek}" for a in v.abweichungen)
            saetze.append(
                f"Hinweis: {wer} weicht von der Bibliothek ab ({felder}; Projekt gegen "
                "Bibliothek). "
                "Es gelten die Werte des Projekts."
            )
        elif v.status == FEHLT:
            saetze.append(
                f"Hinweis: {wer} gibt es in der Bibliothek nicht. Es gelten die Werte des Projekts."
            )
    return saetze


def _lauf_ordner(wurzel: Path) -> list[Path]:
    """Die Ordner `lauf_NNN` in `wurzel`, nach Nummer."""
    if not wurzel.is_dir():
        return []
    ordner = [
        p
        for p in wurzel.iterdir()
        if p.is_dir() and p.name.startswith("lauf_") and p.name[5:].isdigit()
    ]
    return sorted(ordner, key=lambda p: int(p.name[5:]))


UEBERGABE_ORDNER = "oeffnen_in"
"""Unterordner eines Laufs für die Dateien, mit denen andere Programme gestartet werden."""


def _in_die_datei(datei: Path) -> bool:
    """Checkpoint (nur zum Fortsetzen), STEP-Exporte (groß, neu erzeugbar) und die Kopien für
    andere Programme bleiben draußen."""
    if datei.parent.name == UEBERGABE_ORDNER:
        return False
    name = datei.name.lower()
    return name != "checkpoint.npz" and not name.endswith((".step", ".stp"))


def _crc(datei: Path) -> int:
    import zlib

    wert = 0
    with open(datei, "rb") as f:
        while block := f.read(1024 * 1024):
            wert = zlib.crc32(block, wert)
    return wert


def _lauf_dateien(wurzel: Path) -> dict[str, Path]:
    """{Name in der Projektdatei: Datei} aller Läufe im Arbeitsordner, ohne Ausgeschlossenes."""
    gefunden: dict[str, Path] = {}
    for lauf in _lauf_ordner(wurzel):
        for datei in sorted(lauf.rglob("*")):
            if datei.is_file() and _in_die_datei(datei):
                gefunden[f"{LAEUFE_IM_ARCHIV}{datei.relative_to(wurzel).as_posix()}"] = datei
    return gefunden


def _stand(datei: Path) -> dict[str, int]:
    s = datei.stat()
    return {"groesse": s.st_size, "mtime_ns": s.st_mtime_ns}


def _lies_marke(wurzel: Path) -> dict[str, Any]:
    import json

    try:
        roh = json.loads((wurzel / STAND_MARKE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return roh if isinstance(roh, dict) else {}


def _schreibe_marke(wurzel: Path, projekt: Path, **zusatz: Any) -> None:
    import json

    wurzel.mkdir(parents=True, exist_ok=True)
    alt = _lies_marke(wurzel)
    alt.update({"stand": _stand(projekt), **zusatz})
    (wurzel / STAND_MARKE).write_text(json.dumps(alt), encoding="utf-8")


def _entpacke_laeufe(projekt: Path, wurzel: Path) -> None:
    """Die Läufe der Datei in den Arbeitsordner; **die Datei gewinnt** bei gleichem Namen.

    Was im Arbeitsordner zu einem Lauf der Datei gehört, aber in der Datei fehlt (außer Checkpoint
    und STEP), fällt weg; Läufe, die die Datei nicht kennt, bleiben.
    """
    wurzel.mkdir(parents=True, exist_ok=True)
    ziel_wurzel = wurzel.resolve()
    gesamt = 0
    with zipfile.ZipFile(projekt) as z:
        infos = [
            i for i in z.infolist() if i.filename.startswith(LAEUFE_IM_ARCHIV) and not i.is_dir()
        ]
        namen = {i.filename for i in infos}
        laeufe = {i.filename.split("/")[1] for i in infos if i.filename.count("/") >= 2}
        for lauf in laeufe:
            vorhanden = wurzel / lauf
            if vorhanden.is_dir():
                for datei in vorhanden.rglob("*"):
                    arc = f"{LAEUFE_IM_ARCHIV}{datei.relative_to(wurzel).as_posix()}"
                    if datei.is_file() and _in_die_datei(datei) and arc not in namen:
                        datei.unlink()
        neueste: dict[str, float] = {}
        for info in infos:
            relativ = info.filename[len(LAEUFE_IM_ARCHIV) :]
            ziel = (wurzel / relativ).resolve()
            if ziel_wurzel not in ziel.parents:
                raise ValueError(f"Der Pfad '{info.filename}' bricht aus dem Arbeitsordner aus.")
            ziel.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as quelle, open(ziel, "wb") as ausgabe:
                while block := quelle.read(1024 * 1024):
                    gesamt += len(block)
                    if gesamt > MAX_ENTPACKT_BYTES:
                        raise ValueError(f"Die Läufe in '{projekt.name}' sind entpackt zu groß.")
                    ausgabe.write(block)
            # Die Zeit der Datei bleibt die des Rechnens, nicht die des Entpackens: Die Läufeliste
            # zeigt, wann gerechnet wurde.
            zeit = time.mktime((*info.date_time, 0, 0, -1))
            os.utime(ziel, (zeit, zeit))
            lauf = info.filename.split("/")[1]
            neueste[lauf] = max(neueste.get(lauf, 0.0), zeit)
        for lauf, zeit in neueste.items():
            os.utime(wurzel / lauf, (zeit, zeit))


def _kopiere_eintrag(z_ein: zipfile.ZipFile, info: zipfile.ZipInfo, z_aus: zipfile.ZipFile) -> None:
    neu = zipfile.ZipInfo(info.filename, info.date_time)
    neu.compress_type = info.compress_type
    neu.external_attr = info.external_attr
    with (
        z_ein.open(info) as quelle,
        z_aus.open(neu, "w", force_zip64=info.file_size > 2**30) as ziel,
    ):
        shutil.copyfileobj(quelle, ziel, 1024 * 1024)


def _schreibe_zip_mit_laeufen(projekt: Path, hilfe: Path, soll: dict[str, Path]) -> None:
    """Schreibt `hilfe`: alle Teile der Datei, dazu die Läufe aus `soll` (sie ersetzen gleiche)."""
    with (
        zipfile.ZipFile(projekt) as z_ein,
        zipfile.ZipFile(hilfe, "w", zipfile.ZIP_DEFLATED) as z_aus,
    ):
        for info in z_ein.infolist():
            if info.is_dir() or info.filename in soll:
                continue
            _kopiere_eintrag(z_ein, info, z_aus)
        for arc, datei in soll.items():
            z_aus.write(datei, arc)


def _schreibe_zip_ohne_laeufe(projekt: Path, hilfe: Path, vorsatz: str = LAEUFE_IM_ARCHIV) -> None:
    """Schreibt `hilfe`: die Projektdatei ohne die Einträge, die mit `vorsatz` beginnen.

    Ohne Angabe fallen alle eingebetteten Läufe weg (für das Archiv); `ergebnisse/lauf_003/` nimmt
    nur diesen einen Lauf heraus (Lauf löschen).
    """
    with (
        zipfile.ZipFile(projekt) as z_ein,
        zipfile.ZipFile(hilfe, "w", zipfile.ZIP_DEFLATED) as z_aus,
    ):
        for info in z_ein.infolist():
            if not info.is_dir() and not info.filename.startswith(vorsatz):
                _kopiere_eintrag(z_ein, info, z_aus)


def _haenge_laeufe_an(projekt: Path, hilfe: Path, neu: dict[str, Path]) -> None:
    """Schreibt `hilfe`: die Projektdatei roh kopiert, dazu nur die neuen Einträge am Ende.

    **Schnell, weil nichts neu komprimiert wird:** Die vorhandenen Einträge bleiben Byte für Byte
    an ihrer Stelle (Kopie der Datei), angehängt wird nur, was neu ist; `zipfile` schreibt am Ende
    das Inhaltsverzeichnis neu. Nur für Namen, die **nicht** in der Datei stehen (sonst gäbe es
    doppelte Einträge); geändert wird nur die Kopie `hilfe`, das Ersetzen der Datei macht der
    Aufrufer.
    """
    shutil.copyfile(projekt, hilfe)
    with zipfile.ZipFile(hilfe, "a", zipfile.ZIP_DEFLATED) as z:
        for arc, datei in neu.items():
            z.write(datei, arc)


def uebernimm_laeufe(projekt: Path | str) -> bool:
    """Schreibt die Läufe des Arbeitsordners in die Projektdatei (atomar; nichts geht verloren).

    Läufe, die nur in der Datei stehen, bleiben; gleiche Dateien werden ersetzt. Ohne Änderung wird
    nicht neu geschrieben.

    Returns:
        Wahr, wenn die Datei neu geschrieben wurde.

    Raises:
        ValueError: wenn die Projektdatei fehlt.
        OSError: wenn das Schreiben scheitert (die alte Datei bleibt dann heil).
    """
    datei = Path(projekt)
    if not datei.is_file():
        raise ValueError(f"Die Projektdatei '{datei}' gibt es nicht.")
    wurzel = ergebnisordner(datei)
    soll = _lauf_dateien(wurzel)
    with zipfile.ZipFile(datei) as z:
        ist = {i.filename: (i.file_size, i.CRC) for i in z.infolist() if not i.is_dir()}
    neu = {arc: d for arc, d in soll.items() if arc not in ist}
    geaendert = {
        arc: d for arc, d in soll.items() if arc in ist and ist[arc] != (d.stat().st_size, _crc(d))
    }
    if not neu and not geaendert:
        _schreibe_marke(wurzel, datei)
        return False
    hilfe = datei.with_name(datei.name + ".tmp")
    try:
        if geaendert:
            # Ein vorhandener Eintrag ändert sich: alles neu schreiben (kein doppelter Name).
            _schreibe_zip_mit_laeufen(datei, hilfe, soll)
        else:
            _haenge_laeufe_an(datei, hilfe, neu)  # der Normalfall: ein neuer Lauf
        os.replace(hilfe, datei)
    finally:
        if hilfe.exists():
            hilfe.unlink()
    _schreibe_marke(wurzel, datei)
    return True


def loesche_lauf(projekt: Path | str, nummer: int) -> None:
    """Löscht einen Lauf aus der Projektdatei und aus dem Arbeitsordner (endgültig).

    Atomar in der Reihenfolge: Der Laufordner wird erst umbenannt (geht das nicht, etwa weil eine
    Datei offen ist, bleibt alles wie es war), dann die Datei ohne den Lauf neu geschrieben
    (scheitert das, kommt der Ordner zurück), zuletzt der umbenannte Ordner entfernt. Ein
    gelöschter Lauf kommt nicht von selbst zurück: Er steht weder im Arbeitsordner noch in der
    Datei, und ein alter Ordner
    `<Name>_ergebnisse` wird nur einmal übernommen. Die Nummer eines gelöschten **letzten** Laufs
    wird wieder vergeben.

    Raises:
        ValueError: wenn es den Lauf weder in der Datei noch im Arbeitsordner gibt.
        OSError: wenn das Löschen scheitert (dann ist der Stand wie vorher).
    """
    datei = Path(projekt)
    bereite_laeufe_vor(datei)
    name = f"lauf_{nummer:03d}"
    vorsatz = f"{LAEUFE_IM_ARCHIV}{name}/"
    wurzel = ergebnisordner(datei)
    ordner = wurzel / name
    with zipfile.ZipFile(datei) as z:
        in_datei = any(n.startswith(vorsatz) for n in z.namelist())
    if not in_datei and not ordner.is_dir():
        raise ValueError(f"Den Lauf '{name}' gibt es in '{datei.name}' nicht.")
    weg = ordner.with_name(name + ".loeschen")
    if weg.exists():
        shutil.rmtree(weg, ignore_errors=True)
    if ordner.is_dir():
        os.replace(ordner, weg)  # scheitert hier etwas, hat sich noch nichts geändert
    try:
        if in_datei:
            hilfe = datei.with_name(datei.name + ".tmp")
            try:
                _schreibe_zip_ohne_laeufe(datei, hilfe, vorsatz)
                os.replace(hilfe, datei)
            finally:
                if hilfe.exists():
                    hilfe.unlink()
    except BaseException:
        if weg.is_dir() and not ordner.exists():
            os.replace(weg, ordner)  # der Lauf kommt zurück
        raise
    shutil.rmtree(weg, ignore_errors=True)
    _schreibe_marke(wurzel, datei)


def bereite_laeufe_vor(projekt: Path | str) -> None:
    """Der Arbeitsordner trägt die Läufe der Datei, und die Datei die des Arbeitsordners.

    Billig, wenn nichts zu tun ist (Größe und Zeit der Datei, Namen der Läufe; keine Inhalte).

    Ändert sich die Datei von außen (anderer Rechner, anderer Stand), kommen ihre Läufe in den
    Arbeitsordner (die Datei gewinnt); Läufe, die nur im Arbeitsordner stehen (Programm vor dem
    Übernehmen beendet), und Läufe eines alten Ordners `<Name>_ergebnisse` neben der Datei werden in
    die Datei übernommen.

    Raises:
        ValueError: bei einer ungültigen Projektdatei (auch ein Pfad, der ausbricht).
    """
    datei = Path(projekt)
    if not datei.is_file():
        return
    wurzel = ergebnisordner(datei)
    marke = _lies_marke(wurzel)
    alte = [o for o in alte_ergebnisordner(datei) if o.is_dir()]
    alte_laeufe_offen = bool(alte) and not marke.get("alte_uebernommen")
    if marke.get("stand") == _stand(datei) and not alte_laeufe_offen:
        # Die Datei ist unverändert. Fehlt ihr ein Lauf des Arbeitsordners (Programm vor dem
        # Übernehmen beendet), wird er jetzt nachgetragen.
        with zipfile.ZipFile(datei) as z:
            in_datei = set(z.namelist())
        if set(_lauf_dateien(wurzel)) <= in_datei:
            return
        uebernimm_laeufe(datei)
        return
    lies_projekt(datei)  # prüft die Pfade im Archiv, bevor etwas entpackt wird
    _entpacke_laeufe(datei, wurzel)
    if alte_laeufe_offen:
        for lauf in (x for alt in alte for x in alt.iterdir() if x.is_dir()):
            nummer = ordnernamen.laufnummer(lauf.name)
            if nummer is None:
                continue
            ziel = wurzel / f"lauf_{nummer:03d}"
            if not ziel.exists():
                shutil.copytree(lauf, ziel)
    uebernimm_laeufe(datei)
    _schreibe_marke(wurzel, datei, alte_uebernommen=True)


def kopiere_laeufe(von: Path | str, nach: Path | str) -> bool:
    """Nimmt die Läufe eines Projekts in ein anderes mit (Speichern unter).

    Returns:
        Wahr, wenn die Zieldatei neu geschrieben wurde.
    """
    quelle, ziel = Path(von), Path(nach)
    bereite_laeufe_vor(quelle)
    bereite_laeufe_vor(ziel)
    for lauf in _lauf_ordner(ergebnisordner(quelle)):
        shutil.copytree(lauf, ergebnisordner(ziel) / lauf.name, dirs_exist_ok=True)
    return uebernimm_laeufe(ziel)


def nimm_laeufe_auf(projekt: Path | str, ordner: Sequence[Path]) -> None:
    """Nimmt fertige Läufe, die außerhalb liegen, als neue Läufe in das Projekt auf.

    Gebraucht beim ersten Speichern: Ohne Projektdatei rechnet das Fenster in einen Ordner neben dem
    Bauteil. Die Ordner bleiben dort liegen; die Reihenfolge wird zur Reihenfolge der Nummern.

    Raises:
        OSError: wenn das Kopieren oder Schreiben scheitert; das Projekt hat dann keinen der Läufe.
    """
    datei = Path(projekt)
    neu: list[Path] = []
    muster = [f"{n}_*" for n in ordnernamen.RUNDE.values()]
    try:
        for quelle in ordner:
            ziel = naechster_lauf(datei)
            neu.append(ziel)
            # Die Runden einer Suche liegen im Ordner eines Einzellaufs und sind eigene Läufe.
            shutil.copytree(quelle, ziel, ignore=shutil.ignore_patterns(*muster))
        uebernimm_laeufe(datei)
    except BaseException:
        for ziel in neu:
            shutil.rmtree(ziel, ignore_errors=True)
        raise


def _lauf_nummern(projekt: Path) -> list[int]:
    bereite_laeufe_vor(projekt)
    ordner = ergebnisordner(projekt)
    if not ordner.is_dir():
        return []
    nummern = []
    for p in ordner.iterdir():
        if p.is_dir() and p.name.startswith("lauf_") and p.name[5:].isdigit():
            nummern.append(int(p.name[5:]))
    return sorted(nummern)


def naechster_lauf(projekt: Path | str) -> Path:
    """Der Arbeitsordner des nächsten Laufs: `lauf_NNN` mit der nächsten freien Nummer."""
    p = Path(projekt)
    nummern = _lauf_nummern(p)
    return ergebnisordner(p) / f"lauf_{(nummern[-1] + 1 if nummern else 1):03d}"


def letzter_lauf(projekt: Path | str) -> Path | None:
    """Der Ordner des letzten Laufs oder ``None``, wenn es noch keinen gibt."""
    p = Path(projekt)
    nummern = _lauf_nummern(p)
    return ergebnisordner(p) / f"lauf_{nummern[-1]:03d}" if nummern else None


@dataclass(frozen=True)
class LaufInfo:
    """Ein Lauf im Ergebnisordner eines Projekts."""

    nummer: int
    ordner: Path
    urteil: str | None
    """Das Urteil aus `status.json`; ``None``, wenn es fehlt oder nicht lesbar ist."""

    angelegt: datetime.datetime
    hat_ergebnis: bool
    hat_bericht: bool
    name: str = ""
    """Der Name, den der Nutzer dem Lauf gegeben hat (`benenne_lauf`); leer ohne eigenen Namen."""


LAUFNAME_TXT = "name.txt"
LAUFNAME_LAENGE = 60


def benenne_lauf(ordner: Path | str, name: str) -> None:
    """Gibt einem Lauf einen Namen; ein leerer Name nimmt ihn wieder weg.

    Der Ordner behält seine Nummer. Die Datei bleibt auch ohne Namen stehen (leer): Eine gelöschte
    käme beim nächsten Öffnen aus der Projektdatei zurück (`_entpacke_laeufe`).

    Raises:
        ValueError: wenn es den Laufordner nicht gibt.
    """
    ziel = Path(ordner)
    if not ziel.is_dir():
        raise ValueError(f"Den Laufordner '{ziel}' gibt es nicht.")
    (ziel / LAUFNAME_TXT).write_text(_laufname(name), encoding="utf-8")


def _laufname(roh: str) -> str:
    return " ".join(roh.split())[:LAUFNAME_LAENGE]


def _lies_laufname(ordner: Path) -> str:
    try:
        return _laufname((ordner / LAUFNAME_TXT).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return ""


def lies_laeufe(projekt: Path | str) -> list[LaufInfo]:
    """Die Läufe eines Projekts nach Nummer, ohne etwas zu verändern.

    Übergangen werden fremde Ordner und Dateien im Ergebnisordner (nur `lauf_NNN` zählt).
    """
    import json

    p = Path(projekt)
    laeufe: list[LaufInfo] = []
    for nummer in _lauf_nummern(p):
        ordner = ergebnisordner(p) / f"lauf_{nummer:03d}"
        urteil = None
        status = ordner / "status.json"
        if status.is_file():
            try:
                roh = json.loads(status.read_text(encoding="utf-8")).get("urteil")
                urteil = str(roh) if roh else None
            except (OSError, ValueError, AttributeError):
                urteil = None
        laeufe.append(
            LaufInfo(
                nummer=nummer,
                ordner=ordner,
                urteil=urteil,
                angelegt=datetime.datetime.fromtimestamp(
                    # Nicht der Ordner: Seine Zeit springt mit jedem Export und jedem Umbenennen.
                    (status if status.is_file() else ordner).stat().st_mtime
                ),
                hat_ergebnis=(ordner / "ergebnis.stl").is_file(),
                hat_bericht=(ordner / "bericht.html").is_file(),
                name=_lies_laufname(ordner),
            )
        )
    return laeufe


_LAUFWERTE = (
    ("einstellungen/material.yaml", "material.yaml"),
    ("einstellungen/maschine.yaml", "maschine.yaml"),
    ("einstellungen/optimierung.yaml", "optimierung.yaml"),
    ("meta.yaml", "projekt_meta.yaml"),
)


def schreibe_laufwerte(lauf_ordner: Path | str, projekt: Path | str) -> list[Path]:
    """Kopiert die Werte der Projektdatei in den Lauf (`werte/`), mit denen er gerechnet hat.

    Damit ist der Lauf in sich nachvollziehbar, auch wenn sich Projekt oder Bibliotheken später
    ändern. Ein vorhandenes `werte/` wird überschrieben.

    Raises:
        ValueError: wenn der Laufordner oder die Projektdatei fehlt oder ungültig ist.
    """
    ordner = Path(lauf_ordner)
    if not ordner.is_dir():
        raise ValueError(f"Den Laufordner '{ordner}' gibt es nicht.")
    daten = lies_projekt(projekt)  # prueft die Datei
    ziel = ordner / "werte"
    ziel.mkdir(exist_ok=True)
    geschrieben: list[Path] = []
    with zipfile.ZipFile(daten.pfad) as z:
        for im_archiv, name in _LAUFWERTE:
            datei = ziel / name
            datei.write_bytes(z.read(im_archiv))
            geschrieben.append(datei)
    return geschrieben


def packe_archiv(
    projekt: Path | str,
    ziel: Path | str,
    *,
    mit_ergebnissen: bool = True,
    laeufe: list[int] | None = None,
) -> Path:
    """Packt Projektdatei und (auf Wunsch) Ergebnisse in ein ZIP zum Weitergeben.

    Args:
        projekt: Die Projektdatei.
        ziel: Das Archiv.
        mit_ergebnissen: Ob der Ergebnisordner mitkommt.
        laeufe: Nur diese Laufnummern (ohne Angabe alle).

    Raises:
        ValueError: wenn die Projektdatei fehlt.
        OSError: wenn das Schreiben scheitert (ein vorhandenes Archiv bleibt dann heil).
    """
    p = Path(projekt)
    if not p.is_file():
        raise ValueError(f"Die Projektdatei '{p}' gibt es nicht.")
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    hilfe = ziel.with_name(ziel.name + ".tmp")
    ohne = ziel.with_name(ziel.name + ".ohne.tmp")
    try:
        # Die Läufe kommen als Ordner `<Name>_ergebnisse` (je nach Sprache) ins Archiv, mit allem,
        # auch Checkpoint und STEP, und nur die gewählten; die Projektdatei darin trägt sie nicht
        # noch einmal.
        _schreibe_zip_ohne_laeufe(p, ohne)
        with zipfile.ZipFile(hilfe, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(ohne, p.name)
            if mit_ergebnissen:
                for lauf in lies_laeufe(p):
                    if laeufe is not None and lauf.nummer not in laeufe:
                        continue
                    vorn = f"{ordnernamen.archiv(p.stem)}/{ordnernamen.lauf(lauf.nummer)}"
                    for datei in sorted(lauf.ordner.rglob("*")):
                        if datei.is_file():
                            z.write(datei, f"{vorn}/{datei.relative_to(lauf.ordner).as_posix()}")
        os.replace(hilfe, ziel)
    finally:
        for rest in (hilfe, ohne):
            if rest.exists():
                rest.unlink()
    return ziel
