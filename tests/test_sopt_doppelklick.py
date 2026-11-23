# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Doppelklick auf eine `.sopt`: das Programm öffnet das Projekt (14.11.2026).

Auftrag des Nutzers: "es soll funktionieren wie eine 3MF-Datei beim Drucker": Datei anklicken, das
Programm öffnet sich mit allen Werten, dem Bauteil und dem Stand, an dem man war.

Zwei Teile:

* **Die Oberfläche bekommt die Projektdatei**, nicht die entpackte Konfiguration. `haupt` rief
  `_projekt_oeffnen` für jeden Befehl mit einer `.sopt` auf, auch für `oberflaeche`: Die Oberfläche
  hätte dann nur die entpackte YAML-Datei gesehen (keine Läufeliste, "Speichern" ginge nicht in die
  `.sopt`).
* **Die Dateizuordnung** (`dateizuordnung.py`): Windows-Registry im Benutzerzweig, Start ohne
  Konsolenfenster (`pythonw`). Die Registry-Tests laufen in einem eigenen Testzweig unter HKCU,
  nie in der echten Zuordnung des Nutzers.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from test_projektdatei import _packe, eigene_ordner, quelle  # noqa: F401

from voxwerk import dateizuordnung as dz
from voxwerk.cli import haupt

trimesh = pytest.importorskip("trimesh")

nur_windows = pytest.mark.skipif(
    sys.platform != "win32", reason="Die Registry gibt es nur unter Windows."
)


# --------------------------------------------------------------------------- #
# Die Oberfläche bekommt die Projektdatei
# --------------------------------------------------------------------------- #


class TestDieOberflaecheBekommtDieProjektdatei:
    def test_nicht_die_entpackte_konfiguration(self, quelle: Path, tmp_path, monkeypatch) -> None:  # noqa: F811
        pytest.importorskip("PySide6.QtWidgets")
        from voxwerk.ui.qt import fenster

        datei = _packe(quelle, tmp_path / "p.sopt")
        gesehen: list = []
        monkeypatch.setattr(fenster, "starte", lambda pfad=None: gesehen.append(pfad) or 0)

        assert haupt(["oberflaeche", str(datei)]) == 0
        assert gesehen == [datei], f"Die Oberfläche bekam {gesehen} statt der Projektdatei."

    def test_eine_yaml_datei_geht_weiter_unveraendert(self, quelle: Path, monkeypatch) -> None:  # noqa: F811
        pytest.importorskip("PySide6.QtWidgets")
        from voxwerk.ui.qt import fenster

        gesehen: list = []
        monkeypatch.setattr(fenster, "starte", lambda pfad=None: gesehen.append(pfad) or 0)
        assert haupt(["oberflaeche", str(quelle)]) == 0
        assert gesehen == [quelle]

    def test_eine_fehlende_datei_wird_deutsch_gemeldet(self, tmp_path, capsys) -> None:
        pytest.importorskip("PySide6.QtWidgets")
        assert haupt(["oberflaeche", str(tmp_path / "gibtsnicht.sopt")]) != 0
        assert "gibt es nicht" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# Aufruf und Einträge
# --------------------------------------------------------------------------- #


class TestBefehlszeile:
    def test_pfade_mit_leerzeichen_und_die_datei_stehen_in_anfuehrungszeichen(self) -> None:
        zeile = dz.befehlszeile(Path(r"C:\Program Files\Py\pythonw.exe"))
        assert zeile == ('"C:\\Program Files\\Py\\pythonw.exe" -m voxwerk oberflaeche "%1"')

    def test_es_ist_pythonw_ohne_konsole_gemeint(self) -> None:
        assert "pythonw.exe" in dz.befehlszeile(Path(r"C:\x\pythonw.exe"))


class TestPythonw:
    def test_pythonw_liegt_neben_python(self, tmp_path: Path) -> None:
        (tmp_path / "python.exe").write_bytes(b"")
        (tmp_path / "pythonw.exe").write_bytes(b"")
        assert dz.pythonw_neben(tmp_path / "python.exe") == tmp_path / "pythonw.exe"

    def test_ein_pythonw_bleibt_pythonw(self, tmp_path: Path) -> None:
        (tmp_path / "pythonw.exe").write_bytes(b"")
        assert dz.pythonw_neben(tmp_path / "pythonw.exe") == tmp_path / "pythonw.exe"

    def test_fehlt_pythonw_kommt_eine_klare_meldung(self, tmp_path: Path) -> None:
        (tmp_path / "python.exe").write_bytes(b"")
        with pytest.raises(ValueError, match="pythonw.exe"):
            dz.pythonw_neben(tmp_path / "python.exe")


class TestEintraege:
    def test_die_schluessel(self) -> None:
        pw = Path(r"C:\x\pythonw.exe")
        e = dz.registry_eintraege(pw)
        assert e[".sopt"][""] == dz.PROGID
        assert e[dz.PROGID][""]  # ein lesbarer Name
        assert e[f"{dz.PROGID}\\shell\\open\\command"][""] == dz.befehlszeile(pw)


# --------------------------------------------------------------------------- #
# Die echte Registry, in einem Testzweig
# --------------------------------------------------------------------------- #


@pytest.fixture
def wurzel():
    """Ein eigener Zweig unter HKCU statt `Software\\Classes`; danach wird er entfernt."""
    if sys.platform != "win32":
        pytest.skip("Die Registry gibt es nur unter Windows.")
    import winreg

    pfad = rf"Software\VoxwerkTest\{uuid.uuid4().hex}"
    yield pfad

    # alles unter dem Testzweig entfernen (tief zuerst)
    def loesche(teil: str) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, teil) as k:
                n = winreg.QueryInfoKey(k)[0]
                kinder = [winreg.EnumKey(k, i) for i in range(n)]
        except FileNotFoundError:
            return
        for kind in kinder:
            loesche(rf"{teil}\{kind}")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, teil)

    loesche(pfad)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\VoxwerkTest")
    except OSError:
        pass  # andere Testläufe oder Reste: nicht unsere Sache


@nur_windows
class TestRegistry:
    PW = Path(r"C:\Python\pythonw.exe")

    def test_eintragen_und_pruefen(self, wurzel) -> None:
        assert not dz.pruefe(wurzel=wurzel).eingetragen
        dz.trage_ein(self.PW, wurzel=wurzel)
        status = dz.pruefe(wurzel=wurzel)
        assert status.eingetragen and status.progid == dz.PROGID
        assert status.befehl == dz.befehlszeile(self.PW)

    def test_zweimal_eintragen_aendert_nichts(self, wurzel) -> None:
        dz.trage_ein(self.PW, wurzel=wurzel)
        erster = dz.pruefe(wurzel=wurzel)
        dz.trage_ein(self.PW, wurzel=wurzel)
        assert dz.pruefe(wurzel=wurzel) == erster

    def test_ein_anderer_python_ersetzt_den_befehl(self, wurzel) -> None:
        dz.trage_ein(self.PW, wurzel=wurzel)
        neu = Path(r"C:\Anderes\pythonw.exe")
        dz.trage_ein(neu, wurzel=wurzel)
        assert dz.pruefe(wurzel=wurzel).befehl == dz.befehlszeile(neu)

    def test_entfernen_raeumt_alles_weg(self, wurzel) -> None:
        dz.trage_ein(self.PW, wurzel=wurzel)
        assert dz.entferne(wurzel=wurzel) is True
        assert not dz.pruefe(wurzel=wurzel).eingetragen

    def test_entfernen_ohne_eintrag_ist_kein_fehler(self, wurzel) -> None:
        assert dz.entferne(wurzel=wurzel) is False

    def test_eine_fremde_zuordnung_wird_nicht_still_ueberschrieben(self, wurzel) -> None:
        import winreg

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{wurzel}\.sopt") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Fremd.Programm")
        with pytest.raises(ValueError, match="Fremd.Programm"):
            dz.trage_ein(self.PW, wurzel=wurzel)

    def test_entfernen_laesst_eine_fremde_zuordnung_in_ruhe(self, wurzel) -> None:
        import winreg

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{wurzel}\.sopt") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Fremd.Programm")
        dz.entferne(wurzel=wurzel)
        assert dz.pruefe(wurzel=wurzel).progid == "Fremd.Programm"


# --------------------------------------------------------------------------- #
# Kommandozeile
# --------------------------------------------------------------------------- #


class TestKommandozeile:
    @nur_windows
    def test_pruefen_aendert_nichts_und_sagt_den_stand(self, monkeypatch, capsys) -> None:
        aufrufe: list[str] = []
        monkeypatch.setattr(dz, "trage_ein", lambda *a, **k: aufrufe.append("ein"))
        monkeypatch.setattr(dz, "entferne", lambda *a, **k: aufrufe.append("weg"))
        assert haupt(["dateizuordnung", "--pruefen"]) == 0
        assert aufrufe == []
        assert ".sopt" in capsys.readouterr().out

    @pytest.mark.skipif(
        sys.platform == "win32", reason="Die Meldung gilt nur außerhalb von Windows."
    )
    def test_pruefen_ausserhalb_von_windows_meldet_klar_und_bricht_ab(self, capsys) -> None:
        """Die Zuordnung gibt es nur unter Windows: klare deutsche Meldung, Rückgabewert 1,
        kein Absturz (Linux-Testlauf 23.11.2026)."""
        assert haupt(["dateizuordnung", "--pruefen"]) == 1
        assert "nur unter Windows" in capsys.readouterr().err

    def test_ohne_schalter_wird_eingetragen(self, monkeypatch, capsys) -> None:
        aufrufe: list = []
        monkeypatch.setattr(dz, "trage_ein", lambda pw=None, **k: aufrufe.append(pw))
        assert haupt(["dateizuordnung"]) == 0
        assert len(aufrufe) == 1
        assert "pythonw" in capsys.readouterr().out.lower() or aufrufe[0] is None

    def test_entfernen(self, monkeypatch) -> None:
        aufrufe: list[str] = []
        monkeypatch.setattr(dz, "entferne", lambda **k: aufrufe.append("weg") or True)
        assert haupt(["dateizuordnung", "--entfernen"]) == 0
        assert aufrufe == ["weg"]

    def test_eine_fremde_zuordnung_gibt_eine_fehlermeldung_und_nicht_null(
        self, monkeypatch, capsys
    ) -> None:
        def sperre(*a, **k):
            raise ValueError("Die Endung .sopt gehört schon zu 'Fremd.Programm'.")

        monkeypatch.setattr(dz, "trage_ein", sperre)
        assert haupt(["dateizuordnung"]) != 0
        assert "Fremd.Programm" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# Ohne Konsole sieht niemand einen Fehler: er wird protokolliert
# --------------------------------------------------------------------------- #


class TestFehlerprotokoll:
    def test_ein_fehler_landet_in_einer_datei_mit_der_meldung(self, tmp_path: Path) -> None:
        from voxwerk.fehlerprotokoll import schreibe_fehlerprotokoll

        try:
            raise RuntimeError("Probefehler 4711")
        except RuntimeError:
            datei = schreibe_fehlerprotokoll(sys.exc_info(), tmp_path)
        text = datei.read_text(encoding="utf-8")
        assert "Probefehler 4711" in text and "Traceback" in text

    def test_der_ordner_wird_angelegt(self, tmp_path: Path) -> None:
        from voxwerk.fehlerprotokoll import schreibe_fehlerprotokoll

        ziel = tmp_path / "noch" / "nicht" / "da"
        try:
            raise ValueError("x")
        except ValueError:
            datei = schreibe_fehlerprotokoll(sys.exc_info(), ziel)
        assert datei.is_file() and datei.parent == ziel
