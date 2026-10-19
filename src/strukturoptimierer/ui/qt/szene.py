"""Was in der Modellansicht zu sehen ist.

Konzept, "Oberflaeche": "**Modellansicht:** 3D-Fenster, in dem Kraefte,
Lager, geschuetzte Bereiche und Bettflaechen durch Anklicken markiert
werden." Bevor man sie anklicken kann, muss man sie sehen -- und der erste
Zweck der Ansicht ist ohnehin die Frage "habe ich das Richtige eingestellt?".

## Alles im Druckkoordinatensystem, und das ist keine Kleinigkeit

Das geladene Netz liegt im **CAD-System**, die fertige Aufgabe im
**Druckkoordinatensystem** (z = Druckrichtung, Bettebene bei z = 0). Beides
im selben Bild zu zeichnen, ohne umzurechnen, waere ein Fehler, der harmlos
aussieht: Das Bauteil stuende da, die Lager daneben, und bei einer Lage, die
nur gedreht und nicht gekippt ist, faellt es nicht einmal auf.

Gezeichnet wird deshalb **durchweg im Druckkoordinatensystem**. Das ist auch
das, was der Nutzer sehen will: Die Bettebene liegt unten, z zeigt nach oben,
und Ueberhaenge sind dort Ueberhaenge.

## Was woher kommt

* Das Bauteil: das gedrehte Dreiecksnetz, durchscheinend.
* Geschuetzte Bereiche: die Elemente mit `zonen.fest` als Wuerfel.
* Lager: die Knoten der gesperrten Freiheitsgrade.
* Kraefte: die Knoten mit Last, als Pfeile in Richtung der Kraft.

Keine dieser Mengen wird hier gerechnet -- sie stehen alle schon in der
Aufgabe. Dieses Modul faerbt sie nur ein.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from strukturoptimierer.geometry_in.aufbau import Aufbau

FARBE_BAUTEIL = "lightsteelblue"
FARBE_GESCHUETZT = "mediumseagreen"
FARBE_LAGER = "darkorange"
FARBE_KRAFT = "crimson"
FARBE_ERGEBNIS = "steelblue"

# Wie lang ein Kraftpfeil im Verhaeltnis zur groessten Bauteilkante wird.
# Die Kraftbetraege taugen nicht als Laenge: 100 N und 100.000 N sollen
# beide sichtbar sein, und die Richtung ist das, worauf es ankommt.
PFEILANTEIL = 0.18


def zeichne(ansicht, aufbau: Aufbau) -> dict[str, int]:
    """Baut die Szene neu auf und sagt, was sie zeigt.

    Args:
        ansicht: Der pyvista-Plotter (`QtInteractor`).
        aufbau: Das Ergebnis von `baue_aufgabe`.

    Returns:
        Je Art die Zahl der gezeigten Dinge -- fuer die Statuszeile und
        damit ein Test nachsehen kann, ob ueberhaupt etwas gezeichnet wurde.
    """
    import pyvista as pv

    ansicht.clear()
    gezeigt: dict[str, int] = {}

    gedreht = aufbau.system.netz_hin(aufbau.geometrie.netz)
    ansicht.add_mesh(
        pv.PolyData(np.asarray(gedreht.vertices), _flaechen(gedreht.faces)),
        color=FARBE_BAUTEIL,
        opacity=0.35,
        name="bauteil",
    )
    gezeigt["bauteil"] = int(len(gedreht.faces))

    aufgabe = aufbau.aufgabe
    gitter = aufgabe.gitter

    fest = np.flatnonzero(aufgabe.zonen.fest)
    if fest.size:
        mitten = gitter.elementmittelpunkte()[fest]
        wuerfel = pv.PolyData(mitten).glyph(
            geom=pv.Cube(x_length=gitter.h_mm, y_length=gitter.h_mm, z_length=gitter.h_mm),
            scale=False,
            orient=False,
        )
        ansicht.add_mesh(wuerfel, color=FARBE_GESCHUETZT, name="geschuetzt")
    gezeigt["geschuetzt"] = int(fest.size)

    knoten = gitter.knotenkoordinaten()
    gelagert = np.unique(np.asarray(aufgabe.gesperrte_dofs, dtype=np.int64) // 3)
    if gelagert.size:
        ansicht.add_mesh(
            pv.PolyData(knoten[gelagert]),
            color=FARBE_LAGER,
            point_size=9,
            render_points_as_spheres=True,
            name="lager",
        )
    gezeigt["lager"] = int(gelagert.size)

    gezeigt["lastfaelle"] = _zeichne_kraefte(ansicht, aufgabe, knoten)

    ansicht.add_axes()
    ansicht.view_isometric()
    ansicht.reset_camera()
    return gezeigt


def zeichne_ergebnis(ansicht, aufbau: Aufbau, netzdatei) -> dict[str, int]:
    """Das optimierte Bauteil, dazu Lager und Kraefte zum Einordnen.

    **Dasselbe Koordinatensystem wie der Entwurfsraum.** `zu_netz` arbeitet
    auf dem Voxelgitter, und das liegt im Druckkoordinatensystem; das STL
    wird unveraendert geschrieben. Haette der Export zurueckgedreht, muesste
    hier umgerechnet werden -- geprueft, nicht angenommen.

    Lager und Kraefte bleiben sichtbar: Die erste Frage an ein Ergebnis ist,
    ob ueberhaupt Material bis zu den Lagern reicht.
    """
    import pyvista as pv
    import trimesh

    netz = trimesh.load(str(netzdatei))
    ansicht.clear()
    ansicht.add_mesh(
        pv.PolyData(np.asarray(netz.vertices), _flaechen(netz.faces)),
        color=FARBE_ERGEBNIS,
        name="ergebnis",
    )

    aufgabe = aufbau.aufgabe
    knoten = aufgabe.gitter.knotenkoordinaten()
    gelagert = np.unique(np.asarray(aufgabe.gesperrte_dofs, dtype=np.int64) // 3)
    if gelagert.size:
        ansicht.add_mesh(
            pv.PolyData(knoten[gelagert]),
            color=FARBE_LAGER,
            point_size=9,
            render_points_as_spheres=True,
            name="lager",
        )
    lastfaelle = _zeichne_kraefte(ansicht, aufgabe, knoten)

    ansicht.add_axes()
    ansicht.view_isometric()
    ansicht.reset_camera()
    return {"dreiecke": int(len(netz.faces)), "lager": int(gelagert.size), "lastfaelle": lastfaelle}


def _zeichne_kraefte(ansicht, aufgabe, knoten: np.ndarray) -> int:
    """**Ein** Pfeil je Lastfall, dazu die Knoten, an denen er angreift.

    Der erste Entwurf setzte einen Pfeil an **jeden** belasteten Knoten. Am
    Beispielteil waren das 572 Pfeile von je 18 Prozent der Bauteilgroesse,
    uebereinander -- im Bild ein roter Klumpen, aus dem sich weder Ort noch
    Richtung ablesen liess. Eine Last ist eine Sache und bekommt ein
    Zeichen; wo genau sie eingeleitet wird, zeigen die Punkte darunter.
    """
    import pyvista as pv

    kante = float(np.ptp(knoten, axis=0).max())
    gezeigt = 0
    alle_angriffe = []

    for lastfall in aufgabe.lastfaelle:
        kraft = np.asarray(lastfall.kraft_N, dtype=np.float64).reshape(-1, 3)
        betrag = np.linalg.norm(kraft, axis=1)
        traeger = np.flatnonzero(betrag > 0.0)
        if traeger.size == 0:
            continue
        alle_angriffe.append(knoten[traeger])

        gesamt = kraft[traeger].sum(axis=0)
        laenge = float(np.linalg.norm(gesamt))
        if laenge <= 0.0:
            # Kraefte, die sich aufheben -- ein Moment ohne Resultierende.
            continue
        # **Richtung, nicht Betrag.** Eine Laenge nach Kraftbetrag macht
        # kleine Lasten unsichtbar und grosse unuebersichtlich; die Betraege
        # stehen im Dialog und im Bericht.
        richtung = gesamt / laenge
        mitte = knoten[traeger].mean(axis=0)
        # **Der Pfeil endet draussen, nicht in der Mitte der Lastflaeche.**
        # Die Lasten greifen hier an einer Lochwandung an, und die ist als
        # geschuetzte Zone undurchsichtig gezeichnet -- ein Pfeil bis zur
        # Mitte verschwindet darin, und im Bild blieb nur ein Stummel.
        # Seine Spitze sitzt deshalb am aeusseren Rand der Lastknoten.
        abstand = float(np.linalg.norm(knoten[traeger] - mitte, axis=1).max())
        spitze = mitte - richtung * abstand
        pfeil = pv.Arrow(
            start=spitze - richtung * PFEILANTEIL * kante,
            direction=richtung,
            scale=PFEILANTEIL * kante,
        )
        ansicht.add_mesh(pfeil, color=FARBE_KRAFT, name=f"kraft{lastfall.nummer}")
        gezeigt += 1

    if alle_angriffe:
        orte = np.vstack(alle_angriffe)
        ansicht.add_mesh(
            pv.PolyData(orte),
            color=FARBE_KRAFT,
            point_size=6,
            render_points_as_spheres=True,
            name="lastknoten",
        )
    return gezeigt


def _flaechen(dreiecke) -> np.ndarray:
    """trimesh-Dreiecke in die Form, die pyvista erwartet."""
    f = np.asarray(dreiecke, dtype=np.int64)
    return np.hstack([np.full((len(f), 1), 3, dtype=np.int64), f]).ravel()
