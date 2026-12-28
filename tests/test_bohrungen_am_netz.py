# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schiefstellung belasteter Bohrungen (`validation/bohrungen.py`).

Die Verschiebungen sind vorgegeben, die Antwort steht also vorher fest.
"""

from __future__ import annotations

import html
import re
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("skfem")

R, AUSSEN, HOEHE = 5.0, 9.0, 20.0
MITTE = np.array([30.0, 12.0, 10.0])


@pytest.fixture(scope="module")
def basis():
    """Eine Hülse um die z-Achse durch `MITTE`: ein aufgerollter Quader."""
    from voxwerk.validation.tetraeder_fe import baue_basis, quadernetz

    n = 48
    k, t = quadernetz((2 * np.pi, 1.0, HOEHE), (n, 2, 8))
    winkel = np.where(np.isclose(k[:, 0], 2 * np.pi), 0.0, k[:, 0])
    r = R + (AUSSEN - R) * k[:, 1]
    p = np.column_stack([r * np.cos(winkel), r * np.sin(winkel), k[:, 2] - HOEHE / 2]) + MITTE
    _, erste, zu = np.unique(np.round(p, 6), axis=0, return_index=True, return_inverse=True)
    return baue_basis(p[erste], zu.ravel()[t], ordnung=2, quadraturgrad=2, leicht=True)


class _System:
    """CAD und Druck fallen zusammen."""

    punkt_hin = staticmethod(lambda p: np.asarray(p, dtype=float))
    richtung_hin = punkt_hin
    punkt_zurueck = punkt_hin
    richtung_zurueck = punkt_hin


def _bohrungen(basis, radius=R):
    from voxwerk.geometry_in.auswahl import Zylinder
    from voxwerk.validation.bohrungen import bohrung_aus

    return bohrung_aus(basis, Zylinder("arm", MITTE, (0, 0, 1), radius, HOEHE), 0.5)


def _feld(basis, drehung=(0, 0, 0), schub=(0, 0, 0), oval=0.0):
    from voxwerk.validation.tetraeder_fe import doflagen

    r = doflagen(basis)[::3] - MITTE
    u = np.cross(np.asarray(drehung, dtype=float), r) + np.asarray(schub, dtype=float)
    radial = r * [1, 1, 0]
    radial /= np.linalg.norm(radial, axis=1)[:, None]
    phi = np.arctan2(r[:, 1], r[:, 0])
    return u + oval * np.cos(2 * phi)[:, None] * radial


def _schief(basis, **feld):
    from voxwerk.validation.bohrungen import schiefstellung_von

    return schiefstellung_von("1", _bohrungen(basis), basis, _feld(basis, **feld), _System())


def test_eine_drehung_quer_zur_achse_ist_die_schiefstellung(basis):
    s = _schief(basis, drehung=(0.006, 0.008, 0.0), schub=(0.0, 0.0, -3.0))
    assert s.winkel_grad == pytest.approx(np.degrees(0.01), rel=1e-6)
    assert s.laenge_mm == pytest.approx(HOEHE)
    assert s.versatz_mm == pytest.approx(0.01 * HOEHE, rel=1e-6)
    assert s.mitte_mm == pytest.approx(MITTE, abs=1e-6)
    assert (s.stelle, s.lastfall) == ("arm", "1")


@pytest.mark.parametrize(
    "feld",
    [{"schub": (1.0, 2.0, 3.0)}, {"drehung": (0.0, 0.0, 0.05)}, {"oval": 0.3}],
    ids=["verschoben", "um die eigene Achse gedreht", "oval gedrückt"],
)
def test_was_die_achse_nicht_neigt_zaehlt_nicht(basis, feld):
    assert _schief(basis, **feld).winkel_grad == pytest.approx(0.0, abs=1e-3)


def test_die_ovale_bohrung_aendert_die_schiefstellung_nicht(basis):
    ohne = _schief(basis, drehung=(0.01, 0, 0))
    mit = _schief(basis, drehung=(0.01, 0, 0), oval=0.3)
    assert mit.winkel_grad == pytest.approx(ohne.winkel_grad, rel=1e-2)


def test_ein_zapfen_ist_keine_bohrung(basis):
    assert _bohrungen(basis) is not None
    assert _bohrungen(basis, radius=AUSSEN) is None


def test_jede_bohrung_zaehlt_einmal_und_ebenen_gar_nicht(basis):
    """Zwei Lastfälle an derselben Bohrung und eine Kraft auf der Stirnfläche."""
    from voxwerk.validation import bohrungen

    def kraft(name, auswahl):
        return SimpleNamespace(name=name, auswahl=auswahl)

    zyl = bohrungen.Zylinder("a", MITTE, (0, 0, 1), R, HOEHE)
    gegen = bohrungen.Zylinder("b", MITTE, (0, 0, -1), R, HOEHE)
    ebene = SimpleNamespace(name="c", abstand=zyl.abstand)
    gefunden = bohrungen.verschiedene_bohrungen(basis, [zyl, gegen, ebene], 0.5)
    assert [b.name for b in gefunden] == ["a"]


@pytest.mark.parametrize(("grad", "deutlich"), [(0.49, False), (0.51, True)])
def test_ab_der_schwelle_ist_es_deutlich(basis, grad, deutlich):
    assert _schief(basis, drehung=(np.radians(grad), 0, 0)).deutlich is deutlich


def test_der_nachweis_misst_die_schiefstellung(tmp_path):
    """Platte, links fest, Kraft auf der rechten Bohrung, außermittig: Sie verdreht die Platte.

    Verglichen wird mit den Kreisen an den beiden Enden der Bohrung: Der Unterschied ihrer
    mittleren Verschiebung quer zur Achse ist der Versatz.
    """
    pytest.importorskip("trimesh")
    pytest.importorskip("pytetwild")
    from dataclasses import replace

    from test_aufbau import (
        LOCH_RADIUS,
        LOCH_RECHTS,
        MATERIAL,
        PLATTE,
        baue_platte,
        konfigurationstext,
    )

    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.geometry_in.aufbau import baue_aufgabe
    from voxwerk.validation.am_netz import nachweis_am_netz

    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_platte().export(str(tmp_path / "platte.stl"))
    mitte = [*LOCH_RECHTS, PLATTE[2] / 2]
    zylinder = {
        "mittelpunkt_mm": mitte,
        "achse": [0, 0, 1],
        "radius_mm": LOCH_RADIUS,
        "laenge_mm": PLATTE[2],
    }
    text = konfigurationstext(
        lager=[
            {
                "name": "wand",
                "auswahl": {"ebene": {"punkt_mm": [0, 0, 0], "normale": [-1, 0, 0]}},
            }
        ],
        kraefte=[
            {
                "name": "arm",
                "lastfall": 1,
                "auswahl": {"zylinder": zylinder},
                "kraft_N": [0, -40, 0],
                "angriffspunkt_mm": [mitte[0], mitte[1], mitte[2] + 30],
            }
        ],
        geschuetzt=[],
    )
    (tmp_path / "l.yaml").write_text(text, encoding="utf-8")
    k = replace(lies_konfiguration(tmp_path / "l.yaml"), voxelgroesse_mm=1.0)
    a = baue_aufgabe(k)
    feld: dict = {}
    e = nachweis_am_netz(
        a.aufgabe, k, a.system, tmp_path / "platte.stl", None, None, None, verformungsfeld=feld
    )
    assert e.gelaufen, e.grund
    (s,) = e.schiefstellungen
    assert s.stelle == "arm" and s.laenge_mm == pytest.approx(PLATTE[2], abs=0.1)
    assert s.mitte_mm == pytest.approx(mitte, abs=0.1)

    ort = np.array([a.system.punkt_zurueck(p) for p in feld["knoten"]])
    u = np.array([a.system.richtung_zurueck(w) for w in feld["verschiebung"][0]])
    an_der_wand = np.abs(np.hypot(*(ort[:, :2] - mitte[:2]).T) - LOCH_RADIUS) < 0.1
    enden = [
        u[an_der_wand & (np.abs(ort[:, 2] - z) < 0.05)][:, :2].mean(axis=0)
        for z in (0.0, PLATTE[2])
    ]
    versatz = np.linalg.norm(enden[1] - enden[0])
    assert versatz > 0.0
    assert s.versatz_mm == pytest.approx(versatz, rel=0.1)


# --- Bericht ------------------------------------------------------------------------------------


def _wert(grad: float):
    from voxwerk.validation.bohrungen import Schiefstellung

    return Schiefstellung("2", "arm (Auswahl 2)", grad, 50.0, (190.0, 175.0, 25.0))


def _texte(grad: float) -> tuple[str, str]:
    from test_kurzbericht import _angaben

    from voxwerk.report.bericht import Bericht, _verformung_in_bericht, als_html
    from voxwerk.report.kurzbericht import baue_kurzbericht
    from voxwerk.validation.am_netz import Netznachweis
    from voxwerk.validation.lagerkraefte import Verformung

    v = Verformung("2", 0.41, (1.0, 2.0, 3.0))
    b = Bericht(titel="Probe")
    _verformung_in_bericht(b, Netznachweis(verformungen=(v,), schiefstellungen=(_wert(grad),)))
    kurz = als_html(baue_kurzbericht(_angaben(verformung=v, schiefstellung=_wert(grad))))
    return html.unescape(als_html(b)), html.unescape(kurz)


def test_der_bericht_nennt_winkel_und_unterschied_der_enden():
    lang, kurz = _texte(1.0)
    assert "Schiefstellung der Bohrung 'arm (Auswahl 2)' im Lastfall 2" in lang
    for text in (lang, kurz):
        assert "1,00°" in text and "0,873 mm" in text and "50,0 mm" in text
        assert "eigenen Lastfall" in text


def test_wenig_schief_steht_ohne_hinweis_da():
    lang, kurz = _texte(0.16)
    assert "0,160°" in lang and "0,160°" in kurz
    assert "eigenen Lastfall" not in lang + kurz


def test_auf_englisch_bleibt_nichts_deutsch():
    from voxwerk.ui import sprache

    sprache.setze_sprache("en")
    try:
        lang, kurz = _texte(1.0)
        meldung = sprache.uebersetze(_wert(1.0).meldung())
    finally:
        sprache.setze_sprache("de")
    assert "Tilt of hole" in lang and "largest tilt" in kurz
    rumpf = re.sub(r"<style>.*?</style>", "", lang, flags=re.S)
    for text in (rumpf, meldung):
        assert not re.search(r"[äöüß]|Lastfall|Bohrung|schief|Enden", text)
