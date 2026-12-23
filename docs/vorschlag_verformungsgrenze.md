# Vorschlag: Verformungsgrenze als Ziel der Optimierung (23.12.2026)

Stand: **freigegeben und gebaut (Weg B, 23.12.2026).** Regeln im Konzept, Messungen am Programm in `docs/arbeitsstand.md`. Gebraucht wird nur der E-Modul aus dem Datenblatt.

## Worum es geht

Heute gibt der Nutzer ein Gewicht vor, das Programm macht das Teil damit möglichst steif und zeigt am Ende die Verformung. Neu:
Der Nutzer gibt zusätzlich an, wie weit sich das Bauteil höchstens verformen darf, zum Beispiel 0,5 mm. Die Optimierung hält
diese Grenze ein, soweit es beim gewählten Gewicht geht.

## Zwei Wege, beide ausprobiert

**Weg A: nur das Gewicht nachstellen.** Verformt sich das Teil zu stark, bekommt der Lauf mehr Material, sonst weniger.

**Weg B: die Grenze als Bedingung.** Je Lastfall kommt eine Bedingung in die Optimierung (wie die Festigkeitsbedingung G_k, die
es dort schon gibt). Das Material wandert dann gezielt an die Stelle, die zu stark nachgibt.

## Vorversuch (gemessen, außerhalb des Programms)

„Verformung“ ist die größte Verschiebung im ersten Lastfall am fertigen Netz (Nachweis).

Ohne Grenze, nur anderes Gewicht:

| Gewichtsreduktion | Testwinkel | Motorhalter |
|---|---|---|
| 20 % | 0,092 mm | 0,138 mm |
| 40 % | 0,108 mm | 0,412 mm |
| 55 % | 0,128 mm | 0,430 mm |
| 70 % | 0,164 mm | 3,162 mm |

**Weg A am Testwinkel, Grenze 0,115 mm:** trifft. Start bei 20 % und bei 70 % Reduktion enden beide bei 47 % Reduktion. Am
fertigen Netz sind es 0,116 mm (nachgemessen nur für den Start bei 70 %).

**Weg A am Motorhalter** ist nicht gerechnet, passt dort aber schlecht: Von 55 % auf 40 % Reduktion, also mit einem Drittel mehr
Material im Entwurfsraum, sinkt die Verformung nur um 4 %. Der Grund ist eine einzelne Stelle: Die vordere Motorhülse hängt an
einer dünnen Strebe. Bei 40 % Reduktion bewegt sie sich 0,29 mm, die drei anderen 0,10 bis 0,12 mm. Die Optimierung auf
Gesamtsteifigkeit stört das kaum.

**Weg B am Motorhalter, Grenze 0,15 mm, gleiches Gewicht wie ohne Grenze:**

| Gewichtsreduktion | ohne Grenze | mit Grenze | Gesamtsteifigkeit |
|---|---|---|---|
| 40 % | 0,412 mm | 0,257 mm | 0,9 % schlechter |
| 55 % | 0,430 mm | 0,201 mm | 2,0 % schlechter |

Weg B verringert die Verformung also um 38 % und 53 %, ohne ein Gramm mehr. Die Ableitung der Bedingung stimmt mit dem
Differenzenquotienten auf 5 Stellen überein.

**Was dabei nicht gestimmt hat:** Die 0,15 mm wurden am fertigen Netz verfehlt. Im Lauf standen 0,150 mm (40 %) und 0,161 mm
(55 %), am Netz sind es das 1,7- und das 1,25-Fache. Am Testwinkel passten Lauf und Netz auf 1 % zusammen. Dünne Streben sind
im fertigen Teil offenbar weicher als im Voxelmodell [A].

## Empfehlung: Weg B, mit Prüfung am fertigen Netz

1. **Eingabe.** Reiter Rechnen, beim Ziel: Haken **Verformung begrenzen** mit einem Feld in mm, Voreinstellung aus. Eine Grenze für
   alle Lastfälle. Ohne den Haken rechnet das Programm genau wie heute.
2. **Wo gemessen wird.** An den Flächen, an denen Kräfte oder Punktmassen angreifen. Zulässig ist die größte Verschiebung dort.
   Freie Enden ohne Last sind nicht erfasst; die Ansicht „Verformung“ zeigt sie weiter.
3. **Rechnung.** Je Lastfall G = geglättetes Maximum von |u| / Grenze ≤ 1 (p-Norm über die belasteten Knoten, mit nachgeführter
   Normierung wie bei der Festigkeit). Ziel bleibt die größte Steifigkeit bei der angegebenen Masse.
4. **Urteil.** Es zählt das fertige Netz: über der Grenze heißt **beanstandet**, mit Wert, Lastfall und Ort. Deshalb geht der Haken
   nur zusammen mit dem Nachweis.
5. **Wenn es nicht reicht:** dasselbe Popup wie bei der Festigkeit. Es nennt Grenze und erreichte Verformung und schlägt vor, ab dem
   letzten Ergebnis weiterzurechnen. Dabei wird im Lauf um das gemessene Verhältnis strenger gerechnet (im Beispiel 0,15 / 1,7). Ist
   die Grenze schon im Lauf nicht zu halten, schlägt es weniger Gewichtsreduktion vor. Nichts davon startet von selbst.
6. **Vorab-Prüfung.** Hält schon der voll gefüllte Entwurfsraum die Grenze nicht ein, sagt das Programm das vor dem Lauf.

**Kosten.** Die Bedingung braucht je Lastfall eine zusätzliche Lösung in jeder Iteration. Gemessen am Motorhalter mit zwei
Lastfällen: rund 2,3 statt 0,6 bis 0,8 s je Iteration, und der Lauf ging bis zur Grenze von 150 Iterationen statt 117 und 131. Die
Zeiten sind nur grob, weil mehrere Läufe zugleich liefen. Eine Gegenrichtung ist ein Vielfaches des ersten Lastfalls und
ließe sich ohne eigene Lösung rechnen; das ist noch nicht genutzt.

## Vor dem Einbau nachgemessen (23.12.2026)

**Nachtrag:** Die Unterschiede am fertigen Netz des Motorhalters kommen zum großen Teil aus der Rundung, nicht aus der Bedingung
(`docs/arbeitsstand.md`, 23.12.2026). Die Prozentzahlen der Tabelle oben belegen die Wirkung von Weg B deshalb nicht.

- **Weiterrechnen mit strengerer Grenze klappt.** Motorhalter, 40 %, Grenze 0,20 mm: erster Durchgang 0,279 mm am Netz, mit 0,143 mm
  im Lauf neu gerechnet 0,168 mm, ab dem letzten Ergebnis weitergerechnet 0,164 mm nach 45 Iterationen. Gesamtsteifigkeit 2 % schlechter.
- **Mit der empfohlenen Voxelgröße (0,75 mm) reicht der erste Durchgang:** Grenze 0,15 mm, am Netz 0,135 mm.
- **Unerreichbare Grenze:** Im Vorversuch blieb das Gewicht erhalten. An einem kleinen Kragarm nahm der Optimierer dagegen bis zu
  41 % mehr Masse. Behoben beim Einbau: Die bestellte Gewichtsreduktion geht vor (Konzept, Abschnitt „Optimierer“).

## Nicht enthalten

- **„So leicht wie möglich“:** Das Programm sucht zur Grenze selbst das kleinste Gewicht. Das wäre Weg A zusätzlich zu Weg B und ein
  guter zweiter Schritt; die Verbindung ist nicht ausprobiert.
- Mindestfrequenz als Ziel, eigene Grenzen je Lastfall oder Richtung, eine frei wählbare Messstelle.
- Kriechen und Wärme. Bei Dauerlast verformt sich Kunststoff weiter; dafür braucht es Werte aus eigenen Tests. Der Hinweis steht
  dann neben dem Ergebnis.
