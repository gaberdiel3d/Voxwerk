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
"""

from __future__ import annotations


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
