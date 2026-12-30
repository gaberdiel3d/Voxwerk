# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Startwert der Voxelkante überschreitet den freien Speicher nicht (14.11.2026).

Anlass: Mit der Empfehlung d/4 startet ein neuer Entwurf bei 1,8 mm Mindestdurchmesser mit 0,45 mm.
Am x-Achse-Bauteil (202 x 27 x 22 mm) wären das 1,3 Millionen Elemente: nach der Speicherschätzung
(`optimize/speichergrenze.py`, [A]) 21 GB für die Optimierung, also Abbruch vor dem Lauf. Der alte
Startwert 0,6 mm brauchte 8,9 GB. Der Startwert wird deshalb nach unten durch den Speicher begrenzt.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from voxwerk.optimize.speichergrenze import (
    groesste_elementzahl,
    pruefe_speicher,
)
from voxwerk.ui.entwurf import entwurf_aus_modell, voxelgroesse_fuer

X_ACHSE = np.array([202.0, 27.0, 22.0])


class TestGroessteElementzahl:
    @pytest.mark.parametrize("frei", [15.0, 24.0, 60.0])
    def test_an_der_grenze_ist_es_ok_und_eins_darueber_nicht(self, frei):
        n = groesste_elementzahl(frei)
        assert not pruefe_speicher(n, frei).abbruch
        assert pruefe_speicher(n + 1, frei).abbruch

    def test_mehr_freier_speicher_erlaubt_mehr_elemente(self):
        """Ohne Sprung nach unten: Bis zum 30.12.2026 galten bei 12 GB frei 3,0 Millionen Elemente
        und bei 12,4 GB nur 0,2, weil ab da der Nachweis mitzählte."""
        zahlen = [groesste_elementzahl(g / 10.0) for g in range(10, 400, 2)]
        assert all(b > a for a, b in zip(zahlen, zahlen[1:], strict=False))

    def test_ohne_jeden_speicher_ist_es_null(self):
        assert groesste_elementzahl(0.0) == 0

    def test_unbrauchbare_werte_werden_gemeldet(self):
        with pytest.raises(ValueError, match="Speicher"):
            groesste_elementzahl(-1.0)
        with pytest.raises(ValueError, match="Speicher"):
            groesste_elementzahl(float("nan"))


class TestVoxelgroesseFuer:
    def test_ohne_angabe_zum_speicher_gilt_die_empfehlung(self):
        assert voxelgroesse_fuer(X_ACHSE, 1.8) == pytest.approx(0.45)

    def test_bei_reichlich_speicher_bleibt_es_bei_der_empfehlung(self):
        assert voxelgroesse_fuer(X_ACHSE, 1.8, verfuegbar_gb=1000.0) == pytest.approx(0.45)

    def test_bei_knappem_speicher_wird_der_startwert_groeber(self):
        h = voxelgroesse_fuer(X_ACHSE, 1.8, verfuegbar_gb=4.0)
        assert h > 0.45
        nel = int(np.prod(X_ACHSE / h))
        assert not pruefe_speicher(nel, 4.0).abbruch

    def test_der_nachweis_macht_den_startwert_nicht_groeber(self):
        """Unter 2 mm Voxelkante hängt sein Netz nicht an ihr; gröbere Voxel sparten dort nichts."""
        assert voxelgroesse_fuer(X_ACHSE, 1.8, verfuegbar_gb=13.0) == pytest.approx(0.45)

    def test_der_gewaehlte_wert_ist_die_feinste_kante_die_noch_passt(self):
        h = voxelgroesse_fuer(X_ACHSE, 1.8, verfuegbar_gb=4.0)
        nel_feiner = int(np.prod(X_ACHSE / (h * 0.98)))
        assert pruefe_speicher(nel_feiner, 4.0).abbruch

    def test_der_speicher_macht_die_kante_nie_groeber_als_die_rechenuntergrenze(self):
        """Bei sehr knappem Speicher darf der Startwert nicht über d/3 steigen: Sonst höbe die
        Rechenuntergrenze (3 Voxel) den Mindestdurchmesser des Nutzers an. Der alte Startwert d/3
        ist die Obergrenze; reicht auch der Speicher dafür nicht, sagt es der Begrenzer vor dem
        Lauf."""
        h = voxelgroesse_fuer(X_ACHSE, 1.8, verfuegbar_gb=2.0)
        assert h == pytest.approx(1.8 / 3.0)
        assert voxelgroesse_fuer(X_ACHSE, 1.8, verfuegbar_gb=0.0) == pytest.approx(0.45)

    def test_der_speicher_macht_die_kante_nie_feiner_als_die_empfehlung(self):
        # kleines Teil, viel Speicher: die Empfehlung d/4 bleibt die Untergrenze der Kante
        h = voxelgroesse_fuer(np.array([20.0, 20.0, 20.0]), 1.8, verfuegbar_gb=24.0)
        assert h == pytest.approx(0.45)

    def test_die_duennste_richtung_bleibt_eine_obere_schranke(self):
        # ein Blech: dünnste Richtung / 8 bindet, auch bei knappem Speicher nicht gröber
        blech = np.array([200.0, 200.0, 2.0])
        ohne = voxelgroesse_fuer(blech, 1.8)
        assert ohne == pytest.approx(0.25)
        assert voxelgroesse_fuer(blech, 1.8, verfuegbar_gb=24.0) >= ohne


class TestImEntwurf:
    @pytest.fixture
    def grosses_modell(self, tmp_path: Path) -> Path:
        import trimesh

        pfad = tmp_path / "gross.stl"
        trimesh.creation.box(extents=(202.0, 27.0, 22.0)).export(pfad)
        return pfad

    def _baue(self, modell, **kw):
        from voxwerk.config.lesen import profilquellen

        return entwurf_aus_modell(modell, quellen=profilquellen(None), einheit="mm", **kw)

    def test_ohne_angabe_gilt_die_empfehlung_und_es_gibt_keine_speicherwarnung(
        self, grosses_modell
    ):
        k = self._baue(grosses_modell)
        assert k.voxelgroesse_mm == pytest.approx(0.45)
        assert not any("Speicher" in w for w in k.warnungen)

    def test_bei_knappem_speicher_startet_der_entwurf_groeber_und_sagt_warum(self, grosses_modell):
        k = self._baue(grosses_modell, verfuegbar_gb=4.0)
        assert k.voxelgroesse_mm > 0.45
        text = " ".join(k.warnungen)
        assert "Speicher" in text and "0.45" in text

    def test_bei_reichlich_speicher_keine_warnung(self, grosses_modell):
        k = self._baue(grosses_modell, verfuegbar_gb=1000.0)
        assert k.voxelgroesse_mm == pytest.approx(0.45)
        assert not any("Speicher" in w for w in k.warnungen)
