# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""RAM-Begrenzer: Was ein Lauf an Speicher braucht, bevor er rechnet.

Der Planer (`planer.py`) zählt nur die Löserfelder und übersah die echte Spitze.
Hier steht die **gemessene** Spitze des ganzen Laufs, aufgeteilt nach den zwei
Phasen, die sie bestimmen. Auf dem 24-GB-Rechner ist der Speicher die Engstelle;
statt auszulagern (und den Lauf zu verlangsamen) bricht der Lauf **vor dem
Start** mit einer Meldung ab, wenn die Optimierung nicht in den freien Speicher
passt.

**Gemessen am 18.11.2026 (Prozess-Spitze, Stand nach S1, S2, S4 und S5):**

* Optimierung (Spitze des Prozesses bis zum Nachweis): Kragarm 1 mm, 318.087
  Elemente: 2,90 GB (150 Iterationen, 9,1 GB je Million); Kragarm 0,8 mm,
  623.424 Elemente: 5,13 GB (8,2); x_achse 0,7 mm, 348.192 Elemente: 2,94 GB
  (8,4); x_achse 0,55 mm, 699.426 Elemente: 5,41 GB (7,7); Kopfhalter 1,75 mm,
  599.950 Elemente, b1n-Phase: 5,09 GB (8,5). Das Maximum je Million ist 9,1.
  Angesetzt: 11,0 GB je Million (rund 20 % darüber). Die alte Basis (16,1 GB je
  Million, 1 mm 5,11 GB und 0,8 mm 9,63 GB) galt vor S1, S2, S4 und S5.
* Nachweis am Netz (fTetWild, quadratische Tetraeder, CG mit AMG): Prozess-Spitze
  5,29 GB (Kragarm 1 mm, 150.890 Tetraeder), 5,41 GB (x_achse 0,55 mm) und
  **9,14 GB (Kopfhalter, 271.763 Tetraeder, 1,25 Mio. Freiheitsgrade, 1.457 s)**.
  Die Tetraederzahl hängt am Teil, nicht an der Voxelkante; angesetzt: 10,5 GB
  (15 % über dem höchsten Messwert [A]). Vor S2 lagen die Messwerte bei 9,9 und
  10,2 GB, weil die Optimierung noch im Speicher stand.
* Nach der Optimierung stehen nur noch Reste im Speicher (0,55 bis 0,99 GB bei
  den Messungen, rund 0,1 der Optimierungsspitze): `REST_ANTEIL` = 0,2.

**Sicherheitsfaktor** 1,15 auf jede Schätzung gegen den freien Speicher.
Die Koeffizienten stammen von fünf Bauteilen und sind Annahmen [A], bis mehr
Teile gemessen sind. **Die Messungen sind Spitzen kurzer Läufe bzw. eines
ganzen Laufs am Kragarm**; ein Lauf, in dem b1n lange rechnet, kann höher liegen
(Kopfhalter: 3,47 GB bei 5 Iterationen, 5,09 GB in der b1n-Phase).
"""

from __future__ import annotations

import ctypes
import math
import sys
from dataclasses import dataclass

GB_JE_MILLION_ELEMENTE: float = 11.0
"""Spitze der Optimierung je Million Elemente (gemessen höchstens 9,1; 18.11.2026)."""

NACHWEIS_GB: float = 10.5
"""Spitze des Nachweises am Netz; gemessen 5,3, 5,4 und 9,1 GB an drei Bauteilen [A]."""

REST_ANTEIL: float = 0.2
"""Anteil der Optimierungsspitze, der beim Nachweis noch im Speicher steht [A]."""

SICHERHEIT: float = 1.15
"""Faktor der Schätzung gegen den freien Speicher."""

GB = 1024.0**3


@dataclass(frozen=True)
class Speicherschaetzung:
    optimierung_gb: float
    nachweis_gb: float
    produktspitze_gb: float


def schaetze_speicher(elemente: int) -> Speicherschaetzung:
    """Die erwartete Speicherspitze für ein Gitter mit `elemente` Elementen."""
    if not isinstance(elemente, int | float) or not math.isfinite(elemente) or not elemente > 0:
        raise ValueError(f"Die Elementzahl muss positiv sein, angegeben ist {elemente}.")
    opt = GB_JE_MILLION_ELEMENTE * elemente / 1.0e6
    spitze = max(opt, NACHWEIS_GB) + REST_ANTEIL * opt
    return Speicherschaetzung(opt, NACHWEIS_GB, spitze)


def groesste_elementzahl(verfuegbar_gb: float) -> int:
    """Die größte Elementzahl, bei der `pruefe_speicher` noch "ok" meldet (Spitze des ganzen Laufs).

    Passt auch ein einzelnes Element nicht ("ok" nie erreichbar, etwa weil der Nachweis allein
    schon mehr braucht), gilt die Grenze "kein Abbruch": die größte Zahl, bei der die Optimierung
    noch passt. Ist auch das nicht möglich, ist das Ergebnis 0. Gesucht wird mit denselben
    Schätzfunktionen und demselben Sicherheitsfaktor wie in `pruefe_speicher`, damit beide nie
    auseinanderlaufen (Lektion 27).

    Raises:
        ValueError: bei negativem oder nicht endlichem Speicher.
    """
    if not math.isfinite(verfuegbar_gb) or verfuegbar_gb < 0.0:
        raise ValueError(
            f"Der verfügbare Speicher muss ab 0 GB sein, angegeben ist {verfuegbar_gb}."
        )

    def groesste(passt) -> int:
        unten, oben = 0, 1
        while passt(oben):  # nach oben gesucht, bis es nicht mehr passt
            unten, oben = oben, oben * 2
        while oben - unten > 1:
            mitte = (unten + oben) // 2
            if passt(mitte):
                unten = mitte
            else:
                oben = mitte
        return unten

    def ok(n: int) -> bool:
        return schaetze_speicher(n).produktspitze_gb * SICHERHEIT <= verfuegbar_gb

    def kein_abbruch(n: int) -> bool:
        return schaetze_speicher(n).optimierung_gb * SICHERHEIT <= verfuegbar_gb

    n = groesste(ok) if ok(1) else 0
    return n if n > 0 else groesste(kein_abbruch) if kein_abbruch(1) else 0


def verfuegbarer_speicher_gb() -> float | None:
    """Der freie physische Speicher in GB; ``None``, wenn er nicht zu ermitteln ist."""
    if sys.platform != "win32":
        return None

    class _Status(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = _Status()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
        return None
    return float(status.ullAvailPhys) / GB


@dataclass(frozen=True)
class Speicherurteil:
    zustand: str  # "ok", "warnung", "abbruch", "unbekannt"
    text: str

    @property
    def abbruch(self) -> bool:
        return self.zustand == "abbruch"


def pruefe_speicher(elemente: int, verfuegbar_gb: float | None) -> Speicherurteil:
    """Vergleicht die Schätzung mit dem freien Speicher.

    Abbruch, wenn die Optimierung nicht passt; Warnung, wenn nur der Nachweis am
    Ende nicht mehr passt (er lässt sich mit ``--kein-nachweis`` abschalten).
    """
    if verfuegbar_gb is not None and (not math.isfinite(verfuegbar_gb) or verfuegbar_gb < 0.0):
        raise ValueError(
            f"Der verfügbare Speicher muss ab 0 GB sein, angegeben ist {verfuegbar_gb}."
        )
    s = schaetze_speicher(elemente)
    kopf = (
        f"Speicher: Optimierung {s.optimierung_gb:.1f} GB, Spitze des ganzen Laufs "
        f"{s.produktspitze_gb:.1f} GB (Schätzung aus Messungen an einem Bauteil)"
    )
    if verfuegbar_gb is None:
        return Speicherurteil(
            "unbekannt", f"{kopf}; der freie Speicher wurde nicht ermittelt, keine Prüfung."
        )
    frei = f"frei {verfuegbar_gb:.1f} GB"
    if s.optimierung_gb * SICHERHEIT > verfuegbar_gb:
        return Speicherurteil(
            "abbruch",
            f"{kopf}, {frei}. Die Optimierung passt nicht in den freien Speicher. Mit einer "
            "größeren Voxelkante oder nach dem Schließen anderer Programme läuft sie; "
            "'--speicher-ignorieren' rechnet trotzdem (der Rechner lagert dann aus).",
        )
    if s.produktspitze_gb * SICHERHEIT > verfuegbar_gb:
        return Speicherurteil(
            "warnung",
            f"{kopf}, {frei}. Die Optimierung passt, der Nachweis am Ende womöglich nicht; "
            "mit '--kein-nachweis' entfällt er, oder andere Programme vorher schließen.",
        )
    return Speicherurteil("ok", f"{kopf}, {frei}.")
