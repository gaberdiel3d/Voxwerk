# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schreibt `THIRD-PARTY-LICENSES.txt`: die Lizenztexte der Laufzeitpakete des Programms.

Aufruf (in der Umgebung, in der das Programm läuft):

    python scripts/drittanbieter_lizenzen.py

Ausgangspunkt sind die Pakete, die das Programm direkt braucht (`WURZELN`). Dazu kommen ihre
Abhängigkeiten (ohne Extras). Je Paket stehen Version, die Lizenzangabe aus den Paketmetadaten
und der Wortlaut aller Lizenz-, Copyright- und NOTICE-Dateien, die das installierte Paket mitbringt.
Das ersetzt keine Rechtsprüfung; maßgeblich bleibt `docs/stueckliste.md`.
"""

from __future__ import annotations

import re
import sys
from importlib import metadata
from pathlib import Path

WURZELN = (
    "numpy",
    "scipy",
    "pyyaml",
    "pymoto",
    "matplotlib",
    "scikit-image",
    "trimesh",
    "shapely",
    "manifold3d",
    "cadquery-ocp-novtk",
    "pytetwild",
    "pyvista",
    "scikit-fem",
    "rtree",
    "embreex",
    "pyamg",
    "PySide6_Essentials",
    "pyvistaqt",
    "numba",
)
"""Die Pakete, die das Programm direkt importiert oder ausliefert (siehe `docs/stueckliste.md`)."""

LIZENZDATEI = re.compile(r"(^|/)(licen[sc]e|copying|notice|copyright|authors)[^/]*$", re.IGNORECASE)
"""Welche Dateien eines Pakets als Lizenztext gelten."""

NICHT_AUSGELIEFERT = frozenset({"pyobjc-framework-cocoa"})
"""Nur macOS; für Windows ohne Belang."""


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _abhaengigkeiten(name: str) -> list[str]:
    try:
        anforderungen = metadata.distribution(name).requires or []
    except metadata.PackageNotFoundError:
        return []
    return [
        re.split(r"[ ;<>=!~(\[]", a, maxsplit=1)[0] for a in anforderungen if "extra ==" not in a
    ]


def huelle() -> dict[str, metadata.Distribution]:
    """Die Wurzelpakete und alles, was sie ohne Extras mitbringen."""
    gefunden: dict[str, metadata.Distribution] = {}
    offen = list(WURZELN)
    while offen:
        name = offen.pop()
        schluessel = _norm(name)
        if schluessel in gefunden or schluessel in NICHT_AUSGELIEFERT:
            continue
        try:
            gefunden[schluessel] = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        offen.extend(_abhaengigkeiten(name))
    return gefunden


def _lizenzangabe(d: metadata.Distribution) -> str:
    m = d.metadata
    ausdruck = (m.get("License-Expression") or "").strip()
    if ausdruck:
        return ausdruck
    freitext = (m.get("License") or "").strip()
    if freitext and "\n" not in freitext and len(freitext) < 80:
        return freitext
    klassen = [
        c.split("::")[-1].strip()
        for c in m.get_all("Classifier") or []
        if c.startswith("License ::")
    ]
    return "; ".join(klassen) or "(Wortlaut siehe unten)"


def _lizenztexte(d: metadata.Distribution) -> list[tuple[str, str]]:
    texte: list[tuple[str, str]] = []
    for datei in d.files or []:
        if not LIZENZDATEI.search(datei.as_posix()):
            continue
        try:
            inhalt = datei.read_binary().decode("utf-8", errors="replace").strip()
        except OSError:
            continue
        if inhalt:
            texte.append((datei.as_posix(), inhalt))
    return texte


def _allgemeine_texte(ordner: Path) -> list[str]:
    """Lizenztexte, die die Pakete nicht mitbringen (LGPL für Qt, OpenCASCADE, mpir, GEOS).

    Sie liegen im Ordner `LICENSES/` des Projekts, im Wortlaut von gnu.org, und gehören bei
    jeder Weitergabe dazu (docs/stueckliste.md).
    """
    zeilen: list[str] = []
    for datei in sorted(ordner.glob("*.txt")):
        zeilen += [
            "",
            "=" * 100,
            f"Allgemeiner Lizenztext: {datei.stem} (LICENSES/{datei.name})",
            "-" * 100,
            datei.read_text(encoding="utf-8").strip(),
        ]
    return zeilen


def schreibe(ziel: Path) -> int:
    pakete = huelle()
    zeilen = [
        "THIRD-PARTY LICENSES / Lizenzen der Drittanbieter-Pakete",
        "",
        "Voxwerk selbst steht unter der Apache License 2.0 (LICENSE). Die folgenden Pakete",
        "gehören zum Programm oder werden von ihm geladen; jedes steht unter seiner eigenen",
        "Lizenz. Erzeugt mit scripts/drittanbieter_lizenzen.py aus den Paketmetadaten der",
        "installierten Pakete. Kein Ersatz für eine Rechtsprüfung; die Einordnung steht in",
        "docs/stueckliste.md.",
        "",
        f"{len(pakete)} Pakete:",
    ]
    for schluessel in sorted(pakete):
        d = pakete[schluessel]
        zeilen.append(f"  - {d.metadata['Name']} {d.version}: {_lizenzangabe(d)}")
    for schluessel in sorted(pakete):
        d = pakete[schluessel]
        zeilen += [
            "",
            "=" * 100,
            f"{d.metadata['Name']} {d.version}",
            f"Lizenz laut Metadaten: {_lizenzangabe(d)}",
        ]
        texte = _lizenztexte(d)
        if not texte:
            zeilen.append("(Das Paket bringt keine Lizenzdatei mit; siehe docs/stueckliste.md.)")
        for name, inhalt in texte:
            zeilen += ["", "-" * 100, name, "-" * 100, inhalt]
    zeilen += _allgemeine_texte(ziel.parent / "LICENSES")
    ziel.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return len(pakete)


if __name__ == "__main__":
    ausgabe = Path(__file__).resolve().parents[1] / "THIRD-PARTY-LICENSES.txt"
    anzahl = schreibe(ausgabe)
    print(f"{anzahl} Pakete nach {ausgabe} geschrieben ({ausgabe.stat().st_size / 1e6:.2f} MB).")
    sys.exit(0)
