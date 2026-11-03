"""Brücken- und Mindestdickenbeanstandung am Beispielbauteil: Bauteil oder Prüfung?

Frage (Arbeitsstand 01.11.2026, "Nicht geklärt"): Der 1-mm-Lauf wird mit
"beanstandet" beurteilt (1 Brückenstelle, 0,71 % der geschnittenen Fläche unter
3 mm). Liegt das am Entwurf oder an der Prüfung? Dazu wird aus dem gespeicherten
Dichtefeld der Produktweg nachgebaut (`baue_aufgabe`, `fertiges_netz`) und
dieselbe Prüfung auf drei Stufen der Nachbearbeitung angewandt:

* `fertig`: das Produktnetz (Schwelle, Taubin, CAD-Boolean) -- SHA-256 gegen das
  `ergebnis.stl` des Laufs.
* `geglaettet`: Marching Cubes bei derselben Schwelle mit Taubin, ohne Boolean.
* `roh`: Marching Cubes bei derselben Schwelle, ohne Glättung, ohne Boolean.

Dazu die Voxelseite am binarisierten Feld (dieselbe Schwelle): morphologische
Öffnung je Voxelschicht auf einem achtfach verfeinerten Raster, und welche
Materialvoxel keine Stütze im Stützbereich der Schicht darunter haben.

Die Mindestdickenprüfung wird hier **nachgebaut**, damit je Schnitt mehrere
Schwellen und Zusatzgrößen (örtliche Dicke, Lage, Material darüber und darunter)
anfallen. Dass der Nachbau die Produktzahl trifft, prüft `messe` selbst: Für
`fertig` und 3 mm wird `finde_duenne_stellen` einmal aufgerufen und verglichen.
Die Brückenprüfung läuft unverändert über `pruefe_bruecken`.

Unterbefehle (Interpreter `so_pardiso_venv`, kein fTetWild nötig -- beide
Prüfungen laufen auf dem Dreiecksnetz, das deterministisch entsteht):

    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\beanstandungen.py messe --lauf <lauf> --name amg --ordner <ordner>
    & $py -u spikes\\beanstandungen.py auswerten --ordner <ordner>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np

DICKEN_MM = (2.5, 2.75, 3.0)
STUFEN = ("fertig", "geglaettet", "roh")
VERFEINERUNG_VOXEL = 8
NACHBAR_SCHICHTEN = 5  # 5 x 0,2 mm = 1 mm darüber und darunter
Z_KANTEN = [0, 10, 20, 30, 40, 50, 60, 65, 70, 75, 80]
X_KANTEN = [-5, 3.5, 20, 40, 60, 80, 100, 110, 120, 130, 140, 160]
D_KANTEN = [0, 0.5, 1, 1.5, 2, 2.5, 2.75, 3, 10]


def _sha256(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# Mindestdicke am Netz (Nachbau von `finde_duenne_stellen`, mehrere Schwellen)
# --------------------------------------------------------------------------- #


def _schnitte(netz, schichthoehe_mm: float) -> list[tuple[float, list[Any], Any]]:
    """Je Schicht z, Polygone in Weltkoordinaten -- wie `finde_duenne_stellen`."""
    from shapely.affinity import affine_transform

    unten, oben = float(netz.bounds[0][2]), float(netz.bounds[1][2])
    anzahl = max(1, int(math.floor((oben - unten) / schichthoehe_mm)))
    ergebnis = []
    for i in range(anzahl):
        z = unten + (i + 0.5) * schichthoehe_mm
        schnitt = netz.section(plane_origin=[0.0, 0.0, z], plane_normal=[0.0, 0.0, 1.0])
        if schnitt is None:
            ergebnis.append((z, [], None))
            continue
        eben, nach_3d = schnitt.to_2D()
        # Für die Lagevergleiche zwischen Schichten in Weltkoordinaten (x, y).
        m = nach_3d
        welt = [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 3], m[1, 3]]
        polygone = [
            (p, affine_transform(p, welt))
            for p in eben.polygons_full
            if not p.is_empty and p.area > 0.0
        ]
        ergebnis.append((z, polygone, nach_3d))
    return ergebnis


def _oertliche_dicke(teil, polygon) -> float:
    """2 x größter Abstand eines Punkts des Rests zum Polygonrand (Medialachse)."""
    import shapely

    minx, miny, maxx, maxy = teil.bounds
    schritt = max(0.02, min(maxx - minx, maxy - miny) / 40.0)
    xs = np.arange(minx + schritt / 2, maxx, schritt)
    ys = np.arange(miny + schritt / 2, maxy, schritt)
    if xs.size == 0 or ys.size == 0:
        return 0.0
    gx, gy = np.meshgrid(xs, ys)
    punkte = shapely.points(gx.ravel(), gy.ravel())
    drin = shapely.contains(teil, punkte)
    if not drin.any():
        return 0.0
    abstand = shapely.distance(polygon.boundary, punkte[drin])
    return float(2.0 * abstand.max())


def _duenne_stellen(schnitte, dicken_mm) -> dict[float, dict[str, Any]]:
    """Wie `finde_duenne_stellen`, je Dicke; dazu Zusatzgrößen je Stelle."""
    from shapely.ops import unary_union

    from strukturoptimierer.manufacturing.mindestdurchmesser import (
        ECKENREST_ANTEIL,
        OEFFNUNG_ECKEN,
        OEFFNUNG_SEGMENTE,
        OEFFNUNG_TOLERANZ,
    )

    form = {"quad_segs": OEFFNUNG_SEGMENTE, "join_style": OEFFNUNG_ECKEN}
    welt_je_schicht = [
        unary_union([w for _, w in polys]) if polys else None for _, polys, _ in schnitte
    ]
    ergebnis: dict[float, dict[str, Any]] = {}
    for d in dicken_mm:
        halbmesser = 0.5 * d * (1.0 - OEFFNUNG_TOLERANZ)
        grenze = 4.0 * ECKENREST_ANTEIL * halbmesser**2
        stellen = []
        geschnitten = 0.0
        for i, (z, polygone, nach_3d) in enumerate(schnitte):
            for polygon, _welt in polygone:
                geschnitten += float(polygon.area)
                geoeffnet = polygon.buffer(-halbmesser, **form).buffer(halbmesser, **form)
                rest = polygon.difference(geoeffnet)
                if rest.is_empty:
                    continue
                for teil in getattr(rest, "geoms", [rest]):
                    if teil.is_empty or teil.area < grenze:
                        continue
                    mitte = teil.representative_point()
                    ort = nach_3d @ np.array([mitte.x, mitte.y, 0.0, 1.0])
                    # Den Rest in Weltkoordinaten bringen, um ihn mit den
                    # Nachbarschichten zu vergleichen.
                    from shapely.affinity import affine_transform

                    m = nach_3d
                    teil_welt = affine_transform(
                        teil, [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 3], m[1, 3]]
                    )
                    oben = (
                        welt_je_schicht[i + NACHBAR_SCHICHTEN]
                        if i + NACHBAR_SCHICHTEN < len(schnitte)
                        else None
                    )
                    unten = (
                        welt_je_schicht[i - NACHBAR_SCHICHTEN]
                        if i - NACHBAR_SCHICHTEN >= 0
                        else None
                    )
                    anteil_oben = (
                        0.0
                        if oben is None
                        else float(teil_welt.intersection(oben).area / teil.area)
                    )
                    anteil_unten = (
                        0.0
                        if unten is None
                        else float(teil_welt.intersection(unten).area / teil.area)
                    )
                    stellen.append(
                        {
                            "schicht": i,
                            "z": float(z),
                            "flaeche": float(teil.area),
                            "x": float(ort[0]),
                            "y": float(ort[1]),
                            "dicke": _oertliche_dicke(teil, polygon),
                            "breite_mittel": float(teil.area / max(teil.length / 2.0, 1e-12)),
                            "oben": anteil_oben,
                            "unten": anteil_unten,
                        }
                    )
        flaeche = sum(s["flaeche"] for s in stellen)
        ergebnis[d] = {
            "stellen": stellen,
            "geschnitten_mm2": geschnitten,
            "flaeche_mm2": flaeche,
            "anteil": flaeche / geschnitten if geschnitten > 0 else 0.0,
            "grenze_mm2": grenze,
        }
    return ergebnis


# --------------------------------------------------------------------------- #
# Voxelseite
# --------------------------------------------------------------------------- #


def _voxel_oeffnung(fest: np.ndarray, h: float, dicken_mm) -> dict[float, dict[str, Any]]:
    """Öffnung je Voxelschicht auf verfeinertem Raster; Rest und Komponenten."""
    from scipy.ndimage import binary_opening, label

    from strukturoptimierer.manufacturing.mindestdurchmesser import (
        ECKENREST_ANTEIL,
        OEFFNUNG_TOLERANZ,
    )

    v = VERFEINERUNG_VOXEL
    fein = h / v
    ergebnis: dict[float, dict[str, Any]] = {}
    for d in dicken_mm:
        r = 0.5 * d * (1.0 - OEFFNUNG_TOLERANZ)
        rp = r / fein
        n = int(math.ceil(rp))
        yy, xx = np.mgrid[-n : n + 1, -n : n + 1]
        scheibe = (xx**2 + yy**2) <= rp**2
        grenze = 4.0 * ECKENREST_ANTEIL * r**2
        rest_voxel = np.zeros_like(fest, dtype=np.float64)  # Restanteil je Voxel
        stellen = []
        geschnitten = 0.0
        for k in range(fest.shape[0]):
            schicht = fest[k]
            if not schicht.any():
                continue
            geschnitten += float(schicht.sum()) * h * h
            f = np.repeat(np.repeat(schicht, v, axis=0), v, axis=1)
            f = np.pad(f, n + 1, constant_values=False)
            offen = binary_opening(f, structure=scheibe)
            rest = (f & ~offen)[n + 1 : -(n + 1), n + 1 : -(n + 1)]
            if not rest.any():
                continue
            marken, anzahl = label(rest, structure=np.ones((3, 3), dtype=bool))
            groesse = np.bincount(marken.ravel(), minlength=anzahl + 1) * fein * fein
            gross = np.flatnonzero(groesse >= grenze)
            gross = gross[gross > 0]
            behalten = np.isin(marken, gross)
            rest_voxel[k] = behalten.reshape(fest.shape[1], v, fest.shape[2], v).mean(axis=(1, 3))
            for nummer in gross:
                iy, ix = np.nonzero(marken == nummer)
                stellen.append(
                    {
                        "k": k,
                        "flaeche": float(groesse[nummer]),
                        "iy": float(iy.mean() / v),
                        "ix": float(ix.mean() / v),
                    }
                )
        flaeche = sum(s["flaeche"] for s in stellen)
        ergebnis[d] = {
            "stellen": stellen,
            "geschnitten_mm2": geschnitten,
            "flaeche_mm2": flaeche,
            "anteil": flaeche / geschnitten if geschnitten > 0 else 0.0,
            "rest_voxel": rest_voxel,
        }
    return ergebnis


def _voxel_ungestuetzt(fest: np.ndarray, winkel_grad: float) -> np.ndarray:
    """Materialvoxel ohne Material im Stützbereich der Schicht darunter."""
    from strukturoptimierer.manufacturing.ueberhang import _versetzt, stuetzversaetze

    ungestuetzt = np.zeros_like(fest)
    bett = int(np.argmax(fest.reshape(fest.shape[0], -1).any(axis=1)))
    for k in range(bett + 1, fest.shape[0]):
        getragen = np.zeros(fest.shape[1:], dtype=bool)
        for dy, dx in stuetzversaetze(winkel_grad):
            getragen |= _versetzt(fest[k - 1], int(dy), int(dx))
        ungestuetzt[k] = fest[k] & ~getragen
    return ungestuetzt


# --------------------------------------------------------------------------- #
# Skizzen
# --------------------------------------------------------------------------- #


def _skizze_schicht(schnitte, z: float, x: float, y: float, halb=(15.0, 8.0), pixel=0.5) -> str:
    """Rasterbild um (x, y): '#' Schicht und darunter, '+' nur Schicht, '.' nur darunter."""
    import shapely
    from shapely.ops import unary_union

    i = int(np.argmin([abs(s[0] - z) for s in schnitte]))
    jetzt = unary_union([w for _, w in schnitte[i][1]])
    davor = unary_union([w for _, w in schnitte[i - 1][1]]) if i > 0 else None
    xs = np.arange(x - halb[0], x + halb[0] + 1e-9, pixel)
    ys = np.arange(y + halb[1], y - halb[1] - 1e-9, -pixel)
    zeilen = [
        f"z = {schnitte[i][0]:.2f} mm (darunter {schnitte[i - 1][0]:.2f}), "
        f"x {xs[0]:.1f}..{xs[-1]:.1f}, y {ys[0]:.1f}..{ys[-1]:.1f}"
    ]
    for yy in ys:
        p = shapely.points(xs, np.full_like(xs, yy))
        a = shapely.contains(jetzt, p)
        b = shapely.contains(davor, p) if davor is not None else np.zeros_like(a)
        zeilen.append(
            "".join(
                "#" if u and v else "+" if u else "." if v else " "
                for u, v in zip(a, b, strict=True)
            )
        )
    return "\n".join(zeilen)


def _skizze_xz(fest: np.ndarray, gitter, x: float, y: float, z: float, halb=(15, 10)) -> str:
    """Voxelschnitt y = const um (x, z): '#' Material, ' ' leer; oben ist oben."""
    h = gitter.h_mm
    o = np.asarray(gitter.ursprung_mm, dtype=float)
    ix = int((x - o[0]) / h)
    iy = int((y - o[1]) / h)
    iz = int((z - o[2]) / h)
    x0, x1 = max(0, ix - halb[0]), min(fest.shape[2], ix + halb[0] + 1)
    z0, z1 = max(0, iz - halb[1]), min(fest.shape[0], iz + halb[1] + 1)
    zeilen = [
        f"Voxel y-Index {iy} (y = {o[1] + (iy + 0.5) * h:.1f}), "
        f"x {o[0] + (x0 + 0.5) * h:.1f}..{o[0] + (x1 - 0.5) * h:.1f}, "
        f"z {o[2] + (z0 + 0.5) * h:.1f}..{o[2] + (z1 - 0.5) * h:.1f}, Marke X = Stelle"
    ]
    for k in range(z1 - 1, z0 - 1, -1):
        zeile = "".join(
            ("X" if (k == iz and i == ix) else "#" if fest[k, iy, i] else " ")
            for i in range(x0, x1)
        )
        zeilen.append(f"{o[2] + (k + 0.5) * h:6.1f} |{zeile}|")
    return "\n".join(zeilen)


# --------------------------------------------------------------------------- #
# Unterbefehle
# --------------------------------------------------------------------------- #


def messe(args: argparse.Namespace) -> int:
    import trimesh

    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl, baue_aufgabe
    from strukturoptimierer.manufacturing.brueckenpruefung import pruefe_bruecken
    from strukturoptimierer.manufacturing.mindestdurchmesser import finde_duenne_stellen
    from strukturoptimierer.manufacturing.ueberhang import wirksamer_winkel
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
    from strukturoptimierer.postprocess.netz import zu_netz
    from strukturoptimierer.projekt import _lies
    from strukturoptimierer.report.ausgabe import lies_dichtefeld, schreibe_stl

    args.ordner.mkdir(parents=True, exist_ok=True)
    ziel = args.ordner / f"{args.name}.json"
    if ziel.exists():
        raise FileExistsError(f"'{ziel}' gibt es schon; nichts überschrieben.")
    beginn = time.perf_counter()
    konfiguration = _lies(args.lauf / "konfig.yaml")
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    aufgabe, system = aufbau.aufgabe, aufbau.system
    dichte, gitter = lies_dichtefeld(args.lauf / "ergebnis" / "dichtefeld.npz")
    if gitter.nel != aufgabe.gitter.nel or gitter.h_mm != aufgabe.gitter.h_mm:
        raise ValueError("Das Dichtefeld passt nicht zum Gitter der Konfiguration.")
    drucker = aufgabe.drucker
    cad = system.netz_hin(aufbau.geometrie.netz)
    fertig = fertiges_netz(dichte, aufgabe, cad, melde=print)
    stl = args.ordner / f"{args.name}_fertig.stl"
    schreibe_stl(fertig.netz, stl)
    sha_gleich = _sha256(stl) == _sha256(args.lauf / "ergebnis" / "ergebnis.stl")
    print(f"STL gleich ergebnis.stl: {sha_gleich}, Schwelle {fertig.schwelle:.6f}")

    netze = {
        "fertig": fertig.netz,
        "geglaettet": zu_netz(dichte, aufgabe.gitter, fertig.schwelle),
        "roh": zu_netz(dichte, aufgabe.gitter, fertig.schwelle, glaettungsschritte=0),
    }
    zweites = fertiges_netz(dichte, aufgabe, cad)
    deterministisch = bool(
        np.array_equal(zweites.netz.vertices, fertig.netz.vertices)
        and np.array_equal(zweites.netz.faces, fertig.netz.faces)
    )
    print(f"zweiter Aufbau bitgleich: {deterministisch}")

    # Produktprüfung einmal, als Bezug für den Nachbau.
    produkt = finde_duenne_stellen(
        fertig.netz,
        schichthoehe_mm=drucker.schichthoehe_mm,
        min_durchmesser_mm=drucker.min_durchmesser_xy_mm,
    )
    print(f"Produkt: {produkt.anteil:.4%}, {len(produkt.stellen)} Stellen")

    auswahlen = []
    for art, angaben in (("Lager", konfiguration.lager), ("Kraft", konfiguration.kraefte)):
        for angabe in angaben:
            auswahlen.append(
                (art, angabe.name, _flaechenauswahl(angabe.auswahl, angabe.name, system, art))
            )
    fest_zone = np.asarray(aufgabe.zonen.fest, dtype=bool).reshape(
        gitter.nelz, gitter.nely, gitter.nelx
    )
    o = np.asarray(gitter.ursprung_mm, dtype=float)
    h = gitter.h_mm

    ergebnis: dict[str, Any] = {
        "lauf": str(args.lauf),
        "schwelle": fertig.schwelle,
        "sha_gleich": sha_gleich,
        "deterministisch": deterministisch,
        "produkt": {"anteil": produkt.anteil, "stellen": len(produkt.stellen)},
        "gitter": {"n": [gitter.nelx, gitter.nely, gitter.nelz], "h": h, "ursprung": list(o)},
        "netz_bounds": fertig.netz.bounds.tolist(),
        "cad_bounds": cad.bounds.tolist(),
        "drucker": {
            "schichthoehe": drucker.schichthoehe_mm,
            "winkel": drucker.ueberhangwinkel_grad,
            "winkel_wirksam": wirksamer_winkel(drucker.ueberhangwinkel_grad),
            "bruecke": drucker.bruecken_laenge_mm,
            "dmin": drucker.min_durchmesser_xy_mm,
        },
        "stufen": {},
    }
    schnitte_fertig = None
    for stufe in STUFEN:
        t0 = time.perf_counter()
        netz = netze[stufe]
        schnitte = _schnitte(netz, drucker.schichthoehe_mm)
        if stufe == "fertig":
            schnitte_fertig = schnitte
        duenn = _duenne_stellen(schnitte, DICKEN_MM)
        t1 = time.perf_counter()
        bruecken = pruefe_bruecken(
            netz,
            schichthoehe_mm=drucker.schichthoehe_mm,
            winkel_grad=drucker.ueberhangwinkel_grad,
            bruecken_laenge_mm=drucker.bruecken_laenge_mm,
        )
        t2 = time.perf_counter()
        # Lage der Stellen gegen CAD-Haut, Schutzzone, Lager und Kraft.
        for satz in duenn.values():
            if not satz["stellen"]:
                continue
            p = np.array([[s["x"], s["y"], s["z"]] for s in satz["stellen"]])
            _, abst_cad, _ = trimesh.proximity.closest_point(cad, p)
            abst_aus = np.min(np.stack([a.abstand(p) for _, _, a in auswahlen]), axis=0)
            idx = np.clip(
                ((p - o) / h).astype(int), 0, np.array([gitter.nelx, gitter.nely, gitter.nelz]) - 1
            )
            for s, ac, aa, (ix, iy, iz) in zip(
                satz["stellen"], abst_cad, abst_aus, idx, strict=True
            ):
                s["abstand_cad"] = float(ac)
                s["abstand_auswahl"] = float(aa)
                lo = np.maximum([iz - 1, iy - 1, ix - 1], 0)
                s["schutzzone"] = bool(
                    fest_zone[lo[0] : iz + 2, lo[1] : iy + 2, lo[2] : ix + 2].any()
                )
        if stufe == "fertig":
            nachbau = duenn[drucker.min_durchmesser_xy_mm]
            print(
                f"Nachbau: {nachbau['anteil']:.4%}, {len(nachbau['stellen'])} Stellen "
                f"(Produkt {produkt.anteil:.4%}, {len(produkt.stellen)})"
            )
        ergebnis["stufen"][stufe] = {
            "volumen": float(netz.volume),
            "schichten": len(schnitte),
            "duenn": {str(d): {k: v for k, v in satz.items()} for d, satz in duenn.items()},
            "bruecken": {
                "meldungen": [
                    {
                        "schicht": m.schicht,
                        "z": m.hoehe_mm,
                        "art": m.art,
                        "flaeche": m.flaeche_mm2,
                        "laenge": m.laenge_mm,
                        "x": m.ort_mm[0],
                        "y": m.ort_mm[1],
                    }
                    for m in bruecken.meldungen
                ],
                "ungestuetzt_mm2": bruecken.ungestuetzte_flaeche_mm2,
            },
            "zeit_duenn_s": t1 - t0,
            "zeit_bruecken_s": t2 - t1,
        }
        kurz = ", ".join(f"{d}: {s['anteil']:.3%}/{len(s['stellen'])}" for d, s in duenn.items())
        print(
            f"{stufe}: duenn {kurz}; Bruecken {len(bruecken.meldungen)} "
            f"({t1 - t0:.0f} s + {t2 - t1:.0f} s)"
        )

    # Voxelseite am binarisierten Feld, dieselbe Schwelle wie das Netz.
    fest = np.asarray(dichte).reshape(gitter.nelz, gitter.nely, gitter.nelx) >= fertig.schwelle
    vox = _voxel_oeffnung(fest, h, DICKEN_MM)
    ungestuetzt = _voxel_ungestuetzt(fest, drucker.ueberhangwinkel_grad)
    ergebnis["voxel"] = {
        str(d): {k: v for k, v in s.items() if k != "rest_voxel"} for d, s in vox.items()
    }
    ergebnis["voxel_ungestuetzt"] = {
        "anzahl": int(ungestuetzt.sum()),
        "orte": [
            [float(o[0] + (i + 0.5) * h), float(o[1] + (j + 0.5) * h), float(o[2] + (k + 0.5) * h)]
            for k, j, i in zip(*np.nonzero(ungestuetzt), strict=True)
        ],
    }
    # Deckung: Liegt eine Netzstelle (fertig, 3 mm) über einem Voxelrest (3 mm), +-1 Voxel?
    rest3 = vox[drucker.min_durchmesser_xy_mm]["rest_voxel"] > 0
    for stufe in STUFEN:
        for s in ergebnis["stufen"][stufe]["duenn"][str(drucker.min_durchmesser_xy_mm)]["stellen"]:
            ix, iy, iz = (
                int((s["x"] - o[0]) / h),
                int((s["y"] - o[1]) / h),
                int((s["z"] - o[2]) / h),
            )
            lo = np.maximum([iz - 1, iy - 1, ix - 1], 0)
            s["voxelrest"] = bool(rest3[lo[0] : iz + 2, lo[1] : iy + 2, lo[2] : ix + 2].any())

    # Skizzen zu jeder Brückenmeldung des Produktnetzes.
    skizzen = []
    for m in ergebnis["stufen"]["fertig"]["bruecken"]["meldungen"]:
        skizzen.append(_skizze_schicht(schnitte_fertig, m["z"], m["x"], m["y"]))
        skizzen.append(_skizze_xz(fest, gitter, m["x"], m["y"], m["z"]))
    ergebnis["skizzen"] = skizzen
    ergebnis["zeit_s"] = time.perf_counter() - beginn
    ziel.write_text(json.dumps(ergebnis, indent=1), encoding="utf-8")
    print("\n\n".join(skizzen))
    print(f"fertig in {ergebnis['zeit_s']:.0f} s -> {ziel}")
    return 0


def _histogramm(werte, kanten) -> str:
    zaehler, _ = np.histogram(werte, bins=kanten)
    return " | ".join(
        f"{a:g}-{b:g}: {n}" for a, b, n in zip(kanten[:-1], kanten[1:], zaehler, strict=True)
    )


def auswerten(args: argparse.Namespace) -> int:
    for datei in sorted(args.ordner.glob("*.json")):
        e = json.loads(datei.read_text(encoding="utf-8"))
        dmin = e["drucker"]["dmin"]
        print(f"\n=== {datei.stem}: {e['lauf']}")
        print(
            f"Schwelle {e['schwelle']:.4f}, STL gleich Lauf: {e['sha_gleich']}, zweiter Aufbau "
            f"bitgleich: {e['deterministisch']}, Produkt {e['produkt']['anteil']:.4%} / "
            f"{e['produkt']['stellen']} Stellen"
        )
        print(
            f"Netz bounds {np.round(e['netz_bounds'], 2).tolist()}, "
            f"CAD {np.round(e['cad_bounds'], 2).tolist()}"
        )
        print("\nT1 Mindestdicke je Stufe und Schwelle (Anteil / Stellen / Fläche mm2)")
        print(
            "| Stufe | "
            + " | ".join(f"{d} mm" for d in DICKEN_MM)
            + " | Brücken | ungestützt mm2 |"
        )
        for stufe in STUFEN:
            s = e["stufen"][stufe]
            zellen = [
                f"{s['duenn'][str(d)]['anteil']:.3%} / {len(s['duenn'][str(d)]['stellen'])} / "
                f"{s['duenn'][str(d)]['flaeche_mm2']:.0f}"
                for d in DICKEN_MM
            ]
            print(
                f"| {stufe} | "
                + " | ".join(zellen)
                + f" | {len(s['bruecken']['meldungen'])} | {s['bruecken']['ungestuetzt_mm2']:.0f} |"
            )
        zellen = [
            f"{e['voxel'][str(d)]['anteil']:.3%} / {len(e['voxel'][str(d)]['stellen'])} / "
            f"{e['voxel'][str(d)]['flaeche_mm2']:.0f}"
            for d in DICKEN_MM
        ]
        print(
            "| Voxel (1 mm-Schichten) | "
            + " | ".join(zellen)
            + f" | ungestützte Voxel {e['voxel_ungestuetzt']['anzahl']} | |"
        )

        print("\nT2 Brückenmeldungen")
        for stufe in STUFEN:
            for m in e["stufen"][stufe]["bruecken"]["meldungen"]:
                print(
                    f"  {stufe}: Schicht {m['schicht']} z={m['z']:.2f} {m['art']} "
                    f"Spanne {m['laenge']:.2f} mm, {m['flaeche']:.2f} mm2 "
                    f"(Breite {m['flaeche'] / m['laenge']:.2f} mm) bei ({m['x']:.1f}, {m['y']:.1f})"
                )
        if e["voxel_ungestuetzt"]["orte"]:
            orte = np.array(e["voxel_ungestuetzt"]["orte"])
            print(f"  ungestützte Voxel: z {_histogramm(orte[:, 2], Z_KANTEN)}")
            print(f"  ungestützte Voxel, x: {_histogramm(orte[:, 0], X_KANTEN)}")

        for stufe in ("fertig", "roh"):
            st = e["stufen"][stufe]["duenn"][str(dmin)]["stellen"]
            if not st:
                continue
            a = np.array([s["flaeche"] for s in st])
            dk = np.array([s["dicke"] for s in st])
            z = np.array([s["z"] for s in st])
            x = np.array([s["x"] for s in st])
            oben = np.array([s["oben"] for s in st])
            unten = np.array([s["unten"] for s in st])
            cad = np.array([s["abstand_cad"] for s in st])
            aus = np.array([s["abstand_auswahl"] for s in st])
            zone = np.array([s["schutzzone"] for s in st])
            vr = np.array([s["voxelrest"] for s in st])
            ges = a.sum()
            print(f"\nT3 Stellen unter {dmin} mm, Stufe {stufe}: {len(st)} Stellen, {ges:.0f} mm2")
            print(f"  örtliche Dicke (Stellen):      {_histogramm(dk, D_KANTEN)}")
            gew = np.histogram(dk, bins=[0, 0.5, 1, 1.5, 2, 2.5, 2.75, 3, 10], weights=a)[0] / ges
            print("  örtliche Dicke (Flächenanteil): " + " | ".join(f"{v:.1%}" for v in gew))
            print(
                f"  z (Stellen):  {_histogramm(z, [0, 1, 10, 20, 30, 40, 50, 60, 65, 70, 74, 76])}"
            )
            print(f"  x (Stellen):  {_histogramm(x, X_KANTEN)}")
            klassen = {
                "Deckfläche (darüber <10 % Material)": oben < 0.1,
                "Unterseite (darunter <10 % Material)": (unten < 0.1) & ~(oben < 0.1),
                "Wand/Steg (darüber und darunter >=10 %)": (oben >= 0.1) & (unten >= 0.1),
            }
            for name, maske in klassen.items():
                print(f"  {name}: {maske.sum()} Stellen, {a[maske].sum() / ges:.1%} der Fläche")
            for name, maske in {
                "an der CAD-Haut (<= 0,5 mm)": cad <= 0.5,
                "in/an der Schutzzone (+-1 Voxel)": zone,
                "<= 5 mm von Lager/Kraft": aus <= 5.0,
                "unterste/oberste 1 mm": (z - e["netz_bounds"][0][2] < 1.0)
                | (e["netz_bounds"][1][2] - z < 1.0),
                "über Voxelrest 3 mm (+-1 Voxel)": vr,
            }.items():
                print(f"  {name}: {maske.sum()} Stellen, {a[maske].sum() / ges:.1%} der Fläche")
            groesste = sorted(st, key=lambda s: -s["flaeche"])[:12]
            print(
                "  größte Stellen: Schicht z | x y | Fläche | Dicke | über/unter | CAD | "
                "Auswahl | Zone | Voxelrest"
            )
            for s in groesste:
                print(
                    f"   {s['schicht']:4d} {s['z']:6.2f} | {s['x']:6.1f} {s['y']:5.1f} | "
                    f"{s['flaeche']:5.1f} | {s['dicke']:.2f} | {s['oben']:.2f}/{s['unten']:.2f} | "
                    f"{s['abstand_cad']:.2f} | "
                    f"{s['abstand_auswahl']:.1f} | {s['schutzzone']} | {s['voxelrest']}"
                )
        print("\nSkizzen:")
        print("\n\n".join(e["skizzen"]))
    return 0


def _ziffern(feld: np.ndarray, gitter, iy: int, x0: int, x1: int, z0: int, z1: int) -> str:
    """Dichte als Ziffer 0..9 (Wert * 10, abgeschnitten) im Schnitt y = const."""
    o = gitter.ursprung_mm
    h = gitter.h_mm
    zeilen = []
    for k in range(z1 - 1, z0 - 1, -1):
        zeile = "".join(str(min(9, int(feld[k, iy, i] * 10))) for i in range(x0, x1))
        zeilen.append(f"{o[2] + (k + 0.5) * h:6.1f} |{zeile}|")
    zeilen.append(f"        x {o[0] + (x0 + 0.5) * h:.1f} .. {o[0] + (x1 - 0.5) * h:.1f}")
    return "\n".join(zeilen)


def kette(args: argparse.Namespace) -> int:
    """Entwurfskette aus dem Checkpoint: Projektion (vor) gegen Überhangfilter (nach)."""
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.optimize.lauf import baue_entwurfskette
    from strukturoptimierer.optimize.schleife import Konstanten
    from strukturoptimierer.projekt import _lies
    from strukturoptimierer.report.ausgabe import lies_dichtefeld

    gemessen = json.loads((args.ordner / f"{args.name}.json").read_text(encoding="utf-8"))
    schwelle = float(gemessen["schwelle"])
    konfiguration = _lies(args.lauf / "konfig.yaml")
    aufgabe = baue_aufgabe(konfiguration, bettflaeche=None).aufgabe
    dichte, gitter = lies_dichtefeld(args.lauf / "ergebnis" / "dichtefeld.npz")
    stand = np.load(args.lauf / "ergebnis" / "checkpoint.npz")
    x = stand["x"]
    iteration = int(stand["iteration"])
    k = Konstanten()
    beste = None
    for it in (iteration - 1, iteration):
        kt = baue_entwurfskette(aufgabe, beta_start=k.beta(it))
        voll = kt.forward(x)
        abw = float(np.max(np.abs(voll - dichte)))
        print(f"Kette mit beta({it}) = {k.beta(it):g}: max |Kette - Dichtefeld| = {abw:.3e}")
        if beste is None or abw < beste[0]:
            beste = (abw, kt)
    assert beste is not None
    kt = beste[1]
    aktiv = np.asarray(aufgabe.zonen.aktiv, dtype=bool)
    form = (gitter.nelz, gitter.nely, gitter.nelx)

    def voll_aus(aktivwerte: np.ndarray) -> np.ndarray:
        f = np.array(dichte, dtype=np.float64)
        f[aktiv] = aktivwerte
        return f.reshape(form)

    rho = voll_aus(kt._zwischenwerte[2])  # nach der Projektion
    xi = voll_aus(kt._zwischenwerte[3])  # nach dem Überhangfilter
    print(
        f"Elemente mit xi < rho - 0,5 (vom Überhangfilter entfernt): {int(np.sum(xi < rho - 0.5))}"
    )
    print(
        f"Elemente mit rho >= s und xi < s (s = {schwelle:.4f}): "
        f"{int(np.sum((rho >= schwelle) & (xi < schwelle)))}"
    )

    h = gitter.h_mm
    winkel = gemessen["drucker"]["winkel"]
    erg: dict[str, Any] = {}
    for name, feld in (("rho", rho), ("xi", xi)):
        fest = feld >= schwelle
        vox = _voxel_oeffnung(fest, h, DICKEN_MM)
        unge = _voxel_ungestuetzt(fest, winkel)
        erg[name] = {
            str(d): {
                "anteil": s["anteil"],
                "flaeche": s["flaeche_mm2"],
                "stellen": len(s["stellen"]),
            }
            for d, s in vox.items()
        }
        erg[name]["ungestuetzt"] = int(unge.sum())
        erg[name]["_rest3"] = vox[gemessen["drucker"]["dmin"]]["rest_voxel"] > 0
        print(
            f"{name}: Öffnung "
            + ", ".join(
                f"{d}: {s['anteil']:.3%}/{s['stellen']}"
                for d, s in erg[name].items()
                if not d.startswith("_") and d != "ungestuetzt"
            )
            + f"; ungestützte Voxel (45°, ohne Brücke) {erg[name]['ungestuetzt']}"
        )
    nur_xi = erg["xi"]["_rest3"] & ~erg["rho"]["_rest3"]
    beide = erg["xi"]["_rest3"] & erg["rho"]["_rest3"]
    print(
        f"Voxel mit Rest (3 mm): in xi {int(erg['xi']['_rest3'].sum())}, in rho "
        f"{int(erg['rho']['_rest3'].sum())}, in beiden {int(beide.sum())}, "
        f"nur in xi {int(nur_xi.sum())}"
    )
    # Wie grau sind die zu dünnen Voxel? Gefilterter Wert (vor der Projektion)
    # und gedruckte Dichte, verglichen mit allem Material über der Schwelle.
    gef = voll_aus(kt._zwischenwerte[1])
    material = (xi >= schwelle) & aktiv.reshape(form)
    rest = erg["xi"]["_rest3"] & material
    kanten = [0.0, 0.5, 0.55, 0.6, 0.7, 0.8, 0.9, 1.01]
    for name, maske in (("zu dünn (Rest 3 mm)", rest), ("alles aktive Material", material)):
        hx = np.histogram(xi[maske], bins=kanten)[0] / max(1, int(maske.sum()))
        hg = np.histogram(gef[maske], bins=kanten)[0] / max(1, int(maske.sum()))
        print(
            f"{name}, n = {int(maske.sum())}: xi "
            + " ".join(
                f"[{a:g},{b:g}) {v:.1%}"
                for a, b, v in zip(kanten[:-1], kanten[1:], hx, strict=True)
            )
        )
        print(
            "    gefiltert "
            + " ".join(
                f"[{a:g},{b:g}) {v:.1%}"
                for a, b, v in zip(kanten[:-1], kanten[1:], hg, strict=True)
            )
        )
    # Ort der Brückenmeldung des Produktnetzes.
    for m in gemessen["stufen"]["fertig"]["bruecken"]["meldungen"]:
        o = gitter.ursprung_mm
        ix = int((m["x"] - o[0]) / h)
        iy = int((m["y"] - o[1]) / h)
        iz = int((m["z"] - o[2]) / h)
        x0, x1 = max(0, ix - 15), min(gitter.nelx, ix + 16)
        z0, z1 = max(0, iz - 6), min(gitter.nelz, iz + 7)
        for name, feld in (
            ("gefiltert (vor der Projektion)", gef),
            ("rho (vor Überhangfilter)", rho),
            ("xi (nach)", xi),
        ):
            print(f"\n{name}, y-Index {iy}, Meldung bei x {m['x']:.1f} z {m['z']:.2f}:")
            print(_ziffern(feld, gitter, iy, x0, x1, z0, z1))
        print(f"\nxi in der Schicht z-Index {iz} und darunter, x {x0}..{x1}, alle y (Ziffern):")
        for kk in (iz + 1, iz, iz - 1):
            print(f" z = {o[2] + (kk + 0.5) * h:.1f}")
            for j in range(gitter.nely - 1, -1, -1):
                print("   " + "".join(str(min(9, int(xi[kk, j, i] * 10))) for i in range(x0, x1)))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    m = unter.add_parser("messe")
    m.add_argument("--lauf", type=Path, required=True, help="Laufordner mit konfig.yaml, ergebnis")
    m.add_argument("--name", required=True)
    m.add_argument("--ordner", type=Path, required=True)
    a = unter.add_parser("auswerten")
    a.add_argument("--ordner", type=Path, required=True)
    k = unter.add_parser("kette")
    k.add_argument("--lauf", type=Path, required=True)
    k.add_argument("--name", required=True)
    k.add_argument("--ordner", type=Path, required=True)
    args = parser.parse_args()
    if args.befehl == "messe":
        return messe(args)
    if args.befehl == "kette":
        return kette(args)
    return auswerten(args)


if __name__ == "__main__":
    raise SystemExit(main())
