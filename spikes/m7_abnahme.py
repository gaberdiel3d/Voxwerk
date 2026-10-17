"""Die Abnahme von M7: Sagt die Kurzrechnung die bessere Ausrichtung voraus?

Konzept, "Zusatzfunktion", Abschnitt "Offen": "Der Versagensindex am vollen
Bauraum ist nicht der Index am optimierten Bauteil. Die Rangfolge kann sich
nach der Optimierung aendern. Abnahmekriterium fuer M7: Bei drei bis fuenf
Testteilen stimmt die vorhergesagte beste Ausrichtung mit dem Ergebnis eines
vollen Optimierungslaufs je Ausrichtung ueberein, **oder die Abweichung wird
dokumentiert**."

Der letzte Halbsatz ist nicht die Hintertuer, sondern der Kern: Das Konzept
rechnet damit, dass die Kurzrechnung danebenliegen kann, und verlangt, dass
man es dann weiss und aufschreibt.

**Gerechnet wird ohne Festigkeitsbedingung** (Entscheidung des Nutzers,
17.10.2026). Das trennt die Frage "welche Ausrichtung ist besser" von dem,
was die Bedingung tut -- und die kann einen Entwurf zerstoeren, wenn sie beim
bestellten Volumen unerfuellbar ist (gemessen Nachweisindex 14,655 statt
1,224 ohne sie). **Ein Teil laeuft zusaetzlich mit Bedingung**, als
Gegenprobe darauf, ob sie die Rangfolge ueberhaupt dreht.

**Das 10-Prozent-Band wird erhoben, nicht geeicht.** Es greift nur bei einem
Beinahe-Gleichstand; ob die Teile einen hergeben, steht vorher nicht fest.
Die Abstaende werden deshalb berichtet, und wenn keiner knapp ausgeht, heisst
das Ergebnis "an dieser Messreihe nicht abstimmbar" -- und nicht eine Zahl,
die aus einem Kunstfall stammt.

**Die Teile sind bemasst.** `_bemassung` verlangt mindestens rund 31 Elemente
ueber die Bauteilhoehe, damit die Optimierungslaeufe etwas aussagen; die
Kurzrechnung braucht zusaetzlich, dass nach dem Vergroebern und dem Ausnehmen
der Lasteinleitungszonen noch Elemente uebrig sind. Beides wird vor dem
Rechnen geprueft, nicht danach bedauert.

Die Ergebnisse werden **zeilenweise** geschrieben: Der ganze Durchgang dauert
Stunden, und ein Abbruch soll nicht alles kosten.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import trimesh  # noqa: E402
from _bemassung import bemassung  # noqa: E402

from strukturoptimierer.config.lesen import lies_konfiguration  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from strukturoptimierer.manufacturing.orientation import kurzrechnung  # noqa: E402
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402
from strukturoptimierer.strength import pruefe_festigkeit  # noqa: E402

VORLAGE = """version: 1
bauraum:
  datei: bauteil.stl
  einheit: mm
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 6
  min_durchmesser_xy_mm: {d_min}
  druckrichtungen:
{richtungen}
  richtung_wahl: kurzsimulation
material: pla_basic
voxelgroesse_mm: {h}
ziel:
  gewichtsreduktion: {{prozent: 50}}
lager:
  - name: einspannung
    auswahl:
      ebene: {{punkt_mm: [0, 0, 0], normale: [-1, 0, 0]}}
kraefte:
  - name: last
    lastfall: 1
    auswahl:
      ebene: {{punkt_mm: [{lx}, 0, 0], normale: [1, 0, 0]}}
    kraft_N: [{fx}, {fy}, {fz}]
experte: {{}}
"""


@dataclass(frozen=True)
class Teil:
    """Ein Testteil samt seiner Kandidaten."""

    name: str
    netz: object
    laenge_mm: float
    kraft: tuple[float, float, float]
    richtungen: tuple[tuple[str, tuple[float, float, float]], ...]
    h_mm: float
    d_min_mm: float


def _quader(lx, ly, lz):
    netz = trimesh.creation.box(extents=(lx, ly, lz))
    netz.apply_translation([lx / 2, ly / 2, lz / 2])
    return netz


def _winkel(arm, breite, dicke):
    """Ein L: ein liegender und ein stehender Schenkel."""
    liegend = _quader(arm, breite, dicke)
    stehend = _quader(dicke, breite, arm)
    return trimesh.util.concatenate([liegend, stehend]).convex_hull.union(
        trimesh.util.concatenate([liegend, stehend])
    )


def teile() -> list[Teil]:
    """Drei Teile, die sich im Lastpfad unterscheiden.

    **Warum sie wuerfelnah sind, obwohl das die Ausrichtungsfrage
    abschwaecht.** Der erste Entwurf nahm flache Quader (64 x 34 x 20) -- die
    Frage "flach oder hochkant" ist dort am interessantesten. Der Rauchtest
    zeigte, warum das nicht geht:

        flach:    Hoehe 36,0 mm -> 14,2 %  ok
        hochkant: Hoehe 22,0 mm -> 23,3 %  UEBERLASTET

    Beim Drehen wird eine andere Kante zur "Bauteilhoehe" der
    Bemassungsregel. Ein Vergleich zweier Ausrichtungen taugt aber nur, wenn
    **beide** gueltig sind -- sonst steht ein konvergierter Lauf gegen einen,
    der pendelt. Fuer die Abnahme muss deshalb die **kleinste** Kante die
    Regel erfuellen, nicht die kleinste in der Ebene: mindestens rund 30
    Voxel in allen drei Richtungen.

    Darin steckt eine Spannung, die der Befund festhaelt: Gerade bei flachen
    Teilen ist die Ausrichtungsfrage am interessantesten -- und gerade dort
    ist eine der Lagen nicht sauber zu rechnen.

    Drei statt fuenf Teile, weil das Konzept "drei bis fuenf" sagt und ein
    belastbarer Vergleich an dreien mehr wert ist als ein hinkender an fuenf.
    """
    xy = (("flach", (0.0, 0.0, 1.0)), ("hochkant", (1.0, 0.0, 0.0)))
    quer = (("flach", (0.0, 0.0, 1.0)), ("seitlich", (0.0, 1.0, 0.0)))
    return [
        Teil("kragarm_biegung", _quader(48, 32, 32), 48, (0, 0, -400), xy, 1.0, 3.0),
        Teil("kragarm_zug", _quader(48, 32, 32), 48, (800, 0, 0), xy, 1.0, 3.0),
        Teil("balken_quer", _quader(44, 34, 34), 44, (0, -400, 0), quer, 1.0, 3.0),
    ]


def pruefe_alle_ausrichtungen(ordner: Path) -> list[str]:
    """Jede Ausrichtung jedes Teils gegen die Bemassungsregel, **vor** dem Lauf.

    Das ist die Lehre aus dem Rauchtest, maschinell gemacht statt erinnert:
    Es genuegt nicht, ein Teil in **einer** Lage zu pruefen. Gemeldet wird
    alles auf einmal, damit nicht nach jeder Korrektur ein neuer Durchgang
    noetig ist.
    """
    zeilen = []
    schlecht = []
    for teil in teile():
        pfad = lege_an(ordner / teil.name, teil)
        konfiguration = lies_konfiguration(pfad)
        for name, _ in teil.richtungen:
            aufgabe = baue_aufgabe(konfiguration, bettflaeche=name).aufgabe
            b = bemassung(aufgabe)
            zeilen.append(f"  {teil.name:<18} {name:<10} {b}")
            if not b.taugt:
                schlecht.append(f"{teil.name}/{name}")
    if schlecht:
        raise ValueError(
            "Diese Ausrichtungen sind nicht abnahmetauglich: "
            + ", ".join(schlecht)
            + ". Ein Vergleich zwischen einer gueltigen und einer ueberlasteten "
            "Ausrichtung sagt nichts ueber die Kurzrechnung."
        )
    return zeilen


def lege_an(ordner: Path, teil: Teil) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    teil.netz.export(ordner / "bauteil.stl")
    richtungen = "\n".join(
        f"    - name: {name}\n"
        f"      ebene: {{punkt_mm: [0, 0, 0], normale: [{n[0]}, {n[1]}, {n[2]}]}}"
        for name, n in teil.richtungen
    )
    fx, fy, fz = teil.kraft
    (ordner / "lauf.yaml").write_text(
        VORLAGE.format(
            d_min=teil.d_min_mm,
            h=teil.h_mm,
            richtungen=richtungen,
            lx=teil.laenge_mm,
            fx=fx,
            fy=fy,
            fz=fz,
        ),
        encoding="utf-8",
    )
    (ordner / "materials").mkdir(exist_ok=True)
    quelle = Path(__file__).resolve().parents[1] / "materials" / "pla_basic.yaml"
    (ordner / "materials" / "pla_basic.yaml").write_text(
        quelle.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return ordner / "lauf.yaml"


def pruefe_teil(name: str, aufgabe) -> str:
    """Die Bemassung eines Teils, als Zeile fuers Protokoll."""
    b = bemassung(aufgabe)
    return f"    {name}: {b}"


def rechne_teil(
    teil: Teil,
    ordner: Path,
    iterationen: int,
    mit_festigkeit: bool,
    schreibe,
) -> dict:
    """Kurzrechnung, dann je Ausrichtung ein voller Lauf und der Nachweis."""
    pfad = lege_an(ordner / teil.name, teil)
    konfiguration = lies_konfiguration(pfad)

    t0 = time.perf_counter()
    vorhersage = kurzrechnung(konfiguration)
    dauer_kurz = time.perf_counter() - t0
    schreibe(
        f"  Kurzrechnung ({dauer_kurz:.1f} s): {vorhersage.empfohlen.name}, "
        f"Abstand {vorhersage.abstand:+.1%}, knapp={vorhersage.knapp}"
    )
    for b in vorhersage.befunde:
        schreibe(
            f"    {b.name:<12} Zwischenschicht {b.zwischenschicht:7.4f}  "
            f"Stuetzbedarf {b.stuetzbedarf:5.1%}  Bett {b.bettflaeche_mm2:8.1f}"
        )

    ergebnisse = {}
    for name, _ in teil.richtungen:
        aufbau = baue_aufgabe(konfiguration, bettflaeche=name)
        schreibe(pruefe_teil(name, aufbau.aufgabe))
        t0 = time.perf_counter()
        # **Ein Durchgang darf nicht an einer Ausrichtung sterben.** Der ganze
        # Satz kostet Stunden; faellt eine Rechnung aus -- etwa weil der
        # Loeser an freischwebenden Materialinseln scheitert --, wird das
        # vermerkt und weitergerechnet. Ein Abbruch waere die teuerste Art,
        # von einem Fehler zu erfahren. Gefunden hat den Fall der Rauchtest
        # mit drei Iterationen: Das Dichtefeld ist dann noch fast
        # gleichmaessig 0,5, und binarisiert zerfaellt es in Inseln.
        try:
            lauf = fuehre_lauf_aus(
                aufbau.aufgabe,
                konstanten=Konstanten(max_iterationen=iterationen),
                mit_festigkeit=mit_festigkeit,
            )
            pruefung = pruefe_festigkeit(aufbau.aufgabe, lauf.ergebnis.dichte)
        except (RuntimeError, ValueError) as fehler:
            dauer = time.perf_counter() - t0
            ergebnisse[name] = {
                "fehler": str(fehler),
                "elemente": aufbau.aufgabe.gitter.nel,
                "sekunden": dauer,
            }
            schreibe(f"    {name:<12} AUSGEFALLEN nach {dauer / 60:.1f} min: {str(fehler)[:120]}")
            continue
        dauer = time.perf_counter() - t0
        ergebnisse[name] = {
            "nachgiebigkeit": lauf.ergebnis.nachgiebigkeit,
            "auslastung": pruefung.auslastung(),
            "iterationen": lauf.ergebnis.iterationen,
            "elemente": aufbau.aufgabe.gitter.nel,
            "sekunden": dauer,
        }
        schreibe(
            f"    {name:<12} voller Lauf: Auslastung {pruefung.auslastung():7.4f}, "
            f"c {lauf.ergebnis.nachgiebigkeit:10.2f}, {dauer / 60:.1f} min"
        )

    brauchbar = {n: e for n, e in ergebnisse.items() if "auslastung" in e}
    if len(brauchbar) < 2:
        schreibe("  Zu wenige brauchbare Laeufe -- dieses Teil sagt nichts ueber die Vorhersage.")
        return {
            "teil": teil.name,
            "mit_festigkeit": mit_festigkeit,
            "vorhergesagt": vorhersage.empfohlen.name,
            "abstand_kurzrechnung": vorhersage.abstand,
            "knapp": vorhersage.knapp,
            "voll": ergebnisse,
            "bester_voll": None,
            "getroffen": None,
        }

    bester = min(brauchbar, key=lambda n: brauchbar[n]["auslastung"])
    getroffen = bester == vorhersage.empfohlen.name
    schreibe(
        f"  Voller Lauf sagt '{bester}', Kurzrechnung sagte "
        f"'{vorhersage.empfohlen.name}' -- {'getroffen' if getroffen else 'DANEBEN'}"
    )
    return {
        "teil": teil.name,
        "mit_festigkeit": mit_festigkeit,
        "vorhergesagt": vorhersage.empfohlen.name,
        "abstand_kurzrechnung": vorhersage.abstand,
        "knapp": vorhersage.knapp,
        "kurzrechnung": {
            b.name: {
                "zwischenschicht": b.zwischenschicht,
                "stuetzbedarf": b.stuetzbedarf,
                "bettflaeche_mm2": b.bettflaeche_mm2,
            }
            for b in vorhersage.befunde
        },
        "voll": ergebnisse,
        "bester_voll": bester,
        "getroffen": getroffen,
    }


def main() -> None:
    ziel = Path(__file__).resolve().parent / "_m7_abnahme"
    ziel.mkdir(exist_ok=True)
    protokoll = ziel / "abnahme.jsonl"
    iterationen = int(sys.argv[1]) if len(sys.argv) > 1 else 150

    def schreibe(zeile: str) -> None:
        print(zeile, flush=True)

    print(f"M7-Abnahme, {iterationen} Iterationen je Lauf. Protokoll: {protokoll}")
    print("\nBemassung je Teil und Ausrichtung:")
    for zeile in pruefe_alle_ausrichtungen(ziel):
        print(zeile)

    with protokoll.open("w", encoding="utf-8") as datei:
        for teil in teile():
            schreibe(f"\n=== {teil.name} ===")
            zeile = rechne_teil(teil, ziel, iterationen, False, schreibe)
            datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")
            datei.flush()

        # Die Gegenprobe: dasselbe Teil noch einmal **mit** Bedingung.
        gegen = teile()[0]
        schreibe(f"\n=== {gegen.name}, Gegenprobe mit Festigkeitsbedingung ===")
        zeile = rechne_teil(gegen, ziel / "mit", iterationen, True, schreibe)
        datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")

    with protokoll.open(encoding="utf-8") as datei:
        zeilen = [json.loads(z) for z in datei]
    bewertbar = [z for z in zeilen if z["getroffen"] is not None]
    treffer = sum(1 for z in bewertbar if z["getroffen"])
    print(
        f"\n{treffer} von {len(bewertbar)} bewertbaren Vorhersagen getroffen "
        f"({len(zeilen) - len(bewertbar)} Teile ohne Urteil)."
    )
    knapp = [z for z in zeilen if z["knapp"]]
    print(
        f"Beinahe-Gleichstaende (innerhalb des Bandes): {len(knapp)}. "
        + (
            "Das Band laesst sich an dieser Messreihe also nicht abstimmen."
            if not knapp
            else "An ihnen laesst sich das Band pruefen."
        )
    )
    print(
        "Abstaende der Kurzrechnung: "
        + ", ".join(f"{z['teil']} {z['abstand_kurzrechnung']:+.1%}" for z in zeilen)
    )


if __name__ == "__main__":
    main()
