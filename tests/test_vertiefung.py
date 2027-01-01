# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Schutzbereich um mehrere Flächen: Sechskant mit Fase, runde Senkung, verlängerte Bohrung.

Vorbild ist ein Teil des Nutzers (30.12.2026): Sechskant 7,2 mm, 3 mm tief, 45-Grad-Fase 1 mm,
Bohrung 4,5 mm durch den Boden.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from voxwerk.geometry_in.vertiefung import (
    Vertiefung,
    vertiefung_aus_flaechen,
    vertiefung_aus_kreisen,
    zusammenhaengende,
)

SW = 7.2
R6 = SW / math.sqrt(3.0)


def _ring(radius: float, x: float, n: int, start: float = 0.0) -> np.ndarray:
    w = start + 2.0 * np.pi * np.arange(n) / n
    return np.column_stack([np.full(n, x), radius * np.cos(w), radius * np.sin(w)])


def _baender(a: np.ndarray, b: np.ndarray) -> list:
    """Je Kante zweier gleicher Ringe ein Viereck, Normalen nach innen (Hohlraum)."""
    n = len(a)
    aus = []
    for i in range(n):
        j = (i + 1) % n
        p = np.array([a[i], a[j], b[j], b[i]])
        d = np.array([[0, 1, 2], [0, 2, 3]])
        m = np.cross(p[1] - p[0], p[2] - p[0])
        if m @ np.array([0.0, *p.mean(axis=0)[1:]]) > 0.0:
            d = d[:, ::-1]
        aus.append((p, d))
    return aus


def _mantel(a, b):
    teile = _baender(a, b)
    d = np.vstack([t[1] + 4 * i for i, t in enumerate(teile)])
    return np.vstack([t[0] for t in teile]), d


def _boden(ring, normale_x):
    n = len(ring)
    p = np.vstack([ring, ring.mean(axis=0)])
    d = np.array([[i, (i + 1) % n, n] for i in range(n)])
    if np.cross(p[d[0, 1]] - p[d[0, 0]], p[d[0, 2]] - p[d[0, 0]])[0] * normale_x < 0:
        d = d[:, ::-1]
    return p, d


def _sechskant():
    """Öffnung bei x = 0, Fase bis 1, Wände bis 4, Bohrung bis 7,5."""
    schlag = 1.0 / math.cos(math.pi / 6.0)
    fase = _baender(_ring(R6 + schlag, 0.0, 6), _ring(R6, 1.0, 6))
    wand = _baender(_ring(R6, 1.0, 6), _ring(R6, 4.0, 6))
    boden = _boden(_ring(R6, 4.0, 6), -1.0)
    bohrung = _mantel(_ring(2.25, 4.0, 48), _ring(2.25, 7.5, 48))
    return fase, wand, boden, bohrung


def _drin(zone, *punkte):
    return zone.enthaelt(np.array(punkte, dtype=float)).tolist()


class TestSechskant:
    def test_die_waende_ergeben_einen_bereich_mit_der_hoehe_der_waende(self):
        _fase, wand, _boden_, _b = _sechskant()
        z = vertiefung_aus_flaechen(wand, 2.0)
        np.testing.assert_allclose(np.abs(z.achse), [1, 0, 0], atol=1e-9)
        assert z.boden.tolist() == [0]
        w = math.radians(30.0)  # Mitte einer Seite
        for abstand, erwartet in ((SW / 2 + 1.99, True), (SW / 2 + 2.01, False)):
            punkt = [2.5, abstand * math.cos(w), abstand * math.sin(w)]
            assert _drin(z, punkt) == [erwartet]
        # An der Ecke rund: Offset vom Eckpunkt aus.
        assert _drin(z, [2.5, R6 + 1.99, 0], [2.5, R6 + 2.01, 0]) == [True, False]
        assert _drin(z, [0.99, 0, 5], [1.01, 0, 5], [3.99, 0, 5], [4.01, 0, 5]) == [
            False,
            True,
            True,
            False,
        ]

    def test_die_fase_geht_mit(self):
        fase, wand, _bo, _b = _sechskant()
        z = vertiefung_aus_flaechen([*fase, *wand], 2.0)
        w = math.radians(30.0)
        for x, halb in ((0.01, SW / 2 + 0.99), (0.5, SW / 2 + 0.5), (3.0, SW / 2)):
            for d, erwartet in ((1.98, True), (2.02, False)):
                p = [x, (halb + d) * math.cos(w), (halb + d) * math.sin(w)]
                assert _drin(z, p) == [erwartet], (x, d)

    def test_der_boden_wird_ins_material_dicker(self):
        fase, wand, boden, bohrung = _sechskant()
        z = vertiefung_aus_flaechen([*fase, *wand, boden], 2.0)
        assert _drin(z, [5.99, 0, 4], [6.01, 0, 4], [5, 0, 6]) == [True, False, False]
        mit = vertiefung_aus_flaechen([*fase, *wand, boden, bohrung], 2.0)
        assert _drin(mit, [7.4, 0, 4.2], [7.4, 0, 4.3], [7.6, 0, 3]) == [True, False, False]

    def test_schraeg_im_raum(self):
        fase, wand, boden, _b = _sechskant()
        w = 0.7
        r = np.array([[1, 0, 0], [0, math.cos(w), -math.sin(w)], [0, math.sin(w), math.cos(w)]])
        r = r @ np.array([[math.cos(w), 0, math.sin(w)], [0, 1, 0], [-math.sin(w), 0, math.cos(w)]])
        gerade = vertiefung_aus_flaechen([*fase, *wand, boden], 1.5)
        schief = vertiefung_aus_flaechen(
            [(p @ r.T + 5.0, d) for p, d in (*fase, *wand, boden)], 1.5
        )
        proben = np.random.default_rng(2).uniform(-8, 8, (4000, 3))
        gleich = gerade.enthaelt(proben) == schief.enthaelt(proben @ r.T + 5.0)
        assert np.count_nonzero(~gleich) <= 4  # nur Punkte genau auf dem Rand (Kreisfacetten)

    def test_verlaengern_an_beiden_enden(self):
        _f, wand, _bo, _b = _sechskant()
        from dataclasses import replace

        z = replace(
            vertiefung_aus_flaechen(wand, 2.0), verlaengern_vor_mm=3.0, verlaengern_zurueck_mm=0.5
        )
        assert z.achse[0] > 0
        assert _drin(z, [6.9, 0, 0], [7.1, 0, 0], [0.6, 0, 0], [0.4, 0, 0]) == [
            True,
            False,
            True,
            False,
        ]


class TestWasNichtPasst:
    def test_zwei_waende_sind_kein_umriss(self):
        _f, wand, _bo, _b = _sechskant()
        with pytest.raises(ValueError, match="rundherum"):
            vertiefung_aus_flaechen([wand[0], wand[3], wand[1]])

    def test_ein_stern_ist_nicht_nach_aussen_gewoelbt(self):
        w = np.arange(12) * np.pi / 6
        r = np.where(np.arange(12) % 2, 3.0, 6.0)
        ring = np.column_stack([np.zeros(12), r * np.cos(w), r * np.sin(w)])
        with pytest.raises(ValueError, match="gewölbt"):
            vertiefung_aus_flaechen(_baender(ring, ring + [4.0, 0, 0]))

    def test_ein_boden_weit_ueber_den_rand(self):
        _f, wand, _bo, _b = _sechskant()
        with pytest.raises(ValueError, match="hinaus"):
            vertiefung_aus_flaechen([*wand, _boden(_ring(20.0, 4.0, 6), -1.0)])

    @pytest.mark.parametrize(
        "aenderung", [{"boden": [2]}, {"offset_mm": 0.0}, {"verlaengern_vor_mm": -1.0}]
    )
    def test_falsche_werte(self, aenderung):
        z = vertiefung_aus_kreisen(np.zeros(3), np.array([0, 0, 1.0]), 5.0, (2.0, 2.0))
        werte = {n: getattr(z, n) for n in ("name", "achse", "eckpunkte_mm", "abschnitte", "boden")}
        with pytest.raises(ValueError):
            Vertiefung(**{**werte, "offset_mm": 1.0, **aenderung})


def test_welche_flaechen_zusammengehoeren():
    fase, wand, boden, bohrung = _sechskant()
    weit = [(p + [0, 50, 0], d) for p, d in wand[:2]]
    gruppen = zusammenhaengende([wand[0], *weit, *fase, *wand[1:]])
    assert gruppen == [[0, *range(3, 14)], [1, 2]]


def test_rund_wird_zylinder_und_kegel():
    kegel = _mantel(_ring(5.0, 0.0, 48), _ring(4.0, 1.0, 48))
    rohr = _mantel(_ring(4.0, 1.0, 48), _ring(4.0, 4.5, 48))
    z = vertiefung_aus_flaechen([kegel, rohr], 2.0)
    formen = z.kreiskegel()
    assert len(formen) == 2 and all(f is not None for f in formen)
    np.testing.assert_allclose(formen[0][1:], (7.0, 6.0, 1.0), atol=1e-6)
    np.testing.assert_allclose(formen[1][1:], (6.0, 6.0, 3.5), atol=1e-6)
    assert vertiefung_aus_flaechen(_sechskant()[1]).kreiskegel() == [None]


def test_eine_einzelne_bohrung_laesst_sich_verlaengern():
    from dataclasses import replace

    z = vertiefung_aus_kreisen(np.array([0, 0, 5.0]), np.array([0, 0, -1.0]), 10.0, (2.0, 3.0))
    z = replace(z, offset_mm=1.0, verlaengern_zurueck_mm=4.0)
    assert z.achse[2] == 1.0
    # Radius 3 lag am Ende der umgekehrten Achse, also unten; dort geht es weiter.
    assert _drin(z, [3.9, 0, -3.9], [3.9, 0, -4.1], [3.9, 0, 9.9], [2.9, 0, 9.9]) == [
        True,
        False,
        False,
        True,
    ]


def test_aussenseiten_bleiben_einzeln():
    """Sonst wäre das ganze Bauteil geschützt."""
    _f, wand, _bo, _b = _sechskant()
    with pytest.raises(ValueError, match="Außenseite"):
        vertiefung_aus_flaechen([(p, d[:, ::-1]) for p, d in wand])


class TestInDateiUndExport:
    def _angabe(self, **aenderung):
        from voxwerk.config.lesen import AuswahlAngabe

        fase, wand, boden, bohrung = _sechskant()
        z = vertiefung_aus_flaechen([*fase, *wand, boden, bohrung], 2.0)
        felder = ("achse", "eckpunkte_mm", "abschnitte", "boden", "offset_mm")
        felder += ("verlaengern_vor_mm", "verlaengern_zurueck_mm")
        return AuswahlAngabe("vertiefung", {**{f: getattr(z, f) for f in felder}, **aenderung})

    def test_schreiben_und_lesen(self):
        import yaml

        from voxwerk.config.lesen import _lies_auswahl
        from voxwerk.config.schreiben import _auswahl

        a = self._angabe(verlaengern_vor_mm=1.5)
        b = _lies_auswahl(yaml.safe_load(yaml.safe_dump(_auswahl(a))), "Test")
        proben = np.random.default_rng(1).uniform(-9, 9, (3000, 3))
        x, y = (k.erzeuge("z", np.eye(3), np.zeros(3)) for k in (a, b))
        assert np.array_equal(x.enthaelt(proben), y.enthaelt(proben))
        assert y.verlaengern_vor_mm == 1.5
        roh = _auswahl(a)
        roh["vertiefung"]["verlaengern_vor_mm"] = -1
        with pytest.raises(ValueError, match="negativ"):
            _lies_auswahl(roh, "Test")

    def test_exakter_koerper(self):
        """Volumen des CAD-Körpers gegen eine Zählung der Punkte; die eingerückte Zone ist
        kleiner und liegt darin."""
        pytest.importorskip("OCP")
        from voxwerk.postprocess.cad_koerper import eingerueckt, volumen, zonenform, zonenkoerper

        a = self._angabe(verlaengern_vor_mm=2.0)
        form = zonenform("z", a.art, a.werte)
        zone = form.vertiefung
        proben = np.random.default_rng(3).uniform([-1, -9, -9], [11, 9, 9], (400_000, 3))
        gezaehlt = zone.enthaelt(proben).mean() * 12 * 18 * 18
        exakt = volumen(zonenkoerper(form))
        assert exakt == pytest.approx(gezaehlt, rel=0.01)
        klein = eingerueckt(form)
        assert 0.9 * exakt < volumen(zonenkoerper(klein)) < exakt
        drin = klein.vertiefung.enthaelt(proben)
        assert np.all(zone.enthaelt(proben[drin]))

    def test_umriss_und_huellzylinder(self):
        from voxwerk.ui.zonenumriss import umriss_linien

        zone = self._angabe().erzeuge("z", np.eye(3), np.zeros(3))
        punkte, linien = umriss_linien(zone)
        assert len(linien) > 20 and linien.max() < len(punkte)
        for mitte, radius, laenge in zone.huellzylinder():
            assert abs(mitte[1]) < 1e-6 and 4.0 < radius < 8.0 and laenge > 0.9


def test_ein_feines_netz_braucht_keine_riesige_matrix():
    """300.000 Dreiecke verlangten 128 GB; gebraucht werden nur drei Richtungen (01.01.2027)."""
    import trimesh

    from voxwerk.geometry_in.vertiefung import achse_der_flaechen

    rohr = trimesh.creation.annulus(r_min=4.0, r_max=10.0, height=10.0, sections=64)
    p, d = np.asarray(rohr.vertices), np.asarray(rohr.faces)
    for _ in range(4):
        p, d = trimesh.remesh.subdivide(p, d)
    assert len(d) > 100_000
    assert np.allclose(np.abs(achse_der_flaechen([(p, d)])), [0.0, 0.0, 1.0], atol=1e-9)
