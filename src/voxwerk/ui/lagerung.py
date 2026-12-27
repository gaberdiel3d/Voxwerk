# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was ein Lager festhält, in Worten: Vorwahlen und ein erklärender Satz (Nutzer, 27.12.2026).

Gespeichert werden weiter nur die gesperrten Richtungen (`LagerAngabe.richtungen`). Eine Vorwahl
ist ein Name für eine bestimmte Menge davon, keine eigene Art von Lager.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

import numpy as np

from voxwerk.fem.schraeg import BOLZEN_RICHTUNGEN

ACHSEN = ("x", "y", "z")
FEST, BOLZEN, GLEITEN, EIGENE = "fest", "bolzen", "gleiten", "eigene"

NAMEN = {
    FEST: "Fest verschraubt",
    BOLZEN: "Drehbar auf Bolzen",
    GLEITEN: "Gleitet auf der Fläche",
    EIGENE: "Eigene Richtungen",
}

KASTENTEXTE = {
    "x": "Bewegung in X",
    "y": "Bewegung in Y",
    "z": "Bewegung in Z",
    "radial": "Bewegung quer zum Bolzen",
    "axial": "Bewegung entlang des Bolzens",
    "tangential": "Drehung um den Bolzen",
}
"""Ein Haken heißt: Das Lager verhindert es."""

ACHSPARALLEL = 1e-6
"""So weit darf eine Normale von der CAD-Achse abweichen; schräge Flächen kann ein Lager mit
X, Y, Z nicht gleiten lassen."""


def gleitachse(auswahlen: Sequence) -> str | None:
    """Die CAD-Achse quer zu ebenen Flächen, wenn alle dieselbe haben; sonst `None`."""
    achsen = set()
    for a in auswahlen:
        if a.art != "ebene":
            return None
        n = np.abs(np.asarray(a.werte["normale"], dtype=float))
        n = n / np.linalg.norm(n)
        k = int(np.argmax(n))
        if np.delete(n, k).max() > ACHSPARALLEL:
            return None
        achsen.add(ACHSEN[k])
    return achsen.pop() if len(achsen) == 1 else None


def vorwahlen(bohrung: bool, achse: str | None) -> dict[str, tuple[str, ...]]:
    """Die passenden Vorwahlen mit ihren gesperrten Richtungen (`EIGENE` hat keine festen)."""
    wahl: dict[str, tuple[str, ...]] = {FEST: ACHSEN}
    if bohrung:
        wahl[BOLZEN] = ("radial", "axial")
    if achse is not None:
        wahl[GLEITEN] = (achse,)
    wahl[EIGENE] = ()
    return wahl


def vorwahl_von(richtungen: Collection[str], bohrung: bool, achse: str | None) -> str:
    """Welche Vorwahl zu gespeicherten Richtungen gehört."""
    for name, gesperrt in vorwahlen(bohrung, achse).items():
        if name != EIGENE and set(gesperrt) == set(richtungen):
            return name
    return EIGENE


def erklaerung(vorwahl: str, richtungen: Collection[str]) -> str:
    """Ein deutscher Satz, was das Lager zulässt und was nicht."""
    if vorwahl == FEST:
        return "Hält nach allen Seiten, nichts bewegt sich. Zum Beispiel eine feste Schraube."
    if vorwahl == BOLZEN:
        return (
            "Dreht sich frei um den Bolzen und kann nicht abrutschen. Zum Beispiel ein Gelenk. "
            "Der Bolzen drückt nur, er zieht nicht."
        )
    if vorwahl == GLEITEN:
        return (
            "Rutscht in der Fläche frei, hebt aber nicht ab und sinkt nicht ein. Braucht ein "
            "weiteres Lager, das das Rutschen verhindert."
        )
    if not richtungen:
        return "Noch nichts angehakt: Das Lager hält so nichts."
    if set(richtungen) & set(BOLZEN_RICHTUNGEN):
        return "Ein Haken verhindert die Bewegung. Gemessen an der Achse der Bohrung."
    return "Ein Haken verhindert die Bewegung. X, Y und Z sind die Achsen des CAD-Modells."
