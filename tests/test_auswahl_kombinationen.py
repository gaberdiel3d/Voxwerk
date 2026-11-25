# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Alle Kombinationen aus Kraft, Lager und Offset (geschützter Bereich) auf demselben Bauteil.

Nutzer, 16.11.2026: Bei einem Dreieck mit der Kraft auf einer Seite und dem Lager auf einer anderen
muss es gehen, ebenso Offset und Lager, Offset und Kraft: **alle Kombinationen**. Das Prisma hat
drei Seitenflächen, die sich paarweise an Kanten berühren: unten (z = 0), links (x = 0) und die
Schräge. Jede Kombination muss einen Aufbau ergeben, in dem

* die Kraft als Ganzes so ist, wie der Nutzer sie angegeben hat,
* an gesperrten Freiheitsgraden keine Kraft steht,
* geschützte Bereiche als feste Elemente im Entwurfsraum stehen.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from test_aufbau import MATERIAL, konfigurationstext  # noqa: E402

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402

BASIS_X, HOEHE_Z, TIEFE_Y = 40.0, 30.0, 10.0
"""Rechtwinkliges Dreieck in der xz-Ebene (Ecken (0,0), (40,0), (0,30)), 10 mm tief in y."""

KRAFT_N = 100.0


def _ebene(punkt, normale) -> dict:
    return {"ebene": {"punkt_mm": list(punkt), "normale": list(normale)}}


UNTEN = _ebene([0, 0, 0], [0, 0, -1])
LINKS = _ebene([0, 0, 0], [-1, 0, 0])
SCHRAEGE = _ebene([BASIS_X, 0, 0], [0.6, 0, 0.8])
"""Die Schräge: 30 x + 40 z = 1200, Normale (0,6; 0; 0,8)."""


def _quader(unten, oben) -> dict:
    return {"quader": {"unten_mm": list(unten), "oben_mm": list(oben)}}


def _lager(name: str, *auswahlen) -> dict:
    return {"name": name, "auswahl": auswahlen[0] if len(auswahlen) == 1 else list(auswahlen)}


def _kraft(name: str, *auswahlen, kraft=(0.0, 0.0, -KRAFT_N), lastfall: int = 1) -> dict:
    return {
        "name": name,
        "lastfall": lastfall,
        "auswahl": auswahlen[0] if len(auswahlen) == 1 else list(auswahlen),
        "kraft_N": list(kraft),
    }


def _offset(name: str, auswahl: dict) -> dict:
    return {"name": name, "auswahl": auswahl}


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("kombinationen")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    ecken = np.array(
        [[x, y, z] for y in (0.0, TIEFE_Y) for (x, z) in ((0, 0), (BASIS_X, 0), (0, HOEHE_Z))],
        dtype=float,
    )
    trimesh.Trimesh(vertices=ecken).convex_hull.export(str(ordner / "platte.stl"))
    return ordner


def _baue(ordner: Path, name: str, lager, kraefte, geschuetzt):
    datei = ordner / f"{name}.yaml"
    datei.write_text(
        konfigurationstext(lager=lager, kraefte=kraefte, geschuetzt=geschuetzt),
        encoding="utf-8",
    )
    return baue_aufgabe(lies_konfiguration(datei))


FAELLE = {
    # Kraft und Lager auf Flächen, die sich an einer Kante berühren
    "kraft_schraege_lager_links": ([_lager("l", LINKS)], [_kraft("k", SCHRAEGE)], []),
    "kraft_schraege_lager_unten": ([_lager("l", UNTEN)], [_kraft("k", SCHRAEGE)], []),
    "kraft_unten_lager_links": ([_lager("l", LINKS)], [_kraft("k", UNTEN)], []),
    # Offset (geschützter Bereich) mit Lager
    "offset_am_lager": (
        [_lager("l", LINKS)],
        [_kraft("k", SCHRAEGE)],
        [_offset("o", _quader([0, 0, 0], [4, TIEFE_Y, HOEHE_Z]))],
    ),
    # Offset mit Kraft
    "offset_an_der_kraft": (
        [_lager("l", LINKS)],
        [_kraft("k", UNTEN)],
        [_offset("o", _quader([0, 0, 0], [BASIS_X, TIEFE_Y, 4]))],
    ),
    # Offset an Kraft und Lager zugleich, die Zonen überlappen sich an der Ecke
    "offset_an_kraft_und_lager": (
        [_lager("l", LINKS)],
        [_kraft("k", UNTEN)],
        [
            _offset("o1", _quader([0, 0, 0], [4, TIEFE_Y, HOEHE_Z])),
            _offset("o2", _quader([0, 0, 0], [BASIS_X, TIEFE_Y, 4])),
        ],
    ),
    # Kraft auf mehrere Flächen zugleich (Gesamtkraft verteilt), Lager auf der dritten
    "kraft_auf_zwei_flaechen": (
        [_lager("l", LINKS)],
        [_kraft("k", SCHRAEGE, UNTEN)],
        [],
    ),
    # Lager auf mehreren Flächen zugleich, Kraft auf der dritten
    "lager_auf_zwei_flaechen": (
        [_lager("l", LINKS, UNTEN)],
        [_kraft("k", SCHRAEGE)],
        [],
    ),
    # Zwei Kräfte auf benachbarten Flächen im selben Lastfall, Lager auf der dritten
    "zwei_kraefte_benachbart": (
        [_lager("l", LINKS)],
        [_kraft("k1", SCHRAEGE), _kraft("k2", UNTEN)],
        [],
    ),
    # Zwei Lager, die sich an einer Kante berühren
    "zwei_lager_benachbart": (
        [_lager("l1", LINKS), _lager("l2", UNTEN)],
        [_kraft("k", SCHRAEGE)],
        [],
    ),
    # Zwei überlappende Offsets
    "zwei_offsets_ueberlappen": (
        [_lager("l", LINKS)],
        [_kraft("k", SCHRAEGE)],
        [
            _offset("o1", _quader([0, 0, 0], [8, TIEFE_Y, 10])),
            _offset("o2", _quader([4, 0, 0], [12, TIEFE_Y, 10])),
        ],
    ),
}


@pytest.mark.parametrize("fall", list(FAELLE))
def test_die_kombination_baut_auf(ordner: Path, fall: str) -> None:
    lager, kraefte, geschuetzt = FAELLE[fall]
    aufbau = _baue(ordner, fall, lager, kraefte, geschuetzt)
    aufgabe = aufbau.aufgabe
    kraft = sum(lf.kraft_N for lf in aufgabe.lastfaelle).reshape(-1, 3)

    # Die Gesamtkraft ist die angegebene (hier immer eine Kraft von 100 N je Eintrag in -z)
    erwartet = KRAFT_N * len(kraefte)
    assert kraft.sum(axis=0) == pytest.approx([0.0, 0.0, -erwartet], abs=1e-6), kraft.sum(axis=0)

    # An gesperrten Freiheitsgraden steht keine Kraft
    alle = sum(lf.kraft_N for lf in aufgabe.lastfaelle)
    assert np.all(alle[aufgabe.gesperrte_dofs] == 0.0)

    # Geschützte Bereiche stehen als feste Elemente im Entwurfsraum. Seit 25.11.2026 sind auch die
    # Elemente an jedem Lastknoten fest (`schuetze_lasteinleitung`); die zählen hier nicht mit.
    lastknoten = np.concatenate([lf.angriffsknoten for lf in aufgabe.lastfaelle])
    an_last = np.isin(aufgabe.gitter.elementknoten(), lastknoten).any(axis=1)
    assert bool((aufgabe.zonen.fest & ~an_last).any()) == bool(geschuetzt)
