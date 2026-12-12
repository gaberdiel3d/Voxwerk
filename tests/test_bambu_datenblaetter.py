# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Unabhängige Referenzwerte aus den acht gelieferten Bambu-Datenblättern."""

from dataclasses import astuple

import numpy as np
import pytest

from voxwerk.config.lesen import mitgelieferte_profile
from voxwerk.config.material import lies_profil, schreibe_profil
from voxwerk.material.orthotrop import steifigkeit

# Dichte g/cm³, E1/E3, Xt/Zt; danach Dehnung, Biegemodul,
# Biegefestigkeit (je XY/Z), Charpy gekerbt XY, ungekerbt XY/Z.
WERTE = [
    ("pa6_gf", 1.14, 2850, 1950, 75, 27, (3.9, 2.3, 3670, 2300, 120, 51, 7.2, 27.2, 4.1)),
    ("pet_cf", 1.29, 4730, 2160, 74, 35, (4.5, 2.4, 5320, 2210, 131, 49, 8.6, 36, 4.5)),
    ("abs_gf", 1.08, 3160, 2250, 36, 29, (6.3, 2.3, 2860, 1970, 68, 46, 4.2, 14.5, 5.3)),
    ("pa6_cf", 1.09, 4430, 2170, 102, 48, (5.8, 3.7, 5460, 2240, 151, 80, 13.4, 40.3, 15.5)),
    ("paht_cf", 1.06, 3860, 2180, 92, 47, (8.4, 4.1, 4230, 1820, 125, 61, 22.8, 57.5, 13.3)),
    ("pla_cf", 1.22, 2790, 2160, 38, 26, (8.4, 3.6, 3950, 2260, 89, 49, 7.6, 23.2, None)),
    ("petg_cf", 1.25, 2460, 1340, 35, 29, (10.4, 4.7, 2910, 1560, 70, 48, 15.7, 41.2, 10.7)),
    ("ppa_cf", 1.25, 11800, 4300, 168, 57, (3.2, 0.9, 9860, 3240, 208, 63, 6.5, 41.7, 4.3)),
]


@pytest.mark.parametrize("kennung,rho,e1,e3,xt,zt,zusatz", WERTE)
def test_datenblatt_zuordnung_und_annahmen(kennung, rho, e1, e3, xt, zt, zusatz, tmp_path):
    profil = lies_profil(mitgelieferte_profile() / f"bambu_{kennung}.yaml")
    assert profil.hersteller == "Bambu"
    assert profil.dichte_t_mm3 * 1e9 == pytest.approx(rho)
    assert profil.masse_t(1000) * 1e6 == pytest.approx(rho)
    assert (profil.steifigkeit.E1_MPa, profil.steifigkeit.E3_MPa) == (e1, e3)
    assert (profil.festigkeit.Xt_MPa, profil.festigkeit.Zt_MPa) == (xt, zt)
    assert astuple(profil.datenblatt) == zusatz
    erwartet = {"G13_MPa", "Xc_MPa", "Zc_MPa", "S_MPa"}
    if kennung != "ppa_cf":
        erwartet |= {"nu12", "nu13"}
    else:
        assert "vorläufig" in profil.name
        assert "Nutzerwunsch" in profil.probenprofil
        assert profil.steifigkeit.nu12 == profil.steifigkeit.nu13 == 0.35
    assert set(profil.angenommen) == erwartet
    assert profil.datenqualitaet == 1
    for stufe in ("niedrig", "mittel", "hoch"):
        matrix = steifigkeit(profil.mit_streuung(stufe).steifigkeit)
        np.testing.assert_allclose(matrix, matrix.T, atol=1e-10)
        assert np.linalg.eigvalsh(matrix).min() > 0
    ziel = schreibe_profil(tmp_path / "profil.yaml", profil)
    assert lies_profil(ziel) == profil
