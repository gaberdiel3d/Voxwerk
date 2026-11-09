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

FARBE_KANTE = "#2b2b2b"
"""Die Konturkanten des Bauteils -- dunkel, damit sie auf dem hellen
Körper und vor dem Hintergrund lesbar sind."""

KNICKWINKEL_GRAD = 25.0
"""Ab welchem Knick eine Kante gezeichnet wird.

Flacher heißt: Es ist eine Rundung, und ihre Facettierung ist keine
Kante des Bauteils. `ui/flaechen.py` nimmt für dieselbe Frage 40 Grad
-- dort geht es darum, eine zusammenhängende Fläche **nicht** zu
verlassen, hier darum, eine Kante zu **sehen**. Enger zu zeichnen als
zu laufen ist richtig: Eine übersehene Kante fällt auf, eine
übersprungene Fläche nicht.
"""
FARBE_GESCHUETZT = "mediumseagreen"
FARBE_LAGER = "royalblue"
"""Blau für das Festgehaltene.

Vorher Orange. Der Nutzer schlug Grün vor -- das ist aber schon die
Farbe der geschützten Bereiche, und zwei Begriffe in derselben Farbe
sind schlimmer als eine ungewohnte. Blau stößt sich weder am grünen
Geschützt noch am roten Kraftpfeil (24.10.2026).
"""
FARBE_KRAFT = "crimson"
FARBE_ERGEBNIS = "steelblue"

# Wie lang ein Kraftpfeil im Verhaeltnis zur groessten Bauteilkante wird.
# Die Kraftbetraege taugen nicht als Laenge: 100 N und 100.000 N sollen
# beide sichtbar sein, und die Richtung ist das, worauf es ankommt.
PFEILANTEIL = 0.18


DURCHSICHTIG = 0.35
"""Wie durchsichtig das Bauteil ist, **wenn etwas darin liegt**.

Geschützte Bereiche, Lagerknoten und Kraftpfeile sitzen im Körper; ohne
Durchsicht wären sie nicht zu sehen.
"""

MASSIV = 1.0
"""Und wenn nichts darin liegt.

**Der Anlass.** In der Vorschau eines frischen Entwurfs gibt es nichts
im Bauteil -- die Durchsicht zeigte dort nur die verdeckten Kanten der
Rückseite. "Etwas verwirrend für jemanden, der es nie benutzt hat",
gemeldet vom Nutzer am 24.10.2026.
"""


FARBFELD = "flaechenfarbe"
"""Name des Farbattributs am Bauteilnetz, je Dreieck ein RGB-Wert."""

FARBE_UNTER_ZEIGER = "#ffd24d"
"""Die Fläche unter dem Mauszeiger -- warm, damit sie sich von Blau
(Lager), Rot (Kraft) und Grün (geschützt) abhebt."""


def _rgb(farbe: str) -> np.ndarray:
    """Eine Farbangabe als drei Bytes."""
    import pyvista as pv

    return (np.asarray(pv.Color(farbe).float_rgb) * 255.0).round().astype(np.uint8)


def faerbe_flaechen(ansicht, dreiecke, farbe: str | None) -> int:
    """Färbt einzelne Dreiecke des Bauteils um, oder setzt alles zurück.

    Args:
        ansicht: Der Plotter.
        dreiecke: Die Nummern der Dreiecke. Leer heißt: nichts färben.
        farbe: Die Farbe, oder `None` für die Grundfarbe des Bauteils.

    Returns:
        Wie viele Dreiecke umgefärbt wurden.
    """
    akteur = ansicht.actors.get("bauteil")
    if akteur is None:
        return 0
    netz = akteur.mapper.dataset
    if FARBFELD not in netz.cell_data:
        return 0
    werte = netz.cell_data[FARBFELD]
    nummern = np.asarray(dreiecke, dtype=np.int64).ravel()
    gueltig = nummern[(nummern >= 0) & (nummern < len(werte))]
    if not gueltig.size:
        return 0
    werte[gueltig] = _rgb(farbe if farbe is not None else FARBE_BAUTEIL)
    netz.Modified()
    return int(gueltig.size)


def setze_farben_zurueck(ansicht) -> None:
    """Macht alle Einfärbungen am Bauteil rückgängig."""
    akteur = ansicht.actors.get("bauteil")
    if akteur is None:
        return
    netz = akteur.mapper.dataset
    if FARBFELD not in netz.cell_data:
        return
    netz.cell_data[FARBFELD][:] = _rgb(FARBE_BAUTEIL)
    netz.Modified()


def _zeichne_bauteil(ansicht, system, geometrie, durchsichtig: bool = True) -> int:
    """Das Bauteil selbst, in Druckkoordinaten. Gibt die Dreieckszahl zurueck.

    An **einer** Stelle, weil es drei Aufrufer gibt: die volle Szene, die
    Ergebnisszene und die Vorschau eines Entwurfs, der noch kein Lager hat.

    **Mit Konturkanten.** Ein halbdurchsichtiger Koerper ohne Kanten ist
    kaum zu erkennen -- gemeldet vom Nutzer am 24.10.2026: "in der
    Ansicht ist das Bauteil eher schwer zu erkennen, da es keine
    sichtbaren Kanten gibt". Gezeichnet werden **nicht** alle Dreiecke:
    Eine STEP-Facettierung hat Hunderttausende, und das Netz daraus
    waere schwarz. Gezeichnet werden die Kanten, an denen sich die
    Flaeche wirklich knickt -- dieselbe Idee wie bei der Flaechensuche
    unter dem Mauszeiger (`ui/flaechen.py`).
    """
    import pyvista as pv

    gedreht = system.netz_hin(geometrie.netz)
    koerper = pv.PolyData(np.asarray(gedreht.vertices), _flaechen(gedreht.faces))
    # **Je Dreieck eine Farbe, nicht eine für den ganzen Körper.** So
    # lässt sich eine Fläche hervorheben, ohne einen zweiten Akteur
    # darüberzulegen -- und genau so macht es Extrudo
    # (`apps/web/src/viewport/Bodies.tsx`, ein `color`-Attribut der
    # Geometrie). Überlagerungsakteure waren bei uns die Ursache eines
    # Absturzes: Der Picker traf sie statt des Bauteils.
    koerper.cell_data[FARBFELD] = np.tile(_rgb(FARBE_BAUTEIL), (koerper.n_cells, 1)).astype(
        np.uint8
    )
    ansicht.add_mesh(
        koerper,
        scalars=FARBFELD,
        rgb=True,
        opacity=DURCHSICHTIG if durchsichtig else MASSIV,
        name="bauteil",
    )
    try:
        kanten = koerper.extract_feature_edges(
            feature_angle=KNICKWINKEL_GRAD,
            boundary_edges=True,
            feature_edges=True,
            manifold_edges=False,
            non_manifold_edges=False,
        )
        if kanten.n_points:
            ansicht.add_mesh(kanten, color=FARBE_KANTE, line_width=2, name="bauteilkanten")
    except (RuntimeError, ValueError):
        # Kanten sind eine Lesehilfe. Scheitern sie an einem kaputten
        # Netz, bleibt das Bauteil trotzdem sichtbar.
        pass
    return int(len(gedreht.faces))


TREFFERANTEIL = 0.5
"""Wie nah ein Punkt des Bauteils an einer Auswahl liegen muss, als
Anteil der Voxelkante.

Dieselbe Größe, mit der der Nachweis am fertigen Netz fragt, ob eine
Auswahl das Bauteil überhaupt trifft (`validation/am_netz.py`).
"""


MINDESTANTEIL_FLAECHE = 0.5
"""Welcher Anteil einer Fläche getroffen sein muss, damit sie ganz zählt.

Gemessen am Testteil mit einer Kraft auf dem Schraubenloch: die
Bohrungswand 100 Prozent, die angrenzenden Seitenflächen je 0,1
Prozent. Die Hälfte trennt beide Fälle mit großem Abstand und ist
keine knappe Schwelle.
"""

ZONENDURCHSICHT = 0.30
"""Wie durchsichtig eine Offset-Zone gezeichnet wird.

Sie soll zeigen, **wie weit der Offset reicht**, ohne das Bauteil
darunter zu verdecken -- man muss die Fläche sehen, von der sie
ausgeht.
"""


def zeichne_markierungen(
    ansicht, system, konfiguration, punkte, dreiecke, wissen=None
) -> dict[str, int]:
    """Lager, Kräfte und geschützte Bereiche auf dem Bauteil.

    **Flächen werden als Flächen gezeigt, nicht als Punktwolke.** Bis
    zum 25.10.2026 wurden die getroffenen Netzknoten als Kugeln
    gezeichnet; das sah nach einer Wolke im Raum aus und nicht nach
    einer markierten Fläche ("sie bekommen wie eine 3D-Wolke",
    gemeldet vom Nutzer). Jetzt werden die **Dreiecke** der Fläche im
    Farbattribut des Bauteils eingefärbt -- dieselbe Technik wie beim
    Hervorheben unter dem Mauszeiger, und kein Akteur, den der Picker
    fälschlich treffen könnte.

    **Eine Offset-Zone wird ein durchsichtiger Körper.** Sie ist ein
    Volumen und soll zeigen, wie weit sie über die Fläche hinausreicht;
    als Punktwolke war davon nichts zu sehen.

    Returns:
        Je Art die Zahl der eingefärbten Dreiecke bzw. gezeichneten
        Körper.
    """
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    # **Das gedrehte Netz kommt von aussen.** `netz_hin` legt jedes Mal
    # neue Felder an -- gemessen 22,6 ms am Testteil, und das bei jedem
    # Neuzeichnen der Markierungen.
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    toleranz = TREFFERANTEIL * float(konfiguration.voxelgroesse_mm)
    gezeigt: dict[str, int] = {}

    for art, angaben, farbe in (
        ("lager", konfiguration.lager, FARBE_LAGER),
        ("kraft", konfiguration.kraefte, FARBE_KRAFT),
    ):
        getroffen: list[np.ndarray] = []
        for angabe in angaben:
            auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, art)
            getroffen.append(_dreiecke_der_auswahl(punkte, dreiecke, auswahl, toleranz, wissen))
        alle = np.unique(np.concatenate(getroffen)) if getroffen else np.zeros(0, dtype=np.int64)
        gezeigt[art] = faerbe_flaechen(ansicht, alle, farbe)

    gezeigt["geschuetzt"] = _zeichne_zonen(ansicht, system, konfiguration)
    gezeigt["pfeile"] = _zeichne_kraftpfeile(ansicht, system, punkte, konfiguration, toleranz)
    return gezeigt


def _dreiecke_der_auswahl(punkte, dreiecke, auswahl, toleranz: float, wissen):
    """Welche Dreiecke des Bauteils eine Flächenauswahl bedeckt.

    **Immer ganze Flächenstücke**, egal woher die Einteilung kommt: aus
    dem CAD bei STEP, über den Knickwinkel bei STL. Beim Hervorheben
    unter dem Mauszeiger wird ohnehin das ganze Stück genommen; nur
    beim Markieren blieb es bis zum 25.10.2026 bei den Dreiecken, die
    nah genug liegen. Dieselbe Fläche sah dadurch beim Darüberfahren
    anders aus als nach dem Klick.

    Ohne Einteilung -- wenn es kein `Flaechenwissen` gibt -- bleibt es
    bei den nahen Dreiecken.
    """
    nah = auswahl.abstand(punkte) <= toleranz
    # Ein Dreieck zählt, wenn **alle** Ecken nah sind: Sonst franst die
    # markierte Fläche über ihren Rand hinaus aus.
    treffer = np.flatnonzero(nah[dreiecke].all(axis=1))
    if wissen is None or not treffer.size:
        return treffer
    marken = np.asarray(wissen.marken, dtype=np.int64)
    if marken.shape != (len(dreiecke),):
        return treffer

    # **Nur Flächen, die wirklich gemeint sind.** Ein Treffer genügt
    # nicht: Der Rand einer Bohrung berührt die Flächen daneben, und
    # die wurden dadurch ganz eingefärbt -- gemeldet vom Nutzer am
    # 25.10.2026 ("es hat wieder die große Fläche auf der Seite rot
    # gemacht, obwohl sie nicht ausgewählt wurde").
    #
    # Nachgemessen an einer Kraft auf dem Schraubenloch des Testteils:
    # die Bohrungswand 3.760 von 3.760 Dreiecken (100 %), die beiden
    # Seitenflächen 66 von 103.303 und 63 von 103.455 (je 0,1 %).
    # Dazwischen liegt reichlich Platz.
    je_flaeche = np.bincount(marken, minlength=int(marken.max()) + 1)
    getroffen = np.bincount(marken[treffer], minlength=len(je_flaeche))
    with np.errstate(invalid="ignore", divide="ignore"):
        anteil = np.where(je_flaeche > 0, getroffen / np.maximum(je_flaeche, 1), 0.0)
    gemeint = np.flatnonzero(anteil >= MINDESTANTEIL_FLAECHE)
    if not gemeint.size:
        # Keine Fläche ist überwiegend getroffen -- dann bleibt es bei
        # den Dreiecken selbst, statt nichts zu zeigen.
        return treffer
    return np.flatnonzero(np.isin(marken, gemeint))


def _zeichne_zonen(ansicht, system, konfiguration) -> int:
    """Die geschützten Bereiche als durchsichtige Körper.

    Ein geschützter Bereich ist ein **Volumen** -- ein Quader oder die
    Wandung um eine Bohrung. Gezeichnet wird seine Form, damit zu sehen
    ist, wie weit der Offset reicht.
    """
    import pyvista as pv

    from strukturoptimierer.geometry_in.aufbau import _volumenauswahl
    from strukturoptimierer.geometry_in.auswahl import Hohlzylinder, Quader

    gezeichnet = 0
    for nummer, angabe in enumerate(konfiguration.geschuetzt):
        auswahl = _volumenauswahl(angabe.auswahl, angabe.name, system)
        if isinstance(auswahl, Quader):
            koerper = pv.Box(
                bounds=(
                    -auswahl.halbe_kanten_mm[0],
                    auswahl.halbe_kanten_mm[0],
                    -auswahl.halbe_kanten_mm[1],
                    auswahl.halbe_kanten_mm[1],
                    -auswahl.halbe_kanten_mm[2],
                    auswahl.halbe_kanten_mm[2],
                )
            )
            # Die Achsen stehen als Zeilen; als Spalten drehen sie den
            # Einheitsquader in seine Lage.
            matrix = np.eye(4)
            matrix[:3, :3] = np.asarray(auswahl.achsen, dtype=np.float64).T
            matrix[:3, 3] = auswahl.mittelpunkt_mm
            koerper.transform(matrix, inplace=True)
        elif isinstance(auswahl, Hohlzylinder):
            koerper = pv.Cylinder(
                center=auswahl.mittelpunkt_mm,
                direction=auswahl.achse,
                radius=auswahl.aussen_radius_mm,
                height=auswahl.laenge_mm,
                capping=False,
            )
        else:  # pragma: no cover -- es gibt nur diese beiden Volumenarten
            continue
        ansicht.add_mesh(
            koerper,
            color=FARBE_GESCHUETZT,
            opacity=ZONENDURCHSICHT,
            name=f"zone_{nummer}",
            pickable=False,
        )
        gezeichnet += 1
    return gezeichnet


def _zeichne_kraftpfeile(ansicht, system, punkte, konfiguration, toleranz: float) -> int:
    """Je Kraft ein Pfeil in Kraftrichtung, am Schwerpunkt der Auswahl.

    Die Länge richtet sich nach dem Bauteil, nicht nach dem Betrag:
    100 N und 100.000 N sollen beide sichtbar sein, und worauf es
    ankommt, ist die Richtung.

    Der Pfeil endet **an** der Fläche und zeigt auf sie zu -- so sieht
    man, wo die Last angreift, statt eines Pfeils, der im Bauteil
    steckt.
    """
    import pyvista as pv

    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    if not konfiguration.kraefte or not len(punkte):
        return 0
    laenge = PFEILANTEIL * float(np.max(punkte.max(axis=0) - punkte.min(axis=0)))
    gezeichnet = 0
    for nummer, angabe in enumerate(konfiguration.kraefte):
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "kraft")
        getroffen = punkte[auswahl.abstand(punkte) <= toleranz]
        richtung = np.asarray(system.richtung_hin(angabe.kraft_N), dtype=np.float64)
        betrag = float(np.linalg.norm(richtung))
        if not getroffen.size or betrag < 1e-12:
            continue
        mitte = getroffen.mean(axis=0)
        einheit = richtung / betrag
        ansicht.add_mesh(
            pv.Arrow(start=mitte - einheit * laenge, direction=einheit, scale=laenge),
            color=FARBE_KRAFT,
            name=f"kraftpfeil_{nummer}",
            pickable=False,
        )
        gezeichnet += 1
    return gezeichnet


def zeichne_vorschau(ansicht, vorschau) -> dict[str, int]:
    """Nur das Bauteil -- fuer einen Entwurf ohne Lager und Kraefte.

    **Der Anlass.** Ein frisch geladenes STEP blieb unsichtbar: Die
    Ansicht haengt an `baue_aufgabe`, und das scheitert ohne Lager. Nur
    werden Lager im Fenster **angeklickt** -- dafuer muss das Teil erst
    zu sehen sein. Gemeldet vom Nutzer am 24.10.2026.
    """
    ansicht.clear()
    # **Massiv**: In einem frischen Entwurf liegt nichts im Bauteil, und
    # die Durchsicht zeigt dann nur die Kanten der Rueckseite.
    return {
        "bauteil": _zeichne_bauteil(
            ansicht, vorschau.system, vorschau.geometrie, durchsichtig=False
        )
    }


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

    gezeigt["bauteil"] = _zeichne_bauteil(ansicht, aufbau.system, aufbau.geometrie)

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


SPANNUNG_TITEL = "von Mises [MPa]"


def zeichne_spannung(ansicht, aufbau: Aufbau, datei, welche: str, netz=None) -> dict[str, int]:
    """Das Bauteil, gefärbt nach der Vergleichsspannung von Mises in MPa (ohne Verformung).

    Args:
        ansicht: Der pyvista-Plotter.
        aufbau: Für das Original (Bauteil im Druckkoordinatensystem).
        datei: Die Datei `spannungsbild.npz` des Laufs.
        welche: ``"original"`` oder ``"optimiert"``.
        netz: Pfad des optimierten Netzes (nur für ``"optimiert"``).

    **Eine Farbskala für beide**: von null bis zum größeren der beiden Höchstwerte, damit die
    Bilder vergleichbar sind. Die Werte sind Elementwerte aus dem Voxelmodell, auf die Knoten
    des Netzes übertragen (`werte_am_netz`) -- ein Bild zum Ansehen, kein Festigkeitsurteil.

    Raises:
        ValueError: bei unbekannter Seite, fehlender Datei oder fehlendem Netz.
    """
    import pyvista as pv
    import trimesh

    from strukturoptimierer.strength.spannungsbild import lies_spannungsbild, werte_am_netz

    if welche not in ("original", "optimiert"):
        raise ValueError(f"Unbekannte Spannungsseite '{welche}'.")
    bild, gitter = lies_spannungsbild(datei)
    if welche == "original":
        gedreht = aufbau.system.netz_hin(aufbau.geometrie.netz)
        knoten, flaechen = np.asarray(gedreht.vertices), np.asarray(gedreht.faces)
        werte = bild.original
    else:
        if netz is None:
            raise ValueError("Für die optimierte Spannung fehlt das Netz des Ergebnisses.")
        geladen = trimesh.load(str(netz))
        knoten, flaechen = np.asarray(geladen.vertices), np.asarray(geladen.faces)
        werte = bild.optimiert
    poly = pv.PolyData(knoten, _flaechen(flaechen))
    poly.point_data["spannung"] = werte_am_netz(knoten, werte, gitter)
    ansicht.clear()
    ansicht.add_mesh(
        poly,
        scalars="spannung",
        cmap="turbo",
        clim=(0.0, bild.skala_max),
        scalar_bar_args={"title": SPANNUNG_TITEL},
        name="spannung",
    )
    ansicht.add_axes()
    ansicht.view_isometric()
    ansicht.reset_camera()
    return {"dreiecke": int(len(flaechen)), "skala_max_mpa": int(round(bild.skala_max))}
