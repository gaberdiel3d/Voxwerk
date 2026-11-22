# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die CAD-Geometrie nach der Optimierung wieder einsetzen.

Konzept, "Nachbearbeitung": "Boolean mit dem CAD: Ergebnis = (Netz vereinigt
(CAD-Koerper geschnitten geschuetzte Bereiche)) geschnitten CAD-Koerper; so
bleiben Bohrungen, Aussparungen und Aussenkanten exakt, Masse aus dem fertigen
Netz."

Warum das noetig ist: Das Voxelgitter kann eine Bohrung nur treppenfoermig
abbilden, und Marching Cubes fast zusaetzlich jede Kante ab. Ein Loch mit
6 mm Soll kommt so mit einem anderen Durchmesser heraus -- und eine
Passbohrung, die nicht passt, macht das ganze Bauteil unbrauchbar. Der Schnitt
mit dem unveraenderten CAD-Koerper holt alle Flaechen zurueck, die das CAD
genau kennt.

Die Reihenfolge der drei Schritte ist nicht beliebig:

1. **Geschuetzte Bereiche mit dem CAD schneiden.** Sie sollen so aussehen, wie
   das CAD sie vorgibt, nicht wie das Voxelgitter sie annaehert.
2. **Dazu vereinigen.** Was geschuetzt ist, bleibt im Bauteil, auch wenn die
   Optimierung dort Material weggenommen haette.
3. **Mit dem CAD schneiden.** Das ist die aeussere Schranke: Nichts darf aus
   dem Bauraum herausragen, auch nicht die geglaettete Haut.

Gerechnet wird mit `manifold3d` (Apache-2) hinter trimesh. Es gibt manifold
Ergebnisse zurueck; `pymeshfix` wird deshalb nicht gebraucht und waere wegen
seiner AGPL auch nicht erwuenscht.

**Geometrisch dicht, nicht nur topologisch (18.11.2026).** `manifold3d` ist topologisch sauber,
aber zwei Flaechenstuecke koennen genau auf einer Kante liegen (Kopfhalter: das Netz beruehrt eine
CAD-Aussenflaeche bei x = 0 an zwei Kanten). Beim Zusammenfuehren der Eckpunkte -- im STL, im
Vernetzer -- entsteht daraus eine Kante mit vier Flaechen; der Nachweis scheiterte mit "nicht
wasserdicht". Reproduziert am gespeicherten Dichtefeld; das Netz vor dem Boolean ist immer dicht.
Darum prüft `ist_dicht_nach_stl` nach Rundung auf float32 und Zusammenführen der Eckpunkte
auch die vom Netzleser bereinigte Haut. Ist sie offen, wird der Boolean mit einem um höchstens
`BOOLEAN_VERSATZ_MM` je Achse verschobenen Netz wiederholt. Der maximale Versatz beträgt damit
weniger als 2 µm. Beim Kopfhalter mit 1,75 mm half ein axialer Versatz von 0,1 µm.
"""

from __future__ import annotations

import numpy as np

BOOLEAN_VERSATZ_MM: float = 1e-3
"""Versatz des Netzes beim Wiederholen des Booleans (1 µm); Programmkonstante, siehe Modulkopf."""

VERSAETZE: tuple[tuple[float, float, float], ...] = (
    (BOOLEAN_VERSATZ_MM, BOOLEAN_VERSATZ_MM, BOOLEAN_VERSATZ_MM),
    (-BOOLEAN_VERSATZ_MM, -BOOLEAN_VERSATZ_MM, -BOOLEAN_VERSATZ_MM),
    (BOOLEAN_VERSATZ_MM, -BOOLEAN_VERSATZ_MM, BOOLEAN_VERSATZ_MM),
    (-BOOLEAN_VERSATZ_MM, BOOLEAN_VERSATZ_MM, -BOOLEAN_VERSATZ_MM),
)
"""Die Versuche der Reihe nach, bis das Ergebnis dicht ist."""


class BooleanFehlt(RuntimeError):
    """Es ist keine boolesche Maschine verfuegbar."""


def _pruefe_geschlossen(netz, name: str) -> None:
    """Boolesche Rechnungen auf offenen Netzen liefern stillen Unsinn."""
    if not netz.is_watertight:
        raise ValueError(
            f"{name} ist nicht wasserdicht. Eine boolesche Rechnung darauf liefert kein "
            "verlässliches Ergebnis -- sie wird deshalb gar nicht erst versucht."
        )


def _rechne(aufruf, was: str):
    """Fuehrt eine boolesche Rechnung aus und uebersetzt ihre Fehler."""
    try:
        return aufruf()
    except ValueError as fehler:
        text = str(fehler).lower()
        if "backend" in text or "engine" in text:
            raise BooleanFehlt(
                f"Für {was} wird eine boolesche Maschine gebraucht, es ist aber keine "
                "verfügbar. Erwartet wird manifold3d; prüfe die Umgebung mit "
                "'python spikes/umgebung_pruefen.py'."
            ) from fehler
        raise


def ist_dicht_nach_stl(netz) -> bool:
    """Ob das STL auch nach dem Bereinigen degenerierter Dreiecke geschlossen ist.

    Jede Kante muss genau zwei Flaechen haben. Die Probe rundet die Eckpunkte wie das STL auf
    float32 und fuehrt sie zusammen; so zaehlen auch Kanten, die erst dabei zusammenfallen.
    """
    import trimesh

    gerundet = trimesh.Trimesh(
        np.asarray(netz.vertices, dtype=np.float32).astype(np.float64),
        np.asarray(netz.faces),
        process=True,
    )
    if not gerundet.is_watertight:
        return False
    gut = gerundet.nondegenerate_faces()
    if np.all(gut):
        return True
    # Der Vernetzer entfernt entartete Dreiecke und repariert dabei einzelne
    # T-Kreuzungen. Dieselbe Haut muss anschließend noch geschlossen sein.
    from voxwerk.validation.am_netz import _schliesse_slivernaehte

    flaechen = _schliesse_slivernaehte(
        np.asarray(gerundet.vertices, dtype=np.float64),
        np.asarray(gerundet.faces, dtype=np.int64),
        gut,
    )
    haut = trimesh.Trimesh(vertices=gerundet.vertices, faces=flaechen, process=False)
    return bool(haut.is_watertight)


def setze_cad_wieder_ein(
    netz, cad_koerper, geschuetzt=None, *, ausgespart=None, geschuetzt_zugeschnitten=False
):
    """Setzt Bohrungen, Aussparungen und Aussenkanten aus dem CAD wieder ein.

    Args:
        netz: Das geglaettete Ergebnis der Optimierung.
        cad_koerper: Der unveraenderte Bauteilkoerper aus dem CAD.
        geschuetzt: Die geschuetzten Bereiche als Koerper. Ohne Angabe
            entfaellt der Vereinigungsschritt.
        ausgespart: Die um eine Einrueckung verkleinerten geschuetzten Bereiche;
            sie werden **vor** dem Vereinigen vom Netz abgezogen, damit die
            Flaechen des exakten Koerpers nicht auf denen des Netzes liegen
            (`postprocess/cad_koerper.py`).
        geschuetzt_zugeschnitten: Wahr, wenn `geschuetzt` schon aus dem CAD
            ausgeschnitten ist (exakte Zonen); dann entfaellt der Schnitt mit
            dem facettierten CAD-Koerper, der an Bohrungen Splitter erzeugte.

    Returns:
        Das fertige Netz. Seine Masse ist die des Bauteils -- das Konzept
        verlangt sie ausdruecklich "aus dem fertigen Netz".

    Raises:
        ValueError: wenn eine Eingabe nicht wasserdicht ist oder nach dem
            Schnitt nichts uebrig bleibt.
        BooleanFehlt: wenn keine boolesche Maschine verfuegbar ist.
    """
    _pruefe_geschlossen(netz, "Das Ergebnisnetz")
    _pruefe_geschlossen(cad_koerper, "Der CAD-Körper")

    ergebnis = _setze(netz, cad_koerper, geschuetzt, ausgespart, geschuetzt_zugeschnitten)
    if ist_dicht_nach_stl(ergebnis):
        return ergebnis
    # Nicht dicht nach dem Speichern: noch einmal mit dem um 1 µm verschobenen Netz (Modulkopf).
    for versatz in VERSAETZE:
        verschoben = netz.copy()
        verschoben.apply_translation(versatz)
        kandidat = _setze(verschoben, cad_koerper, geschuetzt, ausgespart, geschuetzt_zugeschnitten)
        if ist_dicht_nach_stl(kandidat):
            return kandidat
    # Der Kopfhalter mit 1,75 mm enthält feine Sliver, die trotz geschlossener
    # STL erst beim Entfernen degenerierter Flächen vier Kanten öffnen.
    # Ein axialer Versatz von 0,1 µm schloss diese Haut im Vergleichslauf.
    for achse in range(3):
        for vorzeichen in (-1.0, 1.0):
            versatz = np.zeros(3)
            versatz[achse] = vorzeichen * 0.1 * BOOLEAN_VERSATZ_MM
            verschoben = netz.copy()
            verschoben.apply_translation(versatz)
            kandidat = _setze(
                verschoben, cad_koerper, geschuetzt, ausgespart, geschuetzt_zugeschnitten
            )
            if ist_dicht_nach_stl(kandidat):
                return kandidat
    return ergebnis  # nichts half: das erste Ergebnis; der Aufrufer meldet die Undichtheit


def _setze(netz, cad_koerper, geschuetzt, ausgespart, geschuetzt_zugeschnitten):
    """Die drei Schritte des Wiedereinsetzens (Modulkopf), ohne Dichtheitsprobe."""
    ergebnis = netz
    if ausgespart is not None:
        _pruefe_geschlossen(ausgespart, "Der ausgesparte Bereich")
        ergebnis = _rechne(
            lambda: ergebnis.difference(ausgespart),
            "das Aussparen der geschützten Bereiche",
        )
    if geschuetzt is not None:
        _pruefe_geschlossen(geschuetzt, "Der geschützte Bereich")
        if geschuetzt_zugeschnitten:
            kern = geschuetzt
        else:
            kern = _rechne(
                lambda: cad_koerper.intersection(geschuetzt),
                "das Zuschneiden der geschützten Bereiche",
            )
        if kern is not None and len(kern.faces) > 0:
            ergebnis = _rechne(
                lambda: ergebnis.union(kern),
                "das Einsetzen der geschützten Bereiche",
            )

    ergebnis = _rechne(
        lambda: ergebnis.intersection(cad_koerper),
        "das Zuschneiden auf den Bauraum",
    )
    if ergebnis is None or len(ergebnis.faces) == 0 or ergebnis.volume <= 0.0:
        raise ValueError(
            "Nach dem Schnitt mit dem CAD-Körper bleibt kein Material übrig. Liegt das "
            "Ergebnis im selben Koordinatensystem wie das CAD? Eine leere Ausgabe wird "
            "nicht stillschweigend weitergereicht."
        )
    return ergebnis
