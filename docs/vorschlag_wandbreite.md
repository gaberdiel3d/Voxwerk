# Vorschlag: Mindestdicke aus Wandzahl und Wandbreite

**Stand 08.11.2026. Dies ist ein Vorschlag, keine Änderung.** Das Konzept ist
die verbindliche Quelle; was hier steht, soll erst hinein, wenn der Nutzer es
will. Anlass: Idee des Nutzers vom 03.11. und Gespräch vom 08.11.2026.

## Heute

Eingabe ist `min_durchmesser_xy_mm` (Beispiel 3,0 mm): ein freier Zahlenwert,
der sich auf keine Slicer-Einstellung bezieht. Daraus folgt der Filterradius
R\_xy = d\_min / 0,59 (Konzept, „Mindestgröße“). Als Prüfung vor dem Rechnen
gilt die Faustregel „Voxelkante höchstens ein Drittel von d\_min“ (Warnung).

## Vorschlag

Die Mindestdicke wird aus dem Slicerprofil abgeleitet, das der Nutzer
ohnehin kennt:

    d_min,druck = 2 · Wandzahl · Wandbreite

- **Wandzahl** (ganze Zahl, mindestens 2): wie im Slicer-Feld „Wände“, also
  Umrisslinien **je Seite** eines Stegs. Bei Wandzahl 2 liegen vier Linien über
  die Breite, die Mitte hat keine Füllung mehr. Die Wandzahl 1 wird abgelehnt:
  Eine einzelne Linie je Seite ist ein „Strich“, der kaum trägt.
- **Wandbreite** (mm): die **übliche** Linienbreite des Profils. Für die
  Garantie „mindestens n Linien“ gilt die übliche (größere) Breite, denn mit
  breiteren Linien passen weniger in dieselbe Breite. Eine zweite Eingabe, die
  kleinste Breite, an der der Slicer noch druckt (Arachne verändert die Breite
  je Stelle), ist optional und dient nur der Warnung „unter dieser Breite
  druckt der Slicer nichts“. Arachne-Grenzen werden vor dem Festschreiben im
  Quellcode des Slicers nachgelesen \[A\].

Beispiel: Wandzahl 2, Wandbreite 0,45 mm: d\_min,druck = 1,8 mm.

## Zwei getrennte Untergrenzen

| Wert | Quelle | Beispiel (0,45 mm, Wandzahl 2) |
|---|---|---|
| Druckbarkeit d\_min,druck | Wandzahl und Wandbreite | 1,8 mm |
| Rechenuntergrenze d\_min,rechnen | 3 · Voxelkante (Faustregel \[A\]) | 3,0 mm bei 1 mm; 2,4 mm bei 0,8 mm |

In der Optimierung gilt der **größere** Wert (R\_xy folgt aus ihm). Der Bericht
nennt beide und sagt, welcher bindet. Bei den Voxelgrößen, die auf dem
Entwicklungsrechner laufen (0,8 und 1,0 mm), bindet damit die
Rechenuntergrenze; die Wandregel wirkt erst bei größerer Wandzahl (3 Wände je
Seite mit 0,45 mm ergeben 2,7 mm) oder feinerem Gitter.

Ist d\_min,druck kleiner als die Rechenuntergrenze, meldet das Programm das
als Hinweis (nicht als Abbruch): „Die Druckbarkeit verlangt 1,8 mm, das Gitter
löst erst 3,0 mm auf; es gilt 3,0 mm. Mit Voxelkante 0,6 mm gälte 1,8 mm.“

## Was die Regel tut und was nicht

- Sie gilt **nur für das Material, das die Optimierung setzt.** Sie fügt
  nichts hinzu und setzt keine Wände dort, wo kein Material gebraucht wird.
  Wo Material steht, ist es mindestens d\_min breit oder es verschwindet.
- Die Zielmasse bleibt fest; eine größere Mindestdicke ergibt weniger und
  dickere Streben bei gleicher Masse.
- Die Wände legt weiter der Slicer. Das Programm garantiert die Breite im
  Modell, nicht die Anordnung der Linien.
- Geschützte (feste) Zonen sind von der Regel ausgenommen, wie heute.
- **Keine Mindestfläche in der Optimierung.** Eine Fläche allein begrenzt die
  Breite nicht (ein Band 1 × 16 Voxel hat die Fläche eines Blocks 4 × 4,
  Arbeitsstand, Merkliste vom 13.10.2026). Mit der Dickenregel folgt eine
  Mindestfläche von etwa d\_min² ohnehin. Inseln unter einer Schwelle werden
  höchstens gemessen und gemeldet.

## Folgen im Programm (falls zugestimmt wird)

1. **Konfiguration:** `druck.wandzahl`, `druck.wandbreite_mm`, optional
   `druck.wandbreite_klein_mm`; `min_durchmesser_xy_mm` entfällt oder bleibt
   als abgeleiteter Wert im Bericht. Keine stillen Standardwerte: fehlt eine
   der Eingaben, bricht die Prüfung mit klarer Meldung ab.
2. **Prüfung vor dem Rechnen:** Wandzahl ≥ 2, Wandbreite > 0; Hinweis, wenn die
   Druckbarkeit unter der Rechenuntergrenze liegt (siehe oben).
3. **Filterradius:** R\_xy aus dem größeren der beiden Werte, bisherige Formel.
4. **Bericht:** beide Untergrenzen, welche bindet, und die Messung der
   gedruckten Mindestdicke am Netz gegen d\_min,druck.
5. **Tests:** Umrechnung, Ablehnung Wandzahl 1, „größerer Wert gilt“, Meldung
   bei Widerspruch, Konfigurationsmigration.

## Offen, vor dem Bau zu entscheiden

- Soll die Rechenuntergrenze „drei Voxelkanten“ bleiben? Die Faustregel ist
  ungeprüft \[A\] (M2 misst, bisherige Läufe sprechen dafür: bei d\_min = 3 mm
  und Voxelkante 1 mm bleiben 0,13 % der Fläche darunter).
- Was geschieht mit vorhandenen Konfigurationen (`min_durchmesser_xy_mm`)?
  Vorschlag: weiter lesbar, mit Hinweis, bis die neue Eingabe im Konzept steht.
- Arachne-Grenzen aus dem Slicer-Quellcode (OrcaSlicer oder PrusaSlicer) lesen.
