"""Fliehkraft: ein Körper dreht sich mit Drehzahl n um eine Achse (Punkt und Richtung).

Die Volumenlast ist `f = rho omega^2 r_senkrecht` in N/mm^3, mit `omega = 2 pi n / 60` in 1/s, der
Dichte in t/mm^3 und dem senkrechten Abstand `r` von der Achse in mm (t mm / s^2 = N, also keine
Umrechnung). Sie zeigt von der Achse weg.

Im Voxelmodell hängt sie wie die Schwerkraft von der Entwurfsdichte ab (`f = einleitung + V rho`,
seit 13.11.2026), verteilt konsistent auf die Knoten: Für ein lineares Feld ist das Integral
`int N_i f dV` damit exakt. Am Netz ist es das tatsächliche
Volumenintegral über die Tetraeder.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml
from hilfen import volle_volumenlast

from strukturoptimierer.core import Gitter
from strukturoptimierer.fem.lasten import fliehkraft_elementlasten

RHO = 1.24e-9


def _omega(n_u_min: float) -> float:
    return 2.0 * np.pi * n_u_min / 60.0


def _senkrecht(x, punkt, richtung):
    d = np.asarray(richtung, float) / np.linalg.norm(richtung)
    v = np.asarray(x, float) - np.asarray(punkt, float)
    return v - (v @ d) * d


def _last(gitter: Gitter, materiell, punkt, richtung, n_u_min, dichte=RHO):
    je_element = fliehkraft_elementlasten(
        gitter.knotenkoordinaten(),
        gitter.elementknoten(),
        materiell,
        gitter.elementvolumen_mm3,
        dichte,
        punkt,
        richtung,
        n_u_min,
    )
    return volle_volumenlast(gitter.elementknoten(), gitter.ndof, je_element)


# --------------------------------------------------------------------------- #
# Die Last auf dem Voxelgitter
# --------------------------------------------------------------------------- #


class TestKnotenkraefte:
    def test_die_resultierende_ist_rho_omega2_v_r_im_schwerpunkt(self):
        g = Gitter(5, 3, 2, h_mm=2.0)
        alle = np.ones(g.nel, bool)
        punkt, richtung, n = (-40.0, 7.0, 3.0), (0.0, 0.0, 1.0), 3000.0
        f = _last(g, alle, punkt, richtung, n)
        schwerpunkt = 0.5 * np.array([g.nelx, g.nely, g.nelz]) * g.h_mm
        erwartet = (
            RHO
            * _omega(n) ** 2
            * g.nel
            * g.elementvolumen_mm3
            * _senkrecht(schwerpunkt, punkt, richtung)
        )
        gesamt = np.array([f[0::3].sum(), f[1::3].sum(), f[2::3].sum()])
        assert gesamt == pytest.approx(erwartet, rel=1e-12)

    def test_die_einheit_stimmt_an_einem_zahlenbeispiel(self):
        """Ein Würfel von 10 mm Kante (1000 mm^3), Schwerpunkt 50 mm von der Achse, 3000 U/min."""
        g = Gitter(1, 1, 1, h_mm=10.0)
        f = _last(g, np.ones(1, bool), (-45.0, 5.0, 5.0), (0, 0, 1), 3000.0)
        # Schwerpunkt (5, 5, 5), senkrechter Abstand zur Achse durch (-45, 5, 5): 50 mm in x
        erwartet = RHO * 1000.0 * (2 * np.pi * 3000 / 60) ** 2 * 50.0
        assert f[0::3].sum() == pytest.approx(erwartet, rel=1e-12)
        assert erwartet == pytest.approx(6.12, rel=0.01)  # N: 1,24e-6 t * 98 696 /s^2 * 50 mm
        assert abs(f[1::3].sum()) < 1e-15 * erwartet

    def test_sie_zeigt_von_der_achse_weg(self):
        g = Gitter(4, 4, 2, h_mm=1.0)
        f = _last(g, np.ones(g.nel, bool), (2.0, 2.0, 0.0), (0, 0, 1), 1000.0)
        k = g.knotenkoordinaten()
        radial = k[:, :2] - np.array([2.0, 2.0])
        kraft = np.column_stack([f[0::3], f[1::3]])
        aussen = np.linalg.norm(radial, axis=1) > 1.0
        assert np.all(np.sum(kraft[aussen] * radial[aussen], axis=1) > 0.0)
        assert np.allclose(f[2::3], 0.0)  # keine Kraft entlang der Achse

    def test_achse_durch_den_schwerpunkt_gibt_keine_resultierende_aber_knotenlasten(self):
        g = Gitter(4, 4, 2, h_mm=1.0)
        f = _last(g, np.ones(g.nel, bool), (2.0, 2.0, 1.0), (0, 0, 1), 1000.0)
        assert abs(f[0::3].sum()) < 1e-18 and abs(f[1::3].sum()) < 1e-18
        assert np.abs(f).max() > 0.0

    def test_sie_waechst_mit_dem_quadrat_der_drehzahl(self):
        g = Gitter(3, 3, 3, h_mm=1.0)
        alle = np.ones(g.nel, bool)
        f1 = _last(g, alle, (-5.0, 0.0, 0.0), (0, 0, 1), 1000.0)
        f2 = _last(g, alle, (-5.0, 0.0, 0.0), (0, 0, 1), 2000.0)
        assert np.allclose(f2, 4.0 * f1)

    def test_sie_waechst_mit_der_dichte(self):
        g = Gitter(3, 3, 3, h_mm=1.0)
        alle = np.ones(g.nel, bool)
        assert np.allclose(
            _last(g, alle, (-5, 0, 0), (0, 0, 1), 900.0, dichte=2 * RHO),
            2 * _last(g, alle, (-5, 0, 0), (0, 0, 1), 900.0),
        )

    def test_die_achsrichtung_muss_nicht_normiert_sein(self):
        g = Gitter(3, 3, 3, h_mm=1.0)
        alle = np.ones(g.nel, bool)
        assert np.allclose(
            _last(g, alle, (-5, 0, 0), (0, 0, 7.0), 900.0),
            _last(g, alle, (-5, 0, 0), (0, 0, 1.0), 900.0),
        )

    def test_nur_materielle_elemente_tragen(self):
        g = Gitter(3, 1, 1, h_mm=1.0)
        f = _last(g, np.array([True, False, False]), (-5, 0, 0), (0, 0, 1), 900.0)
        k = g.knotenkoordinaten()
        assert np.all(f.reshape(-1, 3)[k[:, 0] > 1.0] == 0.0)
        assert np.any(f != 0.0)

    def test_konsistente_verteilung_ist_exakt_fuer_das_lineare_feld(self):
        """Gegenprobe: `int N_i f dV` mit 2x2x2-Gauss, unabhängig gerechnet."""
        g = Gitter(1, 1, 1, h_mm=3.0)
        punkt, richtung, n = (4.0, -2.0, 1.0), (1.0, 2.0, 2.0), 1500.0
        f = _last(g, np.ones(1, bool), punkt, richtung, n).reshape(-1, 3)
        gp = np.array([-1.0, 1.0]) / np.sqrt(3.0)
        erwartet = np.zeros((8, 3))
        for xi in gp:
            for eta in gp:
                for zeta in gp:
                    form = np.array(
                        [
                            0.125
                            * (1 + (2 * (a % 2) - 1) * xi)
                            * (1 + (2 * ((a // 2) % 2) - 1) * eta)
                            * (1 + (2 * (a // 4) - 1) * zeta)
                            for a in range(8)
                        ]
                    )
                    x = 1.5 * (np.array([xi, eta, zeta]) + 1.0)
                    kraft = RHO * _omega(n) ** 2 * _senkrecht(x, punkt, richtung)
                    erwartet += np.outer(form, kraft) * (1.5**3)
        assert f == pytest.approx(erwartet, rel=1e-12, abs=1e-18)

    @pytest.mark.parametrize("n", [0.0, -100.0, float("nan"), float("inf")])
    def test_unbrauchbare_drehzahl(self, n):
        g = Gitter(2, 2, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="Drehzahl"):
            _last(g, np.ones(g.nel, bool), (0, 0, 0), (0, 0, 1), n)

    def test_achse_ohne_richtung(self):
        g = Gitter(2, 2, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="Achse"):
            _last(g, np.ones(g.nel, bool), (0, 0, 0), (0, 0, 0), 100.0)

    def test_negative_dichte(self):
        g = Gitter(2, 2, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="Dichte"):
            _last(g, np.ones(g.nel, bool), (0, 0, 0), (0, 0, 1), 100.0, dichte=-1.0)


# --------------------------------------------------------------------------- #
# Am Netz
# --------------------------------------------------------------------------- #


class TestAmNetz:
    def _basis(self):
        from strukturoptimierer.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tets = quadernetz((12.0, 6.0, 4.0), (6, 3, 2))
        return baue_basis(knoten, tets, ordnung=2)

    def test_die_resultierende_ist_rho_omega2_v_r_im_schwerpunkt(self):
        from strukturoptimierer.validation.tetraeder_fe import fliehkraft_last

        basis = self._basis()
        punkt, richtung, n = (-20.0, 1.0, 0.0), (0.0, 1.0, 1.0), 2500.0
        f = fliehkraft_last(basis, RHO, punkt, richtung, n)
        erwartet = RHO * _omega(n) ** 2 * (12 * 6 * 4) * _senkrecht([6, 3, 2], punkt, richtung)
        gesamt = np.array([f[0::3].sum(), f[1::3].sum(), f[2::3].sum()])
        assert gesamt == pytest.approx(erwartet, rel=1e-10)

    def test_voxel_und_netz_stimmen_im_ganzen_ueberein(self):
        """Dasselbe Quader: gleiche Resultierende und gleiches Moment um den Ursprung."""
        from strukturoptimierer.validation.tetraeder_fe import doflagen, fliehkraft_last

        basis = self._basis()
        g = Gitter(6, 3, 2, h_mm=2.0)
        punkt, richtung, n = (-20.0, 1.0, 0.0), (0.0, 1.0, 1.0), 2500.0
        fn = fliehkraft_last(basis, RHO, punkt, richtung, n)
        fv = _last(g, np.ones(g.nel, bool), punkt, richtung, n)
        assert fn[0::3].sum() == pytest.approx(fv[0::3].sum(), rel=1e-10)
        assert fn[1::3].sum() == pytest.approx(fv[1::3].sum(), rel=1e-10)
        assert fn[2::3].sum() == pytest.approx(fv[2::3].sum(), rel=1e-10)
        ort_n = doflagen(basis)
        ort_v = np.repeat(g.knotenkoordinaten(), 3, axis=0)
        mn = np.cross(ort_n[0::3], fn.reshape(-1, 3)).sum(axis=0)
        mv = np.cross(ort_v[0::3], fv.reshape(-1, 3)).sum(axis=0)
        assert mn == pytest.approx(mv, rel=1e-9)

    @pytest.mark.parametrize("n", [0.0, -5.0, float("nan")])
    def test_unbrauchbare_drehzahl(self, n):
        from strukturoptimierer.validation.tetraeder_fe import fliehkraft_last

        with pytest.raises(ValueError, match="Drehzahl"):
            fliehkraft_last(self._basis(), RHO, (0, 0, 0), (0, 0, 1), n)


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
ACHSE = {
    "lastfall": 1,
    "achse_punkt_mm": [-30.0, 10.0, 5.0],
    "achse_richtung": [0, 0, 1],
    "drehzahl_U_min": 3000,
}


def _text(fliehkraft, bett=(0, 0, 1), kraft=(0, -10, 0)) -> str:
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
    if fliehkraft is not None:
        daten["fliehkraft"] = fliehkraft
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("flieh")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _lies(ordner, fliehkraft, **kw):
    from strukturoptimierer.config.lesen import lies_konfiguration

    (ordner / "lauf.yaml").write_text(_text(fliehkraft, **kw), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


class TestKonfiguration:
    def test_ohne_angabe_keine_fliehkraft(self, ordner):
        assert _lies(ordner, None).fliehkraft is None

    def test_sie_wird_gelesen_und_die_richtung_normiert(self, ordner):
        k = _lies(ordner, {**ACHSE, "achse_richtung": [0, 0, 4]})
        f = k.fliehkraft
        assert f.lastfall == 1 and f.drehzahl_U_min == 3000.0
        assert np.allclose(f.achse_punkt_mm, [-30, 10, 5]) and np.allclose(
            f.achse_richtung, [0, 0, 1]
        )

    @pytest.mark.parametrize(
        "aenderung, muster",
        [
            ({"lastfall": 0}, "lastfall"),
            ({"lastfall": 2}, "keine Kraft"),
            ({"achse_richtung": [0, 0, 0]}, "darf nicht null"),
            ({"achse_richtung": [0, 1]}, "drei"),
            ({"drehzahl_U_min": 0}, "positiv"),
            ({"drehzahl_U_min": -5}, "positiv"),
            ({"drehzahl_U_min": "schnell"}, "Zahl"),
            ({"dichte": 1}, "dichte"),
        ],
    )
    def test_fehlerhafte_angaben(self, ordner, aenderung, muster):
        with pytest.raises(ValueError, match=muster):
            _lies(ordner, {**ACHSE, **aenderung})

    @pytest.mark.parametrize(
        "fehlt", ["lastfall", "achse_punkt_mm", "achse_richtung", "drehzahl_U_min"]
    )
    def test_jedes_feld_ist_pflicht(self, ordner, fehlt):
        roh = {k: v for k, v in ACHSE.items() if k != fehlt}
        with pytest.raises(ValueError, match=fehlt):
            _lies(ordner, roh)

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, ACHSE)
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        (tmp_path / "materials").mkdir()
        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "balken.stl").write_bytes((ordner / "balken.stl").read_bytes())
        k2 = lies_konfiguration(ziel)
        assert k2.fliehkraft.drehzahl_U_min == 3000.0
        assert np.allclose(k2.fliehkraft.achse_punkt_mm, [-30, 10, 5])

    def test_ohne_fliehkraft_steht_nichts_in_der_datei(self, ordner, tmp_path):
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", _lies(ordner, None))
        assert "fliehkraft" not in yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))


class TestAufbau:
    def _aufbau(self, ordner, fliehkraft, **kw):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

        return baue_aufgabe(_lies(ordner, fliehkraft, **kw))

    def _erwartet(self, aufbau, fliehkraft):
        """Dieselbe Last, direkt aus Achse und Drehzahl im Druckkoordinatensystem gerechnet."""
        a, s = aufbau.aufgabe, aufbau.system
        zonen = a.zonen
        je_element = fliehkraft_elementlasten(
            a.gitter.knotenkoordinaten(),
            a.gitter.elementknoten(),
            zonen.materiell,
            a.gitter.elementvolumen_mm3,
            a.material.dichte_t_mm3,
            s.punkt_hin(fliehkraft["achse_punkt_mm"]),
            s.richtung_hin(fliehkraft["achse_richtung"]),
            fliehkraft["drehzahl_U_min"],
        )
        f = volle_volumenlast(a.gitter.elementknoten(), a.gitter.ndof, je_element)
        f[a.gesperrte_dofs] = 0.0
        return f

    def test_die_last_kommt_zum_lastfall_dazu(self, ordner):
        mit = self._aufbau(ordner, ACHSE)
        ohne = self._aufbau(ordner, None)
        differenz = mit.aufgabe.lastfaelle[0].kraft_N - ohne.aufgabe.lastfaelle[0].kraft_N
        assert np.allclose(differenz, self._erwartet(mit, ACHSE), rtol=1e-10, atol=1e-18)
        assert np.abs(differenz).max() > 0.0

    def test_nichts_greift_an_gesperrten_freiheitsgraden_an(self, ordner):
        mit = self._aufbau(ordner, ACHSE).aufgabe
        ohne = self._aufbau(ordner, None).aufgabe
        gesperrt = mit.gesperrte_dofs
        assert np.array_equal(
            mit.lastfaelle[0].kraft_N[gesperrt], ohne.lastfaelle[0].kraft_N[gesperrt]
        )

    def test_die_achse_wird_mit_dem_bauteil_gedreht(self, ordner):
        """Liegt das Bauteil auf der Seite, muss die Achse mit; die Resultierende dreht dann mit."""
        achse = {**ACHSE, "achse_punkt_mm": [-30.0, 10.0, 5.0], "achse_richtung": [0, 1, 0]}
        seitlich = self._aufbau(ordner, achse, bett=(0, 1, 0), kraft=(0, 0, -10))
        ohne = self._aufbau(ordner, None, bett=(0, 1, 0), kraft=(0, 0, -10))
        d = seitlich.aufgabe.lastfaelle[0].kraft_N - ohne.aufgabe.lastfaelle[0].kraft_N
        assert np.allclose(d, self._erwartet(seitlich, achse), rtol=1e-10, atol=1e-18)
        # und im CAD-System gelesen: Kraft nur in x, denn die Achse ist CAD-y und der Schwerpunkt
        # liegt bei y = 10 (auf der Achse): die Last zeigt in CAD-x und -z (Schwerpunkt z = 5)
        summe_druck = np.array([d[0::3].sum(), d[1::3].sum(), d[2::3].sum()])
        summe_cad = seitlich.system.richtung_zurueck(summe_druck)
        assert abs(summe_cad[1]) < 1e-9 * np.abs(summe_cad).max()

    def test_die_last_haengt_von_der_dichte_ab_und_es_gibt_keine_naeherungswarnung(self, ordner):
        """Seit 13.11.2026 ist die Fliehkraft dichteabhängig (V rho), nicht mehr fest."""
        aufbau = self._aufbau(ordner, ACHSE)
        lf = aufbau.aufgabe.lastfaelle[0]
        assert lf.volumenlast is not None
        assert not any("Näherung" in t for t in aufbau.warnungen)
        assert np.allclose(lf.kraft_bei(np.ones(aufbau.aufgabe.gitter.nel)), lf.kraft_N)
        assert np.allclose(lf.kraft_bei(np.zeros(aufbau.aufgabe.gitter.nel)), lf.einleitung_N)

    def test_ohne_fliehkraft_keine_warnung(self, ordner):
        assert not any("Fliehkraft" in t for t in self._aufbau(ordner, None).warnungen)

    def test_zusammen_mit_schwerkraft(self, ordner):
        both = self._aufbau(ordner, ACHSE)
        text = yaml.safe_load(_text(ACHSE))
        text["schwerkraft"] = {"lastfall": 1, "richtung": [0, 0, -1]}
        (ordner / "beide.yaml").write_text(yaml.safe_dump(text), encoding="utf-8")
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

        beide = baue_aufgabe(lies_konfiguration(ordner / "beide.yaml")).aufgabe
        nur = both.aufgabe
        assert np.abs(beide.lastfaelle[0].kraft_N - nur.lastfaelle[0].kraft_N).max() > 0.0


class TestAmNetzMitKonfiguration:
    def test_die_last_steht_in_den_randbedingungen(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
        from strukturoptimierer.validation.tetraeder_fe import (
            baue_basis,
            fliehkraft_last,
            quadernetz,
        )

        konfig = _lies(ordner, ACHSE)
        ohne = _lies(ordner, None)
        aufbau = baue_aufgabe(konfig)
        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (12, 4, 2))
        basis = baue_basis(knoten, tets, ordnung=2)
        _, mit = randbedingungen_am_netz(konfig, aufbau.system, basis, 1.5)
        _, nur = randbedingungen_am_netz(ohne, aufbau.system, basis, 1.5)
        erwartet = fliehkraft_last(
            basis,
            konfig.material.dichte_t_mm3,
            aufbau.system.punkt_hin(ACHSE["achse_punkt_mm"]),
            aufbau.system.richtung_hin(ACHSE["achse_richtung"]),
            ACHSE["drehzahl_U_min"],
        )
        assert np.allclose(mit[1] - nur[1], erwartet, rtol=1e-10, atol=1e-18)


# --------------------------------------------------------------------------- #
# Im Lauf
# --------------------------------------------------------------------------- #


class TestImLauf:
    def test_ein_lauf_mit_fliehkraft_rechnet_endlich(self):
        from test_kette_mit_filter import aufgabe as kragarm

        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus

        a = kragarm(nelx=12, nely=8, nelz=5)
        f = _last(a.gitter, a.zonen.materiell, (-30.0, 0.0, 0.0), (0, 0, 1), 20000.0)
        f[a.gesperrte_dofs] = 0.0
        a = replace(a, lastfaelle=(replace(a.lastfaelle[0], kraft_N=a.lastfaelle[0].kraft_N + f),))
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=15, strafexponent_alle=4, beta_alle=4),
            verfahren="direkt",
        )
        assert np.isfinite(lauf.ergebnis.nachgiebigkeit)
