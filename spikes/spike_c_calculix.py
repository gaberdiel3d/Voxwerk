"""Spike C: CalculiX gegen die E(alpha)-Formel.

Konzept, M0: "Wuerfel mit *ELASTIC, TYPE=ENGINEERING CONSTANTS (Reihenfolge
E1, E2, E3, nu12, nu13, nu23, G12, G13 / G23; Transversalisotropie: nu23 = nu13,
G23 = G13) und *ORIENTATION. Zug in x, in z und um 45 Grad gedreht. Vergleich mit
der Formel fuer E(alpha); isotroper Sonderfall als Gegenprobe.
Abnahme: Abweichung hoechstens 1 Prozent."

Aufbau
------
Ein Wuerfel aus C3D8-Elementen wird einachsig in globaler x-Richtung gezogen.
Statt das Modell zu drehen, wird das Material gedreht: `*ORIENTATION` legt die
Werkstoffachse 3 (die Druckrichtung) um den Winkel alpha gegen die Zugrichtung.
So laesst sich alpha stetig durchfahren, ohne das Netz anzufassen.

Drei Punkte, an denen dieser Aufbau beim ersten Versuch falsch war und die
deshalb ausdruecklich festgehalten sind:

1. **Zug auf beiden Stirnflaechen.** Wird nur die Flaeche x = L belastet, ist
   das Modell nicht im Gleichgewicht: Die gesamte Laengskraft laeuft dann ueber
   die wenigen Lagerfreiheitsgrade ab und erzeugt dort eine Spannungsspitze --
   gemessen wurden -20 bis +78 MPa statt gleichmaessiger 10 MPa. Mit gleich
   grossem Zug auf x = 0 und x = L ist die Belastung in sich im Gleichgewicht,
   die Lagerung traegt nichts, und der Spannungszustand ist wirklich einachsig.

2. **Lagerung nur gegen Starrkoerperbewegung.** Sechs Freiheitsgrade an drei
   Knoten, alle in der Ebene x = 0, und jeder legt nur eine Drehung fest, keine
   Dehnung. Symmetrierandbedingungen auf ganzen Flaechen waeren hier falsch:
   Bei schraeg liegendem Material koppelt Zug mit Schub, und eine gesperrte
   Flaeche wuerde diese Schiebung behindern und einen zu steifen Modul
   vortaeuschen.

3. **Verschiebungen auswerten, nicht Spannungen.** Sobald `*ORIENTATION` gesetzt
   ist, gibt CalculiX Spannungen und Dehnungen im **Werkstoffsystem** aus, nicht
   im globalen. Verschiebungen sind immer global. Die aufgebrachte Spannung ist
   ohnehin bekannt, gebraucht wird also nur die Dehnung aus den Verschiebungen.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/spike_c_calculix.py
"""

from __future__ import annotations

import math
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from _hilfen import lies_dat_block, rufe_ccx  # noqa: E402

from strukturoptimierer.material import (  # noqa: E402
    OrthotropeKennwerte,
    engineering_constants,
    modul_in_richtung,
)

# Beispielwerte aus materials/pla_basic.yaml
PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)

# Gegenprobe: isotrop, also E1 = E3 und G13 = E / (2 (1 + nu))
E_ISO, NU_ISO = 3500.0, 0.36
ISOTROP = OrthotropeKennwerte(
    E1_MPa=E_ISO, E3_MPa=E_ISO, nu12=NU_ISO, nu13=NU_ISO, G13_MPa=E_ISO / (2.0 * (1.0 + NU_ISO))
)

ZUGSPANNUNG_MPA = 10.0
KANTE_MM = 10.0
TOLERANZ = 0.01  # Abnahmekriterium aus dem Konzept: hoechstens 1 Prozent


@dataclass(frozen=True)
class Messung:
    """Ein CalculiX-Lauf und sein Vergleich mit der Formel."""

    bezeichnung: str
    alpha_grad: float
    e_formel_mpa: float
    e_calculix_mpa: float
    querzahl: float

    @property
    def abweichung(self) -> float:
        """Relative Abweichung von CalculiX gegenueber der Formel."""
        return self.e_calculix_mpa / self.e_formel_mpa - 1.0

    @property
    def bestanden(self) -> bool:
        """Wahr, wenn die Abweichung innerhalb der Toleranz liegt."""
        return abs(self.abweichung) <= TOLERANZ


def orientierung(alpha_rad: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Achsen des Werkstoffsystems fuer einen Winkel alpha zur Zugrichtung x.

    Gesucht ist eine Drehung um y, bei der die Werkstoffachse 3 (Druckrichtung)
    den Winkel alpha mit der globalen x-Achse einschliesst:

        lokal3 = (cos a, 0, sin a)
        lokal2 = (0, 1, 0)
        lokal1 = lokal2 x lokal3 = (sin a, 0, -cos a)

    Gegenprobe: lokal1 x lokal2 = lokal3, das System ist rechtshaendig.
    CalculiX erwartet bei `SYSTEM=RECTANGULAR` einen Punkt auf der lokalen
    x-Achse (also lokal1) und einen Punkt in der lokalen xy-Ebene (lokal2).
    """
    c, s = math.cos(alpha_rad), math.sin(alpha_rad)
    lokal1 = (s, 0.0, -c)
    lokal2 = (0.0, 1.0, 0.0)
    lokal3 = (c, 0.0, s)
    if not np.allclose(np.cross(lokal1, lokal2), lokal3, atol=1e-12):
        raise ValueError(
            f"Das Werkstoffsystem ist bei alpha = {math.degrees(alpha_rad):.1f} Grad nicht "
            "rechtshaendig. Das waere ein Fehler in der Herleitung oben."
        )
    return lokal1, lokal2


def gitter(unterteilungen: int) -> tuple[dict[int, tuple[float, float, float]], float]:
    """Knotennummern und ihre Koordinaten. x am schnellsten, dann y, dann z."""
    n = unterteilungen
    h = KANTE_MM / n
    knoten: dict[int, tuple[float, float, float]] = {}
    for k in range(n + 1):
        for j in range(n + 1):
            for i in range(n + 1):
                nummer = 1 + i + (n + 1) * (j + (n + 1) * k)
                knoten[nummer] = (i * h, j * h, k * h)
    return knoten, h


def schreibe_inp(
    ziel: Path, kennwerte: OrthotropeKennwerte, alpha_rad: float, unterteilungen: int
) -> None:
    """Schreibt die CalculiX-Eingabedatei fuer einen Wuerfel unter einachsigem Zug."""
    n = unterteilungen
    knoten, _ = gitter(n)

    def nummer(i: int, j: int, k: int) -> int:
        return 1 + i + (n + 1) * (j + (n + 1) * k)

    zeilen: list[str] = [
        "*HEADING",
        "Spike C: einachsiger Zug, gedrehtes Werkstoffsystem",
        "*NODE",
    ]
    zeilen += [f"{nr}, {x:.10f}, {y:.10f}, {z:.10f}" for nr, (x, y, z) in knoten.items()]

    zeilen.append("*ELEMENT, TYPE=C3D8, ELSET=EALL")
    elemente_x0: list[int] = []
    elemente_xl: list[int] = []
    elementnummer = 0
    for k in range(n):
        for j in range(n):
            for i in range(n):
                elementnummer += 1
                # Knotenfolge nach CalculiX: untere Flaeche gegen den Uhrzeigersinn,
                # danach die obere in derselben Reihenfolge.
                ecken = [
                    nummer(i, j, k),
                    nummer(i + 1, j, k),
                    nummer(i + 1, j + 1, k),
                    nummer(i, j + 1, k),
                    nummer(i, j, k + 1),
                    nummer(i + 1, j, k + 1),
                    nummer(i + 1, j + 1, k + 1),
                    nummer(i, j + 1, k + 1),
                ]
                zeilen.append(f"{elementnummer}, " + ", ".join(str(e) for e in ecken))
                if i == 0:
                    elemente_x0.append(elementnummer)
                if i == n - 1:
                    elemente_xl.append(elementnummer)

    zeilen += ["*NSET, NSET=NALL, GENERATE", f"1, {max(knoten)}, 1"]

    # Lagerung: genau sechs Freiheitsgrade, alle in der Ebene x = 0.
    zeilen += [
        "*NSET, NSET=NFEST",
        f"{nummer(0, 0, 0)}",
        "*NSET, NSET=NY",
        f"{nummer(0, n, 0)}",
        "*NSET, NSET=NZ",
        f"{nummer(0, 0, n)}",
    ]

    lokal1, lokal2 = orientierung(alpha_rad)
    e1, e2, e3, nu12, nu13, nu23, g12, g13, g23 = engineering_constants(kennwerte)
    zeilen += [
        "*ORIENTATION, NAME=OR1, SYSTEM=RECTANGULAR",
        ", ".join(f"{w:.12f}" for w in (*lokal1, *lokal2)),
        "*MATERIAL, NAME=WERKSTOFF",
        "*ELASTIC, TYPE=ENGINEERING CONSTANTS",
        # Acht Werte in der ersten Zeile, G23 allein in der zweiten.
        f"{e1}, {e2}, {e3}, {nu12}, {nu13}, {nu23}, {g12}, {g13}",
        f"{g23}",
        "*SOLID SECTION, ELSET=EALL, MATERIAL=WERKSTOFF, ORIENTATION=OR1",
        "*STEP",
        "*STATIC",
        "*BOUNDARY",
        "NFEST, 1, 3, 0.0",
        "NY, 1, 1, 0.0",
        "NY, 3, 3, 0.0",
        "NZ, 1, 1, 0.0",
        "*DLOAD",
    ]
    # Zug auf beiden Stirnflaechen, damit die Belastung in sich im Gleichgewicht
    # ist. Flaeche P4 ist bei C3D8 die Seite x = +, P6 die Seite x = -.
    # Ein positiver Druck wirkt nach innen, Zug braucht deshalb ein Minus.
    zeilen += [f"{e}, P4, {-ZUGSPANNUNG_MPA}" for e in elemente_xl]
    zeilen += [f"{e}, P6, {-ZUGSPANNUNG_MPA}" for e in elemente_x0]
    zeilen += [
        "*NODE PRINT, NSET=NALL",
        "U",
        "*END STEP",
        "",
    ]
    ziel.write_text("\n".join(zeilen), encoding="utf-8")


def dehnungen_aus_verschiebungen(dat: Path, unterteilungen: int) -> tuple[float, float]:
    """Mittlere Dehnung in x- und y-Richtung aus den Knotenverschiebungen.

    Verschiebungen gibt CalculiX immer im globalen System aus -- anders als
    Spannungen und Dehnungen, die bei gesetzter `*ORIENTATION` im Werkstoffsystem
    erscheinen.
    """
    knoten, _ = gitter(unterteilungen)
    zeilen = lies_dat_block(dat, "displacements")
    verschiebung = {int(z[0]): (z[1], z[2], z[3]) for z in zeilen}

    def mittel(achse: int, richtung: int, am_ende: bool) -> float:
        soll = KANTE_MM if am_ende else 0.0
        werte = [
            verschiebung[nr][richtung]
            for nr, lage in knoten.items()
            if math.isclose(lage[achse], soll, abs_tol=1e-9) and nr in verschiebung
        ]
        if not werte:
            raise ValueError("Zu einer Stirnflaeche wurden keine Verschiebungen gefunden.")
        return float(np.mean(werte))

    eps_xx = (mittel(0, 0, True) - mittel(0, 0, False)) / KANTE_MM
    eps_yy = (mittel(1, 1, True) - mittel(1, 1, False)) / KANTE_MM
    return eps_xx, eps_yy


def messe(
    ordner: Path,
    bezeichnung: str,
    kennwerte: OrthotropeKennwerte,
    alpha_grad: float,
    unterteilungen: int = 2,
) -> Messung:
    """Fuehrt einen CalculiX-Lauf durch und vergleicht ihn mit der Formel."""
    alpha_rad = math.radians(alpha_grad)
    name = f"spikec_{bezeichnung}_{int(round(alpha_grad)):02d}"
    inp = ordner / f"{name}.inp"
    schreibe_inp(inp, kennwerte, alpha_rad, unterteilungen)

    lauf = rufe_ccx(inp)
    if not lauf.erfolgreich:
        letzte = "\n".join(lauf.ausgabe.strip().splitlines()[-12:])
        raise RuntimeError(
            f"CalculiX-Lauf '{name}' fehlgeschlagen (Rueckgabe {lauf.rueckgabe}).\n"
            f"Letzte Ausgabe:\n{letzte}"
        )

    eps_xx, eps_yy = dehnungen_aus_verschiebungen(lauf.dat, unterteilungen)
    if abs(eps_xx) < 1e-14:
        raise RuntimeError(f"Lauf '{name}': die Dehnung ist null, das kann nicht stimmen.")
    return Messung(
        bezeichnung=bezeichnung,
        alpha_grad=alpha_grad,
        e_formel_mpa=modul_in_richtung(kennwerte, alpha_rad),
        e_calculix_mpa=ZUGSPANNUNG_MPA / eps_xx,
        querzahl=-eps_yy / eps_xx,
    )


def main() -> int:
    """Fuehrt Spike C aus und gibt 0 zurueck, wenn das Abnahmekriterium haelt."""
    print("Spike C: CalculiX gegen die E(alpha)-Formel")
    print("=" * 78)

    # Bewusst ein Ordnername mit Leerzeichen und Umlauten (Konzept, "Typische Fehler":
    # "Pfade mit Leerzeichen oder Umlauten beim Aufruf von CalculiX und Gmsh").
    basis = Path(tempfile.mkdtemp(prefix="spike_c_"))
    ordner = basis / "Ordner mit Leerzeichen und Umlauten aeoeue"
    ordner.mkdir()
    print(f"Arbeitsordner: {ordner}")
    print(f"Zugspannung {ZUGSPANNUNG_MPA} MPa, Wuerfelkante {KANTE_MM} mm, 2x2x2 Elemente")
    print()

    try:
        messungen = [messe(ordner, "ortho", PLA, g) for g in (0, 15, 30, 45, 60, 75, 90)]
        messungen += [messe(ordner, "isotrop", ISOTROP, g) for g in (0, 45, 90)]

        print(
            f"{'Fall':<9}{'alpha':>7}{'Formel':>11}{'CalculiX':>11}"
            f"{'Abw.':>9}{'nu quer':>9}  Urteil"
        )
        print("-" * 78)
        for m in messungen:
            print(
                f"{m.bezeichnung:<9}{m.alpha_grad:>6.0f}°"
                f"{m.e_formel_mpa:>11.2f}{m.e_calculix_mpa:>11.2f}"
                f"{m.abweichung * 100:>8.3f}%{m.querzahl:>9.4f}"
                f"  {'ok' if m.bestanden else 'ZU GROSS'}"
            )
        print("-" * 78)

        iso = [m for m in messungen if m.bezeichnung == "isotrop"]
        spanne = max(m.e_calculix_mpa for m in iso) - min(m.e_calculix_mpa for m in iso)
        print(
            f"Gegenprobe isotrop: Spanne ueber alle Winkel {spanne:.4e} MPa (erwartet 0), "
            f"Sollwert {E_ISO:.0f} MPa, nu quer soll {NU_ISO}"
        )
        groesste = max(abs(m.abweichung) for m in messungen)
        print(f"Groesste Abweichung: {groesste * 100:.4f} % (Grenze {TOLERANZ * 100:.0f} %)")
        print("=" * 78)
        if all(m.bestanden for m in messungen):
            print("Spike C bestanden.")
            return 0
        print("Spike C NICHT bestanden.")
        return 1
    finally:
        shutil.rmtree(basis, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
