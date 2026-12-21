# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie die Maus die Kamera bewegt -- und wie nicht.

## Warum es diese Datei gibt

Markieren und Drehen lagen beide auf der linken Maustaste: Wer eine
Flaeche anklickte, drehte das Bauteil mit. Der erste Versuch, das zu
beheben, legte die linke Taste auf "schieben" -- pyvistas
`enable_custom_trackball_style` kennt nur fuenf Aktionen (dolly,
environment_rotate, pan, rotate, spin), und `None` bedeutet dort
"Vorgabeverhalten", schaltet also nichts ab.

Geschoben statt gedreht war besser, aber nicht richtig: "das Teil
haengt nach dem Auswaehlen meiner Flaeche immer noch an der Maus und
wird verschoben" (Nutzer, 25.10.2026). Was fehlt, ist eine linke
Taste, die die Kamera **gar nicht** anfasst -- und dafuer braucht es
einen eigenen Stil.

## Die Belegung

Vorgabe (seit 16.11.2026, Wunsch des Nutzers; in den Einstellungen änderbar, siehe
`ui/tastenkuerzel.py`; vom 15. bis 16.11.2026 verschob das Mausrad und die rechte Taste drehte):

| Taste | tut |
|---|---|
| links | nichts an der Kamera -- sie markiert |
| rechts gedrückt und ziehen | Bauteil verschieben |
| Mausrad gedrückt und ziehen | Bauteil drehen |
| Mausrad doppelklicken | Bauteil ganz ins Bild (Home) |
| Rad scrollen | zoomen |

**Strg und Umschalt ändern daran nichts.** Wer mit Strg mehrere Flächen sammelt, hält Strg und
muss dabei drehen und verschieben können, um an die Stellen zu kommen (Nutzer, 16.11.2026).

Die linke Taste ist nicht belegbar: Sie markiert, und genau das Mitbewegen der Kamera war der
Fehler, wegen dem es diese Datei gibt. (Die frühere Fassung dieser Tabelle nannte "Strg + Mausrad
= schieben"; das gab es im Code nie.)
"""

from __future__ import annotations

import time
import weakref
from collections.abc import Callable

from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera

from voxwerk.ui.tastenkuerzel import mausbelegung_standard

DOPPELKLICK_S = 0.4
"""Zwei Klicks innerhalb dieser Zeit (und nahe beieinander) sind ein Doppelklick."""

DOPPELKLICK_PIXEL = 5
"""So weit dürfen die beiden Klicks eines Doppelklicks auseinanderliegen."""


def _nichts(_objekt=None, _ereignis=None) -> None:
    """Die linke Taste bewegt die Kamera nicht.

    Sie wird trotzdem vom Klickempfaenger der Ansicht gesehen -- der haengt an pyvistas
    `track_click_position` und nicht am Kamerastil. Eine Funktion ohne Bezug zum Stil, damit
    kein Kreis entsteht (siehe `_schwach`).
    """


def _schwach(stil: Markierstil, methode: str, taste: str) -> Callable[..., None]:
    """Ein Beobachter, der den Stil nur über eine schwache Referenz kennt."""
    ref = weakref.ref(stil)

    def aufruf(*_args) -> None:
        ziel = ref()
        if ziel is not None:
            getattr(ziel, methode)(taste)

    return aufruf


class Markierstil(vtkInteractorStyleTrackballCamera):
    """Ein Kamerastil, dessen linke Taste die Kamera in Ruhe lässt und dessen übrige Tasten
    sich belegen lassen.

    Geerbt wird alles uebrige: Rad zum Zoomen, Tastenkuerzel, das Nachlaufen beim Drehen.
    Ueberschrieben sind nur die Tastenereignisse.

    Ein Doppelklick wird **selbst** erkannt (Zeit und Ort) und zusaetzlich, wenn Qt ihn meldet
    (`GetRepeatCount`): Wer sich nicht auf einen Weg verlaesst, verliert ihn nicht, wenn der
    andere ausbleibt.
    """

    def __init__(self, uhr: Callable[[], float] = time.monotonic) -> None:
        super().__init__()
        self._uhr = uhr
        self.belegung: dict[str, str] = mausbelegung_standard()
        """Platz -> Aktion, siehe `tastenkuerzel.MAUSPLAETZE`."""
        self.bei_doppelklick: Callable[[str], None] | None = None
        """Wird mit der Aktion gerufen, die ein Doppelklick ausloest (nicht "keine")."""
        self._letzter: dict[str, tuple[float, int, int]] = {}
        self._aktiv: str | None = None
        # Ohne diese Zuordnung ruft VTK die geerbten Methoden auf, nicht
        # die hier ueberschriebenen: Die Python-Unterklasse muss sich
        # ausdruecklich als Beobachter eintragen.
        self.AddObserver("LeftButtonPressEvent", _nichts)
        self.AddObserver("LeftButtonReleaseEvent", _nichts)
        # Die Beobachter halten den Stil nur **schwach**: Ein Verweis auf `self` im Beobachter
        # schlösse einen Kreis (Stil -> VTK -> Beobachter -> Stil), den erst die Speicherbereinigung
        # auflöst (gemessen: `tests/test_speicher_zyklen.py` fand ihn).
        for ereignis, methode, taste in (
            ("MiddleButtonPressEvent", "_gedrueckt", "mitte"),
            ("MiddleButtonReleaseEvent", "_los", "mitte"),
            ("RightButtonPressEvent", "_gedrueckt", "rechts"),
            ("RightButtonReleaseEvent", "_los", "rechts"),
        ):
            self.AddObserver(ereignis, _schwach(self, methode, taste))

    def _ist_doppelklick(self, taste: str) -> bool:
        iren = self.GetInteractor()
        x, y = iren.GetEventPosition()
        jetzt = self._uhr()
        davor = self._letzter.get(taste)
        doppel = iren.GetRepeatCount() > 0 or (
            davor is not None
            and jetzt - davor[0] <= DOPPELKLICK_S
            and abs(x - davor[1]) <= DOPPELKLICK_PIXEL
            and abs(y - davor[2]) <= DOPPELKLICK_PIXEL
        )
        if doppel:
            self._letzter.pop(taste, None)  # der dritte Klick beginnt von vorn
        else:
            self._letzter[taste] = (jetzt, x, y)
        return doppel

    def _gedrueckt(self, taste: str) -> None:
        if self._ist_doppelklick(taste):
            aktion = self.belegung.get(f"{taste}_doppel", "keine")
            if aktion != "keine":
                if self.bei_doppelklick is not None:
                    self.bei_doppelklick(aktion)
                return
        aktion = self.belegung.get(f"{taste}_druck", "keine")
        if aktion in ("schieben", "drehen"):
            # Wie die VTK-Stile selbst: erst den Renderer unter der Maus suchen, sonst bewegt
            # `StartPan`/`StartRotate` keinen oder den falschen (Audit B14, 04.12.2026).
            self.FindPokedRenderer(*self.GetInteractor().GetEventPosition())
            if self.GetCurrentRenderer() is None:
                return
        if aktion == "schieben":
            self._aktiv = taste
            self.StartPan()
        elif aktion == "drehen":
            self._aktiv = taste
            self.StartRotate()

    def _los(self, taste: str) -> None:
        if self._aktiv != taste:
            return
        self._aktiv = None
        if self.GetState() == 2:  # VTKIS_PAN
            self.EndPan()
        else:
            self.EndRotate()


def setze_markierstil(ansicht) -> Markierstil:
    """Haengt den Stil an eine pyvista-Ansicht und gibt ihn zurueck.

    Der Stil muss am Leben bleiben, solange das Fenster steht; der
    Aufrufer bewahrt ihn deshalb auf.

    **Angemeldet bei pyvista, nicht am VTK-Interactor vorbei.** pyvista setzt nach einem
    Doppelklick mit der linken Taste „seinen“ Stil wieder ein (`_set_context_style`). Kannte es
    unseren nicht, war danach der Trackball-Stil aktiv: Die linke Taste drehte das Bild, und
    Ziehen im Bild kam bei niemandem an (gefunden 21.12.2026, steckte auch in 0.10.0).
    """
    stil = Markierstil()
    ansicht.iren.style = stil
    return stil
