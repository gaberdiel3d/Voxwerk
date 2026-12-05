# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zum Lesen von Konfigurations- und Materialdateien.

Schwerpunkt sind die "Pruefregeln beim Einlesen" aus dem Konzept. Dort steht:
"jede Verletzung ergibt eine Meldung mit Feldnamen, keinen Standardwert".
Jede Regel bekommt deshalb einen Test, der belegt, dass sie greift -- und dass
die Meldung das Feld nennt.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import numpy as np
import pytest
import yaml

from voxwerk.config import (
    finde_profil,
    lies_konfiguration,
    lies_profil,
    schreibe_konfiguration_hash,
)
from voxwerk.config.lesen import mitgelieferte_profile

PROJEKT = Path(__file__).resolve().parents[1]

MATERIAL = """
name: Pruefmaterial
steifigkeit:
  E1_MPa: 3500
  E3_MPa: 3300
  nu12: 0.36
  nu13: 0.36
  G13_MPa: 1250
festigkeit:
  Xt_MPa: 50
  Xc_MPa: 55
  Zt_MPa: 25
  Zc_MPa: 40
  S_MPa: 20
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""

KONFIGURATION = """
version: 1
bauraum:
  datei: bauteil.stl
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 10
  bruecke_aktiv: true
  support_aktiv: true
  mindestdicke_aktiv: true
  min_durchmesser_xy_mm: 3.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
    - name: hochkant
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 1, 0]}
  richtung_wahl: flach
material: pruefmaterial
voxelgroesse_mm: 1.0
ziel:
  gewichtsreduktion: {prozent: 60}
lager:
  - name: schraubenloch
    auswahl:
      zylinder: {mittelpunkt_mm: [10, 20, 5], achse: [0, 1, 0], radius_mm: 2.6, laenge_mm: 10}
kraefte:
  - name: last
    lastfall: 1
    auswahl:
      zylinder: {mittelpunkt_mm: [90, 20, 5], achse: [0, 1, 0], radius_mm: 2.6, laenge_mm: 10}
    kraft_N: [0, 0, -120]
geschuetzt:
  - name: wandung
    auswahl:
      hohlzylinder:
        {mittelpunkt_mm: [10, 20, 5], achse: [0, 1, 0], innen_radius_mm: 2.6,
         aussen_radius_mm: 5.6, laenge_mm: 10}
experte: {}
"""


@pytest.fixture
def ordner(tmp_path: Path) -> Path:
    """Ein Projektordner mit Material und Konfiguration."""
    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    (tmp_path / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "bauteil.stl").write_text("", encoding="utf-8")
    return tmp_path


def schreibe(ordner: Path, aenderung) -> Path:
    """Schreibt eine abgewandelte Konfiguration und gibt ihren Pfad zurueck."""
    daten = yaml.safe_load(KONFIGURATION)
    aenderung(daten)
    pfad = ordner / "abgewandelt.yaml"
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    return pfad


# --------------------------------------------------------------------------- #
# Materialprofil
# --------------------------------------------------------------------------- #


def test_mitgeliefertes_profil_laesst_sich_lesen() -> None:
    """Das Beispielprofil aus dem Konzept muss durchgehen."""
    profil = lies_profil(mitgelieferte_profile() / "pla_basic.yaml")
    assert profil.name == "PLA Basic"
    assert profil.steifigkeit.E1_MPa == 3500.0
    assert profil.festigkeit.Zt_MPa == 25.0
    assert profil.dichte_t_mm3 == pytest.approx(1.24e-9)
    assert profil.sicherheitsfaktor == 2.0
    assert profil.streuung.G13 == pytest.approx(0.3)


def test_profil_wird_nach_namen_gefunden(ordner: Path) -> None:
    assert finde_profil("pruefmaterial", ordner / "materials").name == "Pruefmaterial"


def test_fehlendes_profil_nennt_die_vorhandenen(ordner: Path) -> None:
    with pytest.raises(ValueError, match="pruefmaterial"):
        finde_profil("gibtsnicht", ordner / "materials")


def test_unbekanntes_feld_im_profil_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "unbekannte Felder werden gemeldet"."""
    pfad = ordner / "materials" / "tippfehler.yaml"
    pfad.write_text(MATERIAL + "\nsicherheitfaktor: 3.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sicherheitfaktor"):
        lies_profil(pfad)


def test_fehlendes_pflichtfeld_im_profil_wird_gemeldet(ordner: Path) -> None:
    daten = yaml.safe_load(MATERIAL)
    del daten["dichte_t_mm3"]
    pfad = ordner / "materials" / "ohne_dichte.yaml"
    pfad.write_text(yaml.safe_dump(daten), encoding="utf-8")
    with pytest.raises(ValueError, match="dichte_t_mm3"):
        lies_profil(pfad)


def test_text_statt_zahl_im_profil_wird_gemeldet(ordner: Path) -> None:
    daten = yaml.safe_load(MATERIAL)
    daten["steifigkeit"]["E1_MPa"] = "dreitausend"
    pfad = ordner / "materials" / "text.yaml"
    pfad.write_text(yaml.safe_dump(daten), encoding="utf-8")
    with pytest.raises(ValueError, match="E1_MPa"):
        lies_profil(pfad)


def test_sicherheitsfaktor_unter_eins_wird_gemeldet(ordner: Path) -> None:
    """Konzept, Pruefregeln: "Sicherheitsfaktor im Profil mindestens 1"."""
    daten = yaml.safe_load(MATERIAL)
    daten["sicherheitsfaktor"] = 0.5
    pfad = ordner / "materials" / "unsicher.yaml"
    pfad.write_text(yaml.safe_dump(daten), encoding="utf-8")
    with pytest.raises(ValueError, match="Sicherheitsfaktor"):
        lies_profil(pfad)


def test_nicht_positiv_definite_kennwerte_werden_gemeldet(ordner: Path) -> None:
    """Konzept: "Konstitutivmatrix positiv definit (sonst Meldung mit den
    beteiligten Kennwerten)".
    """
    daten = yaml.safe_load(MATERIAL)
    daten["steifigkeit"]["nu13"] = 0.95
    pfad = ordner / "materials" / "indefinit.yaml"
    pfad.write_text(yaml.safe_dump(daten), encoding="utf-8")
    with pytest.raises(ValueError, match="positiv definit"):
        lies_profil(pfad)


# --------------------------------------------------------------------------- #
# Konfiguration: der gute Fall
# --------------------------------------------------------------------------- #


def test_beispiel_aus_dem_konzept_laesst_sich_lesen() -> None:
    """Die Beispieldatei des Konzepts muss durchgehen."""
    k = lies_konfiguration(
        PROJEKT / "examples" / "beispiel_konfiguration.yaml", mitgelieferte_profile()
    )
    assert k.version == 1
    assert [b.name for b in k.bettflaechen] == ["flach", "hochkant"]
    assert k.richtung_wahl == "kurzsimulation"
    assert k.lastfaelle == (1,)
    assert k.material.name == "PLA Basic"


def test_beispiel_aus_dem_konzept_warnt_vor_der_voxelgroesse() -> None:
    """Das Beispiel des Konzepts verletzt seine eigene Faustregel.

    Voxelgroesse 2 mm bei Mindestdurchmesser 3 mm: Erlaubt waere hoechstens
    1 mm (dreifache Elementkante). Das ist kein Fehler im Beispiel, sondern
    genau der Fall, fuer den die Warnung da ist.
    """
    k = lies_konfiguration(
        PROJEKT / "examples" / "beispiel_konfiguration.yaml", mitgelieferte_profile()
    )
    assert any("Druckbarkeit" in w for w in k.warnungen)


def test_vollstaendige_konfiguration(ordner: Path) -> None:
    k = lies_konfiguration(ordner / "lauf.yaml")
    assert k.bauraum_datei == (ordner / "bauteil.stl").resolve()
    assert k.drucker.schichthoehe_mm == 0.2
    assert k.richtung_wahl == "flach"
    assert k.gewaehlte_bettflaeche().name == "flach"
    assert len(k.lager) == 1
    assert len(k.kraefte) == 1
    assert len(k.geschuetzt) == 1
    assert k.kraefte[0].verteilung == "gleichmaessig"
    # Genau drei Voxel je Mindestdurchmesser: nur der Hinweis auf knappe Auflösung (14.11.2026).
    assert len(k.warnungen) == 1 and "umfasst nur 3 Voxel" in k.warnungen[0]


def test_auswahl_wird_ins_druckkoordinatensystem_gedreht(ordner: Path) -> None:
    """Konzept: "Alle Koordinaten ... im CAD-Koordinatensystem; das Programm dreht sie mit"."""
    import numpy as np

    from voxwerk.geometry_in.druckkoordinaten import drehmatrix_auf_z

    k = lies_konfiguration(ordner / "lauf.yaml")
    # Bettflaeche "hochkant": Normale [0, 1, 0] -> die CAD-y-Achse wird zu z.
    r = drehmatrix_auf_z([0, 1, 0])
    auswahl = k.lager[0].auswahl.erzeuge("lager", r, np.zeros(3))
    assert np.allclose(auswahl.mittelpunkt_mm, r @ np.array([10.0, 20.0, 5.0]))
    assert np.allclose(auswahl.achse, r @ np.array([0.0, 1.0, 0.0]))
    assert auswahl.radius_mm == 2.6  # Laengen aendern sich bei einer Drehung nicht


def test_konfigurations_hash_ist_stabil(ordner: Path) -> None:
    """Konzept, "Reproduzierbarkeit": Konfigurations-Hash im Ergebnis."""
    erst = schreibe_konfiguration_hash(ordner / "lauf.yaml")
    nochmal = schreibe_konfiguration_hash(ordner / "lauf.yaml")
    assert erst == nochmal
    assert len(erst) == 64
    (ordner / "lauf.yaml").write_text(KONFIGURATION + "\n# Kommentar\n", encoding="utf-8")
    assert schreibe_konfiguration_hash(ordner / "lauf.yaml") != erst


# --------------------------------------------------------------------------- #
# Konfiguration: die Pruefregeln
# --------------------------------------------------------------------------- #


def test_unbekannte_version_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "version bekannt"."""
    pfad = schreibe(ordner, lambda d: d.update(version=99))
    with pytest.raises(ValueError, match="Version"):
        lies_konfiguration(pfad)


def test_unbekanntes_feld_wird_gemeldet(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d.update(voxelgroese_mm=1.0))
    with pytest.raises(ValueError, match="voxelgroese_mm"):
        lies_konfiguration(pfad)


def test_fehlendes_lager_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "Mindestens ein Lager und eine Kraft"."""
    pfad = schreibe(ordner, lambda d: d.update(lager=[]))
    with pytest.raises(ValueError, match="kein Lager"):
        lies_konfiguration(pfad)


def test_fehlende_kraft_wird_gemeldet(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d.update(kraefte=[]))
    with pytest.raises(ValueError, match="keine Kraft"):
        lies_konfiguration(pfad)


def test_luecke_in_den_lastfaellen_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "Lastfaelle sind fortlaufend nummeriert"."""

    def aendern(d):
        zweite = yaml.safe_load(yaml.safe_dump(d["kraefte"][0]))
        zweite["name"] = "zweite"
        zweite["lastfall"] = 3
        d["kraefte"].append(zweite)

    with pytest.raises(ValueError, match="fortlaufend"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_doppelte_namen_werden_gemeldet(ordner: Path) -> None:
    def aendern(d):
        d["lager"].append(yaml.safe_load(yaml.safe_dump(d["lager"][0])))

    with pytest.raises(ValueError, match="Doppelte Namen"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_negative_masse_werden_gemeldet(ordner: Path) -> None:
    """Konzept: "Alle Masse positiv"."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(schichthoehe_mm=-0.2))
    with pytest.raises(ValueError, match="schichthoehe_mm"):
        lies_konfiguration(pfad)


def test_ueberhangwinkel_ausserhalb_der_grenzen_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "Ueberhangwinkel zwischen 0 und 90 Grad"."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(ueberhangwinkel_grad=120))
    with pytest.raises(ValueError, match="Überhangwinkel"):
        lies_konfiguration(pfad)


def test_negative_brueckenlaenge_wird_gemeldet(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d["druck"].update(bruecken_laenge_mm=-1))
    with pytest.raises(ValueError, match="bruecken_laenge_mm"):
        lies_konfiguration(pfad)


def test_nullnormale_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "jede Bettflaeche hat eine Normale ungleich Null"."""

    def aendern(d):
        d["druck"]["druckrichtungen"][0]["ebene"]["normale"] = [0, 0, 0]

    with pytest.raises(ValueError, match="Nullvektor"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_unbekannte_richtungswahl_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "richtung_wahl ist kurzsimulation oder ein vorhandener Name"."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(richtung_wahl="schraeg"))
    with pytest.raises(ValueError, match="schraeg"):
        lies_konfiguration(pfad)


def test_kurzsimulation_mit_nur_einer_richtung_wird_gemeldet(ordner: Path) -> None:
    """Konzept: "die Kurzsimulation braucht mindestens zwei Kandidaten"."""

    def aendern(d):
        d["druck"]["druckrichtungen"] = d["druck"]["druckrichtungen"][:1]
        d["druck"]["richtung_wahl"] = "kurzsimulation"

    with pytest.raises(ValueError, match="mindestens zwei Kandidaten"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_eine_richtung_ohne_kurzsimulation_ist_erlaubt(ordner: Path) -> None:
    def aendern(d):
        d["druck"]["druckrichtungen"] = d["druck"]["druckrichtungen"][:1]
        d["druck"]["richtung_wahl"] = "flach"

    k = lies_konfiguration(schreibe(ordner, aendern))
    assert k.gewaehlte_bettflaeche().name == "flach"
    assert any("nur eine Bettfläche" in w for w in k.warnungen)


@pytest.mark.parametrize("reduktion", [{}, {"prozent": 60, "gramm": 50}])
def test_gewichtsreduktion_braucht_genau_eine_angabe(ordner: Path, reduktion: dict) -> None:
    """Konzept: "Genau eine Angabe bei der Gewichtsreduktion"."""
    pfad = schreibe(ordner, lambda d: d["ziel"].update(gewichtsreduktion=reduktion))
    with pytest.raises(ValueError, match="genau eine Angabe"):
        lies_konfiguration(pfad)


@pytest.mark.parametrize("prozent", [3, 97])
def test_gewichtsreduktion_ausserhalb_5_bis_95_wird_gemeldet(ordner: Path, prozent: int) -> None:
    """Konzept: "Prozent zwischen 5 und 95"."""
    pfad = schreibe(ordner, lambda d: d["ziel"].update(gewichtsreduktion={"prozent": prozent}))
    with pytest.raises(ValueError, match="Gewichtsreduktion"):
        lies_konfiguration(pfad)


def test_angabe_in_gramm_wird_erst_spaeter_umgerechnet(ordner: Path) -> None:
    """Eine absolute Reduktion braucht die Masse des Entwurfsraums."""
    pfad = schreibe(ordner, lambda d: d["ziel"].update(gewichtsreduktion={"gramm": 50}))
    k = lies_konfiguration(pfad)
    assert k.ziel.einheit == "gramm"
    # 50 g von 100 g sind 50 Prozent.
    assert k.ziel.zu_zielvorgabe(100e-6).gewichtsreduktion_prozent == pytest.approx(50.0)
    # 50 g von 51 g waeren ueber 95 Prozent und damit unzulaessig.
    with pytest.raises(ValueError, match="gramm"):
        k.ziel.zu_zielvorgabe(51e-6)


def test_unbekannte_auswahlart_wird_gemeldet(ordner: Path) -> None:
    def aendern(d):
        d["lager"][0]["auswahl"] = {"kugel": {"mittelpunkt_mm": [0, 0, 0], "radius_mm": 1}}

    with pytest.raises(ValueError, match="kugel"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_zwei_auswahlarten_zugleich_werden_gemeldet(ordner: Path) -> None:
    def aendern(d):
        d["lager"][0]["auswahl"]["ebene"] = {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}

    with pytest.raises(ValueError, match="genau eine Auswahlart"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_fehlendes_feld_in_der_auswahl_wird_gemeldet(ordner: Path) -> None:
    def aendern(d):
        del d["lager"][0]["auswahl"]["zylinder"]["radius_mm"]

    with pytest.raises(ValueError, match="radius_mm"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_last_ohne_betrag_wird_gemeldet(ordner: Path) -> None:
    def aendern(d):
        d["kraefte"][0]["kraft_N"] = [0, 0, 0]

    with pytest.raises(ValueError, match="weder Kraft noch Moment"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_bolzenpressung_ohne_zylinder_wird_gemeldet(ordner: Path) -> None:
    """Eine Bolzenpressung setzt eine Bohrungswandung voraus."""

    def aendern(d):
        d["kraefte"][0]["verteilung"] = "bolzenpressung"
        d["kraefte"][0]["auswahl"] = {"ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}

    with pytest.raises(ValueError, match="Bolzenpressung"):
        lies_konfiguration(schreibe(ordner, aendern))


def test_bolzenpressung_mit_zylinder_ist_erlaubt(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d["kraefte"][0].update(verteilung="bolzenpressung"))
    assert lies_konfiguration(pfad).kraefte[0].verteilung == "bolzenpressung"


def test_fehlendes_material_wird_gemeldet(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d.update(material="gibtsnicht"))
    with pytest.raises(ValueError, match="gibtsnicht"):
        lies_konfiguration(pfad)


def test_fehlende_datei_wird_gemeldet(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="gibt es nicht"):
        lies_konfiguration(tmp_path / "nichtda.yaml")


def test_kaputtes_yaml_wird_gemeldet(tmp_path: Path) -> None:
    pfad = tmp_path / "kaputt.yaml"
    pfad.write_text("version: 1\n  falsch eingerueckt: [\n", encoding="utf-8")
    with pytest.raises(ValueError, match="gültiges YAML"):
        lies_konfiguration(pfad)


def test_leere_datei_wird_gemeldet(tmp_path: Path) -> None:
    pfad = tmp_path / "leer.yaml"
    pfad.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="Zuordnung"):
        lies_konfiguration(pfad)


def test_fehlender_materialordner_wird_gemeldet(tmp_path: Path) -> None:
    pfad = tmp_path / "lauf.yaml"
    pfad.write_text(KONFIGURATION, encoding="utf-8")
    with pytest.raises(ValueError, match="Materialordner"):
        lies_konfiguration(pfad, materialordner=tmp_path / "gibtsnicht")


# --------------------------------------------------------------------------- #
# Warnungen statt Abbruch
# --------------------------------------------------------------------------- #


def test_warnung_bei_zu_grober_voxelgroesse(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d.update(voxelgroesse_mm=2.0))
    assert any("Druckbarkeit" in w for w in lies_konfiguration(pfad).warnungen)


def test_hinweis_wenn_der_winkel_merklich_abgerundet_wird(ordner: Path) -> None:
    """Konzept (30.11.2026): Stütze über mehrere Schichten; 30 Grad wirken axial wie 26,6 Grad.
    Bis dahin hieß es "unter 45 Grad wie 0 Grad"; das stimmt nicht mehr."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(ueberhangwinkel_grad=30))
    warnungen = lies_konfiguration(pfad).warnungen
    # von der Waagerechten angezeigt (Nutzer, 05.12.2026): intern 26,6 / 19,5 Grad
    assert any("axial 63.4 Grad" in w and "diagonal 70.5" in w for w in warnungen)
    assert not any("wie 0 Grad" in w for w in warnungen)


def test_kein_hinweis_bei_45_grad(ordner: Path) -> None:
    """45 Grad ist ein Bruch 1/1 und wird nicht abgerundet."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(ueberhangwinkel_grad=45))
    assert not any("Voxelraster" in w for w in lies_konfiguration(pfad).warnungen)


def test_warnung_bei_winkel_von_90_grad(ordner: Path) -> None:
    """Konzept: "bei 90 ist der Filter aus (Stuetzen noetig)"."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(ueberhangwinkel_grad=90))
    warnungen = lies_konfiguration(pfad).warnungen
    assert any("Überhangfilter ist damit aus" in w and "0 Grad" in w for w in warnungen)


def test_kurze_brueckenlaenge_ist_kein_hinweis_mehr(ordner: Path) -> None:
    """Seit 30.11.2026 gilt die Brückenlänge nur am Netz; das Voxelgitter begrenzt sie nicht."""
    pfad = schreibe(ordner, lambda d: d["druck"].update(bruecken_laenge_mm=1.5))
    assert not any("Voxelkanten" in w for w in lies_konfiguration(pfad).warnungen)


def test_experte_bleibt_erhalten(ordner: Path) -> None:
    """Das Expertenfeld traegt interne Konstanten und muss unveraendert durchkommen."""
    pfad = schreibe(ordner, lambda d: d.update(experte={"beta_max": 8, "loeser": "amg"}))
    assert lies_konfiguration(pfad).experte == {"beta_max": 8, "loeser": "amg"}


def test_experte_mit_ungelesenem_schluessel_gibt_eine_warnung(ordner: Path) -> None:
    """Ein Schluessel, den kein Programmteil liest, wirkt nicht und wird gemeldet (23.11.2026)."""
    pfad = schreibe(
        ordner, lambda d: d.update(experte={"glaettungsschritte": 5, "iterationen": 300})
    )
    k = lies_konfiguration(pfad)
    meldung = [w for w in k.warnungen if "experte" in w]
    assert len(meldung) == 1
    assert "iterationen" in meldung[0] and "keine Wirkung" in meldung[0]
    assert "glaettungsschritte" in meldung[0]  # nennt, was gelesen wird
    assert k.experte["iterationen"] == 300  # bleibt erhalten, nur gemeldet


def test_experte_mit_gelesenen_schluesseln_gibt_keine_warnung(ordner: Path) -> None:
    pfad = schreibe(
        ordner, lambda d: d.update(experte={"glaettungsschritte": 5, "stuetzgewicht": 0.5})
    )
    assert not any("experte" in w for w in lies_konfiguration(pfad).warnungen)


def test_experte_leer_gibt_keine_warnung(ordner: Path) -> None:
    pfad = schreibe(ordner, lambda d: d.update(experte={}))
    assert not any("experte" in w for w in lies_konfiguration(pfad).warnungen)


def test_textdarstellung_der_beispieldatei_ist_unveraendert() -> None:
    """Die mitgelieferte Beispieldatei stammt woertlich aus dem Konzept."""
    text = (PROJEKT / "examples" / "beispiel_konfiguration.yaml").read_text(encoding="utf-8")
    assert text.startswith("version: 1")
    assert "richtung_wahl: kurzsimulation" in textwrap.dedent(text)


# --------------------------------------------------------------------------- #
# Der gedrehte Quader
# --------------------------------------------------------------------------- #


def _mit_quader(auswahl: dict):
    """Gibt eine Aenderung, die den geschuetzten Bereich ersetzt."""

    def aendern(daten):
        daten["geschuetzt"] = [{"name": "zone", "auswahl": {"quader": auswahl}}]

    return aendern


class TestDerGedrehteQuader:
    """Ein Quader, der nicht achsparallel steht.

    **Warum es die zweite Schreibweise gibt.** `quader: {unten_mm,
    oben_mm}` beschreibt eine Kiste parallel zu den Koordinatenachsen.
    Das genuegt, solange ein Mensch die Zahlen hinschreibt. Seit die
    Oberflaeche eine angeklickte **Flaeche** mit einem Offset zu einer
    geschuetzten Zone macht, steht die Kiste aber so, wie die Flaeche
    steht -- und eine schiefe Flaeche in eine achsparallele Kiste zu
    zwingen hiesse, stillschweigend mehr zu schuetzen als gemeint.

    Das Auswahlobjekt `Quader` konnte eigene Achsen von Anfang an ("Er
    ist bewusst **nicht** achsparallel festgelegt"); nur die Datei kannte
    die Schreibweise nicht.
    """

    def test_die_achsparallele_schreibweise_geht_weiter(self, ordner: Path) -> None:
        pfad = schreibe(ordner, _mit_quader({"unten_mm": [0, 0, 0], "oben_mm": [10, 10, 10]}))
        k = lies_konfiguration(pfad)
        assert k.geschuetzt[0].auswahl.art == "quader"

    def test_die_gedrehte_schreibweise_wird_gelesen(self, ordner: Path) -> None:
        pfad = schreibe(
            ordner,
            _mit_quader(
                {
                    "mittelpunkt_mm": [5, 5, 5],
                    "achsen": [[0, 0, 1], [0, 1, 0], [-1, 0, 0]],
                    "kanten_mm": [4, 6, 2],
                }
            ),
        )
        k = lies_konfiguration(pfad)
        auswahl = k.geschuetzt[0].auswahl.erzeuge("zone", np.eye(3), np.zeros(3))
        assert auswahl.halbe_kanten_mm == pytest.approx([2.0, 3.0, 1.0])
        assert auswahl.mittelpunkt_mm == pytest.approx([5.0, 5.0, 5.0])

    def test_sie_waehlt_andere_elemente_als_die_achsparallele(self, ordner: Path) -> None:
        """Sonst waere die Schreibweise nur Schmuck."""
        gedreht = {
            "mittelpunkt_mm": [0, 0, 0],
            "achsen": [
                [0.7071067811865476, 0.7071067811865476, 0],
                [-0.7071067811865476, 0.7071067811865476, 0],
                [0, 0, 1],
            ],
            "kanten_mm": [10, 2, 2],
        }
        pfad = schreibe(ordner, _mit_quader(gedreht))
        auswahl = (
            lies_konfiguration(pfad).geschuetzt[0].auswahl.erzeuge("zone", np.eye(3), np.zeros(3))
        )
        # Ein Punkt auf der gedrehten Laengsachse liegt drin ...
        assert bool(auswahl.enthaelt(np.array([[3.0, 3.0, 0.0]]))[0])
        # ... derselbe Abstand quer dazu nicht.
        assert not bool(auswahl.enthaelt(np.array([[-3.0, 3.0, 0.0]]))[0])

    def test_schiefe_achsen_werden_abgelehnt(self, ordner: Path) -> None:
        """Geprueft wird im Auswahlobjekt -- aber die Meldung muss beim
        **Lesen** kommen und nicht erst beim Aufbau, wenn die Geometrie
        schon geladen ist."""
        pfad = schreibe(
            ordner,
            _mit_quader(
                {
                    "mittelpunkt_mm": [5, 5, 5],
                    "achsen": [[1, 0, 0], [1, 1, 0], [0, 0, 1]],
                    "kanten_mm": [4, 6, 2],
                }
            ),
        )
        with pytest.raises(ValueError, match="senkrecht"):
            lies_konfiguration(pfad)

    def test_eine_halbe_schreibweise_wird_gemeldet(self, ordner: Path) -> None:
        """Weder das eine noch das andere vollstaendig: Dann nennt die
        Meldung beide Schreibweisen, statt ein Feld zu vermissen."""
        pfad = schreibe(ordner, _mit_quader({"mittelpunkt_mm": [5, 5, 5], "kanten_mm": [4, 6, 2]}))
        with pytest.raises(ValueError, match="unten_mm"):
            lies_konfiguration(pfad)

    def test_beide_schreibweisen_zugleich_werden_gemeldet(self, ordner: Path) -> None:
        """Was gilt dann? Lieber eine Meldung als eine stille Wahl."""
        pfad = schreibe(
            ordner,
            _mit_quader(
                {
                    "unten_mm": [0, 0, 0],
                    "oben_mm": [10, 10, 10],
                    "mittelpunkt_mm": [5, 5, 5],
                    "achsen": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                    "kanten_mm": [4, 6, 2],
                }
            ),
        )
        with pytest.raises(ValueError):
            lies_konfiguration(pfad)


# --------------------------------------------------------------------------- #
# Markerdateien und unbekannte Auswahlarten
# --------------------------------------------------------------------------- #


def _mit_markerdatei(daten) -> None:
    daten["kraefte"][0]["auswahl"] = {"markerdatei": {"datei": "flaeche.stl"}}


def test_markerdatei_wird_relativ_zur_konfiguration_gelesen(ordner: Path) -> None:
    trimesh = pytest.importorskip("trimesh")
    punkte = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    netz = trimesh.Trimesh(vertices=punkte, faces=np.array([[0, 1, 2]]), process=False)
    netz.export(str(ordner / "flaeche.stl"))

    k = lies_konfiguration(schreibe(ordner, _mit_markerdatei))

    angabe = k.kraefte[0].auswahl
    assert angabe.art == "markerdatei"
    assert angabe.basis == ordner.resolve()
    # Die Auswahlen ohne Markerdatei bekommen keinen Ordner.
    assert k.lager[0].auswahl.basis is None

    drehung = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    verschiebung = np.array([0.0, 0.0, 2.0])
    auswahl = angabe.erzeuge("markiert", drehung, verschiebung)
    erwartet = punkte @ drehung.T + verschiebung
    assert np.allclose(np.asarray(auswahl.netz.vertices), erwartet)


def test_fehlende_markerdatei_wird_beim_erzeugen_gemeldet(ordner: Path) -> None:
    k = lies_konfiguration(schreibe(ordner, _mit_markerdatei))
    with pytest.raises(ValueError, match="gibt es nicht"):
        k.kraefte[0].auswahl.erzeuge("markiert", np.eye(3), np.zeros(3))


def _schreibe_marker_dreieck(pfad: Path) -> np.ndarray:
    """Eine Marker-STL mit Kantenlaenge 1 (Eckpunkte auf den Achsen)."""
    trimesh = pytest.importorskip("trimesh")
    punkte = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    netz = trimesh.Trimesh(vertices=punkte, faces=np.array([[0, 1, 2]]), process=False)
    netz.export(str(pfad))
    return punkte


@pytest.mark.parametrize(
    ("einheit", "faktor"), [("mm", 1.0), ("cm", 10.0), ("m", 1000.0), ("inch", 25.4)]
)
def test_markerdatei_wird_mit_der_bauraum_einheit_nach_mm_skaliert(
    ordner: Path, einheit: str, faktor: float
) -> None:
    """Die Marker-STL hat die Einheit des Bauraums; skaliert wird VOR Drehen/Verschieben."""
    punkte = _schreibe_marker_dreieck(ordner / "flaeche.stl")

    def aendern(daten) -> None:
        _mit_markerdatei(daten)
        daten["bauraum"]["einheit"] = einheit

    k = lies_konfiguration(schreibe(ordner, aendern))
    angabe = k.kraefte[0].auswahl
    assert angabe.marker_faktor_nach_mm == pytest.approx(faktor)

    drehung = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    verschiebung = np.array([5.0, 0.0, 2.0])
    auswahl = angabe.erzeuge("markiert", drehung, verschiebung)

    # Handrechnung: erst mal Faktor, dann drehen, dann verschieben. Mit der
    # Verschiebung vor der Skalierung kaeme etwas anderes heraus.
    erwartet = (punkte * faktor) @ drehung.T + verschiebung
    assert np.allclose(np.asarray(auswahl.netz.vertices), erwartet)
    if faktor != 1.0:
        falsch = (punkte @ drehung.T + verschiebung) * faktor
        assert not np.allclose(np.asarray(auswahl.netz.vertices), falsch)


def test_markerdatei_ohne_bauraum_einheit_bleibt_in_mm(ordner: Path) -> None:
    """Ohne `bauraum.einheit` (etwa STEP, der intern in mm vorliegt) gilt Faktor 1."""
    punkte = _schreibe_marker_dreieck(ordner / "flaeche.stl")

    k = lies_konfiguration(schreibe(ordner, _mit_markerdatei))

    angabe = k.kraefte[0].auswahl
    assert k.bauraum_einheit is None
    assert angabe.marker_faktor_nach_mm == 1.0
    auswahl = angabe.erzeuge("markiert", np.eye(3), np.zeros(3))
    assert np.allclose(np.asarray(auswahl.netz.vertices), punkte)


def test_die_einheit_betrifft_nur_markerdateien(ordner: Path) -> None:
    """Lager und Zylinder bleiben bitgleich; sie tragen den Faktor nicht."""
    k = lies_konfiguration(schreibe(ordner, lambda d: d["bauraum"].update(einheit="m")))
    assert k.lager[0].auswahl.marker_faktor_nach_mm == 1.0
    auswahl = k.lager[0].auswahl.erzeuge("lager", np.eye(3), np.zeros(3))
    assert np.allclose(auswahl.mittelpunkt_mm, [10.0, 20.0, 5.0])


_STEP_KOPF = "ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\n"
_STEP_FUSS = "ENDSEC;\nEND-ISO-10303-21;\n"
_STEP_ZOLL = "#1=( CONVERSION_BASED_UNIT('INCH',#2) LENGTH_UNIT() NAMED_UNIT(#3) );\n"
_STEP_MM = "#1=( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );\n"


def _schreibe_step_text(pfad: Path, einheitszeile: str) -> Path:
    """Ein STEP-Text, der nur die Laengeneinheit traegt (mehr liest `lies_step_einheit` nicht)."""
    pfad.write_text(_STEP_KOPF + einheitszeile + _STEP_FUSS, encoding="utf-8")
    return pfad


def _mit_step_und_marker(dateiname: str, einheit: str | None = None):
    def aendern(daten) -> None:
        _mit_markerdatei(daten)
        daten["bauraum"]["datei"] = dateiname
        if einheit is not None:
            daten["bauraum"]["einheit"] = einheit

    return aendern


def _zaehle_step_aufrufe(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Ersetzt `lies_step_einheit` im Leser durch eine zaehlende Hülle des Originals."""
    from voxwerk.config import lesen

    original = lesen.lies_step_einheit
    aufrufe: list[Path] = []

    def zaehlend(pfad: Path):
        aufrufe.append(pfad)
        return original(pfad)

    monkeypatch.setattr(lesen, "lies_step_einheit", zaehlend)
    return aufrufe


@pytest.mark.parametrize("dateiname", ["bauteil.step", "bauteil.STP", "bauteil.Step"])
def test_markerdatei_step_in_zoll_ohne_bauraum_einheit_gibt_faktor_25_4(
    ordner: Path, monkeypatch: pytest.MonkeyPatch, dateiname: str
) -> None:
    """Das STEP wird vom Lader auf mm umgerechnet, die Marker-STL aus demselben CAD
    liegt aber ebenfalls in Zoll: Die Einheit kommt aus der STEP-Datei."""
    _schreibe_step_text(ordner / dateiname, _STEP_ZOLL)
    aufrufe = _zaehle_step_aufrufe(monkeypatch)

    k = lies_konfiguration(schreibe(ordner, _mit_step_und_marker(dateiname)))

    assert k.bauraum_einheit is None  # die Konfiguration selbst bleibt unveraendert
    assert k.kraefte[0].auswahl.marker_faktor_nach_mm == pytest.approx(25.4)
    assert k.marker_einheit == "inch"
    assert k.marker_einheit_quelle == "STEP-Datei"
    assert len(aufrufe) == 1


def test_markerdatei_step_in_mm_gibt_faktor_1(ordner: Path) -> None:
    _schreibe_step_text(ordner / "bauteil.step", _STEP_MM)

    k = lies_konfiguration(schreibe(ordner, _mit_step_und_marker("bauteil.step")))

    assert k.kraefte[0].auswahl.marker_faktor_nach_mm == 1.0
    assert k.marker_einheit == "mm"
    assert k.marker_einheit_quelle == "STEP-Datei"


def test_bauraum_einheit_in_der_yaml_hat_vorrang_vor_der_step_einheit(
    ordner: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _schreibe_step_text(ordner / "bauteil.step", _STEP_ZOLL)
    aufrufe = _zaehle_step_aufrufe(monkeypatch)

    k = lies_konfiguration(schreibe(ordner, _mit_step_und_marker("bauteil.step", "cm")))

    assert k.kraefte[0].auswahl.marker_faktor_nach_mm == pytest.approx(10.0)
    assert k.marker_einheit == "cm"
    assert k.marker_einheit_quelle == "bauraum.einheit"
    assert aufrufe == []  # die STEP-Datei wird dafuer nicht geoeffnet


def test_ohne_markerdatei_wird_die_step_datei_nicht_geoeffnet(
    ordner: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ein Dummy ohne jede Einheit: Wuerde er gelesen, bräche das Lesen ab.
    (ordner / "bauteil.step").write_text("", encoding="utf-8")
    aufrufe = _zaehle_step_aufrufe(monkeypatch)

    k = lies_konfiguration(schreibe(ordner, lambda d: d["bauraum"].update(datei="bauteil.step")))

    assert aufrufe == []
    assert k.marker_einheit is None
    assert k.marker_einheit_quelle is None
    assert k.kraefte[0].auswahl.marker_faktor_nach_mm == 1.0


def test_markerdatei_mit_nicht_lesbarer_step_einheit_bricht_ab(ordner: Path) -> None:
    (ordner / "bauteil.step").write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"bestimmbar.*bauraum\.einheit"):
        lies_konfiguration(schreibe(ordner, _mit_step_und_marker("bauteil.step")))


def test_markerdatei_bei_fehlender_step_datei_laesst_den_bestehenden_fehlerpfad_entscheiden(
    ordner: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Das Fehlen der Datei meldet später der Lader ("gibt es nicht"), nicht das Lesen."""
    aufrufe = _zaehle_step_aufrufe(monkeypatch)

    k = lies_konfiguration(schreibe(ordner, _mit_step_und_marker("gibtsnicht.step")))

    assert aufrufe == []
    assert k.marker_einheit is None


def test_markerdatei_mit_stl_bauraum_ohne_einheit_bleibt_wie_bisher(ordner: Path) -> None:
    """Bei einem Bauraum ohne Einheitenangabe in der Datei (STL) ändert sich nichts."""
    k = lies_konfiguration(schreibe(ordner, _mit_markerdatei))

    assert k.kraefte[0].auswahl.marker_faktor_nach_mm == 1.0
    assert k.marker_einheit is None


def test_markerdatei_mit_bauraum_einheit_meldet_die_einheit_aus_der_yaml(ordner: Path) -> None:
    def aendern(daten) -> None:
        _mit_markerdatei(daten)
        daten["bauraum"]["einheit"] = "zoll"

    k = lies_konfiguration(schreibe(ordner, aendern))

    assert k.marker_einheit == "zoll"
    assert k.marker_einheit_quelle == "bauraum.einheit"


def test_unbekannte_auswahlart_nennt_die_art() -> None:
    from voxwerk.config.lesen import AuswahlAngabe

    angabe = AuswahlAngabe(art="kugel", werte={})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Unbekannte Auswahlart 'kugel'.*markerdatei"):
        angabe.erzeuge("probe", np.eye(3), np.zeros(3))
