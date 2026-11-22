# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Materialprofil: Steifigkeit, Festigkeit, Dichte, Sicherheitsfaktor.

Bildet `materials/pla_basic.yaml` ab (Konzept, "Materialprofil (Entwurf)").
Gelesen wird die Datei in `config/`; hier steht nur das geprüfte Datenmodell.

Alle Groessen in internen Einheiten: MPa, t/mm^3.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, fields, replace

from voxwerk.material.orthotrop import OrthotropeKennwerte, nachgiebigkeit


@dataclass(frozen=True)
class Festigkeiten:
    """Festigkeiten in MPa.

    X in der Schichtebene, Z quer dazu, S Zwischenschichtschub. Zug und Druck
    getrennt, weil PLA in Zug steifer, in Druck fester ist (Konzept).
    """

    Xt_MPa: float
    Xc_MPa: float
    Zt_MPa: float
    Zc_MPa: float
    S_MPa: float
    von_mises: bool = False
    """Isotroper Werkstoff (15.11.2026): gerechnet wird mit der Vergleichsspannung nach von Mises
    gegen **einen** Kennwert, die Streckgrenze. Dann stehen alle fünf Werte auf dieser Streckgrenze
    (Xt = Xc = Zt = Zc = Re, S = Re / sqrt(3)); sie dienen nur der Anzeige und der Gültigkeit, das
    Kriterium sieht sie nicht (siehe `strength/versagen.py`)."""

    def __post_init__(self) -> None:
        for name, wert in (
            ("Xt_MPa", self.Xt_MPa),
            ("Xc_MPa", self.Xc_MPa),
            ("Zt_MPa", self.Zt_MPa),
            ("Zc_MPa", self.Zc_MPa),
            ("S_MPa", self.S_MPa),
        ):
            if not math.isfinite(wert) or wert <= 0.0:
                raise ValueError(
                    f"Die Festigkeit {name} muss eine positive Zahl sein, angegeben ist {wert}."
                )


@dataclass(frozen=True)
class Streuung:
    """Relative Streuung fuer den niedrigen und hohen Materialwert.

    Konzept: "Die Struktur wird mit niedrigem, mittlerem und hohem Wert fuer
    Z-Festigkeit, Schubfestigkeit und G13 nachgerechnet; niedriger und hoher
    Wert ergeben sich aus der Streuung im Profil, die Auslastung erscheint als
    Bereich."
    """

    Zt: float = 0.0
    S: float = 0.0
    G13: float = 0.0

    def __post_init__(self) -> None:
        for name, wert in (("Zt", self.Zt), ("S", self.S), ("G13", self.G13)):
            if not math.isfinite(wert) or not (0.0 <= wert < 1.0):
                raise ValueError(
                    f"Die Streuung {name} muss zwischen 0 und 1 liegen (als Anteil), "
                    f"angegeben ist {wert}."
                )


@dataclass(frozen=True)
class Datenblattwerte:
    """Die weiteren Zahlen eines Filament-Datenblatts (Nutzer-Bild, 11.11.2026).

    **Sie gehen nicht in die Rechnung ein.** Sie stehen im Profil und in der Anzeige. Alle sind
    freiwillig; ein fehlender Wert ist `None`.
    """

    bruchdehnung_xy_prozent: float | None = None
    bruchdehnung_z_prozent: float | None = None
    biegemodul_xy_MPa: float | None = None
    biegemodul_z_MPa: float | None = None
    biegefestigkeit_xy_MPa: float | None = None
    biegefestigkeit_z_MPa: float | None = None
    charpy_gekerbt_xy_kJ_m2: float | None = None
    charpy_ungekerbt_xy_kJ_m2: float | None = None
    charpy_ungekerbt_z_kJ_m2: float | None = None

    def __post_init__(self) -> None:
        for f in fields(self):
            wert = getattr(self, f.name)
            if wert is not None and (not math.isfinite(wert) or wert <= 0.0):
                raise ValueError(
                    f"Der Datenblattwert {f.name} muss eine positive Zahl sein, "
                    f"angegeben ist {wert}."
                )


@dataclass(frozen=True)
class Werkstoffprofil:
    """Ein vollstaendiges Materialprofil.

    Der Sicherheitsfaktor steht hier und nicht bei den Eingaben der Studie
    (Konzept: "Sicherheitsfaktor: wird im Materialprofil eingestellt ...,
    gehoert nicht zu den Eingaben der Studie").
    """

    name: str
    steifigkeit: OrthotropeKennwerte
    festigkeit: Festigkeiten
    dichte_t_mm3: float
    sicherheitsfaktor: float = 2.0
    streuung: Streuung = field(default_factory=Streuung)
    datenqualitaet: int = 1
    probenprofil: str = ""
    hersteller: str = ""
    """Wer das Filament herstellt, etwa "Bambu" -- zum Sortieren."""

    klasse: str = ""
    """Die Materialklasse, etwa "PLA" (siehe `material/klassen.py`).

    Zum Sortieren **und** für die Rückfallwerte: Wer ein Profil aus
    einem dünnen Datenblatt anlegt, bekommt darüber die Zahlen, die das
    Blatt nicht nennt. Leer heißt: nicht zugeordnet.
    """

    datenblatt: Datenblattwerte = field(default_factory=Datenblattwerte)
    """Bruchdehnung, Biegung und Charpy aus dem Datenblatt (nur Information)."""

    angenommen: tuple[str, ...] = ()
    """Welche der sechs Werte `NICHT_IM_DATENBLATT` geschätzt und nicht gegeben sind.

    Leer bei einem vollständigen Profil. Der Bericht nennt diese Werte als angenommen; beim
    Schreiben der Profildatei entfallen sie, damit die Datei Datenblatt-Form behält.
    """

    streckgrenze_MPa: float | None = None
    """Die Streckgrenze eines **isotropen** Werkstoffs (isotroper Modus, 15.11.2026).

    Gesetzt heißt: Das Profil ist isotrop (`ist_isotrop`). Die Steifigkeit steht dann im
    Grenzfall E3 = E1, nu13 = nu12, G13 = E / (2 (1 + nu)); die fünf Festigkeiten des
    FDM-Modells sind **vorläufig** aus der Streckgrenze gefüllt (Xt = Xc = Zt = Zc = Re,
    S = Re / sqrt(3), der reine Schub nach von Mises) [A]. Stufe 2 ersetzt das durch das
    von-Mises-Kriterium (`docs/vorschlag_isotrop.md`).
    """

    @property
    def ist_isotrop(self) -> bool:
        return self.streckgrenze_MPa is not None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Das Materialprofil braucht einen Namen.")
        if self.streckgrenze_MPa is not None and (
            not math.isfinite(self.streckgrenze_MPa) or self.streckgrenze_MPa <= 0.0
        ):
            raise ValueError(
                "Die Streckgrenze muss eine positive Zahl in MPa sein, angegeben ist "
                f"{self.streckgrenze_MPa}."
            )
        if not math.isfinite(self.dichte_t_mm3) or self.dichte_t_mm3 <= 0.0:
            raise ValueError(
                "Die Dichte muss eine positive Zahl in t/mm^3 sein, angegeben ist "
                f"{self.dichte_t_mm3}. Zum Vergleich: PLA liegt bei etwa 1,24e-9 t/mm^3."
            )
        if not math.isfinite(self.sicherheitsfaktor) or self.sicherheitsfaktor < 1.0:
            raise ValueError(
                "Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist "
                f"{self.sicherheitsfaktor}."
            )
        if self.datenqualitaet not in (1, 2, 3):
            raise ValueError(
                "Die Datenqualität muss 1 (Datenblatt oder Beispiel), 2 (teilweise gemessen) "
                f"oder 3 (gemessen) sein, angegeben ist {self.datenqualitaet}."
            )
        # Erzwingt zugleich die Pruefung auf positive Definitheit.
        nachgiebigkeit(self.steifigkeit)

    def zulaessige_spannung_MPa(self, festigkeit_MPa: float) -> float:
        """Festigkeit geteilt durch den Sicherheitsfaktor."""
        return festigkeit_MPa / self.sicherheitsfaktor

    def masse_t(self, volumen_mm3: float) -> float:
        """Masse aus einem Volumen."""
        if not math.isfinite(volumen_mm3) or volumen_mm3 < 0.0:
            raise ValueError(f"Das Volumen darf nicht negativ sein, angegeben ist {volumen_mm3}.")
        return volumen_mm3 * self.dichte_t_mm3

    def mit_streuung(self, stufe: str) -> Werkstoffprofil:
        """Dasselbe Profil mit niedrigem, mittlerem oder hohem Materialwert.

        Betroffen sind Z-Festigkeit, Schubfestigkeit und G13 -- genau die drei
        Werte, fuer die das Konzept eine Streuung vorsieht.
        """
        if stufe not in ("niedrig", "mittel", "hoch"):
            raise ValueError(
                f"Die Stufe muss 'niedrig', 'mittel' oder 'hoch' sein, angegeben ist '{stufe}'."
            )
        if stufe == "mittel":
            return self
        vorzeichen = -1.0 if stufe == "niedrig" else 1.0
        s = self.steifigkeit
        return replace(
            self,
            name=f"{self.name} ({stufe})",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=s.E1_MPa,
                E3_MPa=s.E3_MPa,
                nu12=s.nu12,
                nu13=s.nu13,
                G13_MPa=s.G13_MPa * (1.0 + vorzeichen * self.streuung.G13),
            ),
            festigkeit=Festigkeiten(
                Xt_MPa=self.festigkeit.Xt_MPa,
                Xc_MPa=self.festigkeit.Xc_MPa,
                Zt_MPa=self.festigkeit.Zt_MPa * (1.0 + vorzeichen * self.streuung.Zt),
                Zc_MPa=self.festigkeit.Zc_MPa,
                S_MPa=self.festigkeit.S_MPa * (1.0 + vorzeichen * self.streuung.S),
                von_mises=self.festigkeit.von_mises,
            ),
        )
