# Vorschlag: Projekt als Ordner (alles, was man vor der Optimierung einstellt)

**Stand 08.11.2026. Dies ist ein Vorschlag, keine Änderung.** Das Konzept ist die verbindliche
Quelle; was hier steht, soll erst hinein, wenn der Nutzer es will. Anlass: Der Nutzer will
„wie ein Projekt speichern: das Bauteil, Lasten, Kräfte, Maschineneinstellungen, alles, was man vor
dem Optimieren einstellt" (08.11.2026). Entschieden am selben Tag: **Projektordner**, **Ergebnisse im
Projektordner**, **Kopie von Maschine und Material im Projekt**.

## Heute

- Gespeichert wird eine YAML-Konfiguration (Datei → Speichern), die das Bauteil, das Material und die
  Maschine **nur nennt**: Pfad zur STEP-Datei (außerhalb), Materialname (Profil im Profilordner),
  Druckerwerte als einzelne Zahlen. Verschiebt oder ändert man eine dieser Dateien, ändert sich das
  Projekt.
- Jeder Lauf schreibt in einen eigenen Ergebnisordner (Voreinstellung `ergebnis` neben der
  Konfiguration) und kopiert die Konfiguration dazu.
- Das Fenster fragt beim Speichern jedes Mal nach dem Namen, warnt vor verlorenen Kommentaren, fragt beim
  Schließen nicht, merkt sich keine zuletzt geöffneten Projekte.

## Vorschlag: der Projektordner

```
MeinBauteil/                  <- das Projekt (ein Ordner)
  projekt.yaml                <- die Konfiguration, wie heute, aber nur mit relativen Pfaden
  bauteil/
    Test 1.step               <- Kopie des Bauteils (und Markerdateien)
  profile/
    material.yaml             <- Kopie des Materials, mit dem gerechnet wird
    drucker.yaml              <- Kopie der Maschinenwerte
  ergebnisse/
    lauf_001/                 <- je Lauf, wie heute der Ergebnisordner
    lauf_002/
```

- **Alles, was zum Rechnen gehört, liegt im Ordner.** Der Ordner lässt sich verschieben, kopieren
  oder verschicken (zippen), ohne dass etwas fehlt.
- **Profile als Kopie:** Das Projekt trägt die Werte, mit denen gerechnet wurde. Ändert der Nutzer
  später ein globales Profil, ändert sich das Projekt nicht. „Profil aktualisieren" überschreibt die
  Kopie auf ausdrücklichen Wunsch.
- **Ergebnisse im Projekt:** jeder Lauf nummeriert; beim Öffnen stehen die Läufe wieder in der Liste,
  die Ergebnisansicht und der STEP-Export lassen sich erneut aufrufen. Ein Lauf bleibt unverändert, was
  danach im Projekt geändert wird, gilt erst für den nächsten.
- **Die Konfigurationsdatei** bleibt das Format, das das Konzept beschreibt, erweitert um den Abschnitt
  `projekt` (Name, Anlagedatum, Programmversion). Die Kommandozeile liest sie weiter wie bisher
  (`rechne projekt.yaml`).

## Bedienung im Fenster

- **Datei → Neues Projekt aus 3D-Modell ...:** fragt nach Projektname und Ort, legt den Ordner an,
  kopiert das Bauteil hinein, kopiert die gewählten Profile.
- **Datei → Projekt öffnen ...:** wählt einen Projektordner. Ältere YAML-Dateien (ohne Ordner) lassen
  sich weiter öffnen; „Als Projekt speichern ..." macht daraus einen Projektordner.
- **Speichern** (Strg+S) schreibt in das Projekt, ohne Dateidialog. Kommentare gehen nicht mehr
  verloren, weil die Datei vom Programm geschrieben wird; die Warnung entfällt, ein Hinweis steht in der
  Hilfe.
- **Speichern unter ...:** kopiert das ganze Projekt (ohne Ergebnisse oder mit, auf Wahl).
- **Beim Schließen** und beim Öffnen eines anderen Projekts fragt das Programm bei ungespeicherten
  Änderungen.
- **Zuletzt geöffnete Projekte** im Datei-Menü; Fenstergröße und Lage werden gemerkt.
- **Läufe:** „Rechnen" legt `ergebnisse/lauf_NNN` an. Eine Liste der Läufe zeigt Zeit, Urteil, Masse;
  ein Doppelklick öffnet das Ergebnis.
- **Druckerprofil speichern** wie beim Material (heute nicht vorhanden).

## Aufträge und Aufwand (grob, ungemessen)

| Nr | Auftrag | Inhalt | Aufwand |
|---|---|---|---|
| P1 | Projektformat und Kommandozeile | Ordnerstruktur, relative Pfade, Kopie von Bauteil und Profilen, Migration alter YAML-Dateien, `projekt neu` und `projekt ...` auf der Kommandozeile, Tests | 1 bis 2 Tage |
| P2 | Fenster: Projekt neu, öffnen, speichern | Menüpunkte, Speichern ohne Dialog, Fragen beim Schließen, zuletzt geöffnet, Fenstergröße | 1 bis 2 Tage |
| P3 | Läufe im Projekt | Nummerierung, Lauflisten, Ergebnis erneut öffnen, STEP-Export aus dem Projekt | 1 bis 2 Tage |
| P4 | Nachträge | Druckerprofil speichern, Wandzahl und Wandbreite im Fenster, „Als Archiv exportieren" (zip) | 1 Tag |

Der Wunsch „nur beim Export STEP" und die Ergebnisordner-Logik (`export_info.json`, `ergebnis_optimiert.stl`)
bleiben; die Läufe wandern nur in den Projektordner.

## Offen, vor dem Bau zu entscheiden

1. **Name der Projektdatei:** `projekt.yaml` (lesbar, einfach) oder eine eigene Endung (zum Beispiel
   `.sopt`), damit das Fenster den Ordner erkennt. Vorschlag: `projekt.yaml`.
2. **Große Bauteile im Projekt:** Eine STEP-Datei wird kopiert, auch wenn sie groß ist. Vorschlag: ja,
   Vollständigkeit geht vor Platz; ein Hinweis nennt die Größe.
3. **Mehrere Bauteillagen und Varianten** im selben Projekt (zum Beispiel zwei Druckausrichtungen):
   bleibt wie heute eine Eingabe (`richtung_wahl`); eigene Varianten wären ein späterer Schritt.
4. **Alte Ergebnisordner** (`ergebnis` neben einer YAML): bleiben lesbar, werden nicht umgezogen.
