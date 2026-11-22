# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Kommandozeile für Projektdateien: anlegen, ansehen, aus ihnen rechnen (P1).

`projekt-anlegen KONFIGURATION` packt eine bestehende Konfiguration in eine `.sopt`-Datei;
`projekt-info DATEI` zeigt Inhalt und Vergleich mit den Bibliotheken; `rechne DATEI` rechnet aus der
Projektdatei, die Ergebnisse liegen in `<Name>_ergebnisse/lauf_NNN` neben ihr.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import pytest

trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from voxwerk.cli import haupt  # noqa: E402
from voxwerk.config import bibliothek as bib  # noqa: E402
from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import lies_konfiguration, mitgelieferte_profile  # noqa: E402


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture
def konfig(tmp_path: Path) -> Path:
    ordner = tmp_path / "alt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (ordner / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    return ordner / "lauf.yaml"


class TestAnlegen:
    def test_legt_die_datei_an(self, konfig: Path, tmp_path: Path, capsys) -> None:
        ziel = tmp_path / "Mein Teil.sopt"
        assert haupt(["projekt-anlegen", str(konfig), "--ziel", str(ziel)]) == 0
        assert ziel.is_file()
        with zipfile.ZipFile(ziel) as z:
            assert "bauteil/bauteil.stl" in z.namelist()
        assert "Mein Teil.sopt" in capsys.readouterr().out

    def test_ohne_ziel_neben_der_konfiguration(self, konfig: Path) -> None:
        assert haupt(["projekt-anlegen", str(konfig)]) == 0
        assert (konfig.parent / "lauf.sopt").is_file()

    def test_mit_namen_der_eintraege(self, konfig: Path, tmp_path: Path) -> None:
        bib.schreibe_maschine("Prusa", lies_konfiguration(konfig).drucker)
        ziel = tmp_path / "p.sopt"
        assert (
            haupt(["projekt-anlegen", str(konfig), "--ziel", str(ziel), "--maschine", "Prusa"]) == 0
        )
        from voxwerk.config.projektdatei import lies_projekt

        assert lies_projekt(ziel).maschine_name == "Prusa"

    def test_iterationen_und_schalter_gehen_in_die_einstellung(
        self, konfig: Path, tmp_path: Path
    ) -> None:
        ziel = tmp_path / "p.sopt"
        assert (
            haupt(
                [
                    "projekt-anlegen",
                    str(konfig),
                    "--ziel",
                    str(ziel),
                    "--iterationen",
                    "40",
                    "--kein-nachweis",
                    "--keine-nachrechnung",
                ]
            )
            == 0
        )
        from voxwerk.config.projektdatei import lies_projekt

        o = lies_projekt(ziel).optimierung
        assert o.iterationen == 40 and o.nachweis is False and o.nachrechnung is False

    def test_fehlende_konfiguration(self, tmp_path: Path, capsys) -> None:
        assert haupt(["projekt-anlegen", str(tmp_path / "weg.yaml")]) == 1
        assert "Fehler" in capsys.readouterr().err


class TestInfo:
    def test_zeigt_inhalt_und_vergleich(self, konfig: Path, tmp_path: Path, capsys) -> None:
        ziel = tmp_path / "p.sopt"
        haupt(["projekt-anlegen", str(konfig), "--ziel", str(ziel), "--maschine", "Weg"])
        capsys.readouterr()
        assert haupt(["projekt-info", str(ziel)]) == 0
        aus = capsys.readouterr().out
        assert "bauteil/bauteil.stl" in aus
        assert "Maschine" in aus and "fehlt" in aus.lower()


# Ein Lauf mit drei Iterationen endet mit einem Urteil (0, 2, 3), nie mit einem Programmfehler (1).
LAUF_ENDET = (0, 2, 3)


class TestRechnen:
    def test_rechnet_aus_der_projektdatei_und_legt_den_lauf_daneben_ab(
        self, konfig: Path, tmp_path: Path
    ) -> None:
        projekt = tmp_path / "Teil.sopt"
        haupt(
            [
                "projekt-anlegen",
                str(konfig),
                "--ziel",
                str(projekt),
                "--iterationen",
                "3",
                "--kein-nachweis",
            ]
        )
        shutil.rmtree(konfig.parent)  # das Projekt traegt alles selbst
        assert haupt(["rechne", str(projekt), "--still", "--keine-nachrechnung"]) in LAUF_ENDET
        # Der Lauf entsteht im Arbeitsordner und steckt danach in der Projektdatei (nicht daneben).
        lauf1 = pd.ergebnisordner(projekt) / "lauf_001"
        assert (lauf1 / "bericht.html").is_file()
        assert haupt(["rechne", str(projekt), "--still", "--keine-nachrechnung"]) in LAUF_ENDET
        assert (pd.ergebnisordner(projekt) / "lauf_002" / "bericht.html").is_file()
        with zipfile.ZipFile(projekt) as z:
            namen = set(z.namelist())
        assert "ergebnisse/lauf_001/bericht.html" in namen
        assert "ergebnisse/lauf_002/bericht.html" in namen
        assert not (tmp_path / "Teil_ergebnisse").exists()

    def test_die_einstellungen_der_datei_gelten_wenn_nichts_anderes_gesagt_wird(
        self, konfig: Path, tmp_path: Path
    ) -> None:
        projekt = tmp_path / "Teil.sopt"
        haupt(
            [
                "projekt-anlegen",
                str(konfig),
                "--ziel",
                str(projekt),
                "--iterationen",
                "3",
                "--kein-nachweis",
            ]
        )
        haupt(["rechne", str(projekt), "--still", "--keine-nachrechnung"])
        verlauf = pd.ergebnisordner(projekt) / "lauf_001" / "verlauf.jsonl"
        assert len(verlauf.read_text(encoding="utf-8").splitlines()) == 3  # Iterationen laut Datei

    def test_geaenderte_bibliothek_wird_gesagt_und_blockiert_nicht(
        self, konfig: Path, tmp_path: Path, capsys
    ) -> None:
        import dataclasses

        original = lies_konfiguration(konfig).drucker
        bib.schreibe_maschine("Prusa", original)
        projekt = tmp_path / "Teil.sopt"
        haupt(
            [
                "projekt-anlegen",
                str(konfig),
                "--ziel",
                str(projekt),
                "--maschine",
                "Prusa",
                "--iterationen",
                "3",
                "--kein-nachweis",
            ]
        )
        bib.schreibe_maschine("Prusa", dataclasses.replace(original, schichthoehe_mm=0.3))
        capsys.readouterr()
        assert haupt(["rechne", str(projekt), "--still", "--keine-nachrechnung"]) in LAUF_ENDET
        aus = capsys.readouterr().out
        assert "weicht" in aus and "Schichthöhe" in aus

    def test_pruefe_geht_auch_mit_der_projektdatei(self, konfig: Path, tmp_path: Path) -> None:
        projekt = tmp_path / "Teil.sopt"
        haupt(["projekt-anlegen", str(konfig), "--ziel", str(projekt)])
        assert haupt(["pruefe", str(projekt)]) == 0
