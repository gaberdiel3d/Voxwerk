# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Frequenzbedingung am Voxelmodell: Wert gegen eine dichte Eigenwertrechnung, Ableitung gegen
Differenzenquotienten, allein und durch die ganze Entwurfskette."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from scipy.linalg import eigh
from test_config_schreiben import BEISPIEL, hin_und_zurueck
from test_mindestgroesse_b1n import SCHNELL, umgeschaltet
from test_mindestgroesse_b1n import aufgabe as platte

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.core.frequenz import Frequenzbereich, Punktmasse, oberes_ende_Hz
from voxwerk.fem.loeser import Warmstart
from voxwerk.fem.operator import simp_skalierung
from voxwerk.optimize.frequenz import massenfaktor
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale, fuehre_lauf_aus
from voxwerk.optimize.robust import RobusteFormulierung
from voxwerk.optimize.schleife import Konstanten, nebenbedingungen, zulaessigkeit


def _mit_bereich(bis_Hz: float = 500.0, masse_g: float = 20.0, **zusatz):  # noqa: N803
    a = platte(**zusatz)
    orte = a.gitter.knotenkoordinaten()
    belastet = np.any(np.asarray(a.lastfaelle[0].kraft_N).reshape(-1, 3), axis=1)
    abstand = np.linalg.norm(orte[:, None] - orte[belastet][None], axis=2).min(axis=1)
    knoten = np.flatnonzero(abstand <= 1.01 * a.gitter.h_mm)
    schwerpunkt = orte[knoten].mean(axis=0) + np.array([2.0, 1.0, 4.0])
    return replace(
        a,
        frequenzbereiche=(Frequenzbereich("motor", 0.0, bis_Hz),),
        punktmassen=(Punktmasse("motor", 1e-6 * masse_g, knoten, schwerpunkt),),
    )


def _werkzeug(a):
    f = baue_funktionale(a, verfahren="direkt")
    assert f.frequenz is not None
    return f, f.frequenz


def _loeser(f, rho, p):
    return f._loeser_fuer(f.operator, simp_skalierung(rho, e_min=f.e_min, strafexponent=p))


def _dichte(a, saat=3):
    rho = np.random.default_rng(saat).uniform(0.02, 1.0, a.gitter.nel)
    return np.where(a.zonen.leer, 0.0, np.where(a.zonen.fest, 1.0, rho))


def _auswerten(f, bedingung, rho, p=3.0, **zusatz):
    return bedingung.auswerten(
        f.operator, rho, _loeser(f, rho, p), e_min=f.e_min, strafexponent=p, **zusatz
    )


def test_gegen_die_dichte_eigenwertrechnung():
    a = _mit_bereich()
    f, bedingung = _werkzeug(a)
    rho = _dichte(a)
    wert, _ = _auswerten(f, bedingung, rho)

    n = f.operator.ndof
    k = f.operator.zusammenbauen(simp_skalierung(rho, e_min=f.e_min, strafexponent=3.0)).toarray()
    m = np.zeros(n)
    np.add.at(
        m,
        f.operator.dofzuordnung,
        (bedingung.elementmasse_t / 8 * massenfaktor(rho)[0])[:, None],
    )
    voll = np.diag(m)
    for masse, stellen, d in bedingung._verteilung(f.operator, None):
        voll[np.ix_(stellen, stellen)] += masse * d @ d.T
    frei = np.flatnonzero(f.operator.sperre(np.ones(n)) * (np.diag(voll) > 0))
    # Knoten ohne Masse und Steifigkeit gehören nicht dazu.
    soll = eigh(k[np.ix_(frei, frei)], voll[np.ix_(frei, frei)], eigvals_only=True)[:2]
    assert np.array(wert.frequenzen_Hz[:2]) == pytest.approx(np.sqrt(soll) / (2 * np.pi), rel=1e-6)
    assert wert.wert >= (500.0 / wert.niedrigste_Hz) ** 2 * (1 - 1e-9)


@pytest.mark.parametrize("masse_g", [0.0, 20.0])
def test_ableitung_nach_der_dichte(masse_g):
    a = _mit_bereich(masse_g=masse_g)
    if masse_g == 0.0:
        a = replace(a, punktmassen=())
    f, bedingung = _werkzeug(a)
    rho = _dichte(a)
    _, d = _auswerten(f, bedingung, rho)
    richtung = np.random.default_rng(5).normal(size=rho.size) * (rho > 0.03) * (rho < 0.97)
    h = 1e-5 / np.abs(richtung).max()
    plus, _ = _auswerten(f, bedingung, rho + h * richtung)
    minus, _ = _auswerten(f, bedingung, rho - h * richtung)
    assert d @ richtung == pytest.approx((plus.wert - minus.wert) / (2 * h), rel=1e-4)


def test_gemerkte_formen_geben_mit_einem_durchgang_dasselbe():
    a = _mit_bereich()
    f, bedingung = _werkzeug(a)
    rho = _dichte(a)
    gedaechtnis = Warmstart()
    kalt, _ = _auswerten(f, bedingung, rho, warmstart=gedaechtnis)
    gedaechtnis = Warmstart.aus_feldern(gedaechtnis.felder())  # wie aus einem Checkpoint
    warm, _ = _auswerten(f, bedingung, rho, warmstart=gedaechtnis)
    assert warm.niedrigste_Hz == pytest.approx(kalt.niedrigste_Hz, rel=1e-8)


def test_lose_knoten_tragen_keine_punktmasse():
    a = _mit_bereich()
    f, bedingung = _werkzeug(a)
    knoten = a.punktmassen[0].knoten
    _, stellen, d = bedingung._verteilung(f.operator, knoten[:1])[0]
    assert not np.isin(3 * knoten[0], stellen)
    summe = d.reshape(-1, 3, 3).sum(axis=0)
    assert summe == pytest.approx(np.eye(3), abs=1e-9)


@pytest.mark.parametrize("robust", [False, True])
def test_gradient_durch_die_ganze_kette(robust):
    a = _mit_bereich()
    f = baue_funktionale(a, baue_entwurfskette(a, beta_start=4.0), verfahren="direkt")
    formulierung = f
    if robust:
        formulierung = RobusteFormulierung(f, 0.4, Konstanten(**SCHNELL))
        umgeschaltet(formulierung)
        formulierung.auswerten(np.full(f.n_aktiv, 0.6), 3.0)
    x = np.random.default_rng(1).uniform(0.45, 0.75, f.n_aktiv)
    werte = formulierung.auswerten(x, 3.0, nachfuehren=False)
    richtung = np.random.default_rng(2).normal(size=x.size)
    h = 1e-5
    g = [
        formulierung.auswerten(x + s * h * richtung, 3.0, nachfuehren=False).frequenz.wert
        for s in (1, -1)
    ]
    assert werte.d_frequenz @ richtung == pytest.approx((g[0] - g[1]) / (2 * h), rel=1e-3)
    bedingungen, d = nebenbedingungen(werte, 0.4)
    assert bedingungen[-1] == pytest.approx(0.05 * (werte.frequenz.wert - 1.0))
    assert d.shape == (2, f.n_aktiv)


def test_der_lauf_hebt_die_frequenz():
    def lauf(bis_Hz):  # noqa: N803 -- Einheit im Namen
        return fuehre_lauf_aus(
            _mit_bereich(bis_Hz),
            konstanten=Konstanten(max_iterationen=100, **SCHNELL),
            verfahren="direkt",
            mindestgroesse_robust=False,
        )

    ohne = lauf(1.0)  # praktisch keine Forderung, gemessen wird trotzdem
    f0 = ohne.ergebnis.frequenz_Hz
    assert zulaessigkeit(ohne).frequenz_eingehalten
    mit = lauf(1.2 * f0)
    z = zulaessigkeit(mit)
    assert z.frequenz_Hz > 1.15 * f0 and z.masse_eingehalten
    assert mit.ergebnis.protokoll[-1].frequenz_Hz == pytest.approx(z.frequenz_Hz, rel=0.02)
    assert "niedrigste Resonanzfrequenz im Lauf" in z.als_text()


def test_ohne_bereich_bleibt_alles_wie_vorher():
    f = baue_funktionale(platte(), verfahren="direkt")
    assert f.frequenz is None
    werte = f.auswerten(np.full(f.n_aktiv, 0.5), 3.0)
    assert werte.frequenz is None and nebenbedingungen(werte, 0.5)[0].size == 1


@pytest.mark.parametrize(
    ("von", "bis"), [(10.0, 10.0), (-1.0, 5.0), (0.0, float("nan")), (0.0, 2e5), (True, 5.0)]
)
def test_unbrauchbare_bereiche(von, bis):
    with pytest.raises(ValueError, match="Frequenzbereich"):
        Frequenzbereich("motor", von, bis)


def test_das_obere_ende_aller_bereiche():
    assert oberes_ende_Hz(()) is None
    assert oberes_ende_Hz((Frequenzbereich("a", 45, 55), Frequenzbereich("b", 0, 30))) == 55


# --- Datei -------------------------------------------------------------------------------------


def test_die_bereiche_ueberstehen_die_datei(tmp_path):
    k = lies_konfiguration(BEISPIEL)
    assert k.frequenzbereiche == ()
    bereiche = (Frequenzbereich("maschine", 45.0, 55.0), Frequenzbereich("motor", 100.5, 150.0))
    neu = hin_und_zurueck(replace(k, frequenzbereiche=bereiche), tmp_path)
    assert neu.frequenzbereiche == bereiche


def test_ohne_bereich_steht_nichts_in_der_datei(tmp_path):
    hin_und_zurueck(lies_konfiguration(BEISPIEL), tmp_path)
    assert "frequenz" not in (tmp_path / "lauf.yaml").read_text(encoding="utf-8")
