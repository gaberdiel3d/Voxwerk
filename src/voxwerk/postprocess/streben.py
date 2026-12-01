# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Streben unter Startinseln (Nutzerentscheidungen 01.12.2026, Konzept „Nachbearbeitung“).

**Warum.** Am Fontblock (lauf_002 bis lauf_004) hingen nach dem Glätten 25 bis 35 Startinseln in der
Luft: Gebiete einer Druckschicht, die die Schicht darunter nirgends berühren. Ein Slicer braucht
dort Stützmaterial, auch im Modus „Ohne Stützen“. Liegt im Kegel des Überhangwinkels darunter
Bauteilmaterial, bekommt die Insel eine Strebe aus Bauteilmaterial; zum Bett nie -- das wäre
Stützmaterial, das man nicht mehr entfernen kann.

**Ablauf** (der Projektablauf ruft die Teile, `projekt._streben_nachoptimieren`):

1. `startinseln_am_netz`: Inseln am Netz in Druckschichten wie im Slicer (Rand h_s · tan θ), auf
   das Voxelgitter zurückgeführt. Die Suche auf Voxellagen übersah kleine Inseln des Netzes.
2. `plane_streben`: je Insel, **von unten nach oben**, das nächste Material im Kegel des
   Überhangwinkels -- auch eine schon geplante Strebe (Verzweigung). Querschnitt Mindestdicke plus
   `STREBE_ZUSCHLAG_VOXEL`; der ganze Querschnitt muss am Ziel auf getragenem Grund stehen.
3. `zeichne_streben`: die Streben als Stäbe in ein Feld, an beiden Enden um einen Radius verlängert.
   Der Projektablauf setzt sie als **Startwert** in den Entwurf und optimiert nach; der Optimierer
   formt sie (organisch, mit dem Kraftfluss) und hält die Masse im Ziel.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import ndimage

from voxwerk.core import Gitter

STREBE_ZUSCHLAG_VOXEL = 1
"""Streben sind um so viele Voxelkanten dicker als die Mindestdicke (Nutzer, 01.12.2026: „immer
größer als der Mindestdurchmesser“). Ersetzt die doppelte Dicke langer Streben. [A]"""


@dataclass(frozen=True)
class Strebe:
    """Eine Strebe von einer Startinsel zum Material darunter."""

    schicht: int
    """Voxellage der Startinsel."""
    ort_mm: tuple[float, float, float]
    """Mitte der Startinsel (Druckkoordinaten)."""
    laenge_mm: float
    durchmesser_mm: float
    oben: tuple[float, float, float]
    """Oberes Ende der Mittellinie (Lage, y, x) in Voxeln: der Inselpunkt in der Insellage."""
    unten: tuple[float, float, float]
    """Unteres Ende der Mittellinie (Lage, y, x) in Voxeln, eine Lage über dem tragenden
    Material."""


@dataclass(frozen=True)
class Strebenbefund:
    """Was die Planung der Streben ergab."""

    streben: tuple[Strebe, ...]
    ueber_dem_bett: int
    """Startinseln ohne Material im Kegel darunter: Sie brauchen eine Stütze im Slicer."""
    blockiert: int
    """Startinseln, deren Strebe durch einen leeren Bereich ginge: ebenfalls Stütze im Slicer."""

    @property
    def fuer_den_slicer(self) -> int:
        """Startinseln, die eine Stütze im Slicer brauchen."""
        return self.ueber_dem_bett + self.blockiert


def _pruefe(winkel_grad: float, d_min_mm: float) -> None:
    if not (0.0 < winkel_grad < 90.0):
        raise ValueError(
            "Der Überhangwinkel für die Streben muss zwischen 0 und 90 Grad liegen "
            f"(ausschließlich), angegeben ist {winkel_grad}."
        )
    if not (math.isfinite(d_min_mm) and d_min_mm > 0.0):
        raise ValueError(
            f"Die Mindestdicke für die Streben muss positiv sein, angegeben ist {d_min_mm}."
        )


def _scheibe(radius: float) -> np.ndarray:
    r = math.ceil(radius)
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    return yy**2 + xx**2 <= radius**2 + 1e-9


def voxelinseln(b: np.ndarray, winkel_grad: float) -> list[tuple[int, np.ndarray]]:
    """Startinseln auf den Voxellagen eines geschwellten Feldes `b` (nz, ny, nx).

    Insel: zusammenhängendes Gebiet (8er-Nachbarschaft) der Lage k ohne Material der Lage k-1 in der
    Reichweite ⌈tan θ⌉ Voxel (Quadrat, also auch diagonal; mindestens ein Voxel). Nur für Felder
    ohne Netz; der Projektablauf sucht am Netz (`startinseln_am_netz`).
    """
    nz = b.shape[0]
    belegt = b.reshape(nz, -1).any(axis=1)
    if not belegt.any():
        return []
    bett = int(np.argmax(belegt))
    r = max(1, math.ceil(math.tan(math.radians(winkel_grad)) - 1e-9))
    quadrat = np.ones((2 * r + 1, 2 * r + 1), dtype=bool)
    inseln = []
    for k in range(bett + 1, nz):
        if not b[k].any():
            continue
        marken, anzahl = ndimage.label(b[k], structure=np.ones((3, 3), bool))
        getragen = set(
            np.unique(marken[ndimage.binary_dilation(b[k - 1], structure=quadrat) & b[k]]).tolist()
        )
        inseln.extend((k, marken == m) for m in range(1, anzahl + 1) if m not in getragen)
    return inseln


def startinseln_am_netz(
    netz, gitter: Gitter, schichthoehe_mm: float, winkel_grad: float
) -> list[tuple[int, np.ndarray]]:
    """Startinseln am Netz, Schicht für Schicht in Druckschichthöhe, wie im Slicer.

    Eine Insel ist ein Gebiet eines Schnitts, das den Schnitt darunter, um h_s · tan θ erweitert,
    nicht berührt (Konzept, „Prüfung am Netz wie im Slicer“: ungestützte Fläche). Die unterste
    Schicht liegt auf dem Bett. Zurück kommen (Voxellage, Maske der Lage): die Voxel, deren Mitte in
    der um eine halbe Voxelkante erweiterten Insel liegt, sonst der Voxel unter dem
    Inselschwerpunkt.
    """
    from shapely import affinity, contains_xy
    from shapely.ops import unary_union

    from voxwerk.manufacturing.mindestdurchmesser import schichtschnitte

    h = gitter.h_mm
    rand = schichthoehe_mm * math.tan(math.radians(winkel_grad))
    schichten = {}
    for i, z, polygone, m in schichtschnitte(netz, schichthoehe_mm):
        teile = [
            affinity.affine_transform(p, [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 3], m[1, 3]])
            for p in polygone
        ]
        schichten[i] = (z, unary_union(teile).buffer(0))
    ux, uy, uz = gitter.ursprung_mm
    xs = ux + (np.arange(gitter.nelx) + 0.5) * h
    ys = uy + (np.arange(gitter.nely) + 0.5) * h
    gx, gy = np.meshgrid(xs, ys)
    inseln = []
    # Über die Schichtnummer: Leere Schichten fehlen in der Liste, und was über einer leeren
    # Schicht liegt, steht in der Luft.
    for i in sorted(schichten):
        if i == min(schichten):
            continue  # die unterste Schicht liegt auf dem Bett
        z, oben = schichten[i]
        stuetze = schichten[i - 1][1].buffer(rand) if i - 1 in schichten else None
        for teil in getattr(oben, "geoms", [oben]):
            if teil.is_empty or teil.area <= 0.0:
                continue
            if stuetze is not None and teil.intersects(stuetze):
                continue
            k = int(math.floor((z - uz) / h))
            if not 0 <= k < gitter.nelz:
                continue
            maske = contains_xy(teil.buffer(0.5 * h), gx, gy)
            if not maske.any():
                c = teil.centroid
                iy = int(np.clip(math.floor((c.y - uy) / h), 0, gitter.nely - 1))
                ix = int(np.clip(math.floor((c.x - ux) / h), 0, gitter.nelx - 1))
                maske[iy, ix] = True
            inseln.append((k, maske))
    return inseln


def _suche_ziel(b, getragen, k, bett, abstand, tan, scheibe, reichweite):
    """Das Ziel (Lage, y, x) einer Strebe von der Insel in Lage k, oder `None` (nur Bett).

    In Lage j zählt eine Stelle im Kegel (Abstand zur Insel höchstens (k - j - 1) tan θ; die
    Mittellinie erreicht das Ziel in Lage j + 1), an der der ganze Strebenquerschnitt (`scheibe`)
    auf dem um die Reichweite erweiterten Material von Lage j steht. Von oben nach unten; in der
    ersten Lage mit Treffer der Punkt mit dem kleinsten Abstand zur Insel.

    Prüfung durch Codex (01.12.2026): Die Reichweite ist **rund** (Scheibe h · tan θ, nicht ein
    Quadrat, das diagonal √2-mal so weit reicht), und der Fuß steht nur auf **getragenem**
    Material -- mit dem Bett verbunden; eine selbst schwebende Platte zählt nicht.
    """
    for j in range(k - 2, bett - 1, -1):
        im_kegel = abstand <= (k - j - 1) * tan + 1e-9
        if not (b[j] & im_kegel).any():
            continue
        grund = ndimage.binary_dilation(getragen[j], structure=reichweite)
        traegt = ndimage.binary_erosion(grund, structure=scheibe) & getragen[j] & im_kegel
        if traegt.any():
            ty, tx = np.unravel_index(np.argmin(np.where(traegt, abstand, np.inf)), abstand.shape)
            return j, int(ty), int(tx)
    return None


def _stab(
    form, a: np.ndarray, b: np.ndarray, radius: float, radius_a: float | None = None
) -> np.ndarray:
    """Zellen mit Abstand höchstens r(t) (Voxel) von der Strecke a-b (Lage, y, x).

    r(t) geht linear von `radius_a` am Ende a zu `radius` am Ende b (Kegel); ohne `radius_a` ein
    Zylinder mit `radius`.
    """
    ra = radius if radius_a is None else radius_a
    groesster = max(radius, ra)
    zellen = np.zeros(form, dtype=bool)
    lo = np.maximum(np.floor(np.minimum(a, b) - groesster).astype(int), 0)
    hi = np.minimum(np.ceil(np.maximum(a, b) + groesster).astype(int) + 1, form)
    zz, yy, xx = np.mgrid[lo[0] : hi[0], lo[1] : hi[1], lo[2] : hi[2]]
    p = np.stack([zz, yy, xx], axis=-1).astype(np.float64)
    d = b - a
    t = (
        np.clip((p - a) @ d / float(d @ d), 0.0, 1.0)
        if float(d @ d) > 0
        else np.zeros(p.shape[:-1])
    )
    naechster = a + t[..., None] * d
    zellen[lo[0] : hi[0], lo[1] : hi[1], lo[2] : hi[2]] = (
        np.linalg.norm(p - naechster, axis=-1) <= ra + (radius - ra) * t + 1e-9
    )
    return zellen


def plane_streben(
    feld: np.ndarray,
    gitter: Gitter,
    schwelle: float,
    leer: np.ndarray,
    winkel_grad: float,
    d_min_mm: float,
    inseln: list[tuple[int, np.ndarray]] | None = None,
    zeichendurchmesser_mm: float | None = None,
) -> Strebenbefund:
    """Die Streben für die Startinseln, von unten nach oben; Regel im Modulkopf.

    Args:
        feld: Das geglättete Dichtefeld, Form (nel,); Material ist `feld > schwelle`.
        gitter: Das Voxelgitter (Druckkoordinaten, z = Druckrichtung).
        schwelle: Die Schwelle des Netzes.
        leer: Leere Elemente (nel,): Dort entsteht keine Strebe.
        winkel_grad: Der wirksame Überhangwinkel ab der Druckrichtung.
        d_min_mm: Die wirksame Mindestdicke.
        inseln: Die Startinseln als (Voxellage, Maske); ohne Angabe die der Voxellagen
            (`voxelinseln`).
        zeichendurchmesser_mm: Mit diesem Durchmesser wird die Strebe gezeichnet (größer als der
            Nenndurchmesser, damit nach der Glättung genug bleibt, `zeichenradius`). Fuß- und
            Hindernisprüfung rechnen damit (Prüfung durch Codex, 01.12.2026). Ohne Angabe der
            Nenndurchmesser.

    Raises:
        ValueError: bei unsinnigem Winkel oder unsinniger Mindestdicke.
    """
    _pruefe(winkel_grad, d_min_mm)
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    b = np.asarray(feld, dtype=np.float64).reshape(form) > schwelle
    leer3 = np.asarray(leer, dtype=bool).reshape(form)
    nz, ny, nx = form
    h = gitter.h_mm
    tan = math.tan(math.radians(winkel_grad))
    reichweite = _scheibe(max(1.0, tan))
    if inseln is None:
        inseln = voxelinseln(b, winkel_grad)
    belegt = b.reshape(nz, -1).any(axis=1)
    if not belegt.any() or not inseln:
        return Strebenbefund((), 0, 0)
    bett = int(np.argmax(belegt))
    # Getragen: Material, das (26er-Nachbarschaft) mit der Bettlage zusammenhängt.
    marken, _ = ndimage.label(b, structure=np.ones((3, 3, 3), bool))
    am_bett = np.unique(marken[bett][marken[bett] > 0])
    getragen = np.isin(marken, am_bett)
    durchmesser = d_min_mm + STREBE_ZUSCHLAG_VOXEL * h
    # Fuß: Der **fertige** Querschnitt muss auf getragenem Grund stehen (Nutzer, 01.12.2026: mit dem
    # gezeichneten, dickeren Querschnitt bekamen am Fontblock nur 18 statt 29 Inseln eine Strebe).
    # Hindernisse: der fertige Querschnitt auf der so weit wie gezeichnet verlängerten Achse.
    radius = 0.5 * durchmesser / h
    scheibe = _scheibe(radius)
    r_zeichnen = 0.5 * (zeichendurchmesser_mm or durchmesser) / h
    mitten = gitter.elementmittelpunkte().reshape(nz, ny, nx, 3)

    streben: list[Strebe] = []
    ueber_bett = blockiert = 0
    # **Von unten nach oben**: Eine geplante Strebe ist für die Inseln darüber Material
    # (Verzweigung, Nutzer 01.12.2026). Keine Insel wird übersprungen, auch wenn in der Voxellage
    # darunter Material liegt: Inseln des Netzes sitzen oft genau dort; dann findet die Suche das
    # Material sofort, und die Verbindung wird kurz und kräftig.
    for k, insel in sorted(inseln, key=lambda e: e[0]):
        if k <= bett:
            continue
        abstand, naechste = ndimage.distance_transform_edt(~insel, return_indices=True)
        ziel = _suche_ziel(b, getragen, k, bett, abstand, tan, scheibe, reichweite)
        if ziel is None:
            ueber_bett += 1
            continue
        j, ty, tx = ziel
        qy, qx = int(naechste[0, ty, tx]), int(naechste[1, ty, tx])
        oben = np.array([k, qy, qx], dtype=np.float64)
        unten = np.array([j + 1, ty, tx], dtype=np.float64)
        # Hindernisse: Der **fertige** Querschnitt muss auf der ganzen, verlängerten Achse frei sein
        # -- das ist die Verbindung. Der dicker gezeichnete Rand darf an leeren Zellen abgeschnitten
        # werden (`zeichne_streben`); mit ihm geprüft blieben am Fontblock 14 statt 3 Inseln übrig,
        # weil er an der Außenwand über die Hülle des Bauteils ragte.
        achse = oben - unten
        u = achse / float(np.linalg.norm(achse)) if np.linalg.norm(achse) > 0 else np.zeros(3)
        pruef = _stab(form, unten - u * r_zeichnen, oben + u * r_zeichnen, radius)
        if (pruef & leer3).any():
            blockiert += 1
            continue
        # Als Material für die folgenden Inseln (Verzweigung) dieselbe Geometrie, die auch geprüft
        # wird: der fertige Querschnitt auf der verlängerten Achse (Prüfung durch Codex).
        zellen = pruef & ~leer3
        b |= zellen
        getragen |= zellen
        iy, ix = np.argwhere(insel).mean(axis=0)
        ort = mitten[k, int(round(iy)), int(round(ix))]
        streben.append(
            Strebe(
                schicht=k,
                ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
                laenge_mm=float(np.linalg.norm((oben - unten) * h)) + h,
                durchmesser_mm=durchmesser,
                oben=(float(k), float(qy), float(qx)),
                unten=(float(j + 1), float(ty), float(tx)),
            )
        )
    return Strebenbefund(tuple(streben), ueber_bett, blockiert)


def zeichenradius(r_ziel: float, sigma: float, schwelle: float) -> float:
    """Radius (Voxel), mit dem ein Stab ins **ungeglättete** Feld gezeichnet wird, damit er nach der
    Gauß-Glättung (`sigma` Voxel) bei `schwelle` den Radius `r_ziel` hat.

    Gemessen an einem langen Stab (2D-Querschnitt, Gauß in der Ebene; entlang der Achse ändert die
    Glättung einen langen Stab nicht). Bisektion auf 0,01 Voxel. Am fertigen Netz prüft das die
    Strebenprobe (`spikes/strebenprobe.py`).
    """
    if sigma <= 0.0:
        return r_ziel
    n = int(math.ceil(r_ziel + 6.0 * sigma)) + 2
    yy, xx = np.mgrid[-n : n + 1, -n : n + 1].astype(np.float64)
    entfernung = np.hypot(yy, xx)

    def iso_radius(r: float) -> float:
        glatt = ndimage.gaussian_filter((entfernung <= r).astype(np.float64), sigma)[n, n:]
        ueber = np.flatnonzero(glatt >= schwelle)
        if ueber.size == 0:
            return 0.0
        i = int(ueber[-1])
        if i + 1 >= glatt.size:
            return float(i)
        return float(i + (glatt[i] - schwelle) / (glatt[i] - glatt[i + 1]))

    unten, oben = r_ziel, r_ziel + 6.0 * sigma
    while oben - unten > 0.01:
        mitte = 0.5 * (unten + oben)
        if iso_radius(mitte) < r_ziel:
            unten = mitte
        else:
            oben = mitte
    return oben


def zeichne_streben(
    feld: np.ndarray,
    gitter: Gitter,
    streben: tuple[Strebe, ...],
    leer: np.ndarray,
    durchmesser_mm: float,
    kegel: float = 0.0,
) -> np.ndarray:
    """Die Streben als Stäbe mit `durchmesser_mm` ins Feld zeichnen (Wert 1), Form (nel,).

    `kegel`: Zunahme des Durchmessers nach unten je mm Strebenlänge (Nutzer, 01.12.2026: unten
    dicker, damit die Strebe stabil druckt und gut anbindet; `STREBE_KEGEL`). Oben an der Insel gilt
    `durchmesser_mm`.

    Jede Mittellinie wird an beiden Enden entlang der Achse um einen Radius verlängert -- oben in
    den Körper über der Insel, unten ins tragende Material; die Neigung bleibt. Leere Elemente
    bleiben, wie sie sind.
    """
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    neu = np.asarray(feld, dtype=np.float64).reshape(form).copy()
    leer3 = np.asarray(leer, dtype=bool).reshape(form)
    h = gitter.h_mm
    radius = 0.5 * durchmesser_mm / h
    for strebe in streben:
        a = np.array(strebe.unten, dtype=np.float64)
        b = np.array(strebe.oben, dtype=np.float64)
        laenge = float(np.linalg.norm(b - a))
        u = (b - a) / laenge if laenge > 0.0 else np.array([1.0, 0.0, 0.0])
        a_ende, b_ende = a - u * radius, b + u * radius
        unten_r = radius + 0.5 * kegel * float(np.linalg.norm(b_ende - a_ende))
        zellen = _stab(form, a_ende, b_ende, radius, radius_a=unten_r) & ~leer3
        neu[zellen] = np.maximum(neu[zellen], 1.0)
    return neu.ravel()


def strebensaetze(
    streben: tuple[Strebe, ...], runden: int, iterationen: int, fuer_den_slicer: int
) -> list[str]:
    """Die Sätze für Bericht und Meldungen; `iterationen` ist die Summe über alle Runden."""
    saetze: list[str] = []
    if streben:
        laengen = [s.laenge_mm for s in streben]
        saetze.append(
            f"{len(streben)} Streben unter Startinseln (Länge {min(laengen):.1f} bis "
            f"{max(laengen):.1f} mm) in {runden} Runden eingesetzt und insgesamt {iterationen} "
            "Iterationen nachoptimiert; die Masse bleibt im Ziel."
        )
    if fuer_den_slicer:
        saetze.append(
            f"{fuer_den_slicer} Startinseln ohne Material darunter (oder mit einem leeren "
            "Bereich im Weg) brauchen eine Stütze im Slicer."
        )
    return saetze


STREBE_RASTERZUSCHLAG_VOXEL = 1
"""Zum kalibrierten Zeichendurchmesser (`zeichenradius`) kommt so viel dazu, bevor der Kern
gezeichnet wird. Die ebene Rechnung kennt weder die Treppen der Scheibe auf dem Raster noch das
Schrumpfen durch Taubin. Gemessen (`spikes/strebenprobe.py`, Glättung 1,5 Voxel, 10 Taubin-Schritte,
h = 0,65 mm, Ziel 2,6 mm, kleinster Inkreis über senkrecht, 45 Grad und diagonal in drei
Rasterlagen): gezeichnet 2,60 -> 1,02 mm, 2,91 (nur kalibriert) -> 1,80 mm, 3,60 -> 2,67 mm. [A] für
andere Glättungen."""

STREBE_KEGEL = 0.1
"""Zunahme des Strebendurchmessers nach unten je mm Länge (Nutzer, 01.12.2026: unten dicker, wie
Baumstützen im Slicer; rund 3 Grad je Seite). [A]"""

STREBEN_NACHITERATIONEN = 40
"""So viele Iterationen rechnet die Nachoptimierung je Runde (Konzept, „Streben unter
Startinseln“). 25 reichten am Fontblock nicht: Die Änderung lag bis zuletzt an der
Bewegungsgrenze. [A]"""

STREBEN_RUNDEN = 3
"""Höchstens so oft: Inseln am Netz suchen, Streben einsetzen, nachoptimieren. [A]"""


def aufgabe_mit_streben(aufgabe, kern: np.ndarray):
    """Die Aufgabe der Nachoptimierung: Strebenkern fest, **Gesamtmasse gleich**.

    Konzept („Streben unter Startinseln“, Nutzer 01.12.2026): Der dünne Kern jeder Strebe wird fest
    (Dichte 1, keine Entwurfsvariable), damit der Optimierer ihn nicht wieder abbaut; die Hülle
    darum bleibt frei. Feste Zellen zählen nicht zum Massenziel des Entwurfsraums, sondern kommen
    dazu; damit die Masse des Bauteils gleich bleibt, sinkt das Massenziel der übrigen
    Entwurfszellen um die Masse der neuen festen Zellen. Leere Zellen bleiben leer, feste fest.

    Returns:
        Die neue Aufgabe und je bisheriger Entwurfsvariable, ob sie Entwurfsvariable bleibt
        (`x_neu = x_alt[behalten]`).

    Raises:
        ValueError: wenn das Massenziel der übrigen Zellen dadurch außerhalb des erlaubten
            Bereichs der Gewichtsreduktion fiele.
    """
    from dataclasses import replace

    from voxwerk.core import Zielvorgabe, Zonen

    m = np.asarray(kern, dtype=bool).ravel()
    zonen = aufgabe.zonen
    if m.size != zonen.nel:
        raise ValueError(f"Die Strebenmaske hat {m.size} Werte, das Gitter {zonen.nel} Elemente.")
    neu_fest = m & zonen.aktiv
    behalten = ~neu_fest[zonen.aktiv]
    neue_zonen = Zonen(aktiv=zonen.aktiv & ~neu_fest, fest=zonen.fest | neu_fest, leer=zonen.leer)
    vorher = replace(aufgabe, zonen=neue_zonen)
    ziel_t = aufgabe.zielmasse_t() - aufgabe.material.masse_t(
        int(neu_fest.sum()) * aufgabe.gitter.elementvolumen_mm3
    )
    anteil = ziel_t / vorher.entwurfsraum_masse_t()
    try:
        ziel = Zielvorgabe(100.0 * (1.0 - anteil))
    except ValueError as fehler:
        raise ValueError(
            f"Die Streben ({int(neu_fest.sum())} Zellen) brauchen zu viel Material: Für die "
            f"übrigen Entwurfszellen bliebe ein Anteil von {anteil:.1%}. {fehler}"
        ) from fehler
    return replace(vorher, ziel=ziel), behalten
