# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zu `schleifenauslastung` -- der Groesse, die die Schleife sieht (M6).

**Warum es diese Funktion gibt.** `G_k` taugt nicht zum Vergleich zweier
Laeufe: Es traegt die adaptive Normierung `c_k`, und die entwickelt sich in
jedem Lauf anders. Zwei Fehlmessungen sind daraus entstanden, dass "G ohne
Bedingung" (mit `c = 1`) gegen "G mit Bedingung" (mit angepasstem `c`)
gehalten wurde. `schleifenauslastung` liefert die groesste geglaettete
Auslastung eines einzelnen Elements -- ohne Normierung, nur vom Entwurf
abhaengig.

**Sie ist nicht der Nachweis, und das ist Absicht.** Die Tests hier halten
beide Unterschiede fest, die das Konzept vorschreibt: die
Spannungsrelaxation `rho^q` am grauen Feld und den mittleren Materialwert
gegen die drei Streuungsstufen des Nachweises.

**Der Pruefkoerper** ist derselbe wie in `test_festigkeitspruefung.py`: ein
Block unter gleichmaessigem Zug in Druckrichtung. Die Loesung ist exakt
einachsig, der Index also in jedem Element `sigma0 / Zt * SF` und von Hand
bekannt.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_festigkeitspruefung import PLA_FEST, zugblock

from voxwerk.strength import pruefe_festigkeit, schleifenauslastung
from voxwerk.strength.geglaettet import EPS_ANTEIL
from voxwerk.strength.spannung import SPANNUNGSEXPONENT

NEL = 2 * 2 * 7
SIGMA0 = 5.0
SF = 2.0
# Der Index der Handrechnung: Spannung durch zulaessige Festigkeit.
ERWARTET = SIGMA0 / PLA_FEST.Zt_MPa * SF

# Der Aufschlag der Glaettung, geschlossen statt genaehert. Fuer
# `p(s) = (s + sqrt(s^2 + eps^2)) / 2` ist `p(s) - s = (sqrt(s^2+eps^2) - s)/2`
# -- exakt, nicht nur fuer `s >> eps`. Die gelaeufige Naeherung `eps^2/(4s)`
# weicht hier in der sechsten Stelle ab; mit ihr liess sich der Test nicht auf
# neun Stellen stellen, und das war der Hinweis, dass genaehert statt
# gerechnet wurde. Als Index: geteilt durch die zulaessige Festigkeit Zt/SF.
EPS_SPANNUNG = EPS_ANTEIL * PLA_FEST.Zt_MPa
UEBERSCHUSS = ((SIGMA0**2 + EPS_SPANNUNG**2) ** 0.5 - SIGMA0) / 2.0 / (PLA_FEST.Zt_MPa / SF)


class TestAmVollenBlock:
    """Bei Dichte 1 faellt die Relaxation weg -- dann muss die Handrechnung
    herauskommen."""

    def test_sie_stimmt_mit_der_handrechnung(self):
        """Die Glaettung hebt den Wert um hoechstens `eps/2`.

        `p(s) = (s + sqrt(s^2 + eps^2)) / 2` liegt um `eps/2` ueber
        `max(s, 0)` am Knick und darueber um `(sqrt(s^2+eps^2) - s)/2`. Weit
        ueber null ist der Aufschlag winzig (hier 2,49998e-6), aber er ist
        nicht null -- und er ist **ausrechenbar**. Geprueft wird deshalb gegen
        `ERWARTET + UEBERSCHUSS` auf neun Stellen und nicht gegen `ERWARTET`
        mit einer gelockerten Schranke. Eine gelockerte Schranke haette jeden
        Fehler bis zu ihrer Groesse durchgelassen.
        """
        gemessen = schleifenauslastung(zugblock(SIGMA0), np.ones(NEL))
        assert gemessen == pytest.approx(ERWARTET + UEBERSCHUSS, rel=1e-9)

    def test_sie_stimmt_mit_dem_nachweis_ueberein(self):
        """Am binaeren, vollen Block messen Schleife und Nachweis dasselbe.

        Drei der vier Unterschiede verschwinden hier: Das Feld ist schon
        binaer, `rho^q` ist 1, und die mittlere Stufe ist der mittlere
        Werkstoff. Uebrig bleibt der vierte -- die Schleife glaettet, der
        Nachweis nicht --, und der ist genau der Aufschlag von oben. Laufen
        die beiden um mehr auseinander, ist einer von beiden falsch und nicht
        bloss anders gemeint.
        """
        aufgabe = zugblock(SIGMA0)
        schleife = schleifenauslastung(aufgabe, np.ones(NEL))
        nachweis = pruefe_festigkeit(aufgabe, np.ones(NEL)).auslastung("mittel")
        # Bis auf den Glaettungsaufschlag -- der Nachweis rechnet hart.
        assert schleife - nachweis == pytest.approx(UEBERSCHUSS, rel=1e-9)


class TestDieRelaxationAmGrauenFeld:
    """Warum ein graues Feld in der Schleife schlechter aussehen kann."""

    @pytest.mark.parametrize("rho", [0.3, 0.5, 0.8])
    def test_der_faktor_ist_rho_hoch_q_minus_p(self, rho: float):
        """Bei gleichmaessiger Dichte ist das Verhaeltnis exakt bekannt.

        Die Steifigkeit skaliert mit `rho^p`, die Verschiebung also mit
        `rho^-p`, und die Spannung tragt den Vorfaktor `rho^q`. Zusammen:
        `sigma = rho^(q-p) * sigma_voll`. Mit q = 0,5 und p = 3 ist der
        Exponent negativ -- ein graues Feld zeigt **hoehere** Auslastung als
        dasselbe Feld voll. Das ist der Grund, warum die Schleifengroesse und
        der binarisierte Nachweis in verschiedene Richtungen zeigen koennen.

        Die Schranke traegt `e_min`: Die Skalierung ist
        `e_min + rho^p * (1 - e_min)`, nicht `rho^p`. Bei `rho = 0,3` macht
        das 1e-9 gegen 0,027 aus, also rund 4e-8 relativ.
        """
        aufgabe = zugblock(SIGMA0)
        voll = schleifenauslastung(aufgabe, np.ones(NEL))
        grau = schleifenauslastung(aufgabe, np.full(NEL, rho))
        erwartet = rho ** (SPANNUNGSEXPONENT - 3.0)
        assert grau / voll == pytest.approx(erwartet, rel=1e-5)
        assert grau > voll


class TestDieFunktionVeraendertNichts:
    def test_zwei_auswertungen_liefern_dasselbe(self):
        """Die Bedingung fuehrt ihr `c_k` sonst bei jeder Auswertung nach --
        eine Messung darf das nicht tun, sonst misst die zweite etwas anderes
        als die erste."""
        aufgabe = zugblock(SIGMA0)
        dichte = np.full(NEL, 0.6)
        assert schleifenauslastung(aufgabe, dichte) == schleifenauslastung(aufgabe, dichte)


class TestFehlerbehandlung:
    def test_eine_falsche_feldlaenge_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Dichtefeld braucht"):
            schleifenauslastung(zugblock(SIGMA0), np.ones(NEL + 1))
