# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus einer Tabelle von Datenblattwerten Materialprofile machen.

Der Nutzer hat vierzehn technische Datenblätter in einer Tabelle
zusammengetragen -- Dichte, E-Moduln und Zugfestigkeiten in beiden
Richtungen. Dieses Werkzeug macht daraus Profile unter `materials/`.

**Was nicht in der Tabelle steht, kommt aus der Materialklasse**
(`material/klassen.py`): nu12, nu13, G13, Xc, Zc und S. Jedes
erzeugte Profil sagt in `probenprofil`, welche Zahl gemessen und
welche angesetzt ist, und trägt `datenqualitaet: 1`.

Erwartete Spalten (so heißen sie in der Tabelle des Nutzers):

    Filament Kategorie / Material Sorte
    Hersteller & Filament Name
    Dichte [g/cm³]
    Young's modulus X-Y [MPa]      Young's modulus Z [MPa]
    Tensile strength X-Y [MPa]     Tensile strength Z [MPa]

Alles Weitere (Bruchdehnung, Biegung, Charpy) wird gelesen, aber nicht
verwendet: Ein Materialprofil hat dafür keine Felder, und aus der
Biegefestigkeit folgt keine Druckfestigkeit.

Aufruf:

    python scripts/filamente_importieren.py TABELLE.csv            # nur zeigen
    python scripts/filamente_importieren.py TABELLE.csv --schreiben
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "src"))

from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402
from voxwerk.config.material import schreibe_profil  # noqa: E402
from voxwerk.material.klassen import (  # noqa: E402
    ergaenze,
    herkunft,
    klasse_von,
)
from voxwerk.material.profil import (  # noqa: E402
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)
from voxwerk.material.schaetzung import (  # noqa: E402
    STREUUNG,
    schaetze_fehlende,
    schaetzung_herkunft,
)

SPALTEN = {
    "kategorie": "Filament Kategorie / Material Sorte",
    "name": "Hersteller & Filament Name",
    "dichte": "Dichte [g/cm³]",
    "E1": "Young's modulus X-Y [MPa]",
    "E3": "Young's modulus Z [MPa]",
    "Xt": "Tensile strength X-Y [MPa]",
    "Zt": "Tensile strength Z [MPa]",
}

# Die Kategorien der Tabelle auf die Klassen abbilden. "PLA Tough / Pro"
# und "HT-PLA" sind PLA-Abwandlungen; sie bekommen die PLA-Ansaetze, und
# das steht in ihrem Profil.
KATEGORIEN: dict[str, str | None] = {
    "ABS": "ABS",
    "ASA": "ASA",
    "HT-PLA": "PLA",
    "PET-CF": None,  # Fasertyp: keine Klasse, Schaetzung aus den Datenblattwerten
    "PETG": "PETG",
    "PLA High Speed / Basic": "PLA",
    "PLA Matte": "PLA",
    "PLA Standard": "PLA",
    "PLA Tough / Pro": "PLA",
}

DICHTE_G_CM3 = 1.0e9
"""t/mm^3 -> g/cm^3; dieselbe Umrechnung wie in `ui/materialwerte.py`."""


@dataclass(frozen=True)
class Zeile:
    """Eine Tabellenzeile, soweit sie gebraucht wird."""

    kategorie: str
    name: str
    dichte_g_cm3: float | None
    E1_MPa: float | None
    E3_MPa: float | None
    Xt_MPa: float | None
    Zt_MPa: float | None

    @property
    def hersteller(self) -> str:
        """Das erste Wort des Produktnamens.

        In der Tabelle steht "Bambu PLA Basic" oder "Polymaker Fiberon
        PET-CF17" -- der Hersteller zuerst. Mehr Verlass ist darauf
        nicht noetig: Er dient zum Sortieren, nicht zum Rechnen.
        """
        return self.name.split(" ", 1)[0] if self.name else ""

    @property
    def dateiname(self) -> str:
        """`Bambu PLA Basic` wird zu `bambu_pla_basic`."""
        sauber = self.name.lower().replace("+", "_plus")
        sauber = re.sub(r"[^a-z0-9]+", "_", sauber)
        return sauber.strip("_")


def _zahl(text: str) -> float | None:
    """Eine Zahl aus der Tabelle, oder None bei leerem Feld."""
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def lies_tabelle(pfad: Path) -> list[Zeile]:
    """Liest die Tabelle und gibt die gebrauchten Spalten zurück.

    Raises:
        ValueError: wenn eine erwartete Spalte fehlt. Lieber hier
            abbrechen als dreizehn Profile mit Lücken schreiben.
    """
    with pfad.open(encoding="utf-8-sig", newline="") as datei:
        leser = csv.DictReader(datei)
        fehlen = [s for s in SPALTEN.values() if s not in (leser.fieldnames or ())]
        if fehlen:
            raise ValueError(
                f"In '{pfad.name}' fehlen die Spalten: {', '.join(fehlen)}. "
                f"Gefunden wurden: {', '.join(leser.fieldnames or [])}."
            )
        return [
            Zeile(
                kategorie=(eintrag[SPALTEN["kategorie"]] or "").strip(),
                name=(eintrag[SPALTEN["name"]] or "").strip(),
                dichte_g_cm3=_zahl(eintrag[SPALTEN["dichte"]]),
                E1_MPa=_zahl(eintrag[SPALTEN["E1"]]),
                E3_MPa=_zahl(eintrag[SPALTEN["E3"]]),
                Xt_MPa=_zahl(eintrag[SPALTEN["Xt"]]),
                Zt_MPa=_zahl(eintrag[SPALTEN["Zt"]]),
            )
            for eintrag in leser
            if (eintrag[SPALTEN["name"]] or "").strip()
        ]


def baue_profil(zeile: Zeile, quelle: str) -> Werkstoffprofil:
    """Ein Profil aus einer Zeile.

    Raises:
        ValueError: wenn ein gemessener Wert fehlt oder die Kategorie
            keiner Klasse zugeordnet ist.
    """
    if zeile.kategorie not in KATEGORIEN:
        raise ValueError(
            f"Die Kategorie '{zeile.kategorie}' ist keiner Materialklasse zugeordnet. "
            f"Bekannt sind: {', '.join(sorted(KATEGORIEN))}."
        )
    klassenname = KATEGORIEN[zeile.kategorie]
    klasse = klasse_von(klassenname) if klassenname else None

    fehlend = [
        name
        for name, wert in (
            ("Dichte", zeile.dichte_g_cm3),
            ("E1", zeile.E1_MPa),
            ("E3", zeile.E3_MPa),
            ("Xt", zeile.Xt_MPa),
            ("Zt", zeile.Zt_MPa),
        )
        if wert is None
    ]
    if fehlend:
        raise ValueError(
            f"'{zeile.name}': Die Tabelle nennt {', '.join(fehlend)} nicht. "
            "Ohne diese Werte ist kein Profil zu bauen -- sie lassen sich aus den "
            "übrigen nicht ableiten."
        )

    if klasse is None:
        abgeleitet = schaetze_fehlende(
            E1_MPa=zeile.E1_MPa, E3_MPa=zeile.E3_MPa, Xt_MPa=zeile.Xt_MPa, Zt_MPa=zeile.Zt_MPa
        )
        streuung = Streuung(**STREUUNG)
        probenprofil = schaetzung_herkunft(quelle)
    else:
        abgeleitet = ergaenze(klasse, E3_MPa=zeile.E3_MPa, Xt_MPa=zeile.Xt_MPa, Zt_MPa=zeile.Zt_MPa)
        streuung = Streuung(Zt=klasse.streuung_Zt, S=klasse.streuung_S, G13=klasse.streuung_G13)
        probenprofil = herkunft(klasse, quelle)
    return Werkstoffprofil(
        name=zeile.name,
        steifigkeit=OrthotropeKennwerte(
            E1_MPa=zeile.E1_MPa,
            E3_MPa=zeile.E3_MPa,
            nu12=abgeleitet["nu12"],
            nu13=abgeleitet["nu13"],
            G13_MPa=abgeleitet["G13_MPa"],
        ),
        festigkeit=Festigkeiten(
            Xt_MPa=zeile.Xt_MPa,
            Xc_MPa=abgeleitet["Xc_MPa"],
            Zt_MPa=zeile.Zt_MPa,
            Zc_MPa=abgeleitet["Zc_MPa"],
            S_MPa=abgeleitet["S_MPa"],
        ),
        dichte_t_mm3=zeile.dichte_g_cm3 / DICHTE_G_CM3,
        sicherheitsfaktor=2.0,
        streuung=streuung,
        datenqualitaet=1,
        probenprofil=probenprofil,
        hersteller=zeile.hersteller,
        klasse=klasse.name if klasse else "",
    )


def main(argumente: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("tabelle", type=Path, help="die CSV-Datei mit den Datenblattwerten")
    zerleger.add_argument(
        "--ordner",
        type=Path,
        default=mitgelieferte_profile(),
        help="wohin die Profile geschrieben werden (Vorgabe: materials/)",
    )
    zerleger.add_argument(
        "--quelle",
        default="den technischen Datenblättern der Hersteller",
        help="woher die Werte stammen; steht in jedem Profil",
    )
    zerleger.add_argument(
        "--schreiben",
        action="store_true",
        help="die Dateien wirklich anlegen; ohne das wird nur gezeigt",
    )
    args = zerleger.parse_args(argumente)

    zeilen = lies_tabelle(args.tabelle)
    print(f"{len(zeilen)} Zeilen gelesen aus {args.tabelle.name}\n")

    geschrieben = 0
    for zeile in zeilen:
        try:
            profil = baue_profil(zeile, args.quelle)
        except ValueError as fehler:
            print(f"  UEBERSPRUNGEN  {zeile.name}: {fehler}")
            continue

        ziel = args.ordner / f"{zeile.dateiname}.yaml"
        print(
            f"  {zeile.dateiname:<28} "
            f"E1 {profil.steifigkeit.E1_MPa:7.1f}  E3 {profil.steifigkeit.E3_MPa:7.1f}  "
            f"G13 {profil.steifigkeit.G13_MPa:7.1f}  "
            f"Xt {profil.festigkeit.Xt_MPa:5.1f}  Zt {profil.festigkeit.Zt_MPa:5.1f}  "
            f"S {profil.festigkeit.S_MPa:5.1f}  "
            f"{profil.dichte_t_mm3 * DICHTE_G_CM3:.3f} g/cm^3"
        )
        if args.schreiben:
            schreibe_profil(ziel, profil)
            geschrieben += 1

    if args.schreiben:
        print(f"\n{geschrieben} Profile geschrieben nach {args.ordner}")
    else:
        print("\nNichts geschrieben. Mit --schreiben werden die Dateien angelegt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
