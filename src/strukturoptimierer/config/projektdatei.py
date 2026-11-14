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

**Öffnen** entpackt in einen Arbeitsordner; daraus ist `projekt.yaml` mit dem vorhandenen
`lies_konfiguration` lesbar (das Material liegt als `materials/<name>.yaml` daneben). Der
Arbeitsordner trägt eine Markerdatei; nur solche Ordner werden ersetzt, nie ein fremder.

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
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from strukturoptimierer.config import bibliothek as bib
from strukturoptimierer.core import DruckerVorgaben

FORMAT_VERSION = 1
ENDUNG = ".sopt"
MAX_ENTPACKT_BYTES = 4 * 1024**3
"""Obergrenze der entpackten Größe; eine STEP-Datei mit mehreren hundert MB passt hinein."""

ARBEIT_UMGEBUNG = "STRUKTUROPTIMIERER_ARBEIT"
ARBEIT_MARKE = ".sopt-arbeit"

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


def ergebnisordner(projekt: Path | str) -> Path:
    """Der Ordner für die Läufe: `<Name>_ergebnisse` neben der Projektdatei."""
    p = Path(projekt)
    return p.with_name(f"{p.stem}_ergebnisse")


def _arbeitswurzel() -> Path:
    gesetzt = os.environ.get(ARBEIT_UMGEBUNG)
    if gesetzt:
        return Path(gesetzt)
    basis = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    wurzel = Path(basis) if basis else Path.home() / ".cache"
    return wurzel / "strukturoptimierer" / "arbeit"


def _arbeitsordner(projekt: Path) -> Path:
    kennung = hashlib.sha1(str(projekt.resolve()).encode("utf-8")).hexdigest()[:12]
    return _arbeitswurzel() / kennung


def _programmversion() -> str:
    try:
        from importlib.metadata import version

        return version("strukturoptimierer")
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

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.config.material import schreibe_profil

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
    for abschnitt in ("lager", "federn", "kraefte", "geschuetzt"):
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
            if info.is_dir():
                continue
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
    (ordner / ARBEIT_MARKE).write_text(
        "von strukturoptimierer angelegt; wird ersetzt\n", encoding="utf-8"
    )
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
    from strukturoptimierer.config.lesen import profilquellen
    from strukturoptimierer.config.material import finde_profil_in_quellen, profil_aus_daten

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

    # Maschine und Optimierung
    for art, name, projekt_wert, lesen, vergleichen in (
        (
            bib.ART_MASCHINE,
            daten.maschine_name,
            daten.maschine,
            bib.lies_maschine,
            bib.vergleiche_maschine,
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


def _lauf_nummern(projekt: Path) -> list[int]:
    ordner = ergebnisordner(projekt)
    if not ordner.is_dir():
        return []
    nummern = []
    for p in ordner.iterdir():
        if p.is_dir() and p.name.startswith("lauf_") and p.name[5:].isdigit():
            nummern.append(int(p.name[5:]))
    return sorted(nummern)


def naechster_lauf(projekt: Path | str) -> Path:
    """Der Ordner des nächsten Laufs: `<Name>_ergebnisse/lauf_NNN`, nächste freie Nummer."""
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
                angelegt=datetime.datetime.fromtimestamp(ordner.stat().st_mtime),
                hat_ergebnis=(ordner / "ergebnis.stl").is_file(),
                hat_bericht=(ordner / "bericht.html").is_file(),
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
    try:
        with zipfile.ZipFile(hilfe, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(p, p.name)
            if mit_ergebnissen:
                wurzel = ergebnisordner(p)
                for lauf in lies_laeufe(p):
                    if laeufe is not None and lauf.nummer not in laeufe:
                        continue
                    for datei in sorted(lauf.ordner.rglob("*")):
                        if datei.is_file():
                            z.write(datei, f"{wurzel.name}/{datei.relative_to(wurzel).as_posix()}")
        os.replace(hilfe, ziel)
    finally:
        if hilfe.exists():
            hilfe.unlink()
    return ziel
