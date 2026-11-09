# Aufräumliste (Bestandsaufnahme vom 09.11.2026, nichts gelöscht)

Auftrag des Nutzers vom 03.11.2026: alten Code, überholte Spikes, veraltete Listen und md-Dateien entfernen
oder aktualisieren. Entscheidung vom selben Tag: **erst** Optimierung und Funktion fertig, **dann** die
Bereinigung, nach den Mindestgrößen-Entscheidungen. Diese Datei ist nur die Bestandsaufnahme; gelöscht oder
verschoben wird erst, wenn der Nutzer die Punkte unten bestätigt hat (je Punkt ein Haken oder ein Strich).

**Belege.** Aus Skripten dieser Sitzung (Importe per `ast`, Treffer per Textsuche in `docs`, `tests`, `src`,
letzter Commit per `git log`). Ein Treffer von null heißt nicht „falsch", nur „nirgends erwähnt". Ob ein Spike
**läuft**, ist nicht geprüft (nur: seine Importe aus `strukturoptimierer` lösen sich noch auf).

## A. Spikes ohne Erwähnung in Dokumenten und ohne Test (Löschkandidaten)

Frage beantwortet oder nirgends zitiert. Je Zeile: Zeilen, letzter Commit.

| Spike | Z. | Commit |
|---|---|---|
| `abbruch_schwelle.py` | 142 | 13.10. |
| `amg_hierarchie_vergleich.py` | 114 | 31.10. |
| `iterationsbudget.py` | 137 | 13.10. |
| `m8_fenster_probe.py` | 100 | 18.10. |
| `tet_genauigkeit.py` | 205 | 01.11. |
| `tet_loesung_kosten.py` | 164 | 01.11. |
| `tet_vergleich_lauf.py` | 190 | 01.11. |
| `xi0_fortsetzung.py` | 151 | 10.10. |

## B. Spikes, die ein Test benutzt, aber kein Dokument nennt (erst den Test ansehen)

`m2_mbb.py`, `m2_mindestgroesse.py`, `m8_markieren.py`, `m8_zylinderfit.py`. Entweder der Test bleibt und der
Spike mit ihm, oder beide gehen. Nicht geprüft, was die Tests prüfen.

## C. Spikes zu verworfenen Verfahren (Gmsh: Lizenz-Sperrpunkt, ersetzt durch fTetWild)

`gmsh_adapter.py` (4 Tests), `adaptive_netz.py`, `gitter_tetraeder.py`, `quader_netzvergleich.py`. Notiz vom
03.11.: Texte nennen noch Gmsh-Zahlen. Vorschlag: nach `spikes/verworfen/` verschieben statt löschen, wenn
ein Dokument sie als Beleg zitiert (alle vier werden zitiert, 1 bis 5 Treffer).

## D. Große Spikes zu Mehrgitter und Brückenfassungen (Frage beantwortet, laut Notiz vom 03.11. teils abbrechend)

`mg_prototyp.py` (1.154 Z.), `bruecke_buendeln.py` (991 Z., Fassungen A bis D), `beanstandungen.py` (797 Z.),
`mindestgroesse_abgleich.py` (907 Z., 25 Treffer in Dokumenten), `mindestgroesse_vorschlag.py` (791 Z.),
`morphologie_nachbearbeitung.py` (643 Z.), `voxel_gegen_netz.py` (660 Z.), `feinste_voxel.py` (553 Z.),
`halten_lauf.py`, `mehrgitter_lauf.py`, `rest_profil.py`. Vorschlag: nur die behalten, deren Zahlen im
Arbeitsstand zitiert werden und die sich noch starten lassen; die übrigen löschen. Nicht geprüft, welche
noch starten.

## E. Code in `src`

Es gibt **kein Modul, das nirgends vorkommt**. Eine öffentliche Funktion ohne jeden Aufruf:
`ui/qt/kalibrieren.py: ordner_der_profile`. Vierzehn öffentliche Namen nutzen nur Tests oder Spikes
(`finde_profil`, `miss_mindestgroesse`, `faustregel_voxelkante`, `modul_in_richtung`, `fuehre_stufenlauf_aus`,
`baue_tetfunktionale`, `lies_dichtefeld`, `schreibe_verlauf`, `lies_verlauf`, `ist_vollstaendig`, `befehl_zu`,
`vergleiche_festigkeit`, `vergleiche_steifigkeit`, `quadernetz`). Das sind Kandidaten zum Prüfen, nicht zum
Löschen: Einige sind Teile geplanter Funktionen (etwa das Wiedereinlesen von Verlauf und Dichtefeld).

## F. Dokumente

| Datei | Zeilen | letzter Commit | Vorschlag |
|---|---|---|---|
| `arbeitsstand.md` | 9.401 | 09.11. | Aufteilen: Abschnitte bis 31.10. nach `docs/archiv/arbeitsstand_bis_2026-10-31.md`, hier nur den Stand ab 01.11. und ein Inhaltsverzeichnis. 78 Abschnitte, davon 1.938 Zeilen mit Datum im Oktober und 5.638 ohne Datum in der Überschrift (die müssen einzeln eingeordnet werden). |
| `befunde.md` | 5.758 | 19.10. | Nicht angefasst seit 19.10. Prüfen, ob ihre Lektionen noch gelten, dann Verweise von `CLAUDE.md` („Lektion 27, 29") sichern. |
| `vorschlag_projekt.md` | 140 | 08.11. | P1 bis P5 erledigt: nach `docs/archiv/`. |
| `vorschlag_wandbreite.md` | 89 | 08.11. | erledigt (Wandzahl und Wandbreite im Fenster): nach `docs/archiv/`. |
| `vorschlag_cad_offsetkoerper.md` | 102 | 08.11. | Stufen A bis B erledigt, C steht in der Roadmap: nach `docs/archiv/`. |
| `vorschlag_grob_zu_fein.md` | 131 | 26.10. | Offen (Mehrfachauflösung, dazu adaptive Voxel nach v1): behalten, oben verlinken. |
| `plan_multigrid.md` | 157 | 03.11. | Mehrgitter ist gebaut: prüfen, ob es nur noch Geschichte ist. |
| `vergleich.md`, `validierung_anforderungen.md`, `benennung.md`, `quellen_und_primaerliteratur.md`, `umgebung.md`, `stueckliste.md` | 62 bis 638 | 19.10. bis 08.11. | Behalten; nur die Gmsh-Reste in den Texten bereinigen (Notiz 03.11.). |

## G. Dateien außerhalb des Codes

- `ergebnisse/` (752 MB, in `.gitignore`): `step_probe` 365 MB, `ansicht_probe` 36 MB, `z88arion_balken_cli`
  34 MB, vier Checkpoints von 24 MB (`hybrid_3_1_fein`, `hybrid_100_50_fein`, `amg_150_gehalten`,
  `amg_150_frisch`), `morphologie_1mm_bettfix` 18 MB. Vorschlag: die Checkpoints und alte Versuchsordner
  löschen, `step_probe` und `ansicht_probe` behalten, solange du sie ansiehst.
- `examples/`: `Test 1 V1.sopt`, `winkel_test.yaml`, `Winkel test.STEP`, `Winkel_lastflaeche.stl`,
  `.lauf_08.yaml` sind nicht in Git (nicht verfolgt). Entscheiden: einchecken oder ignorieren.

## Reihenfolge, wenn bestätigt

1. Dokumente (F): archivieren, nichts löschen.
2. Spikes A löschen, B nach Prüfung der Tests, C und D nach `spikes/verworfen/` oder löschen.
3. `src` (E) nur mit Tests, kleine Commits.
4. Je Schritt `python -m pytest` und `ruff check` grün, nicht parallel zu Zeitmessungen.

## Stand der Ausführung (09.11.2026, nach Freigabe „alles was nicht mehr gebraucht wird kann weg")

**Korrektur der Liste oben.** Gruppe A war falsch begründet: Ich hatte nur `spikes/*.py` durchsucht, nicht
`spikes/archiv/` und nicht die Docstrings in `src`. Drei der acht Spikes wurden von archivierten Spikes
importiert, einer wird in `src/.../tetfunktionale.py` zitiert. Gelöscht wurde deshalb nach einer neuen, vollständigen
Suche (Dokumente, `src`, Tests, alle Spikes einschließlich Archiv; wiederholt, bis nichts mehr ohne Verweis
dastand).

**Erledigt:**
- 14 Spikes entfernt (je null Verweise): `spikes/archiv/` `abbruchkriterium`, `m8_dreid_markierung`,
  `m8_kalibrieren`, `m8_lauf_aus_dem_fenster`, `m8_materialmaske`, `mtop_hybrid`, `nachweis_im_lauf`,
  `netgen_vergleich`, `stufen_diagnose`, `tet_kreuzbewertung`, `tet_profil`; und `spikes/` `abbruch_schwelle`,
  `tet_vergleich_lauf`, `iterationsbudget` (nur von den archivierten abhängig). Wiederherstellbar über Git.
- `ordner_der_profile` in `ui/qt/kalibrieren.py` entfernt (keine Verwendung).

**Bewusst nicht angefasst (mit Grund):**
- B: Die vier Spikes `m2_mbb`, `m2_mindestgroesse`, `m8_markieren`, `m8_zylinderfit` werden von
  Abnahmetests und Fenstertests importiert; ohne sie schlagen diese fehl.
- C und D (Gmsh, Mehrgitter, Brückenfassungen, Mindestgröße): Ihre Zahlen stehen im Arbeitsstand
  („Spikes, die ihre Frage beantwortet haben, bleiben als Reproduktionsmessung, wenn ihr Befund zitiert wird").
- `arbeitsstand.md` und `befunde.md` nicht geteilt: 65 Verweise aus 23 Quelldateien zeigen auf Überschriften
  darin; beim Auslagern zeigten sie ins Leere.
- Die vierzehn Namen in `src`, die nur Tests oder Spikes nutzen (Abschnitt E): bleiben, weil einige Teile
  geplanter Funktionen sind.
- `vorschlag_projekt.md`, `vorschlag_wandbreite.md`, `vorschlag_cad_offsetkoerper.md`: werden von Quelltexten
  und Dokumenten verlinkt; ein Verschieben nach `docs/archiv/` bräuchte erst die Pfade im Code. Offen.

**Wartet auf die Entscheidung des Nutzers:** 89 Einträge in `ergebnisse/` (293 MB, nicht in Git, also
unwiederbringlich), die kein Dokument, kein Test und kein Skript beim Namen nennt, keiner jünger als der 07.11.
Die Liste steht in `docs/aufraeumen_ergebnisse_loeschliste.txt`. Die Löschung wurde vom Sicherheitssystem der
Arbeitsumgebung blockiert und nicht umgangen. Vorsicht: Skripte könnten Dateinamen aus Teilen zusammensetzen
(zum Beispiel `hybrid_<a>_<b>_fein_checkpoint.npz`); die Namenssuche würde das nicht sehen.
