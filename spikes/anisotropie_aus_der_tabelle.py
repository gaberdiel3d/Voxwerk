"""Wie stark ist die Anisotropie je Materialklasse -- aus echten Daten?

Viele Hersteller geben **einen** Wert je Pruefung an, nicht einen fuer
X-Y und einen fuer Z. Wer so ein Datenblatt hat, braucht eine
Aufteilung: Aus einem Zugmodul werden E1 und E3, aus einer
Zugfestigkeit Xt und Zt.

Das Verhaeltnis dafuer muss nicht geraten werden. Die Tabelle des
Nutzers nennt fuer 13 Filamente **beide** Richtungen; daraus laesst
sich je Klasse ablesen, wie weit Z hinter X-Y zurueckbleibt. Dieser
Spike rechnet das aus, damit die Zahlen in `material/klassen.py` eine
Herkunft haben.

Aufruf:

    python spikes/anisotropie_aus_der_tabelle.py
"""

from __future__ import annotations

import statistics
import sys
from collections import defaultdict
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "scripts"))

import filamente_importieren as importieren  # noqa: E402

TABELLE = WURZEL / "daten" / "filamente_datenblaetter.csv"


def main() -> int:
    zeilen = importieren.lies_tabelle(TABELLE)
    je_klasse: dict[str, list[tuple[str, float, float]]] = defaultdict(list)

    for zeile in zeilen:
        klasse = importieren.KATEGORIEN.get(zeile.kategorie)
        if klasse is None:
            print(f"  (ohne Klasse: {zeile.name})")
            continue
        if not (zeile.E1_MPa and zeile.E3_MPa and zeile.Xt_MPa and zeile.Zt_MPa):
            print(f"  (unvollstaendig: {zeile.name})")
            continue
        je_klasse[klasse].append(
            (zeile.name, zeile.E3_MPa / zeile.E1_MPa, zeile.Zt_MPa / zeile.Xt_MPa)
        )

    print(f"\n{'Klasse':<8} {'n':>2}  {'E3/E1':^26}  {'Zt/Xt':^26}")
    print(f"{'':8} {'':2}  {'Median   Spanne':^26}  {'Median   Spanne':^26}")
    for klasse in sorted(je_klasse):
        eintraege = je_klasse[klasse]
        moduln = [m for _n, m, _f in eintraege]
        festigkeiten = [f for _n, _m, f in eintraege]
        print(
            f"{klasse:<8} {len(eintraege):>2}  "
            f"{statistics.median(moduln):.3f}   {min(moduln):.3f} bis {max(moduln):.3f}   "
            f"{statistics.median(festigkeiten):.3f}   "
            f"{min(festigkeiten):.3f} bis {max(festigkeiten):.3f}"
        )

    alle_m = [m for e in je_klasse.values() for _n, m, _f in e]
    alle_f = [f for e in je_klasse.values() for _n, _m, f in e]
    print(
        f"\n{'alle':<8} {len(alle_m):>2}  "
        f"{statistics.median(alle_m):.3f}   {min(alle_m):.3f} bis {max(alle_m):.3f}   "
        f"{statistics.median(alle_f):.3f}   {min(alle_f):.3f} bis {max(alle_f):.3f}"
    )

    print("\nJe Filament:")
    for klasse in sorted(je_klasse):
        for name, modul, festigkeit in je_klasse[klasse]:
            print(f"  {klasse:<8} {name:<28} E3/E1 {modul:.3f}   Zt/Xt {festigkeit:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
