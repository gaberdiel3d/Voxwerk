# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Projekt im Fenster: öffnen, speichern, speichern unter, Schließen-Dialog, zuletzt geöffnet (P2).

Docs: `docs/archiv/vorschlag_projekt.md`. Kein Klicken: die Methoden des Fensters werden
direkt aufgerufen (wie in `test_ui_fenster.py`); Dialoge werden ersetzt, damit nichts
blockiert. Was zählt:

* Eine `.sopt` öffnet sich; das Bauteil kommt aus der Datei, die Werte auch.
* **Speichern** in einem Projekt fragt **nicht** nach einem Dateinamen und schreibt die Datei neu.
* Änderungen setzen die Markierung (Stern im Titel); Speichern nimmt sie zurück.
* Beim Schließen mit Änderungen fragt das Fenster: speichern, verwerfen, abbrechen.
* Läufe eines Projekts landen in `<Name>_ergebnisse/lauf_NNN`.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from voxwerk.config import bibliothek as bib  # noqa: E402
from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import lies_konfiguration, mitgelieferte_profile  # noqa: E402


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung, tmp_path: Path):
    from PySide6.QtCore import QSettings

    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    # eigene Ablage: Tests duerfen die Einstellungen des Nutzers nicht anfassen
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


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


@pytest.fixture
def projekt(konfig: Path, tmp_path: Path) -> Path:
    return pd.packe_projekt(
        tmp_path / "Mein Teil.sopt",
        konfig,
        name="Mein Teil",
        iterationen=None,
        nachrechnung=True,
        nachweis=True,
    )


def _keine_dialoge(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Ersetzt alle Dialoge so, dass sie nichts tun; gibt die gesammelten Meldungstexte zurück."""
    texte: list[str] = []
    monkeypatch.setattr(
        qt.QMessageBox, "information", staticmethod(lambda *a, **k: texte.append(str(a[2])))
    )
    monkeypatch.setattr(
        qt.QMessageBox, "critical", staticmethod(lambda *a, **k: texte.append(str(a[2])))
    )
    monkeypatch.setattr(
        qt.QMessageBox, "warning", staticmethod(lambda *a, **k: texte.append(str(a[2])))
    )
    monkeypatch.setattr(
        qt.QMessageBox,
        "question",
        staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.No),
    )
    return texte


class TestOeffnen:
    def test_eine_projektdatei_oeffnet_sich(self, fenster, projekt: Path, monkeypatch) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        assert fenster._projektdatei == projekt
        assert fenster.konfiguration is not None
        assert fenster.konfiguration.voxelgroesse_mm == pytest.approx(2.0)
        assert "Mein Teil" in fenster.windowTitle()
        assert "*" not in fenster.windowTitle()

    def test_das_bauteil_kommt_aus_der_datei(
        self, fenster, projekt: Path, konfig: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        shutil.rmtree(konfig.parent)
        fenster.oeffne(projekt)
        assert fenster.konfiguration.bauraum_datei.is_file()

    def test_eine_abweichung_von_der_bibliothek_wird_gefragt(
        self, fenster, projekt: Path, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        import dataclasses

        original = lies_konfiguration(konfig).drucker
        bib.schreibe_maschine("Prusa", original)
        datei = pd.packe_projekt(
            tmp_path / "x.sopt",
            konfig,
            name="x",
            iterationen=None,
            nachrechnung=True,
            nachweis=True,
            maschine_name="Prusa",
        )
        bib.schreibe_maschine("Prusa", dataclasses.replace(original, schichthoehe_mm=0.3))
        _keine_dialoge(monkeypatch)
        gefragt: list[object] = []

        def frage(v):
            gefragt.append(v)
            return "behalten"

        monkeypatch.setattr(fenster, "_frage_abweichung", frage)
        fenster.oeffne(datei)
        assert [a.feld for v in gefragt for a in v.abweichungen] == ["Schichthöhe"]
        assert fenster._projektdatei == datei  # sie oeffnet sich trotzdem

    def test_eine_kaputte_datei_wird_gemeldet_und_aendert_nichts(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        texte = _keine_dialoge(monkeypatch)
        kaputt = tmp_path / "kaputt.sopt"
        kaputt.write_text("kein zip", encoding="utf-8")
        fenster.oeffne(kaputt)
        assert texte and fenster._projektdatei is None and fenster.konfiguration is None

    def test_auch_eine_alte_yaml_oeffnet_sich_weiter(
        self, fenster, konfig: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(konfig)
        assert fenster._projektdatei is None and fenster.konfiguration is not None


class TestSpeichern:
    def test_aenderungen_setzen_den_stern_und_speichern_nimmt_ihn_zurueck(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._voxel.setValue(fenster._voxel.value() - 50)
        assert "*" in fenster.windowTitle()
        assert fenster._speichern_jetzt() is not False
        assert "*" not in fenster.windowTitle()

    def test_speichern_im_projekt_fragt_nicht_nach_einem_namen(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)

        def verboten(*a, **k):
            raise AssertionError("Speichern im Projekt darf keinen Dateidialog öffnen")

        monkeypatch.setattr(qt.QFileDialog, "getSaveFileName", staticmethod(verboten))
        fenster.oeffne(projekt)
        fenster._voxel.setValue(fenster._voxel.value() - 50)
        fenster._speichern_jetzt()
        neu = pd.lies_projekt(projekt)
        assert neu.optimierung.voxelgroesse_mm == pytest.approx(1.5)

    def test_gespeichert_wird_atomar_und_alles_bleibt_eingebettet(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._voxel.setValue(fenster._voxel.value() - 25)
        fenster._speichern_jetzt()
        assert not list(projekt.parent.glob("*.tmp"))
        assert "bauteil/bauteil.stl" in pd.lies_projekt(projekt).dateien

    def test_speichern_unter_aus_einer_alten_yaml_legt_ein_projekt_an(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(konfig)
        ziel = tmp_path / "neu.sopt"
        monkeypatch.setattr(
            qt.QFileDialog,
            "getSaveFileName",
            staticmethod(lambda *a, **k: (str(ziel), "Projekt (*.sopt)")),
        )
        assert fenster._speichern_jetzt() is not False
        assert ziel.is_file()
        assert fenster._projektdatei == ziel
        assert not (konfig.parent / ".sopt_stand.yaml").exists()

    def test_speichern_unter_im_projekt_kopiert_es(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        ziel = tmp_path / "kopie.sopt"
        monkeypatch.setattr(
            qt.QFileDialog,
            "getSaveFileName",
            staticmethod(lambda *a, **k: (str(ziel), "Projekt (*.sopt)")),
        )
        fenster._speichern_unter()
        assert ziel.is_file() and projekt.is_file()
        assert fenster._projektdatei == ziel

    def test_abbruch_im_dateidialog_speichert_nichts(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(konfig)
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", ""))
        )
        assert fenster._speichern_jetzt() is False
        assert fenster._projektdatei is None

    def test_eine_unvollstaendige_aufgabe_wird_nicht_gespeichert(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        texte = _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        import dataclasses

        fenster.konfiguration = dataclasses.replace(fenster.konfiguration, lager=())
        assert fenster._speichern_jetzt() is False
        assert texte


class TestSchliessen:
    def _geaendert(self, fenster, projekt: Path, monkeypatch) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._voxel.setValue(fenster._voxel.value() - 50)
        fenster.show()

    def test_ohne_aenderung_schliesst_es_ohne_frage(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster.show()

        def verboten():
            raise AssertionError("keine Frage ohne Änderung")

        monkeypatch.setattr(fenster, "_frage_ungespeichert", verboten)
        assert fenster.close() is True

    def test_abbrechen_laesst_das_fenster_offen(self, fenster, projekt: Path, monkeypatch) -> None:
        self._geaendert(fenster, projekt, monkeypatch)
        monkeypatch.setattr(fenster, "_frage_ungespeichert", lambda: "abbrechen")
        assert fenster.close() is False
        assert fenster.isVisible()

    def test_verwerfen_schliesst_und_speichert_nicht(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._geaendert(fenster, projekt, monkeypatch)
        monkeypatch.setattr(fenster, "_frage_ungespeichert", lambda: "verwerfen")
        assert fenster.close() is True
        assert pd.lies_projekt(projekt).optimierung.voxelgroesse_mm == pytest.approx(2.0)

    def test_speichern_schreibt_und_schliesst(self, fenster, projekt: Path, monkeypatch) -> None:
        self._geaendert(fenster, projekt, monkeypatch)
        monkeypatch.setattr(fenster, "_frage_ungespeichert", lambda: "speichern")
        assert fenster.close() is True
        assert pd.lies_projekt(projekt).optimierung.voxelgroesse_mm == pytest.approx(1.5)

    def test_ein_gescheitertes_speichern_haelt_das_fenster_offen(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._geaendert(fenster, projekt, monkeypatch)
        monkeypatch.setattr(fenster, "_frage_ungespeichert", lambda: "speichern")
        monkeypatch.setattr(fenster, "_speichern_jetzt", lambda: False)
        assert fenster.close() is False

    def test_das_oeffnen_eines_anderen_projekts_fragt_auch(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._geaendert(fenster, projekt, monkeypatch)
        monkeypatch.setattr(fenster, "_frage_ungespeichert", lambda: "abbrechen")
        zuvor = fenster.konfiguration
        fenster.oeffne(projekt)
        assert fenster.konfiguration is zuvor  # nichts passiert, nichts verloren


class TestZuletzt:
    def test_geoeffnete_projekte_stehen_zuletzt(self, fenster, projekt: Path, monkeypatch) -> None:
        _keine_dialoge(monkeypatch)
        fenster.oeffne(projekt)
        assert fenster._zuletzt()[0] == str(projekt)

    def test_doppelte_werden_zusammengefasst_und_die_liste_ist_begrenzt(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _keine_dialoge(monkeypatch)
        for i in range(12):
            fenster._merke_zuletzt(tmp_path / f"p{i}.sopt")
        fenster._merke_zuletzt(tmp_path / "p3.sopt")
        liste = fenster._zuletzt()
        assert liste[0] == str(tmp_path / "p3.sopt")
        assert len(liste) == len(set(liste)) <= 8

    def test_eine_fehlende_datei_wird_gemeldet_und_entfernt(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        texte = _keine_dialoge(monkeypatch)
        weg = tmp_path / "weg.sopt"
        fenster._merke_zuletzt(weg)
        fenster._oeffne_zuletzt(str(weg))
        assert texte and str(weg) not in fenster._zuletzt()

    def test_das_menue_zeigt_die_liste(self, fenster, tmp_path: Path) -> None:
        fenster._merke_zuletzt(tmp_path / "a.sopt")
        aktionen = [a.text() for a in fenster._zuletzt_menue.actions()]
        assert any("a.sopt" in a for a in aktionen)


class TestLaeufe:
    def test_ein_lauf_im_projekt_geht_in_den_arbeitsordner_der_laeufe(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt import fenster as modul

        _keine_dialoge(monkeypatch)
        aufgerufen: list[dict] = []

        class Attrappe:
            def __init__(self, datei, ziel, **kw):
                aufgerufen.append({"datei": datei, "ziel": ziel, **kw})
                namen = "meldung fortschritt fertig gescheitert voll_reicht_nicht abgelehnt"
                for n in namen.split():
                    setattr(self, n, type("S", (), {"connect": staticmethod(lambda *a: None)})())

            def start(self):
                pass

            def isRunning(self):
                return False

        monkeypatch.setattr(modul, "Laufwerk", Attrappe)
        fenster.oeffne(projekt)
        fenster._generieren()
        # Nicht mehr neben der Datei: Die Läufe stecken in ihr, gerechnet wird im Arbeitsordner.
        assert aufgerufen[0]["ziel"] == pd.ergebnisordner(projekt) / "lauf_001"
        assert aufgerufen[0]["ziel"].parent != projekt.parent
        assert aufgerufen[0].get("ueberschreiben") is False

    def test_geaenderte_einstellungen_werden_vor_dem_lauf_gespeichert(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt import fenster as modul

        _keine_dialoge(monkeypatch)

        class Attrappe:
            def __init__(self, *a, **k):
                namen = "meldung fortschritt fertig gescheitert voll_reicht_nicht abgelehnt"
                for n in namen.split():
                    setattr(self, n, type("S", (), {"connect": staticmethod(lambda *a: None)})())

            def start(self):
                pass

            def isRunning(self):
                return False

        monkeypatch.setattr(modul, "Laufwerk", Attrappe)
        fenster.oeffne(projekt)
        fenster._voxel.setValue(fenster._voxel.value() - 50)
        fenster._generieren()
        assert pd.lies_projekt(projekt).optimierung.voxelgroesse_mm == pytest.approx(1.5)
