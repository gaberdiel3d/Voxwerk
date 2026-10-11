"""M5-Abnahme am Testteil des Nutzers: echte CAD-Geometrie, Loecher, zwei Lagen.

Erstes Bauteil, das nicht aus einem Quader besteht. Gerechnet wird aus
`examples/test1_kragarm.yaml`, also ueber denselben Weg, den ein Nutzer geht:
Konfiguration lesen, STEP vernetzen, voxelisieren, Zonen setzen, optimieren.

**Zwei Lagen, mit Absicht.** Sie beantworten verschiedene Fragen:

* `flach` (25 mm hoch, 15 Gitterschichten) ist die Lage, in der man das Teil
  drucken wuerde: Lochachsen senkrecht, Biegespannung in der Schichtebene.
  Fuer den Ueberhangfilter ist sie aber ein schwacher Pruefstein -- bei so
  wenigen Schichten kann sich die Selbststuetzbedingung kaum verketten.
* `hochkant` (75 mm hoch, 40 Gitterschichten) beansprucht genau das, was M5
  bringt. Dazu wird das 15-mm-Loch zu einer 15-mm-Bruecke und liegt damit
  **ueber** der erlaubten Laenge von 10 mm -- der Brueckenterm muss es also
  abweisen, nicht durchlassen.

Die bequeme Lage allein abzunehmen haette M5 bestaetigt, ohne es zu pruefen.

**Die Abnahmepunkte.**

1. Laeuft es durch, auf echter Geometrie mit Loechern?
2. Bleiben die geschuetzten Zonen vollstaendig? Die Lochwandungen sind als
   `fest` gesetzt; fehlt dort Material, ist die Zone nicht dicht.
3. Ist der **binarisierte** Entwurf druckbar? Geprueft wird diskret: Hat jedes
   Element mit Dichte ueber der Schwelle Material in seinem Stuetzbereich der
   Schicht darunter? Das ist die Ueberhangregel ohne glatte Naeherung.
4. Wird die Zielmasse getroffen?
5. Was sagt die Netzpruefung zu Brueckenlaenge und Verankerung?

**Warum Punkt 3 nicht ueber ein Nachfiltern laeuft.** Der naheliegende Weg
ist, das Ergebnis noch einmal durch den Filter zu schicken und zu zaehlen,
wie viele Elemente dabei die Schwelle 0,5 wechseln. So steht es in
`tests/test_kette_mit_filter.py`, und auf kleinen Gittern ist es
aussagekraeftig. Hier nicht: Langelaars Filter ist **nicht idempotent**, ein
zweiter Durchgang verschiebt die Dichte um bis zu 0,04, und bei 31.668
Elementen mit 6 Prozent Graubereich liegt immer eines so dicht an der
Schwelle, dass es kippt. Gemessen waren es 3 und 1 Element -- das ist eine
Eigenschaft der Methode, keine Aussage ueber die Druckbarkeit. Die Zahl wird
weiter ausgegeben, aber als das, was sie ist.

Die Dichtefelder werden gespeichert. Jede Folgefrage an dasselbe Ergebnis
soll keine 25 Minuten kosten; `--aus-datei` rechnet nicht neu.

Aufruf:
    python -u spikes/m5_abnahme_testteil.py
    python -u spikes/m5_abnahme_testteil.py --lage hochkant
    python -u spikes/m5_abnahme_testteil.py --aus-datei
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.config.lesen import lies_konfiguration  # noqa: E402
from strukturoptimierer.core import Gitter  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from strukturoptimierer.manufacturing import Ueberhangfilter  # noqa: E402
from strukturoptimierer.manufacturing.brueckenpruefung import pruefe_bruecken  # noqa: E402
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402
from strukturoptimierer.postprocess.netz import pruefe_netz, zu_netz  # noqa: E402

WURZEL = Path(__file__).resolve().parents[1]
KONFIGURATION = WURZEL / "examples" / "test1_kragarm.yaml"
ERGEBNISSE = WURZEL / "ergebnisse"
LAGEN = ("flach", "hochkant")
SCHWELLE = 0.5


def _verschoben(feld: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Eine Schicht um (dy, dx) versetzt; ueber den Rand hinaus gilt "leer".

    Bewusst mit Schnitten und nicht mit `np.roll`: Beim Rollen kommt die
    Gegenseite herein, und am Gebietsrand waere das eine Stuetze, die es
    nicht gibt.
    """
    aus = np.zeros_like(feld)
    ny, nx = feld.shape
    y0, y1 = max(0, dy), min(ny, ny + dy)
    x0, x1 = max(0, dx), min(nx, nx + dx)
    if y0 >= y1 or x0 >= x1:
        return aus
    aus[y0:y1, x0:x1] = feld[y0 - dy : y1 - dy, x0 - dx : x1 - dx]
    return aus


def ungestuetzte_elemente(
    dichte: np.ndarray, gitter: Gitter, filter_: Ueberhangfilter
) -> tuple[int, int, np.ndarray]:
    """Wie viele binarisierte Elemente ohne Stuetze darunter stehen.

    Die Ueberhangregel diskret: Ein Element gilt als gestuetzt, wenn in seinem
    Stuetzbereich der Schicht darunter Material liegt. Die Bettschicht ist
    immer gestuetzt -- sie liegt auf der Druckplatte.

    Zurueck kommen die Zahl der Verstoesse, die Zahl der Materialelemente und
    die Verstoesse je Schicht. Ein Verstoss ist **nicht** zwangslaeufig ein
    Fehler: Bis zur erlaubten Brueckenlaenge darf Material freitragen. Was
    davon eine zulaessige Bruecke ist, entscheidet die Netzpruefung.
    """
    feld = (dichte > SCHWELLE).reshape(gitter.nelz, gitter.nely, gitter.nelx)
    je_schicht = np.zeros(gitter.nelz, dtype=int)
    for k in range(filter_.bettschicht + 1, gitter.nelz):
        gestuetzt = np.zeros_like(feld[k])
        for dy, dx in filter_.stuetzversaetze:
            gestuetzt |= _verschoben(feld[k - 1], int(dy), int(dx))
        je_schicht[k] = int(np.count_nonzero(feld[k] & ~gestuetzt))
    return int(je_schicht.sum()), int(np.count_nonzero(feld)), je_schicht


def pruefe(lage: str, iterationen: int, aus_datei: bool) -> None:
    konfiguration = lies_konfiguration(KONFIGURATION)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=lage)
    aufgabe = aufbau.aufgabe
    gitter = aufgabe.gitter
    ablage = ERGEBNISSE / f"m5_abnahme_{lage}.npy"

    print(f"\n{'=' * 84}")
    print(f"Lage '{lage}'")
    print(f"{'=' * 84}")
    print(
        f"  Gitter {gitter.nelx} x {gitter.nely} x {gitter.nelz} = {gitter.nel} Elemente, "
        f"Voxel {gitter.h_mm} mm, {gitter.nelz} Gitterschichten"
    )
    print(
        f"  aktiv {int(aufgabe.zonen.aktiv.sum())}, fest {int(aufgabe.zonen.fest.sum())}, "
        f"leer {int(aufgabe.zonen.leer.sum())}"
    )
    for warnung in aufbau.warnungen:
        print(f"  Warnung beim Aufbau: {warnung}")

    if aus_datei and ablage.exists():
        dichte = np.load(ablage)
        print(f"\n  Dichtefeld aus {ablage.name} gelesen, nicht neu gerechnet.")
        kennzahlen = None
    else:
        begonnen = time.perf_counter()
        lauf = fuehre_lauf_aus(aufgabe, konstanten=Konstanten(max_iterationen=iterationen))
        dauer = time.perf_counter() - begonnen
        kennzahlen = lauf.ergebnis
        dichte = kennzahlen.dichte
        ERGEBNISSE.mkdir(parents=True, exist_ok=True)
        np.save(ablage, dichte)
        print(
            f"\n  c = {kennzahlen.nachgiebigkeit:.4f}, Mnd = {kennzahlen.grauanteil:.2%}, "
            f"Volumenanteil {kennzahlen.volumenanteil:.5f} "
            f"(Ziel {aufgabe.ziel.verbleibender_anteil:.5f})"
        )
        print(f"  {kennzahlen.abbruchgrund}, {dauer / 60:.1f} min, gesichert in {ablage.name}")
        for warnung in kennzahlen.warnungen:
            print(f"  Warnung: {warnung[:110]}")

    filter_ = Ueberhangfilter(
        gitter,
        aufgabe.zonen,
        winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
        bruecken_laenge_mm=aufgabe.drucker.bruecken_laenge_mm,
    )

    # 2. Geschuetzte Zonen
    fest = aufgabe.zonen.fest
    if np.any(fest):
        kleinste = float(dichte[fest].min())
        print(
            f"\n  [2] geschuetzte Zonen: {int(fest.sum())} Elemente, kleinste Dichte "
            f"{kleinste:.6f}  -> {'vollstaendig' if kleinste > SCHWELLE else 'NICHT DICHT'}"
        )

    # 3. Druckbarkeit des binarisierten Entwurfs, diskret
    verstoesse, material, je_schicht = ungestuetzte_elemente(dichte, gitter, filter_)
    print(
        f"  [3] ungestuetzt (binarisiert, strenge 45-Grad-Regel): {verstoesse} von "
        f"{material} Materialelementen ({100.0 * verstoesse / max(1, material):.3f} %)"
    )
    if verstoesse:
        betroffen = np.flatnonzero(je_schicht)
        print(
            f"      in den Schichten {betroffen.min()} bis {betroffen.max()} "
            f"(Bettschicht {filter_.bettschicht}), hoechstens {int(je_schicht.max())} je Schicht"
        )
        print("      Hinweis: Bis zur erlaubten Brueckenlaenge ist das zulaessig -- siehe [5].")

    # 4. Zielmasse (nur wenn frisch gerechnet)
    if kennzahlen is not None:
        abweichung = kennzahlen.volumenanteil - aufgabe.ziel.verbleibender_anteil
        print(f"  [4] Zielmasse: {abweichung * 100:+.3f} Prozentpunkte daneben")

    # Zum Vergleich: der nicht idempotente Nachfilterwert, als das was er ist
    nochmal = filter_.gedruckte_dichte(dichte[aufgabe.zonen.aktiv])
    gewechselt = int(np.count_nonzero((nochmal >= SCHWELLE) != (dichte >= SCHWELLE)))
    print(
        f"      (Nachfiltern verschiebt {gewechselt} Elemente ueber die Schwelle, "
        f"groesste Bewegung {float(np.abs(nochmal - dichte).max()):.3e} -- "
        "Eigenschaft der Methode, kein Druckbarkeitsmass)"
    )

    # 5. Netzpruefung
    netz = zu_netz(dichte, gitter, schwelle=SCHWELLE)
    befund = pruefe_netz(netz)
    print(
        f"\n  [5] Netz: {len(netz.faces)} Dreiecke, geschlossen {netz.is_watertight}, "
        f"Koerper {netz.body_count}, in Ordnung {befund.in_ordnung}"
    )
    bruecken = pruefe_bruecken(
        netz,
        schichthoehe_mm=aufgabe.drucker.schichthoehe_mm,
        winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
        bruecken_laenge_mm=aufgabe.drucker.bruecken_laenge_mm,
    )
    print(
        f"      Brueckenpruefung: {len(bruecken.meldungen)} Meldungen ueber "
        f"{bruecken.schichten} Schichten, ungestuetzte Flaeche "
        f"{bruecken.ungestuetzte_flaeche_mm2:.1f} mm^2, in Ordnung {bruecken.in_ordnung}"
    )
    for meldung in bruecken.meldungen[:5]:
        print(
            f"        Schicht {meldung.schicht} bei z = {meldung.hoehe_mm:.2f} mm: "
            f"{meldung.art}, {meldung.flaeche_mm2:.1f} mm^2, Spanne {meldung.laenge_mm:.1f} mm"
        )
    if len(bruecken.meldungen) > 5:
        print(f"        ... und {len(bruecken.meldungen) - 5} weitere")


def main() -> int:
    zerleger = argparse.ArgumentParser()
    zerleger.add_argument("--lage", choices=LAGEN, help="nur diese Lage")
    zerleger.add_argument("--iterationen", type=int, default=150)
    zerleger.add_argument(
        "--aus-datei", action="store_true", help="gespeichertes Dichtefeld nutzen"
    )
    args = zerleger.parse_args()

    print("M5-Abnahme am Testteil: echte CAD-Geometrie mit Loechern")
    print(f"Konfiguration: {KONFIGURATION.name}, {args.iterationen} Iterationen")

    for lage in (args.lage,) if args.lage else LAGEN:
        pruefe(lage, args.iterationen, args.aus_datei)

    print(f"\n{'=' * 84}")
    print(
        "Lesart: Abgenommen ist M5, wenn es durchlaeuft, die geschuetzten Zonen\n"
        "dicht bleiben, die Zielmasse stimmt und die Netzpruefung keine zu lange\n"
        "oder einseitig verankerte Bruecke meldet. Punkt 3 zaehlt die strengen\n"
        "Verstoesse; welche davon zulaessige Bruecken sind, entscheidet erst [5]."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
