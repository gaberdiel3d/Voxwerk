# Vorschlag: Projektdatei wie eine 3MF-Datei und Bibliotheken

**Stand 08.11.2026. Dies ist ein Vorschlag, keine Änderung.** Das Konzept ist die verbindliche
Quelle; was hier steht, soll erst hinein, wenn der Nutzer es will. Anlass: Der Nutzer will „wie ein
Projekt speichern: das Bauteil, Lasten, Kräfte, Maschineneinstellungen, alles, was man vor dem
Optimieren einstellt" und sagte am 08.11.2026: „es sollte wie eine 3MF-Datei bei einem Drucker sein".
Neue Materialien, Maschinen und Optimierungseinstellungen sollen sich **einmal speichern und in jedem
Projekt aufrufen** lassen. Freigegeben am selben Tag: die Form „eine Projektdatei mit eingebettetem
Bauteil und eingebetteten Einstellungen, Bibliotheken, Vergleich beim Öffnen, Ergebnisse daneben".

*(Frühere Fassungen vom selben Tag, Projektordner mit Kopien und Projekt aus reinen Verknüpfungen,
sind durch diese ersetzt.)*

## Wie es ein Slicer macht (3MF), nach meinem Wissen, nicht in dieser Sitzung geprüft [A]

- Eine einzige Datei, ein ZIP-Archiv (Open Packaging Conventions).
- Das Modell steckt als XML in der Datei, kein Pfad nach außen.
- Die Einstellungen (Maschine, Filament, Druckprofil) stecken als **vollständiger Satz von Werten** in der
  Datei, dazu der **Name** des Profils, aus dem sie stammen. Eigenheiten des Bauteils (Stützen, Änderungen
  an Bereichen, Lage) und ein Vorschaubild gehören dazu.
- Die Profile selbst liegen getrennt in einer Bibliothek im Benutzerordner.
- Beim Öffnen vergleicht der Slicer die Werte der Datei mit dem Profil gleichen Namens; Abweichungen stehen
  als „geändert", man wählt: Werte der Datei behalten, der Bibliothek folgen oder als neues Profil speichern.
- Das Ergebnis (G-Code) ist eine andere Datei.

## Heute

- Gespeichert wird eine YAML-Konfiguration (Datei → Speichern). Sie nennt das Bauteil (Pfad) und das
  Material (Name) und enthält die Druckerwerte und Optimierungswerte als einzelne Zahlen; Lasten, Kräfte,
  Lager, geschützte Bereiche und Bettflächen stehen darin.
- Materialprofile lassen sich speichern („Profil speichern", eigener Profilordner). **Druckerprofile** und
  **Optimierungseinstellungen** lassen sich nicht als eigene Dateien speichern.
- Speichern fragt jedes Mal nach dem Namen, warnt vor verlorenen Kommentaren; beim Schließen keine Frage;
  zuletzt geöffnete Dateien werden nicht gemerkt.
- Jeder Lauf schreibt in einen Ergebnisordner und kopiert die Konfiguration dazu.

## Vorschlag

### Die Projektdatei

Eine Datei, zum Beispiel `MeinBauteil.sopt`, intern ein ZIP (Endung vorläufig):

```text
MeinBauteil.sopt
  projekt.yaml               Aufgabe: Lage, Lasten, Kräfte, Lager, geschützte Bereiche, Offsets, Zielwerte
  einstellungen/
    material.yaml            vollständige Werte, mit dem Namen des Bibliothekseintrags
    maschine.yaml            vollständige Werte, mit dem Namen des Bibliothekseintrags
    optimierung.yaml         vollständige Werte, mit dem Namen des Bibliothekseintrags
  bauteil/
    Test 1.step              das Bauteil (und Markerdateien), eingebettet
  vorschau.png               Bild der 3D-Ansicht
  meta.yaml                  Projektname, Anlagedatum, Programmversion, Format-Version
```

- **Das Format trägt eine Versionsnummer** (wie die Konfigurationsdatei heute); ein Programm, das eine neuere
  Version nicht kennt, sagt das und öffnet nicht still.
- **Geschrieben wird atomar** (in eine Hilfsdatei, dann umbenannt), damit ein Absturz beim Speichern das
  Projekt nicht zerstört.
- Die Kommandozeile liest das Projekt wie heute die Konfiguration (`rechne MeinBauteil.sopt`); `rechne
  projekt.yaml` bleibt für ältere Dateien.

### Drei Bibliotheken (für alle Projekte)

Eigene Ordner im Benutzerverzeichnis, je eine Datei je Eintrag; im Fenster speichern, umbenennen, löschen:

| Bibliothek | Inhalt | Heute |
|---|---|---|
| Material | Steifigkeit, Festigkeit, Dichte, Sicherheitsfaktor | gibt es (Speichern im Fenster vorhanden) |
| **Maschine** | Schichthöhe, Überhangwinkel, Brückenlänge, Haken Brücke und Support, Wandzahl und Wandbreite oder Mindestdurchmesser | Auswahl ja, **Speichern fehlt** |
| **Optimierung** | Voxelgröße, Gewichtsreduktion, Iterationsgrenze, Nachrechnung und Nachweis an oder aus | **gibt es nicht** |

### Beim Öffnen

Die Werte kommen **aus der Projektdatei**. Das Fenster vergleicht sie mit dem Bibliothekseintrag gleichen
Namens und **sagt Abweichungen, es behebt sie nicht still**:

- gleich: nichts zu sagen;
- geändert gegenüber der Bibliothek („Material PLA Basic weicht ab: E1 3 500 gegen 3 600 MPa"): der Eintrag
  steht im Fenster als „geändert"; Wahl: Projektwerte behalten, Werte der Bibliothek übernehmen oder als
  neuen Eintrag speichern;
- Eintrag in der Bibliothek fehlt (anderer Rechner): Projektwerte gelten, der Name steht als „nur im Projekt",
  mit der Möglichkeit, ihn in die Bibliothek zu übernehmen.

### Ergebnisse und Läufe

**Geändert am 14.11.2026 (Wunsch des Nutzers: "wie eine 3MF"):** Die Läufe stecken **in der Projektdatei**
(`ergebnisse/lauf_NNN/...`, ohne Checkpoint und STEP-Exporte), gerechnet wird in einem Arbeitsordner; der
Ordner `<Name>_ergebnisse` neben der Datei gilt nur noch für ältere Projekte und wird beim ersten Öffnen
übernommen. Der Absatz darunter beschreibt den ursprünglichen Entwurf.

Wie beim Slicer sind die Ergebnisse eine andere Datei: ein Ordner `MeinBauteil_ergebnisse/lauf_NNN` neben der
Projektdatei (Ort wählbar). **Jeder Lauf kopiert die Werte, mit denen er gerechnet hat**, in seinen Ordner
(Konfiguration, Material, Maschine, Optimierung); die Kopie der Konfiguration macht er schon heute. Ein Lauf
ist damit in sich vollständig und bleibt nachvollziehbar, auch wenn sich Bibliotheken oder Projekt ändern.
`export_info.json` und `ergebnis_optimiert.stl` bleiben; STEP nur auf Wunsch.

### Bedienung im Fenster

- **Neues Projekt aus 3D-Modell ...:** wählt Bauteil, Material, Maschine und Optimierung aus den
  Bibliotheken (oder neu anlegen); **Speichern** legt die Projektdatei an.
- **Speichern** (Strg+S) schreibt in die Projektdatei ohne Dateidialog; die Kommentar-Warnung entfällt,
  weil das Programm die Datei schreibt.
- **Speichern unter ...** und **Bauteil ersetzen ...** (ein geänderter Stand aus dem CAD tauscht das
  eingebettete Bauteil aus; Lasten und Bereiche bleiben, passen sie nicht mehr, sagt das Programm es).
- **Maschine speichern ...** und **Optimierungseinstellungen speichern ...** wie „Profil speichern" beim Material.
- **Beim Schließen** und beim Wechsel des Projekts: Frage bei ungespeicherten Änderungen.
- **Zuletzt geöffnete Projekte** im Menü; Fenstergröße und Lage werden gemerkt.
- **Läufe:** „Rechnen" legt `lauf_NNN` an; eine Liste zeigt Zeit, Urteil und Masse; Doppelklick öffnet das
  Ergebnis; STEP-Export aus dem Lauf.
- Ältere YAML-Dateien lassen sich weiter öffnen; „Als Projekt speichern ..." macht daraus eine Projektdatei.

## Was das kostet (ehrlich)

- Die Datei trägt das Bauteil. Ein STEP wird beim Packen meist um ein Mehrfaches kleiner (ZIP); die Größe wird
  beim Speichern genannt.
- Ändert sich das Bauteil im CAD, rechnet das Projekt mit dem eingebetteten alten Stand, bis man es bewusst
  mit „Bauteil ersetzen" austauscht.
- Das ZIP-Format zu schreiben und zu lesen ist klein (Python-Standardbibliothek `zipfile`, keine neue
  Abhängigkeit), das Prüfen und Vergleichen beim Öffnen ist der größere Teil.
- Ein Programmabsturz während des Speicherns darf die Datei nicht zerstören (atomares Schreiben, getestet).

## Aufträge und Aufwand (grob, ungemessen)

| Nr | Auftrag | Inhalt | Aufwand |
|---|---|---|---|
| P1 | Bibliotheken und Projektdatei | Ordner und Dateiformate für Maschine und Optimierung (neben dem vorhandenen Material), Projektdatei als ZIP mit Versionsnummer, atomares Schreiben, Lesen mit Vergleich zur Bibliothek, Migration alter YAML-Dateien, Kommandozeile, Tests | 2 Tage |
| P2 | Fenster: Projekt neu, öffnen, speichern | Menüpunkte, Speichern ohne Dialog, Vergleichsdialog beim Öffnen, Fragen beim Schließen, zuletzt geöffnet, Fenstergröße, Vorschaubild | 2 Tage |
| P3 | Bibliotheken im Fenster | Maschine und Optimierungseinstellungen speichern, umbenennen, löschen; „Bauteil ersetzen" | 1 bis 2 Tage |
| P4 | Läufe neben dem Projekt | Nummerierung, Kopie der Werte im Lauf, Lauflisten, Ergebnis erneut öffnen, STEP-Export aus dem Lauf | 1 bis 2 Tage |
| P5 | Nachträge | Wandzahl und Wandbreite im Fenster | 0,5 Tage |

## Offen, vor dem Bau zu entscheiden

1. **Endung der Projektdatei:** vorläufig `.sopt` (Strukturoptimierer-Projekt). Oder `.zip`-ähnlich lesbar
   (`.so3mf`)? Vorschlag: `.sopt`, intern ZIP, jedes ZIP-Programm kann sie öffnen.
2. **Was gehört zur Optimierungseinstellung?** Vorschlag: Voxelgröße, Gewichtsreduktion, Iterationsgrenze,
   Nachrechnung und Nachweis an oder aus; **nicht** Lage, Lager, Kräfte (die gehören zum Bauteil).
3. **Ergebnisse neben der Projektdatei** (Ordner `MeinBauteil_ergebnisse`), Ort wählbar. Alternative: Ergebnisse
   in der Projektdatei. Vorschlag: daneben, weil ein Ergebnis (STL, STEP, Bericht) groß sein kann und das
   Projekt klein bleiben soll.
4. **Vorschaubild:** aus der aktuellen 3D-Ansicht beim Speichern (braucht ein sichtbares Fenster). Vorschlag:
   ja, ohne Bild kein Fehler.
5. **Mehrere Lagen oder Varianten** (zum Beispiel zwei Druckausrichtungen): bleibt wie heute eine Eingabe
   (`richtung_wahl`); eigene Varianten wären ein späterer Schritt.
