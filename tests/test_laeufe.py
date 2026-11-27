# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Läufe eines Projekts: auflisten, benutzte Werte in den Lauf kopieren, Archiv (P4).

Docs: `docs/archiv/vorschlag_projekt.md`. Ein Lauf liegt neben der Projektdatei
(`<Name>_ergebnisse/lauf_NNN`) und trägt eine **Kopie der Werte**, mit denen er gerechnet hat:
damit bleibt er nachvollziehbar, auch wenn sich das Projekt oder die Bibliotheken später ändern.
Das Archiv packt Projekt und (auf Wunsch) Ergebnisse in eine Datei zum Weitergeben.
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from voxwerk.cli import haupt  # noqa: E402
from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    ordner = tmp_path / "alt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    # Der Lastpfad muss auch nach der Binarisierung des kurzen Laufs bestehen.
    (ordner / "lauf.yaml").write_text(
        KONFIGURATION + "geschuetzt:\n"
        "  - name: lastplatte\n"
        "    auswahl:\n"
        "      quader: {unten_mm: [21, 0, 0], oben_mm: [24, 12, 6]}\n"
        "  - name: steg_zum_lager\n"
        "    auswahl:\n"
        "      quader: {unten_mm: [0, 4, 2], oben_mm: [24, 8, 4]}\n",
        encoding="utf-8",
    )
    (ordner / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    return pd.packe_projekt(
        tmp_path / "Teil.sopt",
        ordner / "lauf.yaml",
        name="Teil",
        iterationen=3,
        nachrechnung=False,
        nachweis=False,
    )


def _lauf(projekt: Path, nummer: int, urteil: str | None, ergebnis: bool = True) -> Path:
    ordner = pd.ergebnisordner(projekt) / f"lauf_{nummer:03d}"
    ordner.mkdir(parents=True)
    if urteil is not None:
        (ordner / "status.json").write_text(
            json.dumps({"lauf": "abgeschlossen", "urteil": urteil}), encoding="utf-8"
        )
    if ergebnis:
        (ordner / "ergebnis.stl").write_bytes(b"solid x\nendsolid x\n")
        (ordner / "bericht.html").write_text("<html></html>", encoding="utf-8")
    return ordner


class TestLaeufeAuflisten:
    def test_kein_ergebnisordner_ist_eine_leere_liste(self, projekt: Path) -> None:
        assert pd.lies_laeufe(projekt) == []

    def test_nummer_urteil_und_dateien(self, projekt: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "beanstandet")
        _lauf(projekt, 3, None, ergebnis=False)
        laeufe = pd.lies_laeufe(projekt)
        assert [x.nummer for x in laeufe] == [1, 2, 3]
        assert [x.urteil for x in laeufe] == ["bestanden", "beanstandet", None]
        assert [x.hat_ergebnis for x in laeufe] == [True, True, False]
        assert laeufe[0].ordner == pd.ergebnisordner(projekt) / "lauf_001"

    def test_fremde_ordner_und_dateien_werden_uebergangen(self, projekt: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        (pd.ergebnisordner(projekt) / "notizen").mkdir()
        (pd.ergebnisordner(projekt) / "lauf_x").mkdir()
        (pd.ergebnisordner(projekt) / "lauf_005.txt").write_text("x", encoding="utf-8")
        assert [x.nummer for x in pd.lies_laeufe(projekt)] == [1]

    def test_eine_kaputte_statusdatei_gibt_kein_urteil(self, projekt: Path) -> None:
        ordner = _lauf(projekt, 1, None)
        (ordner / "status.json").write_text("{kaputt", encoding="utf-8")
        assert pd.lies_laeufe(projekt)[0].urteil is None

    def test_die_naechste_nummer_nach_einer_luecke(self, projekt: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 4, "bestanden")
        assert pd.naechster_lauf(projekt).name == "lauf_005"


class TestWerteImLauf:
    def test_die_werte_stehen_im_lauf(self, projekt: Path) -> None:
        lauf = _lauf(projekt, 1, "bestanden")
        geschrieben = pd.schreibe_laufwerte(lauf, projekt)
        assert {p.name for p in geschrieben} == {
            "material.yaml",
            "maschine.yaml",
            "optimierung.yaml",
            "projekt_meta.yaml",
        }
        werte = lauf / "werte"
        assert (
            yaml.safe_load((werte / "optimierung.yaml").read_text(encoding="utf-8"))["werte"][
                "iterationen"
            ]
            == 3
        )
        assert "steifigkeit" in yaml.safe_load(
            (werte / "material.yaml").read_text(encoding="utf-8")
        )
        assert (
            yaml.safe_load((werte / "projekt_meta.yaml").read_text(encoding="utf-8"))["name"]
            == "Teil"
        )

    def test_die_kopie_aendert_sich_nicht_mit_dem_projekt(self, projekt: Path) -> None:
        lauf = _lauf(projekt, 1, "bestanden")
        pd.schreibe_laufwerte(lauf, projekt)
        vorher = (lauf / "werte" / "maschine.yaml").read_bytes()
        projekt.unlink()  # das Projekt verschwindet
        assert (lauf / "werte" / "maschine.yaml").read_bytes() == vorher

    def test_ein_zweites_mal_ueberschreibt(self, projekt: Path) -> None:
        lauf = _lauf(projekt, 1, "bestanden")
        pd.schreibe_laufwerte(lauf, projekt)
        pd.schreibe_laufwerte(lauf, projekt)
        assert len(list((lauf / "werte").iterdir())) == 4

    def test_ein_fehlender_laufordner_wird_gemeldet(self, projekt: Path, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="gibt es nicht"):
            pd.schreibe_laufwerte(tmp_path / "weg", projekt)

    def test_rechne_aus_der_projektdatei_schreibt_die_werte(self, projekt: Path) -> None:
        haupt(["rechne", str(projekt), "--still"])
        lauf = pd.ergebnisordner(projekt) / "lauf_001"
        assert (lauf / "werte" / "maschine.yaml").is_file()
        assert (lauf / "werte" / "optimierung.yaml").is_file()


class TestArchiv:
    def test_mit_ergebnissen(self, projekt: Path, tmp_path: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "beanstandet")
        ziel = pd.packe_archiv(projekt, tmp_path / "weitergeben.zip")
        with zipfile.ZipFile(ziel) as z:
            namen = set(z.namelist())
        assert "Teil.sopt" in namen
        assert "Teil_ergebnisse/lauf_001/ergebnis.stl" in namen
        assert "Teil_ergebnisse/lauf_002/bericht.html" in namen

    def test_ohne_ergebnisse(self, projekt: Path, tmp_path: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        ziel = pd.packe_archiv(projekt, tmp_path / "klein.zip", mit_ergebnissen=False)
        with zipfile.ZipFile(ziel) as z:
            assert z.namelist() == ["Teil.sopt"]

    def test_nur_bestimmte_laeufe(self, projekt: Path, tmp_path: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "bestanden")
        ziel = pd.packe_archiv(projekt, tmp_path / "eins.zip", laeufe=[2])
        with zipfile.ZipFile(ziel) as z:
            namen = z.namelist()
        assert any("lauf_002" in n for n in namen) and not any("lauf_001" in n for n in namen)

    def test_die_projektdatei_im_archiv_ist_lesbar(self, projekt: Path, tmp_path: Path) -> None:
        ziel = pd.packe_archiv(projekt, tmp_path / "a.zip")
        with zipfile.ZipFile(ziel) as z:
            entpackt = tmp_path / "entpackt"
            z.extractall(entpackt)
        assert pd.lies_projekt(entpackt / "Teil.sopt").meta["name"] == "Teil"

    def test_ein_fehler_laesst_die_alte_datei_heil(
        self, projekt: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ziel = tmp_path / "a.zip"
        pd.packe_archiv(projekt, ziel)
        vorher = ziel.read_bytes()

        def kaputt(self, *a, **k):
            raise OSError("Platte voll")

        monkeypatch.setattr(zipfile.ZipFile, "write", kaputt)
        with pytest.raises(OSError, match="Platte voll"):
            pd.packe_archiv(projekt, ziel)
        assert ziel.read_bytes() == vorher
        assert not list(tmp_path.glob("*.tmp"))

    def test_eine_nichtvorhandene_projektdatei(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="gibt es nicht"):
            pd.packe_archiv(tmp_path / "weg.sopt", tmp_path / "a.zip")


class TestKommandozeile:
    def test_projekt_laeufe_listet(self, projekt: Path, capsys) -> None:
        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "beanstandet")
        assert haupt(["projekt-laeufe", str(projekt)]) == 0
        aus = capsys.readouterr().out
        assert "lauf_001" in aus and "bestanden" in aus and "beanstandet" in aus

    def test_projekt_laeufe_ohne_laeufe(self, projekt: Path, capsys) -> None:
        assert haupt(["projekt-laeufe", str(projekt)]) == 0
        assert "keinen Lauf" in capsys.readouterr().out

    def test_projekt_archiv(self, projekt: Path, tmp_path: Path, capsys) -> None:
        _lauf(projekt, 1, "bestanden")
        ziel = tmp_path / "paket.zip"
        assert haupt(["projekt-archiv", str(projekt), "--ziel", str(ziel)]) == 0
        assert ziel.is_file() and "paket.zip" in capsys.readouterr().out

    def test_projekt_archiv_ohne_ergebnisse(self, projekt: Path, tmp_path: Path) -> None:
        _lauf(projekt, 1, "bestanden")
        ziel = tmp_path / "klein.zip"
        assert (
            haupt(["projekt-archiv", str(projekt), "--ziel", str(ziel), "--ohne-ergebnisse"]) == 0
        )
        with zipfile.ZipFile(ziel) as z:
            assert z.namelist() == ["Teil.sopt"]


class TestScheiternInDerNachbearbeitung:
    def test_das_dichtefeld_ist_dann_gespeichert(
        self, projekt: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Gemessen: Ein Lauf von 56 Minuten brach in der Nachbearbeitung ab (Netz nicht
        geschlossen) und hinterließ kein Dichtefeld. Es wird jetzt vor der Nachbearbeitung
        geschrieben."""
        from voxwerk import projekt as modul

        def kaputt(*a, **k):
            raise ValueError("Netz nicht geschlossen (Probe)")

        monkeypatch.setattr(modul, "fertiges_netz", kaputt)
        assert haupt(["rechne", str(projekt), "--still"]) != 0  # Fehler, nicht Absturz
        lauf = pd.ergebnisordner(projekt) / "lauf_001"
        assert (lauf / "dichtefeld.npz").is_file()


class TestSpannungsbildImLauf:
    def test_ein_lauf_schreibt_das_spannungsbild(self, projekt: Path) -> None:
        haupt(["rechne", str(projekt), "--still"])
        datei = pd.ergebnisordner(projekt) / "lauf_001" / "spannungsbild.npz"
        assert datei.is_file()
        from voxwerk.strength.spannungsbild import lies_spannungsbild

        bild, gitter = lies_spannungsbild(datei)
        assert bild.original.size == gitter.nel
        assert bild.skala_max > 0.0

    def test_scheitert_es_laeuft_der_lauf_trotzdem_durch(
        self, projekt: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from voxwerk import projekt as modul

        def kaputt(*a, **k):
            raise ValueError("Spannung nicht zu rechnen (Probe)")

        monkeypatch.setattr(modul, "spannungsbild", kaputt)
        assert haupt(["rechne", str(projekt), "--still"]) in (0, 2, 3)
        lauf = pd.ergebnisordner(projekt) / "lauf_001"
        assert (lauf / "ergebnis.stl").is_file()
        assert not (lauf / "spannungsbild.npz").exists()


def test_spannungsbild_und_abdeckung_nehmen_die_schwelle_des_fertigen_netzes(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Das Bild zeigt dasselbe Bauteil wie Netz und Festigkeitsprüfung (27.11.2026).

    Bis dahin schnitt es bei 0,5, das Netz und die Prüfung bei der korrigierten Schwelle
    (Wandwinkel2: 0,478; Voxelvolumen 189.136 statt 189.494 mm^3).
    """
    import voxwerk.projekt as pj

    gesehen: dict[str, float | None] = {}
    echtes_bild, echtes_netz, echte_abdeckung = (
        pj.spannungsbild,
        pj.fertiges_netz,
        pj.abdeckung_der_auswahlen,
    )

    def bild(*args, **kwargs):
        gesehen["bild"] = kwargs.get("schwelle")
        return echtes_bild(*args, **kwargs)

    def abdeckung(*args, **kwargs):
        gesehen["abdeckung"] = kwargs.get("schwelle")
        return echte_abdeckung(*args, **kwargs)

    def netz(*args, **kwargs):
        fertig = echtes_netz(*args, **kwargs)
        gesehen["netz"] = fertig.schwelle
        return fertig

    monkeypatch.setattr(pj, "spannungsbild", bild)
    monkeypatch.setattr(pj, "fertiges_netz", netz)
    monkeypatch.setattr(pj, "abdeckung_der_auswahlen", abdeckung)
    haupt(["rechne", str(projekt), "--still"])
    assert gesehen["bild"] is not None
    assert gesehen["bild"] == gesehen["netz"] == gesehen["abdeckung"]
