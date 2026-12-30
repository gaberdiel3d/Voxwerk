# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bibliotheken im Fenster, Wahl bei Abweichungen, Bauteil ersetzen (P3).

Docs: `docs/archiv/vorschlag_projekt.md`. Die Methoden des Fensters werden direkt aufgerufen,
Dialoge ersetzt (wie in `test_ui_projekt.py`). Geprüft wird:

* **Maschine** und **Optimierung** lassen sich als Bibliothekseintrag speichern, wählen, löschen;
* die Einstellungen der Optimierung (Iterationsgrenze, Nachrechnung, Nachweis) stehen im Fenster,
  gehen in die Projektdatei und in den Lauf;
* beim Öffnen fragt das Fenster bei jeder Abweichung von der Bibliothek, was gelten soll:
  Projektwerte behalten, Werte der Bibliothek übernehmen oder als neuen Eintrag speichern;
* **Bauteil ersetzen** tauscht das eingebettete Bauteil aus; passt die Aufgabe nicht mehr, bleibt
  alles beim Alten.
"""

from __future__ import annotations

import dataclasses
import shutil
from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from voxwerk.config import bibliothek as bib  # noqa: E402
from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import (  # noqa: E402
    lies_konfiguration,
    mitgelieferte_profile,
)
from voxwerk.config.material import lies_profil, schreibe_profil  # noqa: E402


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


def _packe(konfig: Path, tmp_path: Path, **kw) -> Path:
    return pd.packe_projekt(
        tmp_path / "p.sopt",
        konfig,
        name="p",
        iterationen=kw.pop("iterationen", None),
        nachrechnung=kw.pop("nachrechnung", True),
        nachweis=kw.pop("nachweis", True),
        **kw,
    )


def _ohne_dialoge(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    texte: list[str] = []
    for name in ("information", "critical", "warning"):
        monkeypatch.setattr(
            qt.QMessageBox, name, staticmethod(lambda *a, **k: texte.append(str(a[2])))
        )
    monkeypatch.setattr(
        qt.QMessageBox,
        "question",
        staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.Yes),
    )
    return texte


def _name_eingeben(monkeypatch: pytest.MonkeyPatch, name: str, ok: bool = True) -> None:
    monkeypatch.setattr(qt.QInputDialog, "getText", staticmethod(lambda *a, **k: (name, ok)))


def _offen(fenster, konfig: Path, tmp_path: Path, monkeypatch, **kw) -> Path:
    _ohne_dialoge(monkeypatch)
    projekt = _packe(konfig, tmp_path, **kw)
    fenster.oeffne(projekt)
    return projekt


class TestMaschine:
    def test_speichern_legt_einen_eintrag_an(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        _name_eingeben(monkeypatch, "Prusa MK4")
        fenster._maschine_speichern()
        assert "Prusa MK4" in bib.liste_eintraege(bib.ART_MASCHINE)
        assert bib.lies_maschine("Prusa MK4") == fenster.aktuelle_konfiguration().drucker
        assert fenster._maschine_name == "Prusa MK4"
        assert fenster._druckerprofil.currentText() == "Prusa MK4"
        assert fenster._geaendert

    def test_abbruch_speichert_nichts(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        _name_eingeben(monkeypatch, "X", ok=False)
        fenster._maschine_speichern()
        assert bib.liste_eintraege(bib.ART_MASCHINE) == ()

    def test_ein_ungueltiger_name_wird_gemeldet(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        texte = _ohne_dialoge(monkeypatch)
        fenster.oeffne(_packe(konfig, tmp_path))
        _name_eingeben(monkeypatch, "../boese")
        fenster._maschine_speichern()
        assert texte and bib.liste_eintraege(bib.ART_MASCHINE) == ()

    def test_waehlen_setzt_die_felder_und_den_namen(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        original = lies_konfiguration(konfig).drucker
        bib.schreibe_maschine("Langsam", dataclasses.replace(original, schichthoehe_mm=0.3))
        _offen(fenster, konfig, tmp_path, monkeypatch)
        assert "Langsam" in [
            fenster._druckerprofil.itemText(i) for i in range(fenster._druckerprofil.count())
        ]
        fenster._druckerprofil.setCurrentText("Langsam")
        assert fenster._schichthoehe.intern() == pytest.approx(0.3)
        assert fenster._maschine_name == "Langsam"
        assert fenster._geaendert

    def test_loeschen(self, fenster, konfig: Path, tmp_path: Path, monkeypatch) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        _name_eingeben(monkeypatch, "Weg")
        fenster._maschine_speichern()
        fenster._maschine_loeschen()
        assert bib.liste_eintraege(bib.ART_MASCHINE) == ()
        assert fenster._maschine_name is None

    def test_loeschen_ohne_gewaehlten_eintrag_tut_nichts(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._maschine_loeschen()  # nichts gewaehlt: kein Fehler


class TestOptimierung:
    def test_speichern_und_waehlen(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._voxel.setValue(150)
        fenster._reduktion.setValue(40)
        fenster._iterationen.setValue(70)
        fenster._nachweis_an.setChecked(False)
        _name_eingeben(monkeypatch, "Grob")
        fenster._optimierung_speichern()
        eintrag = bib.lies_optimierung("Grob")
        assert eintrag == bib.Optimierungsvorgaben(
            1.5, "prozent", 40.0, 70, True, False, 10, feldglaettung_voxel=1.5
        )

        fenster._voxel.setValue(200)
        fenster._reduktion.setValue(60)
        fenster._iterationen.setValue(0)
        fenster._nachweis_an.setChecked(True)
        fenster._optimierungswahl.setCurrentIndex(0)  # erst woandershin, damit "Grob" wieder wirkt
        fenster._optimierungswahl.setCurrentText("Grob")
        assert fenster._voxel.value() == 150
        assert fenster._reduktion.value() == 40
        assert fenster._iterationen.value() == 70
        assert fenster._nachweis_an.isChecked() is False
        assert fenster._optimierung_name == "Grob"

    def test_loeschen(self, fenster, konfig: Path, tmp_path: Path, monkeypatch) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        _name_eingeben(monkeypatch, "Weg")
        fenster._optimierung_speichern()
        fenster._optimierung_loeschen()
        assert bib.liste_eintraege(bib.ART_OPTIMIERUNG) == ()
        assert fenster._optimierung_name is None

    def test_die_einstellungen_stehen_nach_dem_oeffnen_im_fenster(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(
            fenster,
            konfig,
            tmp_path,
            monkeypatch,
            iterationen=40,
            nachweis=False,
            nachrechnung=False,
        )
        assert fenster._iterationen.value() == 40
        assert fenster._nachweis_an.isChecked() is False
        assert fenster._nachrechnung_an.isChecked() is False

    def test_die_einstellungen_gehen_ins_projekt(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt = _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._iterationen.setValue(25)
        fenster._nachrechnung_an.setChecked(False)
        assert fenster._geaendert
        fenster._speichern_jetzt()
        o = pd.lies_projekt(projekt).optimierung
        assert o.iterationen == 25 and o.nachrechnung is False and o.nachweis is True

    def test_die_einstellungen_gehen_in_den_lauf(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt import fenster as modul

        aufgerufen: list[dict] = []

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

        monkeypatch.setattr(modul, "Laufwerk", Attrappe)
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._iterationen.setValue(30)
        fenster._nachweis_an.setChecked(False)
        fenster._nachrechnung_an.setChecked(False)
        fenster._generieren()
        assert aufgerufen[0]["iterationen"] == 30
        assert aufgerufen[0]["kein_nachweis"] is True
        assert "keine_nachrechnung" not in aufgerufen[0]  # seit 18.12.2026 eine Rückfrage danach

    def test_null_iterationen_heisst_voreinstellung(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt = _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._iterationen.setValue(0)
        fenster._aenderung()
        fenster._speichern_jetzt()
        assert pd.lies_projekt(projekt).optimierung.iterationen is None


class TestAbweichungen:
    def _projekt_mit_maschine(self, konfig: Path, tmp_path: Path) -> tuple[Path, object]:
        original = lies_konfiguration(konfig).drucker
        bib.schreibe_maschine("Prusa", original)
        projekt = _packe(konfig, tmp_path, maschine_name="Prusa")
        bib.schreibe_maschine("Prusa", dataclasses.replace(original, schichthoehe_mm=0.3))
        return projekt, original

    def test_behalten_laesst_die_projektwerte(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt, original = self._projekt_mit_maschine(konfig, tmp_path)
        _ohne_dialoge(monkeypatch)
        monkeypatch.setattr(fenster, "_frage_abweichung", lambda v: "behalten")
        fenster.oeffne(projekt)
        assert fenster._schichthoehe.intern() == pytest.approx(original.schichthoehe_mm)
        assert fenster._geaendert is False

    def test_bibliothek_uebernimmt_die_werte(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt, _ = self._projekt_mit_maschine(konfig, tmp_path)
        _ohne_dialoge(monkeypatch)
        monkeypatch.setattr(fenster, "_frage_abweichung", lambda v: "bibliothek")
        fenster.oeffne(projekt)
        assert fenster._schichthoehe.intern() == pytest.approx(0.3)
        assert fenster._maschine_name == "Prusa"
        assert fenster._geaendert is True

    def test_speichern_legt_einen_neuen_eintrag_an(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt, original = self._projekt_mit_maschine(konfig, tmp_path)
        _ohne_dialoge(monkeypatch)
        monkeypatch.setattr(fenster, "_frage_abweichung", lambda v: "speichern")
        _name_eingeben(monkeypatch, "Prusa alt")
        fenster.oeffne(projekt)
        gespeichert = bib.lies_maschine("Prusa alt")
        assert gespeichert == dataclasses.replace(
            original, haken_fehlten=False, mindestdicke_haken_fehlte=False
        )
        assert fenster._maschine_name == "Prusa alt"
        assert bib.lies_maschine("Prusa").schichthoehe_mm == pytest.approx(0.3)  # unberuehrt

    def test_ein_fehlender_eintrag_kann_uebernommen_werden(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt = _packe(konfig, tmp_path, maschine_name="Nirgends")
        _ohne_dialoge(monkeypatch)
        gefragt: list[str] = []
        monkeypatch.setattr(
            fenster, "_frage_abweichung", lambda v: gefragt.append(v.status) or "speichern"
        )
        _name_eingeben(monkeypatch, "Nirgends")
        fenster.oeffne(projekt)
        assert gefragt == [pd.FEHLT]
        assert "Nirgends" in bib.liste_eintraege(bib.ART_MASCHINE)

    def test_gleiche_werte_fragen_nicht(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        bib.schreibe_maschine("Prusa", lies_konfiguration(konfig).drucker)
        projekt = _packe(konfig, tmp_path, maschine_name="Prusa")
        _ohne_dialoge(monkeypatch)

        def verboten(v):
            raise AssertionError("bei gleichen Werten gibt es nichts zu fragen")

        monkeypatch.setattr(fenster, "_frage_abweichung", verboten)
        fenster.oeffne(projekt)

    def test_material_aus_der_bibliothek(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        profil = lies_profil(konfig.parent / "materials" / "pla_basic.yaml")
        ordner = tmp_path / "bibliothek" / "materials"
        ordner.mkdir(parents=True)
        schreibe_profil(ordner / "pla_basic.yaml", profil)
        projekt = _packe(konfig, tmp_path)
        schreibe_profil(
            ordner / "pla_basic.yaml", dataclasses.replace(profil, sicherheitsfaktor=3.5)
        )
        _ohne_dialoge(monkeypatch)
        monkeypatch.setattr(fenster, "_frage_abweichung", lambda v: "bibliothek")
        fenster.oeffne(projekt)
        assert fenster.konfiguration.material.sicherheitsfaktor == pytest.approx(3.5)

    def test_die_frage_nennt_die_abweichung(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt, _ = self._projekt_mit_maschine(konfig, tmp_path)
        _ohne_dialoge(monkeypatch)
        gesehen: list[object] = []

        def frage(v):
            gesehen.append(v)
            return "behalten"

        monkeypatch.setattr(fenster, "_frage_abweichung", frage)
        fenster.oeffne(projekt)
        v = gesehen[0]
        assert v.art == bib.ART_MASCHINE and [a.feld for a in v.abweichungen] == ["Schichthöhe"]


class TestBauteilErsetzen:
    def _neues_bauteil(self, pfad: Path, extents=(24.0, 12.0, 6.0)) -> Path:
        netz = trimesh.creation.box(extents=extents)
        netz.apply_translation([e / 2 for e in extents])
        netz.export(pfad)
        return pfad

    def _waehle(self, monkeypatch, pfad: Path) -> None:
        monkeypatch.setattr(
            qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(pfad), ""))
        )
        monkeypatch.setattr(
            qt.QInputDialog,
            "getItem",
            staticmethod(
                lambda _e, _t, _x, items, *a, **k: ("mm" if "mm" in items else items[0], True)
            ),
        )

    def test_ersetzt_das_bauteil_im_projekt(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt = _offen(fenster, konfig, tmp_path, monkeypatch)
        neu = self._neues_bauteil(tmp_path / "neu.stl", (24.0, 12.0, 8.0))
        self._waehle(monkeypatch, neu)
        fenster._bauteil_ersetzen()
        assert fenster.konfiguration.bauraum_datei.name == "neu.stl"
        assert fenster._geaendert
        fenster._speichern_jetzt()
        dateien = pd.lies_projekt(projekt).dateien
        assert "bauteil/neu.stl" in dateien and "bauteil/bauteil.stl" not in dateien

    def test_passt_die_aufgabe_nicht_mehr_bleibt_alles_beim_alten(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        zuvor = fenster.konfiguration.bauraum_datei
        klein = self._neues_bauteil(tmp_path / "klein.stl", (4.0, 4.0, 4.0))
        self._waehle(monkeypatch, klein)
        texte = _ohne_dialoge(monkeypatch)
        fenster._bauteil_ersetzen()
        assert texte
        assert fenster.konfiguration.bauraum_datei == zuvor
        assert not (zuvor.parent / "klein.stl").exists()

    def test_abbruch_im_dateidialog(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        zuvor = fenster.konfiguration.bauraum_datei
        monkeypatch.setattr(
            qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", ""))
        )
        fenster._bauteil_ersetzen()
        assert fenster.konfiguration.bauraum_datei == zuvor and not fenster._geaendert


class TestGlaettungInDerBibliothekImFenster:
    def test_speichern_und_waehlen_nimmt_die_glaettung_mit(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._glaettung.setValue(25)
        _name_eingeben(monkeypatch, "Weich")
        fenster._optimierung_speichern()
        assert bib.lies_optimierung("Weich").glaettungsschritte == 25

        fenster._glaettung.setValue(3)
        fenster._optimierungswahl.setCurrentIndex(0)
        fenster._optimierungswahl.setCurrentText("Weich")
        assert fenster._glaettung.value() == 25

    def test_eine_zeile_ohne_angabe_setzt_die_voreinstellung(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        bib.schreibe_optimierung(
            "Alt", bib.Optimierungsvorgaben(1.0, "prozent", 50.0, None, True, True)
        )
        fenster._fuelle_bibliothekslisten()
        fenster._glaettung.setValue(30)
        fenster._optimierungswahl.setCurrentText("Alt")
        assert fenster._glaettung.value() == 10

    def test_beim_oeffnen_uebernimmt_die_bibliothek_auch_die_glaettung(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        """Nur die Glättung weicht ab: Ihre Übernahme muss das Projekt als geändert melden."""
        original = bib.Optimierungsvorgaben(
            lies_konfiguration(konfig).voxelgroesse_mm, "prozent", 50.0, None, True, True, 10
        )
        bib.schreibe_optimierung("Weich", original)
        projekt = _packe(konfig, tmp_path, optimierung_name="Weich")
        bib.schreibe_optimierung("Weich", dataclasses.replace(original, glaettungsschritte=25))
        _ohne_dialoge(monkeypatch)
        monkeypatch.setattr(fenster, "_frage_abweichung", lambda v: "bibliothek")
        fenster.oeffne(projekt)
        assert fenster._glaettung.value() == 25
        assert fenster._geaendert is True


class TestSpannungAmOriginal:
    """Der Schalter „Spannung am Original“ und der Menütext des Modus."""

    def test_der_modus_heisst_anisotrop_mit_fdm_3d_druck(self, fenster) -> None:
        texte = [fenster._modus.itemText(i) for i in range(fenster._modus.count())]
        assert texte[0] == "Anisotrop (FDM-3D-Druck)"
        assert fenster._modus.itemData(0) == "fdm"  # die Kennung ändert sich nicht
        assert fenster._modus.itemData(1) == "isotrop"

    def test_voreingestellt_ist_nicht_rechnen(self, fenster) -> None:
        assert fenster._original_an.isChecked() is False

    def test_der_schalter_steht_ohne_nachweis_still(self, fenster) -> None:
        """Ohne den Nachweis am Netz gibt es kein Original; der Schalter steht dann still."""
        fenster._nachweis_an.setChecked(False)
        assert fenster._original_an.isEnabled() is False
        fenster._nachweis_an.setChecked(True)
        assert fenster._original_an.isEnabled() is True

    def test_er_geht_in_den_bibliothekseintrag(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._original_an.setChecked(False)
        _name_eingeben(monkeypatch, "Schnell")
        fenster._optimierung_speichern()
        assert bib.lies_optimierung("Schnell").original_spannung is False
        fenster._original_an.setChecked(True)
        fenster._optimierungswahl.setCurrentIndex(0)
        fenster._optimierungswahl.setCurrentText("Schnell")
        assert fenster._original_an.isChecked() is False

    def test_er_steht_nach_dem_oeffnen_im_fenster_und_geht_ins_projekt(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        projekt = _offen(fenster, konfig, tmp_path, monkeypatch, original_spannung=False)
        assert fenster._original_an.isChecked() is False
        fenster._original_an.setChecked(True)
        fenster._speichern_jetzt()
        assert pd.lies_projekt(projekt).optimierung.original_spannung is True

    def test_er_kommt_beim_lauf_an(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ) -> None:
        from voxwerk.ui.qt import fenster as modul

        aufgerufen: list[dict] = []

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

        monkeypatch.setattr(modul, "Laufwerk", Attrappe)
        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._original_an.setChecked(False)
        fenster._generieren()
        assert aufgerufen[0]["kein_original"] is True
        aufgerufen.clear()
        fenster._original_an.setChecked(True)
        fenster._generieren()
        assert aufgerufen[0]["kein_original"] is False
