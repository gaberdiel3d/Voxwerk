# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Druckausrichtung aus den Flaechen, die der Nutzer genannt hat (M7).

Konzept, "Zusatzfunktion: Druckausrichtung aus Nutzerflaechen": Die
Kurzrechnung "rechnet kurz aus, in welcher der vom Nutzer genannten
Ausrichtungen das Teil fuer die anliegenden Lasten am besten druckbar ist;
die Topologieoptimierung laeuft nur einmal, in der gewaehlten Ausrichtung. Es
gibt keine Optimierung je Richtung."

**Das Programm waehlt nie eine Richtung, die der Nutzer nicht genannt hat**,
und bei nur einer Richtung laeuft gar keine Rechnung. Beides steht so im
Konzept und ist hier erzwungen, nicht nur dokumentiert.

**Die Rangfolge, der Reihe nach und ohne Gewichte:**

1. Der **Zwischenschicht-Index** -- aggregiert, nicht als Maximum, "weil das
   Maximum an Lasteinleitungen vom Netz abhaengt".
2. Liegen Kandidaten innerhalb von 10 Prozent des besten, entscheidet der
   **Stuetzbedarf**.
3. Danach die **Groesse der Bettflaeche**.

Das Band von 10 Prozent ist laut Konzept eine Annahme ("M7 stimmt es ab") und
deshalb ein Parameter, kein Festwert im Rumpf.

**Warum ein P-Mittel und keine P-Norm.** Die Festigkeitsbedingung der
Schleife nutzt die P-**Norm**, `(Summe f^p)^(1/p)`; die waechst mit der Zahl
der Elemente. Hier werden Ausrichtungen verglichen, die nach dem Drehen
**verschieden viele** Elemente haben -- eine Norm wuerde die feiner
getroffene Ausrichtung bestrafen. Das Konzept schreibt deshalb das P-Mittel
vor, `(Mittelwert f^p)^(1/p)`, das bei einem konstanten Feld genau dessen
Wert liefert, unabhaengig von der Elementzahl.

**Warum nur zwei der fuenf Moden.** Gesucht ist, wie gut sich das Teil in
dieser Lage **drucken** laesst, und die Schwaeche von FDM liegt zwischen den
Schichten. Das Konzept nennt dafuer `sigma_zz+/Z_t` und `Schub/S` -- Zug quer
zur Schicht und Zwischenschichtschub. Zug und Druck in der Schichtebene
bleiben aussen vor: Dort ist das Material stark, und die Mode wechselt beim
Drehen ohnehin ihre Bedeutung nicht. Gerechnet wird mit `versagensmoden`,
damit die Formel an **einer** Stelle steht (Lektion 27).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from voxwerk.core.problem import knappheitshinweis, rechenhinweis
from voxwerk.material import Festigkeiten
from voxwerk.strength.versagen import MODEN, versagensmoden

# Konzept: "Aggregiert wird mit dem P-Mittel (p = 8)".
P_MITTEL = 8

HINWEIS_VOLLER_BAUMRAUM = (
    "Die Kurzrechnung bewertet den vollen Bauraum, nicht das optimierte Bauteil. Das Konzept hält "
    "fest, dass sich die Rangfolge nach der Optimierung ändern kann."
)
"""Der Satz, der zu jeder Empfehlung gehört (Kommandozeile und Fenster)."""

# Konzept: "Anteil ueber 0,5 ausserhalb der Lasteinleitungszonen".
SCHWELLE = 0.5

# **Das 10-Prozent-Band des Konzepts ist gestrichen** (Entscheidung des
# Nutzers, 18.10.2026), weil die Abnahme gezeigt hat, dass es seinen Zweck
# nicht erfuellt. Es sollte erkennen, wann die Festigkeit nicht entscheidet
# und der Stuetzbedarf uebernehmen muss. Gemessen an drei Teilen:
#
#   Teil               Verhaeltnis Kurzrechnung   nach der Optimierung
#   kragarm_biegung                       2,40                   1,81
#   kragarm_zug                           9,45                   1,76
#   balken_quer                           3,44                  1,004
#
# Bei `balken_quer` meldete die Kurzrechnung 244 Prozent Abstand; nach der
# Optimierung lagen die Ausrichtungen 0,39 Prozent auseinander -- ein
# praktischer Gleichstand, den das Band als eindeutig einstufte. Der Abstand
# der Kurzrechnung uebersetzt nicht in den Abstand danach, also taugt keine
# Schwelle darauf. Siehe `befunde.md`, "Die Abnahme von M7".
#
# Was bleibt: Die Reihenfolge nach dem Zwischenschicht-Index trifft
# zuverlaessig (dreimal von dreimal). Empfohlen wird danach, und die beiden
# anderen Kennwerte stehen **daneben** statt in einer Stufenfolge -- die
# Abwaegung bleibt beim Nutzer, wie das Konzept es ohnehin vorsieht.

# Konzept: "nennt mindestens zwei moegliche Druckrichtungen".
MINDESTKANDIDATEN = 2

NICHT_MOEGLICH = "Diese Lage ist mit den Eingaben nicht möglich"
"""Anfang der Warnung zu einer Lage, die nicht aufgebaut werden konnte (fehlt in der Rangfolge)."""


def erwartete_warnungen(d_druck: float | None, h_mm: float) -> frozenset[str]:
    """Die Voxelhinweise, die bei dieser Voxelkante erwartet sind und nicht weitergereicht werden.

    Mit doppelter Voxelkante reissen die Voxelregeln (Rechenuntergrenze 3 Voxel, Hinweis unter
    4 Voxeln) fast sicher. Sie zielen auf den Entwurf -- duenne Stege, die zu steif herauskommen
    --, und hier wird kein Entwurf gerechnet, sondern der volle Bauraum einmal linear geloest.
    **Alle anderen Warnungen gehen durch**: Eine schwebende geschuetzte Zone etwa betrifft das
    Modell und damit auch die Kurzrechnung.

    Die Texte kommen aus `rechenhinweis` und `knappheitshinweis` selbst und nicht aus einem
    festen Satz: Der alte Filter suchte einen Satz, den es nicht mehr gab, und filterte nichts
    (Durchsicht 14.11.2026). `None` (Haken Mindestdicke aus) gibt keine Hinweise.
    """
    texte = (rechenhinweis(d_druck, h_mm), knappheitshinweis(d_druck, h_mm))
    return frozenset(t for t in texte if t is not None)


# Wie weit ein Dreieck ueber der tiefsten Stelle liegen darf und noch als
# aufliegend gilt. Ein reales Netz liegt nicht exakt in einer Ebene --
# Facettierung und Rundung versetzen es um Bruchteile eines Millimeters.
BETT_TOLERANZ_MM = 0.05

# Ab wann eine Flaeche als waagerecht gilt. cos(8 Grad) rund 0,99: Eine
# Flaeche, die um mehr als acht Grad kippt, liegt nicht auf dem Bett auf,
# sondern beruehrt es an einer Kante.
BETT_NORMALE = 0.99


# Die beiden Moden, die zwischen den Schichten wirken. Ihre Reihenfolge in
# `MODEN` ist festgelegt; hier wird sie nachgeschlagen statt gezaehlt, damit
# ein Umsortieren dort nicht still die falschen Spalten zieht.
ZWISCHENSCHICHT_MODEN = ("zug_quer", "schub")


def zwischenschichtindex(spannungen: np.ndarray, festigkeit: Festigkeiten) -> np.ndarray:
    """Der Versagensindex zwischen den Schichten, je Element.

    `max(sigma_zz+/Z_t, sqrt(txz^2 + tyz^2)/S)` -- ohne Sicherheitsfaktor, wie
    das Konzept es schreibt. Der Faktor waere fuer einen **Vergleich** von
    Ausrichtungen ohnehin ein gemeinsamer Faktor; er wuerde aber die Schwelle
    von 0,5 verschieben, und die ist als Index gemeint, nicht als Auslastung.

    Args:
        spannungen: (n, 6) in Voigt-Reihenfolge, MPa.
        festigkeit: Die Kennwerte des Werkstoffs.

    Returns:
        Ein Index je Element, Form (n,).
    """
    moden = versagensmoden(spannungen, festigkeit)
    spalten = [MODEN.index(name) for name in ZWISCHENSCHICHT_MODEN]
    return moden[:, spalten].max(axis=1)


def p_mittel(werte: np.ndarray, p: int = P_MITTEL) -> float:
    """`(Mittelwert von f^p)^(1/p)`.

    **Mittel, nicht Norm.** Bei einem konstanten Feld kommt genau dessen Wert
    heraus, gleich wie viele Elemente es hat -- das ist der Grund, warum das
    Konzept hier das Mittel vorschreibt und nicht die P-Norm der
    Festigkeitsbedingung.

    Gerechnet wird auf das Maximum skaliert, damit `f^p` bei p = 8 nicht aus
    dem Zahlenbereich laeuft -- dieselbe Vorsichtsmassnahme wie in
    `strength/bedingung.py`.

    Raises:
        ValueError: wenn kein Element zu bewerten ist.
    """
    f = np.asarray(werte, dtype=np.float64).ravel()
    if f.size == 0:
        raise ValueError(
            "Es ist kein Element zu bewerten -- in dieser Ausrichtung liegt alles in "
            "einer Lasteinleitungszone. Dann sagt die Kurzrechnung nichts; das Bauteil "
            "ist zu klein gegenüber den Auswahlen."
        )
    groesste = float(f.max())
    if groesste <= 0.0:
        return 0.0
    return groesste * float(((f / groesste) ** p).mean()) ** (1.0 / p)


@dataclass(frozen=True)
class Ausrichtungsbefund:
    """Was die Kurzrechnung ueber eine Ausrichtung sagt."""

    name: str
    """Der Name der Bettfläche, wie der Nutzer sie genannt hat."""

    zwischenschicht: float
    """Das P-Mittel des Zwischenschicht-Index -- das erste Kriterium."""

    anteil_ueber_schwelle: float
    """Anteil der bewerteten Elemente über `SCHWELLE`.

    Auskunft, kein Kriterium: Das Konzept nennt beides nebeneinander, die
    Rangfolge hängt aber am aggregierten Wert.
    """

    stuetzbedarf: float
    """Anteil der nach unten zeigenden Oberfläche steiler als der
    Überhangwinkel -- das zweite Kriterium."""

    bettflaeche_mm2: float
    """Die Größe der Bettfläche -- das dritte Kriterium."""

    bewertete_elemente: int


@dataclass(frozen=True)
class Ausrichtungsvorschlag:
    """Die Rangfolge samt Abstand zur zweiten Wahl."""

    befunde: tuple[Ausrichtungsbefund, ...]
    """Nach dem Zwischenschicht-Index geordnet, bester zuerst."""

    empfohlen: Ausrichtungsbefund
    """Die Empfehlung -- der erste Eintrag in `befunde`.

    Seit das 10-Prozent-Band gestrichen ist, fällt beides zusammen: Es gibt
    keine Stufenfolge mehr, die einen späteren Eintrag nach vorn holen
    könnte. Das Feld bleibt trotzdem, weil es den **Zweck** benennt -- eine
    Liste ist eine Ordnung, eine Empfehlung ist eine Aussage.
    """

    support_aktiv: bool = True
    """Ob der Stützbedarf zählt. Bei „Support aus" gibt es Stützmaterial: Er bleibt in der Tabelle
    als Auskunft, entscheidet aber nicht mehr (auch nicht bei gleichem Index)."""

    warnungen: tuple[str, ...] = ()
    """Was beim Aufbau der Ausrichtungen aufgefallen ist, mit Namen davor.

    Die erwartete Warnung zur groberen Voxelkante ist herausgenommen -- sie
    gehört zur Methode. Alles andere geht durch; eine Warnung, die bei der
    Kurzrechnung verschwindet, wäre eine, die der Nutzer nie sieht.
    """

    @property
    def abstand(self) -> float:
        """Relativer Abstand des besten Index zur zweiten Wahl.

        Konzept: "Ausgabe als Tabelle mit Abstand zur zweiten Wahl."
        """
        bester, zweiter = self.befunde[0].zwischenschicht, self.befunde[1].zwischenschicht
        if bester <= 0.0:
            return math.inf
        return zweiter / bester - 1.0

    def __str__(self) -> str:
        zeilen = [
            f"  {'>' if b is self.empfohlen else ' '} {b.name:<20}"
            f"Zwischenschicht {b.zwischenschicht:7.3f}   "
            f"über {SCHWELLE:g}: {b.anteil_ueber_schwelle:6.1%}   "
            f"Stützbedarf {b.stuetzbedarf:6.1%}{'' if self.support_aktiv else ' (Support aus)'}   "
            f"Bett {b.bettflaeche_mm2:8.1f} mm^2"
            for b in self.befunde
        ]
        kopf = (
            f"Druckausrichtung -- Vorschlag: '{self.empfohlen.name}', "
            f"Abstand zur zweiten Wahl {self.abstand:+.1%}"
        )
        kopf += (
            "\n  Der Abstand sagt **nicht**, wie viel besser das Ergebnis wird: An drei "
            "Teilen gemessen entsprachen Verhältnisse von 2,4 bis 9,5 in der "
            "Kurzrechnung nach der Optimierung nur 1,004 bis 1,8. Stützbedarf und "
            "Bettfläche stehen daneben, damit du sie abwägen kannst."
        )
        if not self.support_aktiv:
            kopf += (
                "\n  Support aus: Es gibt Stützmaterial, der Stützbedarf ist nur Auskunft und "
                "entscheidet nicht."
            )
        if self.warnungen:
            zeilen.append("  Warnungen:")
            zeilen.extend(f"    {w}" for w in self.warnungen)
        return "\n".join([kopf, *zeilen])


def rangfolge(
    befunde: Sequence[Ausrichtungsbefund],
    warnungen: Sequence[str] = (),
    support_aktiv: bool = True,
) -> Ausrichtungsvorschlag:
    """Ordnet die Ausrichtungen nach dem Zwischenschicht-Index.

    **Ohne Schwelle und ohne Stufenfolge.** Das Konzept sah ein Band von 10
    Prozent vor, innerhalb dessen der Stuetzbedarf entscheidet. Die Abnahme
    hat gezeigt, dass der Abstand der Kurzrechnung nicht in den Abstand nach
    der Optimierung uebersetzt -- eine Schwelle darauf findet die Faelle
    nicht, fuer die sie gedacht war (siehe Kopf dieser Datei).

    Empfohlen wird deshalb die beste Ausrichtung nach dem
    Zwischenschicht-Index; das ist die Ordnung, die sich als zuverlaessig
    erwiesen hat -- dreimal von dreimal. Stuetzbedarf und Bettflaeche werden
    **berichtet**, nicht verrechnet.

    **Bei exakter Gleichheit entscheiden sie trotzdem**, und das ist keine
    Schwelle, sondern Bestimmtheit: Liegen zwei Indizes bis auf die letzte
    Stelle gleich -- etwa bei einem spiegelsymmetrischen Teil --, soll nicht
    die Reihenfolge im Verzeichnis entscheiden, sondern der geringere
    Stuetzbedarf und danach die groessere Bettflaeche.

    Raises:
        ValueError: bei weniger als zwei Kandidaten. Konzept: "bei nur einer
            Richtung laeuft keine Kurzrechnung".
    """
    if len(befunde) < MINDESTKANDIDATEN:
        raise ValueError(
            f"Die Kurzrechnung braucht mindestens zwei Ausrichtungen, angegeben sind "
            f"{len(befunde)}. Bei nur einer Richtung gibt es nichts zu vergleichen."
        )
    geordnet = tuple(
        sorted(
            befunde,
            key=lambda b: (
                b.zwischenschicht,
                b.stuetzbedarf if support_aktiv else 0.0,
                -b.bettflaeche_mm2,
            ),
        )
    )
    return Ausrichtungsvorschlag(
        befunde=geordnet,
        empfohlen=geordnet[0],
        support_aktiv=support_aktiv,
        warnungen=tuple(warnungen),
    )


@dataclass(frozen=True)
class Festigkeitsbefund:
    """Was die lineare Rechnung einer Ausrichtung ueber die Festigkeit sagt."""

    zwischenschicht: float
    anteil_ueber_schwelle: float
    bewertete_elemente: int


def bewerte_festigkeit(
    aufgabe,
    schwelle: float = SCHWELLE,
    p: int = P_MITTEL,
    verfahren: str = "automatisch",
) -> Festigkeitsbefund:
    """Eine lineare Loesung je Lastfall am **vollen** Bauraum.

    Konzept: "Je Ausrichtung wird das Modell neu voxelisiert (grob) und
    einmal linear gerechnet, am vollen Bauraum mit den orthotropen
    Materialwerten."

    **Voll heisst voll.** Gerechnet wird mit Dichte 1 ueberall ausser in
    leeren Zonen -- es gibt hier noch kein optimiertes Bauteil, und genau das
    ist die bekannte Schwaeche dieser Kurzrechnung: Das Konzept haelt
    ausdruecklich fest, "Der Versagensindex am vollen Bauraum ist nicht der
    Index am optimierten Bauteil. Die Rangfolge kann sich nach der
    Optimierung aendern." Ohne `rho^q` also, und ohne Relaxation: Beide
    gehoeren zur Optimierung, nicht hierher.

    **Der schlimmste Lastfall entscheidet** -- das Konzept legt es fuer die
    Kurzrechnung nicht fest, aber eine Ausrichtung, die in einem Lastfall
    schlecht druckbar ist, ist schlecht druckbar. Ein Mittel ueber die
    Lastfaelle wuerde einen schlechten durch einen guten verdecken. Fuer den
    Nachweis schreibt das Konzept dieselbe Haltung vor ("prueft jeden Fall
    einzeln").

    Args:
        aufgabe: Die fertige Aufgabe dieser Ausrichtung.
        schwelle: Ab welchem Index ein Element als belastet gilt.
        p: Der Exponent des P-Mittels.
        verfahren: Loeserwahl, wie bei `FEOperator.loese`.

    Returns:
        Das P-Mittel, der Anteil ueber der Schwelle und die Zahl der
        bewerteten Elemente -- alles zum schlimmsten Lastfall.
    """
    from voxwerk.fem.operator import FEOperator, simp_skalierung
    from voxwerk.material import steifigkeit
    from voxwerk.strength.auswertung import lasteinleitungszone_der_aufgabe
    from voxwerk.strength.spannung import elementspannungen

    gitter = aufgabe.gitter
    voll = np.where(aufgabe.zonen.leer, 0.0, 1.0)
    bewertbar = ~aufgabe.zonen.leer & ~lasteinleitungszone_der_aufgabe(aufgabe)
    if not np.any(bewertbar):
        raise ValueError(
            "In dieser Ausrichtung liegt jedes Element in einer Lasteinleitungszone "
            "oder in einer leeren Zone. Die Kurzrechnung kann sie nicht bewerten -- "
            "das Bauteil ist zu klein gegenüber den Auswahlen."
        )

    operator = FEOperator(
        gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        federn=aufgabe.federn,
        aktiv=~aufgabe.zonen.leer,
        schraeg=aufgabe.schraeg,
        kontakt=aufgabe.bolzenkontakt,
    )
    skalierung = simp_skalierung(voll)
    bester: Festigkeitsbefund | None = None
    # Eine Matrix und eine Zerlegung fuer alle Lastfaelle.
    for u in operator.loese_mehrere(
        skalierung, [f.kraft_N for f in aufgabe.lastfaelle], verfahren=verfahren
    ):
        index = zwischenschichtindex(elementspannungen(operator, u), aufgabe.material.festigkeit)[
            bewertbar
        ]
        befund = Festigkeitsbefund(
            zwischenschicht=p_mittel(index, p=p),
            anteil_ueber_schwelle=float((index > schwelle).mean()),
            bewertete_elemente=int(bewertbar.sum()),
        )
        if bester is None or befund.zwischenschicht > bester.zwischenschicht:
            bester = befund
    return bester


def _liegt_auf_dem_bett(
    netz, toleranz_mm: float = BETT_TOLERANZ_MM, mindestnormale: float = BETT_NORMALE
) -> np.ndarray:
    """Welche Dreiecke auf dem Druckbett aufliegen.

    An **einer** Stelle, weil zwei Kriterien der Rangfolge davon abhaengen:
    Die Bettflaeche zaehlt sie als Vorteil, der Stuetzbedarf muss sie
    auslassen. Liefen die beiden Herleitungen auseinander, wuerde dieselbe
    Flaeche zugleich belohnt und bestraft (Lektion 27).
    """
    dreiecke = np.asarray(netz.triangles, dtype=np.float64)
    if dreiecke.size == 0:
        return np.zeros(0, dtype=bool)
    normalen = np.asarray(netz.face_normals, dtype=np.float64)
    hoehen = dreiecke[:, :, 2].max(axis=1)
    boden = float(dreiecke[:, :, 2].min())
    return (hoehen <= boden + toleranz_mm) & (-normalen[:, 2] >= mindestnormale)


def stuetzbedarf(netz, winkel_grad: float, bett_toleranz_mm: float = BETT_TOLERANZ_MM) -> float:
    """Anteil der Oberflaeche, der in dieser Lage gestuetzt werden muss.

    Konzept, Zeile 231: "Der Ueberhangwinkel wird **von der Senkrechten**
    gemessen: 0 Grad ist eine senkrechte Wand, 90 Grad eine waagerechte
    Flaeche." Fuer eine nach unten zeigende Flaeche mit Normale `n` ist die
    Neigung damit `arcsin(-n_z)`: eine senkrechte Wand (`n_z = 0`) gibt 0,
    eine Decke (`n_z = -1`) gibt 90 Grad.

    **Bei 45 Grad stimmen beide denkbaren Konventionen ueberein** -- von der
    Senkrechten oder vom Bett gemessen --, und 45 Grad ist die
    Voreinstellung. Ein Vorzeichenfehler hier faellt deshalb am
    Standardfall nicht auf; die Tests pruefen mit 30 und 60 Grad.

    **Bezogen wird auf die gesamte Oberflaeche**, nicht auf die nach unten
    zeigende. Das Konzept laesst beides zu ("Anteil der nach unten zeigenden
    Oberflaeche ..., deren Neigung groesser ist als der Ueberhangwinkel").
    Verglichen werden aber Ausrichtungen **desselben** Bauteils: Die
    Gesamtflaeche ist in allen gleich, die nach unten zeigende nicht. Mit ihr
    als Nenner bekaeme ein Teil mit winziger, aber waagerechter Unterseite
    100 Prozent und waere schlechter bewertet als eines mit grosser, teils
    geneigter Unterseite.

    Args:
        netz: Ein Dreiecksnetz **im Druckkoordinatensystem** mit
            `face_normals` und `area_faces` (trimesh). Wer ein Netz im
            CAD-System hat, dreht es vorher mit
            `Druckkoordinatensystem.netz_hin`.
        winkel_grad: Der zulaessige Ueberhangwinkel, von der Senkrechten.

    Returns:
        Der Anteil zwischen 0 und 1.

    Raises:
        ValueError: bei einem Netz ohne Oberflaeche oder unbrauchbarem Winkel.
    """
    if not 0.0 <= winkel_grad < 90.0:
        raise ValueError(
            f"Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist {winkel_grad}."
        )
    normalen = np.asarray(netz.face_normals, dtype=np.float64)
    flaechen = np.asarray(netz.area_faces, dtype=np.float64)
    gesamt = float(flaechen.sum())
    if gesamt <= 0.0:
        raise ValueError(
            "Das Netz hat keine Oberfläche. Ohne sie lässt sich kein Stützbedarf bestimmen."
        )
    nach_unten = normalen[:, 2] < 0.0
    neigung = np.degrees(np.arcsin(np.clip(-normalen[:, 2], 0.0, 1.0)))
    # **Was auf dem Bett aufliegt, braucht keine Stuetze.** Es zeigt nach
    # unten und ist waagerecht, faellt also unter jedes Ueberhangkriterium --
    # ruht aber auf dem Druckbett. Ohne diese Zeile zaehlt dieselbe Flaeche
    # beim Stuetzbedarf als Nachteil und bei der Bettflaeche als Vorteil, und
    # die Rangfolge bestraft die Ausrichtung, die besser aufliegt. Gefunden an
    # der ersten echten Kurzrechnung: ein Quader bekam 22,2 Prozent
    # Stuetzbedarf in der Lage "flach" -- genau seine Bettflaeche.
    auf_dem_bett = (
        _liegt_auf_dem_bett(netz, bett_toleranz_mm)
        if hasattr(netz, "triangles") and np.asarray(netz.triangles).size
        else np.zeros(len(flaechen), dtype=bool)
    )
    ueberhaengend = nach_unten & (neigung > winkel_grad) & ~auf_dem_bett
    return float(flaechen[ueberhaengend].sum() / gesamt)


def bettflaeche_mm2(
    netz, toleranz_mm: float = BETT_TOLERANZ_MM, mindestnormale: float = BETT_NORMALE
) -> float:
    """Wie gross das Teil in dieser Lage auf dem Bett aufliegt.

    Das dritte Kriterium der Rangfolge -- und der seltenste: Es greift erst,
    wenn Zwischenschicht-Index und Stuetzbedarf beide nicht entschieden
    haben, etwa bei zwei gegenueberliegenden ebenen Seiten.

    Gezaehlt wird, was **unten** liegt und **waagerecht** ist. Beides ist
    noetig: Die Oberseite eines flachen Teils liegt auch tief, beruehrt das
    Bett aber nicht, und eine senkrechte Wand reicht bis ans Bett, liegt aber
    nicht darauf.

    Args:
        netz: Ein Dreiecksnetz **im Druckkoordinatensystem** mit `triangles`,
            `face_normals` und `area_faces` (trimesh).
        toleranz_mm: Wie weit ein Dreieck ueber der tiefsten Stelle liegen
            darf und noch als aufliegend gilt.
        mindestnormale: Wie waagerecht es sein muss (`-n_z` mindestens).

    Returns:
        Die aufliegende Flaeche in mm^2.
    """
    if np.asarray(netz.triangles).size == 0:
        return 0.0
    liegt_auf = _liegt_auf_dem_bett(netz, toleranz_mm, mindestnormale)
    return float(np.asarray(netz.area_faces, dtype=np.float64)[liegt_auf].sum())


# Konzept, M7-Vorgaben: "Je Kandidat drehen, mit doppelter Voxelgroesse
# voxelisieren [A]". Die Kurzrechnung soll kurz sein; ein Achtel der
# Elemente genuegt, um Ausrichtungen zu **vergleichen**, auch wenn es fuer
# einen Entwurf zu grob waere.
GROBFAKTOR = 2.0


def kurzrechnung(
    konfiguration,
    grobfaktor: float = GROBFAKTOR,
    verfahren: str = "automatisch",
    rueckmeldung=None,
) -> Ausrichtungsvorschlag:
    """Bewertet die vom Nutzer genannten Druckrichtungen und schlaegt eine vor.

    Konzept: "Der Nutzer traegt zuerst Kraefte und Lager ein und nennt
    mindestens zwei moegliche Druckrichtungen (ebene Bettflaechen). Das
    Programm waehlt nie eine Richtung, die der Nutzer nicht genannt hat; bei
    nur einer Richtung laeuft keine Kurzrechnung."

    **Einmal voxelisieren statt je Kandidat.** Die Referenzvoxelisierung
    deckt jede achsparallele Bettnormale ab; fuer sie ist der Weg ins
    Zielsystem eine reine Achsvertauschung. Am Testteil des Nutzers hat das
    zwei Lagen von 1937 auf 316 Sekunden gebracht (siehe
    `_voxelisiere_guenstig`). Bei einer schraegen Bettnormale faellt der
    Aufbau von selbst auf direktes Voxelisieren zurueck -- langsamer, aber
    richtig.

    **Die Warnung zur Voxelgroesse gehoert hier nicht her.** Mit doppelter
    Kante reisst die Faustregel "mindestens drei Elemente ueber die Dicke"
    fast sicher. Sie zielt auf den Entwurf -- duenne Stege, die zu steif
    herauskommen --, und hier wird kein Entwurf gerechnet, sondern der volle
    Bauraum einmal linear geloest. Die Warnung wird deshalb nicht
    weitergereicht.

    Args:
        konfiguration: Die gelesene Konfigurationsdatei.
        grobfaktor: Um wie viel groeber als die Entwurfsvoxel gerechnet wird.
        verfahren: Loeserwahl, wie bei `FEOperator.loese`.
        rueckmeldung: Wird je Kandidat mit seinem Namen gerufen -- fuer eine
            Fortschrittsanzeige, weil die Rechnung Sekunden bis Minuten
            dauert.

    Returns:
        Die Rangfolge samt Empfehlung.

    Raises:
        ValueError: bei weniger als zwei genannten Richtungen.
    """
    from dataclasses import replace

    from voxwerk.geometry_in.aufbau import baue_aufgabe, referenzvoxelisierung
    from voxwerk.geometry_in.laden import lade_geometrie

    flaechen = konfiguration.bettflaechen
    if len(flaechen) < MINDESTKANDIDATEN:
        raise ValueError(
            f"Die Kurzrechnung braucht mindestens zwei Druckrichtungen, genannt ist "
            f"{len(flaechen)}. Bei nur einer Richtung gibt es nichts zu vergleichen."
        )
    if grobfaktor <= 0.0 or not math.isfinite(grobfaktor):
        raise ValueError(f"Der Grobfaktor muss positiv sein, angegeben ist {grobfaktor}.")

    h_grob = konfiguration.voxelgroesse_mm * grobfaktor
    grob = replace(konfiguration, voxelgroesse_mm=h_grob)
    geometrie = lade_geometrie(
        konfiguration.bauraum_datei,
        einheit=konfiguration.bauraum_einheit,
        netzfeinheit_mm=h_grob / 2.0,
    )
    referenz = referenzvoxelisierung(geometrie.netz, h_grob)

    # Die Hinweise stehen schon in der Konfiguration (zur eingestellten Voxelkante) und kommen
    # beim Aufbau zur groben dazu; beide sind hier erwartet.
    gefordert = konfiguration.drucker.geforderter_mindestdurchmesser_mm
    erwartet = erwartete_warnungen(gefordert, h_grob) | erwartete_warnungen(
        gefordert, konfiguration.voxelgroesse_mm
    )
    befunde = []
    warnungen: list[str] = []
    nicht_aufgebaut: list[str] = []
    for flaeche in flaechen:
        if rueckmeldung is not None:
            rueckmeldung(flaeche.name)
        try:
            aufbau = baue_aufgabe(grob, bettflaeche=flaeche.name, referenz=referenz)
        except ValueError as fehler:
            # Manche Eingaben gelten nur in einer Lage nicht, etwa eine Symmetrieebene senkrecht
            # zur Druckrichtung bei aktivem Überhangfilter. Die übrigen Lagen werden bewertet;
            # wo keine gelingt, wird der erste Grund gemeldet.
            nicht_aufgebaut.append(f"{flaeche.name}: {fehler}")
            warnungen.append(f"{flaeche.name}: {NICHT_MOEGLICH} und wird nicht bewertet. {fehler}")
            continue
        # Aufbau und Aufgabe tragen teils dieselben Sätze; jeder nur einmal (27.11.2026: im
        # Dialog stand jede Warnung je Lage doppelt).
        warnungen.extend(
            f"{flaeche.name}: {w}"
            for w in dict.fromkeys((*aufbau.warnungen, *aufbau.aufgabe.warnungen))
            if w not in erwartet
        )
        fest = bewerte_festigkeit(aufbau.aufgabe, verfahren=verfahren)
        gedreht = aufbau.system.netz_hin(aufbau.geometrie.netz)
        befunde.append(
            Ausrichtungsbefund(
                name=flaeche.name,
                zwischenschicht=fest.zwischenschicht,
                anteil_ueber_schwelle=fest.anteil_ueber_schwelle,
                stuetzbedarf=stuetzbedarf(gedreht, konfiguration.drucker.ueberhangwinkel_grad),
                bettflaeche_mm2=bettflaeche_mm2(gedreht),
                bewertete_elemente=fest.bewertete_elemente,
            )
        )
    if len(befunde) < MINDESTKANDIDATEN:
        was = (
            "Keine der genannten Lagen lässt sich aufbauen"
            if not befunde
            else f"Nur eine der genannten Lagen lässt sich aufbauen ({befunde[0].name})"
        )
        raise ValueError(
            f"{was}, es gibt nichts zu vergleichen. Wähle die Lage ausdrücklich, oder ändere die "
            f"Eingaben. Erster Grund -- {nicht_aufgebaut[0]}"
        )
    return rangfolge(
        befunde, warnungen=warnungen, support_aktiv=konfiguration.drucker.support_aktiv
    )
