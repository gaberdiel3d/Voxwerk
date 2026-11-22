# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zum orthotropen Materialmodell (transversal isotrop um die Druckrichtung z).

Deckt die im Konzept unter "Typische Fehler" genannten Fallen ab:
- Ingenieurs- und Tensor-Scherung verwechselt (Faktor 2 in den Schubtermen)
- nu13-Konvention (Nachgiebigkeitsmatrix unsymmetrisch oder falsch)
- Voigt-Reihenfolge

Der wichtigste Test ist `test_modul_stimmt_mit_tensordrehung`: Er rechnet E(alpha)
ein zweites Mal ueber eine vollstaendige Drehung des Nachgiebigkeitstensors vierter
Stufe, also ohne Voigt-Darstellung. Stimmen beide Wege ueberein, sind sowohl die
geschlossene Formel als auch die Umrechnung zwischen Ingenieurs- und Tensorscherung
richtig.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.material.orthotrop import (
    OrthotropeKennwerte,
    modul_in_richtung,
    nachgiebigkeit,
    steifigkeit,
)

# Beispielwerte aus dem Konzept (materials/pla_basic.yaml)
PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)

# Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy) als Indexpaare
VOIGT: tuple[tuple[int, int], ...] = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))


def tensor_aus_voigt(s_voigt: np.ndarray) -> np.ndarray:
    """Baut den Nachgiebigkeitstensor vierter Stufe aus der Voigt-Matrix.

    Unabhaengig von der Implementierung im Modul geschrieben, damit der Vergleich
    etwas aussagt. Die Voigt-Matrix arbeitet mit Ingenieurs-Scherung
    (gamma = 2*epsilon); beim Uebergang auf den Tensor wird deshalb halbiert,
    je Schubindex einmal.
    """
    s = np.zeros((3, 3, 3, 3))
    for grossI, (i, j) in enumerate(VOIGT):
        for grossJ, (k, ell) in enumerate(VOIGT):
            faktor = 1.0
            if grossI >= 3:
                faktor *= 0.5
            if grossJ >= 3:
                faktor *= 0.5
            wert = s_voigt[grossI, grossJ] * faktor
            for a, b in ((i, j), (j, i)):
                for c, d in ((k, ell), (ell, k)):
                    s[a, b, c, d] = wert
    return s


def drehe_tensor(s: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Dreht einen Tensor vierter Stufe mit der Drehmatrix r."""
    return np.einsum("ip,jq,kr,ls,pqrs->ijkl", r, r, r, r, s, optimize=True)


def drehung_um_y(winkel_rad: float) -> np.ndarray:
    """Drehmatrix um die y-Achse."""
    c, s = np.cos(winkel_rad), np.sin(winkel_rad)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


# --------------------------------------------------------------------------- #
# Nachgiebigkeits- und Steifigkeitsmatrix
# --------------------------------------------------------------------------- #


def test_nachgiebigkeit_ist_symmetrisch() -> None:
    s = nachgiebigkeit(PLA)
    assert np.allclose(s, s.T, atol=1e-18)


def test_nachgiebigkeit_ist_positiv_definit() -> None:
    s = nachgiebigkeit(PLA)
    assert np.all(np.linalg.eigvalsh(s) > 0.0)


def test_steifigkeit_ist_die_umkehrung() -> None:
    s = nachgiebigkeit(PLA)
    c = steifigkeit(PLA)
    assert np.allclose(c @ s, np.eye(6), atol=1e-10)
    assert np.allclose(c, c.T, rtol=1e-12)
    assert np.all(np.linalg.eigvalsh(c) > 0.0)


def test_nu13_konvention() -> None:
    """Projektregel: nu13 ist die Kontraktion in z bei Zug in x, also S[2,0] = -nu13/E1."""
    s = nachgiebigkeit(PLA)
    assert s[2, 0] == pytest.approx(-PLA.nu13 / PLA.E1_MPa, rel=1e-14)


def test_nu31_folgt_aus_der_symmetrie() -> None:
    """nu31 = nu13 * E3/E1, sonst waere die Nachgiebigkeitsmatrix unsymmetrisch."""
    assert PLA.nu31 == pytest.approx(PLA.nu13 * PLA.E3_MPa / PLA.E1_MPa, rel=1e-14)
    s = nachgiebigkeit(PLA)
    assert s[0, 2] == pytest.approx(-PLA.nu31 / PLA.E3_MPa, rel=1e-14)


def test_schubterme_stehen_an_der_richtigen_stelle() -> None:
    """Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy): S[3,3]=1/G23, S[4,4]=1/G13, S[5,5]=1/G12."""
    s = nachgiebigkeit(PLA)
    assert s[3, 3] == pytest.approx(1.0 / PLA.G23_MPa, rel=1e-14)
    assert s[4, 4] == pytest.approx(1.0 / PLA.G13_MPa, rel=1e-14)
    assert s[5, 5] == pytest.approx(1.0 / PLA.G12_MPa, rel=1e-14)


def test_g12_folgt_aus_e1_und_nu12() -> None:
    """In der Schichtebene gilt Isotropie, also G12 = E1 / (2 (1 + nu12))."""
    assert PLA.G12_MPa == pytest.approx(PLA.E1_MPa / (2.0 * (1.0 + PLA.nu12)), rel=1e-14)


# --------------------------------------------------------------------------- #
# Modul in beliebiger Richtung
# --------------------------------------------------------------------------- #


def test_modul_in_den_achsenrichtungen() -> None:
    """alpha ist der Winkel zur z-Achse: 0 Grad ergibt E3, 90 Grad ergibt E1."""
    assert modul_in_richtung(PLA, 0.0) == pytest.approx(PLA.E3_MPa, rel=1e-12)
    assert modul_in_richtung(PLA, np.pi / 2) == pytest.approx(PLA.E1_MPa, rel=1e-12)


@pytest.mark.parametrize("grad", [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0])
def test_modul_stimmt_mit_tensordrehung(grad: float) -> None:
    """Geschlossene Formel gegen vollstaendige Drehung des Tensors vierter Stufe.

    Gedreht wird das Material um die y-Achse, sodass seine 3-Achse (Druckrichtung)
    um alpha von der globalen z-Achse weg in Richtung x kippt. Der Modul in
    globaler z-Richtung ist dann E(alpha).
    """
    alpha = np.deg2rad(grad)
    s_voigt = nachgiebigkeit(PLA)
    s_tensor = tensor_aus_voigt(s_voigt)
    s_gedreht = drehe_tensor(s_tensor, drehung_um_y(alpha))
    # Einachsiger Zug in globaler z-Richtung: eps_zz = S'_3333 * sigma_zz
    modul_aus_drehung = 1.0 / s_gedreht[2, 2, 2, 2]
    assert modul_aus_drehung == pytest.approx(modul_in_richtung(PLA, alpha), rel=1e-10)


def test_modul_bleibt_in_den_grenzen_des_konzepts() -> None:
    """Konzept [R]: E(alpha) liegt im Beispiel nur zwischen 3300 und 3500 MPa."""
    winkel = np.linspace(0.0, np.pi / 2, 91)
    werte = np.array([modul_in_richtung(PLA, a) for a in winkel])
    assert werte.min() >= 3290.0
    assert werte.max() <= 3510.0


def test_g13_streuung_wirkt_wie_im_konzept_angegeben() -> None:
    """Konzept [R]: +-30 Prozent auf G13 aendern E(45 Grad) um -22 bzw. +18 Prozent."""
    basis = modul_in_richtung(PLA, np.pi / 4)
    niedrig = modul_in_richtung(
        OrthotropeKennwerte(PLA.E1_MPa, PLA.E3_MPa, PLA.nu12, PLA.nu13, PLA.G13_MPa * 0.7),
        np.pi / 4,
    )
    hoch = modul_in_richtung(
        OrthotropeKennwerte(PLA.E1_MPa, PLA.E3_MPa, PLA.nu12, PLA.nu13, PLA.G13_MPa * 1.3),
        np.pi / 4,
    )
    assert (niedrig / basis - 1.0) == pytest.approx(-0.22, abs=0.02)
    assert (hoch / basis - 1.0) == pytest.approx(+0.18, abs=0.02)


# --------------------------------------------------------------------------- #
# Isotroper Sonderfall
# --------------------------------------------------------------------------- #


def test_isotroper_sonderfall() -> None:
    """E1 = E3 und G13 = E/(2(1+nu)) muss den isotropen Fall reproduzieren."""
    e, nu = 3500.0, 0.36
    g = e / (2.0 * (1.0 + nu))
    iso = OrthotropeKennwerte(E1_MPa=e, E3_MPa=e, nu12=nu, nu13=nu, G13_MPa=g)

    for grad in (0.0, 17.0, 45.0, 73.0, 90.0):
        assert modul_in_richtung(iso, np.deg2rad(grad)) == pytest.approx(e, rel=1e-12)

    erwartet = np.zeros((6, 6))
    erwartet[:3, :3] = -nu / e
    np.fill_diagonal(erwartet[:3, :3], 1.0 / e)
    np.fill_diagonal(erwartet[3:, 3:], 1.0 / g)
    assert np.allclose(nachgiebigkeit(iso), erwartet, rtol=1e-14)


# --------------------------------------------------------------------------- #
# Fehlerhafte Eingaben: klare deutsche Meldung, kein stiller Standardwert
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("kennwerte", "stichwort"),
    [
        (dict(E1_MPa=-1.0), "E1"),
        (dict(E3_MPa=0.0), "E3"),
        (dict(G13_MPa=-5.0), "G13"),
        (dict(nu12=0.6), "nu12"),
        (dict(nu12=-1.5), "nu12"),
    ],
)
def test_unsinnige_kennwerte_werden_abgewiesen(kennwerte: dict, stichwort: str) -> None:
    werte = dict(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
    werte.update(kennwerte)
    with pytest.raises(ValueError, match=stichwort):
        OrthotropeKennwerte(**werte)


def test_nicht_positiv_definite_matrix_wird_gemeldet() -> None:
    """Zu grosses nu13 macht die Nachgiebigkeitsmatrix indefinit -- das muss auffallen.

    nu13 bekommt bewusst keine feste Obergrenze: Bei orthotropem Material darf eine
    Querkontraktionszahl groesser als 0,5 sein. Die Grenze ist die positive
    Definitheit, und die haengt von allen Kennwerten zusammen ab.
    """
    with pytest.raises(ValueError, match="positiv definit"):
        nachgiebigkeit(
            OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.8, G13_MPa=1250.0)
        )
