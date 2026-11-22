# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zu den geglaetteten Moden des Versagensindex (M6, Schleife).

Konzept, "Festigkeit": "Die Moden des Versagensindex werden geglaettet:
positiver Teil max(s, 0) ~ 1/2 (s + sqrt(s^2 + eps^2)), Wurzeln mit + eps^2,
groesste und kleinste Hauptspannung in der Schichtebene ueber die geschlossene
2x2-Formel (eps = 1e-3 der jeweiligen Festigkeit [A])."

**Warum ueberhaupt glaetten.** Der harte Index nimmt `max(s, 0)` und ein
Maximum ueber fuenf Moden. Beides hat einen Knick, und an einem Knick gibt es
keine Ableitung. Die Optimierung braucht eine -- also wird der Knick
abgerundet.

**Die Schranke ist hergeleitet und nicht gemessen.** Fuer den geglaetteten
positiven Teil `p(s) = 1/2 (s + sqrt(s^2 + eps^2))` gilt

    p(s) - max(s, 0) = 1/2 (sqrt(s^2 + eps^2) - |s|)

und das ist **maximal bei s = 0**, naemlich `eps/2`, und faellt fuer
`|s| -> oo` gegen null (wie `eps^2 / (4|s|)`). Bei der Wurzel
`sqrt(a^2 + b^2 + eps^2)` ist der Ueberschuss entsprechend maximal `eps` bei
`a = b = 0`.

Diese Richtung steht hier ausdruecklich, weil im Ueberhangfilter dieselbe Art
Schranke dreimal falsch hingeschrieben wurde (Fehler 49 und 52) und die
Erklaerung dazu verdreht war: Dort ist der Ueberschuss des glatten **Minimums**
null bei gleichen Eingaben und waechst mit ihrem Unterschied. Hier ist es
umgekehrt -- der Ueberschuss ist am Knick am groessten. Zwei verschiedene
Formeln, zwei verschiedene Aussagen; wer die eine auf die andere uebertraegt,
irrt sich.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.material import Festigkeiten
from voxwerk.strength.geglaettet import (
    EPS_ANTEIL,
    geglaettete_moden,
    geglaettete_moden_ableitung,
)
from voxwerk.strength.versagen import MODEN, versagensmoden

FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=55.0, Zt_MPa=25.0, Zc_MPa=40.0, S_MPa=20.0)


def zufaellige_spannungen(anzahl: int, streuung: float = 20.0, seed: int = 11) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(scale=streuung, size=(anzahl, 6))


class TestNaeheZurHartenFassung:
    """Die geglaettete Fassung muss die harte sein, nur abgerundet."""

    def test_sie_liegt_nie_unter_der_harten_fassung(self):
        """`sqrt(s^2 + eps^2) >= |s|`, also rundet die Glaettung **nach oben** ab.

        Das ist die sichere Richtung: Die Bedingung wird dadurch strenger und
        nicht lascher.
        """
        s = zufaellige_spannungen(500)
        glatt = geglaettete_moden(s, FEST)
        hart = versagensmoden(s, FEST)
        assert np.all(glatt >= hart - 1e-12)

    def test_der_ueberschuss_bleibt_unter_der_hergeleiteten_schranke(self):
        """Hoechstens `eps/2` je Mode, bei der Schubmode `eps` -- geteilt durch
        die Festigkeit, mit der die Mode normiert ist. In Einheiten der Mode
        sind das also `EPS_ANTEIL/2` bzw. `EPS_ANTEIL`."""
        s = zufaellige_spannungen(500)
        ueberschuss = geglaettete_moden(s, FEST) - versagensmoden(s, FEST)
        assert np.all(ueberschuss <= EPS_ANTEIL + 1e-12)
        # Die vier Moden mit positivem Teil bleiben unter eps/2.
        ohne_schub = [i for i, m in enumerate(MODEN) if m != "schub"]
        assert np.all(ueberschuss[:, ohne_schub] <= 0.5 * EPS_ANTEIL + 1e-12)

    def test_der_ueberschuss_ist_am_knick_am_groessten(self):
        """Die Aussage, die im Ueberhangfilter dreimal verdreht war.

        Bei `sigma_zz = 0` steht der positive Teil genau auf `eps/2`. Weit
        davon entfernt faellt der Ueberschuss wie `eps^2 / (4 s)` -- und zwar
        **genau** so, nicht nur "klein": Das Verhaeltnis zum Wert am Knick ist
        `eps / (2 s)`. Geprueft wird das Gesetz und keine geratene Schranke;
        der erste Entwurf dieses Tests stand auf `< 1e-6` und scheiterte am
        wahren Wert 5e-6 (Lehre 31: nicht nach einer einfachen Zahl greifen,
        wenn man die Formel hat).
        """
        i = MODEN.index("zug_quer")
        eps = EPS_ANTEIL * FEST.Zt_MPa
        am_knick = np.zeros((1, 6))
        u_knick = (geglaettete_moden(am_knick, FEST) - versagensmoden(am_knick, FEST))[0, i]
        assert u_knick == pytest.approx(0.5 * EPS_ANTEIL, rel=1e-9)

        # **Nur bis Faktor 100, und das hat einen Grund.** Der Ueberschuss wird
        # als Differenz zweier fast gleicher Zahlen gebildet
        # (`sqrt(s^2 + eps^2) - s`). Bei `s = 1000 * Zt = 25 000` ist die
        # Differenz 1,25e-8, waehrend die Auflösung von float64 dort bei etwa
        # 3,6e-12 liegt -- es bleiben rund vier Stellen, und eine Pruefung auf
        # sechs scheitert an der Arithmetik und nicht an der Formel. Der erste
        # Entwurf dieses Tests tat genau das. Lehre daraus: Der Glaettungsfehler
        # wird numerisch unauflösbar, lange bevor er unwichtig wird -- wer ihn
        # bei grossen Argumenten messen will, misst die Auslöschung.
        for faktor in (10.0, 100.0):
            s_wert = faktor * FEST.Zt_MPa
            weit = np.zeros((1, 6))
            weit[0, 2] = s_wert
            u_weit = (geglaettete_moden(weit, FEST) - versagensmoden(weit, FEST))[0, i]
            # eps^2 / (4 s), noch durch Zt geteilt, weil die Mode normiert ist.
            assert u_weit == pytest.approx(eps**2 / (4.0 * s_wert) / FEST.Zt_MPa, rel=1e-6)
            assert u_weit / u_knick == pytest.approx(eps / (2.0 * s_wert), rel=1e-6)

    @pytest.mark.parametrize("anteil", [1e-3, 1e-4, 1e-6])
    def test_fuer_kleineres_eps_laeuft_sie_gegen_die_harte_fassung(self, anteil):
        s = zufaellige_spannungen(200)
        abweichung = np.abs(geglaettete_moden(s, FEST, anteil) - versagensmoden(s, FEST)).max()
        assert abweichung <= anteil + 1e-12

    def test_der_startwert_steht_im_konzept(self):
        assert EPS_ANTEIL == 1e-3


class TestEinzelneModen:
    """Jede Mode fuer sich, gegen die Formel von Hand."""

    def test_der_positive_teil_quer(self):
        i = MODEN.index("zug_quer")
        for szz in (-30.0, -1.0, 0.0, 1.0, 30.0):
            s = np.zeros((1, 6))
            s[0, 2] = szz
            eps = EPS_ANTEIL * FEST.Zt_MPa
            erwartet = 0.5 * (szz + np.sqrt(szz**2 + eps**2)) / FEST.Zt_MPa
            assert geglaettete_moden(s, FEST)[0, i] == pytest.approx(erwartet, rel=1e-12)

    def test_der_positive_teil_quer_im_druck(self):
        i = MODEN.index("druck_quer")
        szz = -30.0
        s = np.zeros((1, 6))
        s[0, 2] = szz
        eps = EPS_ANTEIL * FEST.Zc_MPa
        erwartet = 0.5 * (-szz + np.sqrt(szz**2 + eps**2)) / FEST.Zc_MPa
        assert geglaettete_moden(s, FEST)[0, i] == pytest.approx(erwartet, rel=1e-12)

    def test_die_schubwurzel_bekommt_eps_quadrat(self):
        i = MODEN.index("schub")
        s = np.zeros((1, 6))
        s[0, 3], s[0, 4] = 12.0, 16.0
        eps = EPS_ANTEIL * FEST.S_MPa
        erwartet = np.sqrt(12.0**2 + 16.0**2 + eps**2) / FEST.S_MPa
        assert geglaettete_moden(s, FEST)[0, i] == pytest.approx(erwartet, rel=1e-12)

    def test_die_schubmode_ist_bei_null_nicht_null(self):
        """Genau das ist der Zweck: Bei `tau = 0` hat die harte Wurzel einen
        Knick, die geglaettete steht auf `eps/S`."""
        i = MODEN.index("schub")
        assert geglaettete_moden(np.zeros((1, 6)), FEST)[0, i] == pytest.approx(EPS_ANTEIL)

    def test_die_hauptspannungen_kommen_aus_der_geschlossenen_formel(self):
        """Mit `eps^2` unter der Wurzel, wie das Konzept es verlangt."""
        sxx, syy, txy = 30.0, -10.0, 8.0
        s = np.array([[sxx, syy, 0.0, 0.0, 0.0, txy]])
        for mode, fest in (("zug_eben", FEST.Xt_MPa), ("druck_eben", FEST.Xc_MPa)):
            eps = EPS_ANTEIL * fest
            mitte = 0.5 * (sxx + syy)
            radius = np.sqrt((0.5 * (sxx - syy)) ** 2 + txy**2 + eps**2)
            roh = (mitte + radius) if mode == "zug_eben" else -(mitte - radius)
            erwartet = 0.5 * (roh + np.sqrt(roh**2 + eps**2)) / fest
            i = MODEN.index(mode)
            assert geglaettete_moden(s, FEST)[0, i] == pytest.approx(erwartet, rel=1e-12)

    def test_jede_mode_benutzt_ihre_eigene_festigkeit_als_maszstab(self):
        """Konzept: "eps = 1e-3 der **jeweiligen** Festigkeit".

        Bei spannungsfreiem Zustand steht jede Mode auf ihrem eigenen
        eps-Anteil -- und der ist in Einheiten der Mode fuer alle gleich.
        Waere eps fuer alle Moden dieselbe Spannung, kaemen hier fuenf
        verschiedene Werte heraus.
        """
        moden = geglaettete_moden(np.zeros((1, 6)), FEST)[0]
        erwartet = {
            "zug_quer": 0.5 * EPS_ANTEIL,
            "druck_quer": 0.5 * EPS_ANTEIL,
            "schub": EPS_ANTEIL,
            # In der Ebene steht bei spannungsfreiem Zustand der Radius auf
            # eps, die Hauptspannung also auf +-eps -- der positive Teil davon
            # ist nicht eps/2, sondern p(eps) = eps (1 + sqrt(2)) / 2.
            "zug_eben": 0.5 * (1.0 + np.sqrt(2.0)) * EPS_ANTEIL,
            "druck_eben": 0.5 * (1.0 + np.sqrt(2.0)) * EPS_ANTEIL,
        }
        for name, wert in erwartet.items():
            assert moden[MODEN.index(name)] == pytest.approx(wert, rel=1e-12), name


class TestAbleitung:
    """Die Ableitung gegen den Differenzenquotienten.

    Das ist der Test, auf den es ankommt: Die adjungierte Rechnung der
    Schleife steht und faellt mit dieser Ableitung, und ein Vorzeichenfehler
    darin faellt sonst erst an einem Lauf auf, der nicht konvergiert.
    """

    def differenzenquotient(self, s: np.ndarray, festigkeit, h: float = 1e-6) -> np.ndarray:
        """Zentraler Differenzenquotient, Form (n, 5, 6)."""
        n = s.shape[0]
        heraus = np.zeros((n, 5, 6))
        for k in range(6):
            vor, zurueck = s.copy(), s.copy()
            vor[:, k] += h
            zurueck[:, k] -= h
            heraus[:, :, k] = (
                geglaettete_moden(vor, festigkeit) - geglaettete_moden(zurueck, festigkeit)
            ) / (2.0 * h)
        return heraus

    def test_die_ableitung_stimmt_mit_dem_differenzenquotienten(self):
        s = zufaellige_spannungen(40, seed=3)
        genau = geglaettete_moden_ableitung(s, FEST)
        gemessen = self.differenzenquotient(s, FEST)
        assert genau.shape == (40, 5, 6)
        assert np.abs(genau - gemessen).max() < 1e-7

    def test_auch_am_knick(self):
        """Dort, wo die Glaettung ueberhaupt gebraucht wird.

        Spannungsfrei, reiner Querzug am Nulldurchgang, gleiche
        Hauptspannungen (Radius gleich null) und reiner Schub bei
        verschwindendem tau -- genau die Faelle, in denen die harte Fassung
        keine Ableitung hat.
        """
        faelle = np.array(
            [
                [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, 1e-9, 0.0, 0.0, 0.0],
                [7.0, 7.0, 0.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, 0.0, 1e-9, 1e-9, 0.0],
                [-3.0, -3.0, -3.0, 0.0, 0.0, 0.0],
            ]
        )
        genau = geglaettete_moden_ableitung(faelle, FEST)
        gemessen = self.differenzenquotient(faelle, FEST, h=1e-7)
        assert np.abs(genau - gemessen).max() < 1e-6

    def test_sie_ist_ueberall_endlich(self):
        """Keine Division durch null -- `eps` haelt jede Wurzel von der Null weg."""
        faelle = np.zeros((1, 6))
        assert np.all(np.isfinite(geglaettete_moden_ableitung(faelle, FEST)))

    def test_nur_die_beteiligten_spannungen_gehen_ein(self):
        """Die Querzugmode haengt nur an sigma_zz, die Schubmode nur an den
        beiden Zwischenschicht-Schubspannungen. Haengt sie an mehr, ist eine
        Voigt-Reihenfolge vertauscht -- der erste der typischen Fehler."""
        s = zufaellige_spannungen(10, seed=5)
        d = geglaettete_moden_ableitung(s, FEST)
        for mode in ("zug_quer", "druck_quer"):
            i = MODEN.index(mode)
            assert np.allclose(np.delete(d[:, i, :], 2, axis=1), 0.0)
        i = MODEN.index("schub")
        assert np.allclose(d[:, i, [0, 1, 2, 5]], 0.0)
        for mode in ("zug_eben", "druck_eben"):
            i = MODEN.index(mode)
            assert np.allclose(d[:, i, [2, 3, 4]], 0.0)


class TestFehlerbehandlung:
    def test_eine_falsche_form_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Form"):
            geglaettete_moden(np.zeros((3, 5)), FEST)

    @pytest.mark.parametrize("anteil", [0.0, -1e-3, 1.0, 2.0])
    def test_ein_unbrauchbarer_eps_anteil_wird_abgelehnt(self, anteil):
        with pytest.raises(ValueError, match="eps"):
            geglaettete_moden(np.zeros((1, 6)), FEST, anteil)


class TestGeglaetteteAuslastung:
    """Dieselbe Zweiteilung wie bei der harten Fassung: Moden ohne, Auslastung
    mit Sicherheitsfaktor."""

    def profil(self, sf: float = 2.0):
        from voxwerk.material import OrthotropeKennwerte, Werkstoffprofil

        return Werkstoffprofil(
            name="Pruefwert",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0
            ),
            festigkeit=FEST,
            dichte_t_mm3=1.24e-9,
            sicherheitsfaktor=sf,
        )

    def test_die_auslastung_ist_die_mode_mal_sicherheitsfaktor(self):
        from voxwerk.strength.geglaettet import geglaettete_auslastung

        s = zufaellige_spannungen(20, seed=9)
        erwartet = geglaettete_moden(s, FEST) * 2.0
        assert np.allclose(geglaettete_auslastung(s, self.profil()), erwartet)

    def test_die_ableitung_skaliert_mit(self):
        from voxwerk.strength.geglaettet import geglaettete_auslastung_ableitung

        s = zufaellige_spannungen(20, seed=9)
        erwartet = geglaettete_moden_ableitung(s, FEST) * 2.0
        assert np.allclose(geglaettete_auslastung_ableitung(s, self.profil()), erwartet)

    def test_bei_halber_festigkeit_ist_die_grenze_erreicht(self):
        """Reiner Querzug von Zt/2 bei SF = 2 -- Auslastung 1, bis auf die
        Glaettung."""
        from voxwerk.strength.geglaettet import geglaettete_auslastung

        s = np.zeros((1, 6))
        s[0, 2] = 0.5 * FEST.Zt_MPa
        g = geglaettete_auslastung(s, self.profil())[0, MODEN.index("zug_quer")]
        assert g == pytest.approx(1.0, abs=2.0 * EPS_ANTEIL)
