---
name: meilenstein-durchsicht
description: Die verbindliche Durchsicht nach einem Meilenstein (Analyse, Aufräumen, Optimierung, Richtigkeit) durchführen und das Ergebnis in docs/arbeitsstand.md eintragen. Verwenden, wenn ein Meilenstein oder ein größerer Messblock fertig ist, bevor er als abgeschlossen gilt.
---

# Durchsicht nach einem Meilenstein

Ein Meilenstein ist erst abgeschlossen, wenn diese vier Schritte gelaufen sind und das Ergebnis in
`docs/arbeitsstand.md` steht (Regel aus `CLAUDE.md`). Den nächsten Punkt erst danach beginnen.

## 1. Analyse

- Was hat der Meilenstein geändert? Je Aussage trennen: **gemessen** (Zahl, Quelle, Skript) oder
  **angenommen**. Jede stehen bleibende Annahme als solche benennen und vormerken.
- Welche früheren Befunde gelten durch die Änderung nicht mehr unbesehen? In `docs/arbeitsstand.md`
  und `docs/befunde.md` danach suchen und im alten Abschnitt auf den neuen verweisen.
- Zahlen nur nennen, wenn sie aus einer Ausgabe stammen. Nichts runden oder schätzen, was nicht gemessen ist.

## 2. Aufräumen

- Toter Code, nicht mehr genutzte Ausgänge, doppelte Herleitungen, überholte Abschnitte in den Dokumenten.
- Spikes, die ihre Frage beantwortet haben, bleiben als Reproduktionsmessung, wenn ihr Befund im
  Arbeitsstand zitiert wird; sonst löschen. Verworfene Verfahren gehören nach `spikes/`, nicht in `src/`.
- Eine Herleitung gehört an **eine** Stelle. Steht sie zweimal, zusammenführen.

## 3. Optimierung

- Nur gemessen, nie geraten: erst Laufzeit oder Speicher messen, dann ändern, dann erneut messen.
- Ohne Vorher-Nachher-Zahl keine Optimierung. Die beiden Zahlen mit Einheit in den Arbeitsstand schreiben.

## 4. Richtigkeit

Alle Befehle mit der Hauptumgebung (voller Pfad, das `python` im PATH ist falsch):

```powershell
& "C:\Users\<user>\miniforge3\envs\so\python.exe" -m pytest -q
& "C:\Users\<user>\miniforge3\envs\so\python.exe" -m ruff check src tests spikes
& "C:\Users\<user>\miniforge3\envs\so\python.exe" -m ruff format --check src tests spikes
```

- Die Testausgabe ist durch Qt-Meldungen verrauscht (`QOpenGLContext already deleted`, harmlos).
  Nur die Zusammenfassungszeile lesen, zum Beispiel mit `Select-String -Pattern "^\d+ passed"`.
- "Übersprungen" heißt nicht "geprüft": Tests mit optionalen Paketen (`tests/test_occ_step.py`) laufen
  nur in der passenden Umgebung, siehe den Skill `netzvergleich-spike` und die Notiz zu den Umgebungen.
- Danach eine gezielte Durchsicht des neuen Codes **gegen das Konzept und die Primärquellen**, nicht nur gegen
  die eigenen Tests. Tests prüfen, was man sich vorgestellt hat; die Durchsicht fragt, was man sich nicht
  vorgestellt hat.
- Widerspricht das Ergebnis `docs/konzept.md`, wird das Konzept **nicht** geändert, sondern eine Änderung mit
  Begründung vorgeschlagen und auf Freigabe gewartet.

## Eintrag in docs/arbeitsstand.md

Neuer Abschnitt am Ende, Überschrift mit Datum. Gliederung wie die früheren Durchsichten:

```
### Durchsicht nach <Meilenstein> (<Datum>)

**1. Analyse.**  *Gemessen:* ...  *Angenommen und offen:* ...  *Frühere Befunde, die nicht mehr unbesehen gelten:* ...
**2. Aufräumen.**  ...
**3. Optimierung.**  <Stelle>: <vorher> -> <nachher>  (oder: keine, weil nicht gemessen)
**4. Richtigkeit.**  pytest: <n> bestanden, <n> übersprungen; ruff check/format: sauber.  Durchsicht gegen das Konzept: ...
```

Danach committen: kleine Commits, Betreff auf Deutsch ohne Umlaute wie im bisherigen Verlauf.
