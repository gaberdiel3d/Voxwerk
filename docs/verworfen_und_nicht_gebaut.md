# Verworfen und nicht gebaut

Stand 10.11.2026. Dieses Dokument sammelt, was im Konzept (`docs/konzept.md`) vorgesehen oder
erwogen war und **nicht im Programm steht**. Es hat zwei Teile: A. Verworfen (ausprobiert oder bewusst
abgelehnt, mit Grund) und B. Nicht gebaut (vorgesehen, aber nicht in v1; die Punkte für v2 stehen
zusätzlich in `docs/v2.md`). Gelöschter Code ist über Git wieder zu holen; der Stand vor dem
Aufräumen ist der Commit `89cd9ea`, z. B. `git show 89cd9ea:src/strukturoptimierer/optimize/stufen.py`.

Kennzeichnung wie im Konzept: **[A]** Annahme, **[L]** Literatur, **[R]** gerechnet. Wo die
Begründung eine Messung ist, steht der Verweis auf `docs/arbeitsstand.md` oder den Commit; wo ich sie
aus dem Konzept ableite statt aus einer Messung, steht es dabei.

## A. Verworfen

### A1. Tetraeder-Pfad in der Optimierung (gebaut, gemessen, entfernt)

- **Was:** Optimierung nicht auf dem Voxelgitter, sondern auf einem Tetraedernetz
  (`design/tetabbildung`, `fem/tetoperator`, `optimize/tetfestigkeit`, `optimize/tetfunktionale`),
  auch als Hybrid (Voxel, dann Tetraeder).
- **Warum verworfen:** Das Produkt rechnet die Optimierung auf Hexaedern (Mehrgitter) und weist am
  Tetraedernetz nach. Der Tetraeder-Pfad blieb ein Versuch (Zweig `versuch/tetraeder`), kam nie in die
  Hauptkette und kostete Pflegeaufwand. Die Messungen stehen in `docs/arbeitsstand.md` (Abschnitte
  zu Tetraedern) und im Commit `a3ab4bc`.
- **Was bleibt:** Der **Nachweis** am Tetraedernetz (`validation/am_netz.py`, fTetWild, scikit-fem,
  quadratische Tetraeder) und die Spannungsansicht daraus. Das ist Konzept Ebene 3 und gehört zum Produkt.
- **Zurückholen:** `git show 89cd9ea:<Pfad>`.

### A2. Grob-zu-fein (Stufenlauf, Gitterwechsel)

- **Was:** Erst auf grobem Gitter optimieren, das Ergebnis auf ein feineres übertragen und
  fortsetzen (`optimize/stufen`, `design/gitterwechsel`). Konzept Zeile „Mehrfachauflösung (grob zu
  fein) ist eine spätere Option".
- **Warum verworfen:** Wirkung auf Rechenzeit und Ergebnis ließ sich nicht belegen; die Mindestgröße
  (Filterradius in mm) ändert beim Gitterwechsel ihre Lage relativ zum Gitter. Für die Entscheidung gelten
  die Messungen im Arbeitsstand; entfernt im Commit `a3ab4bc`.
- **Idee lebt weiter** als „adaptive Voxel" (`docs/v2.md`, `docs/vorschlag_grob_zu_fein.md`): nicht
  nacheinander grob und fein, sondern ein Gitter mit lokal feineren Zellen.

### A3. Mindestgröße am Voxelmodell messen (`design/mindestgroesse`)

- **Was:** Messung der Mindestdicke am binarisierten Voxelmodell während der Rechnung.
- **Warum verworfen:** Die Mindestgröße wird über Filter und die reduziert robuste Formulierung b1n
  erzwungen (`optimize/robust.py`) und am **Netz** gemessen (`manufacturing/mindestdurchmesser.py`);
  die Voxelmessung war überholt und nur noch in einem Spike benutzt.

### A4. Gmsh als Vernetzer (Lizenz)

- **Was:** Tetraedernetz des Nachweises mit Gmsh.
- **Warum verworfen:** GPL-2+, sperrt den Verkauf des Produkts. Ersatz fTetWild (MPL-2.0, `pytetwild`) seit
  01.11.2026 (Commit `5d40320`, `5501624`). Gmsh steht im Konzept nur noch als Historie (Einrichtung) und in
  Spikes.
- **Weitere geprüfte Vernetzer:** Netgen (LGPL, STL-Import scheiterte), TetGen 1.6 (AGPL), CGAL (GPL), eigenes
  Gitter-Verfahren (`spikes/gitter_tetraeder.py`, Fremdcode frei). Siehe `docs/stueckliste.md`.

### A5. Konvergenzabbruch

- **Was:** Automatischer Abbruch der Optimierung bei kleiner Änderung.
- **Warum verworfen:** Entscheidung des Nutzers am 29.10.2026; der Lauf endet an der festen
  Iterationsgrenze. Änderung und Grauanteil bleiben Diagnosegrößen.

### A6. Verkleinerter Filterradius statt Formel (`R_xy = d_min`)

- **Was:** Filterradius gleich Mindestdurchmesser.
- **Warum verworfen:** Gemessen bei 1 mm Voxelkante: 10-fach mehr dünne Stellen (0,62 % statt 0,06 %
  der Fläche unter 3 mm). Konzept, Abschnitt „Mindestgröße". Die Formel `R_xy = d_min / 0,59` bleibt.

### A7. Werkzeugwahl: nicht übernommene Verfahren

Aus der Tabelle „Werkzeugwahl" im Konzept (Begründungen dort; keine eigenen Messungen, Einordnung [L]/[A]):

- BESO/ESO, Level-Set, MMC/MMV: nicht gewählt zugunsten SIMP mit Dichtefilter, weil Festigkeits- und
  Herstellbarkeitsbedingungen dort am besten belegt sind.
- Maschinelles Lernen, differenzierbare FE-Pakete (torch-fem u. a.), GPU-/Mehrgitter-Löser als
  Eigenbau-Ersatz: nicht übernommen; der Rechenkern ist eigenes NumPy/SciPy-FE mit Mehrgitter (CPU).
- Unstrukturierte Netze für die Optimierung: siehe A1.

### A8. Gewichtete Rangfolge der Druckausrichtung

- Zusatzkriterien der Ausrichtung laufen **der Reihe nach, ohne Gewichte** (Konzept M7); eine
  Gewichtssumme wurde bewusst nicht gebaut, damit der Nutzer die Entscheidung nachvollziehen kann.

### A9. Starre Kopplung für Bolzenlöcher

- Abgelehnt, weil sie das Loch künstlich versteift (Konzept „Lager und Lasten", „Typische Fehler").
  Es gibt verteilte Knotenkräfte (gleichmäßig oder kosinusförmig).

## B. Vorgesehen, aber nicht (vollständig) gebaut

Diese Punkte stehen im Konzept oder in der Roadmap, sind aber im Programm nicht oder nur teilweise
vorhanden. Die, die weitergeführt werden sollen, stehen in `docs/v2.md`.

| Punkt | Stand | Quelle |
| --- | --- | --- |
| Isotroper Modus (Metall, Fräsen, Guss) | Grenzfall im Modell, kein Schalter, kein Profil | Memory, Roadmap 7.1 → `docs/v2.md` |
| STEP-Stufe C (Freiform-NURBS wie in NX) | nicht gebaut; Stufen A und B (Auflösung, Ebenen und Zylinder) gebaut | Roadmap 7.2 → `docs/v2.md` |
| Art der Glättung wählbar (keine / Taubin / NX-artig) | nur Taubin-Schritte 0 bis 50 | Roadmap 7.2 → `docs/v2.md` |
| Adaptive Voxel | nicht gebaut; Schieber bis 2,0 mm als Übergang | Roadmap 7.4 → `docs/v2.md` |
| Mehrkern über das Matrix-Vektor-Produkt hinaus, float32 | nicht gebaut; nur nach Messung und Rückfrage | Roadmap 7.3 → `docs/v2.md` |
| Design und Darstellung des ganzen Programms | teilweise (orange Körper, Kanten, Zonenumrisse) | Roadmap 7.5 → `docs/v2.md` |
| Knopf „kleinstmögliche Masse" | nicht gebaut, Fragen offen | Roadmap 7.6 → `docs/v2.md` |
| Kriechen | nicht gebaut (braucht zeitabhängiges Material und Messwerte) | Konzept „Version 2 und 3" |
| Schlechtester Lastfall statt gewichteter Summe | nicht gebaut; Gewichte w_k sind fest 1 | Konzept „Version 2 und 3" |
| Druckpfad (Bahnen, Wände, Füllung, Muster) im Material- und Festigkeitsmodell | nicht gebaut | Konzept „Version 2 und 3" |
| Wechselwirkungs-Kriterien (Tsai-Wu, Hoffman) | nicht gebaut; Maximalspannungs-Moden | Konzept „Festigkeit" |
| Beulen mit `*BUCKLE` im Nachweis | im Konzept erwähnt; nicht gebaut [prüfen] | Konzept „Nachweis" |
| Lochleibung und Randabstand gedruckter Bohrungen | nicht im Modell | Konzept „Grenzen" |
| Kegel-/Eigengewicht als Volumenlast | nur im Expertenfeld, standardmäßig aus [prüfen] | Konzept „Annahmen" |
| Mehrere Gitterstufen / Mehrfachauflösung | siehe A2 | Konzept |
| Zugproben und Abnahme an weiteren Bauteilen | hängt an Hardware des Nutzers | Arbeitsstand |

Mit [prüfen] markierte Zeilen habe ich nicht gegen den Code abgeglichen; sie sind aus dem Konzepttext
übernommen.

## C. Stellen im Konzept, die dem Programm heute widersprachen (angewendet am 11.11.2026)

Gemäß CLAUDE.md wird das Konzept nicht eigenmächtig geändert. Der Nutzer hat die Änderungen am 11.11.2026 freigegeben; sie stehen jetzt im Konzept (Punkt 7 entfiel, die Einheiten-Einstellung ist gebaut):

1. **Projektstruktur** nennt den Ordner `gui`; im Programm heißt er `ui` (`ui/qt`). Der leere Ordner
   `src/strukturoptimierer/gui` ist nicht versioniert.
2. **Vergröberung vor dem Vernetzen** („bleibt bis zur Entscheidung im Ablauf"): ist entschieden, sie bleibt,
   mit Abschwächungsstufen und Rückfall auf das unveränderte Netz (Konzept Zeile ~122 nennt es schon).
3. **M3 „Gmsh, CalculiX"** und die Einrichtungsschritte nennen Gmsh und pythonocc-core; beides ist nicht
   mehr im Produkt (Hinweis „Historisch" steht schon im Einrichtungsabschnitt, M3 hat ihn nicht).
4. **„Mehrfachauflösung (grob zu fein) ist eine spätere Option"**: ausprobiert und entfernt (A2).
5. **Mindestgröße**: Der Abschnitt nennt „Ausbau: robuste Formulierung" als Ausblick; b1n ist gebaut und
   steht im selben Abschnitt darunter. Der Ausblicksatz ist überholt.
6. **Spannungsansichten** und **`spannung_netz.npz` / `spannungsbild.npz`** stehen unter „Bericht und
   Ausgabedateien" nicht in der Dateiliste (nur in den Aufzählungspunkten oben im Konzept).
7. ~~Einheiten-Einstellung~~: **gebaut am 08.11.2026** (Commit `362de6a`, `ui/einheiten.py`); der frühere Eintrag "nicht gebaut" war falsch und ist berichtigt (11.11.2026). Offen sind nur Messwerkzeug und Offset-Feld (`docs/v2.md` Punkt 8).

## D. Nach dem Messen nicht gebaut (11.11.2026)

- **Mehrgitter-Hierarchie über mehrere Iterationen wiederverwenden.** Gemessen: Bei k = 1 steigen die CG-Schritte von 10 auf 15,
  die Lösezeit um 0,30 s je Lösung gegen 0,61 s gesparten Aufbau bei mindestens zwei Lösungen je Faktorisierung; ab k = 2 ein
  Verlust. Messung und Einschränkungen: `docs/arbeitsstand.md`, Abschnitt "Mehrgitter-Hierarchie ... gemessen, nicht gebaut",
  Skript `spikes/archiv/hierarchie_wiederverwenden.py`.
- **Grafikkarte (OpenCL) und mehr Kerne in der Optimierungsschleife.** Nach der Profilmessung nicht gebaut (Schleife 1,9 s je
  Iteration bei 47 000 Elementen, Produkt schon auf vier Threads und bandbreitenbegrenzt, Karte mit 8 GB für große Fälle zu
  klein); kein Prototyp, Einschätzung. Siehe `docs/arbeitsstand.md`, "Profilmessung einer Iteration".
- **Weitere Optionen im Abschnitt `experte` (Filterradius in z, p, beta, Iterationen, Bewegungsgrenze, Löser).** Das Konfigurationsbeispiel des Konzepts nannte sie, angeschlossen wurden sie nie: Gelesen werden nur `glaettungsschritte` und `stuetzgewicht`. Seit dem 23.11.2026 gibt jeder andere Schlüssel im Abschnitt eine Warnung (`config/lesen.py`, `EXPERTE_GELESEN`), und das Konzept nennt nur noch die gelesenen Schlüssel (Entscheidung des Nutzers am 23.11.2026). Wer eine Option anschließt, nimmt sie zugleich in `EXPERTE_GELESEN`, in die Eingabeprüfung und ins Konzept auf; als v2-Punkt bei Bedarf.
