# Vorschlag: frei einstellbarer Überhangwinkel (Stütze über mehrere Schichten)

Stand 30.11.2026. **Vorschlag, nicht freigegeben.** Ändert den Abschnitt „Überhangfilter“ in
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
2. **Erlaubter Versatz über j Schichten:** r_j = ⌈j · p/q⌉ für j = 1 … q (in 2D: |s| ≤ j·p/q +
   (q−1)/q, das ist für ganzzahlige Abstände dasselbe).
3. **Filter:**

       Ξ_i^(j)(e) = smax_{s ∈ S_j} ξ_{i−j}(e + s),   S_j = {s ∈ Z² : |s| ≤ r_j},   j = 1 … q
       ξ_i(e)    = smin(ρ_i(e), Ξ_i^(1)(e), …, Ξ_i^(q)(e))

   smin über mehrere Argumente paarweise geschachtelt (bis 30.11.2026 gab es `smin_ueber_viele`
   im Brückenterm, Git 88a722c). Schichten unter dem Bett gelten als voll stützend (ξ = 1).
4. **Wirksamer Winkel** = atan(p/q); der Bericht nennt ihn wie heute.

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

## Kosten [A]

Je Schicht q glatte Maxima über |S_j| Elemente statt eines. Unter 45° klein (30°: q = 2, Radien
1 und 1). Über 45° groß: 60° (5/3) Radien 2,33 / 4 / 5,67, zusammen rund 170 Versätze gegen 9 bei
54,7° heute. Vor dem Einbau messen (Filterzeit je Iteration am Fontblock bei 30°, 45°, 60°).
Falls zu teuer: Q_MAX über 45° kleiner wählen.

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

## Offene Fragen

- Q_MAX: 6 [A]. Größer gibt feinere Winkel, kostet über 45° viel.
- Ist die örtliche 45°-Stufe bei kleinen Winkeln (z. B. 30°) für den Druck unkritisch? Die
  Abweichung von der Linie bleibt unter einem Voxel; bei 0,65 mm Voxel sind das drei bis vier
  Druckschichten.
- Andere Wege, verworfen: Voxelhöhe ≠ Voxelbreite (Langelaars Vorschlag; koppelt das FE-Gitter
  an den Winkel), Front-Propagation nach van de Ven u. a. (anderes Verfahren, viel Neubau).
