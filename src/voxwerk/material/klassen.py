# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was ein Datenblatt nicht sagt -- Rückfallwerte je Materialklasse.

## Das Problem

Ein Materialprofil braucht elf Zahlen. Die technischen Datenblätter der
Filamenthersteller nennen typisch fünf davon: Dichte, die beiden
E-Moduln und die beiden Zugfestigkeiten. Es fehlen **nu12, nu13, G13,
Xc, Zc und S** -- und genau an denen hängt der Festigkeitsnachweis.

## Warum man sie nicht ausrechnen kann

Ein transversal isotroper Werkstoff hat **fünf unabhängige**
Steifigkeitskonstanten: E1, E3, nu12, nu13 und G13. G13 steckt in
keiner Kombination der anderen vier; die bekannte Formel
`G = E / (2(1+nu))` gilt nur für isotrope Werkstoffe. Dasselbe bei den
Festigkeiten: Druck- und Schubfestigkeit sind eigene Größen.

Auch die Biegewerte helfen nicht. Dass die Biegefestigkeit über der
Zugfestigkeit liegt (bei einem gemessenen PLA 76 gegen 35 MPa), kommt
aus der Prüfmechanik -- in der Biegung trägt die Randfaser, in der
Zugprobe der schwächste Querschnitt. Daraus folgt keine Druck- oder
Schubfestigkeit.

## Zwei Arten von Zahlen stehen hier

**Gemessen:** die Verhältnisse Z zu X-Y (`modul_z_zu_xy`,
`festigkeit_z_zu_xy`). Sie stammen aus der Tabelle des Nutzers, in der
13 Filamente **beide** Richtungen nennen -- das ist die bessere Quelle
als jede Literaturzahl, weil es dieselben Hersteller und dieselbe
Sorte Datenblatt ist. Gebraucht werden sie, wenn ein Datenblatt nur
**einen** Wert je Prüfung angibt.

**Angesetzt:** alles andere. Dazu das Folgende.

## Warum die angesetzten Werte **konservativ** sind und nicht "typisch"

Die veröffentlichten Werte streuen stark und hängen an den
Druckeinstellungen. Gedruckte Druckproben erreichen in Studien 22 bis
32 MPa bei ABS und PLA -- teils **unter** der Zugfestigkeit derselben
Werkstoffe, weil gedruckte Proben unter Druck knicken statt zu fließen.
Einen günstigen Wert anzunehmen, wäre also nicht einmal durch die
Literatur gedeckt.

Deshalb: **kein Druckbonus** (Xc = Xt, Zc = Zt) und ein Schubwert am
unteren Rand (S = 0,6 · Zt). Das Ergebnis wird eher zu schwer als zu
schwach. Wer es besser weiß, trägt den gemessenen Wert ein -- dafür
gibt es den Material-Dialog und das Feld `datenqualitaet`.

**Die Verhältnisse hängen an den gemessenen Werten**, nicht an festen
Zahlen je Klasse: Ein PETG mit 47 MPa Zugfestigkeit und ein PLA
Matte mit 20,9 MPa sollen sich unterscheiden. Nur nu12 und nu13 sind
absolute Werte -- sie haben nichts, woran sie sich messen könnten.
"""

from __future__ import annotations

from dataclasses import dataclass

NICHT_IM_DATENBLATT: tuple[str, ...] = (
    "nu12",
    "nu13",
    "G13_MPa",
    "Xc_MPa",
    "Zc_MPa",
    "S_MPa",
)
"""Die sechs Werte, die ein Filament-Datenblatt üblicherweise nicht nennt."""


@dataclass(frozen=True)
class Klasse:
    """Rückfallwerte einer Materialklasse.

    Args:
        name: Wie die Klasse heißt, etwa "PLA".
        nu12: Querkontraktion in der Schichtebene.
        nu13: Kontraktion quer dazu.
        modul_z_zu_xy: E3 geteilt durch E1 -- wenn ein Datenblatt nur
            **einen** Zugmodul nennt.
        festigkeit_z_zu_xy: Zt geteilt durch Xt, ebenso.
        druck_zu_zug_eben: Xc geteilt durch Xt.
        druck_zu_zug_quer: Zc geteilt durch Zt.
        schub_zu_zug_quer: S geteilt durch Zt.
        streuung_Zt: Anteil für den niedrigen und hohen Wert von Zt.
        streuung_S: dasselbe für S.
        streuung_G13: dasselbe für G13.
        begruendung: Woher die Zahlen kommen -- steht im erzeugten Profil.
    """

    name: str
    nu12: float
    nu13: float
    modul_z_zu_xy: float = 0.88
    festigkeit_z_zu_xy: float = 0.5
    druck_zu_zug_eben: float = 1.0
    druck_zu_zug_quer: float = 1.0
    schub_zu_zug_quer: float = 0.6
    streuung_Zt: float = 0.2
    streuung_S: float = 0.3
    streuung_G13: float = 0.3
    begruendung: str = ""

    def z_werte_aus(self, E_MPa: float, Zug_MPa: float) -> dict[str, float]:
        """Aus je **einem** Wert die beiden Richtungen machen.

        Viele Datenblätter nennen nur einen Zugmodul und eine
        Zugfestigkeit. Der gilt als **X-Y-Wert**: Zugproben werden flach
        gedruckt, und flach gedruckt liegen die Bahnen in der Zugrichtung.
        Die Z-Werte folgen aus den Verhältnissen dieser Klasse.
        """
        return {
            "E1_MPa": E_MPa,
            "E3_MPa": self.modul_z_zu_xy * E_MPa,
            "Xt_MPa": Zug_MPa,
            "Zt_MPa": self.festigkeit_z_zu_xy * Zug_MPa,
        }

    def g13_aus(self, E3_MPa: float) -> float:
        """Der Schubmodul, isotrop geschätzt aus E3.

        **Eine Schätzung, keine Rechnung.** Die Formel gilt für isotrope
        Werkstoffe; zwischen gedruckten Schichten liegt der wirkliche
        Wert darunter. Deshalb trägt G13 die größte Streuung.
        """
        return E3_MPa / (2.0 * (1.0 + self.nu13))


# **Querkontraktion.** 0,36 ist der Wert des handgepflegten
# `materials/pla_basic.yaml` und liegt im ueblichen Band fuer
# thermoplastische Kunststoffe (0,33 bis 0,40). Fasertypen haben keine
# Klasse; fuer sie gibt es `material/schaetzung.py`.
KLASSEN: dict[str, Klasse] = {
    klasse.name: klasse
    for klasse in (
        # **Die Verhaeltnisse Z zu X-Y sind gemessen, nicht geschaetzt.**
        # Sie stammen aus der Tabelle des Nutzers (13 Filamente mit beiden
        # Richtungen, `daten/filamente_datenblaetter.csv`); gerechnet hat
        # sie `spikes/anisotropie_aus_der_tabelle.py`. Beim **Modul** steht
        # der Median -- er hat keine Sicherheitswirkung. Bei der
        # **Festigkeit** steht der niedrigste gemessene Wert: Ein zu
        # niedrig angesetztes Zt macht das Bauteil schwerer, ein zu hohes
        # macht es unsicher.
        # Stand 10.11.2026: PLA, PETG, ABS, ASA aus den 103 Datenbankeinträgen
        # (filamentdb.app, nur Herstellerdatenblatt-Werte),
        # Modul Median, Festigkeit 25-%-Wert (kleinster Wert wäre bei PLA ein
        # Ausreißer: 0,353). Siehe `docs/materialien_und_profile.md`, Abschnitt 5.
        Klasse(
            name="PLA",
            nu12=0.36,
            nu13=0.36,
            modul_z_zu_xy=0.875,  # n = 34, Median; Spanne 0,823 bis 1,032 (25 % / max)
            festigkeit_z_zu_xy=0.608,  # n = 34, 25-%-Wert; Median 0,766, kleinster 0,353
            begruendung="konservativ: kein Druckbonus, Schub am unteren Rand",
        ),
        Klasse(
            name="ABS",
            nu12=0.35,
            nu13=0.35,
            modul_z_zu_xy=0.898,  # n = 4, Median
            festigkeit_z_zu_xy=0.691,  # n = 4, 25-%-Wert; kleinster 0,626
            begruendung="konservativ wie PLA; nur vier Einträge",
        ),
        Klasse(
            name="ASA",
            nu12=0.35,
            nu13=0.35,
            modul_z_zu_xy=0.846,  # n = 4, Median
            festigkeit_z_zu_xy=0.712,  # n = 4, 25-%-Wert; kleinster 0,656
            begruendung="konservativ wie ABS; nur vier Einträge",
        ),
        Klasse(
            name="PETG",
            nu12=0.38,
            nu13=0.38,
            modul_z_zu_xy=0.950,  # n = 12, Median
            festigkeit_z_zu_xy=0.698,  # n = 12, 25-%-Wert; kleinster 0,465
            begruendung="konservativ wie PLA",
        ),
        Klasse(
            # Nylon (PA6, PA12, Copolyamid). **Annahme**: Nur
            # zwei von neun Nylon-Einträgen der Datenbank nennen Z-Werte
            # (Polymaker PolyMide CoPA: Zugfestigkeit 0,59, Modul 0,82;
            # Overture Easy Nylon: Zugfestigkeit 0,71). nu = 0,39 ist ein
            # üblicher Literaturwert für PA, hier nicht geprüft.
            name="Nylon",
            nu12=0.39,
            nu13=0.39,
            modul_z_zu_xy=0.82,  # n = 1
            festigkeit_z_zu_xy=0.59,  # n = 2, kleinster Wert
            streuung_Zt=0.3,
            streuung_G13=0.4,
            begruendung=(
                "Annahme: nur zwei Nylons mit Z-Werten in der Datenbank; "
                "Werte hängen stark an Feuchte und Trocknung"
            ),
        ),
    )
}
"""Die Klassen, die das Programm kennt."""


GENERISCHE_KLASSEN: dict[str, tuple[float, float, float, tuple[int, int, int]]] = {
    # Klasse: (Dichte g/cm^3, E1 MPa, Xt MPa, (n Dichte, n E1, n Xt)).
    # Median der Einträge der Klasse aus filamentdb.app (nur
    # Herstellerdatenblatt-Werte, Stand 10.11.2026), siehe `docs/materialien_und_profile.md`.
    # Die Zahl n steht im Profil.
    "PLA": (1.24, 2300.0, 43.1, (63, 28, 38)),
    "PETG": (1.27, 1756.0, 47.9, (24, 9, 13)),
    "ABS": (1.05, 2258.3, 35.0, (17, 6, 9)),
    "ASA": (1.07, 2344.5, 37.0, (15, 6, 9)),
    "Nylon": (1.12, 2349.0, 66.15, (11, 3, 6)),
}
"""Absolutwerte der generischen Profile je Klasse (Median der Datenbank)."""


GENERISCHE_DATENBLATT: dict[str, dict[str, tuple[float, int]]] = {
    # Klasse: {Datenblattwert: (Median, Zahl der Einträge)}. Aus filamentdb.app
    # (Herstellerdatenblätter, Stand 11.11.2026); nur Werte mit mindestens drei Einträgen,
    # sonst bleibt der Wert leer.
    "PLA": {
        "bruchdehnung_xy_prozent": (9.3, 36),
        "bruchdehnung_z_prozent": (2.98, 22),
        "biegemodul_xy_MPa": (2933.8, 43),
        "biegemodul_z_MPa": (2592.0, 15),
        "biegefestigkeit_xy_MPa": (76.0, 43),
        "biegefestigkeit_z_MPa": (49.96, 15),
        "charpy_gekerbt_xy_kJ_m2": (6.73, 18),
        "charpy_ungekerbt_xy_kJ_m2": (19.3, 18),
        "charpy_ungekerbt_z_kJ_m2": (15.4, 3),
    },
    "PETG": {
        "bruchdehnung_xy_prozent": (8.4, 13),
        "bruchdehnung_z_prozent": (3.68, 12),
        "biegemodul_xy_MPa": (1982.3, 15),
        "biegemodul_z_MPa": (1935.96, 10),
        "biegefestigkeit_xy_MPa": (70.0, 15),
        "biegefestigkeit_z_MPa": (56.0, 11),
        "charpy_gekerbt_xy_kJ_m2": (5.42, 6),
        "charpy_ungekerbt_xy_kJ_m2": (25.0, 5),
    },
    "ABS": {
        "bruchdehnung_xy_prozent": (8.2, 9),
        "bruchdehnung_z_prozent": (3.1, 7),
        "biegemodul_xy_MPa": (2008.0, 10),
        "biegemodul_z_MPa": (2133.0, 5),
        "biegefestigkeit_xy_MPa": (60.02, 10),
        "biegefestigkeit_z_MPa": (41.24, 5),
        "charpy_gekerbt_xy_kJ_m2": (14.48, 5),
    },
    "ASA": {
        "bruchdehnung_xy_prozent": (9.2, 9),
        "bruchdehnung_z_prozent": (2.43, 5),
        "biegemodul_xy_MPa": (2324.5, 10),
        "biegemodul_z_MPa": (1650.0, 3),
        "biegefestigkeit_xy_MPa": (65.75, 10),
        "biegefestigkeit_z_MPa": (40.0, 3),
        "charpy_gekerbt_xy_kJ_m2": (12.45, 6),
        "charpy_ungekerbt_xy_kJ_m2": (36.5, 4),
    },
    "Nylon": {
        "bruchdehnung_xy_prozent": (23.5, 6),
        "biegemodul_xy_MPa": (1956.0, 6),
        "biegefestigkeit_xy_MPa": (88.0, 6),
    },
}
"""Die weiteren Datenblattwerte der generischen Profile: Median und Zahl der Einträge je Klasse."""


def generisches_profil(name: str):
    """Das generische Profil einer Klasse (PLA, PETG, ABS, ASA, Nylon) im Datenblatt-Modus.

    Dichte, E1, Xt und die weiteren Datenblattwerte sind der Median der Datenbank
    (`GENERISCHE_KLASSEN`, `GENERISCHE_DATENBLATT`); E3 und Zt folgen aus den Z/XY-Verhältnissen der
    Klasse. nu12, nu13, G13, Xc, Zc und S sind **angenommen** (`material/schaetzung.py`), nicht
    Teil der Klasse. Es ist Vorlage und Rückfall, kein Ersatz für ein Datenblatt.

    Raises:
        ValueError: bei einer Klasse ohne generische Werte (etwa einer Faserklasse).
    """
    from voxwerk.material.profil import (
        Datenblattwerte,
        Festigkeiten,
        OrthotropeKennwerte,
        Streuung,
        Werkstoffprofil,
    )
    from voxwerk.material.schaetzung import (
        ANNAHMEN_SATZ,
        STREUUNG,
        ergaenze_profilwerte,
    )

    if name not in GENERISCHE_KLASSEN:
        raise ValueError(
            f"Für '{name}' gibt es keine generischen Werte. Es gibt sie für: "
            f"{', '.join(GENERISCHE_KLASSEN)}."
        )
    dichte, E1, Xt, (n_d, n_E, n_X) = GENERISCHE_KLASSEN[name]
    klasse = KLASSEN[name]
    z = klasse.z_werte_aus(E1, Xt)
    sechs, angenommen = ergaenze_profilwerte(
        E1_MPa=E1, E3_MPa=z["E3_MPa"], Xt_MPa=Xt, Zt_MPa=z["Zt_MPa"], gegeben={}
    )
    weitere = GENERISCHE_DATENBLATT[name]
    datenblatt = Datenblattwerte(**{schluessel: wert for schluessel, (wert, _n) in weitere.items()})
    quelle = (
        f"Generisches Profil {name}: Dichte, E1 und Xt sind der Median der {name}-Einträge aus "
        f"filamentdb.app (Herstellerdatenblätter; n = {n_d} / {n_E} / {n_X}), ebenso die weiteren "
        "Datenblattwerte (nur Werte mit mindestens drei Einträgen). E3 und Zt folgen aus den "
        "Z/XY-Verhältnissen der Klasse. "
    )
    zusatz = f" {klasse.begruendung}." if "Annahme" in klasse.begruendung else ""
    return Werkstoffprofil(
        name=name,
        steifigkeit=OrthotropeKennwerte(
            E1_MPa=E1,
            E3_MPa=z["E3_MPa"],
            nu12=sechs["nu12"],
            nu13=sechs["nu13"],
            G13_MPa=sechs["G13_MPa"],
        ),
        festigkeit=Festigkeiten(
            Xt_MPa=Xt,
            Xc_MPa=sechs["Xc_MPa"],
            Zt_MPa=z["Zt_MPa"],
            Zc_MPa=sechs["Zc_MPa"],
            S_MPa=sechs["S_MPa"],
        ),
        dichte_t_mm3=dichte * 1.0e-9,
        sicherheitsfaktor=2.0,
        streuung=Streuung(**STREUUNG),
        datenqualitaet=1,
        probenprofil=quelle + ANNAHMEN_SATZ + zusatz,
        hersteller="Generisch",
        klasse=klasse.name,
        datenblatt=datenblatt,
        angenommen=angenommen,
    )


def klasse_von(name: str) -> Klasse:
    """Die Klasse zu einem Namen, unabhängig von Groß- und Kleinschreibung.

    Raises:
        ValueError: bei einer unbekannten Klasse. Die Meldung nennt die
            bekannten -- eine stille Rückgabe von "PLA" wäre genau der
            Vorgabewert, den die Projektregeln verbieten.
    """
    gesucht = name.strip().upper().replace("_", "-")
    for klasse in KLASSEN.values():
        if klasse.name.upper() == gesucht:
            return klasse
    raise ValueError(
        f"Die Materialklasse '{name}' ist nicht bekannt. Bekannt sind: "
        f"{', '.join(sorted(KLASSEN))}."
    )


def ergaenze(
    klasse: Klasse,
    *,
    E3_MPa: float,
    Xt_MPa: float,
    Zt_MPa: float,
) -> dict[str, float]:
    """Die sechs fehlenden Werte aus den gemessenen ableiten.

    Args:
        klasse: Die Materialklasse.
        E3_MPa: Gemessener Modul quer zu den Schichten.
        Xt_MPa: Gemessene Zugfestigkeit in der Schichtebene.
        Zt_MPa: Gemessene Zugfestigkeit quer dazu.

    Returns:
        Die Werte aus `NICHT_IM_DATENBLATT`.

    Raises:
        ValueError: wenn eine der gemessenen Zahlen fehlt oder nicht
            positiv ist -- aus nichts lässt sich nichts ableiten.
    """
    for name, wert in (("E3_MPa", E3_MPa), ("Xt_MPa", Xt_MPa), ("Zt_MPa", Zt_MPa)):
        if wert is None or not wert > 0.0:
            raise ValueError(
                f"Für die Ableitung fehlt ein brauchbarer Wert für {name} (angegeben: {wert}). "
                "Die abgeleiteten Größen hängen an den gemessenen."
            )

    return {
        "nu12": klasse.nu12,
        "nu13": klasse.nu13,
        "G13_MPa": klasse.g13_aus(E3_MPa),
        "Xc_MPa": klasse.druck_zu_zug_eben * Xt_MPa,
        "Zc_MPa": klasse.druck_zu_zug_quer * Zt_MPa,
        "S_MPa": klasse.schub_zu_zug_quer * Zt_MPa,
    }


def angesetzt(klasse: Klasse) -> str:
    """Der Satz, der die nach Klasse angesetzten Werte benennt (für `probenprofil`)."""
    # Die Zahlen folgen der eingestellten Schreibweise: Der Satz steht
    # spaeter im Bericht, neben lauter Zahlen mit Komma.
    from voxwerk.ui.zahlen import zahl

    return (
        f"Nicht gemessen und nach Klasse {klasse.name} angesetzt: "
        f"nu12 = {zahl(klasse.nu12)}, nu13 = {zahl(klasse.nu13)}, "
        f"G13 = E3 / (2 (1 + nu13)) (isotrope Schätzung), "
        f"Xc = {zahl(klasse.druck_zu_zug_eben, 1)} * Xt, "
        f"Zc = {zahl(klasse.druck_zu_zug_quer, 1)} * Zt, "
        f"S = {zahl(klasse.schub_zu_zug_quer, 1)} * Zt. "
        f"{klasse.begruendung}."
    )


def herkunft(klasse: Klasse, quelle: str) -> str:
    """Ein Satz für `probenprofil`: was gemessen ist und was nicht.

    Er steht später im Bericht und in der Prüfansicht. Ohne ihn sähe
    ein Leser elf Zahlen, von denen sechs abgeleitet sind, und keine
    sagte es ihm.
    """
    return f"Dichte, E1, E3, Xt und Zt aus {quelle}. {angesetzt(klasse)}"
