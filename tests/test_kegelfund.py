# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus einem angeklickten Dreieck eine Kegelfläche (Senkung) bestimmen.

Wie bei der Zylinderfläche (`tests/test_flaechen.py`): geprüft an gebauten Netzen mit bekannter
Antwort, auch schräg im Raum, und was nicht passt, muss sagen warum.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from test_flaechen import plattennetz, zylindernetz

from voxwerk.ui.flaechen import Kegelfund, finde_kegel, finde_zylinder


def _dreh(achse) -> np.ndarray:
    a = np.asarray(achse, dtype=float)
    a /= np.linalg.norm(a)
    hilfs = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(a, hilfs)
    e1 /= np.linalg.norm(e1)
    return np.column_stack([e1, np.cross(a, e1), a])


def kegelnetz(
    r_unten: float = 2.0,
    r_oben: float = 4.0,
    hoehe: float = 2.0,
    facetten: int = 48,
    achse=(0.0, 0.0, 1.0),
    mitte=(0.0, 0.0, 0.0),
    *,
    senkung: bool = True,
    ringe: int = 1,
) -> tuple[np.ndarray, np.ndarray]:
    """Ein Kegelstumpfmantel ohne Deckel. `senkung=True`: Normalen zur Achse hin (Material außen).

    Unten bei `mitte - achse * hoehe / 2` mit `r_unten`, oben mit `r_oben`.
    """
    winkel = np.linspace(0.0, 2.0 * np.pi, facetten, endpoint=False)
    kreis = np.column_stack([np.cos(winkel), np.sin(winkel), np.zeros(facetten)])
    dreh = _dreh(achse)
    lagen = []
    for k in range(ringe + 1):
        anteil = k / ringe
        r = r_unten + (r_oben - r_unten) * anteil
        z = -hoehe / 2.0 + hoehe * anteil
        lagen.append((kreis * r + np.array([0.0, 0.0, z])) @ dreh.T + np.asarray(mitte))
    punkte = np.vstack(lagen)
    dreiecke = []
    for k in range(ringe):
        a0, b0 = k * facetten, (k + 1) * facetten
        for i in range(facetten):
            j = (i + 1) % facetten
            dreiecke.append([a0 + i, a0 + j, b0 + i])
            dreiecke.append([a0 + j, b0 + j, b0 + i])
    d = np.asarray(dreiecke, dtype=np.int64)
    # Ohne Umdrehen zeigen die Normalen nach außen (Zapfen); eine Senkung hat sie nach innen.
    return punkte, (d[:, ::-1] if senkung else d)


class TestDieSenkungWirdErkannt:
    def test_achsparallel(self):
        p, d = kegelnetz()
        f = finde_kegel(p, d, 0)
        assert isinstance(f, Kegelfund)
        assert f.loch
        assert abs(abs(f.achse @ [0, 0, 1]) - 1.0) < 1e-9
        unten, oben = sorted([f.radius_anfang_mm, f.radius_ende_mm])
        assert (unten, oben) == (pytest.approx(2.0, rel=2e-3), pytest.approx(4.0, rel=2e-3))
        assert f.laenge_mm == pytest.approx(2.0, abs=1e-9)
        assert np.allclose(f.mittelpunkt_mm, [0, 0, 0], atol=1e-6)
        assert f.halbwinkel_grad == pytest.approx(45.0, abs=0.2)

    @pytest.mark.parametrize("achse", [(1.0, 2.0, 3.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)])
    def test_schraeg_im_raum(self, achse):
        mitte = (10.0, -5.0, 3.0)
        p, d = kegelnetz(r_unten=1.6, r_oben=3.5, hoehe=1.1, achse=achse, mitte=mitte, ringe=3)
        f = finde_kegel(p, d, 7)
        a = np.asarray(achse) / np.linalg.norm(achse)
        assert abs(abs(f.achse @ a) - 1.0) < 1e-6
        assert np.allclose(f.mittelpunkt_mm, mitte, atol=1e-6)
        # Die Enden folgen der Achsrichtung: Der Radius am Ende passt zur Richtung der Achse.
        oben = f.radius_ende_mm if f.achse @ a > 0 else f.radius_anfang_mm
        assert oben == pytest.approx(3.5, rel=2e-3)

    def test_eine_senkung_von_82_grad(self):
        h = (4.0 - 2.0) / math.tan(math.radians(41.0))
        p, d = kegelnetz(hoehe=h)
        assert finde_kegel(p, d, 3).halbwinkel_grad == pytest.approx(41.0, abs=0.2)

    def test_ein_kegeliger_zapfen_ist_kein_loch(self):
        p, d = kegelnetz(senkung=False)
        assert not finde_kegel(p, d, 0).loch

    def test_die_enden_gehoeren_zur_achsrichtung(self):
        """`anfang` liegt bei mitte - achse * laenge / 2 (wie in der Auswahl)."""
        p, d = kegelnetz()
        f = finde_kegel(p, d, 0)
        anfang = f.mittelpunkt_mm - f.achse * f.laenge_mm / 2.0
        r_dort = 2.0 if anfang[2] < 0 else 4.0
        assert f.radius_anfang_mm == pytest.approx(r_dort, rel=2e-3)


class TestWandSenkrechtZurFlaeche:
    def test_bei_90_grad_ist_die_wand_offset_mal_cos_45(self):
        """Das Beispiel des Nutzers: 1 mm Offset, 90-Grad-Senkung -> 0,71 mm senkrecht."""
        p, d = kegelnetz()
        f = finde_kegel(p, d, 0)
        assert f.wand_senkrecht_mm(1.0) == pytest.approx(math.cos(math.radians(45.0)), abs=2e-3)


class TestWasKeinKegelIst:
    def test_ein_zylinder_ist_kein_kegel(self):
        p, d = zylindernetz(innen=True)
        with pytest.raises(ValueError, match="Zylinder"):
            finde_kegel(p, d, 0)

    def test_eine_ebene_ist_kein_kegel(self):
        p, d = plattennetz()
        with pytest.raises(ValueError, match="eben"):
            finde_kegel(p, d, 0)

    def test_der_zylinder_nimmt_keine_senkung(self):
        """Die Reihenfolge im Fenster (erst Zylinder, dann Kegel) darf nichts verwechseln."""
        p, d = kegelnetz()
        with pytest.raises(ValueError):
            finde_zylinder(p, d, 0)


_WANDWINKEL = Path(__file__).resolve().parents[1] / "examples" / "Wandwinkel.step"


@pytest.mark.skipif(not _WANDWINKEL.is_file(), reason="examples/Wandwinkel.step fehlt.")
class TestAmEchtenTeil:
    """Der Wandwinkel hat vier 90-Grad-Senkungen (Bohrung 4,5 mm, Kopf 10 mm), gemessen am
    26.11.2026; in Fontblock, U-Halter, Kopfhalter, Wippe und Test 1 findet `finde_kegel` keine
    einzige (alle Flächen durchprobiert)."""

    @pytest.fixture(scope="class")
    def kegel(self):
        pytest.importorskip("OCP")
        from voxwerk.geometry_in.laden import lade_geometrie
        from voxwerk.ui.flaechen import sammle_flaechenwissen

        g = lade_geometrie(_WANDWINKEL)
        p, d = np.asarray(g.netz.vertices), np.asarray(g.netz.faces)
        w = sammle_flaechenwissen(p, d, flaechennummer=g.flaechennummer)
        gefunden = []
        for nr in np.unique(w.marken):
            try:
                gefunden.append(finde_kegel(p, d, int(np.flatnonzero(w.marken == nr)[0]), wissen=w))
            except ValueError:
                pass
        return gefunden

    def test_vier_senkungen(self, kegel):
        assert len(kegel) == 4
        assert all(k.loch for k in kegel)

    def test_mass_und_winkel(self, kegel):
        for k in kegel:
            assert sorted([k.radius_anfang_mm, k.radius_ende_mm]) == [
                pytest.approx(2.25, abs=0.01),
                pytest.approx(5.0, abs=0.01),
            ]
            assert 2.0 * k.halbwinkel_grad == pytest.approx(90.0, abs=0.2)
