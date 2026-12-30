# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zwischenspeicher für das Spannungsfeld des Originals am Tetraedernetz (15.11.2026).

**Warum.** Ein Lauf rechnet den Nachweis am Netz zweimal: am optimierten Teil und als
„Spannung am Original“ (der voll gefüllte Bauraum mit denselben Lagern, Lasten und demselben
Werkstoff). Die zweite Rechnung hängt **nicht** vom Optimierungsergebnis ab, kostet aber etwa
so viel wie die erste (gemessen am 15.11.2026 an `isotrop_kragarm` und `test1_kragarm`: rund
400 s von 1050 s, davon 367 s Vernetzen mit fTetWild, siehe `docs/arbeitsstand.md`, „Stufe 4“).
Wer dasselbe Teil mit denselben Lasten noch einmal rechnet, bekommt das Feld aus diesem
Speicher.

**Der Schlüssel enthält alles, wovon das Feld abhängt, und nichts, wovon es nicht abhängt:**

| Eingeht | weil |
|---|---|
| Inhalt der Bauraumdatei (SHA-256) und ihre Einheit | die Geometrie des Originals |
| Inhalt der Markerdateien und ihr Maßstab | sie legen Lager und Lasten fest |
| Lager, Federn, Symmetrie, Kräfte, Schwerkraft, Fliehkraft | Randbedingungen und Lasten |
| Voxelkante, Netzkante, `ORDNUNG`, `RAND_TOLERANZ_MM` | Auflösung von Netz und Rand |
| Steifigkeit und Dichte des Werkstoffs | die Spannung und die Volumenlasten |
| Bettfläche (Drehung und Aufpunkt) | die Koordinaten, in denen das Feld abgelegt wird |
| Modus, fTetWild-Einstellungen und -Version, `VERSION` | andere Netze, anderes Feld |

Nicht eingehen: Ziel, Iterationen, alles unter `druck`, Sicherheitsfaktor und Festigkeiten (die
Spannung nach
von Mises hängt nur an der Steifigkeit), geschützte Zonen, Glättung, Dateiname und Ordner.

**fTetWild ist nicht deterministisch** (`ftetwild.py`): Das abgelegte Feld ist eine Verwirklichung
des Netzes.
Der Speicher macht Läufe am selben Teil damit vergleichbar, weil das Original nicht mehr von Lauf
zu Lauf
streut; er verändert keine Zahl des optimierten Teils.

**Der Speicher ist nur ein Beschleuniger.** Er darf nie einen Lauf verhindern: Lesefehler,
beschädigte oder
unvollständige Dateien und ein nicht beschreibbarer Ordner sind „nicht da“, kein Fehler. Es bleiben
die
`MAX_EINTRAEGE` jüngsten Einträge.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import numpy as np

VERSION = 1
"""Erhöhen, wenn sich ändert, was ein Eintrag bedeutet; alte Einträge gelten dann als nicht da."""

MAX_EINTRAEGE = 8
"""So viele Einträge bleiben liegen (je rund 10 bis 20 MB). Der älteste geht zuerst."""

SPEICHER_UMGEBUNG = "VOXWERK_ZWISCHENSPEICHER"
"""Setzt den Ordner woandershin (die Tests nutzen es)."""

_FELDER = ("knoten", "tetraeder", "werte")


def speicherordner() -> Path:
    """Der Ordner der Einträge: `%LOCALAPPDATA%\\voxwerk\\zwischenspeicher\\netzspannung`."""
    gesetzt = os.environ.get(SPEICHER_UMGEBUNG)
    if gesetzt:
        return Path(gesetzt)
    basis = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    wurzel = Path(basis) if basis else Path.home() / ".cache"
    return wurzel / "voxwerk" / "zwischenspeicher" / "netzspannung"


def _sha256_datei(pfad: Path) -> str:
    h = hashlib.sha256()
    with pfad.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _ser(wert: Any) -> Any:
    if isinstance(wert, np.ndarray):
        return [float(x) for x in wert.ravel()]
    if isinstance(wert, np.generic):
        return wert.item()
    if isinstance(wert, Path):
        return str(wert)
    raise TypeError(f"Nicht ablegbar: {type(wert).__name__}")


def schluessel_original(konfiguration: Any, aufgabe: Any, system: Any, netzkante_mm: float) -> str:
    """Der SHA-256-Schlüssel (64 Hexzeichen) für das Original dieser Aufgabe.

    Raises:
        OSError: wenn die Bauraumdatei oder eine Markerdatei nicht lesbar ist.
    """
    from voxwerk.config.lesen import FELDER_BEWEGUNGSGRENZE, auswahlen_von, ohne_felder
    from voxwerk.config.schreiben import als_daten
    from voxwerk.validation import am_netz, ftetwild

    daten = als_daten(konfiguration)
    marker: dict[str, Any] = {}
    for eintrag in (*konfiguration.lager, *konfiguration.kraefte, *konfiguration.federn):
        for auswahl in auswahlen_von(eintrag):
            pfad = auswahl.markerpfad()
            if pfad is not None:
                marker[str(pfad.name)] = [_sha256_datei(pfad), auswahl.marker_faktor_nach_mm]

    material = aufgabe.material
    s = material.steifigkeit
    try:
        import pytetwild

        tet_version = str(getattr(pytetwild, "__version__", "unbekannt"))
    except ImportError:
        tet_version = "fehlt"

    inhalt = {
        "version": VERSION,
        "modus": getattr(konfiguration, "modus", "fdm"),
        "bauteil": _sha256_datei(Path(konfiguration.bauraum_datei)),
        "einheit": daten.get("bauraum", {}).get("einheit"),
        "marker": marker,
        "lager": daten.get("lager"),
        "federn": daten.get("federn"),
        "symmetrie": daten.get("symmetrie"),
        "kraefte": ohne_felder(daten.get("kraefte"), *FELDER_BEWEGUNGSGRENZE),
        "schwerkraft": daten.get("schwerkraft"),
        "fliehkraft": daten.get("fliehkraft"),
        "voxelkante_mm": float(aufgabe.gitter.h_mm),
        "netzkante_mm": float(netzkante_mm),
        "ordnung": am_netz.ORDNUNG,
        "rand_toleranz_mm": am_netz.RAND_TOLERANZ_MM,
        "steifigkeit": [s.E1_MPa, s.E3_MPa, s.nu12, s.nu13, s.G13_MPa],
        "dichte_t_mm3": float(material.dichte_t_mm3),
        "drehmatrix": np.asarray(system.drehmatrix),
        "bettpunkt_mm": np.asarray(system.bettpunkt_cad_mm),
        "ftetwild": [
            ftetwild.HUELLE_RELATIV,
            ftetwild.OPTIMIEREN,
            ftetwild.VEREINFACHEN,
            ftetwild.AUSSEN_FAKTOR,
            ftetwild.AUSSEN_RASTER,
            ftetwild.AUSSEN_STEIGUNG,
            tet_version,
        ],
    }
    # Nur wenn vorhanden: Ohne sie bleibt der Schlüssel der alte und das Original gültig.
    inhalt.update({n: daten[n] for n in ("punktmassen", "beschleunigungen") if n in daten})
    if "punktmassen" in inhalt:
        inhalt["punktmassen"] = ohne_felder(
            inhalt["punktmassen"], "verbindet_starr", *FELDER_BEWEGUNGSGRENZE
        )
    text = json.dumps(inhalt, sort_keys=True, default=_ser)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def lade_original(schluessel: str) -> dict[str, np.ndarray] | None:
    """Das abgelegte Feld (`knoten`, `tetraeder`, `werte`) oder `None`.

    `None` heißt auch: Datei beschädigt, unvollständig oder nicht lesbar. Der Aufrufer rechnet dann.
    """
    datei = speicherordner() / f"{schluessel}.npz"
    try:
        if not datei.is_file():
            return None
        with np.load(datei) as d:
            if not all(name in d.files for name in _FELDER):
                return None
            feld = {
                "knoten": np.asarray(d["knoten"], dtype=np.float32),
                "tetraeder": np.asarray(d["tetraeder"], dtype=np.int32),
                "werte": np.asarray(d["werte"], dtype=np.float32),
            }
        if feld["tetraeder"].ndim != 2 or feld["werte"].shape[0] != feld["tetraeder"].shape[0]:
            return None
        return feld
    except (OSError, ValueError, KeyError, EOFError, RuntimeError):
        return None


def speichere_original(schluessel: str, feld: dict[str, Any]) -> None:
    """Legt das Feld ab und räumt auf. Ein Fehler beim Schreiben ist kein Fehler des Laufs."""
    ordner = speicherordner()
    try:
        ordner.mkdir(parents=True, exist_ok=True)
        ziel = ordner / f"{schluessel}.npz"
        hilfe = ordner / f"{schluessel}.tmp.npz"
        np.savez_compressed(
            hilfe,
            knoten=np.asarray(feld["knoten"], dtype=np.float32),
            tetraeder=np.asarray(feld["tetraeder"], dtype=np.int32),
            werte=np.asarray(feld["werte"], dtype=np.float32),
        )
        os.replace(hilfe, ziel)
        _raeume_auf(ordner)
    except OSError:
        return


def _raeume_auf(ordner: Path) -> None:
    eintraege = sorted(
        (p for p in ordner.glob("*.npz") if not p.name.endswith(".tmp.npz")),
        key=lambda p: p.stat().st_mtime,
    )
    for alt in eintraege[:-MAX_EINTRAEGE] if len(eintraege) > MAX_EINTRAEGE else []:
        try:
            alt.unlink()
        except OSError:
            continue
