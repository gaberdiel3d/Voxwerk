"""Was ändert die Glättung des Dichtefelds am fertigen Teil? Gleicher Lauf, nur neu fertiggestellt.

Entscheidung des Nutzers (28.11.2026): Feldglättung mit `FELDGLAETTUNG_VOXEL` = 1,5 einbauen, dann
messen, was sie an Masse, Mindestdicke, Brücken und Nachweis ändert. Gerechnet wird aus dem
gespeicherten Dichtefeld eines Laufs (keine neue Optimierung) mit denselben Schritten wie
`projekt.rechne_projekt`: `fertiges_netz` mit exakten Zonen aus dem STEP, Brückenprüfung,
dünne Stellen am Netz, Nachweis am Netz.

Aufruf (PowerShell, Umgebung "so"), Projekt vorher entpackt:
    python spikes/feldglaettung_vergleich.py <projektordner> <laufordner> [sigma ...]
Der Projektordner enthält `bauteil/`, der Laufordner `konfiguration.yaml` und `dichtefeld.npz`.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.config.pruefung import lies_glaettungsschritte  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.manufacturing.brueckenpruefung import pruefe_bruecken  # noqa: E402
from voxwerk.postprocess.fertigstellen import fertiges_netz  # noqa: E402
from voxwerk.projekt import _duenne_stellen, _exakte_zonen  # noqa: E402
from voxwerk.validation.am_netz import nachweis_am_netz  # noqa: E402


def main() -> None:
    projekt, lauf = Path(sys.argv[1]), Path(sys.argv[2])
    sigmas = [float(a) for a in sys.argv[3:]] or [0.0, 1.5]
    kfg = projekt / "konfiguration_vergleich.yaml"
    shutil.copyfile(lauf / "konfiguration.yaml", kfg)
    konfiguration = lies_konfiguration(kfg)
    aufbau = baue_aufgabe(konfiguration)
    aufgabe = aufbau.aufgabe
    dichte = np.load(lauf / "dichtefeld.npz")["dichte"]
    assert dichte.size == aufgabe.gitter.nel, "Dichtefeld passt nicht zum Gitter"
    zonen_exakt, _ = _exakte_zonen(konfiguration, aufbau, lambda _s: None)
    glaettung, _ = lies_glaettungsschritte(konfiguration.experte)
    cad = aufbau.system.netz_hin(aufbau.geometrie.netz)
    d = aufgabe.drucker
    print(
        f"{projekt.name}: Voxel {aufgabe.gitter.h_mm} mm, d {d.geforderter_mindestdurchmesser_mm}"
    )
    for sigma in sigmas:
        t0 = time.perf_counter()
        fertig = fertiges_netz(
            dichte,
            aufgabe,
            cad,
            glaettungsschritte=glaettung,
            feldglaettung_voxel=sigma,
            zonen_exakt=zonen_exakt,
        )
        netz = fertig.netz
        t_netz = time.perf_counter() - t0
        bruecken = (
            pruefe_bruecken(
                netz,
                schichthoehe_mm=d.schichthoehe_mm,
                winkel_grad=d.ueberhangwinkel_grad,
                bruecken_laenge_mm=d.wirksame_bruecken_laenge_mm,
            )
            if d.ueberhangbewertung_aktiv
            else None
        )
        duenn = _duenne_stellen(netz, aufgabe)
        with tempfile.TemporaryDirectory() as ordner:
            stl = Path(ordner) / "ergebnis.stl"
            netz.export(str(stl))
            netz.export(str(projekt / f"vergleich_sigma{sigma:g}.stl"))
            t1 = time.perf_counter()
            nachweis = nachweis_am_netz(
                aufgabe, konfiguration, aufbau.system, stl, None, None, None
            )
            t_nachweis = time.perf_counter() - t1
        vol, ziel = fertig.netzvolumen_mm3, fertig.zielvolumen_mm3
        print(
            f"  sigma {sigma:g}: Schwelle {fertig.schwelle:.4f}, Volumen {vol:.1f} "
            f"(Ziel {ziel:.1f}, {vol / ziel - 1:+.3%}), Körper {netz.body_count}, "
            f"Boolean {fertig.boolean}, Netz {t_netz:.0f} s",
            flush=True,
        )
        if bruecken is not None:
            print(
                f"    Brücken: {len(bruecken.meldungen)} Stelle(n), ungestützt "
                f"{bruecken.ungestuetzte_flaeche_mm2:.1f} mm^2"
            )
        if duenn is not None:
            print(
                f"    Dünn: {len(duenn.stellen)} Stellen, Anteil {duenn.anteil:.2%}, "
                f"in geschützten Zonen {len(duenn.stellen_geschuetzt)}"
            )
        grund = nachweis.grund or "gelaufen"
        print(
            f"    Nachweis: Auslastung {nachweis.auslastung_netz:.4f}, Nachgiebigkeit "
            f"{nachweis.nachgiebigkeit_netz:.3f} N*mm, {grund}, {t_nachweis:.0f} s",
            flush=True,
        )


if __name__ == "__main__":
    main()
