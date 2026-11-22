# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zur Festigkeitsbedingung G_k (M6, Schleife).

Konzept, "Festigkeit": "Je Lastfall k gilt eine Bedingung
`G_k = c_k * (Summe_e Summe_m g_e,m^P)^(1/P) <= 1` mit P = 8 ueber alle
aktiven Elemente ausserhalb der Lasteinleitungszonen; g ist Spannung durch
zulaessige Festigkeit (mittlerer Materialwert geteilt durch den
Sicherheitsfaktor). c_k ist die adaptive Normierung nach Le et al. (2010): Sie
wird je Iteration gedaempft (alpha = 0,5) so nachgefuehrt, dass G_k dem
Maximum entspricht [L]. In der Ableitung gilt c_k als Konstante [L]."

**Warum eine P-Norm und nicht das Maximum.** Das Maximum ueber Zehntausende
Elemente hat an jeder Stelle, an der zwei Elemente gleichauf liegen, einen
Knick -- und seine Ableitung ist null in allen Elementen bis auf eines. Der
Optimierer saehe damit fast nichts. Die P-Norm verteilt die Empfindlichkeit
und ist ueberall differenzierbar. Dafuer ist sie **groesser** als das Maximum,
und genau das holt die Normierung `c_k` wieder herein.

**Warum `c_k` in der Ableitung eine Konstante ist.** Das Konzept schreibt es
vor, und der Grund steht bei Le et al.: Wuerde man `c_k` mitdifferenzieren,
haenge die Ableitung an der Vorgeschichte des Laufs (die Daempfung macht
`c_k` zu einem Mittel ueber vorige Iterationen). Der Differenzenquotient in
den Tests haelt `c_k` deshalb ausdruecklich fest -- sonst messen Test und
Rechnung verschiedene Dinge.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.problem import Zonen
from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
from voxwerk.strength.bedingung import (
    DAEMPFUNG,
    P_NORM,
    Festigkeitsbedingung,
)
from voxwerk.strength.geglaettet import geglaettete_auslastung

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


def zonen(nel: int, fest: int = 0) -> Zonen:
    maske = np.zeros(nel, dtype=bool)
    if fest:
        maske[:fest] = True
    return Zonen(aktiv=~maske, fest=maske, leer=np.zeros(nel, dtype=bool))


def bedingung(nel: int, ausgenommen: np.ndarray | None = None, **mehr) -> Festigkeitsbedingung:
    return Festigkeitsbedingung(
        zonen=zonen(nel),
        ausgenommen=(np.zeros(nel, dtype=bool) if ausgenommen is None else ausgenommen),
        profil=PROFIL,
        **mehr,
    )


def spannungsfeld(nel: int, szz: np.ndarray | float) -> np.ndarray:
    """Ein Feld mit reinem Querzug je Element -- damit ist `g` von Hand bekannt."""
    s = np.zeros((nel, 6))
    s[:, 2] = szz
    return s


class TestDieNormIstGroesserAlsDasMaximum:
    """Die Eigenschaft, auf der die ganze Konstruktion beruht."""

    def test_die_p_norm_liegt_nie_unter_dem_maximum(self):
        b = bedingung(50)
        s = spannungsfeld(50, np.linspace(1.0, 12.0, 50))
        wert = b.auswerten(s, nachfuehren=False)
        assert wert.pnorm >= wert.hoechste - 1e-12

    def test_bei_einem_einzigen_element_sind_sie_gleich(self):
        """Dann ist die Summe ein einziger Term, und die Norm ist exakt das
        Maximum -- die Normierung muss hier 1 ergeben."""
        b = bedingung(1)
        wert = b.auswerten(spannungsfeld(1, 10.0), nachfuehren=False)
        assert wert.pnorm == pytest.approx(wert.hoechste)

    def test_je_groesser_p_desto_naeher_am_maximum(self):
        s = spannungsfeld(40, np.linspace(1.0, 10.0, 40))
        abstaende = []
        for p in (2, 4, 8, 16):
            wert = bedingung(40, p=p).auswerten(s, nachfuehren=False)
            abstaende.append(wert.pnorm / wert.hoechste)
        assert abstaende == sorted(abstaende, reverse=True)
        assert abstaende[-1] < abstaende[0]

    def test_der_startwert_von_p_steht_im_konzept(self):
        assert P_NORM == 8
        assert DAEMPFUNG == 0.5


class TestAdaptiveNormierung:
    """`c_k` wird gedaempft so nachgefuehrt, dass `G_k` dem Maximum entspricht."""

    def test_am_anfang_ist_die_normierung_eins(self):
        """Vor der ersten Iteration gibt es keine Vorgeschichte."""
        assert bedingung(10).normierung == 1.0

    def test_ein_schritt_geht_die_halbe_strecke(self):
        """Daempfung 0,5: `c_neu = 0,5 * (max/pnorm) + 0,5 * c_alt`."""
        b = bedingung(30)
        s = spannungsfeld(30, np.linspace(1.0, 10.0, 30))
        ohne = b.auswerten(s, nachfuehren=False)
        ziel = ohne.hoechste / ohne.pnorm
        b.auswerten(s, nachfuehren=True)
        assert b.normierung == pytest.approx(0.5 * ziel + 0.5 * 1.0)

    def test_wiederholtes_nachfuehren_laeuft_gegen_das_verhaeltnis(self):
        """Nach genug Iterationen gilt `G = max` -- das ist der Zweck."""
        b = bedingung(30)
        s = spannungsfeld(30, np.linspace(1.0, 10.0, 30))
        for _ in range(40):
            wert = b.auswerten(s, nachfuehren=True)
        assert wert.wert == pytest.approx(wert.hoechste, rel=1e-6)

    def test_die_daempfung_laesst_sich_setzen(self):
        b = bedingung(20, daempfung=1.0)
        s = spannungsfeld(20, np.linspace(1.0, 5.0, 20))
        ohne = b.auswerten(s, nachfuehren=False)
        b.auswerten(s, nachfuehren=True)
        assert b.normierung == pytest.approx(ohne.hoechste / ohne.pnorm)

    def test_ohne_nachfuehren_bleibt_die_normierung_stehen(self):
        """Der Test-Modus: Sonst waere kein Differenzenquotient moeglich."""
        b = bedingung(10)
        s = spannungsfeld(10, 5.0)
        for _ in range(5):
            b.auswerten(s, nachfuehren=False)
        assert b.normierung == 1.0


class TestWelcheElementeZaehlen:
    """Konzept: "ueber alle aktiven Elemente ausserhalb der
    Lasteinleitungszonen"."""

    def test_ausgenommene_elemente_gehen_nicht_ein(self):
        nel = 20
        aus = np.zeros(nel, dtype=bool)
        aus[:10] = True
        s = spannungsfeld(nel, 1.0)
        s[:10, 2] = 1000.0  # in der ausgenommenen Haelfte riesig
        wert = bedingung(nel, ausgenommen=aus).auswerten(s, nachfuehren=False)
        ohne = bedingung(10).auswerten(spannungsfeld(10, 1.0), nachfuehren=False)
        assert wert.pnorm == pytest.approx(ohne.pnorm)

    def test_geschuetzte_zonen_gehen_nicht_ein(self):
        """Sie sind nicht aktiv, also stehen sie ohnehin ausserhalb -- dieselbe
        Festlegung wie im Nachweisschritt."""
        nel = 20
        s = spannungsfeld(nel, 1.0)
        s[:5, 2] = 500.0
        b = Festigkeitsbedingung(
            zonen=zonen(nel, fest=5),
            ausgenommen=np.zeros(nel, dtype=bool),
            profil=PROFIL,
        )
        wert = b.auswerten(s, nachfuehren=False)
        ohne = bedingung(15).auswerten(spannungsfeld(15, 1.0), nachfuehren=False)
        assert wert.pnorm == pytest.approx(ohne.pnorm)

    def test_die_zahl_der_bewerteten_elemente_steht_im_wert(self):
        nel = 20
        aus = np.zeros(nel, dtype=bool)
        aus[:4] = True
        wert = bedingung(nel, ausgenommen=aus).auswerten(spannungsfeld(nel, 1.0), nachfuehren=False)
        assert wert.anzahl == 16

    def test_ohne_ein_einziges_bewertbares_element_wird_gemeldet(self):
        nel = 5
        with pytest.raises(ValueError, match="kein Element"):
            bedingung(nel, ausgenommen=np.ones(nel, dtype=bool))


class TestDerWertGegenDieHandrechnung:
    """Bei gleichem Spannungszustand in allen Elementen ist alles von Hand
    nachrechenbar."""

    def test_gleiche_spannung_in_n_elementen(self):
        """Dann ist `pnorm = n^(1/P) * g` und `c = 1/n^(1/P)` nach der
        Nachfuehrung, also `G = g`."""
        nel, szz = 16, 5.0
        b = bedingung(nel, daempfung=1.0)
        s = spannungsfeld(nel, szz)
        g_hand = geglaettete_auslastung(s[:1], PROFIL).max()
        wert = b.auswerten(s, nachfuehren=False)
        assert wert.hoechste == pytest.approx(g_hand, rel=1e-12)
        # Fuenf Moden je Element, aber nur eine traegt nennenswert bei; die
        # Norm ist deshalb etwas groesser als n^(1/P) mal g.
        assert wert.pnorm > nel ** (1.0 / P_NORM) * g_hand * 0.999

    def test_die_grenze_eins_entspricht_der_halben_festigkeit(self):
        """Querzug von Zt/2 bei SF = 2: Auslastung 1."""
        b = bedingung(8, daempfung=1.0)
        s = spannungsfeld(8, 0.5 * FEST.Zt_MPa)
        b.auswerten(s, nachfuehren=True)
        wert = b.auswerten(s, nachfuehren=False)
        assert wert.wert == pytest.approx(1.0, abs=5e-3)


class TestAbleitung:
    """Der Differenzenquotient -- mit festgehaltener Normierung.

    Wird `c_k` beim Ableiten mitgefuehrt, messen Test und Rechnung
    verschiedene Dinge: Das Konzept schreibt vor, `c_k` als Konstante zu
    behandeln.
    """

    def differenzenquotient(self, b, s, h=1e-6):
        heraus = np.zeros_like(s)
        for e in range(s.shape[0]):
            for k in range(6):
                vor, zurueck = s.copy(), s.copy()
                vor[e, k] += h
                zurueck[e, k] -= h
                heraus[e, k] = (
                    b.auswerten(vor, nachfuehren=False).wert
                    - b.auswerten(zurueck, nachfuehren=False).wert
                ) / (2.0 * h)
        return heraus

    def test_die_ableitung_stimmt_mit_dem_differenzenquotienten(self):
        rng = np.random.default_rng(4)
        nel = 12
        b = bedingung(nel)
        s = rng.normal(scale=10.0, size=(nel, 6))
        b.auswerten(s, nachfuehren=True)  # eine Normierung ungleich 1 setzen
        genau = b.auswerten(s, nachfuehren=False).ableitung
        gemessen = self.differenzenquotient(b, s)
        assert genau.shape == (nel, 6)
        assert np.abs(genau - gemessen).max() < 1e-7

    def test_auch_bei_spannungsfreiem_zustand(self):
        """Dort traegt allein die Glaettung -- und die Ableitung muss endlich
        bleiben."""
        nel = 6
        b = bedingung(nel)
        s = np.zeros((nel, 6))
        genau = b.auswerten(s, nachfuehren=False).ableitung
        assert np.all(np.isfinite(genau))
        assert np.abs(genau - self.differenzenquotient(b, s, h=1e-7)).max() < 1e-6

    def test_ausgenommene_elemente_haben_keine_ableitung(self):
        nel = 10
        aus = np.zeros(nel, dtype=bool)
        aus[:3] = True
        rng = np.random.default_rng(8)
        s = rng.normal(scale=10.0, size=(nel, 6))
        genau = bedingung(nel, ausgenommen=aus).auswerten(s, nachfuehren=False).ableitung
        assert np.allclose(genau[:3], 0.0)
        assert np.abs(genau[3:]).max() > 0.0


class TestZahlenbereich:
    """Mit P = 8 und Zehntausenden Elementen liegt Ueber- und Unterlauf nahe."""

    def test_sehr_kleine_auslastung_bleibt_rechenbar(self):
        """Am echten Teil wurde 0,024 gemessen; `0,024^8` ist 1,1e-13."""
        nel = 30_000
        b = bedingung(nel, daempfung=1.0)
        s = spannungsfeld(nel, 0.3)
        wert = b.auswerten(s, nachfuehren=True)
        assert np.isfinite(wert.pnorm) and wert.pnorm > 0.0
        assert wert.wert == pytest.approx(wert.hoechste, rel=1e-9)

    def test_sehr_grosse_auslastung_laeuft_nicht_ueber(self):
        nel = 30_000
        b = bedingung(nel, daempfung=1.0)
        s = spannungsfeld(nel, 1e4)
        wert = b.auswerten(s, nachfuehren=True)
        assert np.isfinite(wert.pnorm)
        assert wert.wert == pytest.approx(wert.hoechste, rel=1e-9)


class TestFehlerbehandlung:
    @pytest.mark.parametrize("p", [0, 1, -8])
    def test_unbrauchbares_p_wird_abgelehnt(self, p):
        with pytest.raises(ValueError, match="P"):
            bedingung(10, p=p)

    @pytest.mark.parametrize("alpha", [0.0, -0.5, 1.5])
    def test_unbrauchbare_daempfung_wird_abgelehnt(self, alpha):
        with pytest.raises(ValueError, match="ämpfung"):
            bedingung(10, daempfung=alpha)

    def test_eine_falsche_maskenlaenge_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Element"):
            Festigkeitsbedingung(
                zonen=zonen(10),
                ausgenommen=np.zeros(7, dtype=bool),
                profil=PROFIL,
            )

    def test_eine_falsche_spannungsform_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Form"):
            bedingung(10).auswerten(np.zeros((10, 5)), nachfuehren=False)

    def test_eine_falsche_elementzahl_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Element"):
            bedingung(10).auswerten(np.zeros((7, 6)), nachfuehren=False)
