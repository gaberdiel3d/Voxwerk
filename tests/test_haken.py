# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Haken 'Brücke' und 'Support' in den Druckereinstellungen.

Tabelle (Nutzer, 03.11.2026, docs/konzept.md "Haken Brücke/Support"):
Support an = Überhangfilter (seit 30.11.2026 ohne Brückenterm); Brücke an/aus gilt nur
noch für die Brückenprüfung am Netz; Support aus = Filter entfällt, das Brückenfeld hat keine
Wirkung (der Hinweis sagt das). Fehlen die Haken in einer Datei, gelten beide als
an, mit Hinweis.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pytest
import yaml
from test_config import KONFIGURATION, MATERIAL, schreibe
from test_ui_pruefansicht import aufgabe as pruefaufgabe

from voxwerk.config import lies_konfiguration
from voxwerk.config.lesen import vorgabenwarnungen
from voxwerk.config.profile import druckerprofil_aus_daten
from voxwerk.config.schreiben import als_daten
from voxwerk.core import DruckerVorgaben
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.optimize.lauf import baue_entwurfskette as baue_kette


def _drucker(**kw) -> DruckerVorgaben:
    return DruckerVorgaben(0.2, 45.0, 10.0, 3.0, **kw)


class TestTabelle:
    def test_beide_an(self) -> None:
        d = _drucker()
        assert d.ueberhangfilter_aktiv and d.wirksame_bruecken_laenge_mm == 10.0
        assert not d.bruecke_ohne_wirkung

    def test_bruecke_aus_support_an(self) -> None:
        d = _drucker(bruecke_aktiv=False)
        assert d.ueberhangfilter_aktiv and d.wirksame_bruecken_laenge_mm == 0.0
        assert not d.bruecke_ohne_wirkung

    def test_bruecke_an_support_aus(self) -> None:
        d = _drucker(support_aktiv=False)
        assert not d.ueberhangfilter_aktiv and d.wirksame_bruecken_laenge_mm == 0.0
        assert d.bruecke_ohne_wirkung

    def test_beide_aus(self) -> None:
        d = _drucker(bruecke_aktiv=False, support_aktiv=False)
        assert not d.ueberhangfilter_aktiv
        assert not d.bruecke_ohne_wirkung

    def test_laenge_null_heisst_aus(self) -> None:
        d = DruckerVorgaben(0.2, 45.0, 0.0, 3.0)
        assert d.wirksame_bruecken_laenge_mm == 0.0
        assert not d.bruecke_ohne_wirkung


class TestKette:
    def test_mit_support_steht_der_filter_in_der_kette(self) -> None:
        a = pruefaufgabe()
        kette = baue_kette(a)
        assert sum(isinstance(s, Ueberhangfilter) for s in kette.stufen) == 1
        filter_ = next(s for s in kette.stufen if isinstance(s, Ueberhangfilter))
        assert not hasattr(filter_, "bruecken_laenge_mm")

    def test_ohne_support_fehlt_der_filter(self) -> None:
        a = pruefaufgabe()
        a = dataclasses.replace(a, drucker=dataclasses.replace(a.drucker, support_aktiv=False))
        kette = baue_kette(a)
        assert not any(isinstance(s, Ueberhangfilter) for s in kette.stufen)
        assert len(kette.stufen) == 3

    def test_der_haken_bruecke_aendert_die_kette_nicht(self) -> None:
        a = pruefaufgabe()
        b = dataclasses.replace(a, drucker=dataclasses.replace(a.drucker, bruecke_aktiv=False))
        x = np.random.default_rng(3).uniform(0.1, 0.9, a.zonen.n_aktiv)
        assert np.array_equal(baue_kette(a).forward(x), baue_kette(b).forward(x))


@pytest.fixture
def ordner(tmp_path: Path) -> Path:
    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    (tmp_path / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "bauteil.stl").write_text("", encoding="utf-8")
    return tmp_path


class TestLesen:
    def test_fehlende_haken_gelten_als_an_mit_hinweis(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            del d["druck"]["bruecke_aktiv"], d["druck"]["support_aktiv"]

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.bruecke_aktiv and k.drucker.support_aktiv
        assert k.drucker.haken_fehlten
        text = " ".join(vorgabenwarnungen(k.drucker, 1.0, k.bettflaechen))
        assert "bruecke_aktiv" in text and "support_aktiv" in text

    def test_angegebene_haken_werden_gelesen(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["bruecke_aktiv"] = False
            d["druck"]["support_aktiv"] = True

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.bruecke_aktiv is False and k.drucker.support_aktiv is True
        assert not k.drucker.haken_fehlten

    def test_nur_ein_haken_ist_ein_fehler(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            del d["druck"]["support_aktiv"]

        with pytest.raises(ValueError, match="support_aktiv"):
            lies_konfiguration(schreibe(ordner, aender))

    @pytest.mark.parametrize("wert", [1, "ja", None, 0.0])
    def test_kein_wahrheitswert(self, ordner: Path, wert: object) -> None:
        def aender(d: dict) -> None:
            d["druck"]["bruecke_aktiv"] = wert
            d["druck"]["support_aktiv"] = True

        with pytest.raises(ValueError, match="bruecke_aktiv"):
            lies_konfiguration(schreibe(ordner, aender))

    def test_hinweis_bruecke_ohne_wirkung(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["bruecke_aktiv"] = True
            d["druck"]["support_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        text = " ".join(vorgabenwarnungen(k.drucker, 1.0, k.bettflaechen))
        assert "keine Wirkung" in text

    def test_hinweis_filter_entfaellt(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["bruecke_aktiv"] = False
            d["druck"]["support_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        text = " ".join(vorgabenwarnungen(k.drucker, 1.0, k.bettflaechen))
        assert "Überhangfilter entfällt" in text
        assert "keine Wirkung" not in text


class TestSchreiben:
    @pytest.mark.parametrize("modus", ["ohne", "minimieren", "unbeschraenkt"])
    def test_stuetzmodus_in_konfiguration_und_bibliothek(self, ordner: Path, modus: str) -> None:
        from voxwerk.config.bibliothek import maschine_als_daten, maschine_aus_daten

        def aender(d: dict) -> None:
            d["druck"].pop("support_aktiv")
            d["druck"]["stuetzmodus"] = modus

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.stuetzmodus_wirksam == modus
        assert k.drucker.ueberhang_erzwungen is (modus == "ohne")
        p = ordner / "zurueck.yaml"
        p.write_text(yaml.safe_dump(als_daten(k, ordner)), encoding="utf-8")
        assert lies_konfiguration(p).drucker.stuetzmodus == modus
        assert maschine_aus_daten(maschine_als_daten(k.drucker), "Test").stuetzmodus == modus

    def test_haken_stehen_immer_in_der_datei(self, ordner: Path) -> None:
        k = lies_konfiguration(ordner / "lauf.yaml")
        druck = als_daten(k, ordner)["druck"]
        assert druck["bruecke_aktiv"] is True and druck["support_aktiv"] is True

    def test_rundreise(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["bruecke_aktiv"] = False
            d["druck"]["support_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        (ordner / "zurueck.yaml").write_text(
            yaml.safe_dump(als_daten(k, ordner), allow_unicode=True), encoding="utf-8"
        )
        k2 = lies_konfiguration(ordner / "zurueck.yaml")
        assert k2.drucker.bruecke_aktiv is False and k2.drucker.support_aktiv is False
        assert not k2.drucker.haken_fehlten


class TestProfil:
    DATEN = {
        "name": "P",
        "schichthoehe_mm": 0.2,
        "ueberhangwinkel_grad": 45,
        "bruecken_laenge_mm": 10,
        "min_durchmesser_xy_mm": 3.0,
    }

    def test_ohne_haken_wie_bisher(self) -> None:
        p = druckerprofil_aus_daten(dict(self.DATEN))
        assert p.vorgaben.bruecke_aktiv and p.vorgaben.support_aktiv
        assert p.vorgaben.haken_fehlten

    def test_mit_haken(self) -> None:
        p = druckerprofil_aus_daten({**self.DATEN, "bruecke_aktiv": False, "support_aktiv": True})
        assert p.vorgaben.bruecke_aktiv is False
        assert not p.vorgaben.haken_fehlten


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "test1_kragarm.yaml"


class TestFenster:
    @pytest.fixture
    def fenster(self):
        app = qt.QApplication.instance() or qt.QApplication([])
        assert app is not None
        from voxwerk.ui.qt.fenster import Hauptfenster

        f = Hauptfenster()
        f.pfad = BEISPIEL
        f.konfiguration = lies_konfiguration(BEISPIEL)
        f._fuelle_felder()
        yield f
        f.close()

    def test_haken_zeigen_die_datei(self, fenster) -> None:
        assert fenster._stuetzmodus.currentData() == "ohne" and fenster._bruecke_an.isChecked()

    def test_haken_gehen_in_die_konfiguration(self, fenster) -> None:
        fenster._bruecke_an.setChecked(False)
        fenster._stuetzmodus.setCurrentIndex(fenster._stuetzmodus.findData("unbeschraenkt"))
        d = fenster.aktuelle_konfiguration().drucker
        assert d.bruecke_aktiv is False and d.stuetzmodus_wirksam == "unbeschraenkt"

    def test_support_aus_sperrt_winkel_und_bruecke(self, fenster) -> None:
        fenster._stuetzmodus.setCurrentIndex(fenster._stuetzmodus.findData("unbeschraenkt"))
        assert not fenster._winkel.isEnabled()
        assert not fenster._bruecke.isEnabled()
        assert not fenster._bruecke_an.isEnabled()
        fenster._stuetzmodus.setCurrentIndex(fenster._stuetzmodus.findData("minimieren"))
        assert fenster._winkel.isEnabled() and fenster._bruecke.isEnabled()

    def test_bruecke_aus_sperrt_nur_die_laenge(self, fenster) -> None:
        fenster._bruecke_an.setChecked(False)
        assert fenster._winkel.isEnabled()
        assert not fenster._bruecke.isEnabled()
