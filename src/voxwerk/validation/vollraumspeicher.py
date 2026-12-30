# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zwischenspeicher für den vollen Entwurfsraum am Voxelmodell (29.11.2026).

**Warum.** Nach jedem Lauf rechnet `rechne_projekt` den voll gefüllten Entwurfsraum als Bezug
„vorher“: die Nachgiebigkeit (eine FE-Lösung) und Festigkeit samt Spannungsbild (drei Lösungen,
eine je Materialwert). Gemessen am Fontblock (0,65 mm, 3 Millionen Freiheitsgrade): 34 s und
49 s von 544 s nach der Optimierung. Beides hängt **nicht** vom Ergebnis ab -- nicht vom Ziel,
nicht von Filtern oder Iterationen --, nur von Gitter, Zonen, Lagern, Lasten und Werkstoff. Wer
dasselbe Teil noch einmal rechnet, bekommt die Werte aus diesem Speicher.

**Der Schlüssel entsteht aus den Zahlen, die in die Rechnung gehen**, nicht aus der
Konfiguration: Gitter (Maße, Kante, Ursprung), alle drei Zonenmasken, gesperrte und gefederte
Freiheitsgrade samt Federsteifigkeit, je Lastfall Nummer, Gewicht, Kraftvektor, Einleitung und
Volumenlast, der ganze Werkstoff (Steifigkeit, Festigkeit, Streuung, Dichte) und `VERSION`.
Was davon nicht abhängt (Ziel, Druckvorgaben, Glättung), geht nicht ein.

**Nur ein Beschleuniger**, wie `netzspeicher`: Lesefehler und beschädigte Dateien heißen
„nicht da“, ein nicht beschreibbarer Ordner verhindert keinen Lauf. Es bleiben die
`MAX_EINTRAEGE` jüngsten Einträge. Mit iterativem Löser stimmen die Werte nur auf die
Lösertoleranz; aus dem Speicher sind sie bei gleicher Aufgabe dafür von Lauf zu Lauf gleich.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Any

import numpy as np

from voxwerk.validation.netzspeicher import SPEICHER_UMGEBUNG
from voxwerk.validation.netzspeicher import speicherordner as _netzspeicherordner

VERSION = 2  # 2: Festigkeitsprüfung mit PRUEFTOLERANZ (29.11.2026)
"""Erhöhen, wenn sich ändert, wie der volle Entwurfsraum gerechnet wird (Festigkeitsprüfung,
Löser, Spannungsbild); alte Einträge gelten dann als nicht da."""

_KONTAKT = "kontakt_"
"""Vorsilbe der Kontaktmengen in der Datei, dahinter die Lastfallnummer."""

MAX_EINTRAEGE = 8
"""So viele Einträge bleiben liegen (je rund 4 bis 10 MB). Der älteste geht zuerst."""


def speicherordner() -> Path:
    """Neben dem Netzspeicher: `...\\zwischenspeicher\\vollraum`.

    Ist `SPEICHER_UMGEBUNG` gesetzt (Tests: ein Ordner je Test), liegt er **darin**, nicht
    daneben -- sonst teilten sich alle Tests einer Sitzung einen Ordner.
    """
    if os.environ.get(SPEICHER_UMGEBUNG):
        return _netzspeicherordner() / "vollraum"
    return _netzspeicherordner().parent / "vollraum"


def _feld(h: Any, name: str, wert: Any) -> None:
    h.update(name.encode("utf-8"))
    if wert is None:
        h.update(b"<none>")
        return
    if hasattr(wert, "tocsr"):  # duennbesetzte Matrix (Volumenlast)
        m = wert.tocsr()
        _feld(h, name + ".form", np.asarray(m.shape))
        _feld(h, name + ".daten", m.data)
        _feld(h, name + ".spalten", m.indices)
        _feld(h, name + ".zeilen", m.indptr)
        return
    if is_dataclass(wert) and not isinstance(wert, type):
        for f in fields(wert):
            _feld(h, f"{name}.{f.name}", getattr(wert, f.name))
        return
    if isinstance(wert, np.ndarray | list | tuple) and not isinstance(wert, str):
        a = np.ascontiguousarray(np.asarray(wert))
        if a.dtype == object:
            for i, teil in enumerate(a.ravel()):
                _feld(h, f"{name}[{i}]", teil)
            return
        h.update(str(a.dtype).encode() + str(a.shape).encode())
        h.update(a.tobytes())
        return
    h.update(repr(wert).encode("utf-8"))


def schluessel_vollraum(aufgabe: Any) -> str:
    """Der SHA-256-Schlüssel (64 Hexzeichen) des vollen Entwurfsraums dieser Aufgabe."""
    h = hashlib.sha256()
    _feld(h, "version", VERSION)
    g = aufgabe.gitter
    _feld(h, "gitter", (g.nelx, g.nely, g.nelz, float(g.h_mm), *map(float, g.ursprung_mm)))
    _feld(h, "aktiv", np.asarray(aufgabe.zonen.aktiv, dtype=bool))
    _feld(h, "fest", np.asarray(aufgabe.zonen.fest, dtype=bool))
    _feld(h, "leer", np.asarray(aufgabe.zonen.leer, dtype=bool))
    _feld(h, "gesperrt", np.asarray(aufgabe.gesperrte_dofs, dtype=np.int64))
    _feld(h, "feder_dofs", np.asarray(aufgabe.feder_dofs, dtype=np.int64))
    _feld(h, "feder_N_mm", np.asarray(aufgabe.feder_N_mm, dtype=np.float64))
    if np.asarray(getattr(aufgabe, "schraeg_knoten", ())).size:
        # Nur mit Bolzenlager: Die Schlüssel aller anderen Aufgaben bleiben, wie sie waren.
        _feld(h, "schraeg_knoten", np.asarray(aufgabe.schraeg_knoten, dtype=np.int64))
        _feld(h, "schraeg_projektoren", np.asarray(aufgabe.schraeg_projektoren, dtype=np.float64))
        # Wo der Bolzen nur auf Druck hält: gleiche Projektoren, aber ein anderes Ergebnis.
        _feld(h, "schraeg_radial", np.asarray(aufgabe.schraeg_radial, dtype=np.float64))
    _feld(h, "werkstoff", aufgabe.material)
    for i, fall in enumerate(aufgabe.lastfaelle):
        _feld(h, f"fall{i}.nummer", int(fall.nummer))
        _feld(h, f"fall{i}.gewicht", float(fall.gewicht))
        _feld(h, f"fall{i}.kraft", np.asarray(fall.kraft_N, dtype=np.float64))
        _feld(h, f"fall{i}.einleitung", fall.einleitung_N)
        _feld(h, f"fall{i}.volumenlast", fall.volumenlast)
    return h.hexdigest()


def lade_vollraum(schluessel: str) -> dict[str, Any]:
    """Was zu diesem Schlüssel abgelegt ist; ein leeres Wörterbuch, wenn nichts (Fehler = nichts).

    Mögliche Einträge: ``nachgiebigkeit`` (float), ``auslastung`` (float),
    ``auslastung_netz`` (float, am Tetraedernetz mit der Kante des Nachweises), ``von_mises``
    (Form (nel,), MPa) und mit Bolzenkontakt ``kontaktmengen`` (je Lastfallnummer die
    stillstehende Kontaktmenge, bool; der Anfang für das Original am Netz).
    """
    datei = speicherordner() / f"{schluessel}.npz"
    try:
        if not datei.is_file():
            return {}
        aus: dict[str, Any] = {}
        with np.load(datei) as d:
            for name in ("nachgiebigkeit", "auslastung", "auslastung_netz"):
                if name in d.files:
                    wert = float(d[name])
                    if np.isfinite(wert):
                        aus[name] = wert
            if "von_mises" in d.files:
                aus["von_mises"] = np.asarray(d["von_mises"], dtype=np.float64)
            mengen = {
                int(name.removeprefix(_KONTAKT)): np.asarray(d[name], dtype=bool)
                for name in d.files
                if name.startswith(_KONTAKT)
            }
            if mengen:
                aus["kontaktmengen"] = mengen
        return aus
    except (OSError, ValueError, KeyError, EOFError, RuntimeError):
        return {}


def speichere_vollraum(schluessel: str, **werte: Any) -> None:
    """Ergänzt den Eintrag um `werte` und räumt auf. Ein Schreibfehler ist kein Fehler des Laufs.

    ``kontaktmengen`` ist ein Wörterbuch Lastfallnummer -> Menge (wie `lade_vollraum` es gibt).
    """
    ordner = speicherordner()
    try:
        ordner.mkdir(parents=True, exist_ok=True)
        alt = lade_vollraum(schluessel)
        neu = {**alt, **{k: v for k, v in werte.items() if v is not None}}
        mengen = neu.pop("kontaktmengen", None) or {}
        neu.update({f"{_KONTAKT}{int(n)}": np.asarray(m, dtype=bool) for n, m in mengen.items()})
        ziel = ordner / f"{schluessel}.npz"
        hilfe = ordner / f"{schluessel}.tmp.npz"
        np.savez_compressed(hilfe, **{k: np.asarray(v) for k, v in neu.items()})
        os.replace(hilfe, ziel)
        eintraege = sorted(
            (p for p in ordner.glob("*.npz") if not p.name.endswith(".tmp.npz")),
            key=lambda p: p.stat().st_mtime,
        )
        for weg in eintraege[:-MAX_EINTRAEGE] if len(eintraege) > MAX_EINTRAEGE else []:
            try:
                weg.unlink()
            except OSError:
                pass
    except OSError:
        return
