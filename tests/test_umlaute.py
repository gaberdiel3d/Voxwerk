# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Nutzertext steht in richtigem Deutsch.

Das Programm schrieb lange "Groesse", "Pruefung" und "Loeser" -- eine
Ersatzschreibung aus der Zeit, als nicht sicher war, ob Umlaute den Weg
durch Konsole und Dateien heil ueberstehen. Sie tun es; die Ausgabe wird in
`cli.haupt` auf UTF-8 festgelegt.

Dieser Test haelt den Zustand fest. Ohne ihn schreibt die naechste Meldung
wieder "Pruefe" neben ein "Prüfe" von gestern, und niemand merkt es, bis es
jemand liest.

**Was absichtlich stehen bleibt**, und warum das kein Versehen ist:

* **Namen im Code** -- `pruefe_festigkeit`, `Bettflaeche`, `Loeser`. Sie
  sieht kein Nutzer, und sie umzubenennen faende 135 Dateien an, ohne dass
  sich fuer ihn etwas aendert.
* **Felder und Werte der Konfigurationsdatei** -- `geschuetzt`, `kraefte`,
  `bruecken_laenge_mm`, `gleichmaessig`. Ein Umlaut darin wuerde jede
  bestehende Datei ungueltig machen. Genau das ist beim Umstellen einmal
  passiert: "Unbekannte Felder: geschuetzt".
* **Kommentare und Docstrings** -- sie liest, wer den Code oeffnet.

Geprueft wird deshalb nur, was ein Nutzer wirklich zu sehen bekommt.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "scripts"))

from umlaute import AUSGEBENDE, FEHLER, NAMEN, TABU, UMLAUTE  # noqa: E402

WORT = re.compile(r"[A-Za-zÀ-ÿ_]+")


def _ist_ausgabe(knoten: ast.Call) -> bool:
    f = knoten.func
    name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
    return name in AUSGEBENDE or name in FEHLER


def nutzertexte() -> list[tuple[Path, int, str]]:
    """Alle Zeichenketten, die ein Nutzer zu sehen bekommt."""
    gefunden: list[tuple[Path, int, str]] = []
    for pfad in sorted((WURZEL / "src").rglob("*.py")):
        baum = ast.parse(pfad.read_text(encoding="utf-8"))
        docstrings = {
            id(k.body[0].value)
            for k in ast.walk(baum)
            if isinstance(k, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
            and getattr(k, "body", None)
            and isinstance(k.body[0], ast.Expr)
            and isinstance(k.body[0].value, ast.Constant)
            and isinstance(k.body[0].value.value, str)
        }
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Call) and _ist_ausgabe(knoten):
                for teil in ast.walk(knoten):
                    if isinstance(teil, ast.Constant) and isinstance(teil.value, str):
                        gefunden.append((pfad, teil.lineno, teil.value))
            elif (
                isinstance(knoten, ast.Constant)
                and isinstance(knoten.value, str)
                and " " in knoten.value
                and id(knoten) not in docstrings
            ):
                gefunden.append((pfad, knoten.lineno, knoten.value))
    return gefunden


class TestKeineErsatzschreibungImNutzertext:
    def test_es_gibt_ueberhaupt_nutzertext_zu_pruefen(self):
        """Sonst prüfte dieser Test nichts und fiele nie auf."""
        assert len(nutzertexte()) > 500

    def test_kein_wort_traegt_eine_ersatzschreibung(self):
        """Der eigentliche Test.

        Gemeldet wird mit Datei und Zeile -- ein "irgendwo steht noch ae"
        hilft niemandem.
        """
        # **Geprüft wird gegen die Liste, nicht gegen ein Buchstabenpaar.**
        # Ein erster Entwurf suchte nach "ae", "oe", "ue" und "ss" -- und
        # meldete "müssen", "lässt" und "Durchmessers", die ihr Doppel-s zu
        # Recht tragen. Ein Wort gehört hierher, wenn es in `UMLAUTE` steht:
        # dann ist entschieden, dass es umlautet gehört.
        erlaubt = TABU | NAMEN
        verstoesse: list[str] = []
        for pfad, zeile, text in nutzertexte():
            for wort in WORT.findall(text):
                if wort in UMLAUTE and wort not in erlaubt:
                    verstoesse.append(f"{pfad.relative_to(WURZEL)}:{zeile}  {wort!r}")
        assert not verstoesse, (
            "Diese Wörter im Nutzertext stehen noch in Ersatzschreibung. Entweder "
            "gehören sie in die Liste `UMLAUTE` in scripts/umlaute.py, oder -- wenn "
            "sie bleiben sollen -- in `BLEIBEN`:\n  " + "\n  ".join(verstoesse[:25])
        )


class TestDieDateiformateBleibenUnberuehrt:
    """Ein Umlaut in einem Feldnamen macht jede bestehende Datei ungültig."""

    @pytest.mark.parametrize(
        "feld",
        ["geschuetzt", "kraefte", "lager", "druck", "bauraum", "ziel", "experte"],
    )
    def test_die_felder_der_konfiguration_heissen_noch_so(self, feld: str):
        from voxwerk.config.lesen import FELDER_OBEN

        assert feld in FELDER_OBEN

    @pytest.mark.parametrize("wert", ["gleichmaessig", "bolzenpressung"])
    def test_die_verteilungen_heissen_noch_so(self, wert: str):
        from voxwerk.config.lesen import VERTEILUNGEN

        assert wert in VERTEILUNGEN

    def test_das_beispielprojekt_laesst_sich_weiter_lesen(self):
        """Die Probe, die wirklich zählt: eine bestehende Datei von der Platte."""
        from voxwerk.config import lies_konfiguration

        k = lies_konfiguration(WURZEL / "examples" / "test1_kragarm.yaml")
        assert k.geschuetzt
        assert k.kraefte


class TestDieAusgabeVertraegtUmlaute:
    def test_die_kommandozeile_stellt_auf_utf8(self):
        """Ohne das steht in einer umgeleiteten Ausgabe "Gr??e" statt "Größe"."""
        import io

        from voxwerk.cli import _ausgabe_auf_utf8

        echt = sys.stdout
        sys.stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        try:
            _ausgabe_auf_utf8()
            assert sys.stdout.encoding.lower().replace("-", "") == "utf8"
        finally:
            sys.stdout = echt
