# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Datenmodell der Aufgabe: Gitter, Zonen, Lager, Lastfaelle, Drucker, Ziel.

Konzept, "Code-Architektur": "`Problem`: unveraenderlich und validiert; Bauraum,
Zonen, Lasten, Lager, Material und Drucker im Druckkoordinatensystem und in
internen Einheiten. Hier bricht der Lauf ab, wenn Angaben widersprüchlich sind."

Alle Groessen in internen Einheiten: mm, t, s, N, MPa.

Zur Benennung: Das Konzept skizziert die Schnittstellen mit englischen Namen
(`Problem`, `GridSpec`, `Zones`, ...) und erlaubt ausdruecklich, Namen mit
Begruendung zu aendern. Hier stehen deutsche Namen, weil Dokumentation,
Kommentare und die vom Konzept verlangten Fehlermeldungen ohnehin deutsch sind
und ein Gemisch schlechter lesbar waere. Die Zuordnung steht in
docs/benennung.md.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

from voxwerk.core.bewegung import Kraftgrenze
from voxwerk.core.frequenz import Frequenzbereich, Punktmasse
from voxwerk.material import Werkstoffprofil

# Grenzen fuer die Gewichtsreduktion, wie im Konzept festgelegt
# ("Prozent zwischen 5 und 95 (wie im Solid-Edge-Dialog)").
REDUKTION_MIN_PROZENT = 5.0
REDUKTION_MAX_PROZENT = 95.0


def _festschreiben(feld: np.ndarray) -> np.ndarray:
    """Legt eine unveraenderliche Kopie an.

    Ein eingefrorener Datensatz, der ein veraenderbares Feld haelt, ist nur
    halb eingefroren. Die Kopie schuetzt ausserdem davor, dass der Aufrufer
    sein eigenes Feld spaeter aendert und damit die Aufgabe still verschiebt.
    """
    kopie = np.array(feld, copy=True)
    kopie.flags.writeable = False
    return kopie


Indizes = int | Sequence[int] | np.ndarray
"""Ein Index oder viele -- die Gitterfunktionen rechnen mit beidem.

`knotennummer(0, 0, 0)` und `knotennummer(spalte_i, spalte_j, spalte_k)`
sind beide gewollt; `np.asarray` macht daraus dasselbe.
"""


@dataclass(frozen=True)
class Gitter:
    """Regelmaessiges Voxelgitter im Druckkoordinatensystem.

    Nummerierung (verbindlich, identisch zu pyMOTO): x am schnellsten, dann y,
    dann z. Freiheitsgrad = 3 * Knoten + Richtung.
    """

    nelx: int
    nely: int
    nelz: int
    h_mm: float
    ursprung_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        for name, wert in (("nelx", self.nelx), ("nely", self.nely), ("nelz", self.nelz)):
            if not isinstance(wert, int | np.integer) or wert < 1:
                raise ValueError(
                    f"Die Elementzahl {name} muss eine ganze Zahl von mindestens 1 sein, "
                    f"angegeben ist {wert}."
                )
        if not math.isfinite(self.h_mm) or self.h_mm <= 0.0:
            raise ValueError(
                f"Die Voxelgröße h muss eine positive Zahl sein, angegeben ist {self.h_mm}."
            )
        if len(self.ursprung_mm) != 3 or not all(math.isfinite(w) for w in self.ursprung_mm):
            raise ValueError(
                f"Der Ursprung muss aus drei endlichen Zahlen bestehen, angegeben ist "
                f"{self.ursprung_mm}."
            )

    @property
    def abmessungen(self) -> tuple[int, int, int]:
        """Elementzahlen in x, y, z."""
        return (self.nelx, self.nely, self.nelz)

    @property
    def nel(self) -> int:
        """Zahl der Elemente."""
        return self.nelx * self.nely * self.nelz

    @property
    def nknoten(self) -> int:
        """Zahl der Knoten."""
        return (self.nelx + 1) * (self.nely + 1) * (self.nelz + 1)

    @property
    def ndof(self) -> int:
        """Zahl der Freiheitsgrade."""
        return 3 * self.nknoten

    @property
    def elementvolumen_mm3(self) -> float:
        """Volumen eines Elements."""
        return self.h_mm**3

    def knotennummer(self, i: Indizes, j: Indizes, k: Indizes) -> np.ndarray:
        """Knotennummer aus den Gitterindizes. x am schnellsten, dann y, dann z."""
        i, j, k = np.asarray(i), np.asarray(j), np.asarray(k)
        return i + (self.nelx + 1) * (j + (self.nely + 1) * k)

    def elementnummer(self, i: Indizes, j: Indizes, k: Indizes) -> np.ndarray:
        """Elementnummer aus den Gitterindizes. x am schnellsten, dann y, dann z."""
        i, j, k = np.asarray(i), np.asarray(j), np.asarray(k)
        return i + self.nelx * (j + self.nely * k)

    def freiheitsgrade(self, knoten: Indizes) -> np.ndarray:
        """Die drei Freiheitsgrade je Knoten: 3 * Knoten + Richtung."""
        knoten = np.atleast_1d(np.asarray(knoten)).ravel()
        return (np.repeat(knoten * 3, 3) + np.tile([0, 1, 2], knoten.size)).astype(np.int64)

    def elementindizes(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Gitterindizes (i, j, k) je Element, jeweils der Laenge nel."""
        k, j, i = np.meshgrid(
            np.arange(self.nelz), np.arange(self.nely), np.arange(self.nelx), indexing="ij"
        )
        return i.ravel(), j.ravel(), k.ravel()

    def elementmittelpunkte(self) -> np.ndarray:
        """Koordinaten der Elementmittelpunkte, Form (nel, 3), in mm."""
        i, j, k = self.elementindizes()
        return np.stack(
            [
                self.ursprung_mm[0] + (i + 0.5) * self.h_mm,
                self.ursprung_mm[1] + (j + 0.5) * self.h_mm,
                self.ursprung_mm[2] + (k + 0.5) * self.h_mm,
            ],
            axis=1,
        )

    def elementknoten(self) -> np.ndarray:
        """Die acht Knoten je Element, Form (nel, 8).

        Reihenfolge der lokalen Knoten wie im Element: x am schnellsten, dann
        y, dann z -- identisch zu pyMOTO.
        """
        i, j, k = self.elementindizes()
        versatz = (
            (0, 0, 0),
            (1, 0, 0),
            (0, 1, 0),
            (1, 1, 0),
            (0, 0, 1),
            (1, 0, 1),
            (0, 1, 1),
            (1, 1, 1),
        )
        return np.stack(
            [self.knotennummer(i + di, j + dj, k + dk) for di, dj, dk in versatz], axis=1
        )

    def materielle_knoten(self, materiell: np.ndarray) -> np.ndarray:
        """Boolesche Maske (nknoten,): Knoten, die an einem materiellen Element haengen.

        Konzept, "Voxelisierung und Auswahlobjekte": Flaechenauswahlen nehmen
        "die Knoten materieller Elemente (fest oder aktiv)". Knoten, die nur an
        leeren Elementen haengen, duerfen keine Last und kein Lager bekommen --
        dort wuerde die Kraft ins Nichts greifen.
        """
        maske = np.asarray(materiell, dtype=bool)
        if maske.shape != (self.nel,):
            raise ValueError(
                f"Die Maske muss die Form ({self.nel},) haben, angegeben ist {maske.shape}."
            )
        knoten = np.zeros(self.nknoten, dtype=bool)
        knoten[self.elementknoten()[maske].ravel()] = True
        return knoten

    def knotenkoordinaten(self) -> np.ndarray:
        """Koordinaten aller Knoten, Form (nknoten, 3), in mm."""
        k, j, i = np.meshgrid(
            np.arange(self.nelz + 1),
            np.arange(self.nely + 1),
            np.arange(self.nelx + 1),
            indexing="ij",
        )
        return np.stack(
            [
                self.ursprung_mm[0] + i.ravel() * self.h_mm,
                self.ursprung_mm[1] + j.ravel() * self.h_mm,
                self.ursprung_mm[2] + k.ravel() * self.h_mm,
            ],
            axis=1,
        )


@dataclass(frozen=True)
class Zonen:
    """Elementklassen: aktiv, fest (geschuetzt) und leer.

    Konzept, "Konventionen (verbindlich)": "aktiv = Entwurfsvariable.
    fest (geschuetzt) = bleibt im FE-Modell mit Dichte 1, ist keine Variable,
    zaehlt nicht zum Volumen und nicht zum Filter. leer = Dichte 0, keine
    Variable."

    Die drei Masken muessen sich ausschliessen und zusammen alle Elemente
    abdecken; sonst waere die Klasse eines Elements nicht festgelegt.
    """

    aktiv: np.ndarray
    fest: np.ndarray
    leer: np.ndarray

    def __post_init__(self) -> None:
        masken = {"aktiv": self.aktiv, "fest": self.fest, "leer": self.leer}
        for name, maske in masken.items():
            feld = np.asarray(maske)
            if feld.dtype != bool:
                raise ValueError(
                    f"Die Zonenmaske '{name}' muss ein boolesches Feld sein, "
                    f"angegeben ist {feld.dtype}."
                )
            if feld.ndim != 1:
                raise ValueError(
                    f"Die Zonenmaske '{name}' muss eindimensional sein (ein Wert je Element), "
                    f"angegeben ist die Form {feld.shape}."
                )
        laengen = {name: np.asarray(m).size for name, m in masken.items()}
        if len(set(laengen.values())) != 1:
            raise ValueError(f"Die Zonenmasken haben verschiedene Längen: {laengen}.")

        ueberschneidung = (
            (self.aktiv & self.fest) | (self.aktiv & self.leer) | (self.fest & self.leer)
        )
        if np.any(ueberschneidung):
            raise ValueError(
                f"{int(np.count_nonzero(ueberschneidung))} Elemente gehören zu mehr als einer "
                "Zone. Aktiv, fest und leer müssen sich ausschließen."
            )
        ohne_zone = ~(self.aktiv | self.fest | self.leer)
        if np.any(ohne_zone):
            raise ValueError(
                f"{int(np.count_nonzero(ohne_zone))} Elemente gehören zu keiner Zone. "
                "Jedes Element muss aktiv, fest oder leer sein."
            )
        if not np.any(self.aktiv):
            raise ValueError(
                "Kein Element ist aktiv. Dann gibt es nichts zu optimieren -- prüfe die "
                "geschützten Bereiche und den Entwurfsraum."
            )

        for name in ("aktiv", "fest", "leer"):
            object.__setattr__(self, name, _festschreiben(getattr(self, name)))

    @property
    def nel(self) -> int:
        """Zahl der Elemente."""
        return int(self.aktiv.size)

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return int(np.count_nonzero(self.aktiv))

    @property
    def materiell(self) -> np.ndarray:
        """Elemente, die Material tragen koennen: aktiv oder fest.

        Konzept, "Voxelisierung und Auswahlobjekte": Flaechenauswahlen nehmen
        "die Knoten materieller Elemente (fest oder aktiv)".
        """
        return self.aktiv | self.fest

    def volle_dichte(self, x: np.ndarray) -> np.ndarray:
        """Streut die Entwurfsvariablen in das volle Dichtefeld: fest = 1, leer = 0."""
        x = np.asarray(x, dtype=np.float64)
        if x.size != self.n_aktiv:
            raise ValueError(
                f"Es wurden {x.size} Entwurfsvariablen übergeben, erwartet werden "
                f"{self.n_aktiv} (eine je aktivem Element)."
            )
        rho = np.zeros(self.nel, dtype=np.float64)
        rho[self.aktiv] = x
        rho[self.fest] = 1.0
        return rho


def gegenname(ursprung: int) -> str:
    """Der Name des Gegenlastfalls zu Lastfall `ursprung`."""
    return f"{ursprung} (Gegenrichtung)"


@dataclass(frozen=True)
class Lastfall:
    """Ein Lastfall: Kraftvektor ueber alle Freiheitsgrade, dazu ein Gewicht.

    Konzept: "Mehrere Lastfaelle: gewichtete Summe der Nachgiebigkeiten
    Summe w_k c_k ... Alle Gewichte w_k sind 1; sie sind in Version 1 nicht
    einstellbar."
    """

    nummer: int
    kraft_N: np.ndarray
    gewicht: float = 1.0
    einleitung_N: np.ndarray | None = None
    """Nur die Lasten an Auswahlen (ohne Volumenlasten wie Fliehkraft und Schwerkraft).

    Daraus folgen die Angriffsknoten (Lasteinleitungszone, Lastschutz). Ohne Angabe gelten alle
    Knoten mit Kraft. Eine Volumenlast trifft jeden Knoten und gehört nicht in die Zone."""
    volumenlast: Any = None
    """Die Volumenlasten (Fliehkraft, Schwerkraft) als dünnbesetzte Matrix V, Form (ndof, nel).

    Spalte e ist die Last von Element e bei Dichte eins; die Last bei der Dichte rho ist
    `einleitung_N + V rho` (`kraft_bei`). `kraft_N` ist die Last des vollen Entwurfsraums, also bei
    rho = 1."""
    gegen_zu: int | None = None
    """Bei einem Gegenlastfall (Last in beide Richtungen) die Nummer des ursprünglichen."""
    stellung_zu: int | None = None
    """Bei einer Stellung einer Kraft mit Drehbereich die Nummer des angelegten Lastfalls; bei der
    ersten ist es die eigene."""
    bezeichnung: str = ""
    """Der Name in Meldungen, wenn die Nummer allein nichts sagt (`1 (30°)`)."""

    def __post_init__(self) -> None:
        if not isinstance(self.nummer, int | np.integer) or self.nummer < 1:
            raise ValueError(
                f"Die Lastfallnummer muss eine ganze Zahl ab 1 sein, angegeben ist {self.nummer}."
            )
        kraft = np.asarray(self.kraft_N, dtype=np.float64)
        if kraft.ndim != 1:
            raise ValueError(
                f"Der Kraftvektor muss eindimensional sein (ein Wert je Freiheitsgrad), "
                f"angegeben ist die Form {kraft.shape}."
            )
        if not np.all(np.isfinite(kraft)):
            raise ValueError(
                f"Der Kraftvektor von Lastfall {self.nummer} enthält einen nicht endlichen Wert."
            )
        if not np.any(kraft):
            raise ValueError(
                f"Lastfall {self.nummer} hat einen Kraftvektor aus lauter Nullen. "
                "Ein Lastfall ohne Last ergibt keine Rechnung."
            )
        if not math.isfinite(self.gewicht) or self.gewicht <= 0.0:
            raise ValueError(
                f"Das Gewicht von Lastfall {self.nummer} muss positiv sein, angegeben ist "
                f"{self.gewicht}."
            )
        object.__setattr__(self, "kraft_N", _festschreiben(kraft))
        if self.einleitung_N is not None:
            einleitung = np.asarray(self.einleitung_N, dtype=np.float64)
            if einleitung.shape != kraft.shape:
                raise ValueError(
                    f"Die Einleitung von Lastfall {self.nummer} hat die Form {einleitung.shape}, "
                    f"der Kraftvektor {kraft.shape}."
                )
            object.__setattr__(self, "einleitung_N", _festschreiben(einleitung))
        if self.volumenlast is not None:
            if self.einleitung_N is None:
                raise ValueError(
                    f"Lastfall {self.nummer} hat eine Volumenlast, aber keine Einleitung "
                    "(`einleitung_N`); die Last bei anderer Dichte ließe sich nicht bilden."
                )
            if self.volumenlast.shape[0] != kraft.size:
                raise ValueError(
                    f"Die Volumenlast von Lastfall {self.nummer} hat {self.volumenlast.shape[0]} "
                    f"Zeilen, der Kraftvektor {kraft.size} Einträge."
                )

    def kraft_bei(self, dichte: np.ndarray) -> np.ndarray:
        """Die Last bei der Dichte `dichte` (Form (nel,)): `einleitung_N + V rho`.

        Ohne Volumenlast ist das `kraft_N`, unabhängig von der Dichte. Knoten, an denen im Entwurf
        kein Material steht, tragen keine Volumenlast.
        """
        if self.volumenlast is None:
            return self.kraft_N
        rho = np.asarray(dichte, dtype=np.float64).ravel()
        if rho.size != self.volumenlast.shape[1]:
            raise ValueError(
                f"Die Dichte braucht {self.volumenlast.shape[1]} Werte (ein Wert je Element), "
                f"angegeben sind {rho.size}."
            )
        return np.asarray(self.einleitung_N + self.volumenlast @ rho)

    @property
    def last_an_auswahlen(self) -> np.ndarray:
        """Die Last an Auswahlen ohne Volumenlast (bei Dichte unabhängig); sonst `kraft_N`."""
        return self.kraft_N if self.einleitung_N is None else self.einleitung_N

    @property
    def angriffsknoten(self) -> np.ndarray:
        """Die Knoten, an denen eine Last an einer Auswahl angreift (aufsteigend, int64)."""
        quelle = self.kraft_N if self.einleitung_N is None else self.einleitung_N
        return np.unique(np.flatnonzero(quelle) // 3).astype(np.int64)

    @property
    def ndof(self) -> int:
        """Zahl der Freiheitsgrade."""
        return int(self.kraft_N.size)


# Konzept, "Pruefungen vor dem Rechnen": "Der Mindestdurchmesser in der
# XY-Ebene und die Voxelgroesse muessen zusammenpassen; als Faustregel gilt
# die dreifache Elementkante [A]." Die Rechenuntergrenze ist
# d_rechnen = VOXELTEILER * Voxelkante -- die einzige Stelle dieser Regel; die
# Oberflaeche rechnet daraus die obere Grenze ihres Voxelschiebers.
VOXELTEILER = 3.0

# docs/archiv/vorschlag_wandbreite.md: "Die Wandzahl 1 wird abgelehnt: Eine einzelne
# Linie je Seite ist ein Strich, der kaum traegt."
WANDZAHL_MIN = 2

_GLEICHSTAND = 1e-9


def mindestdicke_aus_wand(wandzahl: int, wandbreite_mm: float) -> float:
    """d_druck = 2 * Wandzahl * Wandbreite (Umrisslinien je Seite eines Stegs)."""
    if isinstance(wandzahl, bool) or not isinstance(wandzahl, int):
        raise ValueError(f"Die Wandzahl muss eine ganze Zahl sein, angegeben ist {wandzahl!r}.")
    if wandzahl < WANDZAHL_MIN:
        raise ValueError(
            f"Die Wandzahl muss mindestens {WANDZAHL_MIN} sein, angegeben ist {wandzahl}"
            + (" (ein Strich trägt kaum)." if wandzahl == 1 else ".")
        )
    if not math.isfinite(wandbreite_mm) or wandbreite_mm <= 0.0:
        raise ValueError(f"Die Wandbreite muss positiv sein, angegeben ist {wandbreite_mm}.")
    return 2.0 * wandzahl * wandbreite_mm


@dataclass(frozen=True)
class WirksamerMindestdurchmesser:
    """Der Wert, mit dem die Optimierung rechnet, und woher er stammt."""

    wert: float
    bindet: Literal["druck", "rechnen", "aus"]
    """"aus": Der Haken Mindestdicke ist aus, es gibt keine Forderung; es gilt d_rechnen."""
    d_druck: float | None
    """`None` genau dann, wenn `bindet == "aus"`."""
    d_rechnen: float


def wirksamer_mindestdurchmesser(d_druck: float | None, h_mm: float) -> WirksamerMindestdurchmesser:
    """Der groessere von d_druck und d_rechnen = VOXELTEILER * Voxelkante.

    Bei Gleichstand (innerhalb 1e-9 relativ) bindet die Druckbarkeit. `d_druck = None` heißt:
    Der Haken Mindestdicke ist aus (`DruckerVorgaben.geforderter_mindestdurchmesser_mm`); dann
    gilt d_rechnen, der kleinste Durchmesser, den das Gitter trägt. Die **einzige** Stelle
    dieser Regel; Filterradius, Hinweise, Bericht und Prüfansicht fragen hier.
    """
    if not math.isfinite(h_mm) or h_mm <= 0.0:
        raise ValueError(f"Die Voxelgröße muss positiv sein, angegeben ist {h_mm}.")
    d_rechnen = VOXELTEILER * h_mm
    if d_druck is None:
        return WirksamerMindestdurchmesser(d_rechnen, "aus", None, d_rechnen)
    if not math.isfinite(d_druck) or d_druck <= 0.0:
        raise ValueError(f"Der Mindestdurchmesser muss positiv sein, angegeben ist {d_druck}.")
    if d_rechnen > d_druck * (1.0 + _GLEICHSTAND):
        return WirksamerMindestdurchmesser(d_rechnen, "rechnen", d_druck, d_rechnen)
    return WirksamerMindestdurchmesser(d_druck, "druck", d_druck, d_rechnen)


def herkunft_mindestdicke(wandzahl: int | None, wandbreite_mm: float | None) -> str:
    """Woraus d_druck stammt, als kurzer Text fuer Bericht und Konsole."""
    if wandzahl is not None and wandbreite_mm is not None:
        return f"{wandzahl} Wände je Seite x {wandbreite_mm:.3g} mm Wandbreite"
    return "direkt eingegeben (min_durchmesser_xy_mm)"


def rechenhinweis(d_druck: float | None, h_mm: float) -> str | None:
    """Der Hinweis, wenn die Rechenuntergrenze bindet, sonst `None`.

    Die **einzige** Fassung dieses Satzes (Lektion 27): Konfiguration,
    Pruefansicht und Aufgabe benutzen sie. Vorgeschlagen wird die empfohlene Voxelkante
    d / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER, nicht d / VOXELTEILER: bei dieser gälte d zwar
    auch, aber es folgte gleich der Knappheitshinweis. Bei Haken aus (`d_druck = None`) gibt es
    keine Forderung, die das Gitter verfehlen könnte: kein Hinweis.
    """
    w = wirksamer_mindestdurchmesser(d_druck, h_mm)
    if w.bindet != "rechnen" or d_druck is None:
        return None
    return (
        f"Die Druckbarkeit verlangt {d_druck:.3g} mm, das Gitter löst erst "
        f"{w.d_rechnen:.3g} mm auf; es gilt {w.d_rechnen:.3g} mm. "
        f"Mit Voxelkante {d_druck / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER:.3g} mm "
        f"gälte {d_druck:.3g} mm."
    )


EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER = 4.0
"""Gemessen (x achse test, 35 %): bei 3 Voxeln je Mindestdurchmesser 0,45 % der Fläche zu dünn,
bei 4 Voxeln 0,01 %. Hinweisgrenze (`knappheitshinweis`), empfohlene Voxelkante d / 4
(`ui.eingabe.groesste_voxelgroesse_mm`, Startwert eines neuen Entwurfs, Vorschlag in
`rechenhinweis`); gerechnet wird mit dem Wert des Nutzers, die Rechenuntergrenze bleibt
`VOXELTEILER`.

Einschränkung: je Voxelkante nur ein Lauf an einem Bauteil. Dass die Grenze 4 allgemein trägt,
ist eine Annahme [A] (docs/arbeitsstand.md, "Entscheidung zur Voxelkante: nur ein Hinweis")."""


def knappheitshinweis(d_druck: float | None, h_mm: float) -> str | None:
    """Der Hinweis, wenn der Mindestdurchmesser nur knapp aufgelöst ist, sonst `None`.

    Gilt nur, wenn die Druckbarkeit bindet (sonst erklärt `rechenhinweis` schon, dass mit dem
    größeren Wert gerechnet wird; bei Haken aus, `d_druck = None`, gibt es keine Forderung).
    Der Wert des Nutzers bleibt unverändert.
    """
    w = wirksamer_mindestdurchmesser(d_druck, h_mm)
    if w.bindet != "druck" or d_druck is None:
        return None
    voxel = d_druck / h_mm
    if voxel >= EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER * (1.0 - _GLEICHSTAND):
        return None
    empfohlen = d_druck / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER
    # Nur die Anzeige: auf Hundertstel abrunden, damit z. B. 3,997 nicht als "4" erscheint.
    # Das kleine Plus fängt Gleitkommareste ab (2,3 * 100 = 229,99...); es kann die Anzeige
    # nicht auf 4 heben, weil der Hinweis ab 4 * (1 - 1e-9) Voxeln gar nicht erscheint.
    angezeigt = math.floor(voxel * 100.0 + 1e-9) / 100.0
    return (
        f"Der Mindestdurchmesser {d_druck:.3g} mm umfasst nur {angezeigt:g} Voxel. Bei weniger "
        f"als {EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER:.0f} Voxeln können einzelne Streben knapp "
        f"unter dem Mindestdurchmesser ausfallen. Mit Voxelkante {empfohlen:.3g} mm oder feiner "
        "ist das selten. Der eingestellte Wert bleibt unverändert."
    )


STUETZMODI = {
    "ohne": "Ohne Stützen",
    "minimieren": "Möglichst wenig Stützen",
    "unbeschraenkt": "Stützbedarf unbeschränkt",
}


@dataclass(frozen=True)
class DruckerVorgaben:
    """Die Druckeingaben des Nutzers.

    Der Ueberhangwinkel wird von der Senkrechten gemessen: 0 Grad ist eine
    senkrechte Wand, 90 Grad eine waagerechte Flaeche.
    """

    schichthoehe_mm: float
    ueberhangwinkel_grad: float
    bruecken_laenge_mm: float
    min_durchmesser_xy_mm: float
    wandzahl: int | None = None
    wandbreite_mm: float | None = None
    """`wandzahl` und `wandbreite_mm` sind nur die **Herkunft** von
    `min_durchmesser_xy_mm` (fuer Bericht und Rueckschreiben). `None` heißt:
    nicht angegeben, der Durchmesser wurde direkt eingegeben. Gerechnet wird
    allein mit `min_durchmesser_xy_mm`."""
    bruecke_aktiv: bool = True
    support_aktiv: bool = True
    """Die Haken. Tabelle (Konzept, "Haken Brücke/Support"): Support aus =
    Überhangfilter entfällt, das Brückenfeld hat dann keine Wirkung;
    Brücke aus = die Brückenprüfung am Netz lässt keine Brücke zu (Länge 0). Die
    Optimierung kennt seit 30.11.2026 keinen Brückenterm mehr; beide Haken ändern am Filter
    nur über Support etwas."""
    haken_fehlten: bool = False
    """Herkunft: Die Datei hatte die Haken nicht, beide gelten als an (Hinweis)."""
    mindestdicke_aktiv: bool = True
    """Der Haken Mindestdicke (Nutzer, 14.11.2026). Aus = keine Forderung: Der Dichtefilter
    rechnet mit der Rechenuntergrenze (`wirksamer_mindestdurchmesser(None, h)`), die Messung
    "zu dünn" und die Hinweise zur Mindestdicke entfallen. `min_durchmesser_xy_mm` darf dann 0
    sein (nicht angegeben); ein positiver Wert bleibt für das Wiedereinschalten stehen, zählt
    aber nicht."""
    mindestdicke_haken_fehlte: bool = False
    """Herkunft: Die Datei hatte den Haken Mindestdicke nicht, er gilt als an (Hinweis)."""
    isotrop: bool = False
    """Isotroper Modus (15.11.2026): kein Druckverfahren. Überhang, Brücke und Schichten
    entfallen, das Mindestmaß gilt in allen drei Achsen (siehe `ohne_druck`)."""
    stuetzmodus: str | None = None
    """None bewahrt die Bedeutung der Haken aus älteren Dateien."""

    @classmethod
    def ohne_druck(cls, voxelgroesse_mm: float) -> DruckerVorgaben:
        """Die neutralen Vorgaben des isotropen Modus.

        Kein Überhangfilter (`support_aktiv` aus), keine Brücke, Überhangwinkel 90 Grad, **keine
        Mindestdicke** (`mindestdicke_aktiv` aus, kein Wert): Im isotropen Modus gibt es keine
        Fertigungsfilter und keine Mindestgrößen, die der Nutzer sieht oder einstellt (Nutzer,
        22.11.2026). Der Dichtefilter der Kette bleibt dort als reine Numerik (siehe
        `design.stufen.filterradien`). Die Schichthöhe ist die Voxelkante, damit die Warnung
        „Voxel dünner als Schicht“ nicht anspringt.
        """
        return cls(
            schichthoehe_mm=voxelgroesse_mm,
            ueberhangwinkel_grad=90.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=0.0,
            bruecke_aktiv=False,
            support_aktiv=False,
            mindestdicke_aktiv=False,
            isotrop=True,
        )

    @property
    def geforderter_mindestdurchmesser_mm(self) -> float | None:
        """Die Forderung des Nutzers an die Mindestdicke; `None` bei Haken aus.

        Was mit der Mindestdicke rechnet, fragt hier und nicht `min_durchmesser_xy_mm`.
        """
        return self.min_durchmesser_xy_mm if self.mindestdicke_aktiv else None

    @property
    def mindestdicke_angegeben(self) -> bool:
        """Ob eine Mindestdicke eingegeben ist (beim Schreiben: ob ihre Felder in die Datei
        kommen). Bei Haken an immer; bei Haken aus heißt 0 "nicht angegeben"."""
        return self.min_durchmesser_xy_mm > 0.0

    @property
    def stuetzmodus_wirksam(self) -> str:
        if self.isotrop:
            return "unbeschraenkt"
        if self.stuetzmodus is not None:
            return self.stuetzmodus
        return "ohne" if self.support_aktiv else "unbeschraenkt"

    @property
    def ueberhangfilter_aktiv(self) -> bool:
        return self.stuetzmodus_wirksam != "unbeschraenkt"

    @property
    def ueberhang_erzwungen(self) -> bool:
        return self.stuetzmodus_wirksam == "ohne"

    @property
    def ueberhangbewertung_aktiv(self) -> bool:
        return self.ueberhangfilter_aktiv and self.ueberhangwinkel_grad < 90.0

    @property
    def wirksame_bruecken_laenge_mm(self) -> float:
        """Die Brueckenlaenge, mit der die Brueckenpruefung am Netz rechnet."""
        if self.bruecke_aktiv and self.ueberhangfilter_aktiv:
            return self.bruecken_laenge_mm
        return 0.0

    @property
    def bruecke_ohne_wirkung(self) -> bool:
        """Bruecke an, aber Support aus: Das Brueckenfeld hat keine Wirkung."""
        return (
            self.bruecke_aktiv and not self.ueberhangfilter_aktiv and self.bruecken_laenge_mm > 0.0
        )

    def __post_init__(self) -> None:
        if self.stuetzmodus is not None and (
            not isinstance(self.stuetzmodus, str) or self.stuetzmodus not in STUETZMODI
        ):
            raise ValueError(f"Unbekannter Stützmodus {self.stuetzmodus!r}.")
        if (self.wandzahl is None) != (self.wandbreite_mm is None):
            raise ValueError(
                "Wandzahl und Wandbreite gehören zusammen: Es ist nur eines der beiden "
                f"angegeben (wandzahl={self.wandzahl}, wandbreite_mm={self.wandbreite_mm})."
            )
        if self.wandzahl is not None and self.wandbreite_mm is not None:
            abgeleitet = mindestdicke_aus_wand(self.wandzahl, self.wandbreite_mm)
            if not math.isclose(abgeleitet, self.min_durchmesser_xy_mm, rel_tol=1e-9):
                raise ValueError(
                    f"Die Angaben sind widersprüchlich: Wandzahl {self.wandzahl} und Wandbreite "
                    f"{self.wandbreite_mm:.3g} mm ergeben {abgeleitet:.3g} mm, der "
                    f"Mindestdurchmesser ist aber {self.min_durchmesser_xy_mm:.3g} mm."
                )
        if not isinstance(self.mindestdicke_aktiv, bool):
            raise ValueError(
                "Der Haken mindestdicke_aktiv muss true oder false sein, angegeben ist "
                f"{self.mindestdicke_aktiv!r}."
            )
        if not math.isfinite(self.schichthoehe_mm) or self.schichthoehe_mm <= 0.0:
            raise ValueError(
                "Die Druckereingabe schichthoehe_mm muss eine positive Zahl sein, angegeben ist "
                f"{self.schichthoehe_mm}."
            )
        d = self.min_durchmesser_xy_mm
        if self.mindestdicke_aktiv and (not math.isfinite(d) or d <= 0.0):
            raise ValueError(
                f"Die Druckereingabe min_durchmesser_xy_mm muss eine positive Zahl sein, "
                f"angegeben ist {d}."
            )
        if not self.mindestdicke_aktiv and (not math.isfinite(d) or d < 0.0):
            raise ValueError(
                "Die Druckereingabe min_durchmesser_xy_mm muss eine positive Zahl sein oder 0 "
                f"(nicht angegeben, Haken Mindestdicke aus), angegeben ist {d}."
            )
        if not math.isfinite(self.bruecken_laenge_mm) or self.bruecken_laenge_mm < 0.0:
            raise ValueError(
                "Die Brückenlänge darf nicht negativ sein (0 heißt: keine Brücken), "
                f"angegeben ist {self.bruecken_laenge_mm}."
            )
        if not (0.0 <= self.ueberhangwinkel_grad <= 90.0):
            raise ValueError(
                "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen (gemessen von der "
                f"Senkrechten), angegeben ist {self.ueberhangwinkel_grad}."
            )


def pruefe_verformungsgrenze(grenze_mm: float | None, im_lauf_mm: float | None) -> None:
    """Die Verformungsgrenze und ihre strengere Fassung für den Lauf.

    Raises:
        ValueError: wenn eine Angabe keine positive Zahl ist oder nicht zur anderen passt.
    """
    for wert in (grenze_mm, im_lauf_mm):
        if wert is not None and (not math.isfinite(wert) or wert <= 0.0):
            raise ValueError(
                f"Die Verformungsgrenze muss eine positive Zahl in mm sein, angegeben ist {wert}."
            )
    if im_lauf_mm is not None and (grenze_mm is None or im_lauf_mm > grenze_mm):
        raise ValueError(
            "Die Verformungsgrenze für den Lauf ('verformung_im_lauf_mm') braucht eine Grenze "
            "('verformung_mm') und darf nicht größer sein als sie."
        )


def pruefe_grenzen_im_lauf(faktor: float | None) -> None:
    """Raises: ValueError, wenn der Faktor gesetzt und nicht größer als 0 und höchstens 1 ist."""
    if faktor is not None and not 0.0 < faktor <= 1.0:
        raise ValueError(
            "Der Faktor auf die Grenzen für den Lauf ('grenzen_im_lauf') muss größer als 0 und "
            f"höchstens 1 sein, angegeben ist {faktor}."
        )


@dataclass(frozen=True)
class Zielvorgabe:
    """Die Gewichtsreduktion, bezogen auf den Entwurfsraum ohne geschuetzte Bereiche.

    Konzept: "Die Reduktion bezieht sich auf die Masse des vollstaendig
    gefuellten Entwurfsraums ohne die geschuetzten Bereiche."
    """

    gewichtsreduktion_prozent: float
    herkunft: Literal["prozent", "gramm", "kilogramm"] = "prozent"
    verformung_mm: float | None = None
    """So weit darf sich das fertige Bauteil an den Lastflächen höchstens verschieben; None: keine
    Verformungsgrenze."""
    verformung_im_lauf_mm: float | None = None
    """Die strengere Grenze, mit der der Lauf rechnet, wenn das fertige Netz beim vorigen Lauf
    nachgiebiger war als das Voxelmodell; None: dieselbe wie `verformung_mm`."""
    grenzen_im_lauf: float | None = None
    """Dasselbe für Grenzen je Kraft (`Aufgabe.kraftgrenzen`): Alle Grenzen des Laufs mal dieser
    Zahl (höchstens 1); None: wie `verformung_im_lauf_mm` zu `verformung_mm`, sonst 1."""

    def __post_init__(self) -> None:
        pruefe_verformungsgrenze(self.verformung_mm, self.verformung_im_lauf_mm)
        pruefe_grenzen_im_lauf(self.grenzen_im_lauf)
        wert = self.gewichtsreduktion_prozent
        if not math.isfinite(wert):
            raise ValueError(f"Die Gewichtsreduktion ist keine Zahl, angegeben ist {wert}.")
        if not (REDUKTION_MIN_PROZENT <= wert <= REDUKTION_MAX_PROZENT):
            hinweis = (
                ""
                if self.herkunft == "prozent"
                else f" (umgerechnet aus der Angabe in {self.herkunft})"
            )
            raise ValueError(
                f"Die Gewichtsreduktion muss zwischen {REDUKTION_MIN_PROZENT:.0f} und "
                f"{REDUKTION_MAX_PROZENT:.0f} Prozent liegen, angegeben sind {wert:.3g} "
                f"Prozent{hinweis}."
            )

    @property
    def verbleibender_anteil(self) -> float:
        """Anteil der Masse des Entwurfsraums, der stehen bleiben soll."""
        return 1.0 - self.gewichtsreduktion_prozent / 100.0

    @property
    def verformung_rechenwert_mm(self) -> float | None:
        """Womit die Optimierung rechnet: die strengere Grenze, sonst die des Nutzers."""
        return self.verformung_im_lauf_mm or self.verformung_mm

    @property
    def strenge(self) -> float:
        """Der Faktor auf alle Grenzen, mit denen der Lauf rechnet (1: die des Nutzers)."""
        if self.grenzen_im_lauf is not None:
            return self.grenzen_im_lauf
        if self.verformung_im_lauf_mm is not None and self.verformung_mm is not None:
            return self.verformung_im_lauf_mm / self.verformung_mm
        return 1.0

    @classmethod
    def aus_masse(
        cls,
        zu_entfernen_t: float,
        entwurfsraum_masse_t: float,
        herkunft: Literal["gramm", "kilogramm"],
        verformung_mm: float | None = None,
        verformung_im_lauf_mm: float | None = None,
        grenzen_im_lauf: float | None = None,
    ) -> Zielvorgabe:
        """Rechnet eine absolute Massenangabe in Prozent um.

        Konzept: "eine absolute Reduktion muss ebenfalls 5 bis 95 % der Masse
        des Entwurfsraums entsprechen".
        """
        if not math.isfinite(entwurfsraum_masse_t) or entwurfsraum_masse_t <= 0.0:
            raise ValueError(
                "Die Masse des Entwurfsraums muss positiv sein, angegeben ist "
                f"{entwurfsraum_masse_t} t."
            )
        if not math.isfinite(zu_entfernen_t) or zu_entfernen_t <= 0.0:
            raise ValueError(
                f"Die zu entfernende Masse muss positiv sein, angegeben ist {zu_entfernen_t} t."
            )
        return cls(
            100.0 * zu_entfernen_t / entwurfsraum_masse_t,
            herkunft=herkunft,
            verformung_mm=verformung_mm,
            verformung_im_lauf_mm=verformung_im_lauf_mm,
            grenzen_im_lauf=grenzen_im_lauf,
        )


@dataclass(frozen=True)
class Symmetrieebene:
    """Eine Symmetrieebene des Entwurfs im Druckkoordinatensystem.

    Sie steht senkrecht auf einer Achse (`achse` 0, 1, 2 für x, y, z) und liegt bei `lage_mm` auf
    dieser Achse. Die Lage wird beim Bau der Stufe auf die nächste Gitterebene gelegt.
    """

    name: str
    achse: int
    lage_mm: float


DREH_ODER_EBENE = (
    "Drehsymmetrie und Symmetrieebene gehen nicht zusammen. Entferne eine von beiden; soll jeder "
    "Abschnitt in sich gespiegelt sein, gibt es dafür einen Haken bei der Drehsymmetrie."
)

TEILUNGEN_MAX = 100
"""So oft lässt sich ein Bauteil höchstens teilen; darüber ist jeder Abschnitt schmaler als seine
Voxel."""


def pruefe_teilungen(anzahl: int) -> None:
    """Raises: ValueError bei weniger als zwei oder mehr als `TEILUNGEN_MAX` Teilungen."""
    if not 2 <= anzahl <= TEILUNGEN_MAX:
        raise ValueError(
            f"Die Drehsymmetrie braucht 2 bis {TEILUNGEN_MAX} Teilungen, angegeben sind {anzahl}."
        )


@dataclass(frozen=True)
class Drehsymmetrie:
    """Der Entwurf wiederholt sich `anzahl`-mal um eine Achse, im Druckkoordinatensystem.

    Winkel zählen in der Ebene quer zur Achse von der ersten zur zweiten der `querachsen`.
    """

    achse: int
    """Die Achsrichtung: 0, 1, 2 für x, y, z."""
    mitte_mm: tuple[float, float, float]
    """Ein Punkt auf der Achse."""
    winkel0_rad: float
    """Der 0°-Punkt: Hier beginnt die Teilung; gespiegelt liegt hier die Spiegellinie."""
    anzahl: int
    gespiegelt: bool
    """Jeder Abschnitt ist zusätzlich in sich spiegelbildlich."""

    def __post_init__(self) -> None:
        if self.achse not in (0, 1, 2) or not all(
            math.isfinite(w) for w in (*self.mitte_mm, self.winkel0_rad)
        ):
            raise ValueError(
                f"Die Drehsymmetrie ist unbrauchbar: Achse {self.achse} (möglich 0, 1, 2), Mitte "
                f"{self.mitte_mm} mm, Winkel {self.winkel0_rad}."
            )
        pruefe_teilungen(self.anzahl)

    @property
    def querachsen(self) -> tuple[int, int]:
        """Die beiden Achsen quer dazu, umlaufend (bei z: x, y)."""
        return (self.achse + 1) % 3, (self.achse + 2) % 3

    @property
    def abschnitt_rad(self) -> float:
        return 2.0 * math.pi / self.anzahl


@dataclass(frozen=True)
class Aufgabe:
    """Die vollstaendige, gepruefte Aufgabe im Druckkoordinatensystem.

    Was hier durchkommt, ist in sich schluessig. Spaetere Stufen duerfen sich
    darauf verlassen und muessen nicht noch einmal pruefen.
    """

    gitter: Gitter
    material: Werkstoffprofil
    zonen: Zonen
    gesperrte_dofs: np.ndarray
    lastfaelle: tuple[Lastfall, ...]
    drucker: DruckerVorgaben
    ziel: Zielvorgabe
    warnungen: tuple[str, ...] = field(default=())
    feder_dofs: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    """Freiheitsgrade mit einer Feder gegen die Einspannung (Federlager), aufsteigend."""
    symmetrie: tuple[Symmetrieebene, ...] = field(default=())
    """Symmetrieebenen des Entwurfs (höchstens eine je Achse)."""
    drehsymmetrie: Drehsymmetrie | None = None
    """Wiederholung des Entwurfs um eine Achse; nicht zusammen mit Symmetrieebenen."""
    feder_N_mm: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.float64))
    """Federsteifigkeit je Freiheitsgrad von `feder_dofs`, in N/mm; die Summe je Richtung ist der
    Gesamtwert der Auswahl."""
    schraeg_knoten: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    """Knoten der Bolzenlager (schräge Sperren, `fem/schraeg.py`), aufsteigend."""
    schraeg_projektoren: np.ndarray = field(
        default_factory=lambda: np.empty((0, 3, 3), dtype=np.float64)
    )
    """Je Knoten von `schraeg_knoten` der Projektor Q auf die gesperrten Richtungen (3x3)."""
    schraeg_radial: np.ndarray = field(default_factory=lambda: np.empty((0, 3), dtype=np.float64))
    """Je Knoten von `schraeg_knoten` die radiale Richtung nach außen, wo der Bolzen radial nur
    auf Druck hält (Weg B, `fem/kontakt.py`), sonst eine Nullzeile. Pflicht, sobald es
    Bolzenknoten gibt."""
    kraftgrenzen: tuple[Kraftgrenze, ...] = field(default=())
    """Alle Kräfte und Punktmassen, sobald eine davon eine eigene Grenze für Verschiebung oder
    Verdrehung hat (Konzept, „Grenzen je Kraft“); sonst leer."""
    frequenzbereiche: tuple[Frequenzbereich, ...] = field(default=())
    """Bereiche, in denen keine Resonanzfrequenz liegen soll; leer: keine solche Bedingung."""
    punktmassen: tuple[Punktmasse, ...] = field(default=())
    """Nur mit `frequenzbereiche`: die Punktmassen, die mitschwingen."""

    @property
    def begrenzt_verformung(self) -> bool:
        """Ob die Optimierung eine Bedingung für Verschiebung oder Verdrehung hat."""
        return self.ziel.verformung_mm is not None or bool(self.kraftgrenzen)

    def __post_init__(self) -> None:
        if self.zonen.nel != self.gitter.nel:
            raise ValueError(
                f"Die Zonen beschreiben {self.zonen.nel} Elemente, das Gitter hat aber "
                f"{self.gitter.nel}."
            )

        gesperrt = np.unique(np.asarray(self.gesperrte_dofs, dtype=np.int64).ravel())
        feder_dofs = np.asarray(self.feder_dofs, dtype=np.int64).ravel()
        feder_k = np.asarray(self.feder_N_mm, dtype=np.float64).ravel()
        from voxwerk.fem.schraeg import (  # noqa: PLC0415
            LASTANTEIL_TOLERANZ,
            gesperrter_anteil,
            pruefe_sperren,
        )

        roh_knoten = np.asarray(self.schraeg_knoten, dtype=np.int64).ravel()
        radial = np.asarray(self.schraeg_radial, dtype=np.float64)
        if radial.shape != (roh_knoten.size, 3):
            raise ValueError(
                f"Die Bolzenlager brauchen je Knoten eine radiale Richtung (oder eine Nullzeile): "
                f"{roh_knoten.size} Knoten, Richtungen der Form {radial.shape}."
            )
        schraeg = pruefe_sperren(
            (self.schraeg_knoten, self.schraeg_projektoren), self.gitter.ndof, gesperrt
        )
        radial = radial[np.argsort(roh_knoten, kind="stable")]
        object.__setattr__(self, "schraeg_radial", _festschreiben(radial))
        object.__setattr__(self, "schraeg_knoten", _festschreiben(schraeg[0]))
        object.__setattr__(self, "schraeg_projektoren", _festschreiben(schraeg[1]))
        if gesperrt.size == 0 and feder_dofs.size == 0 and schraeg[0].size == 0:
            raise ValueError(
                "Es ist kein Freiheitsgrad gesperrt. Ohne Lager ist das Gleichungssystem "
                "nicht lösbar -- mindestens ein Lager ist nötig."
            )
        if gesperrt.size and (gesperrt.min() < 0 or gesperrt.max() >= self.gitter.ndof):
            raise ValueError(
                f"Gesperrte Freiheitsgrade liegen außerhalb von 0 bis {self.gitter.ndof - 1}: "
                f"kleinster {int(gesperrt.min())}, größter {int(gesperrt.max())}."
            )
        if feder_k.shape != feder_dofs.shape:
            raise ValueError(
                f"Die Federsteifigkeit hat {feder_k.size} Werte für {feder_dofs.size} "
                "Freiheitsgrade."
            )
        reihenfolge = np.argsort(feder_dofs, kind="stable")
        feder_dofs, feder_k = feder_dofs[reihenfolge], feder_k[reihenfolge]
        if feder_dofs.size:
            if feder_dofs[0] < 0 or feder_dofs[-1] >= self.gitter.ndof:
                raise ValueError(
                    f"Federn liegen außerhalb der Freiheitsgrade 0 bis {self.gitter.ndof - 1}."
                )
            if np.any(np.diff(feder_dofs) == 0):
                raise ValueError(
                    "Ein Freiheitsgrad hat die Feder doppelt. Fasse die Steifigkeiten vorher "
                    "zusammen."
                )
            if not np.all(np.isfinite(feder_k)) or np.any(feder_k <= 0.0):
                raise ValueError(
                    "Die Federsteifigkeit muss je Freiheitsgrad endlich und größer als null sein; "
                    f"angegeben sind Werte von {feder_k.min():.4g} bis {feder_k.max():.4g} N/mm."
                )
            if np.intersect1d(feder_dofs, gesperrt).size:
                raise ValueError(
                    "Eine Feder sitzt an einem gesperrten Freiheitsgrad. Dort hielte das Lager "
                    "ohnehin fest und die Feder wäre wirkungslos; ein Freiheitsgrad ist entweder "
                    "gesperrt oder gefedert."
                )
        for ebene in self.symmetrie:
            if ebene.achse not in (0, 1, 2) or not math.isfinite(ebene.lage_mm):
                raise ValueError(
                    f"Die Symmetrieebene '{ebene.name}' ist unbrauchbar: Achse {ebene.achse} "
                    f"(möglich 0, 1, 2), Lage {ebene.lage_mm} mm."
                )
        achsen = [e.achse for e in self.symmetrie]
        if len(set(achsen)) != len(achsen):
            raise ValueError(
                "Zwei Symmetrieebenen stehen senkrecht auf derselben Achse. Je Achse ist eine "
                "möglich; zwei Ebenen in verschiedenen Achsen ergeben die vierfache Symmetrie."
            )
        if self.symmetrie and self.drehsymmetrie is not None:
            raise ValueError(DREH_ODER_EBENE)
        object.__setattr__(self, "symmetrie", tuple(self.symmetrie))
        object.__setattr__(self, "feder_dofs", _festschreiben(feder_dofs))
        object.__setattr__(self, "feder_N_mm", _festschreiben(feder_k))
        object.__setattr__(self, "gesperrte_dofs", _festschreiben(gesperrt))

        if not self.lastfaelle:
            raise ValueError("Es ist kein Lastfall angegeben. Mindestens einer ist nötig.")
        nummern = [lf.nummer for lf in self.lastfaelle]
        if sorted(nummern) != list(range(1, len(nummern) + 1)):
            raise ValueError(
                "Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, angegeben sind "
                f"{sorted(nummern)}."
            )
        for lastfall in self.lastfaelle:
            if lastfall.ndof != self.gitter.ndof:
                raise ValueError(
                    f"Lastfall {lastfall.nummer} hat {lastfall.ndof} Freiheitsgrade, "
                    f"das Gitter hat {self.gitter.ndof}."
                )
            if np.any(lastfall.kraft_N[self.gesperrte_dofs] != 0.0):
                raise ValueError(
                    f"Lastfall {lastfall.nummer} greift an gesperrten Freiheitsgraden an. "
                    "Dort würde die Kraft unmittelbar ins Lager laufen und wäre wirkungslos."
                )
            if schraeg[0].size:
                kraft = lastfall.kraft_N
                if np.max(np.abs(gesperrter_anteil(kraft, schraeg))) > LASTANTEIL_TOLERANZ * max(
                    float(np.max(np.abs(kraft))), 1e-300
                ):
                    raise ValueError(
                        f"Lastfall {lastfall.nummer} greift an einem Bolzenlager in gesperrter "
                        "Richtung an. Dort würde die Kraft unmittelbar in den Bolzen laufen und "
                        "wäre wirkungslos."
                    )
        object.__setattr__(self, "lastfaelle", tuple(self.lastfaelle))

        # Konzept: "Der Mindestdurchmesser in der XY-Ebene und die Voxelgroesse
        # muessen zusammenpassen; als Faustregel gilt die dreifache Elementkante."
        # Derselbe Satz wie in der Konfiguration (`rechenhinweis`); steht er schon
        # in der Liste, kommt er nicht noch einmal.
        warnungen = list(self.warnungen)
        gefordert = self.drucker.geforderter_mindestdurchmesser_mm
        hinweis = rechenhinweis(gefordert, self.gitter.h_mm)
        if hinweis is not None and hinweis not in warnungen:
            warnungen.append(hinweis)
        knapp = knappheitshinweis(gefordert, self.gitter.h_mm)
        if knapp is not None and knapp not in warnungen:
            warnungen.append(knapp)
        # **Die Schichthoehe begrenzt die Voxelgroesse nach unten, nicht nach
        # oben.** Eine Voxelkante groesser als die Schichthoehe ist der
        # Normalfall und harmlos: Der Drucker fuellt eine Voxelschicht mit
        # mehreren Druckschichten. Umgekehrt wird es unmoeglich -- eine
        # Voxelschicht duenner als eine Druckschicht kann er nicht erzeugen, und
        # die Optimierung formt dann Gestalt in Druckrichtung, die niemand
        # drucken kann. Was die Voxelgroesse wirklich bindet, ist der
        # Mindestdurchmesser (Warnung darueber), nicht die Schichthoehe.
        if self.gitter.h_mm < self.drucker.schichthoehe_mm:
            warnungen.append(
                f"Die Voxelgröße {self.gitter.h_mm:.3g} mm ist kleiner als die Schichthöhe "
                f"{self.drucker.schichthoehe_mm:.3g} mm. Eine Voxelschicht ist damit dünner "
                "als eine Druckschicht: Die Optimierung formt Gestalt in Druckrichtung, die der "
                "Drucker nicht erzeugen kann. Umgekehrt ist unbedenklich -- eine größere "
                "Voxelkante wird mit mehreren Druckschichten gefüllt."
            )
        object.__setattr__(self, "warnungen", tuple(warnungen))

    @property
    def ndof(self) -> int:
        """Zahl der Freiheitsgrade."""
        return self.gitter.ndof

    @property
    def federn(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Die Federn als (Freiheitsgrade, Steifigkeit in N/mm) oder None, wenn es keine gibt."""
        if self.feder_dofs.size == 0:
            return None
        return self.feder_dofs, self.feder_N_mm

    @property
    def schraeg(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Die schrägen Sperren der Bolzenlager (Knoten, Projektoren) oder None."""
        if self.schraeg_knoten.size == 0:
            return None
        return self.schraeg_knoten, self.schraeg_projektoren

    @property
    def bolzenkontakt(self):
        """Der Kontakt der Bolzenlager (`fem/kontakt.Bolzenkontakt`) oder None, wenn kein Knoten
        radial nur auf Druck hält."""
        if self.schraeg_knoten.size == 0 or not np.any(self.schraeg_radial):
            return None
        from voxwerk.fem.kontakt import Bolzenkontakt  # noqa: PLC0415

        return Bolzenkontakt(self.schraeg_knoten, self.schraeg_projektoren, self.schraeg_radial)

    @property
    def gestuetzte_dofs(self) -> np.ndarray:
        """Alle Freiheitsgrade, an denen etwas hält: gesperrte, gefederte und die Knoten der
        Bolzenlager (alle drei Freiheitsgrade je Knoten), aufsteigend."""
        bolzen = (3 * self.schraeg_knoten[:, None] + np.arange(3)[None, :]).ravel()
        return np.union1d(np.union1d(self.gesperrte_dofs, self.feder_dofs), bolzen)

    @property
    def freie_dofs(self) -> np.ndarray:
        """Alle nicht gesperrten Freiheitsgrade."""
        maske = np.ones(self.gitter.ndof, dtype=bool)
        maske[self.gesperrte_dofs] = False
        return np.flatnonzero(maske)

    def entwurfsraum_masse_t(self) -> float:
        """Masse des vollstaendig gefuellten Entwurfsraums, ohne geschuetzte Bereiche.

        Konzept: "Die Reduktion bezieht sich auf die Masse des vollstaendig
        gefuellten Entwurfsraums ohne die geschuetzten Bereiche."
        """
        volumen = self.zonen.n_aktiv * self.gitter.elementvolumen_mm3
        return self.material.masse_t(volumen)

    def geschuetzte_masse_t(self) -> float:
        """Masse der geschuetzten Zonen. Sie wird erst im Bericht addiert."""
        volumen = int(np.count_nonzero(self.zonen.fest)) * self.gitter.elementvolumen_mm3
        return self.material.masse_t(volumen)

    def zielmasse_t(self) -> float:
        """Zielmasse des Entwurfsraums nach der Reduktion, ohne geschuetzte Zonen."""
        return self.entwurfsraum_masse_t() * self.ziel.verbleibender_anteil

    def gesamtmasse_t(self) -> float:
        """Zielmasse plus geschuetzte Masse -- die erwartete Masse des Bauteils."""
        return self.zielmasse_t() + self.geschuetzte_masse_t()
