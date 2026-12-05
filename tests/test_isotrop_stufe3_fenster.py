# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Isotroper Modus, Stufe 3b: das Fenster zeigt und baut den Modus.

Wie `test_ui_fenster.py`: kein Klicken, nur laden, Felder füllen, Konfiguration zurückholen. Im
isotropen Modus zeigt das Fenster keine Druckeinstellungen (Drucker, Bauteillage, Brücken,
Mindestdicke) und im Materialmenü nur isotrope Profile; die Konfiguration, die es zurückgibt,
trägt den Modus.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

pytest.importorskip("trimesh", reason="trimesh ist nicht installiert")
qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

from voxwerk.config.lesen import MODELLLAGE, lies_konfiguration  # noqa: E402

WURZEL = Path(__file__).resolve().parents[1]
BEISPIEL_FDM = WURZEL / "examples" / "test1_kragarm.yaml"

AUSWAHL = {
    "zylinder": {"mittelpunkt_mm": [5, 7, 3], "achse": [0, 0, 1], "radius_mm": 2.0, "laenge_mm": 6}
}


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


@pytest.fixture
def iso_datei(tmp_path: Path) -> Path:
    daten = {
        "version": 2,
        "modus": "isotrop",
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "material": "generisch_stahl_s235",
        "voxelgroesse_mm": 2.0,
        "ziel": {"gewichtsreduktion": {"prozent": 40}},
        "lager": [{"name": "lager", "auswahl": AUSWAHL}],
        "kraefte": [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": {"zylinder": {**AUSWAHL["zylinder"], "mittelpunkt_mm": [55, 7, 3]}},
                "kraft_N": [0, -100, 0],
            }
        ],
        "geschuetzt": [],
    }
    pfad = tmp_path / "iso.yaml"
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    return pfad


def _lade(fenster, pfad: Path):
    k = lies_konfiguration(pfad)
    fenster.pfad = pfad
    fenster.konfiguration = k
    fenster._fuelle_felder()
    return k


class TestIsotropGeladen:
    def test_der_modus_steht_im_feld(self, fenster, iso_datei) -> None:
        _lade(fenster, iso_datei)
        assert fenster._modus.currentData() == "isotrop"

    def test_die_druckeinstellungen_sind_weg(self, fenster, iso_datei) -> None:
        _lade(fenster, iso_datei)
        assert fenster._drucker.isHidden()

    def test_das_materialmenue_zeigt_nur_isotrope_profile(self, fenster, iso_datei) -> None:
        _lade(fenster, iso_datei)
        namen = [
            fenster._materialprofil.itemText(i) for i in range(fenster._materialprofil.count())
        ]
        assert "generisch_stahl_s235" in namen
        assert "pla_basic" not in namen

    def test_die_konfiguration_traegt_den_modus(self, fenster, iso_datei) -> None:
        _lade(fenster, iso_datei)
        k = fenster.aktuelle_konfiguration()
        assert k.modus == "isotrop" and k.version == 2
        assert k.drucker.isotrop and not k.drucker.ueberhangfilter_aktiv
        assert k.bettflaechen == () and k.richtung_wahl == MODELLLAGE

    def test_die_voxelkante_aus_dem_schieber_kommt_an(self, fenster, iso_datei) -> None:
        _lade(fenster, iso_datei)
        k = fenster.aktuelle_konfiguration()
        assert k.voxelgroesse_mm == pytest.approx(2.0)
        assert k.drucker.schichthoehe_mm == pytest.approx(2.0)

    def test_die_konfiguration_laesst_sich_schreiben_und_lesen(
        self, fenster, iso_datei, tmp_path
    ) -> None:
        from voxwerk.config.schreiben import schreibe_konfiguration

        _lade(fenster, iso_datei)
        ziel = schreibe_konfiguration(tmp_path / "zurueck.yaml", fenster.aktuelle_konfiguration())
        k = lies_konfiguration(ziel)
        assert k.modus == "isotrop"


class TestFdmBleibt:
    def test_der_modus_steht_im_feld(self, fenster) -> None:
        _lade(fenster, BEISPIEL_FDM)
        assert fenster._modus.currentData() == "fdm"

    def test_die_druckeinstellungen_sind_da(self, fenster) -> None:
        _lade(fenster, BEISPIEL_FDM)
        assert not fenster._drucker.isHidden()

    def test_das_materialmenue_zeigt_keine_isotropen_profile(self, fenster) -> None:
        _lade(fenster, BEISPIEL_FDM)
        namen = [
            fenster._materialprofil.itemText(i) for i in range(fenster._materialprofil.count())
        ]
        assert "pla_basic" in namen
        assert not any(n.startswith("generisch_stahl") for n in namen)

    def test_die_konfiguration_bleibt_fdm(self, fenster) -> None:
        _lade(fenster, BEISPIEL_FDM)
        k = fenster.aktuelle_konfiguration()
        assert k.modus == "fdm" and not k.drucker.isotrop and k.bettflaechen


class TestModusWechsel:
    def test_von_isotrop_nach_fdm_und_zurueck_im_fenster(self, fenster, iso_datei) -> None:
        pytest.importorskip("trimesh")
        import numpy as np
        import trimesh

        balken = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
        balken.apply_translation([30.0, 10.0, 5.0])
        balken.export(str(iso_datei.parent / "balken.stl"))
        _lade(fenster, iso_datei)
        fenster._modus_gewaehlt_programm("fdm")
        k = fenster.konfiguration
        assert k.modus == "fdm" and not k.material.ist_isotrop
        assert k.bettflaechen == ()  # keine Vorgabelage (24.11.2026)
        assert not fenster._drucker.isHidden()
        assert fenster._veraltet
        assert len(k.lager) == 1 and len(k.kraefte) == 1  # bleiben
        fenster._modus_gewaehlt_programm("isotrop")
        k = fenster.konfiguration
        assert k.modus == "isotrop" and k.material.ist_isotrop and fenster._drucker.isHidden()
        assert np.isclose(k.voxelgroesse_mm, 2.0)


class TestIsotroperMaterialdialog:
    @pytest.fixture
    def stahl(self):
        from voxwerk.config.lesen import mitgelieferte_profile
        from voxwerk.config.material import lies_profil

        return lies_profil(mitgelieferte_profile() / "generisch_stahl_s235.yaml")

    def test_er_zeigt_die_werte_des_profils(self, anwendung, stahl) -> None:
        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        d = IsotropMaterialDialog(stahl)
        assert d.werte()["E_MPa"] == pytest.approx(210000.0)
        assert d.werte()["nu"] == pytest.approx(0.3)
        assert d.werte()["streckgrenze_MPa"] == pytest.approx(235.0)
        assert d.werte()["dichte_g_cm3"] == pytest.approx(7.85)
        assert d.werte()["sicherheitsfaktor"] == pytest.approx(1.5)

    def test_ohne_aenderung_kommt_dasselbe_profil_heraus(self, anwendung, stahl) -> None:
        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        d = IsotropMaterialDialog(stahl)
        d._annehmen()
        assert d.profil.ist_isotrop
        assert d.profil.streckgrenze_MPa == pytest.approx(235.0)
        assert d.profil.steifigkeit.E1_MPa == pytest.approx(210000.0)
        assert d.profil.dichte_t_mm3 == pytest.approx(stahl.dichte_t_mm3)

    def test_eine_aenderung_kommt_an(self, anwendung, stahl) -> None:
        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        d = IsotropMaterialDialog(stahl)
        d._felder["streckgrenze_MPa"].setValue(355.0)
        d._felder["sicherheitsfaktor"].setValue(2.0)
        d._annehmen()
        assert d.profil.streckgrenze_MPa == pytest.approx(355.0)
        assert d.profil.festigkeit.Xt_MPa == pytest.approx(355.0)
        assert d.profil.festigkeit.von_mises
        assert d.profil.sicherheitsfaktor == pytest.approx(2.0)

    def test_die_spannungen_folgen_der_einheit(self, anwendung, stahl) -> None:
        """Audit B20 (04.12.2026): Die Felder standen fest in MPa."""
        from voxwerk.ui import einheiten as eh
        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        d = IsotropMaterialDialog(stahl, einheiten=eh.Einheitenwahl(spannung="psi"))
        assert "psi" in d._felder["E_MPa"].suffix()
        assert d.werte()["E_MPa"] == pytest.approx(210000.0)
        assert d.werte()["streckgrenze_MPa"] == pytest.approx(235.0)

    def test_ok_ohne_aenderung_rundet_nichts(self, anwendung, stahl) -> None:
        """Audit B20: E wurde auf ganze MPa gerundet, die Dichte auf drei Stellen."""
        from dataclasses import replace

        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        krumm = replace(stahl, dichte_t_mm3=7.85123e-9, sicherheitsfaktor=1.5432)
        d = IsotropMaterialDialog(krumm)
        d._annehmen()
        assert d.profil.dichte_t_mm3 == krumm.dichte_t_mm3
        assert d.profil.sicherheitsfaktor == krumm.sicherheitsfaktor

    def test_abbrechen_ist_uebersetzt(self, anwendung, stahl) -> None:
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        d = IsotropMaterialDialog(stahl)
        knoepfe = d.findChild(QtWidgets.QDialogButtonBox)
        abbrechen = knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        assert abbrechen.text() == "Abbrechen"

    def test_ein_fdm_profil_hat_diesen_dialog_nicht(self, anwendung) -> None:
        from voxwerk.config.lesen import mitgelieferte_profile
        from voxwerk.config.material import lies_profil
        from voxwerk.ui.qt.materialdialog import IsotropMaterialDialog

        with pytest.raises(ValueError, match="isotrop"):
            IsotropMaterialDialog(lies_profil(mitgelieferte_profile() / "pla_basic.yaml"))

    def test_das_fenster_nimmt_den_isotropen_dialog(self, fenster, iso_datei, monkeypatch) -> None:
        from voxwerk.ui.qt import fenster as modul

        _lade(fenster, iso_datei)
        gesehen = []

        class Falsch:
            def __init__(self, *a, **k):
                gesehen.append(type(self).__name__)

            def exec(self):
                return 0

        monkeypatch.setattr(modul, "IsotropMaterialDialog", Falsch)
        monkeypatch.setattr(modul, "MaterialDialog", lambda *a, **k: pytest.fail("FDM-Dialog"))
        fenster._material_aendern()
        assert gesehen == ["Falsch"]


def test_experte_aus_ohne_schaetzung_sagt_warum_und_bleibt_an(anwendung, monkeypatch):
    """Audit B21 (04.12.2026): Ging die Schätzung nicht (bambu_ppa_cf), blieb still alles stehen
    und erst OK meldete den Fehler."""
    from PySide6 import QtWidgets

    from voxwerk.config.lesen import mitgelieferte_profile
    from voxwerk.config.material import lies_profil
    from voxwerk.ui.qt.materialdialog import MaterialDialog

    gemeldet = []
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "warning", lambda *a, **k: gemeldet.append(a[2]) or None
    )
    d = MaterialDialog(lies_profil(mitgelieferte_profile() / "bambu_ppa_cf.yaml"))
    assert d._experte.isChecked()
    d._experte.setChecked(False)
    assert d._experte.isChecked()
    assert gemeldet and "Querkontraktion" in gemeldet[0]
