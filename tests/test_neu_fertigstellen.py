# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Einen Lauf neu fertigstellen, ohne neu zu optimieren (Nutzer, 28.11.2026).

Die Rundung (`experte.feldglaettung_voxel`) und die Taubin-Schritte wirken erst nach der
Optimierung. Wer sie ändert, soll nicht eine Stunde neu rechnen müssen: Der Lauf nimmt den Entwurf
eines fertigen Laufs (`entwurf.npz`, sonst `checkpoint.npz`) und dessen Verlauf, rechnet **keine**
Iteration, nur den Abschluss, und macht danach alles wie ein gewöhnlicher Lauf (Netz, Prüfungen,
Bericht) in einen neuen Laufordner. Zusage: Das Dichtefeld ist **bitgleich** mit dem des alten
Laufs -- es ändert sich nur, was nach der Optimierung kommt.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from voxwerk.optimize import Konstanten
from voxwerk.optimize.lauf import fuehre_lauf_aus
from voxwerk.optimize.schleife import lies_checkpoint, lies_protokoll


def _kragarm():
    from test_warmstart_fortsetzen import _kragarm as gross

    return gross(nelx=12, nely=4, nelz=4)


class TestNurAbschliessen:
    @pytest.fixture
    def alter_lauf(self, tmp_path: Path):
        aufgabe = _kragarm()
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=4),
            protokoll_datei=tmp_path / "verlauf.jsonl",
            checkpoint_datei=tmp_path / "checkpoint.npz",
        )
        return aufgabe, lauf, tmp_path

    def _abschluss(self, aufgabe, ordner: Path, ziel: Path, **zusatz):
        stand = lies_checkpoint(ordner / "checkpoint.npz")
        return fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=4),
            start=stand.x,
            erste_iteration=stand.iteration,
            bezug=stand.bezug,
            umschaltung=stand.umschaltung,
            abschluss_verlauf=lies_protokoll(ordner / "verlauf.jsonl"),
            protokoll_datei=ziel / "verlauf.jsonl",
            checkpoint_datei=ziel / "checkpoint.npz",
            **zusatz,
        )

    def test_das_dichtefeld_ist_bitgleich(self, alter_lauf, tmp_path):
        aufgabe, alt, ordner = alter_lauf
        neu = self._abschluss(aufgabe, ordner, tmp_path / "neu")
        assert np.array_equal(neu.ergebnis.dichte, alt.ergebnis.dichte)
        assert neu.ergebnis.nachgiebigkeit == pytest.approx(alt.ergebnis.nachgiebigkeit, rel=1e-9)

    def test_iterationen_abbruchgrund_und_verlauf_bleiben(self, alter_lauf, tmp_path):
        aufgabe, alt, ordner = alter_lauf
        neu = self._abschluss(aufgabe, ordner, tmp_path / "neu")
        assert neu.ergebnis.iterationen == alt.ergebnis.iterationen == 4
        assert neu.ergebnis.abbruchgrund == alt.ergebnis.abbruchgrund
        assert neu.ergebnis.protokoll == alt.ergebnis.protokoll
        assert (tmp_path / "neu" / "verlauf.jsonl").read_text(encoding="utf-8") == (
            ordner / "verlauf.jsonl"
        ).read_text(encoding="utf-8")

    def test_es_wird_keine_iteration_gerechnet(self, alter_lauf, tmp_path):
        aufgabe, _alt, ordner = alter_lauf
        gerufen: list = []
        self._abschluss(aufgabe, ordner, tmp_path / "neu", rueckmeldung=gerufen.append)
        assert gerufen == []

    def test_der_entwurf_des_neuen_laufs_steht_wieder_bereit(self, alter_lauf, tmp_path):
        aufgabe, alt, ordner = alter_lauf
        self._abschluss(aufgabe, ordner, tmp_path / "neu")
        stand = lies_checkpoint(tmp_path / "neu" / "checkpoint.npz")
        assert stand.iteration == 4 and np.array_equal(stand.x, alt.ergebnis.x)

    def test_ein_verlauf_der_nicht_zum_stand_passt_bricht_ab(self, alter_lauf, tmp_path):
        aufgabe, _alt, ordner = alter_lauf
        stand = lies_checkpoint(ordner / "checkpoint.npz")
        with pytest.raises(ValueError, match="Verlauf"):
            fuehre_lauf_aus(
                aufgabe,
                konstanten=Konstanten(max_iterationen=4),
                start=stand.x,
                erste_iteration=stand.iteration,
                abschluss_verlauf=lies_protokoll(ordner / "verlauf.jsonl")[:-1],
            )

    def test_ohne_entwurf_bricht_es_ab(self, alter_lauf):
        aufgabe, _alt, ordner = alter_lauf
        with pytest.raises(ValueError, match="Entwurf"):
            fuehre_lauf_aus(
                aufgabe,
                konstanten=Konstanten(max_iterationen=4),
                erste_iteration=4,
                abschluss_verlauf=lies_protokoll(ordner / "verlauf.jsonl"),
            )


class TestDerVerlaufKommtZurueck:
    def test_zeilen_ueberleben_die_datei(self, tmp_path: Path):
        lauf = fuehre_lauf_aus(
            _kragarm(),
            konstanten=Konstanten(max_iterationen=3),
            protokoll_datei=tmp_path / "verlauf.jsonl",
        )
        assert lies_protokoll(tmp_path / "verlauf.jsonl") == lauf.ergebnis.protokoll

    def test_eine_fehlende_datei_wird_gemeldet(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError, match="Verlauf"):
            lies_protokoll(tmp_path / "fehlt.jsonl")


class TestImProjekt:
    """Über `rechne_projekt(..., fertigstellen_aus=...)` wie das Fenster."""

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

    def _neu(self, projekt: Path, feldglaettung: float | None = None, melde=None) -> Path:
        from voxwerk.config import projektdatei as pd
        from voxwerk.projekt import rechne_projekt

        offen = pd.oeffne_projekt(projekt)
        kfg = Path(offen.konfiguration)
        if feldglaettung is not None:
            text = kfg.read_text(encoding="utf-8")
            assert "feldglaettung_voxel: 0.0" in text
            kfg.write_text(
                text.replace("feldglaettung_voxel: 0.0", f"feldglaettung_voxel: {feldglaettung}"),
                encoding="utf-8",
            )
        ziel = pd.naechster_lauf(projekt)
        rechne_projekt(
            kfg,
            ziel,
            kein_nachweis=True,
            fertigstellen_aus=pd.ergebnisordner(projekt) / "lauf_001",
            melde=melde or (lambda _s: None),
        )
        return ziel

    def test_ein_lauf_legt_seinen_entwurf_ab(self, projekt: Path):
        from voxwerk.config import projektdatei as pd

        assert (pd.ergebnisordner(projekt) / "lauf_001" / "entwurf.npz").is_file()

    def test_der_entwurf_kommt_in_die_projektdatei(self, projekt: Path):
        import zipfile

        with zipfile.ZipFile(projekt) as z:
            assert "ergebnisse/lauf_001/entwurf.npz" in z.namelist()

    def test_das_dichtefeld_bleibt_das_netz_folgt_der_neuen_rundung(self, projekt: Path):
        from voxwerk.config import projektdatei as pd

        alt = pd.ergebnisordner(projekt) / "lauf_001"
        neu = self._neu(projekt, feldglaettung=2.0)
        assert np.array_equal(
            np.load(neu / "dichtefeld.npz")["dichte"], np.load(alt / "dichtefeld.npz")["dichte"]
        )
        assert (neu / "ergebnis.stl").read_bytes() != (alt / "ergebnis.stl").read_bytes()
        assert (neu / "verlauf.jsonl").read_text(encoding="utf-8") == (
            alt / "verlauf.jsonl"
        ).read_text(encoding="utf-8")

    def test_der_bericht_sagt_woher_der_entwurf_kommt(self, projekt: Path):
        neu = self._neu(projekt, feldglaettung=2.0)
        html = (neu / "bericht.html").read_text(encoding="utf-8")
        assert "Neu fertiggestellt aus" in html and "lauf_001" in html

    def test_das_protokoll_sagt_es_auch(self, projekt: Path):
        zeilen: list[str] = []
        self._neu(projekt, feldglaettung=2.0, melde=zeilen.append)
        assert any("Neu fertigstellen" in z and "keine neue Iteration" in z for z in zeilen)
        assert not any("Iteration" in z and "s/It" in z for z in zeilen)

    def test_eine_andere_aufgabe_wird_abgelehnt(self, projekt: Path):
        from voxwerk.config import projektdatei as pd
        from voxwerk.projekt import rechne_projekt

        offen = pd.oeffne_projekt(projekt)
        kfg = Path(offen.konfiguration)
        text = kfg.read_text(encoding="utf-8")
        kfg.write_text(text.replace("prozent: 50", "prozent: 40"), encoding="utf-8")
        assert "prozent: 40" in kfg.read_text(encoding="utf-8")
        with pytest.raises(ValueError, match="gehört nicht zu dieser Aufgabe"):
            rechne_projekt(
                kfg,
                pd.naechster_lauf(projekt),
                kein_nachweis=True,
                fertigstellen_aus=pd.ergebnisordner(projekt) / "lauf_001",
                melde=lambda _s: None,
            )

    def test_ein_lauf_ohne_entwurf_wird_gemeldet(self, projekt: Path):
        from voxwerk.config import projektdatei as pd
        from voxwerk.projekt import rechne_projekt

        alt = pd.ergebnisordner(projekt) / "lauf_001"
        (alt / "entwurf.npz").unlink()
        (alt / "checkpoint.npz").unlink(missing_ok=True)
        offen = pd.oeffne_projekt(projekt)
        with pytest.raises(ValueError, match="neu fertigstellen"):
            rechne_projekt(
                Path(offen.konfiguration),
                pd.naechster_lauf(projekt),
                kein_nachweis=True,
                fertigstellen_aus=alt,
                melde=lambda _s: None,
            )


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")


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
    @pytest.fixture
    def offen(self, fenster, tmp_path: Path, monkeypatch):
        from test_glaettung_einstellbar import _dialoge

        from voxwerk.config import projektdatei as pd

        _dialoge(monkeypatch)
        datei = TestImProjekt.projekt.__wrapped__(TestImProjekt(), tmp_path)
        fenster.oeffne(datei)
        fenster._zeige_ergebnis(pd.ergebnisordner(datei) / "lauf_001")
        return fenster, pd.ergebnisordner(datei) / "lauf_001"

    def test_ohne_ergebnis_ist_der_knopf_aus(self, fenster) -> None:
        assert not fenster._knopf_neu_fertig.isEnabled()

    def test_mit_ergebnis_ist_er_an(self, offen) -> None:
        f, _lauf = offen
        assert f._knopf_neu_fertig.isEnabled()

    def test_der_knopf_startet_den_lauf_aus_dem_gezeigten(self, offen, monkeypatch) -> None:
        f, lauf = offen
        gestartet: list = []
        monkeypatch.setattr(f, "_starte_laufwerk", lambda **k: gestartet.append(f._letzter_lauf))
        f._feldglaettung.setValue(25)
        f._neu_fertigstellen()
        assert len(gestartet) == 1
        angaben = gestartet[0]
        assert Path(angaben["fertigstellen_aus"]) == lauf
        assert angaben["keine_nachrechnung"] is True
        assert Path(angaben["ziel"]).name == "lauf_002"

    def test_ein_alter_lauf_wird_gemeldet_statt_gerechnet(self, offen, monkeypatch) -> None:
        f, lauf = offen
        (lauf / "entwurf.npz").unlink()
        (lauf / "checkpoint.npz").unlink(missing_ok=True)
        gesagt: list = []
        monkeypatch.setattr(
            qt.QMessageBox, "information", staticmethod(lambda *a, **k: gesagt.append(a))
        )
        gestartet: list = []
        monkeypatch.setattr(f, "_starte_laufwerk", lambda **k: gestartet.append(1))
        f._neu_fertigstellen()
        assert gestartet == [] and gesagt
