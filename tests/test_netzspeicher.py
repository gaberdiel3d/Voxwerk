# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Spannungsfeld des Originals wird zwischengespeichert (15.11.2026).

„Spannung am Original“ ist die zweite Nachweisrechnung eines Laufs: der voll gefüllte Bauraum mit
denselben
Lagern, Lasten und demselben Werkstoff. Sie hängt **nicht** vom Optimierungsergebnis ab und kostet
etwa so viel wie
der Nachweis selbst (gemessen am 15.11.2026: rund 400 s von 1050 s). Wer dasselbe Teil mit
denselben Lasten noch
einmal rechnet, bekommt das Feld aus dem Zwischenspeicher.

Der Schlüssel muss **alles** enthalten, wovon das Feld abhängt, und **nichts**, wovon es nicht
abhängt -- sonst
rechnet der Speicher mit veralteten Zahlen oder nützt nichts.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.lesen import lies_konfiguration  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.validation import netzspeicher  # noqa: E402

AUSWAHL = {
    "zylinder": {"mittelpunkt_mm": [5, 7, 3], "achse": [0, 0, 1], "radius_mm": 2.0, "laenge_mm": 6}
}
MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
"""


@pytest.fixture(autouse=True)
def eigener_speicher(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ordner = tmp_path / "speicher"
    monkeypatch.setenv(netzspeicher.SPEICHER_UMGEBUNG, str(ordner))
    return ordner


@pytest.fixture(scope="module")
def projekt(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("netzspeicher")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    kasten = trimesh.creation.box(extents=(24.0, 14.0, 6.0))
    kasten.apply_translation([12.0, 7.0, 3.0])
    kasten.export(str(ordner / "platte.stl"))
    daten = {
        "version": 1,
        "bauraum": {"datei": "platte.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 4.5,
            "druckrichtungen": [
                {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}
            ],
            "richtung_wahl": "flach",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": 1.5,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [{"name": "lager", "auswahl": AUSWAHL}],
        "kraefte": [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": {"zylinder": {**AUSWAHL["zylinder"], "mittelpunkt_mm": [19, 7, 3]}},
                "kraft_N": [0, -80, 0],
            }
        ],
        "geschuetzt": [],
    }
    (ordner / "k.yaml").write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    return ordner / "k.yaml"


@pytest.fixture(scope="module")
def aufbau(projekt: Path):
    return baue_aufgabe(lies_konfiguration(projekt))


@pytest.fixture(scope="module")
def konfig(projekt: Path):
    return lies_konfiguration(projekt)


class TestSchluessel:
    def test_derselbe_fall_hat_denselben_schluessel(self, konfig, aufbau) -> None:
        a = netzspeicher.schluessel_original(konfig, aufbau.aufgabe, aufbau.system, 2.0)
        b = netzspeicher.schluessel_original(konfig, aufbau.aufgabe, aufbau.system, 2.0)
        assert a == b and len(a) == 64

    @pytest.mark.parametrize(
        "aenderung",
        ["ziel", "ueberhang", "mindestdicke", "sicherheitsfaktor", "geschuetzt", "glaettung"],
    )
    def test_was_das_feld_nicht_beeinflusst_aendert_den_schluessel_nicht(
        self, konfig, aufbau, aenderung: str
    ) -> None:
        from voxwerk.config.lesen import ZielAngabe

        k, aufgabe = konfig, aufbau.aufgabe
        if aenderung == "ziel":
            k = replace(k, ziel=ZielAngabe(einheit="prozent", wert=70.0))
        elif aenderung == "ueberhang":
            k = replace(k, drucker=replace(k.drucker, ueberhangwinkel_grad=60.0))
        elif aenderung == "mindestdicke":
            k = replace(k, drucker=replace(k.drucker, mindestdicke_aktiv=False))
        elif aenderung == "sicherheitsfaktor":
            k = replace(k, material=replace(k.material, sicherheitsfaktor=3.0))
            aufgabe = replace(aufgabe, material=k.material)
        elif aenderung == "geschuetzt":
            k = replace(k, geschuetzt=())
        else:
            k = replace(k, experte={"glaettungsschritte": 25})
        vorher = netzspeicher.schluessel_original(konfig, aufbau.aufgabe, aufbau.system, 2.0)
        nachher = netzspeicher.schluessel_original(k, aufgabe, aufbau.system, 2.0)
        assert vorher == nachher

    @pytest.mark.parametrize(
        "aenderung", ["kraft", "voxel", "steifigkeit", "dichte", "groesse", "bauteil", "lage"]
    )
    def test_was_das_feld_beeinflusst_aendert_den_schluessel(
        self, konfig, aufbau, tmp_path, aenderung: str
    ) -> None:
        k, aufgabe, system, groesse = konfig, aufbau.aufgabe, aufbau.system, 2.0
        if aenderung == "kraft":
            neu = replace(k.kraefte[0], kraft_N=np.array([0.0, -81.0, 0.0]))
            k = replace(k, kraefte=(neu,))
        elif aenderung == "voxel":
            aufgabe = replace(aufgabe, gitter=replace(aufgabe.gitter, h_mm=1.25))
        elif aenderung == "steifigkeit":
            st = replace(k.material.steifigkeit, E1_MPa=3600.0)
            aufgabe = replace(aufgabe, material=replace(aufgabe.material, steifigkeit=st))
        elif aenderung == "dichte":
            aufgabe = replace(aufgabe, material=replace(aufgabe.material, dichte_t_mm3=2e-9))
        elif aenderung == "groesse":
            groesse = 2.5
        elif aenderung == "bauteil":
            kopie = tmp_path / "platte.stl"
            kasten = trimesh.creation.box(extents=(24.0, 14.0, 6.5))
            kasten.export(str(kopie))
            k = replace(k, bauraum_datei=kopie)
        else:
            from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

            system = Druckkoordinatensystem.aus_bettflaeche([0, 0, 1], [0, 1, 0], "hoch")
        vorher = netzspeicher.schluessel_original(konfig, aufbau.aufgabe, aufbau.system, 2.0)
        nachher = netzspeicher.schluessel_original(k, aufgabe, system, groesse)
        assert vorher != nachher

    def test_ein_anderer_ordner_mit_gleichem_inhalt_gibt_denselben_schluessel(
        self, konfig, aufbau, tmp_path
    ) -> None:
        import shutil

        kopie = tmp_path / "anders" / "umbenannt.stl"
        kopie.parent.mkdir()
        shutil.copyfile(konfig.bauraum_datei, kopie)
        k = replace(konfig, bauraum_datei=kopie)
        a = netzspeicher.schluessel_original(konfig, aufbau.aufgabe, aufbau.system, 2.0)
        b = netzspeicher.schluessel_original(k, aufbau.aufgabe, aufbau.system, 2.0)
        assert a == b


class TestAblegen:
    def _feld(self) -> dict:
        rng = np.random.default_rng(1)
        return {
            "knoten": rng.normal(size=(30, 3)),
            "tetraeder": rng.integers(0, 30, size=(12, 4)),
            "werte": rng.random(12),
        }

    def test_fehlt_der_eintrag_kommt_none(self) -> None:
        assert netzspeicher.lade_original("0" * 64) is None

    def test_abgelegt_kommt_es_unveraendert_zurueck(self) -> None:
        feld = self._feld()
        netzspeicher.speichere_original("a" * 64, feld)
        zurueck = netzspeicher.lade_original("a" * 64)
        assert zurueck is not None
        np.testing.assert_allclose(zurueck["knoten"], feld["knoten"], rtol=1e-6)
        np.testing.assert_array_equal(zurueck["tetraeder"], feld["tetraeder"])
        np.testing.assert_allclose(zurueck["werte"], feld["werte"], rtol=1e-6)

    def test_eine_beschaedigte_datei_gilt_als_nicht_da(self, eigener_speicher: Path) -> None:
        netzspeicher.speichere_original("b" * 64, self._feld())
        datei = next(eigener_speicher.glob("*.npz"))
        datei.write_bytes(b"kein npz")
        assert netzspeicher.lade_original("b" * 64) is None

    def test_ein_unvollstaendiger_eintrag_gilt_als_nicht_da(self, eigener_speicher: Path) -> None:
        netzspeicher.speichere_original("c" * 64, self._feld())
        datei = next(eigener_speicher.glob("*.npz"))
        np.savez(datei, knoten=np.zeros((3, 3)))
        assert netzspeicher.lade_original("c" * 64) is None

    def test_nur_die_juengsten_eintraege_bleiben(self, eigener_speicher: Path) -> None:
        import os

        for i in range(netzspeicher.MAX_EINTRAEGE + 3):
            netzspeicher.speichere_original(f"{i:064d}", self._feld())
            datei = eigener_speicher / f"{i:064d}.npz"
            os.utime(datei, (1_000_000 + i, 1_000_000 + i))
        namen = sorted(p.name for p in eigener_speicher.glob("*.npz"))
        assert len(namen) == netzspeicher.MAX_EINTRAEGE
        assert f"{netzspeicher.MAX_EINTRAEGE + 2:064d}.npz" in namen  # der jüngste bleibt
        assert f"{0:064d}.npz" not in namen  # der älteste geht

    def test_ein_nicht_beschreibbarer_speicher_wirft_nicht(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        datei = tmp_path / "keinordner"
        datei.write_text("x", encoding="utf-8")
        monkeypatch.setenv(netzspeicher.SPEICHER_UMGEBUNG, str(datei / "unter"))
        netzspeicher.speichere_original("d" * 64, self._feld())  # darf nicht werfen
        assert netzspeicher.lade_original("d" * 64) is None


class TestImLauf:
    """`_schreibe_netzspannung` rechnet das Original nur, wenn der Speicher es nicht hat."""

    class _Netznachweis:
        gelaufen = True
        grund = ""

    def _fake(self, zaehler: list[int]):
        def nachweis(*_a, spannungsfeld=None, **_k):
            zaehler.append(1)
            spannungsfeld["knoten"] = np.zeros((4, 3))
            spannungsfeld["tetraeder"] = np.array([[0, 1, 2, 3]])
            spannungsfeld["werte"] = np.array([float(len(zaehler))])
            return self._Netznachweis()

        return nachweis

    def _lauf(self, projekt, aufbau, konfig, ziel: Path, monkeypatch, zaehler) -> list[str]:
        from voxwerk import projekt as modul

        monkeypatch.setattr(modul, "nachweis_am_netz", self._fake(zaehler))
        zeilen: list[str] = []
        optimiert = {
            "knoten": np.zeros((4, 3)),
            "tetraeder": np.array([[0, 1, 2, 3]]),
            "werte": np.array([9.0]),
        }
        ziel.mkdir(parents=True, exist_ok=True)
        modul._schreibe_netzspannung(
            aufbau.aufgabe, konfig, aufbau, optimiert, ziel, [], zeilen.append
        )
        return zeilen

    def test_der_zweite_lauf_rechnet_das_original_nicht_noch_einmal(
        self, projekt, aufbau, konfig, tmp_path, monkeypatch
    ) -> None:
        from voxwerk.strength.netzspannung import lies_netzspannung

        zaehler: list[int] = []
        erste = self._lauf(projekt, aufbau, konfig, tmp_path / "a", monkeypatch, zaehler)
        zweite = self._lauf(projekt, aufbau, konfig, tmp_path / "b", monkeypatch, zaehler)
        assert len(zaehler) == 1
        assert any("Zwischenspeicher" in z for z in zweite)
        assert not any("Zwischenspeicher" in z for z in erste)
        a = lies_netzspannung(tmp_path / "a" / "spannung_netz.npz").feld("original")
        b = lies_netzspannung(tmp_path / "b" / "spannung_netz.npz").feld("original")
        np.testing.assert_allclose(a[2], b[2])

    def test_eine_andere_last_rechnet_neu(
        self, projekt, aufbau, konfig, tmp_path, monkeypatch
    ) -> None:
        zaehler: list[int] = []
        self._lauf(projekt, aufbau, konfig, tmp_path / "a", monkeypatch, zaehler)
        neu = replace(konfig.kraefte[0], kraft_N=np.array([0.0, -90.0, 0.0]))
        self._lauf(
            projekt, aufbau, replace(konfig, kraefte=(neu,)), tmp_path / "b", monkeypatch, zaehler
        )
        assert len(zaehler) == 2

    def test_ein_gescheitertes_original_wird_nicht_abgelegt(
        self, projekt, aufbau, konfig, tmp_path, monkeypatch, eigener_speicher
    ) -> None:
        from voxwerk import projekt as modul

        class Gescheitert:
            gelaufen = False
            grund = "kein Netz"

        monkeypatch.setattr(modul, "nachweis_am_netz", lambda *a, **k: Gescheitert())
        (tmp_path / "a").mkdir()
        modul._schreibe_netzspannung(
            aufbau.aufgabe,
            konfig,
            aufbau,
            {
                "knoten": np.zeros((4, 3)),
                "tetraeder": np.array([[0, 1, 2, 3]]),
                "werte": np.array([1.0]),
            },
            tmp_path / "a",
            [],
            lambda _t: None,
        )
        assert not list(eigener_speicher.glob("*.npz")) if eigener_speicher.exists() else True
