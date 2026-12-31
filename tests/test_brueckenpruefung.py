# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests der Brueckenpruefung am fertigen Netz.

Konzept, "Pruefung am Netz wie im Slicer": Nach dem Wiedereinsetzen der
CAD-Teile wird das Netz in Schichten der eingegebenen Schichthoehe
geschnitten. Je Schicht ist die **ungestuetzte Flaeche** die Schnittflaeche
minus die um `h_s * tan(theta_w)` vergroesserte Schnittflaeche der Schicht
darunter. Eine ungestuetzte Flaeche ist eine **Bruecke**, wenn Testlinien in
Brueckenrichtung an beiden Enden auf gestuetztem Material landen; ist nur ein
Ende gestuetzt, ist es ein **Ueberhang** und braucht Stuetzmaterial.

Dieser Schritt ist nicht ableitbar und wirkt nicht in der Optimierung -- dort
wirkt der Brueckenterm. Er ist die Kontrolle hinterher, mit denselben Regeln,
nach denen ein Slicer entscheidet.

Die Pflichttests des Konzepts, M5: "Bruecke von 8 mm bei L = 10 mm zulaessig,
12 mm gemeldet, einseitig gestuetzte Platte als Ueberhang gemeldet."
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.manufacturing import pruefe_bruecken  # noqa: E402
from voxwerk.manufacturing.brueckenpruefung import (  # noqa: E402
    EINSEITIG_ANTEIL,
)

SCHICHTHOEHE = 1.0
WINKEL = 45.0
LAENGE = 10.0

# --------------------------------------------------------------------------- #
# Testkoerper
# --------------------------------------------------------------------------- #


def _quader(laenge, breite, hoehe, mitte):
    return trimesh.creation.box(
        extents=(laenge, breite, hoehe),
        transform=trimesh.transformations.translation_matrix(mitte),
    )


def zwei_pfeiler_mit_platte(spalt_mm: float, tiefe_mm: float | None = None):
    """Zwei Pfeiler, darueber eine durchgehende Platte.

    Der Spalt zwischen den Pfeilern ist die Brueckenlaenge. Die Platte liegt
    auf beiden Pfeilern auf, ist also an beiden Enden verankert.
    """
    # Die Tiefe ist bewusst kleiner als die erlaubte Brueckenlaenge. Die Regel
    # des Konzepts prueft das umschliessende Rechteck in **beiden**
    # Achsrichtungen; bei einer Tiefe von 10 mm schluege jede Bruecke schon
    # wegen der Tiefe an, und der Test wuerde nichts ueber den Spalt aussagen.
    tiefe = 6.0 if tiefe_mm is None else tiefe_mm
    pfeiler_breite, hoehe, dicke = 10.0, 20.0, 2.0
    versatz = spalt_mm / 2.0 + pfeiler_breite / 2.0
    gesamt = spalt_mm + 2.0 * pfeiler_breite
    teile = [
        _quader(pfeiler_breite, tiefe, hoehe, (-versatz, 0.0, hoehe / 2)),
        _quader(pfeiler_breite, tiefe, hoehe, (+versatz, 0.0, hoehe / 2)),
        _quader(gesamt, tiefe, dicke, (0.0, 0.0, hoehe + dicke / 2)),
    ]
    return trimesh.boolean.union(teile)


def einseitige_platte():
    """Ein Pfeiler, daneben eine frei auskragende Platte."""
    hoehe, dicke = 20.0, 2.0
    teile = [
        _quader(10.0, 6.0, hoehe, (0.0, 0.0, hoehe / 2)),
        _quader(30.0, 6.0, dicke, (10.0, 0.0, hoehe + dicke / 2)),
    ]
    return trimesh.boolean.union(teile)


# **Die gemeldete Laenge ist nicht der Spalt.** Gemessen wird die ungestuetzte
# Flaeche, und die ist auf jeder Seite um `h_s * tan(theta)` kuerzer als der
# Ankerabstand -- bei h_s = 1 mm und 45 Grad also um insgesamt 2 mm. Ein Spalt
# von 8 mm ergibt 6 mm Meldelaenge, einer von 16 mm ergibt 14 mm. Das ist
# richtig so: Der Slicer bewertet die Brueckenflaeche, nicht den Ankerabstand.
# In der Praxis faellt es kaum ins Gewicht, weil h_s dort 0,2 mm betraegt.
VERKUERZUNG = 2.0 * SCHICHTHOEHE * np.tan(np.radians(WINKEL))

# Fuer einseitige Ueberhaenge gilt die halbe erlaubte Brueckenlaenge.
EINSEITIG_GRENZE = EINSEITIG_ANTEIL * LAENGE


def meldelaenge(spalt_mm: float) -> float:
    """Was die Pruefung bei diesem Spalt als Laenge ausweisen muss."""
    return spalt_mm - VERKUERZUNG


def pruefe(netz, laenge_mm: float = LAENGE):
    return pruefe_bruecken(
        netz,
        schichthoehe_mm=SCHICHTHOEHE,
        winkel_grad=WINKEL,
        bruecken_laenge_mm=laenge_mm,
        linienabstand_mm=0.5,
    )


# --------------------------------------------------------------------------- #
# Was keine Meldung ergeben darf
# --------------------------------------------------------------------------- #


class TestOhneBefund:
    def test_ein_voller_quader_meldet_nichts(self):
        befund = pruefe(_quader(20.0, 20.0, 20.0, (0.0, 0.0, 10.0)))
        assert befund.in_ordnung, befund.meldungen
        assert befund.ungestuetzte_flaeche_mm2 == pytest.approx(0.0, abs=1e-6)

    def test_ein_kegel_unter_dem_winkel_meldet_nichts(self):
        """Nach oben einziehend, also durchgehend selbsttragend."""
        kegel = trimesh.creation.cone(radius=5.0, height=20.0, sections=48)
        befund = pruefe(kegel)
        assert befund.in_ordnung, befund.meldungen

    def test_die_erste_schicht_liegt_auf_dem_bett(self):
        """Sonst waere jedes Bauteil in seiner untersten Schicht ungestuetzt."""
        befund = pruefe(_quader(20.0, 20.0, 5.0, (0.0, 0.0, 2.5)))
        assert befund.schichten >= 4
        assert befund.in_ordnung, befund.meldungen


# --------------------------------------------------------------------------- #
# Die Pflichttests des Konzepts
# --------------------------------------------------------------------------- #


class TestPflichtfaelle:
    def test_acht_millimeter_bei_zehn_sind_zulaessig(self):
        assert meldelaenge(8.0) < 10.0  # 6 mm, klar darunter
        befund = pruefe(zwei_pfeiler_mit_platte(8.0), laenge_mm=10.0)
        zu_lang = [m for m in befund.meldungen if m.art == "zu_lang"]
        assert not zu_lang, f"8 mm bei L = 10 mm gemeldet: {zu_lang}"

    def test_sechzehn_millimeter_bei_zehn_werden_gemeldet(self):
        """Das Konzept nennt 12 mm. Mit h_s = 1 mm waeren das 10 mm Meldelaenge
        und damit genau die Grenze -- ein Test auf der Kante sagt nichts ueber
        die Regel. Geprueft wird deshalb mit klarem Abstand."""
        assert meldelaenge(16.0) > 10.0  # 14 mm, klar darueber
        befund = pruefe(zwei_pfeiler_mit_platte(16.0), laenge_mm=10.0)
        zu_lang = [m for m in befund.meldungen if m.art == "zu_lang"]
        assert zu_lang, "16 mm bei L = 10 mm nicht gemeldet"
        assert all(m.laenge_mm >= 10.0 for m in zu_lang)

    def test_eine_einseitig_gestuetzte_platte_ist_ein_ueberhang(self):
        befund = pruefe(einseitige_platte())
        ohne = [m for m in befund.meldungen if m.art == "einseitig_zu_weit"]
        assert ohne, f"einseitige Platte nicht gemeldet: {befund.meldungen}"
        assert all(m.flaeche_mm2 > 0.0 for m in ohne)

    def test_eine_zulaessige_bruecke_wird_als_bruecke_erkannt_nicht_als_ueberhang(self):
        """Der Unterschied ist der Punkt: beidseitig verankert heisst Bruecke."""
        befund = pruefe(zwei_pfeiler_mit_platte(8.0), laenge_mm=10.0)
        assert not [m for m in befund.meldungen if m.art == "einseitig_zu_weit"]
        assert befund.ungestuetzte_flaeche_mm2 > 0.0  # ungestuetzt ist sie trotzdem


# --------------------------------------------------------------------------- #
# Die Schwelle liegt dort, wo sie soll
# --------------------------------------------------------------------------- #


class TestSchwelle:
    @pytest.mark.parametrize("spalt", [4.0, 8.0, 9.0])
    def test_unter_der_grenze_keine_meldung(self, spalt):
        befund = pruefe(zwei_pfeiler_mit_platte(spalt), laenge_mm=10.0)
        assert not [m for m in befund.meldungen if m.art == "zu_lang"], f"Spalt {spalt}"

    @pytest.mark.parametrize("spalt", [14.0, 20.0])
    def test_ueber_der_grenze_wird_gemeldet(self, spalt):
        befund = pruefe(zwei_pfeiler_mit_platte(spalt), laenge_mm=10.0)
        assert [m for m in befund.meldungen if m.art == "zu_lang"], f"Spalt {spalt}"

    def test_eine_breite_aber_kurz_spannende_bruecke_ist_zulaessig(self):
        """Der Fall, der die Entscheidung vom 10.10.2026 ausmacht.

        Das Bauteil ist 24 mm tief, also mehr als doppelt so breit wie die
        erlaubten 10 mm -- aber der Spalt betraegt nur 6 mm. Das Filament
        liegt nirgends laenger als 4 mm frei. Nach dem umschliessenden
        Rechteck waere das zu lang, nach der Spannweite nicht. Gemessen wird
        die Spannweite.
        """
        tief = zwei_pfeiler_mit_platte(6.0, tiefe_mm=24.0)
        befund = pruefe(tief, laenge_mm=10.0)
        zu_lang = [m for m in befund.meldungen if m.art == "zu_lang"]
        assert not zu_lang, f"breit, aber kurz spannend -- und doch gemeldet: {zu_lang}"
        # Die Flaeche ist trotzdem gross: (6 - 2) mal 24 mm.
        assert befund.ungestuetzte_flaeche_mm2 == pytest.approx(meldelaenge(6.0) * 24.0)

    def test_dieselbe_bruecke_bei_groesserer_erlaubter_laenge(self):
        """Dasselbe Teil, nur eine andere Vorgabe -- und die Meldung verschwindet."""
        netz = zwei_pfeiler_mit_platte(16.0)
        assert [m for m in pruefe(netz, laenge_mm=10.0).meldungen if m.art == "zu_lang"]
        assert not [m for m in pruefe(netz, laenge_mm=20.0).meldungen if m.art == "zu_lang"]


# --------------------------------------------------------------------------- #
# Was der Befund ausweist
# --------------------------------------------------------------------------- #


class TestBefund:
    def test_jede_meldung_nennt_schicht_hoehe_und_ort(self):
        befund = pruefe(zwei_pfeiler_mit_platte(16.0), laenge_mm=10.0)
        assert befund.meldungen
        for m in befund.meldungen:
            assert m.schicht >= 0
            assert m.hoehe_mm > 0.0
            assert len(m.ort_mm) == 2
            assert np.all(np.isfinite(m.ort_mm))

    def test_die_ungestuetzte_flaeche_wird_beziffert(self):
        """Ranjan et al. (2023) zeigen, warum: Die Netzerzeugung selbst macht
        Ueberhangfacetten, auch wenn der Entwurf keine hat. Eine Abnahme kann
        deshalb nicht "null" fordern, sondern nur eine gemessene Flaeche
        ausweisen.
        """
        befund = pruefe(zwei_pfeiler_mit_platte(8.0), laenge_mm=10.0)
        # Hergeleitet: (8 - 2) mm breit, 6 mm tief, eine Schicht.
        assert befund.ungestuetzte_flaeche_mm2 == pytest.approx(meldelaenge(8.0) * 6.0)

    def test_ein_groesserer_winkel_laesst_mehr_durchgehen(self):
        """Mit steilerem erlaubten Ueberhang wird weniger als ungestuetzt gezaehlt."""
        netz = zwei_pfeiler_mit_platte(8.0)
        eng = pruefe_bruecken(netz, SCHICHTHOEHE, 30.0, LAENGE, linienabstand_mm=0.5)
        weit = pruefe_bruecken(netz, SCHICHTHOEHE, 60.0, LAENGE, linienabstand_mm=0.5)
        assert weit.ungestuetzte_flaeche_mm2 < eng.ungestuetzte_flaeche_mm2


# --------------------------------------------------------------------------- #
# Wie die freie Spanne gemessen wird
# --------------------------------------------------------------------------- #


def langer_schmaler_steg(ueberhang_mm: float = 2.0, laenge_mm: float = 20.0):
    """Eine Wand mit einem schmalen Flansch, der einseitig auskragt.

    Der Flansch ragt `ueberhang_mm` weit heraus und ist `laenge_mm` lang. Was
    das Filament ueberbruecken muss, ist der **Ueberhang**; die Laenge laeuft
    entlang der Auflage und kostet nichts.
    """
    wand_dicke, hoehe, flansch_dicke = 2.0, 10.0, 1.0
    teile = [
        _quader(laenge_mm, wand_dicke, hoehe, (0.0, 0.0, hoehe / 2)),
        _quader(
            laenge_mm,
            wand_dicke / 2 + ueberhang_mm,
            flansch_dicke,
            (0.0, ueberhang_mm / 2, hoehe + flansch_dicke / 2),
        ),
    ]
    return trimesh.boolean.union(teile)


class TestFreieSpanne:
    """Gemessen wird der Abstand zur Stuetze, nicht eine Laenge in einer Richtung.

    Vorgeschichte in zwei Schritten. Zuerst stand hier das umschliessende
    Rechteck in beiden Achsrichtungen, wie im Konzept; damit galt eine
    Bruecke als zu lang, die nur 6 mm spannte und 24 mm **entlang** ihrer
    Auflager breit war. Entschieden wurde am 10.10.2026, statt dessen die
    laengste Testlinie in Brueckenrichtung zu nehmen.

    Am Abnahmefall zeigte sich das Spiegelbild: Treppenstufen von 0,15 mm
    Breite und 21 mm Laenge wurden als 21-mm-Bruecken gemeldet, weil die
    geschaetzte Richtung bei einem Splitter **entlang** laeuft statt quer.
    45 von 47 Meldungen mit Spanne ab 10 mm waren schmaler als eine
    Voxelkante.

    Beide Faelle loest ein richtungsfreies Mass: die Spanne ist der Abstand
    des entferntesten Punktes der ungestuetzten Flaeche zur gestuetzten
    Flaeche, bei beidseitiger Verankerung verdoppelt. Fuer eine rechteckige
    Bruecke kommt dabei genau dasselbe heraus wie vorher -- das pruefen die
    Pflichtfaelle weiter oben mit.
    """

    # Mit h_s = 1 mm nimmt eine Schicht Aufweitung unter 45 Grad genau 1 mm
    # vom Ueberhang weg. Ein Ueberhang von u ergibt also u - 1 mm freie
    # Spanne. Die Untergrenze liegt bei zwei Schichthoehen, also 2 mm, die
    # Grenze fuer einseitige Ueberhaenge bei der halben erlaubten
    # Brueckenlaenge, also 5 mm.
    @staticmethod
    def spanne(ueberhang_mm: float) -> float:
        return ueberhang_mm - SCHICHTHOEHE * np.tan(np.radians(WINKEL))

    def test_ein_langer_schmaler_steg_meldet_seine_breite_nicht_seine_laenge(self):
        """Der Regressionstest. Alt waeren hier rund 20 mm herausgekommen."""
        befund = pruefe(langer_schmaler_steg(ueberhang_mm=8.0, laenge_mm=20.0))
        assert befund.meldungen, "der Ueberhang muss gemeldet werden"
        laengste = max(m.laenge_mm for m in befund.meldungen)
        assert laengste == pytest.approx(self.spanne(8.0), abs=0.6)
        assert laengste < 12.0, f"gemeldet wurden {laengste:.1f} mm -- das ist die Länge"

    def test_laenger_wird_der_steg_nicht_breiter(self):
        """Dieselbe Stufe, dreimal so lang: die Spanne muss gleich bleiben."""
        kurz = max(
            m.laenge_mm
            for m in pruefe(langer_schmaler_steg(ueberhang_mm=8.0, laenge_mm=10.0)).meldungen
        )
        lang = max(
            m.laenge_mm
            for m in pruefe(langer_schmaler_steg(ueberhang_mm=8.0, laenge_mm=30.0)).meldungen
        )
        assert lang == pytest.approx(kurz, abs=0.6), (
            f"{kurz:.2f} mm bei 10 mm Länge, {lang:.2f} mm bei 30 mm -- "
            "die Länge geht noch ins Mass ein"
        )

    def test_ein_breiterer_ueberhang_meldet_mehr(self):
        """Das Mass muss auf das reagieren, was es messen soll."""
        schmal = max(m.laenge_mm for m in pruefe(langer_schmaler_steg(ueberhang_mm=8.0)).meldungen)
        breit = max(m.laenge_mm for m in pruefe(langer_schmaler_steg(ueberhang_mm=14.0)).meldungen)
        assert breit > schmal + 4.0, f"{schmal:.2f} mm gegen {breit:.2f} mm"


# --------------------------------------------------------------------------- #
# Wann ein Befund ein Fehler ist
# --------------------------------------------------------------------------- #


class TestUrteil:
    """Nicht jede ungestuetzte Flaeche ist ein Fehler.

    Das Kriterium war `keine Meldung`, und das ist unerreichbar: Am Testteil
    des Nutzers ergab es 985 und 1219 Meldungen mit Medianspanne 0,13 und
    0,08 mm -- Facetten der Netzextraktion. Ein Kriterium, das auf jedem
    Bauteil anschlaegt, ist keines.

    Entscheidung des Nutzers vom 11.10.2026: Unter zwei Schichthoehen gar
    nicht melden. Beidseitig verankert gilt die erlaubte Brueckenlaenge,
    einseitig die Haelfte davon -- eine Bruecke wird gespannt, ein
    einseitiger Ueberhang haengt durch.
    """

    def test_was_zu_kurz_spannt_wird_nicht_gemeldet(self):
        """Unter zwei Schichthoehen zieht der Perimeter es selbst mit."""
        befund = pruefe(langer_schmaler_steg(ueberhang_mm=2.5, laenge_mm=20.0))
        assert befund.in_ordnung, befund.meldungen
        assert befund.ungestuetzte_flaeche_mm2 > 0.0, (
            "die Fläche soll weiter ausgewiesen werden -- sie ist eine Auskunft, kein Urteil"
        )

    def test_ein_einseitiger_ueberhang_unter_der_halben_laenge_ist_zulaessig(self):
        """4 mm Spanne bei erlaubten 10 mm, einseitig: die Haelfte ist 5 mm."""
        befund = pruefe(langer_schmaler_steg(ueberhang_mm=5.0, laenge_mm=20.0))
        assert befund.in_ordnung, [(m.art, round(m.laenge_mm, 2)) for m in befund.meldungen]

    def test_ein_einseitiger_ueberhang_ueber_der_halben_laenge_faellt_durch(self):
        befund = pruefe(langer_schmaler_steg(ueberhang_mm=8.0, laenge_mm=20.0))
        arten = {m.art for m in befund.meldungen}
        assert arten == {"einseitig_zu_weit"}, arten
        assert not befund.in_ordnung

    def test_eine_bruecke_darf_weiter_spannen_als_ein_ueberhang(self):
        """Der Kern der Entscheidung: 9 mm Spalt sind als Bruecke zulaessig.

        Einseitig waere dieselbe Spanne durchgefallen. Dass beides
        unterschiedlich behandelt wird, ist genau der Punkt -- und ohne
        diesen Test waere die Unterscheidung nicht festgehalten.
        """
        spalt = 9.0
        assert meldelaenge(spalt) > EINSEITIG_GRENZE, (
            f"{meldelaenge(spalt):.1f} mm Spanne liegt unter der einseitigen Grenze "
            f"{EINSEITIG_GRENZE:.1f} mm -- der Test unterscheidet dann nichts"
        )
        befund = pruefe(zwei_pfeiler_mit_platte(spalt))
        assert befund.in_ordnung, [(m.art, round(m.laenge_mm, 2)) for m in befund.meldungen]


# --------------------------------------------------------------------------- #
# Entartete Splitter
# --------------------------------------------------------------------------- #


class TestMindestbreite:
    """Eine Flaeche, die schmaler ist als eine Druckschicht, gibt es nicht.

    Am Testteil des Nutzers meldete die Pruefung in der Lage "hochkant" zwei
    Flaechen von je 0,2 mm^2 mit 26,1 mm Spanne -- also **0,008 mm** Breite,
    ein Zweihundertfuenfzigstel einer Voxelkante. Das ist keine Geometrie,
    sondern ein entarteter Splitter aus der Isoflaechenextraktion.

    Das Spannweitenmass ist dabei nicht falsch: Eine 26 mm lange Nadel, die
    nur an einem Ende haengt, hat wirklich 26 mm freie Spanne. Falsch ist,
    eine Flaeche zu melden, deren **Breite** physikalisch unmoeglich ist.

    Gemessen wird die mittlere Breite als Flaeche durch Spanne. Fuer den
    Zweck -- entartete Splitter aussieben -- genuegt das; die Unterscheidung
    zwischen mittlerer und kleinster Breite faengt erst bei verwinkelten
    Flaechen an, und die sind hier nicht das Problem.
    """

    # Die Untergrenze ist eine Schichthoehe. Schmaler als eine einzige
    # Druckschicht kann eine Flaeche nicht entstehen; was darunter liegt,
    # kommt aus der Netzextraktion.
    MINDESTBREITE = SCHICHTHOEHE

    @staticmethod
    def zunge_am_rand(breite_mm: float, laenge_mm: float = 20.0):
        """Ein Pfeiler mit einer Zunge, die in der **Schnittebene** duenn ist.

        Darauf kommt es an: Die Splitter am Testteil waren nicht duenn in z,
        sondern lang und schmal **in der Schicht**. Eine in z duenne Lamelle
        liegt zwischen den Schnittebenen und wird gar nicht geschnitten --
        der erste Anlauf dieses Tests ist daran gescheitert.
        """
        hoehe, dicke = 10.0, 2.0
        teile = [
            _quader(10.0, 6.0, hoehe, (0.0, 0.0, hoehe / 2)),
            _quader(
                laenge_mm,
                breite_mm,
                dicke,
                (laenge_mm / 2.0, 0.0, hoehe + dicke / 2),
            ),
        ]
        return trimesh.boolean.union(teile)

    def test_eine_schmale_zunge_wird_nicht_gemeldet(self):
        befund = pruefe(self.zunge_am_rand(breite_mm=0.05))
        schmal = [
            m
            for m in befund.meldungen
            if m.flaeche_mm2 / max(m.laenge_mm, 1e-9) < self.MINDESTBREITE
        ]
        assert not schmal, [(round(m.flaeche_mm2, 3), round(m.laenge_mm, 2)) for m in schmal]

    def test_eine_breite_zunge_wird_weiter_gemeldet(self):
        """Die Gegenprobe: Die Mindestbreite darf nichts Echtes verschlucken.

        Dieselbe Gestalt, nur breit. Waere die Grenze zu grob, verschwaende
        auch dieser Ueberhang -- und das waere schlimmer als zu viele
        Meldungen.
        """
        befund = pruefe(self.zunge_am_rand(breite_mm=6.0))
        assert befund.meldungen, "der echte Ueberhang ist verschwunden"
        assert all(
            m.flaeche_mm2 / max(m.laenge_mm, 1e-9) >= self.MINDESTBREITE for m in befund.meldungen
        )

    def test_die_flaeche_wird_weiter_ausgewiesen(self):
        """Ausgesiebt heisst nicht verschwiegen -- die Flaeche bleibt in der Auskunft."""
        befund = pruefe(self.zunge_am_rand(breite_mm=0.05))
        assert befund.ungestuetzte_flaeche_mm2 > 0.0


# --------------------------------------------------------------------------- #
# Was schon das Originalteil hat, ist ein Hinweis (Nutzer, 30.12.2026)
# --------------------------------------------------------------------------- #


def _t_stueck(stiel_mm: float):
    """Eine Platte 40 x 6 auf einem Stiel: rechts und links hängt sie einseitig über."""
    return trimesh.boolean.union(
        [
            _quader(stiel_mm, 6.0, 20.0, (0.0, 0.0, 10.0)),
            _quader(40.0, 6.0, 2.0, (0.0, 0.0, 21.0)),
        ]
    )


class TestVorgegebeneUeberhaenge:
    def test_dieselben_ueberhaenge_wie_im_original_zaehlen_nicht(self):
        from voxwerk.manufacturing.brueckenpruefung import trenne_vorgegebene

        netz = _t_stueck(20.0)
        befund = trenne_vorgegebene(pruefe(netz), pruefe(netz), SCHICHTHOEHE)
        assert befund.in_ordnung
        assert len(befund.vorgegeben) == 2

    def test_was_durch_wegnehmen_schlimmer_wird_bleibt_beanstandet(self):
        from voxwerk.manufacturing.brueckenpruefung import trenne_vorgegebene

        befund = trenne_vorgegebene(pruefe(_t_stueck(10.0)), pruefe(_t_stueck(20.0)), SCHICHTHOEHE)
        assert len(befund.meldungen) == 2
        assert not befund.vorgegeben

    def test_was_im_original_gestuetzt_war_bleibt_beanstandet(self):
        from voxwerk.manufacturing.brueckenpruefung import trenne_vorgegebene

        voll = _quader(40.0, 6.0, 22.0, (0.0, 0.0, 11.0))
        befund = trenne_vorgegebene(pruefe(_t_stueck(20.0)), pruefe(voll), SCHICHTHOEHE)
        assert len(befund.meldungen) == 2

    def test_eine_bruecke_die_ein_auflager_verliert_bleibt_beanstandet(self):
        from voxwerk.manufacturing.brueckenpruefung import trenne_vorgegebene

        original = zwei_pfeiler_mit_platte(16.0)
        ohne = original.difference(_quader(20.0, 20.0, 19.0, (18.0, 0.0, 9.0)))
        befund = trenne_vorgegebene(pruefe(ohne), pruefe(original), SCHICHTHOEHE)
        assert any(m.art == "einseitig_zu_weit" for m in befund.meldungen)
