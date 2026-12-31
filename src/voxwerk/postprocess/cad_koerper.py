# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Exakte CAD-Körper für Offset-Bereiche und geschützte Bereiche.

Jeder geschützte Bereich (Hohlzylinder, Hohlkegel oder Quader; auch der Quader, der aus
einem Offset an einer angeklickten Fläche entsteht) ist im Ergebnis wieder
**exakte CAD-Geometrie**: Er wird aus dem Original-STEP ausgeschnitten, nicht
aus den Voxeln rekonstruiert. Gemessen am Beispielteil (2 mm Voxel,
`spikes/b2_offsetkoerper.py`): Die Voxelzonen füllten nur 88,5 bis 92,6 % der
Zone, der exakte Körper 99,99 %.

Zwei Wege, ein gemeinsamer Anfang:

* **STL** (`zonen_fuer_netz`): Die exakten Körper werden fein facettiert und
  als Netz mit dem optimierten Netz vereinigt (Mesh-Boolean in
  `postprocess/boolean.py`).
* **STEP** (`exportiere_step`): Das optimierte Netz wird als facettierter
  B-Rep-Körper aufgebaut, mit den exakten Körpern vereinigt (Fuse) und mit dem
  exakten Original-Körper geschnitten (Common). Zonenwände, Bohrungen und
  ebene Außenflächen bleiben so Zylinder und Ebenen. Gemessen
  (`spikes/b4_step_ausgabe.py`): gültiger Körper, Volumen auf 0,002 % wie
  der Netzweg; 55 MB Datei bei 23.700 Dreiecken.

**Die Einrückung** (`EINRUECKUNG_MM`, Programmkonstante): Vor dem Vereinigen
wird eine um diese Strecke verkleinerte Zone vom Netz abgezogen. Ohne sie
liegen die Facetten der Zone bis auf den Sehnenfehler (0,01 mm) auf der exakten
Fläche, und der Boolean-Algorithmus verliert dort Material (gemessen: Volumen
6.127 statt 109.672 mm³). Mit der Überlappung ist der Schnitt sauber.

OpenCASCADE (OCP) wird erst in den Funktionen importiert, die es brauchen;
`Zonenform` und die Einrückung brauchen es nicht.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from voxwerk.geometry_in.vertiefung import Vertiefung

EINRUECKUNG_MM: float = 0.05
"""Verkleinerung der abgezogenen Zone je Seite (Überlappung beim Vereinigen)."""

SEHNENFEHLER_MM: float = 0.01
"""Linearer Sehnenfehler beim Facettieren der exakten Körper (gemessen: 0,11 % Volumen)."""

LEER_ANTEIL: float = 1e-3
"""Bis zu diesem Volumenanteil im CAD gilt die Schale hinter einer Innenwand als leer."""

NAHT_TOLERANZ_MM: float = 1e-4
"""Toleranz beim Vernähen des facettierten Körpers."""

OCP_FEHLT = (
    "Für exakte CAD-Körper wird OpenCASCADE gebraucht (Paket cadquery-ocp-novtk, "
    'Gruppe export): pip install -e ".[export]".'
)


@dataclass(frozen=True)
class Zonenform:
    """Die Form eines geschützten Bereichs im CAD-Koordinatensystem.

    Hohlzylinder: `mitte`, `achse`, `innen_mm`, `aussen_mm`, `laenge_mm`.
    Hohlkegel (Schale um eine Senkung): wie der Hohlzylinder, dabei gelten `innen_mm` und
    `aussen_mm` am Anfang (`mitte - achse * laenge / 2`), `innen_ende_mm` und `aussen_ende_mm` am
    Ende.
    Quader: `mitte`, `achsen` (drei Einheitsvektoren als Zeilen), `kanten_mm`
    (volle Kantenlängen).
    """

    name: str
    art: str
    mitte: np.ndarray
    achse: np.ndarray | None = None
    innen_mm: float = 0.0
    aussen_mm: float = 0.0
    laenge_mm: float = 0.0
    innen_ende_mm: float = 0.0
    aussen_ende_mm: float = 0.0
    achsen: np.ndarray | None = None
    kanten_mm: np.ndarray | None = None
    vertiefung: Vertiefung | None = None
    """Der gemeinsame Bereich um mehrere Flächen (Art `vertiefung`); er umschließt den Hohlraum."""

    def volumen_mm3(self) -> float:
        """Das Volumen des ganzen Körpers (ohne Schnitt mit dem Bauteil)."""
        if self.art == "hohlzylinder":
            return float(np.pi * (self.aussen_mm**2 - self.innen_mm**2) * self.laenge_mm)
        if self.art == "hohlkegel":

            def stumpf(r1: float, r2: float) -> float:
                return np.pi * self.laenge_mm / 3.0 * (r1 * r1 + r1 * r2 + r2 * r2)

            return float(
                stumpf(self.aussen_mm, self.aussen_ende_mm)
                - stumpf(self.innen_mm, self.innen_ende_mm)
            )
        assert self.kanten_mm is not None
        return float(np.prod(self.kanten_mm))


def zonenform(name: str, art: str, werte: dict) -> Zonenform:
    """Baut die Zonenform aus den Werten einer Auswahlangabe der Konfiguration.

    Raises:
        ValueError: bei einer Art, die keinen Körper ergibt (Zylinder, Ebene,
            Markerdatei sind Flächen, keine Bereiche).
    """
    if art == "hohlzylinder":
        achse = np.asarray(werte["achse"], dtype=np.float64)
        return Zonenform(
            name=name,
            art=art,
            mitte=np.asarray(werte["mittelpunkt_mm"], dtype=np.float64),
            achse=achse / np.linalg.norm(achse),
            innen_mm=float(werte["innen_radius_mm"]),
            aussen_mm=float(werte["aussen_radius_mm"]),
            laenge_mm=float(werte["laenge_mm"]),
        )
    if art == "hohlkegel":
        achse = np.asarray(werte["achse"], dtype=np.float64)
        return Zonenform(
            name=name,
            art=art,
            mitte=np.asarray(werte["mittelpunkt_mm"], dtype=np.float64),
            achse=achse / np.linalg.norm(achse),
            innen_mm=float(werte["innen_radius_anfang_mm"]),
            aussen_mm=float(werte["aussen_radius_anfang_mm"]),
            innen_ende_mm=float(werte["innen_radius_ende_mm"]),
            aussen_ende_mm=float(werte["aussen_radius_ende_mm"]),
            laenge_mm=float(werte["laenge_mm"]),
        )
    if art == "quader":
        if "unten_mm" in werte:
            unten = np.asarray(werte["unten_mm"], dtype=np.float64)
            oben = np.asarray(werte["oben_mm"], dtype=np.float64)
            return Zonenform(
                name=name,
                art=art,
                mitte=0.5 * (unten + oben),
                achsen=np.eye(3),
                kanten_mm=oben - unten,
            )
        return Zonenform(
            name=name,
            art=art,
            mitte=np.asarray(werte["mittelpunkt_mm"], dtype=np.float64),
            achsen=np.asarray(werte["achsen"], dtype=np.float64),
            kanten_mm=np.asarray(werte["kanten_mm"], dtype=np.float64),
        )
    if art == "vertiefung":
        v = Vertiefung(**{**werte, "name": name})
        return Zonenform(name=name, art=art, mitte=v.eckpunkte_mm.mean(axis=0), vertiefung=v)
    raise ValueError(
        f"Der Bereich '{name}' hat die Auswahlart '{art}'. Ein exakter CAD-Körper entsteht "
        "nur aus einem Hohlzylinder, einem Hohlkegel, einer Vertiefung oder einem Quader."
    )


def eingerueckt(form: Zonenform, strecke_mm: float = EINRUECKUNG_MM) -> Zonenform:
    """Dieselbe Zone, an jeder Wand um `strecke_mm` nach innen verkleinert.

    Raises:
        ValueError: wenn die Zone dafür zu dünn ist (Wand oder Kante höchstens
            das Doppelte der Einrückung).
    """
    if form.art == "hohlzylinder":
        wand = form.aussen_mm - form.innen_mm
        if wand <= 2.0 * strecke_mm or form.laenge_mm <= 2.0 * strecke_mm:
            raise ValueError(
                f"Der Bereich '{form.name}' ist zu dünn für die Einrückung von "
                f"{strecke_mm:g} mm (Wand {wand:g} mm, Länge {form.laenge_mm:g} mm)."
            )
        return Zonenform(
            name=form.name,
            art=form.art,
            mitte=form.mitte,
            achse=form.achse,
            innen_mm=form.innen_mm + strecke_mm,
            aussen_mm=form.aussen_mm - strecke_mm,
            laenge_mm=form.laenge_mm - 2.0 * strecke_mm,
        )
    if form.art == "hohlkegel":
        # Radial um die Strecke nach innen, an beiden Enden um sie kürzer; die Radien gelten an
        # den neuen Enden. Senkrecht zur Kegelfläche ist das weniger als die Strecke
        # (mal cos alpha) -- es geht nur um eine Überlappung beim Vereinigen.
        wand = min(form.aussen_mm - form.innen_mm, form.aussen_ende_mm - form.innen_ende_mm)
        if wand <= 2.0 * strecke_mm or form.laenge_mm <= 2.0 * strecke_mm:
            raise ValueError(
                f"Der Bereich '{form.name}' ist zu dünn für die Einrückung von "
                f"{strecke_mm:g} mm (Wand {wand:g} mm, Länge {form.laenge_mm:g} mm)."
            )
        k_innen = (form.innen_ende_mm - form.innen_mm) / form.laenge_mm
        k_aussen = (form.aussen_ende_mm - form.aussen_mm) / form.laenge_mm
        return Zonenform(
            name=form.name,
            art=form.art,
            mitte=form.mitte,
            achse=form.achse,
            innen_mm=form.innen_mm + k_innen * strecke_mm + strecke_mm,
            innen_ende_mm=form.innen_ende_mm - k_innen * strecke_mm + strecke_mm,
            aussen_mm=form.aussen_mm + k_aussen * strecke_mm - strecke_mm,
            aussen_ende_mm=form.aussen_ende_mm - k_aussen * strecke_mm - strecke_mm,
            laenge_mm=form.laenge_mm - 2.0 * strecke_mm,
        )
    if form.vertiefung is not None:
        if form.vertiefung.offset_mm <= 2.0 * strecke_mm:
            raise ValueError(
                f"Der Bereich '{form.name}' ist zu dünn für die Einrückung von {strecke_mm:g} mm "
                f"(Offset {form.vertiefung.offset_mm:g} mm)."
            )
        return replace(form, vertiefung=form.vertiefung.eingerueckt(strecke_mm))
    assert form.kanten_mm is not None
    if np.any(form.kanten_mm <= 2.0 * strecke_mm):
        raise ValueError(
            f"Der Bereich '{form.name}' ist zu dünn für die Einrückung von {strecke_mm:g} mm "
            f"(Kanten {np.round(form.kanten_mm, 3).tolist()} mm)."
        )
    return Zonenform(
        name=form.name,
        art=form.art,
        mitte=form.mitte,
        achsen=form.achsen,
        kanten_mm=form.kanten_mm - 2.0 * strecke_mm,
    )


# --------------------------------------------------------------------------- #
# OpenCASCADE
# --------------------------------------------------------------------------- #


def _ocp():
    try:
        import OCP  # noqa: F401, PLC0415
    except ImportError as fehler:
        raise RuntimeError(OCP_FEHLT) from fehler


def lies_step_koerper(pfad: Path):
    """Der Körper einer STEP-Datei (mm), als OCP-Form."""
    _ocp()
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    leser = STEPControl_Reader()
    if leser.ReadFile(str(pfad)) != IFSelect_RetDone:
        raise ValueError(f"OpenCASCADE kann '{Path(pfad).name}' nicht lesen.")
    leser.TransferRoots()
    return leser.OneShape()


def zonenkoerper(form: Zonenform):
    """Die Zone als exakter OCP-Körper (CAD-Koordinaten)."""
    _ocp()
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import (
        BRepPrimAPI_MakeBox,
        BRepPrimAPI_MakeCone,
        BRepPrimAPI_MakeCylinder,
    )
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    if form.art == "hohlzylinder":
        assert form.achse is not None
        start = form.mitte - form.achse * form.laenge_mm / 2.0
        system = gp_Ax2(gp_Pnt(*start), gp_Dir(*form.achse))
        aussen = BRepPrimAPI_MakeCylinder(system, form.aussen_mm, form.laenge_mm).Shape()
        if form.innen_mm <= 0.0:
            return aussen
        innen = BRepPrimAPI_MakeCylinder(system, form.innen_mm, form.laenge_mm).Shape()
        return BRepAlgoAPI_Cut(aussen, innen).Shape()

    if form.art == "hohlkegel":
        assert form.achse is not None
        start = form.mitte - form.achse * form.laenge_mm / 2.0
        system = gp_Ax2(gp_Pnt(*start), gp_Dir(*form.achse))

        def stumpf(r1: float, r2: float):
            if r1 == r2:  # OCP baut keinen Kegel mit gleichen Radien
                return BRepPrimAPI_MakeCylinder(system, r1, form.laenge_mm).Shape()
            return BRepPrimAPI_MakeCone(system, r1, r2, form.laenge_mm).Shape()

        aussen = stumpf(form.aussen_mm, form.aussen_ende_mm)
        return BRepAlgoAPI_Cut(aussen, stumpf(form.innen_mm, form.innen_ende_mm)).Shape()

    if form.vertiefung is not None:
        return _vertiefungskoerper(form.vertiefung)

    assert form.achsen is not None and form.kanten_mm is not None
    achsen = np.array(form.achsen, dtype=np.float64)
    if np.linalg.det(achsen) < 0.0:
        achsen[1] = -achsen[1]  # gp_Ax2 ist rechtshändig; der Quader ist symmetrisch
    ecke = form.mitte - 0.5 * (achsen.T @ form.kanten_mm)
    system = gp_Ax2(gp_Pnt(*ecke), gp_Dir(*achsen[2]), gp_Dir(*achsen[0]))
    return BRepPrimAPI_MakeBox(system, *[float(k) for k in form.kanten_mm]).Shape()


def _vertiefungskoerper(v: Vertiefung):
    """Die Vereinigung der Abschnitte: runde als echte Zylinder und Kegel, eckige mit ebenen
    Flächen."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    ganz = None
    for rund, (ecken, dreiecke) in zip(v.kreiskegel(), v.huellen(), strict=True):
        if rund is None:
            teil = _vielflaechner(ecken, dreiecke)
        else:
            start, r1, r2, laenge = rund
            system = gp_Ax2(gp_Pnt(*start), gp_Dir(*v.achse))
            teil = (
                BRepPrimAPI_MakeCylinder(system, r1, laenge)
                if abs(r1 - r2) < 1e-6
                else BRepPrimAPI_MakeCone(system, r1, r2, laenge)
            ).Shape()
        ganz = teil if ganz is None else BRepAlgoAPI_Fuse(ganz, teil).Shape()
    return ganz


def _vielflaechner(ecken: np.ndarray, dreiecke: np.ndarray):
    """Ein konvexer Körper mit ebenen Flächen; Dreiecke in einer Ebene werden eine Fläche."""
    from OCP.BRepBuilderAPI import (
        BRepBuilderAPI_MakeFace,
        BRepBuilderAPI_MakePolygon,
        BRepBuilderAPI_MakeSolid,
        BRepBuilderAPI_Sewing,
    )
    from OCP.gp import gp_Pnt
    from OCP.TopoDS import TopoDS

    a, b, c = (ecken[dreiecke[:, i]] for i in range(3))
    normale = np.cross(b - a, c - a)
    normale = normale / np.linalg.norm(normale, axis=1)[:, None]
    ebene = np.column_stack([normale, np.einsum("ij,ij->i", normale, a)])
    naht = BRepBuilderAPI_Sewing(NAHT_TOLERANZ_MM)
    offen = np.ones(len(dreiecke), dtype=bool)
    while offen.any():
        k = int(np.argmax(offen))
        gleich = offen & np.all(np.abs(ebene - ebene[k]) < 1e-6, axis=1)
        offen &= ~gleich
        nummern = np.unique(dreiecke[gleich])
        p = ecken[nummern]
        u = p[1] - p[0]
        u = u / np.linalg.norm(u)
        w = np.cross(normale[k], u)
        relativ = p - p.mean(axis=0)
        zug = BRepBuilderAPI_MakePolygon()
        for i in np.argsort(np.arctan2(relativ @ w, relativ @ u)):
            zug.Add(gp_Pnt(*[float(x) for x in p[i]]))
        zug.Close()
        naht.Add(BRepBuilderAPI_MakeFace(zug.Wire(), False).Face())
    naht.Perform()
    koerper = BRepBuilderAPI_MakeSolid(TopoDS.Shell(naht.SewedShape())).Solid()
    if volumen(koerper) < 0.0:
        koerper.Reverse()
    return koerper


def volumen(form_ocp) -> float:
    """Das Volumen einer OCP-Form in mm³."""
    _ocp()
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(form_ocp, g)
    return float(g.Mass())


def exakte_zone(cad, form: Zonenform):
    """Der Teil der Zone, der im CAD-Körper liegt, als exakter Körper.

    Returns:
        Die OCP-Form, oder ``None``, wenn die Zone den Körper nicht trifft.
    """
    _ocp()
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    gemeinsam = BRepAlgoAPI_Common(cad, zonenkoerper(form)).Shape()
    if volumen(gemeinsam) <= 1e-9:
        return None
    return gemeinsam


def in_die_bohrung_verlaengert(
    cad, form: Zonenform, strecke_mm: float = EINRUECKUNG_MM
) -> Zonenform | None:
    """Dieselbe Zone, die Innenwand um `strecke_mm` in die leere Bohrung hinein verlängert.

    Returns:
        Die Zone, oder ``None``, wenn sie keine Innenwand hat oder dahinter Material des
        CAD-Körpers liegt; dort würde die Verlängerung Material schützen, das niemand wählte.
    """
    if form.art not in ("hohlzylinder", "hohlkegel") or form.innen_mm <= strecke_mm:
        return None
    if form.art == "hohlkegel" and form.innen_ende_mm <= strecke_mm:
        return None
    weiter = replace(
        form,
        innen_mm=form.innen_mm - strecke_mm,
        innen_ende_mm=form.innen_ende_mm - strecke_mm if form.art == "hohlkegel" else 0.0,
    )
    # Die Schale zwischen beiden Wänden für sich: Eine Differenz zweier großer Volumen wäre ungenau.
    schale = replace(weiter, aussen_mm=form.innen_mm, aussen_ende_mm=form.innen_ende_mm)
    im_cad = exakte_zone(cad, schale)
    if im_cad is not None and volumen(im_cad) > LEER_ANTEIL * schale.volumen_mm3():
        return None
    return weiter


def facettiere(form_ocp, sehnenfehler_mm: float = SEHNENFEHLER_MM):
    """Ein trimesh-Netz aus einer OCP-Form; gemeinsame Kanten sind verschweißt."""
    _ocp()
    import trimesh
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    BRepMesh_IncrementalMesh(form_ocp, sehnenfehler_mm, False, 0.2, False)
    punkte, dreiecke = [], []
    versatz = 0
    explorer = TopExp_Explorer(form_ocp, TopAbs_FACE)
    while explorer.More():
        flaeche = TopoDS.Face(explorer.Current())
        explorer.Next()
        ort = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(flaeche, ort)
        if tri is None:
            continue
        trsf = ort.Transformation()
        p = np.array(
            [
                [q.X(), q.Y(), q.Z()]
                for q in (tri.Node(i).Transformed(trsf) for i in range(1, tri.NbNodes() + 1))
            ]
        )
        d = np.array(
            [
                [
                    tri.Triangle(i).Value(1) - 1,
                    tri.Triangle(i).Value(2) - 1,
                    tri.Triangle(i).Value(3) - 1,
                ]
                for i in range(1, tri.NbTriangles() + 1)
            ]
        )
        if flaeche.Orientation() == TopAbs_REVERSED:
            d = d[:, ::-1]
        punkte.append(p)
        dreiecke.append(d + versatz)
        versatz += len(p)
    if not dreiecke:
        raise ValueError("Die Form ergab beim Facettieren keine Dreiecke.")
    netz = trimesh.Trimesh(np.vstack(punkte), np.vstack(dreiecke), process=False)
    netz.merge_vertices(digits_vertex=6)
    netz.update_faces(netz.nondegenerate_faces())
    netz.remove_unreferenced_vertices()
    return netz


def ebenen_fuer_koerper(knoten: np.ndarray, netz, mindestflaeche_mm2: float | None = None):
    """Die ebenen Gebiete eines Netzes vorbereiten: Knoten in die Ebenen, Ränder bestimmen.

    Args:
        knoten: Die Knoten des Netzes (n, 3), im selben System wie `netz`.
        netz: Das trimesh-Netz (Dreiecke `netz.faces`).
        mindestflaeche_mm2: Kleinere Gebiete bleiben Dreiecke; ohne Angabe
            `EBENEN_MINDESTFLAECHE_MM2`.

    Returns:
        ``(neue Knoten, [(Ebene, Schleifen), ...])``: Die Knoten sind in ihre Ebenen gerückt
        (höchstens um `EBENEN_TOLERANZ_MM`), die Schleifen sind Knotenfolgen, außen zuerst.
        Gebiete ohne vertragliche Ebenen oder ohne einfachen Rand fehlen und bleiben Dreiecke.
    """
    import trimesh

    from voxwerk.postprocess.ebenen import (
        Ebene,
        entschaerfe,
        finde_ebenen,
        projiziere_auf_ebenen,
        randschleifen,
    )

    ebenen = (
        finde_ebenen(netz)
        if mindestflaeche_mm2 is None
        else finde_ebenen(netz, mindestflaeche_mm2=mindestflaeche_mm2)
    )
    neu, gueltig, _ = projiziere_auf_ebenen(knoten, np.asarray(netz.faces), ebenen)
    projiziert = trimesh.Trimesh(neu, netz.faces, process=False)
    ergebnis = []
    for e in gueltig:
        schleifen = randschleifen(projiziert, e.dreiecke)
        if schleifen is None:
            # Berührt sich der Rand an einem Knoten, fallen die kleineren Fächer dort weg
            # (`entschaerfe`); gemessen war das die größte Ebene eines Ergebnisses.
            rest = entschaerfe(projiziert, e.dreiecke)
            if rest is not None:
                e = Ebene(rest, e.normale, e.punkt)
                schleifen = randschleifen(projiziert, rest)
        if schleifen is not None:
            ergebnis.append((e, schleifen))
    # Gebiete ohne Schleife haben ihre Knoten trotzdem verschoben (um höchstens die Toleranz);
    # das Netz bleibt dicht, und sie werden als Dreiecke gebaut.
    return neu, ergebnis


def facettierter_koerper(
    knoten: np.ndarray, dreiecke: np.ndarray, reparieren: bool = True, ebenen=None
):
    """Ein B-Rep-Körper aus lauter ebenen Dreiecksflächen (vernäht, repariert).

    Mehrere Schalen (äußere und Hohlräume) kommen in **einen** Körper;
    nur die erste zu nehmen verlor die Hauptschale (gemessen). Einzelne dünne
    Dreiecke machen das Vernähte ungültig, `ShapeFix_Shape` repariert das.

    Args:
        knoten, dreiecke: Das Netz.
        reparieren: Ob `ShapeFix_Shape` nach dem Vernähen läuft.
        ebenen: ``[(Ebene, Schleifen)]`` aus `ebenen_fuer_koerper`: Diese Gebiete werden je
            **eine** ebene Fläche (mit Löchern), nicht je Dreieck. Ihre Knoten müssen schon
            in der Ebene liegen.

    Raises:
        RuntimeError: wenn das Vernähen keine Schale ergibt.
    """
    _ocp()
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import (
        BRepBuilderAPI_MakeFace,
        BRepBuilderAPI_MakePolygon,
        BRepBuilderAPI_Sewing,
    )
    from OCP.gp import gp_Pnt
    from OCP.ShapeFix import ShapeFix_Shape
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Solid

    punkte = [gp_Pnt(float(x), float(y), float(z)) for x, y, z in knoten]
    baustein = BRep_Builder()
    huelle = TopoDS_Compound()
    baustein.MakeCompound(huelle)
    in_ebene = np.zeros(len(dreiecke), dtype=bool)
    for ebene, schleifen in ebenen or []:
        flaeche = _ebene_als_flaeche(knoten, schleifen)
        if flaeche is not None:
            baustein.Add(huelle, flaeche)
            in_ebene[ebene.dreiecke] = True
    for i in np.flatnonzero(~in_ebene):
        a, b, c = dreiecke[i]
        poly = BRepBuilderAPI_MakePolygon(punkte[a], punkte[b], punkte[c], True)
        if not poly.IsDone():
            continue
        flaeche = BRepBuilderAPI_MakeFace(poly.Wire(), True)
        if flaeche.IsDone():
            baustein.Add(huelle, flaeche.Face())

    naht = BRepBuilderAPI_Sewing(NAHT_TOLERANZ_MM)
    naht.Add(huelle)
    naht.Perform()
    genaeht = naht.SewedShape()

    solid = TopoDS_Solid()
    baustein.MakeSolid(solid)
    explorer = TopExp_Explorer(genaeht, TopAbs_SHELL)
    schalen = 0
    while explorer.More():
        baustein.Add(solid, TopoDS.Shell(explorer.Current()))
        explorer.Next()
        schalen += 1
    if schalen == 0:
        raise RuntimeError("Das Vernähen der Dreiecke ergab keine Schale.")
    if not reparieren:
        return solid
    reparatur = ShapeFix_Shape(solid)
    reparatur.Perform()
    return reparatur.Shape()


def _ebene_als_flaeche(knoten: np.ndarray, schleifen: list[list[int]]):
    """Eine ebene CAD-Fläche aus Außenschleife und Löchern; ``None``, wenn sie nicht gelingt."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.ShapeFix import ShapeFix_Face

    aussen = knoten[schleifen[0]]
    normale = 0.5 * np.cross(aussen, np.roll(aussen, -1, axis=0)).sum(axis=0)
    laenge = float(np.linalg.norm(normale))
    if laenge <= 0.0:
        return None
    ebene = gp_Pln(gp_Pnt(*aussen[0]), gp_Dir(*(normale / laenge)))

    def draht(punkte):
        poly = BRepBuilderAPI_MakePolygon()
        for p in punkte:
            poly.Add(gp_Pnt(float(p[0]), float(p[1]), float(p[2])))
        poly.Close()
        return poly.Wire() if poly.IsDone() else None

    aussendraht = draht(aussen)
    if aussendraht is None:
        return None
    bauer = BRepBuilderAPI_MakeFace(ebene, aussendraht, True)
    for loch in schleifen[1:]:
        lochdraht = draht(knoten[loch])
        if lochdraht is None:
            return None
        bauer.Add(lochdraht)
    if not bauer.IsDone():
        return None
    fix = ShapeFix_Face(bauer.Face())
    fix.Perform()
    return fix.Face()


def ist_gueltig(form_ocp) -> bool:
    _ocp()
    from OCP.BRepCheck import BRepCheck_Analyzer

    return bool(BRepCheck_Analyzer(form_ocp).IsValid())


def schreibe_step(form_ocp, pfad: Path) -> None:
    """Schreibt eine OCP-Form als STEP-Datei."""
    _ocp()
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

    schreiber = STEPControl_Writer()
    schreiber.Transfer(form_ocp, STEPControl_AsIs)
    if schreiber.Write(str(pfad)) != IFSelect_RetDone:
        raise ValueError(f"OpenCASCADE konnte '{Path(pfad).name}' nicht schreiben.")


# --------------------------------------------------------------------------- #
# Die zwei Wege
# --------------------------------------------------------------------------- #


EXAKTE_ARTEN = ("hohlzylinder", "hohlkegel", "vertiefung", "quader")
"""Die Auswahlarten, aus denen ein exakter Körper entsteht. Eine Flächenschale (gewölbte Fläche)
bleibt bei den Voxeln; die anderen Zonen desselben Bauteils bleiben trotzdem exakt."""


def formen_aus_konfiguration(konfiguration) -> list[Zonenform]:
    """Die geschützten Bereiche der Konfiguration als Zonenformen (CAD-System), soweit exakt."""
    return [
        zonenform(g.name, g.auswahl.art, g.auswahl.werte)
        for g in konfiguration.geschuetzt
        if g.auswahl.art in EXAKTE_ARTEN
    ]


def ohne_exakten_koerper(konfiguration) -> list[str]:
    """Die Namen der geschützten Bereiche, die aus den Voxeln zurückkommen."""
    return [g.name for g in konfiguration.geschuetzt if g.auswahl.art not in EXAKTE_ARTEN]


def zonen_fuer_netz(cad, formen: list[Zonenform], system, melde=None):
    """Die Netze für den STL-Weg im Druckkoordinatensystem.

    Returns:
        ``(geschuetzt, ausgespart, ersatz, warnungen)``: `geschuetzt` ist die Vereinigung
        der **ganzen** Zonen als Netz; am CAD beschneidet sie erst der gemeinsame
        Schnitt (`postprocess/boolean.py`), sonst läge jede CAD-Fläche doppelt da.
        `ausgespart` ist die Vereinigung der eingerückten Zonen. `ersatz` sind die ganzen
        Zonen mit verlängerter Innenwand (`in_die_bohrung_verlaengert`), ``None``, wenn es
        nichts zu verlängern gibt. Alles ``None``, wenn keine Zone den Körper trifft.
    """
    import trimesh

    sag = melde if melde is not None else (lambda _t: None)
    ganz, ausgespart, ersatz, warnungen = [], [], [], []
    verlaengert = False
    for form in formen:
        zone = exakte_zone(cad, form)
        if zone is None:
            warnungen.append(
                f"Der geschützte Bereich '{form.name}' trifft den CAD-Körper nicht; "
                "er bleibt im Ergebnis ohne exakten Körper."
            )
            continue
        ganz.append(system.netz_hin(facettiere(zonenkoerper(form))))
        weiter = in_die_bohrung_verlaengert(cad, form)
        verlaengert = verlaengert or weiter is not None
        ersatz.append(
            ganz[-1] if weiter is None else system.netz_hin(facettiere(zonenkoerper(weiter)))
        )
        ausgespart.append(system.netz_hin(facettiere(zonenkoerper(eingerueckt(form)))))
        sag(f"  exakter Körper '{form.name}': {volumen(zone):.1f} mm^3")
    if not ganz:
        return None, None, None, warnungen

    def vereinigt(teile: list):
        return trimesh.boolean.union(teile, engine="manifold") if len(teile) > 1 else teile[0]

    return (
        vereinigt(ganz),
        vereinigt(ausgespart),
        vereinigt(ersatz) if verlaengert else None,
        warnungen,
    )


VOLUMEN_UNTEN = 0.95
"""Ein STEP-Kandidat unter diesem Anteil des erwarteten Volumens wird abgelehnt."""

VOLUMEN_OBEN = 1.01
"""Ein STEP-Kandidat über diesem Anteil des erwarteten Volumens wird abgelehnt (der Schnitt mit dem
Original nimmt höchstens Ausbuchtungen der Glättung weg, mehr Volumen ist verdächtig)."""


def grund_gegen_kandidat(gueltig: bool, volumen_mm3: float, erwartet_mm3: float) -> str | None:
    """Warum ein STEP-Kandidat abgelehnt wird; ``None``, wenn er gut ist.

    Zwei Bedingungen: Der Körper muss gültig sein, und sein Volumen muss zwischen
    `VOLUMEN_UNTEN` und `VOLUMEN_OBEN` mal dem erwarteten liegen. Der Grund nennt die Zahlen:
    Früher stand nur "ungültig oder im Volumen abweichend", und ein Fehlschlag am x-Achse-Ergebnis
    (14.11.2026) ließ sich damit nicht eingrenzen.
    """
    if not gueltig:
        return "der Körper ist ungültig (BRepCheck)"
    if volumen_mm3 < VOLUMEN_UNTEN * erwartet_mm3:
        return (
            f"das Volumen {volumen_mm3:.0f} mm^3 liegt unter {VOLUMEN_UNTEN:.0%} "
            f"des erwarteten {erwartet_mm3:.0f} mm^3"
        )
    if volumen_mm3 > VOLUMEN_OBEN * erwartet_mm3:
        return (
            f"das Volumen {volumen_mm3:.0f} mm^3 liegt über {VOLUMEN_OBEN:.0%} "
            f"des erwarteten {erwartet_mm3:.0f} mm^3"
        )
    return None


def _erwartetes_volumen(netz, cad, system, exakt: list) -> float:
    """Das Volumen, das der STEP-Körper haben sollte: (Netz ohne Zonen ∩ CAD) + exakte Zonen.

    Der Schnitt läuft am facettierten CAD (Netz-Boolean, schnell). Scheitert er oder ist sein
    Ergebnis leer, gilt das ganze Netz als Obergrenze der Erwartung (die frühere Näherung); die
    Prüfung gegen den fertigen Körper lehnt dann eher zu viel ab als zu wenig.
    """
    import trimesh

    zonen = sum(volumen(z) for z in exakt)
    try:
        im_cad = trimesh.boolean.intersection(
            [netz, system.netz_hin(facettiere(cad))], engine="manifold"
        )
        if len(im_cad.faces) > 0 and float(im_cad.volume) > 0.0:
            return float(im_cad.volume) + zonen
    except (ValueError, RuntimeError):
        pass
    return float(netz.volume) + zonen


def exportiere_step(
    netz_optimiert,
    cad,
    formen: list[Zonenform],
    system,
    ziel: Path,
    melde=None,
    reparieren: bool | None = None,
    aufloesung_mm: float | None = None,
    ebenen: bool = True,
) -> dict[str, float]:
    """Schreibt das Ergebnis als STEP mit exakten Zonen und exakten Außenflächen.

    Args:
        netz_optimiert: Das optimierte Netz **vor** dem CAD-Einsetzen
            (`ergebnis_optimiert.stl`), im Druckkoordinatensystem.
        cad: Der Original-Körper (OCP-Form, CAD-Koordinaten).
        formen: Die geschützten Bereiche.
        system: Das Druckkoordinatensystem der Lage des Laufs.
        ziel: Die STEP-Datei.
        reparieren: `None` (Voreinstellung): zuerst ohne `ShapeFix_Shape`, bei
            ungültigem Ergebnis oder abweichendem Volumen noch einmal mit.
            `True` oder `False` erzwingt eines von beiden. Gemessen bei 0,8 mm
            (134.000 Dreiecke): ohne Reparatur 228 s statt 310 s, gleiches
            Volumen und gleiche Flächenzahl.
        aufloesung_mm: Die größte zulässige Abweichung der Vereinfachung des
            optimierten Netzes in mm (`postprocess/vereinfachen.py`). ``None``
            oder 0: volle Auflösung.
        ebenen: Ebene Gebiete des Netzes werden je **eine** CAD-Fläche (Stufe B,
            `postprocess/ebenen.py`). Scheitert der Körper damit, noch einmal ohne.

    Returns:
        Zeiten und Kennzahlen (Sekunden, Volumen, Flächenzahl, Größe).

    Raises:
        ValueError: wenn kein gültiger Körper entsteht.
    """
    import trimesh
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Fuse
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer

    from voxwerk.postprocess.vereinfachen import vereinfache

    sag = melde if melde is not None else (lambda _t: None)
    t0 = time.perf_counter()
    einfach = vereinfache(netz_optimiert, aufloesung_mm)
    netz = einfach.netz
    if aufloesung_mm:
        sag(
            f"  Netz vereinfacht: {einfach.dreiecke_vorher} auf {einfach.dreiecke_nachher} "
            f"Dreiecke, größte Abweichung {einfach.abweichung_mm:.3f} mm "
            f"({time.perf_counter() - t0:.1f} s)"
        )
    exakt = []
    for form in formen:
        zone = exakte_zone(cad, form)
        if zone is None:
            sag(f"  '{form.name}' trifft den CAD-Körper nicht, übersprungen.")
            continue
        exakt.append(zone)
        ausgespart = system.netz_hin(facettiere(zonenkoerper(eingerueckt(form))))
        netz = trimesh.boolean.difference([netz, ausgespart], engine="manifold")
    sag(f"  Zonen vorbereitet ({time.perf_counter() - t0:.1f} s)")

    # Das erwartete Volumen: das Netz ohne Zonen, **geschnitten mit dem Original**, plus die
    # exakten Zonen. Früher stand hier das ganze Netz: Der Schnitt nehme "höchstens die
    # Ausbuchtungen der Glättung" weg. Bei einem dünnen Bauteil stimmt das nicht: Die Voxelfläche
    # ragt außen über das CAD hinaus (x-Achse-Bauteil: 5,8 % des Volumens), der Export lehnte einen
    # gültigen Körper ab, der mit dem STL auf 0,06 % übereinstimmte (14.11.2026). Der Schnitt als
    # Netz kostet unter 0,1 s und traf dort auf 0,5 %.
    erwartet = _erwartetes_volumen(netz, cad, system, exakt)
    knoten_cad = system.punkt_zurueck(np.asarray(netz.vertices))
    ebenen_liste: list = []
    knoten_eben = knoten_cad
    if ebenen:
        t3 = time.perf_counter()
        neu, ebenen_liste = ebenen_fuer_koerper(np.asarray(netz.vertices), netz)
        knoten_eben = system.punkt_zurueck(neu)
        sag(
            f"  Ebenen: {len(ebenen_liste)} Gebiete mit "
            f"{sum(len(e.dreiecke) for e, _ in ebenen_liste)} Dreiecken werden je eine Fläche "
            f"({time.perf_counter() - t3:.1f} s)"
        )
    reparaturen = [reparieren] if reparieren is not None else [False, True]
    versuche = [(bool(ebenen_liste), r) for r in reparaturen]
    if ebenen_liste:
        versuche.append((False, True))  # Rückfall: ganz ohne Ebenen, mit Reparatur

    ergebnis = None
    letzter_grund = "kein Versuch gelaufen"
    for mit_ebenen, mit_reparatur in versuche:
        t1 = time.perf_counter()
        if mit_ebenen:
            koerper = facettierter_koerper(
                knoten_eben, netz.faces, mit_reparatur, ebenen=ebenen_liste
            )
        else:
            koerper = facettierter_koerper(knoten_cad, netz.faces, mit_reparatur)
        sag(
            f"  facettierter Körper{' mit Ebenen' if mit_ebenen else ''}"
            f"{' mit Reparatur' if mit_reparatur else ''} ({time.perf_counter() - t1:.1f} s)"
        )
        t2 = time.perf_counter()
        for zone in exakt:
            koerper = BRepAlgoAPI_Fuse(koerper, zone).Shape()
        kandidat = BRepAlgoAPI_Common(koerper, cad).Shape()
        sag(f"  Vereinigen und Schneiden ({time.perf_counter() - t2:.1f} s)")
        grund = grund_gegen_kandidat(ist_gueltig(kandidat), volumen(kandidat), erwartet)
        if grund is None:
            ergebnis = kandidat
            break
        letzter_grund = grund
        sag(f"  Ergebnis abgelehnt: {grund}; noch ein Versuch ...")
    if ergebnis is None:
        raise ValueError(
            "Aus dem Netz und den exakten Bereichen entstand kein gültiger STEP-Körper "
            f"(zuletzt: {letzter_grund}); das STL (ergebnis.stl) ist davon nicht betroffen."
        )
    schreibe_step(ergebnis, ziel)

    flaechen = 0
    explorer = TopExp_Explorer(ergebnis, TopAbs_FACE)
    while explorer.More():
        flaechen += 1
        explorer.Next()
    return {
        "sekunden": time.perf_counter() - t0,
        "volumen_mm3": volumen(ergebnis),
        "flaechen": float(flaechen),
        "groesse_mb": Path(ziel).stat().st_size / 1e6,
        "dreiecke_vorher": float(einfach.dreiecke_vorher),
        "dreiecke_nachher": float(einfach.dreiecke_nachher),
        "abweichung_mm": float(einfach.abweichung_mm),
        "ebenen_gebiete": float(len(ebenen_liste)),
        "ebenen_dreiecke": float(sum(len(e.dreiecke) for e, _ in ebenen_liste)),
    }
