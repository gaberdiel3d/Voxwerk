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
3. `zeichne_kern`: der feste Kern, unten dicker als oben (`kerndurchmesser`), oben geradeaus bis ins
   Bauteil. `zeichne_streben`: die freie Hülle, an beiden Enden um einen Radius verlängert.
   Der Projektablauf setzt sie als **Startwert** in den Entwurf und optimiert nach; der Optimierer
   formt die Hülle (organisch, mit dem Kraftfluss) und hält die Masse im Ziel.
"""

from __future__ import annotations

import heapq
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
    traeger: int | None = None
    """Steht der Fuß auf einer früher geplanten Strebe (Verzweigung), deren Nummer; sonst None.
    Ein Ast endet am Fuß ohne Verlängerung und wird unten nicht dicker als der Stamm dort (Nutzer,
    01.12.2026: sonst Knoten und Ansätze, die auf der anderen Seite des Stamms herauskommen)."""
    oben_verlaengert: bool = True
    """Oben senkrecht um einen Radius in den Körper verlängert. Nicht beim gemeinsamen Stamm zweier
    Inseln: Sein oberes Ende ist der Verzweigungspunkt in der Luft, darüber gehört nichts hin."""


@dataclass(frozen=True)
class Strebenbefund:
    """Was die Planung der Streben ergab."""

    streben: tuple[Strebe, ...]
    ueber_dem_bett: int
    """Startinseln ohne Material im Kegel darunter: Sie brauchen eine Stütze im Slicer."""
    blockiert: int
    """Startinseln, deren Strebe durch einen leeren Bereich ginge: ebenfalls Stütze im Slicer."""
    abgelehnt: tuple[tuple[str, tuple[float, float, float]], ...] = ()
    """Je abgelehnter Insel der Grund und der Ort (Druckkoordinaten): `kein_material` (nichts im
    Kegel), `nicht_getragen` (Material im Kegel, aber nicht mit dem Bett verbunden),
    `fuss_zu_schmal` (getragen, aber der Querschnitt steht nirgends ganz darauf), `hindernis`
    (alle geprüften Füße durch leere Zellen versperrt). Prüfung durch Codex, 01.12.2026."""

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


FUSS_KANDIDATEN = 30
"""So viele Fußpunkte prüft die Planung je Insel, bevor sie „Hindernis“ meldet (Prüfung durch Codex:
bisher wurde nach dem ersten versperrten Fuß aufgegeben). [A]"""


def _suche_ziel(b, getragen, k, bett, abstand, tan, scheibe, reichweite, diagnose=None, frei=None):
    """Die Fußpunkte (Lage, y, x) einer Strebe von der Insel in Lage k, der beste zuerst.

    In Lage j zählt eine Stelle im Kegel (Abstand zur Insel höchstens (k - j - 1) tan θ; die
    Mittellinie erreicht das Ziel in Lage j + 1), an der der ganze Strebenquerschnitt (`scheibe`)
    auf dem um die Reichweite erweiterten Material von Lage j steht. Von oben nach unten; in der
    ersten Lage mit Treffer der Punkt mit dem kleinsten Abstand zur Insel.

    Prüfung durch Codex (01.12.2026): Die Reichweite ist **rund** (Scheibe h · tan θ, nicht ein
    Quadrat, das diagonal √2-mal so weit reicht), und der Fuß steht nur auf **getragenem**
    Material -- mit dem Bett verbunden; eine selbst schwebende Platte zählt nicht.

    Als **Folge**: erst der nächste Punkt der höchsten Lage mit Treffer, dann die weiteren dieser
    Lage nach Abstand, dann die tieferen Lagen. `diagnose` (dict) hält fest, ob Material bzw.
    getragenes Material im Kegel lag.

    `frei` (Lage, y, x): nur Füße, um die der Querschnitt mit einem Voxel Rand frei von leeren
    Zellen ist (Fontblock v12, 02.12.2026: alle 30 geprüften Füße der letzten Insel lagen in einem
    Streifen 1 Voxel neben der Außenwand, der Querschnitt ragte jedes Mal hinein).
    """
    diagnose = {} if diagnose is None else diagnose
    diagnose.update(material=False, getragen=False)
    for j in range(k - 2, bett - 1, -1):
        im_kegel = abstand <= (k - j - 1) * tan + 1e-9
        if not (b[j] & im_kegel).any():
            continue
        diagnose["material"] = True
        if not (getragen[j] & im_kegel).any():
            continue
        diagnose["getragen"] = True
        grund = ndimage.binary_dilation(getragen[j], structure=reichweite)
        traegt = ndimage.binary_erosion(grund, structure=scheibe) & getragen[j] & im_kegel
        if frei is not None:
            traegt &= frei[j] & frei[min(j + 1, frei.shape[0] - 1)]
        if traegt.any():
            stellen = np.flatnonzero(traegt)
            for i in stellen[np.argsort(abstand.ravel()[stellen], kind="stable")]:
                ty, tx = divmod(int(i), abstand.shape[1])
                yield j, ty, tx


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


def bohrungsmaske(
    gitter: Gitter, zylinder: list[tuple[np.ndarray, np.ndarray, float, float]]
) -> np.ndarray:
    """Die Zellen (Lage, y, x), in denen eine Bohrungsdecke liegen kann: die **obere Hälfte**
    geschützter Hohlzylinder (Bohrung und Ring über der Achse).

    `zylinder`: je (Mitte, Achse, Außenradius, Länge) in Druckkoordinaten (mm). Eine Zelle zählt,
    wenn ihr Mittelpunkt höchstens Außenradius + h/2 von der Achse und höchstens Länge/2 + h/2 von
    der Mitte entlang der Achse liegt und der Abstand zur Achse nach oben zeigt (z-Anteil > 0). Die
    Unterseite eines Rings ist ein echter Überhang; eine senkrechte Bohrung hat keine Decke.
    """
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    mitten = gitter.elementmittelpunkte()
    maske = np.zeros(gitter.nel, dtype=bool)
    rand = 0.5 * gitter.h_mm
    for mitte, achse, aussen, laenge in zylinder:
        a = np.asarray(achse, dtype=np.float64)
        a = a / np.linalg.norm(a)
        v = mitten - np.asarray(mitte, dtype=np.float64)
        t = v @ a
        quer = np.linalg.norm(v - np.outer(t, a), axis=1)
        oben = (v - np.outer(t, a))[:, 2] > 1e-9
        maske |= (quer <= aussen + rand) & (np.abs(t) <= 0.5 * laenge + rand) & oben
    return maske.reshape(form)


def ohne_bohrungen(
    inseln: list[tuple[int, np.ndarray]], maske: np.ndarray | None
) -> tuple[list[tuple[int, np.ndarray]], int]:
    """Die Startinseln ohne die in geschützten Bohrungen (Nutzer, 02.12.2026: die Decke einer
    Bohrung überbrückt der Slicer). Eine Insel liegt in einer Bohrung, wenn mindestens die Hälfte
    ihrer Zellen in `maske` (Lage, y, x) liegt. Gibt die übrigen Inseln und die Zahl der
    weggelassenen zurück."""
    if maske is None:
        return list(inseln), 0
    rest = [(k, m) for k, m in inseln if (m & maske[k]).sum() * 2 < m.sum()]
    return rest, len(inseln) - len(rest)


STREBEN_ZUSAMMENFUEHREN = 3.0
"""Zwei Startinseln, deren Ansatzpunkte waagerecht höchstens so viele Strebendurchmesser
auseinanderliegen, bekommen einen gemeinsamen Stamm bis zu einem Verzweigungspunkt im Kegel beider
und von dort je einen Arm (Versuch, Nutzer 02.12.2026: am Fontblock verschmolz die Glättung zwei
fast parallele Streben zu einem breiten Band). [A]"""


STREBE_AST_ABSTAND = 2.0
"""Ein Ast endet, sobald seine Achse der des Stamms auf so viele fertige Strebenradien nahe kommt:
Dort berühren sich die fertigen Querschnitte; die dicker gezeichneten Kerne überlappen schon.
Darunter liefe er als Keil neben dem Stamm her (Fontblock v13: Äste 26 und 28 auf 5,7 und 7,0 mm
näher als zwei Durchmesser am Stamm 22). [A]"""


def _ast_ende(
    oben: np.ndarray,
    unten: np.ndarray,
    stamm_unten: np.ndarray,
    stamm_oben: np.ndarray,
    grenze: float,
    schritte: int = 200,
) -> np.ndarray:
    """Der erste Punkt der Astachse von `oben` nach `unten`, der der Stammachse höchstens `grenze`
    (Voxel) nahe kommt; ohne solchen Punkt `unten`. Die Richtung bleibt, der Ast wird nur kürzer
    und bleibt damit im Kegel."""
    t = np.linspace(0.0, 1.0, schritte + 1)[:, None]
    punkte = oben + t * (unten - oben)
    d = stamm_oben - stamm_unten
    nn = float(d @ d)
    s = np.zeros(len(punkte)) if nn == 0.0 else np.clip((punkte - stamm_unten) @ d / nn, 0.0, 1.0)
    abstand = np.linalg.norm(punkte - (stamm_unten + s[:, None] * d), axis=1)
    nahe = np.flatnonzero(abstand <= grenze)
    return punkte[nahe[0]] if nahe.size else np.asarray(unten, dtype=np.float64)


def _ansatzpunkt(maske: np.ndarray) -> tuple[int, int]:
    """Die Zelle der Maske, die ihrem Schwerpunkt am nächsten liegt."""
    zellen = np.argwhere(maske)
    mitte = zellen.mean(axis=0)
    y, x = zellen[int(np.argmin(((zellen - mitte) ** 2).sum(axis=1)))]
    return int(y), int(x)


def _verzweigung(
    ka: int, pa: tuple[int, int], kb: int, pb: tuple[int, int], tan: float
) -> tuple[int, float, float] | None:
    """Der höchste Punkt (Lage, y, x), den beide Ansatzpunkte im Kegel erreichen.

    Ein Arm von Lage k zu Lage z darf waagerecht höchstens (k - z - 1) · tan θ weit gehen (wie
    die Fußsuche). Auf der Verbindungslinie der beiden Punkte braucht das
    z <= (ka + kb - 2 - d / tan θ) / 2; der Punkt liegt dann in der Mitte des erlaubten Abschnitts.
    """
    d = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
    if d == 0.0 or tan <= 0.0:
        return None
    z = math.floor((ka + kb - 2 - d / tan) / 2.0)
    s_lo = max(0.0, 1.0 - (kb - z - 1) * tan / d)
    s_hi = min(1.0, (ka - z - 1) * tan / d)
    if s_lo > s_hi + 1e-9:
        return None
    s_lo, s_hi = min(s_lo, s_hi), max(s_lo, s_hi)
    s = 0.5 * (s_lo + s_hi)
    return z, pa[0] + s * (pb[0] - pa[0]), pa[1] + s * (pb[1] - pa[1])


def _ansatz(insel: np.ndarray, leer: np.ndarray, radius: float) -> np.ndarray:
    """Wo die Strebe oben ansetzen darf (Maske der Insellage).

    Die Inselzellen, um die der fertige Querschnitt (`radius`, mit einem Voxel Rand) frei von
    leeren Zellen ist. Liegt die ganze Insel zu nah an einem leeren Bereich (Nutzer, 01.12.2026:
    am Fontblock alle sechs abgelehnten Inseln 1 bis 2 Voxel neben der Wand), die freien Zellen
    höchstens `radius` - 1 neben der Insel: Der Querschnitt überlappt die Insel dann noch um einen
    Voxel. Gibt es auch die nicht, die Insel selbst (die Hindernisprüfung entscheidet).
    """
    frei = ndimage.distance_transform_edt(~leer) >= radius + 1.0
    if (insel & frei).any():
        return insel & frei
    nah = ndimage.distance_transform_edt(~insel) <= max(radius - 1.0, 0.0)
    return nah & frei if (nah & frei).any() else insel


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
        leer: Leere Elemente (nel,): Dort entsteht keine Strebe. Hindernis
            sind sie ab der Bettlage.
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
    # Hindernis ist nur, was ab der Bettlage leer ist. Die leeren Lagen darunter gehören nicht zum
    # Bauteil; als Hindernis verwarfen sie jeden Fuß dicht über dem Bett (behoben 27.12.2026).
    hindernis = leer3.copy()
    hindernis[:bett] = False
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
    frei3 = ndimage.distance_transform_edt(~hindernis) >= radius + 1.0 if hindernis.any() else None

    streben: list[Strebe] = []
    # Welche Strebe eine Zelle belegt (-1: keine), damit ein Ast seinen Stamm kennt.
    strebe_nr = np.full(form, -1, dtype=np.int64)
    ueber_bett = blockiert = 0
    abgelehnt: list = []

    # **Von unten nach oben**: Eine geplante Strebe ist für die Inseln darüber Material
    # (Verzweigung, Nutzer 01.12.2026). Keine Insel wird übersprungen, auch wenn in der Voxellage
    # darunter Material liegt: Inseln des Netzes sitzen oft genau dort; dann findet die Suche das
    # Material sofort, und die Verbindung wird kurz und kräftig.
    def ansatz_von(k: int, insel: np.ndarray) -> np.ndarray:
        return _ansatz(insel, hindernis[k : k + math.ceil(r_zeichnen) + 1].any(axis=0), radius)

    yy, xx = np.ogrid[:ny, :nx]

    def nah_getragen(k: int, punkt: tuple[int, int], z: int) -> bool:
        """Liegt schon oberhalb von Lage z getragenes Material im Kegel unter dem Punkt?"""
        weite = np.hypot(yy - punkt[0], xx - punkt[1])
        return any(
            (getragen[j] & (weite <= (k - j - 1) * tan + 1e-9)).any()
            for j in range(k - 2, max(z, bett - 1), -1)
        )

    # **Zusammenführen** (Versuch): Paare benachbarter Inseln, das nächste Paar zuerst, jede Insel
    # höchstens einmal. Ein Paar wird eine Aufgabe in der Lage seines Verzweigungspunkts.
    punkte = [(k, insel, _ansatzpunkt(ansatz_von(k, insel))) for k, insel in inseln if k > bett]
    grenze = STREBEN_ZUSAMMENFUEHREN * 2.0 * radius
    kandidaten = []
    for a in range(len(punkte)):
        for c in range(a + 1, len(punkte)):
            pa, pc = punkte[a][2], punkte[c][2]
            d = math.hypot(pa[0] - pc[0], pa[1] - pc[1])
            # Nur auf ähnlicher Höhe: Liegt eine Insel deutlich tiefer, trägt ihre Strebe die
            # höhere als Ast (Verzweigung) besser als ein gemeinsamer Stamm unter beiden.
            if d <= grenze and abs(punkte[a][0] - punkte[c][0]) * tan <= 0.5 * d:
                kandidaten.append((d, a, c))
    aufgaben: list[tuple] = []
    vergeben: set[int] = set()
    for _, a, c in sorted(kandidaten):
        if a in vergeben or c in vergeben:
            continue
        (ka, _, pa), (kc, _, pc) = punkte[a], punkte[c]
        v = _verzweigung(ka, pa, kc, pc, tan)
        if v is None or v[0] <= bett + 1:
            continue
        z, vy, vx = v
        iy, ix = int(round(vy)), int(round(vx))
        if b[z, iy, ix] or hindernis[z, iy, ix]:
            continue
        # Hat eine der Inseln schon oberhalb des Verzweigungspunkts Halt, ist ihre eigene Strebe
        # kürzer: nicht zusammenführen.
        if nah_getragen(ka, pa, z) or nah_getragen(kc, pc, z):
            continue
        vergeben |= {a, c}
        aufgaben.append((z, 0, "paar", (a, c, (float(z), vy, vx))))
    for i, (k, _, _) in enumerate(punkte):
        if i not in vergeben:
            aufgaben.append((k, 1, "insel", i))
    heapq.heapify(aufgaben)

    def einzeln(*nummern: int) -> None:
        for i in nummern:
            heapq.heappush(aufgaben, (punkte[i][0], 1, "insel", i))

    def arm_zellen(ki: int, pi: tuple[int, int], gabel_p: np.ndarray) -> np.ndarray:
        oben_i = np.array([ki, pi[0], pi[1]], dtype=np.float64)
        return _stab(form, gabel_p, oben_i, radius) | _stab(
            form, oben_i, oben_i + np.array([r_zeichnen, 0.0, 0.0]), radius
        )

    while aufgaben:
        k, _, art, was = heapq.heappop(aufgaben)
        if art == "paar":
            a, c, gabel = was
            gabel_p = np.array(gabel)
            if any(
                (arm_zellen(punkte[i][0], punkte[i][2], gabel_p) & hindernis).any() for i in (a, c)
            ):
                einzeln(a, c)
                continue
            insel = np.zeros((ny, nx), dtype=bool)
            insel[int(round(gabel[1])), int(round(gabel[2]))] = True
            ansatz = insel
        else:
            k, insel, _ = punkte[was]
            ansatz = ansatz_von(k, insel)
        abstand, naechste = ndimage.distance_transform_edt(~ansatz, return_indices=True)
        diagnose: dict = {}
        ziel = None
        pruef = None
        geprueft = 0
        for j, ty, tx in _suche_ziel(
            b, getragen, k, bett, abstand, tan, scheibe, reichweite, diagnose, frei3
        ):
            if geprueft >= FUSS_KANDIDATEN:
                break
            geprueft += 1
            qy, qx = int(naechste[0, ty, tx]), int(naechste[1, ty, tx])
            oben = np.array([k, qy, qx], dtype=np.float64)
            unten = np.array([j + 1, ty, tx], dtype=np.float64)
            # Hindernisse: Der **fertige** Querschnitt muss auf der ganzen, verlängerten Achse frei
            # sein -- das ist die Verbindung. Der dicker gezeichnete Rand darf an leeren Zellen
            # abgeschnitten werden (`zeichne_streben`).
            achse = oben - unten
            n = float(np.linalg.norm(achse))
            u = achse / n if n > 0 else np.zeros(3)
            # Auf einer Strebe (Ast) keine Verlängerung nach unten: sie liefe durch den Stamm.
            ast = strebe_nr[j, ty, tx] >= 0
            versuch = _stab(form, unten if ast else unten - u * r_zeichnen, oben, radius)
            if art != "paar":
                versuch |= _stab(form, oben, oben + np.array([r_zeichnen, 0.0, 0.0]), radius)
            if not (versuch & hindernis).any():
                ziel, pruef = (j, ty, tx), versuch
                break
        iy, ix = np.argwhere(insel).mean(axis=0)
        ort = mitten[k, int(round(iy)), int(round(ix))]
        ort_mm = (float(ort[0]), float(ort[1]), float(ort[2]))
        if ziel is None and art == "paar":
            einzeln(a, c)  # kein gemeinsamer Stamm: jede Insel für sich
            continue
        if ziel is None:
            if not diagnose.get("material"):
                grund = "kein_material"
            elif not diagnose.get("getragen"):
                grund = "nicht_getragen"
            elif geprueft == 0:
                grund = "fuss_zu_schmal"
            else:
                grund = "hindernis"
            abgelehnt.append((grund, ort_mm))
            if grund == "hindernis":
                blockiert += 1
            else:
                ueber_bett += 1
            continue
        j, ty, tx = ziel
        qy, qx = int(naechste[0, ty, tx]), int(naechste[1, ty, tx])
        traeger = int(strebe_nr[j, ty, tx])
        stamm_oben = gabel if art == "paar" else (float(k), float(qy), float(qx))
        unten = np.array([j + 1, ty, tx], dtype=np.float64)
        if traeger >= 0:
            # Ein Ast endet, wo er dem Stamm von oben kommend zuerst nahe kommt, statt neben ihm
            # bis zum Fuß zu laufen (Nutzer, 02.12.2026, Fontblock v13).
            stamm = streben[traeger]
            ende = _ast_ende(
                np.array(stamm_oben),
                unten,
                np.array(stamm.unten),
                np.array(stamm.oben),
                STREBE_AST_ABSTAND * radius,
            )
            if not np.allclose(ende, unten):
                unten = ende
                pruef = _stab(form, unten, np.array(stamm_oben), radius)
                if art != "paar":
                    o = np.array(stamm_oben)
                    pruef |= _stab(form, o, o + np.array([r_zeichnen, 0.0, 0.0]), radius)
        # Als Material für die folgenden Inseln (Verzweigung) dieselbe Geometrie, die auch geprüft
        # wird: der fertige Querschnitt auf der verlängerten Achse (Prüfung durch Codex).
        zellen = pruef & ~leer3
        strebe_nr[zellen & (strebe_nr < 0)] = len(streben)
        b |= zellen
        getragen |= zellen
        iy, ix = np.argwhere(insel).mean(axis=0)
        ort = mitten[k, int(round(iy)), int(round(ix))]
        streben.append(
            Strebe(
                schicht=k,
                ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
                laenge_mm=float(np.linalg.norm((np.array(stamm_oben) - unten) * h)) + h,
                durchmesser_mm=durchmesser,
                oben=stamm_oben,
                unten=(float(unten[0]), float(unten[1]), float(unten[2])),
                traeger=traeger if traeger >= 0 else None,
                oben_verlaengert=art != "paar",
            )
        )
        if art == "paar":
            nummer = len(streben) - 1
            for i in (a, c):
                ki, insel_i, pi = punkte[i]
                arm = arm_zellen(ki, pi, gabel_p) & ~leer3
                strebe_nr[arm & (strebe_nr < 0)] = len(streben)
                b |= arm
                getragen |= arm
                my, mx = np.argwhere(insel_i).mean(axis=0)
                ort_i = mitten[ki, int(round(my)), int(round(mx))]
                oben_i = (float(ki), float(pi[0]), float(pi[1]))
                streben.append(
                    Strebe(
                        schicht=ki,
                        ort_mm=(float(ort_i[0]), float(ort_i[1]), float(ort_i[2])),
                        laenge_mm=float(np.linalg.norm((np.array(oben_i) - gabel_p) * h)) + h,
                        durchmesser_mm=durchmesser,
                        oben=oben_i,
                        unten=gabel,
                        traeger=nummer,
                    )
                )
    return Strebenbefund(tuple(streben), ueber_bett, blockiert, tuple(abgelehnt))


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

    Jede Mittellinie wird an beiden Enden um einen Radius verlängert -- oben senkrecht in den
    Körper über der Insel, unten entlang der Achse ins tragende Material. Ein **Ast** (Fuß auf
    einer anderen Strebe, `Strebe.traeger`) wird unten nicht verlängert, und sein unterer Radius ist
    höchstens der des Stamms an der Ansatzstelle: Die runde Kappe am Fuß bleibt so im Stamm, statt
    auf dessen anderer Seite als Ansatz oder Knoten herauszukommen (Nutzer, 01.12.2026). Leere
    Elemente bleiben, wie sie sind.
    """
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    neu = np.asarray(feld, dtype=np.float64).reshape(form).copy()
    leer3 = np.asarray(leer, dtype=bool).reshape(form)
    h = gitter.h_mm
    radius = 0.5 * durchmesser_mm / h
    # Je gezeichneter Strebe: unteres Ende, oberes Ende, Radius unten (für die Äste).
    gezeichnet: list[tuple[np.ndarray, np.ndarray, float]] = []
    for strebe in streben:
        a = np.array(strebe.unten, dtype=np.float64)
        b = np.array(strebe.oben, dtype=np.float64)
        laenge = float(np.linalg.norm(b - a))
        u = (b - a) / laenge if laenge > 0.0 else np.array([1.0, 0.0, 0.0])
        ast = strebe.traeger is not None and 0 <= strebe.traeger < len(gezeichnet)
        a_ende = a if ast else a - u * radius
        unten_r = radius + 0.5 * kegel * (float(np.linalg.norm(b - a_ende)) + radius)
        if ast:
            unten_r = min(unten_r, _radius_an(gezeichnet[strebe.traeger], radius, a))
        gezeichnet.append((a_ende, b, unten_r))
        # Oben senkrecht um einen Radius in den Körper über der Insel verlängert (nicht entlang der
        # schrägen Achse: die kippte an der Wand in den leeren Bereich, Fontblock 01.12.2026).
        zellen = _stab(form, a_ende, b, radius, radius_a=unten_r)
        if strebe.oben_verlaengert:
            zellen |= _stab(form, b, b + np.array([radius, 0.0, 0.0]), radius)
        zellen &= ~leer3
        neu[zellen] = np.maximum(neu[zellen], 1.0)
    return neu.ravel()


KERN_SPITZE_MM = 0.4
KERN_GABEL_MM = 0.9
KERN_FUSS_MM = 1.2
"""Fertige Dicke des Strebenkerns über der Mindestdicke: an der Spitze, an einer Gabel (Stamm und
Arme gleich) und am Fuß einer kurzen Strebe ohne Ast. Nutzer, 26.12.2026: „unten etwas dicker und
oben dünner“. Mit 1,8 mm Mindestdicke 2,2, 2,7 und 3,0 mm. [A]"""

KERN_JE_LAENGE_MM = 0.8
KERN_LAENGE_VON_BIS_MM = (8.0, 28.0)
"""Lange Streben sind am Fuß um bis zu so viel dicker, linear zwischen den beiden Längen. [A]"""

KERN_JE_AST_MM = 0.5
"""Je Ast, auch Äste der Äste, ist der Fuß des Stamms so viel dicker (Nutzer, 26.12.2026). [A]"""

KERN_HOECHSTENS_MM = 4.7
"""Geplante Obergrenze am Fuß. Nutzer, 26.12.2026: unten nicht über 5 mm; der Optimierer legt noch
bis 0,3 mm an (Fontblock: 4,7 geplant, höchstens 5,0 mm gemessen). Eine größere Mindestdicke geht
vor."""

KERN_MESSABZUG_MM = 0.25
"""Der gezeichnete Kern wird um so viel dicker fertig als der Nenndurchmesser (Fontblock, h = 0,65
mm: Nenndurchmesser 2,45 mm, geschätzt 2,7 mm). [A] für andere Voxelkanten."""

KERN_GERADEAUS_VOXEL = 8.0
"""So weit läuft eine Strebe höchstens geradeaus weiter, bis ihre Spitze ganz im Bauteil steckt.
Ohne das endete sie unter dem Bauteil und knickte senkrecht ab; am Knick blieb ein Knubbel. [A]"""


def kerndurchmesser(
    streben: tuple[Strebe, ...], h_mm: float, d_min_mm: float
) -> list[tuple[float, float]]:
    """Je Strebe die fertige Dicke des festen Kerns in mm: (unten, oben).

    Oben Mindestdicke + `KERN_SPITZE_MM`, unten `KERN_FUSS_MM`, dazu der Anteil für die Länge und je
    Ast, höchstens `KERN_HOECHSTENS_MM`. Ein Ast ist unten nie dicker als sein Stamm dort. Ein
    Stamm, der an einer Gabel endet, zählt mit der Länge seines längsten Arms.
    """
    enden = [(np.array(s.unten, float), np.array(s.oben, float)) for s in streben]
    laengen = [float(np.linalg.norm(b - a)) * h_mm for a, b in enden]
    aeste = [0] * len(streben)
    arm = [0.0] * len(streben)
    for i in reversed(range(len(streben))):
        t = streben[i].traeger
        if t is not None:
            aeste[t] += 1 + aeste[i]
            arm[t] = max(arm[t], laengen[i])
    von, bis = KERN_LAENGE_VON_BIS_MM
    aus: list[tuple[float, float]] = []
    for i, s in enumerate(streben):
        oben = d_min_mm + (KERN_SPITZE_MM if s.oben_verlaengert else KERN_GABEL_MM)
        laenge = laengen[i] + (0.0 if s.oben_verlaengert else arm[i])
        anteil = min(1.0, max(0.0, (laenge - von) / (bis - von)))
        unten = d_min_mm + KERN_FUSS_MM + KERN_JE_LAENGE_MM * anteil + KERN_JE_AST_MM * aeste[i]
        unten = min(KERN_HOECHSTENS_MM, unten)
        if s.traeger is not None:
            a, b = enden[s.traeger]
            d = b - a
            t = min(1.0, max(0.0, float((enden[i][0] - a) @ d) / max(1e-9, float(d @ d))))
            stamm_unten, stamm_oben = aus[s.traeger]
            unten = min(unten, stamm_unten + (stamm_oben - stamm_unten) * t)
        aus.append((max(unten, oben), oben))
    return aus


def _weg_ins_material(
    tiefe: np.ndarray, spitze: np.ndarray, richtung: np.ndarray, radius: float
) -> float | None:
    """Weg (Voxel) geradeaus, bis eine Kugel mit `radius` ganz im Bauteil steckt; sonst None."""
    for weg in np.arange(0.0, KERN_GERADEAUS_VOXEL + 0.1, 0.5):
        p = np.round(spitze + richtung * weg).astype(int)
        if (p < 0).any() or (p >= tiefe.shape).any():
            return None
        if tiefe[tuple(p)] >= radius:
            return float(weg)
    return None


def zeichne_kern(
    gitter: Gitter,
    streben: tuple[Strebe, ...],
    leer: np.ndarray,
    koerper: np.ndarray,
    d_min_mm: float,
    zuschlag_mm: float,
) -> np.ndarray:
    """Der feste, kegelige Kern aller Streben als Maske, Form (nel,).

    Dicken aus `kerndurchmesser`, gezeichnet um `zuschlag_mm` dicker. Unten entlang der Achse um
    einen Radius verlängert (ein Ast nicht), oben senkrecht in den Körper und geradeaus bis ins
    volle Material. Was ein dicker Fuß über `KERN_FUSS_MM` hinaus dazubekommt, bleibt nur,
    wo die Lage darunter es trägt: Sonst entstünde neben einer schmalen Auflage ein neuer
    Überhang. Leere Zellen bleiben leer. `koerper`: das Bauteil ohne die Streben (nel,).
    """
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    leer3 = np.asarray(leer, dtype=bool).reshape(form)
    material = np.asarray(koerper, dtype=bool).reshape(form).copy()
    tiefe = ndimage.distance_transform_edt(material)
    kern = np.zeros(form, dtype=bool)
    quadrat = np.ones((3, 3), dtype=bool)

    def radius(d_mm: float) -> float:
        return 0.5 * (d_mm + zuschlag_mm) / gitter.h_mm

    fuss = d_min_mm + KERN_FUSS_MM
    dicken = kerndurchmesser(streben, gitter.h_mm, d_min_mm)
    for s, (d_unten, d_oben) in zip(streben, dicken, strict=True):
        a, b = np.array(s.unten, dtype=np.float64), np.array(s.oben, dtype=np.float64)
        laenge = float(np.linalg.norm(b - a))
        u = (b - a) / laenge if laenge > 0.0 else np.array([1.0, 0.0, 0.0])
        ro, ru = radius(d_oben), radius(min(d_unten, max(fuss, d_oben)))
        zellen = _stab(form, a if s.traeger is not None else a - u * ru, b, ro, radius_a=ru)
        if s.oben_verlaengert:
            zellen |= _stab(form, b, b + np.array([ro, 0.0, 0.0]), ro)
            weg = _weg_ins_material(tiefe, b, u, ro)
            if weg:
                gerade = _stab(form, b, b + u * weg, ro)
                if not (gerade & leer3).any():
                    zellen |= gerade
        zellen &= ~leer3
        kern |= zellen
        material |= zellen
        if d_unten <= fuss:
            continue
        dick = _stab(form, a, b, ro, radius_a=radius(d_unten)) & ~leer3 & ~zellen
        k0 = max(1, int(a[0]) - 1)
        dick[:k0] = False
        for k in range(k0, form[0]):
            if dick[k].any():
                dick[k] &= ndimage.binary_dilation(material[k - 1], structure=quadrat)
                material[k] |= dick[k]
        kern |= dick
    return kern.ravel()


def _radius_an(stamm: tuple[np.ndarray, np.ndarray, float], radius: float, p: np.ndarray) -> float:
    """Radius des gezeichneten Stamms (unten, oben, Radius unten) am Achspunkt nächst `p`."""
    a, b, unten_r = stamm
    d = b - a
    nn = float(d @ d)
    t = 0.0 if nn == 0.0 else min(1.0, max(0.0, float((p - a) @ d) / nn))
    return unten_r + (radius - unten_r) * t


def strebensaetze(
    streben: tuple[Strebe, ...],
    runden: int,
    iterationen: int,
    fuer_den_slicer: int,
    ohne_nachoptimierung: int = 0,
) -> list[str]:
    """Die Sätze für Bericht und Meldungen; `iterationen` ist die Summe über alle Runden,
    `ohne_nachoptimierung` die Streben des letzten Plans, die nur als Kern eingesetzt sind."""
    saetze: list[str] = []
    if streben:
        laengen = [s.laenge_mm for s in streben]
        saetze.append(
            f"{len(streben)} Streben unter Startinseln (Länge {min(laengen):.1f} bis "
            f"{max(laengen):.1f} mm) in {runden} Runden eingesetzt und insgesamt {iterationen} "
            "Iterationen nachoptimiert; die Masse bleibt im Ziel."
        )
    if ohne_nachoptimierung:
        saetze.append(
            f"Davon {ohne_nachoptimierung} nach der letzten Runde ohne Nachoptimierung eingesetzt."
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

STREBEN_NACHITERATIONEN = 20
"""So viele Iterationen rechnet die Nachoptimierung je Runde höchstens (Konzept, „Streben unter
Startinseln“). Die größte Änderung bleibt in Runde 1 auch nach 40 Iterationen an der
Bewegungsgrenze (einzelne Zellen pendeln), das Ergebnis steht aber nach etwa 20: gemessen am
Fontblock lauf_004, 40 -> 20 Iterationen: Fertigstellen 30,6 -> 24,0 min, Nachgiebigkeit am Netz
56,75 -> 56,78 N*mm, Startinseln 1 -> 1, zu dünne Fläche 0,06 -> 0,06 % (Nutzer-Freigabe
02.12.2026). [A]"""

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

    from voxwerk.core import Zonen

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
        ziel = replace(
            aufgabe.ziel, gewichtsreduktion_prozent=100.0 * (1.0 - anteil), herkunft="prozent"
        )
    except ValueError as fehler:
        raise ValueError(
            f"Die Streben ({int(neu_fest.sum())} Zellen) brauchen zu viel Material: Für die "
            f"übrigen Entwurfszellen bliebe ein Anteil von {anteil:.1%}. {fehler}"
        ) from fehler
    return replace(vorher, ziel=ziel), behalten
