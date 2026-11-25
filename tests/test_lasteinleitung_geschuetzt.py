# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Elemente an jedem Lastknoten bleiben Material (25.11.2026).

Gemessen am Wandwinkel2 (1,2 mm): 22 von 4.040 Lastknoten lagen 1,4 mm hinter dem Rand der
angeklickten Fläche (Rand der Begrenzung 2 mm), außerhalb des geschützten Bereichs der Kraft. Der
Optimierer entfernte dort das Material; die Last dieser Knoten griff dann an Elementen mit E_min an,
und die Nachgiebigkeit des gedruckten Entwurfs stieg auf 47.835 statt rund 75 N*mm. Eine Last
braucht Material, an dem sie angreift; deshalb werden die aktiven Elemente an jedem Lastknoten fest.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from test_aufbau import projekt  # noqa: E402, F401

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.core import Gitter, Zonen  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe, schuetze_lasteinleitung  # noqa: E402


def _zonen(g: Gitter) -> Zonen:
    aktiv = np.ones(g.nel, dtype=bool)
    aktiv[0] = False  # ein leeres Element
    leer = ~aktiv
    return Zonen(aktiv=aktiv, fest=np.zeros(g.nel, dtype=bool), leer=leer)


class TestSchuetzeLasteinleitung:
    def test_die_elemente_am_knoten_werden_fest(self):
        g = Gitter(3, 3, 3, h_mm=1.0)
        z = _zonen(g)
        knoten = np.array([g.knotennummer(3, 3, 3)])  # Ecke: genau ein Element
        neu, anzahl = schuetze_lasteinleitung(g, z, knoten)
        assert anzahl == 1
        assert neu.fest[g.nel - 1] and not neu.aktiv[g.nel - 1]

    def test_ein_innerer_knoten_hat_acht_elemente(self):
        g = Gitter(3, 3, 3, h_mm=1.0)
        neu, anzahl = schuetze_lasteinleitung(g, _zonen(g), np.array([g.knotennummer(1, 1, 1)]))
        # Element 0 (an diesem Knoten) ist leer und bleibt leer
        assert anzahl == 7
        assert neu.leer[0] and not neu.fest[0]

    def test_feste_bleiben_fest_und_zaehlen_nicht_doppelt(self):
        g = Gitter(3, 3, 3, h_mm=1.0)
        z = _zonen(g)
        fest = np.zeros(g.nel, dtype=bool)
        fest[g.nel - 1] = True
        z = Zonen(aktiv=z.aktiv & ~fest, fest=fest, leer=z.leer)
        neu, anzahl = schuetze_lasteinleitung(g, z, np.array([g.knotennummer(3, 3, 3)]))
        assert anzahl == 0 and neu is z

    def test_ohne_knoten_bleibt_alles(self):
        g = Gitter(2, 2, 2, h_mm=1.0)
        z = _zonen(g)
        neu, anzahl = schuetze_lasteinleitung(g, z, np.zeros(0, dtype=np.int64))
        assert anzahl == 0 and neu is z


def test_im_aufbau_ist_kein_lastknoten_ohne_festes_element(projekt):  # noqa: F811
    aufgabe = baue_aufgabe(lies_konfiguration(projekt / "lauf.yaml")).aufgabe
    g = aufgabe.gitter
    for fall in aufgabe.lastfaelle:
        knoten = fall.angriffsknoten
        am_knoten = np.isin(g.elementknoten(), knoten).any(axis=1)
        assert not np.any(am_knoten & aufgabe.zonen.aktiv), (
            "kein aktives Element an einem Lastknoten"
        )
        # Jeder Lastknoten hat mindestens ein festes Element
        ek = g.elementknoten()[aufgabe.zonen.fest]
        assert np.all(np.isin(knoten, ek))
