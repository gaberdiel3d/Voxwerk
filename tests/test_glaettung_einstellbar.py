"""Glättung einstellbar (Roadmap 1.3): Taubin-Schritte in der Konfiguration und im Fenster.

Nutzer (09.11.2026): Die Glättung (heute fest 10 Schritte) soll einstellbar werden, um den
Treppeneffekt im Ergebnis und im STEP zu mildern. Sie steht in `experte.glaettungsschritte`; fehlt
die Angabe, gelten die 10 Schritte, und der Bericht sagt, dass es die Voreinstellung war.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from strukturoptimierer.config.pruefung import (
    GLAETTUNG_MAX,
    GLAETTUNG_STANDARD,
    lies_glaettungsschritte,
)


class TestLiesGlaettungsschritte:
    def test_fehlt_die_angabe_gilt_die_voreinstellung(self) -> None:
        assert lies_glaettungsschritte({}) == (GLAETTUNG_STANDARD, True)

    def test_eine_angabe_wird_genommen(self) -> None:
        assert lies_glaettungsschritte({"glaettungsschritte": 25}) == (25, False)

    def test_null_ist_erlaubt_keine_glaettung(self) -> None:
        assert lies_glaettungsschritte({"glaettungsschritte": 0}) == (0, False)

    def test_die_obergrenze_gilt(self) -> None:
        assert lies_glaettungsschritte({"glaettungsschritte": GLAETTUNG_MAX})[0] == GLAETTUNG_MAX
        with pytest.raises(ValueError, match="höchstens"):
            lies_glaettungsschritte({"glaettungsschritte": GLAETTUNG_MAX + 1})

    @pytest.mark.parametrize("wert", [-1, 2.5, "10", True, None])
    def test_ungueltige_werte_werden_abgelehnt(self, wert) -> None:
        with pytest.raises(ValueError, match="glaettungsschritte"):
            lies_glaettungsschritte({"glaettungsschritte": wert})

    def test_die_voreinstellung_sind_zehn_schritte(self) -> None:
        """Wie bisher fest in `postprocess/netz.py`; hier steht dieselbe Zahl."""
        from strukturoptimierer.postprocess.netz import GLAETTUNGSSCHRITTE

        assert GLAETTUNG_STANDARD == GLAETTUNGSSCHRITTE == 10


class TestImLauf:
    @pytest.fixture(autouse=True)
    def eigene_ordner(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
        monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))

    def _projekt(self, tmp_path: Path, experte: str) -> Path:
        trimesh = pytest.importorskip("trimesh")
        from test_projekt import KONFIGURATION

        from strukturoptimierer.config import projektdatei as pd
        from strukturoptimierer.config.lesen import mitgelieferte_profile

        ordner = tmp_path / "alt"
        ordner.mkdir()
        netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
        netz.apply_translation([12.0, 6.0, 3.0])
        netz.export(ordner / "bauteil.stl")
        assert "experte: {}" in KONFIGURATION
        (ordner / "lauf.yaml").write_text(
            KONFIGURATION.replace("experte: {}", experte), encoding="utf-8"
        )
        (ordner / "materials").mkdir()
        shutil.copy(
            mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml"
        )
        return pd.packe_projekt(
            tmp_path / "Teil.sopt",
            ordner / "lauf.yaml",
            name="Teil",
            iterationen=3,
            nachrechnung=False,
            nachweis=False,
        )

    def _rechne_und_fange(self, projekt: Path, monkeypatch) -> dict:
        from strukturoptimierer import projekt as modul
        from strukturoptimierer.cli import haupt

        gesehen: dict = {}
        echt = modul.fertiges_netz

        def spion(*args, **kwargs):
            gesehen.update(kwargs)
            return echt(*args, **kwargs)

        monkeypatch.setattr(modul, "fertiges_netz", spion)
        haupt(["rechne", str(projekt), "--still"])
        return gesehen

    def test_die_angabe_erreicht_die_nachbearbeitung(self, tmp_path: Path, monkeypatch) -> None:
        projekt = self._projekt(tmp_path, "experte:\n  glaettungsschritte: 4")
        assert self._rechne_und_fange(projekt, monkeypatch)["glaettungsschritte"] == 4

    def test_ohne_angabe_gelten_zehn(self, tmp_path: Path, monkeypatch) -> None:
        projekt = self._projekt(tmp_path, "experte: {}")
        assert self._rechne_und_fange(projekt, monkeypatch)["glaettungsschritte"] == 10

    def test_der_bericht_nennt_die_schritte_und_die_herkunft(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        from strukturoptimierer.config import projektdatei as pd

        projekt = self._projekt(tmp_path, "experte:\n  glaettungsschritte: 4")
        self._rechne_und_fange(projekt, monkeypatch)
        html = (pd.ergebnisordner(projekt) / "lauf_001" / "bericht.html").read_text(
            encoding="utf-8"
        )
        assert "Glättungsschritte" in html
        assert "Konfiguration" in html


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, tmp_path: Path, monkeypatch):
    from PySide6.QtCore import QSettings

    from strukturoptimierer.ui.qt.fenster import Hauptfenster

    monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))
    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    yield f
    f.close()


def _dialoge(monkeypatch) -> None:
    for name in ("information", "critical", "warning"):
        monkeypatch.setattr(qt.QMessageBox, name, staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(
        qt.QMessageBox, "question", staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.No)
    )


class TestImFenster:
    def _projekt(self, tmp_path: Path, experte: str = "experte: {}") -> Path:
        return TestImLauf._projekt(TestImLauf(), tmp_path, experte)

    def test_das_feld_zeigt_die_angabe_der_konfiguration(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
        fenster.oeffne(self._projekt(tmp_path, "experte:\n  glaettungsschritte: 7"))
        assert fenster._glaettung.value() == 7

    def test_ohne_angabe_zeigt_es_die_voreinstellung(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        assert fenster._glaettung.value() == GLAETTUNG_STANDARD

    def test_die_aenderung_steht_in_der_konfiguration(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        fenster._glaettung.setValue(20)
        assert fenster.aktuelle_konfiguration().experte["glaettungsschritte"] == 20

    def test_die_aenderung_macht_das_projekt_geaendert(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        assert not fenster._geaendert
        fenster._glaettung.setValue(20)
        assert fenster._geaendert

    def test_andere_angaben_im_experte_bleiben_erhalten(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path, "experte:\n  eigener_wert: 3"))
        fenster._glaettung.setValue(5)
        experte = fenster.aktuelle_konfiguration().experte
        assert experte["eigener_wert"] == 3 and experte["glaettungsschritte"] == 5

    def test_ueber_der_voreinstellung_steht_der_hinweis_auf_duenne_stege(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        fenster.oeffne(self._projekt(tmp_path))
        fenster._glaettung.setValue(30)
        assert "Stege" in fenster._glaettungstext.text()
        fenster._glaettung.setValue(10)
        assert "Stege" not in fenster._glaettungstext.text()


class TestUngueltigerWertWirdGemeldet:
    """Ein ungültiger Wert in der Konfiguration darf nicht still durch die Voreinstellung ersetzt
    werden (CLAUDE.md: keine stillen Standardwerte; Durchsicht 09.11.2026).

    Ein Projekt mit so einem Wert lässt sich nicht mehr packen (die Bibliothek prüft den Bereich);
    eine einfache Konfigurationsdatei dagegen kann ihn tragen und wird im Fenster gemeldet.
    """

    @staticmethod
    def _konfiguration(tmp_path: Path, experte: str) -> Path:
        trimesh = pytest.importorskip("trimesh")
        from test_projekt import KONFIGURATION

        ordner = tmp_path / "lose"
        ordner.mkdir()
        netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
        netz.apply_translation([12.0, 6.0, 3.0])
        netz.export(ordner / "bauteil.stl")
        (ordner / "materials").mkdir()
        from strukturoptimierer.config.lesen import mitgelieferte_profile

        shutil.copy(
            mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml"
        )
        pfad = ordner / "lauf.yaml"
        pfad.write_text(KONFIGURATION.replace("experte: {}", experte), encoding="utf-8")
        return pfad

    def test_das_fenster_meldet_den_ungueltigen_wert(
        self, fenster, tmp_path: Path, monkeypatch
    ) -> None:
        _dialoge(monkeypatch)
        meldungen: list[str] = []
        monkeypatch.setattr(fenster, "_protokolliere", lambda text: meldungen.append(text))
        fenster.oeffne(self._konfiguration(tmp_path, "experte:\n  glaettungsschritte: 99"))
        assert fenster._glaettung.value() == GLAETTUNG_STANDARD
        assert any("glaettungsschritte" in m and "Voreinstellung" in m for m in meldungen)

    def test_ohne_angabe_gibt_es_keine_meldung(self, fenster, tmp_path: Path, monkeypatch) -> None:
        _dialoge(monkeypatch)
        meldungen: list[str] = []
        monkeypatch.setattr(fenster, "_protokolliere", lambda text: meldungen.append(text))
        fenster.oeffne(self._konfiguration(tmp_path, "experte: {}"))
        assert not any("glaettungsschritte" in m for m in meldungen)
