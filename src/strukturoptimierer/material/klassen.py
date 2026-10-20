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
Zahlen je Klasse: Ein PET-CF mit 65,9 MPa Zugfestigkeit und ein PLA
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
# thermoplastische Kunststoffe (0,33 bis 0,40). Fuer PET-CF liegt er
# wegen der Fasern niedriger; 0,33 ist dort der vorsichtigere Wert,
# weil eine kleinere Querkontraktion eine steifere Querrichtung
# bedeutet und damit **nicht** zugunsten des Entwurfs wirkt.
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
        Klasse(
            name="PLA",
            nu12=0.36,
            nu13=0.36,
            modul_z_zu_xy=0.888,  # n = 6, Median; Spanne 0,798 bis 1,032
            festigkeit_z_zu_xy=0.486,  # n = 6, kleinster Wert; Median 0,685
            begruendung="konservativ: kein Druckbonus, Schub am unteren Rand",
        ),
        Klasse(
            name="ABS",
            nu12=0.35,
            nu13=0.35,
            modul_z_zu_xy=0.909,  # n = 2; Spanne 0,891 bis 0,926
            festigkeit_z_zu_xy=0.848,  # n = 2, kleinster Wert; Median 0,869
            begruendung="konservativ wie PLA",
        ),
        Klasse(
            name="ASA",
            nu12=0.35,
            nu13=0.35,
            modul_z_zu_xy=0.846,  # n = 2; Spanne 0,826 bis 0,865
            festigkeit_z_zu_xy=0.731,  # n = 2, kleinster Wert; Median 0,784
            begruendung="konservativ wie ABS",
        ),
        Klasse(
            name="PETG",
            nu12=0.38,
            nu13=0.38,
            modul_z_zu_xy=0.867,  # n = 2; Spanne 0,816 bis 0,917
            festigkeit_z_zu_xy=0.390,  # n = 2, kleinster Wert; Median 0,538
            begruendung="konservativ wie PLA",
        ),
        Klasse(
            name="PET-CF",
            nu12=0.33,
            nu13=0.33,
            modul_z_zu_xy=0.651,  # n = 1
            festigkeit_z_zu_xy=0.423,  # n = 1
            streuung_Zt=0.3,
            streuung_S=0.3,
            streuung_G13=0.4,
            begruendung=(
                "konservativ; größere Streuung, weil kurzfaserverstärkte "
                "Werkstoffe stärker von der Faserlage abhängen"
            ),
        ),
    )
}
"""Die Klassen, die das Programm kennt."""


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


def herkunft(klasse: Klasse, quelle: str) -> str:
    """Ein Satz für `probenprofil`: was gemessen ist und was nicht.

    Er steht später im Bericht und in der Prüfansicht. Ohne ihn sähe
    ein Leser elf Zahlen, von denen sechs abgeleitet sind, und keine
    sagte es ihm.
    """
    # Die Zahlen folgen der eingestellten Schreibweise: Der Satz steht
    # spaeter im Bericht, neben lauter Zahlen mit Komma.
    from strukturoptimierer.ui.zahlen import zahl

    return (
        f"Dichte, E1, E3, Xt und Zt aus {quelle}. "
        f"Nicht gemessen und nach Klasse {klasse.name} angesetzt: "
        f"nu12 = {zahl(klasse.nu12)}, nu13 = {zahl(klasse.nu13)}, "
        f"G13 = E3 / (2 (1 + nu13)) (isotrope Schätzung), "
        f"Xc = {zahl(klasse.druck_zu_zug_eben, 1)} * Xt, "
        f"Zc = {zahl(klasse.druck_zu_zug_quer, 1)} * Zt, "
        f"S = {zahl(klasse.schub_zu_zug_quer, 1)} * Zt. "
        f"{klasse.begruendung}."
    )
