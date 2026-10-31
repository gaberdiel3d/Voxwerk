# Gesamtvergleich der Rechenverfahren

Stand 29.10.2026.

Diese Übersicht trennt drei Fragen: Ist das Ergebnis richtig, ist es schneller, und
ist es produktiv aktiviert? Ein Geschwindigkeitsgewinn allein ist keine Freigabe.
Die einzelnen Messbedingungen und älteren Befunde stehen in `arbeitsstand.md`.

## 1. Aktuelle Vergleichsregeln

Neue Optimierungsläufe verwenden feste 150 Iterationen, keine automatische
Konvergenzstoppregel mehr. Zeitvergleiche laufen ohne parallele Testsuite. Bewertet
werden Gesamtzeit, Nachgiebigkeit, Auslastung, Dichte-/Topologieänderung und
Warnungen. Für den unabhängigen Nachweis gelten eigene Netz- und Speicherfragen.

Die bisher verwendeten Abnahmegrenzen sind unter anderem höchstens 2 % Abweichung
in der Nachgiebigkeit, höchstens 2 % geänderte Zellen und höchstens zwei Voxelkanten
Abstand beim Ort der höchsten Auslastung. Kurzläufe zur Löserabnahme ersetzen keinen
vollständigen 150-Iterationen-Vergleich.

## 2. AMG-Hierarchie: kurze Gewinne, voller 1-mm-Lauf dagegen

| Bauteil | frisch | gehalten | Ergebnis |
|---|---:|---:|---|
| reales Teil, 1 mm, 4 Iterationen | 343,95 s | **305,76 s** | gehalten 1,125× schneller |
| Kragarm, 3 mm, 150 Iterationen | 67,98 s | **52,31 s** | gehalten 1,300× schneller |
| Brücke, 3 mm, 150 Iterationen | 62,10 s | **38,06 s** | gehalten 1,631× schneller |
| **reales Teil, 1 mm, 150 Iterationen** | **12.505 s** | 16.827 s | **gehalten 34,56 % langsamer** |

Die Screening-Dichten unterscheiden sich an 22 von 3.744 Zellen am Kragarm (0,588 %)
und 12 an der Brücke (0,321 %) binär. Beim vollständigen realen Lauf sind es 1.500
von 318.087 Zellen (0,472 %). Die Nachgiebigkeit unterscheidet sich dort nur um
−0,0091 %, der unabhängige 2-mm-Tetraedernachweis zeigt aber:

| Endmodell | Nachgiebigkeit | Auslastung |
|---|---:|---:|
| frisch | 8,3167 N·mm | **0,09777** |
| gehalten | 8,2777 N·mm | **0,21320** |

Die gehaltene Variante ist damit nicht gleichwertig: Sie ist langsamer und das
nachgewiesene Endmodell hat eine deutlich höhere Auslastung. Die Spannungskonvergenz
des Nachweises bleibt zwar offen, der Unterschied zwischen beiden Modellen ist aber
zu gross, um den kurzen Zeitgewinn als Freigabe zu lesen.

**Nachtrag 31.10.2026:** Die Auslastung 0,0978 gegen 0,2132 gilt für Radius 1 mm.
Mit Radius 2 mm / Zone 6 mm sind es 0,0401 gegen 0,0460 (+14,8 %) und p99 +0,3 %; die
gehaltene Variante hat eine enge örtliche Spitze, keine andere Verteilung. Die
Laufzeit bleibt der tragende Grund. Siehe `arbeitsstand.md`.

**Entscheidung:** `hierarchie_halten` ist seit dem vollständigen Vergleich
standardmässig **aus**. Die Option bleibt für kleinere Modelle ausdrücklich
aktivierbar. Ein künstlicher Stresstest zeigte zusätzlich einen Ausreisser mit 510
statt 25 Krylov-Iterationen.

Daten: `ergebnisse/amg_lauf_vergleich.json`,
`ergebnisse/amg_lauf_vergleich_150_komplett.json`,
`ergebnisse/screening_bauteiltypen.json` und
`ergebnisse/screening_bauteiltypen_frisch.json`.

## 3. Screening mit dem aktuellen Stand

Beide neuen Bauteiltypen verwenden 3 mm, 150 Iterationen, Festigkeitsbedingung und
gehaltene AMG-Hierarchie.

| | Kragarm | Brücke |
|---|---:|---:|
| Gesamtzeit | 52,31 s | 38,06 s |
| Median je Iteration | 0,344 s | 0,183 s |
| Nachgiebigkeit | 9,637300 N·mm | 0,951118 N·mm |
| Volumenanteil | 0,499999 | 0,499998 |
| Grauanteil | 0,004807 | −0,001508 |
| höchste Bedingung G | 0,062766 | 0,012057 |
| Warnungen | keine | keine |

Diese Fälle belegen den Ablauf über zwei weitere Geometrien, aber keine allgemeine
Genauigkeit für jedes denkbare Bauteil. Der leicht negative Grauanteil der Brücke
kommt aus dem bekannten kleinen Überschwinger des Überhangfilters.

## 4. Löser: welcher für welches Netz

| Verfahren | Netz | Ergebnis | Entscheidung |
|---|---|---|---|
| AMG | Voxel | beste Geschwindigkeit und deutlich weniger Speicher als PARDISO | **Standard** |
| AMG-Hierarchie halten | Voxel | kurz/klein schneller; voll 1 mm 34,56 % langsamer und anderes Endmodell | **Standard aus; optional** |
| BSR mit Energie-Glättung | Voxel | isoliert etwa 25 %, im echten Lauf nur 4,85 % Gewinn | **nicht integriert** |
| Root-Node-AMG | Voxel | 600/380 statt 52/25 Krylov-Iterationen | **verworfen** |
| PARDISO | Tetraeder | 2-mm-Nachweis 286 s statt rund 3.103 s; 1,5 mm mit 20,40 GB möglich | **aktiviert, wenn installiert** |
| PARDISO | Voxel | 4,9× langsamer als AMG und rund 75 % mehr Speicher | **nicht verwenden** |
| SuperLU | Tetraeder | funktioniert, aber deutlich langsamer und speicherintensiver | **Rückfall** |
| AMG direkt auf P2-Tetraeder | Tetraeder | sehr langsam; keine tragfähige Lösung | **verworfen** |
| P1 direkt + Jacobi auf P2 | Tetraeder | Würfel korrekt, reales Netz nach 2.000 Iterationen Residuum 19,76 | **verworfen** |
| CHOLMOD | Tetraeder | Faktorisierung bricht ab | **verworfen** |

## 5. Veränderte Modelle und Netzverfahren

| Verfahren | Geschwindigkeit | Genauigkeit/Modell | Entscheidung |
|---|---|---|---|
| MTOP 1-mm-Entwurf + 2-mm-FE | 10,01× im Zustandsvergleich | c +5,13 %, höchste Auslastung −17,68 %, Gradientennorm +57,94 % | **verworfen** |
| Hybrid: 100×2-mm-FE, 50×1-mm-FE | 1,91× im vollständigen Lauf | c −2,46 %, Auslastung +4,76 %, 24,01 % andere Zellen | **verworfen** |
| Grob-zu-fein | kein Gewinn im besten Lauf | c +4,84 %, 11,73 % geänderte Zellen | **deaktiviert** |
| adaptive Gmsh-Tetraeder | lokal 1,5–2,0 mm | c +1,04 %, Auslastung −1,79 %, minimale Elementgüte 0,000008, Kante 93,78 mm | **nicht freigegeben** |
| fTetWild | gute Elementqualität | c +2,74 % / +4,55 %; Auslastung −44,16 % nur bei Radius 1 mm / Zone 3 mm, bei Radius 2 mm / Zone 6 mm −1,8 % / −18,4 %; p99 +2,6 % / +1,3 % | **nicht freigegeben; der Verwerfungsgrund trägt nicht, die Weichheit ist ungeklärt** (31.10.2026) |
| Netgen | STL-Import scheitert; direkter STEP-Import erfolgreich | Original: c +0,55 %, Auslastung −2,02 %, Güte 0,344 | **als STEP-Weg validiert; nicht für End-STL** |
| P1/P2 für feinere Referenz | keine verwertbare Lösung | Residuum 19,76 | **verworfen** |

Keines dieser Verfahren wird durch einen späteren Geschwindigkeitsvergleich
zurückgeholt, solange sich das zugrunde liegende Genauigkeitsproblem nicht ändert.

## 6. Brücken-Rückwärtsweg

| Variante | Ergebnis | Entscheidung |
|---|---|---|
| Verschiebungen wiederverwenden, drei Adjungierte gemeinsam | deutlich schneller und bitgleich | **aktiviert** |
| Ankerpaare als Feldstapel | 11,41 statt 9,27 s | **verworfen** |
| Numba für die Span-Streuung | 9,38 statt 9,27 s | **entfernt** |
| kompletter Numba-Schichtkernel | 10,92 statt 9,45 s, trotz Bitgleichheit | **entfernt** |
| frühe Nullausstiege und gespeicherte q-Werte | korrekt, aber kein nennenswerter Gewinn | **behalten** |

## 7. Was weiterhin offen ist

- **Spannungskonvergenz des unabhängigen Nachweises:** Auslastung 0,1104 bei 3 mm,
  0,1710 bei 2 mm und 0,1424 bei 1,5 mm. Eine feinere Referenz fehlt; 1,25 mm ist
  mit 24 GB RAM nicht verantwortbar, und die P1/P2-Alternative ist gescheitert.
  **Geklärt am 31.10.2026 (Diagnose, nicht Referenz):** Die Unstetigkeit kommt aus der
  Auswertevorschrift (Radius und Zone an der Voxelkante) und einer Spannungssingularität
  an der Oberseite, nicht aus einem unkonvergierten glatten Feld. Mit Radius 2 mm /
  Zone 6 mm liegen 3, 2 und 1,5 mm bei 0,055 / 0,049 / 0,057. Ein physikalischer
  Radius fehlt; er braucht einen Druckversuch. Siehe `arbeitsstand.md`.
- **Physische Validierung:** Numerische Gegenproben sind keine Messung an einem
  gedruckten Bauteil. Dafür bleibt ein Versuch mit Kraft-Weg-Kurve erforderlich.
- **Kommerzielle Auslieferung:** Die Gmsh-Lizenzfrage und die LGPL-Auslieferung von
  Qt sind keine Rechenverfahrensfragen und separat zu klären.

## 8. Aktuell beste produktive Konfiguration

- feines Voxelnetz für Entwurf und Optimierung,
- AMG mit Suchtoleranz, Warmstart und frischer Hierarchie je Matrix,
- optimierte Python-Rückwärtskette für den Brückenterm,
- feste 150 Iterationen,
- STEP-Import wahlweise mit pythonocc, sonst Gmsh; STL/CAD-Nachbearbeitung,
- unabhängiger Tetraeder-Nachweis mit PARDISO, wenn verfügbar, sonst SuperLU,
- Vorschauläufe können den unabhängigen Nachweis auslassen, endgültige nicht.

Prüfstand nach der Umstellung auf feste Iterationen: **2.330 Tests bestanden**;
Ruff und Formatprüfung sauber.
