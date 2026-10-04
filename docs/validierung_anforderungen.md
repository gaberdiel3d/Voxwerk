# Was ein Paper enthalten muss, damit wir damit validieren koennen

Stand 04.10.2026.

Bis hierher ist das Programm **verifiziert**, aber nicht **validiert**:

* *Verifiziert* heisst, es rechnet das, was es zu rechnen behauptet. Dafuer
  steht es gegen geschlossene Formeln, gegen CalculiX, gegen scikit-fem und
  gegen einen Literaturwert -- siehe `befunde.md`.
* *Validiert* heisst, das Gerechnete stimmt mit einem wirklichen Bauteil
  ueberein. Dafuer fehlt beides: gemessene Werkstoffdaten und ein Versuch.

Weil eigene Messungen nicht moeglich sind, soll eine **einzelne**
Veroeffentlichung beides liefern. Werte aus mehreren Quellen zu mischen waere
wertlos: Die Kennwerte haengen an den Druckeinstellungen, und ein Versuch
gehoert zu genau den Proben, aus denen die Kennwerte stammen.

Diese Liste ist der Massstab beim Aussortieren. Fehlt etwas aus der Spalte
"unverzichtbar", ist das Paper fuer uns unbrauchbar -- unabhaengig davon, wie
gut es sonst ist.

---

## 1. Werkstoff: die fuenf Konstanten

Unser Modell ist **transversal isotrop um die Aufbaurichtung**: In der
Schichtebene ist der Werkstoff in alle Richtungen gleich, quer dazu anders.
Das sind fuenf unabhaengige Konstanten.

| Groesse | Bei uns | Bedeutung | unverzichtbar |
|---|---|---|---|
| E in der Schichtebene | `E1_MPa` | E1 = E2, parallel zum Druckbett | **ja** |
| E in Aufbaurichtung | `E3_MPa` | senkrecht zu den Schichten | **ja** |
| Querkontraktion in der Ebene | `nu12` | Zug in 1, Kontraktion in 2 | **ja** |
| Querkontraktion quer | `nu13` | Zug in 1, Kontraktion in 3 | **ja** |
| Schubmodul quer | `G13_MPa` | Schub in der Ebene 1-3 | ja, siehe unten |
| Dichte | `dichte_t_mm3` | fuer die Masse im Bericht | ja |

**G13 ist der Wert, den Paper am haeufigsten weglassen.** Er laesst sich bei
transversaler Isotropie **nicht** aus den anderen ableiten -- anders als G12,
das sich zu E1 / (2 (1 + nu12)) ergibt. Wie stark er ins Gewicht faellt,
haengt vom Versuch ab: Bei einem schlanken Biegebalken macht der Schubanteil
wenige Prozent aus, bei einem gedrungenen Bauteil viel mehr. Fehlt G13, ist
nur ein schlanker Versuch noch auswertbar, und die Abweichung durch die
Annahme muss beziffert werden.

### Zwei Fallen, an denen die Auswertung sonst still scheitert

**Welche Richtung ist die Aufbaurichtung?** Paper schreiben "longitudinal" und
"transversal", meinen damit aber Verschiedenes: mal die Druckbahn, mal die
Aufbaurichtung, mal die Zugachse der Probe. Gebraucht wird ein Satz wie "L ist
senkrecht zur Schichtebene (Z)". Ohne das kann man E1 und E3 vertauschen, und
das Ergebnis sieht trotzdem plausibel aus.

**In welcher Reihenfolge stehen die Indizes der Querkontraktion?** `nu13` kann
"Kontraktion in 3 bei Zug in 1" heissen oder umgekehrt. Beide Lesarten sind in
der Literatur verbreitet. Pruefbar ist es ueber die Reziprozitaet
nu_13 / E1 = nu_31 / E3: Nur eine der beiden Lesarten erfuellt sie mit den
angegebenen Zahlen. Ein Paper, das die Reziprozitaet selbst nachweist, ist
deshalb ein gutes Zeichen.

**Unterscheiden sich Zug und Druck?** Gedruckte Kunststoffe sind oft
bimodular, also im Druck weicher als im Zug. Unser Modell kennt nur **einen**
E-Modul je Richtung. Steht im Paper beides, brauchen wir die Angabe, welcher
Wert fuer den Versuch gilt, oder den Mittelwert mit Begruendung.

---

## 2. Druckeinstellungen

Nicht fuer die Rechnung, sondern um zu beurteilen, worauf sich die Kennwerte
ueberhaupt beziehen. Das Konzept ist hier eindeutig: "belastbar sind nur Werte
aus Druckproben mit denselben Druckeinstellungen wie das spaetere Teil".

| Angabe | unverzichtbar |
|---|---|
| Werkstoff mit Hersteller und Typ | **ja** |
| Schichthoehe | **ja** |
| Fuellgrad und Fuellmuster | **ja** |
| Duesendurchmesser, Bahnbreite | ja |
| Zahl der Wandlinien, Deck- und Bodenschichten | ja |
| Duesen- und Betttemperatur, Druckgeschwindigkeit | nuetzlich |

**Der Fuellgrad ist entscheidend fuer die Uebertragbarkeit.** Bei 50 %
Fuellung sind die gemessenen "Werkstoffkennwerte" in Wahrheit die Kennwerte
einer Fuellstruktur. Sie gelten dann nur fuer Bauteile, die genauso gefuellt
gedruckt werden. Bei 100 % Fuellung ist es naeher am reinen Werkstoff.

---

## 3. Die Proben fuer die Kennwerte

| Angabe | unverzichtbar |
|---|---|
| Probengeometrie und zugrunde liegende Norm | **ja** |
| In welchen Ausrichtungen gedruckt (liegend, hochkant, stehend) | **ja** |
| Wie nu gemessen wurde (Dehnungsmessstreifen, Bildkorrelation) | ja |
| Wie G13 gemessen wurde (Scherversuch, Torsion, Biegung) | ja |
| Zahl der Proben je Richtung und Streuung | ja |

Die Streuung ist nicht Beiwerk: Sie sagt, wie genau ein Vergleich ueberhaupt
sein kann. Streuen die Kennwerte um 10 %, ist eine Abweichung unserer Rechnung
von 5 % kein Befund.

---

## 4. Das Versuchsbauteil -- hier scheitern die meisten Paper

| Angabe | unverzichtbar | warum |
|---|---|---|
| **Alle Masse** des Bauteils, oder eine Zeichnung, oder die CAD-Datei | **ja** | ohne Geometrie keine Rechnung |
| **Aufbaurichtung des Versuchsbauteils** | **ja** | legt fest, wo E3 liegt; eine Verwechslung dreht die Anisotropie um |
| **Lage und Art der Lager**: Abstand, Rollen oder Einspannung, Auflagerradius | **ja** | siehe unten |
| **Lasteinleitung**: Betrag, Richtung, Ort, Flaeche, Radius der Druckfinne | **ja** | eine Punktlast rechnet sich anders als eine verteilte |
| Ist das Versuchsbauteil ein anderes als die Kennwertproben? | ja | sonst ist der Vergleich zirkulaer |

**Die Stuetzweite ist die Angabe, die am haeufigsten fehlt**, und sie geht bei
Biegung mit der **dritten Potenz** ein. Ein Beispiel aus einem sonst
brauchbaren Paper: Probe 80 x 10 x 4 mm, 18 N, gemeldete Durchbiegung 1,03 mm.
Mit der genormten Stuetzweite von 64 mm (16 x Dicke nach ISO 178) rechnet man
1,26 mm, also 22 % daneben; erst mit 60 mm kommen 1,04 mm heraus. Man kann die
Stuetzweite also aus dem Ergebnis zurueckrechnen -- aber dann prueft man gegen
eine Zahl, aus der man vorher die Eingabe gewonnen hat. Das ist keine
Validierung mehr.

---

## 5. Das Messergebnis

| Angabe | unverzichtbar | warum |
|---|---|---|
| **Kraft-Weg-Kurve** oder mindestens mehrere Wertepaare | **ja** | ein einzelner Punkt laesst keine Steifigkeit erkennen |
| **Wo der Weg gemessen wurde** | **ja** | siehe unten |
| Zahl der Versuche und Streuung | **ja** | legt fest, was "Uebereinstimmung" heisst |
| Temperatur und Lagerung der Proben | nuetzlich | Kunststoffe sind temperatur- und feuchteabhaengig |

**Traverse oder Probe?** Wird der Weg am Maschinenquerhaupt abgelesen, steckt
die Nachgiebigkeit der Maschine, der Auflager und des Einsinkens an den
Kontaktstellen mit drin. Das macht die Probe scheinbar weicher, oft um
mehrere Prozent. Nur ein Weg, der an der Probe selbst gemessen wurde
(Wegaufnehmer, Bildkorrelation), ist unmittelbar vergleichbar. Steht es nicht
im Paper, muss man vom Querhaupt ausgehen und das als Unsicherheit mitfuehren.

---

## 6. Ihre eigene Rechnung

| Angabe | unverzichtbar | warum |
|---|---|---|
| Vorhergesagter Wert ihrer Simulation | ja | trennt zwei Fragen voneinander |
| Elementtyp und Netzfeinheit | nuetzlich | erklaert Abweichungen |

Das ist wertvoller, als es klingt. Weicht unser Ergebnis ab, gibt es zwei
moegliche Gruende: Unser Programm rechnet anders als ihres, oder das Modell
trifft die Wirklichkeit nicht. Mit ihrer Vorhersage lassen sich die beiden
trennen. Stimmen wir mit ihrer Rechnung ueberein und beide weichen von der
Messung ab, liegt es am Modell -- nicht an uns.

---

## 7. Was wir **nicht** brauchen (noch nicht)

* **Festigkeitskennwerte** (Xt, Xc, Zt, Zc, S) -- erst ab M6. Wenn ein Paper
  sie mitliefert, ist das ein Gewinn fuer spaeter, aber kein Auswahlkriterium.
* **Ein topologieoptimiertes Bauteil.** Verlockend, aber die Optimierung
  selbst steht schon gegen einen Literaturwert (MBB-Balken, -0,3 bis -3,9 %).
  Was fehlt, ist der Werkstoff in der Wirklichkeit, nicht der Algorithmus.
* **Dieselbe Werkstoffklasse wie PLA.** Geprueft wird das Programm, nicht PLA.
  Ein sauber vermessenes ABS oder PPS ist mehr wert als ein unvollstaendig
  beschriebenes PLA.

---

## Kurzliste zum Mitnehmen

Ein Paper ist brauchbar, wenn alle neun Punkte zutreffen:

1. E in der Schichtebene **und** in Aufbaurichtung, mit klarer Angabe, welche
   Richtung welche ist
2. beide Querkontraktionszahlen, mit erkennbarer Indexreihenfolge
3. G13, oder ein so schlanker Versuch, dass er nicht ins Gewicht faellt
4. Dichte
5. Schichthoehe, Fuellgrad und Fuellmuster
6. ein Versuchsbauteil mit **allen** Massen
7. Lagerabstand und Art der Lager
8. Last mit Betrag, Ort und Angriffsflaeche
9. gemessene Kraft-Weg-Werte mit der Angabe, **wo** gemessen wurde

Punkt 7 und 9 sind erfahrungsgemaess die haeufigsten Ausfallgruende.
