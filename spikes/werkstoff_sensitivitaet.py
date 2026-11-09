"""Wie stark hängt die Auslastung eines optimierten Teils an den einzelnen Werkstoffwerten?

Frage (Nutzer, 09.11.2026): Welche Zugproben braucht man überhaupt? Die Antwort ist die
Elastizität  E = d ln(Auslastung) / d ln(Wert)  je Werkstoffwert, gemessen bei +10 % und -10 %.
Eine Elastizität von 1 heißt: 10 % mehr Festigkeit geben 10 % weniger Auslastung (beziehungsweise
umgekehrt); nahe 0 heißt: der Wert spielt für dieses Teil keine Rolle.

Aufruf:
    python spikes/werkstoff_sensitivitaet.py <Konfiguration|Projekt> <Ergebnisordner> [Bettflaeche]

Rechnet mit `pruefe_festigkeit` (Voxelmodell, Stufe "mittel"), also mit derselben Auswertung wie
der Lauf. Die Steifigkeiten (E1, E3, G13, nu) ändern das Verschiebungsfeld und kosten je eine
Lösung; die Festigkeiten nur die Bewertung, aber `pruefe_festigkeit` rechnet beides neu --
bei einem Gitter von einigen zehntausend Elementen kein Problem.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.config import projektdatei as pdatei  # noqa: E402
from strukturoptimierer.config.lesen import lies_konfiguration  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from strukturoptimierer.material import Festigkeiten, OrthotropeKennwerte  # noqa: E402
from strukturoptimierer.report.ausgabe import DICHTEFELD_NPZ, lies_dichtefeld  # noqa: E402
from strukturoptimierer.strength.pruefung import pruefe_festigkeit  # noqa: E402

SCHRITT = 0.10
"""Relative Änderung eines Werts nach oben und unten."""

FESTIGKEITEN = ("Xt_MPa", "Xc_MPa", "Zt_MPa", "Zc_MPa", "S_MPa")
STEIFIGKEITEN = ("E1_MPa", "E3_MPa", "G13_MPa", "nu12", "nu13")


def _mit(profil, gruppe: str, namen, faktor: float):
    """Dasselbe Profil mit einem oder mehreren Werten einer Gruppe um `faktor` verändert."""
    teil = getattr(profil, gruppe)
    namen = (namen,) if isinstance(namen, str) else tuple(namen)
    neu = dataclasses.replace(teil, **{n: getattr(teil, n) * faktor for n in namen})
    return dataclasses.replace(profil, **{gruppe: neu})


def _auslastung(aufgabe, dichte, profil) -> float:
    return pruefe_festigkeit(dataclasses.replace(aufgabe, material=profil), dichte).auslastung()


def haupt(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    quelle, ergebnis = Path(argv[0]), Path(argv[1])
    konfig = quelle
    if quelle.suffix.lower() == pdatei.ENDUNG:
        konfig = pdatei.oeffne_projekt(quelle).konfiguration
    k = lies_konfiguration(konfig)
    aufbau = baue_aufgabe(k, bettflaeche=argv[2] if len(argv) > 2 else None)
    aufgabe = aufbau.aufgabe
    dichte, gitter = lies_dichtefeld(ergebnis / DICHTEFELD_NPZ)
    assert gitter.nel == aufgabe.gitter.nel, "Dichtefeld und Aufgabe passen nicht zusammen"
    basis = _auslastung(aufgabe, dichte, aufgabe.material)
    print(f"Werkstoff: {aufgabe.material.name}; Basis-Auslastung {basis:.4f}\n")
    print(f"{'Wert':<14}{'Basis':>10}{'-10 %':>10}{'+10 %':>10}{'Elastizität':>14}")
    zeilen = []
    # Einzeln und zusammen: Das Kriterium nimmt das Maximum über die Moden. Bei Biegung sind Zug-
    # und Druckspitze gleich groß, dann hilft ein höheres Xt allein nicht (Xc begrenzt weiter) und
    # die Einzelzeilen zeigen nur etwa die Hälfte -- erst die gemeinsame Zeile zeigt das Gewicht.
    kombis = (
        ("festigkeit", ("Xt_MPa", "Xc_MPa")),
        ("festigkeit", ("Zt_MPa", "Zc_MPa", "S_MPa")),
        ("steifigkeit", ("E1_MPa", "E3_MPa", "G13_MPa")),
    )
    alle = [
        (g, n)
        for g, ns in (("festigkeit", FESTIGKEITEN), ("steifigkeit", STEIFIGKEITEN))
        for n in ns
    ]
    alle += list(kombis)
    for gruppe, name in alle:
        if True:
            namen = (name,) if isinstance(name, str) else tuple(name)
            wert = getattr(getattr(aufgabe.material, gruppe), namen[0], None)
            if wert is None:
                continue
            anzeige = "+".join(n.replace("_MPa", "") for n in namen)
            unten = _auslastung(aufgabe, dichte, _mit(aufgabe.material, gruppe, name, 1 - SCHRITT))
            oben = _auslastung(aufgabe, dichte, _mit(aufgabe.material, gruppe, name, 1 + SCHRITT))
            # Mittlere logarithmische Steigung über beide Seiten
            import math

            elastizitaet = (math.log(oben) - math.log(unten)) / (
                math.log(1 + SCHRITT) - math.log(1 - SCHRITT)
            )
            zeilen.append((anzeige, wert, unten, oben, elastizitaet))
            print(f"{anzeige:<14}{wert:>10.4g}{unten:>10.4f}{oben:>10.4f}{elastizitaet:>14.3f}")
    print("\nGeordnet nach |Elastizität|:")
    for name, _, _, _, e in sorted(zeilen, key=lambda z: -abs(z[4])):
        print(f"  {name:<14}{e:+.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(haupt(sys.argv[1:]))


# Typannotation, damit Festigkeiten/OrthotropeKennwerte nicht als ungenutzt gelten
_ = (Festigkeiten, OrthotropeKennwerte)
