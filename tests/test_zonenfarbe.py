# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Farbe einer Offset-Zone folgt ihrem Lager oder ihrer Kraft (Nutzer, 24.11.2026)."""

from types import SimpleNamespace as N

import pytest

pytest.importorskip("pyvista", reason="pyvista ist nicht installiert")

from voxwerk.ui.qt import szene  # noqa: E402


def _k(lager=(), kraefte=(), federn=(), geschuetzt=()):
    def liste(namen):
        return tuple(N(name=n) for n in namen)

    return N(
        lager=liste(lager),
        kraefte=liste(kraefte),
        federn=liste(federn),
        geschuetzt=liste(geschuetzt),
    )


class TestZonenfarbe:
    def test_zone_eines_lagers_ist_blau(self):
        k = _k(lager=["unten"], geschuetzt=["unten_zone"])
        assert szene.zonenfarbe(k, "unten_zone") == szene.FARBE_LAGER

    def test_zone_einer_kraft_ist_rot(self):
        k = _k(kraefte=["oben"], geschuetzt=["oben_zone"])
        assert szene.zonenfarbe(k, "oben_zone") == szene.FARBE_KRAFT

    def test_zone_eines_federlagers_ist_tuerkis(self):
        k = _k(federn=["f"], geschuetzt=["f_zone"])
        assert szene.zonenfarbe(k, "f_zone") == szene.FARBE_FEDER

    def test_mehrere_stellen_tragen_die_nummer(self):
        k = _k(kraefte=["oben"], geschuetzt=["oben_zone1", "oben_zone2"])
        assert szene.zonenfarbe(k, "oben_zone2") == szene.FARBE_KRAFT

    def test_ein_eigener_geschuetzter_bereich_bleibt_gruen(self):
        k = _k(lager=["unten"], geschuetzt=["rippe"])
        assert szene.zonenfarbe(k, "rippe") == szene.FARBE_GESCHUETZT

    def test_ein_fremder_name_mit_gleichem_anfang_gehoert_nicht_dazu(self):
        k = _k(lager=["unten"], geschuetzt=["unten2_zone"])
        assert szene.zonenfarbe(k, "unten2_zone") == szene.FARBE_GESCHUETZT
