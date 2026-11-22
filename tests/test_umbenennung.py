# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Alles heißt Voxwerk (Nutzer, 22.11.2026).

Das Paket und der Befehl heißen seit dem 15.11. `voxwerk`. Jetzt folgen die Reste: die
Umgebungsvariablen (`VOXWERK_*`), die Datenordner (`...\\voxwerk\\...`) und der Schlüssel der
Einstellungen. **Die Daten des Nutzers bleiben erhalten:** Beim ersten Start wird ein vorhandener
Ordner `strukturoptimierer` einmalig nach `voxwerk` **kopiert** (nichts wird gelöscht), und die
gespeicherten Einstellungen werden übernommen.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from voxwerk.ordner import ALTER_NAME, NAME, programmordner


class TestDieNamen:
    def test_der_programmordner_heisst_voxwerk(self) -> None:
        assert NAME == "voxwerk"
        assert ALTER_NAME == "strukturoptimierer"


class TestProgrammordner:
    def test_ohne_alten_und_neuen_ordner_wird_nichts_angelegt(self, tmp_path: Path) -> None:
        ziel = programmordner(tmp_path)
        assert ziel == tmp_path / "voxwerk"
        assert not ziel.exists()

    def test_der_alte_ordner_wird_kopiert_und_bleibt_stehen(self, tmp_path: Path) -> None:
        alt = tmp_path / "strukturoptimierer" / "arbeit" / "projekt"
        alt.mkdir(parents=True)
        (alt / "lauf.txt").write_text("Ergebnis", encoding="utf-8")
        ziel = programmordner(tmp_path)
        assert (ziel / "arbeit" / "projekt" / "lauf.txt").read_text(encoding="utf-8") == "Ergebnis"
        assert (alt / "lauf.txt").is_file()  # der alte Ordner bleibt

    def test_ein_schon_vorhandener_neuer_ordner_verhindert_die_uebernahme_nicht(
        self, tmp_path: Path
    ) -> None:
        """Am echten Rechner gefunden: `voxwerk` gab es schon, `arbeit` fehlte."""
        (tmp_path / "strukturoptimierer" / "arbeit").mkdir(parents=True)
        (tmp_path / "strukturoptimierer" / "arbeit" / "lauf.txt").write_text(
            "alt", encoding="utf-8"
        )
        (tmp_path / "voxwerk" / "zwischenspeicher").mkdir(parents=True)
        ziel = programmordner(tmp_path)
        assert (ziel / "arbeit" / "lauf.txt").read_text(encoding="utf-8") == "alt"
        assert (ziel / "zwischenspeicher").is_dir()

    def test_vorhandene_eintraege_werden_nicht_ueberschrieben(self, tmp_path: Path) -> None:
        (tmp_path / "strukturoptimierer").mkdir()
        (tmp_path / "strukturoptimierer" / "gleich.txt").write_text("alt", encoding="utf-8")
        (tmp_path / "strukturoptimierer" / "nur_alt.txt").write_text("alt", encoding="utf-8")
        (tmp_path / "voxwerk").mkdir()
        (tmp_path / "voxwerk" / "gleich.txt").write_text("neu", encoding="utf-8")
        ziel = programmordner(tmp_path)
        assert (ziel / "gleich.txt").read_text(encoding="utf-8") == "neu"
        assert (ziel / "nur_alt.txt").is_file()

    def test_ein_zweiter_aufruf_kopiert_nicht_noch_einmal(self, tmp_path: Path) -> None:
        (tmp_path / "strukturoptimierer").mkdir()
        (tmp_path / "strukturoptimierer" / "a.txt").write_text("1", encoding="utf-8")
        ziel = programmordner(tmp_path)
        (ziel / "a.txt").unlink()  # der Nutzer hat es gelöscht
        programmordner(tmp_path)
        assert not (ziel / "a.txt").exists()

    def test_ein_halb_kopierter_eintrag_bleibt_nicht_stehen(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        import shutil

        (tmp_path / "strukturoptimierer" / "arbeit").mkdir(parents=True)

        def kaputt(*args, **kwargs):
            raise OSError("Platte voll")

        monkeypatch.setattr(shutil, "copytree", kaputt)
        with pytest.raises(OSError, match="konnte nicht"):
            programmordner(tmp_path)
        assert not list((tmp_path / "voxwerk").glob("*.wird_kopiert"))


class TestDieUmgebungsvariablen:
    def test_die_neuen_namen_gelten(self, tmp_path: Path, monkeypatch) -> None:
        from voxwerk.config.bibliothek import ART_MASCHINE, bibliotheksordner
        from voxwerk.config.lesen import eigene_profile
        from voxwerk.config.projektdatei import _arbeitswurzel

        monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "b"))
        monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "p"))
        monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "a"))
        assert bibliotheksordner(ART_MASCHINE).parent == tmp_path / "b"
        assert eigene_profile() == tmp_path / "p"
        assert _arbeitswurzel() == tmp_path / "a"

    def test_die_alten_namen_gelten_nicht_mehr(self, tmp_path: Path, monkeypatch) -> None:
        from voxwerk.config.lesen import eigene_profile

        monkeypatch.delenv("VOXWERK_PROFILE", raising=False)
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "alt"))
        assert eigene_profile() != tmp_path / "alt"


class TestDieEinstellungen:
    def test_gespeicherte_einstellungen_werden_uebernommen(self, tmp_path: Path) -> None:
        pytest.importorskip("PySide6.QtCore")
        from PySide6.QtCore import QSettings

        from voxwerk.ui.qt.ablage import uebernimm_einstellungen

        alt = QSettings(str(tmp_path / "alt.ini"), QSettings.Format.IniFormat)
        alt.setValue("maus/mitte_druck", "drehen")
        alt.setValue("sprache", "de")
        alt.sync()
        neu = QSettings(str(tmp_path / "neu.ini"), QSettings.Format.IniFormat)
        anzahl = uebernimm_einstellungen(alt, neu)
        assert anzahl == 2
        assert neu.value("maus/mitte_druck") == "drehen"
        assert alt.value("maus/mitte_druck") == "drehen"  # nichts wird gelöscht

    def test_vorhandene_neue_einstellungen_werden_nicht_ueberschrieben(
        self, tmp_path: Path
    ) -> None:
        pytest.importorskip("PySide6.QtCore")
        from PySide6.QtCore import QSettings

        from voxwerk.ui.qt.ablage import uebernimm_einstellungen

        alt = QSettings(str(tmp_path / "alt.ini"), QSettings.Format.IniFormat)
        alt.setValue("sprache", "en")
        neu = QSettings(str(tmp_path / "neu.ini"), QSettings.Format.IniFormat)
        neu.setValue("sprache", "de")
        neu.sync()
        assert uebernimm_einstellungen(alt, neu) == 0
        assert neu.value("sprache") == "de"


class TestKeinAlterNameImProgramm:
    ERLAUBT = {"ordner.py", "ablage.py"}
    """Hier steht der alte Name als Konstante der Übernahme."""

    def test_der_alte_name_steht_nur_in_der_uebernahme(self) -> None:
        quelle = Path(__file__).resolve().parents[1] / "src" / "voxwerk"
        gefunden = {
            p.name
            for p in quelle.rglob("*.py")
            if "strukturoptimierer" in p.read_text(encoding="utf-8").lower()
        }
        assert gefunden <= self.ERLAUBT, sorted(gefunden - self.ERLAUBT)
