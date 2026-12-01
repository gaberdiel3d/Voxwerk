# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Vom Dichtefeld zum fertigen Bauteil -- die Nachbearbeitung des Konzepts.

Das Konzept schreibt sie wörtlich vor (Abschnitt "Nachbearbeitung"):

> Schwelle per Bisektion so, dass das Netzvolumen dem Zielvolumen plus
> dem Voxelvolumen der geschützten Zonen entspricht [...] Boolean mit
> dem CAD: Ergebnis = (Netz ∪ (CAD-Körper ∩ geschützte Bereiche)) ∩
> CAD-Körper; so bleiben Bohrungen, Aussparungen und Außenkanten exakt,
> **Masse aus dem fertigen Netz**.

**Gebaut war das alles, nur nicht verbunden.** `schwelle_fuer_volumen`
und `setze_cad_wieder_ein` standen mit Tests da, und der Lauf nahm
trotzdem die feste Schwelle 0,5 und schrieb das ungeschnittene Netz.
Aufgefallen ist es bei einer Durchsicht von außen am 24.10.2026.

## Warum das mehr ist als Formtreue

Ohne Schwellenkorrektur trifft das **Voxelmodell** die Zielmasse und das
**STL** irgendetwas daneben -- der Bericht sagte "Ziel erreicht" über
eine andere Geometrie als die, die gedruckt wird. Ohne Boolean weicht
eine Bohrung im STL von der Bohrung im CAD ab, weil Marching Cubes und
Glättung sie rund schleifen.

## Was hier **nicht** abbricht

Jeder der beiden Schritte kann scheitern: Das Zielvolumen kann
unerreichbar sein, und für den Boolean braucht es eine boolesche
Maschine. Beides darf einen fertigen Lauf nicht wegwerfen -- nach einer
halben Stunde Rechnung ist ein Abbruch die schlechteste Antwort. Es
gibt dann das Netz des jeweils vorigen Schritts **und eine Warnung**,
die im Bericht steht.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from voxwerk.core import Aufgabe
from voxwerk.postprocess.boolean import BooleanFehlt, ist_dicht_nach_stl, setze_cad_wieder_ein
from voxwerk.postprocess.netz import (
    FELDGLAETTUNG_VOXEL,
    GLAETTUNGSSCHRITTE,
    KRUEMEL_VOXEL,
    SCHWELLE,
    entferne_nahtreste,
    entferne_splitter,
    fuelle_geschlossene_hohlraeume,
    glaette_feld,
    schwelle_fuer_volumen,
    zu_netz,
)
from voxwerk.postprocess.streben import Strebenbefund, verbinde_startinseln


@dataclass(frozen=True)
class Fertigstellung:
    """Das fertige Netz und wie es entstanden ist."""

    netz: object
    schwelle: float
    zielvolumen_mm3: float
    netzvolumen_mm3: float
    bisektion: bool
    """Ob die Schwelle auf das Zielvolumen gesucht wurde."""

    boolean: bool
    """Ob die CAD-Geometrie wieder eingesetzt wurde."""

    warnungen: tuple[str, ...] = field(default_factory=tuple)

    netz_optimiert: object = None
    """Das Netz **vor** dem Einsetzen der CAD-Geometrie (Ansicht „optimierter
    Körper"); dasselbe Objekt wie `netz`, wenn der Boolean nicht lief."""

    strebenbefund: Strebenbefund | None = None
    """Streben unter Startinseln (`postprocess/streben.py`); `None`, wenn keine Streben verlangt
    waren (Modus „unbeschränkt“, isotrop, Überhangwinkel 90 Grad)."""

    strebenvolumen_mm3: float = 0.0
    """Um so viel wuchs das fertige Netz durch die Streben; Mehrmasse gegen das Ziel."""

    feld: np.ndarray | None = None
    """Das Dichtefeld, aus dem das Netz bei `schwelle` entstand (geglättet, Hohlräume gefüllt),
    Form (nel,). **Wer die Schwelle benutzt, nimmt dieses Feld** (Festigkeitsprüfung,
    Spannungsbild, Abdeckung): Am rohen Feld wichen am Fontblock 5,2 % der Elemente ab
    (Durchsicht 28.11.2026)."""

    def masse_t(self, aufgabe: Aufgabe) -> float:
        """Die Masse **des fertigen Netzes**, wie das Konzept sie verlangt."""
        return aufgabe.material.masse_t(self.netzvolumen_mm3)


def zielvolumen_mm3(aufgabe: Aufgabe) -> float:
    """Was das fertige Netz an Volumen haben soll.

    Konzept: "dem Zielvolumen plus dem Voxelvolumen der geschützten
    Zonen". Die Zielmasse gilt nur für den Entwurfsraum; die geschützten
    Zonen stehen ohnehin und kommen dazu.
    """
    aus_der_masse = aufgabe.zielmasse_t() / aufgabe.material.dichte_t_mm3
    geschuetzt = int(np.count_nonzero(aufgabe.zonen.fest)) * aufgabe.gitter.elementvolumen_mm3
    return float(aus_der_masse + geschuetzt)


def zonennetz(aufgabe: Aufgabe, dichte: np.ndarray):
    """Die geschützten Zonen als Körper -- oder None, wenn es keine gibt.

    Für den Vereinigungsschritt des Konzepts. **Ungeglättet**: Dieser
    Teil soll nicht schrumpfen, er ist der, der genau stehen bleiben
    soll.
    """
    if not np.any(aufgabe.zonen.fest):
        return None
    feld = np.where(aufgabe.zonen.fest, 1.0, 0.0)
    return zu_netz(feld, aufgabe.gitter, SCHWELLE, glaettungsschritte=0)


HOHLRAUM_DURCHGAENGE = 3
"""Höchstzahl der Runden aus Schwellensuche und Hohlraumfüllung in `fertiges_netz`."""


def warnung_undicht() -> str:
    """Der Satz, wenn das Netz nach dem CAD-Boolean nicht dicht ist und kein Versatz half."""
    return (
        "Das Netz nach dem Einsetzen der CAD-Geometrie ist nicht wasserdicht (mindestens eine "
        "Kante gehört zu mehr als zwei Dreiecken). Der Nachweis am Netz kann damit nicht "
        "rechnen; ein Slicer meldet dort meist einen Fehler. Eine andere Voxelkante oder "
        "Glättung ändert die Lage der Kanten."
    )


def _splittersatz(anzahl: int, volumen_mm3: float, rest_mm3: float, grenze_mm3: float) -> str:
    """Die Warnung, wenn lose Splitter oder lose Körper ohne Anker aus dem Netz genommen wurden."""
    return (
        f"{anzahl} lose Splitter oder Körper wurden aus dem Netz entfernt (unter {grenze_mm3:.3g} "
        "mm^3, vier Voxelvolumina, oder ohne Lager, Last oder geschützte Zone), zusammen "
        f"{volumen_mm3:.3g} mm^3 von {rest_mm3:.6g} mm^3 "
        f"({100.0 * volumen_mm3 / max(rest_mm3, 1e-300):.3g} %). Sie hingen nirgends am Bauteil "
        "und trugen nichts; meist ist eine sehr dünne Rippe beim Glätten zerrissen."
    )


def anker_der_aufgabe(aufgabe) -> np.ndarray:
    """Punkte, an denen ein Körper etwas trägt: Lager-, Feder- und Lastknoten, geschützte Zonen.

    Ein loser Körper ohne einen davon ist mit nichts verbunden (`netz.entferne_splitter`).
    Volumenlasten (Schwerkraft, Fliehkraft) zählen nicht: Sie greifen überall an.
    """
    g = aufgabe.gitter
    knoten = g.knotenkoordinaten()
    dofs = [np.asarray(aufgabe.gesperrte_dofs), np.asarray(aufgabe.feder_dofs)]
    for fall in aufgabe.lastfaelle:
        kraft = fall.kraft_N if fall.einleitung_N is None else fall.einleitung_N
        dofs.append(np.flatnonzero(np.asarray(kraft) != 0.0))
    nummern = np.unique(np.concatenate([d.astype(np.int64) for d in dofs]) // 3)
    return np.vstack([knoten[nummern], g.elementmittelpunkte()[aufgabe.zonen.fest]])


def _netz_bei(dichte, aufgabe, schwelle, cad_netz, zonen_exakt, glaettungsschritte, sag):
    """Netz, Splitter, CAD-Einsetzen und Nahtreste bei einer Schwelle.

    Returns:
        ``(netz_optimiert, netz, boolean, warnungen)``: das Netz vor und nach dem Einsetzen der
        CAD-Geometrie, ob sie eingesetzt wurde, und die Warnungen dieser Schritte.
    """
    warnungen: list[str] = []
    netz = zu_netz(dichte, aufgabe.gitter, schwelle, glaettungsschritte)
    grenze = KRUEMEL_VOXEL * aufgabe.gitter.elementvolumen_mm3
    anker = anker_der_aufgabe(aufgabe)
    reichweite = aufgabe.gitter.h_mm
    netz, weg, weg_mm3 = entferne_splitter(netz, grenze, anker, reichweite)
    if weg:
        warnungen.append(_splittersatz(weg, weg_mm3, netz.volume, grenze))
        sag(f"  {warnungen[-1]}")
    netz_optimiert = netz

    boolean = False
    if cad_netz is None:
        warnungen.append(
            "Die CAD-Geometrie wurde nicht wieder eingesetzt; Bohrungen und Außenkanten "
            "stammen aus dem geglätteten Voxelmodell und können von den CAD-Maßen "
            "abweichen."
        )
    else:
        try:
            if zonen_exakt is not None:
                netz = setze_cad_wieder_ein(
                    netz,
                    cad_netz,
                    zonen_exakt[0],
                    ausgespart=zonen_exakt[1],
                    geschuetzt_zugeschnitten=True,
                )
            else:
                netz = setze_cad_wieder_ein(netz, cad_netz, zonennetz(aufgabe, dichte))
            boolean = True
            netz, weg2, weg2_mm3 = entferne_splitter(netz, grenze, anker, reichweite)
            if weg2:
                warnungen.append(_splittersatz(weg2, weg2_mm3, netz.volume, grenze))
            # Flache Hohlräume ohne Dicke, wo zwei exakte Zonen aneinanderstoßen (Bohrung und
            # Senkung): ein Rest des Booleans, kein Hohlraum (`entferne_nahtreste`).
            netz, naehte = entferne_nahtreste(netz)
            if naehte:
                sag(f"  {naehte} Nahtrest(e) ohne Dicke aus dem Wiedereinsetzen entfernt")
            sag(f"  CAD-Geometrie eingesetzt, Netzvolumen {netz.volume:.1f} mm^3")
            if not ist_dicht_nach_stl(netz):
                warnungen.append(warnung_undicht())
                sag(f"  ACHTUNG: {warnung_undicht()}")
        except (BooleanFehlt, ValueError) as fehler:
            warnungen.append(
                f"Die CAD-Geometrie ließ sich nicht wieder einsetzen; das STL stammt aus "
                f"dem geglätteten Voxelmodell, Bohrungen und Außenkanten können "
                f"abweichen. Grund: {fehler}"
            )
            sag(f"  CAD-Boolean gescheitert: {fehler}")
    return netz_optimiert, netz, boolean, warnungen


def strebensaetze(befund: Strebenbefund, volumen_mm3: float, ziel_mm3: float) -> list[str]:
    """Die Sätze für Bericht und Meldungen: Streben, und Inseln für eine Stütze im Slicer."""
    saetze: list[str] = []
    if befund.streben:
        laengen = [s.laenge_mm for s in befund.streben]
        saetze.append(
            f"{len(befund.streben)} Startinseln mit Material darunter verbunden (Streben "
            f"{min(laengen):.1f} bis {max(laengen):.1f} mm lang, zusammen {volumen_mm3:.0f} mm^3, "
            f"{100.0 * volumen_mm3 / ziel_mm3:+.2f} % gegen das Zielvolumen)."
        )
    if befund.fuer_den_slicer:
        saetze.append(
            f"{befund.fuer_den_slicer} Startinseln ohne Material darunter (oder mit einem leeren "
            "Bereich im Weg) brauchen eine Stütze im Slicer."
        )
    return saetze


VOLUMEN_TOLERANZ = 1e-3
"""So genau soll das **fertige** Netz das Zielvolumen treffen (0,1 %); das Konzept verlangt 0,3 %
(Tests, M3). Darüber wird die Schwelle nachgestellt (`fertiges_netz`)."""

NACHSTELLRUNDEN = 3
"""Höchstzahl der Nachstellrunden nach dem Einsetzen der CAD-Geometrie."""


def fertiges_netz(
    dichte: np.ndarray,
    aufgabe: Aufgabe,
    cad_netz=None,
    *,
    glaettungsschritte: int = GLAETTUNGSSCHRITTE,
    feldglaettung_voxel: float = FELDGLAETTUNG_VOXEL,
    zonen_exakt=None,
    streben: tuple[float, float] | None = None,
    melde=None,
) -> Fertigstellung:
    """Dichtefeld -> Schwellenkorrektur -> Netz -> CAD-Boolean.

    Args:
        dichte: Das Dichtefeld des Laufs.
        aufgabe: Für Zielmasse, geschützte Zonen und Werkstoff.
        cad_netz: Der CAD-Körper **im Druckkoordinatensystem**. Ohne ihn
            entfällt der Boolean -- dann ist das Ergebnis das geglättete
            Netz, und eine Warnung sagt es.
        glaettungsschritte: Durchgereicht an `zu_netz`.
        feldglaettung_voxel: Breite des Gauß-Filters auf dem Dichtefeld, bevor Schwelle,
            Hohlraumfüllung und Netz daran entstehen (`netz.glaette_feld`).
        zonen_exakt: ``(geschuetzt, ausgespart)`` aus
            `cad_koerper.zonen_fuer_netz` -- die geschuetzten Bereiche als exakte
            Koerper aus dem STEP. Ohne Angabe werden die Voxelzonen eingesetzt.
        streben: ``(Überhangwinkel in Grad, Mindestdicke in mm)``: Startinseln nach dem
            Volumenabgleich mit Material darunter verbinden (`streben.verbinde_startinseln`).
            `None`: keine Streben.
        melde: Für Zwischenstände; `None` schweigt.

    Returns:
        Das Netz und was unterwegs geschehen ist.
    """
    sag = melde if melde is not None else (lambda _text: None)
    warnungen: list[str] = []

    ziel = zielvolumen_mm3(aufgabe)
    # **Einmal vorn glätten**, damit Schwelle, Hohlraumfüllung und Netz dasselbe Feld sehen.
    dichte = glaette_feld(
        dichte, aufgabe.gitter, feldglaettung_voxel, auflage=not aufgabe.drucker.isotrop
    )
    schwelle = SCHWELLE
    bisektion = False
    gefuellt_gesamt = 0
    # **Geschlossene Hohlräume werden gefüllt, bevor das Netz entsteht.** Sie hängen an der
    # Schwelle, und die Schwellensuche ändert sie; also abwechselnd Schwelle suchen und füllen,
    # bis nichts mehr zu füllen ist (höchstens `HOHLRAUM_DURCHGAENGE` Runden).
    for _ in range(HOHLRAUM_DURCHGAENGE):
        try:
            schwelle = schwelle_fuer_volumen(
                dichte, aufgabe.gitter, ziel, glaettungsschritte=glaettungsschritte
            )
            bisektion = True
        except ValueError as fehler:
            schwelle, bisektion = SCHWELLE, False
            grund = fehler
        dichte, gefuellt = fuelle_geschlossene_hohlraeume(
            dichte, aufgabe.gitter, aufgabe.zonen.leer, schwelle
        )
        gefuellt_gesamt += gefuellt
        if not gefuellt:
            break
    if bisektion:
        sag(f"  Schwelle {schwelle:.4f} für {ziel:.1f} mm^3 Zielvolumen")
    else:
        warnungen.append(
            f"Die Schwelle ließ sich nicht auf das Zielvolumen einstellen; gerechnet "
            f"wurde mit {SCHWELLE:g}. Die Masse des Netzes weicht deshalb von der "
            f"Zielmasse ab. Grund: {grund}"
        )
        sag(f"  Schwellenkorrektur gescheitert, weiter mit {SCHWELLE:g}: {grund}")
    netz_optimiert, netz, boolean, netzwarnungen = _netz_bei(
        dichte, aufgabe, schwelle, cad_netz, zonen_exakt, glaettungsschritte, sag
    )

    # **Nachstellen auf das fertige Netz** (27.11.2026). Die Schwelle trifft das Ziel mit dem
    # geglätteten Netz; das Einsetzen der CAD-Geometrie schneidet danach den Überstand über die
    # CAD-Hülle ab und setzt die exakten Zonen ein. Gemessen an Test 1 V1: −1.153 mm³ Überstand,
    # das fertige Netz −0,72 % gegen das Ziel; beim Wandwinkel2 +0,34 %. Die Schwelle wird deshalb
    # mit dem um diese Abweichung verschobenen Ziel noch einmal gesucht, höchstens
    # `NACHSTELLRUNDEN`-mal, bis das fertige Netz auf `VOLUMEN_TOLERANZ` trifft. Ein Versuch, der
    # nicht näher kommt, wird verworfen.
    if boolean and bisektion:
        # Sekante über (Ziel des geglätteten Netzes, Volumen des fertigen): Mit kleinerer Schwelle
        # wächst auch der Überstand, ein bloßes Verschieben um die Abweichung holt je Runde nur
        # einen Teil auf (gemessen am Prüfquader mit 1 mm Schnitt: noch −1,7 % nach drei Runden).
        punkte = [(ziel, float(netz.volume))]
        for _ in range(NACHSTELLRUNDEN):
            abweichung = float(netz.volume) - ziel
            if abs(abweichung) <= VOLUMEN_TOLERANZ * ziel:
                break
            if len(punkte) < 2 or punkte[-1][1] == punkte[-2][1]:
                vor_ziel = punkte[-1][0] - abweichung
            else:
                (z0, v0), (z1, v1) = punkte[-2], punkte[-1]
                vor_ziel = z1 + (ziel - v1) * (z1 - z0) / (v1 - v0)
            try:
                neue_schwelle = schwelle_fuer_volumen(
                    dichte, aufgabe.gitter, vor_ziel, glaettungsschritte=glaettungsschritte
                )
            except ValueError as fehler:
                sag(f"  Nachstellen auf das fertige Netz nicht möglich: {fehler}")
                break
            neue_dichte, neu_gefuellt = fuelle_geschlossene_hohlraeume(
                dichte, aufgabe.gitter, aufgabe.zonen.leer, neue_schwelle
            )
            versuch = _netz_bei(
                neue_dichte, aufgabe, neue_schwelle, cad_netz, zonen_exakt, glaettungsschritte, sag
            )
            if not versuch[2]:
                sag("  Nachstellen: das Einsetzen der CAD-Geometrie scheiterte; es bleibt dabei.")
                break
            punkte.append((vor_ziel, float(versuch[1].volume)))
            if abs(float(versuch[1].volume) - ziel) >= abs(abweichung):
                continue  # nicht näher dran: dieses Netz nicht nehmen, die Sekante lernt daraus
            netz_optimiert, netz, boolean, netzwarnungen = versuch
            schwelle, dichte = neue_schwelle, neue_dichte
            gefuellt_gesamt += neu_gefuellt
            prozent = 100.0 * (float(netz.volume) / ziel - 1.0)
            sag(
                f"  Nachgestellt auf das fertige Netz: Schwelle {schwelle:.4f}, Netzvolumen "
                f"{float(netz.volume):.1f} mm^3 ({prozent:+.3f} %)"
            )

    # **Streben unter Startinseln** (Nutzerentscheidung 01.12.2026): nach dem Volumenabgleich,
    # damit sie reines Zusatzmaterial sind und der Abgleich nicht anderswo dafür ausdünnt.
    strebenbefund = None
    strebenvolumen = 0.0
    if streben is not None:
        winkel, d_min = streben
        mit_streben, strebenbefund = verbinde_startinseln(
            dichte, aufgabe.gitter, schwelle, aufgabe.zonen.leer, winkel, d_min
        )
        if strebenbefund.streben:
            vorher = float(netz.volume)
            versuch = _netz_bei(
                mit_streben, aufgabe, schwelle, cad_netz, zonen_exakt, glaettungsschritte, sag
            )
            if boolean and not versuch[2]:
                sag("  Streben: das Einsetzen der CAD-Geometrie scheiterte; ohne Streben weiter.")
                strebenbefund = None
            else:
                netz_optimiert, netz, boolean, netzwarnungen = versuch
                dichte = mit_streben
                strebenvolumen = float(netz.volume) - vorher
        if strebenbefund is not None:
            for text in strebensaetze(strebenbefund, strebenvolumen, ziel):
                warnungen.append(text)
                sag(f"  {text}")

    if gefuellt_gesamt:
        text = (
            f"{gefuellt_gesamt} Elemente eines geschlossenen Hohlraums wurden aufgefüllt: Ein "
            "Hohlraum im Druckteil lässt sich nicht stützen."
        )
        warnungen.append(text)
        sag(f"  {text}")
    warnungen.extend(netzwarnungen)

    return Fertigstellung(
        netz=netz,
        schwelle=schwelle,
        zielvolumen_mm3=ziel,
        netzvolumen_mm3=float(netz.volume),
        bisektion=bisektion,
        boolean=boolean,
        warnungen=tuple(warnungen),
        netz_optimiert=netz_optimiert,
        strebenbefund=strebenbefund,
        strebenvolumen_mm3=strebenvolumen,
        feld=np.asarray(dichte, dtype=np.float64).ravel(),
    )
