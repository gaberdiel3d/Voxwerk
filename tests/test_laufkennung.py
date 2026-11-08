"""Woran ein Lauf erkennt, dass er zur Aufgabe gehoert -- und was er nicht überschreibt.

**Zwei Befunde aus derselben Durchsicht (24.10.2026).**

1. Die Checkpoint-Kennung trug den Hash der **Konfigurationsdatei**.
   Ändert sich das STEP oder das Materialprofil bei unveränderter
   Konfiguration, galt der Checkpoint weiter als passend -- und
   `fortsetze` rechnete bitgenau an einem anderen Bauteil weiter.
2. Jeder Lauf schreibt in den Ordner `ergebnis` neben der
   Konfiguration und überschrieb den vorigen ohne Nachfrage. Nach einer
   halben Stunde Rechnen ist das stiller Datenverlust.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

trimesh = pytest.importorskip("trimesh")

WURZEL = Path(__file__).resolve().parents[1]

from test_projekt import KONFIGURATION  # noqa: E402  (dieselbe kleinste Aufgabe)

from strukturoptimierer.config.lesen import (  # noqa: E402
    datei_hash,
    mitgelieferte_profile,
)


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(tmp_path / "bauteil.stl")
    datei = tmp_path / "lauf.yaml"
    datei.write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "materials").mkdir()
    shutil.copy(
        mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials" / "pla_basic.yaml"
    )
    return datei


class TestDerDateihash:
    def test_gleicher_inhalt_gleicher_hash(self, tmp_path: Path):
        (tmp_path / "a").write_bytes(b"\x00\x01binaer")
        (tmp_path / "b").write_bytes(b"\x00\x01binaer")
        assert datei_hash(tmp_path / "a") == datei_hash(tmp_path / "b")

    def test_ein_byte_unterschied_genuegt(self, tmp_path: Path):
        (tmp_path / "a").write_bytes(b"\x00\x01binaer")
        (tmp_path / "b").write_bytes(b"\x00\x02binaer")
        assert datei_hash(tmp_path / "a") != datei_hash(tmp_path / "b")

    def test_ueber_bytes_und_nicht_ueber_text(self, tmp_path: Path):
        """STL und STEP sind teils binaer; als Text gelesen scheiterte
        das oder veraenderte Zeilenenden."""
        (tmp_path / "binaer.stl").write_bytes(bytes(range(256)))
        assert len(datei_hash(tmp_path / "binaer.stl")) == 64

    def test_eine_fehlende_datei_wird_gemeldet(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError, match="gibtsnicht"):
            datei_hash(tmp_path / "gibtsnicht.stl")


class TestDieKennung:
    def _kennung(self, pfad: Path) -> dict[str, str]:
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.projekt import _kennung

        konfiguration = lies_konfiguration(pfad)
        aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
        return _kennung(pfad, aufbau, konfiguration)

    def test_sie_nennt_bauteil_und_werkstoff(self, projekt: Path):
        kennung = self._kennung(projekt)
        assert "bauteil" in kennung and "werkstoff" in kennung

    def test_ein_geaendertes_bauteil_aendert_die_kennung(self, projekt: Path):
        """Der eigentliche Punkt: Die Konfiguration bleibt gleich."""
        vorher = self._kennung(projekt)
        groesser = trimesh.creation.box(extents=(24.0, 12.0, 8.0))
        groesser.apply_translation([12.0, 6.0, 4.0])
        groesser.export(projekt.parent / "bauteil.stl")
        assert self._kennung(projekt)["bauteil"] != vorher["bauteil"]

    def test_ein_geaendertes_materialprofil_ebenso(self, projekt: Path):
        vorher = self._kennung(projekt)
        profil = projekt.parent / "materials" / "pla_basic.yaml"
        profil.write_text(
            profil.read_text(encoding="utf-8") + "\n# nachträglich geändert\n", encoding="utf-8"
        )
        assert self._kennung(projekt)["werkstoff"] != vorher["werkstoff"]

    def test_unveraendert_bleibt_sie_gleich(self, projekt: Path):
        assert self._kennung(projekt) == self._kennung(projekt)


class TestDieMarkerdateien:
    """Markerdateien gehoeren zur Aufgabe wie STEP und Materialprofil.

    Aendert sich eine Marker-STL bei gleichem Pfad und gleicher YAML, ist
    die Lasteinleitung eine andere; der Checkpoint darf dann nicht passen.
    """

    @pytest.fixture
    def ordner(self, tmp_path: Path) -> Path:
        from test_config import KONFIGURATION as KONFIG_TEXT
        from test_config import MATERIAL

        (tmp_path / "materials").mkdir()
        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "lauf.yaml").write_text(KONFIG_TEXT, encoding="utf-8")
        (tmp_path / "bauteil.stl").write_text("", encoding="utf-8")
        return tmp_path

    @staticmethod
    def _dreieck(pfad: Path, z: float) -> None:
        netz = trimesh.Trimesh(
            vertices=[[0.0, 0.0, z], [1.0, 0.0, z], [0.0, 1.0, z]], faces=[[0, 1, 2]], process=False
        )
        netz.export(str(pfad))

    @staticmethod
    def _lies(ordner: Path, aenderung):
        from test_config import schreibe

        from strukturoptimierer.config.lesen import lies_konfiguration

        pfad = schreibe(ordner, aenderung)
        return pfad, lies_konfiguration(pfad)

    @staticmethod
    def _aufbau():
        from types import SimpleNamespace

        return SimpleNamespace(
            aufgabe=SimpleNamespace(
                gitter=SimpleNamespace(nelx=4, nely=3, nelz=2),
                zonen=SimpleNamespace(n_aktiv=17),
            ),
            bettflaeche=SimpleNamespace(name="flach"),
        )

    def test_ohne_markerdatei_kein_hash(self, ordner: Path):
        from strukturoptimierer.projekt import _marker_hash

        _, konfiguration = self._lies(ordner, lambda _d: None)
        assert _marker_hash(konfiguration) is None

    def test_gleicher_inhalt_gleicher_hash_anderer_inhalt_anderer(self, ordner: Path):
        from test_config import _mit_markerdatei

        from strukturoptimierer.projekt import _marker_hash

        self._dreieck(ordner / "flaeche.stl", 0.0)
        _, konfiguration = self._lies(ordner, _mit_markerdatei)
        vorher = _marker_hash(konfiguration)
        assert vorher is not None and len(vorher) == 64
        assert _marker_hash(konfiguration) == vorher

        self._dreieck(ordner / "flaeche.stl", 2.0)  # gleicher Pfad, anderer Inhalt
        assert _marker_hash(konfiguration) != vorher

    def test_vertauschte_markerdateien_aendern_den_hash(self, ordner: Path):
        from strukturoptimierer.projekt import _marker_hash

        self._dreieck(ordner / "a.stl", 0.0)
        self._dreieck(ordner / "b.stl", 3.0)

        def lager_a_kraft_b(daten) -> None:
            daten["lager"][0]["auswahl"] = {"markerdatei": {"datei": "a.stl"}}
            daten["kraefte"][0]["auswahl"] = {"markerdatei": {"datei": "b.stl"}}

        def lager_b_kraft_a(daten) -> None:
            daten["lager"][0]["auswahl"] = {"markerdatei": {"datei": "b.stl"}}
            daten["kraefte"][0]["auswahl"] = {"markerdatei": {"datei": "a.stl"}}

        _, eins = self._lies(ordner, lager_a_kraft_b)
        _, zwei = self._lies(ordner, lager_b_kraft_a)
        assert _marker_hash(eins) != _marker_hash(zwei)

    def test_eine_fehlende_markerdatei_wird_gemeldet(self, ordner: Path):
        from test_config import _mit_markerdatei

        from strukturoptimierer.projekt import _marker_hash

        _, konfiguration = self._lies(ordner, _mit_markerdatei)
        with pytest.raises(FileNotFoundError, match="flaeche.stl"):
            _marker_hash(konfiguration)

    def test_die_kennung_nennt_marker_nur_mit_markerdatei(self, ordner: Path):
        from test_config import _mit_markerdatei

        from strukturoptimierer.projekt import _kennung

        pfad, ohne = self._lies(ordner, lambda _d: None)
        assert "marker" not in _kennung(pfad, self._aufbau(), ohne)

        self._dreieck(ordner / "flaeche.stl", 0.0)
        pfad, mit = self._lies(ordner, _mit_markerdatei)
        assert "marker" in _kennung(pfad, self._aufbau(), mit)

    def test_der_checkpoint_meldet_eine_geaenderte_markerdatei(self, tmp_path: Path):
        import numpy as np

        from strukturoptimierer.optimize.schleife import lies_checkpoint, schreibe_checkpoint

        datei = tmp_path / "c.npz"
        schreibe_checkpoint(datei, np.full(5, 0.4), 7, 1.0, {}, {"lage": "flach", "marker": "a"})
        abweichungen = lies_checkpoint(datei).passt_zu({"lage": "flach", "marker": "b"})
        assert len(abweichungen) == 1 and abweichungen[0].startswith("marker")

    def test_ein_alter_checkpoint_ohne_marker_gilt_nicht_als_abweichend(self, tmp_path: Path):
        import numpy as np

        from strukturoptimierer.optimize.schleife import lies_checkpoint, schreibe_checkpoint

        datei = tmp_path / "c.npz"
        schreibe_checkpoint(datei, np.full(5, 0.4), 7, 1.0, {}, {"lage": "flach"})
        assert lies_checkpoint(datei).passt_zu({"lage": "flach", "marker": "b"}) == []


class TestDerUeberschreibschutz:
    def test_ein_zweiter_lauf_in_denselben_ordner_bricht_ab(self, projekt: Path):
        from strukturoptimierer import projekt as modul

        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )
        with pytest.raises(ValueError, match="überschreiben"):
            modul.rechne_projekt(
                projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
            )

    def test_mit_erlaubnis_geht_es(self, projekt: Path):
        from strukturoptimierer import projekt as modul

        ziel = projekt.parent / "ergebnis"
        for _ in range(2):
            modul.rechne_projekt(
                projekt,
                ziel,
                iterationen=3,
                kein_nachweis=True,
                ueberschreiben=True,
                melde=lambda _z: None,
            )
        assert (ziel / "bericht.html").is_file()

    def test_ein_leerer_ordner_stoert_nicht(self, projekt: Path):
        from strukturoptimierer import projekt as modul

        ziel = projekt.parent / "ergebnis"
        ziel.mkdir()
        modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )
        assert (ziel / "bericht.html").is_file()

    def test_die_meldung_nennt_den_ordner_und_den_ausweg(self, projekt: Path):
        from strukturoptimierer import projekt as modul

        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )
        with pytest.raises(ValueError) as fehler:
            modul.rechne_projekt(
                projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
            )
        text = str(fehler.value)
        assert "ergebnis" in text
        assert "--ueberschreiben" in text or "--ausgabe" in text


class TestDieSpeichergrenze:
    def test_zu_wenig_freier_speicher_bricht_vor_dem_lauf_ab(self, projekt: Path, monkeypatch):
        from strukturoptimierer import projekt as modul

        monkeypatch.setattr(modul, "verfuegbarer_speicher_gb", lambda: 0.001)
        ziel = projekt.parent / "ergebnis"
        with pytest.raises(ValueError, match="passt nicht in den freien Speicher"):
            modul.rechne_projekt(
                projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
            )
        assert not (ziel / "bericht.html").exists()

    def test_mit_erlaubnis_rechnet_er_trotzdem(self, projekt: Path, monkeypatch):
        from strukturoptimierer import projekt as modul

        monkeypatch.setattr(modul, "verfuegbarer_speicher_gb", lambda: 0.001)
        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt,
            ziel,
            iterationen=3,
            kein_nachweis=True,
            speicher_ignorieren=True,
            melde=lambda _z: None,
        )
        assert (ziel / "bericht.html").is_file()


class TestDasNetzVorDemCad:
    def test_der_lauf_schreibt_auch_das_netz_der_optimierung(self, projekt: Path):
        from strukturoptimierer import projekt as modul

        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )
        assert (ziel / "ergebnis.stl").is_file()
        assert (ziel / "ergebnis_optimiert.stl").is_file()
