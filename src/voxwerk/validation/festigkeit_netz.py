# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Festigkeitsnachweis auf dem geglaetteten Tetraedernetz.

Konzept, Ebene 3 der Validierung: "**Auswertung.** Dieselbe
Festigkeitsformel wie in der Optimierung, aus dem Spannungstensor je
Element. Die Maximalspannung an Bohrung und Kante haengt vom Netz ab;
deshalb gilt eine feste Auswertevorschrift (Mittelung oder Abstand zur
Singularitaet)." Und: "Bei Grenzwertueberschreitung im Nachweis meldet das
Programm Auslastung und Abweichung zum Voxel-FE; das Ziel aendert es nicht."

**Warum es diese Datei gibt.** Der Nachweis aus M3 vergleicht
`Nachgiebigkeit` und `Volumen` zwischen Voxelmodell und geglaettetem Netz --
die **Festigkeit** dort fehlte, obwohl das Konzept sie verlangt. Fuer sie
prueft das Programm sonst mit demselben Verfahren, mit dem es optimiert hat:
Treppenraender und Glaettung sind in Pruefung und Optimierung dieselben, ein
Fehler darin faellt also in beiden gleich aus und bleibt unsichtbar.

**Die Auswertevorschrift haelt sich an die Physik, nicht an die Topologie**
(Entscheidung des Nutzers, 18.10.2026). Das Voxelmodell nimmt drei
Elementlagen aus und mittelt ueber Nachbarelemente -- beides in **Elementen**
gezaehlt. Auf einem Tetraedernetz waere das nicht vergleichbar, weil die
Tetraedergroesse schwankt; der Vergleich maesse dann die Vernetzung mit.
Genommen wird deshalb derselbe **physikalische** Bereich:

* **ausgenommen** ist, was naeher als `(NACHBARLAGEN + 1) * h` an Lager- oder
  Lastebene liegt. So weit reicht die Voxelzone: Ein Element an der Ebene
  spannt `[0, h]`, dazu zwei Nachbarlagen.
* **geglaettet** wird im Radius `h`, also ueber dieselbe raeumliche Weite,
  die der Nachbarmittelwert drueben hat.

Dann vergleichen beide Seiten denselben Bereich mit derselben
Glaettungsweite, und was uebrig bleibt, ist der Unterschied zwischen
Treppenrand und glattem Netz -- genau das, was der Nachweis messen soll.

**Aber `3 * h` ist kein fester physikalischer Abstand**, und das hat eine
Messung gezeigt, nicht ein Gedanke. Am Zugstab (12 x 6 x 6 mm) mit der Zone
an `h` gekoppelt:

    h (mm)   Festigkeit   Steifigkeit
      1,50        7,77 %      17,12 %
      1,00       12,50 %       8,57 %
      0,75       15,04 %       5,30 %

Die Steifigkeitsabweichung **faellt** mit feinerer Kante, die
Festigkeitsabweichung **steigt** -- und ein Diskretisierungsfehler, der mit
Verfeinerung waechst, ist keiner. Gegenprobe mit **absolut** festgehaltener
Zone (4,5 mm) und Radius (1,5 mm):

    h (mm)   Festigkeit
      1,50        7,77 %
      1,00        2,82 %
      0,75        1,78 %

Jetzt faellt sie wie die Steifigkeit. Der steigende Verlauf war vollstaendig
ein Artefakt der Vorschrift: Mit `3 * h` wird bei feinerem Gitter **naeher
an die Einspannung** herangemessen -- wo die Spannungsspitze sitzt -- und
weniger geglaettet.

**Daraus folgt:** `zone_mm` und `radius_mm` sind Parameter. Die
Voreinstellung bleibt `3 * h` beziehungsweise `h`, weil das die Zone ist,
gegen die der Nachweisschritt aus M6 das Bauteil geprueft hat -- ein
einzelner Vergleich bei der Entwurfsvoxelkante ist damit richtig bezogen.
**Wer aber eine Reihe ueber mehrere Voxelkanten rechnet, muss beide
festhalten**, sonst misst er seine eigene Vorschrift.

**Nicht dieselbe Zone wie im Nachweis am Netz** (`am_netz.ausnahmezone_mm`,
`(NACHBARLAGEN + 2) * h` seit 03.11.2026). Hier liegen Lager und Last auf
**Ebenen** an Elementflaechen, und dieselbe `zone_mm` legt auch die Lagen
des Voxelmodells fest (`auslastung_voxelmodell`): Bei `3 * h` endet die
Voxelzone genau an der Ebene im Abstand `3 * h`, beide Seiten nehmen also
denselben Bereich aus. Im Nachweis am Netz misst der Abstand zur Flaeche
einer beliebigen Auswahl, und die Voxelzone reicht dort gemessen bis 4 mm
bei 1 mm Voxelkante.

**Die Festigkeitsformel selbst wird nicht nachgebaut.** Sie kommt aus
`strength/versagen.py`, dieselbe wie in der Optimierung. Das verlangt das
Konzept woertlich, und es ist auch die einzige Art, den Vergleich zu einer
Aussage ueber das **Netz** zu machen statt zu einer ueber zwei verschieden
programmierte Formeln.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from voxwerk.strength.auswertung import NACHBARLAGEN
from voxwerk.strength.pruefung import GRENZE
from voxwerk.validation.tetraeder_fe import tetspannungen


def tetmittelpunkte(basis) -> np.ndarray:
    """Der Schwerpunkt jedes Tetraeders, Form `(n, 3)`.

    Gebraucht fuer den Abstand zu Lager- und Lastebene und als Ort fuer die
    Glaettung. Bei einem quadratischen Tetraeder zaehlen nur die vier
    Eckknoten -- die Seitenmitten liegen auf den Kanten und wuerden den
    Schwerpunkt nicht verschieben, aber die Rechnung unnoetig abhaengig von
    der Elementordnung machen.
    """
    netz = basis.mesh
    ecken = netz.t[:4, :]
    return netz.p[:, ecken].mean(axis=1).T


def tetvolumen(basis) -> np.ndarray:
    """Das Volumen jedes Tetraeders, Form `(n,)`, in mm^3.

    `V = |det(b-a, c-a, d-a)| / 6`. Der Faktor `1/6` fiele bei der Glaettung
    nicht auf, weil dort nur Verhaeltnisse zaehlen -- deshalb prueft ein Test
    die Summe gegen das Wuerfelvolumen.
    """
    netz = basis.mesh
    p = netz.p[:, netz.t[:4, :]]  # (3, 4, n)
    a, b, c, d = p[:, 0, :], p[:, 1, :], p[:, 2, :], p[:, 3, :]
    return np.abs(np.einsum("in,in->n", b - a, np.cross((c - a).T, (d - a).T).T)) / 6.0


def knotenmittel(basis, eckwerte: np.ndarray) -> np.ndarray:
    """Je Knoten das volumengewichtete Mittel der Eckwerte aller angrenzenden Tetraeder.

    Konzept, Nachweis, Auswertung (30.11.2026): die gemittelte Knotenspannung. Gemittelt wird
    der **Spannungstensor**, erst danach wird die Festigkeitsformel angewandt.

    Args:
        basis: Die Ansatzfunktionen des Netzes.
        eckwerte: Form `(anzahl_tetraeder, 4, k)`, Ecke j an Knoten `basis.mesh.t[j, e]`
            (so liefert sie `tetraeder_fe.eckspannungen`).

    Returns:
        Form `(anzahl_knoten, k)`; Knoten ohne Tetraeder bekommen 0.
    """
    netz = basis.mesh
    werte = np.asarray(eckwerte, dtype=np.float64)
    n_tet = netz.t.shape[1]
    if werte.ndim != 3 or werte.shape[:2] != (n_tet, 4):
        raise ValueError(
            f"Die Eckwerte müssen die Form ({n_tet}, 4, k) haben, angegeben ist {werte.shape}."
        )
    vol = tetvolumen(basis)
    knoten = netz.t[:4, :].T.ravel()
    n_knoten = netz.p.shape[1]
    gewicht = np.bincount(knoten, weights=np.repeat(vol, 4), minlength=n_knoten)
    gewichtet = (werte * vol[:, None, None]).reshape(-1, werte.shape[2])
    summe = np.stack(
        [
            np.bincount(knoten, weights=gewichtet[:, k], minlength=n_knoten)
            for k in range(werte.shape[2])
        ],
        axis=1,
    )
    return np.divide(
        summe, gewicht[:, None], out=np.zeros_like(summe), where=gewicht[:, None] > 0.0
    )


def bewertbare_randknoten(basis, bewertbar: np.ndarray) -> np.ndarray:
    """Die Randknoten, deren angrenzende Tetraeder **alle** bewertet werden.

    Ein Knoten am Rand der Ausnahmezone um Lager und Kraft wird sonst aus Tetraedern in der
    Zone mitgemittelt -- und dort sitzt die Singularität des starr gehaltenen Lagers. Gemessen
    am x_achse_test (30.11.2026): mit Knoten nach ihrer Lage 0,309 / 0,361 / 0,150 an der
    Zonengrenze des Lagerbolzens, mit dieser Regel 0,165 / 0,138 / 0,135.

    Args:
        basis: Die Ansatzfunktionen des Netzes.
        bewertbar: je Tetraeder, ob es bewertet wird (außerhalb der Ausnahmezone).

    Returns:
        Bool je Knoten.
    """
    netz = basis.mesh
    b = np.asarray(bewertbar, dtype=bool)
    n_tet = netz.t.shape[1]
    if b.shape != (n_tet,):
        raise ValueError(f"Es braucht einen Wert je Tetraeder ({n_tet}), angegeben sind {b.shape}.")
    n_knoten = netz.p.shape[1]
    ausgenommen = np.bincount(
        netz.t[:4, :].T.ravel(), weights=np.repeat(~b, 4).astype(np.float64), minlength=n_knoten
    )
    rand = np.zeros(n_knoten, dtype=bool)
    rand[netz.boundary_nodes()] = True
    return rand & (ausgenommen == 0.0)


def glaette_im_radius(
    werte: np.ndarray, mittelpunkte: np.ndarray, volumen: np.ndarray, radius_mm: float
) -> np.ndarray:
    """Volumengewichtetes Mittel ueber alles, was im Radius liegt.

    **Volumengewichtet, nicht gezaehlt.** Tetraeder sind verschieden gross;
    ein ungewichteter Mittelwert gaebe einem winzigen Element dasselbe
    Gewicht wie einem grossen und verschoebe das Gesamtmittel. Ein Test haelt
    fest, dass das volumengewichtete Gesamtmittel durch die Glaettung
    unveraendert bleibt.

    `radius_mm = 0` laesst das Feld unveraendert -- dann ist jedes Element nur
    sein eigener Nachbar.

    Raises:
        ValueError: bei negativem Radius oder unpassenden Feldlaengen.
    """
    f = np.asarray(werte, dtype=np.float64).ravel()
    orte = np.asarray(mittelpunkte, dtype=np.float64)
    v = np.asarray(volumen, dtype=np.float64).ravel()
    if not np.isfinite(radius_mm) or radius_mm < 0.0:
        raise ValueError(f"Der Radius muss mindestens 0 sein, angegeben ist {radius_mm}.")
    if not (f.size == v.size == orte.shape[0]):
        raise ValueError(
            f"Werte ({f.size}), Mittelpunkte ({orte.shape[0]}) und Volumen ({v.size}) "
            "müssen gleich viele Elemente beschreiben."
        )
    if radius_mm == 0.0:
        return f.copy()

    # Die Nachbarschaft wird ueber einen Baum gesucht; bei zehntausenden
    # Tetraedern ist der paarweise Abstand sonst eine Matrix, die nicht in
    # den Speicher passt.
    from scipy.spatial import cKDTree

    baum = cKDTree(orte)
    gewichtet = f * v
    geglaettet = np.empty_like(f)
    for i, nachbarn in enumerate(baum.query_ball_point(orte, radius_mm)):
        geglaettet[i] = gewichtet[nachbarn].sum() / v[nachbarn].sum()
    return geglaettet


def ausgenommen_um_ebenen(
    mittelpunkte: np.ndarray, ebenen: list[tuple[int, float]], zone_mm: float
) -> np.ndarray:
    """Welche Tetraeder naeher als `zone_mm` an einer der Ebenen liegen.

    **Die Zone steht in Millimetern, nicht in Elementen.** Sie soll Abstand
    zur Lasteinleitung halten, und das ist eine Eigenschaft des Bauteils --
    nicht der Diskretisierung. Eine an die Voxelkante gekoppelte Zone
    schrumpft beim Verfeinern mit und misst dann die eigene Vorschrift; am
    Zugstab gemessen stieg die Abweichung dadurch von 7,8 auf 15,0 Prozent,
    waehrend sie mit fester Zone auf 1,8 **fiel** (siehe Modulkopf).

    Args:
        mittelpunkte: Die Schwerpunkte, Form `(n, 3)`.
        ebenen: Je Eintrag Achse und Lage in mm.
        zone_mm: Wie weit die Zone von jeder Ebene reicht.

    Raises:
        ValueError: bei unbrauchbarer Zone oder leerer Ebenenliste.
    """
    if not np.isfinite(zone_mm) or zone_mm <= 0.0:
        raise ValueError(
            f"Die Zone muss positiv sein, angegeben ist {zone_mm}. Ohne Abstand zur "
            "Lasteinleitung bewertet der Nachweis die Spitze der Einspannung."
        )
    if not ebenen:
        raise ValueError(
            "Es ist keine Ebene angegeben. Ohne Lager und Last gibt es keine "
            "Lasteinleitungszone -- und nichts nachzurechnen."
        )
    orte = np.asarray(mittelpunkte, dtype=np.float64)
    drin = np.zeros(orte.shape[0], dtype=bool)
    for achse, lage in ebenen:
        if achse not in (0, 1, 2):
            raise ValueError(f"Die Achse muss 0, 1 oder 2 sein, angegeben ist {achse}.")
        drin |= np.abs(orte[:, achse] - lage) < zone_mm
    return drin


@dataclass(frozen=True)
class Festigkeitsvergleich:
    """Was der Nachweis ueber die Festigkeit beider Modelle sagt."""

    auslastung_voxel: float
    auslastung_netz: float
    bewertet_voxel: int
    bewertet_netz: int
    ort_netz_mm: tuple[float, float, float]
    radius_mm: float
    zone_mm: float

    @property
    def abweichung(self) -> float:
        """Relative Abweichung der Auslastung, Netz gegen Voxelmodell.

        Positiv heisst: Das fertige Netz ist **hoeher ausgelastet** als das,
        was die Optimierung gerechnet hat -- die Richtung, die zaehlt.
        """
        return self.auslastung_netz / self.auslastung_voxel - 1.0

    @property
    def haelt(self) -> bool:
        """Ob das fertige Netz die Grenze einhaelt.

        Entschieden wird am **Netz**, nicht am Voxelmodell: Das Netz ist, was
        gedruckt wird.
        """
        return self.auslastung_netz <= GRENZE

    def als_text(self) -> str:
        """Eine Zeile fuer den Bericht."""
        x, y, z = self.ort_netz_mm
        return (
            f"Auslastung Voxelmodell {self.auslastung_voxel:.4f}, fertiges Netz "
            f"{self.auslastung_netz:.4f} ({self.abweichung:+.2%}); höchste Stelle am "
            f"Netz bei ({x:.2f}, {y:.2f}, {z:.2f}) mm; bewertet "
            f"{self.bewertet_voxel} gegen {self.bewertet_netz} Elemente "
            f"(Zone {self.zone_mm:.3g} mm, Glättung im Radius {self.radius_mm:.3g} mm)"
        )


def auslastung_netzmodell(
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    profil,
    fall,
    voxelkante_mm: float,
    ordnung: int = 2,
    zone_mm: float | None = None,
    radius_mm: float | None = None,
) -> tuple[float, int, tuple[float, float, float]]:
    """Die hoechste Auslastung auf dem Tetraedernetz, nach der Vorschrift.

    Gerechnet wird mit **derselben** Formel wie in der Optimierung
    (`strength.auslastung`), aus den Spannungen je Tetraeder. Ausgenommen
    sind Lager- und Lastzone, geglaettet wird im Radius einer Voxelkante --
    beides in Millimetern, damit der Vergleich den Bereich und die Weite mit
    dem Voxelmodell teilt.

    Returns:
        Die hoechste Auslastung, die Zahl der bewerteten Tetraeder und der
        Ort der hoechsten Stelle.

    Raises:
        ValueError: wenn nach dem Ausnehmen kein Tetraeder bleibt.
    """
    from voxwerk.material import steifigkeit
    from voxwerk.strength.versagen import auslastung
    from voxwerk.validation.nachweis import _loese_netzmodell

    basis, loesung = _loese_netzmodell(knoten, tetraeder, profil, fall, ordnung)
    c = steifigkeit(profil.steifigkeit)
    spannungen = tetspannungen(basis, loesung.verschiebung, c)

    zone = (NACHBARLAGEN + 1) * voxelkante_mm if zone_mm is None else float(zone_mm)
    radius = voxelkante_mm if radius_mm is None else float(radius_mm)

    mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
    roh = auslastung(spannungen, profil)
    geglaettet = glaette_im_radius(roh, mitten, vol, radius_mm=radius)

    ausgenommen = ausgenommen_um_ebenen(
        mitten,
        [(fall.lager_achse, fall.lager_ebene_mm), (fall.last_achse, fall.last_ebene_mm)],
        zone_mm=zone,
    )
    bewertbar = ~ausgenommen
    if not np.any(bewertbar):
        raise ValueError(
            "Nach dem Ausnehmen der Lasteinleitungszonen bleibt kein Tetraeder übrig. "
            f"Die Zone reicht {zone:.3g} mm von **jeder** der beiden Ebenen -- das "
            "Bauteil muss in der Lastachse länger sein als das Doppelte davon."
        )
    innen = np.flatnonzero(bewertbar)
    bester = innen[int(np.argmax(geglaettet[innen]))]
    ort = tuple(float(w) for w in mitten[bester])
    return float(geglaettet[bester]), int(innen.size), ort  # type: ignore[return-value]


def vergleiche_festigkeit(
    dichte: np.ndarray,
    gitter,
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    profil,
    fall,
    ordnung: int = 2,
    zone_mm: float | None = None,
    radius_mm: float | None = None,
) -> Festigkeitsvergleich:
    """Beide Modelle unter demselben Fall, und die Auslastung gegenuebergestellt.

    Das schliesst die Luecke, die das Konzept in Ebene 3 verlangt und die
    kein Meilenstein beansprucht hatte: "Bei Grenzwertueberschreitung im
    Nachweis meldet das Programm Auslastung und **Abweichung zum Voxel-FE**."

    Das Ziel wird dabei nicht geaendert -- der Nachweis berichtet, er greift
    nicht ein. Das steht so im Konzept ("das Ziel aendert es nicht") und ist
    dieselbe Haltung wie bei der Volumen-Nachrechnung aus M6.
    """
    from voxwerk.validation.nachweis import auslastung_voxelmodell

    zone = (NACHBARLAGEN + 1) * gitter.h_mm if zone_mm is None else float(zone_mm)
    radius = gitter.h_mm if radius_mm is None else float(radius_mm)
    voxel, bewertet_voxel = auslastung_voxelmodell(dichte, gitter, profil, fall, zone_mm=zone)
    netz, bewertet_netz, ort = auslastung_netzmodell(
        knoten,
        tetraeder,
        profil,
        fall,
        gitter.h_mm,
        ordnung=ordnung,
        zone_mm=zone,
        radius_mm=radius,
    )
    if not np.isfinite(voxel) or voxel <= 0.0:
        raise ValueError(
            f"Das Voxelmodell liefert keine brauchbare Auslastung ({voxel}). Prüfe "
            "Lagerung und Last."
        )
    return Festigkeitsvergleich(
        auslastung_voxel=voxel,
        auslastung_netz=netz,
        bewertet_voxel=bewertet_voxel,
        bewertet_netz=bewertet_netz,
        ort_netz_mm=ort,
        radius_mm=radius,
        zone_mm=zone,
    )
