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

import numpy as np

# Ab dieser relativen Abweichung gilt die Resultierende als nicht getroffen.
TOLERANZ = 1e-9
# Fuer das Moment grosszuegiger: Es haengt an der Symmetrie der Knotenmenge.
TOLERANZ_MOMENT = 1e-6


def _pruefe_knoten(knotenkoordinaten: np.ndarray) -> np.ndarray:
    koordinaten = np.atleast_2d(np.asarray(knotenkoordinaten, dtype=np.float64))
    if koordinaten.ndim != 2 or koordinaten.shape[1] != 3:
        raise ValueError(
            f"Die Knotenkoordinaten muessen die Form (n, 3) haben, angegeben ist "
            f"{koordinaten.shape}."
        )
    if koordinaten.shape[0] == 0:
        raise ValueError("Die Knotenmenge ist leer; darauf laesst sich keine Last verteilen.")
    if not np.all(np.isfinite(koordinaten)):
        raise ValueError("Die Knotenkoordinaten enthalten Werte, die keine Zahlen sind.")
    return koordinaten


def gleichmaessige_kraft(knotenkoordinaten: np.ndarray, kraft_N) -> np.ndarray:
    """Verteilt eine Kraft zu gleichen Teilen auf die Knoten. Form (n, 3)."""
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    if kraft.size != 3:
        raise ValueError(f"Die Kraft braucht drei Werte, angegeben sind {kraft.size}.")
    if not np.all(np.isfinite(kraft)):
        raise ValueError(f"Die Kraft enthaelt Werte, die keine Zahlen sind: {kraft}.")
    return np.tile(kraft / koordinaten.shape[0], (koordinaten.shape[0], 1))


def bolzenpressung(knotenkoordinaten: np.ndarray, kraft_N, achse) -> np.ndarray:
    """Verteilt eine Kraft kosinusfoermig ueber die belastete Haelfte einer Bohrung.

    Konzept: "Die Kraft wird gleichmaessig oder fuer Bolzenpressung
    kosinusfoermig verteilt."

    Ein Bolzen drueckt nur gegen die Haelfte der Lochwandung, die in
    Kraftrichtung liegt, und dort am staerksten in der Mitte. Das Gewicht je
    Knoten ist deshalb cos(theta) fuer |theta| <= 90 Grad, wobei theta der
    Winkel zwischen der Kraftrichtung und der Richtung vom Lochmittelpunkt zum
    Knoten ist (jeweils in der Ebene senkrecht zur Bohrungsachse).

    Args:
        knotenkoordinaten: Form (n, 3), die Knoten der Lochwandung.
        kraft_N: Die Gesamtkraft.
        achse: Die Bohrungsachse.

    Die Kraftrichtung selbst bleibt fuer alle Knoten gleich -- verteilt wird
    der Betrag, nicht die Richtung. Eine radiale Verteilung waere naeher an der
    Wirklichkeit, erzeugt aber eine Resultierende, die von der Vorgabe abweicht.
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

    mitte = koordinaten.mean(axis=0)
    relativ = koordinaten - mitte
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
            "Kraft quer zur Achse voraus; nimm die gleichmaessige Verteilung."
        )
    kraft_quer = kraft_quer / np.linalg.norm(kraft_quer)

    with np.errstate(invalid="ignore", divide="ignore"):
        kosinus = np.where(laenge > 1e-12, (quer @ kraft_quer) / np.maximum(laenge, 1e-30), 0.0)
    gewicht = np.clip(kosinus, 0.0, None)
    summe = float(gewicht.sum())
    if summe < 1e-12:
        raise ValueError(
            "Kein Knoten liegt auf der belasteten Haelfte der Bohrung. Zeigt die Kraft in "
            "die erwartete Richtung?"
        )
    return np.outer(gewicht / summe, kraft)


def moment_als_kraeftepaar(knotenkoordinaten: np.ndarray, moment_Nmm) -> np.ndarray:
    """Verteilt ein Moment als Kraeftepaar auf die Knoten. Form (n, 3).

    Konzept: "ein Moment als Kraeftepaar f_i = a * (m x r_i) mit
    a = |M| / Summe |r_i,senkrecht|^2 (m Richtung des Moments, r_i Abstand vom
    Schwerpunkt der Knotenmenge, senkrecht zu m; gueltig fuer symmetrische
    Knotenmengen)."

    Die Formel liefert eine Resultierende von null -- die Kraefte heben sich
    auf, wie es bei einem reinen Moment sein muss. Das **Moment** stimmt nur
    bei symmetrischer Knotenmenge genau; `pruefe_resultierende` rechnet es
    deshalb nach.
    """
    koordinaten = _pruefe_knoten(knotenkoordinaten)
    moment = np.asarray(moment_Nmm, dtype=np.float64).ravel()
    if moment.size != 3:
        raise ValueError(f"Das Moment braucht drei Werte, angegeben sind {moment.size}.")
    if not np.all(np.isfinite(moment)):
        raise ValueError(f"Das Moment enthaelt Werte, die keine Zahlen sind: {moment}.")

    betrag = float(np.linalg.norm(moment))
    if betrag < 1e-15:
        return np.zeros_like(koordinaten)

    richtung = moment / betrag
    relativ = koordinaten - koordinaten.mean(axis=0)
    senkrecht = relativ - np.outer(relativ @ richtung, richtung)
    nenner = float(np.sum(senkrecht**2))
    if nenner < 1e-15:
        raise ValueError(
            "Alle Knoten liegen auf der Momentenachse. Ein Moment laesst sich darauf nicht "
            "als Kraeftepaar verteilen -- die Auswahl braucht Ausdehnung quer zur Achse."
        )
    return (betrag / nenner) * np.cross(np.broadcast_to(richtung, relativ.shape), relativ)


def pruefe_resultierende(
    knotenkoordinaten: np.ndarray,
    knotenkraefte: np.ndarray,
    kraft_N,
    moment_Nmm,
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
        raise ValueError(f"Es gibt {koordinaten.shape[0]} Knoten, aber {kraefte.shape[0]} Kraefte.")
    soll_kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    soll_moment = np.asarray(moment_Nmm, dtype=np.float64).ravel()

    ist_kraft = kraefte.sum(axis=0)
    massstab_kraft = max(float(np.linalg.norm(soll_kraft)), 1.0)
    fehler_kraft = float(np.linalg.norm(ist_kraft - soll_kraft)) / massstab_kraft
    if fehler_kraft > TOLERANZ:
        raise ValueError(
            f"Die Summe der Knotenkraefte stimmt nicht mit der Vorgabe ueberein: "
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
            f"Das Moment der Knotenkraefte stimmt nicht mit der Vorgabe ueberein: "
            f"{ist_moment} statt {soll_moment} Nmm (relative Abweichung "
            f"{fehler_moment:.2e}). Die Momentenformel ist exakt, solange die Knoten in "
            "einer Ebene liegen oder entlang der Momentenachse symmetrisch verteilt sind. "
            "Hier ist beides nicht der Fall -- pruefe, ob die Auswahl die Flaeche ringsum "
            "und ueber die ganze Laenge trifft."
        )


def knotenkraefte(
    knotenkoordinaten: np.ndarray,
    kraft_N=(0.0, 0.0, 0.0),
    moment_Nmm=(0.0, 0.0, 0.0),
    verteilung: str = "gleichmaessig",
    achse=None,
) -> np.ndarray:
    """Baut die Knotenkraefte aus Kraft und Moment und prueft sie nach.

    Args:
        knotenkoordinaten: Form (n, 3), die Knoten der Auswahl.
        kraft_N: Gesamtkraft, greift im Schwerpunkt der Knotenmenge an.
        moment_Nmm: Moment um den Schwerpunkt der Knotenmenge.
        verteilung: "gleichmaessig" oder "bolzenpressung".
        achse: Bohrungsachse; nur fuer "bolzenpressung" noetig.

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

    if verteilung == "gleichmaessig":
        aus_kraft = gleichmaessige_kraft(koordinaten, kraft) if np.any(kraft) else 0.0
    elif verteilung == "bolzenpressung":
        if achse is None:
            raise ValueError(
                "Fuer die Bolzenpressung wird die Bohrungsachse gebraucht; es wurde keine "
                "uebergeben."
            )
        aus_kraft = bolzenpressung(koordinaten, kraft, achse) if np.any(kraft) else 0.0
    else:
        raise ValueError(
            f"Unbekannte Verteilung '{verteilung}'. Moeglich sind 'gleichmaessig' und "
            "'bolzenpressung'."
        )

    aus_moment = moment_als_kraeftepaar(koordinaten, moment) if np.any(moment) else 0.0
    ergebnis = np.zeros_like(koordinaten) + aus_kraft + aus_moment
    pruefe_resultierende(koordinaten, ergebnis, kraft, moment)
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
        raise ValueError(f"Es gibt {nummern.size} Knoten, aber Kraefte der Form {werte.shape}.")
    if nummern.size and (nummern.min() < 0 or 3 * nummern.max() + 2 >= ndof):
        raise ValueError(
            f"Knotennummern liegen ausserhalb des Gitters (groesste {int(nummern.max())} bei "
            f"{ndof // 3} Knoten)."
        )
    for richtung in range(3):
        np.add.at(vektor, nummern * 3 + richtung, werte[:, richtung])
    return vektor
