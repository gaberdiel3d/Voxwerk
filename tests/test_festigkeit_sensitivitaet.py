# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zur adjungierten Ableitung der Festigkeitsbedingung (M6, Schleife).

Konzept, "Festigkeit": "Sensitivitaet: je Lastfall eine adjungierte Loesung
`K lambda_k = -dG_k/du` mit derselben Faktorisierung;
`dG_k/drho_e = dG_k/drho_e (ueber rho_e^q) + lambda_k^T (dK/drho_e) u_k`."

**Die Ableitung hat zwei Teile, und beide sind leicht zu vergessen.** Die
Spannung haengt zweimal von der Dichte ab: unmittelbar ueber den Vorfaktor
`rho^q`, und mittelbar ueber das Verschiebungsfeld, das sich mit der
Steifigkeit aendert. Faellt einer der beiden Teile weg, stimmt der Gradient
trotzdem "fast" -- und der Lauf konvergiert langsam oder in die falsche
Richtung, ohne dass etwas offensichtlich kaputt ist.

Deshalb prueft dieser Test nicht nur die Summe, sondern auch jeden Teil
einzeln gegen einen Differenzenquotienten, bei dem der andere Teil
ausgeschaltet ist:

* **nur unmittelbar**: Das Verschiebungsfeld wird festgehalten, nur `rho^q`
  variiert. Der Differenzenquotient muss den unmittelbaren Teil treffen.
* **nur mittelbar**: Der Vorfaktor wird festgehalten, nur die Steifigkeit
  variiert. Dann muss der adjungierte Teil herauskommen.

**Warum die Dichten im Test von null wegbleiben.** `rho^q` mit `q = 0,5` hat
bei `rho = 0` eine unendliche Ableitung. Das Programm setzt sie dort auf null
(ein leeres Element traegt keine Spannung, und genau dafuer ist `q` da), aber
ein Differenzenquotient kann das nicht pruefen. Die Testfelder liegen deshalb
zwischen 0,3 und 1,0.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.problem import Gitter, Zonen
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Werkstoffprofil,
    steifigkeit,
)
from voxwerk.strength.bedingung import Festigkeitsbedingung
from voxwerk.strength.sensitivitaet import (
    SPANNUNGSEXPONENT,
    festigkeit_und_ableitung,
)

FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=55.0, Zt_MPa=25.0, Zc_MPa=40.0, S_MPa=20.0)
PROFIL = Werkstoffprofil(
    name="Pruefwert",
    steifigkeit=OrthotropeKennwerte(
        E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0
    ),
    festigkeit=FEST,
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
)
STRAFEXPONENT = 3.0
E_MIN = 1e-9


class Aufbau:
    """Ein kleiner Kragarm, klein genug fuer Differenzenquotienten je Element."""

    def __init__(self, nelx=4, nely=3, nelz=2, seed=2):
        self.gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
        nel = self.gitter.nel
        knoten = self.gitter.knotenkoordinaten()
        eingespannt = np.flatnonzero(knoten[:, 0] < 1e-9)
        self.gesperrt = self.gitter.freiheitsgrade(eingespannt)
        self.operator = FEOperator(self.gitter, steifigkeit(PROFIL.steifigkeit), self.gesperrt)
        kraft = np.zeros(self.gitter.ndof)
        spitze = np.flatnonzero(knoten[:, 0] > nelx * 1.0 - 1e-9)
        kraft[3 * spitze + 2] = -40.0 / spitze.size
        self.kraefte = [kraft]
        self.zonen = Zonen(
            aktiv=np.ones(nel, dtype=bool),
            fest=np.zeros(nel, dtype=bool),
            leer=np.zeros(nel, dtype=bool),
        )
        rng = np.random.default_rng(seed)
        self.dichte = rng.uniform(0.3, 1.0, size=nel)

    def bedingungen(self, ausgenommen=None):
        aus = np.zeros(self.gitter.nel, dtype=bool) if ausgenommen is None else ausgenommen
        return [
            Festigkeitsbedingung(zonen=self.zonen, ausgenommen=aus, profil=PROFIL)
            for _ in self.kraefte
        ]

    def werte(self, dichte, bedingungen, **mehr):
        return festigkeit_und_ableitung(
            self.operator,
            dichte,
            self.kraefte,
            bedingungen,
            e_min=E_MIN,
            strafexponent=STRAFEXPONENT,
            nachfuehren=False,
            **mehr,
        )


class TestDerGesamtgradient:
    """Der Pflichtteil: beide Anteile zusammen gegen den Differenzenquotienten."""

    def test_der_gradient_stimmt_mit_dem_differenzenquotienten(self):
        a = Aufbau()
        bed = a.bedingungen()
        werte, ableitungen = a.werte(a.dichte, bed)
        genau = ableitungen[0]

        h = 1e-7
        gemessen = np.zeros(a.gitter.nel)
        for e in range(a.gitter.nel):
            vor, zurueck = a.dichte.copy(), a.dichte.copy()
            vor[e] += h
            zurueck[e] -= h
            g_vor = a.werte(vor, bed)[0][0].wert
            g_zurueck = a.werte(zurueck, bed)[0][0].wert
            gemessen[e] = (g_vor - g_zurueck) / (2.0 * h)

        skala = max(np.abs(gemessen).max(), 1e-30)
        assert np.abs(genau - gemessen).max() / skala < 1e-5, (
            f"größte Abweichung {np.abs(genau - gemessen).max():.3e} bei Skala {skala:.3e}"
        )
        assert werte[0].wert > 0.0

    def test_das_vorzeichen_ist_plausibel(self):
        """Mehr Material senkt die Beanspruchung -- im Mittel ist der Gradient
        negativ. Das ist kein Beweis, aber ein falsches Gesamtvorzeichen faellt
        damit sofort auf."""
        a = Aufbau()
        _werte, ableitungen = a.werte(a.dichte, a.bedingungen())
        assert ableitungen[0].mean() < 0.0


class TestDieBeidenAnteileEinzeln:
    """Jeder Anteil fuer sich -- ein fehlender faellt in der Summe kaum auf."""

    def test_nur_der_unmittelbare_anteil(self):
        """Verschiebungsfeld festgehalten, nur `rho^q` variiert."""
        a = Aufbau()
        bed = a.bedingungen()
        _w, nur_unmittelbar = a.werte(a.dichte, bed, nur="unmittelbar")

        # Differenzenquotient mit festgehaltenem u: dazu wird das
        # Verschiebungsfeld der ungestoerten Dichte vorgegeben.
        skalierung = simp_skalierung(a.dichte, e_min=E_MIN, strafexponent=STRAFEXPONENT)
        u = a.operator.loese(skalierung, a.kraefte[0])
        h = 1e-7
        gemessen = np.zeros(a.gitter.nel)
        for e in range(a.gitter.nel):
            werte = []
            for vorzeichen in (+1.0, -1.0):
                rho = a.dichte.copy()
                rho[e] += vorzeichen * h
                _w2, _ab = festigkeit_und_ableitung(
                    a.operator,
                    rho,
                    a.kraefte,
                    bed,
                    e_min=E_MIN,
                    strafexponent=STRAFEXPONENT,
                    nachfuehren=False,
                    loesungen=[u],
                )
                werte.append(_w2[0].wert)
            gemessen[e] = (werte[0] - werte[1]) / (2.0 * h)
        skala = max(np.abs(gemessen).max(), 1e-30)
        assert np.abs(nur_unmittelbar[0] - gemessen).max() / skala < 1e-5

    def test_nur_der_mittelbare_anteil(self):
        """Der adjungierte Teil, gegen die Differenz der Gesamtableitung.

        `gesamt - unmittelbar` muss der adjungierte Anteil sein; stimmt das
        nicht, rechnet eine der drei Wege etwas anderes.
        """
        a = Aufbau()
        bed = a.bedingungen()
        _w, gesamt = a.werte(a.dichte, bed)
        _w, unmittelbar = a.werte(a.dichte, bed, nur="unmittelbar")
        _w, mittelbar = a.werte(a.dichte, bed, nur="mittelbar")
        assert np.allclose(gesamt[0], unmittelbar[0] + mittelbar[0], rtol=1e-12)

    def test_beide_anteile_tragen_nennenswert_bei(self):
        """Waere einer verschwindend, wuerde der Gesamttest einen Fehler darin
        nicht finden -- dann waere dieser Pruefkoerper untauglich."""
        a = Aufbau()
        bed = a.bedingungen()
        _w, unmittelbar = a.werte(a.dichte, bed, nur="unmittelbar")
        _w, mittelbar = a.werte(a.dichte, bed, nur="mittelbar")
        gross = max(np.abs(unmittelbar[0]).max(), np.abs(mittelbar[0]).max())
        assert np.abs(unmittelbar[0]).max() > 0.01 * gross
        assert np.abs(mittelbar[0]).max() > 0.01 * gross


class TestMehrereLastfaelle:
    """Konzept: "je Lastfall eine adjungierte Loesung"."""

    def test_jeder_lastfall_bekommt_seinen_eigenen_wert_und_gradienten(self):
        a = Aufbau()
        zweite = np.zeros(a.gitter.ndof)
        knoten = a.gitter.knotenkoordinaten()
        spitze = np.flatnonzero(knoten[:, 0] > 4.0 - 1e-9)
        zweite[3 * spitze + 1] = -80.0 / spitze.size
        a.kraefte.append(zweite)
        bed = a.bedingungen()
        werte, ableitungen = a.werte(a.dichte, bed)
        assert len(werte) == 2 and len(ableitungen) == 2
        assert werte[0].wert != pytest.approx(werte[1].wert)
        assert not np.allclose(ableitungen[0], ableitungen[1])

    def test_der_gradient_des_zweiten_lastfalls_stimmt_auch(self):
        a = Aufbau()
        zweite = np.zeros(a.gitter.ndof)
        knoten = a.gitter.knotenkoordinaten()
        spitze = np.flatnonzero(knoten[:, 0] > 4.0 - 1e-9)
        zweite[3 * spitze + 1] = -80.0 / spitze.size
        a.kraefte.append(zweite)
        bed = a.bedingungen()
        genau = a.werte(a.dichte, bed)[1][1]

        h = 1e-7
        gemessen = np.zeros(a.gitter.nel)
        for e in range(a.gitter.nel):
            vor, zurueck = a.dichte.copy(), a.dichte.copy()
            vor[e] += h
            zurueck[e] -= h
            gemessen[e] = (a.werte(vor, bed)[0][1].wert - a.werte(zurueck, bed)[0][1].wert) / (
                2.0 * h
            )
        skala = max(np.abs(gemessen).max(), 1e-30)
        assert np.abs(genau - gemessen).max() / skala < 1e-5


class TestAusgenommeneZonen:
    def test_ein_ausgenommenes_element_hat_trotzdem_einen_gradienten(self):
        """Es wird nicht **bewertet**, traegt aber zur Steifigkeit bei -- und
        damit ueber das Verschiebungsfeld zur Beanspruchung der anderen.

        Dieser Unterschied ist leicht zu verwechseln: Die Ausnahme gilt fuer
        die Bewertung, nicht fuer die Physik.
        """
        a = Aufbau()
        aus = np.zeros(a.gitter.nel, dtype=bool)
        aus[:4] = True
        bed = a.bedingungen(ausgenommen=aus)
        _w, ableitungen = a.werte(a.dichte, bed)
        assert np.abs(ableitungen[0][:4]).max() > 0.0


class TestFehlerbehandlung:
    def test_eine_falsche_dichtelaenge_wird_abgelehnt(self):
        a = Aufbau()
        with pytest.raises(ValueError, match="Element"):
            a.werte(np.ones(5), a.bedingungen())

    def test_eine_falsche_zahl_von_bedingungen_wird_abgelehnt(self):
        a = Aufbau()
        with pytest.raises(ValueError, match="Lastfall|Bedingung"):
            a.werte(a.dichte, a.bedingungen() * 2)

    def test_ein_unbekannter_anteil_wird_abgelehnt(self):
        a = Aufbau()
        with pytest.raises(ValueError, match="nur"):
            a.werte(a.dichte, a.bedingungen(), nur="irgendwas")

    def test_der_spannungsexponent_steht_im_konzept(self):
        assert SPANNUNGSEXPONENT == 0.5
