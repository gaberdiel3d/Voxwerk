"""Vom Dichtefeld zum druckbaren Netz: Isoflaeche, Glaettung, Pruefung.

Konzept, "Nachbearbeitung": "Schwelle per Bisektion so, dass das Netzvolumen
dem Zielvolumen plus dem Voxelvolumen der geschuetzten Zonen entspricht (das
Dichtefeld enthaelt die festen Elemente mit Dichte 1). Isoflaeche per Marching
Cubes (scikit-image), Taubin-Glaettung (trimesh; weniger Schrumpfung als
Laplace-Glaettung), Reparatur, Netzpruefung (wasserdicht, Mindestdurchmesser
je Schicht ...)."

Konzept, M3: "Schwelle per Bisektion auf das geglaettete Netzvolumen
(Marching Cubes interpoliert zwischen Elementmitten, deshalb nicht auf die
Voxelzahl); Polster um das Feld; Flaechen nach aussen; Taubin."

**Keine Reparatur mit pymeshfix.** Das Paket steht unter AGPL-3 und wuerde die
Weitergabe einschraenken; entschieden am 04.10.2026, siehe `docs/befunde.md`.
An seine Stelle tritt `pruefe_netz`: Mit Polster liefert Marching Cubes ein
geschlossenes Netz, und wenn doch einmal nicht, wird das gemeldet statt still
geflickt.

Drei Punkte, an denen sich hier leicht ein Fehler einnistet:

1. **Das Polster.** Ohne eine Lage Nullen rings um das Feld schneidet die
   Isoflaeche den Rand an und das Netz ist offen. Das Konzept fuehrt das
   eigens unter den Fallstricken.
2. **Die Lage.** Das Dichtefeld sitzt auf den Element**mitten**. Marching
   Cubes zaehlt in Feldindizes; zwischen beiden liegt eine halbe Voxelkante.
3. **Die Achsenreihenfolge.** Das Feld hat die Form (nelz, nely, nelx), die
   Eckpunkte kommen in derselben Reihenfolge zurueck und muessen auf
   (x, y, z) gedreht werden.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from strukturoptimierer.core.problem import Gitter

# Interne Konstanten (Konzept: "Interne Programmkonstanten sind im Konzept
# dokumentiert und stehen im Bericht").
#
# Taubin wechselt zwei Schritte ab: einen glaettenden mit `lamb` und einen
# aufweitenden mit `nu`. Weil der zweite das Schrumpfen des ersten wieder
# aufhebt, bleibt das Bauteil nahe an seiner Groesse -- das ist der Grund,
# warum das Konzept Taubin und nicht Laplace vorsieht. Die Werte sind die
# ueblichen aus der Veroeffentlichung von Taubin.
GLAETTUNGSSCHRITTE = 10
TAUBIN_LAMBDA = 0.5
TAUBIN_NU = 0.53

# Grenzen und Schrittzahl der Bisektion auf die Schwelle.
SCHWELLE_MIN = 1e-4
SCHWELLE_MAX = 1.0 - 1e-4
BISEKTION_SCHRITTE = 60
BISEKTION_TOLERANZ = 1e-4


def _feld_in_gitterform(dichte: np.ndarray, gitter: Gitter) -> np.ndarray:
    """Bringt ein Dichtefeld auf die Form (nelz, nely, nelx)."""
    werte = np.asarray(dichte, dtype=np.float64)
    if werte.ndim == 1:
        if werte.size != gitter.nel:
            raise ValueError(
                f"Das Dichtefeld hat {werte.size} Werte, das Gitter {gitter.nel} Elemente."
            )
        return werte.reshape(gitter.nelz, gitter.nely, gitter.nelx)
    if werte.shape != (gitter.nelz, gitter.nely, gitter.nelx):
        raise ValueError(
            f"Das Dichtefeld hat die Form {werte.shape}, erwartet wird "
            f"{(gitter.nelz, gitter.nely, gitter.nelx)}."
        )
    return werte


def zu_netz(
    dichte: np.ndarray,
    gitter: Gitter,
    schwelle: float = 0.5,
    glaettungsschritte: int = GLAETTUNGSSCHRITTE,
):
    """Erzeugt aus dem Dichtefeld ein geschlossenes, geglaettetes Dreiecksnetz.

    Args:
        dichte: Volles Dichtefeld, Form (nel,) oder (nelz, nely, nelx).
        gitter: Das Voxelgitter.
        schwelle: Ab welcher Dichte Material beginnt.
        glaettungsschritte: Zahl der Taubin-Schritte; 0 laesst die Isoflaeche
            unberuehrt.

    Returns:
        Ein `trimesh.Trimesh` in Millimetern, im Koordinatensystem des
        Gitters.

    Raises:
        ValueError: wenn die Schwelle nicht zwischen 0 und 1 liegt oder das
            Feld nach der Schwelle kein Material mehr enthaelt.
    """
    import trimesh
    from skimage import measure

    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Schwelle muss zwischen 0 und 1 liegen, angegeben ist {schwelle}.")
    if glaettungsschritte < 0:
        raise ValueError(
            f"Die Zahl der Glaettungsschritte darf nicht negativ sein, angegeben ist "
            f"{glaettungsschritte}."
        )
    feld = _feld_in_gitterform(dichte, gitter)
    if not np.any(feld >= schwelle):
        raise ValueError(
            f"Bei der Schwelle {schwelle} bleibt kein Material uebrig. Pruefe das Ergebnis "
            "der Optimierung und die Zielmasse."
        )

    # Polster aus Nullen: Sonst schneidet die Isoflaeche den Feldrand an und
    # das Netz bleibt offen.
    gepolstert = np.pad(feld, 1, mode="constant", constant_values=0.0)
    h = gitter.h_mm
    ecken, dreiecke, _normalen, _werte = measure.marching_cubes(
        gepolstert, level=schwelle, spacing=(h, h, h)
    )

    # Die Eckpunkte kommen als (z, y, x) und zaehlen im gepolsterten Feld.
    # Der gepolsterte Index p gehoert zur Elementmitte (p - 1 + 0,5) * h, also
    # liegt der Punkt bei (p - 0,5) * h -- plus dem Ursprung des Gitters.
    punkte = ecken[:, ::-1] - 0.5 * h
    punkte = punkte + np.asarray(gitter.ursprung_mm, dtype=np.float64)

    netz = trimesh.Trimesh(vertices=punkte, faces=dreiecke, process=True)
    # Flaechen nach aussen: Zeigen sie nach innen, ist das Volumen negativ.
    if netz.volume < 0.0:
        netz.invert()
    if glaettungsschritte > 0:
        trimesh.smoothing.filter_taubin(
            netz, lamb=TAUBIN_LAMBDA, nu=TAUBIN_NU, iterations=glaettungsschritte
        )
    return netz


def schwelle_fuer_volumen(
    dichte: np.ndarray,
    gitter: Gitter,
    zielvolumen_mm3: float,
    glaettungsschritte: int = GLAETTUNGSSCHRITTE,
    toleranz: float = BISEKTION_TOLERANZ,
) -> float:
    """Sucht die Schwelle, bei der das **geglaettete** Netz das Ziel trifft.

    Konzept: "Marching Cubes interpoliert zwischen Elementmitten, deshalb
    nicht auf die Voxelzahl" -- die Schwelle wird also am Netz bestimmt, nicht
    am Dichtefeld. Und weil die Glaettung das Volumen noch einmal aendert,
    gehoert sie in die Bisektion hinein.

    Raises:
        ValueError: wenn das Zielvolumen ausserhalb dessen liegt, was sich mit
            einer Schwelle zwischen 0 und 1 erreichen laesst. Ein stilles
            Verfehlen waere schlimmer als ein Abbruch.
    """
    if not math.isfinite(zielvolumen_mm3) or zielvolumen_mm3 <= 0.0:
        raise ValueError(f"Das Zielvolumen muss positiv sein, angegeben ist {zielvolumen_mm3}.")

    def volumen(schwelle: float) -> float:
        return float(zu_netz(dichte, gitter, schwelle, glaettungsschritte).volume)

    gross = volumen(SCHWELLE_MIN)  # niedrige Schwelle, viel Material
    klein = volumen(SCHWELLE_MAX)
    if zielvolumen_mm3 > gross:
        raise ValueError(
            f"Das Zielvolumen {zielvolumen_mm3:.4g} mm^3 ist nicht erreichbar: Selbst bei der "
            f"niedrigsten Schwelle hat das Netz nur {gross:.4g} mm^3. Pruefe die "
            "Gewichtsreduktion und die Groesse des Entwurfsraums."
        )
    if zielvolumen_mm3 < klein:
        raise ValueError(
            f"Das Zielvolumen {zielvolumen_mm3:.4g} mm^3 ist nicht erreichbar: Selbst bei der "
            f"hoechsten Schwelle hat das Netz noch {klein:.4g} mm^3. Das deutet auf feste "
            "Zonen hin, die mehr Material binden als das Ziel vorsieht."
        )

    unten, oben = SCHWELLE_MIN, SCHWELLE_MAX
    for _ in range(BISEKTION_SCHRITTE):
        mitte = 0.5 * (unten + oben)
        if volumen(mitte) > zielvolumen_mm3:
            unten = mitte
        else:
            oben = mitte
        if oben - unten < toleranz:
            break
    return 0.5 * (unten + oben)


@dataclass(frozen=True)
class Netzbefund:
    """Was die Pruefung ueber ein Netz sagt."""

    wasserdicht: bool
    nach_aussen: bool
    anzahl_koerper: int
    anzahl_dreiecke: int
    volumen_mm3: float
    flaeche_mm2: float
    maengel: tuple[str, ...] = ()

    @property
    def in_ordnung(self) -> bool:
        """Kein Mangel gefunden."""
        return not self.maengel


def pruefe_netz(netz) -> Netzbefund:
    """Prueft ein Netz auf das, was ein druckbares Bauteil braucht.

    Konzept, M3, Tests: "Netz wasserdicht". Dazu kommen zwei Dinge, die
    genauso wichtig sind und sonst erst spaeter auffielen: dass die Flaechen
    nach aussen zeigen, und dass das Ergebnis **ein** Koerper ist und nicht
    mehrere lose Teile.
    """
    wasserdicht = bool(netz.is_watertight)
    volumen = float(netz.volume)
    koerper = int(netz.body_count)
    maengel: list[str] = []
    if not wasserdicht:
        maengel.append(
            "Das Netz ist nicht wasserdicht. So laesst es sich weder vernetzen noch drucken."
        )
    if volumen <= 0.0:
        maengel.append("Das Netz hat kein positives Volumen -- seine Flaechen zeigen nach innen.")
    if koerper != 1:
        maengel.append(
            f"Das Netz besteht aus {koerper} losen Teilen. Ein druckbares Bauteil ist "
            "zusammenhaengend; abgesprengte Bruchstuecke deuten auf eine zu hohe "
            "Gewichtsreduktion hin."
        )
    return Netzbefund(
        wasserdicht=wasserdicht,
        nach_aussen=volumen > 0.0,
        anzahl_koerper=koerper,
        anzahl_dreiecke=int(len(netz.faces)),
        volumen_mm3=volumen,
        flaeche_mm2=float(netz.area),
        maengel=tuple(maengel),
    )
