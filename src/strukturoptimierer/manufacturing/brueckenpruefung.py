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
from dataclasses import dataclass

import numpy as np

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


@dataclass(frozen=True)
class Brueckenbefund:
    """Was die Pruefung ueber das ganze Netz sagt."""

    meldungen: tuple[Meldung, ...]
    schichten: int
    ungestuetzte_flaeche_mm2: float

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
        polygone = [p for p in pfad.polygons_full if p.area > 0.0]
        flaechen.append(MultiPolygon(polygone) if polygone else MultiPolygon())
    return list(hoehen), flaechen


def _testlinien(flaeche, winkel_grad: float, abstand_mm: float):
    """Parallele Schnittlinien durch die Flaeche, quer zu `winkel_grad`.

    Die Linien laufen in Brueckenrichtung; geprueft wird, worauf ihre Enden
    fallen. Zurueck kommen die einzelnen Abschnitte innerhalb der Flaeche.
    """
    from shapely.affinity import rotate  # noqa: PLC0415
    from shapely.geometry import LineString  # noqa: PLC0415

    mitte = flaeche.centroid
    # In gedrehten Koordinaten rechnen ist einfacher als schraege Linien zu bauen.
    gedreht = rotate(flaeche, -winkel_grad, origin=mitte, use_radians=False)
    x0, y0, x1, y1 = gedreht.bounds
    if not np.isfinite([x0, y0, x1, y1]).all():
        return []
    abschnitte = []
    for y in np.arange(y0 + abstand_mm / 2.0, y1, abstand_mm):
        linie = LineString([(x0 - 1.0, y), (x1 + 1.0, y)])
        teil = linie.intersection(gedreht)
        if teil.is_empty:
            continue
        stuecke = [teil] if teil.geom_type == "LineString" else list(teil.geoms)
        for stueck in stuecke:
            if stueck.geom_type != "LineString" or stueck.length <= 0.0:
                continue
            abschnitte.append(rotate(stueck, winkel_grad, origin=mitte, use_radians=False))
    return abschnitte


# Die Enden der Testlinien liegen genau auf dem Rand der Stuetzflaeche; eine
# Beruehrung auf dieser Kante darf nicht an Rundung scheitern.
RANDTOLERANZ_MM = 1e-6


def _enden_in_der_luft(abschnitte, stuetzflaeche) -> int:
    """Wie viele Linienenden nicht auf gestuetztem Material landen.

    Geprueft wird gegen die **vergroesserte** Flaeche der Schicht darunter,
    nicht gegen die rohe. Das ist kein Detail, sondern notwendig: Die
    ungestuetzte Flaeche ist als Differenz zu genau dieser vergroesserten
    Flaeche gebildet. Ihre Raender liegen also per Konstruktion
    `h_s * tan(theta)` von der rohen Schnittflaeche entfernt -- gegen die
    geprueft waere kein einziges Ende je verankert, auch bei einer
    einwandfreien Bruecke nicht.
    """
    from shapely.geometry import Point  # noqa: PLC0415

    offen = 0
    for stueck in abschnitte:
        for x, y in (stueck.coords[0], stueck.coords[-1]):
            if stuetzflaeche.distance(Point(x, y)) > RANDTOLERANZ_MM:
                offen += 1
    return offen


def _offene_enden(flaeche, stuetzflaeche, abstand_mm: float) -> int:
    """Wie viele Linienenden in der besten Richtung noch in der Luft haengen.

    Null heisst: Es gibt eine Richtung, in der **kein** Ende in der Luft
    haengt -- die Flaeche ist in dieser Richtung beidseitig verankert, also
    eine Bruecke. Das ist die Regel von PrusaSlicer.

    Die Richtung selbst wird nicht mehr zurueckgegeben: Die freie Spanne wird
    seit dem 11.10.2026 richtungsfrei gemessen (siehe `_freie_spanne`), und
    eine Richtung, die niemand mehr braucht, soll auch niemand bekommen.
    Gebraucht wird sie nur noch **hier**, um die Verankerung zu entscheiden.
    """
    winkel = np.arange(0.0, 180.0, WINKELSCHRITT_GRAD)
    bewertet = []
    for w in winkel:
        abschnitte = _testlinien(flaeche, float(w), abstand_mm)
        bewertet.append((float(w), _enden_in_der_luft(abschnitte, stuetzflaeche), abschnitte))

    # "Rundum verankert" ist eine Eigenschaft der **Flaeche**, nicht einer
    # Richtung: Liegt ihr ganzer Rand an gestuetztem Material? Das zuerst an
    # einer Richtung festzumachen waere ein Zirkelschluss -- man waehlt die
    # Richtung danach aus und bekommt dann unter Umstaenden doch offene Enden,
    # weil die geometrisch kuerzeste Richtung eine andere ist.
    rand = flaeche.exterior
    frei = rand.difference(stuetzflaeche.buffer(RANDTOLERANZ_MM)).length
    if frei <= 0.01 * rand.length:
        # Quer zur laengeren Hauptachse des kleinsten umschliessenden Rechtecks.
        ecken = np.asarray(flaeche.minimum_rotated_rectangle.exterior.coords)[:4]
        kanten = np.diff(np.vstack([ecken, ecken[:1]]), axis=0)
        laengen = np.linalg.norm(kanten, axis=1)
        lang = kanten[int(np.argmax(laengen))]
        quer = math.degrees(math.atan2(lang[1], lang[0])) + 90.0
        gewaehlt = min(bewertet, key=lambda b: abs(((b[0] - quer + 90.0) % 180.0) - 90.0))
        return gewaehlt[1]
    return min(bewertet, key=lambda b: b[1])[1]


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

    def gedeckt(radius: float) -> bool:
        return teil.difference(stuetzflaeche.buffer(radius)).area <= teil.area * 1e-4

    minx, miny, maxx, maxy = teil.bounds
    hoch = float(math.hypot(maxx - minx, maxy - miny))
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
        raise ValueError(f"Die Schichthoehe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if not 0.0 <= winkel_grad < 90.0:
        raise ValueError(
            f"Der Ueberhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist {winkel_grad}."
        )
    if bruecken_laenge_mm < 0.0:
        raise ValueError(
            f"Die Brueckenlaenge darf nicht negativ sein, angegeben ist {bruecken_laenge_mm}."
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
                        )
                    )
            elif laenge > bruecken_laenge_mm:
                meldungen.append(
                    Meldung(nummer, float(hoehe), "zu_lang", float(teil.area), float(laenge), ort)
                )

    return Brueckenbefund(
        meldungen=tuple(meldungen),
        schichten=len(hoehen),
        ungestuetzte_flaeche_mm2=float(ungestuetzt_gesamt),
    )


__all__ = ["Brueckenbefund", "Meldung", "pruefe_bruecken"]
