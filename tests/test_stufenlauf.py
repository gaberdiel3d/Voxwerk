"""Grob-zu-fein: die Topologie grob finden, den Schluss fein rechnen.

Die teure Frage ist nicht die Schleife, sondern **was beim
Stufenwechsel mitwandert**. Dieselbe Liste hat das Projekt beim
Fortsetzen schon viermal gekostet: Bezugswert, Optimiererzustand,
Normierungen der Festigkeitsbedingung und am 25.10.2026 die
Warmstartvektoren. Jedes Mal lief es weiter und wich still ab.

Geprüft wird deshalb einzeln, was mitgeht und was nicht.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.optimize.stufen import (
    VORGABESTUFEN,
    Stufe,
    stufenfolge,
)


class TestDieStufenfolge:
    def test_die_endaufloesung_ist_immer_die_letzte(self):
        folge = stufenfolge(1.0)
        assert folge[-1].voxelgroesse_mm == pytest.approx(1.0)

    def test_groebere_stufen_kommen_davor(self):
        folge = stufenfolge(1.0)
        groessen = [s.voxelgroesse_mm for s in folge]
        assert groessen == sorted(groessen, reverse=True)
        assert len(folge) == len(VORGABESTUFEN)

    def test_feinere_stufen_als_das_ziel_fallen_weg(self):
        """Wer mit 2 mm rechnet, braucht keine 1-mm-Stufe."""
        folge = stufenfolge(2.0)
        assert [s.voxelgroesse_mm for s in folge] == [3.0, 2.0]

    def test_eine_grobe_endaufloesung_ergibt_eine_stufe(self):
        assert [s.voxelgroesse_mm for s in stufenfolge(4.0)] == [4.0]

    def test_die_letzte_stufe_laeuft_bis_zur_konvergenz(self):
        """Eine Obergrenze auf der feinen Stufe waere ein stiller Abbruch."""
        assert stufenfolge(1.0)[-1].iterationen is None

    def test_die_groben_stufen_sind_begrenzt(self):
        """Dort wird die Topologie gesucht, nicht auskonvergiert."""
        for stufe in stufenfolge(1.0)[:-1]:
            assert stufe.iterationen is not None

    def test_eine_unbrauchbare_endaufloesung_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Endaufloesung"):
            stufenfolge(0.0)
        with pytest.raises(ValueError, match="Endaufloesung"):
            stufenfolge(-1.0)

    def test_eine_eigene_folge_laesst_sich_setzen(self):
        eigen = (Stufe(8.0, 5), Stufe(4.0, 5))
        assert [s.voxelgroesse_mm for s in stufenfolge(4.0, eigen)] == [8.0, 4.0]


class TestDerLaufUeberStufen:
    """Mit einer gestellten Aufgabenquelle -- ohne CAD und in Millisekunden."""

    def _quelle(self):
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415

        gesehen: list[float] = []

        def aufgabe_fuer(groesse: float):
            gesehen.append(groesse)
            # Die Kantenlaenge bestimmt die Elementzahl; hier grob
            # nachgebildet, damit die Gitter wirklich verschieden sind.
            n = max(4, int(round(8 / groesse)))
            return _kragarm(nelx=2 * n, nely=n, nelz=n)

        return aufgabe_fuer, gesehen

    def test_jede_stufe_wird_gebaut(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

        quelle, gesehen = self._quelle()
        fuehre_stufenlauf_aus(
            quelle,
            1.0,
            stufen=(Stufe(2.0, 2), Stufe(1.0, None)),
            konstanten=Konstanten(max_iterationen=4),
        )
        assert gesehen == [2.0, 1.0]

    def test_das_ergebnis_gehoert_zur_letzten_stufe(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

        quelle, _ = self._quelle()
        ergebnis = fuehre_stufenlauf_aus(
            quelle,
            1.0,
            stufen=(Stufe(2.0, 2), Stufe(1.0, None)),
            konstanten=Konstanten(max_iterationen=4),
        )
        fein = quelle(1.0)
        assert ergebnis.ergebnis.dichte.size == fein.gitter.nel

    def test_die_zweite_stufe_faengt_nicht_bei_null_an(self):
        """Der Sinn der Sache: Das Dichtefeld wandert mit."""
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

        quelle, _ = self._quelle()
        ergebnis = fuehre_stufenlauf_aus(
            quelle,
            1.0,
            stufen=(Stufe(2.0, 3), Stufe(1.0, None)),
            konstanten=Konstanten(max_iterationen=5),
        )
        # Waere nichts uebertragen worden, stuende die feine Stufe noch
        # nahe am gleichmaessigen Startfeld.
        assert ergebnis.ergebnis.dichte.std() > 0.05

    def test_der_iterationszaehler_laeuft_durch(self):
        """Sonst faengt jede Stufe bei beta = 1 wieder an."""
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

        quelle, _ = self._quelle()
        ergebnis = fuehre_stufenlauf_aus(
            quelle,
            1.0,
            stufen=(Stufe(2.0, 3), Stufe(1.0, None)),
            konstanten=Konstanten(max_iterationen=6),
        )
        # Die letzte Stufe muss **nach** den drei groben anfangen; sonst
        # stuenden p und beta wieder am Anfang ihrer Fortsetzung.
        assert ergebnis.ergebnis.protokoll[0].iteration >= 3

    def test_ohne_grobe_stufe_ist_es_ein_gewoehnlicher_lauf(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
        from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

        quelle, _ = self._quelle()
        konstanten = Konstanten(max_iterationen=4)
        ueber_stufen = fuehre_stufenlauf_aus(
            quelle, 1.0, stufen=(Stufe(1.0, None),), konstanten=konstanten
        )
        gewoehnlich = fuehre_lauf_aus(quelle(1.0), konstanten=konstanten)
        assert np.allclose(ueber_stufen.ergebnis.dichte, gewoehnlich.ergebnis.dichte, atol=1e-9)

    def test_nach_stufe_erhaelt_ergebnis_und_gitter(self):
        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

        quelle, _ = self._quelle()
        aufrufe = []
        ergebnis = fuehre_stufenlauf_aus(
            quelle,
            1.0,
            stufen=(Stufe(2.0, 2), Stufe(1.0, None)),
            konstanten=Konstanten(max_iterationen=4),
            nach_stufe=lambda nummer, stufe, lauf, aufgabe: aufrufe.append(
                (nummer, stufe.voxelgroesse_mm, lauf, aufgabe.gitter)
            ),
        )
        assert [a[:2] for a in aufrufe] == [(1, 2.0), (2, 1.0)]
        assert aufrufe[-1][2] is ergebnis
        assert aufrufe[-1][3].nel == ergebnis.ergebnis.dichte.size
