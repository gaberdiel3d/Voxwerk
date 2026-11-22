# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die schnellere Verankerungsprüfung der Brücken zählt dieselben offenen Enden (15.11.2026).

Anlass: Am Test 1 (25 Iterationen) kostete `pruefe_bruecken` 123,8 s von 214 s des Laufs, davon
rund 88 % in `_offene_enden` (Testlinien je Winkel und Abstand zur Stütze je Ende, alles einzeln in
Python). Die neue Fassung rechnet je Winkel mit Feldern (`shapely` 2) und hört auf, sobald eine
Richtung null offene Enden hat.

Maßstab ist die **eingefrorene alte Fassung** unten (wörtlich aus dem Stand vom 14.11.2026): Gezählt
wird eine ganze Zahl, sie muss in jedem Fall gleich sein.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("shapely")
from shapely.affinity import rotate  # noqa: E402
from shapely.geometry import LineString, Point, Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from voxwerk.manufacturing import brueckenpruefung as bp  # noqa: E402

# --- eingefroren: die Fassung vor der Beschleunigung ------------------------------------------


def _testlinien_alt(flaeche, winkel_grad: float, abstand_mm: float):
    mitte = flaeche.centroid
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


def _enden_in_der_luft_alt(abschnitte, stuetzflaeche) -> int:
    offen = 0
    for stueck in abschnitte:
        for x, y in (stueck.coords[0], stueck.coords[-1]):
            if stuetzflaeche.distance(Point(x, y)) > bp.RANDTOLERANZ_MM:
                offen += 1
    return offen


def _offene_enden_alt(flaeche, stuetzflaeche, abstand_mm: float) -> int:
    winkel = np.arange(0.0, 180.0, bp.WINKELSCHRITT_GRAD)
    bewertet = []
    for w in winkel:
        abschnitte = _testlinien_alt(flaeche, float(w), abstand_mm)
        bewertet.append((float(w), _enden_in_der_luft_alt(abschnitte, stuetzflaeche), abschnitte))
    rand = flaeche.exterior
    frei = rand.difference(stuetzflaeche.buffer(bp.RANDTOLERANZ_MM)).length
    if frei <= 0.01 * rand.length:
        ecken = np.asarray(flaeche.minimum_rotated_rectangle.exterior.coords)[:4]
        kanten = np.diff(np.vstack([ecken, ecken[:1]]), axis=0)
        laengen = np.linalg.norm(kanten, axis=1)
        lang = kanten[int(np.argmax(laengen))]
        quer = math.degrees(math.atan2(lang[1], lang[0])) + 90.0
        gewaehlt = min(bewertet, key=lambda b: abs(((b[0] - quer + 90.0) % 180.0) - 90.0))
        return gewaehlt[1]
    return min(bewertet, key=lambda b: b[1])[1]


def _abstand_zur_stuetze_alt(teil, stuetzflaeche, genauigkeit_mm: float) -> float:
    if stuetzflaeche.is_empty:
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
        return hoch
    tief = 0.0
    while hoch - tief > genauigkeit_mm:
        mitte = 0.5 * (tief + hoch)
        if gedeckt(mitte):
            hoch = mitte
        else:
            tief = mitte
    return hoch


# --- Fälle -------------------------------------------------------------------------------------


def _zufallsflaeche(rng: np.random.Generator) -> Polygon:
    """Eine Fläche aus ein paar Rechtecken und Scheiben, manchmal mit Loch."""
    teile = []
    for _ in range(int(rng.integers(1, 4))):
        x, y = rng.uniform(0, 20, 2)
        if rng.random() < 0.5:
            teile.append(Polygon.from_bounds(x, y, x + rng.uniform(3, 14), y + rng.uniform(2, 10)))
        else:
            teile.append(Point(x + 5, y + 5).buffer(rng.uniform(2, 7), quad_segs=8))
    flaeche = unary_union(teile)
    if flaeche.geom_type != "Polygon":
        flaeche = max(flaeche.geoms, key=lambda g: g.area)
    if rng.random() < 0.3 and flaeche.area > 40:
        loch = flaeche.centroid.buffer(1.2, quad_segs=6)
        flaeche = flaeche.difference(loch)
        if flaeche.geom_type != "Polygon":
            flaeche = max(flaeche.geoms, key=lambda g: g.area)
    return flaeche


def _faelle(anzahl: int = 40):
    rng = np.random.default_rng(20261115)
    for nummer in range(anzahl):
        flaeche = _zufallsflaeche(rng)
        art = nummer % 5
        if art == 0:  # keine Stütze: alles hängt
            stuetz = Polygon()
        elif art == 1:  # Stütze deckt alles: rundum verankert
            stuetz = flaeche.buffer(0.5)
        elif art == 2:  # Stütze an einer Seite
            minx, miny, maxx, maxy = flaeche.bounds
            stuetz = Polygon.from_bounds(minx - 3, miny - 3, minx + (maxx - minx) * 0.3, maxy + 3)
        elif art == 3:  # Stütze an zwei gegenüberliegenden Seiten (eine Brücke)
            minx, miny, maxx, maxy = flaeche.bounds
            b = maxx - minx
            stuetz = unary_union(
                [
                    Polygon.from_bounds(minx - 3, miny - 3, minx + 0.2 * b, maxy + 3),
                    Polygon.from_bounds(maxx - 0.2 * b, miny - 3, maxx + 3, maxy + 3),
                ]
            )
        else:  # Stütze irgendwo
            stuetz = _zufallsflaeche(rng)
        yield nummer, flaeche, stuetz


class TestGleicheZahl:
    @pytest.mark.parametrize("abstand", [0.1, 0.25])
    def test_offene_enden_stimmen_in_allen_faellen(self, abstand: float) -> None:
        verschieden = []
        for nummer, flaeche, stuetz in _faelle():
            alt = _offene_enden_alt(flaeche, stuetz, abstand)
            neu = bp._offene_enden(flaeche, stuetz, abstand)
            if alt != neu:
                verschieden.append((nummer, alt, neu))
        assert not verschieden, verschieden

    def test_die_faelle_decken_beide_zweige_und_beide_ausgaenge_ab(self) -> None:
        """Ohne Vielfalt prüft der Vergleich nichts: null und nicht null, rundum und nicht."""
        werte = {bp._offene_enden(f, s, 0.25) for _, f, s in _faelle()}
        assert 0 in werte and max(werte) > 0
        rundum = [
            f.exterior.difference(s.buffer(bp.RANDTOLERANZ_MM)).length <= 0.01 * f.exterior.length
            for _, f, s in _faelle()
        ]
        assert any(rundum) and not all(rundum)

    def test_die_enden_je_winkel_stimmen_einzeln(self) -> None:
        """Nicht nur das Minimum: Die Zahl je Winkel ist gleich."""
        abweichungen = []
        for nummer, flaeche, stuetz in list(_faelle(15)):
            for w in (0.0, 15.0, 45.0, 90.0, 135.0):
                alt = _enden_in_der_luft_alt(_testlinien_alt(flaeche, w, 0.25), stuetz)
                enden = bp._enden_der_testlinien(flaeche, w, 0.25)
                neu = bp._zaehle_in_der_luft(enden, stuetz)
                if alt != neu:
                    abweichungen.append((nummer, w, alt, neu))
        assert not abweichungen, abweichungen

    def test_eine_leere_stuetze_zaehlt_wie_vorher(self) -> None:
        flaeche = Polygon.from_bounds(0, 0, 10, 4)
        assert bp._offene_enden(flaeche, Polygon(), 0.25) == _offene_enden_alt(
            flaeche, Polygon(), 0.25
        )

    def test_eine_nicht_endliche_flaeche_ergibt_keine_enden(self) -> None:
        assert bp._enden_der_testlinien(Polygon(), 0.0, 0.25).shape == (0, 2)


class TestGanzeBrueckenpruefung:
    def test_der_befund_einer_ueberbrueckung_ist_unveraendert(self) -> None:
        """Zwei Pfeiler und eine Platte darüber: die Brücke wird so lang gemeldet wie gemessen."""
        trimesh = pytest.importorskip("trimesh")
        pfeiler_a = trimesh.creation.box(
            extents=(4, 10, 6), transform=trimesh.transformations.translation_matrix((2, 5, 3))
        )
        pfeiler_b = trimesh.creation.box(
            extents=(4, 10, 6), transform=trimesh.transformations.translation_matrix((26, 5, 3))
        )
        platte = trimesh.creation.box(
            extents=(28, 10, 2), transform=trimesh.transformations.translation_matrix((14, 5, 7))
        )
        netz = trimesh.util.concatenate([pfeiler_a, pfeiler_b, platte])
        befund = bp.pruefe_bruecken(netz, schichthoehe_mm=0.4, bruecken_laenge_mm=10.0)
        zu_lang = [m for m in befund.meldungen if m.art == "zu_lang"]
        assert zu_lang, "Eine 20 mm weite Brücke bei erlaubten 10 mm muss gemeldet werden."
        # Gemessen mit der alten Fassung (14.11.2026): eine Meldung, 19,28 mm (die Stütze wächst je
        # Schicht um h tan(45 Grad), also etwas weniger als die 20 mm zwischen den Pfeilern).
        assert len(befund.meldungen) == 1
        assert zu_lang[0].laenge_mm == pytest.approx(19.28, abs=0.05)


class TestGleicherAbstand:
    def test_der_abstand_zur_stuetze_ist_in_allen_faellen_gleich(self) -> None:
        verschieden = []
        for nummer, flaeche, stuetz in _faelle(60):
            alt = _abstand_zur_stuetze_alt(flaeche, stuetz, 0.1)
            neu = bp._abstand_zur_stuetze(flaeche, stuetz, 0.1)
            if alt != neu:
                verschieden.append((nummer, alt, neu))
        assert not verschieden, verschieden

    def test_eine_weit_entfernte_stuetze_aendert_nichts(self) -> None:
        """Die Stütze weit weg vom Teil darf das Ergebnis nicht beeinflussen (Ausschnitt)."""
        teil = Polygon.from_bounds(0, 0, 8, 3)
        nah = Polygon.from_bounds(-2, -1, 1, 4)
        fern = Polygon.from_bounds(500, 500, 520, 520)
        stuetz = unary_union([nah, fern])
        assert bp._abstand_zur_stuetze(teil, stuetz, 0.05) == _abstand_zur_stuetze_alt(
            teil, stuetz, 0.05
        )
