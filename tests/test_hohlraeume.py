# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Geschlossene Hohlräume im Ergebnis werden gefüllt und im Befund richtig benannt (14.11.2026).

Anlass: Beim Beispiel `x achse lastarten` meldete die Netzprüfung "3 lose Teile". Die Untersuchung
der STL zeigte: Das waren keine losen Materialstücke, sondern geschlossene Hohlräume im Bauteil
(Schalen mit negativem Volumen: zwei Luftblasen von 0,07 und 0,42 mm^3 mit je 16 Dreiecken, in einem
anderen Lauf ein Hohlraum von 710 mm^3). Ein Hohlraum im Druckteil ist unerwünscht (eingeschlossene
Überhänge lassen sich nicht stützen); er wird aufgefüllt. Echte lose Stücke (positives Volumen)
bleiben
ein Mangel und heißen weiter so.
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh
from test_fertigstellen import aufgabe

from voxwerk.postprocess.fertigstellen import fertiges_netz
from voxwerk.postprocess.netz import (
    fuelle_geschlossene_hohlraeume,
    pruefe_netz,
)


def _feld(a, hohl=(), leer=()):
    """Volles Dichtefeld mit leeren Elementen an den Gitterindizes (ix, iy, iz)."""
    g = a.gitter
    feld = np.ones((g.nelz, g.nely, g.nelx))
    for ix, iy, iz in hohl:
        feld[iz, iy, ix] = 0.0
    return feld.ravel()


def _block(a, ix, iy, iz):
    return [(x, y, z) for x in ix for y in iy for z in iz]


class TestFuellen:
    def test_ein_geschlossener_hohlraum_wird_gefuellt(self):
        a = aufgabe()
        hohl = _block(a, (5, 6), (3, 4), (3, 4))
        neu, n = fuelle_geschlossene_hohlraeume(_feld(a, hohl), a.gitter, a.zonen.leer)
        assert n == 8 and np.all(neu == 1.0)

    def test_ein_hohlraum_mit_verbindung_nach_aussen_bleibt(self):
        a = aufgabe()
        # Kanal von der Oberseite (iy = nely-1) in den Block
        hohl = [(5, y, 3) for y in range(2, a.gitter.nely)]
        feld = _feld(a, hohl)
        neu, n = fuelle_geschlossene_hohlraeume(feld, a.gitter, a.zonen.leer)
        assert n == 0 and np.array_equal(neu, feld)

    def test_ein_hohlraum_in_der_leeren_zone_bleibt(self):
        """Ein Hohlraum aus dem CAD (leere Zone) gehört dem Nutzer und wird nicht gefüllt."""
        a = aufgabe()
        g = a.gitter
        hohl = _block(a, (5, 6), (3, 4), (3, 4))
        leer = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        leer[3, 3, 5] = True
        feld = _feld(a, hohl)
        neu, n = fuelle_geschlossene_hohlraeume(feld, g, leer.ravel())
        assert n == 0 and np.array_equal(neu, feld)

    def test_graue_elemente_zaehlen_nach_der_schwelle(self):
        a = aufgabe()
        feld = _feld(a, [(5, 3, 3)])
        feld[(3 * a.gitter.nely + 3) * a.gitter.nelx + 5] = 0.3
        neu, n = fuelle_geschlossene_hohlraeume(feld, a.gitter, a.zonen.leer, schwelle=0.5)
        assert n == 1 and np.all(neu == 1.0)

    def test_ohne_hohlraum_aendert_sich_nichts(self):
        a = aufgabe()
        feld = np.random.default_rng(1).uniform(0.6, 1.0, a.gitter.nel)
        neu, n = fuelle_geschlossene_hohlraeume(feld, a.gitter, a.zonen.leer)
        assert n == 0 and np.array_equal(neu, feld)

    def test_falsche_form_wird_gemeldet(self):
        a = aufgabe()
        with pytest.raises(ValueError, match="Elemente"):
            fuelle_geschlossene_hohlraeume(np.ones(5), a.gitter, a.zonen.leer)


class TestImFertigenNetz:
    def test_das_netz_hat_keinen_hohlraum_mehr(self):
        a = aufgabe(reduktion=5.0)
        hohl = _block(a, (5, 6), (3, 4), (3, 4))
        ergebnis = fertiges_netz(_feld(a, hohl), a)
        assert ergebnis.netz.body_count == 1
        assert pruefe_netz(ergebnis.netz).in_ordnung or all(
            "Hohlr" not in m and "losen" not in m for m in pruefe_netz(ergebnis.netz).maengel
        )

    def test_die_warnung_nennt_die_zahl_der_gefuellten_elemente(self):
        a = aufgabe(reduktion=5.0)
        hohl = _block(a, (5, 6), (3, 4), (3, 4))
        # Ohne Rundung: Sonst glaettet sie das kleine Loch vor der Fuellung schon zu.
        ergebnis = fertiges_netz(_feld(a, hohl), a, feldglaettung_voxel=0.0)
        assert any("Hohlraum" in w and "8" in w for w in ergebnis.warnungen)

    def test_ohne_hohlraum_keine_warnung_dazu(self):
        a = aufgabe(reduktion=5.0)
        assert not any("Hohlraum" in w for w in fertiges_netz(np.ones(a.gitter.nel), a).warnungen)


class TestBefundBenenntRichtig:
    def _kasten(self, kante=10.0):
        return trimesh.creation.box(extents=(kante, kante, kante))

    def test_ein_hohlraum_ist_kein_loses_teil(self):
        aussen = self._kasten(10.0)
        innen = self._kasten(2.0)
        innen.invert()  # Schale nach innen: negatives Volumen, wie im Marching-Cubes-Netz
        befund = pruefe_netz(trimesh.util.concatenate([aussen, innen]))
        text = " ".join(befund.maengel)
        assert "losen" not in text
        assert "Hohlraum" in text or "Hohlräum" in text

    def test_ein_echtes_loses_stueck_heisst_weiter_so(self):
        a = self._kasten(10.0)
        b = self._kasten(2.0)
        b.apply_translation([30.0, 0.0, 0.0])
        befund = pruefe_netz(trimesh.util.concatenate([a, b]))
        assert any("losen Teilen" in m for m in befund.maengel)

    def test_ein_netz_aus_einem_koerper_ist_in_ordnung(self):
        assert pruefe_netz(self._kasten()).in_ordnung
