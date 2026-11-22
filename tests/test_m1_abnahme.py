# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Abnahmekriterien von M1.

Konzept, M1: "Abnahme: Kragbalken stimmt mit der Handrechnung, Patchtest,
Starrkoerper- und Gleichgewichtspruefung, Gradiententest gegen
Differenzenquotient, Vergleich mit CalculiX auf demselben Modell." Und:
"Kragbalken-Verhaeltnis steigt mit der Verfeinerung auf nahe 1."

Patchtest, Starrkoerper und Gleichgewicht stehen in `test_fem_hexaeder.py` und
`test_fem_operator.py`. Hier die drei verbleibenden.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.fem.operator import (
    FEOperator,
    nachgiebigkeit_und_ableitung,
    simp_skalierung,
)
from voxwerk.material import OrthotropeKennwerte, steifigkeit

LAENGE, BREITE, HOEHE = 60.0, 10.0, 10.0
E_MODUL, NU, KRAFT = 3500.0, 0.3, 100.0

ISOTROP = OrthotropeKennwerte(
    E1_MPa=E_MODUL, E3_MPa=E_MODUL, nu12=NU, nu13=NU, G13_MPa=E_MODUL / (2.0 * (1.0 + NU))
)
C_ISO = steifigkeit(ISOTROP)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
C_ORTHO = steifigkeit(PLA)


def timoshenko_durchbiegung() -> float:
    """Durchbiegung an der Spitze, mit Schubanteil.

    w = F L^3 / (3 E I) + F L / (kappa G A),  kappa = 5/6 fuer den Rechteckquerschnitt
    """
    traegheitsmoment = BREITE * HOEHE**3 / 12.0
    g = E_MODUL / (2.0 * (1.0 + NU))
    biegung = KRAFT * LAENGE**3 / (3.0 * E_MODUL * traegheitsmoment)
    schub = KRAFT * LAENGE / ((5.0 / 6.0) * g * BREITE * HOEHE)
    return biegung + schub


def kragbalken(h: float, c: np.ndarray = C_ISO):
    """Kragbalken: links eingespannt, Flaechenlast nach unten auf der Stirnseite."""
    n_laengs = round(LAENGE / h)
    n_quer = round(BREITE / h)
    # Konzept, "Typische Fehler" sinngemaess: Wenn eine Elementzahl aus einer
    # Kantenlaenge folgt, muss die Abmessung aufgehen -- sonst rechnet man
    # unbemerkt einen anderen Balken.
    assert abs(n_quer * h - BREITE) < 1e-9, "Die Voxelkante teilt den Querschnitt nicht auf."
    assert abs(n_laengs * h - LAENGE) < 1e-9

    gitter = Gitter(n_laengs, n_quer, n_quer, h_mm=h)
    knoten = gitter.knotenkoordinaten()
    eps = 1e-9

    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < eps))

    kraft = np.zeros(gitter.ndof)
    spitze = np.flatnonzero(knoten[:, 0] > LAENGE - eps)
    # Flaechenlast auf Knotenkraefte: Eckknoten ein Viertel, Randknoten die
    # Haelfte, innere Knoten ganz.
    gewicht = np.ones(spitze.size)
    for achse in (1, 2):
        am_rand = (knoten[spitze, achse] < eps) | (
            knoten[spitze, achse] > knoten[spitze, achse].max() - eps
        )
        gewicht[am_rand] *= 0.5
    gewicht *= KRAFT / gewicht.sum()
    kraft[spitze * 3 + 2] -= gewicht

    return gitter, FEOperator(gitter, c, gesperrt), kraft, spitze


# --------------------------------------------------------------------------- #
# Kragbalken gegen Timoshenko
# --------------------------------------------------------------------------- #


def test_kragbalken_naehert_sich_der_timoshenko_loesung() -> None:
    """Konzept, Abnahme M1: "Kragbalken-Verhaeltnis steigt mit der Verfeinerung auf nahe 1".

    Gemessen: 0,8605 bei 351 Freiheitsgraden, 0,9507 bei 1.875, 0,9781 bei
    11.907. Der Grenzwert liegt etwas unter 1, und das ist richtig so: Ein
    3D-Modell mit eingespannter Stirnflaeche ist steifer als die Balkentheorie,
    weil die Einspannung die Querschnittsverwoelbung behindert.
    """
    soll = timoshenko_durchbiegung()
    verhaeltnisse = []
    for h in (5.0, 2.5, 1.25):
        gitter, operator, kraft, spitze = kragbalken(h)
        u = operator.loese(np.ones(gitter.nel), kraft, verfahren="direkt")
        durchbiegung = abs(float(np.mean(u[spitze * 3 + 2])))
        verhaeltnisse.append(durchbiegung / soll)

    assert verhaeltnisse[0] < verhaeltnisse[1] < verhaeltnisse[2], (
        f"Keine Konvergenz: {verhaeltnisse}"
    )
    assert verhaeltnisse[-1] > 0.95
    assert verhaeltnisse[-1] < 1.0  # steifer als die Balkentheorie, nicht weicher


def test_timoshenko_formel_enthaelt_den_schubanteil() -> None:
    """Ohne Schubanteil waere der Sollwert zu klein und der Test zu nachsichtig.

    Das Verhaeltnis von Schub- zu Biegeanteil laesst sich ausrechnen und muss
    nicht geraten werden:

        Schub / Biegung = 3 E I / (kappa G A L^2)
                        = 0,3 * (E/G) * (h/L)^2
                        = 0,3 * 2(1+nu) * (h/L)^2

    Mit nu = 0,3, h = 10 mm und L = 60 mm sind das 0,3 * 2,6 / 36 = 2,17 Prozent.
    """
    nur_biegung = KRAFT * LAENGE**3 / (3.0 * E_MODUL * BREITE * HOEHE**3 / 12.0)
    erwartetes_verhaeltnis = 0.3 * 2.0 * (1.0 + NU) * (HOEHE / LAENGE) ** 2

    assert timoshenko_durchbiegung() > nur_biegung
    assert timoshenko_durchbiegung() / nur_biegung - 1.0 == pytest.approx(
        erwartetes_verhaeltnis, rel=1e-12
    )
    assert erwartetes_verhaeltnis == pytest.approx(0.02167, abs=1e-5)


# --------------------------------------------------------------------------- #
# Gradiententest
# --------------------------------------------------------------------------- #


def kleiner_fall(c: np.ndarray = C_ISO, mit_zonen: bool = False):
    """Ein kleiner Kragbalken, bei dem sich der Differenzenquotient lohnt."""
    gitter = Gitter(6, 3, 3, h_mm=2.0)
    knoten = gitter.knotenkoordinaten()
    eps = 1e-9
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < eps))

    kraft = np.zeros(gitter.ndof)
    spitze = int(gitter.knotennummer(gitter.nelx, gitter.nely // 2, gitter.nelz // 2))
    kraft[spitze * 3 + 2] = -50.0

    rng = np.random.default_rng(7)
    dichte = rng.uniform(0.25, 0.95, size=gitter.nel)
    if mit_zonen:
        # Feste Elemente auf 1, leere auf 0 -- so sieht die Dichte nach der
        # Zonenmaske aus.
        dichte[:4] = 1.0
        dichte[-4:] = 0.0
    return gitter, FEOperator(gitter, c, gesperrt), kraft, dichte


@pytest.mark.parametrize("c", [C_ISO, C_ORTHO], ids=["isotrop", "orthotrop"])
@pytest.mark.parametrize("mit_zonen", [False, True], ids=["ohne Zonen", "mit Zonen"])
def test_gradient_stimmt_mit_dem_differenzenquotienten(c: np.ndarray, mit_zonen: bool) -> None:
    """Konzept, Abnahme M1: "Gradiententest gegen Differenzenquotient".

    Geprueft wird an zufaellig gewaehlten Elementen mit einem zentralen
    Differenzenquotienten. Zentral und nicht einseitig, weil der Fehler dann
    mit dem Quadrat der Schrittweite faellt statt linear -- sonst muesste man
    die Toleranz so weit aufmachen, dass der Test nichts mehr faengt.
    """
    gitter, operator, kraft, dichte = kleiner_fall(c, mit_zonen)
    _c0, ableitung = nachgiebigkeit_und_ableitung(operator, dichte, [kraft], verfahren="direkt")

    assert ableitung.shape == (gitter.nel,)
    # Konzept, "Typische Fehler": dc/drho ist negativ, mehr Material macht steifer.
    beweglich = (dichte > 1e-9) & (dichte < 1.0 - 1e-9)
    assert np.all(ableitung[beweglich] < 0.0)

    rng = np.random.default_rng(11)
    stichprobe = rng.choice(np.flatnonzero(beweglich), size=8, replace=False)
    schritt = 1e-6
    for element in stichprobe:
        hoch = dichte.copy()
        hoch[element] += schritt
        runter = dichte.copy()
        runter[element] -= schritt
        c_hoch, _ = nachgiebigkeit_und_ableitung(operator, hoch, [kraft], verfahren="direkt")
        c_runter, _ = nachgiebigkeit_und_ableitung(operator, runter, [kraft], verfahren="direkt")
        differenz = (c_hoch - c_runter) / (2.0 * schritt)
        bezug = max(abs(differenz), abs(float(ableitung[element])), 1e-12)
        assert abs(differenz - ableitung[element]) / bezug < 1e-5, (
            f"Element {element}: analytisch {ableitung[element]:.6e}, "
            f"Differenzenquotient {differenz:.6e}"
        )


def test_gradient_bei_mehreren_lastfaellen() -> None:
    """Konzept: "gewichtete Summe der Nachgiebigkeiten Summe w_k c_k"."""
    gitter, operator, kraft, dichte = kleiner_fall()
    zweite = np.zeros(gitter.ndof)
    zweite[int(gitter.knotennummer(gitter.nelx, 0, 0)) * 3 + 1] = -30.0

    c_einzeln = [
        nachgiebigkeit_und_ableitung(operator, dichte, [f], verfahren="direkt")
        for f in (kraft, zweite)
    ]
    c_zusammen, d_zusammen = nachgiebigkeit_und_ableitung(
        operator, dichte, [kraft, zweite], verfahren="direkt"
    )
    assert c_zusammen == pytest.approx(c_einzeln[0][0] + c_einzeln[1][0], rel=1e-12)
    assert np.allclose(d_zusammen, c_einzeln[0][1] + c_einzeln[1][1], rtol=1e-12)


def test_gewichte_wirken() -> None:
    gitter, operator, kraft, dichte = kleiner_fall()
    einfach, _ = nachgiebigkeit_und_ableitung(operator, dichte, [kraft], verfahren="direkt")
    doppelt, _ = nachgiebigkeit_und_ableitung(
        operator, dichte, [kraft], gewichte=[2.0], verfahren="direkt"
    )
    assert doppelt == pytest.approx(2.0 * einfach, rel=1e-12)


def test_falsche_zahl_an_gewichten_wird_abgewiesen() -> None:
    _gitter, operator, kraft, dichte = kleiner_fall()
    with pytest.raises(ValueError, match="Gewichte"):
        nachgiebigkeit_und_ableitung(operator, dichte, [kraft], gewichte=[1.0, 1.0])


def test_ohne_lastfall_wird_abgewiesen() -> None:
    _gitter, operator, _kraft, dichte = kleiner_fall()
    with pytest.raises(ValueError, match="kein Lastfall"):
        nachgiebigkeit_und_ableitung(operator, dichte, [])


def test_simp_und_ableitung_passen_zusammen() -> None:
    """Die Ableitung der Skalierung muss zur Skalierung selbst passen."""
    rho = np.array([0.2, 0.5, 0.8])
    schritt = 1e-7
    hoch = simp_skalierung(rho + schritt)
    runter = simp_skalierung(rho - schritt)
    numerisch = (hoch - runter) / (2.0 * schritt)
    analytisch = 3.0 * rho**2 * (1.0 - 1e-9)
    assert np.allclose(numerisch, analytisch, rtol=1e-6)


# --------------------------------------------------------------------------- #
# Vergleich mit CalculiX
# --------------------------------------------------------------------------- #


def _ccx_grund() -> str | None:
    from voxwerk.validation import ccx_benutzbar

    return ccx_benutzbar()


ohne_ccx = pytest.mark.skipif(
    _ccx_grund() is not None,
    reason=f"{_ccx_grund()}",
)


@ohne_ccx
@pytest.mark.parametrize(
    "kennwerte",
    [ISOTROP, PLA],
    ids=["isotrop", "orthotrop"],
)
def test_vergleich_mit_calculix(kennwerte: OrthotropeKennwerte) -> None:
    """Konzept, Abnahme M1: "Vergleich mit CalculiX auf demselben Modell".

    Dasselbe Voxelmodell, dasselbe Material, dieselben Lager und Lasten --
    einmal mit unserem FE, einmal mit CalculiX. Die Abweichung liegt bei rund
    1e-7 und ist die Druckgenauigkeit der .dat-Datei (sechs Stellen), kein
    Unterschied in der Rechnung.

    Das ist die staerkste Aussage, die M1 liefern kann: Elementformulierung,
    Knotenreihenfolge, Materialgesetz, Randbedingungen und Lasteinleitung
    stimmen mit einem Programm ueberein, das seit 1998 im Einsatz ist.
    """
    from voxwerk.validation import loese_mit_calculix

    gitter = Gitter(8, 3, 3, h_mm=2.0)
    knoten = gitter.knotenkoordinaten()
    eps = 1e-9
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < eps))
    kraft = np.zeros(gitter.ndof)
    kraft[
        int(gitter.knotennummer(gitter.nelx, gitter.nely // 2, gitter.nelz // 2)) * 3 + 2
    ] = -100.0

    operator = FEOperator(gitter, steifigkeit(kennwerte), gesperrt)
    u_eigen = operator.loese(np.ones(gitter.nel), kraft, verfahren="direkt")
    u_ccx = loese_mit_calculix(gitter, kennwerte, gesperrt, kraft)

    bezug = float(np.abs(u_eigen).max())
    assert bezug > 0.0
    assert np.max(np.abs(u_eigen - u_ccx)) / bezug < 1e-6
    assert float(kraft @ u_eigen) == pytest.approx(float(kraft @ u_ccx), rel=1e-6)


@ohne_ccx
def test_calculix_laeuft_in_einem_pfad_mit_leerzeichen(tmp_path) -> None:
    """Konzept, "Typische Fehler": "Pfade mit Leerzeichen oder Umlauten"."""
    from voxwerk.validation import loese_mit_calculix

    ordner = tmp_path / "Ordner mit Leerzeichen und Umlaut ae oe ue"
    ordner.mkdir()
    gitter = Gitter(3, 2, 2, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    kraft = np.zeros(gitter.ndof)
    kraft[int(gitter.knotennummer(3, 1, 1)) * 3 + 2] = -10.0

    u = loese_mit_calculix(gitter, ISOTROP, gesperrt, kraft, ordner=ordner)
    assert np.any(u != 0.0)
    assert np.allclose(u[gesperrt], 0.0)
