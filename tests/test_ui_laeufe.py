# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402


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


def _dialoge_texte(monkeypatch) -> list[str]:
    return _dialoge(monkeypatch)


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
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "beanstandet")
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        assert dialog.tabelle.rowCount() == 2
        assert dialog.tabelle.item(0, 0).text() == "lauf_001"
        assert "bestanden" in dialog.tabelle.item(0, 2).text()
        assert "beanstandet" in dialog.tabelle.item(1, 2).text()

    def test_ohne_laeufe_sind_die_knoepfe_aus(self, anwendung) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        dialog = LaufDialog([])
        assert dialog.tabelle.rowCount() == 0
        assert not dialog.knopf_ergebnis.isEnabled()
        assert not dialog.knopf_bericht.isEnabled()

    def test_die_auswahl_sendet_den_ordner(self, anwendung, projekt: Path) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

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
        from voxwerk.ui.qt.laufdialog import LaufDialog

        ordner = _lauf(projekt, 1, "bestanden")
        (ordner / "ergebnis.stl").unlink()
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        assert not dialog.knopf_ergebnis.isEnabled()
        assert dialog.knopf_bericht.isEnabled()

    def test_der_loeschknopf_ist_nur_mit_auswahl_an(self, anwendung, projekt: Path) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.clearSelection()
        dialog._auswahl_geaendert()
        assert not dialog.knopf_loeschen.isEnabled()
        dialog.tabelle.selectRow(0)
        assert dialog.knopf_loeschen.isEnabled()

    def test_ohne_ja_wird_nichts_geloescht(self, anwendung, projekt: Path, monkeypatch) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        _dialoge(monkeypatch)  # "question" antwortet Nein
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        dialog.knopf_loeschen.click()
        assert dialog.zu_loeschen is None

    def test_mit_ja_wird_der_lauf_zum_loeschen_gemeldet(
        self, anwendung, projekt: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        lauf2 = _lauf(projekt, 2, "bestanden")
        monkeypatch.setattr(
            qt.QMessageBox,
            "question",
            staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.Yes),
        )
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(1)
        dialog.knopf_loeschen.click()
        assert dialog.zu_loeschen == lauf2
        assert dialog.result() == qt.QDialog.DialogCode.Accepted  # der Dialog schließt sich

    def test_die_rueckfrage_nennt_den_lauf_und_dass_es_endgueltig_ist(
        self, anwendung, projekt: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 3, "beanstandet")
        fragen: list[str] = []

        def frage(*a, **k):
            fragen.append(str(a[2]))
            return qt.QMessageBox.StandardButton.No

        monkeypatch.setattr(qt.QMessageBox, "question", staticmethod(frage))
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        dialog.knopf_loeschen.click()
        assert "lauf_003" in fragen[0]
        assert "endgültig" in fragen[0]

    def test_die_rueckfrage_hat_nein_als_vorauswahl(self, anwendung, projekt: Path, monkeypatch):
        """Audit B29 (04.12.2026): Mit „Ja“ vorausgewählt löschte ein versehentliches Enter."""
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        gefragt: list = []

        def frage(*a, **k):
            gefragt.append((a, k))
            return qt.QMessageBox.StandardButton.No

        monkeypatch.setattr(qt.QMessageBox, "question", staticmethod(frage))
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        dialog.knopf_loeschen.click()
        a, k = gefragt[0]
        vorauswahl = k.get("defaultButton", a[4] if len(a) > 4 else None)
        assert vorauswahl == qt.QMessageBox.StandardButton.No

    def test_die_rueckfrage_warnt_vor_einem_step_export_im_lauf(
        self, anwendung, projekt: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        ordner = _lauf(projekt, 1, "bestanden")
        (ordner / "ergebnis.step").write_bytes(b"step")
        fragen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "question",
            staticmethod(
                lambda *a, **k: (fragen.append(str(a[2])), qt.QMessageBox.StandardButton.No)[1]
            ),
        )
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        dialog.knopf_loeschen.click()
        assert "STEP" in fragen[0]

    def test_ohne_step_export_keine_step_warnung(
        self, anwendung, projekt: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt.laufdialog import LaufDialog

        _lauf(projekt, 1, "bestanden")
        fragen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "question",
            staticmethod(
                lambda *a, **k: (fragen.append(str(a[2])), qt.QMessageBox.StandardButton.No)[1]
            ),
        )
        dialog = LaufDialog(pd.lies_laeufe(projekt))
        dialog.tabelle.selectRow(0)
        dialog.knopf_loeschen.click()
        assert "STEP" not in fragen[0]


class TestLoeschenImFenster:
    def _aufbau(self, fenster, projekt: Path, monkeypatch) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(projekt)

    def _mit_dialogfolge(self, monkeypatch, loesche: list[Path | None]):
        """Ersetzt den Dialog: Er meldet nacheinander diese Läufe zum Löschen (None = schließen)."""
        from voxwerk.ui.qt import fenster as modul

        gesehen: list[list[int]] = []
        folge = list(loesche)

        class Attrappe:
            umbenannt = False

            def __init__(self, laeufe, eltern=None):
                gesehen.append([x.nummer for x in laeufe])
                self.zu_loeschen = folge.pop(0) if folge else None
                for n in ("ergebnis_oeffnen", "bericht_oeffnen", "step_exportieren"):
                    setattr(self, n, type("S", (), {"connect": staticmethod(lambda *a: None)})())

            def exec(self):
                return 0

        monkeypatch.setattr(modul, "LaufDialog", Attrappe)
        return gesehen

    def test_der_lauf_ist_danach_aus_der_projektdatei_weg_und_der_dialog_kommt_wieder(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._aufbau(fenster, projekt, monkeypatch)
        _lauf(projekt, 1, "bestanden")
        _lauf(projekt, 2, "bestanden")
        pd.uebernimm_laeufe(projekt)
        gesehen = self._mit_dialogfolge(monkeypatch, [pd.ergebnisordner(projekt) / "lauf_001"])
        fenster._laeufe_zeigen()
        assert gesehen == [[1, 2], [2]]  # erst beide, nach dem Löschen nur noch lauf_002
        with zipfile.ZipFile(projekt) as z:
            namen = z.namelist()
        assert not any(n.startswith("ergebnisse/lauf_001/") for n in namen)
        assert "ergebnisse/lauf_002/ergebnis.stl" in namen

    def test_ein_gerade_angezeigtes_ergebnis_wird_danach_nicht_mehr_gezeigt(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._aufbau(fenster, projekt, monkeypatch)
        lauf = _lauf(projekt, 1, "bestanden")
        pd.uebernimm_laeufe(projekt)
        fenster._ergebnisnetz = lauf / "ergebnis.stl"
        fenster._ergebnisnetz_optimiert = lauf / "ergebnis_optimiert.stl"
        self._mit_dialogfolge(monkeypatch, [lauf])
        fenster._laeufe_zeigen()
        assert fenster._ergebnisnetz is None
        assert fenster._ergebnisnetz_optimiert is None

    def test_ein_anderes_angezeigtes_ergebnis_bleibt(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._aufbau(fenster, projekt, monkeypatch)
        lauf1 = _lauf(projekt, 1, "bestanden")
        lauf2 = _lauf(projekt, 2, "bestanden")
        pd.uebernimm_laeufe(projekt)
        fenster._ergebnisnetz = lauf2 / "ergebnis.stl"
        self._mit_dialogfolge(monkeypatch, [lauf1])
        fenster._laeufe_zeigen()
        assert fenster._ergebnisnetz == lauf2 / "ergebnis.stl"

    def test_ein_fehler_beim_loeschen_wird_gesagt_und_laesst_den_lauf_stehen(
        self, fenster, projekt: Path, monkeypatch
    ) -> None:
        self._aufbau(fenster, projekt, monkeypatch)
        texte = _dialoge_texte(monkeypatch)  # nach dem Aufbau, der die Dialoge selbst ersetzt
        lauf = _lauf(projekt, 1, "bestanden")
        pd.uebernimm_laeufe(projekt)

        def kaputt(*a, **k):
            raise OSError("Platte voll (Probe)")

        monkeypatch.setattr(pd, "loesche_lauf", kaputt)
        self._mit_dialogfolge(monkeypatch, [lauf])
        fenster._laeufe_zeigen()
        assert any("Platte voll" in t for t in texte)
        assert [x.nummer for x in pd.lies_laeufe(projekt)] == [1]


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

    def _ohne_projekt(self, fenster, projekt: Path, monkeypatch) -> Path:
        """Eine Aufgabe, die noch keine Projektdatei hat; gibt ihren Ordner zurück."""
        _dialoge(monkeypatch)
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: None)
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        ordner = projekt.parent / "alt"
        fenster.oeffne(ordner / "lauf.yaml")
        assert fenster._projektdatei is None
        return ordner

    def _gerechnet(self, ordner: Path, inhalt: bytes = b"solid x\nendsolid x\n") -> Path:
        ordner.mkdir(parents=True, exist_ok=True)
        (ordner / "ergebnis.stl").write_bytes(inhalt)
        (ordner / "status.json").write_text('{"urteil": "bestanden"}', encoding="utf-8")
        return ordner

    def _speichere_als(self, fenster, ziel: Path, monkeypatch) -> None:
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        assert fenster._speichern_jetzt()

    def test_das_erste_speichern_nimmt_das_ergebnis_mit(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        """Meldung aus dem Discord, 01.01.2027: Nach dem Speichern war das Ergebnis weg."""
        ordner = self._ohne_projekt(fenster, projekt, monkeypatch)
        fenster._lauf_fertig(0, str(self._gerechnet(ordner / "ergebnis")))
        ziel = tmp_path / "Neu.sopt"
        self._speichere_als(fenster, ziel, monkeypatch)
        with zipfile.ZipFile(ziel) as z:
            assert "ergebnisse/lauf_001/ergebnis.stl" in z.namelist()
        assert fenster._projektdatei == ziel
        assert fenster._ergebnisnetz == pd.ergebnisordner(ziel) / "lauf_001" / "ergebnis.stl"
        fenster._speichern_jetzt()  # noch einmal: kein zweiter Lauf
        assert [x.nummer for x in pd.lies_laeufe(ziel)] == [1]

    def test_ein_fremder_alter_lauf_im_ordner_kommt_nicht_mit(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        ordner = self._ohne_projekt(fenster, projekt, monkeypatch)
        self._gerechnet(ordner / "ergebnis")  # liegt da, gehört aber nicht zu diesem Fenster
        self._speichere_als(fenster, tmp_path / "Neu.sopt", monkeypatch)
        assert pd.lies_laeufe(tmp_path / "Neu.sopt") == []

    def test_ein_anderes_bauteil_bekommt_den_lauf_nicht(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        ordner = self._ohne_projekt(fenster, projekt, monkeypatch)
        fenster._lauf_fertig(0, str(self._gerechnet(ordner / "ergebnis")))
        fenster._geaendert = False
        fenster.oeffne(ordner / "lauf.yaml")
        self._speichere_als(fenster, tmp_path / "Neu.sopt", monkeypatch)
        assert pd.lies_laeufe(tmp_path / "Neu.sopt") == []

    def test_mehrere_laeufe_kommen_mit_und_der_gezeigte_bleibt_sichtbar(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        """Runden von „So leicht wie möglich“; gezeigt wird die beste, nicht die letzte."""
        wurzel = self._ohne_projekt(fenster, projekt, monkeypatch) / "ergebnis"
        runden = [
            self._gerechnet(wurzel / f"runde_{n}", f"solid r{n}\nendsolid r{n}\n".encode())
            for n in (1, 2, 3)
        ]
        self._gerechnet(wurzel, b"solid einzeln\nendsolid einzeln\n")
        fenster._uebernimm_in_projekt(runden)
        fenster._uebernimm_in_projekt([wurzel])
        fenster._zeige_ergebnis(runden[1])
        ziel = tmp_path / "Neu.sopt"
        self._speichere_als(fenster, ziel, monkeypatch)
        laeufe = pd.lies_laeufe(ziel)
        assert len(laeufe) == 4
        assert b"r2" in Path(fenster._ergebnisnetz).read_bytes()
        assert not any((x.ordner / "runde_1").exists() for x in laeufe)

    def test_ein_neuer_lauf_ersetzt_den_alten_im_selben_ordner(
        self, fenster, projekt: Path, tmp_path: Path, monkeypatch
    ) -> None:
        ordner = self._ohne_projekt(fenster, projekt, monkeypatch)
        for _ in range(2):
            fenster._lauf_fertig(0, str(self._gerechnet(ordner / "ergebnis")))
        self._speichere_als(fenster, tmp_path / "Neu.sopt", monkeypatch)
        assert len(pd.lies_laeufe(tmp_path / "Neu.sopt")) == 1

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
