"""Tests zum Einlesen der Geometrie und zum Aufbau der Aufgabe.

Das ist der Schritt, der alles verbindet: aus Konfigurationsdatei und Bauteil
wird eine geprueft gueltige `Aufgabe`, und die laesst sich loesen. Hier greifen
die Pruefregeln des Konzepts, die Geometrie brauchen.

Der Pruefkoerper ist bewusst klein. Die Voxelisierung mit der genauen Regel
("mindestens die Haelfte des Volumens") kostet Zeit, weil jeder Randvoxel
abgetastet wird.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from strukturoptimierer.config import lies_konfiguration  # noqa: E402
from strukturoptimierer.fem.operator import FEOperator, simp_skalierung  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import (  # noqa: E402
    baue_aufgabe,
    referenzvoxelisierung,
)
from strukturoptimierer.geometry_in.laden import (  # noqa: E402
    lade_geometrie,
    lies_step_einheit,
)
from strukturoptimierer.material import steifigkeit  # noqa: E402

# Pruefkoerper: Platte mit zwei durchgehenden Bohrungen, wie im Beispiel des
# Konzepts, nur kleiner.
PLATTE = (24.0, 14.0, 6.0)
LOCH_RADIUS = 2.0
LOCH_LINKS = (5.0, 7.0)
LOCH_RECHTS = (19.0, 7.0)
VOXEL = 1.5

MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""


def baue_platte() -> trimesh.Trimesh:
    """Platte mit zwei durchgehenden Bohrungen, Unterseite auf z = 0."""
    platte = trimesh.creation.box(extents=PLATTE)
    platte.apply_translation([PLATTE[0] / 2, PLATTE[1] / 2, PLATTE[2] / 2])
    loecher = []
    for x, y in (LOCH_LINKS, LOCH_RECHTS):
        loch = trimesh.creation.cylinder(radius=LOCH_RADIUS, height=PLATTE[2] * 3, sections=64)
        loch.apply_translation([x, y, PLATTE[2] / 2])
        loecher.append(loch)
    return trimesh.boolean.difference([platte, *loecher], engine="manifold")


def konfigurationstext(**ersetzungen) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "platte.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}
            ],
            "richtung_wahl": "flach",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [
            {
                "name": "loch_links",
                "auswahl": {
                    "zylinder": {
                        "mittelpunkt_mm": [*LOCH_LINKS, PLATTE[2] / 2],
                        "achse": [0, 0, 1],
                        "radius_mm": LOCH_RADIUS,
                        "laenge_mm": PLATTE[2],
                    }
                },
            }
        ],
        "kraefte": [
            {
                "name": "last_rechts",
                "lastfall": 1,
                "auswahl": {
                    "zylinder": {
                        "mittelpunkt_mm": [*LOCH_RECHTS, PLATTE[2] / 2],
                        "achse": [0, 0, 1],
                        "radius_mm": LOCH_RADIUS,
                        "laenge_mm": PLATTE[2],
                    }
                },
                "kraft_N": [0, -80, 0],
            }
        ],
        "geschuetzt": [
            {
                "name": "wandung_links",
                "auswahl": {
                    "hohlzylinder": {
                        "mittelpunkt_mm": [*LOCH_LINKS, PLATTE[2] / 2],
                        "achse": [0, 0, 1],
                        "innen_radius_mm": LOCH_RADIUS,
                        "aussen_radius_mm": LOCH_RADIUS + 2.0,
                        "laenge_mm": PLATTE[2],
                    }
                },
            }
        ],
    }
    for pfad, wert in ersetzungen.items():
        teile = pfad.split(".")
        ziel = daten
        for teil in teile[:-1]:
            ziel = ziel[teil]
        ziel[teile[-1]] = wert
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def projekt(tmp_path_factory) -> Path:
    """Ein Projektordner mit Bauteil, Material und Konfiguration."""
    ordner = tmp_path_factory.mktemp("aufbau")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_platte().export(str(ordner / "platte.stl"))
    (ordner / "lauf.yaml").write_text(konfigurationstext(), encoding="utf-8")
    return ordner


@pytest.fixture(scope="module")
def aufbau(projekt: Path):
    return baue_aufgabe(lies_konfiguration(projekt / "lauf.yaml"))


# --------------------------------------------------------------------------- #
# Geometrie einlesen
# --------------------------------------------------------------------------- #


def test_stl_braucht_eine_einheit(projekt: Path) -> None:
    """Konzept: "ist sie unbekannt, bricht der Lauf ab".

    STL traegt keine Einheit. Millimeter stillschweigend anzunehmen waere
    genau der stille Standardwert, den das Konzept ausschliesst.
    """
    with pytest.raises(ValueError, match="fehlt die Laengeneinheit"):
        lade_geometrie(projekt / "platte.stl")


@pytest.mark.parametrize(("einheit", "faktor"), [("mm", 1.0), ("cm", 10.0), ("zoll", 25.4)])
def test_einheit_wird_umgerechnet(projekt: Path, einheit: str, faktor: float) -> None:
    geladen = lade_geometrie(projekt / "platte.stl", einheit=einheit)
    assert geladen.abmessungen_mm[0] == pytest.approx(PLATTE[0] * faktor, rel=1e-9)
    assert geladen.einheit_quelle == "angegeben"


def test_unbekannte_einheit_wird_gemeldet(projekt: Path) -> None:
    with pytest.raises(ValueError, match="Unbekannte Laengeneinheit"):
        lade_geometrie(projekt / "platte.stl", einheit="ellen")


def test_unbekanntes_format_wird_gemeldet(projekt: Path) -> None:
    pfad = projekt / "platte.iges"
    pfad.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="Unbekanntes Format"):
        lade_geometrie(pfad)


def test_fehlende_datei_wird_gemeldet(projekt: Path) -> None:
    with pytest.raises(ValueError, match="gibt es nicht"):
        lade_geometrie(projekt / "gibtsnicht.stl")


def baue_step_quader(ziel: Path, laenge: float, breite: float, hoehe: float) -> Path:
    """Erzeugt eine STEP-Datei -- mit Gmsh als eigenem Programm.

    Auch die Tests kommen ohne `import gmsh` aus. Sonst haengt die Testsuite
    an genau dem Modul, das die Engine aus Lizenzgruenden meidet, und bricht,
    sobald jemand es aus der Umgebung nimmt.
    """
    from strukturoptimierer.validation.gmsh import gmsh_benutzbar, rufe_gmsh

    grund = gmsh_benutzbar()
    if grund is not None:
        pytest.skip(f"Gmsh antwortet nicht: {grund}")
    skript = ziel.with_suffix(".geo")
    skript.write_text(
        "\n".join(
            [
                'SetFactory("OpenCASCADE");',
                f"Box(1) = {{0,0,0, {laenge},{breite},{hoehe}}};",
                f'Save "{ziel.as_posix()}";',
                "",
            ]
        ),
        encoding="utf-8",
    )
    rufe_gmsh([str(skript), "-0", "-v", "0"], ziel.parent)
    return ziel


def test_step_einheit_wird_aus_der_datei_gelesen(projekt: Path) -> None:
    """Konzept: "Die Laengeneinheit wird aus der Datei gelesen"."""
    step = baue_step_quader(projekt / "quader.step", 10, 6, 4)

    name, faktor = lies_step_einheit(step)
    assert (name, faktor) == ("mm", 1.0)

    geladen = lade_geometrie(step, netzfeinheit_mm=1.0)
    assert geladen.einheit_quelle == "aus der Datei gelesen"
    assert geladen.cad_volumen_mm3 == pytest.approx(240.0, rel=1e-9)
    assert np.allclose(geladen.abmessungen_mm, [10.0, 6.0, 4.0], atol=1e-6)


def test_widerspruechliche_einheit_wird_gemeldet(projekt: Path) -> None:
    """Steht in der Datei etwas anderes als in der Konfiguration, ist eines falsch."""
    step = baue_step_quader(projekt / "quader2.step", 10, 6, 4)
    with pytest.raises(ValueError, match="Eine der beiden Angaben ist falsch"):
        lade_geometrie(step, einheit="zoll", netzfeinheit_mm=1.0)


def test_datei_ohne_einheitenangabe_wird_gemeldet(projekt: Path) -> None:
    pfad = projekt / "ohne_einheit.step"
    pfad.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n")
    with pytest.raises(ValueError, match="keine Laengeneinheit"):
        lies_step_einheit(pfad)


# --------------------------------------------------------------------------- #
# Aufbau
# --------------------------------------------------------------------------- #


def test_aufbau_liefert_eine_gueltige_aufgabe(aufbau) -> None:
    a = aufbau.aufgabe
    assert a.gitter.h_mm == VOXEL
    assert a.zonen.nel == a.gitter.nel
    assert a.zonen.n_aktiv > 0
    assert np.count_nonzero(a.zonen.fest) > 0
    assert np.count_nonzero(a.zonen.leer) > 0
    assert a.gesperrte_dofs.size > 0
    assert len(a.lastfaelle) == 1


def test_bettebene_liegt_bei_z_null(aufbau) -> None:
    """Das Bauteil steht auf dem Bett, nicht darunter und nicht darueber."""
    hoehen = aufbau.system.punkt_hin(np.asarray(aufbau.geometrie.netz.vertices))[:, 2]
    assert hoehen.min() == pytest.approx(0.0, abs=1e-9)
    assert hoehen.max() == pytest.approx(PLATTE[2], rel=1e-9)


def test_voxelvolumen_passt_zum_bauteil(aufbau) -> None:
    """Konzept: Die Abweichung zwischen Voxelmodell und CAD gehoert in den Bericht."""
    exakt = PLATTE[0] * PLATTE[1] * PLATTE[2] - 2 * np.pi * LOCH_RADIUS**2 * PLATTE[2]
    assert aufbau.voxelisierung.voxelvolumen_mm3 == pytest.approx(exakt, rel=0.08)
    assert abs(aufbau.volumenabweichung) < 0.08


def test_geschuetzte_zone_liegt_um_das_linke_loch(aufbau) -> None:
    mitten = aufbau.aufgabe.gitter.elementmittelpunkte()[aufbau.aufgabe.zonen.fest]
    abstand = np.linalg.norm(mitten[:, :2] - np.array(LOCH_LINKS), axis=1)
    assert abstand.min() >= LOCH_RADIUS - 1e-9
    assert abstand.max() <= LOCH_RADIUS + 2.0 + 1e-9


def test_geschuetzte_elemente_sind_keine_variablen(aufbau) -> None:
    """Konzept: feste Elemente sind keine Entwurfsvariablen und zaehlen nicht zum Volumen."""
    z = aufbau.aufgabe.zonen
    assert not np.any(z.aktiv & z.fest)
    assert z.n_aktiv + int(np.count_nonzero(z.fest)) == int(np.count_nonzero(z.materiell))


def test_lager_sitzt_an_der_linken_bohrung(aufbau) -> None:
    knoten = np.unique(aufbau.aufgabe.gesperrte_dofs // 3)
    koordinaten = aufbau.aufgabe.gitter.knotenkoordinaten()[knoten]
    abstand = np.linalg.norm(koordinaten[:, :2] - np.array(LOCH_LINKS), axis=1)
    assert np.all(np.abs(abstand - LOCH_RADIUS) <= VOXEL + 1e-9)
    # Alle drei Freiheitsgrade je Knoten.
    assert aufbau.aufgabe.gesperrte_dofs.size == 3 * knoten.size


def test_last_hat_die_vorgegebene_resultierende(aufbau) -> None:
    """Konzept: "Die Summe der Knotenkraefte ... stimmen mit der Eingabe ueberein"."""
    kraft = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3).sum(axis=0)
    assert np.allclose(kraft, [0.0, -80.0, 0.0], atol=1e-9)


def test_last_greift_nur_an_der_rechten_bohrung_an(aufbau) -> None:
    vektor = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3)
    belegt = np.flatnonzero(np.abs(vektor).sum(axis=1) > 0)
    koordinaten = aufbau.aufgabe.gitter.knotenkoordinaten()[belegt]
    abstand = np.linalg.norm(koordinaten[:, :2] - np.array(LOCH_RECHTS), axis=1)
    assert np.all(np.abs(abstand - LOCH_RADIUS) <= VOXEL + 1e-9)


def test_massen_folgen_der_regel_des_konzepts(aufbau) -> None:
    """Zielmasse gilt nur fuer den Entwurfsraum, geschuetzte Masse kommt dazu."""
    a = aufbau.aufgabe
    dichte = a.material.dichte_t_mm3
    v = a.gitter.elementvolumen_mm3
    assert a.entwurfsraum_masse_t() == pytest.approx(a.zonen.n_aktiv * v * dichte)
    assert a.geschuetzte_masse_t() == pytest.approx(
        int(np.count_nonzero(a.zonen.fest)) * v * dichte
    )
    assert a.zielmasse_t() == pytest.approx(a.entwurfsraum_masse_t() * 0.5)
    assert a.gesamtmasse_t() == pytest.approx(a.zielmasse_t() + a.geschuetzte_masse_t())


# --------------------------------------------------------------------------- #
# Der erste vollstaendige Lauf
# --------------------------------------------------------------------------- #


def test_die_aufgabe_laesst_sich_loesen(aufbau) -> None:
    """Von der YAML-Datei bis zur Verschiebung -- und das Ergebnis haelt das Gleichgewicht."""
    a = aufbau.aufgabe
    operator = FEOperator(a.gitter, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs)
    dichte = a.zonen.volle_dichte(np.full(a.zonen.n_aktiv, 0.5))
    skalierung = simp_skalierung(dichte)
    kraft = a.lastfaelle[0].kraft_N

    u = operator.loese(skalierung, kraft, verfahren="direkt")
    assert np.all(np.isfinite(u))
    assert np.any(u != 0.0)

    nachgiebigkeit = float(kraft @ u)
    assert nachgiebigkeit > 0.0

    # Konzept: "Pruefung nach jeder Loesung: Summe der Reaktionskraefte gleich
    # Summe der Lasten."
    knotenkraefte = operator.reaktionskraefte(skalierung, u)
    reaktion = knotenkraefte[a.gesperrte_dofs].reshape(-1, 3).sum(axis=0)
    last = kraft.reshape(-1, 3).sum(axis=0)
    assert np.allclose(reaktion, -last, atol=1e-6 * max(np.linalg.norm(last), 1.0))

    # An den gesperrten Freiheitsgraden darf sich nichts bewegen.
    assert np.allclose(u[a.gesperrte_dofs], 0.0, atol=1e-12)


def test_mehr_material_macht_steifer(aufbau) -> None:
    a = aufbau.aufgabe
    operator = FEOperator(a.gitter, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs)
    kraft = a.lastfaelle[0].kraft_N
    wenig = operator.loese(
        simp_skalierung(a.zonen.volle_dichte(np.full(a.zonen.n_aktiv, 0.3))), kraft, "direkt"
    )
    viel = operator.loese(
        simp_skalierung(a.zonen.volle_dichte(np.full(a.zonen.n_aktiv, 0.9))), kraft, "direkt"
    )
    assert float(kraft @ viel) < float(kraft @ wenig)


# --------------------------------------------------------------------------- #
# Pruefregeln, die Geometrie brauchen
# --------------------------------------------------------------------------- #


def test_bettflaeche_mit_falscher_normale_wird_gemeldet(projekt: Path) -> None:
    """Konzept, "Typische Fehler": Das Bauteil stuende auf dem Kopf."""
    pfad = projekt / "falschrum.yaml"
    pfad.write_text(
        konfigurationstext(
            **{
                "druck.druckrichtungen": [
                    {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, -1]}}
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="auf dem Kopf"):
        baue_aufgabe(lies_konfiguration(pfad))


def test_auswahl_im_leeren_wird_gemeldet(projekt: Path) -> None:
    """Konzept: "jede Auswahl trifft Material"."""
    pfad = projekt / "daneben.yaml"
    pfad.write_text(
        konfigurationstext(
            **{
                "lager": [
                    {
                        "name": "ins_leere",
                        "auswahl": {
                            "zylinder": {
                                "mittelpunkt_mm": [500, 500, 3],
                                "achse": [0, 0, 1],
                                "radius_mm": 2.0,
                                "laenge_mm": 6.0,
                            }
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="ins_leere"):
        baue_aufgabe(lies_konfiguration(pfad))


def test_geschuetzter_bereich_ausserhalb_wird_gemeldet(projekt: Path) -> None:
    """Konzept: "Geschuetzte Bereiche ... ueberlappen den Entwurfsraum"."""
    pfad = projekt / "geschuetzt_daneben.yaml"
    pfad.write_text(
        konfigurationstext(
            **{
                "geschuetzt": [
                    {
                        "name": "im_loch",
                        "auswahl": {
                            "quader": {
                                "unten_mm": [LOCH_LINKS[0] - 1.0, LOCH_LINKS[1] - 1.0, 1.0],
                                "oben_mm": [LOCH_LINKS[0] + 1.0, LOCH_LINKS[1] + 1.0, 5.0],
                            }
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="im_loch"):
        baue_aufgabe(lies_konfiguration(pfad))


def test_volumenauswahl_als_lager_wird_gemeldet(projekt: Path) -> None:
    """Lager wirken auf Knoten und brauchen deshalb eine Flaechenauswahl."""
    pfad = projekt / "falsche_art.yaml"
    pfad.write_text(
        konfigurationstext(
            **{
                "lager": [
                    {
                        "name": "falsche_art",
                        "auswahl": {"quader": {"unten_mm": [0, 0, 0], "oben_mm": [4, 4, 4]}},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Volumenauswahl"):
        baue_aufgabe(lies_konfiguration(pfad))


def test_kurzsimulation_verweist_auf_die_kurzrechnung(projekt: Path) -> None:
    """Geraten wird nicht -- der Aufbau waehlt keine Druckrichtung.

    **Der Test hiess einmal `..._mit_hinweis_auf_m7_ab` und pruefte auf den
    Text "M7".** Solange die Kurzrechnung fehlte, stimmte das. Seit es sie
    gibt, nennt die Meldung sie beim Namen -- und ein Test auf die
    Meilensteinnummer waere gruen geblieben, waehrend der Satz inhaltlich
    falsch wurde. Geprueft wird deshalb die Sache: dass der Aufbau auf die
    Kurzrechnung verweist und die Wahl beim Nutzer laesst.
    """
    pfad = projekt / "kurzsim.yaml"
    pfad.write_text(
        konfigurationstext(
            **{
                "druck.druckrichtungen": [
                    {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}},
                    {"name": "hochkant", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 1, 0]}},
                ],
                "druck.richtung_wahl": "kurzsimulation",
            }
        ),
        encoding="utf-8",
    )
    konfiguration = lies_konfiguration(pfad)
    with pytest.raises(ValueError, match="Kurzrechnung") as fehler:
        baue_aufgabe(konfiguration)
    # Die Meldung muss sagen, **was zu tun ist**, und beide Namen nennen.
    text = str(fehler.value)
    assert "ausrichtung" in text
    assert "flach" in text and "hochkant" in text
    assert "M7" not in text
    # Mit ausdruecklich genannter Flaeche geht es.
    assert baue_aufgabe(konfiguration, bettflaeche="flach").bettflaeche.name == "flach"


def test_schwebende_geschuetzte_zone_wird_vor_dem_lauf_gemeldet(projekt: Path) -> None:
    """Eine Vorgabe, die der Optimierer nicht erfuellen kann, soll er nicht erst
    nach einem Lauf erfahren.

    Gebraucht wird dafuer ein Loch, das die 45-Grad-Treppe **nicht** mehr
    ueberbruecken kann. Nachgemessen an gestellten Loechern, Zahl der
    unerreichbaren Elemente:

        Lochbreite   0 Grad   45 Grad
          2 Voxel       87        0
          3 Voxel       81        3
          9 Voxel      180       12

    Bei 45 Grad springt die Treppe je Schicht ein Voxel nach innen und schliesst
    eine zwei Voxel breite Luecke vollstaendig -- deshalb schwebt an den
    2,67 Voxel breiten Loechern der uebrigen Tests nichts. Hier steht deshalb
    ein Loch von 10 mm bei 1,5 mm Voxelkante.

    Am Testteil des Nutzers ist genau das passiert, und gemerkt hat es erst die
    Netzpruefung nach 27 Minuten Rechnen (siehe `befunde.md`, "Eine schwebende
    geschuetzte Zone verankerte eine Bruecke").
    """
    mitte = (PLATTE[0] / 2, PLATTE[1] / 2)
    platte = trimesh.creation.box(extents=PLATTE)
    platte.apply_translation([PLATTE[0] / 2, PLATTE[1] / 2, PLATTE[2] / 2])
    loch = trimesh.creation.cylinder(radius=5.0, height=PLATTE[2] * 3, sections=64)
    loch.apply_translation([*mitte, PLATTE[2] / 2])
    netz = trimesh.boolean.difference([platte, loch], engine="manifold")
    netz.export(projekt / "grossloch.stl")

    pfad = projekt / "schwebend.yaml"
    pfad.write_text(
        konfigurationstext(
            **{
                "bauraum.datei": "grossloch.stl",
                "druck.druckrichtungen": [
                    {"name": "hochkant", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 1, 0]}}
                ],
                "druck.richtung_wahl": "hochkant",
                "geschuetzt": [
                    {
                        "name": "wandung_grossloch",
                        "auswahl": {
                            "hohlzylinder": {
                                "mittelpunkt_mm": [*mitte, PLATTE[2] / 2],
                                "achse": [0, 0, 1],
                                "innen_radius_mm": 5.0,
                                "aussen_radius_mm": 6.5,
                                "laenge_mm": PLATTE[2],
                            }
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    aufbau = baue_aufgabe(lies_konfiguration(pfad))
    schwebt = [w for w in aufbau.warnungen if "schwebt" in w]
    assert schwebt, aufbau.warnungen
    assert "wandung_grossloch" in schwebt[0]
    assert "hochkant" in schwebt[0]


def test_liegend_schwebt_nichts(projekt: Path) -> None:
    """Gegenprobe. Ohne sie wuerde der Test oben auch bei einer Warnung
    bestehen, die immer kommt."""
    aufbau = baue_aufgabe(lies_konfiguration(projekt / "lauf.yaml"))
    assert not [w for w in aufbau.warnungen if "schwebt" in w], aufbau.warnungen


def test_unbekannte_bettflaeche_wird_gemeldet(projekt: Path) -> None:
    konfiguration = lies_konfiguration(projekt / "lauf.yaml")
    with pytest.raises(ValueError, match="schraeg"):
        baue_aufgabe(konfiguration, bettflaeche="schraeg")


# --------------------------------------------------------------------------- #
# Eine Voxelisierung fuer mehrere Bauteillagen
# --------------------------------------------------------------------------- #


def test_eine_wiederverwendete_referenz_liefert_dasselbe(projekt: Path) -> None:
    """Der Zweck der Sache: schneller, aber nicht anders.

    Die Voxelisierung kostet je Bauteillage Minuten (am Testteil des Nutzers
    5 bis 32). Bei achsparalleler Bettnormale laesst sie sich umsortieren
    statt neu rechnen -- und muss dabei auf das Element dasselbe ergeben.
    """
    konfiguration = lies_konfiguration(projekt / "lauf.yaml")
    netz = lade_geometrie(konfiguration.bauraum_datei, einheit=konfiguration.bauraum_einheit).netz
    referenz = referenzvoxelisierung(netz, konfiguration.voxelgroesse_mm)

    ohne = baue_aufgabe(konfiguration)
    mit = baue_aufgabe(konfiguration, referenz=referenz)

    assert mit.aufgabe.gitter == ohne.aufgabe.gitter
    assert np.array_equal(mit.aufgabe.zonen.aktiv, ohne.aufgabe.zonen.aktiv)
    assert np.array_equal(mit.aufgabe.zonen.fest, ohne.aufgabe.zonen.fest)
    assert np.array_equal(mit.aufgabe.zonen.leer, ohne.aufgabe.zonen.leer)
    assert np.array_equal(mit.aufgabe.gesperrte_dofs, ohne.aufgabe.gesperrte_dofs)


def test_eine_referenz_mit_falscher_voxelkante_wird_abgelehnt(projekt: Path) -> None:
    """Kein stilles falsches Ergebnis: Die Zonen haengen am Gitter."""
    konfiguration = lies_konfiguration(projekt / "lauf.yaml")
    netz = lade_geometrie(konfiguration.bauraum_datei, einheit=konfiguration.bauraum_einheit).netz
    falsch = referenzvoxelisierung(netz, konfiguration.voxelgroesse_mm * 2.0)
    with pytest.raises(ValueError, match="Voxelkante"):
        baue_aufgabe(konfiguration, referenz=falsch)


def test_eine_referenz_von_einem_anderen_bauteil_wird_abgelehnt(projekt: Path) -> None:
    """Das Netzvolumen ist der Fingerabdruck -- billig, aber scharf."""
    konfiguration = lies_konfiguration(projekt / "lauf.yaml")
    fremd = trimesh.creation.box(extents=(7.0, 11.0, 13.0))
    falsch = referenzvoxelisierung(fremd, konfiguration.voxelgroesse_mm)
    with pytest.raises(ValueError, match="anderen Bauteil"):
        baue_aufgabe(konfiguration, referenz=falsch)
