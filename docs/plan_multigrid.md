# Plan: Geometrischer Multigrid-Löser für das Voxelgitter

Stand 03.11.2026: Stufe 0 bis 3 erledigt. **Seit dem 03.11.2026 ist das Mehrgitter der Standard**
(`verfahren="automatisch"`: direkt unter `GRENZE_DIREKT_NDOF`, darüber Mehrgitter, wo der Aufrufer die
Skalierung mitgibt, sonst AMG; vom Nutzer freigegeben nach Stufe 3, Begründung in `docs/arbeitsstand.md`).
AMG bleibt mit `verfahren="amg"` wählbar und Pflicht für `hierarchie_halten`; der Tetraederpfad rechnet
weiter mit AMG. Stufe 4 (Durchsicht, Spikes, `hierarchie_halten`) steht aus.
Ursprünglich ein **Vorschlag zur Entscheidung**. Er folgt aus dem
Profil einer 1-mm-Iteration (`docs/arbeitsstand.md`, "Profil einer 1-mm-Iteration"). Aussagen mit
**[A]** sind Annahmen und werden im Prototyp gemessen, nicht vorausgesetzt.

## 1. Ausgangslage (gemessen)

Eine Iteration bei 1 mm (318.087 Elemente, 1,009 Mio. Freiheitsgrade) kostet rund 60 s:

| Posten | s | Anteil |
|---|---:|---:|
| AMG-Hierarchie neu aufbauen | 21 | 35 % |
| CG-Lösen (Zustand und Adjungierte), je Schritt rund 0,95 s | 21 bis 24 | 40 % |
| Brücken-Rückwärtsweg des Überhangfilters | 9,4 | 16 % |
| alles andere (MMA 1,5 bis 1,9 s, Kette vorwärts, FE-Aufbau) | rund 6 | 9 % |

Der Löser (Aufbau und CG) sind also rund 40 von 60 s. Die einfachen Hebel sind ausgeschöpft: Hierarchie
halten bringt im vollen Lauf nichts (+0,6 %, 02.11.2026), BSR-Energie 4,85 %, float32 etwa 8 %, mehrere
Kerne höchstens Faktor 1,9 bei Matrix-Vektor-Produkt, MTOP ist zu ungenau.

Was schon bekannt ist:

- **M0, Spike A** (`docs/befunde.md`): Das geometrische Mehrgitter von pyMOTO brauchte mit 7 CG-Schritten
  die wenigsten Iterationen (AMG 18), aber 23 s je Anwendung bei 153.600 Elementen
  (V-Zyklus, `smooth_steps=5`); "lässt sich vermutlich abstimmen". Es verlangt gerade Gitterabmessungen.
- **Unser Gitter ist ungerade:** 153 × 27 × 77 Elemente. Das Vergröbern muss mit ungeraden Maßen
  umgehen können; das ist eine Aufgabe des Entwurfs, kein Randfall.

## 2. Ziel und Nutzen

Aufbau (21 s) und CG (21 bis 24 s) durch einen Löser ersetzen, der auf dem regelmäßigen Gitter ohne
algebraische Aufbauphase auskommt. Das Ergebnis ändert sich **nicht**: Es ändert sich nur der
Vorkonditionierer. Gelöst wird weiter gegen die echte Matrix mit Residuumprüfung, die
Gradiententests bleiben unberührt.

**Überschlag [A], nicht gemessen:** Ein Matrix-Vektor-Produkt auf dem feinen Gitter kostet 83 ms
(`spikes/spmv_threads.py`). Ein V-Zyklus mit je zwei Glättungsschritten braucht auf der feinen Stufe
rund fünf davon, auf allen gröberen zusammen etwa ein Siebtel dazu: rund 0,5 s je Anwendung. Bei
10 bis 15 CG-Schritten sind das 5 bis 8 s je Lösung statt heute 20 bis 24 s. Der Aufbau der
Grobgitter-Matrizen kostet etwa einen Feinaufbau von 1,1 s geteilt durch Faktor 8 je Stufe. Dann läge
der Löser bei rund 12 bis 15 s statt 41 s und die Iteration bei rund 30 s statt 60 s: **Faktor
etwa 2 [A]**. Ob die Glättung mit Matrix-Vektor-Produkten (Jacobi oder Tschebyschow, weil
Gauß-Seidel in NumPy seriell und teuer ist) genug Wirkung hat, entscheidet die Iterationszahl.

Der Aufbau fällt weg, damit auch die Frage "Hierarchie halten".

## 3. Entwurfsfragen

**Stand nach Stufe 1 (gemessen, 02.11.2026; Zahlen in `docs/arbeitsstand.md`, "Geometrischer Multigrid,
Stufe 0 und 1"). Die Fragen unten sind damit so beantwortet:**

- Frage 1 und 2: **Galerkin, elementweise** (Grobelement = Summe T_cᵀ K_Kind T_c, an gesperrten
  Elementen mit Maske; exakt PᵀKP, aber 1,5 s statt 2,0 bis 2,2 s für das Sparse-Produkt allein auf
  Stufe 1). Die Neudiskretisierung ist verworfen: Ihr Vorkonditionierer war in allen drei 1-mm-Zuständen
  indefinit. Damit entfällt auch die Frage, wie gemittelt wird.
- Frage 3: Aufrunden mit abgeschnittenem Rand und trilinearer Prolongation trägt (ein Bauteilgitter,
  kleine Testgitter).
- Frage 4: Gesperrte Freiheitsgrade kommen über genullte Zeilen von P an; tote Grob-Freiheitsgrade
  bekommen 1 auf der Diagonalen.
- Frage 5: **Tschebyschow Grad 3**, λ_max per Lanczos (12 Schritte, Keim `LOESER_KEIM`, Zuschlag 1,1).
  Befund zu ω: λ_max(D⁻¹A) liegt fein bei rund 4,1; Amirs gedämpftes Jacobi mit ω = 0,6 ergibt ω·λ ≈ 2,5
  und ist für unser anisotropes Material instabil.
- Frage 6: Gröbste Stufe mit SuperLU (bei 1 mm 20 × 4 × 10 Elemente, 3.465 Freiheitsgrade).
- Frage 7: entfällt mit Galerkin (die Grobmatrix folgt aus der feinen).

Eingebaut in Stufe 2 als `fem/mehrgitter.py`, wählbar mit `verfahren="mehrgitter"`; seit dem 03.11.2026
(nach Stufe 3) auch der Standard oberhalb der Lösergrenze.

Die ursprünglichen Fragen, wie sie vor dem Prototyp standen:

1. **Grobgitter-Matrizen:** (a) *Neu diskretisieren* auf dem gröberen Gitter mit gemittelter Steifigkeit
   je Grobelement: billig, die Qualität an dünnen Wänden und bei E_min = 1e-9 ist **[A]**. (b) *Galerkin*
   (P^T K P mit SciPy-Sparse-Produkten): robuster, Aufbau wahrscheinlich teurer. Der Prototyp misst
   beide auf denselben Matrizen.
2. **Wie gemittelt wird:** der Steifigkeitsfaktor E_min + ρ^p (1 − E_min) mittelt sich anders als die Dichte.
   Vorschlag: den Steifigkeitsfaktor mitteln, nicht ρ.
3. **Ungerade Maße:** Vergröberung mit Aufrunden und abgeschnittenem Rand; Prolongation trilinear.
4. **Lager:** Die Facettenregel sperrt Randknoten der Facetten, nicht ganze Ebenen. Auf Grobstufen
   müssen die gesperrten Freiheitsgrade ankommen (bei Galerkin automatisch, bei Neudiskretisierung durch
   Abbilden der Feinsperrung auf die Grobknoten).
5. **Glätter:** gedämpftes Jacobi oder Tschebyschow. Tschebyschow braucht den Spektralradius; die
   Schätzung nimmt im Standard einen Zufallsstart. Wie bei `LOESER_KEIM` (Lektion aus `fem/loeser.py`)
   fester Keim.
6. **Gröbste Stufe:** direkt (kleine Matrix), Freiheitsgrade ohne Steifigkeit (freie Inseln, E_min)
   müssen dort regularisiert werden.
7. **Anisotropie:** Die Elementmatrizen sind für das transversal-isotrope Material schon richtig.
   Offen ist, ob die Grobstufe mit demselben Elementtyp bei verdoppelter Kante die Steifigkeit
   (Skalierung mit der Kantenlänge, 3D: h) richtig trifft; bei Neudiskretisierung gilt das
   automatisch, wenn die Elementmatrix je Kante gerechnet wird.

## 4. Vorgehen in Stufen, mit Abnahme

**Stufe 0: Quellen.** Amir, Aage und Lazarov (2014), *On multigrid-CG for efficient topology
optimization*, Struct Multidisc Optim 49, im Volltext lesen und das Ergebnis in
`docs/quellen_und_primaerliteratur.md` eintragen. **Die Arbeit ist bisher nicht im Volltext
gelesen**; alles über ihre Umsetzung in diesem Plan ist Wissen aus zweiter Hand und **[A]**.
Keine neue Abhängigkeit nötig (NumPy, SciPy). Numba käme nur nach Rückfrage in Frage und ist nach den
Messungen vom 27.10. (Brückenterm) nicht der erste Weg.

**Stufe 1: Prototyp als Spike, kein Produktcode.** `spikes/mg_prototyp.py` auf realen 1-mm-Matrizen
aus dem Lauf (früh p = 1, Mitte, spät p = 3 und β = 16; Dichtefelder dafür liegen in `ergebnisse/`
und in den Checkpoints der Läufe; `spikes/amg_parameter.py` baut seine Matrizen auf diese Weise) mit dem Zustandssystem und der Adjungierten. Gemessen werden je Variante
(Neudiskretisierung, Galerkin; Jacobi, Tschebyschow): CG-Schritte, Zeit je Anwendung, Aufbauzeit,
Speicher, Residuum gegen den AMG-Löser auf denselben Matrizen. **Abnahme Stufe 1** (vorab festgelegt):
Aufbau plus Lösen bei Suchtoleranz 1e-4 mit Warmstart **höchstens die Hälfte** der AMG-Zeit
(20 s statt 41 s) in allen drei Zuständen; Iterationszahl in der späten Phase nicht über der des
AMG (14 bis 30); Residuum unter Toleranz. Verfehlt der Prototyp das, endet der Plan hier und der
Befund wird eingetragen.

**Stufe 2: Einbau hinter der Schnittstelle `LinearSolver`.** Tests zuerst: (a) Lösung gegen den direkten
Löser auf kleinen Gittern, auch mit ungeraden Maßen und Hohlräumen; (b) Gittermaße 1, 2, 3, ungerade;
(c) gesperrte Freiheitsgrade, feste und leere Zonen; (d) Residuumprüfung greift, wenn der Zyklus
versagt; (e) Rückfall auf AMG, wenn die Schrittzahl einen Deckel überschreitet (gleiches Muster wie
`DECKEL_FAKTOR`). Umgesetzt in `fem/`, keine Schleifen über Elemente, Nichtnullmuster einmal aufbauen.
Der Standard-Löser ändert sich erst nach Stufe 3.

**Stufe 3: Voller 1-mm-Lauf gegen den frischen Lauf vom 01.11.** (10.836 s, c = 8,7961). Abnahme:
Laufzeit der Optimierung höchstens 70 % des frischen Laufs; c auf 0,1 %; Nachweis am Netz mit fTetWild
im Rahmen der Streuung (Auslastung ±0,9 %, an einem Entwurf gemessen); binär andere Zellen unter
1 %. **Erst danach wird der Standard umgestellt.** Das ist eine Änderung der M0-Entscheidung und
kommt zuvor zu dir. *Erledigt:* Stufe 3 gelaufen (4 von 5 Werten erfüllt, Auslastung mit Netzstreuung
vereinbar), Standard am 03.11.2026 mit Freigabe umgestellt.

**Stufe 4: Durchsicht** nach `CLAUDE.md` (Analyse, Aufräumen, Optimierung nur gemessen, Richtigkeit),
Ergebnis in `docs/arbeitsstand.md`. Abgelöste Spikes und die Option "Hierarchie halten" prüfen, ob sie
bleiben.

## 5. Risiken

- **Dünne Wände und Hohlräume (E_min = 1e-9)** sind der klassische Schwachpunkt geometrischer
  Mehrgitter; der M0-Befund (7 Schritte) stammt von einem dicken Balken in einem Hohlraum, nicht
  vom Bauteil. Der Prototyp prüft ausdrücklich Spät-Zustände mit schmalen Strukturen.
- **Zeit je Anwendung in NumPy:** Der M0-Befund (23 s) zeigt, dass eine naive Umsetzung zu langsam
  ist. Der Entwurf nutzt nur Sparse-Produkte, keine Elementschleifen; die Messung aus Stufe 1 muss
  das bestätigen.
- **Gewinn begrenzt:** Selbst im Erfolgsfall bleiben Brücken-Rückwärtsweg (9,4 s), MMA und der Rest
  bei rund 17 s; der Löser liegt dann bei 12 bis 15 s.
- **Speicher:** Die Grobgitter-Matrizen kosten zusammen etwa ein Siebtel der Feinmatrix (901 MB) zusätzlich.

## 6. Was dieser Plan nicht ändert

Konzeptformeln, Konventionen und die Entwurfskette bleiben unberührt. Das Konzept nennt Multigrid
bereits als Implementierung von `LinearSolver`; nur die Standardwahl aus M0 würde sich ändern, und
das erst mit deiner Zustimmung nach Stufe 3.

## 7. Entscheidungen, die ich von dir brauche

1. Soll Stufe 0 und Stufe 1 beginnen (Quelle lesen, Prototyp bauen)? Stufe 1 ist ein Spike ohne
   Produktcode und kostet nur Rechenzeit.
2. Ist die Abnahme für Stufe 1 (Hälfte der AMG-Zeit) und für Stufe 3 (70 % Laufzeit) für dich der
   richtige Maßstab? Ein Gewinn darunter lohnt den Eingriff in den Löser meiner Ansicht nach nicht.
