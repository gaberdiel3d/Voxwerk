# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests des Gmsh-Adapters, soweit sie ohne Gmsh laufen.

Seit dem 01.11.2026 liegt der Adapter nicht mehr im Paket, sondern als
Vergleichswerkzeug unter `spikes/gmsh_adapter.py` (Gmsh steht unter GPL-2+
und ist aus dem Produkt entfernt; die Spikes vergleichen weiter dagegen,
installiert über das Extra `vergleich`). tests/conftest.py legt spikes/ auf
den Suchpfad.

**Was hier bleibt:** nur, was ohne Gmsh läuft -- das Abstreifen der
Farbcodes, die Meldung bei fehlendem Gmsh und die Regel "kein `import gmsh`"
am Syntaxbaum. **Was entfallen ist:** die Tests, die Gmsh als Programm
aufrufen (STEP-Kenndaten, Oberflächen- und Tetraedervernetzung, adaptives
Feld). Sie prüften Produktcode, den es nicht mehr gibt; als Spike-Werkzeug
wird der Adapter an seinen Messungen geprüft, nicht in der Testsuite. Die
Volumenformel-Tests stehen jetzt in tests/test_tetraeder_fe.py.
"""

from __future__ import annotations

import ast
from pathlib import Path

import gmsh_adapter as adapter
import pytest


class TestFarbcodes:
    """Gmsh färbt seine Meldungen ein. Wer das nicht abstreift, parst Müll."""

    def test_escape_folgen_werden_entfernt(self):
        roh = "\x1b[34mCAD_VOLUMEN 240\x1b[0m"
        assert adapter.ohne_farbcodes(roh) == "CAD_VOLUMEN 240"

    def test_gewoehnlicher_text_bleibt_unveraendert(self):
        assert adapter.ohne_farbcodes("Info : fertig") == "Info : fertig"

    def test_mehrere_zeilen(self):
        roh = "\x1b[1m\x1b[31mError\x1b[0m\n\x1b[34mWert 1.5\x1b[0m\n"
        assert adapter.ohne_farbcodes(roh) == "Error\nWert 1.5\n"


class TestOhneGmsh:
    """Was passiert, wenn Gmsh nicht da ist."""

    def test_finden_liefert_none_oder_eine_datei(self):
        pfad = adapter.finde_gmsh()
        assert pfad is None or pfad.is_file()

    def test_klare_meldung_statt_stillem_scheitern(self, tmp_path: Path, monkeypatch):
        monkeypatch.setattr(adapter, "finde_gmsh", lambda: None)
        monkeypatch.setattr(adapter, "gmsh_benutzbar", lambda: "Gmsh wurde nicht gefunden")
        with pytest.raises(adapter.GmshFehlt, match="Gmsh"):
            adapter.rufe_gmsh(["-version"], tmp_path)

    def test_der_adapter_bindet_gmsh_nicht_als_modul_ein(self):
        """Geprüft am Syntaxbaum, nicht am Text: Im Docstring steht "import gmsh"
        zu Recht, als Beschreibung dessen, was hier **nicht** getan wird."""
        baum = ast.parse(Path(adapter.__file__).read_text(encoding="utf-8"))
        eingebunden: set[str] = set()
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Import):
                eingebunden.update(a.name.split(".")[0] for a in knoten.names)
            elif isinstance(knoten, ast.ImportFrom) and knoten.module:
                eingebunden.add(knoten.module.split(".")[0])
        assert "gmsh" not in eingebunden
        assert "subprocess" in eingebunden
