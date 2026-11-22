# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Abdeckung von Lager- und Kraftflächen im Ergebnis (Nutzer, 09.11.2026).

Wie viele der Knoten, an denen eine Lager- oder Kraftfläche angreift, hängen im fertigen Teil
noch an Material? Die Optimierung kann eine Fläche, die nicht durch eine geschützte Zone gehalten
wird, ganz oder teilweise freilegen; der Bericht sagt es. Nur Anzeige, kein automatischer Ring.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.problem import Gitter, Zonen
from voxwerk.geometry_in.auswahl import Ebene
from voxwerk.postprocess.abdeckung import (
    Abdeckung,
    abdeckung_der_auswahlen,
    warnungen_zur_abdeckung,
)


def _gitter() -> Gitter:
    return Gitter(4, 4, 4, h_mm=1.0)


def _zonen(gitter: Gitter, fest: np.ndarray | None = None) -> Zonen:
    nel = gitter.nel
    fest = np.zeros(nel, dtype=bool) if fest is None else fest
    return Zonen(aktiv=~fest, fest=fest, leer=np.zeros(nel, dtype=bool))


def _bodenebene() -> Ebene:
    return Ebene(
        name="boden", punkt_mm=np.array([0.0, 0.0, 0.0]), normale=np.array([0.0, 0.0, 1.0])
    )


class TestAbdeckung:
    def test_ein_volles_bauteil_deckt_alles_ab(self) -> None:
        g = _gitter()
        ergebnis = abdeckung_der_auswahlen(
            g, _zonen(g), np.ones(g.nel), [("Lager", "boden", _bodenebene())]
        )
        assert len(ergebnis) == 1
        a = ergebnis[0]
        assert isinstance(a, Abdeckung)
        assert a.art == "Lager" and a.name == "boden"
        assert a.mit_material == a.knoten > 0
        assert a.anteil == 1.0

    def test_fehlt_die_unterste_schicht_ist_nur_ein_teil_abgedeckt(self) -> None:
        g = _gitter()
        dichte = np.ones(g.nel).reshape(g.nelz, g.nely, g.nelx)
        dichte[0] = 0.0  # unterste Elementschicht weg
        a = abdeckung_der_auswahlen(
            g, _zonen(g), dichte.ravel(), [("Kraft", "boden", _bodenebene())]
        )[0]
        # Knoten bei z = 0 (nur an der leeren Schicht) fallen weg, bei z = 1 hängen sie an Material
        assert 0.0 < a.anteil < 1.0
        assert a.mit_material == a.knoten // 2

    def test_eine_geschuetzte_zone_haelt_die_flaeche(self) -> None:
        g = _gitter()
        dichte = np.ones(g.nel).reshape(g.nelz, g.nely, g.nelx)
        dichte[0] = 0.0
        fest = np.zeros(g.nel, dtype=bool).reshape(g.nelz, g.nely, g.nelx)
        fest[0] = True
        a = abdeckung_der_auswahlen(
            g, _zonen(g, fest.ravel()), dichte.ravel(), [("Lager", "boden", _bodenebene())]
        )[0]
        assert a.anteil == 1.0

    def test_die_schwelle_gilt(self) -> None:
        g = _gitter()
        dichte = np.full(g.nel, 0.4)
        a = abdeckung_der_auswahlen(
            g, _zonen(g), dichte, [("Lager", "boden", _bodenebene())], schwelle=0.5
        )[0]
        assert a.mit_material == 0
        b = abdeckung_der_auswahlen(
            g, _zonen(g), dichte, [("Lager", "boden", _bodenebene())], schwelle=0.3
        )[0]
        assert b.anteil == 1.0

    def test_falsche_laenge_des_dichtefelds_wird_abgelehnt(self) -> None:
        g = _gitter()
        with pytest.raises(ValueError, match="Elemente"):
            abdeckung_der_auswahlen(g, _zonen(g), np.ones(3), [("Lager", "x", _bodenebene())])

    def test_ohne_auswahlen_gibt_es_nichts(self) -> None:
        g = _gitter()
        assert abdeckung_der_auswahlen(g, _zonen(g), np.ones(g.nel), []) == []


class TestWarnungen:
    def test_unter_der_grenze_gibt_es_eine_warnung(self) -> None:
        w = warnungen_zur_abdeckung([Abdeckung("Lager", "lager1", 100, 40)])
        assert len(w) == 1 and "lager1" in w[0] and "40" in w[0]

    def test_volle_abdeckung_gibt_keine(self) -> None:
        assert warnungen_zur_abdeckung([Abdeckung("Kraft", "k", 100, 100)]) == []

    def test_die_grenze_ist_neunzig_prozent(self) -> None:
        assert warnungen_zur_abdeckung([Abdeckung("Lager", "a", 100, 90)]) == []
        assert len(warnungen_zur_abdeckung([Abdeckung("Lager", "a", 100, 89)])) == 1

    def test_eine_flaeche_ohne_knoten_hat_anteil_null(self) -> None:
        assert Abdeckung("Lager", "a", 0, 0).anteil == 0.0
