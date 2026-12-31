# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Umschaltung auf b1n wartet, bis der erodierte Entwurf die Last mit dem Lager verbindet.

Gemessen am 17.11.2026 (Kopfhalter, 1,75 mm, 599.950 Elemente): In Iteration 50 schaltete der Lauf
um. Im erodierten Entwurf (eta 0,75) hing ein Lastgebiet (1.159 Elemente, 595 davon belastet)
bei Dichte 0,5 an keinem Lager mehr; das System war nicht lösbar (Mehrgitter und AMG-Rückfall
scheiterten, Residuum 6,5e+02). Der Lauf brach nach rund 40 Minuten ab.

Jetzt wird vor der Umschaltung geprüft, ob im erodierten Entwurf jedes belastete Material über
Flächennachbarn mit Dichte über `umschalt_zusammenhang` (0,5, die Binarisierungsschwelle) an ein
Lager anschließt. Wenn nicht, bleibt der Lauf in der Kette ohne b1n und prüft in der nächsten
Iteration wieder.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_mindestgroesse_b1n import STUFE, aufgabe, robust_zu

from voxwerk.core import Gitter, Lastfall
from voxwerk.fem.lasten import volumenlast_matrix
from voxwerk.optimize import Konstanten
from voxwerk.optimize.robust import Umschaltzustand, lastweg_unterbrochen, pruefkraefte

SCHWELLE = 0.5
# Dieselbe schnelle Fortsetzung wie in `test_mindestgroesse_b1n.py`, aber mit der Schwelle 0,5.
SCHNELL = {"strafexponent_alle": 2, "beta_alle": 3}


def _gitter() -> Gitter:
    return Gitter(8, 5, 4, h_mm=1.0)


def _lager(gitter: Gitter) -> np.ndarray:
    knoten = gitter.knotenkoordinaten()
    return gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))


def _last(gitter: Gitter) -> np.ndarray:
    """Eine Last auf den Knoten der rechten Seite."""
    knoten = gitter.knotenkoordinaten()
    k = np.zeros(gitter.ndof)
    k[np.flatnonzero(knoten[:, 0] > gitter.nelx * gitter.h_mm - 1e-9) * 3 + 1] = -1.0
    return k


def _feld(gitter: Gitter, wert: float = 1.0) -> np.ndarray:
    return np.full((gitter.nelz, gitter.nely, gitter.nelx), wert)


class TestLastwegUnterbrochen:
    def test_ein_voller_block_ist_verbunden(self):
        g = _gitter()
        n = lastweg_unterbrochen(_feld(g).ravel(), g, _lager(g), [_last(g)], SCHWELLE)
        assert n == 0

    def test_eine_leere_scheibe_trennt_die_last_vom_lager(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0  # zwei Elementspalten leer
        n = lastweg_unterbrochen(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE)
        assert n > 0

    def test_gezaehlt_werden_die_belasteten_knoten_ohne_lager(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        # Last auf der rechten Fläche: (nely + 1) * (nelz + 1) = 30 Knoten, alle ohne Lager
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE) == 30

    def test_die_schwelle_entscheidet(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3] = 0.4
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE) > 0
        d[:, :, 3] = 0.6
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE) == 0

    def test_eine_dichte_genau_auf_der_schwelle_verbindet_nicht(self):
        """Material ist, was über der Schwelle liegt (wie bei der Binarisierung)."""
        g = _gitter()
        d = _feld(g)
        d[:, :, 3] = SCHWELLE
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE) > 0

    def test_nur_eine_kante_verbindet_nicht(self):
        """Flächennachbarn (6er), wie beim Füllen geschlossener Hohlräume."""
        g = Gitter(4, 4, 1, h_mm=1.0)
        d = np.zeros((1, 4, 4))
        d[0, 0:2, 0:2] = 1.0  # links unten, am Lager
        d[0, 2:4, 2:4] = 1.0  # rechts oben: berührt den ersten nur an einer Kante
        knoten = g.knotenkoordinaten()
        lager = g.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
        last = np.zeros(g.ndof)
        ecke = (knoten[:, 0] > 3.0 - 1e-9) & (knoten[:, 1] > 3.0 - 1e-9)
        last[np.flatnonzero(ecke) * 3 + 2] = 1.0
        assert lastweg_unterbrochen(d.ravel(), g, lager, [last], SCHWELLE) > 0

    def test_eine_last_nur_an_leeren_elementen_ist_nicht_getragen(self):
        """Der erodierte Entwurf kann die Fläche der Last wegfressen (Kragarm im Test)."""
        g = _gitter()
        d = _feld(g)
        d[:, :, 7] = 0.0  # die belastete Außenspalte ist leer
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE) == 30

    def test_ein_knoten_an_leerem_und_getragenem_element_ist_getragen(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 7] = 0.0
        knoten = g.knotenkoordinaten()
        innen = np.zeros(g.ndof)  # Last auf der Fläche x = 7: dort grenzt Material (Spalte 6)
        innen[np.flatnonzero(np.abs(knoten[:, 0] - 7.0) < 1e-9) * 3 + 1] = -1.0
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [innen], SCHWELLE) == 0

    def test_mehrere_lastfaelle_der_schlechteste_zaehlt(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        knoten = g.knotenkoordinaten()
        links = np.zeros(g.ndof)  # eine Last am Lager: immer verbunden
        links[np.flatnonzero(knoten[:, 0] < 1e-9) * 3 + 2] = 1.0
        n = lastweg_unterbrochen(d.ravel(), g, _lager(g), [links, _last(g)], SCHWELLE)
        assert n == 30

    def test_ohne_last_gibt_es_nichts_zu_trennen(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        assert lastweg_unterbrochen(d.ravel(), g, _lager(g), [np.zeros(g.ndof)], SCHWELLE) == 0

    def test_ein_lager_in_jeder_insel_verbindet_jede_insel(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        knoten = g.knotenkoordinaten()
        rechts = g.freiheitsgrade(np.flatnonzero(knoten[:, 0] > 8.0 - 1e-9))
        lager = np.concatenate([_lager(g), rechts])
        assert lastweg_unterbrochen(d.ravel(), g, lager, [_last(g)], SCHWELLE) == 0

    def test_falsche_eingaben_werden_gemeldet(self):
        g = _gitter()
        with pytest.raises(ValueError, match="Elemente"):
            lastweg_unterbrochen(np.ones(5), g, _lager(g), [_last(g)], SCHWELLE)
        with pytest.raises(ValueError, match="Schwelle"):
            lastweg_unterbrochen(_feld(g).ravel(), g, _lager(g), [_last(g)], 1.5)
        with pytest.raises(ValueError, match="Lastvektor"):
            lastweg_unterbrochen(_feld(g).ravel(), g, _lager(g), [np.zeros(7)], SCHWELLE)


def _getrennter_entwurf(r) -> np.ndarray:
    """Ein Entwurf, dessen erodierte Fassung die Last vom Lager trennt (leere Mitte)."""
    g = r.funktionale.operator.gitter
    x = np.ones(r.funktionale.n_aktiv)
    feld = x.reshape(g.nelz, g.nely, g.nelx)
    feld[:, :, 3:6] = 0.0
    return feld.ravel()


class TestUmschaltung:
    def test_ein_getrennter_entwurf_verschiebt_die_umschaltung(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        x = _getrennter_entwurf(r)
        r.merke_grauanteil(0.1)
        assert not r.pruefe_umschaltung(STUFE, x)
        assert not r.zustand.umgeschaltet
        assert r.zustand.verschoben == 1
        assert not r.pruefe_umschaltung(STUFE + 1, x)
        assert r.zustand.verschoben == 2

    def test_ein_verbundener_entwurf_schaltet_um(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        x = np.ones(r.funktionale.n_aktiv)
        r.merke_grauanteil(0.1)
        assert r.pruefe_umschaltung(STUFE, x)
        assert r.zustand.iteration == STUFE
        assert r.zustand.verschoben == 0

    def test_nach_dem_verschieben_wird_spaeter_umgeschaltet(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.1)
        assert not r.pruefe_umschaltung(STUFE, _getrennter_entwurf(r))
        assert r.pruefe_umschaltung(STUFE + 1, np.ones(r.funktionale.n_aktiv))
        assert r.zustand.iteration == STUFE + 1
        assert r.zustand.verschoben == 1

    def test_ohne_entwurf_gilt_das_alte_kriterium(self):
        """Der Aufruf ohne x (ältere Aufrufer, Tests) prüft nur den Grauanteil."""
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.1)
        assert r.pruefe_umschaltung(STUFE)

    def test_ueber_der_grauschwelle_wird_nicht_auf_zusammenhang_geprueft(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.5)
        assert not r.pruefe_umschaltung(STUFE, _getrennter_entwurf(r))
        assert r.zustand.verschoben == 0

    def test_ein_umgeschalteter_lauf_mit_verbundenem_entwurf_bleibt_dabei(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.1)
        assert r.pruefe_umschaltung(STUFE, np.ones(r.funktionale.n_aktiv))
        assert r.pruefe_umschaltung(STUFE + 1, np.ones(r.funktionale.n_aktiv))
        assert r.zustand.zurueckgenommen is None

    def test_ohne_entwurf_bleibt_ein_umgeschalteter_lauf_umgeschaltet(self):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.1)
        assert r.pruefe_umschaltung(STUFE, np.ones(r.funktionale.n_aktiv))
        assert r.pruefe_umschaltung(STUFE + 1)

    def test_die_schwelle_ist_eine_konstante(self):
        assert Konstanten().umschalt_zusammenhang == 0.5
        with pytest.raises(ValueError, match="Zusammenhang"):
            Konstanten(umschalt_zusammenhang=0.0)
        with pytest.raises(ValueError, match="Zusammenhang"):
            Konstanten(umschalt_zusammenhang=1.0)


class TestZustandUndMeldung:
    def test_der_zaehler_geht_durch_den_checkpoint(self):
        z = Umschaltzustand(grauanteil_zuletzt=0.1, verschoben=4)
        zurueck = Umschaltzustand.aus_feldern(z.als_felder())
        assert zurueck.verschoben == 4

    def test_ein_aelterer_checkpoint_ohne_zaehler_wird_gelesen(self):
        """Dateien von vor dem 17.11.2026 tragen das Feld nicht; sie sind nicht kaputt."""
        felder = Umschaltzustand(grauanteil_zuletzt=0.1).als_felder()
        del felder["verschoben"]
        assert Umschaltzustand.aus_feldern(felder).verschoben == 0

    def test_andere_fehlende_felder_bleiben_ein_fehler(self):
        felder = Umschaltzustand(grauanteil_zuletzt=0.1).als_felder()
        del felder["pruefungen"]
        with pytest.raises(ValueError, match="pruefungen"):
            Umschaltzustand.aus_feldern(felder)

    def test_die_meldung_nennt_die_verschiebung_und_den_grund(self):
        k = Konstanten()
        z = Umschaltzustand(
            grauanteil_zuletzt=0.1, pruefungen=5, kleinster_grauanteil=0.1, verschoben=5
        )
        text = z.meldung(k)
        assert "5 Iterationen" in text
        assert "Lager" in text and "Last" in text
        assert "nicht eingeschaltet" in text

    def test_die_meldung_nach_der_umschaltung_nennt_die_wartezeit(self):
        k = Konstanten()
        z = Umschaltzustand(iteration=60, grauanteil=0.2, pruefungen=11, verschoben=10)
        text = z.meldung(k)
        assert "ab Iteration 60" in text
        assert "10 Iterationen" in text


class TestMeldungNachDerUmschaltung:
    """Reißt der Lastweg erst **nach** der Umschaltung, scheitert der Löser (Testliste R1).

    Der Lauf bricht dann weiter ab, aber die Meldung nennt die wahrscheinliche Ursache und die
    Abhilfe, statt nur „Der AMG-Löser ist nicht vorangekommen" zu sagen.
    """

    def _scheitern_lassen(self, r, monkeypatch) -> None:
        def kaputt(*_a, **_k):
            raise RuntimeError("Der AMG-Löser ist nach 51 Iterationen nicht mehr vorangekommen.")

        monkeypatch.setattr(r.funktionale, "_zustand", kaputt)
        r.zustand = replace(r.zustand, iteration=STUFE, grauanteil=0.1, schranke_dil=0.5, aufrufe=1)

    def test_bei_getrenntem_lastweg_nennt_die_meldung_die_ursache(self, monkeypatch):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        self._scheitern_lassen(r, monkeypatch)
        with pytest.raises(RuntimeError) as fehler:
            r.auswerten(_getrennter_entwurf(r), strafexponent=3.0)
        text = str(fehler.value)
        assert "nicht mehr vorangekommen" in text, "die ursprüngliche Meldung bleibt"
        assert "Lager" in text and "Last" in text
        assert "Voxelkante" in text and "Mindestdicke" in text, "die Abhilfe steht dabei"
        assert isinstance(fehler.value.__cause__, RuntimeError)

    def test_bei_verbundenem_lastweg_bleibt_die_meldung_unveraendert(self, monkeypatch):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        self._scheitern_lassen(r, monkeypatch)
        with pytest.raises(RuntimeError) as fehler:
            r.auswerten(np.ones(r.funktionale.n_aktiv), strafexponent=3.0)
        assert str(fehler.value) == (
            "Der AMG-Löser ist nach 51 Iterationen nicht mehr vorangekommen."
        )


class TestAussetzenNachDerUmschaltung:
    """Reisst der Lastweg im erodierten Entwurf **nach** der Umschaltung, wird ausgesetzt.

    Kopfhalter 18.11.2026: Umschaltung bei Iteration 50, ab Iteration 61 hing die Last im
    erodierten Entwurf an keinem Lager. Bis 24.11.2026 ging der Lauf danach **dauerhaft** ohne b1n
    weiter. Wandwinkel2 (25.11.2026): Der Lastweg riss in Iteration 63, als der Optimierer die
    Verbindung gerade verstaerkte; die dauerhafte Rücknahme verwarf b1n fuer den Rest des Laufs.
    Jetzt rechnet nur die betroffene Iteration ohne b1n, die naechste versucht es wieder.
    """

    def _umgeschaltet(self, monkeypatch=None):
        _, r = robust_zu(aufgabe(), Konstanten(**SCHNELL))
        r.merke_grauanteil(0.1)
        assert r.pruefe_umschaltung(STUFE, np.ones(r.funktionale.n_aktiv))
        return r

    def test_ein_getrennter_entwurf_setzt_diese_iteration_aus(self):
        r = self._umgeschaltet()
        assert not r.pruefe_umschaltung(STUFE + 1, _getrennter_entwurf(r))
        z = r.zustand
        assert z.umgeschaltet, "umgeschaltet bleibt es"
        assert z.zurueckgenommen is None
        assert z.ausgesetzt == 1 and z.zuletzt_ausgesetzt
        assert z.iteration == STUFE

    def test_die_naechste_iteration_versucht_es_wieder(self):
        r = self._umgeschaltet()
        r.pruefe_umschaltung(STUFE + 1, _getrennter_entwurf(r))
        assert r.pruefe_umschaltung(STUFE + 2, np.ones(r.funktionale.n_aktiv))
        assert r.zustand.ausgesetzt == 1 and not r.zustand.zuletzt_ausgesetzt

    def test_mehrmals_aussetzen_zaehlt_mit(self):
        r = self._umgeschaltet()
        for i in range(3):
            assert not r.pruefe_umschaltung(STUFE + 1 + i, _getrennter_entwurf(r))
        assert r.zustand.ausgesetzt == 3

    def test_der_zaehler_geht_durch_den_checkpoint(self):
        r = self._umgeschaltet()
        r.pruefe_umschaltung(STUFE + 1, _getrennter_entwurf(r))
        zurueck = Umschaltzustand.aus_feldern(r.zustand.als_felder())
        assert zurueck.ausgesetzt == 1 and zurueck.umgeschaltet

    def test_ein_aelterer_checkpoint_ohne_das_feld_wird_gelesen(self):
        felder = Umschaltzustand(iteration=5, grauanteil=0.1).als_felder()
        del felder["ausgesetzt"]
        assert Umschaltzustand.aus_feldern(felder).ausgesetzt == 0

    def test_ein_alter_checkpoint_mit_zurueckgenommen_bleibt_zurueckgenommen(self):
        z = Umschaltzustand(iteration=5, grauanteil=0.1, zurueckgenommen=7)
        zurueck = Umschaltzustand.aus_feldern(z.als_felder())
        assert zurueck.zurueckgenommen == 7 and not zurueck.umgeschaltet

    def test_die_meldung_nennt_das_aussetzen(self):
        r = self._umgeschaltet()
        r.pruefe_umschaltung(STUFE + 1, _getrennter_entwurf(r))
        text = r.zustand.meldung(r.konstanten)
        assert "1 Iterationen" in text and "ohne b1n" in text and "wieder versucht" in text

    def test_lastweg_ok_sagt_ob_b1n_auswertbar_ist(self):
        r = self._umgeschaltet()
        assert r.lastweg_ok(np.ones(r.funktionale.n_aktiv))
        assert not r.lastweg_ok(_getrennter_entwurf(r))


class TestAussetzenInDerSchleife:
    def test_der_lauf_setzt_aus_und_schaltet_wieder_ein(self, monkeypatch):
        import voxwerk.optimize.robust as modul
        from voxwerk.optimize.schleife import PHASE_ROBUST, PHASE_VOR, optimiere

        aufrufe: list[int] = []

        def zerreisst_im_dritten_und_vierten(*_a, **_k):
            aufrufe.append(1)
            return len(aufrufe) not in (3, 4)  # sonst verbunden: kein Zufall des kleinen Modells

        monkeypatch.setattr(modul, "lastweg_ausreichend", zerreisst_im_dritten_und_vierten)
        a = aufgabe()
        k = Konstanten(
            **{**SCHNELL, "umschalt_zusammenhang": 0.01},
            max_iterationen=STUFE + 8,
            umschalt_grauanteil=1.0,
        )
        f, r = robust_zu(a, k)
        ergebnis = optimiere(f, a.ziel.verbleibender_anteil, konstanten=k, umschaltung=r)
        phasen = [z.phase for z in ergebnis.protokoll]
        # STUFE: umgeschaltet; STUFE + 1: b1n; STUFE + 2 und + 3: ausgesetzt; danach wieder b1n.
        assert phasen[STUFE : STUFE + 2] == [PHASE_ROBUST, PHASE_ROBUST], phasen
        assert phasen[STUFE + 2 : STUFE + 4] == [PHASE_VOR, PHASE_VOR], phasen
        assert all(p == PHASE_ROBUST for p in phasen[STUFE + 4 :]), phasen[STUFE:]
        assert len(ergebnis.protokoll) == STUFE + 8, "der Lauf wird fertig"
        z = ergebnis.umschaltung
        assert z.iteration == STUFE and z.ausgesetzt == 2 and z.zurueckgenommen is None
        assert z.umgeschaltet
        assert np.all(np.isfinite(ergebnis.dichte))


class TestVolumenlast:
    """Motorhalter, 31.12.2026: Eigengewicht und Beschleunigung stehen an jedem Knoten, bei der
    Restdichte leerer Elemente auch dort, wo kein Material ist. Die Prüfung zählte 47.160 statt 960
    belastete Knoten, und schon das erste weggenommene Material galt als loser Lastweg."""

    @staticmethod
    def _fall(g: Gitter) -> Lastfall:
        je_element = np.tile([0.0, 0.0, -1e-3], (g.nel, 8, 1))
        v = volumenlast_matrix(g.elementknoten(), g.ndof, je_element)
        fest = _last(g)
        return Lastfall(1, fest + v @ np.ones(g.nel), einleitung_N=fest, volumenlast=v)

    def _lose(self, g: Gitter, feld: np.ndarray) -> int:
        d = feld.ravel()
        kraefte = pruefkraefte([self._fall(g)], d, SCHWELLE)
        return lastweg_unterbrochen(d, g, _lager(g), kraefte, SCHWELLE)

    def test_leere_stellen_tragen_keine_volumenlast(self):
        g = _gitter()
        feld = _feld(g)
        feld[2:, :, :6] = 1e-3
        assert self._lose(g, feld) == 0

    def test_ein_schwebendes_stueck_mit_gewicht_ist_lose(self):
        g = _gitter()
        feld = _feld(g)
        feld[1:, :, :] = 1e-3
        feld[3, 0:2, 3:5] = 1.0
        ohne = feld.copy()
        ohne[3, 0:2, 3:5] = 1e-3
        assert self._lose(g, feld) - self._lose(g, ohne) == 18

    def test_ohne_volumenlast_bleibt_die_last_dieselbe(self):
        g = _gitter()
        fall = Lastfall(1, _last(g))
        assert np.array_equal(pruefkraefte([fall], _feld(g).ravel(), SCHWELLE)[0], fall.kraft_N)
