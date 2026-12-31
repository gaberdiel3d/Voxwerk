# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Vom Dichtefeld zum druckbaren Netz: Isoflaeche, Glaettung, Pruefung.

Konzept, "Nachbearbeitung": "Schwelle per Bisektion so, dass das Netzvolumen
dem Zielvolumen plus dem Voxelvolumen der geschuetzten Zonen entspricht (das
Dichtefeld enthaelt die festen Elemente mit Dichte 1). Isoflaeche per Marching
Cubes (scikit-image), Taubin-Glaettung (trimesh; weniger Schrumpfung als
Laplace-Glaettung), Reparatur, Netzpruefung (wasserdicht, Mindestdurchmesser
je Schicht ...)."

Konzept, M3: "Schwelle per Bisektion auf das geglaettete Netzvolumen
(Marching Cubes interpoliert zwischen Elementmitten, deshalb nicht auf die
Voxelzahl); Polster um das Feld; Flaechen nach aussen; Taubin."

**Keine Reparatur mit pymeshfix.** Das Paket steht unter AGPL-3 und wuerde die
Weitergabe einschraenken; entschieden am 04.10.2026, siehe `docs/befunde.md`.
An seine Stelle tritt `pruefe_netz`: Mit Polster liefert Marching Cubes ein
geschlossenes Netz, und wenn doch einmal nicht, wird das gemeldet statt still
geflickt.

Drei Punkte, an denen sich hier leicht ein Fehler einnistet:

1. **Das Polster.** Ohne eine Lage Nullen rings um das Feld schneidet die
   Isoflaeche den Rand an und das Netz ist offen. Das Konzept fuehrt das
   eigens unter den Fallstricken.
2. **Die Lage.** Das Dichtefeld sitzt auf den Element**mitten**. Marching
   Cubes zaehlt in Feldindizes; zwischen beiden liegt eine halbe Voxelkante.
3. **Die Achsenreihenfolge.** Das Feld hat die Form (nelz, nely, nelx), die
   Eckpunkte kommen in derselben Reihenfolge zurueck und muessen auf
   (x, y, z) gedreht werden.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from voxwerk.config.pruefung import FELDGLAETTUNG_STANDARD, GLAETTUNG_STANDARD
from voxwerk.core.problem import Gitter

# Interne Konstanten (Konzept: "Interne Programmkonstanten sind im Konzept
# dokumentiert und stehen im Bericht").
#
# Taubin wechselt zwei Schritte ab: einen glaettenden mit `lamb` und einen
# aufweitenden mit `nu`. Weil der zweite das Schrumpfen des ersten wieder
# aufhebt, bleibt das Bauteil nahe an seiner Groesse -- das ist der Grund,
# warum das Konzept Taubin und nicht Laplace vorsieht. Die Werte sind die
# ueblichen aus der Veroeffentlichung von Taubin.
SCHWELLE = 0.5
"""Die Schwelle, ab der Dichte als Material gilt, wenn keine gesucht wird.

Sie stand als Zahl in der Signatur. Seit der Lauf die Schwelle per
Bisektion auf das Zielvolumen sucht (),
ist sie der **Rückfall** -- und ein Rückfall gehört benannt.
"""

FELDGLAETTUNG_VOXEL = FELDGLAETTUNG_STANDARD
"""Voreinstellung der Breite (Standardabweichung) des Gauß-Filters auf dem Feld vor Marching Cubes,
in Voxelkanten; einstellbar in `experte.feldglaettung_voxel` (`config.pruefung.lies_feldglaettung`).

Konzept, Nachbearbeitung: "Schwelle, Glättung des Feldes, Marching Cubes, Taubin". Das fast binäre
Feld gab Stufen an schrägen Flächen und Riefen an Streben, die Taubin (volumenhaltend) nicht
wegnimmt. Gemessen am Fontblock (28.11.2026, gleiches Netzvolumen): 0 / 1 / 1,5 Voxel ergaben
14 / 1 / 1 Körper vor dem Entfernen der Krümel; 1,5 sah am rundesten aus, die Wahl ist eine
Entscheidung des Nutzers nach Bildern [A]. Bohrungen und geschützte Zonen kommen danach exakt aus
dem CAD und werden davon nicht berührt."""

AUFLAGE_BAND = 2.0
"""Über so vielen Filterbreiten über der untersten Materialschicht wird die Feldglättung linear
eingeblendet (darunter ungeglättet). Erprobungswert [A], siehe `glaette_feld`."""

ORTSSCHWELLE_AB_VOXEL = 1.5
"""Über dieser Filterbreite gilt die örtliche Schwelle (`_mit_ortsschwelle`), bis dahin der reine
Gauß-Filter. Gemessen (31.12.2026): Bis 1,5 riss an vier Teilen nichts, und die örtliche Schwelle
gab dem Fontblock dort fünf Startinseln statt keiner."""

ORTSSCHWELLE_RUNDEN = 2
"""So oft wird die örtliche Schwelle nachgeführt. Gemessen bei Breite 3: Nach einer Runde rissen
am U-Halter noch sechs Verbindungen (dünne Wand neben dickem Teil), nach zwei keine; jede weitere
lässt an flachen Schrägen mehr von den Voxelstufen stehen."""

ORTSSCHWELLE_MIN_STEIGUNG = 0.15
"""Untergrenze der Steigung an der Oberfläche, bezogen auf eine ebene Fläche [A]."""

RISS_UMGEBUNG_VOXEL = 3
"""So weit um eine verschwundene Stelle wird gesucht, ob ihre Enden noch verbunden sind [A]."""

GLAETTUNGSSCHRITTE = GLAETTUNG_STANDARD
TAUBIN_LAMBDA = 0.5
TAUBIN_NU = 0.53

# Grenzen und Schrittzahl der Bisektion auf die Schwelle.
SCHWELLE_MIN = 1e-4
SCHWELLE_MAX = 1.0 - 1e-4
BISEKTION_SCHRITTE = 60
BISEKTION_TOLERANZ = 1e-4

# Wie tief unter der Bettebene der zweite Schnittversuch liegt, wenn der Schnitt genau auf der
# Ebene ein offenes Netz ergibt (Knoten praktisch auf der Ebene). Gemessen: 1e-5 und darunter
# half nicht immer, 1e-4 bis 1e-2 mm gaben bei allen geprüften Schwellen ein geschlossenes Netz;
# 1 µm ist klein gegen jede Schichthöhe.
BETT_VERSATZ_MM = 1e-3


def _feld_in_gitterform(dichte: np.ndarray, gitter: Gitter) -> np.ndarray:
    """Bringt ein Dichtefeld auf die Form (nelz, nely, nelx)."""
    werte = np.asarray(dichte, dtype=np.float64)
    if werte.ndim == 1:
        if werte.size != gitter.nel:
            raise ValueError(
                f"Das Dichtefeld hat {werte.size} Werte, das Gitter {gitter.nel} Elemente."
            )
        return werte.reshape(gitter.nelz, gitter.nely, gitter.nelx)
    if werte.shape != (gitter.nelz, gitter.nely, gitter.nelx):
        raise ValueError(
            f"Das Dichtefeld hat die Form {werte.shape}, erwartet wird "
            f"{(gitter.nelz, gitter.nely, gitter.nelx)}."
        )
    return werte


def gerissene_verbindungen(roh: np.ndarray, glatt: np.ndarray, schwelle: float) -> int:
    """Wie viele Verbindungen des rohen Felds im geglätteten fehlen.

    Verfolgt wird die Mittellinie des Materials (`skimage.morphology.skeletonize`). Ein
    verschwundenes Stück davon ist ein Riss, wenn es stehen gebliebene Enden verband, die in
    seiner Umgebung (`RISS_UMGEBUNG_VOXEL`) nun getrennt sind. Die Zahl der Körper genügt dafür
    nicht: Über einen anderen Weg kann das Bauteil ein Stück bleiben (Component7, 30.12.2026).

    Args:
        roh: Das Feld vor der Glättung, Form (nelz, nely, nelx); Material ab `SCHWELLE`.
        glatt: Das Feld danach, gleiche Form; Material ab `schwelle`.
    """
    from scipy import ndimage
    from skimage.morphology import skeletonize

    linie = skeletonize(roh >= SCHWELLE) > 0
    steht = glatt >= schwelle
    nachbarn = np.ones((3, 3, 3), dtype=bool)
    stuecke, anzahl = ndimage.label(linie & ~steht, structure=nachbarn)
    rand = RISS_UMGEBUNG_VOXEL + 1
    risse = 0
    for nummer, kasten in enumerate(ndimage.find_objects(stuecke, anzahl), start=1):
        weit = tuple(slice(max(0, s.start - rand), s.stop + rand) for s in kasten)
        stueck = stuecke[weit] == nummer
        enden = ndimage.binary_dilation(stueck, nachbarn) & linie[weit] & steht[weit]
        nah = ndimage.binary_dilation(stueck, nachbarn, iterations=RISS_UMGEBUNG_VOXEL)
        teile, _ = ndimage.label(nah & steht[weit], structure=nachbarn)
        risse += int(np.unique(teile[enden]).size >= 2)
    return risse


def _wert_auf_der_flaeche(roh: np.ndarray, feld: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Zahl der Durchgänge der rohen Oberfläche und Summe von `feld` dort, je Voxel.

    Ein Durchgang liegt zwischen zwei Nachbarn, von denen einer Material ist; beide Felder werden
    dazwischen linear verlaufend angenommen. Er zählt je zur Hälfte für beide Nachbarn.
    """
    zahl = np.zeros_like(feld)
    summe = np.zeros_like(feld)
    for achse in range(3):
        a = tuple(slice(None, -1) if i == achse else slice(None) for i in range(3))
        b = tuple(slice(1, None) if i == achse else slice(None) for i in range(3))
        durch = (roh[a] >= SCHWELLE) != (roh[b] >= SCHWELLE)
        ort = np.where(durch, (SCHWELLE - roh[a]) / np.where(durch, roh[b] - roh[a], 1.0), 0.0)
        wert = np.where(durch, (1.0 - ort) * feld[a] + ort * feld[b], 0.0)
        for seite in (a, b):
            zahl[seite] += 0.5 * durch
            summe[seite] += 0.5 * wert
    return zahl, summe


def _mit_ortsschwelle(roh: np.ndarray, sigma: float) -> np.ndarray:
    """Gauß-Filter der Breite `sigma`, danach so verschoben, dass die Oberfläche liegen bleibt.

    Der Filter mischt einem dünnen Arm Luft bei; sein Wert sinkt, und mit einer festen Schwelle
    wird er dünner oder verschwindet. An einem Spalt ist es umgekehrt. Deshalb wird gemessen,
    welchen Wert das geglättete Feld auf der Oberfläche des rohen im Mittel der Umgebung hat
    (Gauß-Gewicht, Breite `sigma`), und das Feld so verschoben, dass dort `SCHWELLE` steht. Über
    die Umgebung gemittelt bleiben Voxelstufen darin weg. Die Teilung durch die Steigung an der
    Oberfläche sorgt dafür, dass eine geänderte Schwelle dünne und dicke Stellen gleich weit
    verschiebt.
    """
    from scipy import ndimage

    def umgebung(x: np.ndarray) -> np.ndarray:
        return ndimage.gaussian_filter(x, sigma, mode="nearest")

    # Fern jeder Oberfläche überwiegt dieses Gewicht: dort keine Verschiebung.
    fern = 1e-4
    glatt = umgebung(roh)
    zahl, summe = _wert_auf_der_flaeche(roh, glatt)
    gewicht = umgebung(zahl) + fern
    eben = 1.0 / (sigma * math.sqrt(2.0 * math.pi))
    steigung = ndimage.gaussian_gradient_magnitude(roh, sigma, mode="nearest") / eben
    steigung = (umgebung(zahl * steigung) + fern) / gewicht
    glatt = SCHWELLE + (glatt - (umgebung(summe) + fern * SCHWELLE) / gewicht) / np.maximum(
        steigung, ORTSSCHWELLE_MIN_STEIGUNG
    )
    for _ in range(ORTSSCHWELLE_RUNDEN - 1):
        _, summe = _wert_auf_der_flaeche(roh, glatt)
        glatt = glatt + SCHWELLE - (umgebung(summe) + fern * SCHWELLE) / gewicht
    return glatt


def _gefiltert(feld: np.ndarray, sigma: float) -> np.ndarray:
    """Gauß-Filter, über `ORTSSCHWELLE_AB_VOXEL` mit örtlicher Schwelle."""
    from scipy import ndimage

    if sigma <= ORTSSCHWELLE_AB_VOXEL:
        return ndimage.gaussian_filter(feld, sigma, mode="nearest")
    return _mit_ortsschwelle(feld, sigma)


def glaette_feld(
    dichte: np.ndarray,
    gitter: Gitter,
    sigma_voxel: float = FELDGLAETTUNG_VOXEL,
    *,
    auflage: bool = True,
) -> np.ndarray:
    """Glättet das Dichtefeld mit einem Gauß-Filter, bevor die Isofläche entsteht.

    Am Gitterrand wird der Randwert fortgesetzt (``mode="nearest"``): Eine Fläche des Bauteils
    auf dem Rand des Entwurfsraums bleibt dort, statt nach innen zu wandern. `sigma_voxel` 0
    gibt eine Kopie zurück.

    **Die Oberfläche bleibt im Mittel, wo sie war** (31.12.2026): Bei starker Glättung gilt eine
    örtliche Schwelle, sonst verschwinden dünne Arme (`_mit_ortsschwelle`).

    **Die Auflage bleibt flach.** Geglättet wird erst ab der untersten Schicht mit Material
    (Dichte ab `SCHWELLE`), und unter ihr rechnet der Filter, als ginge diese Schicht ins Bett
    weiter. Rundum geglättet hob sich die Auflage vom Bett, und die ersten Schichten wurden
    Überhang (gemessen 28.11.2026: Welle 0 auf 3, Wippe 1 auf 3 beanstandete Brücken, alle in
    Schicht 1 bis 3; tiefster Punkt der Welle 0,3 mm über dem Bett). Schichten darunter bleiben,
    wie sie sind.

    **Ohne Druckbett (`auflage` False, isotropes Bauteil) gibt es keine Auflage:** dann wird das
    ganze Feld gleich geglättet (29.11.2026; vorher galt das Band auch dort).

    Returns:
        Das geglättete Feld, Form (nel,), Werte zwischen 0 und 1.

    Raises:
        ValueError: bei negativer oder nicht endlicher Breite, oder wenn das Feld nicht zum
            Gitter passt.
    """
    if not math.isfinite(sigma_voxel) or sigma_voxel < 0.0:
        raise ValueError(
            "Die Glättung des Dichtefelds muss eine Breite von null oder mehr Voxelkanten "
            f"haben, angegeben ist {sigma_voxel}."
        )
    feld = _feld_in_gitterform(dichte, gitter)
    if sigma_voxel == 0.0:
        return feld.ravel().copy()
    if not auflage:
        return np.clip(_gefiltert(feld, float(sigma_voxel)), 0.0, 1.0).ravel()
    hat_material = np.any(feld >= SCHWELLE, axis=(1, 2))
    unten = int(np.argmax(hat_material)) if np.any(hat_material) else 0
    glatt = feld.copy()
    # `nearest` am unteren Rand des Ausschnitts setzt die Auflageschicht ins Bett fort.
    glatt[unten:] = _gefiltert(feld[unten:], float(sigma_voxel))
    # Über dem Bett erst nach und nach einblenden: ungeglättet in der Auflage, voll geglättet ab
    # `AUFLAGE_BAND` Filterbreiten darüber.
    schicht = np.arange(feld.shape[0], dtype=np.float64) - unten
    anteil = np.clip(schicht / (AUFLAGE_BAND * float(sigma_voxel)), 0.0, 1.0)[:, None, None]
    glatt = anteil * glatt + (1.0 - anteil) * feld
    return np.clip(glatt, 0.0, 1.0).ravel()


def fuelle_geschlossene_hohlraeume(
    dichte: np.ndarray, gitter: Gitter, leer: np.ndarray, schwelle: float = SCHWELLE
) -> tuple[np.ndarray, int]:
    """Füllt Hohlräume, die vollständig von Material umschlossen sind.

    Ein Hohlraum (zusammenhängend über Flächen, Dichte unter `schwelle`) ohne Verbindung zum
    Gitterrand ist ein geschlossener Luftraum im Druckteil: Überhänge darin lassen sich nicht
    stützen, und die Netzprüfung zählte ihn als eigenen Körper. Er wird mit Dichte eins gefüllt.
    **Hohlräume, die ein Element der leeren Zone enthalten, bleiben**: Das ist Geometrie des Nutzers
    (ein geschlossener Hohlraum im CAD-Körper), kein Ergebnis der Optimierung.

    Returns:
        Das Dichtefeld, Form (nel,), und die Zahl der gefüllten Elemente.

    Raises:
        ValueError: wenn Feld oder Maske nicht zum Gitter passen.
    """
    from scipy import ndimage

    feld = _feld_in_gitterform(dichte, gitter)
    leer_feld = _feld_in_gitterform(np.asarray(leer, dtype=np.float64), gitter) > 0.5
    hohl = feld < schwelle
    etiketten, anzahl = ndimage.label(hohl)  # Flächennachbarn (6er)
    if anzahl == 0:
        return feld.ravel().copy(), 0
    offen = np.zeros(anzahl + 1, dtype=bool)
    for achse in range(3):
        for rand in (0, -1):
            offen[np.unique(np.take(etiketten, rand, axis=achse))] = True
    offen[np.unique(etiketten[leer_feld])] = True
    offen[0] = True  # Material ist kein Hohlraum
    gefuellt = hohl & ~offen[etiketten]
    neu = np.where(gefuellt, 1.0, feld)
    return neu.ravel(), int(np.count_nonzero(gefuellt))


def bettebene_aus_feld(feld: np.ndarray, gitter: Gitter, schwelle: float) -> float:
    """Die Unterkante der untersten Schicht mit Material, in Millimetern.

    Dort liegt das Bauteil auf der Druckplatte. Marching Cubes legt die
    Isoflaeche zwischen die leere Schicht darunter und die erste volle, also
    genau auf diese Kante -- der Wert ist damit die Hoehe, auf der das Netz
    unten plan sein muss.
    """
    hat_material = np.any(feld >= schwelle, axis=(1, 2))
    return float(gitter.ursprung_mm[2] + int(np.argmax(hat_material)) * gitter.h_mm)


def _unten_abschneiden(netz, bettebene_mm: float, trimesh):
    """Schneidet alles unter der Bettebene weg und setzt einen Deckel darauf.

    Die Taubin-Glaettung macht die Unterseite wellig und zieht sie unter die
    Bettebene -- am Testteil des Nutzers bis 0,205 mm bei 2-mm-Voxeln. Was auf
    der Druckplatte liegt, ist dort aber plan, und eine wellige Unterseite ist
    keine Eigenschaft des Bauteils, sondern der Glaettung.

    Die Brueckenpruefung hat das sichtbar gemacht: Sie schnitt ihre erste
    Ebene durch die Dellen, fand 121 mm^2 statt 3439 und meldete die naechste
    Schicht als Ueberhang -- 63 Prozent ihrer gesamten ungestuetzten Flaeche
    waren dieses Phantom. Behoben wird es hier und nicht dort, weil jeder
    andere Nutzer des Netzes den Fehler sonst erbt (Entscheidung des Nutzers,
    11.10.2026).
    """
    if float(netz.bounds[1][2]) <= bettebene_mm:
        raise ValueError(
            f"Die Bettebene {bettebene_mm:.6g} mm liegt nicht unter dem Bauteil, dessen "
            f"Oberkante bei {float(netz.bounds[1][2]):.6g} mm liegt. Abgeschnitten bliebe "
            "nichts übrig."
        )
    if float(netz.bounds[0][2]) >= bettebene_mm - 1e-12:
        return netz  # nichts haengt darunter, nichts abzuschneiden

    geschnitten = trimesh.intersections.slice_mesh_plane(
        netz,
        plane_normal=np.array([0.0, 0.0, 1.0]),
        plane_origin=np.array([0.0, 0.0, bettebene_mm]),
        cap=True,
    )
    if geschnitten is None or len(geschnitten.faces) == 0:
        raise ValueError(
            f"Das Abschneiden an der Bettebene {bettebene_mm:.6g} mm hat kein Netz "
            "übrig gelassen. Prüfe Dichtefeld und Schwelle."
        )
    if not geschnitten.is_watertight:
        # Liegen Knoten (nach der Glättung noch bei z = 1e-8) praktisch genau auf der Ebene,
        # bleibt der Schnitt offen (gemessen 17.11.2026, 1 mm, Schwelle 0,5: 34 offene Kanten,
        # nicht von fill_holes heilbar). Zweiter Versuch knapp darunter; die Knoten des Deckels
        # und die darunter liegenden (höchstens `BETT_VERSATZ_MM` tief) kommen auf die Ebene.
        tiefer = trimesh.intersections.slice_mesh_plane(
            netz,
            plane_normal=np.array([0.0, 0.0, 1.0]),
            plane_origin=np.array([0.0, 0.0, bettebene_mm - BETT_VERSATZ_MM]),
            cap=True,
        )
        if tiefer is not None and len(tiefer.faces) > 0 and tiefer.is_watertight:
            tiefer.vertices[:, 2] = np.maximum(tiefer.vertices[:, 2], bettebene_mm)
            return tiefer
    if not geschnitten.is_watertight:
        # Kleine Löcher (ein oder zwei fehlende Dreiecke) schließen, bevor der Lauf scheitert:
        # Ein Lauf von 56 Minuten brach sonst hier ab (gemessen 09.11.2026). Große Schäden
        # bleiben ein Fehler -- ein geflicktes Netz ist nur dann ein Ergebnis, wenn es danach
        # wirklich geschlossen ist.
        trimesh.repair.fill_holes(geschnitten)
        trimesh.repair.fix_normals(geschnitten)
    if not geschnitten.is_watertight:
        raise ValueError(
            f"Das Netz ist nach dem Abschneiden an der Bettebene {bettebene_mm:.6g} mm "
            "nicht geschlossen. Ohne geschlossenes Netz sind Volumen und "
            "Fertigungsausgabe nicht brauchbar."
        )
    return geschnitten


def zu_netz(
    dichte: np.ndarray,
    gitter: Gitter,
    schwelle: float = SCHWELLE,
    glaettungsschritte: int = GLAETTUNGSSCHRITTE,
    bettebene_mm: float | None = None,
):
    """Erzeugt aus dem Dichtefeld ein geschlossenes, geglaettetes Dreiecksnetz.

    Args:
        dichte: Volles Dichtefeld, Form (nel,) oder (nelz, nely, nelx).
        gitter: Das Voxelgitter.
        schwelle: Ab welcher Dichte Material beginnt.
        glaettungsschritte: Zahl der Taubin-Schritte; 0 laesst die Isoflaeche
            unberuehrt.
        bettebene_mm: Hoehe, auf der das Netz unten plan abgeschnitten wird.
            Ohne Angabe die Unterkante der untersten Schicht mit Material --
            dort liegt das Bauteil auf der Druckplatte.

    Returns:
        Ein `trimesh.Trimesh` in Millimetern, im Koordinatensystem des
        Gitters.

    Raises:
        ValueError: wenn die Schwelle nicht zwischen 0 und 1 liegt oder das
            Feld nach der Schwelle kein Material mehr enthaelt.
    """
    import trimesh
    from skimage import measure

    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Schwelle muss zwischen 0 und 1 liegen, angegeben ist {schwelle}.")
    if glaettungsschritte < 0:
        raise ValueError(
            f"Die Zahl der Glättungsschritte darf nicht negativ sein, angegeben ist "
            f"{glaettungsschritte}."
        )
    feld = _feld_in_gitterform(dichte, gitter)
    if not np.any(feld >= schwelle):
        raise ValueError(
            f"Bei der Schwelle {schwelle} bleibt kein Material übrig. Prüfe das Ergebnis "
            "der Optimierung und die Zielmasse."
        )

    # Polster aus Nullen: Sonst schneidet die Isoflaeche den Feldrand an und
    # das Netz bleibt offen.
    gepolstert = np.pad(feld, 1, mode="constant", constant_values=0.0)
    h = gitter.h_mm
    ecken, dreiecke, _normalen, _werte = measure.marching_cubes(
        gepolstert, level=schwelle, spacing=(h, h, h)
    )

    # Die Eckpunkte kommen als (z, y, x) und zaehlen im gepolsterten Feld.
    # Der gepolsterte Index p gehoert zur Elementmitte (p - 1 + 0,5) * h, also
    # liegt der Punkt bei (p - 0,5) * h -- plus dem Ursprung des Gitters.
    punkte = ecken[:, ::-1] - 0.5 * h
    punkte = punkte + np.asarray(gitter.ursprung_mm, dtype=np.float64)

    # **Ohne `process`:** Marching Cubes teilt seine Eckpunkte schon, das rohe Netz ist geschlossen.
    # Das Zusammenführen naher Punkte machte es offen, wenn ein Dichtewert fast genau auf der
    # Schwelle liegt -- dann fallen mehrere Eckpunkte auf einen Gitterpunkt, und aus ihnen werden
    # entartete Dreiecke und Kanten mit vier Flächen (Wippe, 26.11.2026: Abstand 1,06e-7, die
    # Schwellenkorrektur brach ab). Test: `TestWerteNahDerSchwelle`.
    netz = trimesh.Trimesh(vertices=punkte, faces=dreiecke, process=False)
    # Flaechen nach aussen: Zeigen sie nach innen, ist das Volumen negativ.
    if netz.volume < 0.0:
        netz.invert()
    if glaettungsschritte > 0:
        trimesh.smoothing.filter_taubin(
            netz, lamb=TAUBIN_LAMBDA, nu=TAUBIN_NU, iterations=glaettungsschritte
        )

    bett = bettebene_aus_feld(feld, gitter, schwelle) if bettebene_mm is None else bettebene_mm
    return _unten_abschneiden(netz, float(bett), trimesh)


def schwelle_fuer_volumen(
    dichte: np.ndarray,
    gitter: Gitter,
    zielvolumen_mm3: float,
    glaettungsschritte: int = GLAETTUNGSSCHRITTE,
    toleranz: float = BISEKTION_TOLERANZ,
) -> float:
    """Sucht die Schwelle, bei der das **geglaettete** Netz das Ziel trifft.

    Konzept: "Marching Cubes interpoliert zwischen Elementmitten, deshalb
    nicht auf die Voxelzahl" -- die Schwelle wird also am Netz bestimmt, nicht
    am Dichtefeld. Und weil die Glaettung das Volumen noch einmal aendert,
    gehoert sie in die Bisektion hinein.

    Raises:
        ValueError: wenn das Zielvolumen ausserhalb dessen liegt, was sich mit
            einer Schwelle zwischen 0 und 1 erreichen laesst. Ein stilles
            Verfehlen waere schlimmer als ein Abbruch.
    """
    if not math.isfinite(zielvolumen_mm3) or zielvolumen_mm3 <= 0.0:
        raise ValueError(f"Das Zielvolumen muss positiv sein, angegeben ist {zielvolumen_mm3}.")

    def volumen(schwelle: float) -> float:
        return float(zu_netz(dichte, gitter, schwelle, glaettungsschritte).volume)

    # **Die obere Grenze richtet sich nach dem Feld, nicht nach der
    # Konstanten.** Ein Lauf, der noch nicht vollstaendig binarisiert ist,
    # hat seine hoechste Dichte unter 1 -- bei `SCHWELLE_MAX` bliebe dann
    # kein Material uebrig, und `zu_netz` braeche mit einer Meldung ab,
    # die vom Zielvolumen gar nicht spricht. Gemessen an einem Lauf ueber
    # 20 Iterationen: hoechste Dichte 0,95, und die ganze
    # Schwellenkorrektur fiel aus.
    hoechste = float(np.max(dichte))
    obere = min(SCHWELLE_MAX, hoechste - BISEKTION_TOLERANZ)
    if obere <= SCHWELLE_MIN:
        raise ValueError(
            f"Das Dichtefeld hat nur Werte bis {hoechste:.4g}; dazwischen lässt sich "
            "keine Schwelle suchen. Das deutet auf einen Lauf hin, der kaum Material "
            "gesetzt hat."
        )

    gross = volumen(SCHWELLE_MIN)  # niedrige Schwelle, viel Material
    klein = volumen(obere)
    if zielvolumen_mm3 > gross:
        raise ValueError(
            f"Das Zielvolumen {zielvolumen_mm3:.4g} mm^3 ist nicht erreichbar: Selbst bei der "
            f"niedrigsten Schwelle hat das Netz nur {gross:.4g} mm^3. Prüfe die "
            "Gewichtsreduktion und die Größe des Entwurfsraums."
        )
    if zielvolumen_mm3 < klein:
        raise ValueError(
            f"Das Zielvolumen {zielvolumen_mm3:.4g} mm^3 ist nicht erreichbar: Selbst bei der "
            f"höchsten brauchbaren Schwelle ({obere:.4g}) hat das Netz noch "
            f"{klein:.4g} mm^3. Das deutet auf feste Zonen hin, die mehr Material binden "
            "als das Ziel vorsieht."
        )

    unten, oben = SCHWELLE_MIN, obere
    for _ in range(BISEKTION_SCHRITTE):
        mitte = 0.5 * (unten + oben)
        if volumen(mitte) > zielvolumen_mm3:
            unten = mitte
        else:
            oben = mitte
        if oben - unten < toleranz:
            break
    return 0.5 * (unten + oben)


KRUEMEL_VOXEL = 4.0
"""Vier Voxel sind bei dieser Auflösung kein Bauteil, sondern ein Bruchstück der Binarisierung.
Eine Stelle für beide Prüfungen: `miss_am_netz` (Krümel je Schicht, in Voxelflächen) und
`entferne_splitter` (Körper, in Voxelvolumen). Begründung in `design.mindestgroesse`."""


def entferne_splitter(
    netz, grenze_mm3: float, anker: np.ndarray | None = None, reichweite_mm: float = 0.0
):
    """Entfernt lose Koerper unter `grenze_mm3` und lose Koerper ohne Anker; der groesste bleibt.

    **Ohne Anker** (28.11.2026): Mit `anker` (Punkte an Lagern, Lasten und geschuetzten Zonen)
    geht auch ein groesserer loser Koerper, wenn kein Anker in ihm oder hoechstens `reichweite_mm`
    neben seiner Oberflaeche liegt: Er ist mit nichts verbunden und traegt nichts. Anlass: Am
    Fontblock blieb ein loser Koerper von 1,7 mm^3 am Bett stehen, knapp ueber der Kruemelgrenze
    (1,1 mm^3), und das ganze Ergebnis galt als "2 lose Teile". Ein loser Koerper **mit** Anker
    bleibt und wird beanstandet: Er traegt Last, ohne am Bauteil zu haengen.

    Messung am Wandwinkel2-Ergebnis (25.11.2026, 1,2 mm Voxel): ein Koerper von 190.300 mm^3 und
    zehn Splitter von zusammen 1,8 mm^3, alle kleiner als eine Voxelkante. Sie entstehen, wenn das
    Glaetten eine sehr duenne Rippe zerreisst. Sie tragen nichts und wiegen nichts; gezaehlt als
    "lose Teile" haetten sie das ganze Ergebnis beanstandet.

    **Hohlraeume** (Schalen mit negativem Volumen) bleiben: sie sind kein loser Koerper.

    Returns:
        (Netz, Zahl der entfernten Koerper, deren Volumen in mm^3). Gibt es nichts zu entfernen,
        kommt dasselbe Netzobjekt zurueck.
    """
    if not grenze_mm3 >= 0.0:
        raise ValueError(f"Die Grenze für Splitter muss >= 0 sein, ist aber {grenze_mm3}.")
    if int(netz.body_count) <= 1:
        return netz, 0, 0.0
    schalen = netz.split(only_watertight=False)
    volumen = np.array([float(s.volume) for s in schalen])
    groesster = int(np.argmax(volumen))
    weg = (volumen >= 0.0) & (volumen < grenze_mm3)
    if anker is not None:
        punkte = np.asarray(anker, dtype=np.float64).reshape(-1, 3)
        for i, schale in enumerate(schalen):
            if weg[i] or i == groesster or volumen[i] < 0.0:
                continue
            weg[i] = not _hat_anker(schale, punkte, reichweite_mm)
    weg[groesster] = False
    if not weg.any():
        return netz, 0, 0.0
    behalten = [s for s, w in zip(schalen, weg, strict=True) if not w]
    import trimesh

    neu = trimesh.util.concatenate(behalten)
    return neu, int(weg.sum()), float(volumen[weg].sum())


def _hat_anker(schale, punkte: np.ndarray, reichweite_mm: float) -> bool:
    """Ob ein Ankerpunkt in der Schale oder hoechstens `reichweite_mm` neben ihr liegt."""
    if punkte.size == 0:
        return False
    unten, oben = schale.bounds
    nah = np.all((punkte >= unten - reichweite_mm) & (punkte <= oben + reichweite_mm), axis=1)
    if not nah.any():
        return False
    import trimesh

    # Positiv innen, negativ aussen (trimesh); innen oder knapp daneben zaehlt.
    abstand = trimesh.proximity.signed_distance(schale, punkte[nah])
    return bool(np.any(abstand >= -reichweite_mm))


NAHTREST_DICKE_MM = 1e-3
"""Ein Hohlraum, der im Mittel dünner ist als 1 µm (Volumen durch Fläche), ist ein Nahtrest des
Booleans, kein Hohlraum. Bei einer Kugel ist Volumen durch Fläche r/3: Die Grenze entspricht
einem Hohlraum von 3 µm Radius, weit unter allem, was ein Slicer auflöst. Dieselbe Größenordnung
wie der Versatz beim Wiederholen des Booleans (`boolean.BOOLEAN_VERSATZ_MM`)."""


def entferne_nahtreste(netz):
    """Entfernt flache Hohlräume ohne Dicke, die beim Wiedereinsetzen der CAD-Körper entstehen.

    Messung am Wandwinkel2 mit Bohrungsring und Senkungsschale (27.11.2026): Die beiden exakten
    Körper stoßen in einer Ebene aneinander; am Innenrand liegen die Sehnen der facettierten
    Bohrungswand und der Kegelschale nicht aufeinander. Der Boolean ließ je Senkung eine flache
    Schale von 0,2 x 0,1 x 0 mm stehen (Volumen -2,5e-8 mm^3), die Netzprüfung zählte sie als
    geschlossenen Hohlraum und beanstandete das Bauteil.

    Entfernt wird nur eine Schale mit negativem Volumen (Hohlraum), deren mittlere Dicke
    -Volumen/Fläche unter `NAHTREST_DICKE_MM` liegt. Lose Körper bleiben `entferne_splitter`
    überlassen; ein echter Hohlraum bleibt und wird weiter gemeldet.

    Returns:
        (Netz, Zahl der entfernten Schalen). Gibt es nichts zu entfernen, kommt dasselbe
        Netzobjekt zurück.
    """
    if int(netz.body_count) <= 1:
        return netz, 0
    schalen = netz.split(only_watertight=False)
    weg = np.array(
        [
            float(s.volume) < 0.0 and -float(s.volume) < NAHTREST_DICKE_MM * float(s.area)
            for s in schalen
        ]
    )
    if not weg.any():
        return netz, 0
    import trimesh

    behalten = [s for s, w in zip(schalen, weg, strict=True) if not w]
    return trimesh.util.concatenate(behalten), int(weg.sum())


@dataclass(frozen=True)
class Netzbefund:
    """Was die Pruefung ueber ein Netz sagt."""

    wasserdicht: bool
    anzahl_koerper: int
    anzahl_dreiecke: int
    volumen_mm3: float
    flaeche_mm2: float
    maengel: tuple[str, ...] = ()

    @property
    def in_ordnung(self) -> bool:
        """Kein Mangel gefunden."""
        return not self.maengel


LOSE_TEILE_RAND_MM = 1.0
"""So weit darf der Punkt einer Auswahl außerhalb der Hüllbox eines losen Teils liegen und gehört
noch dazu (der Mittelpunkt einer Bohrung liegt im Loch, nicht im Material). [A]"""


def lose_teile_hinweise(netz, stellen) -> list[str]:
    """Je losem Teil ein Satz mit den Auswahlen, die darin liegen.

    `stellen`: (Name, Punkt in Druckkoordinaten) je Lager, Kraft und geschütztem Bereich, etwa der
    Mittelpunkt einer Bohrung. Lose ist jeder feste Körper außer dem größten; eine Stelle gehört
    zu ihm, wenn ihr Punkt in seiner Hüllbox (plus `LOSE_TEILE_RAND_MM`) liegt. Teile ohne Stelle
    bekommen keinen Satz: Für sie gilt der Mangel aus `pruefe_netz`.
    """
    if int(netz.body_count) < 2:
        return []
    koerper = [s for s in netz.split(only_watertight=False) if float(s.volume) > 0.0]
    if len(koerper) < 2:
        return []
    koerper.sort(key=lambda s: -float(s.volume))
    saetze: list[str] = []
    for teil in koerper[1:]:
        lo, hi = teil.bounds[0] - LOSE_TEILE_RAND_MM, teil.bounds[1] + LOSE_TEILE_RAND_MM
        namen = [
            name
            for name, punkt in stellen
            if np.all(np.asarray(punkt, dtype=np.float64) >= lo)
            and np.all(np.asarray(punkt, dtype=np.float64) <= hi)
        ]
        if namen:
            saetze.append(
                f"Ein loses Teil ({float(teil.volume):.0f} mm^3) enthält {', '.join(namen)}. "
                "Es ist nicht mit dem Bauteil verbunden: Bei diesen Lasten trägt es nichts, "
                "deshalb hat die Optimierung die Verbindung entfernt. Ein festes Lager wirkt "
                "wie eingeklebt, eine einzige Bohrung kann das ganze Moment halten; eine Last "
                "an diesem Teil oder ein weiterer Lastfall bindet es an."
            )
    return saetze


def pruefe_netz(netz) -> Netzbefund:
    """Prueft ein Netz auf das, was ein druckbares Bauteil braucht.

    Konzept, M3, Tests: "Netz wasserdicht". Dazu kommen zwei Dinge, die
    genauso wichtig sind und sonst erst spaeter auffielen: dass die Flaechen
    nach aussen zeigen, und dass das Ergebnis **ein** Koerper ist und nicht
    mehrere lose Teile.
    """
    wasserdicht = bool(netz.is_watertight)
    volumen = float(netz.volume)
    koerper = int(netz.body_count)
    # Eine Schale mit negativem Volumen ist ein geschlossener Hohlraum im Bauteil, kein loses Teil.
    schalen = netz.split(only_watertight=False) if koerper > 1 else [netz]
    hohlraeume = [s for s in schalen if float(s.volume) < 0.0] if koerper > 1 else []
    feste = koerper - len(hohlraeume)
    maengel: list[str] = []
    if not wasserdicht:
        maengel.append(
            "Das Netz ist nicht wasserdicht. So lässt es sich weder vernetzen noch drucken."
        )
    if volumen <= 0.0:
        maengel.append("Das Netz hat kein positives Volumen -- seine Flächen zeigen nach innen.")
    if feste > 1:
        # Nicht mehr pauschal "zu hohe Gewichtsreduktion": Am U-Halter standen die Schutzringe
        # zweier Lager lose da, die bei den Lasten nichts trugen -- bei 60 % Reduktion genauso
        # (02.12.2026). Was in einem losen Teil liegt, nennt `lose_teile_hinweise`.
        maengel.append(
            f"Das Netz besteht aus {feste} losen Teilen. Ein druckbares Bauteil ist "
            "zusammenhängend. Hängt an einem losen Teil weder Lager noch Last, deutet das "
            "auf eine zu hohe Gewichtsreduktion hin."
        )
    if hohlraeume:
        inhalt = sum(-float(s.volume) for s in hohlraeume)
        maengel.append(
            f"Das Bauteil enthält {len(hohlraeume)} geschlossene Hohlräume mit zusammen "
            f"{inhalt:.3g} mm^3. Eingeschlossene Überhänge lassen sich nicht stützen."
        )
    return Netzbefund(
        wasserdicht=wasserdicht,
        anzahl_koerper=koerper,
        anzahl_dreiecke=int(len(netz.faces)),
        volumen_mm3=volumen,
        flaeche_mm2=float(netz.area),
        maengel=tuple(maengel),
    )
