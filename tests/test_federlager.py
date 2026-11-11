"""Federlager: ein Lager, das nachgibt, statt zu sperren.

Eine Feder je Freiheitsgrad (`feder_dofs`, `feder_N_mm`) sitzt als Diagonalterm auf der
Steifigkeitsmatrix: K_gesamt = K(rho) + D. Sie hängt nicht von der Dichte ab; die Ableitung der
Nachgiebigkeit bleibt damit die bekannte (der Federanteil ist konstant).

Die Steifigkeit steht je Auswahl und Richtung als **Gesamtwert** in N/mm; sie wird gleichmäßig auf
die Knoten der Auswahl verteilt (wie eine gleichmäßige Kraft).
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.fem.operator import (
    FEOperator,
    nachgiebigkeit_und_ableitung,
    simp_skalierung,
)
from strukturoptimierer.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
    steifigkeit,
)

PLA = Werkstoffprofil(
    name="PLA Basic",
    steifigkeit=OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0),
    festigkeit=Festigkeiten(Xt_MPa=50, Xc_MPa=55, Zt_MPa=25, Zc_MPa=40, S_MPa=20),
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
    streuung=Streuung(Zt=0.2, S=0.2, G13=0.3),
)
DRUCKER = DruckerVorgaben(
    schichthoehe_mm=0.2,
    ueberhangwinkel_grad=45.0,
    bruecken_laenge_mm=10.0,
    min_durchmesser_xy_mm=3.0,
)
C = steifigkeit(PLA.steifigkeit)


def _flaeche(gitter: Gitter, x: int) -> np.ndarray:
    j, k = np.meshgrid(np.arange(gitter.nely + 1), np.arange(gitter.nelz + 1), indexing="ij")
    return gitter.knotennummer(x, j.ravel(), k.ravel())


def _federn(gitter: Gitter, x: int, k_gesamt: tuple[float, float, float]):
    """Federn auf der Fläche x: der Gesamtwert je Richtung, gleichmäßig auf die Knoten verteilt."""
    knoten = _flaeche(gitter, x)
    dofs, werte = [], []
    for achse, k in enumerate(k_gesamt):
        if k > 0.0:
            dofs.append(3 * knoten + achse)
            werte.append(np.full(knoten.size, k / knoten.size))
    return np.concatenate(dofs), np.concatenate(werte)


def _aufgabe(gitter: Gitter, **ersetzungen) -> Aufgabe:
    n = gitter.nel
    kraft = np.zeros(gitter.ndof)
    kraft[3 * int(gitter.knotennummer(gitter.nelx, 0, 0)) + 1] = -50.0
    werte = {
        "gitter": gitter,
        "material": PLA,
        "zonen": Zonen(aktiv=np.ones(n, bool), fest=np.zeros(n, bool), leer=np.zeros(n, bool)),
        "gesperrte_dofs": 3 * _flaeche(gitter, 0),
        "lastfaelle": (Lastfall(1, kraft),),
        "drucker": DRUCKER,
        "ziel": Zielvorgabe(60.0),
    }
    werte.update(ersetzungen)
    return Aufgabe(**werte)


class TestAufgabe:
    def test_ohne_federn_ist_alles_wie_vorher(self):
        a = _aufgabe(Gitter(4, 3, 2, h_mm=1.0))
        assert a.feder_dofs.size == 0 and a.feder_N_mm.size == 0 and a.federn is None

    def test_federn_werden_uebernommen_und_sortiert(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, k = _federn(g, g.nelx, (0.0, 20.0, 5.0))
        umgekehrt = np.argsort(-dofs)
        a = _aufgabe(g, feder_dofs=dofs[umgekehrt], feder_N_mm=k[umgekehrt])
        assert np.array_equal(a.feder_dofs, np.sort(dofs))
        assert a.federn is not None
        assert a.feder_N_mm.sum() == pytest.approx(25.0)

    def test_nur_federn_ohne_gesperrten_freiheitsgrad_genuegt(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, k = _federn(g, 0, (10.0, 10.0, 10.0))
        kraft = np.zeros(g.ndof)
        kraft[3 * int(g.knotennummer(g.nelx, 0, 0)) + 1] = -1.0
        a = _aufgabe(
            g,
            gesperrte_dofs=np.array([], dtype=np.int64),
            feder_dofs=dofs,
            feder_N_mm=k,
            lastfaelle=(Lastfall(1, kraft),),
        )
        assert a.gesperrte_dofs.size == 0

    def test_weder_lager_noch_feder_wird_abgewiesen(self):
        with pytest.raises(ValueError, match="kein Freiheitsgrad gesperrt"):
            _aufgabe(Gitter(4, 3, 2, h_mm=1.0), gesperrte_dofs=np.array([], dtype=np.int64))

    def test_eine_feder_an_einem_gesperrten_freiheitsgrad_wird_abgewiesen(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, k = _federn(g, 0, (10.0, 0.0, 0.0))  # x-Richtung der gesperrten Fläche
        with pytest.raises(ValueError, match="gesperrten"):
            _aufgabe(g, feder_dofs=dofs, feder_N_mm=k)

    @pytest.mark.parametrize("wert", [0.0, -1.0, float("nan"), float("inf")])
    def test_unbrauchbare_steifigkeiten_werden_abgewiesen(self, wert):
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, _ = _federn(g, g.nelx, (0.0, 1.0, 0.0))
        with pytest.raises(ValueError, match="Federsteifigkeit"):
            _aufgabe(g, feder_dofs=dofs, feder_N_mm=np.full(dofs.size, wert))

    def test_doppelte_federn_werden_abgewiesen(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, k = _federn(g, g.nelx, (0.0, 1.0, 0.0))
        with pytest.raises(ValueError, match="doppelt"):
            _aufgabe(g, feder_dofs=np.concatenate([dofs, dofs]), feder_N_mm=np.concatenate([k, k]))

    def test_laenge_und_bereich_werden_geprueft(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="Federsteifigkeit"):
            _aufgabe(g, feder_dofs=np.array([3 * int(_flaeche(g, 4)[0])]), feder_N_mm=np.ones(2))
        with pytest.raises(ValueError, match="außerhalb"):
            _aufgabe(g, feder_dofs=np.array([g.ndof]), feder_N_mm=np.ones(1))

    def test_eine_kraft_an_einer_feder_ist_erlaubt(self):
        """Anders als am Lager wirkt sie: Sie belastet die Feder."""
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, k = _federn(g, g.nelx, (0.0, 20.0, 0.0))
        kraft = np.zeros(g.ndof)
        kraft[dofs[0]] = -1.0
        _aufgabe(g, feder_dofs=dofs, feder_N_mm=k, lastfaelle=(Lastfall(1, kraft),))

    def test_gestuetzte_dofs_sind_lager_und_federn(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        dofs, k = _federn(g, g.nelx, (0.0, 20.0, 0.0))
        a = _aufgabe(g, feder_dofs=dofs, feder_N_mm=k)
        assert set(a.gestuetzte_dofs) == set(a.gesperrte_dofs) | set(a.feder_dofs)


class TestOperator:
    def _operator(self, g, federn):
        return FEOperator(g, C, 3 * _flaeche(g, 0), federn=federn)

    def test_die_matrix_traegt_die_feder_auf_der_diagonale(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        federn = _federn(g, g.nelx, (0.0, 12.0, 6.0))
        mit = self._operator(g, federn)
        ohne = self._operator(g, None)
        s = np.linspace(0.2, 1.0, g.nel)
        unterschied = (mit.zusammenbauen(s) - ohne.zusammenbauen(s)).tocoo()
        erwartet = dict(zip(federn[0].tolist(), federn[1].tolist(), strict=True))
        assert set(unterschied.row.tolist()) <= set(erwartet)
        assert np.all(unterschied.row == unterschied.col)
        for i, wert in zip(unterschied.row, unterschied.data, strict=True):
            assert wert == pytest.approx(erwartet[int(i)])
        assert unterschied.data.sum() == pytest.approx(18.0)

    def test_federkraefte_schliessen_das_gleichgewicht_in_x(self):
        """Last + Federkraft + Lagerreaktion = 0; die Matrix ohne Lager ist reine Steifigkeit."""
        g = Gitter(3, 2, 2, h_mm=1.0)
        op = self._operator(g, _federn(g, g.nelx, (4.0, 0.0, 0.0)))
        s = np.ones(g.nel)
        f = np.zeros(g.ndof)
        knoten = _flaeche(g, g.nelx)
        f[3 * knoten] = 7.0 / knoten.size
        u = op.loese(s, f)
        k0 = op.zusammenbauen_ohne_lager(s)
        assert abs(k0 - self._operator(g, None).zusammenbauen_ohne_lager(s)).max() == 0.0
        reaktion = (k0 @ u)[op.gesperrte_dofs].sum()  # Reaktion des Lagers auf das Bauteil
        summe = f[0::3].sum() + op.federkraefte(u)[0::3].sum() + reaktion
        assert abs(summe) < 1e-9
        assert op.federkraefte(u)[0::3].sum() < 0.0  # die Feder zieht dagegen

    def test_eine_feder_an_gesperrtem_freiheitsgrad_wird_gemeldet(self):
        g = Gitter(3, 2, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="gesperrten"):
            self._operator(g, _federn(g, 0, (1.0, 0.0, 0.0)))

    def test_ohne_lager_aber_mit_feder_genuegt(self):
        g = Gitter(3, 2, 2, h_mm=1.0)
        op = FEOperator(g, C, np.array([], dtype=np.int64), federn=_federn(g, 0, (5.0, 5.0, 5.0)))
        k = op.zusammenbauen(np.ones(g.nel))
        assert k.diagonal().min() > 0.0

    def test_ohne_lager_und_ohne_feder_bleibt_es_abgewiesen(self):
        g = Gitter(3, 2, 2, h_mm=1.0)
        with pytest.raises(ValueError, match="gesperrten Freiheitsgrad"):
            FEOperator(g, C, np.array([], dtype=np.int64))

        # Sehr steifer Block, nur an der Feder gehalten: u = F / k mit dem Gesamtwert.

    def test_die_gesamtsteifigkeit_bestimmt_die_verschiebung(self):
        g = Gitter(4, 3, 3, h_mm=1.0)
        c_steif = C * 1e4
        federn = _federn(g, 0, (10.0, 10.0, 10.0))
        op = FEOperator(g, c_steif, np.array([], dtype=np.int64), federn=federn)
        knoten = _flaeche(g, g.nelx)
        f = np.zeros(g.ndof)
        f[3 * knoten] = 5.0 / knoten.size  # 5 N in x, gleichmäßig
        u = op.loese(np.ones(g.nel), f, verfahren="direkt")
        mittel = u[3 * knoten].mean()
        assert mittel == pytest.approx(0.5, rel=2e-3)

    def test_nachgiebigkeit_ist_kraft_mal_verschiebung_mit_der_feder(self):
        g = Gitter(4, 3, 2, h_mm=1.0)
        op = self._operator(g, _federn(g, g.nelx, (30.0, 30.0, 30.0)))
        f = np.zeros(g.ndof)
        f[3 * int(g.knotennummer(g.nelx, 1, 1)) + 1] = -20.0
        s = np.ones(g.nel)
        u = op.loese(s, f)
        k = op.zusammenbauen(s)
        assert np.linalg.norm(k @ u - f) < 1e-8 * np.linalg.norm(f)


class TestMehrgitter:
    def test_mehrgitter_und_direkt_loesen_dasselbe(self):
        g = Gitter(14, 10, 8, h_mm=1.0)
        federn = _federn(g, g.nelx, (200.0, 200.0, 200.0))
        op = FEOperator(g, C, 3 * _flaeche(g, 0), federn=federn)
        rng = np.random.default_rng(0)
        s = simp_skalierung(np.clip(rng.uniform(0.0, 1.0, g.nel), 0.05, 1.0))
        f = np.zeros(g.ndof)
        f[3 * int(g.knotennummer(g.nelx, 5, 4)) + 1] = -30.0
        k = op.zusammenbauen(s)
        u_direkt = op.faktorisieren(k, "direkt").solve(f)
        u_mg = op.faktorisieren(k, "mehrgitter", skalierung=s).solve(f)
        assert np.linalg.norm(u_mg - u_direkt) < 1e-6 * np.linalg.norm(u_direkt)

    def test_nur_federn_ohne_lager_im_mehrgitter(self):
        g = Gitter(12, 8, 6, h_mm=1.0)
        op = FEOperator(
            g, C, np.array([], dtype=np.int64), federn=_federn(g, 0, (500.0, 500.0, 500.0))
        )
        s = np.ones(g.nel)
        f = np.zeros(g.ndof)
        f[3 * int(g.knotennummer(g.nelx, 4, 3)) + 1] = -10.0
        k = op.zusammenbauen(s)
        u_direkt = op.faktorisieren(k, "direkt").solve(f)
        u_mg = op.faktorisieren(k, "mehrgitter", skalierung=s).solve(f)
        assert np.linalg.norm(u_mg - u_direkt) < 1e-6 * np.linalg.norm(u_direkt)

    def test_die_grobstufen_enthalten_die_feder(self, monkeypatch):
        import strukturoptimierer.fem.mehrgitter as mg
        from strukturoptimierer.fem.mehrgitter import galerkin_grobmatrizen

        monkeypatch.setattr(mg, "GROBSTE_NDOF", 200)

        g = Gitter(8, 6, 4, h_mm=1.0)
        op = FEOperator(g, C, 3 * _flaeche(g, 0), federn=_federn(g, g.nelx, (0.0, 80.0, 0.0)))
        ohne = FEOperator(g, C, 3 * _flaeche(g, 0))
        s = np.ones(g.nel)
        mit_m, _ = galerkin_grobmatrizen(op.mehrgitterstruktur(), op.zusammenbauen(s), s)
        ohne_m, _ = galerkin_grobmatrizen(ohne.mehrgitterstruktur(), ohne.zusammenbauen(s), s)
        # Stufe 1: Die Summe aller Federeinträge bleibt erhalten (P^T D P hat dieselbe Zeilensumme
        # der Interpolation, die Konstanten reproduziert).
        d = (mit_m[1] - ohne_m[1]).sum()
        assert d == pytest.approx(80.0, rel=1e-9)


class TestAbleitung:
    def test_gradient_gegen_finite_differenzen(self):
        g = Gitter(6, 4, 3, h_mm=1.0)
        op = FEOperator(g, C, 3 * _flaeche(g, 0), federn=_federn(g, g.nelx, (0.0, 15.0, 15.0)))
        f = np.zeros(g.ndof)
        f[3 * int(g.knotennummer(g.nelx, 2, 1)) + 1] = -40.0
        rng = np.random.default_rng(1)
        rho = rng.uniform(0.3, 0.9, g.nel)
        c0, dc = nachgiebigkeit_und_ableitung(op, rho, [f], verfahren="direkt")
        for e in rng.choice(g.nel, 6, replace=False):
            h = 1e-4
            rp, rm = rho.copy(), rho.copy()
            rp[e] += h
            rm[e] -= h
            cp, _ = nachgiebigkeit_und_ableitung(op, rp, [f], verfahren="direkt")
            cm, _ = nachgiebigkeit_und_ableitung(op, rm, [f], verfahren="direkt")
            assert dc[e] == pytest.approx(
                (cp - cm) / (2 * h), rel=1e-4, abs=1e-6 * np.abs(dc).max()
            )
        assert c0 > 0.0

    def test_eine_weichere_feder_macht_nachgiebiger(self):
        g = Gitter(6, 4, 3, h_mm=1.0)
        f = np.zeros(g.ndof)
        f[3 * int(g.knotennummer(g.nelx, 2, 1)) + 1] = -40.0
        rho = np.full(g.nel, 0.6)
        ergebnisse = []
        for k in (5.0, 50.0):
            op = FEOperator(g, C, 3 * _flaeche(g, 0), federn=_federn(g, g.nelx, (0.0, k, 0.0)))
            ergebnisse.append(nachgiebigkeit_und_ableitung(op, rho, [f], verfahren="direkt")[0])
        assert ergebnisse[0] > ergebnisse[1]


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


def _text(lager, federn, bett=(0, 0, 1), kraft=(0, -10, 0)) -> str:
    import yaml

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
        "lager": lager,
        "kraefte": [
            {"name": "last", "lastfall": 1, "auswahl": RECHTS, "kraft_N": list(kraft)},
        ],
    }
    if federn is not None:
        daten["federn"] = federn
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory):
    import trimesh

    o = tmp_path_factory.mktemp("feder")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _lies(ordner, lager, federn, **kw):
    from strukturoptimierer.config.lesen import lies_konfiguration

    (ordner / "lauf.yaml").write_text(_text(lager, federn, **kw), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


FEST = [{"name": "wand", "auswahl": LINKS}]


def _feder(k=(0, 20, 0), auswahl=RECHTS, name="gummi"):
    return {"name": name, "auswahl": auswahl, "steifigkeit_N_mm": list(k)}


class TestKonfiguration:
    def test_ohne_federn_ist_die_liste_leer(self, ordner):
        assert _lies(ordner, FEST, None).federn == ()

    def test_eine_feder_wird_gelesen(self, ordner):
        k = _lies(ordner, FEST, [_feder((5, 0, 20))])
        assert len(k.federn) == 1
        assert k.federn[0].name == "gummi"
        assert tuple(k.federn[0].steifigkeit_N_mm) == (5.0, 0.0, 20.0)

    def test_ein_lager_darf_fehlen_wenn_federn_da_sind(self, ordner):
        assert _lies(ordner, [], [_feder((10, 10, 10), auswahl=LINKS)]).lager == ()

    def test_weder_lager_noch_feder_wird_abgewiesen(self, ordner):
        with pytest.raises(ValueError, match="kein Lager"):
            _lies(ordner, [], None)

    @pytest.mark.parametrize(
        "k, muster",
        [
            ([0, 0, 0], "mindestens"),
            ([1, -1, 0], "nicht negativ"),
            ([1, 2], "drei"),
            ([1, "a", 0], "keine Zahl"),
        ],
    )
    def test_fehlerhafte_steifigkeit(self, ordner, k, muster):
        with pytest.raises(ValueError, match=muster):
            _lies(ordner, FEST, [{"name": "g", "auswahl": RECHTS, "steifigkeit_N_mm": k}])

    def test_ohne_steifigkeit_und_mit_unbekanntem_feld(self, ordner):
        with pytest.raises(ValueError, match="steifigkeit_N_mm"):
            _lies(ordner, FEST, [{"name": "g", "auswahl": RECHTS}])
        with pytest.raises(ValueError, match="dichte"):
            _lies(ordner, FEST, [{**_feder(), "dichte": 3}])

    def test_doppelte_namen(self, ordner):
        with pytest.raises(ValueError, match="Doppelte Namen"):
            _lies(ordner, FEST, [_feder(name="a"), _feder(name="a")])

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, FEST, [_feder((5, 0, 20))])
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        (tmp_path / "materials").mkdir()
        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "balken.stl").write_bytes((ordner / "balken.stl").read_bytes())
        k2 = lies_konfiguration(ziel)
        assert tuple(k2.federn[0].steifigkeit_N_mm) == (5.0, 0.0, 20.0)

    def test_ohne_federn_steht_nichts_in_der_datei(self, ordner, tmp_path):
        from pathlib import Path

        import yaml

        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, FEST, None)
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert "federn" not in daten


class TestAufbau:
    def _aufgabe(self, ordner, lager, federn, **kw):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

        return baue_aufgabe(_lies(ordner, lager, federn, **kw))

    def test_die_gesamtsteifigkeit_wird_gleichmaessig_verteilt(self, ordner):
        a = self._aufgabe(ordner, FEST, [_feder((0, 20, 0))]).aufgabe
        assert a.feder_dofs.size > 4
        assert np.all(a.feder_dofs % 3 == 1)
        assert a.feder_N_mm.sum() == pytest.approx(20.0)
        assert np.allclose(a.feder_N_mm, a.feder_N_mm[0])

    def test_je_richtung_der_gesamtwert(self, ordner):
        a = self._aufgabe(ordner, FEST, [_feder((3, 7, 11))]).aufgabe
        for achse, k in enumerate((3.0, 7.0, 11.0)):
            assert a.feder_N_mm[a.feder_dofs % 3 == achse].sum() == pytest.approx(k)

    def test_die_richtung_dreht_mit_dem_bauteil(self, ordner):
        """CAD-y ist Druck-z, wenn das Bauteil auf der Seite liegt."""
        aufbau = self._aufgabe(
            ordner, FEST, [_feder((0, 20, 0))], bett=(0, 1, 0), kraft=(0, 0, -10)
        )
        achse = int(np.argmax(np.abs(aufbau.system.richtung_hin([0, 1, 0]))))
        assert set((aufbau.aufgabe.feder_dofs % 3).tolist()) == {achse}

    def test_eine_feder_stuetzt_eine_richtung(self, ordner):
        """Lager sperrt nur x und y; die Feder stützt z. Ohne die Feder gäbe es den Abbruch."""
        halb = [{"name": "wand", "auswahl": LINKS, "richtungen": ["x", "y"]}]
        with pytest.raises(ValueError, match="Druckrichtung z"):
            self._aufgabe(ordner, halb, None)
        a = self._aufgabe(ordner, halb, [_feder((0, 0, 50), auswahl=LINKS)]).aufgabe
        assert set((a.feder_dofs % 3).tolist()) == {2}

    def test_nur_federn_ohne_lager(self, ordner):
        a = self._aufgabe(ordner, [], [_feder((10, 10, 10), auswahl=LINKS)]).aufgabe
        assert a.gesperrte_dofs.size == 0 and a.feder_dofs.size > 0

    def test_eine_feder_auf_einem_gesperrten_freiheitsgrad_entfaellt_mit_warnung(self, ordner):
        aufbau = self._aufgabe(ordner, FEST, [_feder((0, 20, 0), auswahl=LINKS)])
        assert aufbau.aufgabe.feder_dofs.size == 0
        assert any("Feder" in w and "gummi" in w for w in aufbau.warnungen)

    def test_zwei_federn_auf_denselben_knoten_addieren_sich(self, ordner):
        a = self._aufgabe(
            ordner, FEST, [_feder((0, 10, 0), name="a"), _feder((0, 30, 0), name="b")]
        ).aufgabe
        assert a.feder_N_mm.sum() == pytest.approx(40.0)
        assert np.unique(a.feder_dofs).size == a.feder_dofs.size

    def test_eine_feder_ohne_treffer_wird_gemeldet(self, ordner):
        weg = {"ebene": {"punkt_mm": [500, 500, 500], "normale": [1, 0, 0]}}
        with pytest.raises(ValueError, match="gummi"):
            self._aufgabe(ordner, FEST, [_feder(auswahl=weg)])

    def test_die_aufgabe_laesst_sich_rechnen(self, ordner):
        a = self._aufgabe(ordner, FEST, [_feder((0, 200, 200))]).aufgabe
        op = FEOperator(
            a.gitter, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs, federn=a.federn
        )
        u = op.loese(np.ones(a.gitter.nel), a.lastfaelle[0].kraft_N)
        assert np.all(np.isfinite(u))


# --------------------------------------------------------------------------- #
# Nachweis am Tetraedernetz
# --------------------------------------------------------------------------- #


def _netz(abm=(8, 4, 4), kante=(8.0, 4.0, 4.0)):
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, quadernetz

    knoten, tets = quadernetz(kante, abm)
    return baue_basis(knoten, tets, ordnung=2)


def _rand_bei_x(basis, x):
    return basis.mesh.facets_satisfying(lambda m: np.isclose(m[0], x), boundaries_only=True)


class TestNetz:
    def test_die_federmatrix_traegt_den_gesamtwert_je_richtung(self):
        from strukturoptimierer.validation.tetraeder_fe import federmatrix

        basis = _netz()
        m = federmatrix(basis, _rand_bei_x(basis, 8.0), (3.0, 0.0, 11.0)).tocsr()
        for achse, k in enumerate((3.0, 0.0, 11.0)):
            dofs = np.arange(achse, basis.N, 3)
            assert m[dofs][:, dofs].sum() == pytest.approx(k)
        # keine Kopplung zwischen den Richtungen
        d0, d2 = np.arange(0, basis.N, 3), np.arange(2, basis.N, 3)
        assert abs(m[d0][:, d2]).max() == 0.0

    def test_die_federmatrix_ist_symmetrisch_und_positiv_semidefinit(self):
        from strukturoptimierer.validation.tetraeder_fe import federmatrix

        basis = _netz()
        m = federmatrix(basis, _rand_bei_x(basis, 8.0), (5.0, 5.0, 5.0)).tocsr()
        assert abs(m - m.T).max() < 1e-12
        rng = np.random.default_rng(0)
        for _ in range(20):
            x = rng.normal(size=basis.N)
            assert x @ (m @ x) >= -1e-12

    def test_eine_leere_flaeche_wird_gemeldet(self):
        from strukturoptimierer.validation.tetraeder_fe import federmatrix

        with pytest.raises(ValueError, match="Randfläche"):
            federmatrix(_netz(), np.array([], dtype=np.int64), (1.0, 0.0, 0.0))

    @pytest.mark.parametrize("loeser", ["superlu", "iterativ"])
    def test_nur_an_der_feder_gehalten_gilt_u_gleich_f_durch_k(self, loeser):
        from strukturoptimierer.validation.tetraeder_fe import (
            doflagen,
            federmatrix,
            flaechenlast,
            loese_tetraeder,
        )

        basis = _netz()
        c_steif = C * 1e2  # Block ~7e5 N/mm gegen Feder 100 N/mm
        m = federmatrix(basis, _rand_bei_x(basis, 0.0), (100.0, 100.0, 100.0))
        # 50 N in x auf die rechte Fläche (4 x 4 mm): Spannung 50/16 MPa
        f = flaechenlast(basis, lambda mp: np.isclose(mp[0], 8.0), (50.0 / 16.0, 0.0, 0.0))
        ergebnis = loese_tetraeder(
            basis, c_steif, np.array([], dtype=np.int64), f, loeser=loeser, federn=m
        )
        rechts = np.isclose(doflagen(basis)[0::3, 0], 8.0)
        mittel = ergebnis.verschiebung[0::3][rechts].mean()
        assert mittel == pytest.approx(0.5, rel=5e-3)
        assert ergebnis.nachgiebigkeit == pytest.approx(50.0 * mittel, rel=1e-3)

    def test_ohne_lager_und_ohne_feder_bleibt_die_meldung(self):
        from strukturoptimierer.validation.tetraeder_fe import loese_tetraeder

        basis = _netz()
        with pytest.raises(ValueError, match="kein Lager"):
            loese_tetraeder(basis, C, np.array([], dtype=np.int64), np.zeros(basis.N))

    def test_die_federn_der_konfiguration_am_netz(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.validation.am_netz import federn_am_netz

        konfig = _lies(ordner, FEST, [_feder((5, 0, 20), auswahl=RECHTS)])
        aufbau = baue_aufgabe(konfig)
        basis = _netz((12, 4, 2), (LAENGE, BREITE, HOEHE))
        m = federn_am_netz(konfig, aufbau.system, basis, 1.5).tocsr()
        for achse, k in enumerate((5.0, 0.0, 20.0)):
            dofs = np.arange(achse, basis.N, 3)
            assert m[dofs][:, dofs].sum() == pytest.approx(k)

    def test_ohne_federn_gibt_es_keine_matrix(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.validation.am_netz import federn_am_netz

        konfig = _lies(ordner, FEST, None)
        basis = _netz((12, 4, 2), (LAENGE, BREITE, HOEHE))
        assert federn_am_netz(konfig, baue_aufgabe(konfig).system, basis, 1.5) is None

    def test_eine_feder_ohne_randflaeche_wird_gemeldet(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.validation.am_netz import federn_am_netz

        konfig = _lies(ordner, FEST, [_feder()])
        aufbau = baue_aufgabe(konfig)
        basis = _netz((12, 4, 2), (20.0, BREITE, HOEHE))  # reicht nur bis x = 20
        with pytest.raises(ValueError, match="gummi"):
            federn_am_netz(konfig, aufbau.system, basis, 1.5)

    def test_randbedingungen_ohne_lager_aber_mit_feder(self, ordner):
        from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

        konfig = _lies(ordner, [], [_feder((10, 10, 10), auswahl=LINKS)])
        aufbau = baue_aufgabe(konfig)
        basis = _netz((12, 4, 2), (LAENGE, BREITE, HOEHE))
        gesperrt, lasten = randbedingungen_am_netz(konfig, aufbau.system, basis, 1.5)
        assert gesperrt.size == 0 and lasten


# --------------------------------------------------------------------------- #
# Im Lauf
# --------------------------------------------------------------------------- #


def _kragarm_mit_feder(k_gesamt: float):
    """Der Kragarm der Kettentests, rechts zusätzlich an einer Feder (y) gehalten."""
    from dataclasses import replace as ersetze

    from test_kette_mit_filter import aufgabe as kragarm

    a = kragarm(nelx=12, nely=8, nelz=5)
    g = a.gitter
    # Federflaeche: rechte Seite, mittlere Höhe, die Last greift unten an
    knoten = g.knotenkoordinaten()
    rechts = np.flatnonzero((knoten[:, 0] > g.nelx - 1e-9) & (knoten[:, 1] > 1.5))
    dofs = 3 * rechts + 1
    return ersetze(
        a,
        feder_dofs=dofs,
        feder_N_mm=np.full(dofs.size, k_gesamt / dofs.size),
    )


class TestImLauf:
    def test_der_lauf_mit_feder_trifft_das_ziel_und_rechnet_endlich(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus

        a = _kragarm_mit_feder(400.0)
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=25, strafexponent_alle=6, beta_alle=8),
            verfahren="direkt",
        )
        assert np.isfinite(lauf.ergebnis.nachgiebigkeit)
        assert lauf.ergebnis.volumenanteil == pytest.approx(a.ziel.verbleibender_anteil, abs=1e-2)

    def test_die_feder_macht_das_bauteil_steifer(self):
        from strukturoptimierer.fem.operator import (
            FEOperator,
            nachgiebigkeit_und_ableitung,
        )

        a = _kragarm_mit_feder(400.0)
        op_mit = FEOperator(a.gitter, C, a.gesperrte_dofs, federn=a.federn)
        op_ohne = FEOperator(a.gitter, C, a.gesperrte_dofs)
        rho = np.full(a.gitter.nel, 0.5)
        f = a.lastfaelle[0].kraft_N
        c_mit, _ = nachgiebigkeit_und_ableitung(op_mit, rho, [f], verfahren="direkt")
        c_ohne, _ = nachgiebigkeit_und_ableitung(op_ohne, rho, [f], verfahren="direkt")
        assert c_mit < c_ohne

    def test_festigkeitspruefung_und_spannungsbild_laufen_mit_feder(self):
        from strukturoptimierer.strength.pruefung import pruefe_festigkeit
        from strukturoptimierer.strength.spannungsbild import spannungsbild

        a = _kragarm_mit_feder(400.0)
        dichte = np.where(a.zonen.leer, 0.0, 1.0)
        assert np.isfinite(pruefe_festigkeit(a, dichte, verfahren="direkt").auslastung())
        bild = spannungsbild(a, dichte)
        assert np.all(np.isfinite(bild.original))
