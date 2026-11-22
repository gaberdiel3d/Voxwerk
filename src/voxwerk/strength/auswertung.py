# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Auswertevorschrift fuer Spitzenspannungen.

Konzept, "Festigkeit": "Im Nachweisschritt gilt das binarisierte Ergebnis
(Dichte ueber der Schwelle gleich 1). Zwischendichten werden dort nicht
bewertet. Bewertet wird das Maximum des Index aus geglaetteten Spannungen
(Mittel ueber das Element und seine Nachbarn) ausserhalb der
Lasteinleitungszonen; Lasteinleitungszone sind die Elemente der Lager- und
Kraftauswahl plus zwei Elementlagen darum. Entschieden wird mit dem mittleren
Materialwert und dem Sicherheitsfaktor."

Konzept, M3, Abnahme: "Auswertevorschrift fuer Spitzenspannungen festgelegt."

**Warum es diese Vorschrift ueberhaupt braucht.** Eine Spannungsspitze an
einer Bohrung, einer Kante oder einem Lager haengt davon ab, wie fein das
Netz dort ist: Je feiner, desto hoeher -- bis ins Unendliche, wenn die
Geometrie dort mathematisch eine Singularitaet hat. Das rohe Maximum ist
deshalb keine Eigenschaft des Bauteils, sondern eine Eigenschaft des Netzes.
Das Konzept nennt das unter den Fallstricken ausdruecklich:
"Spitzenspannungen an Treppenstufen sind numerisch."

Zwei Massnahmen machen daraus eine wiederholbare Zahl:

1. **Glaetten.** Gemittelt wird ueber das Element und seine Nachbarn. Das
   nimmt den Einzelausreisser heraus, den eine Treppenstufe erzeugt, und
   laesst die grossflaechige Beanspruchung stehen.
2. **Lasteinleitung ausnehmen.** Direkt unter einem Lager oder einer
   Krafteinleitung ist die Spannung ein Ergebnis der Modellannahme, nicht des
   Bauteils -- das Konzept begruendet das bei OP-1 ausfuehrlich. Zwei
   Elementlagen Abstand entsprechen der Abklinglaenge nach dem Prinzip von
   de Saint-Venant.

Hier steht nur die **Vorschrift**. Die Spannungen und den Versagensindex
liefert M6; bewertet wird dann mit denselben Funktionen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from voxwerk.core.problem import Gitter

# Konzept: "plus zwei Elementlagen darum".
NACHBARLAGEN = 2


def lasteinleitungszone(
    gitter: Gitter,
    knoten: np.ndarray | list[np.ndarray],
    lagen: int = NACHBARLAGEN,
) -> np.ndarray:
    """Die Elemente, in denen die Spannung nicht bewertet wird.

    Konzept: "Lasteinleitungszone sind die Elemente der Lager- und
    Kraftauswahl plus zwei Elementlagen darum."

    Args:
        gitter: Das Voxelgitter.
        knoten: Die Knoten der Lager- und Kraftauswahlen, einzeln oder als
            Liste mehrerer Mengen.
        lagen: Wie viele Elementlagen um die getroffenen Elemente dazukommen.

    Returns:
        Boolesche Maske ueber alle Elemente, Form (nel,).
    """
    from scipy.ndimage import binary_dilation

    if lagen < 0:
        raise ValueError(f"Die Zahl der Lagen darf nicht negativ sein, angegeben ist {lagen}.")
    mengen = knoten if isinstance(knoten, list | tuple) else [knoten]
    alle = [np.asarray(m, dtype=np.int64).ravel() for m in mengen if np.size(m) > 0]
    if not alle:
        raise ValueError(
            "Es wurde kein Knoten übergeben. Ohne Lager- und Kraftauswahl lässt sich die "
            "Lasteinleitungszone nicht bestimmen -- und ohne sie wäre die Auswertung "
            "nicht die des Konzepts."
        )
    gesammelt = np.unique(np.concatenate(alle))
    if gesammelt.min() < 0 or gesammelt.max() >= gitter.nknoten:
        raise ValueError(
            f"Knotennummern liegen außerhalb des Gitters (größte {int(gesammelt.max())} "
            f"bei {gitter.nknoten} Knoten)."
        )

    getroffen = np.isin(gitter.elementknoten(), gesammelt).any(axis=1)
    if lagen == 0:
        return getroffen
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    gewachsen = binary_dilation(
        getroffen.reshape(form), structure=np.ones((3, 3, 3), dtype=bool), iterations=lagen
    )
    return gewachsen.ravel()


def lasteinleitungszone_der_aufgabe(aufgabe: Any, lagen: int = NACHBARLAGEN) -> np.ndarray:
    """Die Lasteinleitungszone, aus der Aufgabe erschlossen.

    Die Auswahlobjekte selbst stehen in der Aufgabe nicht mehr -- sie sind beim
    Aufbau zu Freiheitsgraden und Kraftvektoren geworden. Beides laesst sich
    zurueckrechnen: Ein gesperrter Freiheitsgrad gehoert zum Knoten `dof // 3`,
    und eine Kraft wirkt genau dort, wo ihr Vektor nicht null ist. Das ist
    dieselbe Knotenmenge, aus der die Auswahl sie gebildet hat.

    **Sie steht hier und nicht zweimal.** Gebraucht wird sie im
    Nachweisschritt und in der Festigkeitsbedingung der Schleife; liefen beide
    Herleitungen auseinander, wuerde der Nachweis etwas anderes pruefen, als
    die Schleife optimiert hat.
    """
    mengen = [np.unique(np.asarray(aufgabe.gestuetzte_dofs, dtype=np.int64) // 3)]
    for lastfall in aufgabe.lastfaelle:
        if lastfall.angriffsknoten.size:
            mengen.append(lastfall.angriffsknoten)
    return lasteinleitungszone(aufgabe.gitter, mengen, lagen=lagen)


def glaette_elementwerte(
    werte: np.ndarray, gitter: Gitter, material: np.ndarray | None = None
) -> np.ndarray:
    """Mittelt jeden Elementwert mit dem seiner Nachbarn.

    Konzept: "geglaetteten Spannungen (Mittel ueber das Element und seine
    Nachbarn)". Als Nachbarn gelten alle 26 angrenzenden Elemente -- also auch
    die ueber Kante und Ecke. Eine Treppenstufe des Voxelmodells erzeugt ihre
    Spitze gerade an einer Kante; mit nur den sechs Flaechennachbarn bliebe
    ein Teil davon stehen.

    **Leere Elemente verduennen den Mittelwert nicht.** Gemittelt wird nur
    ueber die materiellen Nachbarn. Sonst haette ein Element an der
    Bauteiloberflaeche einen kuenstlich niedrigen Wert, nur weil ringsum
    Luft ist -- und ausgerechnet an der Oberflaeche sitzen die
    Spannungsspitzen.
    """
    from scipy.ndimage import convolve

    feld = np.asarray(werte, dtype=np.float64)
    if feld.shape != (gitter.nel,):
        raise ValueError(
            f"Die Werte müssen die Form ({gitter.nel},) haben, angegeben ist {feld.shape}."
        )
    maske = (
        np.ones(gitter.nel, dtype=bool) if material is None else np.asarray(material, dtype=bool)
    )
    if maske.shape != (gitter.nel,):
        raise ValueError(
            f"Die Materialmaske muss die Form ({gitter.nel},) haben, angegeben ist {maske.shape}."
        )

    form = (gitter.nelz, gitter.nely, gitter.nelx)
    kern = np.ones((3, 3, 3), dtype=np.float64)
    summe = convolve((feld * maske).reshape(form), kern, mode="constant", cval=0.0)
    anzahl = convolve(maske.astype(np.float64).reshape(form), kern, mode="constant", cval=0.0)
    geglaettet = np.divide(summe, anzahl, out=np.zeros_like(summe), where=anzahl > 0.0)
    return (geglaettet.ravel() * maske).astype(np.float64)


@dataclass(frozen=True)
class Spitzenbefund:
    """Das Ergebnis der Auswertung nach der Vorschrift des Konzepts."""

    wert: float
    element: int
    ort_mm: tuple[float, float, float]
    anzahl_bewertet: int
    anzahl_ausgenommen: int

    def als_text(self) -> str:
        """Eine Zeile fuer den Bericht."""
        x, y, z = self.ort_mm
        return (
            f"Höchster geglätteter Wert {self.wert:.6g} in Element {self.element} "
            f"bei ({x:.2f}, {y:.2f}, {z:.2f}) mm; bewertet wurden "
            f"{self.anzahl_bewertet} Elemente, {self.anzahl_ausgenommen} lagen in der "
            "Lasteinleitungszone"
        )


def bewerte_spitzen(
    werte: np.ndarray,
    gitter: Gitter,
    material: np.ndarray,
    ausgenommen: np.ndarray,
) -> Spitzenbefund:
    """Wendet die Auswertevorschrift an: glaetten, ausnehmen, Maximum suchen.

    Args:
        werte: Der rohe Wert je Element -- in M6 der Versagensindex.
        gitter: Das Voxelgitter.
        material: Welche Elemente nach der Binarisierung Material tragen.
        ausgenommen: Die Lasteinleitungszone aus `lasteinleitungszone`.

    Raises:
        ValueError: wenn nach dem Ausnehmen kein Element uebrig bleibt. Dann
            laege das ganze Bauteil in der Lasteinleitungszone, und die
            Auswertung haette keinen Gegenstand.
    """
    maske = np.asarray(material, dtype=bool)
    aus = np.asarray(ausgenommen, dtype=bool)
    if aus.shape != (gitter.nel,):
        raise ValueError(
            f"Die Ausnahmemaske muss die Form ({gitter.nel},) haben, angegeben ist {aus.shape}."
        )
    geglaettet = glaette_elementwerte(werte, gitter, maske)

    bewertbar = maske & ~aus
    if not np.any(bewertbar):
        raise ValueError(
            "Nach dem Ausnehmen der Lasteinleitungszone bleibt kein Element zum Bewerten "
            "übrig. Das Bauteil ist zu klein gegenüber den Auswahlen, oder Lager und "
            "Last liegen zu dicht beieinander."
        )
    kandidaten = np.flatnonzero(bewertbar)
    bestes = kandidaten[int(np.argmax(geglaettet[kandidaten]))]
    mitte = gitter.elementmittelpunkte()[bestes]
    return Spitzenbefund(
        wert=float(geglaettet[bestes]),
        element=int(bestes),
        ort_mm=(float(mitte[0]), float(mitte[1]), float(mitte[2])),
        anzahl_bewertet=int(np.count_nonzero(bewertbar)),
        anzahl_ausgenommen=int(np.count_nonzero(maske & aus)),
    )
