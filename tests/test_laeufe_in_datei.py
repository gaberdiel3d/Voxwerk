# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Läufe stecken in der Projektdatei, wie bei einer 3MF (14.11.2026).

Nutzer: "ich will einfach nur, dass es funktioniert wie eine 3MF-Datei beim Drucker": eine Datei,
alles drin, auch alle Läufe. Vorher lagen die Läufe in `<Name>_ergebnisse` NEBEN der Datei; wer nur
die Datei kopierte, verlor sie.

Der Entwurf: Die Datei ist die Wahrheit. Die Läufe arbeiten in einem **Arbeitsordner**
(`ergebnisordner`, im Arbeitsordner des Programms, nicht neben der Datei); beim Öffnen kommen sie
aus der Datei dorthin, nach jedem Lauf und beim Speichern gehen sie in die Datei. Nicht in die Datei
kommen der Checkpoint (rund 10 MB, nur zum Fortsetzen) und STEP-Exporte (38 bis 290 MB, jederzeit
neu erzeugbar).
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest
from test_config import KONFIGURATION, MATERIAL
from test_projektdatei import _packe

trimesh = pytest.importorskip("trimesh")

from voxwerk.config import projektdatei as pd  # noqa: E402


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture
def quelle(tmp_path: Path) -> Path:
    """Ein Projektordner im alten Stil: Konfiguration, Material, Bauteil."""
    ordner = tmp_path / "quelle"
    (ordner / "materials").mkdir(parents=True)
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (ordner / "bauteil.stl").write_bytes(b"solid x\nendsolid x\n")
    return ordner / "lauf.yaml"


def _lauf(projekt: Path, nummer: int, *, inhalt: bytes = b"stl", urteil: str = "bestanden") -> Path:
    """Ein Lauf im Arbeitsordner, wie ihn eine Rechnung hinterlässt (mit Checkpoint und STEP)."""
    ordner = pd.ergebnisordner(projekt) / f"lauf_{nummer:03d}"
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "status.json").write_text(json.dumps({"urteil": urteil}), encoding="utf-8")
    (ordner / "ergebnis.stl").write_bytes(inhalt * 50)
    (ordner / "bericht.html").write_text("<html>Bericht</html>", encoding="utf-8")
    (ordner / "werte").mkdir(exist_ok=True)
    (ordner / "werte" / "material.yaml").write_text("name: x\n", encoding="utf-8")
    (ordner / "checkpoint.npz").write_bytes(b"c" * 400)
    (ordner / "ergebnis.step").write_bytes(b"s" * 400)
    return ordner


def _namen(datei: Path) -> set[str]:
    with zipfile.ZipFile(datei) as z:
        return set(z.namelist())


def _anderer_rechner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str = "rechner2"
) -> None:
    """Der Arbeitsordner eines anderen Rechners: leer, nichts aus dem ersten bekannt."""
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / name))


class TestInDieDateiUebernehmen:
    def test_die_laeufe_stehen_danach_in_der_datei(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        assert pd.uebernimm_laeufe(datei) is True
        namen = _namen(datei)
        assert {
            "ergebnisse/lauf_001/status.json",
            "ergebnisse/lauf_001/ergebnis.stl",
            "ergebnisse/lauf_001/bericht.html",
            "ergebnisse/lauf_001/werte/material.yaml",
        } <= namen

    def test_checkpoint_und_step_kommen_nicht_mit(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        namen = _namen(datei)
        assert not any(n.endswith("checkpoint.npz") for n in namen)
        assert not any(n.endswith((".step", ".stp")) for n in namen if n.startswith("ergebnisse/"))

    def test_die_einstellungen_bleiben_unveraendert(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        with zipfile.ZipFile(datei) as z:
            vorher = {n: z.read(n) for n in z.namelist()}
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        with zipfile.ZipFile(datei) as z:
            for n, inhalt in vorher.items():
                assert z.read(n) == inhalt, n

    def test_die_datei_bleibt_eine_gueltige_projektdatei(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        vorher = pd.lies_projekt(datei)
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        nachher = pd.lies_projekt(datei)
        assert nachher.dateien == vorher.dateien  # die Läufe zählen nicht zum Bauteil
        assert nachher.meta == vorher.meta

    def test_ohne_aenderung_wird_nicht_neu_geschrieben(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        assert pd.uebernimm_laeufe(datei) is True
        stand = datei.stat().st_mtime_ns
        assert pd.uebernimm_laeufe(datei) is False
        assert datei.stat().st_mtime_ns == stand

    def test_ein_neuer_lauf_kommt_dazu_die_alten_bleiben(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        _lauf(datei, 2, inhalt=b"zwei")
        pd.uebernimm_laeufe(datei)
        namen = _namen(datei)
        assert "ergebnisse/lauf_001/ergebnis.stl" in namen
        assert "ergebnisse/lauf_002/ergebnis.stl" in namen

    def test_ein_fehler_beim_schreiben_laesst_die_alte_datei_heil(
        self,
        quelle: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        vorher = datei.read_bytes()
        _lauf(datei, 2)

        def kaputt(*a, **k):
            raise OSError("Platte voll (Probe)")

        monkeypatch.setattr(pd.os, "replace", kaputt)  # der letzte Schritt jedes Schreibwegs
        with pytest.raises(OSError, match="Platte voll"):
            pd.uebernimm_laeufe(datei)
        assert datei.read_bytes() == vorher
        assert not list(tmp_path.glob("*.tmp"))


class TestSchnellerSchreiben:
    """Ein **neuer** Lauf wird an die Datei gehängt (rohe Kopie plus neuer Eintrag), statt alle
    vorhandenen Läufe neu zu komprimieren: 3,6 s bei 20 Läufen vorher (14.11.2026)."""

    @staticmethod
    def _eintraege(datei: Path) -> dict[str, tuple[int, int, int]]:
        with zipfile.ZipFile(datei) as z:
            return {
                i.filename: (i.header_offset, i.compress_size, i.CRC)
                for i in z.infolist()
                if i.filename.startswith("ergebnisse/")
            }

    def test_vorhandene_eintraege_bleiben_an_ihrer_stelle(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        vorher = self._eintraege(datei)
        _lauf(datei, 2, inhalt=b"zwei")
        pd.uebernimm_laeufe(datei)
        nachher = self._eintraege(datei)
        for name, wert in vorher.items():
            assert nachher[name] == wert, f"{name} wurde neu geschrieben"
        assert any(n.startswith("ergebnisse/lauf_002/") for n in nachher)

    def test_ein_neuer_lauf_kopiert_keinen_vorhandenen_eintrag_neu(
        self, quelle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Gezählt statt geschätzt: Beim Anhängen wird kein vorhandener Eintrag gelesen und neu
        komprimiert (`_kopiere_eintrag`); beim Neuschreiben wäre es jeder."""
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        aufrufe: list[str] = []
        echt = pd._kopiere_eintrag

        def zaehle(z_ein, info, z_aus):
            aufrufe.append(info.filename)
            return echt(z_ein, info, z_aus)

        monkeypatch.setattr(pd, "_kopiere_eintrag", zaehle)
        _lauf(datei, 2, inhalt=b"zwei")
        pd.uebernimm_laeufe(datei)
        assert aufrufe == [], f"Neu kopiert wurden: {aufrufe}"

    def test_ein_geaenderter_lauf_schreibt_dagegen_alles_neu(
        self, quelle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Die Gegenprobe zum Zähler: Der Zähler darf nicht immer null zeigen."""
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1, inhalt=b"alt")
        pd.uebernimm_laeufe(datei)
        aufrufe: list[str] = []
        echt = pd._kopiere_eintrag
        monkeypatch.setattr(
            pd, "_kopiere_eintrag", lambda a, b, c: (aufrufe.append(b.filename), echt(a, b, c))[1]
        )
        _lauf(datei, 1, inhalt=b"NEU")
        pd.uebernimm_laeufe(datei)
        assert aufrufe, "Beim Ersetzen müssen die übrigen Einträge neu kopiert werden."

    def test_die_datei_ist_danach_vollstaendig_gueltig(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        _lauf(datei, 2, inhalt=b"zwei")
        pd.uebernimm_laeufe(datei)
        with zipfile.ZipFile(datei) as z:
            assert z.testzip() is None
            assert len(z.namelist()) == len(set(z.namelist()))
        assert pd.lies_projekt(datei).meta["name"] == "Probe"

    def test_ein_geaenderter_lauf_wird_ersetzt_ohne_doppelte_eintraege(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1, inhalt=b"alt")
        pd.uebernimm_laeufe(datei)
        _lauf(datei, 1, inhalt=b"NEU")  # derselbe Lauf, anderer Inhalt
        assert pd.uebernimm_laeufe(datei) is True
        with zipfile.ZipFile(datei) as z:
            namen = z.namelist()
            assert namen.count("ergebnisse/lauf_001/ergebnis.stl") == 1
            assert z.read("ergebnisse/lauf_001/ergebnis.stl") == b"NEU" * 50
            assert z.testzip() is None

    def test_mehrere_neue_laeufe_auf_einmal(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        for n in (1, 2, 3):
            _lauf(datei, n, inhalt=bytes([65 + n]))
        pd.uebernimm_laeufe(datei)
        namen = _namen(datei)
        for n in (1, 2, 3):
            assert f"ergebnisse/lauf_{n:03d}/ergebnis.stl" in namen


class TestLaufLoeschen:
    def _drei(self, quelle: Path, tmp_path: Path) -> Path:
        datei = _packe(quelle, tmp_path / "p.sopt")
        for n in (1, 2, 3):
            _lauf(datei, n, inhalt=bytes([64 + n]))
        pd.uebernimm_laeufe(datei)
        return datei

    def test_der_lauf_ist_aus_datei_und_arbeitsordner_weg(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = self._drei(quelle, tmp_path)
        pd.loesche_lauf(datei, 2)
        namen = _namen(datei)
        assert not any(n.startswith("ergebnisse/lauf_002/") for n in namen)
        assert "ergebnisse/lauf_001/ergebnis.stl" in namen
        assert "ergebnisse/lauf_003/ergebnis.stl" in namen
        assert not (pd.ergebnisordner(datei) / "lauf_002").exists()
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1, 3]

    def test_die_einstellungen_bleiben_unveraendert(self, quelle: Path, tmp_path: Path) -> None:
        datei = self._drei(quelle, tmp_path)
        with zipfile.ZipFile(datei) as z:
            vorher = {n: z.read(n) for n in z.namelist() if not n.startswith("ergebnisse/")}
        pd.loesche_lauf(datei, 1)
        with zipfile.ZipFile(datei) as z:
            for n, inhalt in vorher.items():
                assert z.read(n) == inhalt, n
            assert z.testzip() is None

    def test_ein_geloeschter_lauf_kommt_nicht_von_selbst_zurueck(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        datei = self._drei(quelle, tmp_path)
        pd.loesche_lauf(datei, 2)
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1, 3]  # derselbe Rechner
        kopie = tmp_path / "k.sopt"
        shutil.copy2(datei, kopie)
        _anderer_rechner(tmp_path, monkeypatch)
        assert [x.nummer for x in pd.lies_laeufe(kopie)] == [1, 3]  # ein anderer Rechner

    def test_ein_unbekannter_lauf_wird_deutsch_gemeldet(self, quelle: Path, tmp_path: Path) -> None:
        datei = self._drei(quelle, tmp_path)
        with pytest.raises(ValueError, match="lauf_009"):
            pd.loesche_lauf(datei, 9)
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1, 2, 3]

    def test_ein_fehler_laesst_alles_wie_es_war(
        self, quelle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        datei = self._drei(quelle, tmp_path)
        vorher = datei.read_bytes()
        echtes_replace = pd.os.replace

        def kaputt(quelle_, ziel_):
            if str(ziel_).endswith(".sopt"):
                raise OSError("Platte voll (Probe)")
            return echtes_replace(quelle_, ziel_)  # das Umbenennen des Laufordners geht

        with monkeypatch.context() as m:  # nur dieser Eingriff; die Ordner der Fixture bleiben
            m.setattr(pd.os, "replace", kaputt)
            with pytest.raises(OSError, match="Platte voll"):
                pd.loesche_lauf(datei, 2)
        assert datei.read_bytes() == vorher
        assert (pd.ergebnisordner(datei) / "lauf_002" / "ergebnis.stl").is_file()
        assert not list(tmp_path.glob("*.tmp"))
        assert not list(pd.ergebnisordner(datei).glob("*.loeschen"))

    def test_ein_lauf_nur_im_arbeitsordner_laesst_sich_loeschen(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = self._drei(quelle, tmp_path)
        _lauf(datei, 4)  # fertig, aber noch nicht in der Datei
        pd.loesche_lauf(datei, 4)
        assert not (pd.ergebnisordner(datei) / "lauf_004").exists()
        assert not any(n.startswith("ergebnisse/lauf_004/") for n in _namen(datei))

    def test_ein_lauf_nur_in_der_datei_laesst_sich_loeschen(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        datei = self._drei(quelle, tmp_path)
        _anderer_rechner(tmp_path, monkeypatch)  # leerer Arbeitsordner, Lauf nur in der Datei
        pd.loesche_lauf(datei, 3)
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1, 2]

    def test_die_nummer_des_geloeschten_letzten_laufs_wird_wieder_vergeben(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        """Dokumentiert, nicht beschönigt: Nach dem Löschen von lauf_003 heißt der nächste wieder
        lauf_003."""
        datei = self._drei(quelle, tmp_path)
        pd.loesche_lauf(datei, 3)
        assert pd.naechster_lauf(datei).name == "lauf_003"

    def test_ein_alter_ergebnisordner_neben_der_datei_bringt_ihn_nicht_zurueck(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        shutil.rmtree(pd.ergebnisordner(datei))  # diese Datei war hier noch nie offen
        alt = tmp_path / "p_ergebnisse" / "lauf_001"
        alt.mkdir(parents=True)
        (alt / "ergebnis.stl").write_bytes(b"alt")
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1]  # wird übernommen
        pd.loesche_lauf(datei, 1)
        assert pd.lies_laeufe(datei) == []  # der alte Ordner wird nicht noch einmal übernommen


class TestAufEinemAnderenRechner:
    def test_die_laeufe_stehen_in_der_liste(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1, urteil="bestanden")
        _lauf(datei, 2, urteil="beanstandet")
        pd.uebernimm_laeufe(datei)

        kopie = tmp_path / "irgendwo" / "Anderer Name.sopt"
        kopie.parent.mkdir()
        shutil.copy2(datei, kopie)
        _anderer_rechner(tmp_path, monkeypatch)

        laeufe = pd.lies_laeufe(kopie)
        assert [(x.nummer, x.urteil) for x in laeufe] == [(1, "bestanden"), (2, "beanstandet")]
        assert all(x.hat_ergebnis and x.hat_bericht for x in laeufe)

    def test_der_inhalt_der_laeufe_ist_derselbe(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1, inhalt=b"abc")
        pd.uebernimm_laeufe(datei)
        kopie = tmp_path / "k.sopt"
        shutil.copy2(datei, kopie)
        _anderer_rechner(tmp_path, monkeypatch)
        lauf = pd.letzter_lauf(kopie)
        assert lauf is not None
        assert (lauf / "ergebnis.stl").read_bytes() == b"abc" * 50
        assert (lauf / "werte" / "material.yaml").read_text(encoding="utf-8") == "name: x\n"

    def test_die_zeit_des_laufs_bleibt_erhalten(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        """Die Läufeliste zeigt, wann gerechnet wurde, nicht, wann entpackt wurde."""
        import datetime
        import os

        datei = _packe(quelle, tmp_path / "p.sopt")
        lauf = _lauf(datei, 1)
        damals = datetime.datetime(2026, 11, 13, 13, 6, 0).timestamp()
        for f in [*lauf.rglob("*"), lauf]:
            os.utime(f, (damals, damals))
        pd.uebernimm_laeufe(datei)
        kopie = tmp_path / "k.sopt"
        shutil.copy2(datei, kopie)
        _anderer_rechner(tmp_path, monkeypatch)
        angelegt = pd.lies_laeufe(kopie)[0].angelegt
        assert abs((angelegt - datetime.datetime.fromtimestamp(damals)).total_seconds()) < 5

    def test_die_naechste_nummer_zaehlt_weiter(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        _lauf(datei, 2)
        pd.uebernimm_laeufe(datei)
        kopie = tmp_path / "k.sopt"
        shutil.copy2(datei, kopie)
        _anderer_rechner(tmp_path, monkeypatch)
        assert pd.naechster_lauf(kopie).name == "lauf_003"

    def test_der_arbeitsordner_des_projekts_enthaelt_die_laeufe_nicht(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        offen = pd.oeffne_projekt(datei)
        assert not (offen.arbeitsordner / "ergebnisse").exists()

    def test_oeffnen_ersetzt_den_arbeitsordner_ohne_die_laeufe_zu_verlieren(
        self,
        quelle: Path,
        tmp_path: Path,
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        pd.oeffne_projekt(datei)
        pd.oeffne_projekt(datei)  # zweimal: der Arbeitsordner wird jedes Mal ersetzt
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1]

    def test_ein_ergebnisordner_neben_der_datei_ist_nicht_mehr_noetig(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        assert not (tmp_path / "p_ergebnisse").exists()
        assert pd.ergebnisordner(datei).parent != tmp_path


class TestSpeichern:
    def test_neu_packen_ueber_eine_datei_mit_laeufen_behaelt_sie(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        """Speichern im Fenster packt die Datei neu; die Läufe dürfen dabei nicht verschwinden."""
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        _packe(quelle, datei)  # Speichern
        assert "ergebnisse/lauf_001/ergebnis.stl" in _namen(datei)

    def test_neu_packen_behaelt_auch_laeufe_die_dieser_rechner_nicht_kennt(
        self,
        quelle: Path,
        tmp_path: Path,
        monkeypatch,
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        pd.uebernimm_laeufe(datei)
        _anderer_rechner(tmp_path, monkeypatch)  # leerer Arbeitsordner, Datei trägt den Lauf
        _packe(quelle, datei)
        assert "ergebnisse/lauf_001/ergebnis.stl" in _namen(datei)

    def test_speichern_unter_nimmt_die_laeufe_mit(self, quelle: Path, tmp_path: Path) -> None:
        alt = _packe(quelle, tmp_path / "alt.sopt")
        _lauf(alt, 1)
        pd.uebernimm_laeufe(alt)
        neu = _packe(quelle, tmp_path / "neu.sopt")
        pd.kopiere_laeufe(alt, neu)
        assert "ergebnisse/lauf_001/ergebnis.stl" in _namen(neu)
        assert [x.nummer for x in pd.lies_laeufe(neu)] == [1]
        assert [x.nummer for x in pd.lies_laeufe(alt)] == [1]  # die alte bleibt, wie sie war


class TestNochNichtGespeicherteLaeufe:
    def test_ein_lauf_im_arbeitsordner_wird_beim_naechsten_oeffnen_in_die_datei_genommen(
        self,
        quelle: Path,
        tmp_path: Path,
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        pd.lies_laeufe(datei)  # Arbeitsordner anlegen
        _lauf(datei, 1)  # Lauf fertig, Programm vor dem Übernehmen beendet
        assert not any(n.startswith("ergebnisse/") for n in _namen(datei))
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1]
        assert "ergebnisse/lauf_001/ergebnis.stl" in _namen(datei)

    def test_eine_geaenderte_datei_gewinnt_bei_gleichem_namen(
        self, quelle: Path, tmp_path: Path, monkeypatch
    ) -> None:
        """Die Datei ist die Wahrheit: Kommt sie von einem anderen Rechner mit anderem `lauf_001`,
        gilt ihr Inhalt."""
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1, inhalt=b"neu")
        pd.uebernimm_laeufe(datei)
        fremd = tmp_path / "fremd.sopt"
        shutil.copy2(datei, fremd)
        # anderer Rechner mit eigenem lauf_001, dann bringt er die fremde Datei an die alte Stelle
        _anderer_rechner(tmp_path, monkeypatch, "rechner3")
        pd.lies_laeufe(fremd)
        shutil.copy2(fremd, tmp_path / "ziel.sopt")
        lauf = pd.letzter_lauf(tmp_path / "ziel.sopt")
        assert (lauf / "ergebnis.stl").read_bytes() == b"neu" * 50


class TestAlteErgebnisordnerUebernehmen:
    def test_ein_ergebnisordner_neben_der_datei_kommt_in_die_datei(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        shutil.rmtree(pd.ergebnisordner(datei))  # diese Datei war auf diesem Rechner noch nie offen
        alt = tmp_path / "p_ergebnisse" / "lauf_001"
        alt.mkdir(parents=True)
        (alt / "status.json").write_text('{"urteil": "bestanden"}', encoding="utf-8")
        (alt / "ergebnis.stl").write_bytes(b"alt")
        assert [x.nummer for x in pd.lies_laeufe(datei)] == [1]
        assert "ergebnisse/lauf_001/ergebnis.stl" in _namen(datei)
        assert (alt / "ergebnis.stl").is_file()  # der alte Ordner bleibt unberührt


class TestSicherheit:
    def test_ein_pfad_der_aus_dem_ordner_ausbricht_wird_abgelehnt(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        boese = tmp_path / "boese.sopt"
        with zipfile.ZipFile(datei) as z, zipfile.ZipFile(boese, "w") as neu:
            for n in z.namelist():
                neu.writestr(n, z.read(n))
            neu.writestr("ergebnisse/lauf_001/../../../evil.txt", "x")
        with pytest.raises(ValueError):
            pd.lies_laeufe(boese)
        assert not (tmp_path / "evil.txt").exists()


class TestArchiv:
    def test_das_archiv_traegt_die_datei_ohne_eingebettete_laeufe_und_die_laeufe_als_ordner(
        self,
        quelle: Path,
        tmp_path: Path,
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        _lauf(datei, 1)
        _lauf(datei, 2)
        pd.uebernimm_laeufe(datei)
        archiv = pd.packe_archiv(datei, tmp_path / "a.zip", laeufe=[2])
        namen = _namen(archiv)
        assert "p.sopt" in namen
        assert "p_ergebnisse/lauf_002/ergebnis.stl" in namen
        assert not any("lauf_001" in n for n in namen)
        with zipfile.ZipFile(archiv) as z, z.open("p.sopt") as f:
            inner = Path(tmp_path / "inner.sopt")
            inner.write_bytes(f.read())
        assert not any(n.startswith("ergebnisse/") for n in _namen(inner))
