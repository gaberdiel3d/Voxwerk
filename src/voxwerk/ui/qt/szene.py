# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

import re
import weakref
from typing import TYPE_CHECKING, Any

import numpy as np

from voxwerk.ui.sprache import uebersetze

if TYPE_CHECKING:
    from voxwerk.geometry_in.aufbau import Aufbau

FARBE_BAUTEIL = "#a2a7ae"
"""Mittelgrau wie in CAD-Programmen (SolidCraft, Fusion 360): dunkler als der Hintergrund, damit
sich das Teil abhebt (Nutzer, 02.12.2026; vorher "lightsteelblue", dann Hellgrau "#c9d0d8")."""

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
from voxwerk.config.lesen import auswahlen_von  # noqa: E402
from voxwerk.core.drehbereich import gedrehte_last  # noqa: E402
from voxwerk.ui.ausrichtung import farbe_der_lage  # noqa: E402
from voxwerk.ui.darstellung import Darstellung  # noqa: E402
from voxwerk.ui.kantenbild import Kantenbild, striche_je_kante  # noqa: E402
from voxwerk.ui.netzverfeinern import verfeinere  # noqa: E402
from voxwerk.ui.zonenumriss import dreiecke_in_zonen, zonen_als_umriss  # noqa: E402

FARBE_GESCHUETZT = "mediumseagreen"
FARBE_LAGER = "royalblue"
FARBE_FEDER = "mediumturquoise"
FARBE_SYMMETRIE = "mediumorchid"
"""Blau für das Festgehaltene.

Vorher Orange. Der Nutzer schlug Grün vor -- das ist aber schon die
Farbe der geschützten Bereiche, und zwei Begriffe in derselben Farbe
sind schlimmer als eine ungewohnte. Blau stößt sich weder am grünen
Geschützt noch am roten Kraftpfeil (24.10.2026).
"""
FARBE_KRAFT = "crimson"
FARBE_BESCHLEUNIGUNG = "#d98200"  # wirkt auf alles, nicht nur auf eine rot markierte Fläche
FARBE_DREHPFEIL = "#4a0410"  # dunkler: Er liegt flach über der rot markierten Fläche.
FARBE_STELLUNG = "#f0788c"
"""Heller als die Kraft: die gerechneten Stellungen einer verstellbaren Kraft."""
FARBE_ERGEBNIS = "#ffc566"
FARBE_ZONENKOERPER = "#555555"
"""Dunkelgrau: die aus dem STEP wieder eingefügten Zonenkörper (Nutzer, 09.11.2026)."""


FARBE_ACHSEN = "#2b2f36"
"""Beschriftung des Achsenkreuzes: dunkel auf dem hellen Verlauf (vorher hell und kaum lesbar,
Audit Paket C, Punkt 10)."""


def zonenfarbe(konfiguration, zonenname: str) -> str:
    """Die Farbe einer geschützten Zone: die ihres Lagers oder ihrer Kraft, sonst Grün.

    Der Offset eines Lagers soll blau sein, der einer Kraft rot (Nutzer, 24.11.2026). Die
    Zuordnung steht im Namen (`neuer_zonenname`), siehe `ui/bearbeiten.py`;
    ein anders benannter Bereich ist ein eigener geschützter Bereich.
    """
    from voxwerk.ui.bearbeiten import zonen_zu

    for angaben, farbe in (
        (konfiguration.lager, FARBE_LAGER),
        (konfiguration.kraefte, FARBE_KRAFT),
        (konfiguration.federn, FARBE_FEDER),
    ):
        if any(zonen_zu(a.name, [zonenname]) for a in angaben):
            return farbe
    return FARBE_GESCHUETZT


# Wie lang ein Kraftpfeil im Verhaeltnis zur groessten Bauteilkante wird.
# Die Kraftbetraege taugen nicht als Laenge: 100 N und 100.000 N sollen
# beide sichtbar sein, und die Richtung ist das, worauf es ankommt.
PFEILANTEIL = 0.12
PFEILANTEIL_MEHRERE = 0.08
"""Pfeillänge, wenn eine Kraft an mehreren Stellen angreift: ein Pfeil je Stelle, also kleiner.

Vorher 0,18 für jeden Pfeil (Nutzer, 21.11.2026: kleiner, und an jeder Stelle einer)."""

GRUPPENABSTAND = 2.5
"""Lastknoten näher als so viele Voxelkanten gehören zu **einer** Stelle (ein Pfeil)."""


# Die Deckkraft des Bauteils, **wenn etwas darin liegt**, ist eine Einstellung des Nutzers
# (`ui/darstellung.py`, Vorgabe 0,55). Geschützte Bereiche, Lagerknoten und Kraftpfeile sitzen im
# Körper; ohne Durchsicht wären sie nicht zu sehen.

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


KANTENBREITE = 2
"""Linienbreite der sichtbaren Kanten (Pixel)."""

KANTENBREITE_VERDECKT = 1
"""Linienbreite der verdeckten Kanten, wenn sie gestrichelt gezeigt werden: feiner als die
sichtbaren (Nutzer, 24.11.2026)."""

STRICHE_JE_DIAGONALE = 90.0
"""So viele Strich-Lücke-Paare passen auf die Diagonale des Körpers. [A] -- nach Augenmaß."""

STRICHANTEIL = 0.6
"""Anteil des Strichs an einem Strich-Lücke-Paar."""


def _linienzellen(nummern: np.ndarray, versatz: int) -> np.ndarray:
    """Das Zellfeld für die Linien `nummern` (Punkt `i` nach Punkt `i + versatz`)."""
    n = len(nummern)
    return np.column_stack([np.full(n, 2, dtype=np.int64), nummern, nummern + versatz]).ravel()


def _ueberlagerung(ansicht):
    """Die zweite Zeichenebene über der Hauptebene, für die verdeckten Kanten.

    **Der Anlass.** Jede durchsichtige Schicht vor einer verdeckten Kante (Bauteil, Raster,
    Zonen, Lager, Kraft) schwächte sie weiter ab; wo mehrere lagen, war sie kaum noch zu sehen,
    wo eine lag, deutlich: "manche verdeckte Kanten sieht man, manche nicht" (Nutzer,
    24.11.2026). Die Ebene zeichnet nach allem anderen und räumt den Tiefenpuffer: Jede verdeckte
    Kante sieht gleich aus, wie viele Schichten auch vor ihr liegen.

    Sie teilt die Kamera der Hauptebene, fängt keine Maus ab und enthält nur Linien, die nicht
    angeklickt werden. Bauteil, sichtbare Kanten und alles Anklickbare bleiben in der Hauptebene.
    """
    from vtkmodules.vtkRenderingCore import vtkRenderer

    ebene = getattr(ansicht, "_voxwerk_ueber", None)
    haupt = ansicht.renderer
    if ebene is None:
        ebene = vtkRenderer()
        ebene.SetLayer(haupt.GetLayer() + 1)
        ebene.InteractiveOff()
        ebene.SetUseFXAA(True)
        fenster = ansicht.render_window
        fenster.SetNumberOfLayers(max(fenster.GetNumberOfLayers(), ebene.GetLayer() + 1))
        fenster.AddRenderer(ebene)
        ansicht._voxwerk_ueber = ebene
    ebene.SetActiveCamera(haupt.GetActiveCamera())
    return ebene


def _leere_ueberlagerung(ansicht) -> None:
    ebene = getattr(ansicht, "_voxwerk_ueber", None)
    if ebene is not None:
        ebene.RemoveAllViewProps()


class _Kanten:
    """Die Kanten eines Körpers: vorne normal, hinten wie vom Nutzer gewählt.

    Zwei Akteure (`<name>` für die sichtbaren, `<name>_verdeckt` für die hinteren). Welche Kante
    hinten liegt, hängt von der Kamera; `nachfuehren` rechnet es neu und tauscht die Linien nur,
    wenn sich etwas geändert hat. Das Strichmuster der Grafikbibliothek wirkt hier nicht
    (gemessen: VTK 9.7, alle drei Muster blieben durchgezogen); die Striche werden deshalb als
    eigene kurze Linien geschnitten (`striche_je_kante`).
    """

    def __init__(
        self,
        ansicht,
        punkte: np.ndarray,
        dreiecke: np.ndarray,
        farbe: str,
        name: str,
        darstellung: Darstellung,
        breite: int = KANTENBREITE,
        flaechennummer: np.ndarray | None = None,
        massiv: bool = False,
    ) -> None:
        import pyvista as pv

        self._pv = pv
        self.massiv = massiv
        """Vor einem undurchsichtigen Körper: alle Kanten in der Hauptebene, verdeckt ist, was der
        Tiefenpuffer verdeckt (Nutzer, 02.12.2026: Umrisskanten landeten sonst bei den blassen
        verdeckten, weil eine der beiden Flächen abgewandt ist)."""
        self.ansicht = ansicht
        self.kantenbild = Kantenbild(punkte, dreiecke, KNICKWINKEL_GRAD, flaechennummer)
        self.anzahl = self.kantenbild.anzahl
        self.breite = breite
        self.darstellung = darstellung
        self._letzte: np.ndarray | None = None
        if not self.anzahl:
            return
        a, b = self.kantenbild.ende_a, self.kantenbild.ende_b
        self._voll = np.vstack([a, b])
        diagonale = float(np.linalg.norm(np.ptp(self._voll, axis=0)))
        periode = max(diagonale / STRICHE_JE_DIAGONALE, 1e-9)
        self._striche = striche_je_kante(
            a, b, STRICHANTEIL * periode, (1.0 - STRICHANTEIL) * periode
        )
        self._strichpunkte = np.vstack([self._striche.anfang, self._striche.ende])
        alle = np.arange(self.anzahl, dtype=np.int64)
        start = pv.PolyData(self._voll, lines=_linienzellen(alle, self.anzahl))
        self._vorn = ansicht.add_mesh(
            start, color=farbe, line_width=breite, name=name, pickable=False
        )
        self._hinten = ansicht.add_mesh(
            start.copy(), color=farbe, line_width=breite, name=f"{name}_verdeckt", pickable=False
        )
        # Aus der Hauptebene in die Ebene darüber; im Wörterbuch der Ansicht bleibt der Akteur.
        ansicht.renderer.RemoveActor(self._hinten)
        _ueberlagerung(ansicht).AddActor(self._hinten)
        self.nachfuehren(erzwingen=True)

    def setze_kanten(self, darstellung: Darstellung) -> None:
        """Intensität und Strichart der verdeckten Kanten wechseln und neu zeichnen."""
        self.darstellung = darstellung
        if self.anzahl:
            self.nachfuehren(erzwingen=True)

    def nachfuehren(self, erzwingen: bool = False) -> None:
        """Vorne und hinten nach der aktuellen Kamera verteilen."""
        if not self.anzahl:
            return
        kamera = self.ansicht.renderer.GetActiveCamera()
        if self.massiv:
            vorne = np.ones(self.anzahl, dtype=bool)
        elif kamera.GetParallelProjection():
            vorne = self.kantenbild.sichtbar_parallel(
                -np.asarray(kamera.GetDirectionOfProjection())
            )
        else:
            vorne = self.kantenbild.sichtbar(np.asarray(kamera.GetPosition()))
        if not erzwingen and self._letzte is not None and np.array_equal(vorne, self._letzte):
            return
        self._letzte = vorne
        pv = self._pv
        self._vorn.mapper.dataset = pv.PolyData(
            self._voll, lines=_linienzellen(np.flatnonzero(vorne), self.anzahl)
        )
        d = self.darstellung
        sichtbar = d.kanten_intensitaet > 0.0 and not self.massiv
        self._hinten.SetVisibility(sichtbar)
        if not sichtbar:
            return
        # Intensität 1 ist wie die sichtbaren Kanten (Farbe, Breite, volle Deckkraft); darunter
        # werden sie blasser und dünner.
        stark = d.kanten_intensitaet >= 1.0
        self._hinten.prop.opacity = d.kanten_intensitaet
        self._hinten.prop.line_width = self.breite if stark else KANTENBREITE_VERDECKT
        if d.gestrichelt:
            nummern = np.flatnonzero(~vorne[self._striche.kante])
            self._hinten.mapper.dataset = pv.PolyData(
                self._strichpunkte, lines=_linienzellen(nummern, len(self._striche.kante))
            )
        else:
            self._hinten.mapper.dataset = pv.PolyData(
                self._voll, lines=_linienzellen(np.flatnonzero(~vorne), self.anzahl)
            )


def _kantenregister(ansicht) -> dict[str, _Kanten]:
    """Die Kantenbilder dieser Ansicht, nach Namen (lebt an der Ansicht, nicht im Modul)."""
    if getattr(ansicht, "_voxwerk_kanten", None) is None:
        ansicht._voxwerk_kanten = {}
    return ansicht._voxwerk_kanten


def verdeckte_kanten_akteur(ansicht, name: str):
    """Der Akteur der verdeckten Kanten zu `name` (etwa `bauteilkanten`), sonst `None`.

    Er liegt in der Ebene über der Hauptebene und steht deshalb nicht im Wörterbuch `actors`.
    """
    kanten = _kantenregister(ansicht).get(name)
    return None if kanten is None else kanten._hinten


def _kanten_nachfuehren(ansicht) -> None:
    """Bei jeder Kamerabewegung: Kanten vorne und hinten neu verteilen."""
    try:
        for kanten in list(_kantenregister(ansicht).values()):
            kanten.nachfuehren()
    except (RuntimeError, ValueError, AttributeError):
        # Eine Lesehilfe darf die Kamerabewegung nicht abbrechen.
        pass


def _beobachte_kamera(ansicht) -> None:
    """Hängt einmal je Kamera die Nachführung der Kanten an."""
    kamera = ansicht.renderer.GetActiveCamera()
    ebene = getattr(ansicht, "_voxwerk_ueber", None)
    if ebene is not None:
        ebene.SetActiveCamera(kamera)
    if getattr(ansicht, "_voxwerk_kamera", None) is kamera:
        return
    ansicht._voxwerk_kamera = kamera
    # Schwach wie in `kamera.py`: VTK hält den Beobachter, und ein starker Verweis auf die
    # Ansicht schlösse einen Kreis, den die Speicherbereinigung nicht sieht (Audit B28).
    ref = weakref.ref(ansicht)

    def nachfuehren(*_args) -> None:
        ziel = ref()
        if ziel is not None:
            _kanten_nachfuehren(ziel)

    kamera.AddObserver("ModifiedEvent", nachfuehren)


def _zeichne_kanten(
    ansicht,
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    farbe: str,
    name: str,
    darstellung: Darstellung,
    breite: int = KANTENBREITE,
    flaechennummer: np.ndarray | None = None,
    massiv: bool = False,
) -> int:
    """Zeichnet die Kanten eines Dreiecksnetzes und meldet sie zum Nachführen an."""
    for alt in (name, f"{name}_verdeckt"):
        if alt in ansicht.actors:
            ebene = getattr(ansicht, "_voxwerk_ueber", None)
            if ebene is not None:
                ebene.RemoveActor(ansicht.actors[alt])
            ansicht.remove_actor(alt, render=False)
    register = _kantenregister(ansicht)
    register.pop(name, None)
    # Vor einem massiven Bauteil auch die Kanten der Markierungen und Zonen in der Hauptebene: In
    # der Ebene darüber schienen sie durch das Bauteil (Nutzer, 02.12.2026).
    bauteil = ansicht.actors.get("bauteil")
    if bauteil is not None and bauteil.prop.opacity >= MASSIV:
        massiv = True
    kanten = _Kanten(
        ansicht, punkte, dreiecke, farbe, name, darstellung, breite, flaechennummer, massiv
    )
    if kanten.anzahl:
        register[name] = kanten
        _beobachte_kamera(ansicht)
    return kanten.anzahl


def setze_darstellung(ansicht, darstellung: Darstellung, mit_inhalt: bool) -> None:
    """Wendet eine geänderte Darstellung auf das Bild an, ohne neu aufzubauen.

    Args:
        mit_inhalt: ``True``, wenn etwas im Bauteil liegt (Lager, Kraft, Zone). Nur dann ist das
            Bauteil durchsichtig; sonst bleibt es massiv.
    """
    bauteil = ansicht.actors.get("bauteil")
    deckkraft = darstellung.deckkraft if mit_inhalt else MASSIV
    if bauteil is not None:
        bauteil.prop.opacity = deckkraft
    for kanten in _kantenregister(ansicht).values():
        kanten.massiv = deckkraft >= MASSIV
        kanten.setze_kanten(darstellung)


def _cad_flaechennummer(geometrie, anzahl_dreiecke: int) -> np.ndarray | None:
    """Die CAD-Flächennummer je Dreieck (STEP), falls sie zum Netz passt, sonst `None`."""
    nummer = getattr(geometrie, "flaechennummer", None)
    if nummer is None or len(nummer) != anzahl_dreiecke:
        return None
    return np.asarray(nummer)


def _zeichne_bauteil(
    ansicht,
    system,
    geometrie,
    durchsichtig: bool = True,
    darstellung: Darstellung | None = None,
) -> int:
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

    darstellung = darstellung or Darstellung()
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
    deckkraft = darstellung.deckkraft if durchsichtig else MASSIV
    akteur = ansicht.add_mesh(
        koerper,
        scalars=FARBFELD,
        rgb=True,
        opacity=deckkraft,
        name="bauteil",
        **SCHATTIERUNG_BAUTEIL,
    )
    _flaechen_hinter_kanten(akteur)
    try:
        _zeichne_kanten(
            ansicht,
            np.asarray(gedreht.vertices),
            np.asarray(gedreht.faces),
            FARBE_KANTE,
            "bauteilkanten",
            darstellung,
            flaechennummer=_cad_flaechennummer(geometrie, len(gedreht.faces)),
            massiv=deckkraft >= MASSIV,
        )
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
    ansicht,
    system,
    konfiguration,
    punkte,
    dreiecke,
    wissen=None,
    gewaehlt: str | None = None,
    darstellung: Darstellung | None = None,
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
    from voxwerk.geometry_in.aufbau import _flaechenauswahl

    darstellung = darstellung or Darstellung()
    # Was früher eingefärbt war und jetzt nicht mehr dazugehört (gelöschtes Lager, gelöschte Kraft),
    # geht zurück auf die Grundfarbe: eingefärbt wird unten nur, was jetzt gilt.
    setze_farben_zurueck(ansicht)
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
        ("feder", konfiguration.federn, FARBE_FEDER),  # fehlte bis Audit B15 (04.12.2026)
    ):
        getroffen: list[np.ndarray] = []
        for angabe in angaben:
            for roh in auswahlen_von(angabe):
                auswahl = _flaechenauswahl(roh, angabe.name, system, art)
                getroffen.append(_dreiecke_der_auswahl(punkte, dreiecke, auswahl, toleranz, wissen))
        alle = np.unique(np.concatenate(getroffen)) if getroffen else np.zeros(0, dtype=np.int64)
        gezeigt[art] = faerbe_flaechen(ansicht, alle, farbe)
        _zeichne_flaeche_deckend(ansicht, alle, farbe, art)

    gezeigt["geschuetzt"] = _zeichne_zonen(ansicht, system, konfiguration, darstellung)
    # **Etwas im Bauteil, dann durchsichtig** -- sonst verdeckt es Zonen, Lager und Kraft (Nutzer,
    # 24.11.2026: der Offset ging im undurchsichtigen Bauteil unter). Ohne Markierung massiv.
    # Über `setze_darstellung`, damit die Kanten (oben vor massivem Bauteil gezeichnet) wieder
    # die verdeckten zeigen, wenn es durchsichtig wird (Audit B15).
    mit_inhalt = bool(
        konfiguration.lager
        or konfiguration.kraefte
        or konfiguration.geschuetzt
        or konfiguration.federn
    )
    setze_darstellung(ansicht, darstellung, mit_inhalt)
    gezeigt["pfeile"] = _zeichne_kraftpfeile(ansicht, system, punkte, konfiguration, toleranz)
    gezeigt["punktmassen"] = _zeichne_punktmassen(
        ansicht, system, punkte, dreiecke, konfiguration, toleranz, wissen
    )
    gezeigt["beschleunigungen"] = _zeichne_beschleunigungen(ansicht, system, punkte, konfiguration)
    gezeigt.update(zeichne_symmetrien(ansicht, system, punkte, konfiguration))
    gezeigt["bettflaechen"] = zeichne_bettflaechen(
        ansicht, system, punkte, konfiguration.bettflaechen, gewaehlt
    )
    return gezeigt


FLAECHE_DECKKRAFT = 0.9
"""Wie deckend die Fläche eines Lagers oder einer Kraft gezeichnet wird (1 = massiv)."""


def _zeichne_flaeche_deckend(ansicht, dreiecke: np.ndarray, farbe: str, art: str) -> None:
    """Legt die Fläche eines Lagers oder einer Kraft deckend samt Rand über das Bauteil.

    **Der Anlass.** Die Einfärbung im Farbfeld (`faerbe_flaechen`) mischt sich mit dem halb
    durchsichtigen Bauteil und geht darin unter (Nutzer, 24.11.2026: "das Lager sehe ich auch
    nicht, genauso wenig die Kraft"). Das Farbfeld bleibt, weil das Hervorheben unter dem
    Mauszeiger darauf aufbaut. Die Fläche und der Rand sind **nicht anklickbar**: Ein Akteur, den
    der Picker trifft, hat früher einen Absturz verursacht (siehe `_zeichne_bauteil`).
    """
    for name in (f"{art}_flaeche", f"{art}_rand"):
        if name in ansicht.actors:
            ansicht.remove_actor(name, render=False)
    akteur = ansicht.actors.get("bauteil")
    nummern = np.asarray(dreiecke, dtype=np.int64).ravel()
    if akteur is None or not nummern.size:
        return
    netz = akteur.mapper.dataset
    nummern = nummern[(nummern >= 0) & (nummern < netz.n_cells)]
    if not nummern.size:
        return
    teil = netz.extract_cells(nummern).extract_surface(algorithm="dataset_surface")
    flaeche = ansicht.add_mesh(
        teil, color=farbe, opacity=FLAECHE_DECKKRAFT, name=f"{art}_flaeche", pickable=False
    )
    # Die Fläche liegt in der des Bauteils: ohne Versatz flimmern beide gegeneinander.
    flaeche.mapper.SetResolveCoincidentTopologyToPolygonOffset()
    flaeche.mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2.0, -2.0)
    rand = teil.extract_feature_edges(
        feature_angle=30.0,
        boundary_edges=True,
        feature_edges=False,
        manifold_edges=False,
        non_manifold_edges=False,
    )
    if rand.n_points:
        ansicht.add_mesh(
            rand, color=farbe, line_width=KANTENBREITE, name=f"{art}_rand", pickable=False
        )


BETT = "bettflaeche_"
"""Anfang der Namen aller Akteure der Bauteillagen im Bild."""

BETT_DURCHSICHT_GEWAEHLT = 0.40
BETT_DURCHSICHT_ANDERE = 0.15
"""Wie deckend die Fläche der gewählten und der anderen Bauteillagen gezeichnet wird."""

BETT_RASTERZELLEN = 8
"""Rund so viele Rasterzellen liegen auf der längeren Seite der Fläche."""


def _rasterschritt(laenge: float) -> float:
    """Ein runder Rasterschritt (1, 2 oder 5 mal Zehnerpotenz) von rund `laenge / 8` Zellen."""
    if not laenge > 0.0:
        raise ValueError(f"Die Länge für das Raster muss positiv sein, angegeben ist {laenge}.")
    roh = laenge / BETT_RASTERZELLEN
    zehner = 10.0 ** np.floor(np.log10(roh))
    for faktor in (1.0, 2.0, 5.0, 10.0):
        if roh <= faktor * zehner * 1.0001:
            return float(faktor * zehner)
    return float(10.0 * zehner)


def zeichne_bettflaechen(
    ansicht, system, punkte: np.ndarray, lagen, gewaehlt: str | None = None
) -> int:
    """Jede Bauteillage als gerasterte Fläche in ihrer Farbe, mit dem Namen in der Ecke.

    Die Fläche liegt in der Bettebene (Punkt und Normale der Bettfläche, ins Bildsystem gedreht)
    und deckt das Bauteil von oben gesehen ab. Das Raster hat quadratische Zellen mit rundem
    Schritt; die gewählte Lage ist deckender gezeichnet. Nichts davon ist pickbar: Der Picker
    sucht nur im Bauteil, ein Klick geht durch die Fläche hindurch. Alte Akteure werden zuerst
    entfernt, eine gelöschte Lage verschwindet also.

    Returns:
        Wie viele Bauteillagen gezeichnet wurden.
    """
    import pyvista as pv

    for name in [n for n in list(ansicht.actors) if str(n).startswith(BETT)]:
        ansicht.remove_actor(name, reset_camera=False, render=False)
    if not lagen or len(punkte) == 0:
        return 0

    gezeichnet = 0
    for stelle, lage in enumerate(lagen):
        farbe = farbe_der_lage(stelle)
        fuss = np.asarray(system.punkt_hin(np.asarray(lage.punkt_mm, dtype=float)), dtype=float)
        n = np.asarray(system.richtung_hin(np.asarray(lage.normale, dtype=float)), dtype=float)
        n /= np.linalg.norm(n)
        # Zwei Achsen in der Ebene: die Koordinatenachse mit der kleinsten Komponente von n.
        hilfe = np.zeros(3)
        hilfe[int(np.argmin(np.abs(n)))] = 1.0
        u = np.cross(n, hilfe)
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        s, t = (punkte - fuss) @ u, (punkte - fuss) @ v
        schritt = _rasterschritt(max(float(np.ptp(s)), float(np.ptp(t)), 1e-6))
        zellen_u = max(1, int(np.ceil(float(np.ptp(s)) * 1.1 / schritt)))
        zellen_v = max(1, int(np.ceil(float(np.ptp(t)) * 1.1 / schritt)))
        mitte_s, mitte_t = 0.5 * (s.min() + s.max()), 0.5 * (t.min() + t.max())
        gs = mitte_s + schritt * (np.arange(zellen_u + 1) - zellen_u / 2.0)
        gt = mitte_t + schritt * (np.arange(zellen_v + 1) - zellen_v / 2.0)
        netz = fuss + gs[:, None, None] * u[None, None, :] + gt[None, :, None] * v[None, None, :]
        gitter = pv.StructuredGrid(netz[..., 0], netz[..., 1], netz[..., 2])
        staerker = lage.name == gewaehlt
        ansicht.add_mesh(
            gitter,
            color=farbe,
            opacity=BETT_DURCHSICHT_GEWAEHLT if staerker else BETT_DURCHSICHT_ANDERE,
            pickable=False,
            name=f"{BETT}{lage.name}",
            reset_camera=False,
            render=False,
        )
        ansicht.add_mesh(
            gitter,
            color=farbe,
            style="wireframe",
            line_width=2.5 if staerker else 1.5,
            pickable=False,
            name=f"{BETT}raster_{lage.name}",
            reset_camera=False,
            render=False,
        )
        ecke = fuss + gs[-1] * u + gt[-1] * v
        ansicht.add_point_labels(
            ecke[None, :],
            [lage.name],
            name=f"{BETT}text_{lage.name}",
            font_size=14,
            text_color=farbe,
            shape_color="#23262b",
            shape_opacity=0.75,
            show_points=False,
            always_visible=True,
            pickable=False,
            reset_camera=False,
            render=False,
        )
        gezeichnet += 1
    return gezeichnet


def zeichne_symmetrien(ansicht, system, punkte: np.ndarray, konfiguration) -> dict[str, int]:
    """Symmetrieebenen und Drehsymmetrie; die Aufgabe selbst (`zeichne`) kennt beide nicht."""
    return {
        "symmetrie": _zeichne_symmetrie(ansicht, system, punkte, konfiguration),
        "drehsymmetrie": _zeichne_drehsymmetrie(
            ansicht, system, punkte, getattr(konfiguration, "drehsymmetrie", None)
        ),
    }


def _zeichne_symmetrie(ansicht, system, punkte: np.ndarray, konfiguration) -> int:
    """Die Symmetrieebenen als durchsichtige Scheiben, so groß wie das Bauteil.

    Nicht pickbar: Der Picker sucht nur im Bauteil (`_picke`), die Scheibe nimmt also keinen Klick
    weg. Eine Ebene, die gelöscht wurde, verschwindet: Alle alten Scheiben werden zuerst entfernt.
    """
    import pyvista as pv

    for name in [n for n in list(ansicht.actors) if str(n).startswith("symmetrie_")]:
        ansicht.remove_actor(name, render=False)
    ebenen = getattr(konfiguration, "symmetrie", ())
    if not ebenen or len(punkte) == 0:
        return 0
    mitte = 0.5 * (punkte.min(axis=0) + punkte.max(axis=0))
    groesse = 1.2 * float(np.linalg.norm(punkte.max(axis=0) - punkte.min(axis=0)))
    for ebene in ebenen:
        ort = np.asarray(system.punkt_hin(np.asarray(ebene.punkt_mm, dtype=float)))
        richtung = np.asarray(system.richtung_hin(np.asarray(ebene.normale, dtype=float)))
        # Die Scheibe sitzt in der Ebene, mittig über dem Bauteil (Fußpunkt der Mitte).
        fuss = mitte + ((ort - mitte) @ richtung) * richtung
        scheibe = pv.Plane(center=fuss, direction=richtung, i_size=groesse, j_size=groesse)
        ansicht.add_mesh(
            scheibe,
            color=FARBE_SYMMETRIE,
            opacity=0.22,
            pickable=False,
            name=f"symmetrie_{ebene.name}",
            reset_camera=False,
        )
    return len(ebenen)


def _zeichne_drehsymmetrie(ansicht, system, punkte: np.ndarray, angabe) -> int:
    """Die Teilungslinien von der Drehachse nach außen, oben und unten am Bauteil.

    Die Linie bei 0° ist dicker und beschriftet. `None` als Angabe nimmt die Linien weg.

    Returns:
        Die Zahl der Teilungen.
    """
    import pyvista as pv

    for name in [n for n in list(ansicht.actors) if str(n).startswith("drehsymmetrie_")]:
        ansicht.remove_actor(name, render=False)
    if angabe is None or len(punkte) == 0:
        return 0
    ort = np.asarray(system.punkt_hin(angabe.achse_punkt_mm))
    achse = np.asarray(system.richtung_hin(angabe.achse_richtung))
    erste = np.asarray(system.richtung_hin(angabe.arm_mm))
    erste = erste / np.linalg.norm(erste)
    quer = np.cross(achse, erste)
    hoehe = (punkte - ort) @ achse
    radius = float(np.linalg.norm(punkte - ort - np.outer(hoehe, achse), axis=1).max())
    rand = 0.02 * radius  # knapp über der Fläche, sonst flimmert die Linie in ihr
    ebenen = (float(hoehe.min()) - rand, float(hoehe.max()) + rand)
    winkel = 2.0 * np.pi * np.arange(angabe.anzahl) / angabe.anzahl
    aussen = 1.12 * radius * (np.outer(np.cos(winkel), erste) + np.outer(np.sin(winkel), quer))
    for name, nummern, breite in (
        ("null", slice(0, 1), 6),
        ("teilung", slice(1, None), 2),
    ):
        ecken = [e for h in ebenen for a in aussen[nummern] for e in (ort + h * achse,) * 2]
        ecken = np.array(ecken)
        ecken[1::2] += np.tile(aussen[nummern], (2, 1))
        linien = pv.PolyData(ecken, lines=np.insert(np.arange(len(ecken)), slice(0, None, 2), 2))
        ansicht.add_mesh(
            linien,
            color=FARBE_SYMMETRIE,
            line_width=breite,
            lighting=False,
            pickable=False,
            name=f"drehsymmetrie_{name}",
            reset_camera=False,
        )
    ansicht.add_point_labels(
        np.array([ort + ebenen[1] * achse + 1.05 * aussen[0]]),
        ["0°"],
        name="drehsymmetrie_text",
        font_size=15,
        text_color="#ffffff",
        shape_color=FARBE_SYMMETRIE,
        show_points=False,
        always_visible=True,
        pickable=False,
        reset_camera=False,
    )
    return int(angabe.anzahl)


def zeichne_kante_unter_zeiger(ansicht, segmente: np.ndarray | None) -> None:
    """Hebt eine Kante `(k, 2, 3)` oder Ecke (ein Segment ohne Länge) hervor; `None`: weg."""
    if "kante_unter_zeiger" in ansicht.actors:
        ansicht.remove_actor("kante_unter_zeiger", render=False)
    if segmente is None:
        return
    import pyvista as pv

    segmente = np.asarray(segmente, dtype=np.float64)
    gemeinsam = {
        "name": "kante_unter_zeiger",
        "color": FARBE_UNTER_ZEIGER,
        "pickable": False,
        "reset_camera": False,
        "render": False,
    }
    if np.allclose(segmente[:, 0], segmente[:, 1]):
        ansicht.add_points(
            segmente[0, :1], point_size=16, render_points_as_spheres=True, **gemeinsam
        )
    else:
        ansicht.add_mesh(
            pv.line_segments_from_points(segmente.reshape(-1, 3)), line_width=7, **gemeinsam
        )


def zeichne_drehachse(
    ansicht, punkte: np.ndarray, achse: tuple[np.ndarray, np.ndarray] | None
) -> None:
    """Die Drehachse der Fliehkraft als Linie durch das Bauteil, mit Schild; `None` nimmt sie weg.

    `achse` sind Punkt und Richtung in Druckkoordinaten.
    """
    for name in [n for n in list(ansicht.actors) if str(n).startswith("drehachse")]:
        ansicht.remove_actor(name, render=False)
    if achse is None or len(punkte) == 0:
        return
    import pyvista as pv

    ort, richtung = (np.asarray(w, dtype=np.float64) for w in achse)
    richtung = richtung / np.linalg.norm(richtung)
    laengs = (punkte - ort) @ richtung
    ueber = 0.15 * float(np.linalg.norm(punkte.max(axis=0) - punkte.min(axis=0)))
    enden = ort + np.outer([laengs.min() - ueber, laengs.max() + ueber], richtung)
    ansicht.add_mesh(
        pv.Line(enden[0], enden[1]),
        name="drehachse",
        color=FARBE_KRAFT,
        line_width=4,
        pickable=False,
        reset_camera=False,
        render=False,
    )
    ansicht.add_point_labels(
        enden[1:],
        [uebersetze("Drehachse")],
        name="drehachse_schild",
        font_size=15,
        text_color="#ffffff",
        shape_color=FARBE_KRAFT,
        show_points=False,
        always_visible=True,
        pickable=False,
        reset_camera=False,
    )


def zeichne_gewaehltes(
    ansicht, stellen: list[tuple[np.ndarray, str]], farbe: str = FARBE_SYMMETRIE
) -> None:
    """Namensschilder an den schon gewählten Stellen; eine leere Liste nimmt sie weg."""
    for name in [n for n in list(ansicht.actors) if str(n).startswith("gewaehlt_")]:
        ansicht.remove_actor(name, render=False)
    if not stellen:
        return
    ansicht.add_point_labels(
        np.array([ort for ort, _text in stellen]),
        [text for _ort, text in stellen],
        name="gewaehlt_symmetrie",
        font_size=15,
        text_color="#ffffff",
        shape_color=farbe,
        point_color=farbe,
        point_size=12,
        render_points_as_spheres=True,
        always_visible=True,
        pickable=False,
        reset_camera=False,
    )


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


def kegelstumpf_mantel(
    mitte: np.ndarray, achse: np.ndarray, r_anfang: float, r_ende: float, laenge: float
):
    """Der Mantel eines Kegelstumpfs als pyvista-Fläche (ohne Deckel).

    pyvista kennt nur den vollen Kegel; die Schale um eine Senkung braucht den Stumpf. "Anfang"
    liegt bei `mitte - achse * laenge / 2`, wie in der Auswahl.
    """
    import pyvista as pv

    from voxwerk.ui.zonenumriss import KREISSEGMENTE, _querachsen

    u, v = _querachsen(achse)
    winkel = np.linspace(0.0, 2.0 * np.pi, KREISSEGMENTE, endpoint=False)
    rund = np.outer(np.cos(winkel), u) + np.outer(np.sin(winkel), v)
    unten = mitte - achse * laenge / 2.0 + r_anfang * rund
    oben = mitte + achse * laenge / 2.0 + r_ende * rund
    i = np.arange(KREISSEGMENTE)
    j = (i + 1) % KREISSEGMENTE
    n = KREISSEGMENTE
    vierecke = np.column_stack([np.full(n, 4), i, j, n + j, n + i]).ravel()
    return pv.PolyData(np.vstack([unten, oben]), vierecke)


def _zeichne_zonen(ansicht, system, konfiguration, darstellung: Darstellung | None = None) -> int:
    """Die geschützten Bereiche als durchsichtige Körper.

    Ein geschützter Bereich ist ein **Volumen** -- ein Quader, die
    Wandung um eine Bohrung oder die Schale um eine Senkung. Gezeichnet
    wird seine Form, damit zu sehen ist, wie weit der Offset reicht.
    """
    import pyvista as pv

    darstellung = darstellung or Darstellung()
    from voxwerk.geometry_in.aufbau import _volumenauswahl
    from voxwerk.geometry_in.auswahl import Flaechenschale, Hohlkegel, Hohlzylinder, Quader
    from voxwerk.geometry_in.vertiefung import Vertiefung
    from voxwerk.ui.zonenumriss import eckpunkte_unter

    # Zonen, die es nicht mehr gibt, nicht stehen lassen
    ebene = getattr(ansicht, "_voxwerk_ueber", None)
    for name in [n for n in ansicht.actors if n.startswith(("zone_", "zone_kanten_"))]:
        if ebene is not None:
            ebene.RemoveActor(ansicht.actors[name])
        ansicht.remove_actor(name, render=False)
    register = _kantenregister(ansicht)
    for name in [n for n in register if n.startswith("zone_kanten_")]:
        del register[name]

    gezeichnet = 0
    for nummer, angabe in enumerate(konfiguration.geschuetzt):
        auswahl = _volumenauswahl(angabe.auswahl, angabe.name, system)
        farbe = zonenfarbe(konfiguration, angabe.name)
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
        elif isinstance(auswahl, Hohlkegel):
            koerper = kegelstumpf_mantel(
                auswahl.mittelpunkt_mm,
                auswahl.achse,
                auswahl.aussen_radius_anfang_mm,
                auswahl.aussen_radius_ende_mm,
                auswahl.laenge_mm,
            )
        elif isinstance(auswahl, Flaechenschale):
            # Die Unterseite der Schale; die Oberseite ist die Bauteilfläche selbst.
            dreiecke = np.asarray(auswahl.dreiecke, dtype=np.int64)
            koerper = pv.PolyData(
                eckpunkte_unter(auswahl),
                np.column_stack([np.full(len(dreiecke), 3), dreiecke]).ravel(),
            )
        elif isinstance(auswahl, Vertiefung):
            koerper = pv.merge(
                [
                    pv.PolyData(e, np.column_stack([np.full(len(d), 3), d]).ravel())
                    for e, d in auswahl.huellen()
                ],
                merge_points=False,
            ).extract_surface(algorithm="dataset_surface")
        else:  # pragma: no cover -- es gibt nur diese fünf Volumenarten
            continue
        ansicht.add_mesh(
            koerper,
            color=farbe,
            opacity=ZONENDURCHSICHT,
            name=f"zone_{nummer}",
            pickable=False,
        )
        # Die Kanten des Offsets, damit man sieht, wo er endet (Nutzer, 24.11.2026). Erst die
        # doppelten Ecken je Fläche zusammenlegen, sonst teilen Nachbarflächen keine Kante.
        netz = koerper.clean().triangulate()
        _zeichne_kanten(
            ansicht,
            np.asarray(netz.points),
            np.asarray(netz.faces).reshape(-1, 4)[:, 1:],
            farbe,
            f"zone_kanten_{nummer}",
            darstellung,
        )
        gezeichnet += 1
    return gezeichnet


def kraftpfeile(
    system, punkte, kraefte, toleranz: float
) -> tuple[list[tuple[int, int, np.ndarray, np.ndarray]], float]:
    """Wo die Kraftpfeile stehen: je markierter Stelle eine Spitze, dazu die Länge aller Pfeile.

    Returns:
        Die Liste (Nummer der Kraft, Nummer der Stelle, Spitze, Einheitsvektor der Richtung) und
        die Pfeillänge in mm.
    """
    from voxwerk.geometry_in.aufbau import _flaechenauswahl

    kante = float(np.max(punkte.max(axis=0) - punkte.min(axis=0)))
    stellen: list[tuple[int, int, np.ndarray, np.ndarray]] = []
    for nummer, angabe in enumerate(kraefte):
        richtung = np.asarray(system.richtung_hin(angabe.kraft_N), dtype=np.float64)
        betrag = float(np.linalg.norm(richtung))
        if betrag < 1e-12 and not angabe.druck_MPa:
            continue
        for k, roh in enumerate(auswahlen_von(angabe)):
            auswahl = _flaechenauswahl(roh, angabe.name, system, "kraft")
            getroffen = punkte[auswahl.abstand(punkte) <= toleranz]
            if not getroffen.size:
                continue
            mitte = getroffen.mean(axis=0)
            if not angabe.druck_MPa:
                stellen.append((nummer, k, mitte, richtung / betrag))
                continue
            # Druck wirkt senkrecht zur Fläche, positiv ins Bauteil.
            normale = getattr(auswahl, "normale", None)
            if normale is None and hasattr(auswahl, "normale_bei"):
                normale = auswahl.normale_bei(mitte[None, :])[0]
            if normale is not None:
                n = np.asarray(normale, dtype=np.float64) / float(np.linalg.norm(normale))
                stellen.append((nummer, k, mitte, -np.sign(angabe.druck_MPa) * n))
    return stellen, (PFEILANTEIL if len(stellen) <= 1 else PFEILANTEIL_MEHRERE) * kante


def lastpfeil(spitze: np.ndarray, richtung: np.ndarray, laenge: float, beide: bool = False):
    """Ein Pfeil, der in `spitze` endet; mit `beide` hat er auch am anderen Ende eine Spitze.

    Der Doppelpfeil steht für eine Last in beide Richtungen, gleich groß gezeichnet: Die Pfeile
    zeigen die Richtung, nicht den Betrag.
    """
    import pyvista as pv

    if not beide:
        return pv.Arrow(start=spitze - richtung * laenge, direction=richtung, scale=laenge)
    mitte = spitze - 0.5 * laenge * richtung
    haelften = [
        pv.Arrow(
            start=mitte,
            direction=e,
            scale=0.5 * laenge,
            tip_length=0.5,
            tip_radius=0.2,
            shaft_radius=0.1,
        )
        for e in (richtung, -richtung)
    ]
    return haelften[0].merge(haelften[1]).extract_surface(algorithm="dataset_surface")


def drehpfeil(mitte: np.ndarray, moment: np.ndarray, radius: float, beide: bool = False):
    """Ein Bogenpfeil um die Achse `moment`, im Drehsinn der Rechte-Hand-Regel.

    Mit `beide` hat er auch am Anfang eine Spitze (Last in beide Richtungen).
    """
    import pyvista as pv

    e = np.asarray(moment, dtype=np.float64)
    e = e / float(np.linalg.norm(e))
    u = np.cross(e, np.eye(3)[int(np.argmin(np.abs(e)))])
    u /= float(np.linalg.norm(u))
    v = np.cross(e, u)
    w = np.radians(np.linspace(0.0, 270.0, 49))[:, None]
    bogen = mitte + radius * (np.cos(w) * u + np.sin(w) * v)
    rohr = pv.lines_from_points(bogen).tube(radius=0.06 * radius)
    # Am Ende (270 Grad) zeigt die Bewegung in Richtung +u.
    spitze = pv.Cone(
        center=bogen[-1] + 0.2 * radius * u,
        direction=u,
        height=0.5 * radius,
        radius=0.2 * radius,
        resolution=24,
    )
    netz = rohr.merge(spitze)
    if beide:  # am Anfang (0 Grad) zeigt die Bewegung in Richtung +v, die Umkehr also nach -v
        netz = netz.merge(
            pv.Cone(
                center=bogen[0] - 0.2 * radius * v,
                direction=-v,
                height=0.5 * radius,
                radius=0.2 * radius,
                resolution=24,
            )
        )
    return netz.extract_surface(algorithm="dataset_surface")


def drehpfeile(system, punkte, kraefte, toleranz: float) -> list[tuple[int, int, object]]:
    """Je Moment oder Torsion und je Stelle ein Bogenpfeil: (Nummer der Last, der Stelle, Netz).

    Er schwebt über der Mitte einer ebenen Fläche und liegt bei einer Bohrung um ihr Ende herum,
    sonst verschwände er darin.
    """
    from voxwerk.fem.lasten import wirkendes_moment
    from voxwerk.geometry_in.aufbau import _flaechenauswahl

    kante = float(np.max(punkte.max(axis=0) - punkte.min(axis=0)))
    pfeile = []
    for nummer, angabe in enumerate(kraefte):
        if not (np.any(angabe.moment_Nmm) or angabe.torsion_Nmm):
            continue
        beide = getattr(angabe, "gegenanteil", None) is not None
        for k, roh in enumerate(auswahlen_von(angabe)):
            auswahl = _flaechenauswahl(roh, angabe.name, system, "kraft")
            achse = getattr(auswahl, "achse", None)
            moment = wirkendes_moment(
                system.richtung_hin(angabe.moment_Nmm),
                angabe.torsion_Nmm if achse is not None else None,
                achse,
            )
            getroffen = punkte[auswahl.abstand(punkte) <= toleranz]
            betrag = float(np.linalg.norm(moment))
            if not getroffen.size or betrag < 1e-12:
                continue
            e = moment / betrag
            mitte = getroffen.mean(axis=0)
            weg = getroffen - mitte
            hoehe = weg @ e
            radius = 0.35 * PFEILANTEIL * kante
            if achse is not None:
                quer = np.linalg.norm(weg - hoehe[:, None] * e, axis=1)
                radius = max(radius, 1.3 * float(quer.max()))
            normale = getattr(auswahl, "normale", None)
            if normale is None:
                mitte = mitte + (float(hoehe.max()) + 0.1 * radius) * e
            else:
                # Vor der Fläche schweben, so weit der Bogen samt Spitze zu ihr hin reicht.
                n = np.asarray(normale, dtype=np.float64) / float(np.linalg.norm(normale))
                quer_zu_n = float(np.sqrt(max(0.0, 1.0 - float(e @ n) ** 2)))
                mitte = mitte + (0.25 + quer_zu_n) * radius * n
            pfeile.append((nummer, k, drehpfeil(mitte, e, radius, beide)))
    return pfeile


def flaechenmitten(
    system, punkte, dreiecke, auswahlen, name: str, toleranz: float, wissen
) -> list[tuple[np.ndarray, float]]:
    """Je Auswahl der Flächenschwerpunkt (Druckkoordinaten) und die Fläche; leere fehlen."""
    from voxwerk.geometry_in.aufbau import _flaechenauswahl

    teile = []
    for roh in auswahlen:
        auswahl = _flaechenauswahl(roh, name, system, "kraft")
        nah = _dreiecke_der_auswahl(punkte, dreiecke, auswahl, toleranz, wissen)
        ecken = punkte[dreiecke[nah]]
        kreuz = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
        flaeche = 0.5 * np.linalg.norm(kreuz, axis=1)
        if flaeche.sum() > 0.0:
            mitte = np.average(ecken.mean(axis=1), axis=0, weights=flaeche)
            teile.append((mitte, float(flaeche.sum())))
    return teile


def stelle_auf(
    system, punkte, dreiecke, angabe, toleranz: float, wissen
) -> tuple[np.ndarray, np.ndarray] | None:
    """Ein Punkt auf der Fläche einer Auswahl und die Normale dort (Druckkoordinaten).

    Das ersetzt den Klick ins Bild, wenn eine Definition aus der Liste geöffnet wird: die Mitte
    des größten Dreiecks, denn die liegt sicher auf dem Netz und nicht in der Bohrung. `None`, wenn
    die Auswahl kein Dreieck trifft oder sich nicht bauen lässt.
    """
    from voxwerk.geometry_in.aufbau import flaechenauswahl_fuer

    try:
        auswahl = flaechenauswahl_fuer(angabe, "?", system)
        nah = _dreiecke_der_auswahl(punkte, dreiecke, auswahl, toleranz, wissen)
    except (ValueError, OSError, KeyError):
        return None
    ecken = punkte[dreiecke[nah]]
    kreuz = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    laenge = np.linalg.norm(kreuz, axis=1)
    if not laenge.size or not laenge.max() > 0.0:
        return None
    k = int(np.argmax(laenge))
    return ecken[k].mean(axis=0), kreuz[k] / laenge[k]


def _entferne(ansicht, vorsatz: str) -> None:
    for alt in [n for n in list(ansicht.actors) if str(n).startswith(vorsatz)]:
        ansicht.remove_actor(alt, render=False)


def _zeichne_punktmassen(ansicht, system, punkte, dreiecke, konfiguration, toleranz, wissen) -> int:
    """Je Punktmasse eine Kugel am Schwerpunkt, mit Linien zu ihren Flächen."""
    import pyvista as pv

    _entferne(ansicht, "punktmasse_")
    massen = [k for k in konfiguration.kraefte if k.masse_g is not None]
    if not massen or not len(punkte):
        return 0
    kante = float(np.max(punkte.max(axis=0) - punkte.min(axis=0)))
    for nummer, k in enumerate(massen):
        ort = np.asarray(system.punkt_hin(np.asarray(k.angriffspunkt_mm, dtype=np.float64)))
        ansicht.add_mesh(
            pv.Sphere(radius=0.025 * kante, center=ort),
            color=FARBE_DREHPFEIL,
            smooth_shading=True,
            name=f"punktmasse_{nummer}",
            pickable=False,
        )
        mitten = flaechenmitten(
            system, punkte, dreiecke, auswahlen_von(k), k.name, toleranz, wissen
        )
        for i, (mitte, _flaeche) in enumerate(mitten):
            if np.linalg.norm(mitte - ort) > 1e-6 * kante:
                ansicht.add_mesh(
                    pv.Line(ort, mitte),
                    color=FARBE_DREHPFEIL,
                    line_width=3,
                    name=f"punktmasse_{nummer}_linie_{i}",
                    pickable=False,
                )
    return len(massen)


def _zeichne_beschleunigungen(ansicht, system, punkte, konfiguration) -> int:
    """Je Beschleunigung ein Pfeil vor dem Bauteil: wohin die Massen gedrückt werden."""
    _entferne(ansicht, "beschleunigung_")
    if not konfiguration.beschleunigungen or not len(punkte):
        return 0
    unten, oben = punkte.min(axis=0), punkte.max(axis=0)
    mitte, kante = 0.5 * (unten + oben), float(np.max(oben - unten))
    laenge = 2.0 * PFEILANTEIL * kante
    # Die Kugeln der Punktmassen gehören zur Hülle, sonst stieße der Pfeil an sie.
    massen = [
        np.asarray(system.punkt_hin(np.asarray(k.angriffspunkt_mm, dtype=np.float64)))
        for k in konfiguration.kraefte
        if k.masse_g is not None
    ]
    davor: list[np.ndarray] = []
    for nummer, b in enumerate(konfiguration.beschleunigungen):
        e = np.asarray(system.richtung_hin(b.richtung), dtype=np.float64)
        halb = max(
            0.5 * float((oben - unten) @ np.abs(e)), *(float((mitte - m) @ e) for m in massen), 0.0
        )
        # Pfeile gleicher Richtung stehen hintereinander.
        reihe = sum(1 for d in davor if d @ e > 0.99)
        davor.append(e)
        ansicht.add_mesh(
            lastpfeil(
                mitte - (halb + 0.08 * kante + 1.1 * reihe * laenge) * e,
                e,
                laenge,
                b.gegenanteil is not None,
            ),
            color=FARBE_BESCHLEUNIGUNG,
            name=f"beschleunigung_{nummer}",
            pickable=False,
        )
    return len(konfiguration.beschleunigungen)


def _zeichne_kraftpfeile(ansicht, system, punkte, konfiguration, toleranz: float) -> int:
    """Je Kraft oder Druck und **je markierter Stelle** ein Pfeil, je Moment ein Drehpfeil.

    Die Länge richtet sich nach dem Bauteil, nicht nach dem Betrag:
    100 N und 100.000 N sollen beide sichtbar sein, und worauf es
    ankommt, ist die Richtung. Greift eine Kraft an mehreren Stellen an, steht an
    jeder ein Pfeil, und die Pfeile sind kleiner (Nutzer, 21.11.2026).

    Der Pfeil endet **an** der Fläche und zeigt auf sie zu. An einer kleinen Bohrung steckt er
    dabei im Bauteil; deshalb stehen alle Pfeile vor dem Bauteil (Nutzer, 30.12.2026).
    """
    from voxwerk.ui.qt.drehgriff import ganz_nach_vorne

    # Eine gelöschte Kraft darf keinen Pfeil zurücklassen: erst alle alten wegnehmen.
    # Auch die aus `zeichne` (`kraft<Lastfall>_<Nummer>`), sonst stünden nach „Übernehmen“ zwei da.
    for alt in [n for n in list(ansicht.actors) if re.match(r"kraft(pfeil|\d+)_", str(n))]:
        ansicht.remove_actor(alt, render=False)
    if not konfiguration.kraefte or not len(punkte):
        return 0
    stellen, laenge = kraftpfeile(system, punkte, konfiguration.kraefte, toleranz)
    _zeichne_stellungen(ansicht, system, konfiguration.kraefte, punkte, toleranz, laenge)
    for nummer, k, mitte, einheit in stellen:
        akteur = ansicht.add_mesh(
            lastpfeil(
                mitte,
                einheit,
                laenge,
                getattr(konfiguration.kraefte[nummer], "gegenanteil", None) is not None,
            ),
            color=FARBE_KRAFT,
            name=f"kraftpfeil_{nummer}_{k}",
            pickable=False,
        )
        ganz_nach_vorne(akteur)
    bogen = drehpfeile(system, punkte, konfiguration.kraefte, toleranz)
    for nummer, k, netz in bogen:
        ganz_nach_vorne(
            ansicht.add_mesh(
                netz, color=FARBE_DREHPFEIL, name=f"kraftpfeil_{nummer}_{k}_dreh", pickable=False
            )
        )
    return len(stellen) + len(bogen)


FAECHER_GRAD = 3.0
"""Feinheit des Fächers, den eine verstellbare Kraft überstreicht."""


def faecher(mitte: np.ndarray, richtungen: np.ndarray, laenge: float):
    """Die Fläche, die der Schaft eines Pfeils mit der Spitze in `mitte` überstreicht."""
    import pyvista as pv

    n = len(richtungen)
    punkte = np.vstack([mitte, mitte - laenge * np.asarray(richtungen)])
    dreiecke = np.column_stack(
        [np.full(n - 1, 3), np.zeros(n - 1, dtype=np.int64), np.arange(1, n), np.arange(2, n + 1)]
    )
    return pv.PolyData(punkte, dreiecke.ravel())


def _zeichne_stellungen(ansicht, system, kraefte, punkte, toleranz: float, laenge: float) -> None:
    """Der Winkelbereich einer verstellbaren Kraft: ein Fächer und je gerechneter Stellung ein
    dünner Pfeil; der volle Pfeil zeigt ihre eingegebene Richtung, 0 Grad."""
    import pyvista as pv

    from voxwerk.ui.qt.drehgriff import ganz_nach_vorne

    for nummer, angabe in enumerate(kraefte):
        bereich = getattr(angabe, "drehbereich", None)
        if bereich is None:
            continue
        teile = max(2, int(np.ceil((bereich.bis_grad - bereich.von_grad) / FAECHER_GRAD)) + 1)
        fein = np.linspace(bereich.von_grad, bereich.bis_grad, teile)

        def richtungen(winkel, angabe=angabe) -> np.ndarray:
            kraft = np.array(
                [system.richtung_hin(gedrehte_last(angabe, float(g))["kraft_N"]) for g in winkel]
            )
            return kraft / np.linalg.norm(kraft, axis=1)[:, None]

        try:
            rand, stellungen = richtungen(fein), richtungen(bereich.stellungen())
        except ValueError:
            continue  # Die Achse fehlt noch; das meldet die Eingabe.
        for _n, k, mitte, _e in kraftpfeile(system, punkte, [angabe], toleranz)[0]:
            name = f"kraftpfeil_{nummer}_{k}"
            flaeche = faecher(mitte, rand, laenge)
            akteure = [
                ansicht.add_mesh(
                    flaeche,
                    color=FARBE_KRAFT,
                    opacity=0.25,
                    lighting=False,
                    name=f"{name}_faecher",
                    pickable=False,
                ),
                ansicht.add_mesh(
                    pv.lines_from_points(flaeche.points[1:]),
                    color=FARBE_KRAFT,
                    line_width=3,
                    name=f"{name}_bogen",
                    pickable=False,
                ),
            ]
            for i, e in enumerate(stellungen):
                akteure.append(
                    ansicht.add_mesh(
                        pv.Arrow(
                            start=mitte - e * laenge,
                            direction=e,
                            scale=laenge,
                            tip_radius=0.06,
                            shaft_radius=0.02,
                        ),
                        color=FARBE_STELLUNG,
                        name=f"{name}_stellung{i}",
                        pickable=False,
                    )
                )
            for akteur in akteure:
                ganz_nach_vorne(akteur)


BESCHRIFTUNG = "beschriftung"
"""Name der Beschriftung im Bild. pyvista legt die Namen unter `<name>-labels` ab."""


def entferne_beschriftung(ansicht) -> None:
    """Nimmt die Beschriftung aus dem Bild, falls sie da ist."""
    for name in (f"{BESCHRIFTUNG}-labels", BESCHRIFTUNG):
        ansicht.remove_actor(name, reset_camera=False, render=False)


def zeichne_beschriftung(ansicht, system, konfiguration, punkte, toleranz: float) -> int:
    """Die Namen der Lager, Kräfte, Federn, Symmetrieebenen und geschützten Bereiche am Körper.

    Lager und Kräfte tragen ihren Namen am Schwerpunkt der getroffenen Knoten, geschützte
    Bereiche an ihrer Mitte. Eine Stelle, die sich nicht bauen lässt, bleibt ohne Namen
    (Nutzer, 21.11.2026: Beschriftung am Körper, Roadmap Abschnitt 7 Punkt 5).

    Returns:
        Wie viele Namen gezeichnet wurden.
    """
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, _volumenauswahl

    entferne_beschriftung(ansicht)
    orte: list[np.ndarray] = []
    namen: list[str] = []
    # Federn sind Lager mit Steifigkeit und tragen ihren Namen genauso (Audit B34, 05.12.2026).
    for art, angaben in (
        ("lager", konfiguration.lager),
        ("kraft", konfiguration.kraefte),
        ("feder", getattr(konfiguration, "federn", ())),
    ):
        for angabe in angaben:
            for roh in auswahlen_von(angabe):
                try:
                    auswahl = _flaechenauswahl(roh, angabe.name, system, art)
                except ValueError:
                    continue
                getroffen = punkte[auswahl.abstand(punkte) <= toleranz]
                if getroffen.size:
                    orte.append(getroffen.mean(axis=0))
                    namen.append(angabe.name)
    for angabe in konfiguration.geschuetzt:
        try:
            auswahl = _volumenauswahl(angabe.auswahl, angabe.name, system)
        except ValueError:
            continue
        mitte = getattr(auswahl, "mittelpunkt_mm", None)
        if mitte is None:
            continue
        mitte = np.asarray(mitte, dtype=np.float64)
        # Liegt schon ein Name an dieser Stelle (der Bereich schützt ein Lager oder eine Kraft),
        # bliebe der zweite unlesbar darunter: weglassen.
        if orte and float(np.min(np.linalg.norm(np.asarray(orte) - mitte, axis=1))) < 6 * toleranz:
            continue
        orte.append(mitte)
        namen.append(angabe.name)
    # Eine Symmetrieebene trägt ihren Namen dort, wo ihre Scheibe sitzt: am Fußpunkt der
    # Bauteilmitte auf der Ebene (wie `_zeichne_symmetrie`).
    if len(punkte):
        bauteilmitte = 0.5 * (punkte.min(axis=0) + punkte.max(axis=0))
        for ebene in getattr(konfiguration, "symmetrie", ()):
            ort = np.asarray(system.punkt_hin(np.asarray(ebene.punkt_mm, dtype=float)))
            richtung = np.asarray(system.richtung_hin(np.asarray(ebene.normale, dtype=float)))
            orte.append(bauteilmitte + ((ort - bauteilmitte) @ richtung) * richtung)
            namen.append(ebene.name)
    if not orte:
        return 0
    ansicht.add_point_labels(
        np.asarray(orte),
        namen,
        name=BESCHRIFTUNG,
        font_size=13,
        text_color="#ffffff",
        shape_color="#23262b",
        shape_opacity=0.75,
        show_points=False,
        always_visible=True,
        pickable=False,
        reset_camera=False,
    )
    return len(orte)


def zeichne_vorschau(ansicht, vorschau, darstellung: Darstellung | None = None) -> dict[str, int]:
    """Nur das Bauteil -- fuer einen Entwurf ohne Lager und Kraefte.

    **Der Anlass.** Ein frisch geladenes STEP blieb unsichtbar: Die
    Ansicht haengt an `baue_aufgabe`, und das scheitert ohne Lager. Nur
    werden Lager im Fenster **angeklickt** -- dafuer muss das Teil erst
    zu sehen sein. Gemeldet vom Nutzer am 24.10.2026.
    """
    _leere(ansicht)
    # **Massiv**: In einem frischen Entwurf liegt nichts im Bauteil, und
    # die Durchsicht zeigt dann nur die Kanten der Rueckseite.
    return {
        "bauteil": _zeichne_bauteil(
            ansicht,
            vorschau.system,
            vorschau.geometrie,
            durchsichtig=False,
            darstellung=darstellung,
        )
    }


def zeichne(
    ansicht,
    aufbau: Aufbau,
    umrisse=None,
    bettflaechen=(),
    gewaehlt: str | None = None,
    zonenfarben: list[str] | None = None,
    darstellung: Darstellung | None = None,
) -> dict[str, int]:
    """Baut die Szene neu auf und sagt, was sie zeigt.

    Args:
        ansicht: Der pyvista-Plotter (`QtInteractor`).
        aufbau: Das Ergebnis von `baue_aufgabe`.
        umrisse: ``{'zonen': [...], 'lager': [...], 'kraefte': [...]}`` mit den Auswahlen
            im Druckkoordinatensystem. Sind alle einer Art als Umriss zeichenbar (Kreise
            und Längslinien), erscheinen sie als Linien, sonst als Voxel beziehungsweise
            Knotenpunkte.
        bettflaechen: Die Bauteillagen (CAD-System), jede als gerasterte Fläche in ihrer Farbe.
        gewaehlt: Der Name der gewählten Lage; sie ist deckender gezeichnet.
        zonenfarben: Je Zone in `umrisse["zonen"]` eine Farbe (`zonenfarbe`); fehlt sie, Grün.
        darstellung: Deckkraft des Bauteils und Art der verdeckten Kanten (`ui/darstellung.py`).

    Returns:
        Je Art die Zahl der gezeigten Dinge -- fuer die Statuszeile und
        damit ein Test nachsehen kann, ob ueberhaupt etwas gezeichnet wurde.
    """
    import pyvista as pv

    _leere(ansicht)
    gezeigt: dict[str, int] = {}

    gezeigt["bauteil"] = _zeichne_bauteil(
        ansicht, aufbau.system, aufbau.geometrie, darstellung=darstellung
    )

    aufgabe = aufbau.aufgabe
    gitter = aufgabe.gitter

    fest = np.flatnonzero(aufgabe.zonen.fest)
    umrisse = umrisse or {}
    zonenlinien = _zeichne_umrisse(
        ansicht, umrisse.get("zonen"), zonenfarben or FARBE_GESCHUETZT, "zone"
    )
    if not zonenlinien and fest.size:
        mitten = gitter.elementmittelpunkte()[fest]
        wuerfel = pv.PolyData(mitten).glyph(
            geom=pv.Cube(x_length=gitter.h_mm, y_length=gitter.h_mm, z_length=gitter.h_mm),
            scale=False,
            orient=False,
        )
        ansicht.add_mesh(wuerfel, color=FARBE_GESCHUETZT, name="geschuetzt")
    gezeigt["geschuetzt"] = int(fest.size)

    knoten = gitter.knotenkoordinaten()
    gelagert = _gelagerte_knoten(aufgabe)
    lagerlinien = _zeichne_umrisse(ansicht, umrisse.get("lager"), FARBE_LAGER, "lagerumriss")
    if gelagert.size and not lagerlinien:
        ansicht.add_mesh(
            pv.PolyData(knoten[gelagert]),
            color=FARBE_LAGER,
            point_size=9,
            render_points_as_spheres=True,
            name="lager",
        )
    gezeigt["lager"] = int(gelagert.size)
    gefedert = np.unique(np.asarray(aufgabe.feder_dofs, dtype=np.int64) // 3)
    if gefedert.size:
        ansicht.add_mesh(
            pv.PolyData(knoten[gefedert]),
            color=FARBE_FEDER,
            point_size=9,
            render_points_as_spheres=True,
            name="federn",
        )
        gezeigt["federn"] = int(gefedert.size)

    kraftlinien = _zeichne_umrisse(ansicht, umrisse.get("kraefte"), FARBE_KRAFT, "kraftumriss")
    _zeichne_kraefte(ansicht, aufgabe, knoten, mit_punkten=not kraftlinien)
    gezeigt["lastfaelle"] = anzahl_lastfaelle(aufgabe)

    gedreht = aufbau.system.netz_hin(aufbau.geometrie.netz)
    gezeigt["bettflaechen"] = zeichne_bettflaechen(
        ansicht, aufbau.system, np.asarray(gedreht.vertices), bettflaechen, gewaehlt
    )

    ansicht.add_axes(color=FARBE_ACHSEN)
    ansicht.view_isometric()
    ansicht.reset_camera()
    return gezeigt


def zeichne_ergebnis(ansicht, aufbau: Aufbau, netzdatei, umrisse=None) -> dict[str, int]:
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

    netz = trimesh.load(str(netzdatei), force="mesh")  # mehrere Körper: ein Netz (Audit B36)
    _leere(ansicht)
    umrisse = umrisse or {}
    koerper = pv.PolyData(np.asarray(netz.vertices), _flaechen(netz.faces))
    # Die eingefügten Zonenkörper dunkelgrau, der Rest orange: das Netz trägt keine Kennzeichnung,
    # sie folgt aus der Lage der Dreiecke (`dreiecke_in_zonen`).
    in_zone = dreiecke_in_zonen(
        np.asarray(netz.vertices), np.asarray(netz.faces), umrisse.get("zonen") or []
    )
    farben = np.tile(_rgb(FARBE_ERGEBNIS), (koerper.n_cells, 1)).astype(np.uint8)
    farben[in_zone] = _rgb(FARBE_ZONENKOERPER)
    koerper.cell_data[FARBFELD] = farben
    ergebnis = ansicht.add_mesh(
        _koerper_schattiert(koerper),
        scalars=FARBFELD,
        rgb=True,
        name="ergebnis",
        **SCHATTIERUNG,
    )
    _flaechen_hinter_kanten(ergebnis)
    _zeichne_boden(ansicht, np.asarray(netz.vertices))
    # Keine Tiefenschattierung mehr (`_tiefe`): Auf dem hellen Hintergrund machte sie das Gold
    # schmutzig braun; die Lichter (`LICHTER`) geben die Tiefe (Nutzer, 02.12.2026).

    aufgabe = aufbau.aufgabe
    knoten = aufgabe.gitter.knotenkoordinaten()
    gelagert = _gelagerte_knoten(aufgabe)
    # Im Ergebnis keine Knotenpunkte: Sie liegen am Voxelgitter, nicht an der Oberfläche des
    # geglätteten Bauteils, und die Pfeile sähen dort am Netz statt am Körper zu hängen
    # (Nutzer, 09.11.2026). Gezeigt werden nur die Umrisse der Auswahlen und die Pfeile.
    umrisse = umrisse or {}
    _zeichne_umrisse(ansicht, umrisse.get("lager"), FARBE_LAGER, "lagerumriss")
    _zeichne_umrisse(ansicht, umrisse.get("kraefte"), FARBE_KRAFT, "kraftumriss")
    _zeichne_kraefte(ansicht, aufgabe, knoten, mit_punkten=False)

    ansicht.add_axes(color=FARBE_ACHSEN)
    ansicht.view_isometric()
    ansicht.reset_camera()
    return {
        "dreiecke": int(len(netz.faces)),
        "geschuetzt": int(np.count_nonzero(aufgabe.zonen.fest)),
        "lager": int(gelagert.size),
        "lastfaelle": anzahl_lastfaelle(aufgabe),
    }


def anzahl_lastfaelle(aufgabe) -> int:
    """Die Lastfälle, wie der Nutzer sie nummeriert: ohne Gegenrichtung und Stellungen als eigene
    Fälle."""
    return len({f.stellung_zu or f.nummer for f in aufgabe.lastfaelle if f.gegen_zu is None})


def _gelagerte_knoten(aufgabe) -> np.ndarray:
    """Die Knoten aller Lager; Bolzenlager zählen als Lager (gleiche Farbe)."""
    return np.union1d(
        np.asarray(aufgabe.gesperrte_dofs, dtype=np.int64) // 3,
        np.asarray(getattr(aufgabe, "schraeg_knoten", ()), dtype=np.int64),
    )


def _gruppen(orte: np.ndarray, abstand: float) -> list[np.ndarray]:
    """Teilt Punkte in Gruppen, deren Glieder über Abstände unter `abstand` zusammenhängen.

    Returns:
        Je Gruppe die Indizes in `orte`, nach dem ersten Punkt geordnet.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    if len(orte) == 1:
        return [np.zeros(1, dtype=np.int64)]
    paare = cKDTree(orte).query_pairs(abstand, output_type="ndarray")
    n = len(orte)
    verbindung = coo_matrix(
        (np.ones(len(paare)), (paare[:, 0], paare[:, 1])) if len(paare) else ([], ([], [])),
        shape=(n, n),
    )
    _anzahl, etikett = connected_components(verbindung, directed=False)
    return [np.flatnonzero(etikett == e) for e in np.unique(etikett)]


def _zeichne_kraefte(ansicht, aufgabe, knoten: np.ndarray, mit_punkten: bool = True) -> int:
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
    abstand_gruppe = GRUPPENABSTAND * float(aufgabe.gitter.h_mm)

    # Zuerst alle Stellen sammeln: Die Pfeilgröße hängt davon ab, wie viele es sind.
    pfeile: list[tuple[int, int, np.ndarray, np.ndarray, bool]] = []
    gegen = {f.gegen_zu: f for f in aufgabe.lastfaelle if f.gegen_zu is not None}
    for lastfall in aufgabe.lastfaelle:
        if lastfall.gegen_zu is not None:
            continue  # steht als zweite Spitze am Pfeil seines Lastfalls
        kraft = np.asarray(lastfall.kraft_N, dtype=np.float64).reshape(-1, 3)
        zurueck = (
            np.asarray(gegen[lastfall.nummer].kraft_N, dtype=np.float64).reshape(-1, 3)
            if lastfall.nummer in gegen
            else None
        )
        betrag = np.linalg.norm(kraft, axis=1)
        traeger = np.flatnonzero(betrag > 0.0)
        if traeger.size == 0:
            continue
        alle_angriffe.append(knoten[traeger])
        # **Eine Stelle, ein Pfeil.** Lastknoten, die dicht beieinander liegen, bilden eine
        # Stelle (eine Fläche, eine Bohrung); weiter entfernte Gruppen sind eigene Stellen.
        for nummer, gruppe in enumerate(_gruppen(knoten[traeger], abstand_gruppe)):
            knoten_gruppe = traeger[gruppe]
            gesamt = kraft[knoten_gruppe].sum(axis=0)
            laenge = float(np.linalg.norm(gesamt))
            if laenge <= 1e-9 * float(betrag[knoten_gruppe].sum()):
                # Kraefte, die sich aufheben -- ein Moment ohne Resultierende. Der Rest aus der
                # Rundung ist nie genau null und ergab sonst einen Pfeil in zufaelliger Richtung.
                orte = knoten[knoten_gruppe]
                mitte = orte.mean(axis=0)
                moment = np.cross(orte - mitte, kraft[knoten_gruppe]).sum(axis=0)
                beide = zurueck is not None and bool(
                    np.cross(orte - mitte, zurueck[knoten_gruppe]).sum(axis=0) @ moment < 0.0
                )
                if np.linalg.norm(moment) > 0.0:
                    e = moment / np.linalg.norm(moment)
                    hoehe = (orte - mitte) @ e
                    quer = np.linalg.norm(orte - mitte - hoehe[:, None] * e, axis=1).max()
                    radius = max(
                        0.35 * PFEILANTEIL * kante, min(1.3 * float(quer), PFEILANTEIL * kante)
                    )
                    ansicht.add_mesh(
                        drehpfeil(mitte + (hoehe.max() + 0.1 * radius) * e, e, radius, beide),
                        color=FARBE_KRAFT,
                        name=f"kraft{lastfall.nummer}_{nummer}",
                    )
                    gezeigt += 1
                continue
            beide = zurueck is not None and bool(zurueck[knoten_gruppe].sum(axis=0) @ gesamt < 0.0)
            pfeile.append((lastfall.nummer, nummer, knoten[knoten_gruppe], gesamt / laenge, beide))

    anteil = PFEILANTEIL if len(pfeile) <= 1 else PFEILANTEIL_MEHRERE
    for lastnummer, nummer, orte, richtung, beide in pfeile:
        # **Richtung, nicht Betrag.** Eine Laenge nach Kraftbetrag macht
        # kleine Lasten unsichtbar und grosse unuebersichtlich; die Betraege
        # stehen im Dialog und im Bericht.
        mitte = orte.mean(axis=0)
        # **Die Spitze sitzt an der Wand, an der die Last angreift** (Nutzer, 09.11.2026:
        # die Kräfte sollen an der Oberfläche des Bauteils hängen, nicht im Leeren davor).
        # Gemessen wird die Ausdehnung der Lastknoten **in Kraftrichtung** (bei einer
        # Bohrung der Radius), nicht ihr größter Abstand von der Mitte -- der enthält die
        # Bohrungslänge und ließ die Spitze weit vor dem Loch stehen.
        abstand = float(np.abs((orte - mitte) @ richtung).max())
        spitze = mitte + richtung * abstand
        # Eine Bohrung ist länglich (Länge größer als Durchmesser): Der Pfeil liegt am Rand der
        # Bohrung, auf der oberen Stirnseite, damit er nicht im Bohrungsinneren verschwindet.
        spitze = spitze + _stirnseitenversatz(orte, mitte)
        pfeil = lastpfeil(spitze, richtung, anteil * kante, beide)
        ansicht.add_mesh(pfeil, color=FARBE_KRAFT, name=f"kraft{lastnummer}_{nummer}")
        gezeigt += 1

    if alle_angriffe and mit_punkten:
        orte = np.vstack(alle_angriffe)
        ansicht.add_mesh(
            pv.PolyData(orte),
            color=FARBE_KRAFT,
            point_size=6,
            render_points_as_spheres=True,
            name="lastknoten",
        )
    return gezeigt


def _zeichne_umrisse(ansicht, auswahlen, farbe: str | list[str], name: str) -> bool:
    """Zeichnet die Umrisse der Auswahlen als Linien; ``False``, wenn nichts gezeichnet wurde.

    Es wird nur gezeichnet, wenn **alle** Auswahlen als Umriss zeichenbar sind
    (`zonen_als_umriss`); sonst bleibt der Aufrufer bei Voxeln oder Knotenpunkten. `farbe` ist
    eine für alle oder eine Liste, je Auswahl eine.
    """
    import pyvista as pv

    umrisse = zonen_als_umriss(auswahlen or [])
    if umrisse is None:
        return False
    for i, (punkte, linien) in enumerate(umrisse):
        zellen = np.hstack([np.full((len(linien), 1), 2, dtype=np.int64), linien]).ravel()
        ansicht.add_mesh(
            pv.PolyData(punkte, lines=zellen),
            color=farbe if isinstance(farbe, str) else farbe[i],
            line_width=2,
            name=f"{name}_{i}",
        )
    return True


def _stirnseitenversatz(punkte: np.ndarray, mitte: np.ndarray) -> np.ndarray:
    """Verschiebung zur oberen Stirnseite, wenn die Lastknoten eine längliche Bohrung bilden.

    Die Hauptachse der Knotenwolke gilt als Bohrungsachse, sobald die Wolke in ihrer Richtung
    mindestens 1,2-mal so ausgedehnt ist wie quer dazu. Verschoben wird auf die Stirnseite, die
    nach oben (+z) zeigt, bei waagerechter Achse auf die mit der größeren z-Komponente. Sonst
    (flache Lastfläche) null.
    """
    rel = np.asarray(punkte, dtype=np.float64) - mitte
    if len(rel) < 3:
        return np.zeros(3)
    _, werte, vt = np.linalg.svd(rel, full_matrices=False)
    if werte[1] <= 0.0 or werte[0] < 1.2 * werte[1]:
        return np.zeros(3)
    achse = vt[0] if vt[0][2] >= 0.0 else -vt[0]
    return achse * float((rel @ achse).max())


KNICKWINKEL_SCHATTIERUNG_GRAD = 40.0
"""Ab diesem Winkel zwischen Nachbardreiecken gilt eine Kante als Knick (hart schattiert),
darunter wird weich verlaufen. [A] -- gewählt, nicht gemessen."""


def _koerper_schattiert(poly):
    """Das Netz mit weichen Normalen: sonst wirkt ein Körper wie eine flache Wolke.

    Nutzer (09.11.2026): "der optimierte Körper ist in dieser Form eher schlecht sichtbar. Es sieht
    aus wie eine Wolke ohne 3D-View." Eine einzige Farbe mit je Dreieck einer Normalen zeigt
    keine Rundung; Punktnormalen mit Knickwinkel und etwas Glanz tun es.

    **Nach Dreiecksfläche gewichtet** (Nutzer, 02.12.2026, Halter1: strahlenförmige Streifen auf
    ebenen Flächen). Dort sind die Flächen aus langen, spitzen Dreiecken aufgebaut, die von einem
    Punkt ausgehen; VTK mittelt je Ecke alle Nachbardreiecke gleich, die schmalen zählen so viel wie
    die großen, und die Helligkeit verläuft entlang der Dreiecke. Gewichtet nach Fläche zählen sie
    kaum (am Halter1 verglichen: ungewichtet Streifen, winkelgewichtet schwächer, flächengewichtet
    keine). Die Ecken trennt weiter VTK am Knickwinkel; die Reihenfolge der Dreiecke bleibt (die
    Farben je Dreieck hängen daran).
    """
    try:
        geteilt = poly.compute_normals(
            cell_normals=True,
            point_normals=True,
            split_vertices=True,
            feature_angle=KNICKWINKEL_SCHATTIERUNG_GRAD,
            auto_orient_normals=False,
            inplace=False,
        )
        dreiecke = np.asarray(geteilt.faces).reshape(-1, 4)[:, 1:]
        punkte = np.asarray(geteilt.points)
        a, b, c = punkte[dreiecke[:, 0]], punkte[dreiecke[:, 1]], punkte[dreiecke[:, 2]]
        gewichtet = 0.5 * np.cross(b - a, c - a)  # Normale mal Fläche
        normalen = np.zeros_like(punkte)
        for spalte in range(3):
            np.add.at(normalen, dreiecke[:, spalte], gewichtet)
        laenge = np.linalg.norm(normalen, axis=1, keepdims=True)
        normalen = np.divide(normalen, laenge, out=np.zeros_like(normalen), where=laenge > 0)
        geteilt.point_data["Normals"] = normalen
        geteilt.point_data.active_normals_name = "Normals"
        return geteilt
    except (RuntimeError, ValueError, TypeError, AttributeError):
        return poly


def glaette_linien(ansicht) -> None:
    """Schaltet die Kantenglättung (FXAA) ein.

    Ohne sie waren die Linien treppig (Nutzer, 24.11.2026: "sieht alles sehr pixelig aus, in
    CAD-Programmen viel sauberer"). Gemessen im Vergleich am selben Bild: FXAA glättet ohne
    Farbänderung; SSAA verfärbte das Bild, MSAA wirkte nach dem Start nicht. Eine Lesehilfe:
    Scheitert es an der Grafikkarte, bleibt die Ansicht ungeglättet, aber benutzbar.
    """
    try:
        ansicht.enable_anti_aliasing("fxaa")
    except (RuntimeError, AttributeError, ValueError):
        pass


SCHATTIERUNG_BAUTEIL = {
    "smooth_shading": True,
    "split_sharp_edges": True,
    "specular": 0.25,
    "specular_power": 18,
    "ambient": 0.25,
    "diffuse": 0.75,
}
"""Das Bauteil wie in einem CAD-Programm (Nutzer, 02.12.2026): weich schattiert, Knicke bleiben
scharf, leichter Glanz, genug Grundlicht, damit keine Fläche fast schwarz wird."""

LICHTER = (
    ("scene light", (-0.5, -0.8, 2.0), 0.7),
    ("headlight", None, 0.3),
    ("camera light", (-1.5, -0.5, 0.6), 0.2),
    ("camera light", (0.3, 1.0, -0.4), 0.15),
)
"""Hauptlicht fest von oben (Szenenlicht, Richtung zum Ursprung; dreht nicht mit), wie in
CAD-Programmen: Deckflächen hell, Seitenwände dunkler, die Flächen heben sich voneinander ab
(Nutzer, 02.12.2026, nach SolidCraft). Dazu schwächeres Licht aus Blickrichtung und zwei
Aufheller mit der Kamera, damit keine Seite schwarz wird; die Kanten bleiben ohnehin sichtbar
(Flächenversatz). [A]"""

BODEN_FARBE = "#dfe4ea"
BODEN_LINIE = "#bcc4cd"
BODEN_ANTEIL = 1.5
"""Das Raster unter dem Ergebnis: so viel mal die größte Bauteilkante, 15 Felder je Seite. Nur in
der Ergebnisansicht; beim Originalteil zeigt die Bauteillage die Bettebene (Nutzer, 02.12.2026)."""

BODEN_ABSTAND = 0.004
"""So weit (Anteil der größten Bauteilkante) liegt das Raster unter der Unterseite. In derselben
Ebene flimmerte die Unterseite des Ergebnisses beim Drehen (Nutzer, 02.12.2026). [A]"""

FLAECHENVERSATZ = 1.0
"""Um so viel schiebt die Grafikkarte die Flächen beim Zeichnen nach hinten (Einheiten von
`SetRelativeCoincidentTopologyPolygonOffsetParameters`), damit Kanten und Umrisse, die genau auf
der Fläche liegen, nicht stückweise in ihr verschwinden (Nutzer, 02.12.2026). [A]"""


def _licht(ansicht) -> None:
    """Die Lichter der Ansicht (`LICHTER`); ersetzt das voreingestellte Licht."""
    import pyvista as pv

    try:
        ansicht.remove_all_lights()
        for art, ort, staerke in LICHTER:
            if ort is None:
                ansicht.add_light(pv.Light(light_type=art, intensity=staerke))
            else:
                ansicht.add_light(
                    pv.Light(
                        position=ort, focal_point=(0.0, 0.0, 0.0), light_type=art, intensity=staerke
                    )
                )
    except (RuntimeError, AttributeError, ValueError):
        # Eine Lesehilfe: Ohne eigene Lichter bleibt das voreingestellte.
        pass


def _flaechen_hinter_kanten(akteur) -> None:
    """Flächen beim Zeichnen etwas nach hinten, damit Linien auf ihnen ganz sichtbar bleiben."""
    try:
        akteur.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        akteur.mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(
            FLAECHENVERSATZ, FLAECHENVERSATZ
        )
    except AttributeError:
        pass


def _zeichne_boden(ansicht, punkte: np.ndarray) -> None:
    """Ein dezentes Raster in der Bettebene unter dem Bauteil (wie in CAD-Programmen)."""
    import pyvista as pv

    if not len(punkte):
        return
    lo, hi = punkte.min(axis=0), punkte.max(axis=0)
    mitte = 0.5 * (lo + hi)
    groesse = float(max(hi - lo)) * BODEN_ANTEIL
    unten = float(lo[2]) - BODEN_ABSTAND * float(max(hi - lo))
    ebene = pv.Plane(
        center=(float(mitte[0]), float(mitte[1]), unten),
        direction=(0.0, 0.0, 1.0),
        i_size=groesse,
        j_size=groesse,
        i_resolution=15,
        j_resolution=15,
    )
    akteur = ansicht.add_mesh(
        ebene,
        color=BODEN_FARBE,
        show_edges=True,
        edge_color=BODEN_LINIE,
        lighting=False,
        opacity=0.85,
        name="boden",
        pickable=False,
    )
    _flaechen_hinter_kanten(akteur)


def _leere(ansicht) -> None:
    """Die Szene leeren **und** die Tiefenschattierung ausschalten.

    `clear()` lässt das Eye-Dome-Lighting stehen (gemessen 09.11.2026). Wer erst „Ergebnis" und
    dann „Spannung" wählte, bekam die Skala verschmiert. Nur die Ansicht „Ergebnis" schaltet es
    wieder ein (`_tiefe`).
    """
    ansicht.clear()
    _kantenregister(ansicht).clear()
    _leere_ueberlagerung(ansicht)
    glaette_linien(ansicht)
    _licht(ansicht)
    try:
        ansicht.disable_eye_dome_lighting()
    except (RuntimeError, AttributeError, ValueError):
        pass


def _tiefe(ansicht) -> None:
    """Tiefenschattierung (Eye-Dome-Lighting), damit ein Körper nicht wie eine Wolke wirkt.

    Eine glatte Fläche in einer Farbe hat unter einfachem Licht keinen Tiefenhinweis; das
    Eye-Dome-Lighting dunkelt Tiefenunterschiede aus. **Keine Kantenlinien** am geglätteten Netz:
    Sie zeichneten dort die Dreiecke nach, und die Dreiecke traten stark hervor (Nutzer,
    09.11.2026). Eine Lesehilfe: Scheitert es an der Grafikkarte, bleibt der Körper sichtbar.
    """
    try:
        ansicht.enable_eye_dome_lighting()
    except (RuntimeError, AttributeError, ValueError):
        pass


SCHATTIERUNG = {
    "smooth_shading": True,
    "specular": 0.3,
    "specular_power": 18,
    "diffuse": 0.75,
    "ambient": 0.18,
}
"""Darstellung eines Körpers aus dem Netz: weich schattiert, mit etwas Glanz."""


def _flaechen(dreiecke) -> np.ndarray:
    """trimesh-Dreiecke in die Form, die pyvista erwartet."""
    f = np.asarray(dreiecke, dtype=np.int64)
    return np.hstack([np.full((len(f), 1), 3, dtype=np.int64), f]).ravel()


SPANNUNG_KANTE_VOXEL = 2.5
"""Größte Dreieckskante der Spannungsansicht in Voxelkanten. [A] -- gewählt, nicht gemessen."""

VERFORMUNG_TEILUNG = 80.0
"""Größte Dreieckskante der Verformungsansicht: Diagonale durch diesen Wert, damit sich ebene
CAD-Flächen sichtbar biegen. [A] gewählt."""

FARBE_UNVERFORMT = "#9aa3ad"

MAX_DREIECKE_SPANNUNG = 600_000
"""Obergrenze, damit die Unterteilung bei feinem Gitter und großem Bauteil nicht ausufert."""


def zeichne_spannung(
    ansicht, aufbau: Aufbau, datei, welche: str, netz=None, netzdatei=None, ergaenzung=None
) -> dict[str, float]:
    """Das Bauteil, gefärbt nach der Vergleichsspannung von Mises in MPa (ohne Verformung).

    Args:
        ansicht: Der pyvista-Plotter.
        aufbau: Für das Original (Bauteil im Druckkoordinatensystem).
        datei: Die Datei `spannungsbild.npz` des Laufs.
        welche: ``"original"`` oder ``"optimiert"``.
        netz: Pfad des optimierten Netzes (nur für ``"optimiert"``).
        netzdatei: Optional die Datei `spannung_netz.npz`. Hat sie die gewünschte Seite, zeigt die
            Ansicht die Werte des Nachweises am Tetraedernetz (genauer, siehe
            `strength/netzspannung.py`); sonst die Voxelwerte aus `datei`.
        ergaenzung: Optional Netzfelder je Seite (``{"original": feld}``), die in der Netzdatei
            fehlen, aber eigens gerechnet sind (Knopf „Original“, Zwischenspeicher). Sie gehen
            nur in die gemeinsame Skala ein, wie in `zeichne_original_netz` (Audit B16).

    **Eine Farbskala für beide**: von null bis zum größeren der beiden Höchstwerte, damit die
    Bilder vergleichbar sind. Die Werte sind Elementwerte aus dem Voxelmodell, auf die Knoten
    des Netzes übertragen (`werte_am_netz`) -- ein Bild zum Ansehen, kein Festigkeitsurteil.

    Raises:
        ValueError: bei unbekannter Seite, fehlender Datei oder fehlendem Netz.
    """
    import pyvista as pv
    import trimesh

    from voxwerk.strength.netzspannung import (
        SEITEN,
        Netzspannung,
        lies_netzspannung,
        werte_auf_punkte,
    )
    from voxwerk.strength.spannungsbild import lies_spannungsbild, werte_am_netz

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
        geladen = trimesh.load(str(netz), force="mesh")
        knoten, flaechen = np.asarray(geladen.vertices), np.asarray(geladen.faces)
        werte = bild.optimiert
    # Große ebene Dreiecke (CAD-Flächen, Original) würden die Farbe in Streifen und Keilen
    # über die Fläche ziehen; deshalb auf etwa eine Voxelkante unterteilen (geschlossen, siehe
    # `ui/netzverfeinern.py`).
    knoten, flaechen = verfeinere(
        knoten, flaechen, SPANNUNG_KANTE_VOXEL * gitter.h_mm, MAX_DREIECKE_SPANNUNG
    )
    poly = pv.PolyData(knoten, _flaechen(flaechen))
    skala = spitze = bild.skala_max
    aus_netz = None
    if netzdatei is not None:
        try:
            geladen_netz = lies_netzspannung(netzdatei)
        except ValueError:
            geladen_netz = None  # kaputt oder fehlt: dann die Voxelwerte
        if geladen_netz is not None and geladen_netz.hat(welche):
            aus_netz = geladen_netz.feld(welche)
            # gemeinsame Skala: das Quantil der Netzwerte (Spitzen sättigen); eine Seite, die
            # nicht am Netz gerechnet ist, geht mit ihrem Voxelhöchstwert ein
            felder = {s: geladen_netz.feld(s) for s in SEITEN if geladen_netz.hat(s)}
            for s, feld in (ergaenzung or {}).items():
                felder.setdefault(s, _netzfeld_tripel(feld))
            gemeinsam = Netzspannung(felder)
            skala = gemeinsam.skala
            spitze = gemeinsam.spitze
            for s in SEITEN:
                if s not in felder:
                    skala = max(skala, float(getattr(bild, s).max()))
                    spitze = max(spitze, float(getattr(bild, s).max()))
    if aus_netz is not None:
        poly.point_data["spannung"] = werte_auf_punkte(knoten, *aus_netz)
    else:
        poly.point_data["spannung"] = werte_am_netz(knoten, werte, gitter)
    _zeige_spannungsnetz(ansicht, poly, skala)
    return {
        "dreiecke": int(len(flaechen)),
        "skala_max_mpa": int(round(skala)),
        "skala_max": float(skala),
        "netz": 1.0 if aus_netz is not None else 0.0,
        "spitze": float(spitze),
    }


def _zeige_spannungsnetz(ansicht, poly, skala: float) -> None:
    """Zeichnet das gefärbte Netz (Punktwerte `spannung`) und stellt die Kamera ein."""
    _leere(ansicht)
    ansicht.add_mesh(
        poly,
        scalars="spannung",
        cmap="turbo",
        clim=(0.0, skala),
        show_scalar_bar=False,  # die Skala zeichnet Qt neben dem Bild (`ui/qt/farbskala.py`)
        name="spannung",
        **{**SCHATTIERUNG, "smooth_shading": False},
    )
    _tiefe(ansicht)
    ansicht.add_axes(color=FARBE_ACHSEN)
    ansicht.view_isometric()
    ansicht.reset_camera()


def _netzfeld_tripel(feld):
    """Ein Netzfeld als ``(knoten, tetraeder, werte)``, auch aus einem Wörterbuch."""
    if isinstance(feld, dict):
        return feld["knoten"], feld["tetraeder"], feld["werte"]
    return feld


def zeichne_original_netz(ansicht, aufbau: Aufbau, feld, weiteres=None) -> dict[str, float]:
    """Das Original (voller Bauraum), gefärbt mit der Spannung des Nachweises am Tetraedernetz.

    Anders als `zeichne_spannung` braucht es keinen Lauf: Das Feld kommt aus
    `projekt.rechne_original_spannung` (Knopf im Fenster) oder aus dem Zwischenspeicher.

    Args:
        ansicht: Der pyvista-Plotter.
        aufbau: Für das Original (Bauteil im Druckkoordinatensystem).
        feld: ``(knoten, tetraeder, werte)`` oder ein Wörterbuch mit diesen Schlüsseln.
        weiteres: Optional das Netzfeld des optimierten Teils eines gezeigten Laufs im selben
            Format; dann gilt die gemeinsame Farbskala beider (wie in `zeichne_spannung`).

    Returns:
        Dieselben Kennzahlen wie `zeichne_spannung` (`netz` ist immer 1).
    """
    import pyvista as pv

    from voxwerk.strength.netzspannung import Netzspannung, werte_auf_punkte

    original = _netzfeld_tripel(feld)
    felder = {"original": original}
    if weiteres is not None:
        felder["optimiert"] = _netzfeld_tripel(weiteres)
    gemeinsam = Netzspannung(felder)
    gedreht = aufbau.system.netz_hin(aufbau.geometrie.netz)
    knoten, flaechen = verfeinere(
        np.asarray(gedreht.vertices),
        np.asarray(gedreht.faces),
        SPANNUNG_KANTE_VOXEL * aufbau.aufgabe.gitter.h_mm,
        MAX_DREIECKE_SPANNUNG,
    )
    poly = pv.PolyData(knoten, _flaechen(flaechen))
    poly.point_data["spannung"] = werte_auf_punkte(knoten, *original)
    skala = gemeinsam.skala
    _zeige_spannungsnetz(ansicht, poly, skala)
    return {
        "dreiecke": int(len(flaechen)),
        "skala_max_mpa": int(round(skala)),
        "skala_max": float(skala),
        "netz": 1.0,
        "spitze": float(gemeinsam.spitze),
    }


def _feines_netz(netz, knoten: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Das Ergebnisnetz, so fein geteilt, dass sich auch ebene CAD-Flächen sichtbar biegen."""
    import trimesh

    geladen = trimesh.load(str(netz), force="mesh")
    kante = float(np.linalg.norm(np.ptp(knoten, axis=0))) / VERFORMUNG_TEILUNG
    return verfeinere(
        np.asarray(geladen.vertices), np.asarray(geladen.faces), kante, MAX_DREIECKE_SPANNUNG
    )


class Schwingungsbild:
    """Das Ergebnis, das in einer seiner Schwingungen oder Knickformen ausschlägt.

    Die Farbe zeigt, wie stark sich ein Punkt im Vergleich zum stärksten bewegt; Millimeter gibt es
    nicht, die Rechnung kennt nur die Gestalt der Bewegung.
    """

    NAME = "schwingung"

    def __init__(self, ansicht, feld, netz) -> None:
        """`feld`: `Schwingungsfeld` oder `Knickfeld`; `netz`: Pfad des Ergebnisnetzes."""
        import pyvista as pv

        from voxwerk.strength.verformungsbild import verschiebung_auf_punkte

        self._ansicht = ansicht
        self._ruhe, flaechen = _feines_netz(netz, feld.knoten)
        anzahl = len(feld.formen)
        spalten = np.moveaxis(feld.formen, 0, 1).reshape(len(feld.knoten), 3 * anzahl)
        # Alle Schwingungen auf einmal: Gesucht wird das Tetraeder je Punkt nur einmal.
        werte = verschiebung_auf_punkte(self._ruhe, feld.knoten, feld.tetraeder, spalten)
        self._formen = werte.reshape(len(self._ruhe), anzahl, 3)
        self._diagonale = float(np.linalg.norm(np.ptp(feld.knoten, axis=0)))
        self._nummer = 0
        self._faktor = 1.0
        self.anteil = 0.05
        zellen = _flaechen(flaechen)
        self._koerper = pv.PolyData(self._ruhe.copy(), zellen)
        self._koerper.point_data["ausschlag"] = np.zeros(len(self._ruhe))
        _leere(ansicht)
        ansicht.add_mesh(
            pv.PolyData(self._ruhe, zellen),
            color=FARBE_UNVERFORMT,
            opacity=0.18,
            name="unverformt",
            pickable=False,
        )
        self._darsteller = ansicht.add_mesh(
            self._koerper,
            scalars="ausschlag",
            cmap="turbo",
            clim=(0.0, 1.0),
            show_scalar_bar=False,
            name=self.NAME,
            **{**SCHATTIERUNG, "smooth_shading": False},
        )
        ansicht.add_axes(color=FARBE_ACHSEN)
        self.waehle(0)

    @property
    def zu_sehen(self) -> bool:
        """Ob das Bild noch in der Ansicht steht (eine andere Zeichnung nimmt es heraus)."""
        return self._ansicht.renderer.actors.get(self.NAME) is self._darsteller

    def waehle(self, nummer: int) -> None:
        """Eine andere Schwingung."""
        self._nummer = nummer
        staerke = np.linalg.norm(self._formen[:, nummer], axis=1)
        groesste = float(staerke.max())
        self._koerper.point_data["ausschlag"] = staerke / groesste if groesste > 0.0 else staerke
        self.zeige(self._faktor)

    def zeige(self, faktor: float) -> None:
        """Der Stand der Bewegung: -1 und 1 sind die größten Ausschläge, 0 die Ruhelage."""
        self._faktor = faktor
        weg = faktor * self.anteil * self._diagonale
        self._koerper.points = self._ruhe + weg * self._formen[:, self._nummer]
        self._ansicht.render()


def zeichne_verformung(
    ansicht, feld, netz, lastfall: int, ueberhoehung: float | None = None
) -> dict[str, float]:
    """Das Ergebnis, verformt gezeichnet und nach der Verschiebung in mm gefärbt.

    Das unverformte Teil steht blass dahinter.

    Args:
        ansicht: Der pyvista-Plotter.
        feld: Das `strength.verformungsbild.Verformungsfeld` des Laufs.
        netz: Pfad des Ergebnisnetzes (`ergebnis.stl`, Druckkoordinaten wie das Feld).
        lastfall: Die Stelle in `feld.lastfaelle`.
        ueberhoehung: Faktor der Zeichnung; None heißt automatisch. Farbe und Skala bleiben bei den
            berechneten Millimetern.

    Returns:
        `skala_max` (mm, der Wert aus dem Bericht), `ueberhoehung` und `dreiecke`.
    """
    import pyvista as pv

    from voxwerk.strength.verformungsbild import (
        automatische_ueberhoehung,
        verschiebung_auf_punkte,
    )

    knoten, flaechen = _feines_netz(netz, feld.knoten)
    u = verschiebung_auf_punkte(knoten, feld.knoten, feld.tetraeder, feld.verschiebung[lastfall])
    groesste = feld.groesste_mm[lastfall]
    if ueberhoehung is None:
        ueberhoehung = automatische_ueberhoehung(feld.knoten, groesste)
    zellen = _flaechen(flaechen)
    verformt = pv.PolyData(knoten + ueberhoehung * u, zellen)
    verformt.point_data["verformung"] = np.linalg.norm(u, axis=1)
    _leere(ansicht)
    ansicht.add_mesh(
        pv.PolyData(knoten, zellen),
        color=FARBE_UNVERFORMT,
        opacity=0.18,
        name="unverformt",
        pickable=False,
    )
    ansicht.add_mesh(
        verformt,
        scalars="verformung",
        cmap="turbo",
        clim=(0.0, groesste if groesste > 0.0 else 1.0),
        show_scalar_bar=False,
        name="verformung",
        **{**SCHATTIERUNG, "smooth_shading": False},
    )
    ansicht.add_axes(color=FARBE_ACHSEN)
    return {
        "dreiecke": int(len(flaechen)),
        "skala_max": float(groesste),
        "ueberhoehung": float(ueberhoehung),
    }


def zeichne_bruchgefahr(ansicht, gefahr, netz, marke: str) -> dict[str, Any]:
    """Das Ergebnis nach Auslastung gefärbt, die schwächste Stelle markiert.

    Rot heißt Grenze erreicht oder überschritten, grau nicht bewertet. Die Skala ist fest, damit
    dieselbe Farbe an jedem Bauteil dasselbe bedeutet.

    Args:
        ansicht: Der pyvista-Plotter.
        gefahr: `strength.bruchgefahr.Bruchgefahr` des Laufs.
        netz: Pfad des Ergebnisnetzes (`ergebnis.stl`, Druckkoordinaten wie das Feld).
        marke: Steht kurz über der schwächsten Stelle, damit sie sichtbar bleibt.

    Returns:
        `dreiecke`, `grau` (Anteil der Punkte) und `blick`, die Richtung zur Kamera, aus der die
        Stelle zu sehen ist.
    """
    import matplotlib
    import pyvista as pv

    from voxwerk.strength.bruchgefahr import auslastung_auf_punkte

    knoten, flaechen = _feines_netz(netz, gefahr.knoten)
    werte = auslastung_auf_punkte(knoten, gefahr)
    grau = np.isnan(werte)
    farben = matplotlib.colormaps["turbo"](np.clip(np.where(grau, 0.0, werte), 0.0, 1.0))[:, :3]
    farben[grau] = _rgb(FARBE_UNVERFORMT) / 255.0
    poly = pv.PolyData(knoten, _flaechen(flaechen))
    poly.point_data["farbe"] = np.round(255.0 * farben).astype(np.uint8)
    _leere(ansicht)
    ansicht.add_mesh(
        poly,
        scalars="farbe",
        rgb=True,
        show_scalar_bar=False,
        name="bruchgefahr",
        **{**SCHATTIERUNG, "smooth_shading": False},
    )
    ort = np.asarray(gefahr.ort_mm, dtype=np.float64)
    ansicht.add_point_labels(
        ort[None],
        [f"{marke}\n "],  # die leere Zeile hebt den Text über den Punkt
        name="bruchstelle",
        font_size=16,
        text_color="#ffffff",
        shape=None,  # VTK zeichnet den Kasten bei mittigem Text daneben
        shadow=True,
        show_points=True,
        point_color="#ffffff",
        point_size=16,
        render_points_as_spheres=True,
        always_visible=True,
        pickable=False,
        reset_camera=False,
        justification_horizontal="center",
        justification_vertical="bottom",
    )
    ansicht.add_axes(color=FARBE_ACHSEN)
    return {
        "dreiecke": int(len(flaechen)),
        "grau": float(grau.mean()),
        "blick": blick_auf(poly, ort),
    }


def blick_auf(poly, ort: np.ndarray) -> tuple[float, float, float]:
    """Die der acht schrägen Blickrichtungen, aus der `ort` auf der Haut frei zu sehen ist.

    Verdeckt keine den Ort nicht, gilt die, die am ehesten senkrecht auf die Fläche schaut.
    """
    mit = poly.compute_normals(
        cell_normals=False, point_normals=True, split_vertices=False, auto_orient_normals=True
    )
    normale = np.asarray(mit.point_data["Normals"])[mit.find_closest_point(ort)]
    # Von oben zuerst: Bei Gleichstand gewinnt die gewohnte Ansicht.
    richtungen = np.array([(x, y, z) for z in (1, -1) for x in (1, -1) for y in (1, -1)])
    guete = richtungen @ normale / np.sqrt(3.0)
    weite = 2.0 * poly.length
    start = ort + 1e-3 * poly.length * normale
    frei = [
        g > 0.0 and not len(poly.ray_trace(start, start + weite * r)[0])
        for g, r in zip(guete, richtungen, strict=True)
    ]
    beste = richtungen[int(np.argmax(np.round(guete, 6) + 2.0 * np.array(frei)))]
    return (float(beste[0]), float(beste[1]), float(beste[2]))
