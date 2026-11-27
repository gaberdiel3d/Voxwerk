# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Jeder feste deutsche Text der Oberfläche hat einen englischen Eintrag (27.11.2026).

Anlass (Nutzer): Auf Englisch umgeschaltet waren im Hauptfenster 33 von 111 sichtbaren Texten noch
deutsch -- Werkzeugleiste, Reiter, Tooltips --, dazu fast alle Dialoge. Der Katalog
(`ui/sprache.KATALOG`) übersetzt nur, was wörtlich darin steht; ein neuer Text ohne Eintrag bleibt
still deutsch. Dieser Test findet solche Texte im Quelltext der Oberfläche, bevor jemand sie sieht.

Gesucht wird mit `ast` nach Zeichenketten, die keine Docstrings und keine Teile von f-Strings sind,
und die entweder deutsch aussehen (Umlaut oder ein häufiges deutsches Wort) oder als Beschriftung an
ein Bedienteil gehen (`QLabel("Neu")`, `setToolTip(...)`, `Befehl(...)`, `uebersetze(...)`).
Texte, die mit Absicht deutsch bleiben, stehen mit Grund in `AUSNAHMEN`.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from voxwerk.ui.sprache import KATALOG

WURZEL = Path(__file__).resolve().parents[1] / "src" / "voxwerk" / "ui"

DEUTSCH = re.compile(
    r"[äöüÄÖÜß]|\b(der|die|das|und|mit|nicht|ist|ein|eine|für|wird|oder|zu|von|den|dem|im|auf|"
    r"sich|als|wie|noch|nur|kein|keine)\b"
)

BESCHRIFTUNG = {
    "QLabel",
    "QPushButton",
    "QCheckBox",
    "QRadioButton",
    "QGroupBox",
    "QAction",
    "QToolButton",
    "setText",
    "setToolTip",
    "setTitle",
    "setWindowTitle",
    "setPlaceholderText",
    "addTab",
    "addRow",
    "addMenu",
    "uebersetze",
    "vorlage",
    "uebersetzter_eintrag",
    "eintrag",
    "Befehl",
    "Gruppe",
    "showMessage",
}
"""Aufrufe, deren Textargumente sichtbar werden: Hier zählt auch ein kurzes Wort wie „Neu“."""

STELLEN: dict[str, set[int]] = {"Befehl": {1, 2}, "Gruppe": {0}}
"""Bei diesen Aufrufen sind nur bestimmte Stellen sichtbar (Beschriftung, Hinweis, Gruppenname)."""

KENNUNG = re.compile(r"[_a-z0-9.#\-]+")
"""Schlüssel, Methodennamen, Farben, Modi: kein Text für den Leser."""

AUSNAHMEN: dict[str, str] = {
    "Discord": "Eigenname",
    "Voxwerk": "Eigenname",
    "PySide6": "Eigenname",
}
"""Texte, die in jeder Sprache gleich bleiben, mit Grund."""


def _docstrings(baum: ast.AST) -> set[int]:
    ids: set[int] = set()
    for knoten in ast.walk(baum):
        rumpf = getattr(knoten, "body", None)
        if not isinstance(rumpf, list):
            continue
        if rumpf and isinstance(rumpf[0], ast.Expr) and isinstance(rumpf[0].value, ast.Constant):
            ids.add(id(rumpf[0].value))
        for a, b in zip(rumpf, rumpf[1:], strict=False):
            if (
                isinstance(a, ast.Assign | ast.AnnAssign)
                and isinstance(b, ast.Expr)
                and isinstance(b.value, ast.Constant)
            ):
                ids.add(id(b.value))
    return ids


def _aufrufname(knoten: ast.Call) -> str:
    f = knoten.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return ""


def sichtbare_texte(datei: Path) -> list[str]:
    """Die festen Texte einer Datei, die auf dem Bildschirm landen können."""
    baum = ast.parse(datei.read_text(encoding="utf-8"))
    doc = _docstrings(baum)
    in_fstring = {id(v) for k in ast.walk(baum) if isinstance(k, ast.JoinedStr) for v in k.values}
    beschriftet: set[int] = set()
    for k in ast.walk(baum):
        if isinstance(k, ast.Call) and _aufrufname(k) in BESCHRIFTUNG:
            args = list(k.args)
            name = _aufrufname(k)
            if name in STELLEN:  # nur die sichtbaren Felder, nicht Kennung, Symbol, Methode
                args = [a for i, a in enumerate(args) if i in STELLEN[name]]
            for arg in [*args, *(kw.value for kw in k.keywords)]:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    beschriftet.add(id(arg))
    texte = []
    for k in ast.walk(baum):
        if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
            continue
        if id(k) in doc or id(k) in in_fstring:
            continue
        t = k.value
        if not t.strip() or not any(c.isalpha() for c in t) or KENNUNG.fullmatch(t):
            continue
        # Reiter- und Gruppennamen der Leiste (anderswo sind Großbuchstaben Konstantennamen)
        reiter = datei.name == "leiste.py" and bool(re.fullmatch(r"[A-ZÄÖÜ]{3,}", t))
        if id(k) in beschriftet or reiter or (DEUTSCH.search(t) and " " in t.strip()):
            texte.append(t)
    return texte


def _dateien() -> list[Path]:
    return sorted(p for p in WURZEL.rglob("*.py") if not p.name.startswith("sprache"))


def fehlende() -> dict[str, list[str]]:
    aus: dict[str, list[str]] = {}
    for datei in _dateien():
        offen = [t for t in sichtbare_texte(datei) if t not in KATALOG and t not in AUSNAHMEN]
        if offen:
            aus[datei.relative_to(WURZEL).as_posix()] = sorted(set(offen))
    return aus


def test_jeder_feste_text_der_oberflaeche_hat_einen_englischen_eintrag() -> None:
    offen = fehlende()
    anzahl = sum(len(v) for v in offen.values())
    zeilen = [f"{datei}: {t!r}" for datei, liste in offen.items() for t in liste[:5]]
    assert anzahl == 0, f"{anzahl} Texte ohne englischen Eintrag, zum Beispiel:\n" + "\n".join(
        zeilen[:40]
    )


def test_die_englischen_eintraege_sind_nicht_leer_und_nicht_deutsch() -> None:
    schlecht = [
        k for k, v in KATALOG.items() if not v.strip() or (re.search(r"[äöüÄÖÜß]", v) and v == k)
    ]
    assert not schlecht, schlecht[:10]


def test_vorlagen_haben_in_beiden_sprachen_dieselben_luecken() -> None:
    """`vorlage` setzt nach dem Übersetzen ein; eine fehlende Lücke ergäbe einen KeyError."""
    luecke = re.compile(r"{(\w+)}")
    falsch = [k for k, v in KATALOG.items() if set(luecke.findall(k)) != set(luecke.findall(v))]
    assert not falsch, falsch[:10]


QUELLE = WURZEL.parent
"""`src/voxwerk`: Vorlagen gibt es überall, wo ein Satz mit Werten entsteht."""

FERTIGE_PAKETE: tuple[str, ...] = ("ui", "geometry_in", "config", "core", "manufacturing", "optimize", "projekt.py", "report", "strength", "postprocess", "validation", "fem")
"""Teile des Programms, deren Sätze mit Werten schon übersetzt sind (wächst Paket für Paket)."""


def vorlage_aus(knoten: ast.JoinedStr) -> str:
    """Der f-String als Vorlage: jeder eingesetzte Wert wird eine nummerierte Lücke."""
    teile, nummer = [], 0
    for wert in knoten.values:
        if isinstance(wert, ast.Constant):
            teile.append(str(wert.value))
        else:
            teile.append("{" + str(nummer) + "}")
            nummer += 1
    return "".join(teile)


def deutsche_vorlagen(datei: Path) -> list[str]:
    """Die Vorlagen der f-Strings einer Datei, die deutsch aussehen."""
    baum = ast.parse(datei.read_text(encoding="utf-8"))
    aus = []
    for k in ast.walk(baum):
        if isinstance(k, ast.JoinedStr):
            v = vorlage_aus(k)
            fest = _LUECKE_ALLE.sub("", v)
            if DEUTSCH.search(fest) and sum(c.isalpha() for c in fest) >= 4:
                aus.append(v)
    return aus


_LUECKE_ALLE = re.compile(r"{\d+}")


def fehlende_vorlagen(pakete: tuple[str, ...] = FERTIGE_PAKETE) -> dict[str, list[str]]:
    from voxwerk.ui.sprache import VORLAGEN

    aus: dict[str, list[str]] = {}
    for datei in sorted(QUELLE.rglob("*.py")):
        rel = datei.relative_to(QUELLE)
        if rel.parts[0] not in pakete or datei.name.startswith("sprache"):
            continue
        offen = sorted({v for v in deutsche_vorlagen(datei) if v not in VORLAGEN})
        if offen:
            aus[rel.as_posix()] = offen
    return aus


def test_jeder_satz_mit_werten_hat_eine_englische_vorlage() -> None:
    offen = fehlende_vorlagen()
    anzahl = sum(len(v) for v in offen.values())
    zeilen = [f"{datei}: {t!r}" for datei, liste in offen.items() for t in liste[:5]]
    kopf = f"{anzahl} Vorlagen ohne englische Fassung, zum Beispiel:\n"
    assert anzahl == 0, kopf + "\n".join(zeilen[:40])


def feste_meldungen(datei: Path) -> list[str]:
    """Feste deutsche Sätze außerhalb der Oberfläche: Meldungen, Warnungen, Berichtszeilen."""
    baum = ast.parse(datei.read_text(encoding="utf-8"))
    doc = _docstrings(baum)
    in_fstring = {id(v) for k in ast.walk(baum) if isinstance(k, ast.JoinedStr) for v in k.values}
    aus = []
    for k in ast.walk(baum):
        if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
            continue
        if id(k) in doc or id(k) in in_fstring:
            continue
        t = k.value
        if "\n    " in t:  # eingerückter Mehrzeiler: ein Docstring an ungewohnter Stelle
            continue
        if DEUTSCH.search(t) and " " in t.strip():
            aus.append(t)
    return aus


def test_jede_feste_meldung_der_fertigen_pakete_hat_einen_eintrag() -> None:
    offen: dict[str, list[str]] = {}
    for datei in sorted(QUELLE.rglob("*.py")):
        rel = datei.relative_to(QUELLE)
        if rel.parts[0] == "ui" or rel.parts[0] not in FERTIGE_PAKETE:
            continue
        fehlt = sorted({t for t in feste_meldungen(datei) if t not in KATALOG})
        if fehlt:
            offen[rel.as_posix()] = fehlt
    anzahl = sum(len(v) for v in offen.values())
    zeilen = [f"{datei}: {t!r}" for datei, liste in offen.items() for t in liste[:5]]
    assert anzahl == 0, f"{anzahl} feste Meldungen ohne Eintrag:\n" + "\n".join(zeilen[:40])
