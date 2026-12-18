# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Weiterrechnen mit weniger Gewichtsreduktion, ab dem letzten Ergebnis (Nutzer, 18.12.2026).

Hält die Festigkeit nicht, fragt das Fenster nach dem Lauf, ob mit einer geringeren Reduktion
weitergerechnet werden soll (`nachrechnung.Empfehlung`). „Weiter mit neuen Werten“ startet einen
Lauf, der beim Optimiererstand des alten Laufs beginnt (Warmstart wie früher die automatische
Nachrechnung) und nur das Ziel ändert. Jede andere Änderung der Aufgabe wird abgelehnt: Ein
Entwurf zu einer anderen Last als Start wäre still falsch.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from voxwerk.optimize.schleife import lies_checkpoint, lies_protokoll


class TestImProjekt:
    @pytest.fixture(autouse=True)
    def eigene_ordner(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "bibliothek"))
        monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "bibliothek" / "materials"))
        monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))

    @pytest.fixture
    def projekt(self, tmp_path: Path) -> Path:
        from test_glaettung_einstellbar import TestImLauf as Vorlage

        from voxwerk.cli import haupt

        datei = Vorlage._projekt(Vorlage(), tmp_path, "experte:\n  feldglaettung_voxel: 0.0")
        haupt(["rechne", str(datei), "--still"])
        return datei

    def _weiter(self, projekt: Path, *ersetzen: tuple[str, str], melde=None, **zusatz) -> Path:
        from voxwerk.config import projektdatei as pd
        from voxwerk.projekt import rechne_projekt

        offen = pd.oeffne_projekt(projekt)
        kfg = Path(offen.konfiguration)
        text = kfg.read_text(encoding="utf-8")
        for alt, neu in ersetzen or (("prozent: 50", "prozent: 40"),):
            assert alt in text
            text = text.replace(alt, neu)
        kfg.write_text(text, encoding="utf-8")
        ziel = pd.naechster_lauf(projekt)
        rechne_projekt(
            kfg,
            ziel,
            kein_nachweis=True,
            warmstart_aus=pd.ergebnisordner(projekt) / "lauf_001",
            melde=melde or (lambda _s: None),
            **zusatz,
        )
        return ziel

    def _alt(self, projekt: Path) -> Path:
        from voxwerk.config import projektdatei as pd

        return pd.ergebnisordner(projekt) / "lauf_001"

    def test_es_geht_beim_alten_stand_weiter(self, projekt: Path):
        stand = lies_checkpoint(self._alt(projekt) / "checkpoint.npz")
        neu = self._weiter(projekt)
        verlauf = lies_protokoll(neu / "verlauf.jsonl")
        assert verlauf[0].iteration == stand.iteration

    def test_das_neue_ziel_gilt(self, projekt: Path):
        neu = self._weiter(projekt)
        alt_dichte = np.load(self._alt(projekt) / "dichtefeld.npz")["dichte"]
        neu_dichte = np.load(neu / "dichtefeld.npz")["dichte"]
        assert neu_dichte.mean() > alt_dichte.mean()  # 40 statt 50 % Reduktion: mehr Material

    def test_das_protokoll_sagt_woher_der_start_kommt(self, projekt: Path):
        zeilen: list[str] = []
        self._weiter(projekt, melde=zeilen.append)
        assert any("Weiter ab" in z and "lauf_001" in z for z in zeilen)

    def test_eine_andere_last_wird_abgelehnt(self, projekt: Path):
        with pytest.raises(ValueError, match="gehört nicht zu dieser Aufgabe"):
            self._weiter(
                projekt,
                ("prozent: 50", "prozent: 40"),
                ("  - -50\n", "  - -60\n"),
            )

    def test_ein_lauf_ohne_kennung_des_ziels_wird_abgelehnt(self, projekt: Path):
        """Läufe von vor dieser Änderung tragen den Hash ohne Ziel nicht; dann lässt sich nicht
        prüfen, ob sich außer dem Ziel nichts geändert hat."""
        import json

        datei = self._alt(projekt) / "checkpoint.npz"
        with np.load(datei) as d:
            felder = {n: d[n] for n in d.files}
        kennung = json.loads(str(felder["kennung"]))
        del kennung["aufgabe_ohne_ziel"]
        felder["kennung"] = np.array(json.dumps(kennung))
        np.savez(datei, **felder)
        with pytest.raises(ValueError, match="älter"):
            self._weiter(projekt)

    def test_ohne_checkpoint_wird_es_gemeldet(self, projekt: Path):
        (self._alt(projekt) / "checkpoint.npz").unlink()
        with pytest.raises(ValueError, match="Optimiererstand"):
            self._weiter(projekt)

    def test_nicht_zugleich_mit_neu_fertigstellen(self, projekt: Path):
        with pytest.raises(ValueError, match="nicht zugleich"):
            self._weiter(projekt, fertigstellen_aus=self._alt(projekt))


class TestDieKennung:
    def test_der_hash_ohne_ziel_sieht_das_ziel_nicht(self, tmp_path: Path):
        from voxwerk.projekt import _aufgaben_hash

        a, b, c = tmp_path / "a.yaml", tmp_path / "b.yaml", tmp_path / "c.yaml"
        a.write_text("ziel:\n  gewichtsreduktion: {prozent: 50}\nx: 1\n", encoding="utf-8")
        b.write_text("ziel:\n  gewichtsreduktion: {prozent: 40}\nx: 1\n", encoding="utf-8")
        c.write_text("ziel:\n  gewichtsreduktion: {prozent: 50}\nx: 2\n", encoding="utf-8")
        assert _aufgaben_hash(a, ohne_ziel=True) == _aufgaben_hash(b, ohne_ziel=True)
        assert _aufgaben_hash(a, ohne_ziel=True) != _aufgaben_hash(c, ohne_ziel=True)
        assert _aufgaben_hash(a) != _aufgaben_hash(b)


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


def _empfehlung(reduktion_empfohlen: int | None = 54):
    from voxwerk.optimize.nachrechnung import (
        GRUND_FORMEL,
        GRUND_VOLL_REICHT_NICHT,
        Empfehlung,
    )

    return Empfehlung(
        auslastung=5.099,
        auslastung_voll=0.493 if reduktion_empfohlen is not None else 1.2,
        reduktion_bestellt=85.0,
        reduktion_empfohlen=reduktion_empfohlen,
        eingeschachtelt=False,
        grund=GRUND_FORMEL if reduktion_empfohlen is not None else GRUND_VOLL_REICHT_NICHT,
    )


class TestDieRueckfrage:
    def test_voreingestellt_auf_die_empfehlung(self, anwendung):
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog

        d = EmpfehlungDialog(_empfehlung())
        assert d.reduktion() == 54
        assert d._schieber.value() == 54 and d._feld.value() == 54

    def test_schieber_und_feld_sind_gekoppelt(self, anwendung):
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog

        d = EmpfehlungDialog(_empfehlung())
        d._schieber.setValue(40)
        assert d._feld.value() == 40
        d._feld.setValue(33)
        assert d._schieber.value() == 33 and d.reduktion() == 33

    def test_die_zwei_knoepfe(self, anwendung):
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog

        d = EmpfehlungDialog(_empfehlung())
        assert d._abbrechen.text() == "Abbrechen und Eingaben überarbeiten"
        assert d._weiter.text() == "Weiter mit neuen Werten"
        assert d._weiter.isEnabled()

    def test_der_text_sagt_was_los_ist(self, anwendung):
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog

        d = EmpfehlungDialog(_empfehlung())
        text = d._text.text()
        assert "5,099" in text and "85 %" in text and "Schätzung" in text

    def test_hilft_kein_material_gibt_es_kein_weiter(self, anwendung):
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog

        d = EmpfehlungDialog(_empfehlung(None))
        assert not d._weiter.isEnabled()
        assert not d._schieber.isEnabled() and not d._feld.isEnabled()


class TestDieMassenImDialog:
    """Ausgangs- und Zielmasse wie im Hauptfenster, Zielmasse in g/kg tippbar (Nutzer, 18.12.)."""

    @staticmethod
    def _dialog(einheit: str = "g"):
        from voxwerk.ui.qt.rueckfrage import EmpfehlungDialog, Massen

        # 400 g Entwurfsraum, 20 g geschützt; Empfehlung 54 %.
        return EmpfehlungDialog(_empfehlung(), None, Massen(400e-6, 20e-6, einheit))

    def test_die_massen_zur_empfehlung(self, anwendung):
        d = self._dialog()
        assert d._ausgangsmasse.text() == "400,00 g"
        assert d._zielmasse.intern() == pytest.approx(184e-6)  # 46 % von 400 g
        assert d._bauteilmasse.text().startswith("204,00 g")

    def test_schieber_stellt_die_zielmasse(self, anwendung):
        d = self._dialog()
        d._schieber.setValue(25)
        assert d._zielmasse.intern() == pytest.approx(300e-6)

    def test_getippte_zielmasse_stellt_den_schieber(self, anwendung):
        d = self._dialog()
        d._zielmasse.setze_intern(200e-6)
        d._zielmasse_geaendert()
        assert d.reduktion() == 50 and d._schieber.value() == 50

    def test_zu_grosse_zielmasse_aendert_nichts(self, anwendung):
        d = self._dialog()
        d._zielmasse.setze_intern(500e-6)
        d._zielmasse_geaendert()
        assert d.reduktion() == 54
        assert d._zielmasse.intern() == pytest.approx(184e-6)

    def test_in_kilogramm_dieselbe_masse(self, anwendung):
        d = self._dialog()
        d._masseneinheit.setCurrentText("kg")
        assert d._zielmasse.intern() == pytest.approx(184e-6)
        assert d._ausgangsmasse.text().endswith("kg")
        assert self._dialog("kg")._zielmasse.einheit.name == "kg"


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
    @pytest.fixture
    def offen(self, fenster, tmp_path: Path, monkeypatch):
        from test_glaettung_einstellbar import _dialoge

        from voxwerk.config import projektdatei as pd
        from voxwerk.urteil import Gesamturteil, schreibe_status

        _dialoge(monkeypatch)
        pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
        datei = TestImProjekt.projekt.__wrapped__(TestImProjekt(), tmp_path)
        fenster.oeffne(datei)
        lauf = pd.ergebnisordner(datei) / "lauf_001"
        # Die Vorlage legt das Projekt ohne Rückfrage an (`nachrechnung=False`); hier gilt sie.
        fenster._nachrechnung_an.setChecked(True)
        schreibe_status(lauf / "status.json", Gesamturteil(), empfehlung=_empfehlung().als_json())
        return fenster, lauf

    def _antwort(self, monkeypatch, weiter: bool, wert: int = 40):
        from voxwerk.ui.qt import rueckfrage

        gezeigt: list = []

        def exec_(self_):
            gezeigt.append(self_)
            self_._feld.setValue(wert)
            return int(weiter)

        monkeypatch.setattr(rueckfrage.EmpfehlungDialog, "exec", exec_)
        return gezeigt

    def test_weiter_startet_ab_dem_letzten_ergebnis(self, offen, monkeypatch):
        f, lauf = offen
        self._antwort(monkeypatch, weiter=True, wert=40)
        gestartet: list = []
        monkeypatch.setattr(f, "_starte_laufwerk", lambda **k: gestartet.append(f._letzter_lauf))
        f._frage_nach_empfehlung(lauf)
        assert len(gestartet) == 1
        assert Path(gestartet[0]["warmstart_aus"]) == lauf
        assert f._reduktion.value() == 40
        assert f._warmstart_aus is None  # nur für diesen einen Start

    def test_abbrechen_startet_nichts(self, offen, monkeypatch):
        f, lauf = offen
        self._antwort(monkeypatch, weiter=False)
        gestartet: list = []
        monkeypatch.setattr(f, "_starte_laufwerk", lambda **k: gestartet.append(1))
        vorher = f._reduktion.value()
        f._frage_nach_empfehlung(lauf)
        assert gestartet == [] and f._reduktion.value() == vorher

    def test_ohne_empfehlung_kommt_keine_frage(self, offen, monkeypatch):
        f, lauf = offen
        gezeigt = self._antwort(monkeypatch, weiter=False)
        (lauf / "status.json").unlink()
        f._frage_nach_empfehlung(lauf)
        assert gezeigt == []

    def test_abgeschaltet_kommt_keine_frage(self, offen, monkeypatch):
        f, lauf = offen
        gezeigt = self._antwort(monkeypatch, weiter=False)
        f._nachrechnung_an.setChecked(False)
        f._frage_nach_empfehlung(lauf)
        assert gezeigt == []

    def test_der_lauf_fragt_am_ende(self, offen, monkeypatch):
        f, lauf = offen
        gefragt: list = []
        monkeypatch.setattr(f, "_frage_nach_empfehlung", lambda ziel: gefragt.append(Path(ziel)))
        monkeypatch.setattr(f, "_zeige_bericht", lambda *_a: None)
        f._lauf_fertig(2, str(lauf))
        assert gefragt == [lauf]
