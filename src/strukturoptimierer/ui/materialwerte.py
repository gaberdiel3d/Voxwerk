"""Die Werte eines Materialprofils als Felder einer Eingabemaske.

Konzept, "Oberflaeche": "Material und Druckerprofil sind Auswahlmenues
(Dropdown) mit gespeicherten Profilen, **deren Werte sich ueberschreiben
lassen** (beim Material auch der Sicherheitsfaktor)." Und zum
Sicherheitsfaktor ausdruecklich: Er "wird im Materialprofil eingestellt
(Profildatei **oder Material-Dialog der GUI**)".

**Warum dieses Modul qt-frei ist.** Es entscheidet drei Dinge, die nichts
mit Fenstern zu tun haben und die sich ohne Bildschirm pruefen lassen:
welche Werte es gibt, in welcher Einheit ein Mensch sie liest, und wie
daraus wieder ein `Werkstoffprofil` wird. Der Dialog darueber ist dann
nur noch eine Maske, die diese Liste abzeichnet.

**Einheiten fuer Menschen, nicht fuer die Rechnung.** Die Dichte steht
intern in t/mm^3 (1,24e-9 fuer PLA) -- eine Zahl, die in einem
Eingabefeld niemand lesen will. Angezeigt wird g/cm^3 (1,24), und die
Streuung in Prozent statt als Anteil. Umgerechnet wird **hier**, an einer
Stelle, und zwar in beide Richtungen; `test_ui_materialwerte.py` haelt
fest, dass der Rundweg nichts verliert.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from strukturoptimierer.material.profil import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
)

DICHTE_G_CM3 = 1.0e9
"""Umrechnung t/mm^3 -> g/cm^3.

1 t = 1e6 g und 1 mm^3 = 1e-3 cm^3, also 1 t/mm^3 = 1e9 g/cm^3; PLA
steht mit 1,24e-9 t/mm^3 bei 1,24 g/cm^3 wie im Datenblatt.

**Die Zahl stand einmal falsch im Bericht.** Dort wurde mit 1e6
gerechnet und "g/cm^3" daran geschrieben -- das ist g/mm^3, und PLA
erschien als 0,00124 g/cm^3. Aufgefallen beim Bau der Eingabemaske,
weil dieselbe Umrechnung dort in beide Richtungen stimmen muss.
Seitdem steht der Faktor **einmal** hier und wird von der
Prüfansicht mitbenutzt.
"""

DATENQUALITAET: dict[int, str] = {
    1: "Datenblatt oder Beispiel",
    2: "teilweise gemessen",
    3: "gemessen",
}
"""Die drei Stufen aus `Werkstoffprofil.datenqualitaet`.

Sie stehen hier und nicht noch einmal in der Prüfansicht: Zwei Listen
derselben drei Saetze waeren zwei Orte zum Auseinanderlaufen.
"""


@dataclass(frozen=True)
class Feld:
    """Ein Zahlenfeld der Maske.

    `faktor` rechnet die **Anzeige** in den internen Wert um: Die Dichte
    wird in g/cm^3 eingegeben und mit 1/1e9 zu t/mm^3.

    `klein` und `gross` sind Grenzen der **Maske**, nicht des Werkstoffs.
    Ein Wert aus einer Datei, der darueber hinausgeht, darf deshalb nicht
    zurechtgeschnitten werden -- das war der Fehler des Voxelschiebers
    (siehe `test_ui_fenster.py`). Wer die Maske fuellt, weitet die Grenze.
    """

    schluessel: str
    name: str
    einheit: str
    klein: float
    gross: float
    stellen: int
    faktor: float = 1.0
    hinweis: str = ""


OHNE_EINHEIT = " -"
"""Was hinter einer dimensionslosen Zahl steht.

Der Nutzer wollte **hinter jedem Feld** die Einheit sehen. Bei nu und
beim Sicherheitsfaktor gibt es keine -- ein Strich sagt das, ein leeres
Feld ließe offen, ob die Einheit nur vergessen wurde.
"""

FELDER: tuple[Feld, ...] = (
    Feld(
        "E1_MPa",
        "E1 (Schichtebene)",
        " MPa",
        1.0,
        1.0e6,
        1,
        hinweis=(
            "Zugmodul in der Schichtebene, also längs der gedruckten Bahnen. "
            "Es gilt E2 = E1. Im Datenblatt heißt er oft 'Young's modulus X-Y'."
        ),
    ),
    Feld(
        "E3_MPa",
        "E3 (quer)",
        " MPa",
        1.0,
        1.0e6,
        1,
        hinweis=(
            "Zugmodul quer zu den Schichten, also in Druckrichtung. Meist "
            "kleiner als E1, weil die Schichten aneinander hängen und nicht "
            "aus einem Stück sind."
        ),
    ),
    Feld(
        "nu12",
        "nu12",
        OHNE_EINHEIT,
        -0.99,
        0.99,
        3,
        hinweis=(
            "Querkontraktion innerhalb der Schichtebene: Wie stark sich das "
            "Material quer zusammenzieht, wenn man längs daran zieht. "
            "Dimensionslos, bei Kunststoffen 0,33 bis 0,40."
        ),
    ),
    Feld(
        "nu13",
        "nu13",
        OHNE_EINHEIT,
        -0.99,
        0.99,
        3,
        hinweis=(
            "Kontraktion in Druckrichtung bei Zug in der Schichtebene. "
            "Steht in keinem Datenblatt; die Klasse setzt sie an."
        ),
    ),
    Feld(
        "G13_MPa",
        "G13",
        " MPa",
        1.0,
        1.0e6,
        1,
        hinweis=(
            "Schubmodul zwischen den Schichten -- der Widerstand gegen "
            "Abgleiten einer Schicht auf der nächsten. Eine **eigene** "
            "Konstante: aus E und nu nicht zu berechnen."
        ),
    ),
    Feld(
        "Xt_MPa",
        "Xt (Zug, Ebene)",
        " MPa",
        0.1,
        1.0e5,
        2,
        hinweis=(
            "Zugfestigkeit längs der Bahnen. Im Datenblatt 'Tensile strength "
            "X-Y'. Der Wert, der dort meist allein steht."
        ),
    ),
    Feld(
        "Xc_MPa",
        "Xc (Druck, Ebene)",
        " MPa",
        0.1,
        1.0e5,
        2,
        hinweis=(
            "Druckfestigkeit längs der Bahnen. Datenblätter nennen sie selten; "
            "angesetzt wird sie gleich der Zugfestigkeit, weil gedruckte "
            "Proben unter Druck knicken statt zu fließen."
        ),
    ),
    Feld(
        "Zt_MPa",
        "Zt (Zug, quer)",
        " MPa",
        0.1,
        1.0e5,
        2,
        hinweis=(
            "Zugfestigkeit quer zu den Schichten -- meist die schwache "
            "Richtung und oft die, an der ein Bauteil bricht."
        ),
    ),
    Feld(
        "Zc_MPa",
        "Zc (Druck, quer)",
        " MPa",
        0.1,
        1.0e5,
        2,
        hinweis="Druckfestigkeit quer zu den Schichten. Angesetzt wie Zt.",
    ),
    Feld(
        "S_MPa",
        "S (Zwischenschichtschub)",
        " MPa",
        0.1,
        1.0e5,
        2,
        hinweis=(
            "Scherfestigkeit zwischen zwei Schichten. Häufig die führende "
            "Versagensart bei gedruckten Teilen."
        ),
    ),
    Feld(
        "dichte_g_cm3",
        "Dichte",
        " g/cm^3",
        0.0001,
        30.0,
        4,
        faktor=1.0 / DICHTE_G_CM3,
        hinweis=(
            "Dichte des gedruckten Materials, wie im Datenblatt (PLA etwa "
            "1,24). Intern rechnet das Programm in t/mm^3. Sie geht in die "
            "Masse ein, nicht in die Festigkeit."
        ),
    ),
    Feld(
        "sicherheitsfaktor",
        "Sicherheitsfaktor",
        OHNE_EINHEIT,
        1.0,
        20.0,
        2,
        hinweis=(
            "Die zulässige Spannung ist die Festigkeit geteilt durch diesen "
            "Wert. Er gehört zum Material und nicht zur Studie -- deshalb "
            "steht er hier und nicht bei den Eingaben."
        ),
    ),
    Feld(
        "streuung_Zt",
        "Streuung Zt",
        " %",
        0.0,
        100.0,
        1,
        faktor=0.01,
        hinweis=(
            "Wie weit Zt streut. Daraus entstehen der niedrige und der hohe "
            "Materialwert, und daraus der Auslastungsbereich im Bericht."
        ),
    ),
    Feld(
        "streuung_S",
        "Streuung S",
        " %",
        0.0,
        100.0,
        1,
        faktor=0.01,
        hinweis="Dasselbe für den Zwischenschichtschub.",
    ),
    Feld(
        "streuung_G13",
        "Streuung G13",
        " %",
        0.0,
        100.0,
        1,
        faktor=0.01,
        hinweis=(
            "Dasselbe für G13. Hier die größte, weil G13 selten gemessen und "
            "meist nur geschätzt ist."
        ),
    ),
)


def werte_aus_profil(profil: Werkstoffprofil) -> dict[str, float]:
    """Die Zahlen eines Profils in den Einheiten der Maske."""
    return {
        "E1_MPa": profil.steifigkeit.E1_MPa,
        "E3_MPa": profil.steifigkeit.E3_MPa,
        "nu12": profil.steifigkeit.nu12,
        "nu13": profil.steifigkeit.nu13,
        "G13_MPa": profil.steifigkeit.G13_MPa,
        "Xt_MPa": profil.festigkeit.Xt_MPa,
        "Xc_MPa": profil.festigkeit.Xc_MPa,
        "Zt_MPa": profil.festigkeit.Zt_MPa,
        "Zc_MPa": profil.festigkeit.Zc_MPa,
        "S_MPa": profil.festigkeit.S_MPa,
        "dichte_g_cm3": profil.dichte_t_mm3 * DICHTE_G_CM3,
        "sicherheitsfaktor": profil.sicherheitsfaktor,
        "streuung_Zt": profil.streuung.Zt * 100.0,
        "streuung_S": profil.streuung.S * 100.0,
        "streuung_G13": profil.streuung.G13 * 100.0,
    }


def profil_aus_werten(
    vorlage: Werkstoffprofil,
    werte: dict[str, float],
    *,
    name: str | None = None,
    datenqualitaet: int | None = None,
    probenprofil: str | None = None,
    hersteller: str | None = None,
    klasse: str | None = None,
) -> Werkstoffprofil:
    """Baut aus den Zahlen der Maske wieder ein Profil.

    `vorlage` gibt, was die Maske nicht fuehrt (Name, Datenqualitaet,
    Probenprofil, Hersteller, Klasse), soweit nichts anderes
    uebergeben wird. So kann die
    Maske wachsen, ohne dass hier etwas still verloren geht.

    Raises:
        KeyError: wenn ein Feld fehlt. Lieber eine Meldung als ein
            stiller Vorgabewert -- die Projektregeln verbieten ihn.
        ValueError: wenn die Werte kein gueltiges Profil ergeben. Die
            Pruefung machen die Datenklassen selbst (positive
            Definitheit, Sicherheitsfaktor, Datenqualitaet); hier wird
            nichts noch einmal geprueft, damit es nur eine Wahrheit gibt.
    """
    fehlen = [f.schluessel for f in FELDER if f.schluessel not in werte]
    if fehlen:
        raise KeyError(f"Es fehlen Werte für: {', '.join(fehlen)}.")

    alt = werte_aus_profil(vorlage)

    def zahl(schluessel: str, intern_alt: float, faktor: float) -> float:
        """Den internen Wert aus der Anzeige -- oder den alten, bitgenau.

        **Ohne diesen Umweg verliert der Rundweg Stellen.** 1,24e-9 mal
        1e9 und wieder geteilt ergibt 1,2399999999999999e-09, und die
        Oberflaeche haette nach einem Dialog, in dem niemand etwas
        geaendert hat, behauptet, das Profil weiche von der Datei ab.
        Steht im Feld noch genau die angezeigte Zahl, bleibt der alte
        Wert stehen.
        """
        if float(werte[schluessel]) == alt[schluessel]:
            return intern_alt
        return float(werte[schluessel]) * faktor

    return replace(
        vorlage,
        name=vorlage.name if name is None else name,
        steifigkeit=OrthotropeKennwerte(
            E1_MPa=float(werte["E1_MPa"]),
            E3_MPa=float(werte["E3_MPa"]),
            nu12=float(werte["nu12"]),
            nu13=float(werte["nu13"]),
            G13_MPa=float(werte["G13_MPa"]),
        ),
        festigkeit=Festigkeiten(
            Xt_MPa=float(werte["Xt_MPa"]),
            Xc_MPa=float(werte["Xc_MPa"]),
            Zt_MPa=float(werte["Zt_MPa"]),
            Zc_MPa=float(werte["Zc_MPa"]),
            S_MPa=float(werte["S_MPa"]),
        ),
        dichte_t_mm3=zahl("dichte_g_cm3", vorlage.dichte_t_mm3, 1.0 / DICHTE_G_CM3),
        sicherheitsfaktor=float(werte["sicherheitsfaktor"]),
        streuung=Streuung(
            Zt=zahl("streuung_Zt", vorlage.streuung.Zt, 0.01),
            S=zahl("streuung_S", vorlage.streuung.S, 0.01),
            G13=zahl("streuung_G13", vorlage.streuung.G13, 0.01),
        ),
        datenqualitaet=(vorlage.datenqualitaet if datenqualitaet is None else int(datenqualitaet)),
        probenprofil=(vorlage.probenprofil if probenprofil is None else probenprofil),
        hersteller=(vorlage.hersteller if hersteller is None else hersteller.strip()),
        klasse=(vorlage.klasse if klasse is None else klasse.strip()),
    )


def weicht_ab(a: Werkstoffprofil, b: Werkstoffprofil) -> bool:
    """Unterscheiden sich zwei Profile in irgendeinem Wert?

    Gebraucht fuer die Frage "muss der Nutzer das Profil speichern?".
    Verglichen werden die Profile selbst und nicht ihre Anzeige -- so
    faellt auch ein Wert auf, den die Maske (noch) nicht fuehrt. Der Name
    gehoert nicht dazu: Ein anderer Name ist ein anderes Profil und keine
    Abweichung in den Werten.
    """
    return replace(a, name=b.name) != b
