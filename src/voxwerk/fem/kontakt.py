# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bolzenlager, Weg B: Der Bolzen hält radial nur, wo er auf die Wand drückt.

Weg A (`fem/schraeg.py`) hält die Wand einer Bohrung rundum radial, auch auf der Seite, von der
die Last wegzieht; dort zöge der Bolzen an der Wand. Ein echter Bolzen kann nur drücken.
Gemessen am U-Halter (`docs/arbeitsstand.md`, „Bolzenlager, Weg B: Vorabmessung“): Mit Weg A
zog die Wand an über der Hälfte der Knoten, und der mit Weg A optimierte Entwurf war mit Kontakt
um 25 % weicher.

**Modell (Signorini ohne Spiel und ohne Reibung, Bolzen starr).** Je Wandknoten n mit radialer
Sperre und Einheitsrichtung e_n nach außen (von der Achse weg):

    e_n · u_n >= 0          die Wand dringt nicht in den Bolzen ein,
    p_n = e_n · (K u - f)_n >= 0   der Bolzen drückt nur (Reaktion nach außen),
    p_n (e_n · u_n) = 0     Kraft nur, wo die Wand anliegt.

Axial und tangential bleiben, wie der Nutzer sie gewählt hat, beidseitig gesperrt (Schulter
bzw. Verdrehsicherung); einseitig ist nur radial.

**Lösung mit der aktiven Menge.** Die anliegenden Knoten sind radial gesperrt (Weg A auf dieser
Teilmenge), die übrigen frei. Nach einer Lösung wird nachgeführt: Wo der Bolzen zieht (p < 0),
löst sich die Wand; wo eine gelöste Wand in den Bolzen wandert (e · u < 0), liegt sie wieder an.
Ändert sich nichts mehr, sind alle drei Bedingungen erfüllt; weil die Aufgabe konvex ist (ein
quadratisches Programm mit linearen Ungleichungen), ist das dann **die** Lösung.

In der Optimierung wird je Iteration einmal nachgeführt (aus der Lösung der vorigen); die
Ableitung gilt bei fester Menge. Wo sich die Menge nicht mehr ändert, ist das die exakte
Ableitung der Kontaktaufgabe (strikte Komplementarität vorausgesetzt).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from voxwerk.fem.schraeg import Sperren, keine_sperren

KONTAKT_TOLERANZ = 1e-6
"""Relativer Anteil, ab dem eine Zugkraft (an der größten Druckkraft) oder ein Eindringen (an der
größten Verschiebung) als echt gilt. Darunter liegt das Rauschen des Lösers; ein Knoten, der
dort hin- und herspringt, ändert die Lösung nicht merklich."""

KONTAKT_HOECHSTSCHRITTE = 60
"""Höchstzahl der Lösungen, bis die Kontaktmenge stillsteht (gemessen am U-Halter 1,2 mm: 7 und
13). Wird sie erreicht, ist das ein Fehler mit Meldung, keine stille Näherung."""

KONTAKT_ZWISCHENTOLERANZ = 1e-4
"""CG-Toleranz für die Zwischenmengen des Bolzenkontakts (`loese_tetraeder_kontakt` am Netz,
`FEOperator._loese_mit_kontakt` am Voxelgitter).

Die Zwischenlösungen entscheiden nur, welche Wandknoten anliegen; das Ergebnis kommt aus einer
genauen Schlusslösung bei `ITERATIV_TOLERANZ` (`gleiche_aus`, `loese_grob`). Gemessen
am Netz des U-Halters 1,2 mm (gespeichert, 442.550 Tetraeder, 10 Mengen, 16.12.2026):

| Zwischenlösungen | Mengen wie genau | CG | Lösen gesamt | Auslastung |
|---|---|---|---|---|
| 1e-8 (bisher) | -- | 616 s | 1108 s | 1,0946468681408 |
| 1e-6 | alle 10 | 458 s | 995 s | 1,0946468681458 |
| 1e-4 | alle 10 | 313 s | 850 s | 1,0946468681411 |

Das Rauschen der groben Lösung (relativ 1e-4) liegt über `KONTAKT_TOLERANZ` (1e-6);
dass es dort keine Knoten falsch löst, ist am U-Halter gemessen, nicht allgemein gezeigt [A].
Wo doch, führt die genaue Schlusslösung genau weiter nach; das Ergebnis bleibt richtig, nur
die Zahl der Lösungen steigt.
"""

KONTAKT_STAFFEL = ((100, 1e-2), (20, 1e-3))
"""Gröbere Toleranz, solange viele Knoten kippen: (mehr als so viele, Toleranz); darunter gilt
`KONTAKT_ZWISCHENTOLERANZ`. Die erste Menge rechnet mit der gröbsten. Gemessen am Netz des U-Halters
1,2 mm (17.12.2026, p-Mehrgitter): ganzer Nachweis 283 auf 258 s, am Original 547 auf 500 s;
gleich viele Lösungen, Auslastung bis auf 6e-12 gleich. Die Stufen sind an diesem Bauteil
gewählt [A]."""


@dataclass(frozen=True)
class Bolzenkontakt:
    """Die Wandknoten der Bolzenlager mit ihrem vollen Projektor und der radialen Richtung.

    `voll` ist der Projektor aus Weg A (alle gewählten Richtungen). `radial` ist je Knoten die
    Einheitsrichtung nach außen, wo radial gewählt ist; sonst eine Nullzeile (dort bleibt die
    Sperre beidseitig). Knoten aufsteigend wie in `fem/schraeg.Sperren`.
    """

    knoten: np.ndarray
    voll: np.ndarray
    radial: np.ndarray
    einseitig: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        knoten = np.asarray(self.knoten, dtype=np.int64).ravel()
        voll = np.asarray(self.voll, dtype=np.float64)
        radial = np.asarray(self.radial, dtype=np.float64)
        if voll.shape != (knoten.size, 3, 3) or radial.shape != (knoten.size, 3):
            raise ValueError(
                f"Der Bolzenkontakt braucht je Knoten einen 3x3-Projektor und eine Richtung: "
                f"{knoten.size} Knoten, Projektoren {voll.shape}, Richtungen {radial.shape}."
            )
        if knoten.size > 1 and np.any(np.diff(knoten) <= 0):
            raise ValueError("Die Knoten des Bolzenkontakts müssen aufsteigend und einzeln sein.")
        laenge = np.linalg.norm(radial, axis=1)
        einseitig = laenge > 0.5
        if np.any(np.abs(laenge[einseitig] - 1.0) > 1e-9) or np.any(laenge[~einseitig] > 1e-12):
            raise ValueError("Die radiale Richtung ist je Knoten ein Einheitsvektor oder null.")
        # Radial muss im vollen Projektor gesperrt sein: Q e = e.
        if einseitig.any():
            qe = np.einsum("mij,mj->mi", voll[einseitig], radial[einseitig])
            if np.max(np.abs(qe - radial[einseitig])) > 1e-9:
                raise ValueError(
                    "Die radiale Richtung ist im Projektor des Knotens nicht gesperrt."
                )
        object.__setattr__(self, "knoten", knoten)
        object.__setattr__(self, "voll", voll)
        object.__setattr__(self, "radial", radial)
        object.__setattr__(self, "einseitig", einseitig)

    @property
    def hat_kontakt(self) -> bool:
        """Ob mindestens ein Knoten radial einseitig hält."""
        return bool(self.einseitig.any())

    def alle_anliegend(self) -> np.ndarray:
        """Der Anfang: alle Knoten liegen an (das ist Weg A)."""
        return np.ones(self.knoten.size, dtype=bool)

    def sperren(self, anliegend: np.ndarray) -> Sperren:
        """Die schrägen Sperren bei dieser Kontaktmenge.

        Ein gelöster Knoten verliert die radiale Richtung; sperrt er dann nichts mehr, fällt er
        heraus.
        """
        maske = np.asarray(anliegend, dtype=bool)
        if maske.shape != self.knoten.shape:
            raise ValueError(
                f"Die Kontaktmenge hat {maske.size} Einträge für {self.knoten.size} Knoten."
            )
        geloest = self.einseitig & ~maske
        q = self.voll.copy()
        if geloest.any():
            e = self.radial[geloest]
            q[geloest] -= np.einsum("mi,mj->mij", e, e)
        bleibt = np.trace(q, axis1=1, axis2=2) > 0.5
        if not bleibt.any():
            return keine_sperren()
        return self.knoten[bleibt], q[bleibt]


def knotenkraefte(operator, skalierung: np.ndarray, u: np.ndarray, knoten: np.ndarray):
    """(K u) an den Knoten `knoten`, Form (m, 3), mit K **ohne** Lager.

    Nur die Elemente um diese Knoten werden gerechnet; leere Elemente (`operator.aktiv`) tragen
    nichts. Das ist die Kraft, die das Bauteil an diesen Knoten aufnimmt; zieht man die Last ab,
    bleibt die Reaktion des Lagers.
    """
    s = np.asarray(skalierung, dtype=np.float64)
    if operator.aktiv is not None:
        s = np.where(operator.aktiv, s, 0.0)
    zuordnung = np.asarray(operator.dofzuordnung, dtype=np.int64)
    ziel = np.zeros(operator.ndof // 3, dtype=bool)
    ziel[knoten] = True
    elemente = np.flatnonzero(ziel[zuordnung[:, ::3] // 3].any(axis=1) & (s > 0))
    dofs = zuordnung[elemente]
    beitrag = s[elemente, None] * (np.asarray(u, dtype=np.float64)[dofs] @ operator.elementmatrix)
    gesamt = np.bincount(dofs.ravel(), weights=beitrag.ravel(), minlength=operator.ndof)
    return gesamt.reshape(-1, 3)[knoten]


@dataclass(frozen=True)
class Kontaktzustand:
    """Was eine Lösung über den Kontakt sagt: radiale Reaktion und Verschiebung je Knoten."""

    druck: np.ndarray
    """e · (K u - f) je Knoten in N; positiv drückt der Bolzen."""
    abstand: np.ndarray
    """e · u je Knoten in mm; negativ dränge die Wand in den Bolzen."""


def kontaktzustand(
    kontakt: Bolzenkontakt, operator, skalierung: np.ndarray, u: np.ndarray, f: np.ndarray
) -> Kontaktzustand:
    """Radiale Reaktion und radiale Verschiebung an den Wandknoten."""
    r = knotenkraefte(operator, skalierung, u, kontakt.knoten)
    r -= np.asarray(f, dtype=np.float64).reshape(-1, 3)[kontakt.knoten]
    un = np.asarray(u, dtype=np.float64).reshape(-1, 3)[kontakt.knoten]
    return Kontaktzustand(
        druck=np.einsum("mi,mi->m", r, kontakt.radial),
        abstand=np.einsum("mi,mi->m", un, kontakt.radial),
    )


def nachgefuehrt(
    kontakt: Bolzenkontakt,
    anliegend: np.ndarray,
    zustand: Kontaktzustand,
    verschiebung_gross: float,
    pruefe_lagerung: Callable[[Sperren], bool] | None = None,
) -> np.ndarray:
    """Die Kontaktmenge nach einer Lösung: lösen, wo der Bolzen zieht; anlegen, wo die Wand
    eindringt.

    Args:
        verschiebung_gross: Die größte Verschiebung der Lösung, Maßstab für das Eindringen.
        pruefe_lagerung: Gibt False, wenn die Sperren eine Starrkörperbewegung freilassen. Ließe
            das Lösen aller ziehenden Knoten das Bauteil frei, werden sie einzeln gelöst, der
            stärkste Zug zuerst, solange die Lagerung hält: Die Matrix bleibt regulär, und es
            geht trotzdem voran (an einer Kante, um die das Teil kippt, blieben sonst alle hängen).
    """
    alt = np.asarray(anliegend, dtype=bool)
    gross_druck = float(np.max(np.abs(zustand.druck), initial=0.0))
    zug = kontakt.einseitig & alt & (zustand.druck < -KONTAKT_TOLERANZ * gross_druck)
    eindringen = (
        kontakt.einseitig
        & ~alt
        & (zustand.abstand < -KONTAKT_TOLERANZ * max(verschiebung_gross, 1e-300))
    )
    neu = (alt & ~zug) | eindringen
    if zug.any() and pruefe_lagerung is not None and not pruefe_lagerung(kontakt.sperren(neu)):
        neu = alt | eindringen
        for knoten in np.flatnonzero(zug)[np.argsort(zustand.druck[zug], kind="stable")]:
            neu[knoten] = False
            if not pruefe_lagerung(kontakt.sperren(neu)):
                neu[knoten] = True
    return neu


@dataclass(frozen=True)
class Ausgleich:
    """Ergebnis von `gleiche_aus`: die stillstehende Kontaktmenge und die Lösung dazu."""

    anliegend: np.ndarray
    u: np.ndarray
    loesungen: int
    zug_rest: float = 0.0
    """Zug in N, den anliegende Knoten noch tragen, weil ihr Lösen das Bauteil frei beweglich
    machte (`nachgefuehrt`). Null heißt: Alle Kontaktbedingungen sind erfüllt. Sonst ist es
    die beste Lösung mit regulärer Matrix, und der Aufrufer meldet es."""


def zwischentoleranz(gekippt: int | None) -> float:
    """Die CG-Toleranz der nächsten Zwischenlösung nach der Zahl der zuletzt gekippten Knoten
    (None vor der ersten Lösung).

    Kippen noch Hunderte Knoten, entscheidet die grobe Verteilung des Drucks; erst nahe am
    Stillstand zählt der einzelne Knoten (`KONTAKT_STAFFEL`, dort die Messung).
    """
    if gekippt is None:
        return KONTAKT_STAFFEL[0][1]
    return next((tol for ab, tol in KONTAKT_STAFFEL if gekippt > ab), KONTAKT_ZWISCHENTOLERANZ)


def gleiche_aus(
    kontakt: Bolzenkontakt,
    loese: Callable[[np.ndarray, np.ndarray | None], tuple[np.ndarray, Kontaktzustand]],
    anliegend: np.ndarray | None = None,
    pruefe_lagerung: Callable[[Sperren], bool] | None = None,
    loese_grob: Callable[[np.ndarray, np.ndarray | None, float], tuple[np.ndarray, Kontaktzustand]]
    | None = None,
) -> Ausgleich:
    """Führt die Kontaktmenge nach, bis sie stillsteht.

    **Grobe Zwischenlösungen (16.12.2026).** Mit `loese_grob` wird nachgeführt, solange sich die
    Menge ändert; steht sie still, rechnet `loese` dieselbe Menge genau nach. Bleibt sie auch
    dann stehen, ist das das Ergebnis. Ändert die genaue Lösung die Menge doch, geht es nur noch
    genau weiter, wie ohne `loese_grob`. Das Ergebnis ist damit immer eine genaue Lösung, deren
    Menge stillsteht. Gemessen am U-Halter 1,2 mm (Nachweis am Netz, 10 Mengen,
    `KONTAKT_ZWISCHENTOLERANZ`): dieselben Mengen in jedem Schritt wie genau.

    Args:
        loese: (anliegend, Startvektor) -> (u, Kontaktzustand). Rechnet mit den Sperren
            `kontakt.sperren(anliegend)`.
        anliegend: Die Anfangsmenge; ohne Angabe alle (Weg A).
        loese_grob: (anliegend, Startvektor, Toleranz) -> wie `loese`, aber nur bis zu dieser
            Toleranz (`zwischentoleranz`), oder None.

    Returns:
        `Ausgleich.loesungen` zählt alle Lösungen, grobe und genaue.

    Raises:
        ValueError: wenn die Menge nach `KONTAKT_HOECHSTSCHRITTE` Lösungen nicht stillsteht oder
            eine schon genau gerechnete Menge wiederkehrt (sie pendelt).
    """
    menge = kontakt.alle_anliegend() if anliegend is None else np.asarray(anliegend, dtype=bool)
    gesehen: set[bytes] = set()
    u: np.ndarray | None = None
    gekippt: int | None = None
    grob = loese_grob is not None
    for schritt in range(1, KONTAKT_HOECHSTSCHRITTE + 1):
        gesehen.add(np.packbits(menge).tobytes())
        if grob:
            assert loese_grob is not None
            u, zustand = loese_grob(menge, u, zwischentoleranz(gekippt))
        else:
            u, zustand = loese(menge, u)
        neu = nachgefuehrt(
            kontakt, menge, zustand, float(np.max(np.abs(u), initial=0.0)), pruefe_lagerung
        )
        if np.array_equal(neu, menge):
            if grob:
                # Dieselbe Menge genau nachrechnen. Grob gesehene Mengen zählen ab hier nicht
                # mehr als Pendeln: Die genaue Lösung darf zu einer von ihnen zurückführen.
                grob = False
                gesehen.clear()
                continue
            gross = float(np.max(np.abs(zustand.druck), initial=0.0))
            zug = kontakt.einseitig & menge & (zustand.druck < -KONTAKT_TOLERANZ * gross)
            return Ausgleich(
                anliegend=menge, u=u, loesungen=schritt, zug_rest=float(-zustand.druck[zug].sum())
            )
        if np.packbits(neu).tobytes() in gesehen:
            if grob:
                # Kann das Rauschen der groben Lösung sein: genau weiter. Erst wenn auch die
                # genauen Lösungen eine Menge wiederholen, pendelt der Kontakt wirklich.
                grob = False
                gesehen.clear()
                menge = neu
                continue
            raise ValueError(
                "Der Kontakt am Bolzenlager kommt nicht zur Ruhe: Die Menge der anliegenden "
                f"Wandknoten pendelt (nach {schritt} Lösungen). Bitte die Lager prüfen."
            )
        gekippt = int(np.count_nonzero(neu != menge))
        menge = neu
    raise ValueError(
        f"Der Kontakt am Bolzenlager steht nach {KONTAKT_HOECHSTSCHRITTE} Lösungen noch nicht "
        "still. Bitte die Lager prüfen."
    )
