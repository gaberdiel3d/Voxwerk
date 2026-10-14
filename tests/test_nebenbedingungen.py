"""Tests zu den Nebenbedingungen, die MMA bekommt (M6, Schritt 4).

Konzept, "Festigkeit": "Optimierer ist MMA mit Volumen- und
Festigkeitsbedingungen." Und zur Form (Abschnitt "Optimierer"): die
Bedingungen stehen in **Negativ-Null-Form** -- erfuellt heisst `<= 0`.

**Warum das eine eigene Funktion ist und nicht in der Schleife steht.**
Dieselbe Ueberlegung wie bei `darf_abbrechen`: Eine Regel, die in der Schleife
steht, laesst sich nur ueber einen ganzen Lauf pruefen. Hier ist sie in
Millisekunden pruefbar -- und ein vertauschtes Vorzeichen oder eine
vergessene Normierung faellt sofort auf statt nach hundert Iterationen.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.optimize.funktionale import Iterationswerte
from strukturoptimierer.optimize.schleife import nebenbedingungen
from strukturoptimierer.strength.bedingung import Bedingungswert


def wert(g: float, ableitung: np.ndarray) -> Bedingungswert:
    return Bedingungswert(
        wert=g,
        pnorm=g,
        hoechste=g,
        normierung=1.0,
        anzahl=10,
        ableitung=np.zeros((10, 6)),
    )


def werte(
    volumenanteil: float = 0.4,
    d_volumen: np.ndarray | None = None,
    festigkeit: tuple = (),
    d_festigkeit: tuple = (),
) -> Iterationswerte:
    n = 5
    return Iterationswerte(
        nachgiebigkeit=1.0,
        d_nachgiebigkeit=np.zeros(n),
        volumenanteil=volumenanteil,
        d_volumenanteil=np.ones(n) if d_volumen is None else d_volumen,
        dichte=np.full(n, 0.5),
        grauanteil=0.1,
        festigkeit=festigkeit,
        d_festigkeit=d_festigkeit,
    )


class TestOhneFestigkeit:
    """So war es bis M6 -- eine einzige Bedingung."""

    def test_nur_das_volumen(self):
        g, dg = nebenbedingungen(werte(volumenanteil=0.4), ziel_volumenanteil=0.5)
        assert g.shape == (1,)
        assert dg.shape == (1, 5)

    def test_das_volumen_steht_in_negativ_null_form(self):
        """`V/V* - 1`: erfuellt heisst kleiner null."""
        unter = nebenbedingungen(werte(volumenanteil=0.4), 0.5)[0][0]
        genau = nebenbedingungen(werte(volumenanteil=0.5), 0.5)[0][0]
        drueber = nebenbedingungen(werte(volumenanteil=0.6), 0.5)[0][0]
        assert unter < 0.0
        assert genau == pytest.approx(0.0)
        assert drueber > 0.0

    def test_die_volumenableitung_wird_mit_dem_ziel_normiert(self):
        d = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        _g, dg = nebenbedingungen(werte(d_volumen=d), ziel_volumenanteil=0.5)
        assert np.allclose(dg[0], d / 0.5)


class TestMitFestigkeit:
    """Je Lastfall kommt eine Bedingung dazu."""

    def test_je_lastfall_eine_zeile(self):
        d1, d2 = np.full(5, 0.1), np.full(5, -0.2)
        g, dg = nebenbedingungen(
            werte(festigkeit=(wert(0.8, d1), wert(1.2, d2)), d_festigkeit=(d1, d2)),
            ziel_volumenanteil=0.5,
        )
        assert g.shape == (3,)
        assert dg.shape == (3, 5)

    def test_die_festigkeit_steht_in_negativ_null_form(self):
        """`G_k - 1`: Die Grenze ist 1, weil der Sicherheitsfaktor in der
        Auslastung schon steckt."""
        d = np.zeros(5)
        g, _dg = nebenbedingungen(
            werte(festigkeit=(wert(0.8, d), wert(1.0, d), wert(1.3, d)), d_festigkeit=(d, d, d)),
            ziel_volumenanteil=0.5,
        )
        assert g[1] == pytest.approx(-0.2)
        assert g[2] == pytest.approx(0.0)
        assert g[3] == pytest.approx(0.3)

    def test_die_festigkeitsableitung_wird_nicht_normiert(self):
        """Anders als beim Volumen: `G_k` ist schon dimensionslos und auf 1
        bezogen. Wer hier noch einmal teilt, skaliert die Bedingung weg."""
        d = np.array([1.0, -2.0, 3.0, -4.0, 5.0])
        _g, dg = nebenbedingungen(
            werte(festigkeit=(wert(0.8, d),), d_festigkeit=(d,)), ziel_volumenanteil=0.5
        )
        assert np.allclose(dg[1], d)

    def test_die_reihenfolge_ist_volumen_dann_lastfaelle(self):
        """MMA bekommt die Zeilen in dieser Reihenfolge; wer sie vertauscht,
        normiert die falsche."""
        d_v = np.full(5, 7.0)
        d_f = np.full(5, 9.0)
        _g, dg = nebenbedingungen(
            werte(d_volumen=d_v, festigkeit=(wert(0.5, d_f),), d_festigkeit=(d_f,)),
            ziel_volumenanteil=1.0,
        )
        assert np.allclose(dg[0], d_v)
        assert np.allclose(dg[1], d_f)


class TestFehlerbehandlung:
    def test_ein_unbrauchbarer_zielanteil_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Zielvolumenanteil"):
            nebenbedingungen(werte(), ziel_volumenanteil=0.0)

    def test_ungleich_viele_werte_und_ableitungen_werden_gemeldet(self):
        d = np.zeros(5)
        with pytest.raises(ValueError, match="Ableitung"):
            nebenbedingungen(
                werte(festigkeit=(wert(0.5, d), wert(0.6, d)), d_festigkeit=(d,)),
                ziel_volumenanteil=0.5,
            )
