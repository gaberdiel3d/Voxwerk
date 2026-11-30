# Vorschlag: frei einstellbarer Überhangwinkel (Stütze über mehrere Schichten)

Stand 30.11.2026, nach der Prüfung durch Codex berichtigt (Abschnitt „Berichtigungen“). **Freigegeben vom Nutzer am 30.11.2026 und umgesetzt** (Konzept, Abschnitt „Winkel auf dem Würfelgitter“; Durchsicht in `docs/arbeitsstand.md`). Der Text unten ist der Vorschlag mit seiner Begründung. Ändert den Abschnitt „Überhangfilter“ in
`docs/konzept.md` erst nach Freigabe des Nutzers.

## Ausgangslage

Der Überhangfilter nach Langelaar (`src/voxwerk/manufacturing/ueberhang.py`) fragt je Element nur
die **eine** Schicht darunter: gedruckte Dichte

    ξ_i(e) = smin(ρ_i(e), Ξ_i(e)),   Ξ_i(e) = smax_{s ∈ S} ξ_{i−1}(e + s)

mit dem Stützbereich S = {s ∈ Z² : |s| ≤ tan θ} (θ ab der Druckrichtung z, Würfelvoxel). Auf dem
Würfelgitter gibt es damit nur die Winkel atan(|s|) für ganzzahlige Versätze: 0°, 45°, 54,7°,
63,4°, 65,9° … (`darstellbare_winkel`). Das Programm rundet nach unten (`wirksamer_winkel`):
**jeder Winkel unter 45° wirkt wie 0°** (nur senkrechte Wände), 60° wie 54,7°. Langelaar selbst:
„The overhang angle is fixed at 45 degrees, although this can be adjusted by changing the element
aspect ratios.“

## Idee

Ein Winkel θ mit Steigung t = tan θ ist auf dem Gitter als **Treppe** darstellbar: zum Beispiel
bei t = 1/2 ein Voxel Versatz je zwei Schichten. Der Filter prüft dafür nicht nur die Schicht
darunter, sondern die letzten q Schichten, jede mit eigenem erlaubtem Versatz.

## Regel

1. **Steigung als Bruch.** s = p/q ist der größte Bruch mit q ≤ Q_MAX und p/q ≤ t (sichere Seite,
   wie heute „nach unten runden“). Q_MAX ist eine interne Programmkonstante, Vorschlag 6 [A].
2. **Erlaubter Versatz über j Schichten:** ganzzahliger Radius r_j = ⌈j · p/q⌉ = (j·p + q − 1)
   div q für j = 1 … q, in der Ebene als Kreisscheibe S_j = {s ∈ Z² : |s|² ≤ r_j²}. **Nicht**
   j·p/q + (q−1)/q: Das ist in 1D dasselbe, in der Ebene aber zu locker (siehe Berichtigungen).
3. **Filter:**

       Ξ_i^(j)(e) = smax_{s ∈ S_j} ξ_{i−j}(e + s),   S_j = {s ∈ Z² : |s| ≤ r_j},   j = 1 … q
       ξ_i(e)    = smin(ρ_i(e), Ξ_i^(1)(e), …, Ξ_i^(q)(e))

   Das glatte Minimum ist **nicht assoziativ** (Codex: m(m(1,0),1) = 0,00995, m(m(1,1),0) =
   0,00498). Festzulegen ist deshalb eine Reihenfolge, Vorschlag: Tragfähigkeit
   C_i = fold(Ξ^(1) … Ξ^(q)), dann ξ_i = smin(ρ_i, C_i); gegen die Faltung ab ρ vergleichen.
   Stützbedarf und Zonenstütze brauchen C ohne ρ. Fenster unter der ersten Materiallage werden
   ausgelassen, die Bettlage wird ausdrücklich behandelt; für q = 1 bleibt der heutige Pfad.
4. **Wirksamer Winkel** = atan(p/q) **in Achsrichtung**. Diagonal ist die Regel strenger (siehe Tabelle unten); der Bericht nennt beide.

**Bei 45° (p/q = 1/1, q = 1) ist das genau der heutige Filter** (r_1 = 1, fünf Elemente).

### Warum die Aufrundung ⌈⌉ und nicht ⌊⌋

Der naheliegende Ansatz r_j = ⌊j·t⌋ (Kegel aus der Mitte der Voxel) ist **falsch**: Die
Bedingungen über verschiedene Fensterlängen widersprechen sich, die wirksame Steigung ist dann
min_j ⌊j t⌋/j. Nachgerechnet an 1D-Treppen (größte mittlere Steigung einer Versatzfolge, die alle
Fenster einhält, über 24 Schichten; Skript im Scratchpad):

| Ziel | ⌊⌋, 2 Schichten | ⌊⌋, 3 Schichten | ⌊⌋, 7 Schichten | **Bruch p/q mit ⌈⌉, q ≤ 6** |
|---|---|---|---|---|
| 30° | 26,6° | **18,4°** | **18,4°** | 1/2: **26,6°** |
| 40° | 26,6° | 26,6° | 26,6° | 5/6: **39,8°** |
| 50° | 45,0° | 45,0° | 45,0° | 7/6: **49,4°** |
| 60° | 45,0° | 45,0° | 45,0° | 5/3: **59,0°** |

Mit der Bruchregel stimmt die wirksame Steigung genau mit p/q überein. Grund: Eine ausgeglichene
Treppe der Steigung p/q hat über j Schichten immer ⌊j p/q⌋ oder ⌈j p/q⌉ Versatz; die Fenster
j < q lassen das zu, das Fenster q begrenzt den Mittelwert auf p/q. **Örtlich** sind dabei
Stufen von einem Voxel je Schicht möglich (45° über kurze Strecken); das ist auf dem Würfelgitter
unvermeidlich, die Abweichung von der idealen Linie bleibt unter einem Voxel.

Weitere Werte (q ≤ 6): 20° → 1/3 (18,4°), 35° → 2/3 (33,7°), 55° → 7/5 (54,5°), 70° → 11/4 geht
nicht (> t), 8/3 (69,4°).

### Richtungsabhängigkeit (gemessen von Codex, Herleitung und Rechnung)

Wirksamer Winkel einer geraden Wand je nach ihrer Richtung in der Ebene:

| Eingabe | Bruch | Normale x oder y | Normale (2,1) | Diagonale (1,1) |
|---|---:|---:|---:|---:|
| 30° | 1/2 | 26,57° | 24,09° | 19,47° |
| 45° | 1/1 | 45,00° | 41,81° | 35,26° |
| 60° | 5/3 | 59,04° | 58,62° | 54,74° |

Die Zeile 45° ist der **heutige** Filter: Er ist schon heute diagonal strenger (35,26°). Die
Regel ist also konservativ in jeder Richtung, aber nicht richtungsgleich. Richtungsgleich ginge
nur mit einer Kontur unterhalb der Voxelauflösung oder einem eigenen Filtergitter (siehe
„Andere Wege“).

## Rückwärts (Sensitivität)

ξ_i hängt von ξ_{i−1} … ξ_{i−q} ab. Rückwärts durch die Schichten (von oben nach unten) sammelt
die Adjungierte von ξ_k Beiträge aus den Schichten k+1 … k+q: je Fenster j der Anteil
∂smin/∂Ξ^(j) · ∂smax/∂ξ (wie heute `_smax_rueckwaerts`, je j einmal). Zu speichern sind je
Schicht die q Werte Ξ^(j) (Speicher q · Elementzahl · 8 Byte; bei 1 Mio. Elementen und q = 6 rund
48 MB). `backward_many` (mehrere Adjungierte zugleich) bleibt so.

## Was mitgeändert werden muss

- `darstellbare_winkel`, `wirksamer_winkel`, `stuetzversaetze` → Bruch p/q und Fensterradien.
- `stuetzbedarf`, `zonenstuetze`, `unerreichbare_elemente`: heute an Ξ der einen Schicht
  gebunden; mit q Fenstern das Minimum über die Fenster (unerreichbar: Vorwärtslauf mit vollem
  Entwurfsraum).
- `config/lesen.py`: Die Warnung „unter 45° wirkt wie 0°“ entfällt; stattdessen der wirksame
  Winkel als Hinweis, wenn er mehr als 1° unter dem eingegebenen liegt.
- Kennung und Bericht: wirksamer Winkel und q.
- Die Prüfung am Netz (`pruefe_bruecken`, Überhang am fertigen Netz) rechnet schon mit dem
  eingegebenen Winkel und bleibt.

## Kosten

Gemessen von Codex (Prototyp außerhalb des Repositorys, 100 × 100 × 50 Elemente, nur vorwärts,
Median aus fünf Läufen): Wird ξ^P je Quellschicht einmal gebildet und in einem Ringpuffer
gehalten, kostet der Filter bei 30° 35 ms (heute 23 ms), bei 45° 22 ms (heute 59 ms, der Puffer
beschleunigt auch den heutigen Fall, vorwärts bitgleich), bei 60° 115 ms mit 143 Versätzen
(heute 96 ms). Ohne Puffer bei 60° 1.328 ms. **Nicht gemessen:** Rückwärtslauf, ganze Iteration
und Speicherspitze am Fontblock.

## Tests (vor dem Code)

1. q = 1 (45°): vorwärts, `backward_many`, Stützbedarf, Zonenstütze **bitgleich** zum heutigen
   Filter (wie beim Ausbau des Brückenterms, `scratchpad/bitgleich_filter.py`).
2. Treppen in 3D (eine Wand, schräg in x, in y und diagonal): Steigung p/q bleibt stehen
   (ξ ≈ ρ), die nächststeilere Treppe wird abgeschnitten.
3. Wirksamer Winkel: Tabelle oben; nie über dem eingegebenen; monoton im Eingabewinkel.
4. Eigenschaft an Zufallsfolgen (1D): jede Folge, die alle Fenster einhält, hat über q Schichten
   höchstens p Versatz; jede ausgeglichene Folge der Steigung p/q besteht.
5. Gradiententest (finite Differenzen) für q = 2, 3, 6 und für t > 1 (60°), mit festen und
   leeren Elementen und Lastschutz.
6. Bett: Die untersten q Schichten sehen das Bett als Stütze.
7. Laufzeit 30°/45°/60° am Fontblock (Messung, kein Test).

## Berichtigungen nach der Prüfung durch Codex (30.11.2026)

1. **Die 2D-Radiusformel j·p/q + (q−1)/q war falsch.** Bei 30° ergibt sie die Radien 1 und 1,5.
   Eine Treppe, die abwechselnd einen Schritt nach Osten und nach Norden geht, hält dann jedes
   Fenster ein (je Schicht 1, je zwei Schichten √2 ≤ 1,5) und steht unter 35,26° -- steiler als
   eingegeben. Mit dem ganzzahligen Radius 1 fällt sie heraus. Gilt nur noch r_j = ⌈j p/q⌉.
2. **Die Vergleichsregel ⌊j·t⌋ ergibt wörtlich 0°, nicht 18,4°**, weil schon das erste Fenster
   (Radius 0) jeden seitlichen Schritt sperrt. Die 18,4° in der Tabelle oben gelten mit r_1 = 1.
   Am Schluss (die ⌊⌋-Regel taugt nicht) ändert das nichts.
3. Bisher darstellbare irrationale Winkel ändern sich leicht: 54,7° (atan √2) wird zu 7/5 =
   54,46°. Unter atan(1/6) ≈ 9,5° bleibt der Bruch 0. Bei genau 45° muss 1/1 herauskommen
   (Rundung von tan 45° = 0,99999…).

## Offene Fragen

- Richtung: Reicht eine Grenze, die in jeder Richtung auf der sicheren Seite liegt (diagonal
  deutlich strenger, wie heute bei 45°), oder soll eine schräg gedrehte Wand annähernd denselben
  Winkel bekommen? Letzteres braucht ein anderes Verfahren.
- Alte Projekte: Reicht es, dass 45° bitgleich bleibt? 54,7° und 63,4° ändern sich leicht.
- Q_MAX: 6 [A]. Größer gibt feinere Winkel, kostet über 45° mehr.
- Ist die örtliche 45°-Stufe bei kleinen Winkeln (z. B. 30°) für den Druck unkritisch? Die
  Abweichung von der Linie bleibt unter einem Voxel; bei 0,65 mm Voxel sind das drei bis vier
  Druckschichten.
- Andere Wege, verworfen: Voxelhöhe ≠ Voxelbreite (Langelaars Vorschlag; koppelt das FE-Gitter
  an den Winkel), Front-Propagation nach van de Ven u. a. (anderes Verfahren, viel Neubau).
