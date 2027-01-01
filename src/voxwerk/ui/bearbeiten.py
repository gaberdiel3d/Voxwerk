# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Welche Definition liegt unter einem Klick? -- Grundlage für „Klick auf Vorhandenes bearbeitet“.

Nutzerwunsch (16.11.2026): Wer im Bild auf ein Lager, eine Kraft oder einen geschützten Bereich
klickt, den es schon gibt, bekommt dasselbe Fenster wie beim Anlegen, mit den gespeicherten Werten.
Dieses Modul beantwortet qt-frei zwei Fragen:

1. **Welche Definition trifft der Klickpunkt?** (`finde_unter_klick`)
2. **Welches Maß hat die Zone dazu?** (`zonenmass`: Offset und Seite, aus der Geometrie
   zurückgelesen -- gespeichert wird beides nicht, nur der Quader.)

Das Fenster (`ui/qt/fenster.py`) fragt, ändert über `ui/lasten.py` und baut Zonen mit
`ui/klick.py` neu auf; hier wird nichts verändert.

## Zonen gehören zu Lager und Kraft

Beim Anlegen entsteht zu einem Lager oder einer Kraft mit Offset ein geschützter Bereich namens
`<Name> - Schutzbereich 1` (`neuer_zonenname`; bis 0.12.0 `<Name>_zone1`). Diese Bereiche
sind eigene Einträge, gehören aber zum Lager: Ein Klick darauf meint das Lager, nicht „einen
geschützten Bereich“. Die Zuordnung steht im Namen; wer den Namen von Hand ändert, löst sie --
dann ist die Zone ein eigener geschützter Bereich.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from voxwerk.config.lesen import AuswahlAngabe, auswahlen_von
from voxwerk.geometry_in.aufbau import flaechenauswahl_fuer, volumenauswahl_fuer
from voxwerk.ui.klick import BEGRENZUNG_DICKE_MM, BEGRENZUNG_RAND_MM, SEITEN
from voxwerk.ui.sprache import fassungen, uebersetze

SCHRITT_ZONE = 0.5
"""Wie weit (in Voxelkanten) neben den Klickpunkt gesucht wird, ob er in einer Zone liegt.

Der Klickpunkt liegt auf der Oberfläche, also genau auf dem Rand einer Zone, die dort endet; ein
halber Schritt zu beiden Seiten der Fläche trifft sie sicher, ohne Nachbarn zu streifen.
"""

VIERTEL = 0.25
"""Liegt die Mitte einer Zone näher als dieser Bruchteil ihrer Dicke an der Fläche, gilt sie als
symmetrisch (Mitte auf der Fläche); sonst einseitig (Mitte eine halbe Dicke daneben)."""


@dataclass(frozen=True)
class Treffer:
    """Eine Definition unter dem Klick: ihre Art, ihr Name und die zugehörigen Zonen."""

    art: str
    """`lager`, `feder`, `kraft` oder `geschuetzt` (ein eigenständiger Bereich)."""
    name: str
    zonen: tuple[str, ...] = ()
    """Namen der geschützten Bereiche, die zu diesem Lager oder dieser Kraft gehören."""


ZONENWORT = "Schutzbereich"


def zonen_zu(name: str, zonennamen) -> tuple[str, ...]:
    """Die Zonen, die beim Anlegen von `name` entstanden; auch alte Namen wie `name_zone1`."""
    muster = _zonenmuster(name)
    return tuple(z for z in zonennamen if muster.fullmatch(z))


def _zonenmuster(name: str) -> re.Pattern[str]:
    worte = "|".join(re.escape(w) for w in sorted(fassungen(ZONENWORT)))
    return re.compile(rf"{re.escape(name)}(?:_zone| - (?:{worte}) ?)(\d*)")


def neuer_zonenname(name: str, stelle: int, anzahl: int) -> str:
    """„Kraft 1 - Schutzbereich 2“: der Schutzbereich an der `stelle` (ab 0) von `name`."""
    nummer = "" if anzahl == 1 else f" {stelle + 1}"
    return f"{name} - {uebersetze(ZONENWORT)}{nummer}"


def zonennummer(name: str, zonenname: str) -> str:
    """Die Nummer einer Zone von `name` als Text; leer, wenn sie die einzige ist."""
    treffer = _zonenmuster(name).fullmatch(zonenname)
    return treffer[1] if treffer else ""


def zonenplatz(name: str, zonenname: str) -> int:
    """An welcher Stelle (ab 0) von `name` eine zugehörige Zone liegt: ohne Nummer und mit 1 an der
    ersten, mit 2 an der zweiten."""
    return max(int(zonennummer(name, zonenname) or 1) - 1, 0)


def flaechen_der_zone(zone: AuswahlAngabe) -> tuple[AuswahlAngabe, ...]:
    """Die Flächen, aus denen eine Zone entstanden sein kann, die wahrscheinlichste zuerst.

    Der Weg zurück von `ui/klick.py`: die Innenseite einer Schale, bei einem Quader seine Mitte
    (symmetrisch) oder eine der beiden Seiten quer zur Dicke. Leer bei Formen, die nicht aus einer
    angeklickten Fläche stammen, und beim Zapfen, dessen Zone den Radius nicht mehr verrät.
    """
    w = zone.werte
    if zone.art == "hohlzylinder":
        kern = {k: w[k] for k in ("mittelpunkt_mm", "achse", "laenge_mm")}
        return (AuswahlAngabe("zylinder", {**kern, "radius_mm": w["innen_radius_mm"]}),)
    if zone.art == "hohlkegel":
        kern = {k: w[k] for k in ("mittelpunkt_mm", "achse", "laenge_mm")}
        radien = {f"radius_{e}_mm": w[f"innen_radius_{e}_mm"] for e in ("anfang", "ende")}
        return (AuswahlAngabe("kegel", {**kern, **radien}),)
    if zone.art == "flaechenschale":
        return (AuswahlAngabe("flaechenstueck", {k: w[k] for k in ("eckpunkte_mm", "dreiecke")}),)
    if zone.art == "quader" and "kanten_mm" in w and "achsen" in w:
        mitte = np.asarray(w["mittelpunkt_mm"], dtype=float)
        achsen = np.asarray(w["achsen"], dtype=float)
        kanten = np.asarray(w["kanten_mm"], dtype=float)
        normale = achsen[2] / float(np.linalg.norm(achsen[2]))
        rand = np.array([*(kanten[:2] + 2.0 * BEGRENZUNG_RAND_MM), BEGRENZUNG_DICKE_MM])
        return tuple(
            AuswahlAngabe(
                "ebene",
                {
                    "punkt_mm": punkt,
                    "normale": normale,
                    "begrenzung": {"mittelpunkt_mm": punkt, "achsen": achsen, "kanten_mm": rand},
                },
            )
            for punkt in (mitte + s * 0.5 * kanten[2] * normale for s in (0.0, 1.0, -1.0))
        )
    return ()


def _trifft_flaeche(angabe, system, ort: np.ndarray, toleranz_mm: float) -> bool:
    for roh in auswahlen_von(angabe):
        try:
            auswahl = flaechenauswahl_fuer(roh, angabe.name, system)
        except (ValueError, OSError, KeyError):
            continue  # eine Auswahl, die sich nicht bauen lässt, kann nichts treffen
        if float(auswahl.abstand(ort[None, :])[0]) <= toleranz_mm:
            return True
    return False


def _trifft_zone(zone, system, ort: np.ndarray, normale: np.ndarray, h_mm: float) -> bool:
    try:
        volumen = volumenauswahl_fuer(zone.auswahl, zone.name, system)
    except (ValueError, OSError, KeyError):
        return False
    n = np.asarray(normale, dtype=float)
    punkte = np.vstack([ort, ort - SCHRITT_ZONE * h_mm * n, ort + SCHRITT_ZONE * h_mm * n])
    return bool(np.any(volumen.enthaelt(punkte)))


def finde_unter_klick(system, konfiguration, ort, normale, h_mm: float) -> list[Treffer]:
    """Alle Lager, Federlager, Kräfte und geschützten Bereiche, die der Klickpunkt trifft.

    Args:
        system: Das Druckkoordinatensystem der Ansicht.
        konfiguration: Gebraucht werden `lager`, `federn`, `kraefte` und `geschuetzt`.
        ort: Der Klickpunkt auf der Oberfläche, im Druckkoordinatensystem.
        normale: Die Flächennormale dort (nach außen), im Druckkoordinatensystem.
        h_mm: Die Voxelkante. Eine Fläche gilt als getroffen, wenn der Punkt höchstens eine
            Kante von ihr entfernt liegt -- dieselbe Regel, nach der sie Knoten auswählt.

    Returns:
        Die Treffer in der Reihenfolge Lager, Feder, Kraft, geschützter Bereich. Eine Zone, die zu
        einem Lager oder einer Kraft gehört, erscheint nicht für sich, sondern als `zonen` ihres
        Eigentümers -- auch wenn nur die Zone getroffen wurde, nicht die Fläche.
    """
    ort = np.asarray(ort, dtype=float)
    normale = np.asarray(normale, dtype=float)

    eigentuemer: list[tuple[str, object]] = (
        [("lager", x) for x in konfiguration.lager]
        + [("feder", x) for x in konfiguration.federn]
        + [("kraft", x) for x in konfiguration.kraefte]
    )
    zonennamen = tuple(z.name for z in konfiguration.geschuetzt)
    getroffene_zonen = {
        z.name for z in konfiguration.geschuetzt if _trifft_zone(z, system, ort, normale, h_mm)
    }

    treffer: list[Treffer] = []
    verbraucht: set[str] = set()
    for art, angabe in eigentuemer:
        zonen = zonen_zu(angabe.name, zonennamen)  # type: ignore[attr-defined]
        if _trifft_flaeche(angabe, system, ort, h_mm) or getroffene_zonen & set(zonen):
            treffer.append(Treffer(art, angabe.name, zonen))  # type: ignore[attr-defined]
            verbraucht.update(zonen)

    for zone in konfiguration.geschuetzt:
        if zone.name in getroffene_zonen and zone.name not in verbraucht:
            treffer.append(Treffer("geschuetzt", zone.name))
    return treffer


def zonenmass(system, zone, ort, normale) -> tuple[float, str] | None:
    """Offset und Seite einer Zone, aus ihrer Geometrie zurückgelesen.

    Gespeichert wird nur der Quader bzw. Hohlzylinder; der **Offset** und die **Seite**, mit denen
    er angelegt wurde (`ui/klick.py`), folgen aus seinen Maßen und seiner Lage zur Fläche:

    * Hohlzylinder (Wandung um eine Bohrung): Offset = außen minus innen, rundherum.
    * Hohlkegel (Schale um eine Senkung): Offset = außen minus innen, an jedem der beiden Kreise.
    * Vertiefung (gemeinsamer Bereich): Der Offset steht darin, rundherum.
    * Flächenschale (unter einer gewölbten Fläche): Offset = Dicke, immer ins Bauteil.
    * Quader aus einer Ebene: symmetrisch ist er 2 x Offset dick und seine Mitte liegt auf der
      Fläche; einseitig ist er Offset dick und seine Mitte liegt eine halbe Dicke daneben -- auf der
      Seite der Normalen („nach außen“) oder gegenüber („ins Bauteil“).

    Args:
        ort, normale: Der Klickpunkt auf der Fläche und ihre Normale nach außen (Druckkoordinaten).

    Returns:
        `(offset_mm, seite)` mit `seite` aus `SEITEN`; `None` bei einer Form, aus der sich kein
        Offset zurücklesen lässt (Markerdatei, Quader aus zwei Ecken).
    """
    w = zone.werte
    if zone.art == "hohlzylinder":
        return float(w["aussen_radius_mm"]) - float(w["innen_radius_mm"]), SEITEN[0]
    if zone.art == "hohlkegel":
        return float(w["aussen_radius_anfang_mm"]) - float(w["innen_radius_anfang_mm"]), SEITEN[0]
    if zone.art == "flaechenschale":
        return float(w["dicke_mm"]), SEITEN[1]  # die Schale liegt immer im Material
    if zone.art == "vertiefung":
        return float(w["offset_mm"]), SEITEN[0]
    if zone.art == "quader" and "kanten_mm" in w:
        dicke = float(np.asarray(w["kanten_mm"], dtype=float)[2])
        mitte = system.punkt_hin(np.asarray(w["mittelpunkt_mm"], dtype=float))
        n = np.asarray(normale, dtype=float)
        n = n / max(float(np.linalg.norm(n)), 1e-300)
        versatz = float(np.dot(mitte - np.asarray(ort, dtype=float), n))
        if abs(versatz) < VIERTEL * dicke:
            return 0.5 * dicke, SEITEN[0]
        return dicke, SEITEN[2] if versatz > 0.0 else SEITEN[1]
    return None
