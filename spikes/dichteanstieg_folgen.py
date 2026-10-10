"""Stoert der Dichteanstieg in Aufbaurichtung, oder faellt er nur auf?

`spikes/xi0_fortsetzung.py` hat gezeigt, **dass** er auftritt: ohne
Brueckenterm steigen 62,3 Prozent der Graupaare nach oben, und die mittlere
Zwischendichte waechst von 0,164 in den unteren zehn Schichten auf 0,666 in
den oberen. Langelaar (2017), Abschnitt 3.4.3, beschreibt das als
Schlupfloch: Der Optimierer baut Stuetzen mit Dichteverlauf statt voller
Dichte, weil der Filter sie durchlaesst -- billiger und trotzdem tragend.

Die vorgemerkte Frage war aber nicht, ob der Effekt auftritt, sondern ob er
**stoert**. Das entscheidet sich nicht am Grauanteil, sondern daran, ob der
fertige Entwurf druckbar ist. Geprueft wird deshalb am Ergebnis:

1. Wechselt beim nochmaligen Filtern ein Element die Entscheidungsschwelle
   0,5? Genau das hiesse, dass der Entwurf nicht selbsttragend ist, sondern
   nur gefiltert aussieht. Dasselbe Kriterium wie in
   `tests/test_kette_mit_filter.py`.
2. Wie weit bewegt sich die Dichte dabei, verglichen mit der hergeleiteten
   Schranke `sqrt(eps)/2`?
3. Sitzen die Wechsler oben, wo der Anstieg hinfuehrt?

Erst wenn Elemente wechseln, kostet uns der Anstieg etwas -- dann braucht es
Langelaars xi_0-Fortsetzung. Wechselt keines, ist der Anstieg ein
Schoenheitsfehler, den `Mnd` ohnehin schon misst.

Aufruf:
    python -u spikes/dichteanstieg_folgen.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
# Die Vormessung liefert Aufgabe und Indikator -- zweimal hinschreiben waere
# eine Fehlerquelle. Unter `python -I` steht das Skriptverzeichnis nicht von
# selbst im Suchpfad.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from xi0_fortsetzung import HOEHE, anteil_steigend, baue  # noqa: E402

from strukturoptimierer.manufacturing import Ueberhangfilter  # noqa: E402
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402


def main() -> int:
    print("Stoert der Dichteanstieg in Aufbaurichtung?")
    print(f"Stehender Kragarm mit {HOEHE} Schichten, wie in der Vormessung.\n")
    print("=" * 84)

    for name, bruecke in (("ohne Bruecken", 0.0), ("mit Bruecken 5 mm", 5.0)):
        aufgabe = baue(bruecke)
        lauf = fuehre_lauf_aus(aufgabe, konstanten=Konstanten())
        dichte = lauf.ergebnis.dichte

        filter_ = Ueberhangfilter(
            aufgabe.gitter,
            aufgabe.zonen,
            winkel_grad=aufgabe.drucker.ueberhangwinkel_grad,
            bruecken_laenge_mm=bruecke,
        )
        nochmal = filter_.gedruckte_dichte(dichte[aufgabe.zonen.aktiv])

        wechsel = (nochmal >= 0.5) != (dichte >= 0.5)
        anzahl = int(np.count_nonzero(wechsel))
        bewegung = float(np.abs(nochmal - dichte).max())
        schranke = float(np.sqrt(filter_.eps) / 2.0)
        anteil, paare = anteil_steigend(dichte, aufgabe.gitter)

        e = lauf.ergebnis
        print()
        print(f"{name}: c = {e.nachgiebigkeit:.4f}, Mnd = {e.grauanteil:.2%}")
        print(f"  Graupaare {paare}, davon steigend {anteil:.1%}")
        print(f"  Elemente, die die Schwelle 0,5 wechseln: {anzahl}")
        print(f"  groesste Bewegung beim Nachfiltern: {bewegung:.3e}  (Schranke {schranke:.3e})")

        if anzahl:
            # Wo sitzen sie? Der Anstieg fuehrt nach oben, dort muessten sie
            # sich sammeln, wenn er die Ursache ist.
            feld = wechsel.reshape((HOEHE, aufgabe.gitter.nely, aufgabe.gitter.nelx))
            je_schicht = feld.reshape(HOEHE, -1).sum(axis=1)
            schichten = np.flatnonzero(je_schicht)
            print(
                f"  verteilt auf Schichten {schichten.min()} bis {schichten.max()} "
                f"(von {HOEHE}); oberste Haelfte: "
                f"{int(je_schicht[HOEHE // 2 :].sum())} von {anzahl}"
            )
        else:
            print("  -> der Entwurf ist selbsttragend, der Anstieg kostet hier nichts")

    print("\n" + "=" * 84)
    print(
        "Lesart: Wechselt kein Element die Schwelle, ist der Dichteanstieg ein\n"
        "Schoenheitsfehler im Grauanteil, nicht ein Druckbarkeitsfehler -- dann\n"
        "waere die xi_0-Fortsetzung Arbeit gegen ein Problem, das wir nicht haben.\n"
        "Wechseln Elemente, und sitzen sie oben, ist sie faellig."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
