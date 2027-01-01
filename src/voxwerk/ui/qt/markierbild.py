# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was im Bild steht, solange der Markierdialog offen ist: Vorschau und Drehringe.

Wunsch des Nutzers (21.12.2026): Offset und Kraft schon beim Festlegen drehen, Vorbild Move in
SolidCraft. Der Dialog steht neben dem Bild, und beide zeigen immer dasselbe:

* Jede Eingabe im Dialog zeichnet Lager, Kraft und Zone neu (`zeige`), über denselben Weg wie die
  fertige Markierung; die Vorschau ist also genau das, was mit OK entsteht.
* Ein Zug am Ring dreht zunächst nur die Akteure (Drehmatrix) und führt die Felder mit; beim
  Loslassen bekommt der Dialog den Wert, und damit zeichnet `zeige` alles richtig neu.

Die **Zahlen** stehen im Dialog, nirgends sonst. Hier wird nichts gemerkt außer dem Stand beim
letzten Zeichnen, von dem ein Zug ausgeht.
"""

from __future__ import annotations

import weakref
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import shiboken6
from PySide6 import QtCore, QtWidgets

from voxwerk.ui import drehgriff as dg
from voxwerk.ui import lasten as lasten_modul
from voxwerk.ui import zahlen
from voxwerk.ui.bereiche import ENDNAMEN, enden
from voxwerk.ui.qt.drehgriff import Griff, Kennung, Ringgriffe, Winkelfeld
from voxwerk.ui.sprache import uebersetze

FARBE_ZONENRING = "#ff9f1c"
"""Orange: von den Achsfarben und von Lager, Kraft und Zone gut zu trennen."""

FARBEN_ACHSEN = ("#e5484d", "#30a46c", "#3e7bfa")
"""Die Ringe der Kraft um x, y und z in den üblichen Achsfarben Rot, Grün, Blau."""

ENDMARKEN = "endmarken"
"""So beginnen die Namen der Akteure mit „Seite 1“ und „Seite 2“ (PyVista hängt „-labels“ an)."""

RAND_PX = 8
"""Abstand des Dialogs vom Bild."""


@dataclass
class Gezeigt:
    """Was die Vorschau angelegt hat, mit Namen in der Konfiguration."""

    zonen: list[tuple[int, str]] = field(default_factory=list)
    """(Nummer der Stelle, Name der Zone)."""
    kraft: str | None = None
    """Name der Kraft, deren Richtung sich drehen lässt."""


class Markierbild:
    """Vorschau und Ringe zu einem offenen Markierdialog.

    Args:
        fenster: Das Hauptfenster (nur schwach gehalten).
        dialog: Der offene Markierdialog.
        setze: Baut aus dem Stand des Dialogs die Markierung in das Fenster und sagt, was angelegt
            wurde. Wirft `ValueError`, solange die Eingabe unvollständig ist; dann bleibt das Bild.
    """

    def __init__(self, fenster, dialog, setze: Callable[[], Gezeigt]) -> None:
        self._fenster = weakref.ref(fenster)
        self.dialog = dialog
        self._setze = setze
        self.kraftwinkel: tuple | None = None
        """Bezug und Ringwinkel der gezeigten Kraft; das Fenster merkt sie sich mit OK."""
        self._zonen: dict[int, tuple[int, float]] = {}
        self._kraft: tuple[int, list[np.ndarray]] | None = None
        self.ringe = Ringgriffe(
            fenster.ansicht,
            self._gezogen,
            self._losgelassen,
            self._winkel_eingeben,
            fenster._strg_gedrueckt,
        )
        self.winkelfeld: Winkelfeld | None = None
        self._winkel_fuer: Kennung | None = None

    def lege_hin(self) -> None:
        """Den Dialog neben das Bild, noch ehe er zu sehen ist."""
        fenster = self._fenster()
        if fenster is not None:
            lege_neben_bild(self.dialog, fenster)

    # ------------------------------------------------------------------ #
    # Vorschau
    # ------------------------------------------------------------------ #

    def zeige(self) -> None:
        """Zeichnet, was der Dialog gerade sagt, und legt die Ringe darum."""
        fenster = self._fenster()
        if fenster is None:
            return
        try:
            gezeigt = self._setze()
        except ValueError:
            # Mitten im Tippen (Richtung 0,0,0): keine Kraft, keine Ringe; der Rest bleibt stehen.
            self.ringe.setze([])
            fenster.ansicht.render()
            return
        fenster._zeige_markierungen()
        k = fenster.aktuelle_konfiguration()
        griffe = [*self._zonengriffe(fenster, k, gezeigt), *self._kraftgriffe(fenster, k, gezeigt)]
        self.ringe.setze(griffe)
        self._zeige_enden(fenster, k, gezeigt)
        self.dialog.zeige_griffe(
            {i: grad for i, (_nummer, grad) in self._zonen.items()}, self._kraft is not None
        )
        fenster.ansicht.render()

    def _zeige_enden(self, fenster, k, gezeigt: Gezeigt) -> None:
        """„Seite 1“ und „Seite 2“ an den Enden, passend zu den Feldern „Verlängern“. Achsnamen
        taugen nicht: Eine Bohrung kann schräg stehen (Nutzer, 31.12.2026)."""
        ansicht = fenster.ansicht
        _entferne_endmarken(ansicht)
        if not self.dialog.kann_verlaengern():
            return
        namen = [g.name for g in k.geschuetzt]
        nummern = [_letzter_platz(namen, name) for _i, name in gezeigt.zonen]
        paare = [enden(k.geschuetzt[n].auswahl) for n in nummern if n is not None]
        orte = [fenster._system.punkt_hin(p) for paar in paare if paar is not None for p in paar]
        if not orte:
            return
        ansicht.add_point_labels(
            np.array(orte),
            [uebersetze(n) for n in ENDNAMEN] * (len(orte) // 2),
            name=ENDMARKEN,
            font_size=16,
            bold=True,
            text_color="black",
            shape_color="white",
            shape_opacity=0.85,
            always_visible=True,
            show_points=False,
            pickable=False,
            reset_camera=False,
            render=False,
        )

    def _zonengriffe(self, fenster, k, gezeigt: Gezeigt) -> list[Griff]:
        from voxwerk.geometry_in.aufbau import _volumenauswahl

        self._zonen = {}
        griffe = []
        namen = [g.name for g in k.geschuetzt]
        for i, name in gezeigt.zonen:
            nummer = _letzter_platz(namen, name)
            if nummer is None:
                continue
            angabe = k.geschuetzt[nummer].auswahl
            grad = lasten_modul.drehung_von(angabe)
            if grad is None:
                continue  # um Bohrungen, Senkungen und gewölbte Flächen gibt es keine Drehung
            q = _volumenauswahl(angabe, name, fenster._system)
            self._zonen[i] = (nummer, grad)
            if self.dialog.kraftringe_an():
                continue  # immer nur eine Sorte Ringe, sonst ist nicht klar, was sich dreht
            griffe.append(
                Griff(
                    ("zone", i),
                    dg.ring_um_quader(q.mittelpunkt_mm, q.achsen, q.halbe_kanten_mm, grad),
                    FARBE_ZONENRING,
                    lambda zug, start=grad: _grad_text(dg.halbkreis(start + zug)),
                )
            )
        return griffe

    def _kraftgriffe(self, fenster, k, gezeigt: Gezeigt) -> list[Griff]:
        from voxwerk.ui.qt.szene import TREFFERANTEIL, kraftpfeile

        self._kraft = None
        nummer = (
            None
            if gezeigt.kraft is None
            else _letzter_platz([kr.name for kr in k.kraefte], gezeigt.kraft)
        )
        if nummer is None:
            return []
        system = fenster._system
        punkte = fenster._gedrehtes_netz()[0]
        stellen, laenge = kraftpfeile(
            system, punkte, k.kraefte, TREFFERANTEIL * float(k.voxelgroesse_mm)
        )
        anker = [mitte for n, _k, mitte, _e in stellen if n == nummer]
        if not anker:
            return []
        self._kraft = (nummer, anker)
        self.kraftwinkel = self.dialog.kraftwinkel()
        if not self.dialog.kraftringe_an():
            return []
        bezug, winkel = self.kraftwinkel
        # Ein negativer Betrag dreht den Pfeil um: Sein Ende liegt dann auf der anderen Seite.
        ende = bezug if self.dialog.betrag_N() < 0.0 else -bezug
        achsen = np.array([system.richtung_hin(e) for e in np.eye(3)])
        return [
            Griff(
                ("kraft", achse),
                ring,
                FARBEN_ACHSEN[achse],
                lambda zug, start=ring.start_grad: _grad_text(dg.vollkreis(start + zug)),
                text_in_ruhe=abs(ring.start_grad) >= 0.05,
                kugel=0.12,
            )
            for achse, ring in enumerate(dg.kraftringe(anker[0], ende, winkel, achsen, laenge))
        ]

    # ------------------------------------------------------------------ #
    # Ziehen
    # ------------------------------------------------------------------ #

    def _wert(self, kennung: Kennung, grad: float) -> float:
        """Der ganze Winkel nach einer Drehung um `grad`."""
        ganz = self.ringe.ring(kennung).start_grad + grad
        return dg.halbkreis(ganz) if kennung[0] == "zone" else dg.vollkreis(ganz)

    def _gezogen(self, kennung: Kennung, grad: float) -> None:
        """Während des Zugs: Akteure mitdrehen, Felder mitführen, nichts neu bauen."""
        fenster = self._fenster()
        if fenster is None:
            return
        self.dialog.fuehre_mit(kennung, self._wert(kennung, grad))
        ring = self.ringe.ring(kennung)
        dreh = dg.drehmatrix(ring.normale, grad)
        ansicht = fenster.ansicht
        if kennung[0] == "zone":
            nummer = self._zonen[kennung[1]][0]
            _drehe_akteur(ansicht, f"zone_{nummer}", dreh, ring.mitte)
            _blende_kanten_aus(ansicht, f"zone_kanten_{nummer}")
        elif self._kraft is not None:
            nummer, anker = self._kraft
            for i, ort in enumerate(anker):
                _drehe_akteur(ansicht, f"kraftpfeil_{nummer}_{i}", dreh, ort)

    def _losgelassen(self, kennung: Kennung, grad: float) -> None:
        """Der Wert gilt; der Dialog meldet ihn, und `zeige` zeichnet alles richtig neu."""
        self.dialog.setze_gezogenes(kennung, self._wert(kennung, grad))

    def _winkel_eingeben(self, kennung: Kennung) -> None:
        """Doppelklick auf einen Ring: der Winkel zum Eintippen (Nutzer, 21.12.2026)."""
        fenster, ort = self._fenster(), self.ringe.griffort(kennung)
        if fenster is None or ort is None:
            return
        self._winkel_fuer = kennung
        self.winkelfeld = Winkelfeld(
            self.ringe.ring(kennung).start_grad,
            90.0 if kennung[0] == "zone" else 180.0,
            self._winkel_getippt,
            fenster,
        )
        self.winkelfeld.zeige(ort)

    def _winkel_getippt(self, grad: float) -> None:
        kennung, self._winkel_fuer, self.winkelfeld = self._winkel_fuer, None, None
        if kennung is not None and kennung in self.ringe.kennungen():
            self.dialog.setze_gezogenes(kennung, grad)

    def schliesse(self) -> None:
        if self.winkelfeld is not None and shiboken6.isValid(self.winkelfeld):
            self.winkelfeld.close()
        self.winkelfeld = None
        self.ringe.schliesse()
        fenster = self._fenster()
        if fenster is not None:
            _entferne_endmarken(fenster.ansicht)


def lege_neben_bild(dialog: QtWidgets.QWidget, fenster) -> None:
    """Den Dialog rechts neben das Bild, über die Projektübersicht.

    Reicht der Bildschirm dort nicht, rückt er so weit wie nötig nach links ins Bild.
    """
    flaeche = fenster.ansicht.interactor
    ecke = flaeche.mapToGlobal(QtCore.QPoint(flaeche.width(), 0))
    platz = fenster.screen().availableGeometry()
    rahmen = dialog.frameGeometry()
    x = min(ecke.x() + RAND_PX, platz.right() - rahmen.width())
    y = min(ecke.y(), platz.bottom() - rahmen.height())
    dialog.move(max(x, platz.left()), max(y, platz.top()))


def _entferne_endmarken(ansicht) -> None:
    for name in [n for n in list(ansicht.actors) if str(n).startswith(ENDMARKEN)]:
        ansicht.remove_actor(name, reset_camera=False, render=False)


def _grad_text(grad: float) -> str:
    return f"{zahlen.zahl(grad, 1)}°"


def _letzter_platz(namen: list[str], name: str) -> int | None:
    """Neues steht hinten: der letzte Eintrag mit dem Namen (doppelte meldet erst die Prüfung)."""
    plaetze = [i for i, n in enumerate(namen) if n == name]
    return plaetze[-1] if plaetze else None


def _drehe_akteur(ansicht, name: str, dreh: np.ndarray, mitte: np.ndarray) -> None:
    akteur = ansicht.actors.get(name)
    if akteur is None:
        return
    m = np.eye(4)
    m[:3, :3] = dreh
    m[:3, 3] = mitte - dreh @ mitte
    akteur.user_matrix = m


def _blende_kanten_aus(ansicht, name: str) -> None:
    """Die Kanten folgen der Kamera und nicht dem Akteur; beim Loslassen kommen sie neu."""
    from voxwerk.ui.qt.szene import verdeckte_kanten_akteur

    for akteur in (ansicht.actors.get(name), verdeckte_kanten_akteur(ansicht, name)):
        if akteur is not None:
            akteur.SetVisibility(False)
