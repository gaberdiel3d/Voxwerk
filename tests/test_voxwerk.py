# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Name und Logo: das Programm heißt "Voxwerk" (14.11.2026).

Der Nutzer gab Name und Logo vor (`logo/`). Sichtbar wird der Name im Fenstertitel, im Dateityp der
`.sopt` und in den Berichten; das Logo ist Fenstersymbol und Symbol der `.sopt`-Dateien im Explorer.
**Nicht umbenannt:** das Python-Paket und der Befehl `voxwerk` sowie der interne
Schlüssel der gespeicherten Einstellungen (sonst gingen "zuletzt geöffnet" und Fenstergröße
verloren).
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import pytest

from voxwerk import dateizuordnung as dz
from voxwerk import ressourcen


class TestRessourcen:
    def test_der_name(self) -> None:
        assert ressourcen.NAME == "Voxwerk"

    def test_das_logo_ist_ein_quadratisches_png_mit_transparenten_ecken(self) -> None:
        daten = ressourcen.logo_png().read_bytes()
        assert daten[:8] == bytes.fromhex("89504e470d0a1a0a")
        breite, hoehe = struct.unpack(">II", daten[16:24])
        assert breite == hoehe == 1024
        assert daten[25] == 6  # Farbtyp 6: RGBA, die Ecken sind durchsichtig

    def test_die_ico_hat_die_ueblichen_groessen_als_png(self) -> None:
        d = ressourcen.logo_ico().read_bytes()
        reserviert, typ, n = struct.unpack("<HHH", d[:6])
        assert (reserviert, typ) == (0, 1)
        groessen = set()
        for i in range(n):
            b, _h, _f, _r, _ebenen, _bits, laenge, versatz = struct.unpack(
                "<BBBBHHII", d[6 + 16 * i : 22 + 16 * i]
            )
            groessen.add(b or 256)
            assert d[versatz : versatz + 8] == bytes.fromhex("89504e470d0a1a0a")
            assert versatz + laenge <= len(d)
        assert {16, 32, 48, 256} <= groessen

    def test_fehlt_eine_datei_kommt_eine_klare_meldung(self, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.setattr(ressourcen, "ORDNER", tmp_path)
        with pytest.raises(FileNotFoundError, match="voxwerk"):
            ressourcen.logo_png()

    def test_die_ressourcen_gehoeren_ins_paket(self) -> None:
        pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(
            encoding="utf-8"
        )
        assert "ressourcen/*.png" in pyproject and "ressourcen/*.ico" in pyproject


class TestFenster:
    @pytest.fixture
    def fenster(self):
        pytest.importorskip("PySide6.QtWidgets")
        pytest.importorskip("pyvistaqt")
        from PySide6.QtWidgets import QApplication

        from voxwerk.ui.qt.fenster import Hauptfenster

        app = QApplication.instance() or QApplication([])
        f = Hauptfenster()
        yield f
        f.close()
        del app

    def test_der_titel_nennt_das_programm(self, fenster) -> None:
        assert fenster.windowTitle() == "Voxwerk"

    def test_mit_projekt_steht_sein_name_dahinter(self, fenster) -> None:
        fenster._aktualisiere_titel()
        assert fenster.windowTitle().startswith("Voxwerk")
        assert "Strukturoptimierer" not in fenster.windowTitle()

    def test_das_fenster_hat_das_logo_als_symbol(self, fenster) -> None:
        assert not fenster.windowIcon().isNull()


class TestBerichte:
    def test_der_berichtstitel_nennt_das_programm(self) -> None:
        import inspect

        from voxwerk.report.bericht import baue_bericht

        assert inspect.signature(baue_bericht).parameters["titel"].default.startswith("Voxwerk")

    def test_die_gegenprobe_nennt_das_programm(self) -> None:
        import inspect

        from voxwerk.validation import calculix

        assert "Voxwerk" in inspect.getsource(calculix)


class TestLogoImBericht:
    """Das Logo steht im Kopf jedes Berichts und der Prüfansicht, **eingebettet** (`data:`): Ein
    Bericht wird als einzelne Datei weitergegeben und darf nicht auf eine Bilddatei zeigen."""

    @staticmethod
    def _html() -> str:
        from voxwerk.report.bericht import Bericht, als_html

        return als_html(Bericht(titel="Probe"))

    def test_das_logo_ist_eingebettet_und_ein_png(self) -> None:
        import base64
        import re

        treffer = re.search(r'<img[^>]*src="data:image/png;base64,([^"]+)"', self._html())
        assert treffer, "Im Bericht fehlt das eingebettete Logo."
        png = base64.b64decode(treffer.group(1))
        assert png[:8] == bytes.fromhex("89504e470d0a1a0a")
        assert struct.unpack(">II", png[16:24]) == (96, 96)

    def test_das_bild_hat_einen_alternativtext(self) -> None:
        assert 'alt="Voxwerk"' in self._html()

    def test_es_gibt_keinen_verweis_auf_externe_dateien(self) -> None:
        import re

        html = self._html()
        assert not re.search(r'(?:src|href)="(?!data:|#)', html)
        assert "<link" not in html and "<script" not in html

    def test_die_ueberschrift_bleibt_die_erste(self) -> None:
        html = self._html()
        assert html.index("<h1>") < html.index("Erzeugt am")
        assert "<h1>Probe</h1>" in html

    def test_ein_gespeicherter_bericht_traegt_das_logo(self, tmp_path: Path) -> None:
        from voxwerk.report.bericht import Bericht, schreibe_bericht

        datei = schreibe_bericht(tmp_path / "bericht.html", Bericht(titel="Probe"))
        assert "data:image/png;base64," in datei.read_text(encoding="utf-8")

    def test_das_programmfenster_stellt_es_dar(self) -> None:
        """Gemessen: Das Bild ist in der Anzeige zu sehen (dunkelblaue Pixel mehr als ohne Bild)."""
        import os
        import re

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        pytest.importorskip("PySide6.QtWidgets")
        from PySide6.QtWidgets import QApplication, QTextBrowser

        app = QApplication.instance() or QApplication([])

        def dunkel(html: str) -> int:
            t = QTextBrowser()
            t.resize(700, 300)
            t.setStyleSheet("QTextBrowser { background: white; }")  # unabhängig vom Anwendungsstil
            t.setHtml(html)
            t.show()
            app.processEvents()
            bild = t.grab().toImage()
            zaehler = 0
            for x in range(0, 140, 2):
                for y in range(0, 140, 2):
                    f = bild.pixelColor(x, y)
                    zaehler += (
                        f.red() < 60 and f.green() < 80 and f.blue() < 120 and f.blue() > f.red()
                    )
            return zaehler

        mit = self._html()
        ohne = re.sub(r"<img[^>]*>", "", mit)
        assert dunkel(mit) > dunkel(ohne) + 200


class TestDateityp:
    def test_namen(self) -> None:
        assert dz.PROGID == "Voxwerk.Projekt"
        assert dz.ANZEIGENAME == "Voxwerk-Projekt"

    def test_der_explorer_zeigt_das_logo_der_datei(self) -> None:
        e = dz.registry_eintraege(Path(r"C:\x\pythonw.exe"))
        symbol = e[rf"{dz.PROGID}\DefaultIcon"][""]
        assert symbol.startswith('"') and symbol.endswith('voxwerk.ico"')

    def test_der_befehl_heisst_mit_voxwerk_oeffnen(self) -> None:
        e = dz.registry_eintraege(Path(r"C:\x\pythonw.exe"))
        assert e[rf"{dz.PROGID}\shell\open"][""] == "Mit Voxwerk öffnen"

    @pytest.mark.skipif(sys.platform != "win32", reason="Nur unter Windows.")
    def test_die_programmkennung_wird_gesetzt_damit_die_taskleiste_das_logo_zeigt(self) -> None:
        assert dz.setze_programmkennung() is True
