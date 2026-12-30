# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""RAM-Begrenzer: Was ein Lauf an Speicher braucht, bevor er rechnet.

Der Planer (`planer.py`) zählt nur die Löserfelder und übersah die echte Spitze.
Hier steht die **gemessene** Spitze des ganzen Laufs, aufgeteilt nach den zwei
Phasen, die sie bestimmen. Auf dem 24-GB-Rechner ist der Speicher die Engstelle;
statt auszulagern (und den Lauf zu verlangsamen) bricht der Lauf **vor dem
Start** mit einer Meldung ab, wenn die Optimierung nicht in den freien Speicher
passt.

**Optimierung, neu gemessen am 30.12.2026** (ganze Produktläufe mit Vorgaben, belegter
Arbeitsspeicher samt Kindprozessen, etwa alle 30 ms abgetastet; Stand nach der Übertragung ohne
Matrix und dem blockweisen Muster). Höchster Wert vor dem Nachweis:

| Bauteil | Elemente | Optimierung | Strebenrunden | Festigkeitsprüfung |
|---|---|---|---|---|
| Kragarm 1 mm | 318.087 | 1,05 GB | -- | 1,54 GB |
| Wandwinkel 1,2 mm | 830.300 | 1,94 GB | 2,93 GB | 2,63 GB |
| Fontblock 0,65 mm | 985.920 | 2,27 GB | 3,39 GB | 3,33 GB |
| Halter1 0,7 mm | 1.009.152 | 2,21 GB | -- | 2,80 GB |
| Halter1 0,5 mm | 2.684.176 | 5,14 GB | -- | 5,68 GB |

Angesetzt: 0,8 GB Grundbedarf plus 3,2 GB je Million Elemente; das liegt 17 bis 18 % über den
Punkten, die binden (Kragarm, Wandwinkel, Fontblock), und deckt Strebenrunden und
Festigkeitsprüfung mit. [A]: Strebenrunden sind nur bis 1 Million Elemente gemessen, darüber ist
linear fortgeschrieben. Vorher galten 5,0 GB je Million ohne Grundbedarf (12.12.2026) und 11,0
(18.11.2026).

* Nachweis am Netz (fTetWild, quadratische Tetraeder, CG mit AMG): Prozess-Spitze
  5,29 GB (Kragarm 1 mm, 150.890 Tetraeder), 5,41 GB (x_achse 0,55 mm) und
  **9,14 GB (Kopfhalter, 271.763 Tetraeder, 1,25 Mio. Freiheitsgrade, 1.457 s)**.
  Die Tetraederzahl hängt am Teil, nicht an der Voxelkante; angesetzt: 10,5 GB
  (15 % über dem höchsten Messwert [A]). Vor S2 lagen die Messwerte bei 9,9 und
  10,2 GB, weil die Optimierung noch im Speicher stand.
**Seit dem 23.11.2026 folgt der Nachweis der Tetraederzahl** (vier Bauteile, [A]): Sie ist
  rund 11 x V / k^3 mit V dem Materialvolumen und k = max(Voxelkante, 2 mm), dünne oder kleine
  Teile streuen von 9 bis 17; der Speicher ist 34 bis 37 kB je Tetraeder (Wandwinkel 1,75 mm:
  193.481 Tetraeder, 6,61 GB = 34,2 kB; Kragarm 35 kB, Kopfhalter 34 kB, x_achse 37 kB). Der feste
  Ansatz 10,5 GB galt nur für rund 300.000 Tetraeder; der Kopfhalter bei 1,75 mm hat 903.088
  Tetraeder, linear fortgeschrieben rund 31 GB (extrapoliert: größter gemessener Punkt sind 272.000
  Tetraeder). Ohne Volumen (nur die Elementzahl bekannt) gilt weiter der feste Ansatz.
**Seit dem 13.12.2026 Grundbedarf plus Anteil je Tetraeder.** Der Nachweis baut die Steifigkeit
  blockweise und gibt die volle Matrix vor dem Mehrgitter frei (Arbeitsstand „Nachweis am Netz:
  Speicher“). Gemessen als zugesagter Speicher des Prozesses (`peak_pagefile`; der Arbeitssatz
  bleibt unter dem freien Arbeitsspeicher und täuscht bei großen Netzen): Kragarm-Bauraum 357.633
  Tetraeder 8,32 GB; U-Halter optimiert 450.317 Tetraeder 10,06 GB; U-Halter Original 1.478.050
  Tetraeder 27,50 GB. Gerade durch die beiden U-Halter-Punkte: 2,4 GB plus 17,0 kB je Tetraeder,
  der Kragarm liegt 2 % darunter. Angesetzt: 2,5 GB plus 18 kB; alle drei Messungen liegen 5 bis 7 %
  unter der Schätzung [A]. Die 34 bis 37 kB von oben galten vor dem Umbau.
* Nach der Optimierung stehen nur noch Reste im Speicher (0,55 bis 0,99 GB bei
  den Messungen, rund 0,1 der Optimierungsspitze): `REST_ANTEIL` = 0,2.

**Sicherheitsfaktor** 1,15 auf jede Schätzung gegen den freien Speicher.
Die Koeffizienten sind Annahmen [A], bis mehr Teile gemessen sind; der Koeffizient der
Optimierung stammt seit dem 30.12.2026 von fünf ganzen Läufen an vier Bauteilen.
"""

from __future__ import annotations

import ctypes
import math
import sys
from dataclasses import dataclass
from pathlib import Path

GRUNDBEDARF_GB: float = 0.8
"""Fester Teil der Spitze vor dem Nachweis in GB (Prozess, Bibliotheken; 30.12.2026) [A]."""

GB_JE_MILLION_ELEMENTE: float = 3.2
"""Anteil dieser Spitze je Million Elemente (Optimierung samt Strebenrunden; 30.12.2026) [A]."""

NACHWEIS_GB: float = 10.5
"""Spitze des Nachweises am Netz, wenn das Volumen nicht bekannt ist; gemessen 5,3, 5,4 und 9,1 GB
an drei Bauteilen [A]. Mit Volumen und Voxelkante gilt stattdessen die Tetraederzahl."""

TETRAEDER_JE_VOLUMEN_UND_KANTE: float = 11.0
"""Tetraeder des Nachweisnetzes je V / k^3; gemessen 10 bis 11, dünne Teile 9 bis 17 [A]."""

NACHWEIS_GRUNDBEDARF_GB: float = 2.5
"""Fester Teil der Nachweis-Spitze in GB (Prozess, Bibliotheken; gemessen 2,4; 13.12.2026) [A]."""

NACHWEIS_GB_JE_TETRAEDER: float = 1.8e-5
"""Anteil der Nachweis-Spitze je Tetraeder in GB (18 kB; gemessen 17,0 kB; 13.12.2026) [A]."""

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
    nachweis_tetraeder: int | None = None
    """Die geschätzte Tetraederzahl des Nachweises; `None`, wenn das Volumen nicht bekannt war."""


def materialvolumen_mm3(
    aktive_elemente: int, feste_elemente: int, verbleibender_anteil: float, voxelkante_mm: float
) -> float:
    """Näherung für das Volumen des fertigen Bauteils: aktive Elemente mal Zielanteil plus feste.

    Die Reduktion bezieht sich auf den Entwurfsraum ohne geschützte Bereiche (Konzept); die festen
    Elemente bleiben ganz stehen.

    Raises:
        ValueError: bei negativer Elementzahl, einem Anteil außerhalb von (0, 1] oder einer nicht
            positiven Voxelkante.
    """
    if aktive_elemente < 0 or feste_elemente < 0:
        raise ValueError(
            f"Die Elementzahlen müssen ab 0 sein, angegeben sind {aktive_elemente} aktive und "
            f"{feste_elemente} feste."
        )
    if not math.isfinite(verbleibender_anteil) or not 0.0 < verbleibender_anteil <= 1.0:
        raise ValueError(
            f"Der verbleibende Anteil muss in (0, 1] liegen, angegeben ist {verbleibender_anteil}."
        )
    if not math.isfinite(voxelkante_mm) or voxelkante_mm <= 0.0:
        raise ValueError(f"Die Voxelkante muss positiv sein, angegeben ist {voxelkante_mm} mm.")
    return (aktive_elemente * verbleibender_anteil + feste_elemente) * voxelkante_mm**3


def _nachweis_tetraeder(material_mm3: float, voxelkante_mm: float) -> float:
    """Geschätzte Tetraederzahl des Nachweisnetzes aus Volumen und Voxelkante."""
    from voxwerk.validation.am_netz import nachweisnetzgroesse

    if not math.isfinite(material_mm3) or material_mm3 <= 0.0:
        raise ValueError(
            f"Das Volumen des Bauteils muss positiv und endlich sein, angegeben ist {material_mm3}."
        )
    kante = nachweisnetzgroesse(voxelkante_mm)  # prüft die Voxelkante: "muss positiv"
    return TETRAEDER_JE_VOLUMEN_UND_KANTE * material_mm3 / kante**3


def nachweis_gb_aus_tetraedern(tetraeder: float) -> float:
    """Die Spitze des Nachweises am Netz für `tetraeder` Tetraeder: Grundbedarf plus Anteil.

    Raises:
        ValueError: bei nicht positiver oder nicht endlicher Tetraederzahl.
    """
    if not math.isfinite(tetraeder) or tetraeder <= 0.0:
        raise ValueError(
            f"Die Tetraederzahl muss positiv und endlich sein, angegeben ist {tetraeder}."
        )
    return NACHWEIS_GRUNDBEDARF_GB + NACHWEIS_GB_JE_TETRAEDER * tetraeder


def schaetze_speicher(
    elemente: int, *, material_mm3: float | None = None, voxelkante_mm: float | None = None
) -> Speicherschaetzung:
    """Die erwartete Speicherspitze für ein Gitter mit `elemente` Elementen.

    Mit `material_mm3` **und** `voxelkante_mm` folgt der Nachweis der Tetraederzahl, sonst gilt der
    feste Ansatz `NACHWEIS_GB`.

    Raises:
        ValueError: bei nicht positiver Elementzahl, nicht positivem Volumen oder Voxelkante, oder
            wenn nur eines von beiden angegeben ist.
    """
    if not isinstance(elemente, int | float) or not math.isfinite(elemente) or not elemente > 0:
        raise ValueError(f"Die Elementzahl muss positiv sein, angegeben ist {elemente}.")
    if (material_mm3 is None) != (voxelkante_mm is None):
        raise ValueError(
            "Für die Schätzung des Nachweises gehören das Volumen und die Voxelkante zusammen; "
            f"angegeben ist nur {'das Volumen' if voxelkante_mm is None else 'die Voxelkante'}."
        )
    opt = GRUNDBEDARF_GB + GB_JE_MILLION_ELEMENTE * elemente / 1.0e6
    tetraeder: int | None = None
    nachweis = NACHWEIS_GB
    if material_mm3 is not None and voxelkante_mm is not None:
        geschaetzt = _nachweis_tetraeder(material_mm3, voxelkante_mm)
        tetraeder = max(1, round(geschaetzt))
        nachweis = nachweis_gb_aus_tetraedern(geschaetzt)
    spitze = max(opt, nachweis) + REST_ANTEIL * opt
    return Speicherschaetzung(opt, nachweis, spitze, tetraeder)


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


MEMINFO = Path("/proc/meminfo")


def linux_verfuegbar_gb(datei: Path = MEMINFO) -> float | None:
    """``MemAvailable`` aus ``/proc/meminfo`` in GB; ``None`` ohne brauchbaren Eintrag.

    ``MemAvailable`` (seit Linux 3.14) ist die Schätzung des Kernels, wie viel Speicher ein neues
    Programm bekommt, ohne auszulagern: freier Speicher plus der freigebbare Seitencache. Das
    entspricht ``ullAvailPhys`` unter Windows. ``MemFree`` allein wäre kein Ersatz, weil der
    Seitencache den freien Speicher nach einiger Laufzeit fast aufbraucht; fehlt der Eintrag,
    bleibt der Speicher unbekannt und die Prüfung entfällt wie bisher. Die Einheit ``kB`` meint
    1024 Byte (proc(5)).
    """
    try:
        zeilen = datei.read_text(encoding="ascii", errors="replace").splitlines()
    except OSError:
        return None
    for zeile in zeilen:
        teile = zeile.split()
        if len(teile) == 3 and teile[0] == "MemAvailable:" and teile[2] == "kB":
            try:
                kib = int(teile[1])
            except ValueError:
                return None
            return kib * 1024.0 / GB if kib >= 0 else None
    return None


def verfuegbarer_speicher_gb() -> float | None:
    """Der freie physische Speicher in GB; ``None``, wenn er nicht zu ermitteln ist.

    Windows: ``GlobalMemoryStatusEx``; Linux: ``MemAvailable`` (`linux_verfuegbar_gb`); andere
    Systeme: unbekannt, dann rechnet der Lauf ohne Prüfung.
    """
    if sys.platform.startswith("linux"):
        return linux_verfuegbar_gb()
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


def pruefe_speicher(
    elemente: int,
    verfuegbar_gb: float | None,
    *,
    material_mm3: float | None = None,
    voxelkante_mm: float | None = None,
) -> Speicherurteil:
    """Vergleicht die Schätzung mit dem freien Speicher.

    Abbruch, wenn die Optimierung nicht passt; Warnung, wenn nur der Nachweis am
    Ende nicht mehr passt (er lässt sich mit ``--kein-nachweis`` abschalten). Mit Volumen und
    Voxelkante wird der Nachweis aus der Tetraederzahl geschätzt (siehe `schaetze_speicher`).
    """
    if verfuegbar_gb is not None and (not math.isfinite(verfuegbar_gb) or verfuegbar_gb < 0.0):
        raise ValueError(
            f"Der verfügbare Speicher muss ab 0 GB sein, angegeben ist {verfuegbar_gb}."
        )
    s = schaetze_speicher(elemente, material_mm3=material_mm3, voxelkante_mm=voxelkante_mm)
    if s.nachweis_tetraeder is None:
        kopf = (
            f"Speicher: Optimierung {s.optimierung_gb:.1f} GB, Spitze des ganzen Laufs "
            f"{s.produktspitze_gb:.1f} GB (Schätzung aus Messungen an einem Bauteil)"
        )
    else:
        tetraeder = f"{s.nachweis_tetraeder:,}".replace(",", ".")  # 26.482, nicht 26,482
        kopf = (
            f"Speicher: Optimierung {s.optimierung_gb:.1f} GB, Nachweis {s.nachweis_gb:.1f} GB "
            f"(rund {tetraeder} Tetraeder), Spitze des ganzen Laufs "
            f"{s.produktspitze_gb:.1f} GB (Schätzung aus Messungen an vier Bauteilen)"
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


def pruefe_speicher_aufgabe(aufgabe, verfuegbar_gb: float | None) -> Speicherurteil:
    """`pruefe_speicher` für eine fertig aufgebaute Aufgabe.

    Das Volumen des Bauteils ist die Näherung aus `materialvolumen_mm3` (aktive Elemente mal
    verbleibender Anteil plus feste Elemente), die Voxelkante die des Gitters.
    """
    zonen = aufgabe.zonen
    volumen = materialvolumen_mm3(
        int(zonen.aktiv.sum()),
        int(zonen.fest.sum()),
        float(aufgabe.ziel.verbleibender_anteil),
        float(aufgabe.gitter.h_mm),
    )
    return pruefe_speicher(
        aufgabe.gitter.nel,
        verfuegbar_gb,
        material_mm3=volumen,
        voxelkante_mm=float(aufgabe.gitter.h_mm),
    )
