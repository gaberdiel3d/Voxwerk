# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Nachweisnetz folgt nicht mehr der Voxelkante.

`ELEMENTFAKTOR = 1.0` setzte die Tetraedergröße gleich der Voxelkante.
Die Begründung der Konstanten trug das nicht: "2 mm und 1,5 mm geben
21,86 und 21,90 N·mm -- 0,2 Prozent auseinander. Die Voxelkante genügt
also; feiner kostet nur Zeit." Das ist eine Aussage über eine
**Obergrenze**, aus der eine Kopplung geworden war.

Nachgemessen am Bauteil aus `examples` (Netzkonvergenz am selben STL,
diesmal mit **Festigkeitsindex**, den die alte Messung nicht geprüft
hatte):

| Elementgröße | Zeit | Nachgiebigkeit | Auslastung |
|---|---|---|---|
| 1,00 mm | 1.033 s | **Speicher erschöpft** | -- |
| 1,25 mm | 450 s | **Speicher erschöpft** | -- |
| 1,50 mm | 4.902 s | 8,0030 | 0,03801 |
| 2,00 mm | 841 s | 8,0207 (+0,22 %) | 0,03804 (+0,09 %) |
| 3,00 mm | 405 s | 8,0120 (+0,11 %) | 0,03791 (-0,27 %) |
| 4,00 mm | 387 s | 8,0191 (+0,20 %) | 0,03791 (-0,25 %) |

Zwei Dinge folgen daraus:

1. Die Genauigkeit ist von 1,5 bis 4 mm flach -- feiner bringt nichts.
2. Bei 1 mm ist der Nachweis **nicht durchführbar**: `skfem.solve`
   nimmt SuperLU, also eine direkte Zerlegung, und die sprengt mit
   24 GB RAM den Speicher. Ein 1-mm-Lauf wäre heute nach drei Stunden
   genau hier gescheitert.

Das ist deshalb keine Optimierung, sondern eine Fehlerbehebung.
"""

from __future__ import annotations

import pytest

from voxwerk.validation.am_netz import (
    NACHWEIS_MINDESTKANTE_MM,
    nachweisnetzgroesse,
)


class TestDieGroesseFolgtNichtMehrDemGitter:
    def test_ein_feines_gitter_bekommt_die_mindestkante(self):
        """Der Fall, der heute am Speicher scheitert."""
        assert nachweisnetzgroesse(1.0) == pytest.approx(NACHWEIS_MINDESTKANTE_MM)

    def test_ein_sehr_feines_gitter_ebenso(self):
        assert nachweisnetzgroesse(0.3) == pytest.approx(NACHWEIS_MINDESTKANTE_MM)

    def test_ein_grobes_gitter_gibt_den_ton_an(self):
        """Gröber als das Entwurfsgitter zu rechnen hätte keinen Sinn.

        Was das Voxelmodell nicht auflöst, steht auch im Netz nicht --
        feiner nachzurechnen als der Entwurf ist, misst Glättung.
        """
        assert nachweisnetzgroesse(5.0) == pytest.approx(5.0)

    def test_genau_auf_der_mindestkante(self):
        assert nachweisnetzgroesse(NACHWEIS_MINDESTKANTE_MM) == pytest.approx(
            NACHWEIS_MINDESTKANTE_MM
        )

    def test_eine_unbrauchbare_voxelkante_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Voxelkante"):
            nachweisnetzgroesse(0.0)
        with pytest.raises(ValueError, match="Voxelkante"):
            nachweisnetzgroesse(-1.0)

    def test_eine_eigene_mindestkante_laesst_sich_setzen(self):
        assert nachweisnetzgroesse(1.0, mindestkante_mm=1.5) == pytest.approx(1.5)


class TestDieMessungStehtHinterDerKonstanten:
    def test_die_mindestkante_liegt_im_gemessenen_bereich(self):
        """Zwischen 1,5 mm (gerade noch rechenbar) und 4 mm (gemessen flach)."""
        assert 1.5 <= NACHWEIS_MINDESTKANTE_MM <= 4.0

    def test_sie_liegt_ueber_der_speichergrenze(self):
        """1,25 mm ist am Speicher gescheitert -- darunter darf es nicht gehen."""
        assert NACHWEIS_MINDESTKANTE_MM > 1.25


class TestDerElementfaktorIstFort:
    def test_die_alte_kopplung_gibt_es_nicht_mehr(self):
        """Sonst rutscht sie beim naechsten Umbau zurueck."""
        import voxwerk.validation.am_netz as modul

        assert not hasattr(modul, "ELEMENTFAKTOR"), (
            "ELEMENTFAKTOR koppelte das Nachweisnetz an die Voxelkante und "
            "machte den Nachweis bei 1 mm unberechenbar."
        )

    def test_der_quelltext_leitet_die_groesse_nicht_aus_h_ab(self):
        import inspect

        import voxwerk.validation.am_netz as modul

        quelle = inspect.getsource(modul)
        assert "elementfaktor * h" not in quelle
