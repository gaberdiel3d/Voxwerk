# Voxwerk 0.13.0

## Deutsch

**Neu: Leichter bauen, mit klarer Antwort**
- **So leicht wie möglich:** Voxwerk sucht das leichteste Bauteil, das deinen Sicherheitsfaktor und deine
  Verformungsgrenze noch einhält. Die Suche rechnet mehrere Läufe und dauert entsprechend länger.
- **Ansicht „Bruchgefahr“:** zeigt, wo das Bauteil zuerst brechen würde, und den rechnerischen Sicherheitsfaktor.
- **Prüfung vor dem Lauf:** Voxwerk sagt dir gleich am Anfang, wenn das Bauteil auch ohne Gewichtsreduktion nicht hält.
- **Hinweis auf kippende Bohrungen:** Du erfährst, wenn sich eine belastete Bohrung unter Last schief stellt.

**Neu: Mehr Vorgaben für die Optimierung**
- **Verformung je Kraft:** Begrenze für jede Kraft einzeln, wie weit sich die Stelle verschieben oder verdrehen darf.
- **Winkelbereich für Kräfte:** für Teile, bei denen die Kraft aus verschiedenen Richtungen kommt, zum Beispiel bei einer
  schwenkbaren Lampe.
- **Frequenzbereich freihalten:** Das Bauteil soll in diesem Bereich nicht mitschwingen, etwa bei der Drehzahl deines
  Motors. Ein Diagramm zeigt, bei welchen Frequenzen es mitschwingt.
- **Drehsymmetrie:** Die Form wiederholt sich um eine Achse, zum Beispiel für Räder und Knäufe.

**Einfacher zu bedienen**
- Flächen, Kanten und Punkte wählst du überall auf die gleiche Weise über Auswahlfelder. Strg brauchst du dafür nicht mehr.
- Das Kraftfenster ist neu geordnet, und Kraftpfeile sind auch an kleinen Bohrungen zu sehen.
- Zusammenhängende Flächen, etwa eine Schraubensenkung, bekommen einen gemeinsamen Schutzbereich. An Bohrungen und
  Senkungen lässt er sich verlängern.
- **Messen** zeigt den kürzesten Abstand zwischen zwei Stellen A und B.
- Namen und Ergebnisordner richten sich nach der Sprache des Programms.

**Schneller und sparsamer**
- An drei Testteilen war der ganze Lauf 11 bis 27 % kürzer als mit 0.12.0, die neue Prüfung vor dem Lauf schon mitgerechnet.
- Dabei brauchte Voxwerk 0,3 bis 1,1 GB weniger Arbeitsspeicher. Die Speicherwarnung schätzt jetzt genauer.

**Behoben**
- Nach dem ersten Speichern eines neuen Bauteils war das Ergebnis aus dem Projekt verschwunden. Danke für die Meldung
  auf Discord!
- Bei starker Rundung konnten dünne Arme verschwinden.
- Manche Bauteile schwebten ein Stück über dem Druckbett.
- Die Knickprüfung brach bei manchen Bauteilen ab.
- Sehr feine Voxel zusammen mit geschützten Bereichen konnten den Speicher sprengen.
- Linux: Fehlen Systembibliotheken, sagt Voxwerk jetzt, welche, statt ohne Meldung nicht zu starten.

**Gut zu wissen**
- Ein Lager, das bei deinen Kräften nichts trägt, lässt Voxwerk weg und sagt es dir. Brauchst du es trotzdem, lege auch die
  Kraft an, für die es da ist.
- Ältere Läufe haben die Ansicht „Bruchgefahr“ noch nicht. **Neu fertigstellen** ergänzt sie, ohne neu zu optimieren.
- Alle Werte sind Rechenergebnisse aus Datenblattwerten. Teste wichtige Teile immer selbst.

## English

**New: lighter parts with a clear answer**
- **As light as possible:** Voxwerk searches for the lightest part that still keeps your safety factor and deformation
  limit. The search calculates several runs, so it takes longer.
- **“Failure risk” view:** shows where the part would break first and its calculated safety factor.
- **Check before the run:** Voxwerk tells you right at the start if the part does not hold even without any weight
  reduction.
- **Note on tilting holes:** you are told when a loaded hole tilts under load.

**New: more control over the optimization**
- **Deformation per force:** limit for each force how far its location may move or rotate.
- **Angle range for forces:** for parts where the force comes from different directions, such as an adjustable lamp.
- **Keep frequency range free:** the part should not resonate in this range, for example at the speed of your motor. A
  chart shows at which frequencies it resonates.
- **Cyclic symmetry:** the shape repeats around an axis, for example for wheels and knobs.

**Easier to use**
- You select faces, edges and points the same way everywhere, using selection fields. You no longer need Ctrl for this.
- The force window has been reorganized, and force arrows are visible on small holes too.
- Connected faces, such as a screw countersink, get one shared protected region. On holes and countersinks it can be
  extended.
- **Measure** shows the shortest distance between two places A and B.
- Names and result folders follow the program language.

**Faster and leaner**
- On three test parts, the whole run was 11 to 27 % shorter than with 0.12.0, including the new check before the run.
- Voxwerk needed 0.3 to 1.1 GB less memory on them. The memory warning is now more accurate.

**Fixed**
- After saving a new part for the first time, its result was missing from the project. Thank you for the report on Discord!
- With strong rounding, thin arms could disappear.
- Some parts floated slightly above the print bed.
- The buckling check stopped with an error for some parts.
- Very fine voxels combined with protected regions could run out of memory.
- Linux: if system libraries are missing, Voxwerk now tells you which ones instead of silently not starting.

**Good to know**
- If a fixture carries nothing with your forces, Voxwerk leaves it out and tells you. If you need it anyway, also add the
  force it is there for.
- Older runs do not have the “Failure risk” view yet. **Finish again** adds it without optimizing again.
- All values are calculated from datasheet values. Always test important parts yourself.
