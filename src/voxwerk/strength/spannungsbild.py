# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Spannungsbild: von Mises in MPa je Element, am Original und am optimierten Teil.

Nutzer (08.11.2026): "ohne Verformung und die Einheit in MPa", am Original und am optimierten
Teil, mit gleicher Farbskala (Roadmap 2.2).

**Was gerechnet wird.** Je Lastfall eine Lösung am Voxelmodell, zweimal: am **Original** (der
voll gefüllte Entwurfsraum, leere Zonen bleiben leer -- wie der Bezug "vorher" im Bericht) und am
**optimierten Teil** (binarisiert, Dichte über der Schwelle gleich 1, geschützte Zonen gelten als
Material -- wie im Nachweisschritt). Die Spannung steht am Elementmittelpunkt
(`elementspannungen`), von Mises ist die Vergleichsspannung des Spannungstensors. Gezeigt wird
der **Größtwert über alle Lastfälle** je Element (Hüllkurve).

**Grenzen, nicht verschwiegen.** (1) Am Voxelgitter hat der Rand Treppenstufen; Spitzen an
Kanten und Bohrungen sind bei grober Voxelkante nur grob getroffen. (2) Von Mises gilt für
isotrope Werkstoffe; das Material ist orthotrop, die Zahl ist eine **Vergleichsspannung zum
Ansehen**, kein Festigkeitsurteil -- das steht in der Festigkeitsprüfung. [A] (3) An
Lasteinleitung und Lagern stehen Spitzen der Last- und Randbedingungen.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from voxwerk.core.problem import Aufgabe
from voxwerk.fem.operator import FEOperator, erzeuge_operator, simp_skalierung
from voxwerk.material import steifigkeit
from voxwerk.strength.spannung import elementspannungen
from voxwerk.strength.versagen import von_mises_quadrat
from voxwerk.strength.zusammenhang import (
    LastknotenOhneMaterial,
    belastete_knoten_der_aufgabe,
    fehler_der_lastanbindung,
    tragende_elemente,
    verteile_unangebundene_lasten,
)

SCHWELLE = 0.5
"""Ab welcher Dichte ein Element als Material gilt (wie im Nachweisschritt)."""


def von_mises(spannungen: np.ndarray) -> np.ndarray:
    """Vergleichsspannung nach von Mises aus Voigt-Spannungen (xx, yy, zz, yz, xz, xy).

    Schub als echte Schubspannung (ohne Faktor zwei), wie `elementspannungen` ihn liefert.

    Raises:
        ValueError: wenn nicht sechs Spalten vorliegen.
    """
    s = np.asarray(spannungen, dtype=np.float64)
    if s.ndim != 2 or s.shape[1] != 6:
        raise ValueError(
            f"Die Spannungen brauchen sechs Spalten, angegeben ist die Form {s.shape}."
        )
    # Eine Herleitung, eine Stelle: dieselbe Form wie im Festigkeitskriterium des isotropen Modus.
    return np.sqrt(np.maximum(von_mises_quadrat(s), 0.0))


@dataclass(frozen=True)
class Spannungsbild:
    """Von Mises in MPa je Element (Form (nel,)), Hüllkurve über die Lastfälle."""

    original: np.ndarray
    optimiert: np.ndarray

    @property
    def skala_max(self) -> float:
        """Obere Grenze der gemeinsamen Farbskala: der größere der beiden Höchstwerte."""
        return float(max(self.original.max(initial=0.0), self.optimiert.max(initial=0.0)))


def _huellkurve(
    aufgabe: Aufgabe,
    dichte: np.ndarray,
    material: np.ndarray,
    vorlage: FEOperator | None = None,
) -> np.ndarray:
    """Größte Vergleichsspannung je Element über alle Lastfälle; leere Elemente sind 0."""
    # Lose Teile (nicht am Lager) tragen nichts und machen das System singulär; sie entfallen vor
    # dem Lösen (`strength/zusammenhang.py`). Last an einem losen Teil lässt sich nicht lösen.
    tragend = tragende_elemente(
        aufgabe.gitter,
        material,
        aufgabe.gestuetzte_dofs,
        belastete_knoten_der_aufgabe(aufgabe),
        geschuetzt=aufgabe.zonen.fest,
        schraeg=aufgabe.schraeg,
    )
    try:
        aufgabe, _umgelegt = verteile_unangebundene_lasten(aufgabe, material, tragend)
    except LastknotenOhneMaterial as fehler:
        raise ValueError(str(fehler)) from fehler
    fehler = fehler_der_lastanbindung(aufgabe, material, tragend)
    if fehler is not None:
        raise ValueError(str(fehler))
    dichte = np.where(tragend, dichte, 0.0)
    material = tragend
    operator = erzeuge_operator(
        aufgabe.gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        aufgabe.federn,
        vorlage,
        aktiv=~aufgabe.zonen.leer,
        schraeg=aufgabe.schraeg,
        kontakt=aufgabe.bolzenkontakt,
    )
    skalierung = simp_skalierung(dichte, e_min=1e-9, strafexponent=1.0)
    ergebnis = np.zeros(aufgabe.gitter.nel, dtype=np.float64)
    # Eine Matrix und eine Zerlegung fuer alle Lastfaelle.
    lasten = [f.kraft_bei(dichte) for f in aufgabe.lastfaelle]
    for u in operator.loese_mehrere(skalierung, lasten):
        wert = von_mises(elementspannungen(operator, u))
        ergebnis = np.maximum(ergebnis, wert)
    return ergebnis * material


def spannungsbild(
    aufgabe: Aufgabe,
    dichte: np.ndarray,
    schwelle: float = SCHWELLE,
    vorlage: FEOperator | None = None,
    *,
    original: np.ndarray | None = None,
    optimiert: np.ndarray | None = None,
) -> Spannungsbild:
    """Von Mises am Original und am optimierten Teil.

    Args:
        aufgabe: Gitter, Zonen, Lastfälle, Lager und Werkstoff.
        dichte: Das volle Dichtefeld des Ergebnisses, Form (nel,).
        schwelle: Ab welcher Dichte ein Element als Material gilt.
        vorlage: Ein Operator derselben Aufgabe (der der Optimierung): Mit ihm entsteht der
            Operator hier ohne neues Nichtnullmuster (`erzeuge_operator`). Passt er nicht zu
            Gitter, Lagern und Federn, wird er nicht benutzt; das Ergebnis aendert er nie.

    Raises:
        ValueError: bei falscher Länge des Dichtefelds oder unbrauchbarer Schwelle.
    """
    gitter = aufgabe.gitter
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.size != gitter.nel:
        raise ValueError(
            f"Das Dichtefeld braucht {gitter.nel} Elemente, angegeben sind {rho.size}."
        )
    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Schwelle muss zwischen 0 und 1 liegen, angegeben ist {schwelle}.")

    voll = np.where(aufgabe.zonen.leer, 0.0, 1.0)
    materiell = ((rho > schwelle) | aufgabe.zonen.fest) & ~aufgabe.zonen.leer
    return Spannungsbild(
        original=original
        if original is not None
        else _huellkurve(aufgabe, voll, voll > 0.0, vorlage),
        optimiert=optimiert
        if optimiert is not None
        else _huellkurve(aufgabe, materiell.astype(np.float64), materiell, vorlage),
    )


def werte_am_netz(punkte: np.ndarray, wert_je_element: np.ndarray, gitter) -> np.ndarray:
    """Elementwerte auf Netzpunkte übertragen (für das gefärbte Bauteil).

    Je Punkt der Mittelwert der **tragenden** (Wert > 0) Elemente unter den acht, die den
    nächsten Gitterknoten umgeben. Leere Nachbarn zählen nicht: Am Rand des Bauteils würde sonst
    jede Spannung zur Hälfte mit Null gemittelt. Punkte ohne tragende Nachbarn bekommen 0;
    Punkte außerhalb des Gitters werden zum Rand gezogen.
    """
    p = np.asarray(punkte, dtype=np.float64).reshape(-1, 3)
    feld = np.asarray(wert_je_element, dtype=np.float64).reshape(
        gitter.nelz, gitter.nely, gitter.nelx
    )
    knoten = np.rint((p - np.asarray(gitter.ursprung_mm)) / gitter.h_mm).astype(np.int64)
    summe = np.zeros(len(p))
    anzahl = np.zeros(len(p))
    for dz in (-1, 0):
        for dy in (-1, 0):
            for dx in (-1, 0):
                ix = np.clip(knoten[:, 0] + dx, 0, gitter.nelx - 1)
                iy = np.clip(knoten[:, 1] + dy, 0, gitter.nely - 1)
                iz = np.clip(knoten[:, 2] + dz, 0, gitter.nelz - 1)
                w = feld[iz, iy, ix]
                traegt = w > 0.0
                summe += np.where(traegt, w, 0.0)
                anzahl += traegt
    return np.divide(summe, anzahl, out=np.zeros(len(p)), where=anzahl > 0)


def schreibe_spannungsbild(datei, bild: Spannungsbild, gitter) -> None:
    """Legt das Spannungsbild mit den Gitterangaben ab (`.npz`)."""
    np.savez_compressed(
        datei,
        original=bild.original.astype(np.float32),
        optimiert=bild.optimiert.astype(np.float32),
        nelx=gitter.nelx,
        nely=gitter.nely,
        nelz=gitter.nelz,
        h_mm=gitter.h_mm,
        ursprung_mm=np.asarray(gitter.ursprung_mm, dtype=np.float64),
    )


def lies_spannungsbild(datei):
    """Liest `schreibe_spannungsbild` zurück: ``(Spannungsbild, Gitter)``.

    Raises:
        ValueError: wenn die Datei fehlt oder nicht lesbar ist.
    """
    from pathlib import Path

    from voxwerk.core import Gitter

    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Spannungsdatei '{pfad}' gibt es nicht.")
    try:
        with np.load(pfad) as d:
            gitter = Gitter(
                int(d["nelx"]),
                int(d["nely"]),
                int(d["nelz"]),
                float(d["h_mm"]),
                tuple(float(x) for x in d["ursprung_mm"]),
            )
            bild = Spannungsbild(
                original=np.asarray(d["original"], dtype=np.float64),
                optimiert=np.asarray(d["optimiert"], dtype=np.float64),
            )
    except (OSError, KeyError, ValueError) as fehler:
        raise ValueError(f"Die Spannungsdatei '{pfad}' ist nicht lesbar: {fehler}") from fehler
    return bild, gitter
