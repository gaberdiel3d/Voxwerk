"""Ein Dichtefeld von einem Voxelgitter auf ein anderes uebertragen.

Der Baustein fuer Grob-zu-fein: Die Topologie wird auf einem groben
Gitter gefunden und auf dem feinen fertig gerechnet. Dazwischen muss das
Dichtefeld mitwandern -- sonst faengt jede Stufe wieder bei 0,5 an, und
der ganze Gewinn ist dahin.

**Uebertragen wird nach Ort in Millimetern, nicht nach Index.** Die
beiden Gitter haben verschiedene Kantenlaengen, und im Allgemeinen auch
verschiedene Urspruenge und Elementzahlen: `baue_aufgabe` legt das
Gitter um die Geometrie, und wie viele Elemente dabei herauskommen,
haengt an der Kantenlaenge. Ein Indexvergleich waere nur bei einem
ganzzahligen Vielfachen richtig, und selbst dann nur zufaellig.

**Warum naechster Nachbar und nicht trilinear.** Das Dichtefeld einer
fertigen groben Stufe ist nahezu binaer -- der Heaviside hat es dorthin
gebracht. Eine lineare Interpolation wuerde daraus an jeder Kante einen
grauen Saum machen, den die naechste Stufe erst wieder wegprojizieren
muesste. Der naechste Nachbar erhaelt die Binaritaet; die Treppe, die er
hinterlaesst, glaettet der Dichtefilter der neuen Stufe ohnehin in einem
Schritt.
"""

from __future__ import annotations

import numpy as np

from strukturoptimierer.core.problem import Gitter


def uebertrage_dichte(
    dichte: np.ndarray, von: Gitter, nach: Gitter, methode: str = "naechster"
) -> np.ndarray:
    """Das Dichtefeld von `von` auf das Gitter `nach`, Form (nach.nel,).

    Args:
        dichte: Das volle Dichtefeld des Quellgitters, Form (von.nel,).
        von: Das Gitter, auf dem gerechnet wurde.
        nach: Das Gitter, auf dem weitergerechnet wird.
        methode: `naechster` für den bisherigen diskreten Übergang oder
            `trilinear` für eine stetige Interpolation.

    Returns:
        Das Dichtefeld auf dem Zielgitter.

    **Ausserhalb des Quellgitters gilt der Randwert**, nicht null. Die
    beiden Gitter liegen zwar um dieselbe Geometrie, koennen sich am Rand
    aber um eine halbe Zelle unterscheiden. Null einzusetzen hiesse, dem
    Bauteil dort Loecher zu geben, die der grobe Entwurf nie hatte -- und
    die der naechsten Stufe als Entwurfsentscheidung erschienen.

    Raises:
        ValueError: wenn das Feld nicht zum Quellgitter passt.
    """
    werte = np.asarray(dichte, dtype=np.float64).ravel()
    if werte.size != von.nel:
        raise ValueError(
            f"Das Dichtefeld muss {von.nel} Elemente haben (eines je Element des "
            f"Quellgitters), angegeben sind {werte.size}."
        )

    mitten = nach.elementmittelpunkte()  # (nel, 3), in mm
    feld = werte.reshape(von.nelz, von.nely, von.nelx)

    # Vom Ort auf den Index des Quellgitters: Der Mittelpunkt des
    # Quellelements (i, j, k) liegt bei ursprung + (i + 0,5) * h.
    if methode == "trilinear":
        from scipy.ndimage import map_coordinates

        orte = []
        for achse, ursprung in enumerate(von.ursprung_mm):
            orte.append((mitten[:, achse] - ursprung) / von.h_mm - 0.5)
        return map_coordinates(
            feld, np.asarray(orte[::-1]), order=1, mode="nearest", prefilter=False
        )
    if methode != "naechster":
        raise ValueError(f"Unbekannte Methode '{methode}'.")

    indizes = []
    for achse, (anzahl, ursprung) in enumerate(
        (
            (von.nelx, von.ursprung_mm[0]),
            (von.nely, von.ursprung_mm[1]),
            (von.nelz, von.ursprung_mm[2]),
        )
    ):
        roh = (mitten[:, achse] - ursprung) / von.h_mm - 0.5
        indizes.append(np.clip(np.rint(roh).astype(np.int64), 0, anzahl - 1))

    i, j, k = indizes
    return feld[k, j, i]


def start_aus_dichte(
    dichte: np.ndarray, von: Gitter, nach: Gitter, aktiv: np.ndarray, methode: str = "naechster"
) -> np.ndarray:
    """Die Entwurfsvariablen der naechsten Stufe aus der vorigen Dichte.

    Die Schleife arbeitet auf den **aktiven** Elementen, das Dichtefeld
    liegt auf allen. Hier wird beides zusammengebracht: uebertragen,
    dann die aktiven herausgegriffen.

    **Die festen und leeren Zonen kommen nicht mit.** Sie entstehen auf
    jedem Gitter neu aus der Geometrie und sind keine
    Entwurfsentscheidung; sie zu uebertragen hiesse, eine Rundung des
    groben Gitters auf dem feinen festzuschreiben.
    """
    uebertragen = uebertrage_dichte(dichte, von, nach, methode=methode)
    maske = np.asarray(aktiv, dtype=bool).ravel()
    if maske.size != nach.nel:
        raise ValueError(
            f"Die Maske der aktiven Elemente muss {nach.nel} Einträge haben, "
            f"angegeben sind {maske.size}."
        )
    return uebertragen[maske]
