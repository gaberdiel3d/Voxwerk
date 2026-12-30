# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fensterknopf „Trotzdem rechnen" bei zu wenig Speicher (17.11.2026, Testliste S10).

Der Speicherbegrenzer bricht einen Lauf vor dem Start ab, wenn er nicht in den freien Speicher
passt (`projekt.rechne_projekt`, Meldung beginnt mit „Speicher:"). Auf der Kommandozeile gibt es
`--speicher-ignorieren`; im Fenster gab es nur die Fehlermeldung. Jetzt fragt das Fenster nach und
startet den Lauf auf Wunsch mit `speicher_ignorieren=True` neu: Windows lagert dann auf die
Festplatte aus, der Lauf kann sehr langsam werden oder abbrechen -- das steht in der Frage.
"""

# ruff: noqa: F811 -- Fixtures aus test_ui_bibliothek.py, hier als Parameter benutzt
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from test_ui_bibliothek import (  # noqa: E402, F401
    _offen,
    anwendung,
    eigene_ordner,
    fenster,
    konfig,
)

SPEICHERFEHLER = (
    "ValueError: Speicher: Optimierung 227.4 GB, Spitze des ganzen Laufs 318.3 GB (Schätzung aus "
    "Messungen an einem Bauteil), frei 12.0 GB. Die Optimierung passt nicht in den freien "
    "Speicher."
)


def _attrappe(aufgerufen: list[dict]):
    class Attrappe:
        def __init__(self, datei, ziel, **kw):
            aufgerufen.append(kw)
            namen = "meldung fortschritt fertig gescheitert voll_reicht_nicht abgelehnt"
            for n in namen.split():
                setattr(self, n, type("S", (), {"connect": staticmethod(lambda *a: None)})())

        def start(self):
            pass

        def isRunning(self):
            return False

    return Attrappe


class TestLaufwerk:
    def test_es_nimmt_speicher_ignorieren_entgegen_und_reicht_es_durch(self, tmp_path):
        import inspect

        from voxwerk.ui.qt import laufwerk
        from voxwerk.ui.qt.laufwerk import Laufwerk

        assert Laufwerk(tmp_path / "a.yaml", tmp_path / "aus")._speicher_ignorieren is False
        werk = Laufwerk(tmp_path / "a.yaml", tmp_path / "aus", speicher_ignorieren=True)
        assert werk._speicher_ignorieren is True
        assert "speicher_ignorieren=self._speicher_ignorieren" in inspect.getsource(laufwerk)


class TestFrage:
    def _start(self, fenster, konfig: Path, tmp_path: Path, monkeypatch):
        from voxwerk.ui.qt import fenster as modul

        aufgerufen: list[dict] = []
        monkeypatch.setattr(modul, "Laufwerk", _attrappe(aufgerufen))
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._generieren()
        assert len(aufgerufen) == 1
        return aufgerufen

    def test_bei_ja_startet_der_lauf_noch_einmal_ohne_begrenzer(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        aufgerufen = self._start(fenster, konfig, tmp_path, monkeypatch)
        fragen: list[str] = []
        monkeypatch.setattr(
            fenster, "_frage_trotzdem_rechnen", lambda text: fragen.append(text) or True
        )
        fenster._lauf_gescheitert(SPEICHERFEHLER)
        assert len(fragen) == 1 and "227.4 GB" in fragen[0]
        assert len(aufgerufen) == 2
        assert aufgerufen[1]["speicher_ignorieren"] is True
        # alles andere wie beim ersten Start
        for name in ("iterationen", "kein_nachweis", "kein_original", "warmstart_aus"):
            assert aufgerufen[1][name] == aufgerufen[0][name], name

    def test_bei_nein_bleibt_es_bei_der_meldung(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        aufgerufen = self._start(fenster, konfig, tmp_path, monkeypatch)
        monkeypatch.setattr(fenster, "_frage_trotzdem_rechnen", lambda text: False)
        fenster._lauf_gescheitert(SPEICHERFEHLER)
        assert len(aufgerufen) == 1
        assert fenster._balken.isVisible() is False

    def test_ein_anderer_fehler_fragt_nicht(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        from PySide6 import QtWidgets

        aufgerufen = self._start(fenster, konfig, tmp_path, monkeypatch)
        gefragt: list[str] = []
        monkeypatch.setattr(
            fenster, "_frage_trotzdem_rechnen", lambda text: gefragt.append(text) or True
        )
        meldungen: list[str] = []
        monkeypatch.setattr(
            QtWidgets.QMessageBox, "critical", staticmethod(lambda *a: meldungen.append(a[2]))
        )
        fenster._lauf_gescheitert("RuntimeError: Der AMG-Löser ist nicht vorangekommen.")
        assert gefragt == [] and len(aufgerufen) == 1
        assert meldungen == ["RuntimeError: Der AMG-Löser ist nicht vorangekommen."]

    def test_die_frage_warnt_vor_dem_auslagern(self, fenster) -> None:
        text = fenster._text_trotzdem_rechnen(SPEICHERFEHLER)
        assert "227.4 GB" in text
        assert "Festplatte" in text and "langsam" in text

    def test_ohne_vorigen_start_wird_nichts_gestartet(self, fenster, monkeypatch) -> None:
        """Eine Meldung, die zu keinem Start gehört (etwa verspätet), startet nichts."""
        from PySide6 import QtWidgets

        fenster._letzter_lauf = None
        gefragt: list[str] = []
        monkeypatch.setattr(
            fenster, "_frage_trotzdem_rechnen", lambda text: gefragt.append(text) or True
        )
        monkeypatch.setattr(QtWidgets.QMessageBox, "critical", staticmethod(lambda *a: None))
        fenster._lauf_gescheitert(SPEICHERFEHLER)  # zeigt nur die Meldung, fragt nicht
        assert gefragt == []
