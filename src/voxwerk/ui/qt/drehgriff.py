# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehringe im Bild: zeichnen, anfassen, ziehen.

Hier steht nur die Bedienung. Was ein Ring dreht, weiß `ui/qt/markierbild.py`; die Rechnung steht
qt-frei in `ui/drehgriff.py`. Angefasst wird der Ring, der dem Zeiger **auf dem Bildschirm** am
nächsten liegt (höchstens `FANGWEITE_PX`); der Ring unter dem Zeiger wird dicker. Ein Doppelklick
öffnet am Griff ein Feld für den Winkel (`Winkelfeld`).

**Ringe und Griffe liegen immer vor dem Bauteil** (`ganz_nach_vorne`): Sonst verschwände der halbe
Ring darin, und einer in der Ebene der Fläche ganz.

**Die linke Taste bewegt die Kamera nicht** (`ui/qt/kamera.py`); das Ziehen am Ring stört also
nichts. Mausrad und rechte Taste bewegen die Kamera wie immer.

**Keine Kreise zum Fenster.** Die Beobachter und Rückrufe halten Ringe und Fenster nur schwach
(wie `kamera._schwach`).
"""

from __future__ import annotations

import weakref
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pyvista as pv
from PySide6 import QtCore, QtWidgets

from voxwerk.ui import drehgriff as dg

RINGPUNKTE = 96
"""So viele Punkte bilden einen Ring."""

FANGWEITE_PX = 12.0
"""So nah (in Bildpunkten ohne Bildschirmskalierung) muss der Zeiger am Ring sein."""

TOTWEG_PX = 3
"""Erst ab diesem Weg wird gezogen; ein Klick (oder Doppelklick) dreht nichts."""

LINIE = 4
LINIE_UNTER_ZEIGER = 7
"""Strichbreite eines Rings, in Ruhe und unter dem Zeiger."""

NAME = "drehring_"
"""Anfang der Namen aller Akteure der Ringe in der Ansicht."""

VORNE = -66000.0
"""Tiefenversatz, der einen Akteur ganz nach vorne holt (volle Tiefe bei 16 Bit)."""

PRIORITAET = 10.0
"""Die Beobachter der Ringe laufen vor denen der Ansicht."""

Kennung = tuple[str, int]
"""Was ein Ring dreht: `("zone", i)` die i-te neue Zone, `("kraft", k)` die Kraft um Achse k."""


@dataclass(frozen=True)
class Griff:
    """Ein Ring mit Farbe und Beschriftung."""

    kennung: Kennung
    ring: dg.Ring
    farbe: str
    text: Callable[[float], str]
    """Beschriftung des Griffs, wenn um so viel Grad gedreht ist."""
    text_in_ruhe: bool = True
    """Ob die Beschriftung auch steht, wenn nicht gezogen wird."""
    kugel: float = 0.07
    """Der Radius der Griffkugel als Anteil des Ringradius."""


def blickstrahl(ansicht) -> tuple[np.ndarray, np.ndarray]:
    """Ursprung und Richtung des Strahls durch die Mausposition, in Weltkoordinaten."""
    x, y = ansicht.iren.interactor.GetEventPosition()
    ren = ansicht.renderer

    def welt(tiefe: float) -> np.ndarray:
        ren.SetDisplayPoint(float(x), float(y), tiefe)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        return np.array(w[:3], dtype=float) / (w[3] if w[3] else 1.0)

    nah = welt(0.0)
    return nah, welt(1.0) - nah


def bildpunkte(ansicht, punkte: np.ndarray) -> np.ndarray:
    """Weltpunkte (n x 3) als Bildschirmkoordinaten (n x 2), in derselben Zählung wie die Maus."""
    ren = ansicht.renderer
    ergebnis = np.empty((len(punkte), 2))
    for i, p in enumerate(punkte):
        ren.SetWorldPoint(float(p[0]), float(p[1]), float(p[2]), 1.0)
        ren.WorldToDisplay()
        ergebnis[i] = ren.GetDisplayPoint()[:2]
    return ergebnis


class Ringgriffe:
    """Alle Ringe im Bild; höchstens an einem wird gezogen.

    Args:
        ansicht: Die pyvista-Ansicht des Hauptfensters.
        bei_zug: Bekommt Kennung und Drehung in Grad, bei jeder Bewegung.
        bei_los: Dasselbe, einmal beim Loslassen.
        bei_doppelklick: Bekommt die Kennung des doppelt angeklickten Rings.
        strg: Ob Strg gedrückt ist (zum Einrasten).
    """

    def __init__(
        self,
        ansicht,
        bei_zug: Callable[[Kennung, float], None],
        bei_los: Callable[[Kennung, float], None],
        bei_doppelklick: Callable[[Kennung], None],
        strg: Callable[[], bool],
    ) -> None:
        self._ansicht = weakref.ref(ansicht)
        self._bei_zug = weakref.WeakMethod(bei_zug)
        self._bei_los = weakref.WeakMethod(bei_los)
        self._bei_doppelklick = weakref.WeakMethod(bei_doppelklick)
        self._strg = weakref.WeakMethod(strg)
        self._griffe: dict[Kennung, Griff] = {}
        self._gezogen: Kennung | None = None
        self._unter_zeiger: Kennung | None = None
        self._letzter = 0.0
        self._bewegt = False
        self._druckpunkt = (0, 0)
        self.gefasst = False
        """Ob der letzte Druck der linken Taste einen Ring traf; dann wählt er keine Fläche."""
        self._doppelt: Kennung | None = None
        self._summe = 0.0
        self._drehung = 0.0
        ref = weakref.ref(self)
        iren = ansicht.iren.interactor
        self._beobachter = [
            iren.AddObserver(ereignis, _schwacher_beobachter(ref, methode), PRIORITAET)
            for ereignis, methode in (
                ("LeftButtonPressEvent", "_maus_druck"),
                ("MouseMoveEvent", "_maus_zug"),
                ("LeftButtonReleaseEvent", "lasse_los"),
            )
        ]

    # ------------------------------------------------------------------ #
    # Zeichnen
    # ------------------------------------------------------------------ #

    def kennungen(self) -> list[Kennung]:
        return list(self._griffe)

    def ring(self, kennung: Kennung) -> dg.Ring:
        return self._griffe[kennung].ring

    def setze(self, griffe: list[Griff]) -> None:
        """Zeichnet genau diese Ringe; die vorigen verschwinden."""
        self._entferne()
        self._griffe = {g.kennung: g for g in griffe}
        self._gezogen = self._unter_zeiger = None
        ansicht = self._ansicht()
        if ansicht is None:
            return
        for griff in griffe:
            linie = ansicht.add_mesh(
                pv.lines_from_points(_ringlinie(griff.ring)),
                color=griff.farbe,
                line_width=LINIE,
                name=_name(griff.kennung, "ring"),
                pickable=False,
                reset_camera=False,
                render=False,
            )
            ganz_nach_vorne(linie)
            self._zeichne_griff(griff, 0.0, griff.text_in_ruhe)

    def _zeichne_griff(self, griff: Griff, grad: float, mit_text: bool) -> None:
        ansicht = self._ansicht()
        if ansicht is None:
            return
        ort = dg.ringpunkt(griff.ring, grad)
        kugel = ansicht.add_mesh(
            pv.Sphere(radius=griff.kugel * griff.ring.radius, center=ort),
            color=griff.farbe,
            culling="back",  # ganz vorne liegen Vorder- und Rückseite gleich tief
            name=_name(griff.kennung, "griff"),
            pickable=False,
            reset_camera=False,
            render=False,
        )
        ganz_nach_vorne(kugel)
        if not mit_text:
            return
        ansicht.add_point_labels(
            np.array([ort]),
            [griff.text(grad)],
            name=_name(griff.kennung, "text"),
            font_size=14,
            text_color="black",
            shape_color="white",
            shape_opacity=0.85,
            always_visible=True,
            show_points=False,
            pickable=False,
            reset_camera=False,
            render=False,
        )

    def _entferne(self) -> None:
        ansicht = self._ansicht()
        if ansicht is None:
            return
        for name in [n for n in list(ansicht.actors) if str(n).startswith(NAME)]:
            ansicht.remove_actor(name, reset_camera=False, render=False)

    def _hebe_hervor(self, kennung: Kennung | None) -> None:
        ansicht = self._ansicht()
        if ansicht is None or kennung == self._unter_zeiger:
            return
        for wer, breite in ((self._unter_zeiger, LINIE), (kennung, LINIE_UNTER_ZEIGER)):
            akteur = None if wer is None else ansicht.actors.get(_name(wer, "ring"))
            if akteur is not None:
                akteur.GetProperty().SetLineWidth(breite)
        self._unter_zeiger = kennung
        ansicht.render()

    # ------------------------------------------------------------------ #
    # Bedienung (auch für die Tests ohne Maus)
    # ------------------------------------------------------------------ #

    def druecke(self, kennung: Kennung, punkt_in_der_ebene) -> bool:
        """Fasst einen Ring an."""
        winkel = self._winkel(kennung, punkt_in_der_ebene)
        if winkel is None:
            return False
        self._gezogen, self._letzter = kennung, winkel
        self._summe = self._drehung = 0.0
        self._bewegt = False
        return True

    def ziehe(self, punkt_in_der_ebene, raster: bool = False) -> None:
        if self._gezogen is None:
            return
        winkel = self._winkel(self._gezogen, punkt_in_der_ebene)
        if winkel is None:
            return
        self._summe += dg.winkelschritt(self._letzter, winkel)
        self._letzter = winkel
        self._bewegt = True
        griff = self._griffe[self._gezogen]
        self._drehung = dg.eingerastet(
            griff.ring.start_grad, self._summe, dg.RASTER_GRAD if raster else None
        )
        ruf = self._bei_zug()
        if ruf is not None:
            ruf(self._gezogen, self._drehung)
        self._zeichne_griff(griff, self._drehung, True)
        ansicht = self._ansicht()
        if ansicht is not None:
            ansicht.render()

    def lasse_los(self, *_ereignis) -> None:
        if self._doppelt is not None:
            # Erst beim Loslassen: Das Feld nähme sonst der Ansicht das Loslassen weg.
            kennung, self._doppelt = self._doppelt, None
            oeffne = self._bei_doppelklick()
            if oeffne is not None:
                oeffne(kennung)
            return
        if self._gezogen is None:
            return
        kennung, self._gezogen = self._gezogen, None
        if not self._bewegt:
            return  # nur geklickt
        ruf = self._bei_los()
        if ruf is not None:
            ruf(kennung, self._drehung)

    def griffort(self, kennung: Kennung) -> QtCore.QPoint | None:
        """Wo der Griff auf dem Bildschirm sitzt (für das Winkelfeld)."""
        ansicht = self._ansicht()
        if ansicht is None:
            return None
        x, y = bildpunkte(ansicht, np.array([dg.ringpunkt(self.ring(kennung), 0.0)]))[0]
        flaeche, faktor = ansicht.interactor, float(ansicht.interactor.devicePixelRatioF())
        # VTK zählt von unten, Qt von oben.
        return flaeche.mapToGlobal(
            QtCore.QPoint(int(x / faktor), int(flaeche.height() - 1 - y / faktor))
        )

    def schliesse(self) -> None:
        """Räumt Ringe und Beobachter weg."""
        ansicht = self._ansicht()
        if ansicht is not None:
            iren = ansicht.iren.interactor
            for kennung in self._beobachter:
                iren.RemoveObserver(kennung)
            self._entferne()
        self._beobachter = []
        self._griffe = {}
        self._gezogen = None

    # ------------------------------------------------------------------ #
    # Innen
    # ------------------------------------------------------------------ #

    def _winkel(self, kennung: Kennung, punkt) -> float | None:
        if punkt is None or kennung not in self._griffe:
            return None
        r = self._griffe[kennung].ring
        return dg.ebenenwinkel(r.mitte, r.normale, r.nullrichtung, punkt)

    def _getroffen(self) -> Kennung | None:
        """Der Ring, dessen Griff der Zeiger trifft, sonst der nächste, wenn er nah genug ist.

        Der Griff geht vor: Läuft ein anderer Ring vor oder hinter der Kugel vorbei, griffe man
        sonst diesen (gemessen am Fontblock mit echten Mausereignissen, 21.12.2026).
        """
        ansicht = self._ansicht()
        if ansicht is None or not self._griffe:
            return None
        maus = ansicht.iren.interactor.GetEventPosition()
        weite = FANGWEITE_PX * float(ansicht.interactor.devicePixelRatioF())
        kugeln = bildpunkte(
            ansicht, np.array([dg.ringpunkt(g.ring, 0.0) for g in self._griffe.values()])
        )
        weg = np.linalg.norm(kugeln - np.asarray(maus, dtype=float), axis=1)
        if weg.min() <= weite:
            return list(self._griffe)[int(weg.argmin())]
        abstaende = {
            k: dg.abstand_zum_linienzug(maus, bildpunkte(ansicht, _ringlinie(g.ring)))
            for k, g in self._griffe.items()
        }
        naechster = min(abstaende, key=abstaende.__getitem__)
        return naechster if abstaende[naechster] <= weite else None

    def _ebenenpunkt(self, kennung: Kennung):
        ansicht = self._ansicht()
        if ansicht is None:
            return None
        r = self._griffe[kennung].ring
        return dg.schnitt_mit_ebene(*blickstrahl(ansicht), r.mitte, r.normale)

    def _maus_druck(self, iren, _ereignis) -> None:
        kennung = self._getroffen()
        self.gefasst = kennung is not None
        if kennung is None:
            return
        if iren.GetRepeatCount() > 0:
            self._doppelt = kennung
            return
        self._druckpunkt = iren.GetEventPosition()
        self.druecke(kennung, self._ebenenpunkt(kennung))

    def _maus_zug(self, iren, _ereignis) -> None:
        if self._gezogen is None:
            self._hebe_hervor(self._getroffen())
            return
        x, y = iren.GetEventPosition()
        weg = max(abs(x - self._druckpunkt[0]), abs(y - self._druckpunkt[1]))
        if not self._bewegt and weg < TOTWEG_PX:
            return
        strg = self._strg()
        self.ziehe(
            self._ebenenpunkt(self._gezogen), raster=bool(strg()) if strg is not None else False
        )


class Winkelfeld(QtWidgets.QFrame):
    """Ein Zahlenfeld am Griff: Enter übernimmt, Esc oder ein Klick daneben verwirft."""

    def __init__(self, winkel: float, grenze: float, uebernimm: Callable[[float], None], eltern):
        super().__init__(eltern, QtCore.Qt.WindowType.Popup)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self._uebernimm = weakref.WeakMethod(uebernimm)
        anordnung = QtWidgets.QHBoxLayout(self)
        anordnung.setContentsMargins(4, 4, 4, 4)
        self.zahl = QtWidgets.QDoubleSpinBox()
        self.zahl.setRange(-grenze, grenze)
        self.zahl.setDecimals(1)
        self.zahl.setSuffix(" °")
        self.zahl.setValue(winkel)
        self.zahl.setMinimumWidth(100)
        self.zahl.lineEdit().returnPressed.connect(self.fertig)
        anordnung.addWidget(self.zahl)

    def zeige(self, ort: QtCore.QPoint) -> None:
        self.move(ort)
        self.show()
        self.zahl.setFocus()
        self.zahl.selectAll()

    def fertig(self) -> None:
        self.zahl.interpretText()
        wert, ruf = self.zahl.value(), self._uebernimm()
        self.close()
        if ruf is not None:
            ruf(wert)


def ganz_nach_vorne(akteur) -> None:
    """Zeichnet einen Akteur vor alles andere, ohne ihn zu verschieben (Tiefenversatz)."""
    m = akteur.mapper
    m.SetResolveCoincidentTopologyToPolygonOffset()
    m.SetRelativeCoincidentTopologyLineOffsetParameters(0.0, VORNE)
    m.SetRelativeCoincidentTopologyPolygonOffsetParameters(0.0, VORNE)


def _name(kennung: Kennung, teil: str) -> str:
    return f"{NAME}{teil}_{kennung[0]}_{kennung[1]}"


def _ringlinie(ring: dg.Ring) -> np.ndarray:
    return np.array([dg.ringpunkt(ring, 360.0 * i / RINGPUNKTE) for i in range(RINGPUNKTE + 1)])


def _schwacher_beobachter(ref: weakref.ref, methode: str) -> Callable[..., None]:
    def beobachter(objekt, ereignis) -> None:
        ziel = ref()
        if ziel is not None:
            getattr(ziel, methode)(objekt, ereignis)

    return beobachter
