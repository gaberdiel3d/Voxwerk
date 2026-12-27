# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Streben unter Startinseln (Nutzerentscheidungen 01.12.2026).

Eine Startinsel bekommt eine Strebe aus Bauteilmaterial zum nächsten Material im Kegel des
Überhangwinkels nach unten -- nie zum Bett, nie durch einen leeren Bereich. Geplant von unten nach
oben, damit eine Strebe auf einer tieferen enden kann (Verzweigung). Dicke: Mindestdicke plus ein
Voxel. Inseln werden am Netz in Druckschichten gesucht, wie im Slicer.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
import trimesh
from scipy import ndimage

from voxwerk.core import Gitter
from voxwerk.postprocess.streben import (
    KERN_HOECHSTENS_MM,
    STREBE_ZUSCHLAG_VOXEL,
    Strebe,
    kerndurchmesser,
    plane_streben,
    startinseln_am_netz,
    zeichne_kern,
    zeichne_streben,
)

H = 0.5
SCHWELLE = 0.5
D_MIN = 1.5


def _feld(nz=30, ny=21, nx=21):
    return np.zeros((nz, ny, nx)), Gitter(nx, ny, nz, h_mm=H)


def _plane(f, g, leer=None, winkel=45.0, d_min=D_MIN, inseln=None):
    leer = np.zeros(f.size, bool) if leer is None else leer.ravel()
    return plane_streben(f.ravel(), g, SCHWELLE, leer, winkel, d_min, inseln=inseln)


def _mit_streben(f, g, befund, leer=None):
    leer = np.zeros(f.size, bool) if leer is None else leer.ravel()
    d = D_MIN + STREBE_ZUSCHLAG_VOXEL * H
    return zeichne_streben(f.ravel(), g, befund.streben, leer, d).reshape(f.shape)


def _gestuetzt(b):
    """Jede Materialzelle oberhalb der untersten Lage hat in der Lage darunter Material in ihrer
    3x3-Nachbarschaft (45 Grad, Voxel = Schicht)."""
    from scipy import ndimage

    unten = np.argmax(b.reshape(b.shape[0], -1).any(axis=1))
    for k in range(unten + 1, b.shape[0]):
        stuetze = ndimage.binary_dilation(b[k - 1], np.ones((3, 3), bool))
        if (b[k] & ~stuetze).any():
            return False
    return True


def _versetzt(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


class TestPlanen:
    def test_insel_ueber_block_bekommt_strebe(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0
        f[14, 10, 10] = 1.0
        befund = _plane(f, g)
        assert len(befund.streben) == 1 and befund.fuer_den_slicer == 0
        assert _gestuetzt(_mit_streben(f, g, befund) > SCHWELLE)

    def test_dicke_ist_mindestdicke_plus_ein_voxel(self):
        f, g = _feld(nz=40)
        f[0:6, 5:16, 5:16] = 1.0
        f[36, 10, 10] = 1.0  # 15 mm hoch: früher doppelt dick, jetzt nicht mehr
        (strebe,) = _plane(f, g).streben
        assert strebe.durchmesser_mm == pytest.approx(D_MIN + H)
        assert strebe.laenge_mm > 10.0

    def test_insel_ueber_dem_bett_bleibt(self):
        f, g = _feld()
        f[0:3, 0:3, 0:3] = 1.0
        f[14, 10, 15] = 1.0
        befund = _plane(f, g)
        assert not befund.streben and befund.ueber_dem_bett == 1

    def test_material_seitlich_im_kegel_gibt_schraege_strebe(self):
        f, g = _feld()
        f[0:6, 2:6, 2:6] = 1.0
        f[12, 10, 10] = 1.0
        befund = _plane(f, g)
        assert len(befund.streben) == 1
        b = _mit_streben(f, g, befund) > SCHWELLE
        assert _gestuetzt(b)
        assert not b[6:12, 10, 10].all(), "nicht senkrecht, sondern schräg"

    def test_leerer_bereich_im_weg(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0
        f[14, 10, 10] = 1.0
        leer = np.zeros(f.shape, bool)
        leer[8:10, 8:13, 8:13] = True
        befund = _plane(f, g, leer=leer)
        assert not befund.streben and befund.blockiert == 1

    def test_verzweigung_auf_tiefere_strebe(self):
        """Die obere Insel erreicht im Kegel nur die Strebe der unteren, nicht den Block."""
        f, g = _feld(nz=30, ny=31, nx=31)
        f[0:4, 0:6, 0:6] = 1.0  # Block in der Ecke
        f[9, 6, 6] = 1.0  # untere Insel, erreicht den Block
        f[20, 14, 14] = 1.0  # obere Insel: Block zu weit, die untere Strebe nah genug
        befund = _plane(f, g)
        assert len(befund.streben) == 2
        unten, oben = sorted(befund.streben, key=lambda s: s.schicht)
        assert oben.unten[0] > unten.unten[0], "die obere Strebe endet höher, auf der unteren"

    def test_schraege_flaeche_ist_keine_insel(self):
        f, g = _feld()
        f[0:3, 0:3, 0:3] = 1.0
        for k in range(3, 15):
            f[k, : k + 1, : k + 1] = 1.0
        befund = _plane(f, g)
        assert not befund.streben and befund.fuer_den_slicer == 0

    @pytest.mark.parametrize("winkel", [0.0, 90.0, math.nan])
    def test_unsinniger_winkel(self, winkel):
        f, g = _feld()
        with pytest.raises(ValueError, match="Überhangwinkel"):
            _plane(f, g, winkel=winkel)

    def test_unsinnige_mindestdicke(self):
        f, g = _feld()
        with pytest.raises(ValueError, match="Mindestdicke"):
            _plane(f, g, d_min=0.0)


class TestZeichnen:
    def test_strebe_reicht_an_beiden_enden_ins_material(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0
        f[13, 10, 10] = 1.0  # Insel
        befund = _plane(f, g)
        (strebe,) = befund.streben
        assert strebe.unten[0] == 6.0 and strebe.oben[0] == 13.0
        neu = _mit_streben(f, g, befund) > SCHWELLE
        # um einen Radius (2 Voxel) verlängert: unten in den Block, oben über die Insel hinaus
        assert neu[5, 10, 10] and neu[14, 10, 10]

    def test_leere_zellen_bleiben_leer(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0
        f[14, 10, 10] = 1.0
        befund = _plane(f, g)
        leer = np.zeros(f.shape, bool)
        leer[10, 10, 10] = True
        neu = _mit_streben(f, g, befund, leer=leer)
        assert neu[10, 10, 10] == 0.0


class TestInselnAmNetz:
    def test_schwebender_wuerfel_ist_eine_insel(self):
        g = Gitter(40, 40, 40, h_mm=0.5)
        sockel = trimesh.creation.box(extents=(10, 10, 5), transform=_versetzt(5, 5, 2.5))
        wuerfel = trimesh.creation.box(extents=(2, 2, 2), transform=_versetzt(5, 5, 10))
        inseln = startinseln_am_netz(trimesh.util.concatenate([sockel, wuerfel]), g, 0.2, 45.0)
        assert len(inseln) == 1
        k, maske = inseln[0]
        assert k == 18  # erste Schicht des Würfels bei z = 9,1 mm, Voxellage 18
        assert maske[10, 10] and maske.sum() >= 4

    def test_schraege_unter_45_grad_ist_keine_insel(self):
        from shapely.geometry import Polygon

        g = Gitter(40, 40, 40, h_mm=0.5)
        profil = Polygon([(0, 0), (10, 0), (10, 2), (0, 12)])
        keil = trimesh.creation.extrude_polygon(profil, 10)
        v = keil.vertices.copy()
        keil.vertices = np.c_[v[:, 0], v[:, 2], v[:, 1]]
        if keil.volume < 0:
            keil.invert()
        assert startinseln_am_netz(keil, g, 0.2, 45.0) == []


# --------------------------------------------------------------------------- #
# Fester Kern: Gesamtmasse gleich (01.12.2026)
# --------------------------------------------------------------------------- #

from voxwerk.core import Aufgabe, DruckerVorgaben, Lastfall, Zielvorgabe, Zonen  # noqa: E402
from voxwerk.material import (  # noqa: E402
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)
from voxwerk.postprocess.streben import aufgabe_mit_streben  # noqa: E402

_PLA = Werkstoffprofil(
    name="PLA",
    steifigkeit=OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0),
    festigkeit=Festigkeiten(Xt_MPa=50, Xc_MPa=55, Zt_MPa=25, Zc_MPa=40, S_MPa=20),
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
    streuung=Streuung(Zt=0.2, S=0.2, G13=0.3),
)


def _kleine_aufgabe(reduktion=60.0):
    g = Gitter(6, 5, 4, h_mm=1.0)
    n = g.nel
    fest = np.zeros(n, bool)
    fest[:3] = True
    leer = np.zeros(n, bool)
    leer[-2:] = True
    kraft = np.zeros(g.ndof)
    kraft[-1] = -10.0
    return Aufgabe(
        gitter=g,
        material=_PLA,
        zonen=Zonen(aktiv=~(fest | leer), fest=fest, leer=leer),
        gesperrte_dofs=np.array([0, 1, 2]),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=10.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(reduktion),
    )


class TestFesterKern:
    def test_gesamtmasse_bleibt_gleich(self):
        a = _kleine_aufgabe()
        kern = np.zeros(a.gitter.nel, bool)
        kern[20:30] = True
        b, _ = aufgabe_mit_streben(a, kern)
        assert b.gesamtmasse_t() == pytest.approx(a.gesamtmasse_t(), rel=1e-12)
        assert b.zonen.fest[20:30].all() and not b.zonen.aktiv[20:30].any()

    def test_startentwurf_abbilden(self):
        a = _kleine_aufgabe()
        kern = np.zeros(a.gitter.nel, bool)
        kern[20:30] = True
        _, behalten = aufgabe_mit_streben(a, kern)
        x = np.arange(a.zonen.n_aktiv, dtype=float)
        voll = np.full(a.gitter.nel, -1.0)
        voll[a.zonen.aktiv] = x
        assert np.array_equal(x[behalten], voll[a.zonen.aktiv & ~kern])

    def test_feste_und_leere_zellen_bleiben(self):
        a = _kleine_aufgabe()
        kern = np.zeros(a.gitter.nel, bool)
        kern[:3] = True
        kern[-2:] = True
        b, _ = aufgabe_mit_streben(a, kern)
        assert b.zonen.leer[-2:].all() and not b.zonen.fest[-2:].any()
        assert b.zonen.n_aktiv == a.zonen.n_aktiv

    def test_zu_viel_strebenmaterial(self):
        a = _kleine_aufgabe(reduktion=90.0)
        kern = np.zeros(a.gitter.nel, bool)
        kern[3:60] = True
        with pytest.raises(ValueError, match="Streben"):
            aufgabe_mit_streben(a, kern)


class TestKegel:
    def test_unten_breiter_als_oben(self):
        f, g = _feld(nz=40)
        f[0:4, :, :] = 1.0
        f[34, 10, 10] = 1.0
        befund = _plane(f, g)
        (strebe,) = befund.streben
        leer = np.zeros(f.size, bool)
        neu = zeichne_streben(np.zeros(f.size), g, befund.streben, leer, 2.0, kegel=0.1)
        neu = neu.reshape(f.shape) > 0.5
        oben, unten = neu[30].sum(), neu[6].sum()
        assert unten > oben, (unten, oben)
        ohne = (
            zeichne_streben(np.zeros(f.size), g, befund.streben, leer, 2.0).reshape(f.shape) > 0.5
        )
        assert ohne[30].sum() == ohne[6].sum() <= oben < unten


class TestGetragenerFuss:
    def test_schwebende_platte_ist_kein_fuss(self):
        """Prüfung durch Codex: Eine selbst schwebende Zwischenplatte darf keine Strebe tragen."""
        f, g = _feld()
        f[0:3, 0:3, 0:3] = 1.0  # Sockel weit weg
        f[8:10, 6:15, 6:15] = 1.0  # schwebende Platte unter der Insel
        f[16, 10, 10] = 1.0
        befund = _plane(f, g)
        assert all(s.schicht != 16 for s in befund.streben) or all(
            s.unten[0] < 8 for s in befund.streben if s.schicht == 16
        )

    def test_verzweigung_ist_durchgehend_verbunden(self):
        from scipy import ndimage

        f, g = _feld(nz=30, ny=31, nx=31)
        f[0:4, 0:6, 0:6] = 1.0
        f[9, 6, 6] = 1.0
        f[20, 14, 14] = 1.0
        befund = _plane(f, g)
        b = _mit_streben(f, g, befund) > SCHWELLE
        marken, anzahl = ndimage.label(b, structure=np.ones((3, 3, 3), bool))
        assert anzahl == 1, "alles hängt über die Streben am Sockel auf dem Bett"


class TestAstAmStamm:
    """Nutzer, 01.12.2026: Äste, die aus anderen Streben kommen, hatten Knoten oder Ansätze, die
    auf der anderen Seite des Stamms herauskamen (die Achsverlängerung unten samt Kegel lief schräg
    durch den Stamm)."""

    def test_ast_ragt_nicht_durch_den_stamm(self):
        from voxwerk.postprocess.streben import Strebe

        f, g = _feld(nz=30, ny=21, nx=21)
        leer = np.zeros(f.size, bool)
        stamm = Strebe(
            0, (0.0, 0.0, 0.0), 10.0, 2.0, oben=(20.0, 10.0, 10.0), unten=(1.0, 10.0, 10.0)
        )
        ast = Strebe(
            1,
            (0.0, 0.0, 0.0),
            8.0,
            2.0,
            oben=(26.0, 10.0, 18.0),
            unten=(13.0, 10.0, 11.0),
            traeger=0,
        )
        form = f.shape
        nur_stamm = zeichne_streben(f.ravel(), g, (stamm,), leer, 2.0, 0.1).reshape(form) > 0.5
        beide = zeichne_streben(f.ravel(), g, (stamm, ast), leer, 2.0, 0.1).reshape(form) > 0.5
        nur_ast = beide & ~nur_stamm
        assert nur_ast.any()
        assert not nur_ast[:, :, :10].any(), "nichts vom Ast auf der abgewandten Seite des Stamms"

    def test_planung_merkt_den_traeger(self):
        f, g = _feld(nz=30, ny=31, nx=31)
        f[0:4, 0:6, 0:6] = 1.0
        f[9, 6, 6] = 1.0
        f[20, 14, 14] = 1.0
        befund = _plane(f, g)
        assert len(befund.streben) == 2
        unten, oben = befund.streben
        assert unten.traeger is None
        assert oben.traeger == 0, "die obere Strebe steht auf der unteren"


class TestInselAnDerWand:
    """Nutzer, 01.12.2026: Am Fontblock lagen alle als Hindernis abgelehnten Inseln 1 bis 2 Voxel
    neben dem leeren Bereich; der fertige Querschnitt um den Inselpunkt stieß schon oben an."""

    def test_strebe_setzt_etwas_innen_an(self):
        f, g = _feld(nz=20, ny=21, nx=21)
        leer = np.zeros(f.shape, bool)
        leer[:, :, 0:2] = True
        f[0:4, 4:17, 2:14] = 1.0
        f[12:14, 8:13, 2:4] = 1.0  # Insel direkt an der Wand
        befund = _plane(f, g, leer=leer)
        assert befund.blockiert == 0
        (strebe,) = [s for s in befund.streben if s.schicht == 12]
        assert strebe.oben[2] >= 4, "der Ansatz liegt so weit innen, dass der Querschnitt passt"

    def test_freie_insel_behaelt_ihren_ansatz(self):
        f, g = _feld()
        f[0:4, 4:17, 4:17] = 1.0
        f[12, 10, 10] = 1.0
        (strebe,) = _plane(f, g).streben
        assert strebe.oben[1:] == (10.0, 10.0)

    def test_verlaengerung_oben_kippt_nicht_in_die_wand(self):
        """Fuß weiter innen als der Ansatz: Die Achse steigt zur Wand hin; die Verlängerung über
        der Insel geht senkrecht nach oben, nicht schräg in den leeren Bereich."""
        f, g = _feld(nz=20, ny=21, nx=21)
        leer = np.zeros(f.shape, bool)
        leer[:, :, 0:2] = True
        f[0:4, 4:17, 8:16] = 1.0
        f[12:15, 8:13, 2:5] = 1.0
        befund = _plane(f, g, leer=leer)
        assert befund.blockiert == 0
        assert any(s.schicht == 12 for s in befund.streben)


class TestZusammenfuehren:
    """Nutzer, 02.12.2026 (Versuch): Benachbarte Inseln bekommen einen gemeinsamen Stamm bis zu
    einem Verzweigungspunkt im Kegel beider Inseln und von dort je einen kurzen Arm -- statt zweier
    fast paralleler Streben, die die Glättung zu einem breiten Band verschmilzt."""

    def _zwei_inseln(self, abstand):
        f, g = _feld(nz=30, ny=31, nx=31)
        f[0:4, 0:31, 0:31] = 1.0
        f[20, 15, 15 - abstand // 2] = 1.0
        f[20, 15, 15 - abstand // 2 + abstand] = 1.0
        return f, g

    def test_nahe_inseln_teilen_einen_stamm(self):
        f, g = self._zwei_inseln(6)
        streben = _plane(f, g).streben
        arme = [s for s in streben if s.schicht == 20]
        assert len(arme) == 2
        assert arme[0].traeger is not None and arme[0].traeger == arme[1].traeger
        assert arme[0].unten == arme[1].unten, "beide Arme enden im Verzweigungspunkt"
        stamm = streben[arme[0].traeger]
        assert stamm.oben == arme[0].unten
        assert stamm.unten[0] < stamm.oben[0] < 20
        assert len(streben) == 3

    def test_arme_im_kegel(self):
        f, g = self._zwei_inseln(6)
        for s in _plane(f, g).streben:
            dz = s.oben[0] - s.unten[0]
            waag = math.hypot(s.oben[1] - s.unten[1], s.oben[2] - s.unten[2])
            assert waag <= dz * math.tan(math.radians(45.0)) + 1e-9

    def test_ferne_inseln_bleiben_getrennt(self):
        f, g = self._zwei_inseln(24)
        streben = _plane(f, g).streben
        assert len(streben) == 2
        assert all(s.traeger is None for s in streben)

    def test_zusammengefuehrt_durchgehend_verbunden(self):
        from scipy import ndimage

        f, g = self._zwei_inseln(6)
        befund = _plane(f, g)
        b = _mit_streben(f, g, befund) > SCHWELLE
        _, anzahl = ndimage.label(b, structure=np.ones((3, 3, 3), bool))
        assert anzahl == 1

    def test_kein_ansatz_ueber_dem_verzweigungspunkt(self):
        f, g = self._zwei_inseln(6)
        befund = _plane(f, g)
        stamm = next(s for s in befund.streben if s.schicht != 20)
        assert stamm.oben_verlaengert is False


class TestBohrungen:
    """Nutzer, 02.12.2026: Startinseln in geschützten Bohrungen (die Decke einer waagerechten
    Bohrung) überbrückt der Slicer; sie bekommen keine Strebe und zählen nicht als Insel."""

    def test_maske_eines_waagerechten_hohlzylinders(self):
        from voxwerk.postprocess.streben import bohrungsmaske

        g = Gitter(20, 20, 20, h_mm=1.0)
        zylinder = [(np.array([10.0, 10.0, 10.0]), np.array([1.0, 0.0, 0.0]), 4.0, 10.0)]
        m = bohrungsmaske(g, zylinder)
        assert m.shape == (20, 20, 20)
        assert m[10, 10, 10]  # Achse (Lage, y, x)
        assert m[13, 10, 6] and m[13, 10, 14]  # 3 mm über der Achse, in der Länge
        assert not m[16, 10, 10], "außerhalb des Außenradius"
        assert not m[10, 10, 18], "hinter dem Ende"

    def test_inseln_in_bohrungen_fallen_weg(self):
        from voxwerk.postprocess.streben import ohne_bohrungen

        maske = np.zeros((10, 8, 8), bool)
        maske[5, 0:4, :] = True
        in_bohrung = np.zeros((8, 8), bool)
        in_bohrung[1:3, 2:6] = True
        daneben = np.zeros((8, 8), bool)
        daneben[6, 6] = True
        rest, weg = ohne_bohrungen([(5, in_bohrung), (5, daneben)], maske)
        assert weg == 1
        assert len(rest) == 1 and rest[0][1] is daneben

    def test_ohne_maske_bleibt_alles(self):
        from voxwerk.postprocess.streben import ohne_bohrungen

        insel = np.ones((4, 4), bool)
        assert ohne_bohrungen([(2, insel)], None) == ([(2, insel)], 0)

    def test_nur_ueber_der_achse(self):
        """Die Unterseite eines Rings ist ein echter Überhang, keine Bohrungsdecke."""
        from voxwerk.postprocess.streben import bohrungsmaske

        g = Gitter(20, 20, 20, h_mm=1.0)
        zylinder = [(np.array([10.0, 10.0, 10.0]), np.array([1.0, 0.0, 0.0]), 4.0, 10.0)]
        m = bohrungsmaske(g, zylinder)
        assert m[12, 10, 10] and not m[7, 10, 10]

    def test_senkrechte_bohrung_hat_keine_decke(self):
        from voxwerk.postprocess.streben import bohrungsmaske

        g = Gitter(20, 20, 20, h_mm=1.0)
        zylinder = [(np.array([10.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]), 4.0, 10.0)]
        assert not bohrungsmaske(g, zylinder).any()


class TestSchnittAufTangente:
    """Fontblock v11, 02.12.2026: Die Schichtmitte z = 7,5 mm traf genau die Unterkante einer
    Bohrung (Achse 10 mm, Radius 2,5 mm). Der Schnitt lieferte nur die halbe Fläche (71 statt
    120 mm² im Fenster), und die Schicht darüber galt als Insel in der Luft. Mit 0,0001 mm Versatz
    120 mm². An einfachen Ersatznetzen nicht nachzubauen; geprüft am Fontblock-Netz."""

    def test_schnitthoehe_nicht_genau_auf_der_schichtmitte(self):
        from voxwerk.manufacturing.mindestdurchmesser import SCHNITT_VERSATZ_MM, schichtschnitte

        netz = trimesh.creation.box(extents=[4.0, 4.0, 2.0])
        netz.apply_translation([0.0, 0.0, 1.0])
        z = [s.z_mm for s in schichtschnitte(netz, 0.2)]
        assert 0.0 < SCHNITT_VERSATZ_MM < 1e-3
        assert z[0] == pytest.approx(0.1 + SCHNITT_VERSATZ_MM, abs=1e-12)

    @pytest.mark.parametrize("gedreht", [False, True])
    def test_umriss_der_sich_beruehrt_behaelt_beide_haelften(self, gedreht):
        """Fontblock, 27.12.2026: Auch mit Versatz berührte sich ein Umriss im Schnitt selbst (eine
        Acht); trimesh behielt nur die größere Hälfte, 49 mm² fehlten."""
        from voxwerk.manufacturing.mindestdurchmesser import schnittflaechen

        links = [[0.0, 0.0], [-3.0, 2.0], [-3.0, -2.0]]
        rechts = [[0.0, 0.0], [2.0, 1.0], [2.0, -1.0]]
        if gedreht:
            rechts = [rechts[0], rechts[2], rechts[1]]
        acht = np.array([*links, *rechts, links[0]])
        flaechen = schnittflaechen(SimpleNamespace(discrete=[acht]))
        assert sorted(f.area for f in flaechen) == pytest.approx([2.0, 6.0])

    def test_loch_bleibt_loch_neben_einem_beruehrten_umriss(self):
        from voxwerk.manufacturing.mindestdurchmesser import schnittflaechen

        def quadrat(x, y, a):
            return np.array([[x, y], [x + a, y], [x + a, y + a], [x, y + a], [x, y]], dtype=float)

        acht = np.vstack([quadrat(0, 0, 4)[:-1], quadrat(-2, -2, 2)[[2, 3, 0, 1, 2]]])
        flaechen = schnittflaechen(
            SimpleNamespace(discrete=[quadrat(1, 1, 1), acht, quadrat(10, 0, 1)])
        )
        assert sorted(f.area for f in flaechen) == pytest.approx([1.0, 4.0, 15.0])

    def test_schnitt_mit_beruehrtem_umriss_ist_vollstaendig(self, monkeypatch):
        from trimesh.path import Path2D

        from voxwerk.manufacturing.mindestdurchmesser import schichtschnitte

        netz = trimesh.creation.box(extents=[4.0, 4.0, 0.2])
        acht = np.array([[0, 0], [-3, 2], [-3, -2], [0, 0], [2, 1], [2, -1], [0, 0]], dtype=float)
        monkeypatch.setattr(Path2D, "discrete", property(lambda _s: [acht]))
        (schnitt,) = schichtschnitte(netz, 0.2)
        assert sum(p.area for p in schnitt.polygone) == pytest.approx(8.0)

        from voxwerk.manufacturing.brueckenpruefung import _schichtpolygone

        _, (flaeche,) = _schichtpolygone(netz, 0.2)
        assert flaeche.area == pytest.approx(8.0) and flaeche.is_valid

    def test_offene_linien_zaehlen_nicht(self):
        from voxwerk.manufacturing.mindestdurchmesser import schnittflaechen

        acht = np.array([[0, 0], [-3, 2], [-3, -2], [0, 0], [2, 1], [2, -1], [0, 0]], dtype=float)
        offen = np.array([[5, 0], [6, 0], [6, 1], [5, 1]], dtype=float)
        flaechen = schnittflaechen(SimpleNamespace(discrete=[acht, offen]))
        assert sum(f.area for f in flaechen) == pytest.approx(8.0)


class TestFussMitWandabstand:
    """Fontblock v12, 02.12.2026: Die letzte Insel (z 28,3 mm) fand nur Füße in einem Streifen
    direkt an der Außenwand, alle 1 Voxel vom leeren Bereich; der Querschnitt ragte jedes Mal
    hinein. Die Fußsuche nimmt nur Punkte, um die der Querschnitt mit einem Voxel Rand frei ist."""

    def test_suche_laesst_wandnahe_fuesse_aus(self):
        from voxwerk.postprocess.streben import _scheibe, _suche_ziel

        b = np.zeros((12, 15, 15), bool)
        b[0:4] = True
        abstand = np.hypot(*np.mgrid[0:15, 0:15] - 7.0)
        frei = np.ones_like(b)
        frei[:, :, 0:8] = False
        fuesse = list(
            _suche_ziel(b, b, 10, 0, abstand, 1.0, _scheibe(2.0), _scheibe(1.0), frei=frei)
        )
        assert fuesse, "es gibt freie Füße"
        assert all(tx >= 8 for _, _, tx in fuesse)

    def test_insel_ueber_wandstreifen_bekommt_strebe(self):
        f, g = _feld(nz=30, ny=21, nx=21)
        leer = np.zeros(f.shape, bool)
        leer[:, :, 0:2] = True
        f[0:4, :, 2:21] = 1.0  # Sockel bis an die Wand
        f[4:14, :, 2:5] = 1.0  # schmaler Streifen an der Wand, höher als der Sockel
        f[24, 10, 8] = 1.0
        befund = _plane(f, g, leer=leer)
        assert befund.blockiert == 0 and len(befund.streben) == 1


class TestAstNichtNebenDemStamm:
    """Nutzer, 02.12.2026 (Fontblock v13, Stamm 22 mit den Ästen 26 und 28): Ein Ast lief mehrere
    Millimeter dicht neben seinem Stamm her, bis er ihn im Kegel erreichte; beide lagen ineinander.
    Ein Ast endet dort, wo er dem Stamm von oben kommend zum ersten Mal nahe kommt."""

    def _abstand(self, p):
        return math.hypot(p[1], p[2])  # Stamm senkrecht auf der Achse y = x = 0

    def test_ende_ist_der_erste_nahe_punkt(self):
        from voxwerk.postprocess.streben import _ast_ende

        stamm_unten, stamm_oben = np.array([0.0, 0.0, 0.0]), np.array([30.0, 0.0, 0.0])
        oben, unten = np.array([30.0, 0.0, 12.0]), np.array([10.0, 0.0, 0.5])
        ende = _ast_ende(oben, unten, stamm_unten, stamm_oben, 4.0)
        assert self._abstand(ende) == pytest.approx(4.0, abs=0.1)
        # 12 - 11,5 t = 4  ->  t = 0,696, Lage 30 - 20 t = 16,1: deutlich über dem Fuß (10)
        assert ende[0] == pytest.approx(16.1, abs=0.2)

    def test_ohne_annaeherung_bleibt_der_fuss(self):
        from voxwerk.postprocess.streben import _ast_ende

        stamm_unten, stamm_oben = np.array([0.0, 0.0, 0.0]), np.array([30.0, 0.0, 0.0])
        oben, unten = np.array([25.0, 0.0, 12.0]), np.array([15.0, 0.0, 6.0])
        ende = _ast_ende(oben, unten, stamm_unten, stamm_oben, 4.0)
        assert np.allclose(ende, unten)


# --- Kegeliger Kern (Nutzer, 26.12.2026) -------------------------------------------------------


def _s(unten, oben, traeger=None, oben_verlaengert=True):
    return Strebe(
        schicht=int(oben[0]),
        ort_mm=(0.0, 0.0, 0.0),
        laenge_mm=1.0,
        durchmesser_mm=2.45,
        oben=tuple(map(float, oben)),
        unten=tuple(map(float, unten)),
        traeger=traeger,
        oben_verlaengert=oben_verlaengert,
    )


class TestKegeligerKern:
    def test_kurze_strebe_oben_duenner_als_unten(self):
        ((unten, oben),) = kerndurchmesser((_s((2, 5, 5), (8, 5, 5)),), 1.0, 1.8)
        assert oben == pytest.approx(2.2) and unten == pytest.approx(3.0)

    def test_lange_strebe_unten_dicker(self):
        ((unten, _),) = kerndurchmesser((_s((0, 5, 5), (28, 5, 5)),), 1.0, 1.8)
        assert unten == pytest.approx(3.8)

    def test_je_ast_dicker_auch_aeste_der_aeste(self):
        stamm = _s((0, 5, 5), (8, 5, 5))
        ast = _s((4, 5, 5), (8, 8, 5), 0)
        zweig = _s((6, 6.5, 5), (8, 6.5, 6), 1)
        d = kerndurchmesser((stamm, ast, zweig), 1.0, 1.8)
        assert d[0][0] == pytest.approx(3.0 + 2 * 0.5)
        # Ein Ast ist unten nie dicker als der Stamm an dieser Stelle.
        assert d[1][0] <= d[0][0] + (d[0][1] - d[0][0]) * 0.5 + 1e-9

    def test_obergrenze_am_fuss(self):
        stamm = _s((0, 5, 5), (28, 5, 5))
        aeste = tuple(_s((5 + i, 5, 5), (12 + i, 8, 5), 0) for i in range(9))
        d = kerndurchmesser((stamm, *aeste), 1.0, 1.8)
        assert d[0][0] == pytest.approx(KERN_HOECHSTENS_MM)

    def test_grosse_mindestdicke_geht_vor_die_obergrenze(self):
        ((unten, oben),) = kerndurchmesser((_s((0, 5, 5), (28, 5, 5)),), 1.0, 6.0)
        assert oben >= 6.0 and unten >= oben

    def test_gabel_stamm_und_arme_gleich_dick(self):
        stamm = _s((0, 5, 5), (8, 5, 5), None, False)
        arme = (_s((8, 5, 5), (14, 2, 5), 0), _s((8, 5, 5), (14, 8, 5), 0))
        d = kerndurchmesser((stamm, *arme), 1.0, 1.8)
        assert d[1][0] == pytest.approx(d[0][1]) and d[2][0] == pytest.approx(d[0][1])

    def _platten(self, spitze=20):
        """Bodenplatte und Decke, die Strebe endet unter der Decke."""
        g = Gitter(24, 24, 40, h_mm=1.0)
        b = np.zeros((40, 24, 24), bool)
        b[0:2] = True
        b[spitze + 5 :] = True
        return g, b

    def _zeichne(self, g, b, streben, leer=None):
        leer = np.zeros(b.size, bool) if leer is None else leer
        return zeichne_kern(g, streben, leer, b, 1.8, 1.0).reshape(b.shape)

    def test_laeuft_geradeaus_bis_ins_volle_material(self):
        g, b = self._platten()
        kern = self._zeichne(g, b, (_s((2, 6, 12), (20, 12, 12)),))
        # Auf der verlängerten Achse (Neigung 1/3) bis in die Decke hinein durchgehend belegt.
        for z in range(3, 27):
            assert kern[z, round(6 + (z - 2) / 3), 12]

    def test_ohne_material_darueber_keine_verlaengerung(self):
        g, b = self._platten()
        b[25:] = False
        kern = self._zeichne(g, b, (_s((2, 12, 12), (20, 12, 12)),))
        assert not kern[24:].any()

    def test_leere_zellen_bleiben_leer(self):
        g, b = self._platten()
        leer = np.zeros(b.shape, bool)
        leer[:, :, 13:] = True
        kern = self._zeichne(g, b, (_s((2, 12, 12), (20, 12, 12)),), leer.ravel())
        assert kern.any() and not (kern & leer).any()

    def test_dicker_fuss_haengt_nicht_in_der_luft(self):
        """Der Fuß steht am Rand einer schmalen Leiste: Was daneben hinge, fällt weg."""
        g, b = self._platten()
        b[:8] = False
        b[0:8, :, 10:14] = True
        stamm = _s((8, 12, 12), (20, 12, 12))
        aeste = tuple(_s((14 + i, 12, 12), (20, 15, 12), 0) for i in range(3))
        kern = self._zeichne(g, b, (stamm, *aeste))
        schmal = self._zeichne(g, b, (stamm,))
        mat = b | kern
        neu = kern & ~schmal
        quer = np.ones((3, 3), bool)
        for z in range(8, 14):
            assert not (neu[z] & ~ndimage.binary_dilation(mat[z - 1], quer)).any()


class TestUnterDemBett:
    """Leere Lagen unter dem Druckbett sind kein Hindernis (gefunden 23.12.2026): Am U-Halter
    blieben sonst Inseln über einer dünnen Sohle ohne Strebe."""

    LAGEN = 3

    def _sohle(self, unter_dem_bett: int):
        f, g = _feld(nz=20 + unter_dem_bett)
        leer = np.zeros(f.shape, bool)
        leer[:unter_dem_bett] = True
        f[unter_dem_bett : unter_dem_bett + 2, 3:18, 3:18] = 1.0  # Sohle, zwei Lagen dick
        f[unter_dem_bett + 12, 10, 10] = 1.0
        return f, g, leer

    def test_strebe_auf_duenner_sohle(self):
        f, g, leer = self._sohle(self.LAGEN)
        befund = _plane(f, g, leer=leer)
        assert len(befund.streben) == 1 and befund.fuer_den_slicer == 0
        fertig = _mit_streben(f, g, befund, leer=leer) > SCHWELLE
        assert _gestuetzt(fertig) and not fertig[: self.LAGEN].any()

    def test_leere_lagen_darunter_aendern_den_plan_nicht(self):
        f, g, leer = self._sohle(0)
        (ohne,) = _plane(f, g, leer=leer).streben
        f, g, leer = self._sohle(self.LAGEN)
        (mit,) = _plane(f, g, leer=leer).streben
        assert mit.unten == (ohne.unten[0] + self.LAGEN, *ohne.unten[1:])
        assert mit.oben == (ohne.oben[0] + self.LAGEN, *ohne.oben[1:])

    def test_leere_bohrung_ueber_dem_bett_bleibt_hindernis(self):
        f, g, leer = self._sohle(self.LAGEN)
        leer[self.LAGEN :, 8:13, 8:13] = True
        f[leer] = 0.0
        befund = _plane(f, g, leer=leer, inseln=[(self.LAGEN + 12, _punkt(10, 10))])
        assert not befund.streben and befund.fuer_den_slicer == 1


def _punkt(y, x):
    m = np.zeros((21, 21), bool)
    m[y, x] = True
    return m
