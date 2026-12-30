# Vorschlag: Adaptive Voxel (29.12.2026)

Stand: **Plan, Versuch 1 bestanden, Versuch 2 (Zeit und Speicher) nicht bestanden; am Programm nichts gebaut.** Jeder Schritt endet mit einer Messung, nach der der Nutzer
entscheidet. Das Konzept ändert sich erst nach Schritt 3, mit eigenem Textvorschlag.

## Ziel

Dünnere Stege und Wände auflösen, ohne dass Zeit und Speicher mit der ganzen Elementzahl wachsen. Halbe Voxelkante heißt
heute achtmal so viele Elemente: Der Fontblock (0,65 mm, 0,88 Mio. Elemente im FE-Modell) käme auf 7,1 Mio., bei rund
5 GB je Million etwa 35 GB. **Nicht das Ziel:** heutige Läufe bei gleicher Voxelkante schneller machen.

## Gemessen: Wie viele Zellen spart das?

Zählung an fertigen Entwürfen (`spikes/archiv/adaptive_zaehlung.py`), nur Elemente im FE-Modell. „Rand" = so viele
feine Zellen bleiben beiderseits der Strukturoberfläche fein. Zwei Zellgrößen, Verhältnis 2:1.

| Bauteil | Elemente heute | Material | gleiche Kante, Rand 3 | halbe Kante, Rand 6 (gleichmäßig fein: 8-fach) |
|---|---|---|---|---|
| Fontblock | 883.167 | 27 % | 0,51 | 3,9-fach |
| Halter1 | 433.648 | 50 % | 0,50 | 3,8-fach |
| Wandwinkel | 349.830 | 31 % | 0,69 | 5,1-fach |
| Motorhalter | 41.552 | 63 % | 0,90 | 6,9-fach |
| x_achse | 36.830 | 55 % | 0,93 | 7,1-fach |

- Eine dritte Zellgröße bringt kaum mehr (Fontblock 3,6- statt 3,9-fach).
- Kleine, schlanke Teile gewinnen fast nichts: Dort liegt überall eine Oberfläche in der Nähe.
- **Leeres ganz weglassen** statt grob rechnen kommt fast gleich weit: 3,6 / 4,9 / 4,6 / 6,9 / 6,9-fach.
- Die Zellzahl ist nicht die Zeit: Am Fontblock sparte 53 % der Elemente nur 31 % beim Lösen (Arbeitsstand, 12.12.2026).
- Die Ersparnis gilt für fertige Entwürfe. Am Anfang der Optimierung ist überall Material, dort spart es nichts.

## Gemessen: Wie genau rechnet ein gemischtes Gitter?

Fertiger Entwurf, einmal voll fein und einmal gemischt gerechnet (`spikes/archiv/adaptive_genauigkeit.py`,
Dichten bleiben in beiden Fällen fein). Vergleich gegen das volle Gitter mit denselben Lasten.

| Bauteil | Rand | Zellen | Unbekannte | Nachgiebigkeit | größter Verschiebungsfehler | CG-Schritte |
|---|---|---|---|---|---|---|
| Wandwinkel2 | 1 | 0,47 | 0,41 | -0,47 % | 0,42 % | 68 statt 70 |
| Wandwinkel2 | 3 | 0,69 | 0,66 | -0,005 % | 0,014 % | 69 statt 70 |
| Motorhalter | 1 | 0,63 | 0,56 | -0,84 % | 0,80 % | 42 statt 42 |
| Motorhalter | 3 | 0,90 | 0,86 | -0,11 % | 0,11 % | 42 statt 42 |

Der Löser braucht also nicht mehr Schritte. **Nicht gemessen:** Zeit, Speicher, Spannungen, Bolzenlager und ob eine ganze
Optimierung damit dieselbe Form findet.

## Zwei Wege

- **A: feines Band.** Erst grob optimieren, dann nur um die gefundene Struktur fein weiterrechnen.
- **B: gemischtes Gitter.** Große und kleine Zellen gleichzeitig, die Einteilung folgt laufend dem Entwurf.

**Empfehlung: B zuerst** (geändert am 29.12.2026 nach der Recherche; vorher stand hier A).

- Wang, de Sturler und Paulino ([arXiv 1009.4975](https://arxiv.org/abs/1009.4975)): Wer nur das grobe Ergebnis verfeinert,
  bleibt an der groben Form hängen (rund 19,5 % Abweichung im Entwurf). Wird alle 5 bis 10 Schritte verfeinert **und**
  vergröbert, sind es 0,17 % (2D) und 0,09 % (3D), in 3D bei etwa dreifachem Tempo. Dort bleibt allerdings das ganze
  Material fein; große Zellen auch im Inneren sind unsere eigene Abweichung davon und zu prüfen.
- Dazu passen unsere eigenen Messungen vom 27.10. und 17.11.2026: grob anfangen, fein fertig rechnen war rund 3 % weicher
  und ergab eine andere Form.
- Salazar de Troya und Tortorelli ([Bericht](https://www.osti.gov/servlets/purl/1481053)): Mit Spannungsgrenze reicht eine
  Einteilung nur nach Geometrie nicht sicher aus, Spannungsspitzen können in groben Zellen liegen.

**Warum der Umbau kleiner sein dürfte als zuerst angenommen.** Ein Knoten an der Grenze groß/klein ist genau die
Interpolation, die das Mehrgitter schon hat. Mit T (gemischt auf fein) gilt K_gemischt = T' K T, und alle gröberen Stufen
bleiben unverändert. Entwurfsvariablen, Filter und Überhangfilter bleiben auf dem feinen Gitter. Neu ist nur die feinste
Stufe des Lösers. *Ob dabei Zeit und Speicher wirklich sinken, ist offen [A]:* Die feinste Stufe rechnet heute mit einem
C-Kern auf dem gleichmäßigen Gitter und muss die großen Zellen direkt behandeln.

## Schritte

1. **Versuch: gleiche Form?** Gelaufen am 29.12.2026, siehe unten: bestanden, mit Regel 1g.
2. **Versuch: Zeit und Speicher.** Eigener Kern für die feinste Stufe, Fontblock bei 0,65 mm, gemessen gegen das Programm.
3. **Entscheidung.** Weiter nur, wenn Steifigkeit und Auslastung höchstens 1 % abweichen, keine zusätzlichen dünnen Stellen
   entstehen und der Speicher um mindestens ein Drittel sinkt. *Diese Grenzen sind gewählt, nicht gemessen [A].*
4. **Einbau** als wählbare Einstellung, Voreinstellung aus; Konzepttext, Gradiententest, Durchsicht.

Weg A nur noch, wenn B in Schritt 1 oder 2 scheitert.

Offen: Bereiche mit hoher Spannung zusätzlich fein halten; Bolzenlager; Speicher am Anfang, wo mit Regel 1g fast alles fein
ist (Wandwinkel2: 97 % der Zellen).

## Ergebnis von Versuch 1 (29.12.2026)

Ganze Optimierung mit gemischtem Gitter (`spikes/archiv/adaptive_optimierung.py`), alle Entwürfe auf dem vollen
feinen Gitter nachgerechnet (`adaptive_vergleich.py`). Je Zeile **ein** Lauf. „1g" = Rand 1, dazu bleiben graue Zellen
(Dichte 0,1 bis 0,9) fein. „Störung" = volles Gitter, Steifigkeit mit einem festen glatten Zufallsfeld (Streuung 1 %) verändert.

| | Zellen am Ende | Nachgiebigkeit | andere Zellen | Auslastung am Netz |
|---|---|---|---|---|
| **Motorhalter** voll | 1 | -- | -- | 0,249 |
| voll, Suchtoleranz 1e-5 | 1 | -0,05 % | 1,1 % | 0,267 |
| Rand 1 | 0,64 | -0,04 % | 2,2 % | 0,243 |
| Rand 3 | 0,90 | -0,03 % | 0,9 % | 0,266 |
| **1g** | 0,64 | -0,04 % | 1,1 % | 0,260 |
| **Wandwinkel2** voll | 1 | -- | -- | 0,237 |
| voll, Suchtoleranz 1e-5 | 1 | +0,17 % | 2,1 % | 0,363 |
| Störung 1 % | 1 | +1,07 % | 16,2 % | nicht gerechnet |
| Rand 1 | 0,42 | +0,78 % | 9,8 % | 0,506 |
| Rand 3 | 0,61 | +1,44 % | 12,2 % | 0,360 |
| **1g** | 0,42 | +0,51 % | 5,9 % | nicht gerechnet |

- **Regel 1g ist die beste:** nächste Form, kleinste Abweichung, am Ende so wenige Zellen wie Rand 1 (im Mittel über den
  Lauf 0,50 statt 0,41, zu Beginn 0,97).
- Der Wandwinkel reagiert von sich aus empfindlich: 1 % veränderte Steifigkeit ändert auf dem vollen Gitter 16 % der Zellen.
  Die Formabweichung der gemischten Läufe liegt darunter.
- Die Nachläufe (Festigkeit, Netznachweis, Export) rechneten alle wie heute auf dem vollen Gitter.
- **Nicht gezeigt:** Zeit und Speicher; die Auslastung am Netz schwankt schon zwischen zwei vollen Läufen von 0,24 bis 0,36
  und taugt mit je einem Lauf nicht für die 1-%-Grenze. Der Wandwinkel mit 1g lief bis zur Iterationsgrenze (150), der
  Lauf mit Rand 3 stand schon nach 120.

## Ergebnis von Versuch 2, erster Teil (29.12.2026)

Fontblock 0,65 mm, 883.167 Elemente, Dichten aus einem heutigen Lauf (`adaptive_basislauf.py`), Lösungen ohne Warmstart, Median
aus drei (`adaptive_zeit.py`). Eigene feinste Stufe: C-Kern nur an feinen Zellen, große Zellen als 3x3-Blockmatrix. Probe gegen
T'(K (T x)): höchstens 1e-15 Abweichung.

| Iteration | Zellen | je Löserschritt heute | gemischt | Aufbau je Schritt heute | zusätzlich |
|---|---|---|---|---|---|
| 0 | 0,96 | 203 ms | 194 ms | 0,84 s | 1,03 s |
| 20 | 0,80 | 194 ms | 208 ms | 0,84 s | 1,15 s |
| 40 | 0,46 | 196 ms | 204 ms | 0,88 s | 1,38 s |
| 80 | 0,32 | 193 ms | 199 ms | 0,83 s | 1,45 s |
| 140 | 0,35 | 188 ms | 202 ms | 0,83 s | 1,47 s |

Dazu die Einteilung, 0,8 s alle fünf Schritte. **So gebaut ist das gemischte Gitter in keinem Abschnitt schneller und braucht mehr
Speicher:** 168 bis 387 MB neue Matrizen zum heutigen Löser mit 1357 MB.

**Warum** (`adaptive_obergrenze.py`). Ein CG-Schritt kostet 177 bis 185 ms, davon 41 ms ab der ersten groben Stufe (unverändert) und
rund 70 ms das feine Matrixprodukt im Zyklus. Dieses Produkt dauert nur 12 ms; die Matrix der großen Zellen kostet etwa so viel, wie
die weggelassenen feinen Zellen sparen. Der Rest sind Vektoren und Übertragungen.

**Was eine bessere Fassung höchstens brächte.** Ganz ohne feinste Stufe wären 77 % eines Schritts weg. Dafür müssten alle Vektoren neu
nummeriert und große Zellen mit gemittelter Steifigkeit gerechnet werden, beides neue Kerne. *Nicht gebaut, Gewinn ungemessen.*
Beim Speicher hilft auch das nicht: An der feinsten Stufe hängen 655 MB von 3,23 GB der Optimierung (20 %, verlangt war ein
Drittel), am Anfang sind 96 % der Zellen fein, und die Spitze dieses Laufs lag mit 4,73 GB erst nach der Optimierung.

**Empfehlung: Weg B nicht weiterbauen.** Das Ziel war eine feinere Auflösung bei gleichem Speicher, und genau die gibt er nicht her.

**Nebenbefund.** Die Übertragung zwischen feinster und erster grober Stufe liegt heute als Matrix im Speicher (376 MB, vier Kopien).
Ohne Matrix gerechnet ist sie bitgleich und etwas schneller (5,7 -> 3,5 ms und 4,0 -> 2,2 ms). Schräge Sperren (Bolzenlager) sind im
Versuch nicht enthalten.

**Entschieden (29.12.2026, Nutzer):** Weg B ist beendet. Der Nebenbefund ist eingebaut, auch mit Bolzenlager (`fem/uebertragung.py`,
Arbeitsstand „Weniger Speicher in der Optimierung“).
