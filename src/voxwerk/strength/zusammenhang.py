# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zusammenhangsprüfung vor dem Lösen: Material, das nicht am Lager hängt, trägt nichts.

**Der Anlass** (Profilmessung 11.11.2026, `docs/arbeitsstand.md`): Ein abgebrochener Lauf ließ ein
Bauteil aus zwei losen Teilen zurück. Das Gleichungssystem der binarisierten Prüfung war singulär
(die losen Teile hängen nur an der Reststeifigkeit `e_min` leerer Elemente), der AMG-Löser
scheiterte nach 2000 Iterationen, und der Rückfall auf ein direktes Verfahren kostete 547 s von
elf Minuten.

Lose Teile ohne Last tragen nichts; sie werden **vor dem Lösen** aus der Rechnung genommen. Last an
einem losen Teil lässt sich nicht lösen und wird gemeldet (`kraefte_auf_losem_material`).

**Zusammenhang wie in der FE-Rechnung:** Elemente, die einen Knoten teilen -- auch nur eine Kante
oder Ecke --, sind über die Steifigkeitsmatrix gekoppelt. Gerechnet wird auf dem Elementgitter mit
26er-Nachbarschaft (`scipy.ndimage.label`); das braucht keine Matrix und kaum Speicher.

**Das Lager muss das ganze Teil festhalten (15.11.2026).** Ein Lagerknoten am Teil genügt nicht: Ein
Teil, das an einem einzigen Knoten, an einer Geraden von Knoten oder nur an Federn in einer Richtung
hängt, kann sich um das Lager drehen oder verschieben -- ein Mechanismus, die Matrix ist praktisch
singulär. Gemessen an `x_achse_lastarten` nach 10 Iterationen (Wand um die rechte Bohrung, allein an
einer Feder nur in z): drei Moden mit Eigenwert 1e-6 gegen 1e-2 beim nächsten, der Mehrgitterlöser
fiel auf AMG zurück und der rechnete 337 s bis zum Scheitern. Deshalb zählt ein Teil nur als
tragend, wenn seine gestützten Freiheitsgrade **alle sechs Starrkörperbewegungen** sperren
(Rang 6, siehe `_haelt_alle_bewegungen`).

**Aber nur, wenn es nichts zu tragen hat.** Ein Teil, das nicht alle Bewegungen sperrt, aber eine
angegriffene Last trägt, bleibt in der Rechnung wie bisher: Ein Zugstab, der nur in z gelagert ist
und nur in z belastet wird, ist singulär, aber lösbar (die Last hat keinen Anteil in den freien
Bewegungen), und die Rechnung ist mit ihm seit jeher gelaufen. Entfernt werden nur Teile, die
labil **und** ohne angreifende Last sind: Sie bleiben nach der Rechnung ohnehin unbewegt.

**Gelenkkrümel entfallen zuerst (26.11.2026).** Eine Insel unter `KRUEMEL_VOXEL` Elementen, die nur
über Kante oder Ecke am Rest hängt, ist ein Gelenk, das allein `e_min` hält. Am Fontblock
(0,65 mm) gab es 76 davon, 64 einzelne Elemente; der AMG-Löser blieb bei 2e-7 stehen, und
Festigkeitsprüfung wie Spannungsbild fielen aus. Ohne die 83 Elemente lief die Prüfung durch
(Auslastung 0,183; Nachweis am Netz 0,195). Das Netz entfernt dieselben Krümel als Splitter
(`postprocess.netz.KRUEMEL_VOXEL`, dieselbe Konstante); geprüft wird damit das Teil, das gedruckt
wird. Ausgenommen sind Krümel mit geschütztem Element, Lager- oder Lastknoten. Was danach nur noch
über einen entfernten Krümel hing, ist lose und folgt den Regeln oben.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from voxwerk.core.problem import Aufgabe

_NACHBARSCHAFT = np.ones((3, 3, 3), dtype=bool)
"""26er-Nachbarschaft: Elemente mit gemeinsamem Knoten (Fläche, Kante oder Ecke)."""


def gelenkkruemel(
    gitter,
    materiell: np.ndarray,
    gehalten_knoten: np.ndarray,
    geschuetzt: np.ndarray | None = None,
) -> np.ndarray:
    """Elemente in Inseln unter `KRUEMEL_VOXEL`, die mit dem Rest nur Kanten oder Ecken teilen.

    Inseln sind hier über **Flächen** zusammenhängend; ausgenommen sind Inseln mit einem
    geschützten Element oder einem Knoten aus `gehalten_knoten` (Lager, Last).

    Returns:
        Elementmaske, Form (nel,): Teilmenge von `materiell`.
    """
    from voxwerk.postprocess.netz import KRUEMEL_VOXEL  # noqa: PLC0415

    maske = np.asarray(materiell, dtype=bool).ravel()
    etiketten, anzahl = ndimage.label(maske.reshape(gitter.nelz, gitter.nely, gitter.nelx))
    etiketten = etiketten.ravel()
    if anzahl == 0:
        return np.zeros(gitter.nel, dtype=bool)
    klein = np.bincount(etiketten, minlength=anzahl + 1) < KRUEMEL_VOXEL
    klein[0] = False
    ausgenommen = np.zeros(anzahl + 1, dtype=bool)
    if geschuetzt is not None:
        ausgenommen[np.unique(etiketten[np.asarray(geschuetzt, dtype=bool).ravel() & maske])] = True
    gehalten = np.zeros(gitter.nknoten, dtype=bool)
    gehalten[np.asarray(gehalten_knoten, dtype=np.int64).ravel()] = True
    beruehrt = gehalten[gitter.elementknoten()].any(axis=1) & maske
    ausgenommen[np.unique(etiketten[beruehrt])] = True
    return (klein & ~ausgenommen)[etiketten] & maske


def tragende_elemente(
    gitter,
    materiell: np.ndarray,
    gesperrte_dofs: np.ndarray,
    belastete_knoten: np.ndarray | None = None,
    geschuetzt: np.ndarray | None = None,
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
) -> np.ndarray:
    """Die Elemente des Materials, die über Knoten mit einem Lagerknoten zusammenhängen.

    Args:
        gitter: Das Voxelgitter.
        materiell: Elementmaske, Form (nel,): was als Material gilt (fest oder binarisiert).
        gesperrte_dofs: Die gestützten Freiheitsgrade (Lager und Federn).
        belastete_knoten: Knoten, an denen eine Last angreift (ohne Volumenlast). Ein Teil, das
            nicht alle Starrkörperbewegungen sperrt, bleibt nur, wenn es einen davon berührt;
            ohne Angabe gilt keiner als belastet.
        geschuetzt: Elementmaske der geschützten Zonen; ein Krümel mit geschütztem Element
            bleibt (`gelenkkruemel`).
        schraeg: Die Bolzenlager (Knoten, Projektoren Q). Ihre Knoten halten nur in den
            Richtungen von Q, nicht in allen dreien, die `gesperrte_dofs` für sie nennt; ein Teil
            an einer einzigen Bohrung dreht sich frei um den Bolzen.

    Returns:
        Elementmaske, Form (nel,): Teilmenge von `materiell`. Ohne Material am Lager ist sie leer.

    Raises:
        ValueError: wenn die Maske nicht zu den Elementen des Gitters passt.
    """
    maske = np.asarray(materiell, dtype=bool).ravel()
    if maske.size != gitter.nel:
        raise ValueError(f"Die Maske braucht {gitter.nel} Elemente, angegeben sind {maske.size}.")
    if not np.any(maske):
        return np.zeros(gitter.nel, dtype=bool)

    gehalten_knoten = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64) // 3)
    if belastete_knoten is not None:
        gehalten_knoten = np.union1d(
            gehalten_knoten, np.asarray(belastete_knoten, dtype=np.int64).ravel()
        )
    maske = maske & ~gelenkkruemel(gitter, maske, gehalten_knoten, geschuetzt)

    etiketten, _anzahl = ndimage.label(
        maske.reshape(gitter.nelz, gitter.nely, gitter.nelx), structure=_NACHBARSCHAFT
    )
    etiketten = etiketten.ravel()

    lagerknoten = np.zeros(gitter.nknoten, dtype=bool)
    lagerknoten[np.unique(np.asarray(gesperrte_dofs, dtype=np.int64) // 3)] = True
    am_lager = lagerknoten[gitter.elementknoten()].any(axis=1) & maske
    kandidaten = np.unique(etiketten[am_lager])
    kandidaten = kandidaten[kandidaten > 0]
    if kandidaten.size == 0:
        return np.zeros(gitter.nel, dtype=bool)

    stuetz_knoten, stuetz_richtung = _stuetzrichtungen(gesperrte_dofs, schraeg)
    koordinaten = gitter.knotenkoordinaten()
    elementknoten = gitter.elementknoten()
    belastet = np.zeros(gitter.nknoten, dtype=bool)
    if belastete_knoten is not None:
        belastet[np.asarray(belastete_knoten, dtype=np.int64).ravel()] = True
    behalten = []
    for nummer in kandidaten:
        knoten_des_teils = elementknoten[etiketten == nummer]
        if _haelt_alle_bewegungen(knoten_des_teils, stuetz_knoten, stuetz_richtung, koordinaten):
            behalten.append(nummer)
        elif belastet[knoten_des_teils.ravel()].any():
            behalten.append(nummer)  # labil, aber belastet: wie bisher in der Rechnung
    return maske & np.isin(etiketten, behalten)


RANG_TOLERANZ = 1e-6
"""Kleinster Singulärwert gegen den größten, ab dem eine Starrkörperbewegung als gesperrt gilt.

Auf einer Geraden liegende Lagerknoten ergeben rechnerisch null (bis auf Rundung, 1e-16); 1e-6
trennt das von einem Lager, das nur knapp nicht auf einer Geraden liegt und noch festhält.
"""


def _stuetzrichtungen(
    gesperrte_dofs: np.ndarray, schraeg: tuple[np.ndarray, np.ndarray] | None
) -> tuple[np.ndarray, np.ndarray]:
    """Je gestützte Richtung ihr Knoten und ihr Einheitsvektor, Formen (k,) und (k, 3).

    Achsenfreiheitsgrade ergeben e_x, e_y, e_z; ein Bolzenknoten ergibt die Eigenvektoren seines
    Projektors Q zum Eigenwert 1 (die gesperrten Richtungen), nicht seine drei Achsen.
    """
    dofs = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64))
    knoten, richtung = dofs // 3, np.eye(3)[dofs % 3]
    if schraeg is None or schraeg[0].size == 0:
        return knoten, richtung
    sperrknoten = np.asarray(schraeg[0], dtype=np.int64)
    achse = ~np.isin(knoten, sperrknoten)
    werte, vektoren = np.linalg.eigh(np.asarray(schraeg[1], dtype=np.float64))
    welcher, spalte = np.nonzero(werte > 0.5)
    return (
        np.concatenate([knoten[achse], sperrknoten[welcher]]),
        np.concatenate([richtung[achse], vektoren[welcher, :, spalte]]),
    )


def _haelt_alle_bewegungen(
    knoten_des_teils: np.ndarray,
    stuetz_knoten: np.ndarray,
    stuetz_richtung: np.ndarray,
    koordinaten: np.ndarray,
) -> bool:
    """Sperren die gestützten Richtungen eines Teils alle sechs Starrkörperbewegungen?

    Jede gestützte Richtung e eines Knotens r im Teil ist eine Zeile `(e, (a x r) . e)` für die
    drei Verschiebungen und die drei Drehungen um die Achsen a; das Teil ist festgehalten, wenn
    diese Zeilen den Rang 6 haben. Eine Feder zählt wie ein Lager (es kommt auf die
    **Richtungen** an, nicht auf ihre Steifigkeit). Ein einzelner Knoten, eine Gerade von Knoten,
    eine einzige Richtung oder eine einzige Bohrung im Bolzenlager ergeben weniger: Das Teil ist
    ein Gelenk, ein Scharnier oder gleitet.

    Args:
        knoten_des_teils: Die Elementknoten (m, 8) der Elemente des Teils.
        stuetz_knoten: Je gestützte Richtung der Aufgabe ihr Knoten (`_stuetzrichtungen`).
        stuetz_richtung: Dazu der Einheitsvektor der Richtung, Form (k, 3).
        koordinaten: Die Knotenkoordinaten des Gitters (nknoten, 3).
    """
    knoten = np.unique(knoten_des_teils.ravel())
    im_teil = np.isin(stuetz_knoten, knoten)
    if not np.any(im_teil):
        return False
    ort = koordinaten[stuetz_knoten[im_teil]]
    richtung = stuetz_richtung[im_teil]
    # Auf den Schwerpunkt der gestützten Knoten bezogen und auf die Ausdehnung normiert, damit
    # Verschiebungen und Drehungen gleich gewichtet sind.
    ort = ort - ort.mean(axis=0)
    ausdehnung = float(np.abs(ort).max())
    if ausdehnung > 0.0:
        ort = ort / ausdehnung
    zeilen = np.zeros((richtung.shape[0], 6), dtype=np.float64)
    zeilen[:, :3] = richtung
    # Drehung um x: u = (0, -z, y); um y: u = (z, 0, -x); um z: u = (-y, x, 0)
    x, y, z = ort[:, 0], ort[:, 1], ort[:, 2]
    drehung = np.stack(
        [
            np.stack([np.zeros_like(x), -z, y], axis=1),
            np.stack([z, np.zeros_like(x), -x], axis=1),
            np.stack([-y, x, np.zeros_like(x)], axis=1),
        ],
        axis=1,
    )  # (n, 3 Drehungen, 3 Komponenten)
    zeilen[:, 3:] = np.einsum("nac,nc->na", drehung, richtung)
    singulaer = np.linalg.svd(zeilen, compute_uv=False)
    return bool(singulaer.size == 6 and singulaer[5] > RANG_TOLERANZ * singulaer[0])


def belastete_knoten_der_aufgabe(aufgabe) -> np.ndarray:
    """Die Knoten, an denen in irgendeinem Lastfall eine Last angreift (ohne Volumenlast).

    Das sind die Lasten der Auswahlen (`Lastfall.last_an_auswahlen`).
    """
    knoten = [
        np.flatnonzero(np.asarray(lastfall.last_an_auswahlen)) // 3
        for lastfall in aufgabe.lastfaelle
    ]
    return np.unique(np.concatenate(knoten)) if knoten else np.empty(0, dtype=np.int64)


def kraefte_auf_losem_material(
    gitter, tragend: np.ndarray, materiell: np.ndarray, kraft_N: np.ndarray
) -> bool:
    """Greift Last an einem Knoten an, der nur an **losem** Material hängt?

    Lose ist Material, das zu `materiell` gehört, aber nicht zu `tragend`. Last an einem losen
    Teil lässt sich nicht lösen: Das Teil hat kein Lager. Knoten ohne jedes Material
    prüft `fehler_der_lastanbindung` gesondert.

    Raises:
        ValueError: bei einem Kraftvektor, der nicht zu den Freiheitsgraden des Gitters passt.
    """
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    if kraft.size != gitter.ndof:
        raise ValueError(
            f"Der Kraftvektor braucht {gitter.ndof} Freiheitsgrade, angegeben sind {kraft.size}."
        )
    belastet = np.unique(np.flatnonzero(kraft) // 3)
    if belastet.size == 0:
        return False
    lose = np.asarray(materiell, dtype=bool) & ~np.asarray(tragend, dtype=bool)
    an_losem = np.zeros(gitter.nknoten, dtype=bool)
    an_losem[gitter.elementknoten()[lose].ravel()] = True
    return bool(np.any(an_losem[belastet]))


class LastknotenOhneMaterial(RuntimeError):
    """Eine eingeprägte Knotenlast greift außerhalb des binarisierten Materials an."""


UMVERTEILUNG_REICHWEITE = 3.0
"""Größter Abstand (in Elementkanten) eines tragenden Knotens zum Lastknoten bei der Umlegung."""

_UMVERTEILUNG_TOLERANZ = 1e-9
"""Relative Restabweichung von Kraft und Moment, bis zu der eine Umlegung als erhalten gilt."""


def _schiefsymmetrisch(ort: np.ndarray) -> np.ndarray:
    """Matrizen S (n, 3, 3) mit `S @ g = ort x g`."""
    x, y, z = ort[:, 0], ort[:, 1], ort[:, 2]
    null = np.zeros_like(x)
    return np.stack(
        [
            np.stack([null, -z, y], axis=1),
            np.stack([z, null, -x], axis=1),
            np.stack([-y, x, null], axis=1),
        ],
        axis=1,
    )


def verteile_unangebundene_lasten(
    aufgabe: Aufgabe, materiell: np.ndarray, tragend: np.ndarray
) -> tuple[Aufgabe, tuple[int, ...]]:
    """Legt Knotenlasten ohne Materialanbindung auf tragende Knoten in der Nähe um.

    Je Lastfall werden die Kräfte der Knoten, an denen kein Material hängt, durch Kräfte auf
    tragende Materialknoten innerhalb von `UMVERTEILUNG_REICHWEITE` Elementkanten ersetzt.
    **Gesamtkraft und Gesamtmoment bleiben exakt erhalten** (sechs Gleichungen); unter den
    Lösungen gilt die mit kleinster gewichteter Quadratsumme, Gewicht `1 + (d/h)^2` mit dem
    Abstand d zum nächsten ursprünglichen Lastknoten.

    Lose Teile sind kein Ziel, und Last an ihnen bleibt Sache von `fehler_der_lastanbindung`.

    Returns:
        Die Aufgabe (dieselbe, wenn nichts umzulegen war) und je Lastfall die Zahl der
        umgelegten Lastknoten.

    Raises:
        LastknotenOhneMaterial: wenn kein tragender Knoten in Reichweite ist oder sich Kraft und
            Moment dort nicht darstellen lassen (zum Beispiel Knoten auf einer Geraden).
    """
    gitter = aufgabe.gitter
    an_material = gitter.materielle_knoten(materiell)
    an_tragendem = gitter.materielle_knoten(tragend)
    koordinaten = gitter.knotenkoordinaten()
    neue_lastfaelle = []
    anzahlen = []
    geaendert = False
    for lastfall in aufgabe.lastfaelle:
        quelle = lastfall.last_an_auswahlen.reshape(-1, 3)
        belastet = np.any(quelle != 0.0, axis=1)
        fehlend = np.flatnonzero(belastet & ~an_material)
        anzahlen.append(int(fehlend.size))
        if fehlend.size == 0:
            neue_lastfaelle.append(lastfall)
            continue
        kraft = quelle[fehlend]
        mitte = koordinaten[fehlend].mean(axis=0)
        ziel = np.concatenate(
            [kraft.sum(axis=0), np.cross(koordinaten[fehlend] - mitte, kraft).sum(axis=0)]
        )
        abstand, _ = cKDTree(koordinaten[fehlend]).query(
            koordinaten, distance_upper_bound=UMVERTEILUNG_REICHWEITE * gitter.h_mm
        )
        kandidaten = np.flatnonzero(an_tragendem & np.isfinite(abstand))
        fehler = LastknotenOhneMaterial(
            f"Im Lastfall {lastfall.nummer} haben {fehlend.size} von {np.count_nonzero(belastet)} "
            "Lastknoten keinen Kontakt zu einem Materialelement"
        )
        if kandidaten.size == 0:
            raise LastknotenOhneMaterial(
                f"{fehler} und es liegt kein tragendes Material in Reichweite "
                f"({UMVERTEILUNG_REICHWEITE:g} Elementkanten). Bitte die Lastauswahl und die "
                "geschützte Zone an der Lasteinleitung prüfen."
            )
        # Spalten: g_j (3 Komponenten) je Kandidat; Zeilen: Kraft (3) und Moment um `mitte` (3).
        matrix = np.zeros((6, 3 * kandidaten.size))
        matrix[:3] = np.tile(np.eye(3), kandidaten.size)
        schief = _schiefsymmetrisch(koordinaten[kandidaten] - mitte)
        matrix[3:] = np.concatenate(list(schief), axis=1)
        gewicht = 1.0 + (abstand[kandidaten] / gitter.h_mm) ** 2
        skala = np.repeat(1.0 / np.sqrt(gewicht), 3)
        # Gestützte Freiheitsgrade nehmen keine Kraft auf (sie liefe ins Lager).
        frei = ~np.isin((3 * kandidaten[:, None] + np.arange(3)).ravel(), aufgabe.gestuetzte_dofs)
        y = np.linalg.lstsq((matrix * skala)[:, frei], ziel, rcond=None)[0]
        verteilt = np.zeros(3 * kandidaten.size)
        verteilt[frei] = skala[frei] * y
        rest = matrix @ verteilt - ziel
        verteilt = verteilt.reshape(-1, 3)
        if np.linalg.norm(rest) > _UMVERTEILUNG_TOLERANZ * max(np.linalg.norm(ziel), 1e-300):
            raise LastknotenOhneMaterial(
                f"{fehler}. Kraft und Moment lassen sich auf dem tragenden Material in Reichweite "
                "nicht erhalten (Moment ohne Hebelarm). Bitte die Lastauswahl prüfen."
            )
        delta = np.zeros_like(quelle)
        delta[fehlend] = -kraft
        delta[kandidaten] += verteilt
        delta = delta.ravel()
        neue_lastfaelle.append(
            replace(
                lastfall,
                kraft_N=lastfall.kraft_N + delta,
                einleitung_N=None
                if lastfall.einleitung_N is None
                else lastfall.einleitung_N + delta,
            )
        )
        geaendert = True
    if not geaendert:
        return aufgabe, tuple(anzahlen)
    return replace(aufgabe, lastfaelle=tuple(neue_lastfaelle)), tuple(anzahlen)


def fehler_der_lastanbindung(
    aufgabe: Aufgabe, materiell: np.ndarray, tragend: np.ndarray
) -> RuntimeError | None:
    """Meldet Knotenkräfte ohne Material am Angriffsknoten oder an einem losen Teil.

    Dichteabhängige Volumenlasten entstehen erst auf den verbliebenen Elementen.
    Bei Auswahlkräften muss jeder belastete Knoten die Last selbst einleiten können,
    auch bei einem Kräftepaar mit verschwindender Resultierender.
    """
    an_material = aufgabe.gitter.materielle_knoten(materiell)
    hat_lose_teile = np.any(materiell & ~tragend)
    for lastfall in aufgabe.lastfaelle:
        kraft = lastfall.kraft_bei(tragend)
        belastet = np.any(kraft.reshape(-1, 3) != 0.0, axis=1)
        fehlend = np.count_nonzero(belastet & ~an_material)
        if fehlend:
            return LastknotenOhneMaterial(
                f"Im Lastfall {lastfall.nummer} haben {fehlend} von {np.count_nonzero(belastet)} "
                "Lastknoten keinen Kontakt zu einem Materialelement. Bitte die Lastauswahl und die "
                "geschützte Zone an der Lasteinleitung prüfen."
            )
        if hat_lose_teile and kraefte_auf_losem_material(aufgabe.gitter, tragend, materiell, kraft):
            return RuntimeError(
                f"Lastfall {lastfall.nummer} greift an einem losen Teil an, das nicht am Lager "
                "hängt. Bitte den Lastweg zum Lager prüfen."
            )
    return None
