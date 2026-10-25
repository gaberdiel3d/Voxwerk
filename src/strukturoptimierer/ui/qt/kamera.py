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

| Taste | tut |
|---|---|
| links | nichts an der Kamera -- sie markiert |
| Mausrad gedrueckt | drehen |
| Strg + Mausrad | schieben |
| rechts | drehen |
| Rad scrollen | zoomen |

Das ist die SolidWorks-Belegung. SolidCraft fuehrt acht davon, benannt
nach den Programmen, aus denen die Nutzer kommen
(`crates/ui-egui/src/prefs.rs`); in **keiner** dreht die linke Taste.
"""

from __future__ import annotations

from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera


class Markierstil(vtkInteractorStyleTrackballCamera):
    """Ein Kamerastil, dessen linke Taste die Kamera in Ruhe laesst.

    Geerbt wird alles uebrige: Rad zum Zoomen, Tastenkuerzel, das
    Nachlaufen beim Drehen. Ueberschrieben sind nur die
    Tastenereignisse.

    **Die rechte Taste dreht**, wie in allen CAD-Programmen, und das
    Mausrad ebenfalls -- gedrueckt, nicht gescrollt.
    """

    def __init__(self) -> None:
        super().__init__()
        # Ohne diese Zuordnung ruft VTK die geerbten Methoden auf, nicht
        # die hier ueberschriebenen: Die Python-Unterklasse muss sich
        # ausdruecklich als Beobachter eintragen.
        self.AddObserver("LeftButtonPressEvent", self._nichts)
        self.AddObserver("LeftButtonReleaseEvent", self._nichts)
        self.AddObserver("MiddleButtonPressEvent", self._mitte_gedrueckt)
        self.AddObserver("MiddleButtonReleaseEvent", self._taste_los)
        self.AddObserver("RightButtonPressEvent", self._rechts_gedrueckt)
        self.AddObserver("RightButtonReleaseEvent", self._taste_los)

    def _nichts(self, _objekt=None, _ereignis=None) -> None:
        """Die linke Taste bewegt die Kamera nicht.

        Sie wird trotzdem vom Klickempfaenger der Ansicht gesehen --
        der haengt an pyvistas `track_click_position` und nicht am
        Kamerastil.
        """

    def _mitte_gedrueckt(self, _objekt=None, _ereignis=None) -> None:
        self.StartRotate()

    def _rechts_gedrueckt(self, _objekt=None, _ereignis=None) -> None:
        self.StartRotate()

    def _taste_los(self, _objekt=None, _ereignis=None) -> None:
        self.EndRotate()


def setze_markierstil(ansicht) -> Markierstil:
    """Haengt den Stil an eine pyvista-Ansicht und gibt ihn zurueck.

    Der Stil muss am Leben bleiben, solange das Fenster steht; der
    Aufrufer bewahrt ihn deshalb auf.
    """
    stil = Markierstil()
    ansicht.iren.interactor.SetInteractorStyle(stil)
    return stil
