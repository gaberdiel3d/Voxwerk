# Voxwerk 0.10.0

## Deutsch

**Neu: Bolzenlager**
An einer Bohrung legst du jetzt einzeln fest, ob der Bolzen radial, axial oder tangential (gegen Verdrehen) hält.
Radial trägt der Bolzen nur auf der Seite, auf die er drückt, so wie ein echter Bolzen in einer Bohrung. Das feste
Lager bleibt der Standard.

**Schneller und sparsamer**
- Optimierung, Festigkeitsprüfung und Nachweis am Netz rechnen deutlich schneller. Gemessen von Knopfdruck bis
  Ergebnis: Halter von 97 auf 23 Minuten, Fontblock von 162 auf 74 Minuten.
- Der Nachweis am fertigen Netz braucht weniger Arbeitsspeicher, bei großen Teilen etwa die Hälfte. Die
  Speicherprüfung vor dem Start schätzt dadurch realistischer und warnt seltener unnötig.
- Das Netz für den Nachweis entsteht schneller (am U-Halter 4 statt 13 Minuten).

**Neu: Rückfrage, wenn die Festigkeit nicht hält**
Hält das Bauteil die Last nicht, rechnet Voxwerk nicht mehr selbst mehrere lange Durchläufe nach. Stattdessen fragt
dich nach dem Lauf ein Fenster: Es nennt die Auslastung und empfiehlt eine geringere Gewichtsreduktion. Die Empfehlung
ist auf Schieber, Prozentfeld und Zielmasse (g, kg oder lb) voreingestellt, du kannst sie ändern.
- **Abbrechen und Eingaben überarbeiten:** Es wird nichts gerechnet, das Ergebnis bleibt stehen.
- **Weiter mit neuen Werten:** Voxwerk rechnet ab dem letzten Ergebnis weiter, nicht von vorn.

Der Haken dafür heißt jetzt **Bei überschrittener Festigkeit nachfragen**. In der Kommandozeile steht die Empfehlung
im Protokoll und im Bericht; mit `rechne --weiter-ab LAUFORDNER` rechnest du ab einem Lauf weiter.
`--keine-nachrechnung` gibt es bei `rechne` nicht mehr.

**Behoben**
- Ein geschützter Bereich, der weniger als eine halbe Voxelkante ins Bauteil reicht, erfasste kein Element, und die
  Meldung sagte nicht, warum. Jetzt nennt sie Voxelkante und Abhilfe (mehr Abstand oder kleinere Voxel), die Zahlen
  sind lesbar.
- Ein geschützter Quader auf einer fast quadratischen ebenen Fläche lag zufällig schräg. Er richtet sich jetzt nach
  der Fläche aus.
- Neue Spalte **Drehung** unter **Alle Definitionen bearbeiten …**: Damit stellst du einen Quader gerade oder drehst
  ihn um seine Dickenrichtung.
- Der Nachweis am Netz zählte am Boden einer Sacklochbohrung mit Lager eine Spannungsspitze mit, die dort nicht
  hingehört. Die Auslastung war dadurch zu hoch und schwankte von Netz zu Netz (Beispiel Torsion: 0,12 bis 0,36 statt
  0,032).

Danke für eure Meldungen! Fehler und Ideen gern im Forum #meldungen-reports.

## English

**New: pin fixture**
On a hole you can now choose separately whether the pin holds radially, axially or tangentially (against twisting).
Radially the pin only carries on the side it presses against, like a real pin in a hole. The rigid fixture stays the
default.

**Faster and leaner**
- Optimisation, strength check and the check on the mesh are much faster. Measured from pressing the button to the
  result: bracket from 97 to 23 minutes, font block from 162 to 74 minutes.
- The check on the finished mesh needs less memory, on large parts about half as much. The memory check before the
  start therefore estimates more realistically and warns less often without need.
- The mesh for the check is built faster (U bracket: 4 instead of 13 minutes).

**New: a question when the strength is not sufficient**
If the part cannot carry the load, Voxwerk no longer runs several long recalculations on its own. Instead a window
asks you after the run: it shows the utilisation and recommends a smaller weight reduction. The recommendation is
preset on the slider, the percentage field and the target mass (g, kg or lb); you can change it.
- **Cancel and revise inputs:** nothing is calculated, the result stays.
- **Continue with new values:** Voxwerk continues from the last result instead of starting over.

The checkbox for this is now called **Ask when the strength is exceeded**. On the command line the recommendation is
in the log and the report; `rechne --weiter-ab RUN_FOLDER` continues from a run. `rechne` no longer has
`--keine-nachrechnung`.

**Fixed**
- A protected region reaching less than half a voxel edge into the part captured no element, and the message did not
  say why. Now it names the voxel edge and the fix (more offset or smaller voxels), and the numbers are readable.
- A protected box on an almost square flat face ended up at a random angle. It now aligns with the face.
- New **Rotation** column under **Edit all definitions …**: use it to straighten a box or turn it about its
  thickness direction.
- The check on the mesh counted a stress peak at the bottom of a blind hole with a fixture that does not belong
  there. The utilisation was too high and varied from mesh to mesh (torsion example: 0.12 to 0.36 instead of 0.032).

Thanks for your reports! Bugs and ideas are welcome in the #meldungen-reports forum.
