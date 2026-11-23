# Abnahme M8 (Oberfläche): Prüfliste

Vorschlag vom 19.10.2026, hier als Ablauf. Das Konzept nennt kein messbares Kriterium; diese Liste
ist das Kriterium, sobald der Nutzer sie freigibt. Ausgeführt wird sie am Fenster, nicht per Skript.

**Start:** `python -m voxwerk oberflaeche` (Umgebung "so"). Zwei Teile mit verschiedener Form, zum
Beispiel `winkel_test` und ein zweites Bauteil. Jede Eingabe entsteht nur im Fenster, keine
Handarbeit an der YAML-Datei.

## Vorbereitung (23.11.2026)

- **Teil A:** `examples/Winkel test.STEP` (Winkel, bekannte Ergebnisse aus `winkel_test`).
- **Teil B:** `examples/wippe.step` (andere Form: Hebel mit Lager in der Mitte). Das ist ein Vorschlag;
  jedes andere Teil mit anderer Form geht auch.
- Start: `& "C:\Users\<user>\miniforge3\envs\so\python.exe" -m voxwerk oberflaeche` (PowerShell).
- Fehleingaben für das dritte Kriterium: einmal ohne Last "Prüfen" drücken, einmal eine Zone doppelt
  belegen (Zone fest und leer auf demselben Bereich).
- Vorher keine alte `.oberflaeche.yaml` verwenden: Fenster neu starten, damit nichts aus früheren Läufen bleibt.
- Das Protokoll unten direkt beim Durchklicken füllen, Auffälligkeiten mit Schritt-Nummer.
## Je Teil

1. Modell laden (STEP oder Netz). Drucklage wählen, Modell steht im Druckkoordinatensystem (z oben).
2. Material und Filament wählen; Mindestdicke und Voxelkante setzen. Hinweis "knapp" bei weniger als
   4 Voxeln je Mindestdurchmesser prüfen, Speicherabschätzung sichtbar.
3. Lager und Lasten am Modell markieren (mit Offset, falls vorgesehen); Zonen (fest, leer) setzen.
4. Prüfen-Schaltfläche: keine Fehlermeldung oder eine klare deutsche.
5. Lauf starten, Fortschritt und Abbruch funktionieren; Ergebnisansicht erscheint.
6. Nachweis (Netz, Festigkeit) laufen lassen; Sicherheitszahl sichtbar.
7. Bericht erzeugen; Datei öffnet, Zahlen stimmen mit der Ansicht überein.
8. Projekt speichern, Fenster schließen, Datei per Doppelklick öffnen: alles wie vorher, alle Läufe da.
9. Export (STL/STEP) und Rückdrehung aus der Drucklage prüfen.

## Bestanden, wenn

- beide Teile Schritt 1 bis 9 ohne Eingriff außerhalb des Fensters durchlaufen,
- keine unbehandelte Ausnahme im Terminal erscheint,
- jede Fehleingabe (fehlende Last, widersprüchliche Zonen) eine deutsche Meldung ergibt statt eines Abbruchs.

## Protokoll (ausfüllen)

| Teil | Schritt | Ergebnis | Auffälligkeit |
|------|---------|----------|---------------|
|      |         |          |               |
