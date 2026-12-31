# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lasteinleitung: aus Kraft und Moment werden Knotenkraefte.

Konzept, "Lager und Lasten":

- "Kraefte und Momente werden als statisch aequivalente Knotenkraefte auf die
  Knoten der Auswahl verteilt; das entspricht der Lastverteilung einer
  RBE3-Kopplung und braucht keinen zusaetzlichen Freiheitsgrad."
- "Die Kraft wird gleichmaessig oder fuer Bolzenpressung kosinusfoermig
  verteilt, ein Moment als Kraeftepaar f_i = a * (m x r_i) mit
  a = |M| / Summe |r_i,senkrecht|^2."
- "Pruefung: Die Summe der Knotenkraefte und ihr Moment stimmen mit der
  Eingabe ueberein."
- "Die Kraft wirkt im Schwerpunkt der Knotenmenge; ein Hebelarm wird als
  Moment angegeben."
- "Eine starre Kopplung wuerde das Loch kuenstlich versteifen und wird nicht
  verwendet."

Die Probe am Ende ist keine Formsache. Das Konzept schreibt die Momentenformel
mit dem Zusatz "gueltig fuer symmetrische Knotenmengen". Nachgemessen gilt
etwas Genaueres (siehe docs/befunde.md):

| Knotenmenge | relativer Momentenfehler |
|---|---|
| in einer Ebene, auch unsymmetrisch | 0 bis 3e-16, also exakt |
| raeumlich, symmetrisch zur Momentenachse | exakt |
| Zylinderwand, einseitig verlaengert | 3,7 Prozent |
| beliebige Punktwolke | 13 Prozent |

Die Formel ist also exakt, solange der Term wegfaellt, der den Abstand
**entlang** der Momentenachse enthaelt -- in einer Ebene oder bei Symmetrie.
Sonst liegt sie daneben, und zwar um Betraege, die ein Ergebnis unbrauchbar
machen, ohne beim Hinsehen aufzufallen. Deshalb wird jedes Mal nachgerechnet.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

import numpy as np
from scipy.linalg import qr

Vektor3 = Sequence[float] | np.ndarray
"""Ein Dreiervektor -- als Tupel, Liste oder NumPy-Feld.

Die Aufrufer übergeben mal `(0.0, 0.0, -50.0)`, mal ein Feld aus der
Konfiguration. Beides ist richtig; ein eigener Name dafür spart die
Wiederholung in jeder Signatur.
"""

# Ab dieser relativen Abweichung gilt die Resultierende als nicht getroffen.
TOLERANZ = 1e-9
# Fuer das Moment grosszuegiger: Es haengt an der Symmetrie der Knotenmenge.
TOLERANZ_MOMENT = 1e-6


def _pruefe_knoten(knotenkoordinaten: np.ndarray) -> np.ndarray:
    koordinaten = np.atleast_2d(np.asarray(knotenkoordinaten, dtype=np.float64))
    if koordinaten.ndim != 2 or koordinaten.shape[1] != 3:
        raise ValueError(
            f"Die Knotenkoordinaten müssen die Form (n, 3) haben, angegeben ist "
            f"{koordinaten.shape}."
        )
    if koordinaten.shape[0] == 0:
        raise ValueError("Die Knotenmenge ist leer; darauf lässt sich keine Last verteilen.")
    if not np.all(np.isfinite(koordinaten)):
        raise ValueError("Die Knotenkoordinaten enthalten einen nicht endlichen Wert.")
    return koordinaten


ERDBESCHLEUNIGUNG_M_S2: float = 9.80665
"""Normfallbeschleunigung (DIN 1305) in m/s^2; Programmkonstante, im Konzept genannt."""

M_ZU_MM: float = 1000.0


def schwerkraft_elementlasten(
    elementknoten: np.ndarray,
    materiell: np.ndarray,
    element_volumen_mm3: float,
    dichte_t_mm3: float,
    richtung: Vektor3,
    beschleunigung_m_s2: float,
) -> np.ndarray:
    """Das Eigengewicht je Element bei Dichte eins, Form (nel, 8, 3), in N.

    Jedes materielle Element (fest oder aktiv) trägt rho V g in `richtung`, zu gleichen Teilen auf
    seine acht Knoten; nicht materielle Elemente tragen nichts. Das Gewicht hängt von der
    Entwurfsdichte ab: die Last bei Dichte rho_e ist rho_e mal dieser Wert (`volumenlast_matrix`).

    Einheiten: t/mm^3 * mm^3 * mm/s^2 = N.
    """
    knoten = np.asarray(elementknoten, dtype=np.int64)
    maske = np.asarray(materiell, dtype=bool)
    r = np.asarray(richtung, dtype=np.float64).ravel()
    if r.size != 3 or not np.all(np.isfinite(r)) or not np.linalg.norm(r) > 0.0:
        raise ValueError(
            "Für die Schwerkraftrichtung sind drei endliche Komponenten erforderlich, "
            f"davon mindestens eine ungleich null. Eingabe: {r}."
        )
    if not (np.isfinite(beschleunigung_m_s2) and beschleunigung_m_s2 > 0.0):
        raise ValueError(
            f"Die Beschleunigung muss positiv sein, angegeben ist {beschleunigung_m_s2}."
        )
    r = r / np.linalg.norm(r)
    gewicht_je_element = dichte_t_mm3 * element_volumen_mm3 * beschleunigung_m_s2 * M_ZU_MM  # N
    anteil = gewicht_je_element / knoten.shape[1]
    je_element = np.zeros((knoten.shape[0], knoten.shape[1], 3), dtype=np.float64)
    je_element[maske] = anteil * r
    return je_element


def volumenlast_matrix(elementknoten: np.ndarray, ndof: int, je_element: np.ndarray):
    """Die Elementlasten als dünnbesetzte Matrix V, Form (ndof, nel).

    Die Last bei der Dichte rho ist `V @ rho`; Spalte e ist die Last von Element e bei Dichte eins.
    Freiheitsgrad = 3 * Knoten + Richtung.
    """
    import scipy.sparse as sp

    knoten = np.asarray(elementknoten, dtype=np.int64)
    werte = np.asarray(je_element, dtype=np.float64)
    nel, n_knoten = knoten.shape
    if werte.shape != (nel, n_knoten, 3):
        raise ValueError(
            f"Die Elementlasten müssen die Form ({nel}, {n_knoten}, 3) haben, angegeben ist "
            f"{werte.shape}."
        )
    zeilen = (3 * knoten[:, :, None] + np.arange(3)).ravel()
    spalten = np.repeat(np.arange(nel), n_knoten * 3)
    return sp.csr_matrix((werte.ravel(), (zeilen, spalten)), shape=(int(ndof), nel))


def ohne_zeilen(matrix, zeilen: np.ndarray):
    """Dieselbe CSR-Matrix, die angegebenen Zeilen leer (gesperrte Freiheitsgrade tragen selbst).

    Rechnet auf dem Wertevektor: Der Umweg über das Listenformat (`tolil`) kostete bei 301.000
    Elementen 26 s, dies 0,06 s, mit bitgleichem Ergebnis (22.12.2026).
    """
    aus = matrix.tocsr().copy()
    behalten = np.ones(aus.shape[0])
    behalten[np.asarray(zeilen, dtype=np.int64)] = 0.0
    aus.data *= np.repeat(behalten, np.diff(aus.indptr))
    aus.eliminate_zeros()
    return aus


# Konsistente Massenmatrix des Würfelelements je Volumen: `int N_a N_b dV / V`. Je Richtung ist der
# Beitrag 1/3 bei gleichem Knotenbit und 1/6 bei verschiedenem; das Produkt über x, y, z ergibt den
# Eintrag. Damit ist `int N_a f dV` für ein lineares Feld f exakt.
def _massenmatrix_je_volumen() -> np.ndarray:
    bits = np.array([[n & 1, (n >> 1) & 1, (n >> 2) & 1] for n in range(8)])
    gleich = bits[:, None, :] == bits[None, :, :]
    return np.prod(np.where(gleich, 1.0 / 3.0, 1.0 / 6.0), axis=2)


_MASSE_JE_VOLUMEN = _massenmatrix_je_volumen()


def fliehkraft_elementlasten(
    knotenkoordinaten: np.ndarray,
    elementknoten: np.ndarray,
    materiell: np.ndarray,
    element_volumen_mm3: float,
    dichte_t_mm3: float,
    punkt_mm: Vektor3,
    richtung: Vektor3,
    drehzahl_u_min: float,
) -> np.ndarray:
    """Die Fliehkraft je Element bei Dichte eins, Form (nel, 8, 3), in N.

    Der Körper dreht sich mit `drehzahl_u_min` (Umdrehungen je Minute) um die Achse durch `punkt_mm`
    mit der Richtung `richtung`. Die Volumenlast ist `f = rho omega^2 r` mit dem senkrechten
    Abstandsvektor `r` von der Achse (t/mm^3 * 1/s^2 * mm = N/mm^3). Verteilt wird sie
    **konsistent**: `F_a = sum_b M_ab f_b` mit der Massenmatrix des Würfelelements; für das lineare
    Feld ist das Integral damit exakt, und die Resultierende ist `rho omega^2 V r(Schwerpunkt)`.

    Die Last bei der Dichte rho_e ist rho_e mal dieser Wert (`volumenlast_matrix`); nicht materielle
    Elemente tragen nichts.

    Raises:
        ValueError: bei unbrauchbarer Drehzahl, Achse oder Dichte.
    """
    if not (np.isfinite(drehzahl_u_min) and drehzahl_u_min > 0.0):
        raise ValueError(
            f"Die Drehzahl muss positiv und endlich sein (Umdrehungen je Minute), angegeben ist "
            f"{drehzahl_u_min}."
        )
    d = np.asarray(richtung, dtype=np.float64).ravel()
    p = np.asarray(punkt_mm, dtype=np.float64).ravel()
    if d.size != 3 or p.size != 3 or not np.all(np.isfinite(d)) or not np.all(np.isfinite(p)):
        raise ValueError(
            "Die Achse der Fliehkraft braucht einen Punkt und eine Richtung aus je drei Zahlen."
        )
    if not np.linalg.norm(d) > 0.0:
        raise ValueError(
            "Die Achse der Fliehkraft hat die Richtung null; sie braucht eine Richtung."
        )
    if not (np.isfinite(dichte_t_mm3) and dichte_t_mm3 >= 0.0):
        raise ValueError(f"Die Dichte darf nicht negativ sein, angegeben ist {dichte_t_mm3}.")
    d = d / np.linalg.norm(d)
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    knoten = np.asarray(elementknoten, dtype=np.int64)
    maske = np.asarray(materiell, dtype=bool)

    omega = 2.0 * np.pi * float(drehzahl_u_min) / 60.0
    relativ = koordinaten - p
    radial = relativ - np.outer(relativ @ d, d)  # (nknoten, 3), senkrecht zur Achse
    feld = dichte_t_mm3 * omega**2 * radial  # N/mm^3 an den Knoten
    je_element = np.zeros((knoten.shape[0], knoten.shape[1], 3), dtype=np.float64)
    je_element[maske] = float(element_volumen_mm3) * np.einsum(
        "ab,nbc->nac", _MASSE_JE_VOLUMEN, feld[knoten[maske]]
    )
    return je_element


def druck_resultierende(dreiecke: np.ndarray, druck_MPa: float) -> np.ndarray:
    """Die Resultierende eines gleichmäßigen Flächendrucks auf Dreiecke.

    F = -p * Summe(A_i * n_i), n_i die Normale nach außen, A_i die Dreiecksfläche. Die Summe ist
    die **Vektorfläche**; sie liefert die Resultierende für beliebig geformte Flächen exakt (eine
    Halbschale gibt p mal Durchmesser mal Länge, nicht p mal Bogenfläche). Positiver Druck drückt
    ins Bauteil, negativer zieht.

    Args:
        dreiecke: Form (n, 3, 3), im Druckkoordinatensystem, Normalen nach außen (Flächen des
            Bauteils).
        druck_MPa: Der Druck in MPa.

    Raises:
        ValueError: ohne Dreiecke, oder wenn die Auswahl Flächen verschiedener Richtung enthält,
            deren Vektorfläche sich zu mehr als der Hälfte aufhebt (etwa ein ganzer Zylinder oder
            zwei Gegenseiten): Dann ist "Druck" auf diese Auswahl nicht eindeutig.
    """
    t = np.asarray(dreiecke, dtype=np.float64)
    if t.ndim != 3 or t.shape[1:] != (3, 3) or t.shape[0] == 0:
        raise ValueError(
            "Für den Druck braucht die Auswahl Dreiecke des Bauteils; "
            "es wurde kein Dreieck getroffen."
        )
    p = float(druck_MPa)
    if not np.isfinite(p):
        raise ValueError(f"Der Druck muss eine Zahl sein, angegeben ist {druck_MPa}.")
    flaechenvektor = 0.5 * np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])  # A_i * n_i
    gesamt = float(np.linalg.norm(flaechenvektor, axis=1).sum())
    return druckkraft_aus_flaechenvektor(flaechenvektor.sum(axis=0), gesamt, p)


def druckkraft_aus_flaechenvektor(summe: np.ndarray, gesamt: float, druck_MPa: float) -> np.ndarray:
    """F = -p * Vektorfläche, mit der Prüfung auf Flächen verschiedener Richtung.

    Gemeinsam für Dreiecke des Voxelmodells (`druck_resultierende`) und Randfacetten des Netzes
    (`validation.tetraeder_fe.druck_resultierende_facetten`): eine Herleitung (Lektion 27).

    Args:
        summe: Die Vektorfläche Summe A_i n_i in mm^2.
        gesamt: Die Summe der Beträge A_i in mm^2.
    """
    if gesamt <= 0.0:
        raise ValueError("Die ausgewählten Flächen haben zusammen einen Flächeninhalt von null.")
    if np.linalg.norm(summe) < 0.5 * gesamt:
        raise ValueError(
            "Die Auswahl enthält Flächen verschiedener Richtung (die Vektorfläche hebt sich auf, "
            f"{np.linalg.norm(summe):.3g} von {gesamt:.3g} mm^2). Druck braucht eine ebene oder "
            "einheitlich ausgerichtete Fläche; für eine Bohrung die Bolzenpressung mit einer Kraft "
            "verwenden."
        )
    return -float(druck_MPa) * np.asarray(summe, dtype=np.float64)


def wirkendes_moment(
    moment_Nmm: Vektor3, torsion_Nmm: float | None = None, achse: Vektor3 | None = None
) -> np.ndarray:
    """Das Moment einer Last: das gegebene Moment plus die Torsion um die Zylinderachse.

    Gemeinsam für Voxelmodell und Netz. `achse` ist die Achse der Zylinderauswahl im
    Druckkoordinatensystem; die Torsion dreht nach der Rechte-Hand-Regel um ihre Richtung.

    Raises:
        ValueError: bei Torsion ohne Achse.
    """
    moment = np.asarray(moment_Nmm, dtype=np.float64).ravel().copy()
    if torsion_Nmm:
        if achse is None:
            raise ValueError("Für die Torsion wird die Achse der Zylinderauswahl gebraucht.")
        richtung = np.asarray(achse, dtype=np.float64).ravel()
        moment = moment + float(torsion_Nmm) * richtung / np.linalg.norm(richtung)
    return moment


def gleichmaessige_kraft(knotenkoordinaten: np.ndarray, kraft_N: Vektor3) -> np.ndarray:
    """Verteilt eine Kraft zu gleichen Teilen auf die Knoten. Form (n, 3)."""
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    if kraft.size != 3:
        raise ValueError(f"Die Kraft braucht drei Werte, angegeben sind {kraft.size}.")
    if not np.all(np.isfinite(kraft)):
        raise ValueError(f"Die Kraft enthält einen nicht endlichen Wert: {kraft}.")
    return np.tile(kraft / koordinaten.shape[0], (koordinaten.shape[0], 1))


def bolzengewicht(
    knotenkoordinaten: np.ndarray,
    kraft_N: Vektor3,
    achse: Vektor3,
    mitte: Vektor3 | None = None,
) -> np.ndarray:
    """Das Kosinusgewicht der Bolzenpressung je Punkt, **unnormiert**.

    Konzept: "Die Kraft wird gleichmaessig oder fuer Bolzenpressung
    kosinusfoermig verteilt."

    Ein Bolzen drueckt nur gegen die Haelfte der Lochwandung, die in
    Kraftrichtung liegt, und dort am staerksten in der Mitte. Das Gewicht ist
    deshalb cos(theta) fuer |theta| <= 90 Grad, wobei theta der Winkel zwischen
    der Kraftrichtung und der Richtung vom Lochmittelpunkt zum Punkt ist
    (jeweils in der Ebene senkrecht zur Bohrungsachse).

    **Warum unnormiert.** Auf Knoten wird durch die Summe der Gewichte geteilt,
    auf Randflaechen durch ihr Flaechenintegral. Die Formel steht deshalb hier
    und nur hier; zwei Herleitungen waeren zwei Gelegenheiten, sie verschieden
    falsch zu machen (Lektion 27).

    Args:
        knotenkoordinaten: Form (n, 3).
        kraft_N: Die Gesamtkraft -- gebraucht wird nur ihre Richtung.
        achse: Die Bohrungsachse.
        mitte: Der Bezugspunkt. Ohne Angabe der Schwerpunkt der Punkte; auf
            Randflaechen gehoert der flaechengewichtete Schwerpunkt hinein.

    Returns:
        Das Gewicht je Punkt, Form (n,), nicht negativ.

    Raises:
        ValueError: bei unbrauchbarer Kraft, Achse oder Punktmenge.
    """
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    if kraft.size != 3:
        raise ValueError(f"Die Kraft braucht drei Werte, angegeben sind {kraft.size}.")
    betrag = float(np.linalg.norm(kraft))
    if betrag < 1e-15:
        raise ValueError("Die Kraft ist null; eine Bolzenpressung ergibt dann keinen Sinn.")

    richtung = np.asarray(achse, dtype=np.float64).ravel()
    if richtung.size != 3 or float(np.linalg.norm(richtung)) < 1e-12:
        raise ValueError("Die Bohrungsachse muss ein Vektor ungleich null mit drei Werten sein.")
    richtung = richtung / np.linalg.norm(richtung)

    bezug = koordinaten.mean(axis=0) if mitte is None else np.asarray(mitte, dtype=np.float64)
    relativ = koordinaten - bezug
    # Nur der Anteil senkrecht zur Bohrungsachse zaehlt.
    quer = relativ - np.outer(relativ @ richtung, richtung)
    laenge = np.linalg.norm(quer, axis=1)
    if np.all(laenge < 1e-12):
        raise ValueError(
            "Alle Knoten liegen auf der Bohrungsachse; eine Bolzenpressung ist nicht bestimmbar."
        )

    kraftrichtung = kraft / betrag
    kraft_quer = kraftrichtung - np.dot(kraftrichtung, richtung) * richtung
    if float(np.linalg.norm(kraft_quer)) < 1e-12:
        raise ValueError(
            "Die Kraft zeigt entlang der Bohrungsachse. Eine Bolzenpressung setzt eine "
            "Kraft quer zur Achse voraus; nimm die gleichmäßige Verteilung."
        )
    kraft_quer = kraft_quer / np.linalg.norm(kraft_quer)

    with np.errstate(invalid="ignore", divide="ignore"):
        kosinus = np.where(laenge > 1e-12, (quer @ kraft_quer) / np.maximum(laenge, 1e-30), 0.0)
    return np.clip(kosinus, 0.0, None)


def bolzenpressung(knotenkoordinaten: np.ndarray, kraft_N: Vektor3, achse: Vektor3) -> np.ndarray:
    """Verteilt eine Kraft kosinusfoermig auf die Knoten einer Bohrung.

    Die Kraftrichtung selbst bleibt fuer alle Knoten gleich -- verteilt wird
    der Betrag, nicht die Richtung. Eine radiale Verteilung waere naeher an der
    Wirklichkeit, erzeugt aber eine Resultierende, die von der Vorgabe abweicht.

    Das Gewicht kommt aus `bolzengewicht`; hier wird nur durch seine Summe
    geteilt.
    """
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    gewicht = bolzengewicht(koordinaten, kraft, achse)
    summe = float(gewicht.sum())
    if summe < 1e-12:
        raise ValueError(
            "Kein Knoten liegt auf der belasteten Hälfte der Bohrung. Zeigt die Kraft in "
            "die erwartete Richtung?"
        )
    return np.outer(gewicht / summe, kraft)


def kraeftepaar_feld(
    knotenkoordinaten: np.ndarray,
    moment_Nmm: Vektor3,
    gewichte: np.ndarray | None = None,
    mitte: Vektor3 | None = None,
) -> np.ndarray:
    """Das Kräftefeld eines reinen Moments, **exakt für jede Punktmenge und jede Richtung**.

    Gesucht ist ein Feld f_i = w_i (omega x r_i), r_i = x_i - Schwerpunkt, dessen Summe null ist und
    dessen Moment Summe w_i r_i x f_i gleich M ist. Mit I = Summe w_i (|r_i|^2 E - r_i r_i^T)
    (Trägheitstensor der gewichteten Punktmenge) gilt r x (omega x r) = |r|^2 omega - r (r . omega),
    also Moment = I omega; man löst I omega = M. Die Summe der Kräfte ist null, weil
    Summe w_i r_i = 0 ist. Bei symmetrischen Mengen entsteht dasselbe wie in der früheren Formel
    f_i = a (m x r_i) (Konzept); sonst war sie bis zu 13 % daneben.

    Args:
        knotenkoordinaten: Form (n, 3).
        moment_Nmm: Das Moment.
        gewichte: Gewicht je Punkt (Knoten: eins; Randfläche: Flächengewicht). Ohne Angabe eins.
        mitte: Bezugspunkt; ohne Angabe der gewichtete Schwerpunkt.

    Returns:
        omega x r_i je Punkt, Form (n, 3). Die Kraft am Punkt ist dieses Feld mal sein Gewicht (bei
        Gewicht eins das Feld selbst; bei Flächengewichten ist es die Traktion in N/mm^2).

    Raises:
        ValueError: bei unbrauchbaren Eingaben oder wenn die Punkte keine Hebelarme um die
            Momentenachse haben (alle auf der Achse, oder nur ein Punkt).
    """
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    moment = np.asarray(moment_Nmm, dtype=np.float64).ravel()
    if moment.size != 3:
        raise ValueError(f"Das Moment braucht drei Werte, angegeben sind {moment.size}.")
    if not np.all(np.isfinite(moment)):
        raise ValueError(f"Das Moment enthält einen nicht endlichen Wert: {moment}.")
    if gewichte is None:
        w = np.ones(koordinaten.shape[0])
    else:
        w = np.asarray(gewichte, dtype=np.float64).ravel()
        if w.shape[0] != koordinaten.shape[0] or not np.all(np.isfinite(w)) or np.any(w < 0.0):
            raise ValueError(
                "Die Gewichte müssen je Punkt eine nicht negative Zahl sein; angegeben sind "
                f"{w.shape[0]} Gewichte für {koordinaten.shape[0]} Punkte, oder sie sind negativ."
            )
        if float(w.sum()) <= 0.0:
            raise ValueError(
                "Die Gewichte summieren sich zu null; darauf lässt sich nichts verteilen."
            )
    betrag = float(np.linalg.norm(moment))
    if betrag < 1e-15:
        return np.zeros_like(koordinaten)

    bezug = (
        (koordinaten * w[:, None]).sum(axis=0) / w.sum()
        if mitte is None
        else np.asarray(mitte, dtype=np.float64)
    )
    r = koordinaten - bezug
    traegheit = np.einsum("i,i->", w, np.sum(r * r, axis=1)) * np.eye(3) - np.einsum(
        "i,ij,ik->jk", w, r, r
    )
    omega = np.linalg.pinv(traegheit, rcond=1e-12, hermitian=True) @ moment
    if np.linalg.norm(traegheit @ omega - moment) > 1e-9 * betrag:
        raise ValueError(
            "Alle Knoten liegen auf der Momentenachse. Ein Moment lässt sich darauf nicht "
            "als Kräftepaar verteilen -- die Auswahl braucht Ausdehnung quer zur Achse."
        )
    return np.cross(omega, r)


def moment_als_kraeftepaar(knotenkoordinaten: np.ndarray, moment_Nmm: Vektor3) -> np.ndarray:
    """Verteilt ein Moment als Kräftepaar auf die Knoten. Form (n, 3).

    Exakt für jede Knotenmenge (siehe `kraeftepaar_feld`); die Summe der Kräfte ist null, das
    Moment um den Schwerpunkt der Knoten gleich der Vorgabe. `pruefe_resultierende` rechnet es
    trotzdem nach.
    """
    return kraeftepaar_feld(knotenkoordinaten, moment_Nmm)


def pruefe_resultierende(
    knotenkoordinaten: np.ndarray,
    knotenkraefte: np.ndarray,
    kraft_N: Vektor3,
    moment_Nmm: Vektor3,
) -> None:
    """Rechnet Resultierende und Moment der Knotenkraefte nach.

    Konzept: "Pruefung: Die Summe der Knotenkraefte und ihr Moment stimmen mit
    der Eingabe ueberein." Bezugspunkt ist der Schwerpunkt der Knotenmenge,
    denn dort wirkt die Kraft laut Konzept.

    Raises:
        ValueError: wenn Kraft oder Moment nicht getroffen werden. Beim Moment
            ist die haeufigste Ursache eine unsymmetrische Knotenmenge -- die
            Formel des Konzepts gilt ausdruecklich nur fuer symmetrische.
    """
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    kraefte = np.atleast_2d(np.asarray(knotenkraefte, dtype=np.float64))
    if kraefte.shape != koordinaten.shape:
        raise ValueError(f"Es gibt {koordinaten.shape[0]} Knoten, aber {kraefte.shape[0]} Kräfte.")
    soll_kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    soll_moment = np.asarray(moment_Nmm, dtype=np.float64).ravel()

    ist_kraft = kraefte.sum(axis=0)
    massstab_kraft = max(float(np.linalg.norm(soll_kraft)), 1.0)
    fehler_kraft = float(np.linalg.norm(ist_kraft - soll_kraft)) / massstab_kraft
    if fehler_kraft > TOLERANZ:
        raise ValueError(
            f"Die Summe der Knotenkräfte stimmt nicht mit der Vorgabe überein: "
            f"{ist_kraft} statt {soll_kraft} N (relative Abweichung {fehler_kraft:.2e})."
        )

    relativ = koordinaten - koordinaten.mean(axis=0)
    ist_moment = np.cross(relativ, kraefte).sum(axis=0)
    massstab_moment = max(
        float(np.linalg.norm(soll_moment)),
        float(np.linalg.norm(soll_kraft)) * float(np.abs(relativ).max()),
        1.0,
    )
    fehler_moment = float(np.linalg.norm(ist_moment - soll_moment)) / massstab_moment
    if fehler_moment > TOLERANZ_MOMENT:
        raise ValueError(
            f"Das Moment der Knotenkräfte stimmt nicht mit der Vorgabe überein: "
            f"{ist_moment} statt {soll_moment} Nmm (relative Abweichung "
            f"{fehler_moment:.2e}). Die Momentenformel ist exakt, solange die Knoten in "
            "einer Ebene liegen oder entlang der Momentenachse symmetrisch verteilt sind. "
            "Hier ist beides nicht der Fall -- prüfe, ob die Auswahl die Fläche ringsum "
            "und über die ganze Länge trifft."
        )


def knotenkraefte(
    knotenkoordinaten: np.ndarray,
    kraft_N: Vektor3 = (0.0, 0.0, 0.0),
    moment_Nmm: Vektor3 = (0.0, 0.0, 0.0),
    verteilung: str = "gleichmaessig",
    achse: Vektor3 | None = None,
    angriffspunkt: Vektor3 | None = None,
) -> np.ndarray:
    """Baut die Knotenkraefte aus Kraft und Moment und prueft sie nach.

    Args:
        knotenkoordinaten: Form (n, 3), die Knoten der Auswahl.
        kraft_N: Gesamtkraft, greift im Schwerpunkt der Knotenmenge an.
        moment_Nmm: Moment um den Schwerpunkt der Knotenmenge.
        verteilung: "gleichmaessig" oder "bolzenpressung".
        achse: Bohrungsachse; nur fuer "bolzenpressung" noetig.
        angriffspunkt: Fernkraft: der Punkt, an dem die Kraft wirkt. Das Moment (Angriffspunkt -
            Schwerpunkt) x Kraft kommt zum Moment dazu.

    Returns:
        Knotenkraefte, Form (n, 3), in N.

    Raises:
        ValueError: bei unsinnigen Eingaben oder wenn die Probe nicht aufgeht.
    """
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    moment = np.asarray(moment_Nmm, dtype=np.float64).ravel()
    if not np.any(kraft) and not np.any(moment):
        raise ValueError(
            "Weder Kraft noch Moment sind angegeben. Eine Last ohne Betrag ergibt keine Rechnung."
        )
    if angriffspunkt is not None:
        moment = moment + np.cross(
            np.asarray(angriffspunkt, dtype=np.float64).ravel() - koordinaten.mean(axis=0), kraft
        )

    if verteilung == "gleichmaessig":
        aus_kraft = gleichmaessige_kraft(koordinaten, kraft) if np.any(kraft) else 0.0
    elif verteilung == "bolzenpressung":
        if achse is None:
            raise ValueError(
                "Für die Bolzenpressung wird die Bohrungsachse gebraucht; es wurde keine übergeben."
            )
        aus_kraft = bolzenpressung(koordinaten, kraft, achse) if np.any(kraft) else 0.0
        if np.any(kraft):
            # Die belastete Hälfte liegt auf dem Gitter nicht immer symmetrisch zum Schwerpunkt;
            # das Restmoment hebt ein Kräftepaar auf der belasteten Hälfte auf (wie am Netz,
            # `validation.tetraeder_fe._ohne_restmoment`, dort mit der Begründung).
            relativ = koordinaten - koordinaten.mean(axis=0)
            rest = np.cross(relativ, aus_kraft).sum(axis=0)
            massstab = float(np.linalg.norm(kraft)) * float(np.abs(relativ).max())
            if float(np.linalg.norm(rest)) > TOLERANZ * massstab:
                gewicht = bolzengewicht(koordinaten, kraft, achse)
                aus_kraft = aus_kraft + gewicht[:, None] * kraeftepaar_feld(
                    koordinaten, -rest, gewichte=gewicht
                )
    else:
        raise ValueError(
            f"Unbekannte Verteilung '{verteilung}'. Möglich sind 'gleichmaessig' und "
            "'bolzenpressung'."
        )

    aus_moment = moment_als_kraeftepaar(koordinaten, moment) if np.any(moment) else 0.0
    ergebnis = np.zeros_like(koordinaten) + aus_kraft + aus_moment
    pruefe_resultierende(koordinaten, ergebnis, kraft, moment)
    return ergebnis


VIELFACHES_TOLERANZ = 1e-13
"""Ab welcher Abweichung (relativ zum größten Eintrag) zwei Lasten nicht mehr als Vielfache gelten:
knapp über der Rundung eines Produkts, weit unter jeder Lösertoleranz."""


def vielfache_lasten(kraefte: Sequence[np.ndarray]) -> list[tuple[int, float] | None]:
    """Welche Lastvektoren ein Vielfaches eines früheren sind: (dessen Nummer, Faktor) oder None.

    Ohne Bolzenkontakt ist das Modell linear: Zur Last `f * F` gehört die Verschiebung `f * u`. Der
    Gegenlastfall einer Last ohne weitere, gleichbleibende Lasten braucht deshalb keine Lösung.
    """
    aus: list[tuple[int, float] | None] = []
    for j, kraft in enumerate(kraefte):
        treffer = None
        hoechster = float(np.max(np.abs(kraft), initial=0.0))
        for i in range(j):
            if aus[i] is not None or hoechster == 0.0:
                continue
            stelle = int(np.argmax(np.abs(kraefte[i])))
            if kraefte[i][stelle] == 0.0:
                continue
            faktor = float(kraft[stelle] / kraefte[i][stelle])
            if faktor and np.max(np.abs(kraft - faktor * kraefte[i])) <= (
                VIELFACHES_TOLERANZ * hoechster
            ):
                treffer = (i, faktor)
                break
        aus.append(treffer)
    return aus


KOMBINATION_TOLERANZ = 1e-11
"""Dasselbe für eine Summe mehrerer Lasten; die Drehung der Knotenkräfte rundet stärker als ein
einzelnes Produkt."""

KOMBINATION_FAKTOR = 4.0
"""Größter Anteil in einer Summe. Größere verstärkten den Lösungsfehler der einzelnen Lasten."""

Lastsumme = tuple[tuple[int, float], ...]
"""Eine Last als Summe anderer: je Glied deren Nummer und ihr Faktor."""


def lastsummen(kraefte: Sequence[np.ndarray]) -> list[Lastsumme | None]:
    """Welche Lastvektoren sich aus anderen zusammensetzen; None: selbst lösen.

    Eine Kraft, die sich um eine Achse dreht, ist `F_fest + cos(w) F_a + sin(w) F_b`: Gleich wie
    viele Stellungen es gibt, genügen drei Lösungen. Gelöst werden die verschiedensten (QR mit
    Pivotsuche), auch wenn sie hinter den zusammengesetzten stehen. Vielfache
    (`vielfache_lasten`) sind Summen aus einem Glied und bleiben, wie sie waren.
    """
    vielfache = vielfache_lasten(kraefte)
    offen = [i for i, v in enumerate(vielfache) if v is None]
    summen: dict[int, Lastsumme] = {}
    if len(offen) >= 3:
        belegt = np.flatnonzero(np.any([kraefte[i] != 0.0 for i in offen], axis=0))
        matrix = np.column_stack([kraefte[i][belegt] for i in offen])
        skala = np.linalg.norm(matrix, axis=0)
        if np.all(skala > 0.0):
            klein = np.linalg.qr(matrix / skala, mode="r")
            diagonale, reihenfolge = qr(klein, mode="r", pivoting=True)
            groessen = np.abs(np.diag(diagonale))
            rang = int(np.count_nonzero(groessen > KOMBINATION_TOLERANZ * groessen[0]))
            eigene = np.sort(reihenfolge[:rang])
            for k in reihenfolge[rang:]:
                anteile = np.linalg.lstsq(klein[:, eigene], klein[:, k], rcond=None)[0]
                # Unbeteiligte Lasten kommen nur als Rundungsrest vor.
                anteile[np.abs(anteile) <= KOMBINATION_TOLERANZ] = 0.0
                anteile = anteile * skala[k] / skala[eigene]
                rest = np.max(np.abs(matrix[:, k] - matrix[:, eigene] @ anteile))
                if (
                    rest <= KOMBINATION_TOLERANZ * np.max(np.abs(matrix[:, k]))
                    and np.max(np.abs(anteile)) <= KOMBINATION_FAKTOR
                ):
                    summen[offen[k]] = tuple(
                        (offen[i], float(a))
                        for i, a in zip(eigene, anteile, strict=True)
                        if a != 0.0
                    )
    aus: list[Lastsumme | None] = []
    for i, v in enumerate(vielfache):
        if v is None:
            aus.append(summen.get(i))
        elif v[0] in summen:
            aus.append(tuple((q, v[1] * a) for q, a in summen[v[0]]))
        else:
            aus.append((v,))
    return aus


def loese_mit_summen(
    kraefte: Sequence[np.ndarray], loese: Callable[[int, np.ndarray], np.ndarray]
) -> list[np.ndarray]:
    """Die Lösung zu jeder Last; `loese(Nummer, Last)` nur für die, die eine eigene brauchen."""
    summen = lastsummen(kraefte)
    fertig = {i: loese(i, kraefte[i]) for i, s in enumerate(summen) if s is None}
    return [
        fertig[i] if s is None else summe_der_loesungen(s, fertig) for i, s in enumerate(summen)
    ]


def summe_der_loesungen(summe: Lastsumme, loesungen: Mapping[int, np.ndarray]) -> np.ndarray:
    """Die Lösung zu einer Lastsumme (lineares Modell)."""
    (i, faktor), *weitere = summe
    ergebnis = faktor * loesungen[i]
    for i, faktor in weitere:
        ergebnis = ergebnis + faktor * loesungen[i]
    return ergebnis


def in_kraftvektor(
    ndof: int, knoten: np.ndarray, kraefte: np.ndarray, vorhanden: np.ndarray | None = None
) -> np.ndarray:
    """Traegt Knotenkraefte in den globalen Kraftvektor ein.

    Freiheitsgrad = 3 * Knoten + Richtung. Mehrere Auswahlen duerfen sich
    ueberlagern; die Kraefte addieren sich dann.
    """
    vektor = (
        np.zeros(ndof, dtype=np.float64)
        if vorhanden is None
        else np.array(vorhanden, dtype=np.float64)
    )
    if vektor.shape != (ndof,):
        raise ValueError(f"Der Kraftvektor muss die Form ({ndof},) haben.")
    nummern = np.asarray(knoten, dtype=np.int64).ravel()
    werte = np.atleast_2d(np.asarray(kraefte, dtype=np.float64))
    if werte.shape != (nummern.size, 3):
        raise ValueError(f"Es gibt {nummern.size} Knoten, aber Kräfte der Form {werte.shape}.")
    if nummern.size and (nummern.min() < 0 or 3 * nummern.max() + 2 >= ndof):
        raise ValueError(
            f"Knotennummern liegen außerhalb des Gitters (größte {int(nummern.max())} bei "
            f"{ndof // 3} Knoten)."
        )
    for richtung in range(3):
        np.add.at(vektor, nummern * 3 + richtung, werte[:, richtung])
    return vektor


def flaechenlast_auf_ebene(
    gitter,
    materiell: np.ndarray,
    achse: int,
    ebene_mm: float,
    spannung_mpa,
) -> np.ndarray:
    """Konsistente Knotenkraefte fuer eine gleichmaessige Flaechenlast.

    **Warum nicht `gleichmaessige_kraft`.** Eine ebene Last gleich auf alle
    Knoten der Flaeche zu verteilen ist nicht dasselbe wie eine gleichmaessige
    Flaechenlast: Ein Knoten mitten in der Flaeche traegt die Flaeche einer
    ganzen Voxelkante im Quadrat, ein Randknoten die Haelfte, ein Eckknoten
    ein Viertel. Wer das uebergeht, erzeugt am Rand der Lastflaeche
    Spannungsspitzen, die es nicht gibt.

    Fuer das trilineare Hexaeder ist die Rechnung exakt: Eine gleichmaessige
    Last auf einer quadratischen Elementflaeche verteilt sich zu gleichen
    Vierteln auf deren vier Knoten. Ein Knoten bekommt also so viele Viertel,
    wie belastete Elementflaechen an ihm haengen.

    Args:
        gitter: Das Voxelgitter.
        materiell: Welche Elemente Material tragen, Form (nel,).
        achse: 0, 1 oder 2 -- die Normale der Lastflaeche.
        ebene_mm: Die Lage der Ebene auf dieser Achse.
        spannung_mpa: Der Spannungsvektor (t_x, t_y, t_z) in MPa.

    Returns:
        Der Kraftvektor ueber alle Freiheitsgrade, Form (ndof,).

    Raises:
        ValueError: wenn die Ebene keine Elementflaeche trifft. Eine Last, die
            nirgends angreift, wird nicht stillschweigend uebergangen.
    """
    if achse not in (0, 1, 2):
        raise ValueError(f"Die Achse muss 0, 1 oder 2 sein, angegeben ist {achse}.")
    spannung = np.asarray(spannung_mpa, dtype=np.float64).ravel()
    if spannung.size != 3 or not np.all(np.isfinite(spannung)):
        raise ValueError(f"Die Spannung braucht drei Zahlen, angegeben ist {spannung_mpa}.")
    maske = np.asarray(materiell, dtype=bool)
    if maske.shape != (gitter.nel,):
        raise ValueError(
            f"Die Materialmaske muss die Form ({gitter.nel},) haben, angegeben ist {maske.shape}."
        )

    h = gitter.h_mm
    tol = 1e-9 * max(h, 1.0)
    koordinaten = gitter.knotenkoordinaten()
    je_element = gitter.elementknoten()

    # Elemente, von denen eine Flaeche auf der Ebene liegt.
    mitten = gitter.elementmittelpunkte()
    beruehrt = maske & (np.abs(np.abs(mitten[:, achse] - ebene_mm) - 0.5 * h) < tol)
    if not np.any(beruehrt):
        raise ValueError(
            f"Auf der Ebene {achse} = {ebene_mm} liegt keine Fläche eines materiellen "
            "Elements. Prüfe die Lage der Lastfläche."
        )

    knoten_der_elemente = je_element[beruehrt]
    auf_ebene = np.abs(koordinaten[knoten_der_elemente, achse] - ebene_mm) < tol
    gewicht = np.zeros(gitter.nknoten, dtype=np.float64)
    np.add.at(gewicht, knoten_der_elemente[auf_ebene], 1.0)

    kraefte = np.outer(gewicht * 0.25 * h * h, spannung)
    knoten = np.flatnonzero(gewicht > 0.0)
    return in_kraftvektor(gitter.ndof, knoten, kraefte[knoten])
