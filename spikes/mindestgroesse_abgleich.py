"""Mindestgröße, Abgleich bei 1 mm: Fortsetzungslauf je Variante (Spike, kein Produktcode).

Anlass: `docs/arbeitsstand.md`, "Mindestgröße: Vorschlag gegen graue Grate" (03.11.2026), und die
Entscheidungen des Nutzers vom selben Tag: Variante B (reduziert robust) zuerst bei 1 mm abgleichen,
als Fortsetzung bzw. Kurzlauf; Festigkeitsbedingung dabei am erodierten Entwurf; billigere Näherung
für das Volumen mitprüfen (dilatierter Entwurf **ohne** Überhangfilter).

Varianten (`--variante`):

* `v0`   Produkt wie heute (Kette `kette_zu` = `baue_entwurfskette`, Funktionale `baue_funktionale`,
         Schleife `optimiere`, Fortsetzung p/beta aus `Konstanten`).
* `b1`   reduziert robust (Fernández u. a. 2020, Gl. 14/13): c und Spannung am erodierten Entwurf
         (eta 0,75), Volumen am dilatierten (eta 0,25) **mit** Überhangfilter, Schranke V*_dil alle
         10 Iterationen nachgeführt (`RobusteFunktionale._skala` in `mindestgroesse_vorschlag.py`,
         dort steht Gl. 13 einmal). Eine FE-Lösung je Iteration (ohne `--festigkeit mittel`).
* `b1n`  wie `b1`, aber das Volumen am dilatierten Entwurf **ohne** Überhangfilter (Filter und
         Projektion, ~0 s statt ~8 s je Iteration bei 1 mm). Das exakte Volumen (mit Überhangfilter)
         wird nur in den Zwischenständen und am Ende vorwärts gerechnet, zum Vergleich.

Festigkeitsbedingung (`--festigkeit`, P-Norm des Versagensindex, `optimize/funktionale.py`):

* `ero`     nur b1/b1n: Spannung mit der erodierten Steifigkeit, also aus derselben FE-Lösung wie c;
            die Adjungierte geht zusammen mit dc durch die erodierte Kette (`backward_many`).
* `mittel`  v0: Produkt. b1/b1n: **zweite** FE-Lösung am mittleren Entwurf (eigener Warmstart, nicht
            im Checkpoint), Ableitung durch die mittlere Kette (+1 Überhang-Rückweg, ~6 s bei 1 mm).
* `aus`     ohne Bedingung.

Start (`--start`): `grund` (Iteration 0, Grundverteilung wie im Produkt) oder ein Checkpoint (`.npz`
im Produktformat). Aus dem Checkpoint kommen x, Iteration, Bezug, MMA-Zustand, Warmstart,
Normierungen der Festigkeitsbedingung (nur wenn eine gerechnet wird) und, wenn er von diesem
Spike mit derselben Variante stammt, die Schranke V*_dil samt Zähler (Kennungsschlüssel
`abgleich`). Danach laufen `--iterationen` weitere Iterationen mit der Produktfortsetzung von
p und beta (beta bis `--beta-ende`). Einen Zwischenzustand um Iteration 50 erzeugt ein v0-Vorlauf:
`--variante v0 --start grund --iterationen 50 --festigkeit mittel`.

Schranke nachstellen (nur b1/b1n): `--schranke-anfang WERT` setzt V*_dil beim ersten Aufruf auf
WERT statt nach Gl. 13, `--schranke-halten-bis ITERATION` führt V*_dil vor dieser Iteration nicht
nach (der Aufrufzähler und damit der Takt 10 laufen weiter). So lässt sich im Vollauf die
Stauchung des Abgleichs nachstellen (V*_dil 0,6562 aus dem v0-Zustand bei Iteration 50, in
Iteration 60 nach Gl. 13 auf 0,5557). Beide Werte stehen im Kennungsschlüssel `abgleich`; eine
Fortsetzung muss dieselben angeben. Ohne die Optionen verhält sich der Spike wie zuvor.

Je Lauf ein **Kindprozess**; der Elternprozess fragt alle 0,5 s den belegten Systemspeicher ab
(ctypes `GlobalMemoryStatusEx`, aus `voxel_gegen_netz.py`) und beendet das Kind über
`GRENZE_SYSTEM_GB`. `--schlank` und `--gc` wie in `feinste_voxel.py` (nur im Kindprozess).

Ausgabe in `--ausgabe`: `abgleich.jsonl` (Zeilen `start`, je Iteration `iteration`, alle
`--zwischen` Iterationen `zwischen`, am Ende `ende`, vom Elternprozess `wache`), `protokoll.jsonl`
(Produktprotokoll), `checkpoint.npz` (alle `--checkpoint-alle` Iterationen und am Ende),
`x_ende.npy`, `kind.log`.

Aufrufe (PowerShell, `$py = "C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe"`):

    & $py -u spikes\\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1 --start <ck.npz> `
        --iterationen 50 --beta-ende 16 --festigkeit ero --schlank --gc --ausgabe <ordner>
    & $py -u spikes\\mindestgroesse_abgleich.py pruefe --ausgabe <ordner>
    & $py -u spikes\\mindestgroesse_abgleich.py gradient --ausgabe <ordner>
"""

from __future__ import annotations

import argparse
import dataclasses
import gc
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mindestgroesse_vorschlag as mv  # noqa: E402

VARIANTEN = ("v0", "b1", "b1n")
FESTIGKEITEN = ("ero", "mittel", "aus")
GRENZE_SYSTEM_GB = 21.0
ABFRAGE_S = 0.5
JSONL = "abgleich.jsonl"
PROTOKOLL = "protokoll.jsonl"
CHECKPOINT = "checkpoint.npz"
KENNUNG_ABGLEICH = "abgleich"


# --------------------------------------------------------------------------- #
# Aufgabe, Einstellung, Start
# --------------------------------------------------------------------------- #


@dataclasses.dataclass(frozen=True)
class Aufbau:
    aufgabe: Any
    cad: Any
    kennung: dict[str, str]


def baue_aufbau(konfig: Path, h: float) -> Aufbau:
    """Aufgabe, CAD-Netz (für das fertige Netz) und Produktkennung zur Konfiguration."""
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.projekt import _kennung, _lies

    konfiguration = dataclasses.replace(_lies(konfig), voxelgroesse_mm=float(h))
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    cad = aufbau.system.netz_hin(aufbau.geometrie.netz)
    return Aufbau(aufbau.aufgabe, cad, _kennung(konfig, aufbau, konfiguration))


@dataclasses.dataclass(frozen=True)
class Einstellung:
    variante: str
    festigkeit: str
    r_xy: float | None  # None: wie im Produkt (d_min / 0,586)
    beta_ende: float
    iterationen: int
    zwischen_alle: int  # 0: keine Zwischenstände
    checkpoint_alle: int  # 0: nur am Ende
    gc: bool = False
    netz_ende: bool = True
    schranke_anfang: float | None = None  # None: Gl. 13 schon beim ersten Aufruf
    schranke_halten_bis: int | None = None  # None: keine Haltephase

    def __post_init__(self) -> None:
        if self.variante == "v0" and (
            self.schranke_anfang is not None or self.schranke_halten_bis is not None
        ):
            raise ValueError(
                "v0 hat keine Schranke V*_dil; --schranke-anfang und --schranke-halten-bis "
                "nur mit b1/b1n."
            )
        if self.schranke_anfang is not None and not 0.0 < self.schranke_anfang <= 1.0:
            raise ValueError(
                f"--schranke-anfang muss in (0, 1] liegen, angegeben ist {self.schranke_anfang}."
            )
        if self.schranke_halten_bis is not None and self.schranke_halten_bis < 0:
            raise ValueError(
                "--schranke-halten-bis darf nicht negativ sein, angegeben ist "
                f"{self.schranke_halten_bis}."
            )
        if self.variante not in VARIANTEN:
            raise ValueError(f"Unbekannte Variante '{self.variante}', zur Wahl: {VARIANTEN}.")
        if self.festigkeit not in FESTIGKEITEN:
            raise ValueError(
                f"Unbekannte Festigkeit '{self.festigkeit}', zur Wahl: {FESTIGKEITEN}."
            )
        if self.variante == "v0" and self.festigkeit == "ero":
            raise ValueError("v0 hat keinen erodierten Entwurf; --festigkeit ero nur mit b1/b1n.")
        if self.r_xy is not None and not self.r_xy > 0.0:
            raise ValueError(f"R_xy muss positiv sein, angegeben ist {self.r_xy}.")
        if not self.beta_ende >= 1.0:
            raise ValueError(f"beta-Ende muss mindestens 1 sein, angegeben ist {self.beta_ende}.")
        if self.iterationen < 1:
            raise ValueError("Es braucht mindestens eine Iteration.")
        if self.zwischen_alle < 0 or self.checkpoint_alle < 0:
            raise ValueError("--zwischen und --checkpoint-alle dürfen nicht negativ sein.")


def r_produkt(aufgabe) -> float:
    """R_xy des Produkts aus dem Mindestdurchmesser."""
    from strukturoptimierer.design.stufen import radius_aus_mindestdurchmesser

    return radius_aus_mindestdurchmesser(aufgabe.drucker.min_durchmesser_xy_mm)


@dataclasses.dataclass
class Start:
    quelle: str
    iteration: int
    x: np.ndarray | None = None
    bezug: float | None = None
    zustand: dict[str, np.ndarray] | None = None
    warmstart: Any = None
    normierungen: np.ndarray | None = None
    rueckfaelle: tuple[int, int] | None = None
    abgleich: dict[str, Any] | None = None


def lies_start(start: str, aufbau: Aufbau) -> Start:
    """`grund` oder ein Checkpoint im Produktformat; Kennung und Länge werden geprüft."""
    from strukturoptimierer.optimize.schleife import lies_checkpoint

    if start == "grund":
        return Start(quelle="grund", iteration=0)
    pfad = Path(start)
    ck = lies_checkpoint(pfad)
    abweichungen = ck.passt_zu(aufbau.kennung)
    if abweichungen:
        raise ValueError(f"Der Checkpoint '{pfad}' passt nicht: {'; '.join(abweichungen)}.")
    n = aufbau.aufgabe.zonen.n_aktiv
    if ck.x.shape != (n,):
        raise ValueError(f"Der Checkpoint hat {ck.x.size} Entwurfsvariablen, die Aufgabe {n}.")
    abgleich = ck.kennung.get(KENNUNG_ABGLEICH)
    return Start(
        quelle=str(pfad.resolve()),
        iteration=ck.iteration,
        x=ck.x,
        bezug=ck.bezug,
        zustand=ck.zustand or None,
        warmstart=ck.warmstart,
        normierungen=ck.normierungen,
        rueckfaelle=ck.rueckfaelle_bisher,
        abgleich=json.loads(abgleich) if abgleich else None,
    )


# --------------------------------------------------------------------------- #
# Funktionale der Varianten
# --------------------------------------------------------------------------- #


def _abgleich_klasse():
    """`RobusteFunktionale` aus dem Vorschlag, erweitert um Festigkeit und b1n."""
    from strukturoptimierer.fem.loeser import Mitschrift, Warmstart
    from strukturoptimierer.optimize.funktionale import Iterationswerte, grauanteil, stufe_volumen

    _, robust = mv._robuste_klasse()

    class AbgleichFunktionale(robust):
        def __init__(
            self,
            *args,
            dil_ohne,
            naeherung: bool,
            festigkeit_an: str,
            schranke_anfang: float | None = None,
            schranke_halten_bis: int | None = None,
            **kwargs,
        ):
            super().__init__(*args, **kwargs)
            self.dil_ohne = dil_ohne
            self.naeherung = bool(naeherung)
            self.festigkeit_an = festigkeit_an
            self.schranke_anfang = schranke_anfang
            self.schranke_halten_bis = schranke_halten_bis
            # Iteration der nächsten Auswertung mit `nachfuehren`; setzt `fahre` (Start und
            # Rückmeldung), nur für `schranke_halten_bis` gebraucht.
            self.iteration: int | None = None
            # Warmstart der zweiten FE-Lösung (nur `mittel`); nicht im Checkpoint.
            self._warm_mitte = Warmstart() if self.warmstart is not None else None
            self.zuletzt: dict[str, Any] = {}

        def _skala(self, v_dil: float, v_int: float, nachfuehren: bool) -> float:
            """Gl. 13 aus dem Vorschlag, wahlweise mit Anfangswert und Haltephase der Schranke.

            `schranke_anfang`: Der erste Aufruf setzt V*_dil auf diesen Wert statt nach Gl. 13.
            `schranke_halten_bis`: Vor dieser Iteration wird V*_dil nicht nachgeführt; ab ihr im
            gewohnten Takt (erster Taktschritt ab der Iteration setzt den Wert nach Gl. 13).
            Der Aufrufzähler läuft in beiden Fällen weiter, der Takt bleibt also derselbe.
            Ohne beide Angaben genau `super()._skala`.
            """
            if nachfuehren:
                if self.schranke_dil is None and self.schranke_anfang is not None:
                    self.schranke_dil = float(self.schranke_anfang)
                    self.aufrufe += 1
                    return self.ziel / self.schranke_dil
                if self.schranke_dil is not None and self.schranke_halten_bis is not None:
                    if self.iteration is None:
                        raise RuntimeError("Die Iteration für --schranke-halten-bis fehlt.")
                    if self.iteration < self.schranke_halten_bis:
                        self.aufrufe += 1
                        return self.ziel / self.schranke_dil
            return super()._skala(v_dil, v_int, nachfuehren)

        def _fest(self, dichte, kraefte, p, nachfuehren, loeser, loesungen):
            if isinstance(loeser, Mitschrift):
                loeser = loeser.als("adjungiert")
            return self._festigkeit(dichte, kraefte, p, nachfuehren, loeser, loesungen)

        def v_dil_exakt(self, x: np.ndarray) -> float:
            """Volumen am dilatierten Entwurf mit Überhangfilter (nur vorwärts)."""
            self.dil.forward(self._pruefe(x))
            return float(self.dil.zwischenwert(stufe_volumen(self.dil)).mean())

        def auswerten(self, x, strafexponent, nachfuehren=True):
            werte = self._pruefe(x)
            n = self.n_aktiv
            eins = np.full(n, 1.0 / n)
            kraefte = [lf.kraft_N for lf in self.lastfaelle]
            gewichte = np.array([lf.gewicht for lf in self.lastfaelle])
            self._mitschrift = []
            festigkeit: tuple = ()
            d_festigkeit: tuple = ()

            # c (und ggf. Spannung) am erodierten Entwurf, eine FE-Lösung.
            d_ero = self.ero.forward(werte)
            loeser, loesungen, c_ero, d_dichte = self._zustand(
                d_ero, kraefte, gewichte, strafexponent
            )
            if self.bedingungen and self.festigkeit_an == "ero":
                w, abl = self._fest(d_ero, kraefte, strafexponent, nachfuehren, loeser, loesungen)
                zurueck = self.ero.backward_many([(d_dichte, None)] + [(a, None) for a in abl])
                d_c = zurueck[0]
                festigkeit, d_festigkeit = tuple(w), tuple(zurueck[1:])
            else:
                d_c = self.ero.backward(d_dichte)

            # Volumen am dilatierten Entwurf: ohne Überhangfilter immer (billig, für den
            # Vergleich), mit Überhangfilter nur in b1.
            s_ohne = stufe_volumen(self.dil_ohne)
            self.dil_ohne.forward(werte)
            v_ohne = float(self.dil_ohne.zwischenwert(s_ohne).mean())
            if self.naeherung:
                v_dil, v_exakt = v_ohne, None
                d_vdil = self.dil_ohne.backward(eins, von_stufe=s_ohne)
            else:
                sv = self._stufe_volumen
                self.dil.forward(werte)
                v_dil = v_exakt = float(self.dil.zwischenwert(sv).mean())
                d_vdil = self.dil.backward(eins, von_stufe=sv)

            # Mittlerer Entwurf vorwärts: gedruckte Dichte, V_int für Gl. 13, Grauanteil.
            t0 = time.perf_counter()
            dichte = self.kette.forward(werte)
            rho_int = self.kette.zwischenwert(self._stufe_volumen)
            v_int = float(rho_int.mean())
            t_mitte = time.perf_counter() - t0
            c_int = None
            if self.bedingungen and self.festigkeit_an == "mittel":
                eigen = self.warmstart
                self.warmstart = self._warm_mitte
                try:
                    loeser_i, loesungen_i, c_int, _ = self._zustand(
                        dichte, kraefte, gewichte, strafexponent
                    )
                    w, abl = self._fest(
                        dichte, kraefte, strafexponent, nachfuehren, loeser_i, loesungen_i
                    )
                finally:
                    self.warmstart = eigen
                festigkeit = tuple(w)
                d_festigkeit = tuple(self.kette.backward_many([(a, None) for a in abl]))

            skala = self._skala(v_dil, v_int, nachfuehren)
            if nachfuehren:
                self.zuletzt = {
                    "c_ero": c_ero,
                    "c_int_fe": c_int,
                    "v_int": v_int,
                    "v_dil_exakt": v_exakt,
                    "v_dil_ohne": v_ohne,
                    "schranke_dil": self.schranke_dil,
                    "t_mitte_vorwaerts_s": t_mitte,
                }
            return Iterationswerte(
                nachgiebigkeit=c_ero,
                d_nachgiebigkeit=d_c,
                volumenanteil=v_dil * skala,
                d_volumenanteil=d_vdil * skala,
                dichte=dichte,
                grauanteil=grauanteil(rho_int),
                festigkeit=festigkeit,
                d_festigkeit=d_festigkeit,
                loesungen=tuple(self._mitschrift),
            )

    return AbgleichFunktionale


def baue_funktionale_variante(
    aufgabe,
    e: Einstellung,
    beta_start: float,
    warmstartvektoren=None,
    scharf: bool = False,
    verfahren: str = "automatisch",
):
    """Funktionale je Variante. `scharf`: ohne Suchtoleranz und Warmstart (Gradiententest)."""
    from strukturoptimierer.design.stufen import Entwurfskette, Zonenmaske
    from strukturoptimierer.optimize.lauf import baue_funktionale

    gemeinsam: dict[str, Any] = {
        "verfahren": verfahren,
        "mit_festigkeit": e.festigkeit != "aus",
        "suche_grob": not scharf,
        "warmstart": not scharf,
        "warmstartvektoren": warmstartvektoren,
    }
    if e.variante == "v0":
        kette = mv.kette_zu(aufgabe, mv.ETA_INT, r_xy=e.r_xy, beta=beta_start)
        return baue_funktionale(aufgabe, kette, **gemeinsam)
    gekoppelt, _ = mv._robuste_klasse()
    # Gleicher Aufbau wie `mv.baue_variante("b1")`: ein Filter, drei Projektionen, gekoppeltes beta.
    ero = mv.kette_zu(aufgabe, mv.ETA_ERO, r_xy=e.r_xy, beta=beta_start)
    dil = mv.kette_zu(aufgabe, mv.ETA_DIL, r_xy=e.r_xy, beta=beta_start)
    ero.stufen[0] = dil.stufen[0]
    mitte = mv.kette_zu(aufgabe, mv.ETA_INT, r_xy=e.r_xy, beta=beta_start)
    mitte.stufen[0] = dil.stufen[0]
    mitte.stufen[1] = gekoppelt(beta_start, mv.ETA_INT, [ero.stufen[1], dil.stufen[1]])
    # Dilatiert ohne Überhangfilter: dieselben Objekte für Filter und Projektion (zustandslos).
    dil_ohne = Entwurfskette(dil.stufen[0], dil.stufen[1], Zonenmaske(aufgabe.zonen))
    vorlage = baue_funktionale(aufgabe, mitte, **gemeinsam)
    return _abgleich_klasse()(
        vorlage.zonen,
        mitte,
        vorlage.operator,
        vorlage.lastfaelle,
        verfahren=verfahren,
        bedingungen=vorlage.bedingungen or None,
        toleranz=vorlage.toleranz,
        warmstart=vorlage.warmstart,
        ero=ero,
        dil=dil,
        ziel=aufgabe.ziel.verbleibender_anteil,
        dil_ohne=dil_ohne,
        naeherung=e.variante == "b1n",
        festigkeit_an=e.festigkeit,
        schranke_anfang=e.schranke_anfang,
        schranke_halten_bis=e.schranke_halten_bis,
    )


def _mitschreiben(funktionale) -> dict[str, Any]:
    """Hängt sich in `auswerten`: merkt x, Festigkeitswerte und Zusatzgrößen der Iteration."""
    letzte: dict[str, Any] = {}
    original = funktionale.auswerten

    def auswerten(x, strafexponent, nachfuehren=True):
        werte = original(x, strafexponent, nachfuehren)
        if nachfuehren:
            letzte.clear()
            letzte["x"] = np.array(x, dtype=np.float64, copy=True)
            letzte["g"] = [float(w.wert) for w in werte.festigkeit]
            letzte["extra"] = dict(getattr(funktionale, "zuletzt", {}))
            letzte["extra"].setdefault("v_int", float(werte.volumenanteil))
        return werte

    funktionale.auswerten = auswerten
    return letzte


# --------------------------------------------------------------------------- #
# Lauf (im Kindprozess)
# --------------------------------------------------------------------------- #


def _speicher() -> dict[str, float]:
    from voxel_gegen_netz import _prozessspeicher_gb, _system_belegt_gb

    wset, spitze = _prozessspeicher_gb()
    return {"arbeitssatz_gb": wset, "spitze_gb": spitze, "system_gb": _system_belegt_gb()[0]}


def _bewertung(aufbau: Aufbau, f, e: Einstellung, x: np.ndarray, beta: float, mit_netz: bool):
    """Bewertung des mittleren (gedruckten) Entwurfs; robust zusätzlich beide V_dil."""
    t0 = time.perf_counter()
    erg = mv.bewerte(aufbau.aufgabe, aufbau.cad, f.kette, x, beta, f.operator, mit_netz)
    if e.variante != "v0":
        from strukturoptimierer.optimize.funktionale import stufe_volumen

        v_exakt = f.v_dil_exakt(x)
        f.dil_ohne.forward(np.asarray(x, dtype=np.float64))
        v_ohne = float(f.dil_ohne.zwischenwert(stufe_volumen(f.dil_ohne)).mean())
        erg.update(
            v_dil_exakt=v_exakt,
            v_dil_ohne=v_ohne,
            v_dil_abweichung_rel=v_ohne / v_exakt - 1.0,
            schranke_dil=f.schranke_dil,
        )
    erg["bewertung_s"] = time.perf_counter() - t0
    return erg


def fahre(aufbau: Aufbau, e: Einstellung, start: Start, ausgabe: Path) -> list[dict[str, Any]]:
    """Ein Fortsetzungslauf; schreibt `abgleich.jsonl` und gibt dessen Zeilen zurück."""
    from strukturoptimierer.optimize.schleife import Konstanten, optimiere

    aufgabe = aufbau.aufgabe
    ausgabe.mkdir(parents=True, exist_ok=True)
    ziel_jsonl = ausgabe / JSONL
    zeilen: list[dict[str, Any]] = []

    def schreibe(zeile: dict[str, Any]) -> None:
        zeile = {**zeile, **_speicher()}
        zeilen.append(zeile)
        with ziel_jsonl.open("a", encoding="utf-8") as datei:
            datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")

    if e.r_xy is None:
        e = dataclasses.replace(e, r_xy=r_produkt(aufgabe))
    k = Konstanten(max_iterationen=start.iteration + e.iterationen, beta_ende=e.beta_ende)
    t0 = time.perf_counter()
    f = baue_funktionale_variante(aufgabe, e, k.beta(start.iteration), start.warmstart)
    robust = e.variante != "v0"
    fortgesetzt = bool(robust and start.abgleich and start.abgleich.get("variante") == e.variante)
    if fortgesetzt:
        assert start.abgleich is not None
        # Anfangswert und Haltephase gehören zum Lauf; eine Fortsetzung muss dieselben haben.
        for schluessel in ("schranke_anfang", "schranke_halten_bis"):
            alt, neu = start.abgleich.get(schluessel), getattr(e, schluessel)
            if alt != neu:
                raise ValueError(
                    f"Der Checkpoint stammt aus einem Lauf mit {schluessel} = {alt}, "
                    f"angegeben ist {neu}; für die Fortsetzung denselben Wert angeben."
                )
        f.schranke_dil = start.abgleich["schranke_dil"]
        f.aufrufe = int(start.abgleich["aufrufe"])
    if robust:
        f.iteration = start.iteration
    letzte = _mitschreiben(f)
    g = aufgabe.gitter
    schreibe(
        {
            "art": "start",
            "einstellung": dataclasses.asdict(e),
            "start": start.quelle,
            "start_iteration": start.iteration,
            "start_p": k.strafexponent(start.iteration),
            "start_beta": k.beta(start.iteration),
            "bis_iteration": k.max_iterationen,
            "schranke_aus_checkpoint": fortgesetzt,
            "normierungen_aus_checkpoint": e.festigkeit != "aus" and start.normierungen is not None,
            "gitter": [g.nelx, g.nely, g.nelz, g.h_mm],
            "n_aktiv": int(aufgabe.zonen.n_aktiv),
            "r_xy_produkt": r_produkt(aufgabe),
            "aufbau_funktionale_s": time.perf_counter() - t0,
        }
    )
    kennung = dict(aufbau.kennung)
    abgleich: dict[str, Any] = {
        "variante": e.variante,
        "festigkeit": e.festigkeit,
        "r_xy": e.r_xy,
        "beta_ende": e.beta_ende,
    }
    if e.schranke_anfang is not None or e.schranke_halten_bis is not None:
        # Nur mit den Optionen: ohne sie bleibt die Kennung wie bisher.
        abgleich.update(
            schranke_anfang=e.schranke_anfang, schranke_halten_bis=e.schranke_halten_bis
        )

    def rueckmeldung(z) -> None:
        if robust:
            # Die nächste Auswertung gehört zur Iteration z.iteration + 1 (Haltephase).
            f.iteration = z.iteration + 1
            abgleich.update(schranke_dil=f.schranke_dil, aufrufe=f.aufrufe)
        # Wird vor dem Checkpoint dieser Iteration gerufen; die Kennung ist dasselbe Objekt.
        kennung[KENNUNG_ABGLEICH] = json.dumps(abgleich)
        schreibe(
            {
                "art": "iteration",
                "iteration": z.iteration,
                "c": z.nachgiebigkeit,
                "v_bedingung": z.volumenanteil,
                "grau": z.grauanteil,
                "p": z.strafexponent,
                "beta": z.beta,
                "s": z.sekunden,
                "aenderung_rms": z.aenderung_rms,
                "cg_zustand": list(z.cg_zustand),
                "cg_adjungiert": list(z.cg_adjungiert),
                "rueckfaelle": [z.rueckfaelle_zustand, z.rueckfaelle_adjungiert],
                "g": letzte.get("g"),
                **letzte.get("extra", {}),
            }
        )
        geschafft = z.iteration + 1 - start.iteration
        if e.zwischen_alle and geschafft % e.zwischen_alle == 0 and geschafft < e.iterationen:
            # Bewertet wird der Entwurf, an dem diese Iteration ausgewertet hat (vor dem Schritt).
            erg = _bewertung(aufbau, f, e, letzte["x"], z.beta, mit_netz=False)
            schreibe({"art": "zwischen", "iteration": z.iteration, "c": z.nachgiebigkeit, **erg})
        if e.gc:
            gc.collect()

    beginn = time.perf_counter()
    ergebnis = optimiere(
        f,
        aufgabe.ziel.verbleibender_anteil,
        konstanten=k,
        start=start.x,
        erste_iteration=start.iteration,
        bezug=start.bezug,
        optimiererzustand=start.zustand,
        normierungen=start.normierungen if e.festigkeit != "aus" else None,
        protokoll_datei=ausgabe / PROTOKOLL,
        checkpoint_datei=ausgabe / CHECKPOINT,
        checkpoint_alle=e.checkpoint_alle or (k.max_iterationen + 1),
        kennung=kennung,
        rueckmeldung=rueckmeldung,
        rueckfaelle_bisher=start.rueckfaelle if start.iteration > 0 else None,
    )
    lauf_s = time.perf_counter() - beginn
    np.save(ausgabe / "x_ende.npy", ergebnis.x)
    letzte_it = start.iteration + ergebnis.iterationen - 1
    erg = _bewertung(aufbau, f, e, ergebnis.x, k.beta(letzte_it), mit_netz=e.netz_ende)
    sekunden = [z.sekunden for z in ergebnis.protokoll]
    schreibe(
        {
            "art": "ende",
            "iteration": letzte_it + 1,
            "c": float(ergebnis.nachgiebigkeit),
            "v_bedingung": float(ergebnis.volumenanteil),
            "grau": float(ergebnis.grauanteil),
            "g": [float(w.wert) for w in ergebnis.festigkeit],
            "lauf_s": lauf_s,
            "s_je_iteration_median": float(np.median(sekunden)),
            "s_je_iteration_mittel": float(np.mean(sekunden)),
            **erg,
        }
    )
    return zeilen


def kind(args: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    if args.schlank:
        from feinste_voxel import schlank_einsetzen

        schlank_einsetzen()
    aufbau = baue_aufbau(args.konfig, args.h)
    print(f"Aufgabe {time.perf_counter() - t0:.1f} s", flush=True)
    start = lies_start(args.start, aufbau)
    fahre(aufbau, _einstellung(args), start, args.ausgabe)
    return 0


def _einstellung(args: argparse.Namespace) -> Einstellung:
    return Einstellung(
        variante=args.variante,
        festigkeit=args.festigkeit,
        r_xy=None if args.r_xy is None else float(args.r_xy),
        beta_ende=float(args.beta_ende),
        iterationen=int(args.iterationen),
        zwischen_alle=int(args.zwischen),
        checkpoint_alle=int(args.checkpoint_alle),
        gc=bool(args.gc),
        netz_ende=not args.ohne_netz,
        schranke_anfang=args.schranke_anfang,
        schranke_halten_bis=args.schranke_halten_bis,
    )


# --------------------------------------------------------------------------- #
# Eltern: Kindprozess mit Speicherwache
# --------------------------------------------------------------------------- #


def eltern(args: argparse.Namespace) -> int:
    from voxel_gegen_netz import _kernel32, _prozessspeicher_gb, _system_belegt_gb

    _einstellung(args)  # Eingaben vor dem Start prüfen
    args.ausgabe.mkdir(parents=True, exist_ok=True)
    ziel = args.ausgabe / JSONL
    if ziel.exists():
        raise SystemExit(f"'{ziel}' gibt es schon; nichts überschrieben.")
    befehl = [sys.executable, "-u", str(Path(__file__).resolve()), *sys.argv[1:], "--kind"]
    k32 = _kernel32()
    belegt_vorher = _system_belegt_gb()[0]
    print(f"Start, System belegt {belegt_vorher:.2f} GB; Kind schreibt nach {ziel}", flush=True)
    beginn = time.perf_counter()
    max_wset = max_system = 0.0
    abbruch = None
    with (args.ausgabe / "kind.log").open("w", encoding="utf-8") as log:
        prozess = subprocess.Popen(befehl, stdout=log, stderr=subprocess.STDOUT)
        handle = k32.OpenProcess(0x1000 | 0x0010, False, prozess.pid)
        try:
            while prozess.poll() is None:
                wset = _prozessspeicher_gb(handle)[0] if handle else float("nan")
                system = _system_belegt_gb()[0]
                max_wset = max(max_wset, wset)
                max_system = max(max_system, system)
                if system > GRENZE_SYSTEM_GB:
                    abbruch = (
                        f"Systemspeicher belegt {system:.2f} GB > {GRENZE_SYSTEM_GB} GB "
                        f"(Kind {wset:.2f} GB); Kind beendet."
                    )
                    prozess.kill()
                    break
                time.sleep(ABFRAGE_S)
            rueckgabe = prozess.wait()
            spitze_kind = _prozessspeicher_gb(handle)[1] if handle else float("nan")
        finally:
            if handle:
                k32.CloseHandle(handle)
    wache = {
        "art": "wache",
        "rueckgabe": rueckgabe,
        "abbruch": abbruch,
        "wand_s": time.perf_counter() - beginn,
        "system_belegt_vorher_gb": belegt_vorher,
        "max_system_gb": max_system,
        "max_arbeitssatz_kind_gb": max_wset,
        "spitze_arbeitssatz_kind_gb": spitze_kind,
    }
    with ziel.open("a", encoding="utf-8") as datei:
        datei.write(json.dumps(wache) + "\n")
    print(json.dumps(wache), flush=True)
    if abbruch or rueckgabe != 0:
        print(f"Lauf nicht regulär beendet; siehe {args.ausgabe / 'kind.log'}", flush=True)
        return 1
    return 0


# --------------------------------------------------------------------------- #
# Prüfungen (im Prozess, grobes Gitter)
# --------------------------------------------------------------------------- #


def _vergleiche(name: str, a: list[tuple], b: list[tuple]) -> float:
    """Größte relative Abweichung zweier Folgen von Zahlentupeln."""
    if len(a) != len(b):
        raise AssertionError(f"{name}: {len(a)} gegen {len(b)} Iterationen")
    rel = 0.0
    for za, zb in zip(a, b, strict=True):
        for wa, wb in zip(za, zb, strict=True):
            rel = max(rel, abs(wa - wb) / max(abs(wb), 1e-300))
    print(f"  {name}: größte relative Abweichung {rel:.3e}", flush=True)
    return rel


def _aus_jsonl(zeilen: list[dict[str, Any]], mit_g: bool) -> list[tuple]:
    its = [z for z in zeilen if z["art"] == "iteration"]
    return [(z["c"], z["v_bedingung"], z["grau"], *(z["g"] if mit_g else ())) for z in its]


def pruefe(args: argparse.Namespace) -> int:
    """v0 gegen Produkt, Fortsetzung bitgleich, b1 gegen den Vorschlag (2 mm), b1n läuft."""
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import Konstanten, optimiere

    aus = args.ausgabe
    aus.mkdir(parents=True, exist_ok=True)
    erg: dict[str, Any] = {}
    n_it = 5
    a3 = baue_aufbau(args.konfig, args.h)
    r_prod = r_produkt(a3.aufgabe)

    def einst(variante: str, festigkeit: str, its: int) -> Einstellung:
        return Einstellung(variante, festigkeit, r_prod, 16.0, its, 0, 0, netz_ende=False)

    # 1. v0 gegen den Produktpfad `fuehre_lauf_aus`, mit und ohne Festigkeitsbedingung.
    for festigkeit, mit in (("mittel", True), ("aus", False)):
        prot: list[tuple] = []
        gs: list[float] = []

        def melde(z, ziel=prot) -> None:
            ziel.append((z.nachgiebigkeit, z.volumenanteil, z.grauanteil))

        lauf = fuehre_lauf_aus(
            a3.aufgabe,
            konstanten=Konstanten(max_iterationen=n_it),
            rueckmeldung=melde,
            mit_festigkeit=mit,
        )
        gs = [float(w.wert) for w in lauf.ergebnis.festigkeit]
        zeilen = fahre(
            a3, einst("v0", festigkeit, n_it), Start("grund", 0), aus / f"v0_{festigkeit}"
        )
        erg[f"v0_{festigkeit}_gegen_produkt"] = _vergleiche(
            f"v0 {festigkeit} gegen fuehre_lauf_aus", _aus_jsonl(zeilen, False), prot
        )
        ende = [z for z in zeilen if z["art"] == "ende"][0]
        erg[f"v0_{festigkeit}_g_ende_gegen_produkt"] = _vergleiche(
            f"v0 {festigkeit} G am Ende", [tuple(ende["g"])], [tuple(gs)]
        )

    # 2. Fortsetzung: 3 + 2 Iterationen über den Checkpoint gegen 5 am Stück.
    for variante, festigkeit in (("v0", "mittel"), ("b1", "ero"), ("b1n", "ero")):
        name = f"{variante}_{festigkeit}"
        ganz = fahre(a3, einst(variante, festigkeit, n_it), Start("grund", 0), aus / f"{name}_5")
        fahre(a3, einst(variante, festigkeit, 3), Start("grund", 0), aus / f"{name}_3")
        weiter = lies_start(str(aus / f"{name}_3" / CHECKPOINT), a3)
        teil = fahre(a3, einst(variante, festigkeit, 2), weiter, aus / f"{name}_3plus2")
        erg[f"{name}_fortsetzung"] = _vergleiche(
            f"{name}: 3 + 2 gegen 5", _aus_jsonl(teil, True), _aus_jsonl(ganz, True)[3:]
        )

    # 3. b1 (ohne Festigkeit) gegen `mindestgroesse_vorschlag.py` bei 2 mm, 5 Iterationen.
    a2 = baue_aufbau(args.konfig, 2.0)
    f_v, _, _, _ = mv.baue_variante("b1", a2.aufgabe)
    prot_v: list[tuple] = []
    optimiere(
        f_v,
        a2.aufgabe.ziel.verbleibender_anteil,
        konstanten=Konstanten(max_iterationen=n_it),
        rueckmeldung=lambda z: prot_v.append((z.nachgiebigkeit, z.volumenanteil, z.grauanteil)),
    )
    zeilen = fahre(a2, einst("b1", "aus", n_it), Start("grund", 0), aus / "b1_aus_2mm")
    erg["b1_2mm_gegen_vorschlag"] = _vergleiche(
        "b1 (2 mm) gegen mindestgroesse_vorschlag", _aus_jsonl(zeilen, False), prot_v
    )

    # 4. Übergang v0 -> b1n/b1 aus einem v0-Checkpoint (Festigkeit wechselt): läuft durch.
    fahre(a3, einst("v0", "mittel", 3), Start("grund", 0), aus / "v0_vorlauf")
    vor = lies_start(str(aus / "v0_vorlauf" / CHECKPOINT), a3)
    for variante, festigkeit in (("b1n", "aus"), ("b1", "mittel")):
        zeilen = fahre(a3, einst(variante, festigkeit, 2), vor, aus / f"uebergang_{variante}")
        ende = [z for z in zeilen if z["art"] == "ende"][0]
        erg[f"uebergang_{variante}_{festigkeit}"] = {
            q: ende[q] for q in ("c", "v_bedingung", "v_dil_exakt", "v_dil_ohne", "g")
        }
        print(
            f"  Übergang v0 -> {variante} ({festigkeit}): "
            f"{erg[f'uebergang_{variante}_{festigkeit}']}"
        )

    (aus / "pruefe.json").write_text(json.dumps(erg, indent=1), encoding="utf-8")
    return 0


def gradient(args: argparse.Namespace) -> int:
    """Zentrale Differenzen für c_ero, V_dil mit und ohne Überhangfilter und G (ero, mittel)."""
    aufbau = baue_aufbau(args.konfig, args.h)
    aufgabe = aufbau.aufgabe
    r_prod = r_produkt(aufgabe)
    rng = np.random.default_rng(1)
    n = aufgabe.zonen.n_aktiv
    # Um 0,75 statt 0,5, beta 4 statt 8 und Richtung mit Einträgen der Größe 1 (nicht auf Länge 1
    # normiert): Bei x um 0,5, beta 8 und |d| = 1 ist der erodierte Entwurf fast leer, die
    # Richtungsableitung winzig, und der Differenzenquotient von c_ero misst das Rundungsrauschen
    # der direkten Lösung (gemessen 1,3e-5 bei h 1e-4, 5,4e-5 bei h 1e-5).
    x = np.clip(0.75 + 0.2 * rng.standard_normal(n), 0.05, 0.95)
    erg: dict[str, Any] = {}
    for variante, festigkeit in (("b1", "ero"), ("b1n", "ero"), ("b1", "mittel")):
        e = Einstellung(variante, festigkeit, r_prod, 16.0, 1, 0, 0)
        # Direkt gelöst: Der Differenzenquotient misst sonst die Lösertoleranz.
        f = baue_funktionale_variante(aufgabe, e, 4.0, scharf=True, verfahren="direkt")
        f.schranke_dil = 0.5
        w0 = f.auswerten(x, 3.0, nachfuehren=False)
        for j in range(3):
            d = rng.standard_normal(n)
            for schritt in (1e-4, 1e-5):
                wp = f.auswerten(x + schritt * d, 3.0, nachfuehren=False)
                wm = f.auswerten(x - schritt * d, 3.0, nachfuehren=False)
                paare = [
                    ("c", wp.nachgiebigkeit, wm.nachgiebigkeit, w0.d_nachgiebigkeit),
                    ("V", wp.volumenanteil, wm.volumenanteil, w0.d_volumenanteil),
                    ("G", wp.festigkeit[0].wert, wm.festigkeit[0].wert, w0.d_festigkeit[0]),
                ]
                for groesse, a, b, ab in paare:
                    fd = (a - b) / (2 * schritt)
                    an = float(ab @ d)
                    rel = abs(fd - an) / max(abs(an), 1e-300)
                    schl = f"{variante}_{festigkeit}.{groesse}.r{j}.h{schritt:g}"
                    erg[schl] = {"fd": fd, "analytisch": an, "rel": rel}
                    print(f"{schl}: fd {fd:.10e} an {an:.10e} rel {rel:.2e}", flush=True)
    args.ausgabe.mkdir(parents=True, exist_ok=True)
    (args.ausgabe / "gradient.json").write_text(json.dumps(erg, indent=1), encoding="utf-8")
    return 0


# --------------------------------------------------------------------------- #
# Kommandozeile
# --------------------------------------------------------------------------- #


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    unter = parser.add_subparsers(dest="befehl", required=True)
    a = unter.add_parser("lauf", help="ein Fortsetzungslauf (Kindprozess mit Speicherwache)")
    a.add_argument("--konfig", type=Path, default=mv.KONFIG)
    a.add_argument("--h", type=float, required=True)
    a.add_argument("--variante", choices=VARIANTEN, required=True)
    a.add_argument("--start", required=True, help="'grund' oder Pfad eines Checkpoints (.npz)")
    a.add_argument("--iterationen", type=int, required=True)
    a.add_argument("--beta-ende", type=float, required=True)
    a.add_argument("--r-xy", type=float, default=None, help="ohne Angabe wie im Produkt")
    a.add_argument("--festigkeit", choices=FESTIGKEITEN, required=True)
    a.add_argument("--zwischen", type=int, default=10, help="Zwischenstand alle k Iterationen")
    a.add_argument("--checkpoint-alle", type=int, default=10)
    a.add_argument("--ohne-netz", action="store_true", help="am Ende kein fertiges Netz")
    a.add_argument("--schlank", action="store_true")
    a.add_argument("--gc", action="store_true")
    a.add_argument("--ausgabe", type=Path, required=True)
    a.add_argument(
        "--schranke-anfang",
        type=float,
        default=None,
        metavar="WERT",
        help=(
            "nur b1/b1n: V*_dil beim ersten Aufruf auf WERT statt ziel*V_dil/V_int (Gl. 13); "
            "ohne Angabe wie bisher. Wirkt nicht, wenn die Schranke aus dem Checkpoint kommt."
        ),
    )
    a.add_argument(
        "--schranke-halten-bis",
        type=int,
        default=None,
        metavar="ITERATION",
        help=(
            "nur b1/b1n: vor dieser Iteration (Zählung wie in abgleich.jsonl) V*_dil nicht "
            "nachführen; ab ihr im Takt 10 nach Gl. 13. Ohne Angabe keine Haltephase."
        ),
    )
    a.add_argument("--kind", action="store_true", help=argparse.SUPPRESS)
    for befehl in ("pruefe", "gradient"):
        b = unter.add_parser(befehl)
        b.add_argument("--konfig", type=Path, default=mv.KONFIG)
        b.add_argument("--h", type=float, default=3.0)
        b.add_argument("--ausgabe", type=Path, required=True)
    args = parser.parse_args()
    if not args.konfig.is_file():
        raise SystemExit(f"Die Konfiguration '{args.konfig}' gibt es nicht.")
    if not args.h > 0.0:
        raise SystemExit(f"Die Voxelkante muss positiv sein, angegeben ist {args.h}.")
    if args.befehl == "pruefe":
        return pruefe(args)
    if args.befehl == "gradient":
        return gradient(args)
    if args.start != "grund" and not Path(args.start).is_file():
        raise SystemExit(f"Der Start '{args.start}' ist weder 'grund' noch eine Datei.")
    return kind(args) if args.kind else eltern(args)


if __name__ == "__main__":
    raise SystemExit(main())
