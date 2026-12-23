# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Verformung und Lagerkräfte am Netz des Nachweises (docs/vorschlag_verformung_lagerkraefte.md).

Die Lösungen kommen aus der Balkentheorie und dem Hebelgesetz, nicht aus dem Programm. Das Netz ist
ein regelmäßig zerlegter Quader (`quadernetz`), damit die Zahlen nicht mit fTetWild streuen.
"""

from __future__ import annotations

from concurrent.futures import Future
from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("skfem")
pytest.importorskip("pytetwild")

L, B, H = 80.0, 10.0, 10.0
E1, E3, G13 = 3500.0, 3300.0, 1250.0
MATERIAL = f"""
name: Pruefmaterial
steifigkeit: {{E1_MPa: {E1}, E3_MPa: {E3}, nu12: 0.36, nu13: 0.36, G13_MPa: {G13}}}
festigkeit: {{Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""


def _ebene(punkt, normale) -> dict:
    return {"ebene": {"punkt_mm": list(punkt), "normale": list(normale)}}


LINKS = _ebene((0, 0, 0), (-1, 0, 0))
RECHTS = _ebene((L, 0, 0), (1, 0, 0))
OBEN = _ebene((0, 0, H), (0, 0, 1))
UNTEN = _ebene((0, 0, 0), (0, 0, -1))


def _kraft(name="last", lastfall=1, auswahl=RECHTS, **werte) -> dict:
    return {"name": name, "lastfall": lastfall, "auswahl": auswahl, **werte}


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("lagerkraefte")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(L, B, H))
    balken.apply_translation([L / 2, B / 2, H / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _nachweis(
    ordner,
    lager,
    kraefte,
    bett=(0, 0, 1),
    teilung=(32, 4, 4),
    voxel=2.5,
    feld=None,
    zusatz=None,
    **weitere,
):
    """Der ganze Nachweis am regelmäßigen Netz des Balkens (statt fTetWild).

    `zusatz` geht an `nachweis_am_netz`, `weitere` in die Konfiguration.
    """
    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.geometry_in.aufbau import baue_aufgabe
    from voxwerk.validation.am_netz import nachweis_am_netz
    from voxwerk.validation.tetraeder_fe import quadernetz

    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 7.5,
            "druckrichtungen": [
                {"name": "lage", "ebene": {"punkt_mm": [0, 0, 0], "normale": list(bett)}}
            ],
            "richtung_wahl": "lage",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": voxel,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": lager,
        "kraefte": kraefte,
        **weitere,
    }
    pfad = ordner / "lauf.yaml"
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    k = lies_konfiguration(pfad)
    aufbau = baue_aufgabe(k)
    knoten, tetraeder = quadernetz((L, B, H), teilung)
    netz: Future = Future()
    netz.set_result((aufbau.system.punkt_hin(knoten), tetraeder, ""))
    ergebnis = nachweis_am_netz(
        aufbau.aufgabe,
        k,
        aufbau.system,
        ordner / "balken.stl",
        None,
        None,
        None,
        netz_vorab=netz,
        verformungsfeld=feld,
        **(zusatz or {}),
    )
    assert ergebnis.gelaufen, ergebnis.grund
    return ergebnis


def _je_stelle(ergebnis, lastfall=0) -> dict:
    name = ergebnis.verformungen[lastfall].lastfall
    return {k.stelle: k for k in ergebnis.lagerkraefte if k.lastfall == name}


FEST = [{"name": "wand", "auswahl": LINKS}]


class TestKragbalken:
    @pytest.fixture(scope="class")
    def ergebnis(self, ordner):
        return _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -20])])

    def test_die_verformung_folgt_der_balkentheorie(self, ergebnis):
        biegung = 20 * L**3 / (3 * E1 * B * H**3 / 12)
        schub = 20 * L / (5 / 6 * G13 * B * H)
        (v,) = ergebnis.verformungen
        assert v.groesste_mm == pytest.approx(biegung + schub, rel=0.02)
        assert v.ort_mm[0] == pytest.approx(L)

    def test_die_wand_traegt_kraft_und_einspannmoment(self, ergebnis):
        (k,) = ergebnis.lagerkraefte
        assert k.stelle == "wand"
        assert k.kraft_N == pytest.approx((0, 0, -20), abs=1e-4)
        # Kraft des Bauteils auf die Wand: r x F = (L, 0, 0) x (0, 0, -20) = (0, 20 L, 0)
        assert k.moment_Nmm == pytest.approx((0, 20 * L, 0), abs=1e-2)
        assert k.mitte_mm == pytest.approx((0, B / 2, H / 2), abs=1e-6)

    def test_eine_flaeche_hat_keine_achse(self, ergebnis):
        assert ergebnis.lagerkraefte[0].laengs_N is None

    def test_kein_hinweis_wenn_die_summe_stimmt(self, ergebnis):
        assert ergebnis.lagerkraft_hinweis == ""


def test_das_hebelgesetz_teilt_die_last_auf_zwei_auflager(ordner):
    """Träger mit Federn an beiden Enden; Last bei 3/4 der Länge (Kräfte- und Momentensumme)."""

    lager = [
        {"name": "ende", "auswahl": LINKS, "richtungen": ["x", "y"]},
        {"name": "federn_statt_kipp", "auswahl": RECHTS, "richtungen": ["y"]},
    ]
    federn = [
        {"name": "feder_a", "auswahl": LINKS, "steifigkeit_N_mm": [0, 0, 100]},
        {"name": "feder_b", "auswahl": RECHTS, "steifigkeit_N_mm": [0, 0, 100]},
    ]
    # Kraft in z mit Wirkungslinie bei x = 3/4 L; die Enden drehen sich gegen x-Lager und Federn.
    e = _nachweis(
        ordner,
        lager,
        [_kraft(kraft_N=[0, 0, -40], angriffspunkt_mm=[0.75 * L, B / 2, H])],
        federn=federn,
    )
    s = _je_stelle(e)
    a, b, ende = s["feder_a"], s["feder_b"], s["ende"]
    assert a.kraft_N[2] + b.kraft_N[2] == pytest.approx(-40, abs=1e-3)
    # Momentensumme um die linke Mitte (y): Hebel der Last gegen Feder b und alle Endmomente.
    links = b.kraft_N[2] * -L + a.moment_Nmm[1] + b.moment_Nmm[1] + ende.moment_Nmm[1]
    assert links == pytest.approx(40 * 0.75 * L, rel=1e-3)
    assert abs(b.kraft_N[2]) > abs(a.kraft_N[2])


class TestFedern:
    def test_nur_federn_tragen_die_last(self, ordner):
        e = _nachweis(
            ordner,
            [],
            [_kraft(kraft_N=[30, 0, 0])],
            federn=[{"name": "f", "auswahl": [LINKS, RECHTS], "steifigkeit_N_mm": [100, 100, 100]}],
        )
        s = _je_stelle(e)
        assert set(s) == {"f", "f (Auswahl 2)"}
        assert sum(k.kraft_N[0] for k in s.values()) == pytest.approx(30, abs=1e-3)
        # Dehnung klein gegen den Federweg: Beide Enden wandern fast gleich, 30 / 100 = 0,3 mm.
        assert e.verformungen[0].groesste_mm == pytest.approx(0.3, rel=0.03)


def test_jede_auswahl_ist_eine_eigene_stelle(ordner):
    """Beide Enden fest, Last gleichmäßig oben: jedes Ende trägt die Hälfte."""
    e = _nachweis(
        ordner,
        [{"name": "beide", "auswahl": [LINKS, RECHTS]}],
        [_kraft(auswahl=OBEN, kraft_N=[0, 0, -20])],
        voxel=1.25,  # die Ausnahmezone um Lager und Last ist sonst so groß wie der Balken
    )
    s = _je_stelle(e)
    assert set(s) == {"beide", "beide (Auswahl 2)"}
    for k in s.values():
        assert k.kraft_N[2] == pytest.approx(-10, rel=1e-2)


def test_richtungen_gehoeren_der_stelle_die_sie_sperrt(ordner):
    """Zwei Lager an derselben Fläche: Das eine hält x, das andere y und z."""
    e = _nachweis(
        ordner,
        [
            {"name": "nur_x", "auswahl": LINKS, "richtungen": ["x"]},
            {"name": "nur_yz", "auswahl": LINKS, "richtungen": ["y", "z"]},
        ],
        [_kraft(kraft_N=[12, 0, -20])],
    )
    s = _je_stelle(e)
    assert s["nur_x"].kraft_N == pytest.approx((12, 0, 0), abs=1e-3)
    assert s["nur_yz"].kraft_N == pytest.approx((0, 0, -20), abs=1e-3)
    assert not e.lagerkraft_geteilt


def test_teilen_sich_zwei_stellen_eine_richtung_steht_es_da(ordner):
    e = _nachweis(
        ordner,
        [
            {"name": "a", "auswahl": LINKS, "richtungen": ["x", "y"]},
            {"name": "b", "auswahl": LINKS, "richtungen": ["y", "z"]},
        ],
        [_kraft(kraft_N=[0, 5, 20])],
    )
    assert e.lagerkraft_geteilt
    s = _je_stelle(e)
    assert s["a"].kraft_N == pytest.approx((0, 5, 0), abs=1e-3)
    assert s["b"].kraft_N == pytest.approx((0, 0, 20), abs=1e-3)


@pytest.mark.parametrize("bett", [(1, 0, 0), (0, 1, 0)])
def test_die_werte_stehen_in_cad_koordinaten(ordner, bett):
    e = _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -20])], bett=bett)
    (k,) = e.lagerkraefte
    assert k.kraft_N == pytest.approx((0, 0, -20), abs=1e-3)
    assert k.moment_Nmm == pytest.approx((0, 20 * L, 0), abs=0.1)
    assert e.verformungen[0].ort_mm[0] == pytest.approx(L)


def test_last_in_beide_richtungen(ordner):
    e = _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -20], gegenanteil=0.5)])
    hin, her = e.verformungen
    assert her.groesste_mm == pytest.approx(0.5 * hin.groesste_mm, rel=1e-6)
    a, b = e.lagerkraefte
    assert a.kraft_N[2] == pytest.approx(-20, abs=1e-3)
    assert b.kraft_N[2] == pytest.approx(10, abs=1e-3)


def test_eigengewicht_kommt_im_lager_an(ordner):
    e = _nachweis(
        ordner,
        FEST,
        [_kraft(kraft_N=[0, 0, -1])],
        schwerkraft={"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": 1000.0},
    )
    gewicht = 1.24e-9 * L * B * H * 1e6
    assert e.lagerkraefte[0].kraft_N[2] == pytest.approx(-1 - gewicht, rel=1e-4)


def test_stimmt_die_summe_nicht_gibt_es_eine_meldung_statt_zahlen():
    from voxwerk.validation.lagerkraefte import summe_stimmt

    punkte = np.array([[0.0, 0, 0], [10.0, 0, 0]])
    last = np.array([[0.0, 0, 0], [0, 0, -10.0]])
    gut = np.array([[0.0, 0, 0], [0, 0, -10.0]])
    assert summe_stimmt(punkte, last, punkte, gut)
    assert not summe_stimmt(punkte, last, punkte, gut * 0.99)
    # Gleiche Kraftsumme, falscher Hebel
    assert not summe_stimmt(punkte, last, punkte, gut[::-1])


def test_das_feld_fuer_die_ansicht(ordner):
    feld: dict = {}
    e = _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -20], gegenanteil=1)], feld=feld)
    u = feld["verschiebung"]
    assert u.shape == (2, len(feld["knoten"]), 3)
    assert list(feld["lastfaelle"]) == [v.lastfall for v in e.verformungen]
    rechts = feld["knoten"][:, 0] > L - 1e-6
    assert np.linalg.norm(u[0][rechts], axis=1).max() == pytest.approx(
        e.verformungen[0].groesste_mm, rel=1e-2
    )
    assert np.allclose(u[0][feld["knoten"][:, 0] < 1e-6], 0.0, atol=1e-12)


class TestBolzen:
    """Platte mit zwei Bohrungen; Bolzen halten radial nur auf Druck."""

    @pytest.fixture(scope="class")
    def ergebnis(self, tmp_path_factory):
        from dataclasses import replace

        from test_aufbau import (
            LOCH_LINKS,
            LOCH_RADIUS,
            LOCH_RECHTS,
            PLATTE,
            baue_platte,
            konfigurationstext,
        )
        from test_aufbau import MATERIAL as WERKSTOFF

        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.geometry_in.aufbau import baue_aufgabe
        from voxwerk.validation.am_netz import nachweis_am_netz

        o = tmp_path_factory.mktemp("bolzen")
        (o / "materials").mkdir()
        (o / "materials" / "pruefmaterial.yaml").write_text(WERKSTOFF, encoding="utf-8")
        baue_platte().export(str(o / "platte.stl"))
        lager = [
            {
                "name": f"bolzen_{n}",
                "richtungen": ["radial", "axial"],
                "auswahl": {
                    "zylinder": {
                        "mittelpunkt_mm": [*m, PLATTE[2] / 2],
                        "achse": [0, 0, 1],
                        "radius_mm": LOCH_RADIUS,
                        "laenge_mm": PLATTE[2],
                    }
                },
            }
            for n, m in (("links", LOCH_LINKS), ("rechts", LOCH_RECHTS))
        ]
        rand = _ebene((PLATTE[0], 0, 0), (1, 0, 0))
        text = konfigurationstext(
            lager=lager, kraefte=[_kraft(auswahl=rand, kraft_N=[0, -80, 6])], geschuetzt=[]
        )
        (o / "l.yaml").write_text(text, encoding="utf-8")
        k = replace(lies_konfiguration(o / "l.yaml"), voxelgroesse_mm=1.0)
        a = baue_aufgabe(k)
        e = nachweis_am_netz(
            a.aufgabe, k, a.system, o / "platte.stl", None, None, None, resonanzen=2, knicken=True
        )
        assert e.gelaufen, e.grund
        return e

    def test_die_summe_ist_die_last(self, ergebnis):
        assert ergebnis.lagerkraft_hinweis == ""
        summe = np.sum([k.kraft_N for k in ergebnis.lagerkraefte], axis=0)
        assert summe == pytest.approx((0, -80, 6), abs=1e-2)

    def test_laengs_und_quer_zur_achse(self, ergebnis):
        for k in ergebnis.lagerkraefte:
            assert k.laengs_N == pytest.approx(abs(k.kraft_N[2]))
            assert k.quer_N == pytest.approx(np.hypot(k.kraft_N[0], k.kraft_N[1]))

    def test_der_bezug_liegt_auf_der_bohrungsachse(self, ergebnis):
        from test_aufbau import LOCH_LINKS

        assert ergebnis.lagerkraefte[0].mitte_mm[:2] == pytest.approx(LOCH_LINKS, abs=1e-6)

    def test_fuer_die_schwingungen_liegt_der_bolzen_ringsum_an(self, ergebnis):
        r = ergebnis.resonanz
        assert r.hinweis == "" and r.bolzen_beidseitig
        assert len(r.schwingungen) == 2
        assert 0.0 < r.schwingungen[0].frequenz_Hz <= r.schwingungen[1].frequenz_Hz

    def test_das_knicken_rechnet_mit_der_kontaktmenge(self, ergebnis):
        k = ergebnis.knicken
        assert k.hinweis == "" and len(k.faelle) == 1
        assert k.faelle[0].faktor is None or k.faelle[0].faktor > 1.0
