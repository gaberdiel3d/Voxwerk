# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bruecken und Ueberhaenge am fertigen Netz pruefen, wie es ein Slicer tut.

Konzept, "Pruefung am Netz wie im Slicer": Das Netz wird im
Druckkoordinatensystem in Schichten der eingegebenen Schichthoehe geschnitten.
Je Schicht gilt:

* **Ungestuetzte Flaeche** = Schnittflaeche minus die um `h_s * tan(theta_w)`
  vergroesserte Schnittflaeche der Schicht darunter. Die erste Schicht liegt
  auf dem Bett. Eine Mindestlaenge gibt es nicht -- auch die Slicer behandeln
  jede Flaeche, die in der Luft haengt, als Brueckenflaeche.
* **Brueckenrichtung** wie in PrusaSlicer: Ist die Flaeche rundum verankert,
  quer zur laengeren Hauptachse; sonst die Richtung mit den wenigsten
  Linienenden in der Luft.
* **Verankerung** wie in OrcaSlicer: Testlinien in Brueckenrichtung muessen an
  beiden Enden auf gestuetztem Material der Schicht darunter liegen. Ist nur
  ein Ende gestuetzt, ist es ein Ueberhang, keine Bruecke.
* **Laenge**: die freie Spannweite entlang der Brueckenrichtung. Das Konzept
  nennt hier das umschliessende Rechteck "in beiden Achsrichtungen"; davon
  weicht diese Umsetzung bewusst ab, weil woertlich genommen eine Bruecke als
  zu lang gaelte, die nur kurz spannt und bloss breit ist. Entschieden vom
  Nutzer am 10.10.2026.

**Dieser Schritt ist nicht ableitbar und wirkt nicht in der Optimierung** --
dort wirkt der Brueckenterm im Ueberhangfilter. Er ist die Kontrolle hinterher.

Zur Abnahme gehoert eine Einschraenkung, die Ranjan et al. (2023)
experimentell gezeigt haben: Die Erzeugung der Isoflaeche macht selbst
Ueberhangfacetten, auch wenn der Entwurf keine enthaelt -- sie fanden 248 mm2
an einem Entwurf, der sie ausschliesst. Eine Abnahme kann deshalb nicht "null
ungestuetzte Flaeche" fordern. Dieser Befund **beziffert** die Flaeche,
statt sie zu bewerten.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from voxwerk.manufacturing.mindestdurchmesser import schnittflaechen

# Wie fein die Hauptrichtung gesucht wird, wenn die Flaeche nicht rundum
# verankert ist. PrusaSlicer probiert ebenfalls einen Satz Winkel durch; 15
# Grad sind fein genug, um die vier Achsrichtungen und die Diagonalen zu
# treffen, und grob genug, um bezahlbar zu bleiben.
WINKELSCHRITT_GRAD = 15.0

# Unterhalb dieser Spanne wird nicht gemeldet. Was weniger weit frei liegt als
# zwei Schichthoehen, zieht der Perimeter beim Drucken selbst mit. Die Zahl
# ist gemessen und nicht geraten: Am Testteil des Nutzers lagen 843 von 985
# Meldungen darunter, mit einer Medianspanne von 0,13 mm -- Facetten der
# Netzextraktion, keine Ueberhaenge. Richtiger waere die Duesenbreite, die
# aber nicht im Druckerprofil steht; dass sie dorthin gehoert, ist im
# Arbeitsstand vorgemerkt.
SPANNE_UNTERGRENZE_SCHICHTEN = 2.0

# Schmaler als eine einzige Druckschicht kann eine Flaeche nicht entstehen.
# Was darunter liegt, kommt aus der Netzextraktion und nicht aus dem Bauteil:
# Am Testteil des Nutzers wurden in der Lage "hochkant" zwei Flaechen von je
# 0,2 mm^2 mit 26,1 mm Spanne gemeldet -- also 0,008 mm Breite, ein
# Zweihundertfuenfzigstel einer Voxelkante.
#
# Das Spannweitenmass ist dabei **nicht** falsch: Eine 26 mm lange Nadel, die
# nur an einem Ende haengt, hat wirklich 26 mm freie Spanne. Falsch ist, eine
# Flaeche zu melden, deren Breite es nicht geben kann.
BREITE_UNTERGRENZE_SCHICHTEN = 1.0

# Eine Bruecke wird zwischen zwei Auflagen gespannt und traegt sich dabei
# selbst; ein einseitiger Ueberhang haengt durch. Fuer ihn gilt deshalb die
# halbe erlaubte Laenge. Entscheidung des Nutzers vom 11.10.2026.
EINSEITIG_ANTEIL = 0.5


# Flaechen darunter sind Reste des Schneidens, keine Brueckenflaechen. Eine
# halbe Schichthoehe im Quadrat ist kleiner als jede Flaeche, die ein Slicer
# ueberhaupt als eigene Insel ausgeben wuerde.
def _kruemelgrenze(schichthoehe_mm: float) -> float:
    return (schichthoehe_mm / 2.0) ** 2


@dataclass(frozen=True)
class Meldung:
    """Eine Stelle, die Stuetzmaterial braucht oder zu weit spannt."""

    schicht: int
    hoehe_mm: float
    art: str  # "zu_lang" oder "einseitig_zu_weit"
    flaeche_mm2: float
    laenge_mm: float
    ort_mm: tuple[float, float]
    umriss: Any = field(default=None, repr=False, compare=False)
    """Die ungestützte Fläche (shapely), für den Vergleich mit dem Originalteil."""


@dataclass(frozen=True)
class Brueckenbefund:
    """Was die Pruefung ueber das ganze Netz sagt."""

    meldungen: tuple[Meldung, ...]
    schichten: int
    ungestuetzte_flaeche_mm2: float
    vorgegeben: tuple[Meldung, ...] = ()
    """Stellen, die schon das Originalteil in dieser Lage hat: Hinweis, kein Mangel."""

    @property
    def in_ordnung(self) -> bool:
        """Keine Meldung. Ungestuetzte Flaeche darf es trotzdem geben."""
        return not self.meldungen


def _schichtpolygone(netz, schichthoehe_mm: float):
    """Die Schnittflaechen je Schicht, als shapely-Flaechen in Weltkoordinaten.

    Geschnitten wird in der Mitte jeder Schicht, wie es die Slicer tun. Mit
    `mesh_multiplane` liegen alle Schnitte im selben, achsentreuen System --
    das ist noetig, weil die Schichten miteinander verrechnet werden.
    """
    import trimesh  # noqa: PLC0415
    from shapely.geometry import MultiPolygon  # noqa: PLC0415
    from trimesh.intersections import mesh_multiplane  # noqa: PLC0415

    z_unten, z_oben = float(netz.bounds[0][2]), float(netz.bounds[1][2])
    hoehen = np.arange(z_unten + schichthoehe_mm / 2.0, z_oben, schichthoehe_mm)
    if hoehen.size == 0:
        return [], []

    linien, _, _ = mesh_multiplane(
        netz, np.zeros(3), np.array([0.0, 0.0, 1.0]), hoehen.astype(np.float64)
    )
    flaechen = []
    for satz in linien:
        if len(satz) == 0:
            flaechen.append(MultiPolygon())
            continue
        pfad = trimesh.load_path(satz)
        polygone = [p for p in schnittflaechen(pfad) if p.area > 0.0]
        flaechen.append(MultiPolygon(polygone) if polygone else MultiPolygon())
    return list(hoehen), flaechen


def _enden_der_testlinien(flaeche, winkel_grad: float, abstand_mm: float) -> np.ndarray:
    """Die Enden aller Testlinien durch die Flaeche, quer zu `winkel_grad`, als (n, 2)-Feld.

    Die Linien laufen in Brueckenrichtung; geprueft wird, worauf ihre Enden fallen. Je Abschnitt
    innerhalb der Flaeche kommen beide Endpunkte zurueck, in Weltkoordinaten.

    **Mit Feldern gerechnet, nicht je Linie.** Die fruehere Fassung schnitt jede Linie einzeln
    (`LineString.intersection`), drehte jeden Abschnitt als Geometrie zurueck und fragte dann je
    Ende den Abstand ab. Gemessen am Test 1 (25 Iterationen) waren das 123,8 s von 214 s des ganzen
    Laufs, rund 88 % davon hier und in der Zaehlung der Enden. Hier laeuft der Schnitt aller Linien
    in einem Aufruf, und gedreht werden nur die Endpunkte (dieselbe Drehung wie
    `shapely.affinity.rotate`, auch mit derselben Rundung kleiner Anteile auf null).
    """
    import shapely  # noqa: PLC0415
    from shapely.affinity import rotate  # noqa: PLC0415

    leer = np.empty((0, 2), dtype=np.float64)
    if flaeche.is_empty:
        return leer
    mitte = flaeche.centroid
    # In gedrehten Koordinaten rechnen ist einfacher als schraege Linien zu bauen.
    gedreht = rotate(flaeche, -winkel_grad, origin=mitte, use_radians=False)
    x0, y0, x1, y1 = gedreht.bounds
    if not np.isfinite([x0, y0, x1, y1]).all():
        return leer
    hoehen = np.arange(y0 + abstand_mm / 2.0, y1, abstand_mm)
    if hoehen.size == 0:
        return leer
    koordinaten = np.empty((hoehen.size, 2, 2), dtype=np.float64)
    koordinaten[:, 0, 0] = x0 - 1.0
    koordinaten[:, 1, 0] = x1 + 1.0
    koordinaten[:, :, 1] = hoehen[:, None]
    treffer = shapely.intersection(shapely.linestrings(koordinaten), gedreht)

    # Mehrfachgeometrien in ihre Teile zerlegen (ein Schnitt kann mehrere Abschnitte liefern, bei
    # Beruehrung auch Punkte); gezaehlt werden nur echte Linienstuecke mit Laenge.
    teile = shapely.get_parts(treffer)
    while teile.size and np.isin(shapely.get_type_id(teile), (4, 5, 6, 7)).any():
        teile = shapely.get_parts(teile)
    teile = teile[(shapely.get_type_id(teile) == 1) & (shapely.length(teile) > 0.0)]
    if teile.size == 0:
        return leer

    koordinaten_alle = shapely.get_coordinates(teile)
    anzahl = shapely.get_num_coordinates(teile)
    ende = np.cumsum(anzahl)
    enden = koordinaten_alle[np.concatenate([ende - anzahl, ende - 1])]

    # Zurueckdrehen um den Schwerpunkt, wie `rotate(stueck, winkel, origin=mitte)`.
    bogen = math.radians(winkel_grad)
    cosp, sinp = math.cos(bogen), math.sin(bogen)
    if abs(cosp) < 2.5e-16:
        cosp = 0.0
    if abs(sinp) < 2.5e-16:
        sinp = 0.0
    dx, dy = enden[:, 0] - mitte.x, enden[:, 1] - mitte.y
    return np.column_stack([mitte.x + dx * cosp - dy * sinp, mitte.y + dx * sinp + dy * cosp])


# Die Enden der Testlinien liegen genau auf dem Rand der Stuetzflaeche; eine
# Beruehrung auf dieser Kante darf nicht an Rundung scheitern.
RANDTOLERANZ_MM = 1e-6


def _zaehle_in_der_luft(enden: np.ndarray, stuetzflaeche, puffer=None) -> int:
    """Wie viele Linienenden nicht auf gestuetztem Material landen.

    Geprueft wird gegen die **vergroesserte** Flaeche der Schicht darunter,
    nicht gegen die rohe. Das ist kein Detail, sondern notwendig: Die
    ungestuetzte Flaeche ist als Differenz zu genau dieser vergroesserten
    Flaeche gebildet. Ihre Raender liegen also per Konstruktion
    `h_s * tan(theta)` von der rohen Schnittflaeche entfernt -- gegen die
    geprueft waere kein einziges Ende je verankert, auch bei einer
    einwandfreien Bruecke nicht.

    Ohne Stuetzflaeche (leer) gilt wie vorher: kein Ende zaehlt als offen (der Abstand zu einer
    leeren Flaeche ist keine Zahl, und "groesser als" ist dann falsch).

    `puffer` ist die um `RANDTOLERANZ_MM` vergroesserte Stuetzflaeche (vorbereitet); wer viele
    Richtungen prueft, bildet sie einmal. "Abstand hoechstens die Toleranz" ist "liegt im
    Puffer", und das ist eine Punkt-in-Flaeche-Frage, die mit einer vorbereiteten Flaeche viel
    schneller geht als ein Abstand je Ende.
    """
    import shapely  # noqa: PLC0415

    if len(enden) == 0 or stuetzflaeche.is_empty:
        return 0
    if puffer is None:
        puffer = stuetzflaeche.buffer(RANDTOLERANZ_MM)
        shapely.prepare(puffer)
    drin = shapely.intersects_xy(puffer, enden[:, 0], enden[:, 1])
    return int(np.count_nonzero(~drin))


def _offene_enden(flaeche, stuetzflaeche, abstand_mm: float) -> int:
    """Wie viele Linienenden in der besten Richtung noch in der Luft haengen.

    Null heisst: Es gibt eine Richtung, in der **kein** Ende in der Luft
    haengt -- die Flaeche ist in dieser Richtung beidseitig verankert, also
    eine Bruecke. Das ist die Regel von PrusaSlicer.

    Die Richtung selbst wird nicht mehr zurueckgegeben: Die freie Spanne wird
    seit dem 11.10.2026 richtungsfrei gemessen (siehe `_freie_spanne`), und
    eine Richtung, die niemand mehr braucht, soll auch niemand bekommen.
    Gebraucht wird sie nur noch **hier**, um die Verankerung zu entscheiden.

    **Nur so viel rechnen wie noetig (15.11.2026).** Ist die Flaeche rundum verankert, zaehlt nur
    die eine Richtung quer zur Hauptachse; die anderen elf wurden frueher mitgerechnet und
    verworfen. Sonst gilt das Minimum ueber alle Richtungen, und sobald eine Richtung null hat,
    kann keine weitere darunter liegen. Das Ergebnis ist in jedem Fall dasselbe wie bei der
    Rechnung aller zwoelf (`tests/test_brueckenpruefung_enden_gleich.py`).
    """
    import shapely  # noqa: PLC0415

    winkel = np.arange(0.0, 180.0, WINKELSCHRITT_GRAD)
    # Einmal gebildet und vorbereitet: Dieselbe Pufferflaeche dient der Frage "rundum verankert?"
    # und der Zaehlung der Enden in allen Richtungen.
    puffer = stuetzflaeche.buffer(RANDTOLERANZ_MM)
    if not puffer.is_empty:
        shapely.prepare(puffer)

    def zaehle(w: float) -> int:
        enden = _enden_der_testlinien(flaeche, w, abstand_mm)
        return _zaehle_in_der_luft(enden, stuetzflaeche, puffer)

    # "Rundum verankert" ist eine Eigenschaft der **Flaeche**, nicht einer
    # Richtung: Liegt ihr ganzer Rand an gestuetztem Material? Das zuerst an
    # einer Richtung festzumachen waere ein Zirkelschluss -- man waehlt die
    # Richtung danach aus und bekommt dann unter Umstaenden doch offene Enden,
    # weil die geometrisch kuerzeste Richtung eine andere ist.
    rand = flaeche.exterior
    frei = rand.difference(puffer).length
    if frei <= 0.01 * rand.length:
        # Quer zur laengeren Hauptachse des kleinsten umschliessenden Rechtecks.
        ecken = np.asarray(flaeche.minimum_rotated_rectangle.exterior.coords)[:4]
        kanten = np.diff(np.vstack([ecken, ecken[:1]]), axis=0)
        laengen = np.linalg.norm(kanten, axis=1)
        lang = kanten[int(np.argmax(laengen))]
        quer = math.degrees(math.atan2(lang[1], lang[0])) + 90.0
        # `min` nimmt bei Gleichstand den ersten, wie in der fruehen Fassung.
        gewaehlt = min(winkel, key=lambda w: abs(((float(w) - quer + 90.0) % 180.0) - 90.0))
        return zaehle(float(gewaehlt))
    kleinste = None
    for w in winkel:
        anzahl = zaehle(float(w))
        kleinste = anzahl if kleinste is None else min(kleinste, anzahl)
        if kleinste == 0:
            break
    return int(kleinste)


def _abstand_zur_stuetze(teil, stuetzflaeche, genauigkeit_mm: float) -> float:
    """Der Abstand des entferntesten Punktes der Flaeche zur gestuetzten Flaeche.

    Das ist die halbe freie Spanne einer Bruecke und die ganze eines
    einseitigen Ueberhangs -- verdoppelt wird deshalb erst beim Aufrufer, der
    die Verankerung kennt. **Dass hier nicht verdoppelt wird, ist kein
    Detail:** Ohne die Verankerung zu kennen, gilt `r <= Spanne <= 2r`, und
    damit laesst sich eine Flaeche schon verwerfen, bevor die teure
    Verankerungspruefung laeuft. Gemessen am Testteil kostete die 190 von
    196 Sekunden, und 86 Prozent der Flaechen fallen vorher weg.

    Das Mass ist **richtungsfrei**, und das ist der Punkt. Zwei Fehler hat es
    hinter sich:

    * Zuerst stand hier das umschliessende Rechteck in beiden Achsrichtungen,
      wie im Konzept. Damit galt eine Bruecke als zu lang, die nur 6 mm
      spannte und 24 mm **entlang** ihrer Auflager breit war.
    * Dann die laengste Testlinie in der geschaetzten Brueckenrichtung
      (Entscheidung vom 10.10.2026). Am Abnahmefall zeigte sich das
      Spiegelbild: Treppenstufen von 0,15 mm Breite und 21 mm Laenge wurden
      als 21-mm-Bruecken gemeldet, weil die Richtung bei einem Splitter
      **entlang** laeuft statt quer -- 45 von 47 Meldungen mit Spanne ab
      10 mm waren schmaler als eine Voxelkante.

    Fuer eine rechteckige Bruecke liefert das neue Mass genau dasselbe wie
    das alte: Der Mittelpunkt eines `s` breiten Streifens ist `s/2` von jeder
    Seite entfernt, verdoppelt also `s`. Die Pflichtfaelle pruefen das mit.

    Gerechnet wird durch Einschachtelung: Gesucht ist der kleinste Radius, um
    den die Stuetzflaeche wachsen muss, um die ungestuetzte ganz zu decken.
    Als gedeckt gilt, was bis auf ein Zehntausendstel der Flaeche verschwunden
    ist -- exakt null waere ein Jagen auf numerische Splitter.
    """
    if stuetzflaeche.is_empty:
        # Ohne Stuetze haengt alles frei; ein Abstand dazu ist nicht
        # definiert. Als Mass bleibt der groesste Durchmesser der Flaeche.
        minx, miny, maxx, maxy = teil.bounds
        return float(math.hypot(maxx - minx, maxy - miny))

    import shapely  # noqa: PLC0415

    minx, miny, maxx, maxy = teil.bounds
    hoch = float(math.hypot(maxx - minx, maxy - miny))

    def gedeckt(radius: float) -> bool:
        # **Nur die Stuetze in der Naehe zaehlt.** Ein Punkt des Teils liegt hoechstens `radius`
        # von der Stuetze entfernt, wenn ein Stuetzpunkt in diesem Abstand liegt -- und der liegt
        # im Umschlag des Teils, um `radius` erweitert. Gepuffert wird also der Ausschnitt statt
        # der ganzen Schichtflaeche (gemessen am Test 1: 16,5 s von 54,8 s waren diese Puffer).
        nah = shapely.clip_by_rect(
            stuetzflaeche, minx - radius, miny - radius, maxx + radius, maxy + radius
        )
        return teil.difference(nah.buffer(radius)).area <= teil.area * 1e-4

    for _ in range(12):
        if gedeckt(hoch):
            break
        hoch *= 2.0
    else:
        # Sollte nicht vorkommen: Der Durchmesser der Flaeche ist eine obere
        # Schranke fuer jeden Abstand darin. Dann ist die Schranke das Mass.
        return hoch

    tief = 0.0
    while hoch - tief > genauigkeit_mm:
        mitte = 0.5 * (tief + hoch)
        if gedeckt(mitte):
            hoch = mitte
        else:
            tief = mitte
    return hoch


def pruefe_bruecken(
    netz,
    schichthoehe_mm: float,
    winkel_grad: float = 45.0,
    bruecken_laenge_mm: float = 10.0,
    linienabstand_mm: float | None = None,
) -> Brueckenbefund:
    """Prueft jedes ungestuetzte Stueck des Netzes auf Bruecke oder Ueberhang.

    Args:
        netz: Das fertige Dreiecksnetz im Druckkoordinatensystem.
        schichthoehe_mm: Schichthoehe des Druckers.
        winkel_grad: Wirksamer Ueberhangwinkel, von der Druckrichtung gemessen.
        bruecken_laenge_mm: Was der Drucker freitragend schafft.
        linienabstand_mm: Abstand der Testlinien; ohne Angabe eine halbe
            Schichthoehe.

    Returns:
        Der Befund mit allen Meldungen und der gesamten ungestuetzten Flaeche.

    Raises:
        ValueError: bei unsinnigen Vorgaben.
    """
    from shapely.geometry import Polygon  # noqa: PLC0415

    if schichthoehe_mm <= 0.0:
        raise ValueError(f"Die Schichthöhe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if not 0.0 <= winkel_grad < 90.0:
        raise ValueError(
            f"Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist {winkel_grad}."
        )
    if bruecken_laenge_mm < 0.0:
        raise ValueError(
            f"Die Brückenlänge darf nicht negativ sein, angegeben ist {bruecken_laenge_mm}."
        )
    abstand = linienabstand_mm if linienabstand_mm is not None else schichthoehe_mm / 2.0
    if abstand <= 0.0:
        raise ValueError(f"Der Linienabstand muss positiv sein, angegeben ist {abstand}.")

    hoehen, flaechen = _schichtpolygone(netz, schichthoehe_mm)
    wachstum = schichthoehe_mm * math.tan(math.radians(winkel_grad))
    grenze = _kruemelgrenze(schichthoehe_mm)

    meldungen: list[Meldung] = []
    ungestuetzt_gesamt = 0.0

    # Welche Schicht auf dem Bett liegt: die erste mit Flaeche, **nicht** die
    # mit dem Index 0. Die Schnitte liegen bei `z_unten + h/2 + k*h`, und bei
    # einem glatten Quader trifft schon der nullte das Bauteil -- dann sind
    # beide Zaehlweisen gleich. Bei einem Netz, dessen unterste Ebene keinen
    # geschlossenen Umriss ergibt, nicht: Die erste **echte** Schicht fand
    # eine leere unter sich, und ueber `getragen.is_empty` galt sie ganz als
    # ungestuetzt.
    #
    # Ein wirklich schwebendes Stueck weiter oben bleibt davon unberuehrt:
    # Unter ihm liegt eine nicht leere Schicht, naemlich der Hauptkoerper,
    # und die traegt es nicht -- es wird also weiter gemeldet.
    #
    # ACHTUNG, das deckt die Dellen einer geglaetteten Unterseite **nicht**
    # ab, und genau die haben am Testteil die Meldungen erzeugt: Das Netz
    # reichte bis z = -0,205 mm, der nullte Schnitt bei z = -0,105 erwischte
    # nur 121 mm^2 Dellen, der erste bei z = +0,095 dann die volle Flaeche
    # von 3439 mm^2 -- und die galt gegenueber 121 mm^2 als Ueberhang.
    # Ursache ist die Taubin-Glaettung, die die Unterseite wellig macht und
    # unter die Bettebene zieht. Das ist in `befunde.md` (11.10.2026) als
    # offener Punkt festgehalten, weil die Loesung in `zu_netz` liegt und
    # nicht hier.
    bett = next((nummer for nummer, f in enumerate(flaechen) if not f.is_empty), None)
    if bett is None:
        return Brueckenbefund(meldungen=(), schichten=len(flaechen), ungestuetzte_flaeche_mm2=0.0)

    for nummer, (hoehe, flaeche) in enumerate(zip(hoehen, flaechen, strict=True)):
        if nummer <= bett or flaeche.is_empty:
            continue
        getragen = flaechen[nummer - 1]
        stuetzflaeche = getragen.buffer(wachstum) if not getragen.is_empty else getragen
        ungestuetzt = flaeche if getragen.is_empty else flaeche.difference(stuetzflaeche)
        if ungestuetzt.is_empty:
            continue

        teile = [ungestuetzt] if isinstance(ungestuetzt, Polygon) else list(ungestuetzt.geoms)
        for teil in teile:
            if not isinstance(teil, Polygon) or teil.area <= grenze:
                continue
            ungestuetzt_gesamt += teil.area
            # **Zuerst das Billige.** Der Abstand zur Stuetze braucht die
            # Verankerung nicht, und es gilt `r <= Spanne <= 2r`. Liegt schon
            # `2r` unter der Untergrenze, kann keine Meldung mehr entstehen --
            # dann faellt der Verankerungstest weg, und der kostete gemessen
            # 190 von 196 Sekunden, waehrend die Einschachtelung hier 6
            # kostet. 86 Prozent der Flaechen fallen so vorher weg.
            r = _abstand_zur_stuetze(teil, stuetzflaeche, abstand)
            if 2.0 * r < SPANNE_UNTERGRENZE_SCHICHTEN * schichthoehe_mm:
                continue

            # Richtungsfrei gemessen, siehe `_abstand_zur_stuetze`. Dort steht
            # auch, welche beiden Fassungen davor standen und woran jede
            # gescheitert ist. Verdoppelt wird bei beidseitiger Verankerung:
            # Der entfernteste Punkt einer Bruecke liegt in ihrer Mitte, also
            # eine halbe Spannweite von jeder Seite.
            offen = _offene_enden(teil, stuetzflaeche, abstand)
            laenge = r if offen > 0 else 2.0 * r
            ort = (float(teil.centroid.x), float(teil.centroid.y))

            # Was zu kurz spannt, um dem Drucker etwas abzuverlangen, wird
            # nicht gemeldet. Die Flaeche zaehlt trotzdem mit -- sie ist eine
            # Auskunft, kein Urteil.
            if laenge < SPANNE_UNTERGRENZE_SCHICHTEN * schichthoehe_mm:
                continue

            # Entartete Splitter aussieben. Gemessen wird die mittlere Breite
            # als Flaeche durch Spanne; fuer diesen Zweck genuegt das, und die
            # Unterscheidung zur kleinsten Breite faengt erst bei verwinkelten
            # Flaechen an.
            if teil.area / laenge < BREITE_UNTERGRENZE_SCHICHTEN * schichthoehe_mm:
                continue

            # Beidseitig verankert ist eine Bruecke, einseitig ein Ueberhang.
            # Der haengt durch, also gilt fuer ihn die halbe Laenge.
            if offen > 0:
                if laenge > EINSEITIG_ANTEIL * bruecken_laenge_mm:
                    meldungen.append(
                        Meldung(
                            nummer,
                            float(hoehe),
                            "einseitig_zu_weit",
                            float(teil.area),
                            float(laenge),
                            ort,
                            teil,
                        )
                    )
            elif laenge > bruecken_laenge_mm:
                meldungen.append(
                    Meldung(
                        nummer,
                        float(hoehe),
                        "zu_lang",
                        float(teil.area),
                        float(laenge),
                        ort,
                        teil,
                    )
                )

    return Brueckenbefund(
        meldungen=tuple(meldungen),
        schichten=len(hoehen),
        ungestuetzte_flaeche_mm2=float(ungestuetzt_gesamt),
    )


VORGEGEBEN_ANTEIL = 0.9
"""So viel einer Stelle muss schon im Originalteil beanstandet sein, damit sie als vorgegeben
gilt [A]."""


def trenne_vorgegebene(
    befund: Brueckenbefund, original: Brueckenbefund, schichthoehe_mm: float
) -> Brueckenbefund:
    """Trennt ab, was schon das Originalteil in derselben Lage hat (Nutzer, 30.12.2026).

    Runde Augen auf dem Bett, Decken von Bohrungen und Senkungen gibt das Bauteil vor; die
    Optimierung kann sie nicht aendern. Verglichen wird je Stelle mit den **beanstandeten** Stellen
    des Originals, hoechstens eine Schicht hoeher oder tiefer (die Schnitte beider Netze muessen
    nicht auf gleicher Hoehe liegen). Vorgegeben ist sie nur, wenn sie

    - zu `VORGEGEBEN_ANTEIL` darauf liegt (um eine Schichthoehe erweitert),
    - hoechstens eine Schichthoehe weiter spannt und
    - nicht von einer Bruecke zum einseitigen Ueberhang wurde.

    Sonst hat die Optimierung eine Stuetze weggenommen, und die Stelle bleibt beanstandet.
    """
    from shapely import unary_union  # noqa: PLC0415

    bleibt: list[Meldung] = []
    vorgegeben: list[Meldung] = []
    for m in befund.meldungen:
        partner = [
            o
            for o in original.meldungen
            if abs(o.hoehe_mm - m.hoehe_mm) <= 1.01 * schichthoehe_mm
            and (o.art == "einseitig_zu_weit" or m.art == "zu_lang")
            and m.laenge_mm <= o.laenge_mm + schichthoehe_mm
            and o.umriss.intersects(m.umriss)
        ]
        gemeinsam = 0.0
        if partner:
            flaeche = unary_union([o.umriss for o in partner]).buffer(schichthoehe_mm)
            gemeinsam = float(flaeche.intersection(m.umriss).area)
        ziel = vorgegeben if gemeinsam >= VORGEGEBEN_ANTEIL * m.umriss.area else bleibt
        ziel.append(m)
    return replace(befund, meldungen=tuple(bleibt), vorgegeben=tuple(vorgegeben))


__all__ = ["Brueckenbefund", "Meldung", "pruefe_bruecken", "trenne_vorgegebene"]
