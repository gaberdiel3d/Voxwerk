# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Modellannahmen -- was die Rechnung voraussetzt.

Jede Rechnung setzt etwas voraus, und die Voraussetzungen entscheiden
mit über das Ergebnis. Ein Bericht, der nur Zahlen zeigt, lässt den
Leser glauben, sie seien voraussetzungslos.

**Der Anlass.** Eine Durchsicht von außen hielt am 24.10.2026 fest:
"Bis dahin sollten starre Lager und vereinfachte Lastverteilung im
Bericht als Annahmen sichtbar sein." Sie waren es nicht -- sie standen
im Merkzettel, den kein Nutzer liest.

**Mit Zahlen, wo es welche gibt.** "Die Lagerung ist starr" ist eine
Auskunft; "eine starre Wandung macht das Bauteil 36 % steifer" ist
eine Warnung. Die Zahlen stammen aus den eigenen Messungen des
Projekts und sind dort belegt.

Die Annahmen stehen **hier** und nicht zweimal, weil sie in zwei
Ansichten gehören: in die Prüfansicht vor dem Lauf, wo sie eine
Entscheidung beeinflussen können, und in den Bericht danach, wo sie
das Ergebnis einordnen.
"""

from __future__ import annotations

ANNAHMEN: tuple[tuple[str, str, str], ...] = (
    (
        "Lagerung",
        "starr (Standard: alle drei Richtungen)",
        "Die Knoten der Lagerauswahl sind standardmäßig in x, y und z gesperrt; "
        "je Lager lassen sich einzelne Richtungen wählen, und ein Federlager "
        "gibt elastisch nach. Gemessen an "
        "einem Testteil: Eine starre Wandung macht das Bauteil 36 % steifer als "
        "die nachgiebige Vergleichsrechnung und zeigt am Lager ein Fünftel der "
        "Beanspruchung. Eine Schraube oder ein Bolzen stützt in Wirklichkeit "
        "weicher ab.",
    ),
    (
        "Lasteinleitung",
        "verteilte Knotenkräfte",
        "Die Last liegt gleichmäßig auf den Knoten der markierten Fläche, nicht "
        "als Punktlast. Für Zylinderauswahlen gibt es wahlweise die "
        "Bolzenpressung.",
    ),
    (
        # Nicht "Werkstoff": So heisst im Werkstoffabschnitt schon die
        # Zeile mit dem Profilnamen, und zwei Zeilen gleichen Namens im
        # selben Bericht sind nicht auseinanderzuhalten.
        "Werkstoffmodell",
        "homogen, transversal isotrop",
        "Bahnen, Wände und Füllung sind nicht abgebildet (Konzept, Version 1). "
        "Die Kennwerte gelten für die Druckeinstellungen, mit denen sie gemessen "
        "wurden -- das Probenprofil im Werkstoffabschnitt sagt, welche das sind.",
    ),
    (
        "Versagenskriterium",
        "fünf Moden, einzeln bewertet",
        "Bewertet wird die größte Auslastung unter den fünf Moden. Eine "
        "Wechselwirkung zwischen Normalspannung und Schub wird dabei nicht "
        "angesetzt; der Bericht weist sie getrennt aus.",
    ),
    (
        "Nachweis",
        "fertiges Netz, dazu das Voxelmodell",
        "Entschieden wird am fertigen Netz, denn das wird gedruckt: ein unabhängiges "
        "Tetraedernetz des geglätteten, geschnittenen Bauteils -- andere Diskretisierung "
        "und andere Geometrie als die Optimierung, aber dieselbe Festigkeitsformel und "
        "derselbe Werkstoff. Seine Auswertevorschrift ist nicht geeicht -- die Zahlen aus "
        "dem Nachweis tragen diesen Hinweis. Ohne Nachweis am Netz entscheidet das "
        "binarisierte Voxelmodell; sonst ist es ein Zwischenwert.",
    ),
)
"""Was die Rechnung voraussetzt, als Name, Kurzfassung und Begründung."""

ANNAHMEN_ISOTROP: tuple[tuple[str, str, str], ...] = tuple(
    {
        "Werkstoffmodell": (
            "Werkstoffmodell",
            "homogen, isotrop, linear elastisch",
            "Eine Streckgrenze und ein Elastizitätsmodul gelten in allen Richtungen und für das "
            "ganze Bauteil. Gussporosität, Eigenspannungen und Verfestigung sind nicht abgebildet.",
        ),
        "Versagenskriterium": (
            "Versagenskriterium",
            "von Mises, eine Mode",
            "Bewertet wird die Vergleichsspannung nach von Mises gegen die Streckgrenze, geteilt "
            "durch den Sicherheitsfaktor. Das Kriterium passt für duktile Werkstoffe (Stahl, "
            "Aluminium); für spröde Werkstoffe (Guss) ist es nicht geeignet.",
        ),
    }.get(name, (name, wert, anmerkung))
    for name, wert, anmerkung in ANNAHMEN
)
"""Dieselben Annahmen für den isotropen Modus: Werkstoffmodell und Kriterium ausgetauscht."""


def annahmen_in_bericht(bericht, isotrop: bool = False) -> None:
    """Hängt den Abschnitt "Modellannahmen" an einen Bericht (im isotropen Modus ohne FDM-Teile)."""
    from voxwerk.report.bericht import Zeile

    abschnitt = bericht.abschnitt("Modellannahmen")
    abschnitt.hinweis = (
        "Was die Rechnung voraussetzt. Diese Annahmen wirken auf jedes Ergebnis "
        "und stehen deshalb bei jedem."
    )
    for name, wert, anmerkung in ANNAHMEN_ISOTROP if isotrop else ANNAHMEN:
        abschnitt.zeilen.append(Zeile(name, wert, anmerkung))
