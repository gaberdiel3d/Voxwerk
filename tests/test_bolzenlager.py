# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bolzenlager (Nutzer, 12.12.2026, Weg A): Konfiguration und Aufbau.

Ein Lager mit `richtungen: [radial, axial]` (oder `tangential`) auf einer Bohrung sperrt diese
Richtungen zur Bohrungsachse; die Drehung um den Bolzen bleibt frei. Geprüft an der Platte mit zwei
Bohrungen aus `test_aufbau.py`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from test_aufbau import (  # noqa: E402
    LOCH_LINKS,
    LOCH_RADIUS,
    LOCH_RECHTS,
    MATERIAL,
    PLATTE,
    baue_platte,
    konfigurationstext,
)

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.config.schreiben import schreibe_konfiguration  # noqa: E402
from voxwerk.fem.operator import FEOperator, simp_skalierung  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.material import steifigkeit  # noqa: E402
from voxwerk.validation.vollraumspeicher import schluessel_vollraum  # noqa: E402


def _loch(mitte, name: str, richtungen=None) -> dict:
    eintrag = {
        "name": name,
        "auswahl": {
            "zylinder": {
                "mittelpunkt_mm": [*mitte, PLATTE[2] / 2],
                "achse": [0, 0, 1],
                "radius_mm": LOCH_RADIUS,
                "laenge_mm": PLATTE[2],
            }
        },
    }
    if richtungen is not None:
        eintrag["richtungen"] = list(richtungen)
    return eintrag


KRAFT_STIRN = [
    {
        "name": "last_stirn",
        "lastfall": 1,
        "auswahl": {
            "ebene": {"punkt_mm": [PLATTE[0], 0, 0], "normale": [1, 0, 0]},
        },
        "kraft_N": [0, -80, 0],
    }
]


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("bolzen")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_platte().export(str(ordner / "platte.stl"))
    return ordner


def _konfiguration(ordner: Path, lager: list[dict], **weitere):
    pfad = ordner / f"lauf_{abs(hash(repr((lager, weitere))))}.yaml"
    pfad.write_text(
        konfigurationstext(lager=lager, kraefte=KRAFT_STIRN, geschuetzt=[], **weitere),
        encoding="utf-8",
    )
    return lies_konfiguration(pfad)


ZWEI_BOLZEN = [
    _loch(LOCH_LINKS, "bolzen_links", ("radial", "axial")),
    _loch(LOCH_RECHTS, "bolzen_rechts", ("radial", "axial")),
]


class TestKonfiguration:
    def test_bolzenrichtungen_werden_gelesen(self, ordner):
        k = _konfiguration(ordner, ZWEI_BOLZEN)
        assert [g.richtungen for g in k.lager] == [("radial", "axial")] * 2
        assert all(g.ist_bolzenlager for g in k.lager)

    def test_reihenfolge_wird_festgelegt(self, ordner):
        k = _konfiguration(
            ordner,
            [
                _loch(LOCH_LINKS, "a", ("tangential", "radial")),
                _loch(LOCH_RECHTS, "b", ("axial", "radial")),
            ],
        )
        assert k.lager[0].richtungen == ("radial", "tangential")
        assert k.lager[1].richtungen == ("radial", "axial")

    def test_gemischte_richtungen_werden_abgewiesen(self, ordner):
        with pytest.raises(ValueError, match="mischt x, y, z"):
            _konfiguration(ordner, [_loch(LOCH_LINKS, "a", ("radial", "z"))])

    def test_unbekannte_richtung_nennt_die_bolzenrichtungen(self, ordner):
        with pytest.raises(ValueError, match="'radial', 'axial', 'tangential'"):
            _konfiguration(ordner, [_loch(LOCH_LINKS, "a", ("quer",))])

    def test_bolzenlager_braucht_eine_bohrung(self, ordner):
        lager = [
            {
                "name": "flaeche",
                "auswahl": {"ebene": {"punkt_mm": [0, 0, 0], "normale": [1, 0, 0]}},
                "richtungen": ["radial"],
            }
        ]
        with pytest.raises(ValueError, match="braucht Bohrungen"):
            _konfiguration(ordner, lager)

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        k = _konfiguration(ordner, ZWEI_BOLZEN)
        ziel = schreibe_konfiguration(tmp_path / "kopie.yaml", k)
        daten = yaml.safe_load(ziel.read_text(encoding="utf-8"))
        assert daten["lager"][0]["richtungen"] == ["radial", "axial"]


class TestAufbau:
    def test_zwei_bolzen_ergeben_schraege_sperren(self, ordner):
        aufbau = baue_aufgabe(_konfiguration(ordner, ZWEI_BOLZEN))
        aufgabe = aufbau.aufgabe
        assert aufgabe.gesperrte_dofs.size == 0
        knoten, q = aufgabe.schraeg
        assert knoten.size > 20
        # Rang 2 (radial + axial), die Achse z ist gesperrt
        assert np.allclose(np.trace(q, axis1=1, axis2=2), 2.0)
        assert np.allclose(q[:, 2, 2], 1.0)
        # Frei bleibt die Tangente: senkrecht zu Achse und Radius zur nächsten Bohrung.
        xyz = aufgabe.gitter.knotenkoordinaten()[knoten]
        mitten = aufbau.system.punkt_hin(np.array([[*LOCH_LINKS, 0.0], [*LOCH_RECHTS, 0.0]]))
        naechste = mitten[np.argmin(np.abs(xyz[:, None, 0] - mitten[None, :, 0]), axis=1)]
        radial = xyz - naechste
        radial[:, 2] = 0.0
        tangential = np.cross([0.0, 0.0, 1.0], radial)
        assert (
            np.abs(np.einsum("mij,mj->mi", q, tangential)).max() < 1e-9 * np.abs(tangential).max()
        )
        assert np.allclose(np.einsum("mij,mj->mi", q, radial), radial)

    def test_drehbar_ist_nachgiebiger_als_fest(self, ordner):
        """Dieselben Bohrungen fest gelagert halten steifer als mit Bolzen."""
        bolzen = baue_aufgabe(_konfiguration(ordner, ZWEI_BOLZEN)).aufgabe
        fest = baue_aufgabe(
            _konfiguration(
                ordner,
                [_loch(LOCH_LINKS, "fest_links"), _loch(LOCH_RECHTS, "fest_rechts")],
            )
        ).aufgabe
        c = []
        for a in (bolzen, fest):
            op = FEOperator(
                a.gitter,
                steifigkeit(a.material.steifigkeit),
                a.gesperrte_dofs,
                aktiv=~a.zonen.leer,
                schraeg=a.schraeg,
            )
            s = simp_skalierung(np.ones(a.gitter.nel))
            f = a.lastfaelle[0].kraft_N
            c.append(float(f @ op.loese(s, f, verfahren="direkt")))
        assert c[0] > 1.05 * c[1]

    def test_ein_bolzen_allein_laesst_die_drehung_frei(self, ordner):
        with pytest.raises(ValueError, match="frei bewegen: um die Achse"):
            baue_aufgabe(_konfiguration(ordner, [ZWEI_BOLZEN[0]]))

    def test_ohne_axial_gleitet_das_bauteil(self, ordner):
        lager = [
            _loch(LOCH_LINKS, "a", ("radial",)),
            _loch(LOCH_RECHTS, "b", ("radial",)),
        ]
        with pytest.raises(ValueError, match="frei bewegen: entlang"):
            baue_aufgabe(_konfiguration(ordner, lager))

    def test_ein_bolzen_und_ein_festes_lager_genuegen(self, ordner):
        lager = [ZWEI_BOLZEN[0], _loch(LOCH_RECHTS, "fest_rechts", ("y",))]
        aufgabe = baue_aufgabe(_konfiguration(ordner, lager)).aufgabe
        assert aufgabe.gesperrte_dofs.size and aufgabe.schraeg is not None

    def test_schwerkraft_mit_bolzen(self, ordner):
        k = _konfiguration(
            ordner,
            ZWEI_BOLZEN,
            schwerkraft={"richtung": [0, -1, 0], "lastfall": 1},
        )
        aufgabe = baue_aufgabe(k).aufgabe
        from voxwerk.fem.schraeg import gesperrter_anteil

        f = aufgabe.lastfaelle[0].kraft_N
        assert np.abs(gesperrter_anteil(f, aufgabe.schraeg)).max() < 1e-12 * np.abs(f).max()

    def test_der_schluessel_des_vollraums_kennt_die_bolzen(self, ordner):
        bolzen = baue_aufgabe(_konfiguration(ordner, ZWEI_BOLZEN)).aufgabe
        nur_radial_axial_links_tangential = baue_aufgabe(
            _konfiguration(
                ordner,
                [
                    _loch(LOCH_LINKS, "bolzen_links", ("radial", "axial", "tangential")),
                    ZWEI_BOLZEN[1],
                ],
            )
        ).aufgabe
        assert schluessel_vollraum(bolzen) != schluessel_vollraum(nur_radial_axial_links_tangential)


class TestOberflaeche:
    """Die Liste der Lasten nimmt Bolzenrichtungen nur auf Bohrungen an."""

    @staticmethod
    def _zeile(auswahl, richtungen):
        from voxwerk.config.lesen import LagerAngabe
        from voxwerk.ui.lasten import Zeile

        lager = LagerAngabe(name="b", auswahl=auswahl)
        return Zeile(art="lager", name="b", beschreibung="", quelle=lager, richtungen=richtungen)

    def test_auf_der_bohrung_in_fester_reihenfolge(self):
        from test_ui_lasten import zylinder

        from voxwerk.ui.lasten import _richtungen_aus_zeile

        zeile = self._zeile(zylinder(), ("tangential", "radial"))
        assert zeile.ist_bohrungslager
        assert _richtungen_aus_zeile(zeile, "b") == ("radial", "tangential")

    def test_auf_einer_ebene_nicht_und_gemischt_nicht(self):
        from test_ui_lasten import zylinder
        from test_ui_lasten_arten import ebene

        from voxwerk.ui.lasten import _richtungen_aus_zeile

        with pytest.raises(ValueError, match="ausschließlich Bohrungen"):
            _richtungen_aus_zeile(self._zeile(ebene(), ("radial",)), "b")
        with pytest.raises(ValueError, match="mischt"):
            _richtungen_aus_zeile(self._zeile(zylinder(), ("x", "radial")), "b")


class TestInselnAmBolzen:
    """Die Festigkeitsprüfung behält nur Teile, die alle Starrkörperbewegungen sperren."""

    @staticmethod
    def _haelt(richtungen, mitten):
        """Ein Quader 6 x 2 x 2 mm, je Mitte eine Bohrung mit Achse in x an der Stirnfläche."""
        from voxwerk.core import Gitter
        from voxwerk.fem.schraeg import bolzenprojektoren
        from voxwerk.strength.zusammenhang import _haelt_alle_bewegungen, _stuetzrichtungen

        g = Gitter(6, 2, 2, 1.0)
        xyz = g.knotenkoordinaten()
        achse = np.array([1.0, 0.0, 0.0])
        knoten, qs = [], []
        for mitte in map(np.asarray, mitten):
            abstand = np.linalg.norm(xyz[:, 1:] - mitte[1:], axis=1)
            k = np.flatnonzero(np.isclose(xyz[:, 0], mitte[0]) & (abstand > 1e-9))
            knoten.append(k)
            qs.append(bolzenprojektoren(xyz[k], mitte, achse, richtungen, 1.0))
        stuetz = _stuetzrichtungen(
            np.empty(0, dtype=np.int64), (np.concatenate(knoten), np.concatenate(qs))
        )
        return _haelt_alle_bewegungen(g.elementknoten(), *stuetz, xyz)

    def test_eine_bohrung_ohne_tangential_ist_ein_gelenk(self):
        assert not self._haelt(("radial", "axial"), [(0.0, 1.0, 1.0)])

    def test_zwei_bohrungen_auf_einer_achse_sind_ein_scharnier(self):
        assert not self._haelt(("radial", "axial"), [(0.0, 1.0, 1.0), (6.0, 1.0, 1.0)])

    def test_mit_tangential_oder_versetzter_zweiter_achse_haelt_es(self):
        assert self._haelt(("radial", "axial", "tangential"), [(0.0, 1.0, 1.0)])
        assert self._haelt(("radial", "axial"), [(0.0, 1.0, 1.0), (6.0, 0.5, 1.0)])
