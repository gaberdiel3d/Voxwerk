"""Läufe im Fenster: Liste, Ergebnis erneut öffnen, Werte im Lauf, Archiv (P4).

Docs: `docs/archiv/vorschlag_projekt.md`. Offscreen-Qt, Dialoge ersetzt
(wie in `test_ui_projekt.py`).
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from strukturoptimierer.config import projektdatei as pd  # noqa: E402
from strukturoptimierer.config.lesen import mitgelieferte_profile  # noqa: E402


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung, tmp_path: Path):
    from PySide6.QtCore import QSettings

    from strukturoptimierer.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    ordner = tmp_path / "alt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (ordner / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    return pd.packe_projekt(
        tmp_path / "Teil.sopt",
        ordner / "lauf.yaml",
        name="Teil",
        iterationen=None,
        nachrechnung=True,
        nachweis=True,
    )


def _lauf(projekt: Path, nummer: int, urteil: str) -> Path:
    ordner = pd.ergebnisordner(projekt) / f"lauf_{nummer:03d}"
    ordner.mkdir(parents=True)
    (ordner / "status.json").write_text(json.dumps({"urteil": urteil}), encoding="utf-8")
    (ordner / "ergebnis.stl").write_bytes(b"solid x\nendsolid x\n")
    (ordner / "bericht.html").write_text("<html></html>", encoding="utf-8")
    return ordner


def _dialoge(monkeypatch) -> list[str]:
    texte: list[str] = []
    for name in ("information", "critical", "warning"):
        monkeypatch.setattr(
            qt.QMessageBox, name, staticmethod(lambda *a, **k: texte.append(str(a[2])))
        )
    monkeypatch.setattr(
        qt.QMessageBox,
        "question",
        staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.No),
    )
    return texte


class TestLaufDialog:
    def test_zeigt_die_laeufe(self, anwendung, projekt: Path) -> None:
        from strukturoptimierer.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "beanstandet")
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        assert dialog.tabelle.rowCount() == 2
        assert dialog.tabelle.item(0, 0).text() == "lauf_001"
        assert "bestanden" in dialog.tabelle.item(0, 2).text()
        assert "beanstandet" in dialog.tabelle.item(1, 2).text()

    def test_ohne_laeufe_sind_die_knoepfe_aus(self, anwendung) -> None:
        from strukturoptimierer.ui.qt.laufdialog import LaufDialog

        dialog = LaufDialog([])
        assert dialog.tabelle.rowCount() == 0
        assert not dialog.knopf_ergebnis.isEnabled()
        assert not dialog.knopf_bericht.isEnabled()

    def test_die_auswahl_sendet_den_ordner(self, anwendung, projekt: Path) -> None:
        from strukturoptimierer.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "bestanden")
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        gesendet: list[Path] = []
        dialog.ergebnis_oeffnen.connect(gesendet.append)
        dialog.tabelle.selectRow(1)
        dialog.knopf_ergebnis.click()
        assert gesendet == [pd.ergebnisordner(projekt) / "lauf_002"]

    def test_ein_lauf_ohne_ergebnis_hat_keinen_ergebnisknopf(
        self, anwendung, projekt: Path
    ) -> None:
        from strukturoptimierer.ui.qt.laufdialog import LaufDialog

        ordner = _lauf(projekt, 1, "bestanden")
        (ordner / "ergebnis.stl").unlink()
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        assert not dialog.knopf_ergebnis.isEnabled()
        assert dialog.knopf_bericht.isEnabled()


class TestImFenster:
    def test_der_menuepunkt_gibt_es_nur_im_projekt(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        assert not fenster._laeufe_aktion.isEnabled()
        fenster.oeffne(projekt)
        assert fenster._laeufe_aktion.isEnabled()

    def test_ein_lauf_schreibt_die_werte_in_seinen_ordner(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        lauf = _lauf(projekt, 1, "bestanden")
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        fenster._lauf_fertig(0, str(lauf))
        assert (lauf / "werte" / "maschine.yaml").is_file()
        assert (lauf / "werte" / "optimierung.yaml").is_file()

    def test_ein_fertiger_lauf_steckt_danach_in_der_projektdatei(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        """Die Läufe gehören in die Datei, nicht neben sie (14.11.2026)."""
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        lauf = _lauf(projekt, 1, "bestanden")
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        fenster._lauf_fertig(0, str(lauf))
        with zipfile.ZipFile(projekt) as z:
            namen = set(z.namelist())
        assert "ergebnisse/lauf_001/ergebnis.stl" in namen
        assert "ergebnisse/lauf_001/werte/maschine.yaml" in namen  # auch die Werte des Laufs

    def test_speichern_unter_nimmt_die_laeufe_mit(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        lauf = _lauf(projekt, 1, "bestanden")
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        fenster._lauf_fertig(0, str(lauf))
        neu = tmp_path / "Kopie.sopt"
        assert fenster._speichere_projekt(neu)
        with zipfile.ZipFile(neu) as z:
            assert "ergebnisse/lauf_001/ergebnis.stl" in z.namelist()
        with zipfile.ZipFile(projekt) as z:  # die alte Datei behält ihren Lauf
            assert "ergebnisse/lauf_001/ergebnis.stl" in z.namelist()

    def test_speichern_im_projekt_verliert_keinen_lauf(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        lauf = _lauf(projekt, 1, "bestanden")
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        fenster._lauf_fertig(0, str(lauf))
        assert fenster._speichere_projekt(projekt)  # Strg+S packt die Datei neu
        with zipfile.ZipFile(projekt) as z:
            assert "ergebnisse/lauf_001/ergebnis.stl" in z.namelist()

    def test_ohne_projekt_entsteht_kein_werteordner(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        lauf = tmp_path / "ergebnis"
        lauf.mkdir()
        (lauf / "ergebnis.stl").write_bytes(b"solid x\nendsolid x\n")
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        fenster._lauf_fertig(0, str(lauf))
        assert not (lauf / "werte").exists()

    def test_ein_lauf_oeffnen_zeigt_sein_ergebnis(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        lauf = _lauf(projekt, 1, "bestanden")
        gezeigt: list[str] = []
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: gezeigt.append(name))
        fenster._zeige_ergebnis(lauf)
        assert fenster._ergebnisnetz == lauf / "ergebnis.stl"
        assert "Ergebnis" in gezeigt

    def test_das_archiv_mit_und_ohne_ergebnisse(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)  # die Frage "Ergebnisse mitpacken?" antwortet mit Nein
        fenster.oeffne(projekt)
        _lauf(projekt, 1, "bestanden")
        ziel = tmp_path / "paket.zip"
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        fenster._archiv_exportieren()
        with zipfile.ZipFile(ziel) as z:
            assert z.namelist() == ["Teil.sopt"]

    def test_das_archiv_mit_ergebnissen(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        monkeypatch.setattr(
            qt.QMessageBox,
            "question",
            staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.Yes),
        )
        fenster.oeffne(projekt)
        _lauf(projekt, 1, "bestanden")
        ziel = tmp_path / "paket.zip"
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        fenster._archiv_exportieren()
        with zipfile.ZipFile(ziel) as z:
            assert any("lauf_001" in n for n in z.namelist())

    def test_das_archiv_vor_dem_speichern_speichert_zuerst(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        fenster._voxel.setValue(fenster._voxel.value() - 50)
        ziel = tmp_path / "paket.zip"
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        fenster._archiv_exportieren()
        assert not fenster._geaendert
        assert pd.lies_projekt(projekt).optimierung.voxelgroesse_mm == pytest.approx(1.5)

    def test_ein_abbruch_im_dateidialog_packt_nichts(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", ""))
        )
        fenster._archiv_exportieren()
        assert not list(tmp_path.glob("*.zip"))


class TestBeimOeffnenDasLetzteErgebnis:
    """Ein Projekt mit Lauf zeigt dessen Ergebnis gleich beim Öffnen (Nutzer, 09.11.2026)."""

    def _vorbereiten(self, fenster, monkeypatch) -> list[str]:
        _dialoge(monkeypatch)
        gezeigt: list[str] = []
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: gezeigt.append(name))
        return gezeigt

    def test_der_letzte_lauf_mit_ergebnis_wird_gezeigt(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        gezeigt = self._vorbereiten(fenster, monkeypatch)
        _lauf(projekt, 1, "bestanden")
        zweiter = _lauf(projekt, 2, "bestanden")
        fenster.oeffne(projekt)
        assert fenster._ergebnisnetz == zweiter / "ergebnis.stl"
        assert "Ergebnis" in gezeigt

    def test_ein_lauf_ohne_ergebnis_wird_uebersprungen(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._vorbereiten(fenster, monkeypatch)
        erster = _lauf(projekt, 1, "bestanden")
        zweiter = _lauf(projekt, 2, "bestanden")
        (zweiter / "ergebnis.stl").unlink()
        fenster.oeffne(projekt)
        assert fenster._ergebnisnetz == erster / "ergebnis.stl"

    def test_ohne_lauf_wird_nichts_gezeigt(self, fenster, projekt: Path, monkeypatch) -> None:
        gezeigt = self._vorbereiten(fenster, monkeypatch)
        fenster.oeffne(projekt)
        assert fenster._ergebnisnetz is None
        assert "Ergebnis" not in gezeigt

    def test_scheitert_das_zeigen_ist_das_projekt_trotzdem_offen(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._vorbereiten(fenster, monkeypatch)
        _lauf(projekt, 1, "bestanden")

        def kaputt(ordner):
            raise ValueError("Ergebnis nicht lesbar (Probe)")

        monkeypatch.setattr(fenster, "_zeige_ergebnis", kaputt)
        fenster.oeffne(projekt)
        assert fenster.konfiguration is not None
        assert fenster._projektdatei == projekt

    def test_nach_dem_oeffnen_ist_das_projekt_nicht_veraendert(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._vorbereiten(fenster, monkeypatch)
        _lauf(projekt, 1, "bestanden")
        fenster.oeffne(projekt)
        assert not fenster._geaendert

    def test_eine_aenderung_beim_oeffnen_bleibt_erhalten(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        """Wählt der Nutzer bei Abweichungen die Werte der Bibliothek, ist das Projekt geändert;
        das Zeigen des Ergebnisses darf das nicht zurücknehmen (Fehler beim ersten Wurf)."""
        self._vorbereiten(fenster, monkeypatch)
        _lauf(projekt, 1, "bestanden")

        def abweichung(daten):
            fenster._geaendert = True

        monkeypatch.setattr(fenster, "_behandle_abweichungen", abweichung)
        fenster.oeffne(projekt)
        assert fenster._geaendert is True
        assert fenster._ergebnisnetz is not None

    def test_scheitert_das_zeigen_steht_ein_grund_in_der_statuszeile(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._vorbereiten(fenster, monkeypatch)
        _lauf(projekt, 1, "bestanden")

        def kaputt(ordner):
            raise ValueError("Ergebnis nicht lesbar (Probe)")

        monkeypatch.setattr(fenster, "_zeige_ergebnis", kaputt)
        fenster.oeffne(projekt)
        assert "nicht lesbar" in fenster.statusBar().currentMessage()
