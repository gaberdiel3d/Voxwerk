"""Tests der Funktionale und der Optimierer.

Die Pflichttests aus dem Konzept, M2: "Gesamtgradient gegen
Differenzenquotient mit festen und leeren Zonen und orthotrop; MMA und OC
treffen das Volumen; Nachgiebigkeit sinkt; geschuetzte Elemente sind keine
Variablen und zaehlen nicht zum Volumen."

Die Optimierer werden zusaetzlich an einer Aufgabe mit **bekannter Loesung**
geprueft. Nach Fehler 4 traue ich keinem Lauf, der nur plausibel aussieht: Bei
min Summe(w_e/x_e) unter Mittelwert(x) <= V* steht die Loesung geschlossen da,
und beide Optimierer muessen sie treffen.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core import Gitter, Lastfall, Zonen
from strukturoptimierer.design import Dichtefilter, Entwurfskette, HeavisideProjektion, Zonenmaske
from strukturoptimierer.fem.operator import FEOperator
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit
from strukturoptimierer.optimize import (
    Funktionale,
    Iterationswerte,
    MmaOptimierer,
    OcOptimierer,
    grauanteil,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
ISOTROP = OrthotropeKennwerte(E1_MPa=3000.0, E3_MPa=3000.0, nu12=0.33, nu13=0.33, G13_MPa=1127.8)


def kragbalken(
    nelx: int = 10,
    nely: int = 5,
    nelz: int = 3,
    *,
    mit_zonen: bool = True,
    material: OrthotropeKennwerte = ISOTROP,
    beta: float = 1.0,
) -> tuple[Zonen, Entwurfskette, Funktionale]:
    """Ein kleiner eingespannter Balken mit Last am freien Ende.

    Klein genug fuer Differenzenquotienten ueber alle Variablen.
    """
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    mitten = gitter.elementmittelpunkte()

    if mit_zonen:
        fest = mitten[:, 0] > nelx - 1.5  # Krafteinleitung, geschuetzt
        leer = (mitten[:, 0] < 1.5) & (mitten[:, 1] > nely - 1.5)
    else:
        fest = np.zeros(gitter.nel, dtype=bool)
        leer = np.zeros(gitter.nel, dtype=bool)
    zonen = Zonen(aktiv=~(fest | leer), fest=fest, leer=leer)

    knoten = gitter.knotenkoordinaten()
    eingespannt = np.flatnonzero(knoten[:, 0] < 1e-9)
    operator = FEOperator(gitter, steifigkeit(material), gitter.freiheitsgrade(eingespannt))

    kraft = np.zeros(gitter.ndof)
    frei = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[frei * 3 + 1] = -10.0 / frei.size

    kette = Entwurfskette(
        Dichtefilter(gitter, zonen, r_xy_mm=1.8),
        HeavisideProjektion(beta=beta),
        Zonenmaske(zonen),
    )
    funktionale = Funktionale(zonen, kette, operator, [Lastfall(1, kraft)], verfahren="direkt")
    return zonen, kette, funktionale


# --------------------------------------------------------------------------- #
# Grauanteil
# --------------------------------------------------------------------------- #


class TestGrauanteil:
    """Mass fuer die Unschaerfe des Entwurfs, 0 = voellig binaer, 1 = alles 0,5.

    Das Konzept verlangt, den Grauanteil zu protokollieren und als
    Abbruchbedingung zu nutzen, legt ihn aber nicht zahlenmaessig fest. Gewaehlt
    ist das uebliche Mass der Nichtdiskretheit, Mittelwert von 4 rho (1 - rho).
    """

    def test_binaeres_feld_hat_grauanteil_null(self):
        assert grauanteil(np.array([0.0, 1.0, 1.0, 0.0])) == pytest.approx(0.0)

    def test_voellig_graues_feld_hat_grauanteil_eins(self):
        assert grauanteil(np.full(10, 0.5)) == pytest.approx(1.0)

    def test_der_wert_liegt_dazwischen(self):
        assert grauanteil(np.array([0.1, 0.9])) == pytest.approx(4 * 0.1 * 0.9)

    def test_leeres_feld_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="leer"):
            grauanteil(np.array([]))


# --------------------------------------------------------------------------- #
# Funktionale
# --------------------------------------------------------------------------- #


class TestFunktionale:
    """Nachgiebigkeit und Volumen samt Ableitungen nach den Entwurfsvariablen."""

    def test_auswerten_liefert_alle_groessen(self):
        zonen, _, f = kragbalken()
        werte = f.auswerten(np.full(zonen.n_aktiv, 0.5), strafexponent=3.0)
        assert isinstance(werte, Iterationswerte)
        assert werte.nachgiebigkeit > 0.0
        assert werte.d_nachgiebigkeit.shape == (zonen.n_aktiv,)
        assert werte.d_volumenanteil.shape == (zonen.n_aktiv,)
        assert werte.dichte.shape == (zonen.nel,)
        assert 0.0 <= werte.volumenanteil <= 1.0

    def test_volumen_ist_der_mittelwert_ueber_die_aktiven_elemente(self):
        """Konzept, Schritt 7: "Volumen V = Mittelwert von rho_quer (aktiv)"."""
        zonen, kette, f = kragbalken()
        x = np.linspace(0.2, 0.8, zonen.n_aktiv)
        werte = f.auswerten(x, strafexponent=3.0)
        rho_quer = kette.zwischenwert(1)
        assert werte.volumenanteil == pytest.approx(rho_quer.mean())

    def test_geschuetzte_elemente_zaehlen_nicht_zum_volumen(self):
        """Konzept: feste Elemente "zaehlen nicht zum Volumen"."""
        zonen, _, f = kragbalken()
        assert np.any(zonen.fest)
        werte = f.auswerten(np.zeros(zonen.n_aktiv), strafexponent=3.0)
        # Die festen Elemente haben Dichte 1, das Volumen ist trotzdem null.
        assert np.allclose(werte.dichte[zonen.fest], 1.0)
        assert werte.volumenanteil == pytest.approx(0.0, abs=1e-12)

    def test_geschuetzte_elemente_sind_keine_variablen(self):
        """Ihre Ableitung taucht in keinem Gradienten auf."""
        zonen, _, f = kragbalken()
        werte = f.auswerten(np.full(zonen.n_aktiv, 0.5), strafexponent=3.0)
        assert werte.d_nachgiebigkeit.size == zonen.n_aktiv
        assert zonen.n_aktiv < zonen.nel  # es gibt wirklich geschuetzte Elemente

    def test_feste_elemente_tragen_aber_zur_steifigkeit_bei(self):
        """Konzept: "Feste Elemente tragen zur Steifigkeitsmatrix bei"."""
        zonen, _, f = kragbalken()
        werte = f.auswerten(np.zeros(zonen.n_aktiv), strafexponent=3.0)
        assert np.isfinite(werte.nachgiebigkeit)
        assert np.allclose(werte.dichte[zonen.fest], 1.0)

    def test_mehr_material_macht_steifer(self):
        """Sachprobe: Die Nachgiebigkeit faellt monoton mit der Dichte."""
        zonen, _, f = kragbalken()
        werte = [
            f.auswerten(np.full(zonen.n_aktiv, a), strafexponent=3.0).nachgiebigkeit
            for a in (0.3, 0.5, 0.8)
        ]
        assert werte[0] > werte[1] > werte[2]

    @pytest.mark.parametrize(
        "mit_zonen,material,beta",
        [
            (False, ISOTROP, 1.0),
            (True, ISOTROP, 1.0),
            (True, ISOTROP, 4.0),
            (True, PLA, 2.0),
        ],
        ids=["ohne Zonen", "mit Zonen", "mit Zonen, beta=4", "orthotrop"],
    )
    def test_gesamtgradient_gegen_den_differenzenquotienten(self, mit_zonen, material, beta):
        """Konzept M2: Gesamtgradient mit festen und leeren Zonen und orthotrop.

        Zentraler Differenzenquotient ueber **alle** Entwurfsvariablen. Das
        Gitter ist klein gewaehlt, damit das bezahlbar bleibt.
        """
        zonen, _, f = kragbalken(6, 4, 2, mit_zonen=mit_zonen, material=material, beta=beta)
        rng = np.random.default_rng(4711)
        x = 0.3 + 0.4 * rng.random(zonen.n_aktiv)
        p = 3.0

        werte = f.auswerten(x, strafexponent=p)
        h = 1e-6
        for i in range(x.size):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += h
            zurueck[i] -= h
            dc = (
                f.auswerten(vor, strafexponent=p).nachgiebigkeit
                - f.auswerten(zurueck, strafexponent=p).nachgiebigkeit
            ) / (2 * h)
            dv = (
                f.auswerten(vor, strafexponent=p).volumenanteil
                - f.auswerten(zurueck, strafexponent=p).volumenanteil
            ) / (2 * h)
            assert werte.d_nachgiebigkeit[i] == pytest.approx(dc, rel=2e-4, abs=1e-8), (
                f"Nachgiebigkeitsgradient, Variable {i}"
            )
            assert werte.d_volumenanteil[i] == pytest.approx(dv, rel=1e-6, abs=1e-12), (
                f"Volumengradient, Variable {i}"
            )

    def test_volumenanteil_ohne_fe_stimmt_mit_der_auswertung_ueberein(self):
        """Fuer die OC-Bisektion gibt es den Volumenanteil ohne FE-Loesung."""
        zonen, _, f = kragbalken()
        x = np.linspace(0.1, 0.9, zonen.n_aktiv)
        assert f.volumenanteil(x) == pytest.approx(f.auswerten(x, strafexponent=3.0).volumenanteil)

    def test_strafexponent_wirkt(self):
        """Mit p = 1 ist graues Material voll wirksam, mit p = 3 bestraft."""
        zonen, _, f = kragbalken()
        x = np.full(zonen.n_aktiv, 0.5)
        weich = f.auswerten(x, strafexponent=3.0).nachgiebigkeit
        steif = f.auswerten(x, strafexponent=1.0).nachgiebigkeit
        assert weich > steif

    def test_falsche_laenge_wird_abgelehnt(self):
        zonen, _, f = kragbalken()
        with pytest.raises(ValueError, match="Form"):
            f.auswerten(np.zeros(zonen.n_aktiv + 1), strafexponent=3.0)


# --------------------------------------------------------------------------- #
# Optimierer -- gegen eine Aufgabe mit bekannter Loesung
# --------------------------------------------------------------------------- #


class Modellaufgabe:
    """min Summe(w_e / x_e) unter Mittelwert(x) <= V*.

    Steht stellvertretend fuer eine Nachgiebigkeit: faellt mit x, konvex, und
    die Volumenbedingung ist im Optimum aktiv. Die Loesung folgt aus der
    Lagrange-Bedingung w_e / x_e^2 = const, also x_e proportional zu sqrt(w_e),
    skaliert auf den Mittelwert V*.
    """

    def __init__(self, n: int = 24, ziel: float = 0.4, saat: int = 1):
        self.n = n
        self.ziel = ziel
        self.w = 1.0 + np.random.default_rng(saat).random(n)
        self.exakt = np.sqrt(self.w)
        self.exakt *= ziel / self.exakt.mean()
        self.f0 = float(np.sum(self.w / np.full(n, ziel)))

    def werte(self, x: np.ndarray):
        """Zielwert (auf den Startwert normiert), Gradient, Bedingung, Gradient."""
        f = float(np.sum(self.w / x)) / self.f0
        df = -self.w / x**2 / self.f0
        g = np.array([x.mean() / self.ziel - 1.0])
        dg = np.full((1, self.n), 1.0 / (self.n * self.ziel))
        return f, df, g, dg


class TestOptimierer:
    """Konzept M2: "MMA und OC treffen das Volumen"."""

    def laufe(self, optimierer, aufgabe: Modellaufgabe, schritte: int = 80) -> np.ndarray:
        x = np.full(aufgabe.n, aufgabe.ziel)
        for _ in range(schritte):
            f, df, g, dg = aufgabe.werte(x)
            x = optimierer.schritt(x, f, df, g, dg)
        return x

    def test_oc_trifft_das_volumen_und_die_bekannte_loesung(self):
        aufgabe = Modellaufgabe()
        oc = OcOptimierer(
            ziel_volumenanteil=aufgabe.ziel,
            volumen=lambda x: float(x.mean()),
        )
        x = self.laufe(oc, aufgabe)
        assert x.mean() == pytest.approx(aufgabe.ziel, abs=1e-9)
        assert np.abs(x - aufgabe.exakt).max() < 1e-6

    def test_mma_trifft_das_volumen_und_die_bekannte_loesung(self):
        aufgabe = Modellaufgabe()
        mma = MmaOptimierer(anzahl_variablen=aufgabe.n, anzahl_bedingungen=1)
        x = self.laufe(mma, aufgabe)
        assert x.mean() == pytest.approx(aufgabe.ziel, abs=1e-6)
        assert np.abs(x - aufgabe.exakt).max() < 1e-5

    def test_beide_optimierer_erreichen_denselben_zielwert(self):
        """Konzept-Abnahme: MMA und OC erreichen vergleichbare Nachgiebigkeit."""
        aufgabe = Modellaufgabe()
        oc = OcOptimierer(ziel_volumenanteil=aufgabe.ziel, volumen=lambda x: float(x.mean()))
        mma = MmaOptimierer(anzahl_variablen=aufgabe.n, anzahl_bedingungen=1)
        f_oc = float(np.sum(aufgabe.w / self.laufe(oc, aufgabe)))
        f_mma = float(np.sum(aufgabe.w / self.laufe(mma, aufgabe)))
        assert f_oc == pytest.approx(f_mma, rel=1e-6)

    def test_oc_haelt_die_bewegungsgrenze_ein(self):
        """Konzept: Bewegungsgrenze 0,2."""
        aufgabe = Modellaufgabe()
        oc = OcOptimierer(
            ziel_volumenanteil=aufgabe.ziel,
            volumen=lambda x: float(x.mean()),
            bewegungsgrenze=0.2,
        )
        x = np.full(aufgabe.n, aufgabe.ziel)
        f, df, g, dg = aufgabe.werte(x)
        assert np.abs(oc.schritt(x, f, df, g, dg) - x).max() <= 0.2 + 1e-12

    def test_mma_haelt_die_bewegungsgrenze_ein(self):
        aufgabe = Modellaufgabe()
        mma = MmaOptimierer(anzahl_variablen=aufgabe.n, anzahl_bedingungen=1, bewegungsgrenze=0.2)
        x = np.full(aufgabe.n, aufgabe.ziel)
        f, df, g, dg = aufgabe.werte(x)
        assert np.abs(mma.schritt(x, f, df, g, dg) - x).max() <= 0.2 + 1e-12

    def test_beide_bleiben_in_den_schranken(self):
        aufgabe = Modellaufgabe(ziel=0.15)
        for opt in (
            OcOptimierer(ziel_volumenanteil=aufgabe.ziel, volumen=lambda x: float(x.mean())),
            MmaOptimierer(anzahl_variablen=aufgabe.n, anzahl_bedingungen=1),
        ):
            x = self.laufe(opt, aufgabe, schritte=40)
            assert x.min() >= 1e-3 - 1e-12
            assert x.max() <= 1.0 + 1e-12

    def test_oc_meldet_ein_ausserhalb_der_schranken_unerreichbares_ziel(self):
        """Kein stilles Verfehlen: Liegt V* ueber x_max, bricht der Schritt ab."""
        aufgabe = Modellaufgabe()
        oc = OcOptimierer(
            ziel_volumenanteil=0.9,
            volumen=lambda x: float(x.mean()),
            x_max=0.5,  # damit ist 0,9 grundsaetzlich unerreichbar
        )
        x = np.full(aufgabe.n, 0.4)
        f, df, g, dg = aufgabe.werte(x)
        with pytest.raises(ValueError, match="Zielvolumen"):
            oc.schritt(x, f, df, g, dg)

    def test_oc_geht_bei_der_bewegungsgrenze_so_weit_wie_erlaubt(self):
        """Nur die Bewegungsgrenze im Weg: kein Fehler, sondern ein Teilschritt.

        Das Ziel 0,9 ist bei Start 0,2 und Bewegungsgrenze 0,2 erst nach
        mehreren Schritten erreichbar. Abzubrechen waere falsch -- die naechste
        Iteration holt den Rest.
        """
        aufgabe = Modellaufgabe(ziel=0.9)
        oc = OcOptimierer(ziel_volumenanteil=0.9, volumen=lambda x: float(x.mean()))
        x = np.full(aufgabe.n, 0.2)
        for _ in range(4):
            f, df, g, dg = aufgabe.werte(x)
            neu = oc.schritt(x, f, df, g, dg)
            assert np.abs(neu - x).max() <= 0.2 + 1e-12
            x = neu
        assert x.mean() == pytest.approx(0.9, abs=1e-9)

    @pytest.mark.parametrize("grenze", [0.0, -0.1])
    def test_unbrauchbare_bewegungsgrenze_wird_abgelehnt(self, grenze):
        with pytest.raises(ValueError, match="Bewegungsgrenze"):
            OcOptimierer(ziel_volumenanteil=0.4, volumen=lambda x: 0.0, bewegungsgrenze=grenze)

    def test_oc_braucht_eine_volumenfunktion(self):
        """Das Konzept verlangt die Bisektion auf V, nicht auf eine Naeherung."""
        with pytest.raises(TypeError):
            OcOptimierer(ziel_volumenanteil=0.4)  # type: ignore[call-arg]


class TestOptimiererAmBalken:
    """Ein paar echte Schritte am FE-Modell -- die Nachgiebigkeit muss sinken."""

    def test_nachgiebigkeit_sinkt_und_das_volumen_wird_getroffen(self):
        """Konzept M2: "Nachgiebigkeit sinkt"."""
        ziel = 0.4
        zonen, _, f = kragbalken(12, 6, 3)
        x = np.full(zonen.n_aktiv, ziel)
        start = f.auswerten(x, strafexponent=3.0)
        c0 = start.nachgiebigkeit

        for optimierer in (
            OcOptimierer(ziel_volumenanteil=ziel, volumen=f.volumenanteil),
            MmaOptimierer(anzahl_variablen=zonen.n_aktiv, anzahl_bedingungen=1),
        ):
            x = np.full(zonen.n_aktiv, ziel)
            letzte = c0
            for _ in range(25):
                werte = f.auswerten(x, strafexponent=3.0)
                x = optimierer.schritt(
                    x,
                    werte.nachgiebigkeit / c0,
                    werte.d_nachgiebigkeit / c0,
                    np.array([werte.volumenanteil / ziel - 1.0]),
                    (werte.d_volumenanteil / ziel)[None, :],
                )
                letzte = werte.nachgiebigkeit
            ende = f.auswerten(x, strafexponent=3.0)
            assert ende.nachgiebigkeit < c0, f"{type(optimierer).__name__} wurde nicht steifer"
            assert ende.volumenanteil == pytest.approx(ziel, abs=5e-3), (
                f"{type(optimierer).__name__} verfehlt das Volumen"
            )
            assert letzte > 0.0


class TestLastknotenVorDemLauf:
    def _aufgabe(self, dichten: np.ndarray):
        from types import SimpleNamespace

        gitter = Gitter(2, 1, 1, h_mm=1.0)
        zonen = Zonen(
            aktiv=np.ones(gitter.nel, dtype=bool),
            fest=np.zeros(gitter.nel, dtype=bool),
            leer=np.zeros(gitter.nel, dtype=bool),
        )
        kraft = np.zeros(gitter.ndof)
        kraft[0] = 1.0  # Knoten 0 hängt nur am ersten Element.
        kette = SimpleNamespace(forward=lambda _x: dichten)
        return SimpleNamespace(
            gitter=gitter,
            zonen=zonen,
            lastfaelle=(Lastfall(nummer=1, kraft_N=kraft),),
            kette=kette,
        )

    def test_knoten_ohne_tragendes_element_wird_erkannt(self):
        from strukturoptimierer.optimize.lauf import lastknoten_ohne_tragendes_material

        aufgabe = self._aufgabe(np.array([0.004975, 1.0]))
        betroffen = lastknoten_ohne_tragendes_material(aufgabe, aufgabe.kette)
        assert betroffen == {1: [0]}

    def test_ein_tragendes_nachbarelement_genuegt(self):
        from strukturoptimierer.optimize.lauf import lastknoten_ohne_tragendes_material

        aufgabe = self._aufgabe(np.ones(2))
        assert lastknoten_ohne_tragendes_material(aufgabe, aufgabe.kette) == {}

    def test_warnungen_in_der_reihenfolge_aufgabe_vorab_ergebnis(self):
        from types import SimpleNamespace

        from strukturoptimierer.optimize.lauf import Laufergebnis

        lauf = Laufergebnis(
            aufgabe=SimpleNamespace(warnungen=["Aufgabe"]),
            ergebnis=SimpleNamespace(warnungen=["Ergebnis"]),
            kette=None,
            funktionale=None,
            r_xy_mm=1.0,
            vorabwarnungen=("Vorab",),
        )
        assert lauf.warnungen == ("Aufgabe", "Vorab", "Ergebnis")

    def test_fuehre_lauf_aus_legt_die_vorabwarnung_ab(self, monkeypatch):
        """Ohne FE-Rechnung: Kette, Funktionale und Schleife sind ersetzt."""
        from types import SimpleNamespace

        from strukturoptimierer.optimize import lauf as lauf_modul

        kette = object()
        monkeypatch.setattr(lauf_modul, "baue_entwurfskette", lambda _a, beta_start: kette)
        monkeypatch.setattr(lauf_modul, "baue_funktionale", lambda *_a, **_k: "funktionale")

        def ohne_material(_aufgabe, k):
            assert k is kette
            return {2: [4, 7, 9]}

        monkeypatch.setattr(lauf_modul, "lastknoten_ohne_tragendes_material", ohne_material)
        monkeypatch.setattr(
            lauf_modul,
            "optimiere",
            lambda *_a, **_k: SimpleNamespace(warnungen=("Ergebnis",)),
        )
        aufgabe = SimpleNamespace(
            warnungen=("Aufgabe",),
            drucker=SimpleNamespace(
                min_durchmesser_xy_mm=3.0, geforderter_mindestdurchmesser_mm=3.0
            ),
            gitter=SimpleNamespace(h_mm=1.0),
            ziel=SimpleNamespace(verbleibender_anteil=0.4),
        )

        ergebnis = lauf_modul.fuehre_lauf_aus(aufgabe)

        assert len(ergebnis.vorabwarnungen) == 1
        vorab = ergebnis.vorabwarnungen[0]
        assert "3 Lastknoten in Lastfall 2" in vorab
        assert ergebnis.warnungen == ("Aufgabe", vorab, "Ergebnis")
