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

**`ergebnisse/` (13.11.2026, auf Auftrag des Nutzers „wie es am meisten Sinn macht"):** Die Liste vom 09.11. war veraltet. Von den 89 Namen waren 5 über Namen oder Stamm belegt (`amg_150_frisch.npz/.stl`, `amg_lauf_vergleich_150.json`, `ansicht_probe`, `tet_mit_festigkeit.stl`; dazu `tet_mit_festigkeit_2mm_haut.stl` über die Familie), und für 77 weitere nennen archivierte Spikes oder Dokumente die Namensfamilie (`hybrid_`, `amg_150`, `stufenlauf_`, `screening_`, `m5_`, `z88`); sie können Eingaben für die Reproduktion einer Messung sein, und die Löschung ist wegen Git-Freiheit endgültig. **Gelöscht (7, rund 35 MB, nirgends über Namen oder Familie genannt, neu erzeugbar):** `gmsh_ausgang_1mm.stl`, `occ_ausgang_1mm.stl`, `ftetwild_frisch_boundary.stl`, `netgen_2mm.npz`, `netgen_step_2mm.json`, `netgen_step_2mm.npz`, `kragarm_synthetisch` (der Spike `kragarm_morphologie.py` erzeugt den Prüfkörper neu, die Zahlen stehen im Arbeitsstand). **Behalten:** alles Übrige; `docs/aufraeumen_ergebnisse_loeschliste.txt` enthält nur noch diese Namen und ist keine Löschempfehlung mehr, sondern die Liste dessen, was vor einer Löschung je Familie gegen die archivierten Spikes geprüft werden müsste.

## H. Durchgang durch das ganze Programm (09.11.2026, Auftrag „von vorne bis hinten")

**Werkzeuge:** `coverage` und `vulture` sind nicht installiert; neue Werkzeuge nur nach Rückfrage. Stattdessen
eigene Auswertung per `ast` (nichts wird verändert): Definitionen ohne Verwendung, Erreichbarkeit vom
Programmstart, Datenfelder ohne Lesezugriff. 120 Module, 47.000 Zeilen in `src` (davon `ui` 10.400,
`optimize` 4.800, `validation` 3.400, `fem` 3.300), 41.900 Zeilen in `tests`.

**Gemessen:**
- Ohne jede Verwendung (in `src`, Tests, Spikes): vier Definitionen. `paintEvent` ist ein Qt-Überschreiber und
  kein toter Code. Entfernt: `fem.hexaeder.elementvolumen` (mit Re-Export) und das Feld `Netzbefund.nach_aussen`
  (nie gelesen). Behalten: `OrthotropeKennwerte.nu21` und `nu32` (vollständiger Satz Querkontraktionszahlen,
  zwei Einzeiler).
- Nur von Tests genutzt: 17 Namen; nur von Spikes genutzt: 10 (Liste in Abschnitt E, dort bereits genannt, zuzüglich
  `ZOLL`, `RUECKGABE_PROGRAMMFEHLER`, `anzahl_schichten`, `smin_ueber_viele`, `zulaessige_spannung_MPa`,
  `reaktionskraefte`, `gesamtvolumen_mm3`, `druckrichtung_cad`, `als_woerterbuch`). Ohne Entscheidung nicht gelöscht.
- Datenfelder ohne Lesezugriff in `src`: 29; fast alle sind Protokoll- und Diagnosefelder, die in Verlaufsdatei
  oder Bericht geschrieben werden (`Protokollzeile`), oder werden über `getattr` oder `fields()` gelesen. Kein
  Löschkandidat gefunden.
- **Vom Programmstart aus nicht erreichbar: 7 Module, 1.274 Zeilen**, alle nur von Tests und Spikes importiert:
  `design/tetabbildung`, `fem/tetoperator`, `optimize/tetfestigkeit`, `optimize/tetfunktionale` (zusammen 707 Zeilen,
  der Tetraeder-Pfad „Entwurf auf Voxeln, FE auf Tetraedern", Versuchszweig); `optimize/stufen` (192) und
  `design/gitterwechsel` (115) (Grob-zu-fein); `design/mindestgroesse` (260, Mindestgröße am Voxelfeld; das
  Produkt misst am Netz).

**Entscheidungen, die beim Nutzer liegen** (kein Löschen ohne Antwort):
1. Tetraeder-Pfad (4 Module, 707 Zeilen, dazu Tests und `spikes/tet_genauigkeit.py`, das in `tetfunktionale.py`
   zitiert wird): in den Dokumenten steht kein ausdrücklicher Beschluss, ob er verworfen ist. Nur `validation/
   tetraeder_fe` und `ftetwild` (Nachweis am Netz) gehören zum Produkt und bleiben.
2. Grob-zu-fein (`stufen`, `gitterwechsel`, `docs/vorschlag_grob_zu_fein.md`): vorbereitet, nicht eingebaut. Die
   Roadmap plant adaptive Voxel nach v1; sie könnten es ersetzen.
3. `design/mindestgroesse` (Voxelmessung): wird von Abnahmetests und Spikes genutzt, nicht vom Produkt.
4. Der Zweig: `versuch/tetraeder` liegt 134 Commits vor `main`, `main` hat keinen, der sich dort nicht findet.
   Die ganze Entwicklung läuft auf diesem Zweig; der Name stammt aus dem Versuch. Zusammenführen oder
   umbenennen ist eine Entscheidung des Nutzers.

**Korrektur:** „Mindestgröße, Variante B: fünf Entscheidungen offen" (Roadmap 3.2) war veraltet; die Entscheidungen
sind am 03. und 04.11.2026 gefallen und b1n ist im Produkt. Roadmap und Notiz sind berichtigt.

## I. Ausgeführt nach der Freigabe vom 09.11.2026 („alles was auf Git ist, kann man löschen")

Alles Folgende steht im Git-Verlauf und lässt sich holen, zum Beispiel mit
`git show 89cd9ea:src/strukturoptimierer/optimize/stufen.py` (89cd9ea ist der Stand davor).

**Module in `src` (7, 1.274 Zeilen):** `design/tetabbildung`, `fem/tetoperator`, `optimize/tetfestigkeit`,
`optimize/tetfunktionale` (Tetraeder-Pfad), `optimize/stufen`, `design/gitterwechsel` (Grob-zu-fein),
`design/mindestgroesse` (Voxelmessung der Mindestgröße).
**Tests (7 Dateien, 1 Klasse):** `test_tetabbildung`, `test_tetoperator`, `test_tetfestigkeit`, `test_tetfunktionale`,
`test_stufenlauf`, `test_gitterwechsel`, `test_mindestgroesse`; in `test_m2_abnahme.py` die Klasse
`TestMindestgroesse`. Die Zahl der Tests sank von 3300 auf 3171 (129 weniger, alle zu den entfernten Modulen).
**Spikes (8):** `spikes/beta_ende`, `beta_fahrplan`, `m2_mindestgroesse`, `tet_genauigkeit`,
`archiv/aenderungsmass`, `archiv/m5_nachmessungen`, `archiv/stufen_vergleich` (importierten entfernte Module)
und `tet_genauigkeit` (danach ohne Verweis).

**Beinahe-Fehler, gefunden und behoben:** Der Spike `m2_mbb.py` wurde zunächst mit entfernt, weil er
`design/mindestgroesse` importierte. `tests/test_m2_abnahme.py::TestMbbBalken` (MBB-Balken gegen den
Literaturwert, Abnahme von M2) lädt ihn aber über `pytest.importorskip` und wurde dadurch **stumm übersprungen**
(2 statt 1 Skip in der Suite). Der Spike ist wiederhergestellt, nur ohne die Voxelmessung (die stand nur in seinem
`main()`); der Test läuft wieder. Lehre: Nach dem Löschen die Zahl der Skips und nicht nur die der Fehlschläge prüfen.

**Dangling-Verweise (nur Kommentare und Docstrings, keine Funktion):** `tests/test_schleife.py` nennt
`spikes/beta_ende.py`, `tests/test_m2_abnahme.py` nennt `spikes/m2_mindestgroesse.py`, und der Arbeitsstand zitiert
viele der entfernten Spikes und Module in seinen alten Abschnitten. Das bleibt als Verlauf stehen.

**Nicht gelöscht, weil kein Code:** `docs/vorschlag_grob_zu_fein.md` (beschreibt die Option, die die adaptiven
Voxel nach v1 aufgreifen könnten) und der Abschnitt „Mehrfachauflösung (grob zu fein) ist eine spätere Option" im
Konzept. **Offen:** der Zweig `versuch/tetraeder` (Entscheidung des Nutzers), die 89 Einträge in `ergebnisse/`.

## J. Bestandsaufnahme vom 14.11.2026 (nichts gelöscht; Anlass: der Fund `ERWARTETE_WARNUNG`)

**Anlass.** Beim Durchsehen der d/4-Änderung fiel auf: `manufacturing/orientation.py` filterte die Kurzrechnung nach einem Satz, den es nicht mehr gab, und der zugehörige Test prüfte damit nichts
(behoben, Commit 4922c4e). **Gesucht wurde die ganze Klasse:** (1) Definitionen ohne Verwendung, (2) Negativprüfungen auf Texte, die in `src` nirgends vorkommen, (3) Textkonstanten, die als Filter dienen,
deren Text nirgends erzeugt wird, (4) unbenutzte Parameter und auskommentierter Code (`ruff` mit Zusatzregeln, nur lesend), (5) Tests ohne Prüfung, (6) Spikes (Importe lösen sich auf? Wer nennt sie?), (7) Zweige und lose Dateien.
**Werkzeuge:** eigene `ast`-Skripte, `ruff --isolated --select F401,F841,F811,ERA001,ARG001,B007`; kein neues Werkzeug.

**J1. Tote Definitionen in `src` (4; keine Verwendung in src, Tests, Skripten, Spikes).**
`fem/lasten.py:244 schwerkraft_gewicht_N` (Einzeiler, seit den dichteabhängigen Volumenlasten ungenutzt), `material/orthotrop.py:20 _NORMAL` (steht unter dem Kommentar "Voigt-Reihenfolge", wird nirgends gelesen),
`ui/einheiten.py:33 INTERN` (Tabelle der internen Einheiten, nirgends gelesen), `ui/qt/fenster.py:177 MAUSBELEGUNG` (Tabelle "Maustaste -> Aktion", nirgends angewandt; die Tasten legt also anderer Code fest, die Konstante
behauptet etwas, das sie nicht bewirkt: erst prüfen, wo die Belegung wirklich steht).

**J2. Nur von Tests benutzt (10, davon 2 neu seit der letzten Liste).** `schwerkraft_knotenkraefte` und `fliehkraft_knotenkraefte` (dünne Hüllen um `*_elementlasten` und `volumenlast_matrix`; seit 14.11. nur
noch Tests), außerdem die schon bekannten `generisches_profil`, `ZOLL`, `ist_vollstaendig`, `schaetzung_fuer_anzeige`, `befehl_zu`, `UNUEBERSETZT`, `RUECKGABE_PROGRAMMFEHLER`, `vergleiche_festigkeit`.
Je Name: gehört er zu einer geplanten Funktion, oder weg mit seinen Tests.

**J3. Unbenutzte Parameter (4, `ARG001`).** `core/problem.py:457 herkunft_mindestdicke(..., d_druck)`, `postprocess/ebenen.py:92 _ebene_der_gruppe(..., toleranz_mm)`, `postprocess/fertigstellen.py:88 zonennetz(..., dichte)`,
`ui/pruefansicht.py:458 _zeit_in_bericht(..., k)`. Jeder Parameter ist ein Überbleibsel einer früheren Fassung; Entfernen ändert die Aufrufer. `herkunft_mindestdicke` liegt im core (Opus).

**J4. Negativprüfungen auf nicht mehr vorhandenen Text: keine weiteren leeren Tests.** 17 Treffer, alle geprüft: gewollte Absicherungen ("entfernt bleibt entfernt", Maskierung von `<script`, Quelltextprüfungen).
Konstanten als Filter (`ERWARTETE_WARNUNG`-Muster): 24 Textkonstanten werden verglichen; keine zweite mit totem Text (die Gemeldeten sind selbst die Quelle ihrer Texte oder Datennamen).
**Tests ohne Prüfung (7):** nur "darf nicht abstürzen" (etwa `test_ohne_aufbau_passiert_nichts`) oder Gradiententest über `pym.finite_difference` (prüft dort selbst). Schwach, nicht falsch.

**J5. Spikes (50 in `spikes/`, rund 25 in `spikes/archiv/`, 2,5 MB).** Alle lösen ihre `strukturoptimierer`-Importe noch auf (das heißt **nicht**, dass sie laufen). 18 haben keinen Verweis aus Tests oder `src`.
Davon nennen Dokumente nur einmal (die Aufräumliste selbst, also praktisch nie): `amg_hierarchie_vergleich`, `m8_fenster_probe`, `tet_loesung_kosten`, `xi0_fortsetzung`; die übrigen sind im Arbeitsstand als Beleg zitiert
(`iteration_profil` 9, `beanstandungen` 4, `voxel_gegen_netz` 3, `rest_profil` 2, `mehrgitter_lauf` 2, `loeser_vergleich` 2). Die vier ersten standen schon am 09.11. in Gruppe A und blieben stehen.

**J6. Zweig.** `versuch/tetraeder` hat **keinen** Commit, der nicht in `main` steckt (0 voraus, `main` 26 voraus). Die offene Frage aus Abschnitt H ist damit erledigt, der Zweig ist überflüssig (`git branch -d`, kein Datenverlust).

**J7. Lose Dateien.** `examples/`: sechs Dateien und `x_achse_test_ergebnisse/` nicht in Git (`.lauf_08.yaml`, `Test 1 V1.sopt`, `winkel_test.yaml`, `Winkel test.STEP`, `Winkel_lastflaeche.stl`, `x_achse_test.sopt`).
`__tracked_surface.stl` (84 KB) entsteht im Arbeitsordner jedes Laufs und Tests (Zwischendatei von pytetwild/fTetWild, nicht von uns geschrieben); in `.gitignore` nicht ausdrücklich, aber ignoriert.
`ergebnisse/` 719 MB, unverändert (Entscheidung vom 13.11.).

**J8. Dokumente.** `arbeitsstand.md` 9.901 Zeilen, `befunde.md` 5.763; die drei `vorschlag_*` (projekt, wandbreite, cad_offsetkoerper) stehen weiter als erledigt vermerkt, aber nicht archiviert (Quelltexte verlinken sie).

## K. Ausgeführt nach der Freigabe vom 14.11.2026 („kannst du löschen, wenn du dir sicher bist")

Alles steht im Git-Verlauf (Commit davor: bb13996) und lässt sich dort holen.

**Gelöscht (J1, 4 tote Definitionen):** `fem/lasten.py schwerkraft_gewicht_N`, `material/orthotrop.py _NORMAL` (mit seinem Kommentar), `ui/einheiten.py INTERN`, `ui/qt/fenster.py MAUSBELEGUNG`. Letztere war nicht nur
tot, sondern **falsch**: Sie nannte "links = schieben", die gültige Belegung steht in `ui/qt/kamera.py` (links berührt die Kamera nicht).
**Parameter entfernt (J3, 3 von 4):** `_ebene_der_gruppe(..., toleranz_mm)`, `_zeit_in_bericht(..., k)` und im core `herkunft_mindestdicke(..., d_druck)` (Opus, mit zwei neuen Tests `TestHerkunftMindestdicke`).
**Bewusst nicht:** `zonennetz(aufgabe, dichte)` behält den Parameter: Tests und die zitierten Spikes `b2_offsetkoerper` und `morphologie_nachbearbeitung` rufen es mit zwei Argumenten auf.
**Spikes (2 von 4):** `spikes/tet_loesung_kosten.py` (kein Verweis) und `spikes/m8_fenster_probe.py` (nur im Docstring von `archiv/m8_sprache_probe.py` genannt, kein Import) gelöscht. **Nicht gelöscht:**
`amg_hierarchie_vergleich.py` (importiert von `archiv/amg_parameter.py`) und `xi0_fortsetzung.py` (importiert von `archiv/dichteanstieg_folgen.py`); beide archivierten Spikes sind im Arbeitsstand als Beleg zitiert und
würden sonst nicht mehr starten. Dasselbe Muster wie am 09.11.: Verweise in **archivierten** Spikes mitprüfen.
**Zweig:** `versuch/tetraeder` gelöscht (`git branch -d`, 0 Commits, die nicht in `main` stecken).
**Offen (Entscheidung des Nutzers):** J2 (zehn Namen, die nur Tests nutzen, darunter `schwerkraft_knotenkraefte`, `fliehkraft_knotenkraefte`: erst die zugehörigen Tests umschreiben), die sechs losen Dateien in `examples/`,
`ergebnisse/` (719 MB), die vier Dokumente zum Archivieren (J8).

## L. Ausgeführt am 14.11.2026 (Auftrag des Nutzers: die vier offenen Punkte aus K erledigen)

Commit davor: 23a8bc8. Alles Code und Dokumentation steht in Git; **`ergebnisse/` ist nicht in Git, die Löschung dort ist endgültig.**

**1. Die zehn Namen, die nur Tests nutzen** (je Name einzeln entschieden):
- *Gelöscht:* `ist_vollstaendig` (Tests nutzen `was_fehlt(...) == ()`), `schaetzung_fuer_anzeige` (der Materialdialog zeigt die Schätzung über `profil_aus_werten`; die zwei zugehörigen Tests entfielen),
  `schwerkraft_knotenkraefte` und `fliehkraft_knotenkraefte` (Opus; die Tests rufen `*_elementlasten` und `volumenlast_matrix` über die neue Testhilfe `volle_volumenlast` in `tests/hilfen.py` auf; zwei Tests in
  `test_volumenlast_dichte.py` vergleichen jetzt gegen eine unabhängige Summe der Elementlasten auf die Knoten statt gegen denselben Ausdruck, also strenger).
- *In die Testhilfen verschoben (`tests/hilfen_ui.py`):* `ZOLL`, `UNUEBERSETZT`, `befehl_zu`.
- *Benutzt statt gelöscht:* `RUECKGABE_PROGRAMMFEHLER`; `cli.py` gab ein nacktes `return 1` zurück und nimmt jetzt die Konstante.
- *Bewusst geblieben:* `generisches_profil` (steht in `docs/materialien_und_profile.md` als Quelle der fünf mitgelieferten `generisch_*.yaml`; ein Test prüft die Übereinstimmung) und `vergleiche_festigkeit`
  (mit `Festigkeitsvergleich` und `auslastung_netzmodell`; das Konzept verlangt "Auslastung und Abweichung zum Voxel-FE", ob der Produktpfad dieselbe Aufgabe über `strength/netzspannung.py` löst, ist **nicht geklärt**:
  erst klären, dann löschen).
  **Geklärt am 14.11.2026:** Der Produktpfad löst die Aufgabe **nicht** darüber: `Festigkeitsvergleich`, `vergleiche_festigkeit` und `auslastung_voxelmodell` (`nachweis.py`) werden in `src/` von nichts aufgerufen; "Abweichung zum Voxel-FE" kommt aus `validation/am_netz.py` (`abweichung_auslastung`, im Bericht und in `projekt.py`). `auslastung_netzmodell` nutzt nur `vergleiche_festigkeit`; `glaette_im_radius`, `tetspannungen` u. a. aus derselben Datei nutzt dagegen `am_netz.py`.
  **Entscheidung: bleibt als Prüfwerkzeug** (nur Tests und Spikes): Es hält den gemessenen Befund fest, dass Zone und Glättungsradius **absolut** sein müssen (`TestDieZoneMussAbsolutSein`), und die Handrechnung (600 N auf 10 x 10 mm = Auslastung 0,4). Löschen hieße, diese Tests samt Befund zu verlieren; es ist kein Teil des Produkts.
**2. Lose Dateien in `examples/`:** `winkel_test.yaml`, `Winkel test.STEP`, `Winkel_lastflaeche.stl` (zusammen 25 KB; Tests und `netzspannung.py` zitieren "Winkel test" als Messfall) sind in Git.
`.gitignore` ignoriert jetzt `examples/*.sopt`, `examples/*_ergebnisse/`, `.lauf_*.yaml`. Auf der Platte unverändert: `Test 1 V1.sopt`, `x_achse_test.sopt`, `x_achse_test_ergebnisse/` (17 MB), `.lauf_08.yaml`.
**3. `ergebnisse/` (753 MB auf 527 MB):** 55 Einträge, 200 MB gelöscht, Protokoll in der Sitzung. Familien ohne jede Verwendung in Code, Tests, Skripten und Spikes (je Familie gegengeprüft): `hybrid_*` (die Spikes
sind seit 09.11. gelöscht), `amg_150_gehalten*`, `stufenlauf_*` (das Modul `optimize/stufen` ist seit 09.11. gelöscht), `z88*` (Bildschirmfotos, Installationsprotokolle, Handbuchauszüge der Z88-Bewertung, 62 MB), `m5_zonen_*`.
**Geblieben:** alle `.json`/`.jsonl` (Messprotokolle, zusammen unter 1 MB, die Zahlen hinter den Abnahmen), `step_probe` (382 MB, Bezug für die STEP-Ausgabe), `ansicht_probe`, `winkel_test`, `morphologie_1mm_*`,
`tet_mit_festigkeit*`, `amg_150_frisch*`, `screening_*`, `m5_abnahme_*`, `bilder`, `m4`. `docs/aufraeumen_ergebnisse_loeschliste.txt` enthält jetzt die verbliebenen Namen.
**4. Archiviert nach `docs/archiv/`:** `vorschlag_projekt.md`, `vorschlag_wandbreite.md`, `vorschlag_cad_offsetkoerper.md` (Stufe C, NURBS, steht weiter in der Roadmap), `vorschlag_datenblattmodus.md` (gebaut, siehe
`materialien_und_profile.md` §7). 26 Verweise in 18 Dateien (Quelltexte, Tests, Konzept, Arbeitsstand, Roadmap, zwei Spikes) auf den neuen Pfad gesetzt; diese Liste bleibt als Verlauf unverändert.
**Offen:** `plan_multigrid.md` (Stufe 4 steht noch als offen), `auftrag_fasertypen.md`, `vorschlag_grob_zu_fein.md` (offen, v2), `arbeitsstand.md` 9.900 Zeilen und `befunde.md` 5.763
(65 Verweise auf Überschriften verhindern das Aufteilen), die Spikes `amg_hierarchie_vergleich` und `xi0_fortsetzung` (von archivierten Spikes importiert).

## M. Bestandsaufnahme vom 17.11.2026 (nichts gelöscht; Anlass: Roadmap-Punkt 4, Aufräumen/Auslieferung)

Nur der Unterschied zu K und L (14.11.). Werkzeuge wie in J: eigene `ast`-Skripte, `ruff --isolated --select F401,F841,F811,ERA001,ARG001,B007`, Textsuche; kein neues Werkzeug.

**M1. Folgen der Strg-Auswahl (16.11.) -- veraltete Texte.** Der Knopf „Kraft mehrfach" ist weg (Nutzer), die Übersetzungen dazu stehen noch in `ui/sprache.py` (`KATALOG`), ohne Fundstelle im Quelltext (7):
„Mehrere Flächen oder Bohrungen zusammen markieren, ...", „Nacheinander die Flächen und Bohrungen anklicken, ..." (zwei Fassungen), „Was soll auf den gesammelten Stellen gelten?", „Kraft mehrfach",
„Stellen für die Kraft gesammelt.", „Weitere anklicken oder den Knopf erneut drücken, ...". Vorschlag: löschen (kein Verlust, im Git).
`docs/roadmap_v1.md` Zeile 45 nennt noch den Knopf „Kraft mehrfach" (als erledigt durchgestrichen): einen Satz „ersetzt am 16.11. durch Strg+Klick" anhängen. `docs/konzept.md` Zeile 270 nennt den Knopf nicht, bleibt.
Kein Verweis mehr auf `test_ui_kraft_mehrere.py` außer im Kopf von `test_ui_strg_auswahl.py` (dort als Verlauf gewollt).

**M2. Weitere Übersetzungen ohne Fundstelle (4, nicht von dieser Sitzung):** „1,7 * d_min, damit auch Wände den Mindestdurchmesser einhalten", „es gilt E2 = E1", „intern t/mm^3; PLA liegt bei 1,24",
„starr, alle drei Richtungen". Vermutlich Texte, die aus Daten oder Dokumenten kommen und dynamisch übersetzt werden: **erst prüfen**, wo sie herkommen, dann entscheiden.

**M3. Öffentliche Namen nur mit Tests als Nutzer (5):** `material/klassen.py generisches_profil` und `ergaenze`, `material/schaetzung.py schaetze_fehlende`, `ui/qt/leiste.py alle_befehle`, `validation/festigkeit_netz.py vergleiche_festigkeit`.
`generisches_profil` und `vergleiche_festigkeit` sind am 14.11. bewusst behalten (L1). **Neu in der Liste:** `ergaenze`, `schaetze_fehlende`, `alle_befehle`: je Name klären (geplante Funktion oder weg mit den Tests).

**M4. `ruff` mit Zusatzregeln.** `ARG001` unbenutzte Parameter: `postprocess/fertigstellen.py:88 zonennetz(..., dichte)` (bekannt, bewusst behalten, L), **neu** `ui/entwurf.py:257 wechsle_modus(..., verfuegbar_gb)`
(Parameter wird im Rumpf nicht gelesen; Aufrufer prüfen, ob ihn jemand übergibt). `ERA001` (auskommentierter Code): drei Treffer in `geometry_in/auswahl.py` (Zeilen 144, 189, 215) und einer in `ui/qt/fenster.py:799`
sind nach Ansicht Kommentare mit Formeln oder Konzeptzitat, kein Code: nur ansehen.

**M5. Spikes (46 in `spikes/`, 33 in `spikes/archiv/`).** Ohne Bezug aus `src` oder Tests (nur Dokumente zitieren sie): `amg_hierarchie_vergleich`, `beanstandungen`, `gitter_tetraeder`, `halten_lauf`, `iteration_profil`,
`loeser_vergleich`, `m4_anisotropie`, `mehrgitter_lauf`, `nachweis_streuung`, `quader_netzvergleich`, `rest_profil`, `spannung_konvergenz`, `spmv_threads`, `voxel_gegen_netz`, `werkstoff_sensitivitaet`, `xi0_fortsetzung`;
im Archiv alle bis auf `loeser_feinabstimmung` (von `fem/parallel.py` zitiert). Neu seit J: `nachweis_streuung`, `spannung_konvergenz`, `werkstoff_sensitivitaet`, `quader_netzvergleich` stammen aus den Messungen vom 14. bis 16.11.
Ob sie **laufen**, ist nicht geprüft. Vorschlag: nichts löschen, bevor der Arbeitsstand-Abschnitt, der sie zitiert, nicht neu gelesen ist (Muster aus G und K: Verweise aus archivierten Spikes mitprüfen).

**M6. Dateien außerhalb des Codes.** `ergebnisse/` 527 MB (in `.gitignore`), unverändert seit 13.11. `downloads/` 2,1 MB (ignoriert), `__tracked_surface.stl` im Wurzelordner (84 KB, Zwischendatei von fTetWild, ignoriert).
`examples/`: **nicht eingecheckt** `Kopfhalter.step`, `Wandwinkel.step`, `wippe.step` (Nutzerdateien, nicht anfassen), dazu geändert `examples/ergebnis/pruefansicht.html` und `verlauf.jsonl` (Läufe des Nutzers; zurücksetzen oder
einchecken ist seine Entscheidung). Ignoriert, auf der Platte: `Test 1 V1.sopt`, `Wandwinkel.sopt`, `x_achse_test.sopt` (4,1 MB), `Test 1.log`, `.lauf_*.yaml`, `.bezug1mm.yaml`, `x_achse_test_ergebnisse/`.

**M7. Dokumente.** `arbeitsstand.md` 10.500 Zeilen (0,85 MB), `befunde.md` 5.763: weiter nicht teilbar (Verweise auf Überschriften, siehe H und L). Offen wie in L: `plan_multigrid.md` (Stufe 4), `auftrag_fasertypen.md`,
`vorschlag_grob_zu_fein.md` (v2), `vorschlag_isotrop.md`, `aufraeumen_ergebnisse_loeschliste.txt` (Liste der Namen, keine Empfehlung).

**Entscheidungen, die beim Nutzer liegen:** (a) M1 löschen (unstrittig, ich würde es ohne weitere Rückfrage tun); (b) M3 `ergaenze`, `schaetze_fehlende`, `alle_befehle`: behalten oder mit Tests entfernen; (c) M4 `verfuegbar_gb` entfernen;
(d) M5: welche der 16 Spikes ohne Testbezug sollen gehen; (e) M6: die zwei geänderten Dateien unter `examples/ergebnis/`.

## N. Ausgeführt am 17.11.2026 (Auftrag des Nutzers: „löschen, was nicht mehr gebraucht wird; was unsicher ist, erst mal liegen lassen")

Alles steht im Git-Verlauf. **Gelöscht:** (M1) acht Übersetzungen zum entfernten Knopf „Kraft mehrfach" (eine mehr als in M1 genannt, meine Suche hatte sie übersehen);
(M4) der unbenutzte Parameter `verfuegbar_gb` von `ui/entwurf.py wechsle_modus`.
`docs/roadmap_v1.md`: Vermerk, dass Strg+Klick den Knopf ersetzt hat.
**Zurückgenommen:** `ergaenze` und `schaetze_fehlende` waren zuerst gelöscht, werden aber von `scripts/filamente_importieren.py` gebraucht (die Suche hatte `scripts/` nicht erfasst; der Test des Skripts hat es gezeigt) und sind wiederhergestellt. **Lehre:** Bei "nirgends benutzt" immer auch `scripts/` durchsuchen.
**Bewusst geblieben:** `ergaenze`, `schaetze_fehlende`, `alle_befehle` (Zugang der Tests und Testhilfen zu `GRUPPEN`, kein toter Code); M2 (vier Übersetzungen ohne Fundstelle, Herkunft unklar); M4 `ERA001`-Treffer (Kommentare);
M5 alle Spikes; M6 die Dateien des Nutzers unter `examples/`; M7 die Dokumente.

## O. Bestandsaufnahme und Ausführung vom 21.11.2026 (Anlass: Roadmap-Punkt 4, nur der Unterschied zu M und N)

Werkzeuge wie in J: `ruff --isolated --select F401,F841,F811,ERA001,ARG001,B007` über `src` und `scripts`. **Ergebnis: nichts Neues.** Es bleiben dieselben Treffer wie am 17.11. (`zonennetz(..., dichte)` bewusst behalten, drei `ERA001` in
`geometry_in/auswahl.py` und einer in `ui/qt/fenster.py` jetzt Zeile 818: Kommentare, kein Code). Seit dem 17.11. neu eingecheckt: das Paket `analyse/` (Schnellanalyse), `fem/matrixfrei`, `optimize/mma_kern`,
`manufacturing/bruecke_kerne`, die Spikes `beschleunigung/`, `numba_bruecke/`, `schnellanalyse/` und `docs/recherche_2026-11-17/`; alle von Tests oder Dokumenten benutzt, keiner ein Löschkandidat.
**Ausgeführt:** `.gitignore` ignoriert jetzt `.oberflaeche.schnellanalyse.json` (Arbeitsstand der Oberfläche neben der Konfiguration) und `__tracked_surface.stl` (Zwischendatei von fTetWild; die Regel
`!examples/**/*.stl` hatte sie unter `examples/` wieder freigegeben). **Nicht angefasst:** `AGENTS.md` und `.agents/` (Dateien aus der Arbeit mit Codex, Entscheidung des Nutzers), `examples/Kopfhalter.step`, `U-Halter.step`,
`Wandwinkel.step`, `Fontblock.step`, `wippe.step` (Nutzerdateien), `ergebnisse/` (926 MB, davon 365 MB `step_probe`; die Läufe vom 20./21.11. sind im Arbeitsstand als Beleg zitiert, Checkpoints und Netzdateien darin
regenerierbar, aber Entscheidung des Nutzers). **Weiter offen wie in M7:** `arbeitsstand.md` (jetzt etwa 10.900 Zeilen), `befunde.md`, `plan_multigrid.md`, `auftrag_fasertypen.md`.
