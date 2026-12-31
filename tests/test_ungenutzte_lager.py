# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lager, die nichts tragen, müssen nicht verbunden sein (Nutzer, 31.12.2026)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.lesen import (  # noqa: E402
    AuswahlAngabe,
    FederAngabe,
    GeschuetztAngabe,
    LagerAngabe,
)
from voxwerk.core.problem import Gitter  # noqa: E402
from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem  # noqa: E402
from voxwerk.postprocess.ungenutzte_lager import nimm_ungenutzte_lager_weg  # noqa: E402

GITTER = Gitter(60, 20, 10, 1.0)


@dataclass(frozen=True)
class Kraft:
    name: str
    auswahl: AuswahlAngabe


@dataclass(frozen=True)
class Konfig:
    lager: tuple = ()
    kraefte: tuple = ()
    federn: tuple = field(default=())
    geschuetzt: tuple = ()


def quader(x0, x1):
    netz = trimesh.creation.box(extents=[x1 - x0, 20.0, 10.0])
    netz.apply_translation([(x0 + x1) / 2, 10.0, 5.0])
    return netz.subdivide().subdivide()


def seite(x, normale):
    """Die Stirnfläche bei x."""
    return AuswahlAngabe(
        art="ebene",
        werte={"punkt_mm": np.array([x, 10.0, 5.0]), "normale": np.array([normale, 0.0, 0.0])},
    )


def entwurf(*bereiche):
    feld = np.zeros((10, 20, 60))
    for x0, x1 in bereiche:
        feld[:, :, x0:x1] = 1.0
    return feld.ravel()


HAUPT, RING = (0, 30), (45, 55)
KRAFT = Kraft("kraft1", seite(30.0, 1.0))
LINKS, RECHTS = seite(0.0, -1.0), seite(55.0, 1.0)


def rechne(konfig, *bereiche, feld=None):
    netz = trimesh.util.concatenate([quader(*b) for b in bereiche])
    feld = entwurf(*bereiche) if feld is None else feld
    system = Druckkoordinatensystem(np.eye(3), np.zeros(3))
    return netz, nimm_ungenutzte_lager_weg(netz, konfig, system, GITTER, feld, 0.5)


def test_loses_lager_ohne_kraft_kommt_weg():
    k = Konfig((LagerAngabe("lager1", LINKS, weitere_auswahlen=(RECHTS,)),), (KRAFT,))
    _, b = rechne(k, HAUPT, RING)
    assert b.netz.body_count == 1
    assert b.netz.volume == pytest.approx(6000.0)
    assert b.volumen_mm3 == pytest.approx(2000.0)
    assert b.namen == ("lager1 (Auswahl 2)",)
    assert b.konfiguration.lager[0].auswahlen == (LINKS,)
    (satz,) = b.hinweise
    assert "nicht gebraucht" in satz and "lager1 (Auswahl 2)" in satz


def test_ein_ganzes_lager_faellt_weg():
    k = Konfig((LagerAngabe("lager1", LINKS), LagerAngabe("lager2", RECHTS)), (KRAFT,))
    _, b = rechne(k, HAUPT, RING)
    assert [e.name for e in b.konfiguration.lager] == ["lager1"]
    assert b.namen == ("lager2",)


def test_eine_ungenutzte_feder_auch():
    feder = FederAngabe("feder1", RECHTS, np.array([1.0, 1.0, 1.0]))
    k = Konfig((LagerAngabe("lager1", LINKS),), (KRAFT,), (feder,))
    _, b = rechne(k, HAUPT, RING)
    assert b.konfiguration.federn == () and b.namen == ("feder1",)


def _zone(name, x):
    werte = {
        "mittelpunkt_mm": np.array([x, 10.0, 5.0]),
        "achsen": np.eye(3),
        "kanten_mm": np.array([6.0, 6.0, 6.0]),
    }
    return GeschuetztAngabe(name, AuswahlAngabe(art="quader", werte=werte))


def test_der_geschuetzte_ring_faellt_mit_weg():
    """Sonst setzte ihn der STEP-Export wieder ein."""
    k = Konfig(
        (LagerAngabe("lager1", LINKS, weitere_auswahlen=(RECHTS,)),),
        (KRAFT,),
        geschuetzt=(_zone("lager1_zone1", 5.0), _zone("lager1_zone2", 50.0)),
    )
    _, b = rechne(k, HAUPT, RING)
    assert [g.name for g in b.konfiguration.geschuetzt] == ["lager1_zone1"]


def test_mit_kraft_daran_bleibt_es():
    k = Konfig(
        (LagerAngabe("lager1", LINKS, weitere_auswahlen=(RECHTS,)),),
        (KRAFT, Kraft("kraft2", seite(45.0, -1.0))),
    )
    netz, b = rechne(k, HAUPT, RING)
    assert b.netz is netz and b.konfiguration is k and b.hinweise == ()


def test_loses_stueck_ohne_lager_bleibt():
    k = Konfig((LagerAngabe("lager1", LINKS),), (KRAFT,))
    netz, b = rechne(k, HAUPT, RING)
    assert b.netz is netz


def test_haengt_das_bauteil_an_keinem_lager_bleibt_alles():
    k = Konfig((LagerAngabe("lager1", RECHTS),), (KRAFT,))
    netz, b = rechne(k, HAUPT, RING)
    assert b.netz is netz


def test_erst_im_netz_gerissen_bleibt():
    """Im Entwurf verbindet ein dünner Steg beide Stücke: Das Lager kann tragen."""
    feld = entwurf(HAUPT, RING).reshape(10, 20, 60)
    feld[4:6, 9:11, 30:45] = 1.0
    k = Konfig((LagerAngabe("lager1", LINKS, weitere_auswahlen=(RECHTS,)),), (KRAFT,))
    netz, b = rechne(k, HAUPT, RING, feld=feld.ravel())
    assert b.netz is netz


def test_ein_koerper_bleibt_unveraendert():
    k = Konfig((LagerAngabe("lager1", LINKS, weitere_auswahlen=(RECHTS,)),), (KRAFT,))
    netz, b = rechne(k, HAUPT)
    assert b.netz is netz and b.konfiguration is k
