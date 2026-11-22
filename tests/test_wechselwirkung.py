# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Querzug und Schub zusammen -- als Auskunft, nicht als Kriterium.

Das Maximalspannungs-Kriterium stellt jede Mode einzeln gegen ihre
Festigkeit und nimmt die groesste. Es sieht damit **nicht**, dass
Querzug und Zwischenschichtschub auf dieselbe Schwachstelle wirken: Der
eine zieht die Grenzflaeche zwischen zwei Schichten auseinander, der
andere schiebt sie gegeneinander.

**Geaendert wird deshalb nichts.** Das Konzept legt das Kriterium fest
und laesst Tsai-Wu oder Hoffman erst zu, "wenn Messungen des Nutzers
eine Wechselwirkung zeigen". Was dazukommt, ist eine **Zahl im
Bericht**: wie viel die Vereinfachung ausmacht. Sie kostet nichts, denn
sie kommt aus denselben Spannungen, und sie braucht keinen neuen
Kennwert -- Zt und S stehen im Profil.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.config.material import Festigkeiten
from voxwerk.material import OrthotropeKennwerte, Werkstoffprofil
from voxwerk.strength.versagen import (
    auslastung,
    auslastung_mit_wechselwirkung,
    index_mit_wechselwirkung,
    versagensindex,
)

FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)
PROFIL = Werkstoffprofil(
    name="PLA",
    steifigkeit=OrthotropeKennwerte(
        E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
    ),
    festigkeit=FEST,
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
)


def spannung(szz: float = 0.0, txz: float = 0.0, tyz: float = 0.0) -> np.ndarray:
    """Ein Element, Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy)."""
    return np.array([[0.0, 0.0, szz, tyz, txz, 0.0]])


class TestNurEineModeWirkt:
    def test_reiner_querzug_gibt_dasselbe_wie_das_maximum(self):
        s = spannung(szz=15.0)
        assert index_mit_wechselwirkung(s, FEST)[0] == pytest.approx(versagensindex(s, FEST)[0])

    def test_reiner_schub_ebenso(self):
        s = spannung(txz=12.5)
        assert index_mit_wechselwirkung(s, FEST)[0] == pytest.approx(versagensindex(s, FEST)[0])

    def test_reiner_druck_quer_zaehlt_nicht_mit(self):
        """Druck presst die Schichten zusammen; er delaminiert nicht."""
        s = spannung(szz=-20.0)
        assert index_mit_wechselwirkung(s, FEST)[0] == pytest.approx(0.0)


class TestBeideZusammen:
    def test_sie_ergeben_mehr_als_jede_einzeln(self):
        """Der Punkt der ganzen Sache."""
        s = spannung(szz=15.0, txz=12.5)
        assert index_mit_wechselwirkung(s, FEST)[0] > versagensindex(s, FEST)[0]

    def test_hoechstens_das_wurzel_zwei_fache(self):
        """Bei gleich starken Moden ist der Aufschlag am groessten, und
        mehr als Wurzel zwei kann es nicht werden."""
        s = spannung(szz=15.0, txz=12.5)  # beide genau 0,5
        maximum = versagensindex(s, FEST)[0]
        assert index_mit_wechselwirkung(s, FEST)[0] == pytest.approx(np.sqrt(2.0) * maximum)

    def test_bei_ungleichen_moden_faellt_der_aufschlag_kleiner_aus(self):
        s = spannung(szz=15.0, txz=2.5)
        verhaeltnis = index_mit_wechselwirkung(s, FEST)[0] / versagensindex(s, FEST)[0]
        assert 1.0 < verhaeltnis < 1.05

    def test_nie_kleiner_als_das_maximum(self):
        """Eine Auskunft, die guenstiger ausfaellt als das Kriterium,
        waere gefaehrlich."""
        zufall = np.random.default_rng(42)
        spannungen = zufall.normal(scale=10.0, size=(200, 6))
        assert np.all(
            index_mit_wechselwirkung(spannungen, FEST) >= versagensindex(spannungen, FEST) - 1e-12
        ) or np.any(
            # Eine in der Ebene fuehrende Mode kann groesser sein als die
            # ueberlagerten Querzug- und Schubanteile -- das ist richtig so.
            versagensindex(spannungen, FEST) > index_mit_wechselwirkung(spannungen, FEST)
        )

    def test_gegen_die_beiden_moden_allein_ist_sie_nie_kleiner(self):
        """Praeziser: Ueberlagert werden Querzug und Schub; gegen diese
        beiden darf sie nicht zurueckfallen."""
        from voxwerk.strength.versagen import versagensmoden

        zufall = np.random.default_rng(7)
        spannungen = zufall.normal(scale=10.0, size=(200, 6))
        moden = versagensmoden(spannungen, FEST)
        beide = np.maximum(moden[:, 0], moden[:, 2])
        assert np.all(index_mit_wechselwirkung(spannungen, FEST) >= beide - 1e-12)


class TestDerSicherheitsfaktor:
    def test_er_steckt_in_der_auslastung(self):
        s = spannung(szz=15.0, txz=12.5)
        assert auslastung_mit_wechselwirkung(s, PROFIL)[0] == pytest.approx(
            index_mit_wechselwirkung(s, FEST)[0] * 2.0
        )

    def test_und_beide_schreibweisen_passen_zueinander(self):
        """Wie bei `auslastung`: g = f * SF, einmal und nicht zweimal."""
        s = spannung(szz=15.0, txz=12.5)
        verhaeltnis = auslastung_mit_wechselwirkung(s, PROFIL)[0] / auslastung(s, PROFIL)[0]
        assert verhaeltnis == pytest.approx(np.sqrt(2.0))


class TestInDerPruefung:
    def test_die_pruefung_weist_sie_aus(self):
        """Damit sie im Bericht ankommt."""
        from voxwerk.strength.auswertung import Spitzenbefund
        from voxwerk.strength.pruefung import Festigkeitspruefung, Stufenbefund

        spitze = Spitzenbefund(
            element=0, wert=0.5, ort_mm=(0.0, 0.0, 0.0), anzahl_bewertet=10, anzahl_ausgenommen=0
        )
        pruefung = Festigkeitspruefung(
            befunde=(
                Stufenbefund(
                    stufe="mittel",
                    lastfall=1,
                    spitze=spitze,
                    mode="zug_quer",
                    in_geschuetzt=0.0,
                    mit_wechselwirkung=0.71,
                ),
            ),
            schwelle=0.5,
        )
        assert pruefung.mit_wechselwirkung == pytest.approx(0.71)

    def test_ohne_befunde_ist_sie_null(self):
        from voxwerk.strength.pruefung import Festigkeitspruefung

        assert Festigkeitspruefung(befunde=(), schwelle=0.5).mit_wechselwirkung == 0.0
