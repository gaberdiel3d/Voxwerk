# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Reduziert robuste Formulierung b1n mit Umschaltung (`optimize/robust.py`).

Konzept, "Mindestgroesse", Absatz "Reduziert robuste Formulierung (Variante
b1n ...)": ab der Umschaltung c und Versagensindex am erodierten Entwurf
(eta 0,75, danach Ueberhangfilter und Zonenmaske; eine FE-Loesung), Volumen
am dilatierten (eta 0,25) **ohne** Ueberhangfilter gegen V*_dil = V* V_dil /
V_int (Gl. 13), gesetzt bei der Umschaltung und alle 10 Iterationen
nachgefuehrt. Umschaltung ab p = 3 und beta >= 4, sobald der Grauanteil
hoechstens 0,30 betraegt; nie zurueck; nie erreicht heisst Kette ohne b1n
und eine Meldung.

Geprueft wird jedes Stueck einzeln und dann der Lauf: Kriterium, Gl. 13 und
Takt, Gradienten, die Groessen gegen eine **unabhaengig** gebaute Kette,
Checkpoint und Fortsetzung, und dass ein Lauf ohne Umschaltung bitgleich
bleibt. Die Aufgaben sind klein (wenige hundert Elemente, direkter Loeser).
"""

from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pytest

from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.core.problem import wirksamer_mindestdurchmesser
from voxwerk.design import (
    Dichtefilter,
    Entwurfskette,
    HeavisideProjektion,
    Zonenmaske,
)
from voxwerk.design.stufen import radius_aus_mindestdurchmesser
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
from voxwerk.optimize import Konstanten
from voxwerk.optimize.funktionale import Iterationswerte
from voxwerk.optimize.lauf import (
    baue_entwurfskette,
    baue_funktionale,
    fuehre_lauf_aus,
    lastschutz_der_aufgabe,
)
from voxwerk.optimize.robust import (
    RobusteFormulierung,
    RobusterAbschluss,
    Umschaltzustand,
    interne_konstanten,
    kennung,
    schranke_dilatiert,
    stufe_erreicht,
)
from voxwerk.optimize.schleife import (
    Checkpoint,
    Protokollzeile,
    lies_checkpoint,
    nebenbedingungen,
    optimiere,
    schreibe_checkpoint,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)

# Schnelle Fortsetzung: p = 3 ab Iteration 8, beta = 4 ab 6, 8 ab 9, 16 ab 12.
# Die Stufe der Umschaltung ist damit Iteration 8.
# Die Platte ist winzig: Der erodierte Entwurf (eta 0,75, Filterradius 2,5 mm, 1 mm Voxel) frisst
# die belastete Kante weg. Die Pruefung des Lastwegs vor der Umschaltung (17.11.2026, siehe
# `test_umschaltung_zusammenhang.py`) wuerde hier die Umschaltung verhindern; diese Tests pruefen
# den Ablauf der Umschaltung, deshalb gilt dort eine sehr kleine Schwelle.
SCHNELL = {"strafexponent_alle": 2, "beta_alle": 3, "umschalt_zusammenhang": 0.01}
STUFE = 8


# Dieselbe Platte in mm (8 x 5 x 4) mit Voxelkante 0,5 statt 1: Seit der
# Rechenuntergrenze 3 h (08.11.2026) rechnet der Lauf bei d_min = 1,5 mm nur mit
# h <= 0,5 mm mit dem Filterradius, den die Tests meinen.
FEIN = {"nelx": 16, "nely": 10, "nelz": 8, "h": 0.5}


def aufgabe(
    nelx: int = 8, nely: int = 5, nelz: int = 4, bruecke: float = 0.0, h: float = 1.0
) -> Aufgabe:
    """Kragarm, links eingespannt, Last unten rechts; 160 Elemente (Standard)."""
    gitter = Gitter(nelx, nely, nelz, h_mm=h)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx * h - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -50.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(
            aktiv=np.ones(nel, dtype=bool),
            fest=np.zeros(nel, dtype=bool),
            leer=np.zeros(nel, dtype=bool),
        ),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=bruecke,
            min_durchmesser_xy_mm=1.5,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def robust_zu(a: Aufgabe, k: Konstanten, beta: float = 4.0, mit_festigkeit: bool = False):
    """Scharfe Funktionale (direkt, ohne Suchtoleranz und Warmstart) samt b1n."""
    f = baue_funktionale(
        a, baue_entwurfskette(a, beta_start=beta), verfahren="direkt", mit_festigkeit=mit_festigkeit
    )
    return f, RobusteFormulierung(f, a.ziel.verbleibender_anteil, k)


def umgeschaltet(r: RobusteFormulierung, schranke: float | None = 0.5) -> None:
    r.zustand = replace(
        r.zustand, iteration=STUFE, grauanteil=0.2, schranke_dil=schranke, aufrufe=1
    )


# --------------------------------------------------------------------------- #
# Gl. 13 und Konstanten
# --------------------------------------------------------------------------- #


class TestGleichung13:
    def test_der_wert(self):
        assert schranke_dilatiert(0.4, 0.6, 0.5) == pytest.approx(0.48, rel=1e-15)

    def test_der_mittlere_entwurf_traegt_beim_setzen_genau_das_ziel(self):
        """V_dil / V*_dil = V_int / V*: Das ist der Sinn von Gl. 13."""
        ziel, v_dil, v_int = 0.35, 0.47, 0.33
        assert v_dil / schranke_dilatiert(ziel, v_dil, v_int) == pytest.approx(v_int / ziel)

    @pytest.mark.parametrize("v_int", [0.0, -0.1, float("nan")])
    def test_ein_leerer_mittlerer_entwurf_wird_gemeldet(self, v_int):
        with pytest.raises(ValueError):
            schranke_dilatiert(0.4, 0.5, v_int)

    def test_ein_ungueltiges_ziel_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Zielvolumenanteil"):
            schranke_dilatiert(1.5, 0.5, 0.4)


class TestKonstanten:
    def test_die_werte_des_konzepts(self):
        k = Konstanten()
        assert k.umschalt_strafexponent == 3.0
        assert k.umschalt_beta == 4.0
        assert k.umschalt_grauanteil == 0.30
        assert (k.eta_erodiert, k.eta_dilatiert) == (0.75, 0.25)
        assert k.schranke_alle == 1

    @pytest.mark.parametrize(
        "falsch",
        [
            {"umschalt_grauanteil": 0.0},
            {"umschalt_grauanteil": 1.2},
            {"eta_erodiert": 0.4},
            {"eta_dilatiert": 0.6},
            {"schranke_alle": 0},
            {"umschalt_beta": 0.0},
        ],
    )
    def test_unsinnige_werte_werden_abgewiesen(self, falsch):
        with pytest.raises(ValueError):
            Konstanten(**falsch)

    def test_die_kennung_nennt_alle_werte_von_b1n(self):
        text = kennung(Konstanten())
        for teil in ("0.75/0.25", "p >= 3", "beta >= 4", "<= 0.3", "alle 1 "):
            assert teil in text

    def test_die_kennung_haengt_nicht_an_der_iterationszahl(self):
        assert kennung(Konstanten(max_iterationen=7)) == kennung(Konstanten())

    def test_die_berichtskonstanten_stehen_mit_bedeutung_da(self):
        werte = interne_konstanten(Konstanten())
        assert set(werte) == {
            "Umschaltung auf b1n",
            "eta erodiert / dilatiert",
            "Zusammenhang vor der Umschaltung",
            "Lose Lastknoten bei b1n",
            "Nachführung V*_dil",
            "Erodierter Entwurf",
            "beta nach der Umschaltung",
        }
        assert werte["Erodierter Entwurf"][0] == "gedrucktes Teil erodiert"
        assert werte["beta nach der Umschaltung"][0].startswith("fest")
        adaptiv = interne_konstanten(Konstanten(beta_adaptiv=True))["beta nach der Umschaltung"]
        assert adaptiv[0].startswith("adaptiv")
        assert "0.3" in werte["Umschaltung auf b1n"][0]
        assert all(bedeutung for _, bedeutung in werte.values())


# --------------------------------------------------------------------------- #
# Umschaltkriterium
# --------------------------------------------------------------------------- #


class TestStufe:
    def test_mit_den_vorgaben_ist_es_iteration_50(self):
        """p = 3 ab 40, beta = 4 ab 50: der gemessene Umschaltpunkt."""
        k = Konstanten()
        assert not stufe_erreicht(k, 49)
        assert stufe_erreicht(k, 50)
        assert stufe_erreicht(k, 149)

    def test_beta_allein_genuegt_nicht(self):
        k = Konstanten(strafexponent_alle=100, beta_alle=1)
        assert k.beta(10) >= 4.0
        assert not stufe_erreicht(k, 10)


class TestKriterium:
    def test_ohne_vorigen_grauanteil_wird_nicht_umgeschaltet(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        assert not r.pruefe_umschaltung(STUFE)
        assert r.zustand.pruefungen == 0

    def test_vor_der_stufe_zaehlt_der_grauanteil_nicht(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.01)
        assert not r.pruefe_umschaltung(STUFE - 1)
        assert r.zustand.pruefungen == 0
        assert not r.zustand.umgeschaltet

    def test_ueber_der_schwelle_wird_geprueft_aber_nicht_umgeschaltet(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.31)
        assert not r.pruefe_umschaltung(STUFE)
        r.merke_grauanteil(0.35)
        assert not r.pruefe_umschaltung(STUFE + 1)
        assert r.zustand.pruefungen == 2
        assert r.zustand.kleinster_grauanteil == pytest.approx(0.31)

    def test_genau_an_der_schwelle_wird_umgeschaltet(self):
        """ "höchstens 0,30" -- also einschliesslich."""
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.30)
        assert r.pruefe_umschaltung(STUFE + 3)
        z = r.zustand
        assert (z.iteration, z.grauanteil, z.schranke_dil, z.aufrufe) == (STUFE + 3, 0.30, None, 0)

    def test_einmal_umgeschaltet_nie_zurueck(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.1)
        assert r.pruefe_umschaltung(STUFE)
        for i, grau in enumerate((0.9, 0.99, 1.0), start=STUFE + 1):
            r.merke_grauanteil(grau)
            assert r.pruefe_umschaltung(i)
        assert r.zustand.iteration == STUFE
        assert r.zustand.grauanteil == pytest.approx(0.1)

    def test_die_meldungen(self):
        k = Konstanten()
        nie_auf_der_stufe = Umschaltzustand(grauanteil_zuletzt=0.5)
        assert "nicht erreicht" in nie_auf_der_stufe.meldung(k)
        nie_grau_genug = Umschaltzustand(pruefungen=7, kleinster_grauanteil=0.412)
        text = nie_grau_genug.meldung(k)
        assert "nicht eingeschaltet" in text and "0.412" in text and "7 Iterationen" in text
        an = Umschaltzustand(iteration=50, grauanteil=0.283)
        assert "ab Iteration 50" in an.meldung(k) and "0.283" in an.meldung(k)


# --------------------------------------------------------------------------- #
# Schranke und Takt
# --------------------------------------------------------------------------- #


class TestTakt:
    def test_gesetzt_bei_der_umschaltung_und_alle_zehn_aufrufe(self):
        k = Konstanten(**SCHNELL, schranke_alle=10)  # der Takt selbst, unabhaengig von der Vorgabe
        _, r = robust_zu(aufgabe(), k)
        r.merke_grauanteil(0.1)
        r.pruefe_umschaltung(STUFE)
        ziel = r.ziel
        schranken = []
        for aufruf in range(25):
            v_dil, v_int = 0.5 + 0.001 * aufruf, 0.4 - 0.002 * aufruf
            schranken.append(r._schranke(v_dil, v_int, nachfuehren=True))
            erwartet_bei = aufruf - aufruf % 10
            v_d, v_i = 0.5 + 0.001 * erwartet_bei, 0.4 - 0.002 * erwartet_bei
            assert schranken[-1] == schranke_dilatiert(ziel, v_d, v_i), aufruf
        assert len(set(schranken)) == 3
        assert r.zustand.aufrufe == 25

    def test_ohne_nachfuehren_steht_die_schranke_still(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        umgeschaltet(r, schranke=0.55)
        vorher = r.zustand
        assert r._schranke(0.9, 0.1, nachfuehren=False) == 0.55
        assert r.zustand == vorher

    def test_vor_der_umschaltung_gibt_es_keine_schranke(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        with pytest.raises(RuntimeError, match="vor der Umschaltung"):
            r._schranke(0.5, 0.4, nachfuehren=True)

    def test_ohne_nachfuehren_und_ohne_schranke_ist_es_ein_fehler(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        umgeschaltet(r, schranke=None)
        with pytest.raises(RuntimeError, match="noch nicht gesetzt"):
            r._schranke(0.5, 0.4, nachfuehren=False)

    def test_neue_schranke_behaelt_die_umschaltung(self):
        z = Umschaltzustand(iteration=50, grauanteil=0.28, schranke_dil=0.6, aufrufe=37)
        neu = z.neue_schranke()
        assert neu.umgeschaltet and neu.iteration == 50
        assert neu.schranke_dil is None and neu.aufrufe == 0


class TestNebenbedingung:
    def werte(self, v: float, schranke: float | None) -> Iterationswerte:
        return Iterationswerte(
            nachgiebigkeit=1.0,
            d_nachgiebigkeit=np.zeros(3),
            volumenanteil=v,
            d_volumenanteil=np.array([1.0, 2.0, 3.0]),
            dichte=np.zeros(3),
            grauanteil=0.0,
            volumenschranke=schranke,
        )

    def test_mit_schranke_wird_auf_sie_normiert(self):
        g, dg = nebenbedingungen(self.werte(0.6, 0.5), ziel_volumenanteil=0.4)
        assert g[0] == pytest.approx(0.6 / 0.5 - 1.0)
        assert dg[0] == pytest.approx(np.array([1.0, 2.0, 3.0]) / 0.5)

    def test_ohne_schranke_wie_bisher_auf_das_ziel(self):
        g, dg = nebenbedingungen(self.werte(0.6, None), ziel_volumenanteil=0.4)
        assert g[0] == 0.6 / 0.4 - 1.0
        assert np.array_equal(dg[0], np.array([1.0, 2.0, 3.0]) / 0.4)

    def test_eine_unsinnige_schranke_wird_abgewiesen(self):
        with pytest.raises(ValueError, match="Volumenschranke"):
            nebenbedingungen(self.werte(0.6, 0.0), ziel_volumenanteil=0.4)


# --------------------------------------------------------------------------- #
# Die Groessen gegen eine unabhaengig gebaute Kette
# --------------------------------------------------------------------------- #


def unabhaengige_kette(
    a: Aufgabe, eta: float, beta: float, mit_ueberhang: bool, erst_drucken: bool = False
) -> Entwurfskette:
    """Von Hand, nicht aus `RobusteFormulierung`: eigene Stufenobjekte.

    `erst_drucken` (28.11.2026): Der mittlere Entwurf (eta 0,5) geht durch den Ueberhangfilter,
    das gedruckte Teil danach noch einmal durch den Dichtefilter und die Projektion mit `eta`.
    """
    d = a.drucker

    def dichtefilter() -> Dichtefilter:
        return Dichtefilter(
            a.gitter,
            a.zonen,
            r_xy_mm=radius_aus_mindestdurchmesser(
                wirksamer_mindestdurchmesser(d.min_durchmesser_xy_mm, a.gitter.h_mm).wert
            ),
        )

    stufen = [dichtefilter(), HeavisideProjektion(beta=beta, eta=0.5 if erst_drucken else eta)]
    if mit_ueberhang:
        stufen.append(
            Ueberhangfilter(
                a.gitter,
                a.zonen,
                winkel_grad=d.ueberhangwinkel_grad,
                lastschutz=lastschutz_der_aufgabe(a),
            )
        )
    if erst_drucken:
        stufen += [dichtefilter(), HeavisideProjektion(beta=beta, eta=eta)]
    stufen.append(Zonenmaske(a.zonen))
    return Entwurfskette(*stufen)


class TestGegenUnabhaengigeKette:
    """Was das Konzept sagt, nachgebaut: eta 0,75 mit Ueberhangfilter fuer c und
    Festigkeit, eta 0,25 ohne ihn fuer das Volumen, eta 0,5 fuer den Druck."""

    BETA = 4.0

    def x(self, n: int) -> np.ndarray:
        return np.clip(0.7 + 0.2 * np.random.default_rng(5).standard_normal(n), 0.05, 0.95)

    def test_c_am_erodierten_entwurf_volumen_am_dilatierten_ohne_ueberhangfilter(self):
        a = aufgabe(bruecke=3.0)
        f, r = robust_zu(a, Konstanten(), beta=self.BETA, mit_festigkeit=True)
        umgeschaltet(r)
        x = self.x(a.zonen.n_aktiv)
        w = r.auswerten(x, strafexponent=3.0, nachfuehren=False)

        ero = baue_funktionale(
            a,
            unabhaengige_kette(a, 0.75, self.BETA, mit_ueberhang=True, erst_drucken=True),
            verfahren="direkt",
            mit_festigkeit=True,
        ).auswerten(x, 3.0, nachfuehren=False)
        assert w.nachgiebigkeit == pytest.approx(ero.nachgiebigkeit, rel=1e-12)
        assert w.festigkeit[0].wert == pytest.approx(ero.festigkeit[0].wert, rel=1e-12)
        assert w.d_nachgiebigkeit == pytest.approx(ero.d_nachgiebigkeit, rel=1e-10, abs=1e-14)

        dil = unabhaengige_kette(a, 0.25, self.BETA, mit_ueberhang=False)
        dil.forward(x)
        assert w.volumenanteil == pytest.approx(float(dil.zwischenwert(1).mean()), rel=1e-14)
        assert w.volumenschranke == 0.5

        mitte = unabhaengige_kette(a, 0.5, self.BETA, mit_ueberhang=True)
        dichte = mitte.forward(x)
        assert np.array_equal(w.dichte, dichte)
        assert w.volumen_gedruckt == pytest.approx(float(mitte.zwischenwert(2).mean()), rel=1e-14)
        assert w.gedrucktes_volumen == w.volumen_gedruckt

        exakt = unabhaengige_kette(a, 0.25, self.BETA, mit_ueberhang=True)
        exakt.forward(x)
        assert r.volumen_dilatiert_exakt(x) == pytest.approx(
            float(exakt.zwischenwert(2).mean()), rel=1e-14
        )

    def test_eine_fe_loesung_je_auswertung(self):
        a = aufgabe()
        _, r = robust_zu(a, Konstanten(), beta=self.BETA, mit_festigkeit=True)
        umgeschaltet(r)
        w = r.auswerten(self.x(a.zonen.n_aktiv), 3.0, nachfuehren=False)
        arten = [b.art for b in w.loesungen]
        assert arten.count("zustand") == len(a.lastfaelle)

    def test_beta_folgt_der_mittleren_projektion(self):
        a = aufgabe()
        f, r = robust_zu(a, Konstanten(), beta=1.0)
        umgeschaltet(r)
        f.kette.stufen[1].beta = 8.0
        r.auswerten(self.x(a.zonen.n_aktiv), 3.0, nachfuehren=False)
        # Erst drucken, dann erodieren: die erodierende Projektion steht hinter dem Filter.
        assert r.ero.stufen[4].beta == 8.0 and r.dil.stufen[1].beta == 8.0
        assert (r.ero.stufen[4].eta, r.dil.stufen[1].eta) == (0.75, 0.25)

    def test_der_ueberhangfilter_ist_geteilt_nicht_kopiert(self):
        a = aufgabe()
        f, r = robust_zu(a, Konstanten())
        assert r.ero.stufen[2] is f.kette.stufen[2]
        assert r.ero.stufen[0] is f.kette.stufen[0]
        assert not any(isinstance(s, Ueberhangfilter) for s in r.dil.stufen)


class TestErstDruckenDannErodieren:
    """Nutzer, 28.11.2026: Die Erosion prüft das **gedruckte** Teil.

    Gemessen am Fontblock (`spikes/b1n_lastweg_untersuchen.py`): erodiert und danach durch den
    Überhangfilter hingen alle 2.095 Lastknoten lose (Kaskade über die Schichten), das gedruckte
    Teil erodiert keinen. Die erodierte Kette ist deshalb: mittlerer Entwurf, Überhangfilter,
    noch einmal Dichtefilter und erodierende Projektion, Zonen.
    """

    def test_die_stufen_der_erodierten_kette(self):
        a = aufgabe()
        f, r = robust_zu(a, Konstanten())
        arten = [type(s).__name__ for s in r.ero.stufen]
        assert arten == [
            "Dichtefilter",
            "HeavisideProjektion",
            "Ueberhangfilter",
            "Dichtefilter",
            "HeavisideProjektion",
            "Zonenmaske",
        ]
        assert r.ero.stufen[1] is f.kette.stufen[1]  # die mittlere Projektion
        assert r.ero.stufen[3] is f.kette.stufen[0]  # derselbe Dichtefilter
        assert sum(isinstance(s, Ueberhangfilter) for s in r.ero.stufen) == 1

    def test_die_alte_reihenfolge_bleibt_waehlbar(self):
        a = aufgabe()
        _, r = robust_zu(a, Konstanten(b1n_gedruckt_erodieren=False))
        arten = [type(s).__name__ for s in r.ero.stufen]
        assert arten == ["Dichtefilter", "HeavisideProjektion", "Ueberhangfilter", "Zonenmaske"]

    def test_die_kennung_unterscheidet_beide(self):
        from voxwerk.optimize.robust import kennung

        assert kennung(Konstanten()) != kennung(Konstanten(b1n_gedruckt_erodieren=False))

    def test_ohne_ueberhangfilter_aendert_sich_nichts(self):
        a = aufgabe()
        a = replace(a, drucker=replace(a.drucker, ueberhangwinkel_grad=90.0))
        _, r = robust_zu(a, Konstanten())
        arten = [type(s).__name__ for s in r.ero.stufen]
        assert "Ueberhangfilter" not in arten and arten.count("Dichtefilter") == 1


# --------------------------------------------------------------------------- #
# Gradienten (Differenzenquotient)
# --------------------------------------------------------------------------- #


class TestGradienten:
    """Zentrale Differenzen fuer c_ero, V_dil (ohne Ueberhangfilter) und G_ero.

    Um 0,75 statt 0,5 und beta 4: Bei x um 0,5 und hohem beta ist der
    erodierte Entwurf fast leer, und der Quotient von c_ero misst das
    Rundungsrauschen (Befund des Spikes `mindestgroesse_abgleich.py`).
    """

    def bereit(self, mit_festigkeit: bool):
        a = aufgabe(bruecke=3.0)
        f, r = robust_zu(a, Konstanten(), beta=4.0, mit_festigkeit=mit_festigkeit)
        umgeschaltet(r)
        rng = np.random.default_rng(11)
        x = np.clip(0.75 + 0.15 * rng.standard_normal(a.zonen.n_aktiv), 0.1, 0.95)
        if mit_festigkeit:
            # Einmal nachfuehren, damit c_k ungleich 1 ist; danach eingefroren.
            r.auswerten(x, 3.0, nachfuehren=True)
        return f, r, x, rng

    @pytest.mark.parametrize("groesse", ["c", "V", "G"])
    def test_richtungsableitungen(self, groesse):
        f, r, x, rng = self.bereit(mit_festigkeit=groesse == "G")
        zustand = r.zustand
        normierungen = [b.normierung for b in f.bedingungen]
        w0 = r.auswerten(x, 3.0, nachfuehren=False)

        def wert(w: Iterationswerte) -> float:
            if groesse == "c":
                return w.nachgiebigkeit
            if groesse == "V":
                return w.volumenanteil
            return w.festigkeit[0].wert

        ableitung = {"c": w0.d_nachgiebigkeit, "V": w0.d_volumenanteil}.get(groesse)
        if groesse == "G":
            ableitung = w0.d_festigkeit[0]
        h = 1e-6
        for _ in range(3):
            d = rng.standard_normal(x.size)
            plus = wert(r.auswerten(x + h * d, 3.0, nachfuehren=False))
            minus = wert(r.auswerten(x - h * d, 3.0, nachfuehren=False))
            numerisch = (plus - minus) / (2 * h)
            analytisch = float(ableitung @ d)
            assert analytisch == pytest.approx(numerisch, rel=1e-5), groesse
        assert r.zustand == zustand
        assert [b.normierung for b in f.bedingungen] == normierungen

    def test_das_dilatierte_volumen_elementweise(self):
        """Ohne FE-Loesung billig genug fuer jede Variable einzeln."""
        _, r, x, _ = self.bereit(mit_festigkeit=False)
        r.dil.forward(x)
        stufe = r._stufe_dil
        n = x.size
        analytisch = r.dil.backward(np.full(n, 1.0 / n), von_stufe=stufe)
        h = 1e-6
        numerisch = np.empty(n)

        def volumen(werte: np.ndarray) -> float:
            r.dil.forward(werte)
            return float(r.dil.zwischenwert(stufe).mean())

        for i in range(n):
            auf, ab = x.copy(), x.copy()
            auf[i] += h
            ab[i] -= h
            numerisch[i] = (volumen(auf) - volumen(ab)) / (2 * h)
        assert np.abs(analytisch - numerisch).max() <= 1e-6 * np.abs(analytisch).max()


# --------------------------------------------------------------------------- #
# Der Lauf
# --------------------------------------------------------------------------- #


def lauf(k: Konstanten, robust: bool = True, fein: bool = False, **mehr):
    return fuehre_lauf_aus(
        aufgabe(**FEIN) if fein else aufgabe(),
        konstanten=k,
        verfahren="direkt",
        mindestgroesse_robust=robust,
        **mehr,
    )


class TestOhneUmschaltungBitgleich:
    """Ein Lauf, der nicht umschaltet, ist der Lauf von vorher."""

    def vergleiche(self, a, b) -> None:
        assert np.array_equal(a.ergebnis.x, b.ergebnis.x)
        assert np.array_equal(a.ergebnis.dichte, b.ergebnis.dichte)
        assert a.ergebnis.nachgiebigkeit == b.ergebnis.nachgiebigkeit
        assert a.ergebnis.volumenanteil == b.ergebnis.volumenanteil
        for za, zb in zip(a.ergebnis.protokoll, b.ergebnis.protokoll, strict=True):
            assert (za.nachgiebigkeit, za.volumenanteil, za.grauanteil, za.aenderung) == (
                zb.nachgiebigkeit,
                zb.volumenanteil,
                zb.grauanteil,
                zb.aenderung,
            )

    def test_wenn_die_stufe_nicht_erreicht_wird(self):
        k = Konstanten(max_iterationen=STUFE, **SCHNELL)
        ohne, mit = lauf(k, robust=False), lauf(k)
        self.vergleiche(ohne, mit)
        z = mit.ergebnis.umschaltung
        assert z is not None and not z.umgeschaltet and z.pruefungen == 0
        assert mit.ergebnis.robust is None
        assert ohne.ergebnis.umschaltung is None
        assert "nicht erreicht" in z.meldung(k)

    def test_wenn_der_grauanteil_nie_unter_die_schwelle_faellt(self, tmp_path):
        k = Konstanten(max_iterationen=STUFE + 4, umschalt_grauanteil=1e-9, **SCHNELL)
        ohne = lauf(k, robust=False, protokoll_datei=tmp_path / "ohne.jsonl")
        mit = lauf(k, protokoll_datei=tmp_path / "mit.jsonl")
        self.vergleiche(ohne, mit)
        z = mit.ergebnis.umschaltung
        assert not z.umgeschaltet and z.pruefungen == 4
        assert z.kleinster_grauanteil == min(
            zeile.grauanteil for zeile in mit.ergebnis.protokoll[STUFE - 1 : STUFE + 3]
        )
        assert "nie bei" in z.meldung(k)
        # Der Verlauf ohne b1n ist Zeichen fuer Zeichen der alte, bis auf die
        # Zeiten; mit b1n steht je Zeile die Phase dabei.
        for text_ohne, text_mit in zip(
            (tmp_path / "ohne.jsonl").read_text(encoding="utf-8").splitlines(),
            (tmp_path / "mit.jsonl").read_text(encoding="utf-8").splitlines(),
            strict=True,
        ):
            daten_ohne, daten_mit = json.loads(text_ohne), json.loads(text_mit)
            assert "phase" not in daten_ohne and "v_dil" not in daten_ohne
            assert daten_mit.pop("phase") == "v0"
            daten_ohne.pop("sekunden")
            daten_mit.pop("sekunden")
            assert daten_ohne == daten_mit

    def test_die_protokollzeile_ohne_umschaltung_schreibt_keine_neuen_felder(self):
        zeile = Protokollzeile(0, 1.0, 0.4, 0.3, 0.1, 0.01, 1.0, 1.0, 0.1)
        daten = json.loads(zeile.als_json())
        assert not {"phase", "v_dil", "schranke_dil"} & set(daten)
        mit = json.loads(replace(zeile, phase="b1n", v_dil=0.5, schranke_dil=0.6).als_json())
        assert (mit["phase"], mit["v_dil"], mit["schranke_dil"]) == ("b1n", 0.5, 0.6)


@pytest.fixture(scope="module")
def umschaltlauf():
    """Umschaltung an der Stufe (Schwelle 1), Nachfuehrung nach zehn Iterationen."""
    k = Konstanten(max_iterationen=STUFE + 12, umschalt_grauanteil=1.0, **SCHNELL)
    return k, lauf(k, fein=True)


class TestDerLaufSchaltetUm:
    def test_an_der_stufe_mit_dem_grauanteil_der_iteration_davor(self, umschaltlauf):
        _, gelaufen = umschaltlauf
        z = gelaufen.ergebnis.umschaltung
        prot = gelaufen.ergebnis.protokoll
        assert z.iteration == STUFE
        assert z.grauanteil == prot[STUFE - 1].grauanteil
        assert [p.phase for p in prot] == ["v0"] * STUFE + ["b1n"] * (len(prot) - STUFE)

    def test_die_schranke_nach_gl13_und_im_takt(self, umschaltlauf):
        k, gelaufen = umschaltlauf
        prot = gelaufen.ergebnis.protokoll
        ziel = aufgabe().ziel.verbleibender_anteil
        for setzen in (STUFE, STUFE + k.schranke_alle):
            erwartet = schranke_dilatiert(ziel, prot[setzen].v_dil, prot[setzen].volumenanteil)
            assert prot[setzen].schranke_dil == erwartet
        zwischen = {p.schranke_dil for p in prot[STUFE : STUFE + k.schranke_alle]}
        assert len(zwischen) == 1
        assert prot[STUFE + k.schranke_alle].schranke_dil not in zwischen
        assert gelaufen.ergebnis.umschaltung.aufrufe == len(prot) - STUFE

    def test_vor_der_umschaltung_keine_robusten_felder(self, umschaltlauf):
        _, gelaufen = umschaltlauf
        for p in gelaufen.ergebnis.protokoll[:STUFE]:
            assert p.v_dil is None and p.schranke_dil is None

    def test_der_abschluss(self, umschaltlauf):
        _, gelaufen = umschaltlauf
        e = gelaufen.ergebnis
        r = e.robust
        assert isinstance(r, RobusterAbschluss)
        # Nachgiebigkeit des Ergebnisses ist die des gedruckten Entwurfs.
        assert e.nachgiebigkeit == r.nachgiebigkeit_gedruckt
        assert r.nachgiebigkeit_erodiert > r.nachgiebigkeit_gedruckt
        assert e.volumenanteil == r.v_int
        assert r.v_dil > r.v_int
        assert r.schranke_dil == e.protokoll[-1].schranke_dil
        assert np.isfinite(r.abweichung_v_dil)
        # Genaues Volumen: dieselbe Rechnung von Hand.
        a = aufgabe(**FEIN)
        exakt = unabhaengige_kette(a, 0.25, Konstanten(**SCHNELL).beta(len(e.protokoll) - 1), True)
        exakt.forward(e.x)
        assert r.v_dil_exakt == pytest.approx(float(exakt.zwischenwert(2).mean()), rel=1e-14)


class TestFortsetzung:
    """Ein geteilter Lauf folgt dem durchgehenden bitgenau, auch ueber die Umschaltung."""

    def geteilt(self, tmp_path, k: Konstanten, bei: int, mit_festigkeit: bool):
        ganz = lauf(k, mit_festigkeit=mit_festigkeit)
        datei = tmp_path / "ck.npz"
        lauf(replace(k, max_iterationen=bei), mit_festigkeit=mit_festigkeit, checkpoint_datei=datei)
        ck = lies_checkpoint(datei)
        assert ck.iteration == bei
        assert ck.umschaltung is not None
        weiter = lauf(
            k,
            mit_festigkeit=mit_festigkeit,
            start=ck.x,
            erste_iteration=ck.iteration,
            bezug=ck.bezug,
            optimiererzustand=ck.zustand,
            normierungen=ck.normierungen,
            warmstartvektoren=ck.warmstart,
            rueckfaelle_bisher=ck.rueckfaelle_bisher,
            umschaltung=ck.umschaltung,
        )
        return ganz, weiter, ck

    @pytest.mark.parametrize(
        ("bei", "mit_festigkeit"),
        [(STUFE - 2, False), (STUFE, False), (STUFE + 4, True)],
    )
    def test_fortgesetzt_wie_durchgehend(self, tmp_path, bei, mit_festigkeit):
        k = Konstanten(max_iterationen=STUFE + 12, umschalt_grauanteil=1.0, **SCHNELL)
        ganz, weiter, ck = self.geteilt(tmp_path, k, bei, mit_festigkeit)
        assert np.array_equal(ganz.ergebnis.x, weiter.ergebnis.x)
        assert ganz.ergebnis.umschaltung == weiter.ergebnis.umschaltung
        assert ganz.ergebnis.robust == weiter.ergebnis.robust
        for za, zb in zip(ganz.ergebnis.protokoll[bei:], weiter.ergebnis.protokoll, strict=True):
            assert (za.nachgiebigkeit, za.volumenanteil, za.phase, za.schranke_dil) == (
                zb.nachgiebigkeit,
                zb.volumenanteil,
                zb.phase,
                zb.schranke_dil,
            )
        assert ck.umschaltung.umgeschaltet == (bei > STUFE)

    def test_ohne_b1n_fortzusetzen_waere_still_zurueckgeschaltet(self):
        with pytest.raises(ValueError, match="zurückzuschalten"):
            lauf(
                Konstanten(max_iterationen=STUFE + 2, **SCHNELL),
                robust=False,
                start=np.full(aufgabe().zonen.n_aktiv, 0.4),
                erste_iteration=STUFE,
                umschaltung=Umschaltzustand(iteration=STUFE, grauanteil=0.2),
            )


class TestCheckpoint:
    @pytest.mark.parametrize(
        "zustand",
        [
            Umschaltzustand(),
            Umschaltzustand(grauanteil_zuletzt=0.41, pruefungen=3, kleinster_grauanteil=0.33),
            Umschaltzustand(
                grauanteil_zuletzt=0.12,
                pruefungen=1,
                kleinster_grauanteil=0.283,
                iteration=50,
                grauanteil=0.283,
                schranke_dil=0.6547822933420271,
                aufrufe=17,
            ),
        ],
    )
    def test_hin_und_zurueck(self, tmp_path, zustand):
        datei = tmp_path / "ck.npz"
        schreibe_checkpoint(datei, np.zeros(3), 5, umschaltung=zustand)
        assert lies_checkpoint(datei).umschaltung == zustand

    def test_ohne_zustand_bleibt_er_weg(self, tmp_path):
        datei = tmp_path / "ck.npz"
        schreibe_checkpoint(datei, np.zeros(3), 5)
        assert lies_checkpoint(datei).umschaltung is None

    def test_ein_unvollstaendiger_zustand_wird_gemeldet(self):
        felder = Umschaltzustand().als_felder()
        del felder["aufrufe"]
        with pytest.raises(ValueError, match="aufrufe"):
            Umschaltzustand.aus_feldern(felder)

    def test_andere_umschaltwerte_passen_nicht(self):
        ck = Checkpoint(
            x=np.zeros(1),
            iteration=1,
            bezug=None,
            zustand={},
            kennung={"mindestgroesse": kennung(Konstanten())},
        )
        assert ck.passt_zu({"mindestgroesse": kennung(Konstanten())}) == []
        anders = ck.passt_zu({"mindestgroesse": kennung(Konstanten(umschalt_grauanteil=0.2))})
        assert len(anders) == 1 and "mindestgroesse" in anders[0]


class TestZuordnung:
    """Die robuste Formulierung muss zu ihrem Lauf gehoeren."""

    def test_andere_konstanten(self):
        a = aufgabe()
        f, r = robust_zu(a, Konstanten(**SCHNELL))
        with pytest.raises(ValueError, match="anderen Konstanten"):
            optimiere(f, a.ziel.verbleibender_anteil, konstanten=Konstanten(), umschaltung=r)

    def test_anderes_ziel(self):
        a = aufgabe()
        k = Konstanten(max_iterationen=2)
        f, r = robust_zu(a, k)
        with pytest.raises(ValueError, match="Ziel"):
            optimiere(f, 0.3, konstanten=k, umschaltung=r)

    def test_andere_funktionale(self):
        a = aufgabe()
        k = Konstanten(max_iterationen=2)
        f, _ = robust_zu(a, k)
        _, r = robust_zu(a, k)
        with pytest.raises(ValueError, match="anderen Funktionalen"):
            optimiere(f, a.ziel.verbleibender_anteil, konstanten=k, umschaltung=r)

    def test_oc_kann_b1n_nicht(self):
        with pytest.raises(ValueError, match="braucht MMA"):
            lauf(Konstanten(max_iterationen=2), optimierer="oc")

    def test_eine_kette_ohne_projektion(self):
        a = aufgabe()
        f = baue_funktionale(
            a, Entwurfskette(Dichtefilter(a.gitter, a.zonen, r_xy_mm=2.0), Zonenmaske(a.zonen))
        )
        with pytest.raises(ValueError, match="genau eine Heaviside-Projektion"):
            RobusteFormulierung(f, 0.4, Konstanten())


class TestBericht:
    def abschnitt(self, **angaben):
        from voxwerk.report.bericht import baue_bericht

        bericht = baue_bericht(**angaben)
        return bericht.abschnitt("Mindestgröße (reduziert robuste Formulierung b1n)")

    def test_ohne_b1n_offen(self):
        a = self.abschnitt()
        assert a.offen and "ohne" in a.hinweis

    def test_nicht_umgeschaltet_sagt_es(self):
        z = Umschaltzustand(pruefungen=3, kleinster_grauanteil=0.4)
        a = self.abschnitt(umschaltung=z, umschalttext=z.meldung(Konstanten()))
        assert "nicht eingeschaltet" in a.hinweis
        assert [(zeile.name, zeile.wert) for zeile in a.zeilen] == [
            ("Umschaltung", "nicht erreicht")
        ]

    def test_umgeschaltet_mit_allen_zahlen(self, umschaltlauf):
        k, gelaufen = umschaltlauf
        z = gelaufen.ergebnis.umschaltung
        a = self.abschnitt(
            umschaltung=z, umschalttext=z.meldung(k), robust=gelaufen.ergebnis.robust
        )
        namen = {zeile.name for zeile in a.zeilen}
        for name in (
            "Umschaltung",
            "Grauanteil bei der Umschaltung",
            "Schranke V*_dil",
            "V_dil ohne Überhangfilter",
            "V_dil mit Überhangfilter",
            "Abweichung der Näherung",
            "V gedruckter Entwurf",
            "Nachgiebigkeit erodierter Entwurf",
            "Nachgiebigkeit gedruckter Entwurf",
        ):
            assert name in namen
        assert f"Iteration {STUFE}" in [zeile.wert for zeile in a.zeilen]


class TestImProdukt:
    """`rechne` schaltet b1n ein; Verlauf, Checkpoint und Bericht sagen es."""

    def test_ein_kurzer_lauf_meldet_dass_nicht_umgeschaltet_wurde(self, tmp_path):
        pytest.importorskip("trimesh")
        from test_cli import _lege_projekt_an

        from voxwerk.cli import haupt
        from voxwerk.report.ausgabe import lies_verlauf

        projekt = _lege_projekt_an(tmp_path / "p")
        haupt(["rechne", str(projekt / "lauf.yaml"), "--iterationen", "4", "--still"])
        ziel = projekt / "ergebnis"

        zeilen = lies_verlauf(ziel / "verlauf.jsonl")
        assert [z["phase"] for z in zeilen] == ["v0"] * 4
        ck = lies_checkpoint(ziel / "checkpoint.npz")
        assert ck.kennung["mindestgroesse"] == kennung(
            Konstanten(konvergenz_abbruch=True, beta_adaptiv=True)
        )
        assert ck.umschaltung is not None and not ck.umschaltung.umgeschaltet
        assert ck.umschaltung.grauanteil_zuletzt == zeilen[-1]["grauanteil"]

        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "Mindestgröße (reduziert robuste Formulierung b1n)" in text
        assert "nicht eingeschaltet" in text
        assert "Umschaltung auf b1n" in text


class TestBerichtNachRueckfall:
    def test_der_bericht_nennt_den_rueckfall(self):
        from voxwerk.report.bericht import Bericht, _mindestgroesse_in_bericht

        z = Umschaltzustand(iteration=50, grauanteil=0.2, zurueckgenommen=61)
        bericht = Bericht(titel="t")
        _mindestgroesse_in_bericht(bericht, z, z.meldung(Konstanten()), None)
        werte = [(zeile.name, zeile.wert) for a in bericht.abschnitte for zeile in a.zeilen]
        assert any("zurückgenommen in Iteration 61" in w for _, w in werte), werte
