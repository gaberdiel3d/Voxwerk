# Vorschlag: Projekt aus Verknüpfungen und Bibliotheken

**Stand 08.11.2026. Dies ist ein Vorschlag, keine Änderung.** Das Konzept ist die verbindliche
Quelle; was hier steht, soll erst hinein, wenn der Nutzer es will. Anlass: Der Nutzer will „wie ein Projekt
speichern: das Bauteil, Lasten, Kräfte, Maschineneinstellungen, alles, was man vor dem Optimieren
einstellt" (08.11.2026), und neue Materialien, Maschinen und Optimierungseinstellungen sollen sich
**einmal speichern und in jedem Projekt aufrufen** lassen. **Entscheidung des Nutzers:** Das Projekt
speichert nur die **Verknüpfungen** zu den Dateien (Modell, Maschine, Material, Optimierungseinstellungen);
beim Öffnen werden sie importiert.

*(Frühere Fassung vom selben Tag: Projektordner mit Kopien. Sie ist durch diese ersetzt.)*

## Heute

- Gespeichert wird eine YAML-Konfiguration (Datei → Speichern). Sie nennt das Bauteil (Pfad), das Material
  (Name) und enthält die Druckerwerte und Optimierungswerte als einzelne Zahlen. Lasten, Kräfte, Lager,
  geschützte Bereiche und Bettflächen stehen darin.
- Materialprofile lassen sich speichern („Profil speichern", eigener Profilordner, in jedem Projekt
  wählbar). **Druckerprofile** und **Optimierungseinstellungen** lassen sich nicht als eigene Dateien
  speichern; Druckerprofile sind wählbar, aber nur von Hand anlegbar.
- Jeder Lauf schreibt in einen Ergebnisordner und kopiert die Konfiguration dazu.
- Speichern fragt jedes Mal nach dem Namen und warnt vor verlorenen Kommentaren; beim Schließen fragt
  das Programm nicht; zuletzt geöffnete Dateien werden nicht gemerkt.

## Vorschlag

### Drei Bibliotheken (für alle Projekte)

Eigene Ordner im Benutzerverzeichnis, je eine Datei je Eintrag, neue lassen sich im Fenster speichern,
umbenennen und löschen:

| Bibliothek | Inhalt | Heute |
|---|---|---|
| Material | Steifigkeit, Festigkeit, Dichte, Sicherheitsfaktor | gibt es (Speichern im Fenster vorhanden) |
| **Maschine** | Schichthöhe, Überhangwinkel, Brückenlänge, Haken Brücke/Support, Wandzahl und Wandbreite oder Mindestdurchmesser | Auswahl ja, **Speichern fehlt** |
| **Optimierung** | Voxelgröße, Gewichtsreduktion, Iterationsgrenze und was sonst als Einstellung zählt | **gibt es nicht** |

### Das Projekt: eine Datei mit Verknüpfungen und den Daten, die nur dieses Projekt hat

`projekt.yaml` (liegt in einem Projektordner, neben `ergebnisse/`):

- **Verknüpfungen:** Bauteildatei (STEP oder STL), Material, Maschine, Optimierungseinstellungen. Je
  Verknüpfung: Pfad (relativ zum Projekt, wenn möglich; sonst absolut), **Prüfsumme** und, bei Bibliotheken,
  der Name.
- **Eigene Daten des Projekts** (stehen nicht in Bibliotheken, weil sie zu diesem Bauteil gehören): Lage
  (Bettfläche, Druckrichtung), Lager, Kräfte und Momente, Lastfälle, geschützte Bereiche und Offsets,
  Markerdateien.
- **Anlagedatum, Programmversion** und der Name des Projekts.

```
MeinBauteil/
  projekt.yaml
  ergebnisse/
    lauf_001/      <- je Lauf: Bericht, STL, STEP-Export, und eine Kopie der benutzten Werte
    lauf_002/
```

### Beim Öffnen

Das Fenster löst jede Verknüpfung auf und importiert die Werte in seine Felder (wie heute das Laden einer
Konfiguration). Abweichungen werden **gesagt, nicht still behoben**:

- **Datei fehlt** (Bauteil verschoben, Profil gelöscht): Meldung mit Namen, Knopf „neu verknüpfen". Ohne
  Bauteil lässt sich das Projekt ansehen, aber nicht rechnen.
- **Datei hat sich geändert** (Prüfsumme anders; zum Beispiel ein geändertes Material): Hinweis „Material
  PLA Basic wurde seit dem letzten Speichern geändert", mit Wahl: die neuen Werte übernehmen oder (wenn ein
  Lauf mit den alten Werten vorliegt) die alten aus dem Lauf wiederherstellen.

### Läufe bleiben nachvollziehbar

Ein Projekt, das nur verknüpft, ändert sich, wenn sich eine Bibliothek ändert. Damit ein **Ergebnis** trotzdem
nachvollziehbar bleibt, legt **jeder Lauf eine Kopie der Werte** ab, mit denen er gerechnet hat (Material,
Maschine, Optimierung als Dateien im Ergebnisordner; die Konfiguration kopiert er heute schon). Ein Lauf ist
damit in sich vollständig, das Projekt bleibt klein und weich.

### Bedienung im Fenster

- **Neues Projekt aus 3D-Modell ...:** Projektname, Ort; wählt Material, Maschine und Optimierung aus den
  Bibliotheken (oder neu anlegen).
- **Speichern** (Strg+S) schreibt in das Projekt ohne Dateidialog. Die Datei wird vom Programm geschrieben,
  die Kommentar-Warnung entfällt.
- **Speichern unter ...:** kopiert das Projekt (ohne oder mit Ergebnissen).
- **Maschine speichern ...** und **Optimierungseinstellungen speichern ...** wie „Profil speichern" beim
  Material.
- **Beim Schließen** und beim Wechsel des Projekts: Frage bei ungespeicherten Änderungen.
- **Zuletzt geöffnete Projekte** im Menü; Fenstergröße und Lage werden gemerkt.
- **Läufe:** „Rechnen" legt `ergebnisse/lauf_NNN` an; eine Liste der Läufe zeigt Zeit, Urteil und Masse;
  Doppelklick öffnet das Ergebnis, STEP-Export aus dem Lauf.
- Ältere YAML-Dateien lassen sich weiter öffnen; „Als Projekt speichern ..." macht daraus ein Projekt.

## Was das kostet (ehrlich)

Verknüpfungen sind klein und folgen den Bibliotheken, aber sie können **brechen**: Verschiebt man das Bauteil
oder löscht ein Profil, öffnet das Projekt nicht ohne Weiteres. Dagegen helfen die Prüfsumme (Änderungen
werden gemeldet), „neu verknüpfen" und die Werte im Lauf (Ergebnisse bleiben nachvollziehbar). **Ein
Projekt, das man verschickt, braucht das Bauteil und seine Bibliothekseinträge dazu:** „Als Archiv
exportieren" (zip mit Projekt, Bauteil und den benutzten Einträgen) ist dafür in P4 vorgesehen; ohne es
müsste der Empfänger sie selbst ablegen.

## Aufträge und Aufwand (grob, ungemessen)

| Nr | Auftrag | Inhalt | Aufwand |
|---|---|---|---|
| P1 | Bibliotheken und Projektformat | Ordner und Dateiformate für Maschine und Optimierung (neben dem vorhandenen Material), Projektdatei mit Verknüpfungen und Prüfsummen, Auflösen und Prüfen beim Öffnen, Migration alter YAML-Dateien, Kommandozeile (`projekt neu`, Rechnen aus dem Projekt), Tests | 2 Tage |
| P2 | Fenster: Projekt neu, öffnen, speichern | Menüpunkte, Speichern ohne Dialog, Fragen beim Schließen, „neu verknüpfen", Hinweis bei geänderten Dateien, zuletzt geöffnet, Fenstergröße | 2 Tage |
| P3 | Bibliotheken im Fenster | Maschine und Optimierungseinstellungen speichern, umbenennen, löschen (Material gibt es) | 1 Tag |
| P4 | Läufe im Projekt | Nummerierung, Kopie der Werte im Lauf, Lauflisten, Ergebnis erneut öffnen, STEP-Export aus dem Lauf, „Als Archiv exportieren" | 2 Tage |
| P5 | Nachträge | Wandzahl und Wandbreite im Fenster | 0,5 Tage |

Der Wunsch „STEP nur beim Export" und die Ergebnisordner-Logik (`export_info.json`,
`ergebnis_optimiert.stl`) bleiben; die Läufe wandern nur in den Projektordner.

## Offen, vor dem Bau zu entscheiden

1. **Verknüpfung zum Bauteil:** Pfad relativ zum Projekt, wenn die Datei darunter liegt, sonst absolut.
   Vorschlag: so; Hinweis beim Anlegen, wenn das Bauteil außerhalb des Projekts liegt („Verschiebst du es,
   muss das Projekt neu verknüpft werden"); wählbar „Bauteil ins Projekt kopieren" (dann liegt es unter
   `bauteil/`).
2. **Was gehört zur Optimierungseinstellung?** Vorschlag: Voxelgröße, Gewichtsreduktion, Iterationsgrenze,
   Nachrechnung und Nachweis an/aus; **nicht** Lage, Lager, Kräfte (die gehören zum Bauteil).
3. **Ergebnisse** im Projektordner (bestätigt am 08.11.) oder frei wählbar: Vorschlag wie bestätigt, mit der
   Möglichkeit, den Ordner eines Laufs woandershin zu verschieben.
4. **Name der Projektdatei:** `projekt.yaml` (lesbar) oder eigene Endung. Vorschlag: `projekt.yaml`.
