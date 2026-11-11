"""Symmetrie: der Entwurf ist spiegelsymmetrisch zu einer Ebene.

Die Ebene steht in CAD-Koordinaten als Punkt und Normale (`symmetrie:` in der Konfiguration). Im
Druckkoordinatensystem muss sie eine Achse als Normale haben (nur Achsvertauschung, keine schräge
Lage). Der Entwurf wird **symmetrisiert**, nicht das Rechenmodell halbiert: `y = (x + P x) / 2` mit
der Spiegelzuordnung `P` der Entwurfsvariablen. Das ist linear, hält das Volumen und hat die
Ableitung `(g + P g) / 2`. Last und Lager müssen nicht symmetrisch sein; die Symmetrie ist eine
Vorgabe an die Form.

Die Ebene wird auf die nächste Gitterebene gelegt (Vielfache der halben Voxelkante); wie weit sie
dazu verschoben wurde, steht in den Warnungen. Elemente ohne aktiven Spiegelpartner (Rand des
Gitters, feste oder leere Zone gegenüber) bleiben frei; ihre Zahl steht ebenfalls in den Warnungen.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from strukturoptimierer.core import Gitter, Zonen
from strukturoptimierer.design.symmetrie import (
    Symmetriestufe,
    gitterebene,
    spiegelpartner,
)

# --------------------------------------------------------------------------- #
# Gitterebene und Partner
# --------------------------------------------------------------------------- #


class TestGitterebene:
    @pytest.mark.parametrize(
        "lage, erwartet",
        [(3.0, 3.0), (3.1, 3.0), (3.4, 3.5), (3.5, 3.5), (3.74, 3.5), (3.76, 4.0), (0.0, 0.0)],
    )
    def test_die_naechste_halbe_voxelkante(self, lage, erwartet):
        assert gitterebene(lage, ursprung_mm=0.0, h_mm=1.0) == pytest.approx(erwartet)

    def test_mit_ursprung_und_voxelkante(self):
        # Ursprung 10, h = 2: gültige Lagen 10, 11, 12, ...
        assert gitterebene(12.4, ursprung_mm=10.0, h_mm=2.0) == pytest.approx(12.0)
        assert gitterebene(12.6, ursprung_mm=10.0, h_mm=2.0) == pytest.approx(13.0)


def _zonen(n, fest=(), leer=()):
    f = np.zeros(n, bool)
    f[list(fest)] = True
    le = np.zeros(n, bool)
    le[list(leer)] = True
    return Zonen(aktiv=~f & ~le, fest=f, leer=le)


class TestPartner:
    def test_mittelebene_in_x(self):
        g = Gitter(6, 4, 3, h_mm=1.0)
        z = _zonen(g.nel)
        partner, ohne = spiegelpartner(g, z, achse=0, lage_mm=3.0)
        i, j, k = g.elementindizes()
        assert ohne == 0
        assert np.array_equal(partner, g.elementnummer(5 - i, j, k))

    def test_ebene_auf_einer_voxelmitte(self):
        """Lage 2,5 liegt in der Mitte von Element 2: Element 2 ist sein eigener Partner."""
        g = Gitter(6, 1, 1, h_mm=1.0)
        partner, ohne = spiegelpartner(g, _zonen(g.nel), achse=0, lage_mm=2.5)
        # i -> 4 - i; Elemente 5 hat keinen Partner (-1)
        assert partner.tolist() == [4, 3, 2, 1, 0, 5]
        assert ohne == 1

    def test_ebene_nicht_in_der_mitte_laesst_rand_frei(self):
        g = Gitter(6, 1, 1, h_mm=1.0)
        partner, ohne = spiegelpartner(g, _zonen(g.nel), achse=0, lage_mm=2.0)
        assert partner.tolist() == [3, 2, 1, 0, 4, 5]
        assert ohne == 2

    def test_fest_und_leer_gegenueber_bleibt_frei(self):
        g = Gitter(6, 1, 1, h_mm=1.0)
        z = _zonen(g.nel, fest=[0], leer=[4])
        partner, ohne = spiegelpartner(g, z, achse=0, lage_mm=3.0)
        # Element 0 ist fest: kein Partner für 5; Element 4 leer: kein Partner für 1
        assert partner[5] == 5 and partner[1] == 1
        assert partner[2] == 3 and partner[3] == 2
        assert ohne == 2  # Element 1 (Partner 4 leer) und 5 (Partner 0 fest)

    def test_achse_y_und_z(self):
        g = Gitter(3, 4, 5, h_mm=1.0)
        i, j, k = g.elementindizes()
        p_y, _ = spiegelpartner(g, _zonen(g.nel), achse=1, lage_mm=2.0)
        p_z, _ = spiegelpartner(g, _zonen(g.nel), achse=2, lage_mm=2.5)
        assert np.array_equal(p_y, g.elementnummer(i, 3 - j, k))
        assert np.array_equal(p_z, g.elementnummer(i, j, 4 - k))

    def test_der_partner_ist_eine_involution(self):
        g = Gitter(7, 5, 3, h_mm=0.5)
        rng = np.random.default_rng(0)
        z = _zonen(g.nel, fest=rng.choice(g.nel, 10, replace=False))
        partner, _ = spiegelpartner(g, z, achse=0, lage_mm=1.75)
        assert np.array_equal(partner[partner], np.arange(g.nel))

    def test_eine_ebene_ausserhalb_des_gitters_wird_gemeldet(self):
        g = Gitter(6, 4, 3, h_mm=1.0)
        with pytest.raises(ValueError, match="schneidet"):
            spiegelpartner(g, _zonen(g.nel), achse=0, lage_mm=50.0)

    def test_unbekannte_achse(self):
        g = Gitter(2, 2, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="Achse"):
            spiegelpartner(g, _zonen(g.nel), achse=3, lage_mm=1.0)


# --------------------------------------------------------------------------- #
# Die Stufe
# --------------------------------------------------------------------------- #


def _stufe(nx=6, ny=4, nz=3, achse=0, lage=None, fest=(), leer=(), h=1.0):
    g = Gitter(nx, ny, nz, h_mm=h)
    z = _zonen(g.nel, fest, leer)
    lage = 0.5 * g.nelx * h if lage is None else lage
    return Symmetriestufe(g, z, achse=achse, lage_mm=lage), g, z


class TestStufe:
    def test_das_ergebnis_ist_symmetrisch(self):
        stufe, g, z = _stufe()
        x = np.random.default_rng(1).uniform(0, 1, z.n_aktiv)
        y = stufe.forward(x)
        voll = z.volle_dichte(y)
        i, j, k = g.elementindizes()
        assert np.allclose(voll, voll[g.elementnummer(g.nelx - 1 - i, j, k)])

    def test_das_volumen_bleibt(self):
        stufe, _, z = _stufe(lage=2.0)
        x = np.random.default_rng(2).uniform(0, 1, z.n_aktiv)
        assert stufe.forward(x).sum() == pytest.approx(x.sum())

    def test_idempotent(self):
        stufe, _, z = _stufe(lage=2.0, fest=[3, 17])
        x = np.random.default_rng(3).uniform(0, 1, z.n_aktiv)
        y = stufe.forward(x)
        assert np.allclose(stufe.forward(y), y)

    def test_elemente_ohne_partner_bleiben_unveraendert(self):
        stufe, g, z = _stufe(nx=6, ny=1, nz=1, lage=2.0)
        x = np.arange(6.0) / 10
        y = stufe.forward(x)
        assert y[4] == x[4] and y[5] == x[5]
        assert y[0] == pytest.approx(0.5 * (x[0] + x[3]))

    def test_backward_ist_die_transponierte(self):
        stufe, _, z = _stufe(lage=2.0, fest=[3, 17])
        rng = np.random.default_rng(4)
        x, g = rng.uniform(size=z.n_aktiv), rng.normal(size=z.n_aktiv)
        h = rng.normal(size=z.n_aktiv)
        assert g @ stufe.forward(h) == pytest.approx(stufe.backward(x, g) @ h)

    def test_gradient_gegen_finite_differenzen(self):
        stufe, _, z = _stufe(lage=2.0)
        rng = np.random.default_rng(5)
        x = rng.uniform(size=z.n_aktiv)
        w = rng.normal(size=z.n_aktiv)

        def f(v):
            return float(w @ (stufe.forward(v) ** 2))

        g = stufe.backward(x, 2.0 * w * stufe.forward(x))
        for e in rng.choice(z.n_aktiv, 6, replace=False):
            h = 1e-6
            xp, xm = x.copy(), x.copy()
            xp[e] += h
            xm[e] -= h
            assert g[e] == pytest.approx((f(xp) - f(xm)) / (2 * h), rel=1e-6, abs=1e-9)

    def test_zwei_ebenen_ergeben_vierfache_symmetrie(self):
        g = Gitter(6, 4, 3, h_mm=1.0)
        z = _zonen(g.nel)
        a = Symmetriestufe(g, z, achse=0, lage_mm=3.0)
        b = Symmetriestufe(g, z, achse=1, lage_mm=2.0)
        x = np.random.default_rng(6).uniform(size=z.n_aktiv)
        y = b.forward(a.forward(x))
        voll = z.volle_dichte(y)
        i, j, k = g.elementindizes()
        assert np.allclose(voll, voll[g.elementnummer(5 - i, j, k)])
        assert np.allclose(voll, voll[g.elementnummer(i, 3 - j, k)])
        # und die Reihenfolge ist egal
        assert np.allclose(y, a.forward(b.forward(x)))

    def test_falsche_laenge_wird_gemeldet(self):
        stufe, _, z = _stufe()
        with pytest.raises(ValueError, match="Entwurfsvariablen"):
            stufe.forward(np.zeros(z.n_aktiv + 1))
        with pytest.raises(ValueError, match="Entwurfsvariablen"):
            stufe.backward(np.zeros(z.n_aktiv), np.zeros(z.n_aktiv - 1))

    def test_anzahl_ohne_partner(self):
        stufe, _, _ = _stufe(nx=6, ny=1, nz=1, lage=2.0)
        assert stufe.ohne_partner == 2
        assert stufe.mit_partner == 4


# --------------------------------------------------------------------------- #
# Konfiguration und Aufbau
# --------------------------------------------------------------------------- #

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.5
MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""
LINKS = {"ebene": {"punkt_mm": [0, BREITE / 2, HOEHE / 2], "normale": [-1, 0, 0]}}
RECHTS = {"ebene": {"punkt_mm": [LAENGE, BREITE / 2, HOEHE / 2], "normale": [1, 0, 0]}}


def _ebene(punkt, normale):
    return {"punkt_mm": list(punkt), "normale": list(normale)}


def _text(symmetrie, bett=(0, 0, 1), kraft=(0, -10, 0), haken=None) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "lage", "ebene": {"punkt_mm": [0, 0, 0], "normale": list(bett)}}
            ],
            "richtung_wahl": "lage",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [{"name": "wand", "auswahl": LINKS}],
        "kraefte": [{"name": "last", "lastfall": 1, "auswahl": RECHTS, "kraft_N": list(kraft)}],
    }
    if symmetrie is not None:
        daten["symmetrie"] = symmetrie
    if haken is not None:
        daten["druck"].update(bruecke_aktiv=haken, support_aktiv=haken)
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("symm")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _lies(ordner, symmetrie, **kw):
    from strukturoptimierer.config.lesen import lies_konfiguration

    (ordner / "lauf.yaml").write_text(_text(symmetrie, **kw), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


MITTE_Y = [{"name": "mitte", "ebene": _ebene((0, BREITE / 2, 0), (0, 1, 0))}]


class TestKonfiguration:
    def test_ohne_angabe_keine_symmetrie(self, ordner):
        assert _lies(ordner, None).symmetrie == ()

    def test_eine_ebene_wird_gelesen_und_normiert(self, ordner):
        k = _lies(ordner, [{"name": "m", "ebene": _ebene((0, 10, 0), (0, 2, 0))}])
        assert len(k.symmetrie) == 1
        s = k.symmetrie[0]
        assert s.name == "m"
        assert np.allclose(s.punkt_mm, [0, 10, 0]) and np.allclose(s.normale, [0, 1, 0])

    @pytest.mark.parametrize(
        "eintrag, muster",
        [
            ({"name": "m"}, "ebene"),
            ({"name": "m", "ebene": _ebene((0, 0, 0), (0, 0, 0))}, "Normale|Länge|null"),
            ({"name": "m", "ebene": {"punkt_mm": [0, 0, 0]}}, "normale"),
            ({"name": "m", "ebene": _ebene((0, 0, 0), (0, 1, 0)), "x": 1}, "x"),
        ],
    )
    def test_fehlerhafte_angaben(self, ordner, eintrag, muster):
        with pytest.raises(ValueError, match=muster):
            _lies(ordner, [eintrag])

    def test_doppelte_namen(self, ordner):
        e = {"name": "m", "ebene": _ebene((0, 10, 0), (0, 1, 0))}
        with pytest.raises(ValueError, match="Doppelte Namen"):
            _lies(ordner, [e, {**e, "ebene": _ebene((10, 0, 0), (1, 0, 0))}])

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, MITTE_Y)
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        (tmp_path / "materials").mkdir()
        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "balken.stl").write_bytes((ordner / "balken.stl").read_bytes())
        k2 = lies_konfiguration(ziel)
        assert np.allclose(k2.symmetrie[0].punkt_mm, [0, BREITE / 2, 0])

    def test_ohne_symmetrie_steht_nichts_in_der_datei(self, ordner, tmp_path):
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", _lies(ordner, None))
        assert "symmetrie" not in yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))


class TestAufbau:
    def _aufbau(self, ordner, symmetrie, **kw):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

        return baue_aufgabe(_lies(ordner, symmetrie, **kw))

    def test_die_ebene_steht_im_druckkoordinatensystem(self, ordner):
        aufbau = self._aufbau(ordner, MITTE_Y)
        (s,) = aufbau.aufgabe.symmetrie
        assert s.achse == 1
        g = aufbau.aufgabe.gitter
        assert s.lage_mm == pytest.approx(0.5 * BREITE, abs=0.25 * g.h_mm + 1e-9)

    def test_die_achse_dreht_mit_dem_bauteil(self, ordner):
        """Liegt das Bauteil auf der Seite (Bett +y), wird CAD-y zur Druckachse z."""
        aufbau = self._aufbau(ordner, MITTE_Y, bett=(0, 1, 0), kraft=(0, 0, -10), haken=False)
        assert aufbau.aufgabe.symmetrie[0].achse == 2

    def test_eine_schraege_ebene_wird_gemeldet(self, ordner):
        schief = [{"name": "m", "ebene": _ebene((0, BREITE / 2, 0), (0, 1, 1))}]
        with pytest.raises(ValueError, match="achsparallel|schräg"):
            self._aufbau(ordner, schief)

    def test_zwei_ebenen_derselben_achse_werden_gemeldet(self, ordner):
        zwei = [
            {"name": "a", "ebene": _ebene((0, 5, 0), (0, 1, 0))},
            {"name": "b", "ebene": _ebene((0, 15, 0), (0, 1, 0))},
        ]
        with pytest.raises(ValueError, match="Achse"):
            self._aufbau(ordner, zwei)

    def test_eine_ebene_ausserhalb_des_bauteils_wird_gemeldet(self, ordner):
        weg = [{"name": "m", "ebene": _ebene((0, 500, 0), (0, 1, 0))}]
        with pytest.raises(ValueError, match="schneidet"):
            self._aufbau(ordner, weg)

    def test_die_verschiebung_auf_die_gitterebene_steht_in_den_warnungen(self, ordner):
        aufbau = self._aufbau(ordner, [{"name": "m", "ebene": _ebene((0, 10.4, 0), (0, 1, 0))}])
        s = aufbau.aufgabe.symmetrie[0]
        g = aufbau.aufgabe.gitter
        rel = (s.lage_mm - g.ursprung_mm[1]) / g.h_mm * 2
        assert rel == pytest.approx(round(rel))
        # 10.4 ist selten genau eine Gitterebene; wenn verschoben wurde, steht es da
        verschoben = abs(s.lage_mm - (g.ursprung_mm[1] + 10.4)) > 1e-6
        assert verschoben == any("Symmetrie" in w and "verschoben" in w for w in aufbau.warnungen)

    def test_elemente_ohne_partner_stehen_in_den_warnungen(self, ordner):
        aufbau = self._aufbau(ordner, [{"name": "m", "ebene": _ebene((0, 5.0, 0), (0, 1, 0))}])
        assert any("Symmetrie" in w and "partner" in w for w in aufbau.warnungen)

    def test_ohne_symmetrie_keine_warnung_und_leere_liste(self, ordner):
        aufbau = self._aufbau(ordner, None)
        assert aufbau.aufgabe.symmetrie == ()
        assert not any("Symmetrie" in w for w in aufbau.warnungen)


# --------------------------------------------------------------------------- #
# Kette und Lauf
# --------------------------------------------------------------------------- #


def _kragarm(**felder):
    from test_kette_mit_filter import aufgabe as kragarm

    a = kragarm(nelx=12, nely=8, nelz=5)
    return replace(a, **felder)


class TestInDerKette:
    def test_die_symmetriestufe_steht_vorn(self):
        from strukturoptimierer.core.problem import Symmetrieebene
        from strukturoptimierer.optimize.lauf import baue_entwurfskette

        a = _kragarm(symmetrie=(Symmetrieebene(name="m", achse=1, lage_mm=4.0),))
        kette = baue_entwurfskette(a)
        assert isinstance(kette.stufen[0], Symmetriestufe)
        assert len(kette.stufen) == len(baue_entwurfskette(replace(a, symmetrie=())).stufen) + 1

    def test_ohne_symmetrie_aendert_sich_die_kette_nicht(self):
        from strukturoptimierer.optimize.lauf import baue_entwurfskette

        assert not any(isinstance(s, Symmetriestufe) for s in baue_entwurfskette(_kragarm()).stufen)

    def test_das_volumen_bleibt_die_vorletzte_stufe(self):
        from strukturoptimierer.core.problem import Symmetrieebene
        from strukturoptimierer.optimize.funktionale import stufe_volumen
        from strukturoptimierer.optimize.lauf import baue_entwurfskette

        a = _kragarm(symmetrie=(Symmetrieebene(name="m", achse=1, lage_mm=4.0),))
        kette = baue_entwurfskette(a)
        assert stufe_volumen(kette) == len(kette.stufen) - 2

    def test_zwei_ebenen_zwei_stufen(self):
        from strukturoptimierer.core.problem import Symmetrieebene
        from strukturoptimierer.optimize.lauf import baue_entwurfskette

        a = _kragarm(
            symmetrie=(
                Symmetrieebene(name="a", achse=0, lage_mm=6.0),
                Symmetrieebene(name="b", achse=1, lage_mm=4.0),
            )
        )
        kette = baue_entwurfskette(a)
        assert sum(isinstance(s, Symmetriestufe) for s in kette.stufen) == 2


class TestAufgabe:
    def test_zwei_ebenen_derselben_achse_werden_abgewiesen(self):
        from strukturoptimierer.core.problem import Symmetrieebene

        with pytest.raises(ValueError, match="Achse"):
            _kragarm(
                symmetrie=(
                    Symmetrieebene(name="a", achse=1, lage_mm=3.0),
                    Symmetrieebene(name="b", achse=1, lage_mm=5.0),
                )
            )

    @pytest.mark.parametrize("achse, lage", [(3, 1.0), (-1, 1.0), (0, float("nan"))])
    def test_unbrauchbare_ebenen_werden_abgewiesen(self, achse, lage):
        from strukturoptimierer.core.problem import Symmetrieebene

        with pytest.raises(ValueError, match="Symmetrie"):
            _kragarm(symmetrie=(Symmetrieebene(name="a", achse=achse, lage_mm=lage),))


class TestImLauf:
    def test_der_lauf_liefert_ein_symmetrisches_bauteil_auch_bei_unsymmetrischer_last(self):
        from strukturoptimierer.core.problem import Symmetrieebene
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus

        a = _kragarm()  # Last unten rechts, also nicht symmetrisch in y
        a = replace(a, symmetrie=(Symmetrieebene(name="m", achse=1, lage_mm=4.0),))
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=12, strafexponent_alle=4, beta_alle=4),
            verfahren="direkt",
        )
        g = a.gitter
        i, j, k = g.elementindizes()
        dichte = lauf.ergebnis.dichte
        assert np.allclose(dichte, dichte[g.elementnummer(i, g.nely - 1 - j, k)], atol=1e-6)
        assert lauf.ergebnis.volumenanteil == pytest.approx(a.ziel.verbleibender_anteil, abs=2e-2)


class TestSenkrechtZurDruckrichtung:
    """Spiegelbildlich nach oben und unten widerspricht dem Überhangfilter."""

    def _konfig(self, ordner, haken):
        daten = yaml.safe_load(_text([{"name": "m", "ebene": _ebene((0, 0, 5), (0, 0, 1))}]))
        if haken is not None:
            daten["druck"].update(bruecke_aktiv=haken, support_aktiv=haken)
        (ordner / "z.yaml").write_text(yaml.safe_dump(daten), encoding="utf-8")
        from strukturoptimierer.config.lesen import lies_konfiguration

        return lies_konfiguration(ordner / "z.yaml")

    def test_mit_ueberhangfilter_wird_es_abgewiesen(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

        with pytest.raises(ValueError, match="Druckrichtung"):
            baue_aufgabe(self._konfig(ordner, None))  # ohne Haken: Filter an

    def test_ohne_ueberhangfilter_ist_es_erlaubt(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

        aufgabe = baue_aufgabe(self._konfig(ordner, False)).aufgabe
        assert aufgabe.symmetrie[0].achse == 2

    def test_lastschutz_ist_symmetrisch(self):
        from strukturoptimierer.core.problem import Symmetrieebene
        from strukturoptimierer.optimize.lauf import lastschutz_der_aufgabe

        a = _kragarm(symmetrie=(Symmetrieebene(name="m", achse=1, lage_mm=4.0),))
        schutz = np.zeros(a.gitter.nel, bool)
        schutz[lastschutz_der_aufgabe(a)] = True
        g = a.gitter
        i, j, k = g.elementindizes()
        assert np.array_equal(schutz, schutz[g.elementnummer(i, g.nely - 1 - j, k)])
        ohne = lastschutz_der_aufgabe(replace(a, symmetrie=()))
        assert ohne.size < np.flatnonzero(schutz).size
