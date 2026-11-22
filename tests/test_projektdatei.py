# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Projektdatei wie eine 3MF (ZIP mit eingebettetem Bauteil und eingebetteten Einstellungen).

Docs: `docs/archiv/vorschlag_projekt.md`. Was geprüft wird:

* Packen aus einer bestehenden Konfiguration (Migration): Bauteil und Markerdateien kommen hinein,
  Material, Maschine und Optimierung als **Werte** mit dem Namen ihres Bibliothekseintrags;
* Öffnen: Entpacken in einen Arbeitsordner, aus dem die vorhandene Konfiguration unverändert
  lesbar ist; die Werte kommen **aus der Datei**, nicht aus der Bibliothek (das ist der Sinn);
* Vergleich mit der Bibliothek: gleich, geändert, fehlt;
* Sicherheit und Haltbarkeit: kein Ausbrechen aus dem Arbeitsordner (ZIP-Pfade), keine neuere
  Version still, atomares Schreiben (ein Fehler lässt die alte Datei heil).
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import pytest
import yaml
from test_config import KONFIGURATION, MATERIAL

trimesh = pytest.importorskip("trimesh")

from voxwerk.config import bibliothek as bib  # noqa: E402
from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import lies_konfiguration  # noqa: E402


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


def _packe(quelle: Path, ziel: Path, **kw) -> Path:
    return pd.packe_projekt(
        ziel, quelle, name="Probe", iterationen=None, nachrechnung=True, nachweis=True, **kw
    )


class TestPacken:
    @pytest.mark.parametrize("modus", ["ohne", "minimieren", "unbeschraenkt"])
    def test_stuetzmodus_im_projekt_archiv(self, quelle: Path, tmp_path: Path, modus: str) -> None:
        rein = yaml.safe_load(quelle.read_text(encoding="utf-8"))
        rein["druck"].pop("support_aktiv", None)
        rein["druck"]["stuetzmodus"] = modus
        quelle.write_text(yaml.safe_dump(rein), encoding="utf-8")
        archiv = _packe(quelle, tmp_path / "p.sopt")
        offen = pd.oeffne_projekt(archiv)
        assert lies_konfiguration(offen.konfiguration).drucker.stuetzmodus == modus
        assert offen.daten.maschine.stuetzmodus == modus

    def test_enthaelt_alles(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        with zipfile.ZipFile(datei) as z:
            namen = set(z.namelist())
        assert {
            "meta.yaml",
            "projekt.yaml",
            "einstellungen/material.yaml",
            "einstellungen/maschine.yaml",
            "einstellungen/optimierung.yaml",
            "bauteil/bauteil.stl",
        } <= namen

    def test_die_konfiguration_zeigt_auf_das_eingebettete_bauteil(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        daten = pd.lies_projekt(datei)
        konf = yaml.safe_load(daten.konfiguration_text)
        assert konf["bauraum"]["datei"] == "bauteil/bauteil.stl"

    def test_meta(self, quelle: Path, tmp_path: Path) -> None:
        daten = pd.lies_projekt(_packe(quelle, tmp_path / "p.sopt"))
        assert daten.meta["format"] == pd.FORMAT_VERSION
        assert daten.meta["name"] == "Probe"
        assert "angelegt" in daten.meta and "programmversion" in daten.meta

    def test_einstellungen_tragen_werte_und_namen(self, quelle: Path, tmp_path: Path) -> None:
        bib.schreibe_maschine("Prusa", lies_konfiguration(quelle).drucker)
        daten = pd.lies_projekt(
            _packe(quelle, tmp_path / "p.sopt", maschine_name="Prusa", optimierung_name="Std")
        )
        assert daten.maschine_name == "Prusa"
        assert daten.maschine == lies_konfiguration(quelle).drucker
        assert daten.optimierung_name == "Std"
        assert daten.optimierung.voxelgroesse_mm == pytest.approx(1.0)
        assert daten.optimierung.einheit == "prozent" and daten.optimierung.wert == 60.0
        assert daten.material_name == "pruefmaterial"
        assert daten.material["steifigkeit"]["E1_MPa"] == pytest.approx(3500.0)

    def test_markerdateien_kommen_mit(self, quelle: Path, tmp_path: Path) -> None:
        dreieck = trimesh.Trimesh(
            vertices=[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            faces=[[0, 1, 2]],
            process=False,
        )
        dreieck.export(str(quelle.parent / "flaeche.stl"))
        daten = yaml.safe_load(quelle.read_text(encoding="utf-8"))
        daten["kraefte"][0]["auswahl"] = {"markerdatei": {"datei": "flaeche.stl"}}
        quelle.write_text(yaml.safe_dump(daten), encoding="utf-8")
        datei = _packe(quelle, tmp_path / "p.sopt")
        with zipfile.ZipFile(datei) as z:
            assert "bauteil/marker/flaeche.stl" in z.namelist()
        inhalt = yaml.safe_load(pd.lies_projekt(datei).konfiguration_text)
        assert (
            inhalt["kraefte"][0]["auswahl"]["markerdatei"]["datei"] == "bauteil/marker/flaeche.stl"
        )

    def test_mehrere_auswahlen_als_liste_werden_gepackt(self, quelle: Path, tmp_path: Path) -> None:
        """Eine Last auf mehreren Auswahlen (Liste) mit Markerdatei darin (13.11.2026)."""
        dreieck = trimesh.Trimesh(
            vertices=[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            faces=[[0, 1, 2]],
            process=False,
        )
        dreieck.export(str(quelle.parent / "flaeche.stl"))
        daten = yaml.safe_load(quelle.read_text(encoding="utf-8"))
        zyl = {
            "zylinder": {
                "mittelpunkt_mm": [0, 0, 0],
                "achse": [0, 1, 0],
                "radius_mm": 2,
                "laenge_mm": 5,
            }
        }
        daten["kraefte"][0]["auswahl"] = [zyl, {"markerdatei": {"datei": "flaeche.stl"}}]
        quelle.write_text(yaml.safe_dump(daten), encoding="utf-8")
        datei = _packe(quelle, tmp_path / "p.sopt")
        with zipfile.ZipFile(datei) as z:
            assert "bauteil/marker/flaeche.stl" in z.namelist()
        inhalt = yaml.safe_load(pd.lies_projekt(datei).konfiguration_text)
        assert (
            inhalt["kraefte"][0]["auswahl"][1]["markerdatei"]["datei"]
            == "bauteil/marker/flaeche.stl"
        )

    def test_ein_ueberschreiben_ersetzt_die_datei(self, quelle: Path, tmp_path: Path) -> None:
        ziel = tmp_path / "p.sopt"
        _packe(quelle, ziel)
        _packe(quelle, ziel)
        assert ziel.is_file() and not list(tmp_path.glob("*.tmp"))

    def test_ein_fehler_beim_schreiben_laesst_die_alte_datei_heil(
        self, quelle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ziel = tmp_path / "p.sopt"
        _packe(quelle, ziel)
        vorher = ziel.read_bytes()

        def kaputt(self, *a, **k):
            raise OSError("Platte voll")

        monkeypatch.setattr(zipfile.ZipFile, "writestr", kaputt)
        with pytest.raises(OSError, match="Platte voll"):
            _packe(quelle, ziel)
        assert ziel.read_bytes() == vorher
        assert not list(tmp_path.glob("*.tmp"))

    def test_fehlendes_bauteil_wird_gemeldet(self, quelle: Path, tmp_path: Path) -> None:
        (quelle.parent / "bauteil.stl").unlink()
        with pytest.raises(ValueError, match="bauteil.stl"):
            _packe(quelle, tmp_path / "p.sopt")


class TestOeffnen:
    def test_die_konfiguration_laesst_sich_unveraendert_lesen(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        original = lies_konfiguration(quelle)
        datei = _packe(quelle, tmp_path / "p.sopt")
        offen = pd.oeffne_projekt(datei)
        k = lies_konfiguration(offen.konfiguration)
        assert k.drucker == original.drucker
        assert k.material == original.material
        assert k.voxelgroesse_mm == original.voxelgroesse_mm
        assert k.bauraum_datei.read_bytes() == (quelle.parent / "bauteil.stl").read_bytes()
        assert offen.konfiguration.parent in k.bauraum_datei.parents

    def test_die_werte_kommen_aus_der_datei_nicht_aus_der_bibliothek(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        """Der Sinn der Form: Bauteil und Material verschwinden, das Projekt öffnet trotzdem."""
        datei = _packe(quelle, tmp_path / "p.sopt")
        original = lies_konfiguration(quelle)
        shutil.rmtree(quelle.parent)
        k = lies_konfiguration(pd.oeffne_projekt(datei).konfiguration)
        assert k.material == original.material
        assert k.bauraum_datei.is_file()

    def test_ein_zweites_oeffnen_ersetzt_den_arbeitsordner(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        a = pd.oeffne_projekt(datei)
        (a.konfiguration.parent / "ueberbleibsel.txt").write_text("alt", encoding="utf-8")
        b = pd.oeffne_projekt(datei)
        assert a.konfiguration == b.konfiguration
        assert not (b.konfiguration.parent / "ueberbleibsel.txt").exists()

    def test_ein_fremder_ordner_wird_nicht_geleert(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        fremd = tmp_path / "fremd"
        fremd.mkdir()
        (fremd / "wichtig.txt").write_text("nicht loeschen", encoding="utf-8")
        with pytest.raises(ValueError, match="nicht leer"):
            pd.entpacke_projekt(datei, fremd)
        assert (fremd / "wichtig.txt").is_file()

    def test_ergebnisordner_ist_der_arbeitsordner_nicht_der_ordner_neben_der_datei(
        self, tmp_path: Path
    ) -> None:
        """Die Läufe stecken in der Datei (14.11.2026); `ergebnisordner` ist ihre Arbeitskopie."""
        projekt = tmp_path / "Mein Teil.sopt"
        assert pd.ergebnisordner(projekt).parent != tmp_path
        assert pd.alter_ergebnisordner(projekt) == tmp_path / "Mein Teil_ergebnisse"
        assert pd.ergebnisordner(projekt) != pd.ergebnisordner(tmp_path / "Anderes.sopt")


class TestUngueltigeDateien:
    def _datei(self, tmp_path: Path, eintraege: dict[str, bytes]) -> Path:
        pfad = tmp_path / "x.sopt"
        with zipfile.ZipFile(pfad, "w") as z:
            for n, b in eintraege.items():
                z.writestr(n, b)
        return pfad

    def _gut(self, quelle: Path, tmp_path: Path) -> dict[str, bytes]:
        datei = _packe(quelle, tmp_path / "g.sopt")
        with zipfile.ZipFile(datei) as z:
            return {n: z.read(n) for n in z.namelist()}

    def test_kein_zip(self, tmp_path: Path) -> None:
        pfad = tmp_path / "x.sopt"
        pfad.write_text("kein zip", encoding="utf-8")
        with pytest.raises(ValueError, match="keine gültige Projektdatei"):
            pd.lies_projekt(pfad)

    def test_fehlende_datei(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="gibt es nicht"):
            pd.lies_projekt(tmp_path / "weg.sopt")

    def test_neuere_version_wird_nicht_still_geoeffnet(self, quelle: Path, tmp_path: Path) -> None:
        inhalt = self._gut(quelle, tmp_path)
        meta = yaml.safe_load(inhalt["meta.yaml"])
        meta["format"] = pd.FORMAT_VERSION + 1
        inhalt["meta.yaml"] = yaml.safe_dump(meta).encode()
        with pytest.raises(ValueError, match="neueren Programmversion"):
            pd.lies_projekt(self._datei(tmp_path, inhalt))

    def test_fehlender_pflichtteil(self, quelle: Path, tmp_path: Path) -> None:
        inhalt = self._gut(quelle, tmp_path)
        del inhalt["einstellungen/maschine.yaml"]
        with pytest.raises(ValueError, match="maschine.yaml"):
            pd.lies_projekt(self._datei(tmp_path, inhalt))

    @pytest.mark.parametrize(
        "name", ["../draussen.txt", "/abs/pfad.txt", "bauteil/../../x.txt", "a\\..\\b.txt"]
    )
    def test_zip_pfade_die_ausbrechen_werden_abgelehnt(
        self, quelle: Path, tmp_path: Path, name: str
    ) -> None:
        inhalt = self._gut(quelle, tmp_path)
        inhalt[name] = b"boese"
        datei = self._datei(tmp_path, inhalt)
        with pytest.raises(ValueError, match="unzulässigen Pfad"):
            pd.lies_projekt(datei)
        assert not (tmp_path / "draussen.txt").exists()

    def test_zu_grosse_angaben_werden_abgelehnt(
        self, quelle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt")
        monkeypatch.setattr(pd, "MAX_ENTPACKT_BYTES", 10)
        with pytest.raises(ValueError, match="zu groß"):
            pd.lies_projekt(datei)


class TestVergleich:
    def test_gleich(self, quelle: Path, tmp_path: Path) -> None:
        original = lies_konfiguration(quelle)
        bib.schreibe_maschine("Prusa", original.drucker)
        bib.schreibe_optimierung(
            "Std", bib.Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True)
        )
        shutil.copy(
            quelle.parent / "materials" / "pruefmaterial.yaml",
            bib.bibliotheksordner(bib.ART_MATERIAL).parent / "x",
        ) if False else None
        bib.bibliotheksordner(bib.ART_MATERIAL).mkdir(parents=True, exist_ok=True)
        shutil.copy(
            quelle.parent / "materials" / "pruefmaterial.yaml",
            bib.bibliotheksordner(bib.ART_MATERIAL) / "pruefmaterial.yaml",
        )
        datei = _packe(quelle, tmp_path / "p.sopt", maschine_name="Prusa", optimierung_name="Std")
        ergebnis = pd.vergleiche_projekt(pd.lies_projekt(datei))
        assert {v.art: v.status for v in ergebnis} == {
            bib.ART_MATERIAL: pd.GLEICH,
            bib.ART_MASCHINE: pd.GLEICH,
            bib.ART_OPTIMIERUNG: pd.GLEICH,
        }

    def test_geaendert_nennt_felder(self, quelle: Path, tmp_path: Path) -> None:
        original = lies_konfiguration(quelle)
        bib.schreibe_maschine("Prusa", original.drucker)
        datei = _packe(quelle, tmp_path / "p.sopt", maschine_name="Prusa", optimierung_name=None)
        # die Bibliothek aendert sich danach
        import dataclasses

        bib.schreibe_maschine("Prusa", dataclasses.replace(original.drucker, schichthoehe_mm=0.3))
        v = {x.art: x for x in pd.vergleiche_projekt(pd.lies_projekt(datei))}
        assert v[bib.ART_MASCHINE].status == pd.GEAENDERT
        assert [a.feld for a in v[bib.ART_MASCHINE].abweichungen] == ["Schichthöhe"]

    def test_fehlt_in_der_bibliothek(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(
            quelle, tmp_path / "p.sopt", maschine_name="Gibtsnicht", optimierung_name=None
        )
        v = {x.art: x for x in pd.vergleiche_projekt(pd.lies_projekt(datei))}
        assert v[bib.ART_MASCHINE].status == pd.FEHLT

    def test_ohne_namen_gibt_es_nichts_zu_vergleichen(self, quelle: Path, tmp_path: Path) -> None:
        datei = _packe(quelle, tmp_path / "p.sopt", maschine_name=None, optimierung_name=None)
        v = {x.art: x for x in pd.vergleiche_projekt(pd.lies_projekt(datei))}
        assert v[bib.ART_MASCHINE].status == pd.OHNE_NAMEN
        assert v[bib.ART_OPTIMIERUNG].status == pd.OHNE_NAMEN


class TestGlaettungImProjekt:
    """Die Zahl steht in `experte.glaettungsschritte` und in `einstellungen/optimierung.yaml`."""

    @staticmethod
    def _mit_experte(quelle: Path, text: str) -> Path:
        t = quelle.read_text(encoding="utf-8")
        assert "experte: {}" in t
        quelle.write_text(t.replace("experte: {}", text), encoding="utf-8")
        return quelle

    def test_eine_angabe_wird_uebernommen(self, quelle: Path, tmp_path: Path) -> None:
        q = self._mit_experte(quelle, "experte:\n  glaettungsschritte: 7")
        daten = pd.lies_projekt(_packe(q, tmp_path / "A.sopt"))
        assert daten.optimierung.glaettungsschritte == 7

    def test_ohne_angabe_bleibt_es_die_voreinstellung(self, quelle: Path, tmp_path: Path) -> None:
        daten = pd.lies_projekt(_packe(quelle, tmp_path / "B.sopt"))
        assert daten.optimierung.glaettungsschritte is None

    def test_ein_ungueltiger_wert_wird_beim_packen_abgelehnt(
        self, quelle: Path, tmp_path: Path
    ) -> None:
        q = self._mit_experte(quelle, "experte:\n  glaettungsschritte: 99")
        with pytest.raises(ValueError, match="glaettungsschritte"):
            _packe(q, tmp_path / "C.sopt")
