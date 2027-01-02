# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Feldglättung löscht keine dünnen Verbindungen (Zusage des Nutzers, 31.12.2026).

An Component7 löschte die Glättung 3 zwei Arme von 5 bis 6 Voxeln: Ihr geglätteter Wert lag mit
0,42 unter der Schwelle 0,44. Bei starker Glättung wandert die Schwelle deshalb örtlich mit, und
danach wird geprüft, ob eine Verbindung gerissen ist.
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy import ndimage

from voxwerk.core.problem import Gitter
from voxwerk.postprocess.netz import (
    FELDGLAETTUNG_VOXEL,
    ORTSSCHWELLE_AB_VOXEL,
    gerissene_verbindungen,
    glaette_feld,
)


def hantel(dicke: int = 5) -> tuple[np.ndarray, Gitter]:
    """Zwei Blöcke von 14 Voxeln, verbunden durch einen Steg der Dicke `dicke`; Form (z, y, x)."""
    g = Gitter(52, 20, 20, 1.0)
    f = np.zeros((20, 20, 52))
    f[3:17, 3:17, 3:17] = 1.0
    f[3:17, 3:17, 35:49] = 1.0
    a = 10 - dicke // 2
    f[a : a + dicke, a : a + dicke, 17:35] = 1.0
    return f, g


def _gauss(f: np.ndarray, s: float) -> np.ndarray:
    return np.clip(ndimage.gaussian_filter(f, s, mode="nearest"), 0.0, 1.0)


class TestDieGlaettung:
    @pytest.mark.parametrize("dicke", [3, 5, 7])
    def test_der_steg_behaelt_bei_starker_glaettung_seinen_querschnitt(self, dicke):
        f, g = hantel(dicke)
        assert _gauss(f, 3.0)[10, 10, 26] < 0.5 or dicke == 7  # so verschwand er bisher
        aus = glaette_feld(f.ravel(), g, 3.0, auflage=False).reshape(f.shape)
        # Die Ecken werden rund, die Fläche bleibt im Mittel, wo sie war.
        assert np.count_nonzero(aus[:, :, 26] >= 0.5) == pytest.approx(dicke**2, rel=0.2)

    def test_ein_enger_spalt_waechst_nicht_zu(self):
        """Der Spalt ist das Spiegelbild des Stegs: 4 Voxel Luft zwischen zwei Platten."""
        g = Gitter(40, 24, 24, 1.0)
        f = np.ones((24, 24, 40))
        f[:, :, 18:22] = 0.0
        assert _gauss(f, 3.0)[12, 12, 20] > 0.45
        aus = glaette_feld(f.ravel(), g, 3.0, auflage=False).reshape(f.shape)
        assert np.count_nonzero(aus[12, 12] < 0.5) == 4

    def test_eine_ebene_flaeche_bleibt_liegen(self):
        g = Gitter(24, 24, 24, 1.0)
        f = np.zeros((24, 24, 24))
        f[:12] = 1.0
        aus = glaette_feld(f.ravel(), g, 3.0, auflage=False).reshape(f.shape)
        # Die Fläche liegt mitten zwischen Schicht 11 und 12.
        np.testing.assert_allclose(aus[11] + aus[12], 1.0, atol=1e-4)
        np.testing.assert_allclose(aus, _gauss(f, 3.0), atol=1e-2)

    def test_eine_flache_schraege_verliert_ihre_stufen(self):
        """1:6 geneigt: Folgte die Schwelle jeder Stufe, blieben sie stehen."""
        g = Gitter(96, 12, 56, 1.0)
        z, _, x = np.mgrid[:56, :12, :96].astype(float)
        f = (z <= 28.0 + (x - 48.0) / 6.0).astype(float)
        aus = glaette_feld(f.ravel(), g, 3.0, auflage=False).reshape(f.shape)[:, 6, 24:72]
        i = np.count_nonzero(aus >= 0.5, axis=0) - 1
        spalte = np.arange(48)
        oben, unten = aus[i, spalte], aus[i + 1, spalte]
        hoehe = i + (oben - 0.5) / (oben - unten)
        rest = hoehe - np.polyval(np.polyfit(spalte, hoehe, 1), spalte)
        assert np.ptp(rest) < 0.05  # roh 0,93 Voxel

    def test_eine_kleinere_schwelle_verschiebt_steg_und_block_gleich_weit(self):
        """Sonst nähme das Zielvolumen sein Material vor allem an dünnen Stellen."""
        f, g = hantel(5)
        aus = glaette_feld(f.ravel(), g, 3.0, auflage=False).reshape(f.shape)

        def breite(zeile: np.ndarray, schwelle: float) -> float:
            fein = np.interp(np.linspace(0, 19, 1901), np.arange(20), zeile)
            return 0.01 * np.count_nonzero(fein >= schwelle)

        steg, block = (breite(aus[10, :, x], 0.47) - breite(aus[10, :, x], 0.53) for x in (26, 10))
        assert steg < 2.5 * block

    def test_bis_zur_grenze_gilt_der_reine_gauss_filter(self):
        f, g = hantel()
        assert ORTSSCHWELLE_AB_VOXEL >= FELDGLAETTUNG_VOXEL  # die Voreinstellung bleibt
        for s in (FELDGLAETTUNG_VOXEL, ORTSSCHWELLE_AB_VOXEL):
            aus = glaette_feld(f.ravel(), g, s, auflage=False)
            np.testing.assert_allclose(aus, _gauss(f, s).ravel())


class TestGerisseneVerbindungen:
    def test_ein_fehlender_steg_wird_gefunden(self):
        f, _ = hantel()
        gauss = ndimage.gaussian_filter(f, 3.0, mode="nearest")
        assert gerissene_verbindungen(f, gauss, 0.45) == 1

    def test_ein_zweiter_weg_verdeckt_den_riss_nicht(self):
        """Wie an Component7: Über den Boden bleibt es ein Körper, der Arm ist trotzdem weg."""
        f, _ = hantel(3)
        f[0:6, 3:17, 3:49] = 1.0  # dicker Boden verbindet beide Blöcke
        weg = f.copy()
        weg[9:12, 9:12, 23:29] = 0.0
        assert ndimage.label(weg >= 0.5)[1] == 1
        assert gerissene_verbindungen(f, weg, 0.5) == 1

    def test_ohne_riss_ist_es_null(self):
        f, g = hantel()
        assert gerissene_verbindungen(f, f, 0.5) == 0
        aus = glaette_feld(f.ravel(), g, 3.0, auflage=False).reshape(f.shape)
        assert gerissene_verbindungen(f, aus, 0.5) == 0

    def test_ein_kuerzeres_freies_ende_ist_kein_riss(self):
        f, _ = hantel()
        f[:, :, 35:] = 0.0
        kurz = f.copy()
        kurz[:, :, 28:] = 0.0
        assert gerissene_verbindungen(f, kurz, 0.5) == 0


class TestImFertigstellen:
    @staticmethod
    def _lauf(monkeypatch, breite: float, reisst_bis: float, **mehr):
        """Fertigstellen, bei dem über der Breite `reisst_bis` immer zwei Verbindungen reißen."""
        from tests.test_fertigstellen import aufgabe, verlaufendes_feld
        from voxwerk.postprocess import fertigstellen

        breiten: list[float] = []
        echt = fertigstellen.glaette_feld

        def merken(dichte, gitter, sigma, **k):
            breiten.append(sigma)
            return echt(dichte, gitter, sigma, **k)

        monkeypatch.setattr(fertigstellen, "glaette_feld", merken)
        monkeypatch.setattr(
            fertigstellen,
            "gerissene_verbindungen",
            lambda *_: 2 if breiten[-1] > reisst_bis else 0,
        )
        a = aufgabe()
        f = fertigstellen.fertiges_netz(verlaufendes_feld(a), a, feldglaettung_voxel=breite, **mehr)
        return f, breiten

    def test_bei_einem_riss_wird_schwaecher_geglaettet_und_gesagt(self, monkeypatch):
        f, breiten = self._lauf(monkeypatch, 3.0, 1.0)
        assert breiten == [3.0, 1.5, 1.0]
        assert any("schwächer geglättet (Breite 1 " in w for w in f.warnungen)

    def test_der_rueckfall_ist_nie_staerker_als_eingestellt(self, monkeypatch):
        _, breiten = self._lauf(monkeypatch, 1.0, 0.5)
        assert breiten == [1.0, 0.5]

    def test_bleibt_der_riss_steht_eine_warnung_da(self, monkeypatch):
        f, breiten = self._lauf(monkeypatch, 3.0, 0.0)
        assert breiten == [3.0, 1.5, 1.0, 0.5]
        assert any("2 dünne Verbindung" in w and "gerissen" in w for w in f.warnungen)

    def test_ohne_rueckfall_bleibt_die_eingestellte_breite(self, monkeypatch):
        f, breiten = self._lauf(monkeypatch, 1.5, 1.0, rueckfall=False)
        assert breiten == [1.5]
        assert not any("schwächer geglättet" in w for w in f.warnungen)

    def test_die_strebensuche_glaettet_ohne_rueckfall(self, monkeypatch, tmp_path):
        """U-Halter, 02.01.2027: Mit Rückfall verschwanden die Inseln und mit ihnen die Streben."""
        from types import SimpleNamespace

        from tests.test_fertigstellen import aufgabe, verlaufendes_feld
        from voxwerk import projekt

        class Genug(Exception):
            pass

        gesehen: dict = {}

        def netz(*_, **k):
            gesehen.update(k)
            raise Genug

        monkeypatch.setattr(projekt, "fertiges_netz", netz)
        monkeypatch.setattr(projekt, "_strebenvorgabe", lambda _a: (45.0, 2.0))
        a = aufgabe()
        entwurf = SimpleNamespace(
            x=np.ones(1), dichte=verlaufendes_feld(a), iterationen=5, umschaltung=None
        )
        with pytest.raises(Genug):
            projekt._streben_nachoptimieren(a, entwurf, None, tmp_path, 10, 1.5, print)
        assert gesehen["rueckfall"] is False
        assert gesehen["feldglaettung_voxel"] == 1.5

    def test_ohne_riss_gibt_es_keinen_satz_dazu(self):
        from tests.test_fertigstellen import aufgabe, verlaufendes_feld
        from voxwerk.postprocess.fertigstellen import fertiges_netz

        a = aufgabe()
        f = fertiges_netz(verlaufendes_feld(a), a)
        assert not any("Verbindung" in w for w in f.warnungen)
