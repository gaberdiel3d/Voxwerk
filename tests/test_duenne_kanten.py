# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Anfangs- und Endkanten in der Pruefung "zu duenn" (Nutzerentscheidung 01.12.2026).

Eine Unterseite unter dem Ueberhangwinkel beginnt mit einer Kante; ein waagerechter Schnitt knapp
darueber ist schmaler als d_min, auch wenn die Wand weiter oben dick ist. Solche Kanten zaehlen als
Hinweis, nicht als Mangel -- aber nur, wenn sich die schmale Stelle Schicht fuer Schicht (mit der
seitlichen Wanderung, die der Ueberhangwinkel erlaubt) innerhalb der Hoehe d_min / tan(Winkel) bis
in einen breiten Querschnitt verfolgen laesst und auf der anderen Seite Luft liegt.

Abnahme (Pruefung vom 01.12.2026): dicker Keil -> Hinweis; durchgehend duenne 45-Grad-Rippe ->
Mangel; duenne Wand auf dem Bett -> Mangel.
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh

from voxwerk.manufacturing.mindestdurchmesser import finde_duenne_stellen

H_S = 0.2
D_MIN = 1.8


def _prisma(xz: list[tuple[float, float]], y0: float = 0.0, laenge: float = 20.0):
    """Ein gerades Prisma: Vieleck in der x-z-Ebene, in y um `laenge` verschoben."""
    from shapely.geometry import Polygon

    # Profil in der x-y-Ebene extrudieren, dann y und z tauschen.
    profil = Polygon(xz)
    teil = trimesh.creation.extrude_polygon(profil, laenge)
    v = teil.vertices.copy()
    teil.vertices = np.c_[v[:, 0], v[:, 2] + y0, v[:, 1]]
    teil.invert() if teil.volume < 0 else None
    return teil


def _sockel():
    """Ein dicker Block auf dem Bett, weit weg: damit liegt z = 0 fest (Schicht 0 ist das Bett)."""
    return trimesh.creation.box(extents=(10, 10, 20), transform=_verschiebe(50, 10, 10))


def _verschiebe(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def _netz(*teile):
    return trimesh.util.concatenate([_sockel(), *teile])


def _pruefe(netz, winkel=45.0):
    return finde_duenne_stellen(netz, H_S, D_MIN, kantenwinkel_grad=winkel)


def _keil():
    """Dicker Keil: senkrechte Wand x = 0, Unterseite 45 Grad, Unterkante bei z = 5 in der Luft."""
    return _prisma([(0, 5), (10, 15), (0, 15)])


class TestAbnahme:
    def test_dicker_keil_wird_hinweis(self):
        befund = _pruefe(_netz(_keil()))
        assert befund.stellen_kante, "die Anfangskante des Keils muss gefunden werden"
        assert befund.in_ordnung, [s.ort_mm for s in befund.stellen]
        # Die Kante liegt unten am Keil, innerhalb d_min / tan 45 = 1,8 mm ueber der Unterkante.
        hoehen = [s.ort_mm[2] for s in befund.stellen_kante]
        assert min(hoehen) < 5.0 + H_S
        assert max(hoehen) < 5.0 + D_MIN + H_S

    def test_duenne_45_grad_rippe_bleibt_mangel(self):
        """Das Gegenbeispiel: 0,9 mm breit, wandert je 1,8 mm Hoehe 1,8 mm zur Seite."""
        rippe = _prisma([(0, 5), (0.9, 5), (10.9, 15), (10, 15)])
        block = _prisma([(8, 15), (20, 15), (20, 20), (8, 20)])
        befund = _pruefe(_netz(rippe, block))
        assert not befund.in_ordnung
        # Kein Teil der Rippe unterhalb des Bereichs, in dem sie in den Block uebergeht, darf als
        # Kante durchgehen.
        assert all(s.ort_mm[2] > 15.0 - D_MIN - 2 * H_S for s in befund.stellen_kante)
        assert sum(s.flaeche_mm2 for s in befund.stellen) > 0.8 * sum(
            s.flaeche_mm2 for s in (*befund.stellen, *befund.stellen_kante)
        )

    def test_duenne_wand_auf_dem_bett_bleibt_mangel(self):
        wand = trimesh.creation.box(extents=(0.9, 20, 5), transform=_verschiebe(0, 10, 2.5))
        befund = _pruefe(_netz(wand))
        assert not befund.in_ordnung
        assert not befund.stellen_kante


class TestWeitere:
    def test_endkante_oben_wird_hinweis(self):
        """Umgekehrter Keil auf dem Bett: dick unten, laeuft oben in eine Kante aus."""
        befund = _pruefe(_netz(_prisma([(0, 0), (10, 0), (0, 10)])))
        assert befund.stellen_kante
        assert befund.in_ordnung, [s.ort_mm for s in befund.stellen]

    def test_kurzer_duenner_steg_zwischen_zwei_luftseiten_bleibt_mangel(self):
        """Duenne Platte in der Luft: Luft unten **und** oben, nirgends breit -- ein Mangel."""
        platte = _prisma([(0, 5), (0.9, 5), (0.9, 6), (0, 6)])
        befund = _pruefe(_netz(platte))
        assert not befund.in_ordnung
        assert not befund.stellen_kante

    def test_ohne_winkel_keine_kantenregel(self):
        netz = _netz(_keil())
        ohne = finde_duenne_stellen(netz, H_S, D_MIN)
        mit = _pruefe(netz)
        assert not ohne.stellen_kante
        # Die Regel verschiebt nur, sie findet nichts hinzu und laesst nichts fallen.
        alle_mit = sorted(
            (s.schicht, round(s.flaeche_mm2, 9)) for s in (*mit.stellen, *mit.stellen_kante)
        )
        alle_ohne = sorted((s.schicht, round(s.flaeche_mm2, 9)) for s in ohne.stellen)
        assert alle_mit == alle_ohne

    def test_flacher_winkel_verlangt_mehr_hoehe(self):
        """Bei 30 Grad waechst ein Keil langsamer; ein 45-Grad-Keil ist dann erst recht eine Kante,
        ein Keil mit 30-Grad-Unterseite bei 45 Grad Regel dagegen nicht mehr (zu hoch duenn)."""
        flach = _prisma([(0, 5), (10 * np.tan(np.radians(30)), 15), (0, 15)])
        assert _pruefe(_netz(flach), winkel=30.0).in_ordnung
        assert not _pruefe(_netz(flach), winkel=45.0).in_ordnung

    @pytest.mark.parametrize("winkel", [0.0, 90.0, -1.0, float("nan")])
    def test_unsinniger_winkel(self, winkel):
        with pytest.raises(ValueError, match="Kantenregel"):
            _pruefe(_netz(_keil()), winkel=winkel)
