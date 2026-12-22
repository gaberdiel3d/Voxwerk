# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eichsatz: jede Last- und Lagerart gegen CalculiX, im Voxelmodell und am Netz (14.12.2026).

Nutzer, 14.12.2026: "sollten alle moglichen bauteile mit calculix geeicht werden damit alle
moglichen lasten und krafte etc getestet werden". Geeicht wird nicht jedes Bauteil, sondern jede
Art von Last und Lager, in beiden Modellen: Die Form ändert am Rechenweg nichts.

Je Fall und Lastfall, an **demselben** Modell (C3D8 aus den Voxeln, C3D10 aus dem Netz):

- Verschiebung, Nachgiebigkeit, Spannung je Element und Lagerkräfte gegen CalculiX.
- CalculiX rechnet im **CAD-System**, der Werkstoff über `*ORIENTATION`; wir im
  Druckkoordinatensystem. Die Drehung von Modell, Werkstoff, Lasten und Lagern ist so mitgeprüft.
- Schwerkraft, Fliehkraft und am Netz der Flächendruck entstehen in CalculiX **aus der
  Konfiguration** (`*DLOAD` GRAV, CENTRIF, P), nicht aus unseren Knotenkräften. Die übrigen Lasten
  bekommt es als unsere Knotenkräfte; die rechnet `TestResultierende` gegen die Konfiguration nach
  (Summe, Moment, Hebel, belastete Hälfte).
- Bolzen radial nur auf Druck (Weg B): CalculiX mit GAPUNI und eigenem Kontaktverfahren. Prüfstein
  ist die **Kontaktmenge**: Sie muss knotengenau gleich sein. GAPUNI wirkt nur mit NLGEOM; der
  Rest der Geometrieänderung bleibt in Nachgiebigkeit und Verschiebung (Promille, eigene Grenze).
  Eine verkleinerte Last hilft nicht (`calculix.SPALT_STEIFIGKEIT_N_MM`).

Nicht geprüft, mit Grund: Symmetrie (wirkt nur auf den Entwurf, nicht auf das FE-Modell), Federn am
Netz (CalculiX hat keine Flächenfeder dieser Form; die Summe prüft `test_federlager.py`), das
Festigkeitskriterium und die Auswertung (dafür braucht es Versuche).

**Wann es läuft.** Die Vergleiche mit CalculiX nur auf Verlangen, vor jedem Release (Nutzer,
14.12.2026), denn der Kontakt am Netz braucht in CalculiX gut 8 min je Lastfall (gemessen
15.12.2026, 2000 GAPUNI-Elemente). In PowerShell:

    $env:VOXWERK_EICHSATZ = "1"; python -m pytest tests/test_eichsatz_calculix.py -s

Die Resultierenden und die Bolzenpressung am Netz laufen immer mit (ohne CalculiX).
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("skfem")

from test_aufbau import (  # noqa: E402
    LOCH_LINKS,
    LOCH_RADIUS,
    LOCH_RECHTS,
    MATERIAL,
    PLATTE,
    baue_platte,
    konfigurationstext,
)

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.fem.kontakt import Bolzenkontakt  # noqa: E402
from voxwerk.fem.operator import FEOperator, simp_skalierung  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.material import steifigkeit  # noqa: E402
from voxwerk.strength.spannung import elementspannungen  # noqa: E402
from voxwerk.validation.calculix import (  # noqa: E402
    CcxLast,
    CcxModell,
    c3d8_elemente,
    c3d10_aus_basis,
    c3d10_seiten,
    ccx_benutzbar,
    rechne_modell,
)

VOXEL_MM = 1.0
NETZKANTE_MM = 2.0
EBENE_MM = 0.05
"""Wie weit Netzknoten neben einer ebenen Auswahl liegen dürfen (Druckflächen am Netz)."""
GRENZE_LINEAR = 1e-6
"""Lineare Fälle: gleiche Gleichungen, Abweichung nur aus Rundung und Löser (gemessen um 1e-7)."""
GRENZE_KONTAKT = 1e-2
"""Kontaktfälle: CalculiX rechnet GAPUNI nur mit NLGEOM; das kostet Promille. Gemessen (15.12.2026)
Nachgiebigkeit 1,3e-3 im Voxelmodell und 2,8e-3 am Netz, Verschiebung bis 4,8e-3 am Netz; dieselbe
Größe wie beidseitig linear gegen NLGEOM am U-Halter (4,1e-3, docs/arbeitsstand.md)."""
GRENZE_DRUCK_NETZ = 1e-3
"""Druck am Netz gegen `*DLOAD P`: Das Programm setzt die Druckkraft als festen Vektor über die
Fläche, CalculiX senkrecht auf jede Facette. fTetWild legt Oberflächenknoten bis 0,014 mm neben die
Ebene; die Splitterfacetten dort stehen schräg. Gemessen (15.12.2026) Nachgiebigkeit 3e-6,
Verschiebung 8e-6, Spannung je Element bis 2,6e-4."""
KONTAKTKRAFT_ANTEIL = 1e-2
"""Streifkontakt: Ein Bolzenknoten darf in beiden Lösungen verschieden eingestuft sein (anliegend
oder offen), wenn er in beiden praktisch keine Kontaktkraft trägt, höchstens diesen Anteil der
größten. Am Rand der Kontaktzone stehen Knoten bei uns ohne Druck um bis 3e-4 der größten
Verschiebung offen, CalculiX hält sie mit seiner Straffeder auf null (gemessen 2 von 336 Knoten im
Voxelmodell, 8 von 2028 am Netz). Über den Abstand allein lässt sich das nicht trennen."""

_ccx_grund = ccx_benutzbar()
if os.environ.get("VOXWERK_EICHSATZ") != "1":
    _ccx_grund = "Eichsatz gegen CalculiX nur auf Verlangen: VOXWERK_EICHSATZ=1 setzen"
ohne_ccx = pytest.mark.skipif(_ccx_grund is not None, reason=f"{_ccx_grund}")

# --------------------------------------------------------------------------- #
# Auswahlen an der Platte (24 x 14 x 6 mm, zwei Bohrungen, Unterseite z = 0)
# --------------------------------------------------------------------------- #

LINKS = {"ebene": {"punkt_mm": [0, 0, 0], "normale": [1, 0, 0]}}
RECHTS = {"ebene": {"punkt_mm": [PLATTE[0], 0, 0], "normale": [1, 0, 0]}}
OBEN = {"ebene": {"punkt_mm": [0, 0, PLATTE[2]], "normale": [0, 0, 1]}}


def _bohrung(mitte) -> dict:
    return {
        "zylinder": {
            "mittelpunkt_mm": [*mitte, PLATTE[2] / 2],
            "achse": [0, 0, 1],
            "radius_mm": LOCH_RADIUS,
            "laenge_mm": PLATTE[2],
        }
    }


FEST_LINKS = [{"name": "fest_links", "auswahl": LINKS}]


def _bolzen(richtungen) -> list[dict]:
    return [
        {"name": f"bolzen_{n}", "auswahl": _bohrung(m), "richtungen": list(richtungen)}
        for n, m in (("links", LOCH_LINKS), ("rechts", LOCH_RECHTS))
    ]


def _kraft(name, lastfall, auswahl, **werte) -> dict:
    return {"name": name, "lastfall": lastfall, "auswahl": auswahl, **werte}


def _bett(normale, punkt=(0, 0, 0)) -> list[dict]:
    return [{"name": "bett", "ebene": {"punkt_mm": list(punkt), "normale": list(normale)}}]


FAELLE: dict[str, dict] = {
    # Kraft auf einer Fläche, schräg und als Druck auf die Stirn; zwei Lastfälle.
    "kraft": {
        "lager": FEST_LINKS,
        "kraefte": [
            _kraft("schraeg", 1, RECHTS, kraft_N=[30, -80, 20]),
            _kraft("stirn", 2, RECHTS, kraft_N=[-120, 0, 0]),
        ],
    },
    "druck": {
        "lager": FEST_LINKS,
        "kraefte": [_kraft("druck_oben", 1, OBEN, druck_MPa=0.4)],
    },
    "moment": {
        "lager": FEST_LINKS,
        "kraefte": [_kraft("moment", 1, RECHTS, kraft_N=[0, 0, 0], moment_Nmm=[150, 0, 400])],
    },
    "fernkraft_torsion": {
        "lager": FEST_LINKS,
        "kraefte": [
            _kraft("fern", 1, RECHTS, kraft_N=[0, 0, -50], angriffspunkt_mm=[30, 7, 3]),
            _kraft("torsion", 2, _bohrung(LOCH_RECHTS), torsion_Nmm=300),
        ],
    },
    "bolzenpressung": {
        "lager": FEST_LINKS,
        "kraefte": [
            _kraft(
                "bolzen",
                1,
                _bohrung(LOCH_RECHTS),
                kraft_N=[60, -30, 0],
                verteilung="bolzenpressung",
            )
        ],
    },
    "schwer_flieh": {
        "lager": FEST_LINKS,
        "kraefte": [
            _kraft("klein1", 1, RECHTS, kraft_N=[0, 0, -1]),
            _kraft("klein2", 2, RECHTS, kraft_N=[1, 0, 0]),
        ],
        "schwerkraft": {"lastfall": 1, "richtung": [0, -1, -1], "beschleunigung_m_s2": 1000.0},
        "fliehkraft": {
            "lastfall": 2,
            "achse_punkt_mm": [*LOCH_LINKS, 0],
            "achse_richtung": [0, 0, 1],
            "drehzahl_U_min": 6000.0,
        },
    },
    "federn": {
        "lager": [],
        "federn": [{"name": "feder_links", "auswahl": LINKS, "steifigkeit_N_mm": [800, 1500, 300]}],
        "kraefte": [_kraft("schraeg", 1, RECHTS, kraft_N=[30, -80, 20])],
    },
    "bolzen_beidseitig": {
        "lager": _bolzen(("axial", "tangential")),
        "kraefte": [_kraft("stirn", 1, RECHTS, kraft_N=[0, -80, 0])],
    },
    "bolzen_kontakt": {
        "lager": _bolzen(("radial", "axial")),
        "kraefte": [
            _kraft("runter", 1, RECHTS, kraft_N=[0, -80, 0]),
            _kraft("hoch", 2, RECHTS, kraft_N=[0, 80, 0]),
        ],
    },
    # Druckrichtung quer: CAD y wird Druck-z; Werkstoff, Schwerkraft und Druck mitgedreht.
    "gedreht": {
        "druck.druckrichtungen": _bett([0, 1, 0]),
        "druck.richtung_wahl": "bett",
        "lager": FEST_LINKS,
        "kraefte": [
            _kraft("schraeg", 1, RECHTS, kraft_N=[30, -80, 20]),
            _kraft("druck_oben", 2, OBEN, druck_MPa=0.4),
        ],
        "schwerkraft": {"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": 1000.0},
    },
    "gedreht_bolzen": {
        "druck.druckrichtungen": _bett([1, 0, 0]),
        "druck.richtung_wahl": "bett",
        "lager": _bolzen(("radial", "axial")),
        "kraefte": [_kraft("runter", 1, RECHTS, kraft_N=[0, -80, 0])],
    },
    # Die Grundaufgabe aus test_aufbau: Lager in der Bohrung, geschützter Ring (Zone fest).
    "zonen": {},
}

NETZFAELLE = [n for n in FAELLE if n != "federn"]


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("eichsatz")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_platte().export(str(ordner / "platte.stl"))
    return ordner


_aufbauten: dict[str, tuple] = {}


def _aufbau(ordner: Path, name: str):
    """Konfiguration und Aufbau eines Falls (einmal je Lauf)."""
    if name not in _aufbauten:
        ersetzungen = dict(FAELLE[name])
        if name != "zonen":
            ersetzungen.setdefault("geschuetzt", [])
        pfad = ordner / f"{name}.yaml"
        pfad.write_text(konfigurationstext(**ersetzungen), encoding="utf-8")
        k = replace(lies_konfiguration(pfad), voxelgroesse_mm=VOXEL_MM)
        _aufbauten[name] = (k, baue_aufgabe(k))
    return _aufbauten[name]


def _volumenlasten(k, nummer: int, system) -> dict:
    """Schwer- und Fliehkraft eines Lastfalls für CalculiX, aus der Konfiguration (CAD)."""
    werte: dict = {}
    if k.schwerkraft is not None and k.schwerkraft.lastfall == nummer:
        sw = k.schwerkraft
        richtung = np.asarray(sw.richtung, dtype=np.float64)
        werte["beschleunigung_mm_s2"] = (
            sw.beschleunigung_m_s2 * 1e3 * richtung / np.linalg.norm(richtung)
        )
    if k.fliehkraft is not None and k.fliehkraft.lastfall == nummer:
        fl = k.fliehkraft
        werte["drehung"] = (
            fl.drehzahl_U_min * 2.0 * np.pi / 60.0,
            np.asarray(fl.achse_punkt_mm, dtype=np.float64),
            np.asarray(fl.achse_richtung, dtype=np.float64),
        )
    return werte


def _bindungen(system, gesperrt, schraeg) -> tuple[np.ndarray, np.ndarray]:
    """Gesperrte Freiheitsgrade und Bolzensperren als Bindungen im CAD-System."""
    achsen = system.richtung_zurueck(np.eye(3))  # Zeile i: Druckachse i im CAD-System
    gesperrt = np.asarray(gesperrt, dtype=np.int64)
    knoten = [gesperrt // 3]
    richtungen = [achsen[gesperrt % 3]]
    if schraeg is not None:
        for n, q in zip(*schraeg, strict=True):
            w, v = np.linalg.eigh(q)
            zeilen = v[:, w > 0.5].T
            knoten.append(np.full(zeilen.shape[0], n, dtype=np.int64))
            richtungen.append(system.richtung_zurueck(zeilen).reshape(-1, 3))
    return np.concatenate(knoten), np.concatenate(richtungen)


def _sperren_ohne_radial(kontakt: Bolzenkontakt | None, schraeg):
    """Was neben dem Kontakt beidseitig hält: die Sperren ohne die einseitige radiale Richtung."""
    if kontakt is None:
        return schraeg
    return kontakt.sperren(np.zeros(kontakt.knoten.size, dtype=bool))


def _pruefe_kontaktmenge(kontakt, system, u_eigen, r_eigen, ccx) -> None:
    """Gleiche Kontaktmenge bis auf Streifkontakt (`KONTAKTKRAFT_ANTEIL`); alles im CAD-System.

    Kontaktkraft: bei uns die radiale innere Knotenkraft K u, bei CalculiX die Kraft im Spalt (RF am
    festen Gegenknoten, in `rechne_modell` dem Wandknoten zugeschlagen).
    """
    radial = system.richtung_zurueck(kontakt.radial)

    def menge(u):
        offen = np.einsum("mi,mi->m", u[kontakt.knoten], radial)
        return (offen < 1e-6 * np.abs(u).max()) | ~kontakt.einseitig

    anliegend_ccx, anliegend = menge(ccx.verschiebung), menge(u_eigen)
    kraft_eigen = np.abs(np.einsum("mi,mi->m", r_eigen[kontakt.knoten], radial))
    kraft_ccx = np.abs(np.einsum("mi,mi->m", ccx.reaktion[kontakt.knoten], radial))
    anders = anliegend_ccx != anliegend
    anteil = np.maximum(kraft_eigen, kraft_ccx)[anders].max(initial=0.0) / kraft_eigen.max()
    print(
        f"  Kontakt: CalculiX {anliegend_ccx.sum()}, wir {anliegend.sum()} von "
        f"{kontakt.knoten.size} anliegend; {anders.sum()} verschieden, dort höchstens "
        f"{anteil:.1e} der größten Kontaktkraft"
    )
    assert anteil <= KONTAKTKRAFT_ANTEIL, (
        f"Kontaktmenge: {anders.sum()} Knoten verschieden, mit bis {anteil:.1e} der größten "
        "Kontaktkraft"
    )


def _vergleiche(name, modell, u, f_eigen, s_eigen, r_eigen, ccx, gestuetzt) -> dict:
    """Die Abweichungen eines Lastfalls; alles im CAD-System."""
    benutzt = np.zeros(modell.knoten.shape[0], dtype=bool)
    benutzt[modell.elemente.ravel()] = True
    du = np.linalg.norm((ccx.verschiebung - u)[benutzt]) / np.linalg.norm(u[benutzt])
    c_eigen = float(np.sum(f_eigen * u))
    c_ccx = float(np.sum(f_eigen * ccx.verschiebung))
    ds = np.abs(ccx.spannung - s_eigen).max() / np.abs(s_eigen).max()
    dr = (
        np.abs(ccx.reaktion[gestuetzt] - r_eigen[gestuetzt]).max() / np.abs(r_eigen).max()
        if gestuetzt.size
        else 0.0  # nur Federn: keine Lagerkraft, die CalculiX als RF ausgäbe
    )
    werte = {
        "u": float(du),
        "c": c_ccx / c_eigen - 1.0,
        "spannung": float(ds),
        "lagerkraft": float(dr),
    }
    print(f"{name}: " + ", ".join(f"{k} {v:+.2e}" for k, v in werte.items()))
    return werte


# --------------------------------------------------------------------------- #
# Voxelmodell
# --------------------------------------------------------------------------- #


def _voxelrechnung(k, aufbau):
    """Unsere Lösung je Lastfall im Druckkoordinatensystem: (Operator, u, f, Spannung, Reaktion)."""
    a = aufbau.aufgabe
    c = steifigkeit(a.material.steifigkeit)
    op = FEOperator(
        a.gitter,
        c,
        a.gesperrte_dofs,
        federn=a.federn,
        aktiv=~a.zonen.leer,
        schraeg=a.schraeg,
        kontakt=a.bolzenkontakt,
    )
    s = simp_skalierung(np.ones(a.gitter.nel))
    kraefte = [lf.kraft_N for lf in a.lastfaelle]
    loesungen = op.loese_mehrere(s, kraefte, "direkt")
    return op, s, kraefte, loesungen


@ohne_ccx
@pytest.mark.parametrize("name", list(FAELLE))
def test_voxelmodell_gegen_calculix(ordner, name):
    k, aufbau = _aufbau(ordner, name)
    a, system = aufbau.aufgabe, aufbau.system
    op, s, kraefte, loesungen = _voxelrechnung(k, aufbau)
    kontakt = a.bolzenkontakt
    aktiv = op.aktiv

    sperren = _sperren_ohne_radial(kontakt, a.schraeg)
    federn = None
    if a.federn is not None:
        dofs, steif = a.federn
        richtung = system.richtung_zurueck(np.eye(3))[dofs % 3]
        achse = np.argmax(np.abs(richtung), axis=1)
        assert np.allclose(np.abs(richtung[np.arange(dofs.size), achse]), 1.0)
        federn = (dofs // 3, achse, steif)
    modell = CcxModell(
        knoten=system.punkt_zurueck(a.gitter.knotenkoordinaten()),
        elemente=c3d8_elemente(a.gitter, aktiv),
        kennwerte=a.material.steifigkeit,
        dichte_t_mm3=a.material.dichte_t_mm3,
        werkstoffachsen=system.richtung_zurueck(np.eye(3)),
        bindungen=_bindungen(system, a.gesperrte_dofs, sperren),
        federn=federn,
        spalte=None
        if kontakt is None
        else (
            kontakt.knoten[kontakt.einseitig],
            system.richtung_zurueck(kontakt.radial)[kontakt.einseitig],
        ),
    )
    lasten = []
    for nummer, lf in enumerate(a.lastfaelle, start=1):
        an_auswahlen = lf.last_an_auswahlen.reshape(-1, 3)
        lasten.append(
            CcxLast(
                knotenkraft=system.richtung_zurueck(an_auswahlen),
                **_volumenlasten(k, nummer, system),
            )
        )
    ergebnisse = rechne_modell(modell, lasten)

    gestuetzt = np.unique(modell.bindungen[0])
    if kontakt is not None:
        gestuetzt = np.union1d(gestuetzt, kontakt.knoten)
    for nummer, (f, u, ccx) in enumerate(zip(kraefte, loesungen, ergebnisse, strict=True), 1):
        # CalculiX gibt als RF die innere Knotenkraft K u aus, ohne die Last am Knoten abzuziehen
        # (gemessen: Summe über alle Knoten null). An Lagerknoten ohne Last ist das die
        # Lagerkraft; Druck- und Volumenlast treffen aber auch Lagerknoten.
        r = op.reaktionskraefte(s, u).reshape(-1, 3)
        werte = _vergleiche(
            f"Voxel {name} LF{nummer}",
            modell,
            system.richtung_zurueck(u.reshape(-1, 3)),
            system.richtung_zurueck(f.reshape(-1, 3)),
            # Spannungen gibt CalculiX bei *ORIENTATION in den Werkstoffachsen aus, das sind
            # unsere Druckkoordinaten.
            elementspannungen(op, u)[aktiv],
            system.richtung_zurueck(r),
            ccx,
            gestuetzt,
        )
        grenze = GRENZE_KONTAKT if kontakt is not None else GRENZE_LINEAR
        if kontakt is not None:
            _pruefe_kontaktmenge(
                kontakt,
                system,
                system.richtung_zurueck(u.reshape(-1, 3)),
                system.richtung_zurueck(r),
                ccx,
            )
        assert abs(werte["c"]) < grenze and werte["u"] < grenze, werte
        assert werte["spannung"] < grenze and werte["lagerkraft"] < grenze, werte


# --------------------------------------------------------------------------- #
# Netz (Nachweis am Netz: quadratische Tetraeder, C3D10)
# --------------------------------------------------------------------------- #

_netze: dict[str, object] = {}


def _basis(name: str, aufbau):
    """Das Tetraedernetz der Platte im Druckkoordinatensystem, wie im Nachweis (fTetWild, P2)."""
    from voxwerk.validation.ftetwild import ftetwild_benutzbar, vernetze_tetraeder_ftetwild
    from voxwerk.validation.tetraeder_fe import baue_basis, exakter_quadraturgrad

    grund = ftetwild_benutzbar()
    if grund is not None:
        pytest.skip(grund)
    if name not in _netze:
        haut = aufbau.system.netz_hin(aufbau.geometrie.netz)
        knoten, tets = vernetze_tetraeder_ftetwild(
            np.asarray(haut.vertices), np.asarray(haut.faces), NETZKANTE_MM
        )
        _netze[name] = baue_basis(knoten, tets, ordnung=2, quadraturgrad=exakter_quadraturgrad(2))
    return _netze[name]


def _druckflaechen(name: str, system, basis) -> dict[int, tuple]:
    """Je Lastfall die Randfacetten der Druckflächen, **unabhängig vom Programm** bestimmt.

    Eine Facette gehört dazu, wenn ihre drei Ecken (im CAD-System) höchstens `EBENE_MM` neben der
    Ebene der Auswahl liegen und sie nach außen in Richtung der Normale zeigt. fTetWild legt
    Oberflächenknoten bis etwa 0,014 mm neben die Fläche (gemessen an der Platte); eine strenge
    Auswahl übersah 15 von 424 Facetten. Das Programm wählt mit Abstand, Toleranz und Normale
    (`randfacetten_nahe`).
    """
    rand = basis.mesh.boundary_facets()
    ecken = system.punkt_zurueck(basis.mesh.p.T)[basis.mesh.facets[:, rand].T]  # (k, 3, 3)
    flaechen: dict[int, tuple] = {}
    for eintrag in FAELLE[name].get("kraefte", []):
        if "druck_MPa" not in eintrag:
            continue
        ebene = eintrag["auswahl"]["ebene"]
        n = np.asarray(ebene["normale"], dtype=np.float64)
        abstand = (ecken - np.asarray(ebene["punkt_mm"], dtype=np.float64)) @ (
            n / np.linalg.norm(n)
        )
        kante1 = ecken[:, 1] - ecken[:, 0]
        kante2 = ecken[:, 2] - ecken[:, 0]
        normale = np.cross(kante1, kante2)
        normale /= np.linalg.norm(normale, axis=1, keepdims=True)
        # Außen ist, wo kein Element liegt: gegen den Schwerpunkt des Elements an der Facette.
        innen = system.punkt_zurueck(
            basis.mesh.p.T[basis.mesh.t[:, basis.mesh.f2t[0, rand]].T].mean(axis=1)
        )
        normale *= np.sign(np.einsum("ki,ki->k", normale, ecken[:, 0] - innen))[:, None]
        auf_ebene = np.all(np.abs(abstand) < EBENE_MM, axis=1)
        facetten = rand[auf_ebene & (normale @ (n / np.linalg.norm(n)) > 0.9)]
        element, seite = c3d10_seiten(basis, facetten)
        flaechen[eintrag["lastfall"]] = (
            element,
            seite,
            np.full(facetten.size, float(eintrag["druck_MPa"])),
        )
    return flaechen


@ohne_ccx
@pytest.mark.parametrize("name", NETZFAELLE)
def test_netz_gegen_calculix(ordner, name):
    from voxwerk.validation.am_netz import (
        RAND_TOLERANZ_MM,
        bolzen_am_netz,
        randbedingungen_am_netz,
    )
    from voxwerk.validation.tetraeder_fe import (
        loese_tetraeder_kontakt,
        loese_tetraeder_mehrere,
        steifigkeitsmatrix,
        tetspannungen,
    )

    k, aufbau = _aufbau(ordner, name)
    a, system = aufbau.aufgabe, aufbau.system
    basis = _basis(name, aufbau)
    c = steifigkeit(a.material.steifigkeit)

    def lasten_von(konfiguration) -> dict[int, np.ndarray]:
        if not konfiguration.kraefte:
            return {}
        return randbedingungen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)[1]

    gesperrt, lasten = randbedingungen_am_netz(k, system, basis, RAND_TOLERANZ_MM)
    nummern = sorted(lasten)
    kraefte = [np.asarray(lasten[n], dtype=np.float64) for n in nummern]
    bolzen = bolzen_am_netz(k, system, basis, RAND_TOLERANZ_MM, gesperrt)
    kontakt = Bolzenkontakt(*bolzen) if bolzen is not None and np.any(bolzen[2]) else None
    if kontakt is None:
        eigene = loese_tetraeder_mehrere(
            basis, c, gesperrt, kraefte, schraeg=None if bolzen is None else bolzen[:2]
        )
    else:
        eigene = [e for e, _, _ in loese_tetraeder_kontakt(basis, c, gesperrt, kraefte, kontakt)]

    # Was CalculiX selbst aufbringt, ziehen wir von unserem Lastvektor ab: Volumenlasten und Druck.
    ohne_volumen = lasten_von(replace(k, schwerkraft=None, fliehkraft=None))
    nur_druck = lasten_von(
        replace(
            k,
            kraefte=tuple(x for x in k.kraefte if x.druck_MPa is not None),
            schwerkraft=None,
            fliehkraft=None,
        )
    )
    druckflaechen = _druckflaechen(name, system, basis)

    punkte, elemente, x_dofs = c3d10_aus_basis(basis)
    assert np.array_equal(x_dofs, 3 * np.arange(punkte.shape[0]))
    sperren = (
        _sperren_ohne_radial(kontakt, None)
        if kontakt is not None
        else (None if bolzen is None else bolzen[:2])
    )
    modell = CcxModell(
        knoten=system.punkt_zurueck(punkte),
        elemente=elemente,
        kennwerte=a.material.steifigkeit,
        dichte_t_mm3=a.material.dichte_t_mm3,
        werkstoffachsen=system.richtung_zurueck(np.eye(3)),
        bindungen=_bindungen(system, gesperrt, sperren),
        spalte=None
        if kontakt is None
        else (
            kontakt.knoten[kontakt.einseitig],
            system.richtung_zurueck(kontakt.radial)[kontakt.einseitig],
        ),
    )
    ccx_lasten = []
    for nummer, f in zip(nummern, kraefte, strict=True):
        eigen_rest = np.zeros_like(f) + ohne_volumen.get(nummer, 0.0) - nur_druck.get(nummer, 0.0)
        ccx_lasten.append(
            CcxLast(
                knotenkraft=system.richtung_zurueck(eigen_rest.reshape(-1, 3)),
                druck=druckflaechen.get(nummer),
                **_volumenlasten(k, nummer, system),
            )
        )
    ergebnisse = rechne_modell(modell, ccx_lasten, zeitgrenze_s=3600.0)

    steif = steifigkeitsmatrix(basis, c)
    gestuetzt = np.unique(modell.bindungen[0])
    if kontakt is not None:
        gestuetzt = np.union1d(gestuetzt, kontakt.knoten)
    for nummer, f, eigen, ccx in zip(nummern, kraefte, eigene, ergebnisse, strict=True):
        u = eigen.verschiebung
        werte = _vergleiche(
            f"Netz {name} LF{nummer}",
            modell,
            system.richtung_zurueck(u.reshape(-1, 3)),
            system.richtung_zurueck(f.reshape(-1, 3)),
            tetspannungen(basis, u, c),
            system.richtung_zurueck((steif @ u).reshape(-1, 3)),  # wie RF: K u
            ccx,
            gestuetzt,
        )
        grenze = GRENZE_KONTAKT if kontakt is not None else GRENZE_LINEAR
        if nummer in druckflaechen:
            grenze = max(grenze, GRENZE_DRUCK_NETZ)
        if kontakt is not None:
            _pruefe_kontaktmenge(
                kontakt,
                system,
                system.richtung_zurueck(u.reshape(-1, 3)),
                system.richtung_zurueck((steif @ u).reshape(-1, 3)),
                ccx,
            )
        assert abs(werte["c"]) < grenze and werte["u"] < grenze, werte
        assert werte["spannung"] < grenze and werte["lagerkraft"] < grenze, werte
        if kontakt is None:
            _pruefe_lagerstellen(k, system, basis, c, gesperrt, bolzen, f, ccx, grenze)


def _pruefe_lagerstellen(k, system, basis, c, gesperrt, bolzen, f, ccx, grenze) -> None:
    """Verformung und Kraft je Lagerstelle, wie der Bericht sie nennt, gegen CalculiX."""
    from voxwerk.validation.am_netz import RAND_TOLERANZ_MM
    from voxwerk.validation.lagerkraefte import (
        lagerkraefte_von,
        lagerstellen_am_netz,
        reaktionspunkte,
        verformung_von,
    )
    from voxwerk.validation.tetraeder_fe import doflagen, loese_tetraeder_mehrere

    stellen, _ = lagerstellen_am_netz(k, system, basis, RAND_TOLERANZ_MM)
    punkte = doflagen(basis)[::3]
    (eigen,) = loese_tetraeder_mehrere(
        basis,
        c,
        gesperrt,
        [f],
        schraeg=None if bolzen is None else bolzen[:2],
        reaktionspunkte=reaktionspunkte(stellen),
    )
    kraefte = lagerkraefte_von("1", stellen, punkte, f, eigen, system)
    assert kraefte is not None
    last = system.richtung_zurueck(f.reshape(-1, 3))
    # Bei reinem Moment ist die Lagerkraft null; dann misst das Moment, geteilt durch die Länge.
    laenge = float(np.ptp(punkte, axis=0).max())
    massstab = max(max(kraft.betrag_N, kraft.betrag_Nmm / laenge) for kraft in kraefte)
    for stelle, kraft in zip(stellen, kraefte, strict=True):
        soll = -(ccx.reaktion - last)[stelle.punkte].sum(axis=0)
        assert np.linalg.norm(np.asarray(kraft.kraft_N) - soll) < 10 * grenze * massstab
    groesste = np.linalg.norm(ccx.verschiebung, axis=1).max()
    v = verformung_von("1", punkte, eigen.verschiebung, system)
    assert v.groesste_mm == pytest.approx(groesste, rel=10 * grenze)


# --------------------------------------------------------------------------- #
# Resultierende gegen die Konfiguration (ohne CalculiX)
# --------------------------------------------------------------------------- #


def _knotenlast(ordner, name: str, nummer: int, volumen: bool = False):
    """Belastete Knoten und ihre Kräfte im CAD-System: an Auswahlen oder nur die Volumenlast."""
    _, aufbau = _aufbau(ordner, name)
    a, system = aufbau.aufgabe, aufbau.system
    lf = a.lastfaelle[nummer - 1]
    roh = lf.kraft_N - lf.last_an_auswahlen if volumen else lf.last_an_auswahlen
    f = system.richtung_zurueck(roh.reshape(-1, 3))
    x = system.punkt_zurueck(a.gitter.knotenkoordinaten())
    belegt = np.any(f != 0.0, axis=1)
    return x[belegt], f[belegt]


def _vieleck_flaeche(radius: float, ecken: int = 64) -> float:
    """Fläche der Bohrung, wie `baue_platte` sie facettiert (64 Ecken)."""
    return 0.5 * ecken * radius**2 * np.sin(2.0 * np.pi / ecken)


class TestResultierende:
    """Die Knotenkräfte des Voxelmodells gegen die Konfiguration, im CAD-System."""

    def test_kraft(self, ordner):
        for nummer, soll in ((1, [30, -80, 20]), (2, [-120, 0, 0])):
            _, f = _knotenlast(ordner, "kraft", nummer)
            assert np.allclose(f.sum(axis=0), soll, rtol=0, atol=1e-9)

    def test_druck_ergibt_druck_mal_flaeche(self, ordner):
        _, f = _knotenlast(ordner, "druck", 1)
        flaeche = PLATTE[0] * PLATTE[1] - 2.0 * _vieleck_flaeche(LOCH_RADIUS)
        # 2e-9 relativ: Die Fläche der STL steht in einfacher Genauigkeit.
        assert np.allclose(f.sum(axis=0), [0, 0, -0.4 * flaeche], rtol=1e-8, atol=1e-9)

    def test_moment(self, ordner):
        x, f = _knotenlast(ordner, "moment", 1)
        assert np.allclose(f.sum(axis=0), 0.0, atol=1e-9)
        moment = np.cross(x - x.mean(axis=0), f).sum(axis=0)
        assert np.allclose(moment, [150, 0, 400], rtol=0, atol=1e-6)

    def test_fernkraft_hat_um_den_angriffspunkt_kein_moment(self, ordner):
        x, f = _knotenlast(ordner, "fernkraft_torsion", 1)
        assert np.allclose(f.sum(axis=0), [0, 0, -50], atol=1e-9)
        um_punkt = np.cross(x - np.array([30.0, 7.0, 3.0]), f).sum(axis=0)
        assert np.allclose(um_punkt, 0.0, atol=1e-6)

    def test_torsion_dreht_um_die_bohrungsachse(self, ordner):
        x, f = _knotenlast(ordner, "fernkraft_torsion", 2)
        assert np.allclose(f.sum(axis=0), 0.0, atol=1e-9)
        um_achse = np.cross(x - np.array([*LOCH_RECHTS, 0.0]), f).sum(axis=0)
        assert np.allclose(um_achse, [0, 0, 300], atol=1e-6)

    def test_bolzenpressung_drueckt_nur_auf_die_belastete_haelfte(self, ordner):
        x, f = _knotenlast(ordner, "bolzenpressung", 1)
        kraft = np.array([60.0, -30.0, 0.0])
        assert np.allclose(f.sum(axis=0), kraft, atol=1e-9)
        seite = (x[:, :2] - np.asarray(LOCH_RECHTS)) @ kraft[:2]
        assert np.all(seite >= -1e-9)
        # Die Kraft wirkt durch die Mitte der Bohrung: kein Moment um sie.
        mitte = np.array([*LOCH_RECHTS, PLATTE[2] / 2])
        assert np.allclose(np.cross(x - mitte, f).sum(axis=0), 0.0, atol=1e-6)

    def test_schwerkraft_ist_masse_mal_beschleunigung(self, ordner):
        """Gewicht des Materials, abzüglich dessen, was an gesperrten Knoten direkt ins Lager geht.

        Das Programm lässt die Last an gesperrten Freiheitsgraden weg (`aufbau._volumenlast_dazu`):
        Dort trägt sie das Lager, im Gleichungssystem wirkt sie nicht. Beim Hexaeder bekommt jeder
        Knoten ein Achtel des Elementgewichts.
        """
        _, aufbau = _aufbau(ordner, "schwer_flieh")
        a, system = aufbau.aufgabe, aufbau.system
        _, f = _knotenlast(ordner, "schwer_flieh", 1, volumen=True)
        richtung = np.array([0.0, -1.0, -1.0]) / np.sqrt(2.0)
        je_element = a.material.dichte_t_mm3 * VOXEL_MM**3 * 1000.0e3 * richtung  # CAD
        material = ~a.zonen.leer
        gesamt = np.count_nonzero(material) * je_element
        an_knoten = np.bincount(
            a.gitter.elementknoten()[material].ravel(), minlength=a.gitter.ndof // 3
        )
        gesperrt = a.gesperrte_dofs
        druck = system.richtung_hin(je_element)  # in Druckachsen, je Element
        im_lager = np.zeros(3)
        np.add.at(im_lager, gesperrt % 3, an_knoten[gesperrt // 3] * druck[gesperrt % 3] / 8.0)
        soll = gesamt - system.richtung_zurueck(im_lager)
        assert np.allclose(f.sum(axis=0), soll, rtol=1e-9, atol=1e-12)

    # Die Fliehkraft prüft CalculiX selbst (CENTRIF); ihr Anteil an gesperrten Knoten folgt aus der
    # konsistenten Massenmatrix und ließe sich hier nur mit derselben Formel nachrechnen.

    def test_federn_tragen_die_gesamtsteifigkeit(self, ordner):
        _, aufbau = _aufbau(ordner, "federn")
        a, system = aufbau.aufgabe, aufbau.system
        dofs, k = a.federn
        je_achse = np.bincount(dofs % 3, weights=k, minlength=3)
        assert np.allclose(
            np.abs(system.richtung_zurueck(np.diag(je_achse))).sum(axis=0), [800, 1500, 300]
        )


def test_bolzenpressung_am_netz_ohne_restmoment(ordner):
    """Am unregelmäßigen Netz brach die Bolzenpressung mit "Das Moment der Flächenlast stimmt
    nicht" ab (Eichsatz, 15.12.2026: 5,7e-3 relativ); der Nachweis am Netz fiel damit aus."""
    from voxwerk.validation.am_netz import RAND_TOLERANZ_MM, randbedingungen_am_netz

    k, aufbau = _aufbau(ordner, "bolzenpressung")
    basis = _basis("bolzenpressung", aufbau)
    _, lasten = randbedingungen_am_netz(k, aufbau.system, basis, RAND_TOLERANZ_MM)
    f = aufbau.system.richtung_zurueck(lasten[1].reshape(-1, 3))
    assert np.allclose(f.sum(axis=0), [60, -30, 0], atol=1e-9)
