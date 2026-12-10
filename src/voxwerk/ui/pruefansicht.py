# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Pruefansicht vor dem Start.

Konzept, "Oberflaeche": "**Pruefansicht** vor dem Start (nur lesen) mit den
abgeleiteten Groessen, internen Konstanten und Warnungen; sie wird mit dem
Ergebnis gespeichert." Dazu, aus "Code-Architektur": "Interne
Programmkonstanten sind im Konzept dokumentiert und stehen im Bericht."

## Sie ist ein Bericht

Dieselben Bausteine (`Abschnitt`, `Zeile`) und derselbe HTML-Erzeuger wie der
Ergebnisbericht. Das folgt aus dem Konzept: Die Ansicht "wird mit dem
Ergebnis gespeichert", liegt also neben dem Bericht -- dann soll sie auch
aussehen wie er und sich mit demselben Aufruf schreiben lassen.

## Sie rechnet nichts

Jede Zahl hier folgt aus den Eingaben, ohne eine einzige Gleichung zu loesen:
Elementzahl und Freiheitsgrade zaehlt `planer.groessen`, die Zahl der
Matrixeinträge steht geschlossen da, die Massen folgen aus Volumen und
Dichte. Deshalb ist die Ansicht sofort da, auch bei einem grossen Bauteil --
und deshalb steht hier **keine Rechenzeit**, solange keine gemessene
uebergeben wird. Eine geratene Dauer waere genau die Art Zahl, die der Rest
dieses Programms vermeidet.

## Die Konstanten werden aufgezaehlt, nicht aufgelistet

Die Konstanten der Schleife kommen aus `dataclasses.fields(Konstanten)`.
Eine Liste von Hand waere beim naechsten Zuwachs unvollstaendig, und
niemandem fiele es auf -- eine fehlende Konstante sieht aus wie eine, die es
nicht gibt. Die Erklaerungen stehen daneben in `ERKLAERUNG`; fehlt dort
eine, meldet es ein Test.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import fields
from typing import TYPE_CHECKING

from voxwerk.config.lesen import vorgabenwarnungen
from voxwerk.core.problem import (
    EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER,
    STUETZMODI,
    VOXELTEILER,
    herkunft_mindestdicke,
    wirksamer_mindestdurchmesser,
)
from voxwerk.design.stufen import R_Z_FAKTOR, r_xy_der_aufgabe
from voxwerk.fem.loeser import GRENZE_DIREKT_NDOF
from voxwerk.manufacturing.ueberhang import anzeigewinkel, diagonaler_winkel, wirksamer_winkel
from voxwerk.optimize.planer import groessen, zahl_als_text
from voxwerk.optimize.schleife import Konstanten
from voxwerk.report.annahmen import annahmen_in_bericht
from voxwerk.report.bericht import Bericht, Zeile
from voxwerk.strength.auswertung import NACHBARLAGEN
from voxwerk.strength.bedingung import DAEMPFUNG, P_NORM
from voxwerk.strength.geglaettet import EPS_ANTEIL
from voxwerk.strength.pruefung import GRENZE, SCHWELLE
from voxwerk.strength.spannung import SPANNUNGSEXPONENT
from voxwerk.ui.eingabe import groesste_voxelgroesse_mm, massenbild
from voxwerk.ui.materialwerte import DATENQUALITAET, DICHTE_G_CM3
from voxwerk.ui.sprache import uebersetze

if TYPE_CHECKING:
    from voxwerk.core import Aufgabe
    from voxwerk.optimize.planer import Schaetzung

TITEL = "Prüfansicht"

# Was jede Konstante der Schleife bewirkt. Eine Zahl ohne Erklaerung ist eine
# Beruhigung und keine Auskunft.
ERKLAERUNG: dict[str, str] = {
    "max_iterationen": "feste Zahl der Iterationen; kein automatischer Konvergenzabbruch",
    "bewegungsgrenze": "wie weit eine Dichte je Iteration springen darf",
    "oc_daempfung": "nur für den OC-Optimierer aus M2; MMA nutzt ihn nicht",
    "x_min": "untere Schranke der Entwurfsvariablen; nicht dasselbe wie E_min",
    "x_max": "obere Schranke der Entwurfsvariablen",
    "strafexponent_start": "p zu Beginn; 1 heißt, Zwischendichten sind noch nicht bestraft",
    "strafexponent_ende": "p am Ende; 3 ist der übliche SIMP-Wert",
    "strafexponent_schritt": "um so viel steigt p je Stufe",
    "strafexponent_alle": "alle so viele Iterationen steigt p",
    "beta_start": "Schärfe der Projektion zu Beginn; 1 ist fast linear",
    "beta_ende": "Schärfe am Ende; höher heißt binärer, aber schlechter zu optimieren",
    "beta_faktor": "um diesen Faktor steigt beta je Stufe",
    "beta_alle": "alle so viele Iterationen steigt beta",
    "umschalt_strafexponent": "ab diesem p kann auf die reduziert robuste Formulierung b1n "
    "umgeschaltet werden",
    "umschalt_beta": "ab diesem beta kann auf b1n umgeschaltet werden",
    "umschalt_grauanteil": "umgeschaltet wird, sobald der Grauanteil der vorigen Iteration "
    "höchstens so groß ist [A]",
    "umschalt_zusammenhang": "Dichteschwelle, über der im erodierten Entwurf jede Last über "
    "Flächennachbarn an ein Lager anschließen muss; sonst wartet die Umschaltung auf b1n",
    "konvergenz_abbruch": "ob der Lauf vor der Obergrenze endet, wenn er auskonvergiert ist",
    "konvergenz_fenster": "über so viele Iterationen müssen die Schwellen eingehalten sein",
    "konvergenz_aenderung_rms": "mittlere Änderung der Entwurfsvariablen je Iteration darunter",
    "konvergenz_zielaenderung": "relative Änderung der Nachgiebigkeit je Iteration darunter",
    "umschalt_lose_anteil": "so viele Lastknoten (Anteil) dürfen im erodierten Entwurf ohne "
    "Material sein; ihre Last geht auf die übrigen, darüber wartet b1n",
    "eta_erodiert": "Projektionsschwelle des erodierten Entwurfs (c und Festigkeit nach b1n)",
    "eta_dilatiert": "Projektionsschwelle des dilatierten Entwurfs (Volumen nach b1n, ohne "
    "Überhangfilter)",
    "schranke_alle": "alle so viele Iterationen wird V*_dil nach Gl. 13 nachgeführt",
    "b1n_gedruckt_erodieren": "ob b1n das gedruckte Teil erodiert (erst Überhangfilter, dann "
    "Erosion); sonst erodiert und danach gefiltert, was am Fontblock den Lastweg riss",
    "stuetzgewicht": "Gewicht des geschätzten Stützbedarfs in der normierten Zielfunktion",
    "beta_adaptiv": "ob eine beta-Stufe nach der Umschaltung auf b1n früher endet, sobald "
    "der Entwurf in ihr zur Ruhe gekommen ist",
    "beta_adaptiv_mindestens": "so viele Iterationen läuft jede beta-Stufe mindestens",
    "beta_adaptiv_fenster": "über so viele Iterationen muss die Stufe ruhig sein",
    "beta_adaptiv_rms": "mittlere Änderung der Entwurfsvariablen je Iteration darunter",
    "beta_adaptiv_zielaenderung": "relative Änderung der Nachgiebigkeit je Iteration darunter",
}

# Konstanten ausserhalb der Schleife, die ein Ergebnis veraendern.
WEITERE: tuple[tuple[str, str, str], ...] = (
    (
        "P_NORM",
        str(P_NORM),
        "Exponent der P-Norm, mit der die Spannungen je Lastfall zu einer Zahl "
        "zusammengefasst werden; höher heißt näher am Maximum",
    ),
    (
        "DAEMPFUNG",
        f"{DAEMPFUNG:g}",
        "Dämpfung der adaptiven Normierung c_k nach Le et al. (2010)",
    ),
    (
        "SPANNUNGSEXPONENT",
        f"{SPANNUNGSEXPONENT:g}",
        "q in sigma = rho^q * C0 * B * u; entspannt die Spannung in grauen Gebieten",
    ),
    (
        "EPS_ANTEIL",
        f"{EPS_ANTEIL:g}",
        "Glättung der Versagensmoden, als Anteil der jeweiligen Festigkeit",
    ),
    (
        "NACHBARLAGEN",
        str(NACHBARLAGEN),
        "so viele Elementlagen um Lager und Last werden von der Festigkeitsprüfung "
        "ausgenommen; dort ist die Spannungsspitze eine Folge der Modellierung",
    ),
    (
        "GRENZE",
        f"{GRENZE:g}",
        "Zulässige Auslastung. Ein höherer Wert überschreitet die Festigkeitsgrenze.",
    ),
    (
        "SCHWELLE",
        f"{SCHWELLE:g}",
        "ab dieser Auslastung zählt ein Element als hoch belastet",
    ),
    (
        "R_Z_FAKTOR",
        f"{R_Z_FAKTOR:g}",
        "R_z = R_Z_FAKTOR * Schichthöhe, der Filterradius in Baurichtung",
    ),
    (
        "GRENZE_DIREKT_NDOF",
        zahl_als_text(GRENZE_DIREKT_NDOF),
        "bis so vielen Freiheitsgraden rechnet der direkte Löser, darüber AMG",
    ),
)


def pruefansicht(
    aufgabe: Aufgabe,
    *,
    warnungen: Sequence[str] = (),
    konstanten: Konstanten | None = None,
    schaetzung: Schaetzung | None = None,
) -> Bericht:
    """Baut die Pruefansicht als Bericht.

    Args:
        aufgabe: Die fertig aufgebaute Aufgabe.
        warnungen: Was beim Aufbau aufgefallen ist (`baue_aufgabe`); die
            Hinweise zu Drucker und Voxelgroesse kommen von selbst dazu.
        konstanten: Die Konstanten der Schleife; ohne Angabe die
            voreingestellten.
        schaetzung: Eine **gemessene** Zeitschaetzung aus `optimize/planer.py`.
            Ohne sie bleibt die Zeile bei der Auskunft, woher die Zeit kommt --
            geraten wird hier nichts.
    """
    k = konstanten if konstanten is not None else Konstanten()
    g = groessen(aufgabe)
    bericht = Bericht(titel=f"{TITEL} -- vor dem Lauf")

    _aufgabe_in_bericht(bericht, aufgabe, g)
    _werkstoff_in_bericht(bericht, aufgabe)
    _massen_in_bericht(bericht, aufgabe)
    if not aufgabe.drucker.isotrop:  # kein Druckverfahren: weder Fertigungsregeln noch Filter
        _fertigung_in_bericht(bericht, aufgabe)
    _zeit_in_bericht(bericht, schaetzung)
    # **Vor dem Lauf, nicht erst danach.** Eine Annahme, die man vorher
    # kennt, kann eine Entscheidung aendern; dieselbe Annahme hinterher
    # erklaert nur noch.
    annahmen_in_bericht(bericht, isotrop=aufgabe.drucker.isotrop)
    _konstanten_in_bericht(bericht, k)

    # **Jede Warnung nur einmal.** Das Fenster uebergibt
    # `aufbau.warnungen`, und das **ist** `aufgabe.warnungen` -- jede
    # Warnung stand dadurch zweimal in der Pruefansicht. Wer sie liest,
    # haelt zwei gleichlautende Zeilen fuer zwei Befunde. Entdoppelt wird
    # hier und nicht beim Aufrufer: Welche Listen sich ueberschneiden,
    # weiss der Aufrufer nicht besser als diese Stelle.
    gesehen: set[str] = set()
    for warnung in (
        *warnungen,
        *vorgabenwarnungen(aufgabe.drucker, aufgabe.gitter.h_mm, ()),
        *aufgabe.warnungen,
        *(schaetzung.warnungen if schaetzung is not None else ()),
    ):
        if warnung not in gesehen:
            gesehen.add(warnung)
            bericht.warnungen.append(warnung)
    return bericht


def _aufgabe_in_bericht(bericht: Bericht, aufgabe: Aufgabe, g) -> None:
    a = bericht.abschnitt("Aufgabe und Gitter")
    a.hinweis = (
        "Alles hier folgt aus den Eingaben. Es wurde **nichts gerechnet** -- kein "
        "Gleichungssystem aufgestellt und keines gelöst."
    )
    gitter = aufgabe.gitter
    z = aufgabe.zonen
    a.zeilen.extend(
        [
            Zeile(
                "Gitter",
                f"{gitter.nelx} x {gitter.nely} x {gitter.nelz}",
                f"{uebersetze('Voxelkante')} {gitter.h_mm:.3g} mm",
            ),
            Zeile("Elemente", zahl_als_text(g.elemente), "das ganze Gitter"),
            Zeile(
                "davon Entwurfsvariablen",
                zahl_als_text(g.aktive_elemente),
                "geschützte und leere Zonen sind keine Variablen",
            ),
            Zeile("geschützte Elemente", zahl_als_text(int(z.fest.sum())), "bleiben voll"),
            Zeile("leere Elemente", zahl_als_text(int(z.leer.sum())), "bleiben leer"),
            Zeile(
                "Freiheitsgrade",
                zahl_als_text(g.freiheitsgrade),
                f"{uebersetze('davon frei')}: {zahl_als_text(g.freie_freiheitsgrade)}",
            ),
            Zeile(
                "Matrixeinträge",
                zahl_als_text(g.matrixeintraege),
                f"{g.matrixspeicher_mb:.1f} MB {uebersetze('allein für die Systemmatrix')}",
            ),
            Zeile("Lastfälle", str(g.lastfaelle), "je Lastfall eine Lösung je Iteration"),
        ]
    )


def _werkstoff_in_bericht(bericht: Bericht, aufgabe: Aufgabe) -> None:
    """Konzept, "Sicherheitsfaktor": Er "wird in der Pruefansicht und im
    Bericht ausgewiesen".

    Und mit ihm das uebrige Profil. Wer den Bericht in einem halben Jahr
    liest, muss wissen, **womit** gerechnet wurde -- die Profildatei kann
    sich bis dahin geaendert haben, der Bericht nicht. Dass eine
    Festigkeit aus einem Datenblatt stammt und nicht aus einem Versuch,
    aendert, wie weit man dem Ergebnis trauen darf; deshalb stehen
    Datenqualität und Probenprofil dabei.
    """
    m = aufgabe.material
    a = bericht.abschnitt("Werkstoff")
    stufe = uebersetze(DATENQUALITAET.get(m.datenqualitaet, "unbekannt"))
    a.zeilen.extend(
        [
            Zeile("Werkstoff", m.name, "aus dem Materialprofil"),
            Zeile(
                "Sicherheitsfaktor",
                f"{m.sicherheitsfaktor:g}",
                "die zulässige Spannung ist die Festigkeit geteilt durch diesen Wert",
            ),
            Zeile(
                "Datenqualität",
                f"{m.datenqualitaet} -- {stufe}",
                "wie weit den Kennwerten zu trauen ist",
            ),
            Zeile(
                "Probenprofil",
                m.probenprofil.strip() or "nicht angegeben",
                "wie die Proben gedruckt wurden, aus denen die Kennwerte stammen",
            ),
            Zeile(
                "Angenommene Werte",
                ", ".join(m.angenommen) if m.angenommen else uebersetze("keine"),
                uebersetze(
                    "aus den Datenblattwerten geschätzt, nicht gemessen; damit ist das "
                    "Ergebnis eine Entwurfsrechnung ohne messtechnisch abgesicherten "
                    "Festigkeitsnachweis"
                )
                if m.angenommen
                else uebersetze("alle Werkstoffwerte sind gegeben (Datenblatt oder Messung)"),
            ),
            Zeile(
                "Dichte",
                f"{m.dichte_t_mm3 * DICHTE_G_CM3:.4g} g/cm^3",
                "für die Massenrechnung",
            ),
            Zeile(
                "E1 / E3",
                f"{m.steifigkeit.E1_MPa:.4g} / {m.steifigkeit.E3_MPa:.4g} MPa",
                "in der Schichtebene / quer zu den Schichten",
            ),
            Zeile(
                "G13, nu12, nu13",
                f"{m.steifigkeit.G13_MPa:.4g} MPa, {m.steifigkeit.nu12:g}, {m.steifigkeit.nu13:g}",
                "Schubmodul und Querdehnzahlen",
            ),
            Zeile(
                "Xt / Xc (eben)",
                f"{m.festigkeit.Xt_MPa:.4g} / {m.festigkeit.Xc_MPa:.4g} MPa",
                "Zug und Druck in der Schichtebene",
            ),
            Zeile(
                "Zt / Zc (quer)",
                f"{m.festigkeit.Zt_MPa:.4g} / {m.festigkeit.Zc_MPa:.4g} MPa",
                "Zug und Druck quer zu den Schichten -- meist die schwache Richtung",
            ),
            Zeile(
                "S (Zwischenschichtschub)",
                f"{m.festigkeit.S_MPa:.4g} MPa",
                "häufig die führende Versagensmode",
            ),
            Zeile(
                "Streuung Zt / S / G13",
                f"{m.streuung.Zt:+.0%} / {m.streuung.S:+.0%} / {m.streuung.G13:+.0%}",
                "daraus folgen niedriger und hoher Materialwert der Auslastung",
            ),
        ]
    )


def _massen_in_bericht(bericht: Bericht, aufgabe: Aufgabe) -> None:
    a = bericht.abschnitt("Massen")
    a.hinweis = (
        "Die Gewichtsreduktion bezieht sich auf den **Entwurfsraum ohne die "
        "geschützten Bereiche**. Gefertigt wird mehr: Die geschützten Zonen bleiben "
        "stehen."
    )
    b = massenbild(
        aufgabe.entwurfsraum_masse_t(),
        aufgabe.geschuetzte_masse_t(),
        aufgabe.ziel.gewichtsreduktion_prozent,
    )
    herkunft = (
        "wie eingegeben"
        if aufgabe.ziel.herkunft == "prozent"
        else f"umgerechnet aus der Angabe in {aufgabe.ziel.herkunft}"
    )
    a.zeilen.extend(
        [
            Zeile("Gewichtsreduktion", f"{b.reduktion_prozent:.3g} %", herkunft),
            Zeile(
                "Ausgangsmasse (Entwurfsraum)",
                f"{b.entwurfsraum_g:.3f} g",
                "vollständig gefüllt, ohne die geschützten Bereiche",
            ),
            Zeile("geschützte Masse", f"{b.geschuetzt_g:.3f} g", "nicht reduzierbar"),
            Zeile(
                "Zielmasse (Entwurfsraum)",
                f"{b.ziel_entwurfsraum_g:.3f} g",
                "nach der Reduktion",
            ),
            Zeile(
                "erwartete Bauteilmasse",
                f"{b.bauteil_g:.3f} g",
                "Zielmasse plus geschützte Masse -- das kommt auf die Waage",
            ),
        ]
    )


def _fertigung_in_bericht(bericht: Bericht, aufgabe: Aufgabe) -> None:
    a = bericht.abschnitt("Fertigung und Filter")
    d = aufgabe.drucker
    wirksam = wirksamer_mindestdurchmesser(d.geforderter_mindestdurchmesser_mm, aufgabe.gitter.h_mm)
    r_xy = r_xy_der_aufgabe(d, aufgabe.gitter.h_mm)
    a.zeilen.extend(
        [
            Zeile("Stützmodus", STUETZMODI[d.stuetzmodus_wirksam]),
            Zeile("Schichthöhe", f"{d.schichthoehe_mm:.3g} mm", "geht in R_z ein"),
            Zeile(
                "Überhangwinkel",
                f"{anzeigewinkel(d.ueberhangwinkel_grad):.3g} {uebersetze('Grad')}"
                if d.ueberhangfilter_aktiv
                else "aus (Support)",
                "von der Waagerechten gemessen wie in Bambu Studio, OrcaSlicer und PrusaSlicer: "
                "flachere Unterseiten gelten als Überhang; 0 = aus, 90 = nur senkrechte Wände"
                if d.ueberhangfilter_aktiv
                else "Support aus: Der Überhangfilter entfällt, Überhänge sind erlaubt",
            ),
            *(
                [
                    Zeile(
                        "Wirksamer Überhangwinkel",
                        f"axial {anzeigewinkel(wirksamer_winkel(d.ueberhangwinkel_grad)):.1f}, "
                        f"diagonal {anzeigewinkel(diagonaler_winkel(d.ueberhangwinkel_grad)):.1f} "
                        f"{uebersetze('Grad')}",
                        "auf dem Voxelraster (Stütze über mehrere Schichten); "
                        "diagonale Wände müssen steiler stehen",
                    )
                ]
                if d.ueberhangfilter_aktiv and d.ueberhangwinkel_grad < 90.0
                else []
            ),
            Zeile(
                "Brückenlänge",
                f"{d.bruecken_laenge_mm:.3g} mm"
                if d.bruecke_aktiv and d.ueberhangfilter_aktiv
                else "aus"
                if not d.bruecke_aktiv
                else f"{d.bruecken_laenge_mm:.3g} mm (ohne Wirkung)",
                "Gilt für die Brückenprüfung am Netz; 0 heißt: keine Brücken erlaubt"
                if d.bruecke_aktiv
                else "Brücke aus: Die Prüfung am Netz lässt keine Brücke zu",
            ),
            *_mindestdicke_zeilen(d, wirksam, aufgabe.gitter.h_mm),
            Zeile(
                "Filterradius R_xy",
                f"{r_xy:.3g} mm",
                "1,7 * wirksamer Mindestdurchmesser, damit auch Wände ihn einhalten",
            ),
            Zeile(
                "Filterradius R_z",
                f"{R_Z_FAKTOR * d.schichthoehe_mm:.3g} mm",
                f"{R_Z_FAKTOR:g} * {uebersetze('Schichthöhe')}",
            ),
            *(
                [
                    Zeile(
                        "größte sinnvolle Voxelgröße",
                        f"{groesste_voxelgroesse_mm(wirksam.d_druck):.3g} mm",
                        f"d_min / {EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER:g} "
                        f"({uebersetze('empfohlen')}); "
                        f"{uebersetze('eingestellt sind')} {aufgabe.gitter.h_mm:.3g} mm",
                    )
                ]
                if wirksam.d_druck is not None
                else []
            ),
        ]
    )


def _mindestdicke_zeilen(d, wirksam, h_mm: float) -> list[Zeile]:
    """Die Zeilen zur Mindestdicke; bei Haken aus nur die Rechenuntergrenze, die dann gilt."""
    rechenzeile = Zeile(
        "Rechenuntergrenze d_rechnen",
        f"{wirksam.d_rechnen:.3g} mm",
        f"{VOXELTEILER:g} * Voxelkante {h_mm:.3g} mm (Faustregel [A])",
    )
    if wirksam.d_druck is None:
        return [
            Zeile(
                "Mindestdicke Druck d_druck",
                "aus",
                "Haken Mindestdicke aus: keine Forderung, Messung und Hinweise entfallen",
            ),
            rechenzeile,
            Zeile(
                "wirksamer Mindestdurchmesser",
                f"{wirksam.wert:.3g} mm",
                "ohne Forderung gilt die Rechenuntergrenze (kleinste Größe, die das Gitter trägt)",
            ),
        ]
    return [
        Zeile(
            "Mindestdicke Druck d_druck",
            f"{wirksam.d_druck:.3g} mm",
            herkunft_mindestdicke(d.wandzahl, d.wandbreite_mm)
            + "; Wandzahl und Wandbreite oder direkt, genau eine Quelle",
        ),
        rechenzeile,
        Zeile(
            "wirksamer Mindestdurchmesser",
            f"{wirksam.wert:.3g} mm",
            "der größere von beiden gilt; "
            + (
                "die Rechenuntergrenze bindet"
                if wirksam.bindet == "rechnen"
                else "die Druckbarkeit bindet"
            ),
        ),
    ]


def _zeit_in_bericht(bericht: Bericht, schaetzung) -> None:
    from voxwerk.optimize.planer import dauer_als_text

    a = bericht.abschnitt("Rechenaufwand")
    if schaetzung is None:
        a.hinweis = (
            "Hier steht **keine** geschätzte Dauer. Sie lässt sich nicht ausrechnen, "
            "nur messen -- und die Messung kostet ein paar Iterationen. Der Lauf selbst "
            "rechnet seine Restzeit ab der vierten Iteration hoch und führt sie nach."
        )
        a.zeilen.append(
            Zeile(
                "Rechenzeit",
                "wird im Lauf gemessen",
                "ab der vierten Iteration, danach alle 25 nachgeführt",
            )
        )
        return
    a.zeilen.extend(
        [
            Zeile(
                "Rechenzeit je Iteration",
                f"{schaetzung.sekunden_je_iteration:.3g} s",
                "gemessen auf diesem Rechner",
            ),
            Zeile(
                "Rechenzeit gesamt",
                dauer_als_text(schaetzung.sekunden_gesamt),
                f"{uebersetze('bei')} {schaetzung.iterationen} {uebersetze('Iterationen')}",
            ),
            Zeile(
                "Speicher (Löser)",
                f"{schaetzung.speicher_mb:.1f} MB",
                "gezählte Felder des Lösers, nicht der ganze Prozess",
            ),
        ]
    )


def _konstanten_in_bericht(bericht: Bericht, k: Konstanten) -> None:
    a = bericht.abschnitt("Interne Konstanten")
    a.hinweis = (
        'Konzept: "Interne Programmkonstanten sind im Konzept dokumentiert und stehen '
        'im Bericht." Wer eine davon ändert, ändert das Ergebnis.'
    )
    for feld in fields(Konstanten):
        wert = getattr(k, feld.name)
        a.zeilen.append(
            Zeile(
                feld.name,
                f"{wert:g}" if isinstance(wert, float) else str(wert),
                ERKLAERUNG.get(feld.name, ""),
            )
        )
    for name, wert, erklaerung in WEITERE:
        a.zeilen.append(Zeile(name, wert, erklaerung))
