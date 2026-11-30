# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Richtung je Brueckenflaeche (Nutzer, 29.11.2026).

Ein Slicer legt alle Linien einer zusammenhaengenden Brueckenflaeche parallel, von einer Seite
zur anderen. Ohne Bedingung nahm der Brueckenterm fuer jedes Element die Richtung, die ihm
passte: In der Mitte einer Sichel x, an den Flanken diagonal, dazwischen beides. Von unten sah
das am Fontblock aus wie Pfeil- und Trapezabsaetze, Schicht fuer Schicht.

Mit `eine_richtung` traegt ein Element in Richtung d nur, wenn kein Quernachbar stoert -- ein
Nachbar, der selbst ueberbrueckt ist, aber nicht (mehr) in d, und nicht von unten gestuetzt.
Die Erosion laeuft bis zum Fixpunkt (`Ueberhangfilter._quer`).
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.manufacturing.bruecke_kerne import NUMBA_DA

SCHWELLE = 0.5
NX, NY, NZ = 15, 15, 4
OBEN = 3  # die Brueckenschicht


def aufbau(
    laenge_mm: float,
    eine_richtung: bool,
    kern: str = "numpy",
    nx: int = NX,
    ny: int = NY,
    staerke: float | None = None,
) -> Ueberhangfilter:
    gitter = Gitter(nx, ny, NZ, h_mm=1.0)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    return Ueberhangfilter(
        gitter,
        zonen,
        winkel_grad=45.0,
        bruecken_laenge_mm=laenge_mm,
        kern=kern,
        eine_richtung=eine_richtung,
        richtung_staerke=staerke,
    )


def drucke(filter_: Ueberhangfilter, feld: np.ndarray) -> np.ndarray:
    return filter_.gedruckte_dichte(feld.ravel()).reshape(feld.shape)


def waende() -> np.ndarray:
    """Zwei Waende in y-Richtung (x = 2 und x = 12, Zeilen 5..9), Abstand 10 mm.

    Dazu zwei Waende in x-Richtung (Zeilen 1 und 13, x = 5..9), damit die Flanken der Sechseck-
    flaeche unten diagonal an Anker kommen.
    """
    feld = np.zeros((NZ, NY, NX))
    feld[:OBEN, 5:10, 2] = 1.0
    feld[:OBEN, 5:10, 12] = 1.0
    feld[:OBEN, 1, 5:10] = 1.0
    feld[:OBEN, 13, 5:10] = 1.0
    return feld


class TestGeradeBrueckenBleiben:
    def test_eine_breite_bruecke_in_x_bleibt_ganz(self):
        """Ein Rechteck zwischen zwei Waenden, alle Zeilen in x ueberbrueckt: nichts faellt weg."""
        feld = np.zeros((NZ, NY, NX))
        feld[:OBEN, 3:12, 2] = 1.0
        feld[:OBEN, 3:12, 12] = 1.0
        feld[OBEN, 3:12, 2:13] = 1.0
        alt = drucke(aufbau(10.5, False), feld)[OBEN]
        neu = drucke(aufbau(10.5, True), feld)[OBEN]
        assert np.all(alt[3:12, 2:13] >= SCHWELLE)
        assert np.all(neu[3:12, 2:13] >= SCHWELLE)

    def test_eine_diagonale_strebe_bleibt(self):
        """Eine einzelne diagonale Strebe hat keine Quernachbarn, die stoeren."""
        feld = np.zeros((NZ, 11, 11))
        feld[:OBEN, 2, 2] = 1.0
        feld[:OBEN, 8, 8] = 1.0
        for i in range(2, 9):
            feld[OBEN, i, i] = 1.0
        neu = drucke(aufbau(9.0, True, nx=11, ny=11), feld)
        assert neu[OBEN, 5, 5] >= SCHWELLE

    def test_ohne_brueckenlaenge_aendert_sich_nichts(self):
        rng = np.random.default_rng(3)
        x = rng.random(NX * NY * NZ)
        assert np.array_equal(aufbau(0.0, True).forward(x), aufbau(0.0, False).forward(x))


class TestUmDieEcke:
    """Das Sechseck: Mitte in x ueberbrueckt, Flanken nur diagonal."""

    @staticmethod
    def sechseck() -> np.ndarray:
        feld = waende()
        feld[OBEN, 1:14, 2:13] = 1.0
        return feld

    def test_ohne_bedingung_traegt_die_flanke_diagonal(self):
        """Der Test hat Zaehne: Die alte Fassung druckt die Flanke (Zeile 3) -- um die Ecke."""
        alt = drucke(aufbau(10.5, False), self.sechseck())[OBEN]
        assert np.all(alt[3, 4:11] >= SCHWELLE)

    def test_mit_bedingung_traegt_die_flanke_nicht(self):
        neu = drucke(aufbau(10.5, True), self.sechseck())[OBEN]
        assert np.all(neu[3, 4:11] < SCHWELLE)

    def test_ohne_flanken_traegt_die_mitte_wieder(self):
        """Der Ausweg, den der Optimierer findet: die Flanken weg, die Mitte bleibt in x."""
        feld = self.sechseck()
        feld[OBEN, 1:5, :] = 0.0
        feld[OBEN, 10:14, :] = 0.0
        neu = drucke(aufbau(10.5, True), feld)[OBEN]
        assert np.all(neu[5:10, 2:13] >= SCHWELLE)

    def test_die_flanken_druecken_in_die_richtige_richtung(self):
        """Der Gradient der Mitte nach der Flankendichte ist negativ: weniger Flanke, mehr Mitte."""
        f = aufbau(10.5, True)
        feld = 0.5 + 0.4 * (self.sechseck() - 0.5)  # grau, damit nichts satt ist
        gewicht = np.zeros(feld.shape)
        gewicht[OBEN, 5:10, 4:11] = 1.0  # Mitte
        ableitung = f.backward(feld.ravel(), gewicht.ravel()).reshape(feld.shape)
        assert ableitung[OBEN, 3, 4:11].sum() < 0.0


class TestWeicheBedingung:
    """`richtung_staerke` < 1 (30.11.2026): Ein stoerender Nachbar nimmt nur diesen Anteil.

    Anlass: Mit der vollen Bedingung streute die Nachgiebigkeit am Fontblock von 60 bis 127
    N*mm je nach Rundung (eine gemischte Flaeche faellt ganz aus, der Filter springt).
    """

    def test_standard_ist_die_volle_bedingung(self):
        rng = np.random.default_rng(11)
        x = rng.random(NX * NY * NZ)
        assert np.array_equal(
            aufbau(5.0, True).forward(x), aufbau(5.0, True, staerke=1.0).forward(x)
        )

    def test_weich_laesst_von_der_flanke_mehr_stehen(self):
        feld = TestUmDieEcke.sechseck()
        streng = drucke(aufbau(10.5, True), feld)[OBEN]
        weich = drucke(aufbau(10.5, True, staerke=0.5), feld)[OBEN]
        assert np.all(weich[3, 4:11] > streng[3, 4:11])
        assert np.all(weich[3, 4:11] < 1.0)  # die Flanke kostet weiterhin

    def test_weich_bleibt_die_mitte_stehen(self):
        """Streng faellt die gemischte Flaeche ganz aus, auch die saubere Mitte in x; weich
        bleibt die Mitte, nur die Flanken kosten (gemessen 30.11.2026: 0,10 bis 0,75)."""
        feld = TestUmDieEcke.sechseck()
        streng = drucke(aufbau(10.5, True), feld)[OBEN]
        weich = drucke(aufbau(10.5, True, staerke=0.5), feld)[OBEN]
        assert np.all(streng[7, 4:11] < SCHWELLE)
        assert np.all(weich[7, 2:13] >= SCHWELLE)
        ohne = drucke(aufbau(10.5, False), feld)[OBEN]
        assert np.all(weich[3, 3:12] < ohne[3, 3:12])  # die Flanke traegt weniger als ohne

    @pytest.mark.parametrize("staerke", [0.0, -0.1, 1.5, float("nan")])
    def test_staerke_ausserhalb_von_null_bis_eins_ist_ein_fehler(self, staerke):
        with pytest.raises(ValueError, match="Stärke"):
            aufbau(5.0, True, staerke=staerke)

    @pytest.mark.skipif(not NUMBA_DA, reason="Numba fehlt")
    def test_numba_und_numpy_rechnen_dasselbe(self):
        rng = np.random.default_rng(6)
        a = aufbau(5.0, True, kern="numpy", nx=9, ny=7, staerke=0.5)
        b = aufbau(5.0, True, kern="numba", nx=9, ny=7, staerke=0.5)
        x = rng.random(a.n_aktiv)
        w = rng.standard_normal(a.n_aktiv)
        np.testing.assert_allclose(b.forward(x), a.forward(x), rtol=1e-13, atol=1e-15)
        assert b.backward(x, w) == pytest.approx(a.backward(x, w), rel=1e-12, abs=1e-12)


@pytest.mark.parametrize("staerke", [None, 0.5])
@pytest.mark.parametrize(
    "kern",
    ["numpy", pytest.param("numba", marks=pytest.mark.skipif(not NUMBA_DA, reason="Numba fehlt"))],
)
def test_gradient_stimmt_mit_dem_differenzenquotienten(kern, staerke):
    """Pflichttest: Gradiententest mit der Bedingung, je Rechenkern und Stärke."""
    rng = np.random.default_rng(19)
    f = aufbau(4.0, True, kern=kern, nx=7, ny=5, staerke=staerke)
    n = f.n_aktiv
    x = rng.uniform(0.2, 0.8, n)
    w = rng.standard_normal(n)
    analytisch = f.backward(x, w)
    h = 1e-6
    numerisch = np.zeros_like(x)
    for k in range(n):
        auf, ab = x.copy(), x.copy()
        auf[k] += h
        ab[k] -= h
        numerisch[k] = float(w @ (f.forward(auf) - f.forward(ab))) / (2 * h)
    assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)


@pytest.mark.skipif(not NUMBA_DA, reason="Numba fehlt")
def test_numba_und_numpy_rechnen_dasselbe():
    rng = np.random.default_rng(5)
    a = aufbau(5.0, True, kern="numpy", nx=9, ny=7)
    b = aufbau(5.0, True, kern="numba", nx=9, ny=7)
    x = rng.random(a.n_aktiv)
    w = rng.standard_normal(a.n_aktiv)
    assert np.array_equal(a.forward(x), b.forward(x))
    assert b.backward(x, w) == pytest.approx(a.backward(x, w), rel=1e-12, abs=1e-12)


def test_mehrere_adjungierte_wie_einzeln():
    rng = np.random.default_rng(7)
    f = aufbau(5.0, True, nx=9, ny=7)
    x = rng.random(f.n_aktiv)
    ws = [rng.standard_normal(f.n_aktiv) for _ in range(3)]
    zusammen = f.backward_many(x, ws)
    for w, z in zip(ws, zusammen, strict=True):
        assert z == pytest.approx(f.backward(x, w), rel=1e-12, abs=1e-14)


def test_kein_nenner_laeuft_ueber_bei_scharfem_feld():
    """Wie in `test_bruecken.py`: ein hart projiziertes Feld, keine NaN, kein Ueberlauf."""
    from voxwerk.design import HeavisideProjektion

    f = aufbau(5.0, True, nx=20, ny=8)
    feld = HeavisideProjektion(beta=64.0).forward(np.random.default_rng(4).random(f.n_aktiv))
    with np.errstate(invalid="raise", divide="raise", over="raise", under="ignore"):
        ableitung = f.backward(feld, np.ones(f.n_aktiv))
    assert np.all(np.isfinite(ableitung))


@pytest.mark.parametrize(
    "kern",
    ["numpy", pytest.param("numba", marks=pytest.mark.skipif(not NUMBA_DA, reason="Numba fehlt"))],
)
def test_die_erosion_endet_am_fixpunkt_und_rechnet_wie_alle_runden(kern):
    """Durchsicht 29.11.2026: Eine bitgleiche Stufe ist der Fixpunkt; danach keine Runde mehr.

    Gegenprobe: alle K Runden ohne Abbruch, nach der Formel in `_quer` -- dasselbe Feld.
    """
    from voxwerk.manufacturing.ueberhang import QUERNACHBARN, _versetzt

    f = aufbau(10.5, True, kern=kern)
    _, lauf = f._lauf_zu(TestUmDieEcke.sechseck().ravel())
    quer = lauf.quer[OBEN]
    assert quer.fixpunkt < f.richtung_runden, "Der Test braucht einen frueheren Fixpunkt."
    je = lauf.richtungen[OBEN]
    e = je
    for _ in range(f.richtung_runden):
        b, _ = f._schaerfe(e)
        neu = np.empty_like(je)
        for g, (richtung, *_rest) in enumerate(f._brueckengruppen):
            stoerung = (1.0 - b[g]) * quer.frei
            faktor = 1.0
            for oy, ox in QUERNACHBARN[richtung]:
                faktor = faktor * (1.0 - _versetzt(stoerung, oy, ox))
            neu[g] = je[g] * faktor
        e = neu
    if kern == "numpy":
        assert np.array_equal(quer.stufen[-1], e)
    else:  # der Kern rechnet tanh und Produkt in eigener Reihenfolge: Rundungsreste
        np.testing.assert_allclose(quer.stufen[-1], e, rtol=1e-13, atol=1e-15)
