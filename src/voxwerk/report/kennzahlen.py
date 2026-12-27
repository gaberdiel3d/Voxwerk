# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kennzahlen eines Laufs als kleine Datei, damit das Fenster sie ohne Bericht zeigen kann.

Der Reiter Ergebnis, die Projektübersicht und die Liste der Läufe zeigen Masse, Auslastung und
Verformung (Durchsicht der Oberfläche, 27.12.2026). Jeder Lauf schreibt sie nach `kennzahlen.json`;
Läufe von vorher haben die Datei nicht, ihre Werte kommen aus der Tabelle in `bericht.html`.
Gerechnet wird hier nichts, und was fehlt, bleibt `None`.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from voxwerk.report.bericht import PRUEFUNGEN
from voxwerk.urteil import BEANSTANDET, NICHT_AUSFUEHRBAR, STATUS_JSON

KENNZAHLEN_JSON = "kennzahlen.json"


@dataclass(frozen=True)
class Kennzahlen:
    """Was man über ein Ergebnis zuerst wissen will; `None` heißt nicht bekannt."""

    masse_vorher_g: float | None = None
    masse_nachher_g: float | None = None
    auslastung: float | None = None
    auslastung_am_netz: bool = True
    verformung_mm: float | None = None
    """Die größte Verformung über alle Lastfälle."""
    startinseln: int | None = None

    @property
    def leichter_prozent(self) -> float | None:
        """Wie viel leichter das Ergebnis als der volle Entwurfsraum ist."""
        if not self.masse_vorher_g or self.masse_nachher_g is None:
            return None
        return 100.0 * (1.0 - self.masse_nachher_g / self.masse_vorher_g)


def schreibe_kennzahlen(ordner: Path | str, k: Kennzahlen) -> Path:
    """Legt `kennzahlen.json` in den Laufordner."""
    ziel = Path(ordner) / KENNZAHLEN_JSON
    ziel.write_text(json.dumps(asdict(k), indent=2) + "\n", encoding="utf-8")
    return ziel


def lies_kennzahlen(ordner: Path | str) -> Kennzahlen:
    """Die Kennzahlen eines Laufs, bei älteren Läufen aus dem Bericht."""
    daten = _lies_json(Path(ordner) / KENNZAHLEN_JSON)
    if not daten:
        return _aus_bericht(Path(ordner) / "bericht.html")

    def wert(name: str) -> float | None:
        roh = daten.get(name)
        return float(roh) if isinstance(roh, int | float) and not isinstance(roh, bool) else None

    inseln = wert("startinseln")
    return Kennzahlen(
        masse_vorher_g=wert("masse_vorher_g"),
        masse_nachher_g=wert("masse_nachher_g"),
        auslastung=wert("auslastung"),
        auslastung_am_netz=daten.get("auslastung_am_netz") is not False,
        verformung_mm=wert("verformung_mm"),
        startinseln=None if inseln is None else int(inseln),
    )


def lies_gruende(ordner: Path | str) -> tuple[tuple[str, str], ...]:
    """Name und Grund jeder Prüfung, die nicht bestanden oder nicht ausführbar ist."""
    schritte = _lies_json(Path(ordner) / STATUS_JSON).get("schritte")
    if not isinstance(schritte, dict):
        return ()
    return tuple(
        (PRUEFUNGEN.get(name, name), str(s.get("grund") or ""))
        for name, s in schritte.items()
        if isinstance(s, dict) and s.get("zustand") in (BEANSTANDET, NICHT_AUSFUEHRBAR)
    )


def _lies_json(datei: Path) -> dict:
    try:
        roh = json.loads(datei.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return roh if isinstance(roh, dict) else {}


# --- Ältere Läufe ------------------------------------------------------------------------------

_ZEILE = re.compile(r"<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>", re.S)
_ZAHL = re.compile(r"\d+(?:[.,]\d+)?")


def _aus_bericht(datei: Path) -> Kennzahlen:
    """Die Werte aus den Tabellen des vollen Berichts (deutsch oder englisch geschrieben)."""
    try:
        seite = datei.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return Kennzahlen()
    abschnitte: dict[str, list[tuple[str, list[float]]]] = {}
    for stueck in seite.split("<h2>")[1:]:
        titel, _, rest = stueck.partition("</h2>")
        abschnitte[html.unescape(titel)] = [
            (html.unescape(name), [float(z.replace(",", ".")) for z in _ZAHL.findall(wert)])
            for name, wert in _ZEILE.findall(rest)
        ]

    def zeilen(titel: tuple[str, str], *namen: str) -> list[list[float]]:
        gefunden = abschnitte.get(titel[0]) or abschnitte.get(titel[1]) or []
        return [zahlen for name, zahlen in gefunden if zahlen and name.startswith(namen)]

    masse = zeilen(("Vorher und nachher", "Before and after"), "Masse", "Mass")
    netz = zeilen(("Nachweis am fertigen Netz", "Verification on the finished mesh"), "Auslastung")
    voxel = zeilen(("Festigkeit", "Strength"), "Auslastung")
    verformung = zeilen(
        ("Verformung und Lagerkräfte", "Deformation and fixture forces"),
        "Größte Verformung",
        "Largest deformation",
    )
    vorher, nachher = masse[0][:2] if masse and len(masse[0]) >= 2 else (None, None)
    am_netz = bool(netz) and len(netz[0]) >= 2
    return Kennzahlen(
        masse_vorher_g=vorher,
        masse_nachher_g=nachher,
        auslastung=netz[0][1] if am_netz else (voxel[0][0] if voxel else None),
        auslastung_am_netz=am_netz or not voxel,
        verformung_mm=max((z[0] for z in verformung), default=None),
    )
