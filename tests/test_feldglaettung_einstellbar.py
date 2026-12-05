# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Stärke der Feldglättung einstellbar (Nutzer, 28.11.2026): Schieber im Fenster, im Projekt.

Die Glättung des Dichtefelds vor der Isofläche (`postprocess.netz.glaette_feld`) war fest 1,5
Voxelkanten. Der Nutzer will sie selbst wählen. Sie steht in `experte.feldglaettung_voxel` (0 bis
`FELDGLAETTUNG_MAX`); fehlt die Angabe, gilt 1,5, und der Bericht sagt, dass es die
Voreinstellung war -- wie bei den Taubin-Schritten (`test_glaettung_einstellbar.py`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from voxwerk.config.pruefung import (
    FELDGLAETTUNG_MAX,
    FELDGLAETTUNG_STANDARD,
    lies_feldglaettung,
)


class TestLiesFeldglaettung:
    def test_fehlt_die_angabe_gilt_die_voreinstellung(self) -> None:
        assert lies_feldglaettung({}) == (FELDGLAETTUNG_STANDARD, True)

    def test_eine_angabe_wird_genommen(self) -> None:
        assert lies_feldglaettung({"feldglaettung_voxel": 2.5}) == (2.5, False)

    def test_ganze_zahlen_gehen_auch(self) -> None:
        wert, _ = lies_feldglaettung({"feldglaettung_voxel": 2})
        assert wert == 2.0 and isinstance(wert, float)

    def test_null_ist_erlaubt_keine_glaettung(self) -> None:
        assert lies_feldglaettung({"feldglaettung_voxel": 0}) == (0.0, False)

    def test_die_obergrenze_gilt(self) -> None:
        assert (
            lies_feldglaettung({"feldglaettung_voxel": FELDGLAETTUNG_MAX})[0] == FELDGLAETTUNG_MAX
        )
        with pytest.raises(ValueError, match="höchstens"):
            lies_feldglaettung({"feldglaettung_voxel": FELDGLAETTUNG_MAX + 0.1})

    @pytest.mark.parametrize("wert", [-0.1, "1.5", True, None, float("nan"), float("inf")])
    def test_ungueltige_werte_werden_abgelehnt(self, wert) -> None:
        with pytest.raises(ValueError, match="feldglaettung_voxel"):
            lies_feldglaettung({"feldglaettung_voxel": wert})

    def test_die_voreinstellung_ist_die_der_nachbearbeitung(self) -> None:
        from voxwerk.postprocess.netz import FELDGLAETTUNG_VOXEL

        assert FELDGLAETTUNG_STANDARD == FELDGLAETTUNG_VOXEL == 1.5


class TestInDerBibliothek:
    def test_sie_kommt_hin_und_zurueck(self) -> None:
        from voxwerk.config import bibliothek as bib

        o = bib.Optimierungsvorgaben(0.6, "prozent", 50.0, None, True, True, 10, False, 2.0)
        zurueck = bib.optimierung_aus_daten(bib.optimierung_als_daten(o), "Test")
        assert zurueck.feldglaettung_voxel == 2.0

    def test_ohne_angabe_bleibt_sie_leer(self) -> None:
        from voxwerk.config import bibliothek as bib

        o = bib.Optimierungsvorgaben(0.6, "prozent", 50.0, None, True, True)
        assert "feldglaettung_voxel" not in bib.optimierung_als_daten(o)
        assert o.feldglaettung_voxel is None

    def test_eine_abweichung_wird_gemeldet(self) -> None:
        from voxwerk.config import bibliothek as bib

        a = bib.Optimierungsvorgaben(0.6, "prozent", 50.0, None, True, True, None, False, 2.0)
        b = bib.Optimierungsvorgaben(0.6, "prozent", 50.0, None, True, True)
        felder = [x.feld for x in bib.vergleiche_optimierung(a, b)]
        assert "Feldglättung" in felder
        # Ohne Angabe gilt die Voreinstellung: keine Abweichung gegen 1,5.
        c = bib.Optimierungsvorgaben(0.6, "prozent", 50.0, None, True, True, None, False, 1.5)
        assert "Feldglättung" not in [x.feld for x in bib.vergleiche_optimierung(c, b)]

    def test_ungueltige_werte_werden_abgelehnt(self) -> None:
        from voxwerk.config import bibliothek as bib

        with pytest.raises(ValueError, match="feldglaettung_voxel"):
            bib.Optimierungsvorgaben(0.6, "prozent", 50.0, None, True, True, None, False, 9.0)


class TestImLauf:
    @pytest.fixture(autouse=True)
    def eigene_ordner(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "bibliothek"))
        monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "bibliothek" / "materials"))
        monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))

    def _projekt(self, tmp_path: Path, experte: str) -> Path:
        from test_glaettung_einstellbar import TestImLauf as Vorlage

        return Vorlage._projekt(Vorlage(), tmp_path, experte)

    def _rechne_und_fange(self, projekt: Path, monkeypatch) -> dict:
        from test_glaettung_einstellbar import TestImLauf as Vorlage

        return Vorlage._rechne_und_fange(Vorlage(), projekt, monkeypatch)

    def test_die_angabe_erreicht_die_nachbearbeitung(self, tmp_path: Path, monkeypatch) -> None:
        projekt = self._projekt(tmp_path, "experte:\n  feldglaettung_voxel: 0.5")
        assert self._rechne_und_fange(projekt, monkeypatch)["feldglaettung_voxel"] == 0.5

    def test_ohne_angabe_gilt_die_voreinstellung(self, tmp_path: Path, monkeypatch) -> None:
        projekt = self._projekt(tmp_path, "experte: {}")
        gesehen = self._rechne_und_fange(projekt, monkeypatch)
        assert gesehen["feldglaettung_voxel"] == FELDGLAETTUNG_STANDARD

    def test_der_bericht_nennt_wert_und_herkunft(self, tmp_path: Path, monkeypatch) -> None:
        from voxwerk.config import projektdatei as pd

        projekt = self._projekt(tmp_path, "experte:\n  feldglaettung_voxel: 0.5")
        self._rechne_und_fange(projekt, monkeypatch)
        html = (pd.ergebnisordner(projekt) / "lauf_001" / "bericht.html").read_text(
            encoding="utf-8"
        )
        zeile = html[html.index("Glättung des Dichtefelds") :][:400]
        assert "sigma 0.5" in zeile and "aus der Konfiguration" in zeile


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

from test_glaettung_einstellbar import TestUngueltigerWertWirdGemeldet, _dialoge  # noqa: E402


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, tmp_path: Path, monkeypatch):
    from PySide6.QtCore import QSettings

    from voxwerk.ui.qt.fenster import Hauptfenster

    monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))
    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


class TestImFenster:
    def _projekt(self, tmp_path: Path, experte: str = "experte: {}") -> Path:
        return TestImLauf._projekt(TestImLauf(), tmp_path, experte)

    def test_der_schieber_zeigt_die_angabe_der_konfiguration(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path, "experte:\n  feldglaettung_voxel: 2.5"))
        assert fenster._feldglaettung_wert() == 2.5

    def test_ohne_angabe_zeigt_er_die_voreinstellung(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        assert fenster._feldglaettung_wert() == FELDGLAETTUNG_STANDARD

    def test_die_aenderung_steht_in_der_konfiguration(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        fenster._feldglaettung.setValue(7)  # Zehntel einer Voxelkante
        assert fenster.aktuelle_konfiguration().experte["feldglaettung_voxel"] == 0.7

    def test_die_aenderung_macht_das_projekt_geaendert(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        assert not fenster._geaendert
        fenster._feldglaettung.setValue(25)
        assert fenster._geaendert

    def test_die_anzeige_nennt_den_wert(self, fenster, tmp_path: Path, monkeypatch) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        fenster._feldglaettung.setValue(20)
        assert "2" in fenster._feldglaettung_anzeige.text()
        fenster._feldglaettung.setValue(0)
        assert "aus" in fenster._feldglaettung_anzeige.text()

    def test_beide_glaettungen_bleiben_im_experte(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path, "experte:\n  eigener_wert: 3"))
        fenster._glaettung.setValue(5)
        fenster._feldglaettung.setValue(10)
        experte = fenster.aktuelle_konfiguration().experte
        assert experte["eigener_wert"] == 3
        assert experte["glaettungsschritte"] == 5 and experte["feldglaettung_voxel"] == 1.0

    def test_ein_ungueltiger_wert_wird_gemeldet(self, fenster, tmp_path: Path, monkeypatch) -> None:
        _dialoge(monkeypatch)
        meldungen: list[str] = []
        monkeypatch.setattr(fenster, "_protokolliere", lambda text: meldungen.append(text))
        fenster.oeffne(
            TestUngueltigerWertWirdGemeldet._konfiguration(
                tmp_path, "experte:\n  feldglaettung_voxel: 9"
            )
        )
        assert fenster._feldglaettung_wert() == FELDGLAETTUNG_STANDARD
        assert any("feldglaettung_voxel" in m and "Voreinstellung" in m for m in meldungen)


class TestSchieberAuchBeimRechnen:
    """Wunsch 05.12.2026: Die Rundung wird vor dem Lauf festgelegt, also steht der Schieber auch
    im Reiter Rechnen. Der Knopf "Neu fertigstellen" bleibt nur im Reiter Ergebnis."""

    @staticmethod
    def _seite(fenster, feld) -> int:
        seiten = fenster._arbeitsoberflaeche.seiten
        for i in range(seiten.count()):
            if seiten.widget(i).isAncestorOf(feld):
                return i
        return -1

    def test_die_schieber_stehen_in_rechnen_und_ergebnis(self, fenster) -> None:
        assert self._seite(fenster, fenster._feldglaettung_rechnen) == 1
        assert self._seite(fenster, fenster._feldglaettung) == 2
        assert self._seite(fenster, fenster._knopf_neu_fertig) == 2

    def test_der_knopf_steht_nur_beim_ergebnis(self, fenster) -> None:
        from PySide6 import QtWidgets

        rechnen = fenster._arbeitsoberflaeche.seiten.widget(1)
        knoepfe = [k.text() for k in rechnen.findChildren(QtWidgets.QPushButton)]
        assert fenster._knopf_neu_fertig.text() not in knoepfe

    def test_der_schieber_beim_rechnen_stellt_die_rundung(self, fenster) -> None:
        fenster._feldglaettung_rechnen.setValue(25)
        assert fenster._feldglaettung_wert() == 2.5
        assert fenster._feldglaettung_anzeige_rechnen.text() == (
            fenster._feldglaettung_anzeige.text()
        )

    def test_der_schieber_beim_ergebnis_zieht_ihn_mit(self, fenster) -> None:
        fenster._feldglaettung.setValue(7)
        assert fenster._feldglaettung_rechnen.value() == 7

    def test_beim_oeffnen_zeigen_beide_die_konfiguration(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(
            TestImLauf._projekt(TestImLauf(), tmp_path, "experte:\n  feldglaettung_voxel: 2.5")
        )
        assert fenster._feldglaettung_rechnen.value() == 25
