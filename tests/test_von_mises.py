# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Isotroper Modus, Stufe 2 (15.11.2026): von Mises als Festigkeitskriterium.

Vorschlag: `docs/vorschlag_isotrop.md`. Ein isotroper Werkstoff hat **einen** Kennwert, die
Streckgrenze Re, und **eine** Mode: die Vergleichsspannung nach von Mises,

    sigma_v = sqrt(sxx^2 + syy^2 + szz^2 - sxx syy - syy szz - szz sxx
                   + 3 (txy^2 + tyz^2 + txz^2)).

Die Auslastung ist `g = SF * sigma_v / Re`. Für die Schleife wird sie geglättet,
`sqrt(sigma_v^2 + eps^2) / Re` mit `eps = 1e-3 Re`: nach oben abgerundet, überall ableitbar, auch
bei spannungsfreiem Element (Wurzel mit eps^2, wie die Moden des FDM-Kriteriums).

Prüfungen: Handwerte (einachsiger Zug, reiner Schub, Druck von allen Seiten), unabhängige Formel
über die Hauptspannungen, Drehinvarianz, Schranke der Glättung, Gradient gegen Differenzenquotient
(auch am Nullpunkt) und die Bedingung der Schleife mit ihrem Gradienten.
"""

from __future__ import annotations

import numpy as np
import pytest
import yaml

from voxwerk.config.material import profil_aus_daten
from voxwerk.core.problem import Zonen
from voxwerk.strength.bedingung import Festigkeitsbedingung
from voxwerk.strength.geglaettet import (
    geglaettete_auslastung,
    geglaettete_auslastung_ableitung,
    geglaettete_moden,
    geglaettete_moden_ableitung,
)
from voxwerk.strength.versagen import (
    MODEN,
    MODENNAMEN,
    auslastung,
    auslastung_mit_wechselwirkung,
    fuehrende_mode,
    moden_von,
    versagensindex,
    versagensmoden,
)

STAHL = """
typ: isotrop
name: Pruefstahl
E_MPa: 210000
nu: 0.3
streckgrenze_MPa: 250
dichte_t_mm3: 7.85e-9
sicherheitsfaktor: 2.0
"""

PLA = {
    "name": "Pruefmaterial",
    "steifigkeit": {"E1_MPa": 3500, "E3_MPa": 3300, "nu12": 0.36, "nu13": 0.36, "G13_MPa": 1250},
    "festigkeit": {"Xt_MPa": 50, "Xc_MPa": 55, "Zt_MPa": 25, "Zc_MPa": 40, "S_MPa": 20},
    "dichte_t_mm3": 1.24e-9,
}

RE = 250.0


@pytest.fixture(scope="module")
def stahl():
    return profil_aus_daten(yaml.safe_load(STAHL))


def zufallsspannungen(n: int, seed: int = 7, skala: float = 100.0) -> np.ndarray:
    return np.random.default_rng(seed).normal(scale=skala, size=(n, 6))


def hauptspannungen(s: np.ndarray) -> np.ndarray:
    """Die drei Hauptspannungen je Zeile (Voigt: xx, yy, zz, yz, xz, xy)."""
    t = np.empty((s.shape[0], 3, 3))
    t[:, 0, 0], t[:, 1, 1], t[:, 2, 2] = s[:, 0], s[:, 1], s[:, 2]
    t[:, 1, 2] = t[:, 2, 1] = s[:, 3]
    t[:, 0, 2] = t[:, 2, 0] = s[:, 4]
    t[:, 0, 1] = t[:, 1, 0] = s[:, 5]
    return np.linalg.eigvalsh(t)


# --------------------------------------------------------------------------- #
# Das Profil
# --------------------------------------------------------------------------- #


class TestProfil:
    def test_ein_isotropes_profil_rechnet_nach_von_mises(self, stahl) -> None:
        assert stahl.festigkeit.von_mises

    def test_ein_fdm_profil_tut_es_nicht(self) -> None:
        assert not profil_aus_daten(PLA).festigkeit.von_mises

    def test_die_streuung_aendert_das_kriterium_nicht(self, stahl) -> None:
        for stufe in ("niedrig", "mittel", "hoch"):
            assert stahl.mit_streuung(stufe).festigkeit.von_mises

    def test_die_mode_heisst_von_mises(self, stahl) -> None:
        assert moden_von(stahl.festigkeit) == ("von_mises",)
        assert "von Mises" in MODENNAMEN["von_mises"]
        assert moden_von(profil_aus_daten(PLA).festigkeit) == MODEN


# --------------------------------------------------------------------------- #
# Das harte Kriterium
# --------------------------------------------------------------------------- #


class TestHartesKriterium:
    def test_einachsiger_zug_ist_spannung_durch_streckgrenze(self, stahl) -> None:
        for achse in range(3):
            s = np.zeros((1, 6))
            s[0, achse] = 100.0
            assert versagensindex(s, stahl.festigkeit)[0] == pytest.approx(100.0 / RE)

    def test_einachsiger_druck_zaehlt_wie_zug(self, stahl) -> None:
        s = np.array([[-100.0, 0, 0, 0, 0, 0]])
        assert versagensindex(s, stahl.festigkeit)[0] == pytest.approx(100.0 / RE)

    @pytest.mark.parametrize("platz", [3, 4, 5])
    def test_reiner_schub_ist_wurzel_drei_tau(self, stahl, platz: int) -> None:
        s = np.zeros((1, 6))
        s[0, platz] = 50.0
        assert versagensindex(s, stahl.festigkeit)[0] == pytest.approx(np.sqrt(3.0) * 50.0 / RE)

    def test_allseitiger_druck_macht_nichts(self, stahl) -> None:
        s = np.array([[-80.0, -80.0, -80.0, 0, 0, 0]])
        assert versagensindex(s, stahl.festigkeit)[0] == pytest.approx(0.0, abs=1e-12)

    def test_die_formel_stimmt_mit_den_hauptspannungen_ueberein(self, stahl) -> None:
        s = zufallsspannungen(200)
        p = hauptspannungen(s)
        erwartet = np.sqrt(
            0.5 * ((p[:, 0] - p[:, 1]) ** 2 + (p[:, 1] - p[:, 2]) ** 2 + (p[:, 2] - p[:, 0]) ** 2)
        )
        np.testing.assert_allclose(
            versagensindex(s, stahl.festigkeit) * RE, erwartet, rtol=1e-10, atol=1e-10
        )

    def test_drehinvarianz(self, stahl) -> None:
        """Dieselbe Spannung, um eine beliebige Achse gedreht, hat denselben Index."""
        rng = np.random.default_rng(3)
        s = zufallsspannungen(20, seed=4)
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        neu = np.empty_like(s)
        for i, z in enumerate(s):
            t = np.array(
                [[z[0], z[5], z[4]], [z[5], z[1], z[3]], [z[4], z[3], z[2]]],
            )
            d = q @ t @ q.T
            neu[i] = [d[0, 0], d[1, 1], d[2, 2], d[1, 2], d[0, 2], d[0, 1]]
        np.testing.assert_allclose(
            versagensindex(s, stahl.festigkeit), versagensindex(neu, stahl.festigkeit), rtol=1e-10
        )

    def test_die_form_ist_eine_spalte(self, stahl) -> None:
        assert versagensmoden(zufallsspannungen(5), stahl.festigkeit).shape == (5, 1)

    def test_die_auslastung_enthaelt_den_sicherheitsfaktor(self, stahl) -> None:
        s = np.array([[100.0, 0, 0, 0, 0, 0]])
        assert auslastung(s, stahl)[0] == pytest.approx(2.0 * 100.0 / RE)

    def test_die_fuehrende_mode_ist_die_einzige(self, stahl) -> None:
        assert np.all(fuehrende_mode(zufallsspannungen(10), stahl.festigkeit) == 0)

    def test_eine_wechselwirkung_gibt_es_nicht_extra(self, stahl) -> None:
        """Von Mises enthält die Überlagerung der Spannungen schon; der Zusatzwert ist derselbe."""
        s = zufallsspannungen(10)
        np.testing.assert_allclose(auslastung_mit_wechselwirkung(s, stahl), auslastung(s, stahl))


# --------------------------------------------------------------------------- #
# Die geglättete Fassung
# --------------------------------------------------------------------------- #


class TestGeglaettet:
    def test_form(self, stahl) -> None:
        assert geglaettete_moden(zufallsspannungen(6), stahl.festigkeit).shape == (6, 1)
        assert geglaettete_moden_ableitung(zufallsspannungen(6), stahl.festigkeit).shape == (
            6,
            1,
            6,
        )

    def test_sie_rundet_nur_nach_oben_und_hoechstens_um_eps(self, stahl) -> None:
        s = np.vstack([np.zeros((1, 6)), zufallsspannungen(300)])
        hart = versagensmoden(s, stahl.festigkeit)
        weich = geglaettete_moden(s, stahl.festigkeit)
        eps_anteil = 1e-3
        assert np.all(weich >= hart)
        assert np.all(weich - hart <= eps_anteil + 1e-15)

    def test_ein_leeres_element_hat_die_kleine_auslastung_eps(self, stahl) -> None:
        weich = geglaettete_moden(np.zeros((1, 6)), stahl.festigkeit)
        assert weich[0, 0] == pytest.approx(1e-3)

    def test_die_ableitung_stimmt_mit_dem_differenzenquotienten(self, stahl) -> None:
        s = np.vstack([np.zeros((1, 6)), zufallsspannungen(30)])
        analytisch = geglaettete_moden_ableitung(s, stahl.festigkeit)
        h = 1e-5
        for k in range(6):
            plus, minus = s.copy(), s.copy()
            plus[:, k] += h
            minus[:, k] -= h
            fd = (
                geglaettete_moden(plus, stahl.festigkeit)
                - geglaettete_moden(minus, stahl.festigkeit)
            ) / (2 * h)
            np.testing.assert_allclose(analytisch[:, :, k], fd, rtol=1e-6, atol=1e-9)

    def test_die_auslastung_traegt_den_sicherheitsfaktor_auch_in_der_ableitung(self, stahl) -> None:
        s = zufallsspannungen(5)
        np.testing.assert_allclose(
            geglaettete_auslastung_ableitung(s, stahl),
            2.0 * geglaettete_moden_ableitung(s, stahl.festigkeit),
        )
        np.testing.assert_allclose(
            geglaettete_auslastung(s, stahl), 2.0 * geglaettete_moden(s, stahl.festigkeit)
        )


# --------------------------------------------------------------------------- #
# Die Bedingung der Schleife
# --------------------------------------------------------------------------- #


class TestBedingung:
    def _bedingung(self, stahl, nel: int = 40) -> Festigkeitsbedingung:
        zonen = Zonen(
            aktiv=np.ones(nel, dtype=bool),
            fest=np.zeros(nel, dtype=bool),
            leer=np.zeros(nel, dtype=bool),
        )
        return Festigkeitsbedingung(zonen, np.zeros(nel, dtype=bool), stahl)

    def test_gleichmaessiger_zug_ergibt_hoechste_gleich_auslastung(self, stahl) -> None:
        b = self._bedingung(stahl)
        s = np.zeros((40, 6))
        s[:, 0] = 100.0
        w = b.auswerten(s, nachfuehren=False)
        assert w.hoechste == pytest.approx(2.0 * 100.0 / RE, rel=1e-3)

    def test_der_gradient_stimmt_mit_dem_differenzenquotienten(self, stahl) -> None:
        b = self._bedingung(stahl)
        s = zufallsspannungen(40, seed=11, skala=80.0)
        w = b.auswerten(s, nachfuehren=False)
        rng = np.random.default_rng(5)
        richtung = rng.normal(size=s.shape)
        h = 1e-6
        plus = b.auswerten(s + h * richtung, nachfuehren=False).wert
        minus = b.auswerten(s - h * richtung, nachfuehren=False).wert
        fd = (plus - minus) / (2 * h)
        assert float(np.sum(w.ableitung * richtung)) == pytest.approx(fd, rel=1e-5)

    def test_der_gradient_stimmt_auch_bei_einem_leeren_element(self, stahl) -> None:
        b = self._bedingung(stahl)
        s = zufallsspannungen(40, seed=12, skala=80.0)
        s[3] = 0.0
        w = b.auswerten(s, nachfuehren=False)
        assert np.all(np.isfinite(w.ableitung))
        h = 1e-6
        d = np.zeros_like(s)
        d[3, 0] = 1.0
        fd = (
            b.auswerten(s + h * d, nachfuehren=False).wert
            - b.auswerten(s - h * d, nachfuehren=False).wert
        ) / (2 * h)
        assert w.ableitung[3, 0] == pytest.approx(fd, rel=1e-5, abs=1e-12)


class TestAmFeModell:
    """Einachsiger Zug im ganzen Modell: Die Auslastung ist von Hand bekannt."""

    def test_zugblock_hat_die_auslastung_sicherheit_mal_sigma_durch_streckgrenze(self, stahl):
        from test_festigkeitspruefung import zugblock

        from voxwerk.strength.pruefung import pruefe_festigkeit

        sigma0 = 100.0
        aufgabe = zugblock(sigma0, werkstoff=stahl)
        befund = pruefe_festigkeit(aufgabe, np.ones(aufgabe.gitter.nel), verfahren="direkt")
        erwartet = 2.0 * sigma0 / RE
        assert befund.auslastung() == pytest.approx(erwartet, rel=1e-6)
        assert befund.schlimmster.mode == "von_mises"
