"""Isotroper Modus, Stufe 1 (15.11.2026): Konfiguration, Material, Aufbau, Filter.

Vorschlag: `docs/vorschlag_isotrop.md`. Der isotrope Modus ist ein Nicht-FDM-Modus: kein
Druckabschnitt, keine Bettfläche, kein Überhang- und Brückenfilter, **keine Mindestdicke**
(Nutzer, 15.11.2026: „das gibt es nicht mehr“, sie gehört zum Drucken). Der Filter rechnet allein
mit der Rechenuntergrenze von 3 Voxelkanten, in allen drei Achsen gleich.

Konfigurationsformat: `version: 2` verlangt `modus: fdm | isotrop` ausdrücklich. `version: 1`
bleibt lesbar und gilt als FDM (Übersetzung der alten Fassung, kein stiller Standard für neue
Dateien).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from voxwerk.config import lies_konfiguration
from voxwerk.config.material import profil_aus_daten

MATERIAL_FDM = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
"""

MATERIAL_ISOTROP = """
typ: isotrop
name: Pruefstahl
E_MPa: 210000
nu: 0.3
streckgrenze_MPa: 250
dichte_t_mm3: 7.85e-9
"""

AUSWAHL = {
    "zylinder": {
        "mittelpunkt_mm": [10, 20, 5],
        "achse": [0, 1, 0],
        "radius_mm": 2.6,
        "laenge_mm": 10,
    }
}
LAST = {
    "zylinder": {
        "mittelpunkt_mm": [90, 20, 5],
        "achse": [0, 1, 0],
        "radius_mm": 2.6,
        "laenge_mm": 10,
    }
}

FDM_DRUCK = {
    "schichthoehe_mm": 0.2,
    "ueberhangwinkel_grad": 45,
    "bruecken_laenge_mm": 10,
    "bruecke_aktiv": True,
    "support_aktiv": True,
    "mindestdicke_aktiv": True,
    "min_durchmesser_xy_mm": 3.0,
    "druckrichtungen": [{"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}],
    "richtung_wahl": "flach",
}


def _grund(version: int) -> dict:
    return {
        "version": version,
        "bauraum": {"datei": "bauteil.stl", "einheit": "mm"},
        "material": "pruefmaterial",
        "voxelgroesse_mm": 1.0,
        "ziel": {"gewichtsreduktion": {"prozent": 60}},
        "lager": [{"name": "loch", "auswahl": AUSWAHL}],
        "kraefte": [{"name": "last", "lastfall": 1, "auswahl": LAST, "kraft_N": [0, 0, -120]}],
        "geschuetzt": [],
    }


def fdm_daten(version: int = 2) -> dict:
    daten = _grund(version)
    daten["druck"] = copy.deepcopy(FDM_DRUCK)
    if version == 2:
        daten["modus"] = "fdm"
    return daten


def isotrop_daten() -> dict:
    daten = _grund(2)
    daten["modus"] = "isotrop"
    daten["material"] = "pruefstahl"
    return daten


@pytest.fixture()
def ordner(tmp_path: Path) -> Path:
    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL_FDM, encoding="utf-8")
    (tmp_path / "materials" / "pruefstahl.yaml").write_text(MATERIAL_ISOTROP, encoding="utf-8")
    return tmp_path


def schreibe(ordner: Path, daten: dict) -> Path:
    pfad = ordner / "k.yaml"
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    return pfad


# --------------------------------------------------------------------------- #
# Material
# --------------------------------------------------------------------------- #


class TestIsotropesProfil:
    def test_die_steifigkeit_ist_der_isotrope_grenzfall(self) -> None:
        profil = profil_aus_daten(yaml.safe_load(MATERIAL_ISOTROP))
        s = profil.steifigkeit
        assert s.E1_MPa == s.E3_MPa == 210000.0
        assert s.nu12 == s.nu13 == 0.3
        assert s.G13_MPa == pytest.approx(210000.0 / (2 * 1.3))

    def test_die_streckgrenze_steht_im_profil(self) -> None:
        profil = profil_aus_daten(yaml.safe_load(MATERIAL_ISOTROP))
        assert profil.ist_isotrop
        assert profil.streckgrenze_MPa == 250.0

    def test_ein_fdm_profil_ist_nicht_isotrop(self) -> None:
        profil = profil_aus_daten(yaml.safe_load(MATERIAL_FDM))
        assert not profil.ist_isotrop
        assert profil.streckgrenze_MPa is None

    @pytest.mark.parametrize("feld", ["E_MPa", "nu", "streckgrenze_MPa", "dichte_t_mm3", "name"])
    def test_fehlendes_feld_wird_mit_namen_gemeldet(self, feld: str) -> None:
        daten = yaml.safe_load(MATERIAL_ISOTROP)
        del daten[feld]
        with pytest.raises(ValueError, match=feld):
            profil_aus_daten(daten)

    @pytest.mark.parametrize("nu", [0.5, 0.6, -1.0, -1.2])
    def test_unmoegliche_querkontraktion_wird_gemeldet(self, nu: float) -> None:
        daten = yaml.safe_load(MATERIAL_ISOTROP)
        daten["nu"] = nu
        with pytest.raises(ValueError, match="nu"):
            profil_aus_daten(daten)

    def test_fdm_felder_im_isotropen_profil_werden_gemeldet(self) -> None:
        daten = yaml.safe_load(MATERIAL_ISOTROP)
        daten["steifigkeit"] = {"E1_MPa": 1}
        with pytest.raises(ValueError, match="steifigkeit"):
            profil_aus_daten(daten)

    def test_unbekannter_typ_wird_gemeldet(self) -> None:
        daten = yaml.safe_load(MATERIAL_ISOTROP)
        daten["typ"] = "wabe"
        with pytest.raises(ValueError, match="typ"):
            profil_aus_daten(daten)

    def test_nur_ein_isotropes_profil_darf_typ_nennen_ohne_fdm_felder(self) -> None:
        """`typ: fdm` (oder fehlend) verlangt die alten Felder weiter."""
        daten = {"name": "x", "dichte_t_mm3": 1e-9, "E_MPa": 1.0}
        with pytest.raises(ValueError):
            profil_aus_daten(daten)


# --------------------------------------------------------------------------- #
# Konfigurationsformat
# --------------------------------------------------------------------------- #


class TestVersionUndModus:
    def test_version_1_gilt_als_fdm(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, fdm_daten(1)))
        assert k.modus == "fdm"
        assert k.version == 1

    def test_version_2_fdm_liest_dasselbe_wie_version_1(self, ordner: Path) -> None:
        k1 = lies_konfiguration(schreibe(ordner, fdm_daten(1)))
        k2 = lies_konfiguration(schreibe(ordner, fdm_daten(2)))
        assert k2.modus == "fdm" and k2.version == 2
        assert k1.drucker == k2.drucker
        assert [(f.name, f.punkt_mm.tolist(), f.normale.tolist()) for f in k1.bettflaechen] == [
            (f.name, f.punkt_mm.tolist(), f.normale.tolist()) for f in k2.bettflaechen
        ]
        assert k1.richtung_wahl == k2.richtung_wahl

    def test_version_2_ohne_modus_wird_gemeldet(self, ordner: Path) -> None:
        daten = fdm_daten(2)
        del daten["modus"]
        with pytest.raises(ValueError, match="modus"):
            lies_konfiguration(schreibe(ordner, daten))

    def test_version_1_mit_modus_wird_gemeldet(self, ordner: Path) -> None:
        daten = fdm_daten(1)
        daten["modus"] = "fdm"
        with pytest.raises(ValueError, match="modus"):
            lies_konfiguration(schreibe(ordner, daten))

    def test_unbekannter_modus_wird_gemeldet(self, ordner: Path) -> None:
        daten = fdm_daten(2)
        daten["modus"] = "fraesen"
        with pytest.raises(ValueError, match="modus"):
            lies_konfiguration(schreibe(ordner, daten))

    def test_version_3_ist_weiter_unbekannt(self, ordner: Path) -> None:
        daten = fdm_daten(2)
        daten["version"] = 3
        with pytest.raises(ValueError, match="Version"):
            lies_konfiguration(schreibe(ordner, daten))


class TestIsotropeKonfiguration:
    def test_sie_wird_gelesen(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, isotrop_daten()))
        assert k.modus == "isotrop"
        assert k.material.ist_isotrop
        assert k.bettflaechen == ()

    def test_der_drucker_ist_neutral(self, ordner: Path) -> None:
        d = lies_konfiguration(schreibe(ordner, isotrop_daten())).drucker
        assert d.isotrop
        assert not d.ueberhangfilter_aktiv
        assert d.wirksame_bruecken_laenge_mm == 0.0
        assert d.geforderter_mindestdurchmesser_mm is None
        assert not d.mindestdicke_angegeben

    def test_der_druckabschnitt_ist_verboten(self, ordner: Path) -> None:
        daten = isotrop_daten()
        daten["druck"] = copy.deepcopy(FDM_DRUCK)
        with pytest.raises(ValueError, match="druck"):
            lies_konfiguration(schreibe(ordner, daten))

    @pytest.mark.parametrize(
        "feld", ["bauteil", "min_durchmesser_xy_mm", "wandzahl", "mindestdicke_aktiv"]
    )
    def test_es_gibt_keine_mindestdicke(self, ordner: Path, feld: str) -> None:
        """Weder als Abschnitt noch als Feld: unbekannte Felder werden gemeldet."""
        daten = isotrop_daten()
        daten[feld] = {"min_masz_mm": 3.0} if feld == "bauteil" else 3.0
        with pytest.raises(ValueError, match=feld):
            lies_konfiguration(schreibe(ordner, daten))

    def test_ein_fdm_material_im_isotropen_modus_wird_gemeldet(self, ordner: Path) -> None:
        daten = isotrop_daten()
        daten["material"] = "pruefmaterial"
        with pytest.raises(ValueError, match="isotrop"):
            lies_konfiguration(schreibe(ordner, daten))

    def test_ein_isotropes_material_im_fdm_modus_wird_gemeldet(self, ordner: Path) -> None:
        daten = fdm_daten(2)
        daten["material"] = "pruefstahl"
        with pytest.raises(ValueError, match="isotrop"):
            lies_konfiguration(schreibe(ordner, daten))

    def test_der_druckabschnitt_fehlt_im_fdm_modus_weiter_nicht_still(self, ordner: Path) -> None:
        daten = fdm_daten(2)
        del daten["druck"]
        with pytest.raises(ValueError, match="druck"):
            lies_konfiguration(schreibe(ordner, daten))


# --------------------------------------------------------------------------- #
# Filterradien
# --------------------------------------------------------------------------- #


class TestFilterradien:
    def test_isotrop_hat_keinen_filter_und_keinen_radius(self, ordner: Path) -> None:
        """Nutzer, 22.11.2026: Im isotropen Modus gibt es keine Filter und keine Mindestgrößen.

        Vom 15.11. bis dahin galt ein Dichtefilter mit R_z = R_xy; er ist entfallen.
        """
        from voxwerk.design.stufen import filterradien

        d = lies_konfiguration(schreibe(ordner, isotrop_daten())).drucker
        assert filterradien(d, 1.0) == (0.0, 0.0)

    def test_fdm_behaelt_den_kurzen_radius_in_z(self, ordner: Path) -> None:
        from voxwerk.design.stufen import R_Z_FAKTOR, filterradien

        d = lies_konfiguration(schreibe(ordner, fdm_daten(2))).drucker
        _, r_z = filterradien(d, 1.0)
        assert r_z == pytest.approx(R_Z_FAKTOR * 1.0)


# --------------------------------------------------------------------------- #
# Aufbau mit Geometrie
# --------------------------------------------------------------------------- #

trimesh = pytest.importorskip("trimesh")

PLATTE = (24.0, 14.0, 6.0)
VOXEL = 1.5


def _platte(z0: float = 0.0):
    koerper = trimesh.creation.box(extents=PLATTE)
    koerper.apply_translation([PLATTE[0] / 2, PLATTE[1] / 2, z0 + PLATTE[2] / 2])
    return koerper


def _aufbau_daten(z0: float, modus: str) -> dict:
    zyl = {
        "mittelpunkt_mm": [5.0, 7.0, z0 + 3.0],
        "achse": [0, 0, 1],
        "radius_mm": 2.0,
        "laenge_mm": 6.0,
    }
    last = {**zyl, "mittelpunkt_mm": [19.0, 7.0, z0 + 3.0]}
    daten = {
        "version": 2,
        "modus": modus,
        "bauraum": {"datei": "platte.stl", "einheit": "mm"},
        "material": "pruefstahl" if modus == "isotrop" else "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [{"name": "lager", "auswahl": {"zylinder": zyl}}],
        "kraefte": [
            {"name": "last", "lastfall": 1, "auswahl": {"zylinder": last}, "kraft_N": [0, -80, 0]}
        ],
        "geschuetzt": [],
    }
    if modus != "isotrop":
        daten["druck"] = {
            **FDM_DRUCK,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
        }
    return daten


def _baue(ordner: Path, z0: float, modus: str):
    from voxwerk.geometry_in.aufbau import baue_aufgabe

    _platte(z0).export(str(ordner / "platte.stl"))
    return baue_aufgabe(lies_konfiguration(schreibe(ordner, _aufbau_daten(z0, modus))))


class TestIsotroperAufbau:
    def test_aufgabe_ist_gueltig_und_traegt_den_modus(self, ordner: Path) -> None:
        aufbau = _baue(ordner, 0.0, "isotrop")
        assert aufbau.aufgabe.drucker.isotrop
        assert aufbau.aufgabe.zonen.n_aktiv > 0

    def test_das_modell_wird_nicht_gedreht(self, ordner: Path) -> None:
        import numpy as np

        aufbau = _baue(ordner, 0.0, "isotrop")
        s = aufbau.system
        assert np.allclose(s.drehmatrix, np.eye(3))

    def test_das_bauteil_darf_ueber_dem_ursprung_schweben(self, ordner: Path) -> None:
        """Es gibt kein Bett: Ein Bauteil bei z = 40 mm ist kein Fehler wie im FDM-Modus."""
        aufbau = _baue(ordner, 40.0, "isotrop")
        assert aufbau.aufgabe.zonen.n_aktiv > 0

    def test_keine_fdm_hinweise_in_den_warnungen(self, ordner: Path) -> None:
        aufbau = _baue(ordner, 0.0, "isotrop")
        text = " ".join(aufbau.aufgabe.warnungen).lower()
        for wort in ("support", "überhang", "brücke", "bettfläche", "schichthöhe"):
            assert wort not in text, wort

    def test_die_kette_hat_weder_ueberhangfilter_noch_dichtefilter(self, ordner: Path) -> None:
        from voxwerk.optimize.lauf import baue_entwurfskette

        namen = [
            type(s).__name__
            for s in baue_entwurfskette(_baue(ordner, 0.0, "isotrop").aufgabe).stufen
        ]
        assert "Ueberhangfilter" not in namen
        assert "Dichtefilter" not in namen  # kein Filter im isotropen Modus (22.11.2026)

    def test_die_kette_im_fdm_modus_hat_ihn_weiter(self, ordner: Path) -> None:
        from voxwerk.optimize.lauf import baue_entwurfskette

        namen = [
            type(s).__name__ for s in baue_entwurfskette(_baue(ordner, 0.0, "fdm").aufgabe).stufen
        ]
        assert "Ueberhangfilter" in namen


class TestIsotroperLauf:
    def test_ein_kurzer_lauf_trifft_das_ziel_und_rechnet_endlich(self, ordner: Path) -> None:
        import numpy as np

        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus

        a = _baue(ordner, 0.0, "isotrop").aufgabe
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=15, strafexponent_alle=6, beta_alle=8),
            verfahren="direkt",
        )
        assert np.isfinite(lauf.ergebnis.nachgiebigkeit)
        assert lauf.ergebnis.volumenanteil == pytest.approx(a.ziel.verbleibender_anteil, abs=2e-2)
        assert lauf.r_xy_mm == 0.0  # kein Filter


class TestSchreiben:
    def test_die_isotrope_konfiguration_laeuft_hin_und_zurueck(self, ordner: Path) -> None:
        from voxwerk.config.schreiben import als_yaml

        k = lies_konfiguration(schreibe(ordner, isotrop_daten()))
        text = als_yaml(k, ordner)
        assert "druck:" not in text and "bauteil:" not in text and "modus: isotrop" in text
        (ordner / "zurueck.yaml").write_text(text, encoding="utf-8")
        k2 = lies_konfiguration(ordner / "zurueck.yaml")
        assert k2.modus == "isotrop" and k2.version == 2
        assert k2.drucker == k.drucker
        assert k2.material_name == k.material_name

    def test_version_1_schreibt_kein_modusfeld(self, ordner: Path) -> None:
        from voxwerk.config.schreiben import als_yaml

        text = als_yaml(lies_konfiguration(schreibe(ordner, fdm_daten(1))), ordner)
        assert text.startswith("version: 1") and "modus" not in text

    def test_version_2_fdm_schreibt_den_modus(self, ordner: Path) -> None:
        from voxwerk.config.schreiben import als_yaml

        text = als_yaml(lies_konfiguration(schreibe(ordner, fdm_daten(2))), ordner)
        assert "modus: fdm" in text and "druck:" in text

    def test_ein_isotropes_profil_laeuft_hin_und_zurueck(self, tmp_path: Path) -> None:
        from voxwerk.config.material import lies_profil, schreibe_profil

        profil = profil_aus_daten(yaml.safe_load(MATERIAL_ISOTROP))
        ziel = schreibe_profil(tmp_path / "stahl.yaml", profil)
        zurueck = lies_profil(ziel)
        assert zurueck.ist_isotrop and zurueck == profil


@pytest.fixture(scope="module")
def isotroper_lauf(tmp_path_factory) -> tuple[int, str, str]:
    from voxwerk.projekt import rechne_projekt

    ordner = tmp_path_factory.mktemp("iso_lauf")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefstahl.yaml").write_text(MATERIAL_ISOTROP, encoding="utf-8")
    balken = trimesh.creation.box(extents=(60, 20, 10))
    balken.apply_translation([30, 10, 5])
    balken.export(str(ordner / "platte.stl"))
    daten = _aufbau_daten(0.0, "isotrop")
    zyl = {"mittelpunkt_mm": [6.0, 10.0, 5.0], "achse": [0, 0, 1], "radius_mm": 3.0}
    zyl["laenge_mm"] = 10.0
    daten["lager"] = [{"name": "lager", "auswahl": {"zylinder": zyl}}]
    daten["kraefte"][0]["auswahl"] = {"zylinder": {**zyl, "mittelpunkt_mm": [54.0, 10.0, 5.0]}}
    daten["kraefte"][0]["kraft_N"] = [0, -200, 0]
    # Der kurze Lauf braucht einen Lastpfad, der die Binarisierung sicher übersteht.
    daten["geschuetzt"] = [
        {
            "name": "lastplatte",
            "auswahl": {"quader": {"unten_mm": [50, 6, 0], "oben_mm": [58, 14, 10]}},
        },
        {
            "name": "steg_zum_lager",
            "auswahl": {"quader": {"unten_mm": [4, 6, 2], "oben_mm": [54, 14, 8]}},
        },
    ]
    daten["voxelgroesse_mm"] = 2.0
    pfad = schreibe(ordner, daten)
    zeilen: list[str] = []
    code = rechne_projekt(pfad, ordner / "erg", iterationen=20, melde=zeilen.append)
    bericht = (ordner / "erg" / "bericht.html").read_text(encoding="utf-8")
    return code, "\n".join(zeilen), bericht


class TestIsotroperLaufOhneFdmWoerter:
    """Konsole und Bericht eines ganzen isotropen Laufs nennen nichts, was zum Drucken gehört."""

    VERBOTEN = (
        "mindestdicke",
        "bauteillage",
        "druckrichtung",
        "bettfläche",
        "überhang",
        "brücke",
        "b1n",
        "drucker",
        "support",
        "schichtebene",
        "zwischenschicht",
        "wechselwirkung",
        "ausrichten",
    )

    def test_der_lauf_schreibt_einen_bericht(self, isotroper_lauf) -> None:
        _code, konsole, bericht = isotroper_lauf
        assert "Filterradius" not in konsole  # keine Filter im isotropen Modus
        assert "Filterradius" not in bericht
        assert "<html" in bericht.lower()

    def test_das_kriterium_heisst_von_mises(self, isotroper_lauf) -> None:
        _code, konsole, bericht = isotroper_lauf
        assert "von Mises" in konsole
        assert "von Mises" in bericht

    def test_die_konsole_ist_frei_von_druckwoertern(self, isotroper_lauf) -> None:
        _code, konsole, _bericht = isotroper_lauf
        text = konsole.lower()
        for wort in self.VERBOTEN:
            assert wort not in text, wort

    def test_der_bericht_ist_frei_von_druckwoertern(self, isotroper_lauf) -> None:
        import re

        _code, _konsole, bericht = isotroper_lauf
        text = re.sub(r"<[^>]+>", " ", bericht).lower()
        for wort in self.VERBOTEN:
            assert wort not in text, wort


def test_das_isotrope_beispiel_wird_gelesen() -> None:
    from voxwerk.config.lesen import mitgelieferte_profile

    pfad = Path(__file__).resolve().parents[1] / "examples" / "isotrop_kragarm.yaml"
    k = lies_konfiguration(pfad, mitgelieferte_profile())
    assert k.modus == "isotrop" and k.version == 2
    assert k.material_name == "generisch_stahl_s235" and k.material.ist_isotrop
    assert k.bettflaechen == () and len(k.lager) == 2 and len(k.geschuetzt) == 3
