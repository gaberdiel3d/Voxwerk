# Vorschlag: Punktmassen und Beschleunigung in g (21.12.2026)

Stand: Vom Nutzer am 21.12.2026 mit beiden Empfehlungen freigegeben und gebaut; die Regel steht im Konzept (Abschnitt
„Lager und Lasten“). Anlass: Bauteile für Drohnen und Flugzeuge (Nutzer, 17.12.2026). Schritt 1 von 3; danach folgen
die Eigenfrequenz und die Ermüdung.

## Was heute fehlt

- Motor, Akku oder Kamera müssen von Hand in eine Kraft und einen Hebelarm umgerechnet werden, je Lastfall neu.
- `schwerkraft` kennt zwar eine frei wählbare Beschleunigung, wirkt aber nur auf das Bauteil selbst, nur einmal je
  Projekt und nur in einem Lastfall.
- Ein Lastfall braucht mindestens eine Kraft. „Nur Beschleunigung“ lässt sich nicht eingeben.

## Was dazukommt

**Punktmasse** (direkte Einwirkung, eigener Knopf): Masse in g oder kg, eine oder mehrere Flächen oder Bohrungen, an
denen sie hängt, und die Lage ihres Schwerpunkts. Im Bild eine Kugel am Schwerpunkt, verbunden mit der Fläche.

**Beschleunigung** (allgemeine Einwirkung, eigener Knopf): Wert in g oder m/s², Richtung, Lastfall, Haken „wirkt in
beide Richtungen“ mit eigener Größe zurück. Sie wirkt auf alle Punktmassen und auf das Bauteil selbst.

```yaml
punktmassen:
  - name: motor
    masse_g: 60
    schwerpunkt_mm: [40, 0, 25]      # CAD-Koordinaten
    auswahl: {...}                   # wie bei einer Kraft, auch eine Liste

beschleunigungen:
  - name: abfangen
    lastfall: 1
    richtung: [0, 0, -1]             # wohin die Massen gedrückt werden
    wert_g: 10
    gegenanteil: 0.5                 # optional, wie bei den Kräften

schwerkraft:
  lastfall: alle                     # neu; eine Nummer bleibt erlaubt
  richtung: [0, 0, -1]
```

**Beispiel.** Ein Motor mit 60 g bei 10 g drückt mit 0,060 kg · 98,07 m/s² = 5,88 N. Wirkt die Beschleunigung quer und
liegt der Schwerpunkt 25 mm über der Fläche, kommt ein Moment von 147 N·mm dazu. Beides rechnet das Programm selbst.

## Vorgeschlagener Text für das Konzept (Abschnitt „Lager und Lasten“)

> - **Punktmassen und Beschleunigung.** Eine Beschleunigung (`beschleunigungen`: `lastfall`, `richtung`, `wert_g` mit
>   1 g = 9,80665 m/s², optional `gegenanteil`) belastet in ihrem Lastfall das Bauteil und jede Punktmasse. `richtung`
>   ist wie bei der Schwerkraft die Richtung der **Kraft auf die Massen**, nicht die der Bewegung. Eine Punktmasse
>   (`punktmassen`: `masse_g`, `schwerpunkt_mm`, `auswahl`) ist starr gedacht und wirkt als Fernkraft F = m a_k im
>   Schwerpunkt der Masse, verteilt wie jede Kraft auf die Vereinigung ihrer Auswahlen; sie versteift das Bauteil
>   nicht. a_k ist die Vektorsumme aller Beschleunigungen und der Schwerkraft im Lastfall k. Mit Fliehkraft kommt
>   m ω² r dazu, r senkrecht von der Drehachse zum Schwerpunkt der Masse. Die Last des Bauteils selbst bleibt
>   dichteabhängig (`V ρ`), die der Punktmasse hängt nicht von der Dichte ab. Punktmassen zählen nicht zum Volumen, zur
>   Zielmasse und zum Bauteilgewicht; ihre Auswahl ist eine Lasteinleitung wie bei einer Kraft.
> - **Gegenrichtung:** Beschleunigungen mit `gegenanteil: g` haben im Gegenlastfall den Faktor −g, für Bauteil und
>   Punktmassen. Die Schwerkraft bleibt unverändert.
> - **Lastfälle:** Ein Lastfall braucht mindestens eine Kraft oder eine Beschleunigung mit Punktmasse. `schwerkraft`
>   gilt für einen Lastfall oder mit `lastfall: alle` für jeden.
> - Die Rechnung bleibt **statisch**: Die Beschleunigung ist ein Höchstwert, der langsam aufgebracht wird. Ein
>   Aufschaukeln durch Schwingung ist nicht enthalten.

## Meldungen statt stiller Annahmen

| Eingabe | Verhalten |
|---|---|
| Masse oder Beschleunigung fehlt, null oder negativ | Abbruch mit Meldung |
| Schwerpunkt fehlt | Abbruch; im Fenster ist er vorbelegt und sichtbar |
| Punktmasse, aber weder Beschleunigung noch Schwerkraft noch Fliehkraft | Abbruch: Die Masse hätte keine Wirkung |
| Lastfall nur mit Bauteilgewicht, ohne Kraft und Punktmasse | Abbruch. Die Last verschwände mit dem Material, die Optimierung hätte keine sinnvolle Aufgabe |
| Schwerkraft nur in einem von mehreren Lastfällen | erlaubt, mit Hinweis |

## Prüfung (Tests zuerst)

1. Summe und Moment der Knotenkräfte gleich m a und (Schwerpunkt − Flächenmitte) × m a, im Voxelmodell und am Netz.
2. Eine Punktmasse ergibt dasselbe wie die von Hand umgerechnete Fernkraft.
3. Reaktionskräfte der Lager gleich (Punktmassen + Bauteilmasse) · a.
4. Gradiententest mit Beschleunigung, Punktmasse und Gegenrichtung zusammen.
5. Fliehkraft auf eine Punktmasse gleich m ω² r.
6. Alte Projektdateien rechnen unverändert.
7. Gesamtlauf mit einem Motorhalter, Dauer vom Knopfdruck bis zum Ergebnis.

## Rechenzeit

Jeder zusätzliche Lastfall ist eine weitere Lösung je Iteration. Drei Achsen hin und zurück sind sechs Lastfälle. Wirkt
in einem Lastfall nur die Beschleunigung, ist die Gegenrichtung ein Vielfaches und kostet keine Lösung; es bleiben drei.
Mit Schwerkraft oder unveränderter Kraft im selben Lastfall entfällt dieser Vorteil. Zahlen gibt es erst nach der Messung.

## Nicht enthalten

- **Frei fliegendes Bauteil ohne Lager.** Das Teil muss irgendwo befestigt sein, zum Beispiel an den Schrauben zum Rahmen.
- Schwingung und Eigenfrequenz (Schritt 2, benutzt dieselben Punktmassen), Ermüdung (Schritt 3).
- Drehträgheit der Punktmasse und Winkelbeschleunigung.
- Vorgegebene g-Werte: Sie hängen vom Fluggerät ab und kommen vom Nutzer.

## Zu entscheiden

1. **Richtung.** Empfehlung: Der Pfeil zeigt, wohin die Massen gedrückt werden, wie schon bei der Schwerkraft. Fliegt
   die Drohne mit Schub nach oben, zeigt er also nach unten. Die Alternative wäre die Bewegungsrichtung; dann hätten
   Schwerkraft und Beschleunigung gegensätzliche Regeln.
2. **Schwerkraft für alle Lastfälle.** Empfehlung: im Fenster für neue Projekte „alle“ vorschlagen. Alte Projekte
   behalten ihren Lastfall.

## Umsetzung

| Paket | Inhalt |
|---|---|
| 1 | Konfiguration, Aufbau, Netz, Tests 1 bis 6 |
| 2 | Fenster: zwei Knöpfe, Dialoge, Bild, Bericht, Englisch |
| 3 | Gesamtläufe und Handtest |
