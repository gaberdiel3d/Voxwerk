# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Auswahlobjekte: aus Geometrie werden Knoten- und Elementmengen.

Konzept, "Voxelisierung und Auswahlobjekte":

- "Auswahlobjekte (Zylinder, Hohlzylinder, Quader, Ebene, Marker-Datei) liefern
  Elementmengen (geschuetzte Bereiche) oder Knotenmengen (Lager, Kraftflaechen)."
- "Flaechenauswahlen (Zylinder, Ebene, Marker-Datei) nehmen die Knoten
  materieller Elemente (fest oder aktiv) im Abstand von hoechstens einer
  Voxelkante zur Flaeche; Volumenauswahlen (Hohlzylinder, Quader) nehmen die
  Elemente, deren Mittelpunkt innen liegt."
- "Zylinder haben eine Laenge, damit keine anderen Bohrungen auf derselben
  Achse mitgenommen werden."
- "Pruefung: Jede Auswahl muss mindestens einen Knoten oder ein Element
  treffen, sonst Abbruch mit dem Namen der Auswahl."

Alle Koordinaten im Druckkoordinatensystem und in mm.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np

from voxwerk.core.problem import Gitter


def _normierte_achse(achse, feldname: str = "achse") -> np.ndarray:
    """Prueft eine Achse und normiert sie."""
    vektor = np.asarray(achse, dtype=np.float64).ravel()
    if vektor.size != 3:
        raise ValueError(f"Die {feldname} braucht drei Werte, angegeben sind {vektor.size}.")
    if not np.all(np.isfinite(vektor)):
        raise ValueError(f"Die {feldname} enthält einen nicht endlichen Wert: {vektor}.")
    laenge = float(np.linalg.norm(vektor))
    if laenge < 1e-12:
        raise ValueError(f"Die {feldname} darf nicht der Nullvektor sein.")
    return vektor / laenge


def _punkt(punkt, feldname: str) -> np.ndarray:
    """Prueft einen Punkt."""
    p = np.asarray(punkt, dtype=np.float64).ravel()
    if p.size != 3:
        raise ValueError(f"Der Punkt {feldname} braucht drei Werte, angegeben sind {p.size}.")
    if not np.all(np.isfinite(p)):
        raise ValueError(f"Der Punkt {feldname} enthält einen nicht endlichen Wert: {p}.")
    return p


def _mm(wert: float) -> str:
    """Eine Länge für Meldungen: höchstens vier gültige Stellen, keine Exponentialschreibweise."""
    w = float(wert)
    return "0" if abs(w) < 5e-5 else f"{w:.4f}".rstrip("0").rstrip(".")


def _ort(punkt) -> str:
    """Ein Punkt für Meldungen: (x, y, z) in lesbaren Zahlen."""
    return "(" + ", ".join(_mm(x) for x in np.asarray(punkt, dtype=np.float64).ravel()) + ")"


def _pruefe_positiv(wert: float, feldname: str) -> float:
    if not math.isfinite(wert) or wert <= 0.0:
        raise ValueError(f"{feldname} muss eine positive Zahl sein, angegeben ist {wert}.")
    return float(wert)


class Auswahl(ABC):
    """Gemeinsame Oberklasse aller Auswahlobjekte."""

    name: str

    @abstractmethod
    def _beschreibung(self) -> str:
        """Kurze Beschreibung fuer Fehlermeldungen."""

    def _leer(self, was: str) -> str:
        return (
            f"Die Auswahl '{self.name}' ({self._beschreibung()}) trifft {was}. "
            "Prüfe Lage, Größe und Einheiten -- alle Angaben in mm und im "
            "CAD-Koordinatensystem."
        )


class Flaechenauswahl(Auswahl):
    """Auswahl, die Knoten liefert: Lager und Kraftflaechen.

    Genommen werden die Knoten **materieller** Elemente (fest oder aktiv) im
    Abstand von hoechstens einer Voxelkante zur Flaeche.
    """

    @abstractmethod
    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Abstand jedes Punktes zur Flaeche, Form (n,).

        Punkte, die ausserhalb der begrenzten Flaeche liegen (etwa neben einem
        Zylinderabschnitt), bekommen unendlich.
        """

    def zonenabstand(self, punkte: np.ndarray) -> np.ndarray:
        """Abstand zum begrenzten Flächenstück, auch jenseits seiner Grenzen; für die Ausnahmezone.

        `abstand` ist außerhalb der Grenzen unendlich, damit die Knotenwahl keine andere Fläche
        auf derselben Achse oder Ebene mitnimmt. Die Zone um Lager und Last wächst im Voxelmodell
        aber in alle Richtungen um die getroffenen Elemente, auch über das Ende einer Bohrung
        hinaus auf ihren Boden. Ohne diesen Abstand lag der Boden einer Sacklochbohrung am Netz
        nie in der Zone, und seine singuläre Ecke bestimmte die Auslastung (Torsion an der
        x-Achse, 17.12.2026). Auswahlen ohne harte Grenze (Netzflächen) messen ohnehin so.
        """
        return self.abstand(punkte)

    def abstand_bis(self, punkte: np.ndarray, grenze_mm: float) -> np.ndarray:
        """Wie `abstand`, aber nur bis `grenze_mm` genau; weiter weg darf unendlich stehen.

        Für Auswahlen, bei denen der Abstand teuer ist (`Flaechenstueck`); die anderen rechnen
        ihn ohnehin für alle Punkte.
        """
        del grenze_mm
        return self.abstand(punkte)

    def knoten(self, gitter: Gitter, materiell: np.ndarray) -> np.ndarray:
        """Die getroffenen Knotennummern, aufsteigend.

        Raises:
            ValueError: wenn kein Knoten getroffen wird.
        """
        koordinaten = gitter.knotenkoordinaten()
        in_frage = gitter.materielle_knoten(materiell)
        nah = self.abstand_bis(koordinaten, gitter.h_mm) <= gitter.h_mm
        treffer = np.flatnonzero(nah & in_frage)
        if treffer.size == 0:
            nur_nah = int(np.count_nonzero(nah))
            zusatz = (
                " Es liegen zwar Knoten nah genug, aber keiner hängt an einem materiellen "
                "Element -- die Fläche liegt im Leeren."
                if nur_nah
                else ""
            )
            raise ValueError(self._leer("keinen Knoten") + zusatz)
        return treffer

    def freiheitsgrade(self, gitter: Gitter, materiell: np.ndarray) -> np.ndarray:
        """Alle drei Freiheitsgrade der getroffenen Knoten.

        Konzept: "Lager: Alle drei Freiheitsgrade der Knoten der Auswahl sind
        gesperrt."
        """
        return gitter.freiheitsgrade(self.knoten(gitter, materiell))


class Volumenauswahl(Auswahl):
    """Auswahl, die Elemente liefert: geschuetzte Bereiche.

    Genommen werden die Elemente, deren **Mittelpunkt** innen liegt.
    """

    @abstractmethod
    def enthaelt(self, punkte: np.ndarray) -> np.ndarray:
        """Boolesche Maske (n,): Liegt der Punkt im Bereich?"""

    def elemente(self, gitter: Gitter) -> np.ndarray:
        """Boolesche Maske (nel,) der getroffenen Elemente.

        Raises:
            ValueError: wenn kein Element getroffen wird.
        """
        maske = self.enthaelt(gitter.elementmittelpunkte())
        if not np.any(maske):
            zusatz = ""
            if np.any(self.enthaelt(gitter.knotenkoordinaten())):
                # **Sie liegt im Gitter, nur zu dünn** (Discord, 13.12.2026): Ecken von Elementen
                # liegen in ihr, Mittelpunkte nicht. Der Nutzer half sich mit kleineren Voxeln,
                # die Meldung hatte das nicht gesagt.
                h = gitter.h_mm
                zusatz = (
                    " Sie berührt Elemente, aber kein Elementmittelpunkt liegt in ihr: Sie ist "
                    f"dort dünner als eine Voxelkante ({_mm(h)} mm) oder reicht weniger als eine "
                    f"halbe Voxelkante ({_mm(h / 2.0)} mm) ins Bauteil. Abhilfe: die Auswahl "
                    f"dicker machen (Offset mindestens {_mm(2.0 * h)} mm) oder eine kleinere "
                    "Voxelkante wählen."
                )
            raise ValueError(self._leer("kein Element") + zusatz)
        return maske


# --------------------------------------------------------------------------- #
# Zylinder: Flaechenauswahl (Bohrungswandung)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Zylinder(Flaechenauswahl):
    """Die Mantelflaeche eines Zylinders -- die Wandung einer Bohrung.

    Konzept: "Zylinder (Bohrung: Mittelpunkt, Achse, Radius)" und "Zylinder
    haben eine Laenge, damit keine anderen Bohrungen auf derselben Achse
    mitgenommen werden". Der Mittelpunkt ist die Mitte der Laenge.
    """

    name: str
    mittelpunkt_mm: np.ndarray
    achse: np.ndarray
    radius_mm: float
    laenge_mm: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "mittelpunkt_mm", _punkt(self.mittelpunkt_mm, "mittelpunkt_mm"))
        object.__setattr__(self, "achse", _normierte_achse(self.achse))
        object.__setattr__(self, "radius_mm", _pruefe_positiv(self.radius_mm, "radius_mm"))
        object.__setattr__(self, "laenge_mm", _pruefe_positiv(self.laenge_mm, "laenge_mm"))

    def _beschreibung(self) -> str:
        return (
            f"Zylinderfläche, Mitte {_ort(self.mittelpunkt_mm)}, Radius {self.radius_mm} mm, "
            f"Länge {self.laenge_mm} mm"
        )

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Abstand zur Mantelflaeche; unendlich ausserhalb der Laenge."""
        relativ = np.atleast_2d(np.asarray(punkte, dtype=np.float64)) - self.mittelpunkt_mm
        laengs = relativ @ self.achse
        quer = relativ - np.outer(laengs, self.achse)
        radial = np.linalg.norm(quer, axis=1)

        abstand = np.abs(radial - self.radius_mm)
        ausserhalb = np.abs(laengs) > self.laenge_mm / 2.0
        abstand[ausserhalb] = np.inf
        return abstand

    def zonenabstand(self, punkte: np.ndarray) -> np.ndarray:
        laengs, radial = _laengs_und_radial(punkte, self.mittelpunkt_mm, self.achse)
        return _abstand_zur_mantellinie(
            laengs, radial, self.radius_mm, self.radius_mm, self.laenge_mm
        )


# --------------------------------------------------------------------------- #
# Kegel: Flaechenauswahl (Senkung)
# --------------------------------------------------------------------------- #


def _laengs_und_radial(
    punkte: np.ndarray, mittelpunkt: np.ndarray, achse: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Lage längs der Achse (ab der Mitte) und Abstand von der Achse, je Punkt."""
    relativ = np.atleast_2d(np.asarray(punkte, dtype=np.float64)) - mittelpunkt
    laengs = relativ @ achse
    radial = np.linalg.norm(relativ - np.outer(laengs, achse), axis=1)
    return laengs, radial


def _radius_bei(laengs: np.ndarray, anfang: float, ende: float, laenge: float) -> np.ndarray:
    """Der Radius einer Kegelfläche an der Stelle `laengs`, linear zwischen den Enden."""
    return anfang + (ende - anfang) * (laengs / laenge + 0.5)


def _abstand_zur_mantellinie(
    laengs: np.ndarray, radial: np.ndarray, anfang: float, ende: float, laenge: float
) -> np.ndarray:
    """Abstand zur begrenzten Mantelfläche eines Drehkörpers, auch jenseits ihrer Enden.

    In der Ebene durch die Achse ist die Fläche die Strecke von (-L/2, r_anfang) nach
    (L/2, r_ende); der Abstand eines Punktes (laengs, radial) zu ihr ist der zur Fläche.
    """
    a = np.array([-0.5 * laenge, anfang])
    d = np.array([laenge, ende - anfang])
    relativ = np.column_stack([laengs, radial]) - a
    t = np.clip(relativ @ d / float(d @ d), 0.0, 1.0)
    return np.linalg.norm(relativ - np.outer(t, d), axis=1)


@dataclass(frozen=True)
class Kegel(Flaechenauswahl):
    """Die Mantelfläche eines Kegelstumpfs -- die Fläche einer Senkung.

    `radius_anfang_mm` gilt bei `mittelpunkt - achse * laenge / 2`, `radius_ende_mm` bei
    `mittelpunkt + achse * laenge / 2`. Wie beim Zylinder begrenzt die Länge die Fläche, damit
    keine andere Fläche auf derselben Achse mitgenommen wird.
    """

    name: str
    mittelpunkt_mm: np.ndarray
    achse: np.ndarray
    radius_anfang_mm: float
    radius_ende_mm: float
    laenge_mm: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "mittelpunkt_mm", _punkt(self.mittelpunkt_mm, "mittelpunkt_mm"))
        object.__setattr__(self, "achse", _normierte_achse(self.achse))
        for feld in ("radius_anfang_mm", "radius_ende_mm", "laenge_mm"):
            object.__setattr__(self, feld, _pruefe_positiv(getattr(self, feld), feld))

    def _beschreibung(self) -> str:
        return (
            f"Kegelfläche, Mitte {_ort(self.mittelpunkt_mm)}, Radius {self.radius_anfang_mm} bis "
            f"{self.radius_ende_mm} mm, Länge {self.laenge_mm} mm"
        )

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Senkrechter Abstand zur Mantelfläche; unendlich außerhalb der Länge.

        In der Ebene durch die Achse ist die Mantelfläche eine Gerade mit der Steigung
        `(r_ende - r_anfang) / laenge`; der radiale Abstand mal cos(alpha) ist der senkrechte.
        """
        laengs, radial = _laengs_und_radial(punkte, self.mittelpunkt_mm, self.achse)
        r = _radius_bei(laengs, self.radius_anfang_mm, self.radius_ende_mm, self.laenge_mm)
        steigung = (self.radius_ende_mm - self.radius_anfang_mm) / self.laenge_mm
        abstand = np.abs(radial - r) / math.sqrt(1.0 + steigung * steigung)
        abstand[np.abs(laengs) > self.laenge_mm / 2.0] = np.inf
        return abstand

    def zonenabstand(self, punkte: np.ndarray) -> np.ndarray:
        laengs, radial = _laengs_und_radial(punkte, self.mittelpunkt_mm, self.achse)
        return _abstand_zur_mantellinie(
            laengs, radial, self.radius_anfang_mm, self.radius_ende_mm, self.laenge_mm
        )


# --------------------------------------------------------------------------- #
# Ebene: Flaechenauswahl
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Ebene(Flaechenauswahl):
    """Eine Ebene durch einen Punkt mit einer Normalen, **unbegrenzt oder auf ein Stück begrenzt**.

    Ohne `begrenzung` ist die Ebene unendlich: Sie trifft **jede** Stelle des Bauteils, die auf ihr
    liegt. Das ist gemeint, wenn ein Mensch eine Ebene in die Datei schreibt (etwa die Bodenfläche
    eines Blocks); aus einem Klick im Fenster entsteht dagegen eine Ebene **mit** Begrenzung, damit
    nur das angeklickte Flächenstück zählt. Im M8-Test sperrten zwei unbegrenzte Ebenen 5.304 Knoten
    über das ganze Wandwinkel-Bauteil, auch dort, wo gar nichts angeklickt war (24.11.2026).

    `begrenzung` ist ein Quader um das Stück; dessen dritte Achse steht auf der Ebene und seine
    Dicke muss nur die Knotenwahl (eine Voxelkante) überdecken.
    """

    name: str
    punkt_mm: np.ndarray
    normale: np.ndarray
    begrenzung: Quader | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "punkt_mm", _punkt(self.punkt_mm, "punkt_mm"))
        object.__setattr__(self, "normale", _normierte_achse(self.normale, "normale"))

    def _beschreibung(self) -> str:
        zusatz = (
            "" if self.begrenzung is None else f", begrenzt auf {self.begrenzung._beschreibung()}"
        )
        return f"Ebene durch {self.punkt_mm} mit Normale {self.normale}{zusatz}"

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Senkrechter Abstand zur Ebene; außerhalb der Begrenzung unendlich."""
        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64))
        abstand = np.abs((p - self.punkt_mm) @ self.normale)
        if self.begrenzung is not None:
            abstand = np.where(self.begrenzung.enthaelt(p), abstand, np.inf)
        return abstand

    def zonenabstand(self, punkte: np.ndarray) -> np.ndarray:
        """Senkrechter Abstand und, außerhalb der Begrenzung, der seitliche Überstand dazu.

        Der Lotfußpunkt auf der Ebene wird gegen den Quader gemessen; seine Dicke senkrecht zur
        Ebene ist nur die Fangweite der Knotenwahl und zählt so nicht mit, wenn eine Achse des
        Quaders auf der Ebene steht (so legt das Fenster ihn an).
        """
        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64))
        senkrecht = (p - self.punkt_mm) @ self.normale
        if self.begrenzung is None:
            return np.abs(senkrecht)
        fuss = p - np.outer(senkrecht, self.normale) - self.begrenzung.mittelpunkt_mm
        b = self.begrenzung
        ueber = np.maximum(np.abs(fuss @ b.achsen.T) - b.halbe_kanten_mm, 0.0)
        return np.hypot(senkrecht, np.linalg.norm(ueber, axis=1))


# --------------------------------------------------------------------------- #
# Markerdatei: Flaechenauswahl
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Markerflaeche(Flaechenauswahl):
    """Eine Flaeche als Netz, aus einer STL-Datei.

    Konzept: "oder eine Marker-Datei (STL der Flaeche)". Das Netz braucht nicht
    geschlossen zu sein -- gemessen wird der Abstand zur Oberflaeche, nicht
    innen gegen aussen.
    """

    name: str
    netz: object  # trimesh.Trimesh; nicht typisiert, damit der Import optional bleibt

    def _beschreibung(self) -> str:
        anzahl = len(getattr(self.netz, "faces", []))
        return f"Markerflaeche aus einem Netz mit {anzahl} Dreiecken"

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Abstand zur naechsten Stelle der Flaeche.

        Vorgefiltert ueber den umschliessenden Quader: Punkte weit weg bekommen
        unendlich, ohne dass fuer sie gerechnet wird. Die genaue Abfrage ist
        teuer (Punkte mal Dreiecke).
        """
        import trimesh  # noqa: PLC0415

        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64))
        unten, oben = np.asarray(self.netz.bounds[0]), np.asarray(self.netz.bounds[1])
        # Grosszuegiger Rand; die eigentliche Schranke setzt der Aufrufer.
        rand = float(np.max(oben - unten)) * 0.5 + 1.0
        nah = np.all((p >= unten - rand) & (p <= oben + rand), axis=1)

        abstand = np.full(p.shape[0], np.inf)
        if np.any(nah):
            _punkte, entfernung, _dreiecke = trimesh.proximity.closest_point(self.netz, p[nah])
            abstand[nah] = entfernung
        return abstand


# --------------------------------------------------------------------------- #
# Flächenstück und Flächenschale: beliebig geformte Flächen (27.11.2026)
# --------------------------------------------------------------------------- #

FLAECHENSTUECK_REICHWEITE_MM = 20.0
"""Punkte, die weiter als 20 mm außerhalb des umschließenden Quaders eines Flächenstücks liegen,
bekommen den Abstand unendlich, ohne dass für sie gerechnet wird. Gefangen wird höchstens eine
Voxelkante weit (Lager, Kraft) oder bis zur Dicke der Schale; beides liegt darunter."""

SEITENTOLERANZ_MM = 1e-9
"""Ein Punkt gilt als auf der Materialseite, wenn er höchstens so weit über der Fläche liegt
(Rundung bei Punkten auf der Fläche)."""


def _dreiecksnetz(eckpunkte, dreiecke) -> tuple[np.ndarray, np.ndarray]:
    """Prüft ein Dreiecksnetz und lässt Dreiecke ohne Fläche weg.

    Raises:
        ValueError: bei falscher Form, Werten ohne Zahl, Verweisen auf fehlende Eckpunkte oder
            wenn die Dreiecke zusammen keine Fläche haben.
    """
    p = np.asarray(eckpunkte, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3 or p.shape[0] < 3:
        raise ValueError(
            "Die Eckpunkte eines Flächenstücks brauchen je drei Werte, und es braucht mindestens "
            f"drei Eckpunkte; angegeben ist ein Feld der Form {p.shape}."
        )
    if not np.all(np.isfinite(p)):
        raise ValueError("Die Eckpunkte eines Flächenstücks enthalten einen nicht endlichen Wert.")
    d = np.asarray(dreiecke)
    if d.ndim != 2 or d.shape[1] != 3 or d.shape[0] < 1:
        raise ValueError(
            "Ein Flächenstück braucht mindestens ein Dreieck aus je drei Eckpunktnummern; "
            f"angegeben ist ein Feld der Form {d.shape}."
        )
    if not np.issubdtype(d.dtype, np.integer):
        ganz = np.all(np.isfinite(d)) and np.all(np.asarray(d, dtype=np.float64) % 1.0 == 0.0)
        if not ganz:
            raise ValueError(
                "Die Dreiecke eines Flächenstücks sind Eckpunktnummern und müssen ganze "
                "Zahlen sein."
            )
    d = d.astype(np.int64)
    if d.min() < 0 or d.max() >= len(p):
        raise ValueError(
            f"Ein Dreieck des Flächenstücks verweist auf Eckpunkt {int(d.max())}, es gibt aber nur "
            f"{len(p)} Eckpunkte (gezählt ab 0)."
        )
    ecken = p[d]
    flaeche = 0.5 * np.linalg.norm(
        np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0]), axis=1
    )
    groesse = float(np.max(np.ptp(p, axis=0)))
    behalten = flaeche > 1e-12 * max(groesse, 1.0) ** 2
    if not behalten.any():
        raise ValueError("Die Dreiecke des Flächenstücks haben zusammen keine Fläche.")
    return p, d[behalten]


@dataclass(frozen=True)
class _Netzflaeche:
    """Gemeinsamer Teil von Flächenstück und Flächenschale: das Netz und die Abstandsrechnung.

    Die Normalen der Dreiecke zeigen nach außen (aus dem Material), wie im Bauteilnetz; die
    Reihenfolge der Ecken jedes Dreiecks bestimmt sie.
    """

    name: str
    eckpunkte_mm: np.ndarray
    dreiecke: np.ndarray
    _netz: object = field(init=False, repr=False, compare=False, default=None)
    _baum: object = field(init=False, repr=False, compare=False, default=None)
    _kante_mm: float = field(init=False, repr=False, compare=False, default=0.0)

    def __post_init__(self) -> None:
        import trimesh  # noqa: PLC0415

        p, d = _dreiecksnetz(self.eckpunkte_mm, self.dreiecke)
        object.__setattr__(self, "eckpunkte_mm", p)
        object.__setattr__(self, "dreiecke", d)
        object.__setattr__(self, "_netz", trimesh.Trimesh(p, d, process=False))
        from scipy.spatial import cKDTree  # noqa: PLC0415

        object.__setattr__(self, "_baum", cKDTree(p))
        ecken = p[d]
        kanten = np.linalg.norm(ecken - np.roll(ecken, 1, axis=1), axis=2)
        object.__setattr__(self, "_kante_mm", float(kanten.max()))

    def flaeche_mm2(self) -> float:
        return float(self._netz.area)  # type: ignore[attr-defined]

    def _naechste(self, punkte: np.ndarray, reichweite_mm: float):
        """Abstand, nächster Punkt und nächstes Dreieck; außerhalb der Reichweite unendlich/-1."""
        import trimesh  # noqa: PLC0415

        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64))
        unten = self.eckpunkte_mm.min(axis=0) - reichweite_mm
        oben = self.eckpunkte_mm.max(axis=0) + reichweite_mm
        nah = np.all((p >= unten) & (p <= oben), axis=1)
        if np.isfinite(reichweite_mm) and np.any(nah):
            # **Vorauswahl über die Eckpunkte** (gemessen 27.11.2026, Kuppel, 0,5 mm Voxel: 7,4 s
            # ohne sie). Jede Stelle eines Dreiecks liegt höchstens eine Kantenlänge von einer
            # seiner Ecken entfernt; wer weiter als Reichweite plus längste Kante von allen
            # Eckpunkten weg ist, ist weiter als die Reichweite von der Fläche weg.
            nummern = np.flatnonzero(nah)
            weite, _ = self._baum.query(  # type: ignore[attr-defined]
                p[nummern], distance_upper_bound=reichweite_mm + self._kante_mm
            )
            nah[nummern[~np.isfinite(weite)]] = False
        abstand = np.full(len(p), np.inf)
        naechster = np.full((len(p), 3), np.nan)
        dreieck = np.full(len(p), -1, dtype=np.int64)
        if np.any(nah):
            ort, weite, nummer = trimesh.proximity.closest_point(self._netz, p[nah])
            abstand[nah] = weite
            naechster[nah] = ort
            dreieck[nah] = nummer
        return abstand, naechster, dreieck

    def normale_bei(self, punkte: np.ndarray) -> np.ndarray:
        """Die nach außen zeigende Normale des nächsten Dreiecks, Form (n, 3)."""
        _abstand, _ort, dreieck = self._naechste(punkte, np.inf)
        return np.asarray(self._netz.face_normals)[dreieck]  # type: ignore[attr-defined]


@dataclass(frozen=True)
class Flaechenstueck(_Netzflaeche, Flaechenauswahl):
    """Eine beliebig geformte Fläche als Dreiecksnetz -- bei STEP genau eine CAD-Fläche.

    Für Lager und Kraft auf Flächen, die weder eben noch Zylinder noch Kegel sind (Verrundung,
    Wölbung, Freiform). Gefangen werden wie bei jeder Flächenauswahl die Knoten im Abstand bis
    zu einer Voxelkante, **entlang der ganzen Fläche**; eine Ebene als Ersatz verliert dort, wo die
    Wölbung tiefer ist als eine Voxelkante, einen Teil der Fläche.
    """

    def _beschreibung(self) -> str:
        return f"Flächenstück aus {len(self.dreiecke)} Dreiecken, {self.flaeche_mm2():.1f} mm²"

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Abstand zur nächsten Stelle der Fläche; unendlich weit außerhalb (Reichweite)."""
        return self._naechste(punkte, FLAECHENSTUECK_REICHWEITE_MM)[0]

    def abstand_bis(self, punkte: np.ndarray, grenze_mm: float) -> np.ndarray:
        return self._naechste(punkte, min(float(grenze_mm), FLAECHENSTUECK_REICHWEITE_MM))[0]


@dataclass(frozen=True)
class Flaechenschale(_Netzflaeche, Volumenauswahl):
    """Der Bereich unter einem Flächenstück bis zur Tiefe `dicke_mm`, nur auf der Materialseite.

    Das ist der geschützte Bereich um eine gewölbte Fläche, wie die Wandung um eine Bohrung: Ein
    Punkt gehört dazu, wenn er höchstens `dicke_mm` von der Fläche entfernt ist und nicht über
    ihr liegt (gegen die Normale des nächsten Dreiecks). Über den Rand des Stücks hinaus gehört
    nur dazu, was schräg darunter liegt.
    """

    dicke_mm: float = 0.0

    def __post_init__(self) -> None:
        super().__post_init__()
        object.__setattr__(self, "dicke_mm", _pruefe_positiv(self.dicke_mm, "dicke_mm"))

    def _beschreibung(self) -> str:
        return (
            f"Schale {self.dicke_mm} mm unter einem Flächenstück aus {len(self.dreiecke)} Dreiecken"
        )

    def enthaelt(self, punkte: np.ndarray) -> np.ndarray:
        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64))
        abstand, ort, dreieck = self._naechste(p, self.dicke_mm)
        drin = abstand <= self.dicke_mm
        if not np.any(drin):
            return drin
        normalen = np.asarray(self._netz.face_normals)[dreieck[drin]]  # type: ignore[attr-defined]
        ueber = np.einsum("ij,ij->i", p[drin] - ort[drin], normalen)
        drin[np.flatnonzero(drin)[ueber > SEITENTOLERANZ_MM]] = False
        return drin


# --------------------------------------------------------------------------- #
# Hohlzylinder und Quader: Volumenauswahlen
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Hohlzylinder(Volumenauswahl):
    """Die Wandung um eine Bohrung, als Volumen.

    Konzept: "Hohlzylinder (Wandung um eine Bohrung)". Typische Verwendung:
    geschuetzter Bereich um ein Schraubenloch.
    """

    name: str
    mittelpunkt_mm: np.ndarray
    achse: np.ndarray
    innen_radius_mm: float
    aussen_radius_mm: float
    laenge_mm: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "mittelpunkt_mm", _punkt(self.mittelpunkt_mm, "mittelpunkt_mm"))
        object.__setattr__(self, "achse", _normierte_achse(self.achse))
        object.__setattr__(
            self, "innen_radius_mm", _pruefe_positiv(self.innen_radius_mm, "innen_radius_mm")
        )
        object.__setattr__(
            self, "aussen_radius_mm", _pruefe_positiv(self.aussen_radius_mm, "aussen_radius_mm")
        )
        object.__setattr__(self, "laenge_mm", _pruefe_positiv(self.laenge_mm, "laenge_mm"))
        if self.aussen_radius_mm <= self.innen_radius_mm:
            raise ValueError(
                f"Der Außenradius ({self.aussen_radius_mm} mm) muss größer sein als der "
                f"Innenradius ({self.innen_radius_mm} mm); sonst ist die Wandung leer."
            )

    def _beschreibung(self) -> str:
        return (
            f"Hohlzylinder, Mitte {_ort(self.mittelpunkt_mm)}, Radien {self.innen_radius_mm} bis "
            f"{self.aussen_radius_mm} mm, Länge {self.laenge_mm} mm"
        )

    def enthaelt(self, punkte: np.ndarray) -> np.ndarray:
        relativ = np.atleast_2d(np.asarray(punkte, dtype=np.float64)) - self.mittelpunkt_mm
        laengs = relativ @ self.achse
        radial = np.linalg.norm(relativ - np.outer(laengs, self.achse), axis=1)
        return (
            (radial >= self.innen_radius_mm)
            & (radial <= self.aussen_radius_mm)
            & (np.abs(laengs) <= self.laenge_mm / 2.0)
        )


@dataclass(frozen=True)
class Hohlkegel(Volumenauswahl):
    """Die Schale um eine Senkung, als Volumen.

    Innen die Senkung, außen ein Loft zwischen zwei Kreisen (Entscheidung des Nutzers,
    26.11.2026): Beide Radien sind je um den Offset größer als die der Senkung. Außen hat der Kegel
    damit denselben Winkel, und am Übergang zur Bohrung passt die Schale genau auf deren Ring.
    Senkrecht zur Kegelfläche ist die Wand `offset * cos(alpha)` dick.

    "anfang" gilt bei `mittelpunkt - achse * laenge / 2`, "ende" bei `mittelpunkt + achse *
    laenge / 2`.
    """

    name: str
    mittelpunkt_mm: np.ndarray
    achse: np.ndarray
    innen_radius_anfang_mm: float
    innen_radius_ende_mm: float
    aussen_radius_anfang_mm: float
    aussen_radius_ende_mm: float
    laenge_mm: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "mittelpunkt_mm", _punkt(self.mittelpunkt_mm, "mittelpunkt_mm"))
        object.__setattr__(self, "achse", _normierte_achse(self.achse))
        for feld in (
            "innen_radius_anfang_mm",
            "innen_radius_ende_mm",
            "aussen_radius_anfang_mm",
            "aussen_radius_ende_mm",
            "laenge_mm",
        ):
            object.__setattr__(self, feld, _pruefe_positiv(getattr(self, feld), feld))
        for ende in ("anfang", "ende"):
            innen = getattr(self, f"innen_radius_{ende}_mm")
            aussen = getattr(self, f"aussen_radius_{ende}_mm")
            if aussen <= innen:
                raise ValueError(
                    f"Der Außenradius am {ende.capitalize()} ({aussen} mm) muss größer sein als "
                    f"der Innenradius dort ({innen} mm); sonst ist die Schale leer."
                )

    def _beschreibung(self) -> str:
        return (
            f"Hohlkegel, Mitte {_ort(self.mittelpunkt_mm)}, "
            f"innen {self.innen_radius_anfang_mm} bis "
            f"{self.innen_radius_ende_mm} mm, außen {self.aussen_radius_anfang_mm} bis "
            f"{self.aussen_radius_ende_mm} mm, Länge {self.laenge_mm} mm"
        )

    def enthaelt(self, punkte: np.ndarray) -> np.ndarray:
        laengs, radial = _laengs_und_radial(punkte, self.mittelpunkt_mm, self.achse)
        innen = _radius_bei(
            laengs, self.innen_radius_anfang_mm, self.innen_radius_ende_mm, self.laenge_mm
        )
        aussen = _radius_bei(
            laengs, self.aussen_radius_anfang_mm, self.aussen_radius_ende_mm, self.laenge_mm
        )
        return (radial >= innen) & (radial <= aussen) & (np.abs(laengs) <= self.laenge_mm / 2.0)


@dataclass(frozen=True)
class Quader(Volumenauswahl):
    """Ein Quader mit eigener Ausrichtung.

    Er ist bewusst **nicht** achsparallel festgelegt: Die Angaben in der
    Konfigurationsdatei stehen im CAD-Koordinatensystem und werden ins
    Druckkoordinatensystem gedreht. Ein achsparalleler Quader waere danach
    schief, und eine achsparallele Darstellung wuerde ihn stillschweigend
    vergroessern.

    Args:
        mittelpunkt_mm: Mitte des Quaders.
        achsen: Drei Einheitsvektoren als Zeilen, die seine Kantenrichtungen
            angeben.
        halbe_kanten_mm: Halbe Kantenlaenge je Achse.
    """

    name: str
    mittelpunkt_mm: np.ndarray
    achsen: np.ndarray
    halbe_kanten_mm: np.ndarray

    def __post_init__(self) -> None:
        object.__setattr__(self, "mittelpunkt_mm", _punkt(self.mittelpunkt_mm, "mittelpunkt_mm"))

        achsen = np.asarray(self.achsen, dtype=np.float64)
        if achsen.shape != (3, 3):
            raise ValueError(
                f"Die Achsen müssen die Form (3, 3) haben, angegeben ist {achsen.shape}."
            )
        if not np.allclose(achsen @ achsen.T, np.eye(3), atol=1e-9):
            raise ValueError(
                "Die drei Achsen des Quaders müssen paarweise senkrecht und auf eins normiert sein."
            )
        object.__setattr__(self, "achsen", achsen)

        kanten = np.asarray(self.halbe_kanten_mm, dtype=np.float64).ravel()
        if kanten.size != 3 or not np.all(np.isfinite(kanten)) or np.any(kanten <= 0.0):
            raise ValueError(
                f"Die halben Kantenlängen müssen drei positive Zahlen sein, angegeben ist {kanten}."
            )
        object.__setattr__(self, "halbe_kanten_mm", kanten)

    @classmethod
    def aus_ecken(cls, name: str, unten_mm, oben_mm) -> Quader:
        """Baut einen achsparallelen Quader aus zwei gegenueberliegenden Ecken."""
        unten = _punkt(unten_mm, "unten_mm")
        oben = _punkt(oben_mm, "oben_mm")
        if np.any(oben <= unten):
            raise ValueError(
                f"Der Quader hat keine positive Ausdehnung: unten {unten}, oben {oben}."
            )
        return cls(
            name=name,
            mittelpunkt_mm=0.5 * (unten + oben),
            achsen=np.eye(3),
            halbe_kanten_mm=0.5 * (oben - unten),
        )

    def gedreht(self, drehmatrix: np.ndarray, verschiebung: np.ndarray) -> Quader:
        """Derselbe Quader im gedrehten System. Die Kantenlaengen bleiben gleich."""
        r = np.asarray(drehmatrix, dtype=np.float64)
        return Quader(
            name=self.name,
            mittelpunkt_mm=r @ self.mittelpunkt_mm + np.asarray(verschiebung, dtype=np.float64),
            achsen=self.achsen @ r.T,
            halbe_kanten_mm=self.halbe_kanten_mm,
        )

    def _beschreibung(self) -> str:
        kanten = 2.0 * self.halbe_kanten_mm
        return f"Quader um {_ort(self.mittelpunkt_mm)} mit Kanten {' x '.join(map(_mm, kanten))} mm"

    def enthaelt(self, punkte: np.ndarray) -> np.ndarray:
        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64)) - self.mittelpunkt_mm
        entlang = np.abs(p @ self.achsen.T)  # Abstand entlang jeder Kantenrichtung
        return np.all(entlang <= self.halbe_kanten_mm + 1e-12, axis=1)
