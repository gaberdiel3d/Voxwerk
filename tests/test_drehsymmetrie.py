# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehsymmetrie: Stufe, Gegenstücke, Lastschutz, Datei und Aufbau (Nutzer, 31.12.2026)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import test_symmetrie as sym
from test_symmetrie import _zonen, ordner  # noqa: F401

from voxwerk.core import Gitter
from voxwerk.core.problem import Drehsymmetrie, Symmetrieebene
from voxwerk.design.drehsymmetrie import Drehstufe, auf_alle_abschnitte, ohne_gegenstueck


def _rad(n=24, nz=2, bohrung=3.0, h=1.0):
    """Eine runde Scheibe mit Bohrung; die Achse liegt in der Gittermitte."""
    g = Gitter(n, n, nz, h_mm=h)
    m = g.elementmittelpunkte()
    r = np.hypot(m[:, 0] - n * h / 2, m[:, 1] - n * h / 2)
    return g, _zonen(g.nel, leer=np.flatnonzero((r > n * h / 2) | (r < bohrung)))


def _dreh(anzahl=5, gespiegelt=False, winkel0=0.0, mitte=(12.0, 12.0, 0.0), achse=2):
    return Drehsymmetrie(achse, mitte, winkel0, anzahl, gespiegelt)


ARTEN = [(5, False, 0.0), (3, True, 0.4), (4, False, 0.0), (2, True, 0.0), (100, False, 0.1)]


class TestStufe:
    @pytest.mark.parametrize("anzahl, gespiegelt, winkel0", ARTEN)
    def test_summe_konstante_und_bereich_bleiben(self, anzahl, gespiegelt, winkel0):
        g, z = _rad()
        stufe = Drehstufe(g, z, _dreh(anzahl, gespiegelt, winkel0))
        x = np.random.default_rng(1).uniform(size=z.n_aktiv)
        y = stufe.forward(x)
        assert y.sum() == pytest.approx(x.sum(), rel=1e-12)
        assert np.allclose(stufe.forward(np.full(z.n_aktiv, 0.4)), 0.4, atol=1e-12)
        assert y.min() >= 0.0 and y.max() <= 1.0

    @pytest.mark.parametrize("anzahl, gespiegelt, winkel0", ARTEN)
    def test_gradient_gegen_finite_differenzen(self, anzahl, gespiegelt, winkel0):
        g, z = _rad(12, 2, 2.0)
        stufe = Drehstufe(g, z, _dreh(anzahl, gespiegelt, winkel0, (6.0, 6.0, 0.0)))
        rng = np.random.default_rng(5)
        x, w = rng.uniform(size=z.n_aktiv), rng.normal(size=z.n_aktiv)

        def f(v):
            return float(w @ (stufe.forward(v) ** 2))

        ableitung = stufe.backward(x, 2.0 * w * stufe.forward(x))
        for e in rng.choice(z.n_aktiv, 6, replace=False):
            schritt = np.zeros(z.n_aktiv)
            schritt[e] = 1e-6
            erwartet = (f(x + schritt) - f(x - schritt)) / 2e-6
            assert ableitung[e] == pytest.approx(erwartet, rel=1e-6, abs=1e-9)

    def test_viermal_ist_auf_dem_gitter_genau(self):
        g, z = _rad()
        feld = np.zeros(g.nel)
        x = np.random.default_rng(2).uniform(size=z.n_aktiv)
        feld[z.aktiv] = Drehstufe(g, z, _dreh(4)).forward(x)
        bild = feld.reshape(g.nelz, g.nely, g.nelx)
        assert np.allclose(bild, np.rot90(bild, axes=(1, 2)), atol=1e-12)
        assert not np.allclose(bild, bild[:, ::-1], atol=1e-3)

    def test_gespiegelt_an_der_nulllinie(self):
        g, z = _rad()
        feld = np.zeros(g.nel)
        x = np.random.default_rng(2).uniform(size=z.n_aktiv)
        feld[z.aktiv] = Drehstufe(g, z, _dreh(3, gespiegelt=True)).forward(x)
        bild = feld.reshape(g.nelz, g.nely, g.nelx)
        assert np.allclose(bild, bild[:, ::-1], atol=1e-12)

    def test_eine_speiche_erscheint_fuenfmal_und_die_schichten_bleiben_getrennt(self):
        g, z = _rad(48, 2, 5.0)
        m = g.elementmittelpunkte()
        dx, dy = m[:, 0] - 24.0, m[:, 1] - 24.0
        winkel0 = np.radians(20.0)
        speiche = (np.abs(-np.sin(winkel0) * dx + np.cos(winkel0) * dy) < 2.0) & (
            np.cos(winkel0) * dx + np.sin(winkel0) * dy > 0
        )
        speiche &= g.elementindizes()[2] == 0
        feld = np.zeros(g.nel)
        stufe = Drehstufe(g, z, _dreh(5, mitte=(24.0, 24.0, 0.0)))
        feld[z.aktiv] = stufe.forward(speiche[z.aktiv].astype(float))
        assert not feld[g.elementindizes()[2] == 1].any()
        for i in range(5):
            w = winkel0 + 2 * np.pi * i / 5
            ort = np.floor(24.0 + 15.0 * np.array([np.cos(w), np.sin(w)])).astype(int)
            neben = w + np.pi / 5
            leer = np.floor(24.0 + 15.0 * np.array([np.cos(neben), np.sin(neben)])).astype(int)
            assert feld[g.elementnummer(*ort, 0)] == pytest.approx(0.2, abs=0.03)
            assert feld[g.elementnummer(*leer, 0)] == pytest.approx(0.0, abs=1e-12)

    @pytest.mark.parametrize("achse", [0, 1])
    def test_andere_achsen_sind_dieselbe_rechnung(self, achse):
        """Das Gitter umlaufend vertauscht ergibt dieselben Werte."""
        g, z = _rad(12, 3, 2.0)
        x = np.random.default_rng(3).uniform(size=g.nel)
        soll = np.zeros(g.nel)
        soll[z.aktiv] = Drehstufe(g, z, _dreh(5, winkel0=0.3, mitte=(6.0, 6.0, 0.0))).forward(
            x[z.aktiv]
        )
        # z wird zu `achse`, x und y folgen umlaufend.
        lage = {2: achse, 0: (achse + 1) % 3, 1: (achse + 2) % 3}
        groessen = [0, 0, 0]
        indizes: list = [None, None, None]
        mitte = [0.0, 0.0, 0.0]
        for alt, neu in lage.items():
            groessen[neu] = (12, 12, 3)[alt]
            indizes[neu] = g.elementindizes()[alt]
            mitte[neu] = (6.0, 6.0, 0.0)[alt]
        g2 = Gitter(*groessen, h_mm=1.0)
        nummer = g2.elementnummer(*indizes)
        x2, aktiv2 = np.empty(g.nel), np.empty(g.nel, bool)
        x2[nummer], aktiv2[nummer] = x, z.aktiv
        z2 = _zonen(g2.nel, leer=np.flatnonzero(~aktiv2))
        ist = np.zeros(g.nel)
        ist[aktiv2] = Drehstufe(
            g2, z2, _dreh(5, winkel0=0.3, mitte=tuple(mitte), achse=achse)
        ).forward(x2[aktiv2])
        assert np.allclose(ist[nummer], soll, atol=1e-12)

    def test_falsche_laenge_wird_gemeldet(self):
        g, z = _rad()
        with pytest.raises(ValueError, match="Form"):
            Drehstufe(g, z, _dreh()).forward(np.zeros(3))


class TestGegenstuecke:
    @pytest.mark.parametrize("anzahl, gespiegelt", [(3, False), (5, True), (8, False)])
    def test_am_runden_teil_fehlt_nichts(self, anzahl, gespiegelt):
        g, z = _rad()
        assert not ohne_gegenstueck(g, z, _dreh(anzahl, gespiegelt)).any()

    def test_ein_loch_fehlt_in_den_anderen_abschnitten(self):
        g, z = _rad(48, 1, 5.0)
        m = g.elementmittelpunkte()
        loch = np.hypot(m[:, 0] - 40.0, m[:, 1] - 24.0) < 4.0
        z = _zonen(g.nel, leer=np.flatnonzero(z.leer | loch))
        fehlt = ohne_gegenstueck(g, z, _dreh(4, mitte=(24.0, 24.0, 0.0)))
        assert fehlt.any()
        dort = m[fehlt] - (24.0, 24.0, 0.0)
        # nur an den drei Stellen, an denen das Loch in den anderen Abschnitten läge
        for x, y in dort[:, :2]:
            assert min(np.hypot(x, y - 16), np.hypot(x + 16, y), np.hypot(x, y + 16)) < 4.0

    def test_eine_maske_auf_alle_abschnitte(self):
        g, z = _rad()
        m = g.elementmittelpunkte() - (12.0, 12.0, 0.0)
        maske = np.hypot(m[:, 0] - 8.0, m[:, 1]) < 1.5
        alle = auf_alle_abschnitte(g, z, _dreh(4), maske)
        assert alle[maske].all() and alle.sum() == 4 * maske.sum()
        # an der 45°-Linie gespiegelt liegt das Bild von (8, 0) bei (0, 8)
        beide = auf_alle_abschnitte(g, z, _dreh(2, True, np.pi / 4), maske)
        assert np.array_equal(alle, beide)


class TestKette:
    def _aufgabe(self, **felder):
        # Kragarm 12 x 8 x 5, die Achse in seiner Mitte; halbe Drehung.
        return sym._kragarm(
            drehsymmetrie=Drehsymmetrie(2, (6.0, 4.0, 0.0), 0.0, 2, False), **felder
        )

    def test_die_drehstufe_steht_vorn(self):
        from voxwerk.optimize.lauf import baue_entwurfskette

        a = self._aufgabe()
        kette = baue_entwurfskette(a)
        assert isinstance(kette.stufen[0], Drehstufe)
        ohne = baue_entwurfskette(replace(a, drehsymmetrie=None))
        assert len(kette.stufen) == len(ohne.stufen) + 1

    def test_lastschutz_in_allen_abschnitten(self):
        from voxwerk.optimize.lauf import lastschutz_der_aufgabe

        a = self._aufgabe()
        g = a.gitter
        schutz = np.zeros(g.nel, bool)
        schutz[lastschutz_der_aufgabe(a)] = True
        i, j, k = g.elementindizes()
        assert np.array_equal(schutz, schutz[g.elementnummer(11 - i, 7 - j, k)])

    def test_der_lauf_liefert_gleiche_abschnitte(self):
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus

        a = self._aufgabe()
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=12, strafexponent_alle=4, beta_alle=4),
            verfahren="direkt",
        )
        g = a.gitter
        i, j, k = g.elementindizes()
        dichte = lauf.ergebnis.dichte
        assert np.allclose(dichte, dichte[g.elementnummer(11 - i, 7 - j, k)], atol=1e-6)
        assert lauf.ergebnis.volumenanteil == pytest.approx(a.ziel.verbleibender_anteil, abs=2e-2)

    def test_zusammen_mit_einer_ebene_wird_abgewiesen(self):
        with pytest.raises(ValueError, match="Symmetrieebene"):
            self._aufgabe(symmetrie=(Symmetrieebene("m", 1, 4.0),))

    @pytest.mark.parametrize("anzahl", [1, 101])
    def test_unbrauchbare_anzahl(self, anzahl):
        with pytest.raises(ValueError, match="Teilungen"):
            _dreh(anzahl)


ANGABE = {
    "achse_punkt_mm": [30, 10, 0],
    "achse_richtung": [0, 0, 2],
    "nullpunkt_mm": [55, 10, 3],
    "anzahl": 2,
    "gespiegelt": False,
}


def _lies(ordner, angabe, symmetrie=None, **kw):  # noqa: F811
    import yaml

    from voxwerk.config.lesen import lies_konfiguration

    daten = yaml.safe_load(sym._text(symmetrie, **kw))
    if angabe is not None:
        daten["drehsymmetrie"] = angabe
    (ordner / "dreh.yaml").write_text(yaml.safe_dump(daten), encoding="utf-8")
    return lies_konfiguration(ordner / "dreh.yaml")


class TestDatei:
    def test_ohne_angabe_keine(self, ordner):  # noqa: F811
        from voxwerk.config.schreiben import als_daten

        k = _lies(ordner, None)
        assert k.drehsymmetrie is None and "drehsymmetrie" not in als_daten(k)

    def test_lesen_und_schreiben(self, ordner):  # noqa: F811
        from voxwerk.config.schreiben import als_daten

        k = _lies(ordner, ANGABE)
        assert np.allclose(k.drehsymmetrie.achse_richtung, [0, 0, 1])
        assert als_daten(k)["drehsymmetrie"] == {**ANGABE, "achse_richtung": [0, 0, 1]}

    @pytest.mark.parametrize(
        "aenderung, muster",
        [
            ({"anzahl": 1}, "Teilungen"),
            ({"anzahl": 2.5}, "ganze Zahl"),
            ({"anzahl": True}, "ganze Zahl"),
            ({"gespiegelt": "ja"}, "gespiegelt"),
            ({"achse_richtung": [0, 0, 0]}, "Richtung"),
            ({"nullpunkt_mm": [30, 10, 7]}, "0°-Punkt"),
            ({"mist": 1}, "mist"),
        ],
    )
    def test_fehlerhafte_angaben(self, ordner, aenderung, muster):  # noqa: F811
        with pytest.raises(ValueError, match=muster):
            _lies(ordner, {**ANGABE, **aenderung})

    @pytest.mark.parametrize("feld", list(ANGABE))
    def test_jedes_feld_ist_pflicht(self, ordner, feld):  # noqa: F811
        with pytest.raises(ValueError, match=feld):
            _lies(ordner, {n: w for n, w in ANGABE.items() if n != feld})

    def test_zusammen_mit_einer_ebene(self, ordner):  # noqa: F811
        with pytest.raises(ValueError, match="Symmetrieebene"):
            _lies(ordner, ANGABE, sym.MITTE_Y)


class TestAufbau:
    def _aufbau(self, *args, **kw):
        from voxwerk.geometry_in.aufbau import baue_aufgabe

        return baue_aufgabe(_lies(*args, **kw))

    def test_achse_und_nullpunkt_im_druckkoordinatensystem(self, ordner):  # noqa: F811
        aufbau = self._aufbau(ordner, ANGABE)
        d = aufbau.aufgabe.drehsymmetrie
        assert (d.achse, d.anzahl, d.gespiegelt) == (2, 2, False)
        assert np.allclose(d.mitte_mm[:2], aufbau.system.punkt_hin(np.array([30.0, 10, 0]))[:2])
        richtung = aufbau.system.richtung_hin(np.array([1.0, 0, 0]))
        assert np.allclose([np.cos(d.winkel0_rad), np.sin(d.winkel0_rad)], richtung[:2])
        assert not any("Drehsymmetrie" in w for w in aufbau.warnungen)

    def test_quer_zur_druckrichtung_wird_gemeldet(self, ordner):  # noqa: F811
        quer = {**ANGABE, "achse_richtung": [0, 1, 0]}
        with pytest.raises(ValueError, match="Druckrichtung"):
            self._aufbau(ordner, quer)

    def test_fehlende_gegenstuecke_stehen_in_den_warnungen(self, ordner):  # noqa: F811
        aufbau = self._aufbau(ordner, {**ANGABE, "anzahl": 4})  # ein langer Balken, vierfach
        assert any("Drehsymmetrie" in w and "Gegenstück" in w for w in aufbau.warnungen)

    def test_achse_neben_dem_bauteil(self, ordner):  # noqa: F811
        weg = {**ANGABE, "achse_punkt_mm": [500, 500, 0]}
        with pytest.raises(ValueError, match="Drehsymmetrie"):
            self._aufbau(ordner, weg)
